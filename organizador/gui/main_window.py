"""Janela principal: grupos temáticos, tabelas de artigos e pré-visualização."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QSettings, QThread, Qt, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QTableView,
    QTabWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, __version__
from ..models import Article, Cluster
from ..ocr import find_tessdata, language_choices
from ..pipeline import analyse_folder, default_cache_dir
from ..ris import write_ris
from ..store import LocalStore
from .models import ArticleFilterModel, ArticleTableModel
from .preview import PreviewPanel


# --------------------------------------------------------------------- análise em 2.º plano
class AnalysisWorker(QObject):
    progress = Signal(int, int, str)
    finished = Signal(list, list)
    failed = Signal(str)

    def __init__(self, folder: Path, online: bool, n_clusters: int, store: LocalStore,
                 ocr_language: str | None):
        super().__init__()
        self.folder, self.online, self.n_clusters = folder, online, n_clusters
        self.store, self.ocr_language = store, ocr_language

    def run(self) -> None:
        try:
            articles, clusters = analyse_folder(
                self.folder, online=self.online, n_clusters=self.n_clusters,
                progress=lambda d, t, m: self.progress.emit(d, t, m),
                store=self.store, ocr_language=self.ocr_language)
            self.finished.emit(articles, clusters)
        except Exception as exc:
            self.failed.emit(str(exc))


# --------------------------------------------------------------------- painel de um tema
class ThemePanel(QWidget):
    article_selected = Signal(object)
    detach_requested = Signal(object)  # ThemePanel
    export_requested = Signal(list, str)  # artigos, nome sugerido

    def __init__(self, cluster: Cluster, parent=None):
        super().__init__(parent)
        self.cluster = cluster
        header = QLabel(cluster.label)
        header.setObjectName("panelTitle")
        terms = QLabel("Termos característicos: " + (", ".join(cluster.terms) or "—"))
        terms.setObjectName("hint")
        terms.setWordWrap(True)
        self.detach_btn = QPushButton("Abrir em janela própria")
        self.detach_btn.clicked.connect(lambda: self.detach_requested.emit(self))
        group_btn = QPushButton("Exportar grupo (RIS)")
        group_btn.clicked.connect(
            lambda: self.export_requested.emit(cluster.articles, cluster.label.replace(" · ", "_")))
        sel_btn = QPushButton("Exportar seleção")
        sel_btn.clicked.connect(self._export_selection)
        top = QHBoxLayout()
        top.addWidget(header, 1)
        top.addWidget(sel_btn)
        top.addWidget(group_btn)
        top.addWidget(self.detach_btn)

        self.model = ArticleTableModel(cluster.articles, self)
        self.proxy = ArticleFilterModel(self)
        self.proxy.setSourceModel(self.model)
        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        self.table.setShowGrid(False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        for col in (1, 2, 4):
            hh.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.Interactive)
        self.table.selectionModel().currentRowChanged.connect(self._on_current)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(terms)
        layout.addWidget(self.table)

    def _on_current(self, current, _previous):
        if current.isValid():
            self.article_selected.emit(self.proxy.data(current, ArticleTableModel.ArticleRole))

    def _export_selection(self) -> None:
        arts = self.selected_articles()
        if not arts:
            QMessageBox.information(self, APP_NAME, "Selecione um ou mais artigos na tabela (Ctrl+clique para vários).")
            return
        self.export_requested.emit(arts, "selecao")

    def selected_articles(self) -> list[Article]:
        rows = self.table.selectionModel().selectedRows()
        return [self.proxy.data(r, ArticleTableModel.ArticleRole) for r in rows]

    def set_filter(self, text: str) -> None:
        self.proxy.set_needle(text)


class ThemeWindow(QMainWindow):
    """Janela temática independente (pode ser colocada noutro monitor)."""

    closed = Signal(object)

    def __init__(self, panel: ThemePanel, parent=None):
        super().__init__(parent, Qt.Window)
        self.panel = panel
        panel.detach_btn.hide()
        self.setWindowTitle(f"{panel.cluster.label} — {APP_NAME}")
        self.setCentralWidget(panel)
        self.resize(900, 600)

    def closeEvent(self, event):
        self.takeCentralWidget()
        self.panel.detach_btn.show()
        self.closed.emit(self.panel)
        super().closeEvent(event)


# --------------------------------------------------------------------- janela principal
class MainWindow(QMainWindow):
    def __init__(self, store: LocalStore | None = None):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {__version__}")
        self.resize(1400, 860)
        self.settings = QSettings("OrganizadorArtigos", "OrganizadorArtigos")
        self.store = store or LocalStore(default_cache_dir())
        self.folder: Path | None = None
        self.articles: list[Article] = []
        self.clusters: list[Cluster] = []
        self.panels: list[ThemePanel] = []
        self.windows: dict[ThemePanel, ThemeWindow] = {}
        self.thread: QThread | None = None

        self._build_toolbar()
        self._build_body()
        self._build_statusbar()
        self._show_welcome()

    # ------------------------------------------------------------ construção
    def _build_toolbar(self) -> None:
        tb = QToolBar("Principal")
        tb.setMovable(False)
        self.addToolBar(tb)

        self.open_act = QAction("📂  Abrir pasta…", self, shortcut=QKeySequence.Open, triggered=self.choose_folder)
        self.reload_act = QAction("⟳  Reanalisar", self, shortcut=QKeySequence.Refresh, triggered=self.start_analysis)
        self.export_all_act = QAction("⇩  Exportar RIS (tudo)", self, triggered=self.export_all)
        for act in (self.open_act, self.reload_act):
            tb.addAction(act)
        tb.addSeparator()
        tb.addAction(self.export_all_act)
        tb.addSeparator()

        self.online_cb = QCheckBox("Metadados online (CrossRef)")
        self.online_cb.setChecked(self.settings.value("online", True, type=bool))
        self.online_cb.setToolTip("Procura título, autores, revista e ano pelo DOI do artigo.\n"
                                  "Desative para trabalhar sem internet.")
        tb.addWidget(self.online_cb)

        self.ocr_cb = QCheckBox("OCR")
        self.ocr_lang = QComboBox()
        choices = language_choices(find_tessdata())
        for code, label in choices:
            self.ocr_lang.addItem(label, code)
        saved_lang = self.settings.value("ocr_language", "por+eng")
        self.ocr_lang.setCurrentIndex(max(0, self.ocr_lang.findData(saved_lang)))
        if choices:
            self.ocr_cb.setChecked(self.settings.value("ocr", True, type=bool))
            self.ocr_cb.setToolTip("Reconhece o texto de PDFs digitalizados (sem texto selecionável).\n"
                                   "Funciona sem internet. Demora alguns segundos por página na\n"
                                   "primeira análise; depois o resultado fica guardado.")
        else:
            self.ocr_cb.setChecked(False)
            self.ocr_cb.setEnabled(False)
            self.ocr_cb.setToolTip("OCR indisponível: faltam os ficheiros de idioma (tessdata).")
        self.ocr_lang.setVisible(bool(choices))
        self.ocr_lang.setEnabled(self.ocr_cb.isChecked())
        self.ocr_lang.setToolTip("Idioma dos PDFs digitalizados")
        self.ocr_cb.toggled.connect(self.ocr_lang.setEnabled)
        tb.addWidget(self.ocr_cb)
        tb.addWidget(self.ocr_lang)
        tb.addWidget(QLabel("   Grupos: "))
        self.k_spin = QSpinBox()
        self.k_spin.setRange(0, 30)
        self.k_spin.setSpecialValueText("Auto")
        self.k_spin.setToolTip("Número de grupos temáticos. «Auto» escolhe o mais coerente.")
        tb.addWidget(self.k_spin)

        spacer = QWidget()
        spacer.setObjectName("spacer")
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        tb.addWidget(spacer)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filtrar por título, autor, palavra-chave…")
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(300)
        self.search.textChanged.connect(self._apply_filter)
        tb.addWidget(self.search)
        self._set_actions_enabled(False)

    def _build_body(self) -> None:
        self.groups = QListWidget()
        self.groups.setObjectName("groups")
        self.groups.setMinimumWidth(220)
        self.groups.setTextElideMode(Qt.ElideRight)
        self.groups.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.groups.currentRowChanged.connect(self._on_group_row)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.currentChanged.connect(self._on_tab)
        self.tabs.tabBarDoubleClicked.connect(lambda i: i >= 0 and self.detach(self.tabs.widget(i)))

        self.preview = PreviewPanel(self.store)
        self.preview.metadata_changed.connect(self._on_metadata_changed)
        self.preview.export_requested.connect(lambda a: self._export([a], a.path.stem))

        split = QSplitter(Qt.Horizontal)
        split.addWidget(self.groups)
        split.addWidget(self.tabs)
        split.addWidget(self.preview)
        split.setSizes([250, 650, 500])
        split.setChildrenCollapsible(False)
        self.setCentralWidget(split)

    def _build_statusbar(self) -> None:
        self.progress = QProgressBar()
        self.progress.setMaximumWidth(260)
        self.progress.setTextVisible(False)
        self.progress.hide()
        self.statusBar().addPermanentWidget(self.progress)

    def _show_welcome(self) -> None:
        msg = QLabel(
            "<h2>Organize os seus artigos por tema</h2>"
            "<p>Escolha uma pasta com PDFs. O programa lê cada artigo, identifica as "
            "palavras-chave e agrupa-os em temas.<br>Pode depois pré-visualizar cada PDF, "
            "rever os metadados e exportar ficheiros RIS para o EndNote.</p>")
        msg.setAlignment(Qt.AlignCenter)
        msg.setWordWrap(True)
        msg.setObjectName("welcome")
        btn = QPushButton("📂  Escolher pasta de PDFs…")
        btn.setObjectName("primary")
        btn.clicked.connect(self.choose_folder)
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addStretch()
        lay.addWidget(msg)
        lay.addWidget(btn, 0, Qt.AlignCenter)
        lay.addStretch()
        self.tabs.addTab(w, "Início")

    # ------------------------------------------------------------ análise
    def open_folder(self, folder: Path) -> None:
        self.folder = Path(folder)
        self.settings.setValue("last_folder", str(self.folder))
        self.start_analysis()

    def choose_folder(self) -> None:
        start = self.settings.value("last_folder", str(Path.home()))
        folder = QFileDialog.getExistingDirectory(self, "Escolher pasta com artigos em PDF", start)
        if folder:
            self.open_folder(Path(folder))

    def start_analysis(self) -> None:
        if self.folder is None or self.thread is not None:
            return
        self.settings.setValue("online", self.online_cb.isChecked())
        if self.ocr_cb.isEnabled():
            self.settings.setValue("ocr", self.ocr_cb.isChecked())
            self.settings.setValue("ocr_language", self.ocr_lang.currentData())
        self._set_actions_enabled(False)
        self.open_act.setEnabled(False)
        self.progress.setRange(0, 0)
        self.progress.show()
        self.statusBar().showMessage(f"A analisar {self.folder} …")

        self.thread = QThread(self)
        ocr_language = self.ocr_lang.currentData() if self.ocr_cb.isChecked() else None
        self.worker = AnalysisWorker(self.folder, self.online_cb.isChecked(), self.k_spin.value(),
                                     self.store, ocr_language)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self._on_progress)
        self.worker.finished.connect(self._on_finished)
        self.worker.failed.connect(self._on_failed)
        self.worker.finished.connect(self.thread.quit)
        self.worker.failed.connect(self.thread.quit)
        self.thread.finished.connect(self._on_thread_done)
        self.thread.start()

    def _on_progress(self, done: int, total: int, message: str) -> None:
        self.progress.setRange(0, total)
        self.progress.setValue(done)
        self.statusBar().showMessage(message)

    def _on_thread_done(self) -> None:
        self.thread.deleteLater()
        self.thread = None
        self.progress.hide()
        self.open_act.setEnabled(True)

    def _on_failed(self, message: str) -> None:
        QMessageBox.critical(self, APP_NAME, f"A análise falhou:\n{message}")

    def _on_finished(self, articles: list, clusters: list) -> None:
        self.articles, self.clusters = articles, clusters
        for win in list(self.windows.values()):
            win.close()
        self.windows.clear()
        self.tabs.clear()
        self.groups.clear()
        self.panels = []
        self.preview.set_article(None)
        if not articles:
            self.statusBar().showMessage("Não foram encontrados PDFs nesta pasta.")
            self._show_welcome()
            return
        for c in clusters:
            panel = ThemePanel(c)
            panel.article_selected.connect(self.preview.set_article)
            panel.detach_requested.connect(self.detach)
            panel.export_requested.connect(self._export)
            panel.set_filter(self.search.text())
            self.panels.append(panel)
            self.tabs.addTab(panel, f"{c.label}  ({len(c.articles)})")
            item = QListWidgetItem(f"{c.label}\n{len(c.articles)} artigos")
            item.setToolTip(f"{c.label}\n" + ", ".join(c.terms))
            self.groups.addItem(item)
        self.groups.setCurrentRow(0)
        self._set_actions_enabled(True)
        n_ok = sum(1 for a in articles if a.metadata.source == "crossref")
        n_bad = sum(1 for a in articles if a.error or a.needs_ocr)
        n_ocr = sum(1 for a in articles if a.ocr_used)
        n_manual = sum(1 for a in articles if a.metadata.source == "manual")
        msg = f"{len(articles)} artigos em {len(clusters)} grupos · {n_ok} com metadados do CrossRef"
        if n_ocr:
            msg += f" · {n_ocr} lido{'s' if n_ocr > 1 else ''} por OCR"
        if n_manual:
            msg += f" · {n_manual} com correções guardadas"
        if n_bad:
            msg += f" · {n_bad} sem texto legível"
        self.statusBar().showMessage(msg)

    # ------------------------------------------------------------ navegação
    def _on_group_row(self, row: int) -> None:
        if 0 <= row < len(self.panels):
            panel = self.panels[row]
            if panel in self.windows:
                self.windows[panel].raise_()
                self.windows[panel].activateWindow()
            else:
                self.tabs.setCurrentWidget(panel)

    def _on_tab(self, index: int) -> None:
        panel = self.tabs.widget(index)
        if panel in self.panels:
            self.groups.blockSignals(True)
            self.groups.setCurrentRow(self.panels.index(panel))
            self.groups.blockSignals(False)

    def detach(self, panel) -> None:
        if not isinstance(panel, ThemePanel) or panel in self.windows:
            return
        self.tabs.removeTab(self.tabs.indexOf(panel))
        win = ThemeWindow(panel, self)
        win.closed.connect(self._reattach)
        self.windows[panel] = win
        win.show()

    def _reattach(self, panel: ThemePanel) -> None:
        self.windows.pop(panel, None)
        idx = self.panels.index(panel)
        # Repõe o separador na posição original.
        pos = sum(1 for p in self.panels[:idx] if p not in self.windows)
        self.tabs.insertTab(pos, panel, f"{panel.cluster.label}  ({len(panel.cluster.articles)})")
        panel.show()

    def _apply_filter(self, text: str) -> None:
        for p in self.panels:
            p.set_filter(text)

    def _on_metadata_changed(self, article: Article) -> None:
        for p in self.panels:
            p.model.refresh(article)

    # ------------------------------------------------------------ exportação
    def export_all(self) -> None:
        self._export(self.articles, "artigos")

    def _export(self, articles: list[Article], suggested: str) -> None:
        if not articles:
            return
        safe = "".join(ch for ch in suggested if ch.isalnum() or ch in " _-").strip() or "artigos"
        start = str((self.folder or Path.home()) / f"{safe}.ris")
        target, _ = QFileDialog.getSaveFileName(self, "Exportar RIS", start, "RIS (*.ris)")
        if not target:
            return
        n = write_ris(articles, Path(target))
        unchecked = sum(1 for a in articles if a.metadata.source == "heurística" and not a.error)
        msg = f"{n} referências exportadas para:\n{target}"
        if unchecked:
            msg += (f"\n\n{unchecked} têm metadados estimados a partir do PDF (sem DOI/CrossRef). "
                    "Convém revê-las no EndNote.")
        msg += "\n\nNo EndNote: Ficheiro › Importar › Ficheiro, com a opção «Reference Manager (RIS)» e codificação UTF-8."
        QMessageBox.information(self, APP_NAME, msg)

    def _set_actions_enabled(self, on: bool) -> None:
        for act in (self.reload_act, self.export_all_act):
            act.setEnabled(on)

    def closeEvent(self, event):
        if self.thread is not None:
            self.thread.quit()
            self.thread.wait(3000)
        super().closeEvent(event)

