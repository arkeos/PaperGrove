"""0.21.0: problemas encontrados na segunda revisão UX/UI."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

import requests  # noqa: E402
from PySide6.QtCore import QEvent, QPoint, QPointF, QSettings, Qt  # noqa: E402
from PySide6.QtGui import QAccessible, QColor, QPalette, QWheelEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from organizador import crossref  # noqa: E402
from organizador.gui import main_window as mw  # noqa: E402
from organizador.gui.main_window import MainWindow  # noqa: E402
from organizador.gui.style import STYLESHEET  # noqa: E402
from organizador.pipeline import analyse_folder, complete_references  # noqa: E402
from organizador.store import LocalStore  # noqa: E402
from test_ux_fixes import app, real_look, settings, wait_until, win  # noqa: E402,F401


class Offline:
    """Sessão HTTP sem rede."""

    def __init__(self):
        self.headers = {}

    def get(self, *_a, **_k):
        raise requests.ConnectionError


@pytest.fixture
def asked(monkeypatch):
    """Regista as caixas de diálogo em vez de as abrir (bloqueavam o teste)."""
    seen: list[str] = []
    for name in ("information", "warning", "question"):
        monkeypatch.setattr(QtWidgets.QMessageBox, name,
                            lambda _p, _t, text, *a, **k: seen.append(text) or QtWidgets.QMessageBox.No)
    return seen


def by_name(win, name: str):
    return next(a for a in win.articles if a.path.name == name)


def group_with(clusters, name: str):
    return next(c for c in clusters if any(a.path.name == name for a in c.articles))


# ------------------------------------------------------------ teclado
def test_tab_goes_through_the_whole_window(app, real_look, win):
    win.resize(1280, 800)
    app.processEvents()
    assert win.search.isVisible()
    win.activateWindow()
    win.panels[0].table.selectRow(0)
    win.search.setFocus()
    seen = []
    for _ in range(60):
        QTest.keyClick(app.focusWidget(), Qt.Key_Tab)
        seen.append(app.focusWidget())
        if seen[-1] is win.search:
            break
    assert seen[-1] is win.search, "o Tab ficou preso"
    panel, pv = win.panels[0], win.preview
    order = [seen.index(w) for w in (win.groups, panel.selection_btn, panel.table, pv.open_btn)]
    assert order == sorted(order)


def test_tab_leaves_the_text_boxes(win):
    pv = win.preview
    assert all(w.tabChangesFocus() for w in (pv.f_authors, pv.f_abstract, pv.note_edit))


def test_ctrl_f_and_names_for_screen_readers(win):
    win.focus_search()
    pv = win.preview
    for w in (win.groups, win.tag_list, win.search, win.k_spin, win.panels[0].table, pv.view, pv.note_edit,
              pv.f_volume, pv.f_issue, pv.f_pages, pv.page_box, pv.tags_edit):
        assert QAccessible.queryAccessibleInterface(w).text(QAccessible.Text.Name), w


# ------------------------------------------------------------ aspeto
def test_lists_do_not_take_dark_rows_from_the_system(app, win):
    before, sheet = app.palette(), app.styleSheet()
    dark = QPalette(QColor("#323232"))
    dark.setColor(QPalette.AlternateBase, QColor("#202020"))
    try:
        app.setPalette(dark)
        app.setStyleSheet(STYLESHEET)
        tree = QtWidgets.QTreeWidget()
        tree.setAlternatingRowColors(True)
        for i in range(4):
            tree.addTopLevelItem(QtWidgets.QTreeWidgetItem([""]))
        tree.resize(300, 200)
        tree.show()
        app.processEvents()
        image = tree.viewport().grab().toImage()
        for i in range(4):
            y = tree.visualItemRect(tree.topLevelItem(i)).center().y()
            assert image.pixelColor(200, y).lightness() > 200
        tree.close()
    finally:
        app.setStyleSheet(sheet)
        app.setPalette(before)


def test_closing_a_theme_window_does_not_overlap_groups(app, win):
    first, second = win.panels[:2]
    win.detach(first)
    app.processEvents()
    win.windows[first].close()
    app.processEvents()
    assert win.tabs.currentWidget() is second and not first.isVisible()
    win.groups.setCurrentRow(0)
    assert first.isVisible() and not second.isVisible()


def test_title_is_in_the_tooltip_and_empty_journal_column_is_hidden(win):
    panel = win.panels[0]
    art = panel.model.articles[0]
    assert art.display_title in panel.model.data(panel.model.index(0, 0), Qt.ToolTipRole)
    assert panel.table.isColumnHidden(3)
    art.metadata.journal = "Finisterra"
    win._on_metadata_changed(art)
    assert not panel.table.isColumnHidden(3)


# ------------------------------------------------------------ mudar de grupo
def test_move_is_kept_after_a_new_analysis(app, win, tmp_path: Path, pdf_folder: Path):
    art = by_name(win, "ml_0.pdf")
    origin, target = group_with(win.clusters, "ml_0.pdf"), group_with(win.clusters, "clima_1.pdf")
    assert win.move_to_group([art], target) == 1
    assert art in target.articles and art not in origin.articles and win.group_of(art) == target.label
    panel = win.panels[win.clusters.index(target)]
    assert "⇄" in panel.symbols_lbl.text()

    store = LocalStore(tmp_path / "dados")
    _, clusters = analyse_folder(pdf_folder, online=False, store=store)
    assert group_with(clusters, "ml_0.pdf") is group_with(clusters, "clima_1.pdf")

    assert win.move_to_group([art], None) == 1
    assert art in origin.articles and art.auto_cluster is None
    _, clusters = analyse_folder(pdf_folder, online=False, store=LocalStore(tmp_path / "dados"))
    assert group_with(clusters, "ml_0.pdf") is group_with(clusters, "ml_1.pdf")


def test_moving_a_whole_group_removes_it_and_can_be_undone(win):
    origin, target = group_with(win.clusters, "ml_0.pdf"), group_with(win.clusters, "clima_1.pdf")
    arts, n = list(origin.articles), len(win.clusters)
    win.move_to_group(arts, target)
    assert len(win.clusters) == len(win.panels) == win.groups.count() == n - 1
    assert [c.id for c in win.clusters] == list(range(n - 1))
    assert all(win.group_of(a) == target.label for a in arts)
    win.move_to_group(arts, None)
    assert len(win.clusters) == len(win.panels) == n
    assert {a.path.name for a in group_with(win.clusters, "ml_0.pdf").articles} == {a.path.name for a in arts}


def test_selection_menu(win):
    panel = win.panels[0]
    panel.table.clearSelection()
    panel.refresh_selection_menu()
    assert not any(a.isEnabled() for a in (panel.tag_act, panel.unmove_act, panel.review_act))
    panel.table.selectRow(0)
    panel.refresh_selection_menu()
    names = [a.text() for a in panel.move_menu.actions()]
    assert names == [c.label for c in win.clusters if c is not panel.cluster and c.label != "Por ler"]
    assert panel.review_act.isEnabled() and not panel.unmove_act.isEnabled()
    panel.move_menu.actions()[0].trigger()
    assert win.clusters[1].articles[-1].auto_cluster is not None


# ------------------------------------------------------------ revisto
def test_mark_as_reviewed(win, tmp_path: Path, pdf_folder: Path):
    panel, pv = win.panels[0], win.preview
    panel.table.selectRow(0)
    art = pv.article
    assert pv.save_btn.text() == "Marcar como revisto"
    pv.f_year.setText("1999")
    assert pv.save_btn.text() == "Guardar correções"
    pv.reset_metadata()
    pv.save_btn.click()
    assert art.metadata.source == "revisto" and not pv.save_btn.isEnabled() and pv.reset_btn.isEnabled()
    row = panel.model.articles.index(art)
    assert panel.model.data(panel.model.index(row, 4)) == "revisto ✓"
    again, _ = analyse_folder(pdf_folder, online=False, store=LocalStore(tmp_path / "dados"))
    assert next(a for a in again if a.path == art.path).metadata.source == "revisto"
    pv.reset_metadata()
    assert art.metadata.source == "heurística"


# ------------------------------------------------------------ CrossRef
def test_offline_analysis_is_announced(app, win, monkeypatch):
    client = crossref.CrossRefClient(None, session=Offline())
    monkeypatch.setattr(mw, "default_client", lambda: client)
    win.online_cb.setChecked(True)
    win.start_analysis()
    wait_until(lambda: win.thread is None)
    assert not win.offline_banner.isHidden() and "12 artigos" in win.offline_lbl.text()
    win.online_cb.setChecked(False)
    win.start_analysis()
    wait_until(lambda: win.thread is None)
    assert win.offline_banner.isHidden()


def test_unreached_articles_are_not_reported_as_unknown(win):
    report = complete_references(win.articles, crossref.CrossRefClient(None, session=Offline()))
    assert report.unreached == 12 and report.not_found == 0
    msg = win._on_completed(report, show=False)
    assert "12 artigos não foram consultados" in msg and "não foram encontrados" not in msg


def test_completion_can_be_cancelled(win):
    report = complete_references(win.articles, crossref.CrossRefClient(None, session=Offline()),
                                 cancelled=lambda: True)
    assert report.cancelled
    assert win._on_completed(report, show=False).startswith("Cancelado antes do fim.")


def test_completion_asks_first_when_online_is_off(win, asked):
    assert not win.online_cb.isChecked()
    assert win.ask_complete() is False and "modo online está desligado" in asked[0]


def test_retry_asks_first_when_online_is_off(win, asked):
    win._show_offline(True)
    assert not win.online_cb.isChecked()
    win.retry_btn.click()
    assert len(asked) == 1 and "modo online está desligado" in asked[0]
    assert win.thread is None  # nada foi enviado


# ------------------------------------------------------------ pré-visualização
def make_long_pdf(path: Path, pages: int = 4) -> None:
    import pymupdf
    doc = pymupdf.open()
    for i in range(pages):
        doc.new_page().insert_text((72, 72), f"page {i + 1}")
    doc.save(path)


def wheel(view, dy: int) -> None:
    event = QWheelEvent(QPointF(5, 5), view.mapToGlobal(QPointF(5, 5)), QPoint(), QPoint(0, dy), Qt.NoButton,
                        Qt.NoModifier, Qt.NoScrollPhase, False)
    QtWidgets.QApplication.sendEvent(view.viewport(), event)


def test_pages_by_number_wheel_and_keys(app, win, tmp_path: Path):
    from organizador.extract import extract_article
    make_long_pdf(tmp_path / "longo.pdf")
    pv = win.preview
    pv.set_article(extract_article(tmp_path / "longo.pdf"))
    app.processEvents()
    assert pv.page_box.text() == "Página 1 de 4"
    pv.page_box.setValue(3)
    assert pv.page_no == 2 and pv.page_box.text() == "Página 3 de 4"
    bar = pv.view.verticalScrollBar()
    bar.setValue(bar.maximum())
    wheel(pv.view, -120)
    assert pv.page_no == 3 and bar.value() == bar.minimum()
    wheel(pv.view, 120)  # logo a seguir: é o mesmo gesto
    assert pv.page_no == 3
    pv.view.TURN_PAUSE = 0
    QTest.keyClick(pv.view, Qt.Key_PageUp)
    assert pv.page_no == 2 and bar.value() == bar.maximum()


def test_unreadable_pdf_shows_no_pages_and_a_clear_reason(win):
    pv = win.preview
    win.panels[0].table.selectRow(0)
    pv.set_article(by_name(win, "broken.pdf"))
    assert pv.page_box.text() == "–"
    assert not any(b.isEnabled() for b in (pv.prev_btn, pv.next_btn, pv.zoom_in, pv.zoom_out, pv.md_btn, pv.page_box))
    assert "danificado" in pv.view.label.text() and "Failed" not in pv.view.label.text()
    panel = win.panels[-1]
    assert panel.cluster.label == "Por ler" and panel.model.data(panel.model.index(0, 4)) == "danificado"


# ------------------------------------------------------------ outros
def test_empty_folder_is_explained_in_the_middle(app, win, tmp_path: Path):
    (tmp_path / "vazia").mkdir()
    win.open_folder(tmp_path / "vazia")
    wait_until(lambda: win.thread is None)
    assert "vazia" in win.empty_folder_lbl.text() and win.empty_folder_lbl.isVisible()


def test_language_hint_when_restart_is_refused(app, real_look, win, asked):
    win.resize(1280, 800)
    assert win.lang_hint.isHidden()
    win.lang_combo.setCurrentIndex(win.lang_combo.findData("fr"))
    app.processEvents()
    assert win.lang_hint.text().startswith("Change au redémarrage") and not win.lang_hint.isHidden()
    win.lang_combo.setCurrentIndex(win.lang_combo.findData("pt"))
    app.processEvents()
    assert win.lang_hint.isHidden()


def test_help_covers_symbols_and_shortcuts(app):
    from organizador.gui.help import HelpDialog
    dialog = HelpDialog()
    text = dialog.view.toPlainText()
    assert all(t in text for t in ("⧉", "⇄", "Ctrl+F", "PgUp", "CrossRef"))


def test_graph_names_do_not_overlap(app):
    from organizador.gui.graph_view import GraphCanvas
    from organizador.graphs import KEYWORDS, build_graph, layout
    from organizador.models import Article, Metadata
    arts = [Article(Path(f"{i}.pdf"), cluster=0, metadata=Metadata(
        title=str(i), keywords=[f"palavra comprida {chr(97 + (i * j) % 26)}" for j in range(1, 6)])) for i in range(60)]
    graph = build_graph(KEYWORDS, arts, False)
    canvas = GraphCanvas()
    canvas.resize(500, 400)
    canvas.show()
    canvas.show_graph(graph, layout(graph))
    app.processEvents()
    shown = [i.label for i in canvas.items_by_key.values() if i.label.isVisible()]
    rects = [l.boundingRect().translated(canvas.viewportTransform().map(l.pos())) for l in shown]
    assert len(shown) >= 5
    assert not any(a.intersects(b) for i, a in enumerate(rects) for b in rects[i + 1:])

    small = canvas.transform().m11()
    canvas.resize(1000, 800)
    app.processEvents()
    assert canvas.transform().m11() > 1.5 * small  # o grafo cresce com a janela
    canvas.close()
