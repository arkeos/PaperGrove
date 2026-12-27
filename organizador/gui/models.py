"""Modelos Qt para as tabelas de artigos."""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt

from ..duplicates import reason_text
from ..i18n import tr
from ..models import Article
from ..search import fold
from .plain import plain_tooltip

COLUMNS = ["Título", "Autores", "Ano", "Revista", "Metadados"]


_fold = lru_cache(maxsize=20000)(fold)  # o filtro volta a ler os mesmos textos a cada letra escrita


def source_label(source: str) -> str:
    """Origem dos metadados, em palavras de quem usa (e não «heurística»)."""
    return {"crossref": "CrossRef ✓", "manual": tr("manual ✎"),
            "revisto": tr("revisto ✓")}.get(source, tr("estimado · rever"))


def _authors_short(article: Article) -> str:
    authors = article.metadata.authors
    if not authors:
        return ""
    first = authors[0].split(",")[0]
    return first if len(authors) == 1 else f"{first} et al." if len(authors) > 2 else " & ".join(a.split(",")[0] for a in authors)


class ArticleTableModel(QAbstractTableModel):
    ArticleRole = Qt.UserRole + 1

    def __init__(self, articles: list[Article], parent=None, secondary: list[Article] | None = None):
        super().__init__(parent)
        self.articles = articles
        self.secondary = {id(a) for a in (secondary or [])}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.articles)

    def columnCount(self, parent=QModelIndex()):
        return len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return tr(COLUMNS[section])
        return None

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        art = self.articles[index.row()]
        m = art.metadata
        col = index.column()
        if role == self.ArticleRole:
            return art
        if role == Qt.DisplayRole:
            if col == 0:
                marks = ("⇄ " if art.auto_cluster is not None else "") + ("↪ " if id(art) in self.secondary else "") + ("⧉ " if art.duplicates else "")
                tags = ("   🏷 " + ", ".join(art.tags)) if art.tags else ""
                return marks + art.display_title + ("  ✎" if art.note else "") + tags
            if col == 1:
                return _authors_short(art)
            if col == 2:
                return m.year
            if col == 3:
                return m.journal
            if col == 4:
                if art.error:
                    return {"protected": tr("protegido"), "damaged": tr("danificado"),
                            "missing": tr("não encontrado")}.get(art.error_kind, tr("erro"))
                if art.needs_ocr:
                    return tr("sem texto")
                label = source_label(m.source)
                return label + (" · OCR" if art.ocr_used else "")
        if role == Qt.ToolTipRole:
            parts = [art.display_title, art.path.name]  # o título pode estar cortado na coluna
            if art.auto_cluster is not None:
                parts.append(tr("Mudado para este grupo à mão."))
            if id(art) in self.secondary:
                parts.append(tr("Também pertence a este tópico (não é o tema principal do artigo)."))
            if art.error:
                parts.append(art.error)
            if art.top_terms:
                parts.append(tr("Termos: {terms}", terms=", ".join(art.top_terms)))
            if m.doi:
                parts.append("DOI: " + m.doi)
            if art.duplicates:
                parts.append(tr("Duplicado ({reason}) de: {files}", reason=reason_text(art.duplicate_reason),
                                files=", ".join(d.path.name for d in art.duplicates)))
            if art.tags:
                parts.append(tr("Etiquetas: {tags}", tags=", ".join(art.tags)))
            if art.note:
                note = art.note if len(art.note) <= 300 else art.note[:300] + "…"
                parts.append(tr("Nota: {note}", note=note))
            return plain_tooltip("\n".join(parts))
        if role == Qt.UserRole:  # texto pesquisável pelo filtro
            return " ".join([art.display_title, " ".join(m.authors), m.journal, m.year, " ".join(m.keywords),
                             " ".join(art.top_terms), art.path.name, art.note,
                             " ".join("#" + t for t in art.tags)])
        return None

    def refresh(self, article: Article) -> None:
        if article in self.articles:
            row = self.articles.index(article)
            self.dataChanged.emit(self.index(row, 0), self.index(row, len(COLUMNS) - 1))


class ArticleFilterModel(QSortFilterProxyModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._needle = ""
        self.setSortCaseSensitivity(Qt.CaseInsensitive)

    def set_needle(self, text: str) -> None:
        needle = fold(text).strip()  # sem acentos, como na pesquisa no texto
        if hasattr(self, "beginFilterChange"):  # Qt >= 6.10
            self.beginFilterChange()
            self._needle = needle
            self.endFilterChange()
        else:
            self._needle = needle
            self.invalidateFilter()

    def filterAcceptsRow(self, row, parent):
        if not self._needle:
            return True
        idx = self.sourceModel().index(row, 0, parent)
        haystack = _fold(self.sourceModel().data(idx, Qt.UserRole) or "")
        return all(word in haystack for word in self._needle.split())
