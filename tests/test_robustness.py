"""0.16.1: erros encontrados na revisão do código, um teste por cada um."""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from xml.etree import ElementTree

import pymupdf as fitz
import pytest
import requests

from conftest import make_pdf
from organizador import crossref, duplicates, pipeline, rename
from organizador.clustering import cluster_articles
from organizador.crossref import CrossRefClient
from organizador.duplicates import move_to_duplicates
from organizador.extract import extract_article, metadata_from_text
from organizador.formats import metadata_to_bibtex, metadata_to_csl
from organizador.graphs import build_keyword_graph, write_graphml
from organizador.markdown import write_markdown
from organizador.models import Article, Metadata
from organizador.pipeline import analyse_folder
from organizador.rename import RenamePlan, apply_renames, undo_renames
from organizador.ris import metadata_to_ris, write_ris
from organizador.store import LocalStore


# ------------------------------------------------------------------ renomear
def _files(tmp_path: Path, names: str) -> dict[str, Article]:
    out = {}
    for n in names:
        (tmp_path / f"{n}.pdf").write_text(f"conteúdo {n}", encoding="utf-8")
        out[n] = Article(path=tmp_path / f"{n}.pdf", key=n)
    return out


def _plan(a: Article, new: str) -> RenamePlan:
    return RenamePlan(a, a.path, a.path.with_name(new), "rename")


def test_rename_chain_with_locked_file_never_loses_a_pdf(tmp_path: Path, monkeypatch):
    """A→B→C→D com C aberto noutro programa: antes, o PDF A era substituído pelo B."""
    arts = _files(tmp_path, "ABC")
    real = os.rename

    def locked(src, dst):
        if Path(src).name == "C.pdf":
            raise PermissionError("aberto noutro programa")
        return real(src, dst)

    monkeypatch.setattr(rename.os, "rename", locked)
    result = apply_renames([_plan(arts["A"], "B.pdf"), _plan(arts["B"], "C.pdf"), _plan(arts["C"], "D.pdf")])
    assert not result.renamed and len(result.failed) == 3
    for n, art in arts.items():
        assert art.path.name == f"{n}.pdf" and art.path.read_text(encoding="utf-8") == f"conteúdo {n}"
    assert len(list(tmp_path.iterdir())) == 3


def test_undo_swap_and_retry_after_failure(tmp_path: Path, monkeypatch):
    folder = tmp_path / "pdfs"
    folder.mkdir()
    store = LocalStore(tmp_path / "dados")
    arts = _files(folder, "AB")
    a, b = arts["A"], arts["B"]
    assert len(apply_renames([_plan(a, "B.pdf"), _plan(b, "A.pdf")], store).renamed) == 2
    real = os.rename

    def locked(src, dst):
        if Path(src).name == "A.pdf":
            raise PermissionError("aberto")
        return real(src, dst)

    monkeypatch.setattr(rename.os, "rename", locked)
    assert not undo_renames(store, [a, b]).renamed
    assert store.last_rename_batch()  # continua a poder desfazer
    monkeypatch.setattr(rename.os, "rename", real)
    assert len(undo_renames(store, [a, b]).renamed) == 2
    assert (folder / "A.pdf").read_text(encoding="utf-8") == "conteúdo A" and a.path.name == "A.pdf"
    assert not store.last_rename_batch()


def test_locked_duplicate_is_not_copied(tmp_path: Path, monkeypatch):
    arts = _files(tmp_path, "A")

    def locked(*_):
        raise PermissionError("aberto")

    monkeypatch.setattr(duplicates.os, "rename", locked)
    assert move_to_duplicates([arts["A"]], tmp_path) == []
    assert [p.name for p in tmp_path.rglob("*.pdf")] == ["A.pdf"]


# ------------------------------------------------------------------ dados do investigador
def test_unreadable_store_file_is_kept(tmp_path: Path):
    store = LocalStore(tmp_path)
    store.save_note("k1", "nota importante")
    broken = store.notes_file.read_text(encoding="utf-8")[:-4]
    store.notes_file.write_text(broken, encoding="utf-8")
    again = LocalStore(tmp_path)
    assert again.save_note("k2", "outra")
    assert any("nota importante" in p.read_text(encoding="utf-8") for p in tmp_path.glob("notas.ilegivel-*.json"))
    assert LocalStore(tmp_path).get_note("k2") == "outra"


def test_store_never_overwrites_what_it_could_not_read(tmp_path: Path, monkeypatch):
    LocalStore(tmp_path).save_note("k1", "nota importante")
    real = Path.read_text

    def busy(self, *args, **kw):
        if self.name == "notas.json":
            raise PermissionError("ocupado")
        return real(self, *args, **kw)

    monkeypatch.setattr(Path, "read_text", busy)
    monkeypatch.setattr("organizador.store._set_aside", lambda _p: False)
    assert LocalStore(tmp_path).save_note("k2", "outra") is False
    monkeypatch.undo()
    assert LocalStore(tmp_path).get_note("k1") == "nota importante"


# ------------------------------------------------------------------ agrupamento
def _themed(n: int, same: bool = False) -> list[Article]:
    base = "clima glaciar neve temperatura montanha rio erosão vento floresta solo " * 10
    return [Article(path=Path(f"{i}.pdf"), text=base + ("" if same else f"termo{'abcdefghijklm'[i]}xyz " * 20))
            for i in range(n)]


@pytest.mark.parametrize("method", ["classic", "topics"])
@pytest.mark.parametrize("arts,k", [(_themed(5), 5), (_themed(5), 9), (_themed(12, True), 0), (_themed(5, True), 0)])
def test_clustering_extreme_cases(arts, k, method):
    clusters = cluster_articles(arts, k, method=method)
    assert sum(len(c.articles) for c in clusters) == len(arts)


def test_clustering_without_words():
    clusters = cluster_articles([Article(path=Path("n.pdf"), text="12 34 " * 200)])
    assert len(clusters) == 1 and len(clusters[0].articles) == 1


# ------------------------------------------------------------------ metadados e exportação
def test_doi_from_bibliography_is_ignored():
    refs = "\n5. References\nSmith, J. (2010). https://doi.org/10.1000/outro.artigo\n"
    assert metadata_from_text({}, "Título\n" + refs, "Título\n" + refs).doi == ""
    own = "https://doi.org/10.1000/proprio\nTítulo\n" + refs
    assert metadata_from_text({}, own, own).doi == "10.1000/proprio"


def test_organisations_are_one_author():
    meta = Metadata(title="Forests", authors=["Food and Agriculture Organization", "Andrade, Ana", "Maria Fortes"])
    assert "{Food and Agriculture Organization} and Andrade, Ana and Maria Fortes" in metadata_to_bibtex(meta, "k")
    assert metadata_to_csl(meta, "k")["author"] == [
        {"literal": "Food and Agriculture Organization"}, {"family": "Andrade", "given": "Ana"},
        {"family": "Fortes", "given": "Maria"}]


def test_corrected_year_wins_over_full_date():
    meta = Metadata(title="T", year="2020", date="2018/03/01")
    assert "year = {2020}" in metadata_to_bibtex(meta, "k") and "month" not in metadata_to_bibtex(meta, "k")
    assert metadata_to_csl(meta, "k")["issued"] == {"date-parts": [[2020]]}
    assert "DA  -" not in metadata_to_ris(meta)
    meta.year = "2018"
    assert "DA  - 2018/03/01" in metadata_to_ris(meta)


def test_strange_characters_do_not_break_exports(tmp_path: Path):
    art = Article(path=tmp_path / "a.pdf", metadata=Metadata(title="Um\x02 tí\ud835tulo", keywords=["cli\x03ma", "neve"]))
    assert write_ris([art], tmp_path / "o.ris") == 1
    assert "TI  - Um título" in (tmp_path / "o.ris").read_text(encoding="utf-8")
    write_graphml(build_keyword_graph([art]), tmp_path / "g.graphml")
    ElementTree.parse(tmp_path / "g.graphml")


def test_markdown_export_survives_missing_pdf(tmp_path: Path):
    make_pdf(tmp_path / "ok.pdf", "Deep neural networks for images", "ml")
    ok = extract_article(tmp_path / "ok.pdf")
    gone = Article(path=tmp_path / "apagado.pdf", metadata=Metadata(title="Artigo apagado"))
    assert len(write_markdown([gone, ok], tmp_path / "md")) == 2


# ------------------------------------------------------------------ CrossRef
class _Session:
    def __init__(self, message):
        self.headers, self.message = {}, message

    def get(self, url, **_):
        r = requests.Response()
        r.status_code = 200
        r._content = json.dumps({"message": self.message}).encode()
        return r


def test_crossref_cache_is_small_and_saved(tmp_path: Path, monkeypatch):
    saves = []
    real = CrossRefClient._save_cache
    monkeypatch.setattr(CrossRefClient, "_save_cache", lambda self: (saves.append(1), real(self)))
    monkeypatch.setattr(crossref, "SAVE_INTERVAL", 3600.0)
    msg = {"title": ["Um título"], "reference": [{"key": str(i)} for i in range(500)]}
    client = CrossRefClient(tmp_path / "c.json", session=_Session(msg))
    for i in range(50):
        assert client.by_doi(f"10.1234/a{i}").title == "Um título"
    client.flush()
    assert len(saves) == 2  # a primeira e a final, não uma por artigo
    data = json.loads((tmp_path / "c.json").read_text(encoding="utf-8"))
    assert len(data) == 50 and "reference" not in next(iter(data.values()))


def test_strange_crossref_record_does_not_stop_the_analysis(pdf_folder: Path, tmp_path: Path):
    client = CrossRefClient(None, session=_Session({"title": ["x"], "author": [None], "items": 3}))
    articles, clusters = analyse_folder(pdf_folder, client=client, store=LocalStore(tmp_path / "d"))
    assert len(articles) == 13 and len(clusters) >= 2


def test_cancelled_analysis_does_not_start_the_rest(pdf_folder: Path, tmp_path: Path, monkeypatch):
    started, release = [], threading.Event()
    real = pipeline.extract_article

    def slow(path):
        started.append(path)
        if len(started) > 1:
            release.wait(0.3)
        return real(path)

    monkeypatch.setattr(pipeline, "extract_article", slow)
    monkeypatch.setattr(pipeline.os, "cpu_count", lambda: 1)

    def stop(*_):
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        analyse_folder(pdf_folder, online=False, store=LocalStore(tmp_path / "d"), progress=stop)
    assert len(started) < 5


# ------------------------------------------------------------------ interface
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture
def win(pdf_folder: Path, tmp_path_factory):
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from organizador.gui.main_window import MainWindow
    store = LocalStore(tmp_path_factory.mktemp("dados"))
    w = MainWindow(store=store)
    w.watch_act.setChecked(False)
    w.folder = pdf_folder
    w._on_finished(*analyse_folder(pdf_folder, online=False, store=store))
    yield w
    w.close()
    w.settings.setValue("watch_folder", True)
    app.processEvents()


def test_encrypted_pdf_preview(win, tmp_path: Path):
    doc = fitz.open()
    doc.new_page()
    doc.save(tmp_path / "cifrado.pdf", encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="y")
    win.preview.set_article(extract_article(tmp_path / "cifrado.pdf"))
    assert win.preview.doc is None and "palavra-passe" in win.preview.view.label.text()


def test_note_typed_just_before_closing_is_saved(win):
    art = next(a for a in win.articles if not a.error)
    win.preview.set_article(art)
    win.preview.note_edit.setPlainText("última ideia")
    win.close()
    assert LocalStore(win.store.folder).get_note(art.key) == "última ideia"


def test_close_during_analysis_stops_the_thread(win, monkeypatch):
    from organizador.gui import main_window
    running = threading.Event()

    def endless(*_, progress, **__):
        while True:
            running.set()
            progress(0, 1, "a ler")
            threading.Event().wait(0.01)

    monkeypatch.setattr(main_window, "analyse_folder", endless)
    win.start_analysis()
    thread = win.thread
    assert running.wait(5)
    win.close()
    assert thread.isFinished()


def test_can_retry_after_failure_and_after_empty_folder(win, monkeypatch):
    monkeypatch.setattr(QtWidgets.QMessageBox, "critical", lambda *_: None)
    win._set_actions_enabled(False)
    win._on_failed("erro")
    assert win.reload_act.isEnabled() and win.export_btn.isEnabled()
    win._on_finished([], [])
    assert win.reload_act.isEnabled() and not win.export_btn.isEnabled()


def test_unreachable_folder_keeps_the_list(win, pdf_folder: Path):
    n = len(win.articles)
    win.watch_act.setChecked(True)
    away = pdf_folder.with_name("desligada")
    pdf_folder.rename(away)
    try:
        assert win.check_folder() is False
        assert len(win.articles) == n
    finally:
        away.rename(pdf_folder)


def test_new_pdf_of_previous_folder_is_ignored(win, tmp_path_factory):
    other = tmp_path_factory.mktemp("outra") / "x.pdf"
    make_pdf(other, "Glacier retreat in the mountains", "clima")
    n = len(win.articles)
    win._on_new_articles([extract_article(other)])
    assert len(win.articles) == n


def test_old_panels_are_deleted(win):
    from PySide6.QtCore import QCoreApplication, QEvent
    gone = []
    for p in win.panels:
        p.destroyed.connect(lambda *_: gone.append(1))
    n = len(win.panels)
    win._on_finished(win.articles, win.clusters)
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    assert len(gone) == n


def test_year_and_doi_corrections_clear_the_old_values(win):
    art = next(a for a in win.articles if a.metadata.doi)
    art.metadata.date = "2018/03/01"
    win.preview.set_article(art)
    win.preview.f_year.setText("2020")
    win.preview.f_doi.setText("")
    win.preview.save_metadata()
    assert art.metadata.date == "" and art.metadata.url == ""


def test_csv_open_in_excel_is_reported(win, monkeypatch, tmp_path: Path):
    from organizador.gui import timeline_view
    shown = []

    def locked(*_):
        raise PermissionError("aberto no Excel")

    monkeypatch.setattr(timeline_view, "write_csv", locked)
    monkeypatch.setattr(timeline_view.QFileDialog, "getSaveFileName", lambda *_: (str(tmp_path / "t.csv"), ""))
    monkeypatch.setattr(timeline_view.QMessageBox, "critical", lambda *a: shown.append(a[-1]))
    window = win.show_timeline()
    assert window.export_csv() is None and "Excel" in shown[0]
    window.close()
