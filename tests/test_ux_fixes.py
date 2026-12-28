"""0.17.0 e 0.18.0: problemas encontrados na revisão UX/UI."""

from __future__ import annotations

import os
import threading
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import QEventLoop, QSettings, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QFont, QFontDatabase, QFontInfo  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from organizador import i18n  # noqa: E402
from organizador.gui import main_window as mw  # noqa: E402
from organizador.gui.main_window import MainWindow  # noqa: E402
from organizador.gui.style import STYLESHEET  # noqa: E402
from organizador.models import Metadata  # noqa: E402
from organizador.pipeline import CompletionReport, analyse_folder  # noqa: E402
from organizador.store import LocalStore  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def settings():
    """Repõe as preferências que a janela grava."""
    s = QSettings("OrganizadorArtigos", "OrganizadorArtigos")
    before = {k: s.value(k) for k in s.allKeys()}
    yield s
    s.clear()
    for k, v in before.items():
        s.setValue(k, v)


@pytest.fixture
def win(app, settings, pdf_folder: Path, tmp_path: Path):
    settings.setValue("method", "classic")
    store = LocalStore(tmp_path / "dados")
    w = MainWindow(store=store)
    w.online_cb.setChecked(False)
    w.folder = pdf_folder
    w._on_finished(*analyse_folder(pdf_folder, online=False, store=store))
    w.show()
    app.processEvents()
    yield w
    w.close()


def wait_until(condition, ms: int = 20000) -> None:
    loop = QEventLoop()
    poll = QTimer(interval=10, timeout=lambda: condition() and loop.quit())
    poll.start()
    QTimer.singleShot(ms, loop.quit)
    if not condition():
        loop.exec()
    assert condition()


# ------------------------------------------------------------ 1. correções guardadas sozinhas
def test_edits_are_saved_when_switching_article(app, win, tmp_path: Path):
    panel = win.panels[0]
    panel.table.selectRow(0)
    art = win.preview.article
    win.preview.f_title.setText("Zzz corrigido")  # passa para o fim da tabela ordenada
    assert win.preview.has_edits() and win.preview.meta_status.text()
    panel.table.selectRow(1)
    clicked = win.preview.article
    assert clicked is not art
    assert LocalStore(tmp_path / "dados").get_edit(art.key).title == "Zzz corrigido"
    app.processEvents()
    assert panel.selected_articles() == [clicked]  # a tabela reordenou-se sem trocar a seleção
    assert not win.preview.has_edits()


def test_edits_are_saved_on_close_and_before_export(win, tmp_path: Path):
    win.panels[0].table.selectRow(0)
    art = win.preview.article
    win.preview.f_title.setText("Antes de exportar")
    win._export([art], "x", target=tmp_path / "x.ris")
    assert "Antes de exportar" in (tmp_path / "x.ris").read_text(encoding="utf-8")
    win.preview.f_year.setText("1998")
    win.close()
    assert LocalStore(tmp_path / "dados").get_edit(art.key).year == "1998"


def test_looking_at_articles_does_not_create_corrections(win):
    for panel in win.panels:
        for row in range(panel.proxy.rowCount()):
            panel.table.selectRow(row)
    win.preview.set_article(None)
    assert not any(a.metadata.source == "manual" for a in win.articles)


def test_draft_survives_crossref_completion(win):
    win.panels[0].table.selectRow(0)
    art = win.preview.article
    win.preview.f_title.setText("O meu título")
    art.metadata.journal = "Finisterra"  # preenchido pelo CrossRef enquanto se escrevia
    win._on_completed(CompletionReport(updated=[art]), show=False)
    assert art.metadata.title == "O meu título" and art.metadata.journal == "Finisterra"


def test_reset_undoes_unsaved_changes_first(win):
    win.panels[0].table.selectRow(0)
    pv, art = win.preview, win.preview.article
    title = art.metadata.title
    pv.apply_lookup(art, Metadata(title="Outro", publisher="Editora", source="crossref"))
    assert pv.has_edits() and pv.reset_btn.isEnabled()
    pv.reset_metadata()
    assert pv.f_title.text() == title and not pv.has_edits()
    pv.set_article(None)
    assert art.metadata.source != "manual"


# ------------------------------------------------------------ 2. botões sempre à vista
@pytest.fixture
def real_look(app):
    """O estilo com que a aplicação arranca (app.py). O nativo do Windows tem outras medidas."""
    before, font = app.style().objectName(), app.font()
    # Sem ecrã, o Qt no Windows não encontra tipos de letra e mede quadrados largos: carrega-se o da app.
    fonts = Path(os.environ.get("WINDIR", "")) / "Fonts"
    if os.name == "nt":
        ids = [QFontDatabase.addApplicationFont(str(fonts / f)) for f in ("segoeui.ttf", "seguisb.ttf")]
        assert ids[0] >= 0
        app.setFont(QFont(QFontDatabase.applicationFontFamilies(ids[0])[0], 9))
    elif "Ubuntu" in QFontDatabase.families():
        # O tipo de letra do ambiente de trabalho do Ubuntu; um servidor só tem o DejaVu, bem mais largo.
        app.setFont(QFont("Ubuntu"))
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)
    yield
    app.setStyleSheet("")
    app.setStyle(before)
    app.setFont(font)


@pytest.fixture(params=["pt", "en", "fr"])
def each_language(request):
    i18n.set_language(request.param)
    yield request.param
    i18n.set_language("pt")


def test_metadata_buttons_visible_on_a_laptop(app, real_look, each_language, win):
    win.resize(1280, 640)
    win.panels[0].table.selectRow(0)
    win.preview.tabs.setCurrentIndex(1)
    app.processEvents()
    font = QFontInfo(win.font())
    parts = {"grupos": win.groups, "tema": win.panels[0], "pré-visualização": win.preview,
             "formulário": win.preview.meta_scroll.widget()}
    assert win.width() <= 1280, (font.family(), font.pointSizeF(), win.logicalDpiX(),
                                 {k: w.minimumSizeHint().width() for k, w in parts.items()})
    assert win.search.isVisible() and win.search.width() >= 120  # não saiu da barra
    pv = win.preview
    for b in (pv.save_btn, pv.reset_btn, pv.ris_btn):
        assert b.visibleRegion().boundingRect().size() == b.size()
    # O formulário não passa para lá da margem direita.
    assert pv.meta_scroll.widget().width() <= pv.meta_scroll.viewport().width()


def test_graph_window_fits_a_laptop(app, real_look, each_language, win):
    from organizador.gui.graph_view import GraphWindow
    w = GraphWindow(win.articles, win.clusters, lambda a: None)
    w.show()
    for i in range(w.kind.count()):
        w.kind.setCurrentIndex(i)
        app.processEvents()
        assert w.minimumSizeHint().width() <= 1280, w.kind.currentText()
    w.close()


# ------------------------------------------------------------ 3. análise: progresso, cancelar, opções
def test_cancel_keeps_folder_method_and_articles(win, monkeypatch, tmp_path: Path):
    started, go = threading.Event(), threading.Event()

    def slow(folder, progress=None, **_):
        started.set()
        go.wait(10)
        progress(1, 2, "a ler")
        raise AssertionError("devia ter sido cancelada")

    monkeypatch.setattr(mw, "analyse_folder", slow)
    folder, articles, thread_done = win.folder, win.articles, lambda: win.thread is None
    other = tmp_path / "outra"
    other.mkdir()
    win.open_folder(other)
    assert started.wait(10)
    assert win.pages.currentIndex() == 1 and win.cancel_btn.isEnabled()
    for w in (win.method_combo, win.k_spin, win.online_cb, win.ocr_cb, win.search, win.folder_btn, win.dup_btn):
        assert not w.isEnabled()
    win.open_folder(tmp_path)  # ignorada: há uma análise a correr
    assert win.folder == other
    win.cancel_btn.click()
    go.set()
    wait_until(thread_done)
    assert win.folder == folder and win.articles is articles
    assert win.method_combo.currentData() == "classic"
    assert win.pages.currentIndex() == 0 and win.method_combo.isEnabled() and win.search.isEnabled()
    assert win.export_btn.isEnabled() and win.reload_act.isEnabled() and win.open_act.isEnabled()


def test_cancel_method_change_restores_the_selector(win, monkeypatch):
    go = threading.Event()
    monkeypatch.setattr(mw, "analyse_folder", lambda *a, progress=None, **k: (go.wait(10), progress(1, 2, ""))[0])
    win.method_combo.setCurrentIndex(win.method_combo.findData("topics"))
    assert win.thread is not None
    win.cancel_analysis()
    go.set()
    wait_until(lambda: win.thread is None)
    assert win.method_combo.currentData() == "classic" and win.settings.value("method") == "classic"


def test_failure_in_another_folder_keeps_the_current_one(win, monkeypatch, tmp_path: Path):
    monkeypatch.setattr(mw.QMessageBox, "critical", lambda *a: None)
    folder = win.folder
    win.folder = tmp_path / "x"
    win._on_failed("erro")
    assert win.folder == folder


# ------------------------------------------------------------ 4. filtro
def test_filter_ignores_accents_and_explains_empty_tables(app, win):
    art = win.panels[0].cluster.articles[0]
    art.metadata.title = "Região climática"
    win.search.setText("REGIAO climatica")
    panel, other = win.panels[0], win.panels[1]
    assert panel.visible_articles() == [art]
    total = len(panel.cluster.all_articles)
    assert f"1 de {total}" in win.groups.item(0).text() and f"1 de {total}" in win.tabs.tabText(0)
    assert panel.stack.currentIndex() == 0 and other.stack.currentIndex() == 1
    assert "«REGIAO climatica»" in other.empty_lbl.text() and "1 artigo noutro" in other.empty_lbl.text()
    other.clear_filter_requested.emit()
    assert win.search.text() == "" and other.stack.currentIndex() == 0
    assert " de " not in win.tabs.tabText(0).rsplit("(", 1)[1]


# ------------------------------------------------------------ 5. teclado
def test_tab_leaves_the_table_and_arrows_move(app, win):
    table = win.panels[0].table
    win.activateWindow()
    table.selectRow(0)
    table.setFocus()
    QTest.keyClick(table, Qt.Key_Down)
    assert table.currentIndex().row() == 1
    QTest.keyClick(table, Qt.Key_Tab)
    assert app.focusWidget() is not table
    bar = next(b for b in win.findChildren(QtWidgets.QToolBar) if win.graph_act in b.actions())
    for act in (win.open_act, win.reload_act, win.graph_act, win.timeline_act):
        assert bar.widgetForAction(act).focusPolicy() & Qt.TabFocus


def test_timeline_with_the_keyboard(win):
    for i, a in enumerate(win.articles):
        a.metadata.year = str(2010 + 3 * (i % 3))  # anos vazios pelo meio
    tw = win.show_timeline()
    years = []
    tw.chart.period_clicked.connect(lambda i: years.append(tw.timeline.periods[i].start))
    for key in (Qt.Key_Right, Qt.Key_Right, Qt.Key_End, Qt.Key_Right, Qt.Key_Left, Qt.Key_Home):
        QTest.keyClick(tw.chart, key)
    assert years == [2010, 2013, 2016, 2013, 2010]
    assert tw.article_list.count() > 0
    opened = []
    tw.article_requested.connect(opened.append)
    tw.article_list.itemActivated.emit(tw.article_list.item(0))
    assert opened == [tw.article_list.item(0).data(Qt.UserRole)]
    tw.close()


# ------------------------------------------------------------ 0.18.0: problemas menores
def test_changed_options_wait_for_reanalysis(win):
    assert not win.options_pending() and not win.reload_btn.property("pending")
    summary = win.statusBar().currentMessage()
    win.k_spin.setValue(4)
    assert win.reload_btn.property("pending") is True and "Reanalisar" in win.statusBar().currentMessage()
    win.k_spin.setValue(0)  # voltou ao que estava: nada por aplicar
    assert win.reload_btn.property("pending") is False and win.statusBar().currentMessage() == summary
    win.online_cb.setChecked(True)
    win._after_files_changed(structure_changed=True)  # PDF novo na pasta: não é uma análise
    assert win.options_pending()


def test_reanalysis_keeps_article_page_and_windows(win):
    import pymupdf
    panel = win.panels[1]
    art = panel.cluster.articles[0]
    doc = pymupdf.open(art.path)
    doc.new_page()
    data = doc.tobytes()
    doc.close()
    art.path.write_bytes(data)
    win.detach(win.panels[0])
    detached = {a.path for a in win.panels[0].cluster.articles}
    win.select_article(art)
    win.preview.go(1)
    win._on_finished(*analyse_folder(win.folder, online=False, store=win.store))
    assert win.preview.article.path == art.path and win.preview.article is not art
    assert win.preview.page_no == 1
    assert [{a.path for a in p.cluster.articles} for p in win.windows] == [detached]
    # Outra pasta: começa do princípio.
    win.folder = win.folder / "outra"
    win._on_finished(win.articles, win.clusters)
    assert not win.windows and win.preview.article is None


def test_search_results_and_groups_share_one_list(win):
    assert not win.tabs.tabBar().isVisible() and not win.results_btn.isVisible()
    win.groups.setCurrentRow(0)
    win.search_mode.setCurrentIndex(win.search_mode.findData("text"))
    win.search.setText("medieval")
    win.run_text_search()
    assert win.results_btn.isVisible() and win.results_btn.isChecked() and win.groups.currentRow() == -1
    win.groups.setCurrentRow(0)  # o grupo que estava aberto antes da pesquisa
    assert win.tabs.currentWidget() is win.panels[0] and not win.results_btn.isChecked()
    win.results_btn.click()
    assert win.tabs.currentWidget() is win.results_panel and win.results_btn.isChecked()
    win.results_btn.click()  # já lá está: continua marcado
    assert win.results_btn.isChecked()
    win.search_mode.setCurrentIndex(win.search_mode.findData("meta"))
    assert not win.results_btn.isVisible() and win.groups.currentRow() >= 0


def test_symbols_are_explained_only_when_used(win):
    panel = win.panels[0]
    assert panel.symbols_lbl.isHidden()
    art = panel.cluster.articles[0]
    win.preview.set_article(art)
    win.preview.note_edit.setPlainText("rever")
    win.preview.save_note()
    assert panel.symbols_lbl.text() == "✎ com nota" and not panel.symbols_lbl.isHidden()
    for b in (win.preview.prev_btn, win.preview.next_btn, win.preview.zoom_in, win.preview.zoom_out):
        assert b.accessibleName() and b.toolTip()


def test_welcome_offers_the_last_folder(app, settings, tmp_path: Path, monkeypatch):
    warned, opened = [], []
    monkeypatch.setattr(mw.QMessageBox, "warning", lambda *a: warned.append(a[-1]))
    settings.setValue("last_folder", str(tmp_path / "Tese"))
    w = MainWindow(store=LocalStore(tmp_path / "d"))
    monkeypatch.setattr(w, "open_folder", opened.append)
    assert "Tese" in w.last_btn.text()
    w.last_btn.click()
    assert warned and not opened  # a pasta já não existe
    (tmp_path / "Tese").mkdir()
    w.last_btn.click()
    assert opened == [tmp_path / "Tese"]
    w.close()


def test_timeline_names_do_not_overlap_and_groups_can_be_highlighted(win):
    from organizador.gui.timeline_view import SHARE, spread_labels
    out = spread_labels([(100, 0), (100, 1), (98, 2), (5, 3)], 15, 10, 100)
    ys = [y for _, y, _ in out]
    assert min(ys) >= 10 and max(ys) <= 100 and all(b - a >= 15 for a, b in zip(ys, ys[1:]))
    for i, a in enumerate(win.articles):
        a.metadata.year = str(2010 + i % 4)
    tw = win.show_timeline()
    tw.view.setCurrentIndex(tw.view.findData(SHARE))
    first = tw.chart.series[0]
    tw._toggle_emphasis(str(first))
    assert tw.chart.emphasis == first and "bold" in tw.legend.text()
    assert not tw.chart.to_image().isNull()
    tw._toggle_emphasis(str(first))
    assert tw.chart.emphasis is None
    tw.close()


def test_control_images_exist():
    from organizador.gui import style
    import re
    paths = re.findall(r'url\("([^"]+)"\)', style.STYLESHEET)
    assert len(set(paths)) == 3 and all(Path(p).is_file() for p in paths)


def test_graph_search_without_results_is_explained(win):
    gw = win.show_graphs()
    gw.find.setText("zzzz")
    gw._find_node()
    assert "«zzzz»" in gw.node_title.text()
    gw.close()
