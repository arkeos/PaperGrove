"""Interface da direita para a esquerda (árabe): textos latinos dentro das listas e das páginas HTML."""

from __future__ import annotations

import re

from PySide6.QtCore import QItemSelectionModel, Qt
from PySide6.QtGui import QTextBlockFormat, QTextCursor
from PySide6.QtWidgets import QAbstractItemView, QStyledItemDelegate, QTableView, QTextBrowser

from ..i18n import is_rtl, isolate


class _BidiDelegate(QStyledItemDelegate):
    """Mostra cada linha na direção da sua própria língua: um título inglês numa lista árabe
    ficava com o ponto final à esquerda. Só muda o que se desenha, nunca os dados do modelo."""

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        # O Qt troca as mudanças de linha por U+2028 antes de desenhar.
        option.text = "".join(p if p in "\n\u2028" else isolate(p) for p in re.split("([\n\u2028])", option.text))


def bidi_view(view: QAbstractItemView) -> None:
    """A chamar em cada lista ou tabela com texto vindo dos artigos. Só tem efeito em árabe."""
    if is_rtl():
        view.setItemDelegate(_BidiDelegate(view))


def _mirror_row(match: re.Match) -> str:
    cells = re.findall(r"<(?:td|th)\b.*?</(?:td|th)>", match[1], re.DOTALL)
    return f"<tr>{''.join(reversed(cells))}</tr>"


def set_page(browser: QTextBrowser, html: str) -> None:
    """Põe uma página no QTextBrowser, na direção do idioma da aplicação."""
    if not is_rtl():
        browser.setHtml(html)
        return
    # O Qt escreve sempre as tabelas da esquerda para a direita: trocam-se as colunas e encostam-se à direita.
    html = re.sub(r"<tr>(.*?)</tr>", _mirror_row, html, flags=re.DOTALL).replace("<table", "<table align='right'")
    browser.setHtml(html)
    cursor = QTextCursor(browser.document())
    cursor.select(QTextCursor.Document)
    fmt = QTextBlockFormat()
    fmt.setLayoutDirection(Qt.RightToLeft)
    cursor.mergeBlockFormat(fmt)


def rich(html: str) -> str:
    """HTML curto para uma QLabel (legendas dos gráficos)."""
    return f'<div dir="rtl">{html}</div>' if html and is_rtl() else html


def select_row(table: QTableView, row: int) -> None:
    """Como ``table.selectRow``, que não faz nada com a janela da direita para a esquerda."""
    index = table.model().index(row, 0)
    table.selectionModel().setCurrentIndex(index, QItemSelectionModel.ClearAndSelect | QItemSelectionModel.Rows)
