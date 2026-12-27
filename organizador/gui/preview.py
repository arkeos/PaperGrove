"""Painel de pré-visualização do PDF e edição dos metadados."""

from __future__ import annotations

import copy
import threading

import pymupdf as fitz
from PySide6.QtCore import QElapsedTimer, QRectF, QTimer, QUrl, Qt, Signal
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
    QSpinBox,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME
from ..crossref import fill_missing, normalize_doi
from ..extract import read_error
from ..i18n import heading, is_rtl, tr
from ..models import Article, Metadata
from ..search import find_on_page
from ..store import LocalStore, parse_tags
from .plain import plain_label


class PageView(QScrollArea):
    page_step = Signal(int)  # passar à página seguinte (1) ou anterior (-1)
    TURN_PAUSE = 350  # ms: um só gesto no rato ou no touchpad não salta várias páginas

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setAlignment(Qt.AlignCenter)
        self.label = plain_label(tr("Selecione um artigo para ver a pré-visualização."))
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setObjectName("placeholder")
        self.setWidget(self.label)
        self.setAccessibleName(tr("Página do PDF"))
        self._since_turn = QElapsedTimer()

    def _turn(self, step: int) -> bool:
        """No fim (ou no princípio) da página, passa à seguinte (ou à anterior)."""
        bar = self.verticalScrollBar()
        if bar.value() != (bar.maximum() if step > 0 else bar.minimum()):
            return False
        if not self._since_turn.isValid() or self._since_turn.elapsed() >= self.TURN_PAUSE:
            self._since_turn.start()
            self.page_step.emit(step)
        return True

    def wheelEvent(self, event):
        dy = event.angleDelta().y()
        if dy and not event.modifiers() and self._turn(-1 if dy > 0 else 1):
            event.accept()
            return
        super().wheelEvent(event)

    def keyPressEvent(self, event):
        step = {Qt.Key_PageDown: 1, Qt.Key_PageUp: -1}.get(event.key())
        if step is None or not self._turn(step):
            super().keyPressEvent(event)

    def show_image(self, image: QImage | None, message: str = "") -> None:
        if image is None:
            self.label.setPixmap(QPixmap())
            self.label.setText(message)
        else:
            self.label.setPixmap(QPixmap.fromImage(image))


class PreviewPanel(QWidget):
    """Mostra páginas do PDF selecionado e permite corrigir os metadados."""

    metadata_changed = Signal(object)  # Article
    review_requested = Signal(object)  # Article: os metadados estimados estão certos
    export_requested = Signal(object)  # Article
    markdown_requested = Signal(object)  # Article
    note_changed = Signal(object)  # Article
    tags_changed = Signal(object)  # Article
    edits_autosaved = Signal(object)  # Article: correções guardadas ao mudar de artigo
    edits_not_stored = Signal(object)  # Article: aplicadas, mas não escritas em disco
    _lookup_done = Signal(object, object, bool)  # Article, Metadata | None, sem rede

    # Campos que não aparecem no formulário mas entram no RIS (completados pelo CrossRef).
    HIDDEN_FIELDS = ("publisher", "issn", "isbn", "editors", "language", "date")

    def __init__(self, store: LocalStore | None = None, parent=None):
        super().__init__(parent)
        self.store = store
        self.article: Article | None = None
        self.doc: fitz.Document | None = None
        self.page_no = 0
        self.zoom = 1.0
        self.highlights: list[str] = []

        self.title = plain_label(tr("Pré-visualização"))
        self.title.setObjectName("panelTitle")
        self.title.setWordWrap(True)

        # Barra de navegação
        # As setas apontam para fora; da direita para a esquerda, a página seguinte está à esquerda.
        back, forward = ("▶", "◀") if is_rtl() else ("◀", "▶")
        self.prev_btn = QToolButton(text=back)
        self.next_btn = QToolButton(text=forward)
        self.page_box = QSpinBox()  # mostra «Página 3 de 12»; escreve-se o número para lá ir
        self.page_box.setObjectName("page")
        self.page_box.setButtonSymbols(QSpinBox.NoButtons)
        self.page_box.setAlignment(Qt.AlignCenter)
        self.page_box.setKeyboardTracking(False)
        self.page_box.setToolTip(tr("Escreva o número da página e carregue em Enter"))
        self.page_box.setAccessibleName(tr("Página"))
        self.page_box.valueChanged.connect(lambda n: self.go(n - 1 - self.page_no))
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
        for w, text in ((self.prev_btn, tr("Página anterior")), (self.next_btn, tr("Página seguinte")),
                        (self.zoom_out, tr("Reduzir")), (self.zoom_in, tr("Ampliar"))):
            w.setToolTip(text)
            w.setAccessibleName(text)  # os leitores de ecrã liam só o símbolo
        nav = QHBoxLayout()
        nav.addWidget(self.prev_btn)
        nav.addWidget(self.page_box)
        nav.addWidget(self.next_btn)
        nav.addStretch()
        nav.addWidget(self.zoom_out)
        nav.addWidget(self.zoom_in)
        nav.addWidget(self.open_btn)
        nav.addWidget(self.md_btn)

        self.view = PageView()
        self.view.page_step.connect(self._turn_page)

        # Separador de metadados
        self.f_title = QLineEdit()
        self.f_authors = QPlainTextEdit()
        self.f_authors.setTabChangesFocus(True)
        self.f_authors.setPlaceholderText(tr("Um autor por linha: Apelido, Nome"))
        self.f_year = QLineEdit()
        self.f_journal = QLineEdit()
        self.f_volume = QLineEdit()
        self.f_issue = QLineEdit()
        self.f_pages = QLineEdit()
        self.f_doi = QLineEdit()
        self.f_doi.setPlaceholderText("10.xxxx/…")
        for w, name in ((self.f_volume, tr("Volume")), (self.f_issue, tr("Número")), (self.f_pages, tr("Páginas")),
                        (self.f_doi, "DOI")):
            w.setAccessibleName(name)
        self.doi_btn = QPushButton(tr("Completar pelo DOI"))
        self.doi_btn.setToolTip(tr("Procura este DOI no CrossRef e preenche os campos em falta\n"
                                   "(revista, volume, número, páginas, editora, ISSN/ISBN…).\n"
                                   "Nos metadados estimados a partir do PDF, substitui-os pelos do CrossRef."))
        self.doi_btn.clicked.connect(self.lookup_doi)
        self.lookup_lbl = plain_label()
        self.lookup_lbl.setObjectName("hint")
        self.lookup_lbl.setWordWrap(True)
        self._lookup_done.connect(self.apply_lookup)
        self._pending_online: tuple[Article, Metadata, bool] | None = None
        self._pending_fields = False  # a resposta do CrossRef traz algo por guardar
        self._form_values: dict[str, str] = {}  # o que o formulário tinha ao abrir (deteta correções)
        self._loading_form = False
        self._client = None
        self.f_keywords = QLineEdit()
        self.f_keywords.setPlaceholderText(tr("separadas por ;"))
        self.f_abstract = QPlainTextEdit()
        self.f_abstract.setTabChangesFocus(True)
        self.source_lbl = plain_label()
        self.source_lbl.setObjectName("hint")
        self.source_lbl.setWordWrap(True)
        self.terms_lbl = plain_label()
        self.terms_lbl.setWordWrap(True)
        self.terms_lbl.setObjectName("hint")
        # Alturas limitadas: num portátil o formulário cabe quase todo sem deslizar.
        self.f_authors.setMinimumHeight(64)
        self.f_authors.setMaximumHeight(96)
        self.f_abstract.setMinimumHeight(90)
        self.f_doi.setMinimumWidth(110)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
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
        doi_row = QHBoxLayout()
        doi_row.addWidget(self.f_doi, 1)
        doi_row.addWidget(self.doi_btn)
        form.addRow("DOI", doi_row)
        form.addRow("", self.lookup_lbl)
        form.addRow(tr("Palavras-chave"), self.f_keywords)
        form.addRow(tr("Resumo"), self.f_abstract)
        form.addRow("", self.source_lbl)
        form.addRow(tr("Termos"), self.terms_lbl)
        self.save_btn = QPushButton(tr("Guardar correções"))
        self.save_btn.clicked.connect(self._on_save_clicked)
        self.reset_btn = QPushButton(tr("Repor"))
        self.reset_btn.setToolTip(tr("Desfaz as alterações por guardar. Se não houver nenhuma, repõe os\n"
                                     "metadados automáticos (do PDF/CrossRef) e apaga as correções\n"
                                     "manuais deste artigo."))
        self.reset_btn.clicked.connect(lambda: self.reset_metadata())
        self.ris_btn = QPushButton(tr("Exportar referência…"))
        self.ris_btn.setObjectName("primary")
        self.ris_btn.setToolTip(tr("Exportar a referência deste artigo em RIS, BibTeX ou CSL-JSON"))
        self.ris_btn.clicked.connect(lambda: self.article and self.export_requested.emit(self.article))
        btns = QHBoxLayout()
        btns.addWidget(self.save_btn)
        btns.addWidget(self.reset_btn)
        btns.addStretch()
        btns.addWidget(self.ris_btn)
        self.meta_status = plain_label()
        self.meta_status.setObjectName("hint")
        self.meta_status.setWordWrap(True)
        form_widget = QWidget()
        form_layout = QVBoxLayout(form_widget)
        form_layout.setContentsMargins(4, 4, 8, 4)
        form_layout.addLayout(form)
        self.meta_scroll = QScrollArea()
        self.meta_scroll.setWidgetResizable(True)
        self.meta_scroll.setWidget(form_widget)
        # O painel nunca fica mais estreito do que o formulário: os campos deixavam de se ver à direita.
        self.meta_scroll.setMinimumWidth(form_widget.minimumSizeHint().width()
                                         + self.meta_scroll.verticalScrollBar().sizeHint().width())
        # Os botões ficam fora da zona que desliza, sempre à vista.
        meta_widget = QWidget()
        meta_layout = QVBoxLayout(meta_widget)
        meta_layout.setContentsMargins(0, 4, 0, 0)
        meta_layout.addWidget(self.meta_scroll, 1)
        meta_layout.addWidget(self.meta_status)
        meta_layout.addLayout(btns)
        for w in self._form_widgets().values():
            w.textChanged.connect(self._on_form_edited)

        page_widget = QWidget()
        pl = QVBoxLayout(page_widget)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.addLayout(nav)
        pl.addWidget(self.view)

        # Separador de notas pessoais (guardadas automaticamente).
        self.note_edit = QPlainTextEdit()
        self.note_edit.setTabChangesFocus(True)
        self.note_edit.setAccessibleName(tr("Notas pessoais"))
        self.note_edit.setPlaceholderText(tr("Escreva aqui as suas notas sobre este artigo: ideias, citações, "
                                             "onde o vai usar…\nSão guardadas automaticamente neste computador, "
                                             "entram na exportação RIS (campo Notes) e no .md."))
        self.note_edit.textChanged.connect(self._on_note_typed)
        self.note_status = plain_label()
        self.note_status.setObjectName("hint")
        self.note_timer = QTimer(self)
        self.note_timer.setSingleShot(True)
        self.note_timer.setInterval(800)
        self.note_timer.timeout.connect(self.save_note)
        self.tags_edit = QLineEdit()
        self.tags_edit.setAccessibleName(tr("Etiquetas"))
        self.tags_edit.setPlaceholderText(tr("Etiquetas separadas por vírgulas: método, capítulo 2, a ler…"))
        self.tags_edit.setToolTip(tr("As etiquetas ficam guardadas neste computador, entram na exportação RIS\n"
                                     "(campo Keywords) e no .md, e servem para filtrar: escreva #etiqueta\n"
                                     "na caixa de filtro ou clique na etiqueta na lista à esquerda."))
        self.tags_edit.editingFinished.connect(self.save_tags)
        self.known_tags_lbl = QLabel()
        self.known_tags_lbl.setObjectName("hint")
        self.known_tags_lbl.setWordWrap(True)
        self.known_tags_lbl.setTextFormat(Qt.RichText)
        self.known_tags_lbl.linkActivated.connect(self.add_tag)
        tags_row = QHBoxLayout()
        tags_row.addWidget(QLabel(tr("Etiquetas")))
        tags_row.addWidget(self.tags_edit, 1)
        note_widget = QWidget()
        nl = QVBoxLayout(note_widget)
        nl.addLayout(tags_row)
        nl.addWidget(self.known_tags_lbl)
        nl.addWidget(self.note_edit)
        nl.addWidget(self.note_status)
        self._loading_note = False

        self.tabs = QTabWidget()
        self.tabs.addTab(page_widget, tr("Pré-visualização"))
        self.tabs.addTab(meta_widget, tr("Metadados / RIS"))
        self.tabs.addTab(note_widget, tr("Notas"))
        self.tabs.setTabToolTip(2, tr("Notas pessoais e etiquetas deste artigo"))

        layout = QVBoxLayout(self)
        layout.addWidget(self.title)
        layout.addWidget(self.tabs)
        self.set_article(None)

    # ------------------------------------------------------------ PDF
    def show_note(self, article: Article) -> None:
        """Abre o separador de notas do artigo (resultado de pesquisa encontrado na nota)."""
        if article is not self.article:
            self.set_article(article)
        self.tabs.setCurrentIndex(2)

    def show_page(self, article: Article, page_no: int, highlights: list[str] | None = None) -> None:
        """Abre o artigo numa página concreta, destacando os termos pesquisados."""
        if article is not self.article:
            self.set_article(article)
        self.highlights = list(highlights or [])
        self.tabs.setCurrentIndex(0)
        if self.doc is not None:
            self.page_no = max(0, min(self.doc.page_count - 1, page_no))
            self.render()

    def flush(self) -> None:
        """Guarda já o que está escrito e por guardar (antes de exportar, renomear ou reanalisar)."""
        if self.article is None:
            return
        if self.has_edits():
            self.save_metadata()
        if self.note_timer.isActive():
            self.note_timer.stop()
            self.save_note()
        if parse_tags(self.tags_edit.text()) != self.article.tags:
            self.save_tags()

    def set_article(self, article: Article | None) -> None:
        if self.article is not None and self.has_edits():
            self.save_metadata(leaving=True)
        if self.note_timer.isActive():  # não perder o que acabou de ser escrito
            self.note_timer.stop()
            self.save_note()
        if self.article is not None and parse_tags(self.tags_edit.text()) != self.article.tags:
            self.save_tags()
        self.highlights = []
        if self.doc is not None:
            self.doc.close()
            self.doc = None
        self.article = article
        self.page_no = 0
        self._pending_online = None
        self._pending_fields = False
        self.lookup_lbl.setText("")
        enabled = article is not None
        for w in (self.prev_btn, self.next_btn, self.zoom_in, self.zoom_out, self.open_btn, self.md_btn,
                  self.ris_btn, self.doi_btn):
            w.setEnabled(enabled)
        self._show_page_number()
        if article is None:
            self.title.setText(tr("Pré-visualização"))
            self.view.show_image(None, tr("Selecione um artigo para ver a pré-visualização."))
            self._fill_form()
            self._fill_note()
            return
        self.title.setText(heading(article.display_title))
        try:
            self.doc = fitz.open(article.path)
            if self.doc.needs_pass:
                self.doc.close()
                self.doc = None
                self.view.show_image(None, tr("PDF protegido por palavra-passe"))
        except Exception as exc:
            self.view.show_image(None, read_error(article.path, exc)[1])
        if self.doc is None:  # nada para folhear nem converter; «Abrir PDF» pode servir noutro leitor
            for w in (self.prev_btn, self.next_btn, self.zoom_in, self.zoom_out, self.md_btn):
                w.setEnabled(False)
        self._fill_form()
        self._fill_note()
        self.render()

    def render(self) -> None:
        if self.doc is None or not self.doc.page_count:
            return
        try:
            self._render_page()
        except Exception as exc:  # página danificada: as outras podem estar bem
            self.view.show_image(None, tr("Não foi possível mostrar esta página:\n{error}", error=exc))
        self._show_page_number()
        self.prev_btn.setEnabled(self.page_no > 0)
        self.next_btn.setEnabled(self.page_no < self.doc.page_count - 1)

    def _show_page_number(self) -> None:
        box, total = self.page_box, self.doc.page_count if self.doc is not None else 0
        box.blockSignals(True)
        before, after = tr("Página {page} de {total}", page="\0", total=total).split("\0")
        box.setSpecialValueText("" if total else "–")  # o Qt mostra-o no valor mínimo
        box.setPrefix(before if total else "")
        box.setSuffix(after if total else "")
        box.setRange(1 if total else 0, total)
        box.setValue(self.page_no + 1 if total else 0)
        box.setEnabled(total > 1)
        box.blockSignals(False)

    def _turn_page(self, step: int) -> None:
        before = self.page_no
        self.go(step)
        if self.page_no != before:
            bar = self.view.verticalScrollBar()
            bar.setValue(bar.minimum() if step > 0 else bar.maximum())

    def _render_page(self) -> None:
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
                for x0, y0, x1, y1 in find_on_page(page, term):
                    painter.fillRect(QRectF(x0 * scale, y0 * scale, (x1 - x0) * scale, (y1 - y0) * scale), color)
            painter.end()
        self.view.show_image(img)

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
        tagged = bool(self.article and self.article.tags)
        return tr("Notas") + (" ✎" if has else "") + (" 🏷" if tagged else "")

    # ------------------------------------------------------------ etiquetas
    def _fill_tags(self) -> None:
        a = self.article
        self.tags_edit.setText(", ".join(a.tags) if a else "")
        self.tags_edit.setEnabled(a is not None)
        self._show_known_tags()

    def _show_known_tags(self) -> None:
        import html
        current = {t.lower() for t in (self.article.tags if self.article else [])}
        known = [t for t in (self.store.known_tags() if self.store is not None else []) if t.lower() not in current]
        if self.article is None or not known:
            self.known_tags_lbl.setText("")
            return
        links = " · ".join(f'<a href="{html.escape(t)}">{html.escape(t)}</a>' for t in known[:15])
        self.known_tags_lbl.setText(tr("Já usadas (clique para juntar): {tags}", tags=links))

    def add_tag(self, tag: str) -> None:
        if self.article is None:
            return
        self.tags_edit.setText(", ".join(parse_tags(self.tags_edit.text()) + [tag]))
        self.save_tags()

    def save_tags(self) -> bool:
        a = self.article
        if a is None:
            return False
        tags = parse_tags(self.tags_edit.text())
        if tags == a.tags:
            return True
        a.tags = tags
        ok = True
        if self.store is not None and a.key:
            ok = self.store.save_tags(a.key, tags, a.path)
        self.tags_edit.setText(", ".join(tags))
        self.note_status.setText(tr("Etiquetas guardadas.") if ok else
                                 tr("Não foi possível guardar as etiquetas em disco."))
        self.tabs.setTabText(2, self._note_tab_text())
        self._show_known_tags()
        self.tags_changed.emit(a)
        return ok

    def _fill_note(self) -> None:
        self._fill_tags()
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
    def _form_widgets(self) -> dict[str, QLineEdit | QPlainTextEdit]:
        return {"title": self.f_title, "authors": self.f_authors, "year": self.f_year, "journal": self.f_journal,
                "volume": self.f_volume, "issue": self.f_issue, "pages": self.f_pages, "doi": self.f_doi,
                "keywords": self.f_keywords, "abstract": self.f_abstract}

    def _read_form(self) -> dict[str, str]:
        return {name: (w.toPlainText() if isinstance(w, QPlainTextEdit) else w.text()).strip()
                for name, w in self._form_widgets().items()}

    def has_edits(self) -> bool:
        """Há correções no formulário por guardar?"""
        return self.article is not None and (self._pending_fields or self._read_form() != self._form_values)

    def _can_reset(self) -> bool:
        a = self.article
        return a is not None and (self.has_edits() or (a.metadata.source in ("manual", "revisto")
                                                       and a.auto_metadata is not None))

    def _update_save_button(self) -> None:
        """O botão guarda as correções ou, se não houver nenhuma, confirma os metadados estimados."""
        a = self.article
        edits = self.has_edits()
        review = a is not None and not edits and not a.error and a.metadata.source == "heurística"
        self.save_btn.setText(tr("Marcar como revisto") if review else tr("Guardar correções"))
        self.save_btn.setToolTip(
            tr("Os metadados estimados estão certos: o artigo deixa de aparecer como «estimado · rever».") if review
            else tr("As correções ficam guardadas neste computador e são\n"
                    "reaplicadas sempre que o PDF voltar a ser analisado.\n"
                    "Também se guardam sozinhas ao mudar de artigo."))
        self.save_btn.setEnabled(review or edits)

    def _on_save_clicked(self) -> None:
        if self.article is None:
            return
        if self.has_edits():
            self.save_metadata()
        else:
            self.review_requested.emit(self.article)

    def _on_form_edited(self) -> None:
        if self._loading_form or self.article is None:
            return
        self.meta_status.setText(tr("Alterações por guardar: guardam-se sozinhas ao mudar de artigo.")
                                 if self.has_edits() else "")
        self.reset_btn.setEnabled(self._can_reset())
        self._update_save_button()

    def _fill_form(self) -> None:
        self._loading_form = True
        try:
            self._show_metadata()
        finally:
            self._loading_form = False
        self._form_values = self._read_form()
        self.meta_status.setText("")
        self.reset_btn.setEnabled(self._can_reset())
        self._update_save_button()

    def _show_metadata(self) -> None:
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
        for w in self._form_widgets().values():
            if isinstance(w, QLineEdit):
                w.setCursorPosition(0)  # num texto comprido vê-se o princípio, não o fim
        self.f_abstract.setPlainText(m.abstract if m else "")
        if a is None:
            self.source_lbl.setText("")
            self.terms_lbl.setText("")
            return
        src = tr({"crossref": "Metadados confirmados no CrossRef.",
                  "manual": "Metadados corrigidos manualmente (guardados neste computador).",
                  "revisto": "Metadados estimados a partir do PDF e confirmados por si."}.get(
            m.source, "Metadados estimados a partir do PDF: convém rever antes de exportar."))
        if a.ocr_used:
            src += tr(" Texto obtido por OCR (PDF digitalizado): confirme título e autores.")
        elif a.needs_ocr:
            src += tr(" O PDF parece digitalizado (sem texto): ative o OCR e reanalise.")
        self.source_lbl.setText(src)
        self.terms_lbl.setText(", ".join(a.top_terms))

    def save_metadata(self, leaving: bool = False) -> None:
        """Guarda as correções do formulário. ``leaving``: guardadas sozinhas, ao mudar de artigo."""
        if not self.article:
            return
        article, m = self.article, self.article.metadata
        # Só os campos mexidos: o CrossRef pode ter completado os outros entretanto.
        values = self._read_form()
        edited = {name: v for name, v in values.items() if v != self._form_values.get(name)}
        for name in ("title", "year", "journal", "volume", "issue", "pages", "abstract"):
            if name in edited:
                setattr(m, name, edited[name])
        if "authors" in edited:
            m.authors = [l.strip() for l in edited["authors"].splitlines() if l.strip()]
        if "keywords" in edited:
            m.keywords = [k.strip() for k in edited["keywords"].split(";") if k.strip()]
        if "doi" in edited:
            m.doi = normalize_doi(edited["doi"]) or edited["doi"].lower()
        if m.doi:
            m.url = f"https://doi.org/{m.doi}"
        elif "doi.org/" in m.url:
            m.url = ""  # o DOI foi apagado por estar errado: o endereço também estava
        pending = self._pending_online
        if pending is not None and pending[0] is self.article:
            _, online, replace = pending
            if replace:  # os metadados estimados dão lugar aos do CrossRef
                for name in self.HIDDEN_FIELDS:
                    if getattr(online, name):
                        setattr(m, name, copy.deepcopy(getattr(online, name)))
                m.ris_type = online.ris_type or m.ris_type
            else:
                fill_missing(m, online, self.HIDDEN_FIELDS)
        if m.date and not m.date.startswith(m.year):
            m.date = ""  # o ano foi corrigido: a data completa era a do ano errado
        self._pending_online = None
        self._pending_fields = False
        self.lookup_lbl.setText("")
        m.source = "manual"
        stored = self.store is None or not article.key or self.store.save_edit(article.key, m, article.path)
        if leaving:
            # Chamado a meio de um clique na tabela: reordená-la ou abrir um aviso já deixava
            # selecionada uma linha diferente da que foi clicada.
            QTimer.singleShot(0, self, lambda: self._after_autosave(article, stored))
            return
        self.title.setText(heading(article.display_title))
        self._fill_form()
        self.meta_status.setText(tr("Correções guardadas.") if stored else "")
        self.metadata_changed.emit(article)
        if not stored:
            self.edits_not_stored.emit(article)

    def _after_autosave(self, article: Article, stored: bool) -> None:
        self.metadata_changed.emit(article)
        if stored:
            self.edits_autosaved.emit(article)
        else:
            self.edits_not_stored.emit(article)

    # ------------------------------------------------------------ CrossRef
    def client(self):
        if self._client is None:
            from ..crossref import shared_client
            from ..pipeline import default_cache_dir
            folder = self.store.folder if self.store is not None else default_cache_dir()
            self._client = shared_client(folder / "crossref.json")
        return self._client

    def lookup_doi(self) -> bool:
        """Consulta o DOI do formulário no CrossRef (em 2.º plano). Devolve False se o DOI não for válido."""
        if self.article is None:
            return False
        doi = normalize_doi(self.f_doi.text())
        if not doi:
            self.lookup_lbl.setText(tr("Escreva um DOI válido (ex.: 10.1038/nature14539)."))
            return False
        self.doi_btn.setEnabled(False)
        self.lookup_lbl.setText(tr("A consultar o CrossRef…"))
        article, client = self.article, self.client()

        def work():
            errors = client.network_errors
            try:
                online = client.by_doi(doi, refresh=True)
            except Exception:
                online = None
            self._lookup_done.emit(article, online, online is None and client.network_errors > errors)

        threading.Thread(target=work, daemon=True).start()
        return True

    def apply_lookup(self, article: Article, online: Metadata | None, offline: bool = False) -> list[str]:
        """Preenche o formulário com a resposta do CrossRef. Devolve os nomes dos campos preenchidos."""
        self.doi_btn.setEnabled(self.article is not None)
        if article is not self.article:
            return []  # o utilizador mudou de artigo entretanto
        if online is None:
            self.lookup_lbl.setText(tr("Sem ligação ao CrossRef: verifique a internet e tente de novo.") if offline
                                    else tr("O CrossRef não conhece este DOI. Confirme-o no PDF."))
            return []
        m = article.metadata
        replace = m.source == "heurística"
        labels = {"title": tr("título"), "authors": tr("autores"), "year": tr("ano"), "journal": tr("revista"),
                  "volume": tr("volume"), "issue": tr("número"), "pages": tr("páginas"), "doi": "DOI",
                  "abstract": tr("resumo"), "publisher": tr("editora"), "issn": "ISSN", "isbn": "ISBN",
                  "editors": tr("editores"), "language": tr("idioma"), "date": tr("data")}
        visible = (("title", self.f_title, online.title), ("authors", self.f_authors, "\n".join(online.authors)),
                   ("year", self.f_year, online.year), ("journal", self.f_journal, online.journal),
                   ("volume", self.f_volume, online.volume), ("issue", self.f_issue, online.issue),
                   ("pages", self.f_pages, online.pages), ("doi", self.f_doi, online.doi),
                   ("abstract", self.f_abstract, online.abstract))
        filled = []
        for name, widget, value in visible:
            current = (widget.toPlainText() if isinstance(widget, QPlainTextEdit) else widget.text()).strip()
            if value and (not current or (replace and current != value)):
                widget.setPlainText(value) if isinstance(widget, QPlainTextEdit) else widget.setText(value)
                filled.append(name)
        filled += [n for n in self.HIDDEN_FIELDS
                   if getattr(online, n) and (replace or not getattr(m, n)) and getattr(online, n) != getattr(m, n)]
        self._pending_online = (article, online, replace)
        self._pending_fields = bool(filled)
        self._on_form_edited()
        if filled:
            self.lookup_lbl.setText(tr("Do CrossRef: {fields}. Se não quiser estes dados, clique em «Repor».",
                                       fields=", ".join(labels[n] for n in filled)))
        else:
            self.lookup_lbl.setText(tr("O CrossRef não tem dados novos para este artigo."))
        return filled

    def reset_metadata(self, confirm: bool = True) -> None:
        a = self.article
        if a is None:
            return
        if self.has_edits():  # primeiro só o que ainda não foi guardado
            self._pending_online = None
            self._pending_fields = False
            self.lookup_lbl.setText("")
            self._fill_form()
            return
        if a.auto_metadata is None or a.metadata.source not in ("manual", "revisto"):
            return
        if confirm and a.metadata.source == "manual" and QMessageBox.question(
                self, tr(APP_NAME), tr("Apagar as correções manuais deste artigo e repor os metadados automáticos?")
        ) != QMessageBox.Yes:
            return
        if self.store is not None and a.key:
            self.store.remove_edit(a.key)
        a.metadata = copy.deepcopy(a.auto_metadata)
        self.title.setText(a.display_title)
        self._fill_form()
        self.metadata_changed.emit(a)
