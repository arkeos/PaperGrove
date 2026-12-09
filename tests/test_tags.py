"""0.13.0: etiquetas por artigo (guardadas, no RIS, no .md e no filtro)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from organizador.markdown import article_to_markdown
from organizador.models import Article, Metadata
from organizador.pipeline import analyse_folder
from organizador.ris import articles_to_ris
from organizador.store import LocalStore, parse_tags


def test_parse_tags():
    assert parse_tags(" método; Revisão , #cap. 2,,método ") == ["método", "Revisão", "cap. 2"]
    assert parse_tags("") == []


def test_tags_persist_and_export(pdf_folder: Path, tmp_path: Path):
    store = LocalStore(tmp_path / "dados")
    articles, _ = analyse_folder(pdf_folder, online=False, store=store)
    art = next(a for a in articles if a.path.name == "ml_0.pdf")
    other = next(a for a in articles if a.path.name == "clima_0.pdf")
    assert store.save_tags(art.key, ["a ler", "Capítulo 2", "a LER"], art.path)
    assert store.save_tags(other.key, ["capítulo 2"], other.path)
    assert LocalStore(tmp_path / "dados").known_tags() == ["Capítulo 2", "a ler"]

    articles, _ = analyse_folder(pdf_folder, online=False, store=LocalStore(tmp_path / "dados"))
    art = next(a for a in articles if a.path.name == "ml_0.pdf")
    assert art.tags == ["a ler", "Capítulo 2"]
    art.note = "Rever a secção 4."
    ris = articles_to_ris([art])
    assert "KW  - a ler" in ris and "KW  - Capítulo 2" in ris and "N1  - Rever a secção 4." in ris
    md = article_to_markdown(art, full_text=False)
    assert 'tags:\n  - "a ler"' in md and "a ler, Capítulo 2" in md

    assert store.save_tags(art.key, [])
    assert LocalStore(tmp_path / "dados").get_tags(art.key) == []


def test_tag_equal_to_keyword_is_not_repeated():
    art = Article(path=Path("x.pdf"), metadata=Metadata(title="T", keywords=["Climate"]), tags=["climate", "tese"])
    kws = [l for l in articles_to_ris([art], attach_pdf=False).split("\r\n") if l.startswith("KW")]
    assert kws == ["KW  - Climate", "KW  - tese"]


QtWidgets = pytest.importorskip("PySide6.QtWidgets")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_tags_in_window(app, pdf_folder: Path, tmp_path: Path):
    from organizador.gui.main_window import MainWindow

    store = LocalStore(tmp_path / "dados")
    win = MainWindow(store=store)
    win._on_finished(*analyse_folder(pdf_folder, online=False, store=store))
    assert win.tag_list.isHidden()
    panel = win.panels[0]
    panel.table.selectRow(0)
    art = win.preview.article

    # No separador de notas: escrever etiquetas e guardar.
    win.preview.tags_edit.setText("metodologia, a ler")
    assert win.preview.save_tags()
    assert store.get_tags(art.key) == ["metodologia", "a ler"]
    assert "🏷" in win.preview.tabs.tabText(2)
    assert win.tag_list.count() == 2 and not win.tag_list.isHidden()
    assert "metodologia" in panel.model.data(panel.model.index(panel.model.articles.index(art), 0))

    # Etiquetar vários de uma vez (todos os do grupo).
    n = win.tag_articles(panel.cluster.all_articles, ["capítulo 3"])
    assert n == len(panel.cluster.all_articles)
    assert all("capítulo 3" in a.tags for a in panel.cluster.all_articles)
    assert win.preview.tags_edit.text() == "metodologia, a ler, capítulo 3"

    # A etiqueta usada noutro artigo aparece como sugestão clicável.
    other = next(a for a in panel.cluster.all_articles if a is not art)
    win.select_article(other)
    assert "metodologia" in win.preview.known_tags_lbl.text()
    win.preview.add_tag("metodologia")
    assert other.tags == ["capítulo 3", "metodologia"]

    # Clicar numa etiqueta filtra as tabelas (#etiqueta); outra vez, limpa.
    item = next(win.tag_list.item(i) for i in range(win.tag_list.count())
                if win.tag_list.item(i).data(0x0100) == "a ler")
    win._on_tag_clicked(item)
    assert win.search.text() == "#a ler"
    assert sum(p.proxy.rowCount() for p in win.panels) == 1
    win._on_tag_clicked(item)
    assert win.search.text() == ""

    # Tirar etiquetas.
    win.tag_articles(panel.cluster.all_articles, ["capítulo 3"], remove=True)
    assert not any("capítulo 3" in a.tags for a in win.articles)
    win.close()
