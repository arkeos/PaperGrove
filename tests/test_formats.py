"""0.15.0: exportação em BibTeX e CSL-JSON, além do RIS."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from organizador.cli import main as cli_main
from organizador.formats import (articles_to_bibtex, articles_to_csl, citation_key, format_from_path,
                                 per_group_names, write_per_group, write_references)
from organizador.models import Article, Cluster, Metadata


@pytest.fixture(scope="module")
def app():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _article(name="a.pdf", **meta) -> Article:
    base = dict(title="Climate change and the ocean", authors=["Silva, Ana", "Costa, Bruno"], year="2021",
                journal="Journal of Testing", volume="3", issue="2", pages="10–25", doi="10.1/abc",
                keywords=["oceans"], ris_type="JOUR", date="2021/05/03")
    base.update(meta)
    return Article(path=Path("/tmp") / name, metadata=Metadata(**base), key=name)


def test_citation_keys_unique_and_ascii():
    assert citation_key(Metadata(title="The Évora chronicles", authors=["Ávila, João"], year="1999")) \
        == "avila1999evora"
    arts = [_article("a.pdf"), _article("b.pdf"), _article("c.pdf", authors=[], year="", title="")]
    bib = articles_to_bibtex(arts, attach_pdf=False, skip_duplicates=False)
    assert "@article{silva2021climate," in bib and "@article{silva2021climatea," in bib
    assert "@article{c," in bib


def test_bibtex_fields_and_escaping():
    art = _article(title="R&D at 50% {cost}_x", issn="1234-5678")
    art.note = "Rever #3"
    art.tags = ["a ler", "Oceans"]
    bib = articles_to_bibtex([art], group_of=lambda _a: "Clima · mar")
    assert "author = {Silva, Ana and Costa, Bruno}" in bib
    assert r"title = {R\&D at 50\% \{cost\}\_x}" in bib
    assert "journal = {Journal of Testing}" in bib and "pages = {10--25}" in bib
    assert "year = {2021}" in bib and "month = {may}" in bib and "number = {2}" in bib
    assert "keywords = {oceans, a ler}" in bib  # «Oceans» repetida não entra
    assert r"annote = {Rever \#3}" in bib and "groups = {Clima · mar}" in bib
    assert "doi = {10.1/abc}" in bib and "file = {:" in bib and ":PDF}" in bib


def test_bibtex_types():
    chap = _article(ris_type="CHAP", journal="Handbook", editors=["Lopes, Rui"], isbn="978-0")
    bib = articles_to_bibtex([chap], attach_pdf=False)
    assert bib.startswith("@incollection{") and "booktitle = {Handbook}" in bib
    assert "editor = {Lopes, Rui}" in bib and "isbn = {978-0}" in bib
    assert articles_to_bibtex([_article(ris_type="DATA")]).startswith("@misc{")


def test_csl_json():
    art = _article(authors=["Silva, Ana", "World Health Organization"], language="en")
    art.note = "Nota"
    art.tags = ["a ler"]
    [item] = articles_to_csl([art], group_of=lambda _a: "Clima")
    assert item["type"] == "article-journal" and item["id"] == "silva2021climate"
    assert item["author"] == [{"family": "Silva", "given": "Ana"}, {"family": "Organization", "given": "World Health"}]
    assert item["issued"] == {"date-parts": [[2021, 5, 3]]}
    assert item["container-title"] == "Journal of Testing" and item["page"] == "10-25"
    assert item["DOI"] == "10.1/abc" and item["language"] == "en"
    assert item["keyword"] == "oceans, a ler" and item["note"] == "Nota"
    assert item["custom"]["group"] == "Clima" and item["custom"]["file"].endswith("a.pdf")
    [only_year] = articles_to_csl([_article(date="", year="1998")], attach_pdf=False)
    assert only_year["issued"] == {"date-parts": [[1998]]} and "custom" not in only_year


def test_write_references_by_extension_and_duplicates(tmp_path: Path):
    a, b = _article("a.pdf"), _article("b.pdf")
    a.duplicates = [b]
    b.duplicates = [a]
    a.duplicate_reason = b.duplicate_reason = "doi"
    a.page_count = 12  # a cópia a manter é a que tem mais páginas
    bad = _article("x.pdf")
    bad.error = "corrompido"
    assert format_from_path(tmp_path / "x.BIB") == "bibtex" and format_from_path(tmp_path / "x.txt") == "ris"
    assert write_references([a, b, bad], tmp_path / "r.json") == 1
    data = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert len(data) == 1
    assert write_references([a, b], tmp_path / "r.bib", skip_duplicates=False) == 2
    assert (tmp_path / "r.bib").read_text(encoding="utf-8").count("@article{") == 2
    assert write_references([a], tmp_path / "r.ris") == 1
    assert (tmp_path / "r.ris").read_bytes().startswith(b"TY  - JOUR\r\n")


def test_write_per_group(tmp_path: Path):
    c1 = Cluster(0, "Clima: mar", [], [_article("a.pdf")])
    c2 = Cluster(1, "Clima/mar", [], [_article("b.pdf")])
    empty = Cluster(2, "Vazio", [], [])
    assert [n for _c, n in per_group_names([c1, c2, empty], "bibtex")] == ["Clima mar.bib", "Clima mar (2).bib"]
    written = write_per_group([c1, c2, empty], tmp_path / "out", "csljson")
    assert [(p.name, n) for p, n in written] == [("Clima mar.json", 1), ("Clima mar (2).json", 1)]
    item = json.loads(written[0][0].read_text(encoding="utf-8"))[0]
    assert item["custom"]["group"] == "Clima: mar"


def test_cli_writes_all_formats(pdf_folder: Path, tmp_path: Path, capsys):
    assert cli_main([str(pdf_folder), "--offline", "--sem-ocr", "--bib", str(tmp_path / "a.bib"),
                     "--csl", str(tmp_path / "a.json")]) == 0
    assert "@" in (tmp_path / "a.bib").read_text(encoding="utf-8")
    assert json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))
    assert "BibTeX escrito" in capsys.readouterr().out


def test_window_exports_bibtex_and_csl(app, pdf_folder: Path, tmp_path: Path):
    from organizador.gui.main_window import MainWindow
    from organizador.pipeline import analyse_folder
    from organizador.store import LocalStore

    store = LocalStore(tmp_path / "dados")
    win = MainWindow(store=store)
    win.folder = pdf_folder
    win._on_finished(*analyse_folder(pdf_folder, online=False, store=store))
    n = win._export(win.articles, "x", target=tmp_path / "todos.bib")
    assert n and (tmp_path / "todos.bib").read_text(encoding="utf-8").count("\n@") + 1 == n
    assert "groups = {" in (tmp_path / "todos.bib").read_text(encoding="utf-8")
    written = win.export_per_group(tmp_path / "grupos", fmt="csljson")
    assert written and all(p.suffix == ".json" for p, _ in written)
    assert win.export_per_group(tmp_path / "ris")[0][0].suffix == ".ris"
    assert win.export_groups_bib_act.isEnabled() and win.export_groups_csl_act.isEnabled()
    win.close()


def test_save_dialog_type_and_extension(app, pdf_folder: Path, tmp_path: Path, monkeypatch):
    from organizador.gui import main_window as mw
    from organizador.pipeline import analyse_folder
    from organizador.store import LocalStore

    store = LocalStore(tmp_path / "dados")
    win = mw.MainWindow(store=store)
    win._on_finished(*analyse_folder(pdf_folder, online=False, store=store))
    old = win.settings.value("export_format", "ris")
    shown = []
    monkeypatch.setattr(mw.QMessageBox, "information", lambda *a, **k: shown.append(a[2]))
    try:
        # Sem extensão: acrescenta a do tipo escolhido no diálogo.
        monkeypatch.setattr(mw.QFileDialog, "getSaveFileName",
                            lambda *a, **k: (str(tmp_path / "refs"), "BibTeX (*.bib)"))
        assert win._export(win.articles, "x") and (tmp_path / "refs.bib").exists()
        assert win.settings.value("export_format") == "bibtex" and "LaTeX" in shown[-1]
        # A extensão escrita pelo utilizador manda.
        monkeypatch.setattr(mw.QFileDialog, "getSaveFileName",
                            lambda *a, **k: (str(tmp_path / "refs.json"), "RIS (*.ris)"))
        assert win._export(win.articles, "x")
        assert json.loads((tmp_path / "refs.json").read_text(encoding="utf-8"))
        assert win.settings.value("export_format") == "csljson"
    finally:
        win.settings.setValue("export_format", old)
        win.close()
