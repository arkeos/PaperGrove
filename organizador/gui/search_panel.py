"""Separador com os resultados da pesquisa no texto integral."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHeaderView, QLabel, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

from ..i18n import plural, tr
from ..models import Article
from ..search import ArticleHit

ROLE = Qt.UserRole + 1


class SearchResultsPanel(QWidget):
    page_requested = Signal(object, int, list)  # artigo, página (0 = 1.ª), termos a destacar

    def __init__(self, group_of: Callable[[Article], str], parent=None):
        super().__init__(parent)
        self.group_of = group_of
        self.terms: list[str] = []
        self.header = QLabel()
        self.header.setObjectName("panelTitle")
        self.hint = QLabel()
        self.hint.setObjectName("hint")
        self.hint.setWordWrap(True)
        self.tree = QTreeWidget()
        self.tree.setColumnCount(3)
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
        layout = QVBoxLayout(self)
        layout.addWidget(self.header)
        layout.addWidget(self.hint)
        layout.addWidget(self.tree)
        self.hits: list[ArticleHit] = []

    def show_results(self, query: str, hits: list[ArticleHit], terms: list[str]) -> None:
        self.hits, self.terms = hits, terms
        self.tree.clear()
        if not query:
            self.header.setText(tr("Pesquisa no texto dos artigos"))
            self.hint.setText(tr("Escreva palavras na caixa de pesquisa e carregue em Enter. Maiúsculas e acentos "
                                 "são ignorados; use \"aspas\" para uma expressão exata. Só aparecem os artigos "
                                 "que contêm todos os termos."))
            return
        n_pages = sum(len(h.pages) for h in hits)
        self.header.setText(plural(len(hits), "{n} artigo com «{query}»", "{n} artigos com «{query}»", query=query))
        self.hint.setText(tr("Clique numa página para a abrir na pré-visualização, com os termos destacados.")
                          if hits else tr("Nenhum artigo contém todos os termos. Experimente menos palavras."))
        for hit in hits:
            top = QTreeWidgetItem([hit.article.display_title, self.group_of(hit.article), str(hit.count)])
            top.setData(0, ROLE, (hit.article, hit.pages[0].page if hit.pages else 0))
            top.setToolTip(0, hit.article.path.name)
            f = top.font(0)
            f.setBold(True)
            top.setFont(0, f)
            for p in hit.pages:
                child = QTreeWidgetItem([tr("p. {page}:  {snippet}", page=p.page + 1, snippet=p.snippet), "", str(p.count)])
                child.setData(0, ROLE, (hit.article, p.page))
                child.setToolTip(0, p.snippet)
                top.addChild(child)
            self.tree.addTopLevelItem(top)
        if len(hits) <= 10 or n_pages <= 40:
            self.tree.expandAll()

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
