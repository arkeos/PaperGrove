"""0.16.0: renomear os PDFs por um padrão e vigiar a pasta (artigos novos vão para o grupo certo)."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest

from conftest import make_pdf
from organizador.models import Article, Metadata
from organizador.pipeline import analyse_folder
from organizador.rename import apply_renames, format_name, plan_renames, undo_renames, unknown_fields
from organizador.store import LocalStore
from organizador.watch import add_new_articles, analyse_new, gone_articles, new_pdfs, remove_articles


def _a(path: Path, **meta) -> Article:
    return Article(path=path, metadata=Metadata(**meta), key=path.name)


def test_format_name_patterns():
    a = _a(Path("x.pdf"), title="Climate change in the ocean: a review of evidence",
           authors=["Silva, Ana", "Costa, Bruno", "Lopes, Rui"], year="2021", journal="Nature: Climate")
    assert format_name(a) == "Silva_2021_Climate change in the ocean"
    assert format_name(a, "{autores}_{ano}_{titulo}") == "Silva_et_al_2021_Climate change in the ocean"
    assert format_name(a, "{autor} ({ano}) {titulo}") == "Silva (2021) Climate change in the ocean"
    assert format_name(a, "{autor}_{ano}_{revista}") == "Silva_2021_Nature Climate"
    assert format_name(a, ascii_only=True) == "Silva_2021_Climate_change_in_the_ocean"
    two = _a(Path("y.pdf"), title="Évora? «Crónicas» / reis", authors=["João Ávila", "Costa, B"])
    assert format_name(two, "{autores}_{ano}_{titulo}") == "Ávila_Costa_Évora"
    assert format_name(two, "{autor} ({ano}) {titulo}") == "Ávila Évora"
    assert format_name(two, "{autor}_{ano}_{titulo}", ascii_only=True) == "Avila_Evora"
    assert format_name(_a(Path("z.pdf"), year="2020")) == ""  # sem título nem autor: fica como está
    long = _a(Path("l.pdf"), title=" ".join(["palavra"] * 40), authors=["Silva, A"], year="2020")
    assert len(format_name(long, "{autor}_{ano}_{titulo_completo}")) <= 120
    assert unknown_fields("{autor}_{xpto}") == ["xpto"]


def test_plan_avoids_collisions_and_keeps_names(tmp_path: Path):
    for n in ("a.pdf", "b.pdf", "c.pdf", "Silva_2021_Ocean.pdf", "outro.pdf"):
        (tmp_path / n).write_bytes(b"%PDF-1.4 " + n.encode())
    meta = dict(title="Ocean", authors=["Silva, A"], year="2021")
    a, b = _a(tmp_path / "a.pdf", **meta), _a(tmp_path / "b.pdf", **meta)
    same = _a(tmp_path / "Silva_2021_Ocean.pdf", **meta)
    none = _a(tmp_path / "c.pdf")
    plans = plan_renames([a, b, same, none])
    assert [(p.status, p.new.name) for p in plans] == [
        ("rename", "Silva_2021_Ocean (2).pdf"), ("rename", "Silva_2021_Ocean (3).pdf"),
        ("same", "Silva_2021_Ocean.pdf"), ("skip", "c.pdf")]
    other = _a(tmp_path / "a.pdf", title="Outro", authors=["X, Y"])
    assert plan_renames([other], "outro")[0].status == "skip"  # padrão sem campos não dá nome
    # Um ficheiro que não está na lista nunca é substituído.
    (tmp_path / "X_Outro.pdf").write_bytes(b"x")
    assert plan_renames([other], "{autor}_{titulo}")[0].new.name == "X_Outro (2).pdf"


def test_apply_and_undo_keep_notes_tags_and_edits(pdf_folder: Path, tmp_path: Path):
    store = LocalStore(tmp_path / "dados")
    articles, _ = analyse_folder(pdf_folder, online=False, store=store)
    art = next(a for a in articles if a.path.name == "ml_0.pdf")
    assert store.save_note(art.key, "Ler com atenção", art.path)
    assert store.save_tags(art.key, ["a ler"], art.path)
    art.metadata.authors = ["Silva, Ana"]
    art.metadata.year = "2021"
    assert store.save_edit(art.key, art.metadata, art.path)

    plans = plan_renames([art])
    result = apply_renames(plans, store)
    new = pdf_folder / "Silva_2021_Deep neural networks for image classification.pdf"
    assert result.renamed and not result.failed and art.path == new and new.exists()
    assert not (pdf_folder / "ml_0.pdf").exists()
    reread = LocalStore(tmp_path / "dados")
    assert reread._notes[art.key]["ficheiro"] == str(new) and reread._tags[art.key]["ficheiro"] == str(new)

    # A nova análise encontra o artigo pelo conteúdo: nota, etiquetas e correções continuam lá.
    again, _ = analyse_folder(pdf_folder, online=False, store=reread)
    same = next(a for a in again if a.path == new)
    assert same.note == "Ler com atenção" and same.tags == ["a ler"] and same.metadata.source == "manual"

    undone = undo_renames(reread, [art])
    assert undone.renamed and art.path == pdf_folder / "ml_0.pdf" and art.path.exists()
    assert not reread.last_rename_batch()


def test_swap_and_case_only_rename(tmp_path: Path):
    (tmp_path / "A.pdf").write_bytes(b"1")
    (tmp_path / "B.pdf").write_bytes(b"2")
    x = _a(tmp_path / "A.pdf", title="B", authors=[])
    y = _a(tmp_path / "B.pdf", title="A", authors=[])
    plans = plan_renames([x, y], "{titulo}")
    assert [p.new.name for p in plans] == ["B.pdf", "A.pdf"]
    result = apply_renames(plans)
    assert len(result.renamed) == 2
    assert (tmp_path / "B.pdf").read_bytes() == b"1" and (tmp_path / "A.pdf").read_bytes() == b"2"
    low = _a(tmp_path / "A.pdf", title="a", authors=[])
    plan = plan_renames([low], "{titulo}")[0]
    assert plan.status == "rename" and plan.new.name == "a.pdf"
    assert apply_renames([plan]).renamed and low.path.name == "a.pdf"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["B.pdf", "a.pdf"]


def test_failed_rename_is_reported(tmp_path: Path):
    art = _a(tmp_path / "missing.pdf", title="Nada", authors=["X, Y"])
    result = apply_renames(plan_renames([art]))
    assert not result.renamed and result.failed and art.path.name == "missing.pdf"


def _topic_of(cluster) -> str:
    return Counter(a.path.name.split("_")[0] for a in cluster.articles if not a.error).most_common(1)[0][0]


def test_new_pdfs_go_to_the_right_group(pdf_folder: Path, tmp_path: Path):
    store = LocalStore(tmp_path / "dados")
    articles, clusters = analyse_folder(pdf_folder, online=False, store=store)
    n_groups = len(clusters)
    make_pdf(pdf_folder / "sub" / "novo_historia.pdf" if (pdf_folder / "sub").mkdir() is None else None,
             "Royal charters and scribes of the medieval kingdom", "historia", seed=99)
    make_pdf(pdf_folder / "novo_clima.pdf", "Sea level and coastal warming", "clima", seed=98)
    (pdf_folder / "novo_partido.pdf").write_bytes(b"lixo")
    paths = new_pdfs(pdf_folder, {a.path for a in articles})
    assert sorted(p.name for p in paths) == ["novo_clima.pdf", "novo_historia.pdf", "novo_partido.pdf"]
    new = analyse_new(paths, store)
    placements = add_new_articles(new, articles, clusters)
    where = {p.article.path.name: p.cluster for p in placements}
    assert _topic_of(where["novo_historia.pdf"]) == "historia"
    assert _topic_of(where["novo_clima.pdf"]) == "clima"
    assert where["novo_partido.pdf"].label.startswith("Sem texto")
    assert len(clusters) == n_groups and len(articles) == 16
    assert not new_pdfs(pdf_folder, {a.path for a in articles})

    # Um ficheiro apagado sai da análise; um grupo que fica vazio desaparece.
    (pdf_folder / "novo_clima.pdf").unlink()
    gone = gone_articles(articles)
    assert [a.path.name for a in gone] == ["novo_clima.pdf"]
    assert remove_articles(gone, articles, clusters) == [] and len(articles) == 15
    assert [c.id for c in clusters] == list(range(len(clusters)))


def test_new_pdf_in_empty_analysis(tmp_path: Path):
    from organizador.watch import assign_to_groups
    folder = tmp_path / "p"
    folder.mkdir()
    make_pdf(folder / "a.pdf", "Ocean warming", "clima", seed=1)
    new = analyse_new([folder / "a.pdf"], LocalStore(tmp_path / "dados"))
    clusters = []
    placements = assign_to_groups(new, clusters)
    assert len(clusters) == 1 and placements[0].created and clusters[0].articles == new


@pytest.fixture(scope="module")
def app():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _window(pdf_folder: Path, tmp_path: Path):
    from organizador.gui.main_window import MainWindow

    store = LocalStore(tmp_path / "dados")
    win = MainWindow(store=store)
    win.folder = pdf_folder
    win.online_cb.setChecked(False)
    win._on_finished(*analyse_folder(pdf_folder, online=False, store=store))
    return win


def _wait(app, cond, timeout=20.0):
    import time
    end = time.time() + timeout
    while not cond() and time.time() < end:
        app.processEvents()
        time.sleep(0.02)
    return cond()


def test_rename_dialog_preview(app, pdf_folder: Path, tmp_path: Path):
    from organizador.gui.rename_dialog import RenameDialog

    win = _window(pdf_folder, tmp_path)
    try:
        dlg = RenameDialog(win.articles, "{autor}_{ano}_{titulo}")
        # Todos aparecem; o PDF partido fica como está (cinzento, sem caixa).
        assert dlg.tree.topLevelItemCount() == len(win.articles)
        chosen = dlg.selected_plans()
        assert chosen and all(p.changes for p in chosen)
        from PySide6.QtCore import Qt
        items = [dlg.tree.topLevelItem(k) for k in range(dlg.tree.topLevelItemCount())]
        assert sum(1 for it in items if it.flags() & Qt.ItemIsUserCheckable) == len(chosen)
        next(it for it in items if it.checkState(0) == Qt.Checked).setCheckState(0, Qt.Unchecked)
        assert len(dlg.selected_plans()) == len(chosen) - 1
        dlg.pattern.setCurrentText("{autor}_{xpto}")
        dlg.refresh()
        assert dlg.tree.topLevelItemCount() == 0 and "xpto" in dlg.summary.text()
        assert not dlg.buttons.button(dlg.buttons.StandardButton.Ok).isEnabled()
        dlg.close()
    finally:
        win.close()


def test_window_renames_and_undoes(app, pdf_folder: Path, tmp_path: Path):
    win = _window(pdf_folder, tmp_path)
    try:
        art = next(a for a in win.articles if a.path.name == "clima_0.pdf")
        win.preview.set_article(art)
        result = win.rename_pdfs("{ano}_{titulo}", articles=[art])
        assert result and art.path.name.endswith("_Ocean warming and sea level rise in coastal.pdf")
        assert art.path.exists() and win.preview.article is art and win.preview.doc is not None
        assert win.store.last_rename_batch()
        win.undo_last_rename()
        assert art.path.name == "clima_0.pdf" and art.path.exists()
    finally:
        win.close()


def test_window_watches_folder(app, pdf_folder: Path, tmp_path: Path):
    win = _window(pdf_folder, tmp_path)
    old = win.settings.value("watch_folder", True, type=bool)
    try:
        win.watch_act.setChecked(True)
        assert str(pdf_folder) in win.fs_watcher.directories()
        n_before = len(win.articles)
        make_pdf(pdf_folder / "novo_historia.pdf", "Royal charters and scribes of the medieval kingdom",
                 "historia", seed=99)
        assert win.check_folder() is False  # 1.ª vez: espera que o tamanho estabilize
        assert win.check_folder() is True
        assert _wait(app, lambda: win.watch_thread is None and len(win.articles) == n_before + 1)
        placed = win.last_placements[0]
        assert _topic_of(placed.cluster) == "historia"
        panel = next(p for p in win.panels if p.cluster is placed.cluster)
        assert placed.article in panel.model.articles
        assert placed.cluster.label in win.statusBar().currentMessage()

        (pdf_folder / "novo_historia.pdf").unlink()
        win.check_folder()
        assert len(win.articles) == n_before and placed.article not in panel.model.articles
        win.watch_act.setChecked(False)
        assert not win.fs_watcher.directories()
    finally:
        win.settings.setValue("watch_folder", old)
        win.close()
