"""Painel de pré-visualização do PDF e edição dos metadados."""

from __future__ import annotations

import copy

import pymupdf as fitz
from PySide6.QtCore import QRectF, QTimer, QUrl, Qt, Signal
from PySide6.QtGui import QColor, QDesktopServices, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QFormLayout,
    QMessageBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME
from ..i18n import tr
from ..models import Article
from ..store import LocalStore


class PageView(QScrollArea):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setAlignment(Qt.AlignCenter)
        self.label = QLabel(tr("Selecione um artigo para ver a pré-visualização."))
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setObjectName("placeholder")
        self.setWidget(self.label)

    def show_image(self, image: QImage | None, message: str = "") -> None:
        if image is None:
            self.label.setPixmap(QPixmap())
            self.label.setText(message)
        else:
            self.label.setPixmap(QPixmap.fromImage(image))


class PreviewPanel(QWidget):
    """Mostra páginas do PDF selecionado e permite corrigir os metadados."""

    metadata_changed = Signal(object)  # Article
    export_requested = Signal(object)  # Article
    markdown_requested = Signal(object)  # Article
    note_changed = Signal(object)  # Article

    def __init__(self, store: LocalStore | None = None, parent=None):
        super().__init__(parent)
        self.store = store
        self.article: Article | None = None
        self.doc: fitz.Document | None = None
        self.page_no = 0
        self.zoom = 1.0
        self.highlights: list[str] = []

        self.title = QLabel(tr("Pré-visualização"))
        self.title.setObjectName("panelTitle")
        self.title.setWordWrap(True)

        # Barra de navegação
        self.prev_btn = QToolButton(text="◀")
        self.next_btn = QToolButton(text="▶")
        self.page_lbl = QLabel("–")
        self.zoom_out = QToolButton(text="−")
        self.zoom_in = QToolButton(text="+")
        self.open_btn = QPushButton(tr("Abrir PDF"))
        self.md_btn = QPushButton(tr("⇩ .md"))
        self.md_btn.setToolTip(tr("Converter este artigo para Markdown (.md)"))
        self.md_btn.clicked.connect(lambda: self.article and self.markdown_requested.emit(self.article))
        for w, slot in ((self.prev_btn, lambda: self.go(-1)), (self.next_btn, lambda: self.go(1)),
                        (self.zoom_out, lambda: self.set_zoom(self.zoom / 1.2)),
                        (self.zoom_in, lambda: self.set_zoom(self.zoom * 1.2)),
                        (self.open_btn, self.open_external)):
            w.clicked.connect(slot)
        nav = QHBoxLayout()
        nav.addWidget(self.prev_btn)
        nav.addWidget(self.page_lbl)
        nav.addWidget(self.next_btn)
        nav.addStretch()
        nav.addWidget(self.zoom_out)
        nav.addWidget(self.zoom_in)
        nav.addWidget(self.open_btn)
        nav.addWidget(self.md_btn)

        self.view = PageView()

        # Separador de metadados
        self.f_title = QLineEdit()
        self.f_authors = QPlainTextEdit()
        self.f_authors.setPlaceholderText(tr("Um autor por linha: Apelido, Nome"))
        self.f_year = QLineEdit()
        self.f_journal = QLineEdit()
        self.f_volume = QLineEdit()
        self.f_issue = QLineEdit()
        self.f_pages = QLineEdit()
        self.f_doi = QLineEdit()
        self.f_keywords = QLineEdit()
        self.f_keywords.setPlaceholderText(tr("separadas por ;"))
        self.f_abstract = QPlainTextEdit()
        self.source_lbl = QLabel()
        self.source_lbl.setObjectName("hint")
        self.source_lbl.setWordWrap(True)
        self.terms_lbl = QLabel()
        self.terms_lbl.setWordWrap(True)
        self.terms_lbl.setObjectName("hint")
        form = QFormLayout()
        form.addRow(tr("Título"), self.f_title)
        form.addRow(tr("Autores"), self.f_authors)
        form.addRow(tr("Ano"), self.f_year)
        form.addRow(tr("Revista"), self.f_journal)
        vip = QHBoxLayout()
        for lbl, w in ((tr("Vol."), self.f_volume), (tr("N.º"), self.f_issue), (tr("Págs."), self.f_pages)):
            w.setMinimumWidth(40)
            vip.addWidget(QLabel(lbl))
            vip.addWidget(w)
        form.addRow("", vip)
        form.addRow("DOI", self.f_doi)
        form.addRow(tr("Palavras-chave"), self.f_keywords)
        form.addRow(tr("Resumo"), self.f_abstract)
        form.addRow("", self.source_lbl)
        form.addRow(tr("Termos"), self.terms_lbl)
        self.save_btn = QPushButton(tr("Guardar correções"))
        self.save_btn.setToolTip(tr("As correções ficam guardadas neste computador e são\n"
                                    "reaplicadas sempre que o PDF voltar a ser analisado."))
        self.save_btn.clicked.connect(self.save_metadata)
        self.reset_btn = QPushButton(tr("Repor"))
        self.reset_btn.setToolTip(tr("Repor os metadados automáticos (do PDF/CrossRef),\n"
                                     "apagando as correções manuais deste artigo."))
        self.reset_btn.clicked.connect(lambda: self.reset_metadata())
        self.ris_btn = QPushButton(tr("Exportar RIS…"))
        self.ris_btn.setObjectName("primary")
        self.ris_btn.setToolTip(tr("Exportar a referência deste artigo para um ficheiro RIS"))
        self.ris_btn.clicked.connect(lambda: self.article and self.export_requested.emit(self.article))
        btns = QHBoxLayout()
        btns.addWidget(self.save_btn)
        btns.addWidget(self.reset_btn)
        btns.addStretch()
        btns.addWidget(self.ris_btn)
        meta_widget = QWidget()
        meta_layout = QVBoxLayout(meta_widget)
        meta_layout.addLayout(form)
        meta_layout.addLayout(btns)
        meta_scroll = QScrollArea()
        meta_scroll.setWidgetResizable(True)
        meta_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        meta_scroll.setWidget(meta_widget)

        page_widget = QWidget()
        pl = QVBoxLayout(page_widget)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.addLayout(nav)
        pl.addWidget(self.view)

        # Separador de notas pessoais (guardadas automaticamente).
        self.note_edit = QPlainTextEdit()
        self.note_edit.setPlaceholderText(tr("Escreva aqui as suas notas sobre este artigo: ideias, citações, "
                                             "onde o vai usar…\nSão guardadas automaticamente neste computador, "
                                             "entram na exportação RIS (campo Notes) e no .md."))
        self.note_edit.textChanged.connect(self._on_note_typed)
        self.note_status = QLabel()
        self.note_status.setObjectName("hint")
        self.note_timer = QTimer(self)
        self.note_timer.setSingleShot(True)
        self.note_timer.setInterval(800)
        self.note_timer.timeout.connect(self.save_note)
        note_widget = QWidget()
        nl = QVBoxLayout(note_widget)
        nl.addWidget(self.note_edit)
        nl.addWidget(self.note_status)
        self._loading_note = False

        self.tabs = QTabWidget()
        self.tabs.addTab(page_widget, tr("Pré-visualização"))
        self.tabs.addTab(meta_scroll, tr("Metadados / RIS"))
        self.tabs.addTab(note_widget, tr("Notas"))

        layout = QVBoxLayout(self)
        layout.addWidget(self.title)
        layout.addWidget(self.tabs)
        self.set_article(None)

    # ------------------------------------------------------------ PDF
    def show_page(self, article: Article, page_no: int, highlights: list[str] | None = None) -> None:
        """Abre o artigo numa página concreta, destacando os termos pesquisados."""
        if article is not self.article:
            self.set_article(article)
        self.highlights = list(highlights or [])
        self.tabs.setCurrentIndex(0)
        if self.doc is not None:
            self.page_no = max(0, min(self.doc.page_count - 1, page_no))
            self.render()

    def set_article(self, article: Article | None) -> None:
        if self.note_timer.isActive():  # não perder o que acabou de ser escrito
            self.note_timer.stop()
            self.save_note()
        self.highlights = []
        if self.doc is not None:
            self.doc.close()
            self.doc = None
        self.article = article
        self.page_no = 0
        enabled = article is not None
        for w in (self.prev_btn, self.next_btn, self.zoom_in, self.zoom_out, self.open_btn, self.md_btn,
                  self.save_btn, self.ris_btn):
            w.setEnabled(enabled)
        if article is None:
            self.title.setText(tr("Pré-visualização"))
            self.view.show_image(None, tr("Selecione um artigo para ver a pré-visualização."))
            self._fill_form()
            self._fill_note()
            return
        self.title.setText(article.display_title)
        try:
            self.doc = fitz.open(article.path)
        except Exception as exc:
            self.view.show_image(None, tr("Não foi possível abrir o PDF:\n{error}", error=exc))
        self._fill_form()
        self._fill_note()
        self.render()

    def render(self) -> None:
        if self.doc is None or not self.doc.page_count:
            return
        page = self.doc[self.page_no]
        # Ajusta à largura disponível; o zoom do utilizador multiplica.
        avail = max(300, self.view.viewport().width() - 24)
        scale = avail / page.rect.width * self.zoom
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGB888).copy()
        if self.highlights:
            painter = QPainter(img)
            color = QColor(255, 200, 0, 110)
            for term in self.highlights:
                for r in page.search_for(term):
                    painter.fillRect(QRectF(r.x0 * scale, r.y0 * scale, r.width * scale, r.height * scale), color)
            painter.end()
        self.view.show_image(img)
        self.page_lbl.setText(tr("Página {page} de {total}", page=self.page_no + 1, total=self.doc.page_count))
        self.prev_btn.setEnabled(self.page_no > 0)
        self.next_btn.setEnabled(self.page_no < self.doc.page_count - 1)

    def go(self, delta: int) -> None:
        if self.doc is None:
            return
        self.page_no = max(0, min(self.doc.page_count - 1, self.page_no + delta))
        self.render()

    def set_zoom(self, zoom: float) -> None:
        self.zoom = max(0.3, min(4.0, zoom))
        self.render()

    def open_external(self) -> None:
        if self.article:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.article.path)))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.doc is not None:
            self.render()

    # ------------------------------------------------------------ notas
    def _note_tab_text(self) -> str:
        has = bool(self.article and self.article.note.strip())
        return tr("Notas") + (" ✎" if has else "")

    def _fill_note(self) -> None:
        self._loading_note = True
        self.note_edit.setPlainText(self.article.note if self.article else "")
        self.note_edit.setEnabled(self.article is not None)
        self._loading_note = False
        self.note_status.setText("")
        self.tabs.setTabText(2, self._note_tab_text())

    def _on_note_typed(self) -> None:
        if not self._loading_note and self.article is not None:
            self.note_status.setText(tr("A escrever…"))
            self.note_timer.start()

    def save_note(self) -> bool:
        """Guarda a nota do artigo atual (chamado automaticamente pouco depois de parar de escrever)."""
        a = self.article
        if a is None:
            return False
        text = self.note_edit.toPlainText().strip()
        if text == a.note.strip():
            self.note_status.setText(tr("Nota guardada.") if text else "")
            return True
        a.note = text
        ok = True
        if self.store is not None and a.key:
            ok = self.store.save_note(a.key, text, a.path)
        self.note_status.setText(tr("Nota guardada.") if ok else
                                 tr("Não foi possível guardar a nota em disco."))
        self.tabs.setTabText(2, self._note_tab_text())
        self.note_changed.emit(a)
        return ok

    # ------------------------------------------------------------ metadados
    def _fill_form(self) -> None:
        a = self.article
        m = a.metadata if a else None
        self.f_title.setText(m.title if m else "")
        self.f_authors.setPlainText("\n".join(m.authors) if m else "")
        self.f_year.setText(m.year if m else "")
        self.f_journal.setText(m.journal if m else "")
        self.f_volume.setText(m.volume if m else "")
        self.f_issue.setText(m.issue if m else "")
        self.f_pages.setText(m.pages if m else "")
        self.f_doi.setText(m.doi if m else "")
        self.f_keywords.setText("; ".join(m.keywords) if m else "")
        self.f_abstract.setPlainText(m.abstract if m else "")
        if a is None:
            self.source_lbl.setText("")
            self.terms_lbl.setText("")
            self.reset_btn.setEnabled(False)
            return
        src = tr({"crossref": "Metadados confirmados no CrossRef.",
                  "manual": "Metadados corrigidos manualmente (guardados neste computador)."}.get(
            m.source, "Metadados estimados a partir do PDF: convém rever antes de exportar."))
        if a.ocr_used:
            src += tr(" Texto obtido por OCR (PDF digitalizado): confirme título e autores.")
        elif a.needs_ocr:
            src += tr(" O PDF parece digitalizado (sem texto): ative o OCR e reanalise.")
        self.source_lbl.setText(src)
        self.terms_lbl.setText(", ".join(a.top_terms))
        self.reset_btn.setEnabled(m.source == "manual" and a.auto_metadata is not None)

    def save_metadata(self) -> None:
        if not self.article:
            return
        m = self.article.metadata
        m.title = self.f_title.text().strip()
        m.authors = [l.strip() for l in self.f_authors.toPlainText().splitlines() if l.strip()]
        m.year = self.f_year.text().strip()
        m.journal = self.f_journal.text().strip()
        m.volume = self.f_volume.text().strip()
        m.issue = self.f_issue.text().strip()
        m.pages = self.f_pages.text().strip()
        m.doi = self.f_doi.text().strip().lower()
        if m.doi:
            m.url = f"https://doi.org/{m.doi}"
        m.keywords = [k.strip() for k in self.f_keywords.text().split(";") if k.strip()]
        m.abstract = self.f_abstract.toPlainText().strip()
        m.source = "manual"
        if self.store is not None and self.article.key:
            if not self.store.save_edit(self.article.key, m, self.article.path):
                QMessageBox.warning(self, tr(APP_NAME), tr("As alterações foram aplicadas, mas não foi possível "
                                                           "guardá-las em disco:\n{file}", file=self.store.edits_file))
        self.title.setText(self.article.display_title)
        self._fill_form()
        self.metadata_changed.emit(self.article)

    def reset_metadata(self, confirm: bool = True) -> None:
        a = self.article
        if a is None or a.auto_metadata is None or a.metadata.source != "manual":
            return
        if confirm and QMessageBox.question(
                self, tr(APP_NAME), tr("Apagar as correções manuais deste artigo e repor os metadados automáticos?")
        ) != QMessageBox.Yes:
            return
        if self.store is not None and a.key:
            self.store.remove_edit(a.key)
        a.metadata = copy.deepcopy(a.auto_metadata)
        self.title.setText(a.display_title)
        self._fill_form()
        self.metadata_changed.emit(a)
