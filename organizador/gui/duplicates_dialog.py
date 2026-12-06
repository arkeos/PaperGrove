"""Janela com os artigos repetidos encontrados na pasta."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QProcess, QUrl, Qt, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from ..duplicates import reason_text
from ..i18n import plural, tr
from ..models import Article


def _size(path: Path) -> str:
    try:
        n = path.stat().st_size
    except OSError:
        return ""
    return f"{n / 1_048_576:.1f} MB" if n >= 1_048_576 else f"{max(1, n // 1024)} KB"


def show_in_folder(path: Path) -> None:
    if sys.platform == "win32":
        QProcess.startDetached("explorer.exe", ["/select,", str(path)])
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))


class DuplicatesDialog(QDialog):
    article_requested = Signal(object)  # Article: mostrar na janela principal

    def __init__(self, groups: list[list[Article]], root: Path | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Artigos duplicados"))
        self.resize(900, 520)
        self.root = root
        n_files = sum(len(g) for g in groups)
        intro = QLabel(tr("Artigos repetidos: {groups}, em {files} ficheiros. Nada é apagado: decida quais "
                          "quer manter e remova os outros no Explorador do Windows.",
                          groups=plural(len(groups), "{n} artigo", "{n} artigos"),
                          files=n_files))
        intro.setWordWrap(True)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([tr("Artigo / ficheiro"), tr("Pasta"), tr("Págs."), tr("Tamanho"), tr("Metadados")])
        self.tree.setAlternatingRowColors(True)
        self.tree.setRootIsDecorated(True)
        header = self.tree.header()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for col in (1, 2, 3, 4):
            header.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        for group in groups:
            top = QTreeWidgetItem([f"{group[0].display_title}  —  {reason_text(group[0].duplicate_reason)}"])
            font = top.font(0)
            font.setBold(True)
            top.setFont(0, font)
            for art in group:
                folder = art.path.parent
                if root is not None:
                    try:
                        folder = folder.relative_to(root)
                    except ValueError:
                        pass
                child = QTreeWidgetItem([art.path.name, str(folder) if str(folder) != "." else "·",
                                         str(art.page_count or ""), _size(art.path),
                                         {"crossref": "CrossRef", "manual": tr("manual")}.get(
                                             art.metadata.source, tr(art.metadata.source))])
                child.setData(0, Qt.UserRole, art)
                child.setToolTip(0, str(art.path))
                top.addChild(child)
            self.tree.addTopLevelItem(top)
            top.setFirstColumnSpanned(True)  # só tem efeito depois de o item estar na árvore
            top.setExpanded(True)
        self.tree.itemDoubleClicked.connect(lambda item, _col: self._show_in_app(item))
        self.tree.currentItemChanged.connect(lambda *_: self._update_buttons())

        self.open_btn = QPushButton(tr("Abrir PDF"))
        self.open_btn.clicked.connect(lambda: self._with_article(
            lambda a: QDesktopServices.openUrl(QUrl.fromLocalFile(str(a.path)))))
        self.folder_btn = QPushButton(tr("Mostrar na pasta"))
        self.folder_btn.clicked.connect(lambda: self._with_article(lambda a: show_in_folder(a.path)))
        self.app_btn = QPushButton(tr("Ver na aplicação"))
        self.app_btn.clicked.connect(lambda: self._show_in_app(self.tree.currentItem()))
        close = QDialogButtonBox(QDialogButtonBox.Close)
        close.rejected.connect(self.reject)
        buttons = QHBoxLayout()
        for b in (self.open_btn, self.folder_btn, self.app_btn):
            buttons.addWidget(b)
        buttons.addStretch()
        buttons.addWidget(close)

        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addWidget(self.tree)
        layout.addLayout(buttons)
        self._update_buttons()

    def current_article(self) -> Article | None:
        item = self.tree.currentItem()
        return item.data(0, Qt.UserRole) if item is not None else None

    def _with_article(self, action) -> None:
        art = self.current_article()
        if art is not None:
            action(art)

    def _show_in_app(self, item) -> None:
        art = item.data(0, Qt.UserRole) if item is not None else None
        if art is not None:
            self.article_requested.emit(art)

    def _update_buttons(self) -> None:
        on = self.current_article() is not None
        for b in (self.open_btn, self.folder_btn, self.app_btn):
            b.setEnabled(on)
