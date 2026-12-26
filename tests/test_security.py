"""0.19.1: texto malicioso num PDF não pode ser interpretado como HTML, LaTeX ou imagem."""

from __future__ import annotations

import hashlib
import os
import re
import sys
from pathlib import Path

import pymupdf as fitz
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import Qt as GuiQt, QTextDocument  # noqa: E402

from organizador.extract import extract_article  # noqa: E402
from organizador.formats import metadata_to_bibtex  # noqa: E402
from organizador.graphs import KEYWORDS  # noqa: E402
from organizador.gui.graph_view import GraphWindow  # noqa: E402
from organizador.gui.models import ArticleTableModel  # noqa: E402
from organizador.gui.plain import plain_tooltip  # noqa: E402
from organizador.gui.preview import PreviewPanel  # noqa: E402
from organizador.gui.search_panel import SearchResultsPanel  # noqa: E402
from organizador.markdown import article_to_markdown  # noqa: E402
from organizador.models import Cluster, Metadata  # noqa: E402
from organizador.search import SearchIndex  # noqa: E402

IMG = '<img src="//servidor.example/x.png">'
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "packaging"))


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def article(tmp_path: Path):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), f"Estudo do clima {IMG} em 2020")
    page.insert_textbox(fitz.Rect(72, 100, 520, 400), "texto normal do artigo " * 20)  # senão parece digitalizado
    doc.set_metadata({"title": f"Estudo do clima {IMG}", "keywords": IMG})
    path = tmp_path / "a.pdf"
    doc.save(path)
    doc.close()
    art = extract_article(path)
    assert IMG in art.metadata.title and art.metadata.keywords == [IMG]
    return art


def assert_inert(tooltip: str) -> None:
    """A tooltip mostra a marca tal como está escrita, sem criar uma imagem."""
    doc = QTextDocument()
    doc.setHtml(tooltip) if GuiQt.mightBeRichText(tooltip) else doc.setPlainText(tooltip)
    assert "<img" in doc.toPlainText() and "\ufffc" not in doc.toPlainText()


def test_preview_title_is_plain_text(app, article):
    panel = PreviewPanel()
    panel.set_article(article)
    assert panel.title.text() == article.display_title
    assert panel.title.textFormat() == Qt.PlainText


def test_graph_node_is_plain_text(app, article):
    win = GraphWindow([article], [Cluster(0, "G", [], [article])], lambda _a: "G")
    win.kind.setCurrentIndex(win.kind.findData(KEYWORDS))
    (key,) = win.graph.nodes
    win._show_node(key)
    assert "<img" in win.node_title.text()
    assert win.node_title.textFormat() == win.node_info.textFormat() == Qt.PlainText
    assert_inert(win.canvas.items_by_key[key].toolTip())


def test_search_snippet_tooltip_is_inert(app, article):
    panel = SearchResultsPanel(lambda _a: "G")
    panel.show_results("clima", SearchIndex([article]).search("clima"), ["clima"])
    assert_inert(panel.tree.topLevelItem(0).child(0).toolTip(0))


def test_table_tooltip_is_inert(app, article):
    article.note = f"nota {IMG}"
    model = ArticleTableModel([article])
    assert_inert(model.data(model.index(0, 0), Qt.ToolTipRole))


def test_ordinary_tooltip_is_unchanged(app):
    assert plain_tooltip("a.pdf\nTermos: x, y") == "a.pdf\nTermos: x, y"


@pytest.mark.parametrize("doi", [r"10.1234/x},note={\input{/etc/passwd}},z={y", "10.1234/x}", "10.1234/{x"])
def test_bibtex_doi_cannot_add_fields(doi):
    bib = metadata_to_bibtex(Metadata(title="T", doi=doi, url=f"https://doi.org/{doi}"), "k")
    assert re.findall(r"^  (\w+) = ", bib, re.M) == ["title", "doi", "url"]
    assert "\\" not in bib and bib.count("{") == bib.count("}") == 4


def test_bibtex_file_name_with_loose_braces_is_left_out(tmp_path):
    meta = Metadata(title="T")
    assert "file = " not in metadata_to_bibtex(meta, "k", tmp_path / "a},note={b.pdf")
    assert "file = " in metadata_to_bibtex(meta, "k", tmp_path / "a {b}.pdf")


def test_markdown_has_no_active_html(article):
    article.metadata.abstract = f"Resumo p < 0,05 ![x](//servidor.example/y.png) {IMG}"
    md = article_to_markdown(article, "G").split("\n---\n", 1)[1]  # sem o cabeçalho YAML
    assert not re.search(r"(?<!\\)<img", md) and "![" not in md
    assert r"\<img" in md.split("<!-- p. 1 -->")[1]  # também no texto integral
    assert "p < 0,05" in md and "<!-- p. 1 -->" in md


def test_packaging_fetch_checks_sha256(tmp_path):
    from fetch import fetch
    src = tmp_path / "origem.bin"
    src.write_bytes(b"modelo")
    good, target = hashlib.sha256(b"modelo").hexdigest(), tmp_path / "destino.bin"
    assert not fetch(src.as_uri(), target, "0" * 64)
    assert not target.exists() and not target.with_suffix(".part").exists()
    assert fetch(src.as_uri(), target, good) and target.read_bytes() == b"modelo"
