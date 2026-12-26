"""Texto vindo de fora (PDF, CrossRef, nomes de ficheiros) mostrado sempre como texto simples.

O Qt decide sozinho se um texto é HTML. Um título como ``<img src="//servidor/x.png">`` era lido como
uma imagem e a aplicação ia buscá-la à rede; no Windows, isso envia as credenciais (NTLM) ao servidor.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import Qt as GuiQt
from PySide6.QtWidgets import QLabel


def plain_label(text: str = "") -> QLabel:
    """QLabel que nunca interpreta HTML."""
    label = QLabel()
    label.setTextFormat(Qt.PlainText)
    label.setText(text)
    return label


def plain_tooltip(text: str) -> str:
    """Texto para setToolTip/ToolTipRole: o que pareça HTML aparece tal como está escrito."""
    # As tooltips não têm setTextFormat; só se converte quando é preciso, para não mudar o aspeto das outras.
    return GuiQt.convertFromPlainText(text) if GuiQt.mightBeRichText(text) else text
