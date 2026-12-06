"""Teste de fumo da interface (corre sem ecrã, com a plataforma offscreen do Qt)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from organizador.gui.main_window import MainWindow, ThemePanel  # noqa: E402
from organizador.pipeline import analyse_folder  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_main_window_flow(app, pdf_folder: Path):
    win = MainWindow()
    win.show()
    articles, clusters = analyse_folder(pdf_folder, online=False)
    win.folder = pdf_folder
    win._on_finished(articles, clusters)
    assert win.tabs.count() == len(clusters) == win.groups.count()

    panel: ThemePanel = win.tabs.widget(0)
    panel.table.selectRow(0)
    assert win.preview.article is not None
    assert win.preview.doc is not None
    assert not win.preview.view.label.pixmap().isNull()  # página desenhada

    # Editar metadados atualiza a tabela.
    win.preview.f_title.setText("Título corrigido")
    win.preview.save_metadata()
    assert "Título corrigido" in [panel.model.data(panel.model.index(r, 0)) for r in range(panel.model.rowCount())]

    # Filtro
    panel.set_filter("xyz-nada")
    assert panel.proxy.rowCount() == 0
    panel.set_filter("")

    # Destacar para uma janela própria e voltar a juntar.
    n = win.tabs.count()
    win.detach(panel)
    assert win.tabs.count() == n - 1 and panel in win.windows
    win.windows[panel].close()
    assert win.tabs.count() == n and win.tabs.widget(0) is panel
    win.close()


def test_metadata_edits_persist(app, pdf_folder: Path, tmp_path: Path):
    from organizador.store import LocalStore

    store = LocalStore(tmp_path / "dados")
    win = MainWindow(store=store)
    win._on_finished(*analyse_folder(pdf_folder, online=False, store=store))
    panel: ThemePanel = win.tabs.widget(0)
    panel.table.selectRow(0)
    art = win.preview.article
    auto_title = art.metadata.title
    win.preview.f_title.setText("Corrigido à mão")
    win.preview.save_metadata()
    assert LocalStore(tmp_path / "dados").get_edit(art.key).title == "Corrigido à mão"
    assert win.preview.reset_btn.isEnabled()

    # Nova sessão: a correção volta a aparecer.
    articles, clusters = analyse_folder(pdf_folder, online=False, store=LocalStore(tmp_path / "dados"))
    assert any(a.metadata.title == "Corrigido à mão" for a in articles)

    win.preview.reset_metadata(confirm=False)
    assert art.metadata.title == auto_title
    assert LocalStore(tmp_path / "dados").get_edit(art.key) is None
    win.close()
