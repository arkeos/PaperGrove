"""Janela «Ajuda» (F1): por onde começar, métodos de agrupamento, símbolos e atalhos."""

from __future__ import annotations

from html import escape

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QTextBrowser, QVBoxLayout

from .. import APP_NAME
from ..i18n import tr
from .about import CSS
from .bidi import set_page


def _table(rows: list[tuple[str, str]]) -> str:
    return "<table class='list'>" + "".join(
        f"<tr><th>{escape(k)}</th><td>{escape(v)}</td></tr>" for k, v in rows) + "</table>"


def help_html() -> str:
    steps = [
        tr("Escolha uma pasta com PDFs. Os artigos aparecem agrupados por tema, na lista da esquerda."),
        tr("Clique num artigo para o ver. Em «Metadados / RIS» pode corrigir os dados ou marcá-los como revistos."),
        tr("Se um artigo estiver no grupo errado, selecione-o e use «Seleção › Mover para o grupo»."),
        tr("Em «Exportar», grave as referências em RIS (EndNote), BibTeX ou CSL-JSON (Zotero, Mendeley)."),
    ]
    methods = [
        (tr("Clássico (palavras-chave)"), tr("Compara as palavras dos artigos. Rápido; serve para começar.")),
        (tr("Tópicos (NMF)"), tr("Um artigo pode pertencer a vários temas.")),
        (tr("Semântico (significado)"), tr("Compara o significado, mesmo entre línguas diferentes. Mais lento.")),
    ]
    symbols = [
        ("⧉", tr("Artigo repetido na pasta.")),
        ("↪", tr("O tema principal do artigo é outro.")),
        ("⇄", tr("Artigo mudado de grupo à mão.")),
        ("✎", tr("Tem uma nota ou, na coluna «Metadados», correções à mão.")),
        ("🏷", tr("Tem etiquetas.")),
        (tr("estimado · rever"), tr("Dados lidos do PDF, sem confirmação do CrossRef.")),
        (tr("revisto ✓"), tr("Dados estimados que confirmou.")),
    ]
    keys = [
        ("Ctrl+O", tr("Abrir uma pasta")),
        ("F5", tr("Reanalisar a pasta")),
        ("Ctrl+F", tr("Ir para a caixa de pesquisa")),
        ("F2", tr("Dar um nome ao grupo")),
        ("PgUp / PgDn", tr("Mudar de página na pré-visualização")),
        ("Ctrl+G", tr("Abrir os grafos")),
        ("Ctrl+T", tr("Abrir a linha temporal")),
        ("F1", tr("Abrir esta ajuda")),
    ]
    return CSS + "".join([
        f"<h2>{escape(tr('Ajuda'))}</h2><ol>", *(f"<li>{escape(s)}</li>" for s in steps), "</ol>",
        "<h3>" + escape(tr("Métodos de agrupamento")) + "</h3>", _table(methods),
        "<h3>" + escape(tr("Símbolos")) + "</h3>", _table(symbols),
        "<h3>" + escape(tr("Teclado")) + "</h3>", _table(keys),
        "<h3>" + escape(tr("O que sai do computador")) + "</h3><p>" + escape(tr(
            "Com «Online» ligado, o DOI de cada artigo é enviado ao CrossRef; se não houver DOI, ou se não for "
            "conhecido, vão o título e o primeiro autor. Os PDFs, as notas e as etiquetas nunca são enviados.")) + "</p>",
    ])


class HelpDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Ajuda") + f" — {tr(APP_NAME)}")
        self.resize(720, 640)
        self.view = QTextBrowser()
        set_page(self.view, help_html())
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(self.view)
        layout.addWidget(buttons)
