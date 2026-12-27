"""Separador com os resultados da pesquisa no texto integral."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QHBoxLayout, QHeaderView, QLabel, QPushButton, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from ..i18n import plural, tr
from ..models import Article
from ..search import NOTE_PAGE, ArticleHit, Query
from .bidi import bidi_view
from .plain import plain_label, plain_tooltip

ROLE = Qt.UserRole + 1


class SearchResultsPanel(QWidget):
    page_requested = Signal(object, int, list)  # artigo, página (0 = 1.ª; NOTE_PAGE = nota), termos a destacar
    export_requested = Signal(list)  # artigos encontrados

    def __init__(self, group_of: Callable[[Article], str], parent=None):
        super().__init__(parent)
        self.group_of = group_of
        self.terms: list[str] = []
        self.header = plain_label()
        self.header.setObjectName("panelTitle")
        self.hint = plain_label()
        self.hint.setObjectName("hint")
        self.hint.setWordWrap(True)
        self.tree = QTreeWidget()
        bidi_view(self.tree)
        self.tree.setColumnCount(3)
        self.tree.setAccessibleName(tr("Resultados da pesquisa"))
        self.tree.setHeaderLabels([tr("Artigo / página"), tr("Grupo"), tr("Ocorrências")])
        self.tree.setAlternatingRowColors(True)
        self.tree.setTextElideMode(Qt.ElideRight)
        hh = self.tree.header()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.Interactive)
        hh.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        hh.setStretchLastSection(False)
        self.tree.setColumnWidth(1, 200)
        self.tree.currentItemChanged.connect(self._on_current)
        self.export_btn = QPushButton(tr("Exportar resultados…"))
        self.export_btn.setToolTip(tr("Exportar os artigos encontrados em RIS, BibTeX ou CSL-JSON"))
        self.export_btn.clicked.connect(lambda: self.hits and self.export_requested.emit([h.article for h in self.hits]))
        self.syntax = plain_label()
        self.syntax.setObjectName("hint")
        self.syntax.setWordWrap(True)
        top = QHBoxLayout()
        top.addWidget(self.header, 1)
        top.addWidget(self.export_btn)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.syntax)
        layout.addWidget(self.hint)
        layout.addWidget(self.tree)
        self.hits: list[ArticleHit] = []

    def show_results(self, query: str, hits: list[ArticleHit], terms: list[str], parsed: Query | None = None) -> None:
        self.hits, self.terms = hits, terms
        self.tree.clear()
        self.export_btn.setEnabled(bool(hits))
        self.syntax.setText(self._describe(parsed) if parsed else "")
        if not query:
            self.header.setText(tr("Pesquisa no texto dos artigos"))
            self.hint.setText(tr("Escreva palavras na caixa de pesquisa e carregue em Enter. Maiúsculas e acentos "
                                 "são ignorados e cada palavra encontra também as que começam por ela (clima → "
                                 "climáticas). Use \"aspas\" para uma expressão exata, OU para alternativas "
                                 "(seca OU cheia) e -palavra para excluir. Também procura nas suas notas."))
            return
        n_pages = sum(len(h.pages) for h in hits)
        self.header.setText(plural(len(hits), "{n} artigo com «{query}»", "{n} artigos com «{query}»", query=query))
        self.hint.setText(tr("Clique numa página para a abrir na pré-visualização, com os termos destacados.")
                          if hits else tr("Nenhum artigo contém todos os termos. Experimente menos palavras."))
        for hit in hits:
            top = QTreeWidgetItem([hit.article.display_title, self.group_of(hit.article), str(hit.count)])
            top.setData(0, ROLE, (hit.article, hit.pages[0].page if hit.pages else 0))
            top.setToolTip(0, plain_tooltip(hit.article.path.name))
            f = top.font(0)
            f.setBold(True)
            top.setFont(0, f)
            for p in hit.pages:
                label = (tr("Nota:  {snippet}", snippet=p.snippet) if p.page == NOTE_PAGE
                         else tr("p. {page}:  {snippet}", page=p.page + 1, snippet=p.snippet))
                child = QTreeWidgetItem([label, "", str(p.count)])
                child.setData(0, ROLE, (hit.article, p.page))
                child.setToolTip(0, plain_tooltip(p.snippet))
                top.addChild(child)
            self.tree.addTopLevelItem(top)
        if len(hits) <= 10 or n_pages <= 40:
            self.tree.expandAll()

    @staticmethod
    def _describe(q: Query) -> str:
        """Como a pesquisa foi interpretada: «Procura: clima · seca ou cheia · sem: glaciar»."""
        parts = [tr(" ou ").join(f"«{t}»" for t in g) for g in q.groups]
        text = tr("Procura: {terms}", terms=" · ".join(parts)) if parts else ""
        if q.excluded:
            text += tr(" · sem: {terms}", terms=", ".join(f"«{t}»" for t in q.excluded))
        return text

    def refresh_groups(self) -> None:
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            article, _ = item.data(0, ROLE)
            item.setText(1, self.group_of(article))

    def _on_current(self, current: QTreeWidgetItem | None, _previous) -> None:
        if current is None:
            return
        article, page = current.data(0, ROLE)
        self.page_requested.emit(article, page, self.terms)
