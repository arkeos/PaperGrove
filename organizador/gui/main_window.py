"""Janela principal: grupos temáticos, tabelas de artigos e pré-visualização."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject, QProcess, QSettings, QThread, QTimer, Qt, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QProgressDialog,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTableView,
    QTabWidget,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, DATA_ID, __version__, msstore
from ..clustering import METHODS
from ..duplicates import find_duplicates
from ..i18n import LANGUAGES, heading, language, plural, set_language, tr
from ..models import Article, Cluster
from ..moves import is_unread, move_articles
from ..ocr import find_tessdata, language_choices
from ..pipeline import CompletionReport, analyse_folder, complete_references, default_cache_dir, default_client
from ..markdown import write_markdown, write_markdown_per_group
from ..formats import FORMATS, file_filter, format_from_path, per_group_names, write_per_group, write_references
from ..rename import DEFAULT_PATTERN, apply_renames, plan_renames, undo_renames
from ..watch import add_new_articles, analyse_new, gone_articles, new_pdfs, remove_articles
from ..search import NOTE_PAGE, SearchIndex, highlight_terms, parse as parse_search
from ..semantic import unavailable_reason as semantic_unavailable_reason
from ..store import LocalStore, parse_tags
from .about import AboutDialog
from .duplicates_dialog import DuplicatesDialog
from .graph_view import GraphWindow
from .help import HelpDialog
from .bidi import bidi_view, select_row
from .plain import plain_label, plain_tooltip
from .timeline_view import TimelineWindow
from .updates import UpdateController
from .models import ArticleFilterModel, ArticleTableModel
from .preview import PreviewPanel
from .rename_dialog import RenameDialog
from .search_panel import SearchResultsPanel


def _count_text(c: Cluster) -> str:
    extra = len(c.all_articles) - len(c.articles)
    return f"{len(c.articles)} + {extra}" if extra else str(len(c.articles))


# --------------------------------------------------------------------- análise em 2.º plano
class Cancelled(Exception):
    """A janela foi fechada a meio de um trabalho em 2.º plano."""


class CancellableWorker(QObject):
    cancelled = False
    closing = False  # a janela está a fechar: já não há a quem dar o resultado
    offline = False  # houve pedidos ao CrossRef que falharam por falta de rede
    aborted = Signal()  # parou a pedido do utilizador

    def _report(self, done: int, total: int, message: str) -> None:
        if self.cancelled:
            raise Cancelled
        self.progress.emit(done, total, message)


class AnalysisWorker(CancellableWorker):
    progress = Signal(int, int, str)
    finished = Signal(list, list)
    failed = Signal(str)

    def __init__(self, folder: Path, online: bool, n_clusters: int, store: LocalStore,
                 ocr_language: str | None, method: str = "classic"):
        super().__init__()
        self.folder, self.online, self.n_clusters = folder, online, n_clusters
        self.store, self.ocr_language, self.method = store, ocr_language, method

    def run(self) -> None:
        try:
            client = default_client() if self.online else None
            errors = client.network_errors if client else 0
            articles, clusters = analyse_folder(
                self.folder, online=self.online, n_clusters=self.n_clusters,
                progress=self._report, client=client,
                store=self.store, ocr_language=self.ocr_language, method=self.method)
            if self.cancelled:
                raise Cancelled
            self.offline = client is not None and client.network_errors > errors
            self.finished.emit(articles, clusters)
        except Cancelled:
            self.aborted.emit()
        except Exception as exc:
            self.failed.emit(str(exc))


class WatchWorker(CancellableWorker):
    """Lê os PDFs que apareceram na pasta vigiada (0.16.0)."""
    progress = Signal(int, int, str)
    finished = Signal(list)

    def __init__(self, paths: list[Path], store: LocalStore, online: bool, ocr_language: str | None):
        super().__init__()
        self.paths, self.store, self.online, self.ocr_language = paths, store, online, ocr_language

    def run(self) -> None:
        try:
            client = default_client() if self.online else None
            errors = client.network_errors if client else 0
            articles = analyse_new(self.paths, self.store, online=self.online, ocr_language=self.ocr_language,
                                   progress=self._report, client=client)
            self.offline = client is not None and client.network_errors > errors
        except Cancelled:
            return
        except Exception:
            articles = []
        self.finished.emit(articles)


class CompleteWorker(CancellableWorker):
    """Completa no CrossRef os metadados em falta de todos os artigos (em 2.º plano)."""

    progress = Signal(int, int, str)
    finished = Signal(object)  # CompletionReport

    def __init__(self, articles: list[Article], store: LocalStore, client=None):
        super().__init__()
        self.articles, self.store, self.client = articles, store, client

    def run(self) -> None:
        try:
            report = complete_references(self.articles, self.client or default_client(), self.store,
                                         progress=self.progress.emit, cancelled=lambda: self.cancelled)
        except Exception:
            report = CompletionReport(offline=True)
        if self.closing:
            return
        self.finished.emit(report)


# --------------------------------------------------------------------- painel de um tema
class ThemePanel(QWidget):
    article_selected = Signal(object)
    detach_requested = Signal(object)  # ThemePanel
    export_requested = Signal(list, str)  # artigos, nome sugerido
    rename_requested = Signal(object)  # ThemePanel
    markdown_requested = Signal(list, str)  # artigos, nome do grupo
    tag_requested = Signal(list)  # artigos selecionados
    move_requested = Signal(list, object)  # artigos, Cluster (None = o grupo automático de cada um)
    review_requested = Signal(list)  # artigos com metadados estimados que estão certos
    clear_filter_requested = Signal()

    def __init__(self, cluster: Cluster, parent=None, groups: list[Cluster] | None = None):
        super().__init__(parent)
        self.cluster = cluster
        self.groups = groups if groups is not None else [cluster]  # a lista viva da janela principal
        self.header = header = plain_label(heading(cluster.label))
        header.setObjectName("panelTitle")
        header.setWordWrap(True)
        terms = plain_label(
            tr("PDFs digitalizados (ative o OCR e reanalise), protegidos por palavra-passe, danificados ou quase sem "
               "texto. A coluna «Metadados» indica o motivo.") if is_unread(cluster)
            else tr("Termos característicos: {terms}", terms=", ".join(cluster.terms) or "—"))
        terms.setObjectName("hint")
        terms.setWordWrap(True)
        self.detach_btn = QPushButton(tr("Abrir em janela própria"))
        self.detach_btn.clicked.connect(lambda: self.detach_requested.emit(self))
        # Um só menu: com um botão por formato, a janela não cabia num ecrã de portátil.
        export_menu = QMenu(self)
        export_menu.setToolTipsVisible(True)
        group_act = export_menu.addAction(
            tr("Exportar grupo…"),
            lambda: self.export_requested.emit(cluster.all_articles, cluster.label.replace(" · ", "_")))
        group_act.setToolTip(tr("Exportar as referências do grupo em RIS, BibTeX ou CSL-JSON"))
        export_menu.addAction(tr("Exportar seleção…"), self._export_selection)
        export_menu.addSeparator()
        md_act = export_menu.addAction(
            tr("Markdown (.md)…"),
            lambda: self.markdown_requested.emit(self.selected_articles() or cluster.all_articles, cluster.label))
        md_act.setToolTip(tr("Converter para Markdown os artigos selecionados (ou o grupo todo, se não houver seleção)"))
        self.export_btn = QPushButton(tr("Exportar"))
        self.export_btn.setMenu(export_menu)
        rename_btn = QPushButton(tr("Renomear…"))
        rename_btn.setToolTip(tr("Dar um nome próprio a este grupo (fica guardado). Atalho: F2"))
        rename_btn.clicked.connect(lambda: self.rename_requested.emit(self))
        # O mesmo menu no botão e no clique direito (ou tecla de menu) da tabela.
        self.selection_menu = QMenu(self)
        self.selection_menu.setToolTipsVisible(True)
        self.tag_act = self.selection_menu.addAction(
            "🏷  " + tr("Etiquetar…"), lambda: self.tag_requested.emit(self.selected_articles()))
        self.move_menu = self.selection_menu.addMenu(tr("Mover para o grupo"))
        self.unmove_act = self.selection_menu.addAction(
            tr("Voltar ao grupo automático"), lambda: self.move_requested.emit(self.selected_articles(), None))
        self.review_act = self.selection_menu.addAction(
            tr("Marcar como revisto"), lambda: self.review_requested.emit(self.selected_articles()))
        self.review_act.setToolTip(
            tr("Os metadados estimados estão certos: o artigo deixa de aparecer como «estimado · rever»."))
        self.selection_menu.aboutToShow.connect(self.refresh_selection_menu)
        self.selection_btn = QPushButton(tr("Seleção"))
        self.selection_btn.setToolTip(tr("Etiquetar, mudar de grupo ou marcar como revistos os artigos selecionados\n"
                                         "(Ctrl+clique para vários; o clique direito na tabela abre o mesmo menu)"))
        self.selection_btn.setMenu(self.selection_menu)
        top = QHBoxLayout()
        top.addStretch(1)
        top.addWidget(self.selection_btn)
        top.addWidget(rename_btn)
        top.addWidget(self.export_btn)
        top.addWidget(self.detach_btn)

        self.model = ArticleTableModel(cluster.all_articles, self, secondary=cluster.secondary)
        self.proxy = ArticleFilterModel(self)
        self.proxy.setSourceModel(self.model)
        self.table = QTableView()
        bidi_view(self.table)
        self.table.setWordWrap(False)  # senão, o título é cortado na palavra e sobra espaço
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        self.table.setShowGrid(False)
        self.table.setTabKeyNavigation(False)  # as setas percorrem a tabela; Tab passa ao controlo seguinte
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        for col in (1, 2, 4):
            hh.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.Interactive)
        self.table.selectionModel().currentRowChanged.connect(self._on_current)
        self.table.setAccessibleName(tr("Artigos do grupo {name}", name=cluster.label))
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(
            lambda pos: self.selection_menu.popup(self.table.viewport().mapToGlobal(pos)))
        self.focus_chain = [self.selection_btn, rename_btn, self.export_btn, self.detach_btn, self.table]

        layout = QVBoxLayout(self)
        layout.addWidget(header)
        layout.addLayout(top)
        layout.addWidget(terms)
        # Quando o filtro esconde tudo, uma tabela vazia parecia uma avaria.
        self.empty_lbl = QLabel()
        self.empty_lbl.setAlignment(Qt.AlignCenter)
        self.empty_lbl.setWordWrap(True)
        self.empty_lbl.setTextFormat(Qt.PlainText)
        clear_btn = QPushButton(tr("Limpar filtro"))
        clear_btn.clicked.connect(self.clear_filter_requested)
        self.focus_chain.append(clear_btn)
        empty = QWidget()
        el = QVBoxLayout(empty)
        el.addStretch(1)
        el.addWidget(self.empty_lbl)
        el.addWidget(clear_btn, 0, Qt.AlignCenter)
        el.addStretch(2)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.table)
        self.stack.addWidget(empty)
        layout.addWidget(self.stack)
        self.symbols_lbl = QLabel()
        self.symbols_lbl.setObjectName("hint")
        self.symbols_lbl.setWordWrap(True)
        layout.addWidget(self.symbols_lbl)
        self.refresh_symbols()

    def refresh_selection_menu(self) -> None:
        arts = self.selected_articles()
        self.move_menu.clear()
        for c in self.groups:
            if c is not self.cluster and not is_unread(c):
                self.move_menu.addAction(c.label.replace("&", "&&"),
                                         lambda c=c: self.move_requested.emit(self.selected_articles(), c))
        self.tag_act.setEnabled(bool(arts))
        self.move_menu.setEnabled(bool(arts) and not self.move_menu.isEmpty())
        self.unmove_act.setEnabled(any(a.auto_cluster is not None for a in arts))
        self.review_act.setEnabled(any(a.metadata.source == "heurística" and not a.error for a in arts))

    def _on_current(self, current, _previous):
        if current.isValid():
            self.article_selected.emit(self.proxy.data(current, ArticleTableModel.ArticleRole))

    def _export_selection(self) -> None:
        arts = self.selected_articles()
        if not arts:
            QMessageBox.information(self, tr(APP_NAME), tr("Selecione um ou mais artigos na tabela (Ctrl+clique para vários)."))
            return
        self.export_requested.emit(arts, tr("selecao"))

    def refresh(self) -> None:
        """Volta a ler os artigos do grupo (artigos novos, ficheiros renomeados ou apagados)."""
        self.model.beginResetModel()
        self.model.articles = self.cluster.all_articles
        self.model.secondary = {id(a) for a in self.cluster.secondary}
        self.model.endResetModel()

    def selected_articles(self) -> list[Article]:
        rows = self.table.selectionModel().selectedRows()
        return [self.proxy.data(r, ArticleTableModel.ArticleRole) for r in rows]

    def refresh_symbols(self) -> None:
        """Legenda dos símbolos da tabela: só os que lá aparecem."""
        arts = self.cluster.all_articles
        used = [(any(a.duplicates for a in arts), tr("⧉ repetido")),
                (bool(self.cluster.secondary), tr("↪ o tema principal é outro")),
                (any(a.auto_cluster is not None for a in arts), tr("⇄ mudado de grupo à mão")),
                (any(a.note for a in arts), tr("✎ com nota")),
                (any(a.tags for a in arts), tr("🏷 etiquetas"))]
        self.symbols_lbl.setText("   ".join(text for on, text in used if on))
        self.symbols_lbl.setVisible(any(on for on, _ in used))
        # Uma coluna «Revista» vazia só tirava espaço aos títulos.
        self.table.setColumnHidden(3, not any(a.metadata.journal for a in arts))

    def set_filter(self, text: str) -> None:
        self.proxy.set_needle(text)

    def filtering(self) -> bool:
        return bool(self.proxy._needle)

    def visible_articles(self) -> list[Article]:
        return [self.proxy.data(self.proxy.index(r, 0), ArticleTableModel.ArticleRole)
                for r in range(self.proxy.rowCount())]

    def count_text(self) -> str:
        """«7», «7 + 1» (artigos de outro tema) ou, com um filtro ativo, «2 de 7»."""
        if self.filtering():
            return tr("{shown} de {total}", shown=self.proxy.rowCount(), total=len(self.cluster.all_articles))
        return _count_text(self.cluster)

    def show_empty_message(self, text: str, matches: int) -> None:
        """Explica a tabela vazia. ``matches``: artigos encontrados no conjunto dos grupos."""
        empty = self.filtering() and not self.proxy.rowCount()
        if empty:
            msg = tr("Nenhum artigo deste grupo corresponde a «{text}».", text=text)
            msg += "\n" + (plural(matches, "Há {n} artigo noutro grupo.", "Há {n} artigos noutros grupos.") if matches
                           else tr("Também não há nos outros grupos. Para procurar no interior dos artigos, "
                                   "escolha «Pesquisar no texto»."))
            self.empty_lbl.setText(msg)
        self.stack.setCurrentIndex(1 if empty else 0)


class ThemeWindow(QMainWindow):
    """Janela temática independente (pode ser colocada noutro monitor)."""

    closed = Signal(object)

    def __init__(self, panel: ThemePanel, parent=None):
        super().__init__(parent, Qt.Window)
        self.panel = panel
        panel.detach_btn.hide()
        self.update_title()
        self.setCentralWidget(panel)
        self.resize(900, 600)

    def update_title(self) -> None:
        self.setWindowTitle(f"{self.panel.cluster.label} — {tr(APP_NAME)}")

    def closeEvent(self, event):
        self.takeCentralWidget()
        self.panel.detach_btn.show()
        self.closed.emit(self.panel)
        super().closeEvent(event)


# --------------------------------------------------------------------- janela principal
class MainWindow(QMainWindow):
    def __init__(self, store: LocalStore | None = None):
        super().__init__()
        self.setWindowTitle(f"{tr(APP_NAME)} {__version__}")
        self.resize(1400, 860)
        self.settings = QSettings(DATA_ID, DATA_ID)
        self.store = store or LocalStore(default_cache_dir())
        self.folder: Path | None = None
        self.articles: list[Article] = []
        self.clusters: list[Cluster] = []
        self.panels: list[ThemePanel] = []
        self.windows: dict[ThemePanel, ThemeWindow] = {}
        self.thread: QThread | None = None
        # Vigiar a pasta (0.16.0): PDFs novos são lidos e postos no grupo mais próximo.
        self.fs_watcher = QFileSystemWatcher(self)
        self.fs_watcher.directoryChanged.connect(lambda *_: self.watch_timer.start())
        self.watch_timer = QTimer(self, singleShot=True, interval=2500, timeout=self.check_folder)
        self.watch_thread: QThread | None = None
        self.worker: CancellableWorker | None = None
        self.watch_worker: CancellableWorker | None = None
        self._pending_sizes: dict[Path, int] = {}
        self.last_placements: list = []
        self._shown: tuple[Path | None, str | None] = (None, None)  # pasta e método do que está no ecrã
        self._applied: tuple | None = None  # opções com que foi feita a análise que está no ecrã
        self._summary = ""  # resumo da análise, na barra de estado
        self._return_to: tuple[Path, int] | None = None  # artigo e página a reabrir depois de reanalisar

        self._build_toolbar()
        self._build_body()
        self._build_statusbar()
        self._show_welcome()
        self.updates = UpdateController(self, self.settings)
        self.auto_updates_act.setChecked(self.updates.automatic)
        self.auto_updates_act.toggled.connect(self.updates.set_automatic)
        self.updates.check_on_startup()
        self.start_btn.setFocus()  # sem isto, «Abrir pasta» aparecia contornado ao arrancar

    # ------------------------------------------------------------ construção
    def _build_toolbar(self) -> None:
        tb = QToolBar(tr("Barra principal"))
        tb.setMovable(False)
        self.addToolBar(tb)

        self.open_act = QAction(tr("📂  Abrir pasta…"), self, shortcut=QKeySequence.Open, triggered=self.choose_folder)
        self.reload_act = QAction(tr("⟳  Reanalisar"), self, shortcut=QKeySequence.Refresh, triggered=self.start_analysis)
        self.export_all_act = QAction(tr("Tudo num só ficheiro (RIS, BibTeX ou CSL-JSON)…"), self,
                                      triggered=self.export_all)
        self.export_all_act.setToolTip(tr("RIS para o EndNote, BibTeX para LaTeX/JabRef, CSL-JSON para o Zotero,\n"
                                          "o Mendeley e o Pandoc: escolha o tipo de ficheiro ao gravar."))
        self.export_groups_act = QAction(tr("RIS: um ficheiro por grupo…"), self,
                                         triggered=lambda: self.export_per_group(fmt="ris"))
        self.export_groups_bib_act = QAction(tr("BibTeX: um ficheiro por grupo…"), self,
                                             triggered=lambda: self.export_per_group(fmt="bibtex"))
        self.export_groups_csl_act = QAction(tr("CSL-JSON: um ficheiro por grupo…"), self,
                                             triggered=lambda: self.export_per_group(fmt="csljson"))
        self.export_md_act = QAction(tr("Markdown (.md): todos os artigos, uma pasta por grupo…"), self,
                                     triggered=lambda: self.export_markdown_per_group())
        self.complete_act = QAction(tr("Completar referências no CrossRef (envia o DOI ou o título)…"), self,
                                    triggered=lambda: self.ask_complete())
        self.complete_act.setToolTip(tr("Preenche revista, volume, número, páginas, editora e ISSN/ISBN\n"
                                        "em falta, antes de exportar para o EndNote. Envia o DOI de cada artigo\n"
                                        "ou, se não houver, o título e o primeiro autor. O PDF nunca é enviado."))
        export_menu = QMenu(self)
        export_menu.setToolTipsVisible(True)
        export_menu.addAction(self.complete_act)
        export_menu.addSeparator()
        export_menu.addAction(self.export_all_act)
        export_menu.addAction(self.export_groups_act)
        export_menu.addAction(self.export_groups_bib_act)
        export_menu.addAction(self.export_groups_csl_act)
        export_menu.addSeparator()
        export_menu.addAction(self.export_md_act)
        self.export_btn = QToolButton()
        self.export_btn.setText(tr("⇩  Exportar"))
        self.export_btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.export_btn.setPopupMode(QToolButton.InstantPopup)
        self.export_btn.setMenu(export_menu)
        rename_act = QAction(tr("Renomear grupo"), self, shortcut=QKeySequence(Qt.Key_F2), triggered=self.rename_current)
        self.addAction(rename_act)
        find_act = QAction(tr("Pesquisar"), self, shortcut=QKeySequence.Find, triggered=self.focus_search)
        self.addAction(find_act)
        for act in (self.open_act, self.reload_act):
            tb.addAction(act)
        tb.addSeparator()
        tb.addWidget(self.export_btn)
        self.dup_btn = QToolButton()
        self.dup_btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.dup_btn.setToolTip(tr("Artigos repetidos na pasta: o mesmo ficheiro, o mesmo DOI ou o mesmo título"))
        self.dup_btn.clicked.connect(lambda: self.show_duplicates())
        self.duplicate_groups: list[list[Article]] = []
        tb.addWidget(self.dup_btn)
        self._update_duplicates_button()
        self.graph_act = QAction(tr("🕸  Grafos"), self, triggered=lambda: self.show_graphs())
        self.graph_act.setShortcut(QKeySequence("Ctrl+G"))
        self.graph_act.setToolTip(tr("Redes de coautoria e de palavras-chave: clique num nó para ver os artigos")
                                  + " (Ctrl+G)")
        tb.addAction(self.graph_act)
        self.graph_window: GraphWindow | None = None
        self.timeline_act = QAction(tr("📈  Linha temporal"), self, triggered=lambda: self.show_timeline())
        self.timeline_act.setShortcut(QKeySequence("Ctrl+T"))
        self.timeline_act.setToolTip(tr("Artigos por ano de publicação e evolução dos temas ao longo do tempo")
                                     + " (Ctrl+T)")
        tb.addAction(self.timeline_act)
        self.timeline_window: TimelineWindow | None = None
        self.rename_act = QAction(tr("Renomear PDFs (Autor_Ano_Título)…"), self, triggered=lambda: self.rename_pdfs())
        self.rename_act.setToolTip(tr("Dá a cada PDF um nome a partir dos metadados, com um padrão à escolha,\n"
                                      "depois de mostrar os nomes novos para confirmar."))
        self.undo_rename_act = QAction(tr("Desfazer a última renomeação"), self,
                                       triggered=lambda: self.undo_last_rename())
        self.watch_act = QAction(tr("Vigiar a pasta: pôr os PDFs novos no grupo certo"), self, checkable=True)
        self.watch_act.setToolTip(tr("Os PDFs que forem copiados para a pasta são lidos e postos no grupo\n"
                                     "mais parecido, sem refazer a análise. Os que forem apagados saem da lista."))
        self.watch_act.setChecked(self.settings.value("watch_folder", True, type=bool))
        self.watch_act.toggled.connect(self.set_watching)
        folder_menu = QMenu(self)
        folder_menu.setToolTipsVisible(True)
        folder_menu.addAction(self.rename_act)
        folder_menu.addAction(self.undo_rename_act)
        folder_menu.addSeparator()
        folder_menu.addAction(self.watch_act)
        folder_menu.aboutToShow.connect(
            lambda: self.undo_rename_act.setEnabled(bool(self.store.last_rename_batch()) and self.thread is None))
        self.folder_btn = QToolButton()
        self.folder_btn.setText(tr("🗂  Pasta"))
        self.folder_btn.setToolTip(tr("Renomear os PDFs e vigiar a pasta"))
        self.folder_btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.folder_btn.setPopupMode(QToolButton.InstantPopup)
        self.folder_btn.setMenu(folder_menu)
        tb.addWidget(self.folder_btn)

        # 2.ª linha: opções da análise.
        self.addToolBarBreak()
        tb2 = QToolBar(tr("Opções da análise"))
        tb2.setObjectName("options")
        tb2.setMovable(False)
        self.addToolBar(tb2)
        self.online_cb = QCheckBox(tr("Online (CrossRef)"))
        self.online_cb.setChecked(self.settings.value("online", True, type=bool))
        self.online_cb.setToolTip(tr("Procura título, autores, revista e ano no CrossRef, pelo DOI do artigo.\n"
                                     "Se não houver DOI, ou se o CrossRef não o conhecer, envia o título e o\n"
                                     "primeiro autor. O PDF nunca é enviado. Desative para trabalhar sem internet."))

        self.ocr_cb = QCheckBox("OCR")
        self.ocr_lang = QComboBox()
        choices = language_choices(find_tessdata())
        for code, label in choices:
            self.ocr_lang.addItem(tr(label), code)
        saved_lang = self.settings.value("ocr_language", "por+eng")
        self.ocr_lang.setCurrentIndex(max(0, self.ocr_lang.findData(saved_lang)))
        if choices:
            self.ocr_cb.setChecked(self.settings.value("ocr", True, type=bool))
            self.ocr_cb.setToolTip(tr("Reconhece o texto de PDFs digitalizados (sem texto selecionável).\n"
                                      "Funciona sem internet. Demora alguns segundos por página na\n"
                                      "primeira análise; depois o resultado fica guardado."))
        else:
            self.ocr_cb.setChecked(False)
            self.ocr_cb.setEnabled(False)
            self.ocr_cb.setToolTip(tr("OCR indisponível: faltam os ficheiros de idioma (tessdata)."))
        self.ocr_lang.setVisible(bool(choices))
        self.ocr_lang.setEnabled(self.ocr_cb.isChecked())
        self.ocr_lang.setToolTip(tr("Idioma dos PDFs digitalizados"))
        self.ocr_cb.toggled.connect(self.ocr_lang.setEnabled)
        self.k_spin = QSpinBox()
        self.k_spin.setRange(0, 30)
        self.k_spin.setSpecialValueText(tr("Auto"))
        self.k_spin.setToolTip(tr("Número de grupos temáticos. «Auto» escolhe o mais coerente."))
        self.method_combo = QComboBox()
        tips = {
            "classic": tr("Clássico: compara as palavras dos artigos (título, palavras-chave e resumo pesam mais).\n"
                          "Rápido; escolhe automaticamente entre KMeans e agrupamento hierárquico."),
            "topics": tr("Tópicos (NMF): descobre tópicos pelas palavras que aparecem juntas.\n"
                         "Um artigo pode pertencer a vários tópicos (marcado com ↪ nos outros)."),
            "semantic": tr("Semântico: compara o significado dos textos com um modelo de linguagem\n"
                           "multilingue (funciona sem internet). Agrupa bem artigos sobre o mesmo\n"
                           "assunto mesmo com vocabulário ou línguas diferentes. Mais lento."),
        }
        reason = semantic_unavailable_reason()
        for code, label in METHODS.items():
            self.method_combo.addItem(tr(label), code)
            idx = self.method_combo.count() - 1
            tip = tips[code] + (tr("\n\nIndisponível: {reason}", reason=reason) if code == "semantic" and reason else "")
            self.method_combo.setItemData(idx, tip, Qt.ToolTipRole)
            if code == "semantic" and reason:
                self.method_combo.model().item(idx).setEnabled(False)
        saved = self.settings.value("method", "classic")
        if saved == "semantic" and reason:
            saved = "classic"
        self.method_combo.setCurrentIndex(max(0, self.method_combo.findData(saved)))
        self.method_combo.setToolTip(tr("Método de agrupamento por tema (passe o rato sobre cada opção)"))
        self.method_combo.currentIndexChanged.connect(self._on_method_changed)

        for w in (QLabel(tr("Agrupamento: ")), self.method_combo, QLabel(tr("   Grupos: ")), self.k_spin,
                  QLabel("   "), self.ocr_cb, self.ocr_lang, QLabel("   "), self.online_cb):
            tb2.addWidget(w)
        spacer2 = QWidget()
        spacer2.setObjectName("spacer")
        spacer2.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        tb2.addWidget(spacer2)
        self.lang_combo = QComboBox()
        for code, name in LANGUAGES.items():
            self.lang_combo.addItem(f"🌐  {name}", code)
        self.lang_combo.setCurrentIndex(max(0, self.lang_combo.findData(language())))
        self.lang_combo.setToolTip(tr("Idioma da aplicação"))
        self.lang_combo.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        self.lang_combo.setMinimumContentsLength(10)
        self.lang_combo.setAccessibleName(tr("Idioma da aplicação"))
        self.lang_combo.currentIndexChanged.connect(self._on_language_changed)
        self.lang_hint = QLabel()
        self.lang_hint_act = tb2.addWidget(self.lang_hint)
        self.lang_hint_act.setVisible(False)
        tb2.addWidget(self.lang_combo)
        self.about_btn = QToolButton()
        self.about_btn.setText(tr("ⓘ  Ajuda"))
        self.about_btn.setToolTip(tr("Ajuda, atalhos e informação sobre a aplicação (F1)"))
        help_menu = QMenu(self)
        help_menu.addAction(tr("Como usar, símbolos e atalhos (F1)"), lambda: self.show_help())
        help_menu.addAction(tr("Sobre o {app}…", app=tr(APP_NAME)), lambda: self.show_about())
        help_menu.addSeparator()
        self.check_updates_act = help_menu.addAction(tr("Procurar atualizações…"), lambda: self.updates.check())
        self.auto_updates_act = help_menu.addAction(tr("Procurar atualizações automaticamente"))
        self.auto_updates_act.setCheckable(True)
        if msstore.is_store_app():  # as atualizações vêm da Microsoft Store
            self.check_updates_act.setVisible(False)
            self.auto_updates_act.setVisible(False)
        self.about_btn.setMenu(help_menu)
        self.about_btn.setPopupMode(QToolButton.InstantPopup)
        tb2.addWidget(self.about_btn)
        help_act = QAction(self, shortcut=QKeySequence(Qt.Key_F1), triggered=lambda: self.show_help())
        self.addAction(help_act)
        # O Qt deixa os botões criados a partir de ações fora da ordem do teclado.
        for act in (self.open_act, self.reload_act, self.graph_act, self.timeline_act):
            tb.widgetForAction(act).setFocusPolicy(Qt.TabFocus)
        self.reload_btn = tb.widgetForAction(self.reload_act)

        spacer = QWidget()
        spacer.setObjectName("spacer")
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        tb.addWidget(spacer)
        self.search_mode = QComboBox()
        self.search_mode.addItem(tr("Filtrar metadados"), "meta")
        self.search_mode.addItem(tr("Pesquisar no texto"), "text")
        self.search_mode.setToolTip(tr("Filtrar metadados: título, autores, revista, palavras-chave.\n"
                                       "Pesquisar no texto: procura em todas as páginas dos artigos\n"
                                       "(use \"aspas\" para expressões exatas)."))
        self.search_mode.currentIndexChanged.connect(self._on_search_mode)
        tb.addWidget(self.search_mode)
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        # Largura flexível: com 280 fixos, num ecrã de 1280 a caixa saía da barra.
        self.search.setMinimumWidth(120)
        self.search.setMaximumWidth(280)
        self.search.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.search.textChanged.connect(self._on_search_text)
        self.search.returnPressed.connect(self.run_text_search)
        tb.addWidget(self.search)
        self.search_timer = QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.setInterval(450)
        self.search_timer.timeout.connect(self.run_text_search)
        # O método reagrupa logo; estas opções podem obrigar a ler tudo de novo e esperam por «Reanalisar».
        self.k_spin.valueChanged.connect(lambda *_: self._on_option_changed())
        self.ocr_cb.toggled.connect(lambda *_: self._on_option_changed())
        self.ocr_lang.currentIndexChanged.connect(lambda *_: self._on_option_changed())
        self.online_cb.toggled.connect(lambda *_: self._on_option_changed())
        for w, name in ((self.method_combo, tr("Método de agrupamento")), (self.k_spin, tr("Número de grupos")),
                        (self.ocr_lang, tr("Idioma dos PDFs digitalizados")),
                        (self.search_mode, tr("Onde procurar")), (self.search, tr("Pesquisar"))):
            w.setAccessibleName(name)
        self.search_index: SearchIndex | None = None
        self.results_panel: SearchResultsPanel | None = None
        self._on_search_mode()
        self._set_actions_enabled(False)

    def _build_body(self) -> None:
        self.groups = QListWidget()
        bidi_view(self.groups)
        self.groups.setObjectName("groups")
        self.groups.setMinimumWidth(220)
        self.groups.setAccessibleName(tr("Grupos temáticos"))
        self.groups.setTextElideMode(Qt.ElideRight)
        self.groups.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.groups.currentRowChanged.connect(self._on_group_row)
        # Clicar no grupo já escolhido também conta: a sua janela própria pode estar atrás desta.
        self.groups.itemClicked.connect(lambda item: self._on_group_row(self.groups.row(item)))
        self.groups.itemDoubleClicked.connect(lambda item: self.rename_group(self.panels[self.groups.row(item)]))
        self.groups.setToolTip(tr("Duplo clique para renomear o grupo"))
        self.tag_list = QListWidget()
        bidi_view(self.tag_list)
        self.tag_list.setObjectName("groups")
        self.tag_list.setAccessibleName(tr("Etiquetas"))
        self.tag_list.setToolTip(tr("Clique numa etiqueta para ver só os artigos com ela (de novo para limpar)"))
        self.tag_list.itemClicked.connect(self._on_tag_clicked)
        QShortcut(QKeySequence(Qt.Key_Return), self.tag_list, context=Qt.WidgetShortcut,
                  activated=lambda: self.tag_list.currentItem() and self._on_tag_clicked(self.tag_list.currentItem()))
        self.tag_title = QLabel(tr("Etiquetas"))
        self.tag_title.setObjectName("hint")
        self.tag_title.setIndent(10)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.results_btn = QPushButton()
        self.results_btn.setObjectName("results")
        self.results_btn.setCheckable(True)
        self.results_btn.clicked.connect(self._show_results)
        self.results_btn.hide()
        ll.addWidget(self.results_btn)
        ll.addWidget(self.groups, 3)
        ll.addWidget(self.tag_title)
        ll.addWidget(self.tag_list, 1)
        self.tag_title.hide()
        self.tag_list.hide()

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.currentChanged.connect(self._on_tab)
        # Os separadores repetiam a lista da esquerda e, com quatro grupos, já não cabiam.
        self.tabs.tabBar().hide()
        self.tabs.setFocusPolicy(Qt.NoFocus)  # o foco ia para a barra escondida e o Tab não passava daí

        self.preview = PreviewPanel(self.store)
        self.preview.metadata_changed.connect(self._on_metadata_changed)
        self.preview.review_requested.connect(lambda a: self.mark_reviewed([a]))
        self.preview.note_changed.connect(self._on_note_changed)
        self.preview.tags_changed.connect(self._on_tags_changed)
        self.preview.edits_autosaved.connect(lambda a: self.statusBar().showMessage(
            tr("Correções guardadas: «{title}»", title=a.display_title)))
        self.preview.edits_not_stored.connect(self._on_edits_not_stored)
        self.preview.export_requested.connect(lambda a: self._export([a], a.path.stem))
        self.preview.markdown_requested.connect(lambda a: self.export_markdown([a], self.group_of(a)))

        split = QSplitter(Qt.Horizontal)
        split.addWidget(left)
        split.addWidget(self.tabs)
        split.addWidget(self.preview)
        split.setSizes([250, 650, 500])
        split.setChildrenCollapsible(False)
        self.pages = QStackedWidget()
        self.pages.addWidget(split)
        self.pages.addWidget(self._build_busy_page())
        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(0)
        bl.addWidget(self._build_offline_banner())
        bl.addWidget(self.pages, 1)
        self.setCentralWidget(body)

    def _build_offline_banner(self) -> QWidget:
        """Aviso de que a ligação ao CrossRef falhou: sem ele, parecia que os artigos não existiam lá."""
        self.offline_banner = QWidget()
        self.offline_banner.setObjectName("banner")
        self.offline_banner.setAttribute(Qt.WA_StyledBackground)
        self.offline_lbl = plain_label()
        self.offline_lbl.setWordWrap(True)
        self.retry_btn = QPushButton(tr("Tentar de novo"))
        self.retry_btn.clicked.connect(lambda: self.ask_complete())
        hide_btn = QPushButton(tr("Fechar aviso"))
        hide_btn.clicked.connect(self.offline_banner.hide)
        lay = QHBoxLayout(self.offline_banner)
        lay.addWidget(self.offline_lbl, 1)
        lay.addWidget(self.retry_btn)
        lay.addWidget(hide_btn)
        self.offline_banner.hide()
        return self.offline_banner

    def _show_offline(self, offline: bool) -> None:
        n = sum(1 for a in self.articles if a.metadata.source == "heurística" and not a.error)
        if offline:
            self.offline_lbl.setText(tr("Sem ligação ao CrossRef.") + " " + plural(
                n, "{n} artigo ficou com metadados estimados a partir do PDF.",
                "{n} artigos ficaram com metadados estimados a partir dos PDFs."))
        self.offline_banner.setVisible(offline)

    def _build_busy_page(self) -> QWidget:
        """Ecrã mostrado durante a análise: progresso e «Cancelar»."""
        self.busy_title = QLabel()
        self.busy_title.setObjectName("panelTitle")
        self.busy_title.setAlignment(Qt.AlignCenter)
        self.busy_title.setWordWrap(True)
        self.busy_title.setTextFormat(Qt.PlainText)
        self.busy_bar = QProgressBar()
        self.busy_bar.setTextVisible(False)
        self.busy_bar.setFixedWidth(420)
        self.busy_bar.setAccessibleName(tr("Progresso da análise"))
        self.busy_lbl = QLabel()
        self.busy_lbl.setObjectName("hint")
        self.busy_lbl.setAlignment(Qt.AlignCenter)
        self.busy_lbl.setTextFormat(Qt.PlainText)
        self.busy_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)  # nomes compridos não alargam a janela
        self.cancel_btn = QPushButton(tr("Cancelar"))
        self.cancel_btn.clicked.connect(self.cancel_analysis)
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.addStretch()
        lay.addWidget(self.busy_title)
        lay.addWidget(self.busy_bar, 0, Qt.AlignCenter)
        lay.addWidget(self.busy_lbl)
        lay.addWidget(self.cancel_btn, 0, Qt.AlignCenter)
        lay.addStretch()
        return page

    def _build_statusbar(self) -> None:
        self.progress = QProgressBar()
        self.progress.setMaximumWidth(260)
        self.progress.setTextVisible(False)
        self.progress.hide()
        self.statusBar().addPermanentWidget(self.progress)
        self.cancel_complete_btn = QPushButton(tr("Cancelar"))
        self.cancel_complete_btn.clicked.connect(self.cancel_completion)
        self.cancel_complete_btn.hide()
        self.statusBar().addPermanentWidget(self.cancel_complete_btn)

    def _show_welcome(self, empty: Path | None = None) -> None:
        """Ecrã inicial. ``empty``: a pasta escolhida, se não tinha PDFs."""
        msg = QLabel(tr(
            "<h2>Organize os seus artigos por tema</h2>"
            "<p>Escolha uma pasta com PDFs. O programa lê cada artigo, identifica as "
            "palavras-chave e agrupa-os em temas.<br>Pode depois pré-visualizar cada PDF, "
            "rever os metadados e exportar ficheiros RIS para o EndNote.</p>"))
        msg.setAlignment(Qt.AlignCenter)
        msg.setWordWrap(True)
        msg.setObjectName("welcome")
        self.start_btn = btn = QPushButton(tr("📂  Escolher pasta de PDFs…"))
        btn.setObjectName("primary")
        btn.clicked.connect(self.choose_folder)
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addStretch()
        self.empty_folder_lbl: QLabel | None = None
        if empty is not None:
            self.empty_folder_lbl = plain_label(tr("Não há PDFs em «{folder}». Escolha outra pasta ou copie para lá os "
                                                   "artigos e clique em «Reanalisar».", folder=empty))
            self.empty_folder_lbl.setObjectName("panelTitle")
            self.empty_folder_lbl.setAlignment(Qt.AlignCenter)
            self.empty_folder_lbl.setWordWrap(True)
            lay.addWidget(self.empty_folder_lbl)
        else:
            lay.addWidget(msg)
        lay.addWidget(btn, 0, Qt.AlignCenter)
        last = self.settings.value("last_folder", "")
        self.last_btn: QPushButton | None = None
        if last and Path(last) != self.folder:
            self.last_btn = QPushButton(tr("Continuar com «{folder}»", folder=Path(last).name or last))
            self.last_btn.setToolTip(last)
            self.last_btn.clicked.connect(lambda: self.open_last_folder(Path(last)))
            lay.addWidget(self.last_btn, 0, Qt.AlignCenter)
        privacy = plain_label(tr("Com «Online» ligado (na barra de cima), o DOI de cada artigo, ou o título e o primeiro "
                                 "autor, são enviados ao CrossRef para obter os metadados. O PDF nunca é enviado."))
        privacy.setObjectName("hint")
        privacy.setAlignment(Qt.AlignCenter)
        privacy.setWordWrap(True)
        lay.addWidget(privacy)
        lay.addStretch()
        self.tabs.addTab(w, tr("Início"))

    def open_last_folder(self, folder: Path) -> None:
        # Só se confirma ao clicar: ao arrancar, uma pasta de rede desligada atrasava a janela.
        if not folder.is_dir():
            QMessageBox.warning(self, tr(APP_NAME), tr("A pasta {folder} não está acessível.", folder=folder))
            return
        self.open_folder(folder)

    # ------------------------------------------------------------ opções por aplicar
    def _options(self) -> tuple:
        ocr = self.ocr_cb.isChecked()
        return self.k_spin.value(), self.online_cb.isChecked(), ocr, self.ocr_lang.currentData() if ocr else None

    def options_pending(self) -> bool:
        return bool(self.articles) and self._applied is not None and self._options() != self._applied

    def _mark_pending(self) -> bool:
        """Realça «Reanalisar» quando há opções mudadas que ainda não tiveram efeito."""
        pending = self.options_pending()
        self.reload_btn.setProperty("pending", pending)
        self.reload_btn.style().unpolish(self.reload_btn)
        self.reload_btn.style().polish(self.reload_btn)
        self.reload_act.setToolTip(tr("Aplicar as opções mudadas (F5)") if pending
                                   else tr("Ler e agrupar de novo os PDFs da pasta (F5)"))
        return pending

    def _on_option_changed(self) -> None:
        if not self.articles or self._applied is None:
            return
        self.statusBar().showMessage(tr("Opções por aplicar: clique em «Reanalisar».") if self._mark_pending()
                                     else self._summary)

    # ------------------------------------------------------------ análise
    def open_folder(self, folder: Path) -> None:
        if self.thread is not None:
            return  # a análise em curso é de outra pasta: os artigos das duas ficavam misturados
        self.folder = Path(folder)
        self.settings.setValue("last_folder", str(self.folder))
        self.start_analysis()

    def choose_folder(self) -> None:
        start = self.settings.value("last_folder", str(Path.home()))
        folder = QFileDialog.getExistingDirectory(self, tr("Escolher pasta com artigos em PDF"), start)
        if folder:
            self.open_folder(Path(folder))

    def start_analysis(self) -> None:
        if self.folder is None or self.thread is not None:
            return
        self.preview.flush()
        self.settings.setValue("online", self.online_cb.isChecked())
        if self.ocr_cb.isEnabled():
            self.settings.setValue("ocr", self.ocr_cb.isChecked())
            self.settings.setValue("ocr_language", self.ocr_lang.currentData())
        self._set_busy(True)
        self.search_mode.setEnabled(False)
        self.search.setEnabled(False)
        self.folder_btn.setEnabled(False)
        self.busy_title.setText(tr("A analisar {folder} …", folder=self.folder))
        self.busy_lbl.setText("")
        self.busy_bar.setRange(0, 0)
        self.cancel_btn.setEnabled(True)
        self.pages.setCurrentIndex(1)
        self.cancel_btn.setFocus()
        self.statusBar().clearMessage()

        self.thread = QThread(self)
        ocr_language = self.ocr_lang.currentData() if self.ocr_cb.isChecked() else None
        self.settings.setValue("method", self.method_combo.currentData())
        self.worker = AnalysisWorker(self.folder, self.online_cb.isChecked(), self.k_spin.value(),
                                     self.store, ocr_language, self.method_combo.currentData())
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self._on_progress)
        self.worker.finished.connect(self._on_finished)
        self.worker.failed.connect(self._on_failed)
        self.worker.aborted.connect(self._on_aborted)
        self.worker.finished.connect(self.thread.quit)
        self.worker.failed.connect(self.thread.quit)
        self.worker.aborted.connect(self.thread.quit)
        self.thread.finished.connect(self._on_thread_done)
        self.thread.start()

    def _on_progress(self, done: int, total: int, message: str) -> None:
        if self.pages.currentIndex() == 1:  # análise: o progresso está no meio da janela
            self.busy_bar.setRange(0, total)
            self.busy_bar.setValue(done)
            if self.cancel_btn.isEnabled():
                self.busy_lbl.setText(message)
            return
        self.progress.setRange(0, total)
        self.progress.setValue(done)
        self.statusBar().showMessage(message)

    def cancel_analysis(self) -> None:
        if self.thread is None or self.worker is None:
            return
        self.worker.cancelled = True
        self.cancel_btn.setEnabled(False)
        self.busy_lbl.setText(tr("A cancelar: a acabar o artigo em curso…"))

    def _on_aborted(self) -> None:
        self._restore_shown()
        self._set_actions_enabled(bool(self.articles))
        self.reload_act.setEnabled(self.folder is not None)
        self.statusBar().showMessage(tr("Análise cancelada. A lista de artigos mantém-se.") if self.articles
                                     else tr("Análise cancelada."))

    def _restore_shown(self) -> None:
        """Volta à pasta e ao método dos artigos que continuam no ecrã."""
        self.folder, method = self._shown
        if method is not None:
            self.method_combo.blockSignals(True)
            self.method_combo.setCurrentIndex(self.method_combo.findData(method))
            self.method_combo.blockSignals(False)
            self.settings.setValue("method", method)

    def _set_busy(self, busy: bool) -> None:
        """Durante um trabalho em 2.º plano, as opções que não teriam efeito ficam desligadas."""
        if busy:
            self._set_actions_enabled(False)
            self.dup_btn.setEnabled(False)
        else:
            self._update_duplicates_button()
            for w in (self.search_mode, self.search, self.folder_btn):
                w.setEnabled(True)
        self.open_act.setEnabled(not busy)
        for w in (self.method_combo, self.k_spin, self.online_cb, self.lang_combo):
            w.setEnabled(not busy)
        self.ocr_cb.setEnabled(not busy and self.ocr_lang.count() > 0)
        self.ocr_lang.setEnabled(self.ocr_cb.isEnabled() and self.ocr_cb.isChecked())

    # ------------------------------------------------------------ completar no CrossRef
    def ask_complete(self) -> bool:
        """«Completar» pelo menu ou «Tentar de novo» no aviso. Com «Online» desligado, confirma antes de enviar dados."""
        if not self.online_cb.isChecked() and QMessageBox.question(
                self, tr(APP_NAME), tr("O modo online está desligado. Enviar mesmo assim ao CrossRef o DOI de cada artigo "
                                       "(ou o título e o primeiro autor)?")) != QMessageBox.Yes:
            return False
        return self.complete_references()

    def cancel_completion(self) -> None:
        if isinstance(self.worker, CompleteWorker):
            self.worker.cancelled = True
            self.cancel_complete_btn.setEnabled(False)

    def complete_references(self, client=None) -> bool:
        """Completa no CrossRef os metadados em falta de todos os artigos abertos."""
        if not self.articles or self.thread is not None:
            return False
        self.preview.flush()
        self._set_busy(True)
        self.progress.setRange(0, 0)
        self.progress.show()
        self.retry_btn.setEnabled(False)
        self.cancel_complete_btn.setEnabled(True)
        self.cancel_complete_btn.show()
        self.statusBar().showMessage(tr("A completar referências no CrossRef"))
        self.thread = QThread(self)
        self.worker = CompleteWorker(self.articles, self.store, client)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self._on_progress)
        self.worker.finished.connect(self._on_completed)
        self.worker.finished.connect(self.thread.quit)
        self.thread.finished.connect(self._on_thread_done)
        self.thread.start()
        return True

    def _on_completed(self, report: CompletionReport, show: bool = True) -> str:
        self._set_actions_enabled(True)
        for p in self.panels:
            for a in report.updated:
                p.model.refresh(a)
        current = self.preview.article
        if current is not None and current in report.updated:
            if self.preview.has_edits():
                self.preview.save_metadata()  # corrigido entretanto: a correção vale mais que o CrossRef
            self.preview.title.setText(current.display_title)
            self.preview._fill_form()
        if report.updated:
            self.duplicate_groups = find_duplicates(self.articles)  # um DOI novo pode revelar repetidos
            self._update_duplicates_button()
            if self.graph_window is not None:
                self.graph_window.rebuild()
            if self.timeline_window is not None:
                self.timeline_window.rebuild()
        if report.updated:
            msg = plural(len(report.updated), "{n} referência completada no CrossRef ({f} campos preenchidos).",
                         "{n} referências completadas no CrossRef ({f} campos preenchidos).",
                         f=report.fields_filled)
        elif report.cancelled or report.unreached:
            msg = tr("Nenhuma referência foi completada.")
        else:
            msg = tr("Nenhuma referência precisava de dados novos do CrossRef.")
        if report.cancelled:
            msg = tr("Cancelado antes do fim.") + " " + msg
        if report.not_found:
            msg += "\n" + plural(report.not_found, "{n} artigo não foi encontrado (sem DOI ou título reconhecido).",
                                 "{n} artigos não foram encontrados (sem DOI ou título reconhecido).")
        if report.unreached:
            msg += "\n" + plural(report.unreached, "Sem ligação ao CrossRef: {n} artigo não foi consultado. Tente de novo mais tarde.",
                                 "Sem ligação ao CrossRef: {n} artigos não foram consultados. Tente de novo mais tarde.")
        elif report.offline:
            msg += "\n" + tr("Alguns pedidos falharam por falta de ligação à internet: tente de novo mais tarde.")
        if not report.cancelled:
            self._show_offline(report.offline)
        self.statusBar().showMessage(msg.replace("\n", " "))
        if show:
            QMessageBox.information(self, tr(APP_NAME), msg)
        return msg

    def _on_thread_done(self) -> None:
        self.thread.deleteLater()
        self.thread = None
        self.progress.hide()
        self.cancel_complete_btn.hide()
        self.retry_btn.setEnabled(True)
        analysed = self.pages.currentIndex() == 1
        self.pages.setCurrentIndex(0)
        self._set_busy(False)
        self._mark_pending()
        if analysed:
            (self.groups if self.articles else self.start_btn).setFocus()

    def show_help(self) -> None:
        HelpDialog(self).exec()

    def focus_search(self) -> None:
        self.search.setFocus()
        self.search.selectAll()

    def show_about(self, tab: int = 0) -> None:
        AboutDialog(self, start_tab=tab).exec()

    def _on_language_changed(self) -> None:
        code = self.lang_combo.currentData()
        self.settings.setValue("language", code)
        self.settings.sync()
        self.lang_hint_act.setVisible(code != language())
        if code == language():
            return
        # Pergunta já no idioma escolhido, que é o que a pessoa consegue ler.
        previous = language()
        set_language(code)
        # Se a resposta for «Não», o seletor já mostra a língua nova e a aplicação ainda a antiga.
        self.lang_hint.setText(tr("Muda ao reiniciar:") + " ")
        answer = QMessageBox.question(self, tr(APP_NAME),
                                      tr("O idioma muda quando a aplicação for reiniciada. Reiniciar agora?"))
        set_language(previous)
        if answer == QMessageBox.Yes:
            self.restart()

    def restart(self) -> None:
        """Reabre a aplicação (com a mesma pasta) para aplicar o novo idioma."""
        if getattr(sys, "frozen", False):
            program, args = sys.executable, []
        else:
            program, args = sys.executable, ["-m", "organizador"]
        if self.folder is not None:
            args.append(str(self.folder))
        if QProcess.startDetached(program, args):
            self.close()
            QApplication.quit()

    def _on_method_changed(self) -> None:
        # Muda de método: volta a agrupar a pasta aberta (os PDFs, o OCR e o CrossRef vêm da cache).
        if self.folder is not None and self.articles:
            self.start_analysis()

    def _on_failed(self, message: str) -> None:
        if self.articles:
            self._restore_shown()
        # Os botões tinham ficado desligados: sem isto era preciso reabrir a aplicação para tentar de novo.
        self._set_actions_enabled(bool(self.articles))
        self.reload_act.setEnabled(True)
        QMessageBox.critical(self, tr(APP_NAME), tr("A análise falhou:\n{message}", message=message))

    def _on_finished(self, articles: list, clusters: list) -> None:
        place = self._place() if self.folder is not None and self.folder == self._shown[0] else None
        self._return_to = None
        self.articles, self.clusters = articles, clusters
        self._applied = self._options()
        self._shown = (self.folder, self.method_combo.currentData())
        if self.thread is not None and isinstance(self.worker, AnalysisWorker):
            self._show_offline(self.worker.offline)
        self._pending_sizes.clear()
        self.set_watching(self.watch_act.isChecked())
        for win in list(self.windows.values()):
            win.close()
            win.deleteLater()
        self.windows.clear()
        # O QTabWidget só retira os separadores: sem os apagar, cada análise guardava em memória a anterior.
        old_tabs = [self.tabs.widget(i) for i in range(self.tabs.count())]
        self.tabs.clear()
        for w in old_tabs:
            w.deleteLater()
        self.results_panel = None
        self.results_btn.hide()
        self.search_index = SearchIndex(articles)
        self.groups.clear()
        self.panels = []
        self.preview.set_article(None)
        if not articles:
            if self.graph_window is not None:
                self.graph_window.close()
            if self.timeline_window is not None:
                self.timeline_window.close()
            self.duplicate_groups = []
            self._update_duplicates_button()
            self._refresh_tag_list()
            self._set_actions_enabled(False)
            self.reload_act.setEnabled(True)  # para tentar de novo depois de lá pôr os PDFs
            self.statusBar().showMessage(tr("Não foram encontrados PDFs nesta pasta."))
            self._show_offline(False)
            self._show_welcome(empty=self.folder)
            return
        for c in clusters:
            panel = ThemePanel(c, groups=clusters)
            panel.article_selected.connect(self.preview.set_article)
            panel.detach_requested.connect(self.detach)
            panel.export_requested.connect(self._export)
            panel.rename_requested.connect(self.rename_group)
            panel.markdown_requested.connect(lambda arts, label: self.export_markdown(arts, label))
            panel.tag_requested.connect(self.ask_tag)
            panel.move_requested.connect(self.move_to_group)
            panel.review_requested.connect(self.mark_reviewed)
            panel.clear_filter_requested.connect(self.clear_filter)
            panel.set_filter(self.search.text() if self.search_mode.currentData() == "meta" else "")
            self.panels.append(panel)
            self.tabs.addTab(panel, self._tab_text(panel))
            item = QListWidgetItem()
            self.groups.addItem(item)
            self._refresh_group_item(len(self.panels) - 1)
        self._set_tab_order()
        self.groups.setCurrentRow(0)
        self._refresh_counts()
        self._refresh_tag_list()
        self._set_actions_enabled(True)
        self.duplicate_groups = find_duplicates(articles)
        self._update_duplicates_button()
        if self.graph_window is not None:
            self.graph_window.set_data(articles, clusters, self.folder)
        if self.timeline_window is not None:
            self.timeline_window.set_data(articles, clusters, self.folder)
        n_ok = sum(1 for a in articles if a.metadata.source == "crossref")
        n_reviewed = sum(1 for a in articles if a.metadata.source == "revisto")
        n_bad = sum(1 for a in articles if a.error or a.needs_ocr)
        n_ocr = sum(1 for a in articles if a.ocr_used)
        n_manual = sum(1 for a in articles if a.metadata.source == "manual")
        msg = tr("{n} artigos em {k} grupos · {ok} com metadados do CrossRef",
                 n=len(articles), k=len(clusters), ok=n_ok)
        if n_ocr:
            msg += plural(n_ocr, " · {n} lido por OCR", " · {n} lidos por OCR")
        if n_manual:
            msg += tr(" · {n} com correções guardadas", n=n_manual)
        if n_reviewed:
            msg += plural(n_reviewed, " · {n} revisto", " · {n} revistos")
        n_named = sum(1 for c in clusters if c.renamed)
        if n_named:
            msg += plural(n_named, " · {n} grupo com nome próprio", " · {n} grupos com nome próprio")
        if n_bad:
            msg += tr(" · {n} sem texto legível", n=n_bad)
        if self.duplicate_groups:
            msg += plural(len(self.duplicate_groups), " · {n} artigo repetido", " · {n} artigos repetidos")
        n_notes = sum(1 for a in articles if a.note)
        if n_notes:
            msg += plural(n_notes, " · {n} com nota", " · {n} com notas")
        self._summary = msg
        self.statusBar().showMessage(msg)
        if place is not None:
            self._restore_place(*place)
        if self.search_mode.currentData() == "text" and self.search.text().strip():
            self.run_text_search()

    def _set_tab_order(self) -> None:
        """Tab: grupos, depois o que está no meio da janela, depois a pré-visualização."""
        last = self.tag_list
        for w in [w for p in self.panels for w in p.focus_chain]:
            QWidget.setTabOrder(last, w)
            last = w

    def _place(self) -> tuple:
        """O que estava aberto: artigo e página, e as janelas temáticas (artigos e posição)."""
        current = self.preview.article
        article = (current.path, self.preview.page_no) if current is not None else self._return_to
        windows = [({a.path for a in p.cluster.articles}, w.geometry()) for p, w in self.windows.items()]
        return article, windows

    def _restore_place(self, article: tuple[Path, int] | None, windows: list) -> None:
        """Depois de reanalisar a mesma pasta, reabre as janelas dos grupos que se mantêm e o artigo."""
        for paths, geometry in windows:
            def overlap(p: ThemePanel) -> float:
                now = {a.path for a in p.cluster.articles}
                return len(now & paths) / max(1, len(now | paths))
            free = [p for p in self.panels if p not in self.windows]
            best = max(free, key=overlap, default=None)
            if best is not None and overlap(best) >= 0.5:  # o mesmo critério dos nomes dos grupos
                self.detach(best, geometry)
        if article is None:
            return
        path, page = article
        for panel in self.panels:
            row = next((i for i, a in enumerate(panel.model.articles)
                        if a.path == path and id(a) not in panel.model.secondary), None)
            if row is None:
                continue
            if panel not in self.windows:
                self.tabs.setCurrentWidget(panel)
            index = panel.proxy.mapFromSource(panel.model.index(row, 0))
            if index.isValid():
                select_row(panel.table, index.row())
                panel.table.scrollTo(index)
            else:  # escondido pelo filtro, que se mantém
                self.preview.set_article(panel.model.articles[row])
            self.preview.go(page)
            return

    # ------------------------------------------------------------ grupos
    @staticmethod
    def _tab_text(panel: ThemePanel) -> str:
        return f"{panel.cluster.label}  ({panel.count_text()})"

    def _refresh_group_item(self, row: int) -> None:
        c = self.panels[row].cluster
        item = self.groups.item(row)
        n = len(c.all_articles)
        count = plural(n, "{n} artigo", "{n} artigos").replace(str(n), self.panels[row].count_text(), 1)
        item.setText(f"{'✎ ' if c.renamed else ''}{c.label}\n{count}")
        tip = f"{c.label}\n" + ", ".join(c.terms)
        if c.renamed:
            tip += tr("\n(nome automático: {auto})", auto=c.auto_label)
        item.setToolTip(plain_tooltip(tip + tr("\n\nDuplo clique para renomear")))

    def rename_current(self) -> None:
        row = self.groups.currentRow()
        if 0 <= row < len(self.panels):
            self.rename_group(self.panels[row])

    def rename_group(self, panel: ThemePanel, name: str | None = None) -> None:
        """Muda o nome de um grupo. Um nome vazio repõe o nome automático."""
        c = panel.cluster
        if name is None:
            name, ok = QInputDialog.getText(
                self, tr("Renomear grupo"),
                tr("Nome do grupo (deixe vazio para repor o automático):\n«{name}»", name=c.auto_label or c.label),
                text=c.label)
            if not ok:
                return
        name = " ".join(name.split())
        auto = c.auto_label or c.label
        c.auto_label = auto
        c.label = name or auto
        keys = {a.key for a in c.all_articles if a.key}
        if not self.store.save_group_name(keys, c.label if c.renamed else ""):
            QMessageBox.warning(self, tr(APP_NAME), tr("Não foi possível guardar o nome do grupo em disco."))
        panel.header.setText(heading(c.label))
        panel.table.setAccessibleName(tr("Artigos do grupo {name}", name=c.label))
        idx = self.tabs.indexOf(panel)
        if idx >= 0:
            self.tabs.setTabText(idx, self._tab_text(panel))
        if panel in self.windows:
            self.windows[panel].update_title()
        self._refresh_group_item(self.panels.index(panel))
        if self.results_panel is not None:
            self.results_panel.refresh_groups()
        if self.graph_window is not None:
            self.graph_window.refresh_legend()
        if self.timeline_window is not None:
            self.timeline_window.redraw()  # nomes dos grupos na legenda

    def move_to_group(self, articles: list[Article], target: Cluster | None) -> int:
        """Muda artigos de grupo à mão (``None``: de volta ao grupo da análise). Fica guardado."""
        if not articles or self.thread is not None:
            return 0
        self.preview.flush()
        before = [id(c) for c in self.clusters]
        moved, stored = move_articles(articles, target, self.clusters, self.articles, self.store)
        if not moved:
            return 0
        self._after_files_changed(structure_changed=[id(c) for c in self.clusters] != before)
        if self.results_panel is not None:
            self.results_panel.refresh_groups()
        if target is None:
            msg = plural(len(moved), "{n} artigo voltou ao grupo automático.", "{n} artigos voltaram ao grupo automático.")
        else:
            msg = plural(len(moved), "{n} artigo passou para «{group}».", "{n} artigos passaram para «{group}».",
                         group=target.label)
        self.statusBar().showMessage(msg)
        if not stored:
            QMessageBox.warning(self, tr(APP_NAME), tr("A mudança de grupo foi feita, mas não foi possível guardá-la em "
                                                       "disco:\n{file}", file=self.store.moves_file))
        return len(moved)

    def mark_reviewed(self, articles: list[Article]) -> int:
        """Os metadados estimados destes artigos estão certos: deixam de pedir revisão."""
        self.preview.flush()
        todo = [a for a in articles if a.metadata.source == "heurística" and not a.error]
        stored = True
        for a in todo:
            a.metadata.source = "revisto"
            if a.key:
                stored = self.store.save_edit(a.key, a.metadata, a.path) and stored
        if not todo:
            return 0
        if any(a is self.preview.article for a in todo):
            self.preview._fill_form()
        self._refresh_metadata(todo)
        self.statusBar().showMessage(plural(len(todo), "{n} artigo marcado como revisto.",
                                            "{n} artigos marcados como revistos."))
        if not stored:
            self._on_edits_not_stored(todo[0])
        return len(todo)

    def group_of(self, article: Article) -> str:
        """Nome do tema principal do artigo."""
        if 0 <= article.cluster < len(self.clusters):
            return self.clusters[article.cluster].label
        return ""

    # ------------------------------------------------------------ pesquisa
    def _on_search_mode(self) -> None:
        text_mode = self.search_mode.currentData() == "text"
        self.search.setPlaceholderText(tr("Palavras ou \"expressão exata\"… (Enter)") if text_mode
                                       else tr("Filtrar por título, autor, palavra-chave…"))
        self._apply_filter("" if text_mode else self.search.text())
        if text_mode:
            self.run_text_search()
        elif self.results_panel is not None:
            self.tabs.removeTab(self.tabs.indexOf(self.results_panel))
            self.results_panel.deleteLater()
            self.results_panel = None
            self.results_btn.hide()

    def _on_search_text(self, text: str) -> None:
        if self.search_mode.currentData() == "text":
            self.search_timer.start()
        else:
            self._apply_filter(text)

    def run_text_search(self) -> None:
        self.search_timer.stop()
        if self.search_mode.currentData() != "text" or self.search_index is None:
            return
        query = self.search.text().strip()
        if self.results_panel is None:
            self.results_panel = SearchResultsPanel(self.group_of)
            self.results_panel.page_requested.connect(self._open_search_hit)
            self.results_panel.export_requested.connect(lambda arts: self._export(arts, tr("pesquisa")))
            self.tabs.insertTab(0, self.results_panel, tr("🔍  Pesquisa"))
        parsed = parse_search(query)
        hits = self.search_index.search(parsed) if query else []
        self.results_panel.show_results(query, hits, highlight_terms(query), parsed)
        self.results_btn.setText(tr("🔍  Pesquisa ({n})", n=len(hits)))
        self.results_btn.show()
        self._show_results()

    def _show_results(self) -> None:
        if self.results_panel is not None:
            self.tabs.setCurrentWidget(self.results_panel)
            self._on_tab(self.tabs.currentIndex())

    def _open_search_hit(self, article: Article, page: int, terms: list) -> None:
        if page == NOTE_PAGE:
            self.preview.show_note(article)
        else:
            self.preview.show_page(article, page, terms)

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
        on_results = panel is not None and panel is self.results_panel
        self.results_btn.setChecked(on_results)
        if panel in self.panels or on_results:
            self.groups.blockSignals(True)
            # Nos resultados nenhum grupo fica escolhido: clicar em qualquer um deles abre-o.
            self.groups.setCurrentRow(-1 if on_results else self.panels.index(panel))
            self.groups.blockSignals(False)

    def detach(self, panel, geometry=None) -> None:
        if not isinstance(panel, ThemePanel) or panel in self.windows:
            return
        self.tabs.removeTab(self.tabs.indexOf(panel))
        win = ThemeWindow(panel, self)
        win.closed.connect(self._reattach)
        self.windows[panel] = win
        if geometry is not None:  # reaberta depois de reanalisar: no mesmo sítio, sem roubar o foco
            win.setGeometry(geometry)
            win.setAttribute(Qt.WA_ShowWithoutActivating)
        win.show()
        panel.show()

    def _reattach(self, panel: ThemePanel) -> None:
        self.windows.pop(panel, None)
        idx = self.panels.index(panel)
        # Repõe o separador na posição original.
        pos = sum(1 for p in self.panels[:idx] if p not in self.windows)
        # Sem panel.show(): o separador mostra-o quando for escolhido. Mostrá-lo já punha-o por baixo do atual.
        self.tabs.insertTab(pos, panel, self._tab_text(panel))
        self._set_tab_order()

    def _apply_filter(self, text: str) -> None:
        for p in self.panels:
            p.set_filter(text)
        self._refresh_counts()

    def _refresh_counts(self) -> None:
        """Números dos grupos e mensagem das tabelas vazias, de acordo com o filtro."""
        text = self.search.text().strip()
        matches = len({id(a) for p in self.panels if p.filtering() for a in p.visible_articles()})
        for row, p in enumerate(self.panels):
            self._refresh_group_item(row)
            index = self.tabs.indexOf(p)
            if index >= 0:
                self.tabs.setTabText(index, self._tab_text(p))
            p.show_empty_message(text, matches)
            p.refresh_symbols()

    def clear_filter(self) -> None:
        self.search.clear()
        self.search.setFocus()

    def _on_edits_not_stored(self, _article: Article) -> None:
        QMessageBox.warning(self, tr(APP_NAME), tr("As alterações foram aplicadas, mas não foi possível "
                                                   "guardá-las em disco:\n{file}", file=self.store.edits_file))

    def _on_metadata_changed(self, article: Article) -> None:
        self._refresh_metadata([article])

    def _refresh_metadata(self, articles: list[Article]) -> None:
        # Uma correção (DOI, título) pode criar ou desfazer um duplicado.
        before = {id(a) for g in self.duplicate_groups for a in g}
        self.duplicate_groups = find_duplicates(self.articles)
        after = {id(a) for g in self.duplicate_groups for a in g}
        changed = [a for a in self.articles if id(a) in before ^ after] + articles
        for p in self.panels:
            for a in changed:
                p.model.refresh(a)
        self._refresh_counts()
        self._update_duplicates_button()
        if self.graph_window is not None:
            self.graph_window.rebuild()  # autores ou palavras-chave corrigidos
        if self.timeline_window is not None:
            self.timeline_window.rebuild()  # ano corrigido

    def _on_note_changed(self, article: Article) -> None:
        for p in self.panels:
            p.model.refresh(article)
        self._refresh_counts()

    # ------------------------------------------------------------ etiquetas
    def _refresh_tag_list(self) -> None:
        counts: dict[str, int] = {}
        names: dict[str, str] = {}
        for a in self.articles:
            for t in a.tags:
                counts[t.lower()] = counts.get(t.lower(), 0) + 1
                names.setdefault(t.lower(), t)
        self.tag_list.clear()
        for k in sorted(counts, key=lambda k: (-counts[k], k)):
            item = QListWidgetItem(f"🏷 {names[k]}  ({counts[k]})")
            item.setData(Qt.UserRole, names[k])
            self.tag_list.addItem(item)
        self.tag_list.setVisible(bool(counts))
        self.tag_title.setVisible(bool(counts))

    def _on_tag_clicked(self, item: QListWidgetItem) -> None:
        needle = "#" + item.data(Qt.UserRole).lower()
        if self.search_mode.currentData() != "meta":
            self.search_mode.setCurrentIndex(self.search_mode.findData("meta"))
        self.search.setText("" if self.search.text().strip().lower() == needle else needle)

    def ask_tag(self, articles: list[Article]) -> None:
        if not articles:
            QMessageBox.information(self, tr(APP_NAME), tr("Selecione um ou mais artigos na tabela (Ctrl+clique para vários)."))
            return
        known = self.store.known_tags()
        text, ok = QInputDialog.getText(
            self, tr("Etiquetar"),
            plural(len(articles), "Etiquetas a juntar a {n} artigo (separadas por vírgulas):",
                   "Etiquetas a juntar a {n} artigos (separadas por vírgulas):")
            + (tr("\nJá usadas: {tags}", tags=", ".join(known[:12])) if known else ""))
        if ok and text.strip():
            self.tag_articles(articles, parse_tags(text))

    def tag_articles(self, articles: list[Article], tags: list[str], remove: bool = False) -> int:
        """Junta (ou tira) etiquetas a vários artigos. Devolve quantos mudaram."""
        changed = 0
        lowered = {t.lower() for t in tags}
        for a in articles:
            new = [t for t in a.tags if t.lower() not in lowered] if remove else parse_tags(", ".join(a.tags + tags))
            if new != a.tags:
                a.tags = new
                if a.key:
                    self.store.save_tags(a.key, new, a.path)
                changed += 1
                self._on_tags_changed(a, refresh_list=False)
        self._refresh_counts()
        self._refresh_tag_list()
        if self.preview.article in articles:
            self.preview._fill_tags()
            self.preview.tabs.setTabText(2, self.preview._note_tab_text())
        return changed

    def _on_tags_changed(self, article: Article, refresh_list: bool = True) -> None:
        for p in self.panels:
            p.model.refresh(article)
            p.set_filter(p.proxy._needle)  # a etiqueta pode fazer o artigo entrar ou sair do filtro
        if refresh_list:
            self._refresh_counts()
            self._refresh_tag_list()

    # ------------------------------------------------------------ duplicados
    def _update_duplicates_button(self) -> None:
        n = len(self.duplicate_groups)
        self.dup_btn.setText(tr("⧉  Duplicados ({n})", n=n) if n else tr("⧉  Duplicados"))
        self.dup_btn.setEnabled(n > 0)

    def show_duplicates(self, modal: bool = True) -> DuplicatesDialog | None:
        if not self.duplicate_groups:
            return None
        dlg = DuplicatesDialog(self.duplicate_groups, self.folder, self)
        dlg.article_requested.connect(self.select_article)
        dlg.about_to_move.connect(self._release_preview)
        dlg.files_moved.connect(self._on_duplicates_moved)
        if modal:
            dlg.exec()
        return dlg

    def _release_preview(self) -> None:
        """Fecha o PDF aberto (o Windows não o deixava mover) e guarda o sítio para lá voltar."""
        current = self.preview.article
        if current is not None:
            self._return_to = (current.path, self.preview.page_no)
        self.preview.set_article(None)

    def _on_duplicates_moved(self, moved: list) -> None:
        self.statusBar().showMessage(plural(len(moved), "{n} cópia posta de parte em «{folder}»",
                                            "{n} cópias postas de parte em «{folder}»", folder="_Duplicados"))
        QTimer.singleShot(0, self.start_analysis)

    def select_article(self, article: Article) -> None:
        """Mostra o artigo no seu grupo principal e abre-o na pré-visualização."""
        for panel in self.panels:
            model = panel.model
            ids = [id(a) for a in model.articles]
            if id(article) in ids and id(article) not in model.secondary:
                self._on_group_row(self.panels.index(panel))
                if panel not in self.windows:
                    self.tabs.setCurrentWidget(panel)
                row = ids.index(id(article))
                index = panel.proxy.mapFromSource(model.index(row, 0))
                if not index.isValid() and self.search_mode.currentData() == "meta":
                    self.search.clear()  # o filtro escondia o artigo
                    index = panel.proxy.mapFromSource(model.index(row, 0))
                select_row(panel.table, index.row())
                panel.table.scrollTo(index)
                break
        self.preview.set_article(article)

    # ------------------------------------------------------------ grafos
    def show_graphs(self) -> GraphWindow | None:
        if not self.articles:
            return None
        if self.graph_window is None:
            self.graph_window = GraphWindow(self.articles, self.clusters, self.group_of, self.folder, self)
            self.graph_window.article_requested.connect(self._open_from_graph)
            self.graph_window.destroyed.connect(lambda: setattr(self, "graph_window", None))
            self.graph_window.setAttribute(Qt.WA_DeleteOnClose)
        self.graph_window.show()
        self.graph_window.raise_()
        self.graph_window.activateWindow()
        return self.graph_window

    def show_timeline(self) -> TimelineWindow | None:
        if not self.articles:
            return None
        if self.timeline_window is None:
            self.timeline_window = TimelineWindow(self.articles, self.clusters, self.folder, self)
            self.timeline_window.article_requested.connect(self._open_from_graph)
            self.timeline_window.destroyed.connect(lambda: setattr(self, "timeline_window", None))
            self.timeline_window.setAttribute(Qt.WA_DeleteOnClose)
        self.timeline_window.show()
        self.timeline_window.raise_()
        self.timeline_window.activateWindow()
        return self.timeline_window

    def _open_from_graph(self, article: Article) -> None:
        self.select_article(article)
        self.raise_()
        self.activateWindow()

    # ------------------------------------------------------------ exportação
    def export_all(self) -> None:
        self._export(self.articles, tr("artigos"))

    def export_per_group(self, folder: Path | None = None, fmt: str = "ris") -> list:
        """Um ficheiro por grupo (RIS, BibTeX ou CSL-JSON). Com ``folder`` dado não mostra diálogos."""
        if not self.clusters:
            return []
        self.preview.flush()
        name = FORMATS[fmt][1]
        interactive = folder is None
        if interactive:
            start = self.settings.value("ris_folder", str(self.folder or Path.home()))
            chosen = QFileDialog.getExistingDirectory(
                self, tr("Pasta para os ficheiros {format} (um por grupo)", format=name), start)
            if not chosen:
                return []
            folder = Path(chosen)
            self.settings.setValue("ris_folder", str(folder))
            existing = sorted(f for _c, f in per_group_names(self.clusters, fmt) if (folder / f).exists())
            if existing and QMessageBox.question(
                    self, tr(APP_NAME),
                    tr("{n} ficheiro(s) {format} com o mesmo nome já existem nesta pasta e serão substituídos:\n"
                       "{files}\n\nContinuar?", n=len(existing), format=name, files="\n".join(existing[:8]))
            ) != QMessageBox.Yes:
                return []
        try:
            written = write_per_group(self.clusters, folder, fmt)
        except OSError as exc:
            if interactive:
                QMessageBox.critical(self, tr(APP_NAME), tr("Não foi possível escrever os ficheiros:\n{error}", error=exc))
            return []
        if interactive:
            lines = "\n".join(f"• {p.name}  ({n})" for p, n in written)
            msg = tr("{n} ficheiros {format} criados em:\n{folder}\n\n{lines}", n=len(written), format=name,
                     folder=folder, lines=lines)
            QMessageBox.information(self, tr(APP_NAME), msg + "\n\n" + self._import_hint(fmt, per_group=True))
        return written

    @staticmethod
    def _import_hint(fmt: str, per_group: bool = False) -> str:
        if fmt == "bibtex":
            return tr("Em LaTeX: \\bibliography ou \\addbibresource (BibLaTeX). No Zotero: "
                      "Ficheiro › Importar…; no JabRef: Ficheiro › Abrir. O grupo vai no campo «groups» e a nota "
                      "pessoal em «annote».")
        if fmt == "csljson":
            return tr("No Zotero: Ficheiro › Importar…; no Pandoc/Quarto: --bibliography=ficheiro.json. "
                      "As etiquetas vão em «keyword» e a nota pessoal em «note».")
        if per_group:
            return tr("Cada referência leva o nome do grupo no campo «Label» do EndNote. Pode importar cada "
                      "ficheiro para um grupo do EndNote (File › Import › File…, com «Reference Manager (RIS)»).")
        return tr("No EndNote: Ficheiro › Importar › Ficheiro, com a opção «Reference Manager (RIS)» "
                  "e codificação UTF-8.")

    # ------------------------------------------------------------ Markdown
    def _progress_dialog(self, title: str):
        dlg = QProgressDialog(title, tr("Cancelar"), 0, 0, self)
        dlg.setWindowTitle(tr(APP_NAME))
        dlg.setWindowModality(Qt.WindowModal)
        dlg.setMinimumDuration(400)

        def step(done: int, total: int, name: str) -> bool:
            dlg.setMaximum(total)
            dlg.setValue(done)
            if name:
                dlg.setLabelText(f"{title}\n{name}")
            QApplication.processEvents()
            return not dlg.wasCanceled()
        return dlg, step

    def _choose_md_folder(self) -> Path | None:
        start = self.settings.value("md_folder", str(self.folder or Path.home()))
        chosen = QFileDialog.getExistingDirectory(self, tr("Pasta para os ficheiros Markdown"), start)
        if not chosen:
            return None
        self.settings.setValue("md_folder", chosen)
        return Path(chosen)

    def export_markdown(self, articles: list[Article], group: str = "", folder: Path | None = None) -> list[Path]:
        """Converte artigos para .md (um ficheiro por artigo). Sem ``folder`` pergunta a pasta."""
        if not articles:
            return []
        self.preview.flush()
        interactive = folder is None
        folder = folder or self._choose_md_folder()
        if folder is None:
            return []
        dlg, step = self._progress_dialog(tr("A converter para Markdown…")) if interactive else (None, None)
        try:
            files = write_markdown(articles, folder, group_of=lambda a: self.group_of(a) or group, progress=step)
        except OSError as exc:
            if interactive:
                QMessageBox.critical(self, tr(APP_NAME), tr("Não foi possível escrever os ficheiros:\n{error}", error=exc))
            return []
        finally:
            if dlg:
                dlg.close()
        if interactive:
            self._markdown_done(len(files), folder)
        return files

    def export_markdown_per_group(self, folder: Path | None = None) -> list:
        if not self.clusters:
            return []
        self.preview.flush()
        interactive = folder is None
        folder = folder or self._choose_md_folder()
        if folder is None:
            return []
        dlg, step = self._progress_dialog(tr("A converter para Markdown…")) if interactive else (None, None)
        try:
            result = write_markdown_per_group(self.clusters, folder, progress=step)
        except OSError as exc:
            if interactive:
                QMessageBox.critical(self, tr(APP_NAME), tr("Não foi possível escrever os ficheiros:\n{error}", error=exc))
            return []
        finally:
            if dlg:
                dlg.close()
        if interactive:
            self._markdown_done(sum(n for _, n in result), folder)
        return result

    def _markdown_done(self, n: int, folder: Path) -> None:
        box = QMessageBox(QMessageBox.Information, tr(APP_NAME),
                          tr("{n} ficheiro(s) Markdown criados em:\n{folder}\n\nCada ficheiro tem os metadados "
                             "(com as suas correções) num cabeçalho YAML, o resumo e o texto integral do artigo.",
                             n=n, folder=folder), QMessageBox.Ok, self)
        open_btn = box.addButton(tr("Abrir pasta"), QMessageBox.ActionRole)
        box.exec()
        if box.clickedButton() is open_btn:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def _export(self, articles: list[Article], suggested: str, target: Path | None = None) -> int:
        """Exporta referências em RIS, BibTeX ou CSL-JSON (pelo tipo escolhido ou pela extensão de ``target``).

        Com ``target`` dado não mostra diálogos (uso programático). Devolve o n.º de registos."""
        if not articles:
            return 0
        self.preview.flush()
        interactive = target is None
        if interactive:
            safe = "".join(ch for ch in suggested if ch.isalnum() or ch in " _-").strip() or tr("artigos")
            last = self.settings.value("export_format", "ris")
            last = last if last in FORMATS else "ris"
            filters = [file_filter(f) for f in FORMATS]
            start = str((self.folder or Path.home()) / f"{safe}{FORMATS[last][0]}")
            chosen, selected = QFileDialog.getSaveFileName(self, tr("Exportar referências"), start,
                                                           ";;".join(filters), file_filter(last))
            if not chosen:
                return 0
            target = Path(chosen)
            fmt = next((f for f in FORMATS if file_filter(f) == selected), last)
            if format_from_path(target, ""):
                fmt = format_from_path(target)  # a extensão escrita pelo utilizador manda
            else:
                # O diálogo do Windows nem sempre acrescenta a extensão do tipo escolhido.
                target = target.with_name(target.name + FORMATS[fmt][0])
                # O diálogo só confirmou o nome sem extensão.
                if target.exists() and QMessageBox.question(
                        self, tr(APP_NAME), tr("«{name}» já existe. Substituir?", name=target.name)
                ) != QMessageBox.Yes:
                    return 0
            self.settings.setValue("export_format", fmt)
        else:
            fmt = format_from_path(target)
        try:
            n = write_references(articles, target, fmt, group_of=self.group_of)
        except OSError as exc:
            if interactive:
                QMessageBox.critical(self, tr(APP_NAME), tr("Não foi possível escrever o ficheiro:\n{error}", error=exc))
            return 0
        if not interactive:
            return n
        skipped = sum(1 for a in articles if not a.error) - n
        unchecked = sum(1 for a in articles if a.metadata.source == "heurística" and not a.error)
        msg = tr("{n} referências exportadas para:\n{target}", n=n, target=target)
        if unchecked:
            msg += tr("\n\n{n} têm metadados estimados a partir do PDF (sem DOI/CrossRef). "
                      "Convém revê-las no gestor de referências, ou usar antes «Exportar › Completar "
                      "referências no CrossRef».", n=unchecked)
        if skipped:
            msg += plural(skipped, "\n\n{n} cópia repetida não foi exportada (ver «Duplicados»).",
                          "\n\n{n} cópias repetidas não foram exportadas (ver «Duplicados»).")
        QMessageBox.information(self, tr(APP_NAME), msg + "\n\n" + self._import_hint(fmt))
        return n

    def _set_actions_enabled(self, on: bool) -> None:
        self.rename_act.setEnabled(on)
        for act in (self.reload_act, self.export_all_act, self.export_groups_act, self.export_groups_bib_act,
                    self.export_groups_csl_act, self.export_md_act, self.graph_act,
                    self.timeline_act,
                    self.complete_act):
            act.setEnabled(on)
        self.export_btn.setEnabled(on)

    # ------------------------------------------------------------ renomear PDFs (0.16.0)
    def rename_pdfs(self, pattern: str | None = None, ascii_only: bool | None = None,
                    articles: list[Article] | None = None):
        """Renomeia os PDFs pelo padrão. Sem ``pattern`` mostra a janela de pré-visualização e confirmação."""
        articles = [a for a in (articles if articles is not None else self.articles) if not a.error]
        if not articles or self.thread is not None:
            return None
        self.preview.flush()
        interactive = pattern is None
        if interactive:
            dlg = RenameDialog(articles, self.settings.value("rename_pattern", DEFAULT_PATTERN),
                               self.settings.value("rename_ascii", False, type=bool), self)
            if dlg.exec() != RenameDialog.Accepted:
                return None
            self.settings.setValue("rename_pattern", dlg.pattern_text)
            self.settings.setValue("rename_ascii", dlg.ascii_cb.isChecked())
            plans = dlg.selected_plans()
        else:
            plans = [p for p in plan_renames(articles, pattern, bool(ascii_only)) if p.changes]
        if not plans:
            return None
        current = self.preview.article
        self.preview.set_article(None)  # o PDF aberto na pré-visualização não pode ser renomeado no Windows
        self._pause_watching()
        result = apply_renames(plans, self.store)
        self._after_files_changed()
        self.preview.set_article(current)
        msg = plural(len(result.renamed), "{n} PDF renomeado.", "{n} PDFs renomeados.")
        if result.failed:
            msg += plural(len(result.failed), " {n} não foi possível renomear (aberto noutro programa?).",
                          " {n} não foi possível renomear (abertos noutro programa?).")
        self.statusBar().showMessage(msg)
        if interactive and result.failed:
            details = "\n".join(f"• {a.path.name}: {err}" for a, err in result.failed[:10])
            QMessageBox.warning(self, tr(APP_NAME), msg + "\n\n" + details)
        return result

    def undo_last_rename(self):
        if self.thread is not None or not self.store.last_rename_batch():
            return None
        current = self.preview.article
        self.preview.set_article(None)
        self._pause_watching()
        result = undo_renames(self.store, self.articles)
        self._after_files_changed()
        self.preview.set_article(current)
        msg = plural(len(result.renamed), "{n} PDF voltou ao nome anterior.", "{n} PDFs voltaram ao nome anterior.")
        if result.failed:
            msg += plural(len(result.failed), " {n} já não estava onde ficou.", " {n} já não estavam onde ficaram.")
        self.statusBar().showMessage(msg)
        return result

    def _after_files_changed(self, structure_changed: bool = False) -> None:
        """Atualiza a janela depois de renomear, juntar ou retirar PDFs, sem refazer a análise."""
        if structure_changed:
            applied = self._applied
            self._on_finished(self.articles, self.clusters)
            self._applied = applied  # não houve análise: o que estava por aplicar continua por aplicar
            self._mark_pending()
            return
        for row, panel in enumerate(self.panels):
            panel.refresh()
            index = self.tabs.indexOf(panel)
            if index >= 0:
                self.tabs.setTabText(index, self._tab_text(panel))
            elif panel in self.windows:
                self.windows[panel].update_title()
            self._refresh_group_item(row)
        self._refresh_counts()
        self.search_index = SearchIndex(self.articles)
        self.duplicate_groups = find_duplicates(self.articles)
        self._update_duplicates_button()
        self._refresh_tag_list()
        if self.graph_window is not None:
            self.graph_window.set_data(self.articles, self.clusters, self.folder)
        if self.timeline_window is not None:
            self.timeline_window.set_data(self.articles, self.clusters, self.folder)
        self.set_watching(self.watch_act.isChecked())

    # ------------------------------------------------------------ vigiar a pasta (0.16.0)
    def set_watching(self, on: bool) -> None:
        self.settings.setValue("watch_folder", bool(on))
        dirs = self.fs_watcher.directories()
        if dirs:
            self.fs_watcher.removePaths(dirs)
        if not on or self.folder is None or not self.folder.is_dir():
            self.watch_timer.stop()
            return
        from ..duplicates import DUPLICATES_FOLDER
        folders = [self.folder] + [p for p in self.folder.rglob("*") if p.is_dir()
                                   and DUPLICATES_FOLDER.lower() not in (x.lower() for x in p.relative_to(self.folder).parts)]
        self.fs_watcher.addPaths([str(p) for p in folders[:500]])

    def _pause_watching(self) -> None:
        # As mudanças feitas pela própria app não contam como PDFs novos.
        self.watch_timer.stop()
        dirs = self.fs_watcher.directories()
        if dirs:
            self.fs_watcher.removePaths(dirs)

    def check_folder(self) -> bool:
        """Procura PDFs novos ou apagados na pasta. Devolve True se começou a ler PDFs novos."""
        if self.folder is None or not self.watch_act.isChecked():
            return False
        if self.thread is not None or self.watch_thread is not None:
            self.watch_timer.start()  # há uma análise a correr: tenta mais tarde
            return False
        if not self.folder.is_dir():
            # Pasta de rede ou pen desligada: os PDFs não foram apagados, a lista fica como está.
            self.statusBar().showMessage(tr("A pasta {folder} não está acessível. A lista de artigos mantém-se.",
                                            folder=self.folder))
            return False
        self.set_watching(True)  # subpastas novas também passam a ser vigiadas
        gone = gone_articles(self.articles)
        if gone:
            emptied = remove_articles(gone, self.articles, self.clusters)
            if self.preview.article in gone:
                self.preview.set_article(None)
            self._after_files_changed(structure_changed=bool(emptied))
            self.statusBar().showMessage(plural(len(gone), "{n} PDF saiu da pasta e da lista.",
                                                "{n} PDFs saíram da pasta e da lista."))
        paths = new_pdfs(self.folder, {a.path for a in self.articles})
        ready = []
        for p in paths:
            try:
                size = p.stat().st_size
            except OSError:
                continue
            # Um PDF ainda a ser copiado ou descarregado muda de tamanho: espera que acabe.
            if size > 0 and self._pending_sizes.get(p) == size:
                ready.append(p)
            else:
                self._pending_sizes[p] = size
        if len(ready) < len(paths):
            self.watch_timer.start()
        if not ready:
            return False
        for p in ready:
            self._pending_sizes.pop(p, None)
        self.statusBar().showMessage(plural(len(ready), "A ler {n} PDF novo…", "A ler {n} PDFs novos…"))
        ocr_language = self.ocr_lang.currentData() if self.ocr_cb.isChecked() and self.ocr_cb.isEnabled() else None
        self.watch_thread = QThread(self)
        self.watch_worker = WatchWorker(ready, self.store, self.online_cb.isChecked(), ocr_language)
        self.watch_worker.moveToThread(self.watch_thread)
        self.watch_thread.started.connect(self.watch_worker.run)
        self.watch_worker.finished.connect(self._on_new_articles)
        self.watch_worker.finished.connect(self.watch_thread.quit)
        self.watch_thread.finished.connect(self._on_watch_thread_done)
        self.watch_thread.start()
        return True

    def _on_watch_thread_done(self) -> None:
        self.watch_thread.deleteLater()
        self.watch_thread = None

    def _on_new_articles(self, new: list) -> None:
        known = {a.path.resolve() for a in self.articles}
        # A pasta pode ter mudado enquanto os PDFs eram lidos: os da pasta anterior não entram nesta.
        new = [a for a in new if a.path.resolve() not in known and a.path.exists()
               and self.folder is not None and a.path.is_relative_to(self.folder)]
        if not new:
            return
        before = [id(c) for c in self.clusters]
        placements = add_new_articles(new, self.articles, self.clusters, self.store)
        self.last_placements = placements
        self._after_files_changed(structure_changed=[id(c) for c in self.clusters] != before)
        if self.watch_worker is not None and self.watch_worker.offline:
            self._show_offline(True)
        if len(placements) == 1:
            p = placements[0]
            msg = tr("PDF novo: «{name}» foi para o grupo «{group}».", name=p.article.display_title,
                     group=p.cluster.label)
        else:
            groups = sorted({p.cluster.label for p in placements})
            msg = plural(len(placements), "{n} PDF novo foi posto em: {groups}.",
                         "{n} PDFs novos foram postos em: {groups}.", groups="; ".join(groups))
        self.statusBar().showMessage(msg, 15000)

    def closeEvent(self, event):
        self.preview.set_article(None)  # guarda a nota ou as etiquetas acabadas de escrever
        self._pause_watching()
        self.hide()
        running = [(th, w) for th, w in ((self.thread, self.worker), (self.watch_thread, self.watch_worker))
                   if th is not None]
        for _th, worker in running:
            worker.cancelled = worker.closing = True
        for th, _worker in running:
            th.quit()
            th.wait(30000)  # acaba o artigo em curso (OCR ou CrossRef); fechar antes disso fazia a app falhar
        super().closeEvent(event)

