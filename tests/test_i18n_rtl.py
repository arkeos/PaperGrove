"""Chinês e árabe: textos, janela da direita para a esquerda e o que não pode mudar por causa dela."""

from __future__ import annotations

from pathlib import Path

import pytest

from organizador import i18n

QtWidgets = pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import QPoint, Qt  # noqa: E402

CONTROLS = "\u2066\u2067\u2068\u2069\u200e\u200f"


@pytest.fixture
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def language(app, request):
    i18n.set_language(request.param)
    app.setLayoutDirection(Qt.RightToLeft if i18n.is_rtl() else Qt.LeftToRight)
    yield request.param
    i18n.set_language("pt")
    app.setLayoutDirection(Qt.LeftToRight)


arabic = pytest.mark.parametrize("language", ["ar"], indirect=True)


def _window(folder: Path, tmp_path: Path):
    from organizador.gui.main_window import MainWindow
    from organizador.pipeline import analyse_folder
    from organizador.store import LocalStore

    store = LocalStore(tmp_path / "d")
    win = MainWindow(store=store)
    win._on_finished(*analyse_folder(folder, online=False, store=store))
    win.resize(1400, 800)
    win.show()
    QtWidgets.QApplication.processEvents()
    return win


@pytest.mark.parametrize("language, open_text", [("zh", "📂  打开文件夹…"), ("ar", "📂  فتح مجلد…")],
                         indirect=["language"])
def test_main_window(language, open_text, pdf_folder: Path, tmp_path: Path):
    win = _window(pdf_folder, tmp_path)
    assert win.open_act.text() == open_text
    assert win.lang_combo.currentData() == language
    groups = win.groups.mapTo(win, QPoint(0, 0)).x()
    preview = win.preview.mapTo(win, QPoint(0, 0)).x()
    assert (groups > preview) == (language == "ar")  # em árabe, os grupos ficam à direita
    win.close()


@arabic
def test_selecting_a_row_from_code_works_mirrored(language, pdf_folder: Path, tmp_path: Path):
    from organizador.gui.bidi import select_row
    win = _window(pdf_folder, tmp_path)
    panel = win.panels[0]
    select_row(panel.table, 1)
    assert len(panel.selected_articles()) == 1
    assert win.preview.article is panel.selected_articles()[0]
    win.close()


@arabic
def test_direction_marks_stay_on_the_screen(language, pdf_folder: Path, tmp_path: Path):
    """Os controlos de direção não podem ir parar a ficheiros, nomes de grupos ou exportações."""
    from organizador.formats import write_per_group
    win = _window(pdf_folder, tmp_path)
    for c in win.clusters:
        assert not set(c.label) & set(CONTROLS)
    out = tmp_path / "ris"
    for path, _ in write_per_group(win.clusters, out, "ris"):
        assert not set(path.name + path.read_text(encoding="utf-8")) & set(CONTROLS)
    model = win.panels[0].model
    assert not set(model.data(model.index(0, 0))) & set(CONTROLS)
    for key in ("linha temporal.csv", "linha temporal.png", "artigos", "selecao", "pesquisa", "Grupo {n}"):
        assert not set(i18n.AR[key]) & set(CONTROLS), key
    win.close()


@arabic
def test_foreign_text_is_isolated_but_numbers_are_not(language):
    assert "\u2068climate\u2069" in i18n.tr("Procura: {terms}", terms="climate")
    assert i18n.tr("Grupo {n}", n=3) == "المجموعة 3"
    i18n.set_language("en")
    assert i18n.isolate("x") == i18n.ltr("x") == i18n.heading("x") == "x"


@arabic
def test_table_columns_are_mirrored_in_help(app, language):
    from organizador.gui.bidi import set_page
    view = QtWidgets.QTextBrowser()
    set_page(view, "<table><tr><th>A</th><td>B</td></tr></table>")
    text = view.toPlainText()
    assert text.index("B") < text.index("A")


def test_stylesheet_swaps_sides():
    from organizador.gui.style import STYLESHEET, stylesheet
    assert stylesheet() == STYLESHEET
    assert "padding-right: 18px" in STYLESHEET and "padding-left: 18px" in stylesheet(rtl=True)
