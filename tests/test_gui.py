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


def test_rename_export_and_search(app, pdf_folder: Path, tmp_path: Path):
    from organizador.store import LocalStore

    store = LocalStore(tmp_path / "dados")
    win = MainWindow(store=store)
    win.folder = pdf_folder
    win._on_finished(*analyse_folder(pdf_folder, online=False, store=store))

    # Renomear
    panel: ThemePanel = win.panels[0]
    win.rename_group(panel, "  O meu   grupo ")
    assert panel.cluster.label == "O meu grupo" and panel.cluster.renamed
    assert win.tabs.tabText(win.tabs.indexOf(panel)).startswith("O meu grupo")
    assert "O meu grupo" in win.groups.item(0).text()
    _, clusters = analyse_folder(pdf_folder, online=False, store=LocalStore(tmp_path / "dados"))
    assert "O meu grupo" in [c.label for c in clusters]
    win.rename_group(panel, "")
    assert not panel.cluster.renamed

    # RIS por grupo
    written = win.export_per_group(tmp_path / "ris")
    assert written and all(p.exists() for p, _ in written)

    # Pesquisa no texto
    win.search_mode.setCurrentIndex(win.search_mode.findData("text"))
    win.search.setText("medieval")
    win.run_text_search()
    rp = win.results_panel
    assert rp is not None and win.tabs.currentWidget() is rp
    assert rp.tree.topLevelItemCount() >= 3
    first = rp.tree.topLevelItem(0)
    rp.tree.setCurrentItem(first.child(0))
    from organizador.gui.search_panel import ROLE
    assert win.preview.article is first.data(0, ROLE)[0]
    assert win.preview.page_no == first.child(0).data(0, ROLE)[1]
    assert win.preview.highlights == ["medieval"]
    assert not win.preview.view.label.pixmap().isNull()
    for p in win.panels:  # no modo «texto» as tabelas não são filtradas
        assert p.proxy.rowCount() == p.model.rowCount()

    # Exclusão e notas: um resultado na nota abre o separador «Notas».
    art = first.data(0, ROLE)[0]
    art.note = "rever a cronologia deste artigo"
    win.search.setText("cronologia -xyzabc")
    win.run_text_search()
    assert "xyzabc" in rp.syntax.text() and rp.export_btn.isEnabled()
    hit = rp.tree.topLevelItem(0)
    rp.tree.setCurrentItem(hit.child(0))
    assert win.preview.article is art and win.preview.tabs.currentIndex() == 2
    exported = []
    win._export = lambda arts, name: exported.append((arts, name))
    rp.export_btn.click()
    assert exported == [([art], "pesquisa")]
    win.search.setText("cronologia -rever")
    win.run_text_search()
    assert rp.tree.topLevelItemCount() == 0 and not rp.export_btn.isEnabled()

    win.search_mode.setCurrentIndex(win.search_mode.findData("meta"))
    assert win.results_panel is None
    win.close()


def test_grouping_method_selector(app, pdf_folder: Path, tmp_path: Path, monkeypatch):
    from organizador.clustering import METHODS
    from organizador.store import LocalStore

    monkeypatch.setattr("organizador.gui.main_window.semantic_unavailable_reason", lambda: "sem modelo")
    win = MainWindow(store=LocalStore(tmp_path / "d"))
    combo = win.method_combo
    assert [combo.itemData(i) for i in range(combo.count())] == list(METHODS)
    assert combo.currentData() == "classic"  # por omissão
    sem = combo.findData("semantic")
    assert not combo.model().item(sem).isEnabled()

    # Tópicos: um artigo que também pertence a outro grupo aparece lá marcado com ↪.
    articles, clusters = analyse_folder(pdf_folder, online=False, method="topics", store=win.store)
    extra = clusters[1].articles[0]
    clusters[0].secondary.append(extra)
    win._on_finished(articles, clusters)
    panel = win.panels[0]
    titles = [panel.model.data(panel.model.index(r, 0)) for r in range(panel.model.rowCount())]
    assert "↪ " + extra.display_title in titles
    assert "+ 1" in win.tabs.tabText(0)
    assert win.group_of(extra) == clusters[1].label  # o tema principal continua a ser o outro
    win.close()


def test_markdown_export_from_window(app, pdf_folder: Path, tmp_path: Path):
    from organizador.store import LocalStore

    store = LocalStore(tmp_path / "d")
    win = MainWindow(store=store)
    win._on_finished(*analyse_folder(pdf_folder, online=False, store=store))
    panel = win.panels[0]
    files = win.export_markdown(panel.cluster.all_articles, panel.cluster.label, folder=tmp_path / "md")
    assert len(files) == len(panel.cluster.articles)
    assert f'group: "{panel.cluster.label}"' in files[0].read_text(encoding="utf-8")
    result = win.export_markdown_per_group(folder=tmp_path / "md2")
    assert sum(n for _, n in result) == 12
    win.close()


def test_notes_and_duplicates_in_window(app, pdf_folder: Path, tmp_path: Path):
    import shutil
    from organizador.store import LocalStore

    shutil.copy(pdf_folder / "ml_1.pdf", pdf_folder / "ml_1 (copia).pdf")
    store = LocalStore(tmp_path / "dados")
    win = MainWindow(store=store)
    win.folder = pdf_folder
    win._on_finished(*analyse_folder(pdf_folder, online=False, store=store))
    assert win.dup_btn.isEnabled() and "(1)" in win.dup_btn.text()

    dlg = win.show_duplicates(modal=False)
    assert dlg.tree.topLevelItemCount() == 1 and dlg.tree.topLevelItem(0).childCount() == 2
    copy = dlg.tree.topLevelItem(0).child(0).data(0, 0x0100)  # Qt.UserRole
    dlg.article_requested.emit(copy)
    assert win.preview.article is copy
    dlg.close()

    # Nota pessoal: guardada no disco e marcada na tabela.
    win.preview.tabs.setCurrentIndex(2)
    win.preview.note_edit.setPlainText("Rever a metodologia")
    assert win.preview.save_note()
    assert store.get_note(copy.key) == "Rever a metodologia"
    assert win.preview.tabs.tabText(2).endswith("✎")
    panel = next(p for p in win.panels if any(a is copy for a in p.model.articles))
    titles = [panel.model.data(panel.model.index(r, 0)) for r in range(panel.model.rowCount())]
    assert any(t.startswith("⧉ ") and t.endswith("✎") for t in titles)
    win.close()


def test_update_available_shows_button(app, monkeypatch):
    from organizador import updater

    win = MainWindow()
    info = updater.UpdateInfo(version="9.9.9", notes="", download_url="https://example.org/s.exe", page_url="")
    win.updates.settings.setValue("updates/skip", "9.9.9")  # sem diálogo (ignorada pelo utilizador)
    win.updates._on_checked(info, "", False)
    assert not win.updates.status_btn.isHidden() and "9.9.9" in win.updates.status_btn.text()
    win.updates.settings.remove("updates/skip")
    win.close()
