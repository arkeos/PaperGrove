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
    QMessageBox,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from .. import APP_NAME
from ..duplicates import DUPLICATES_FOLDER, is_extra_copy, keeper, move_to_duplicates, reason_text
from ..i18n import plural, tr
from ..models import Article
from .models import source_label
from .bidi import bidi_view
from .plain import plain_tooltip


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
    about_to_move = Signal()  # fechar o PDF aberto na pré-visualização (o Windows não o deixava mover)
    files_moved = Signal(list)  # [(origem, destino)]: a pasta tem de ser reanalisada

    def __init__(self, groups: list[list[Article]], root: Path | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Artigos duplicados"))
        self.resize(900, 520)
        self.root = root
        self.groups = groups
        n_files = sum(len(g) for g in groups)
        self.extra = [a for g in groups for a in g if is_extra_copy(a)]
        intro = QLabel(tr("Artigos repetidos: {groups}, em {files} ficheiros. A cópia marcada com ✓ é a que "
                          "convém manter (tem correções ou notas, metadados do CrossRef, mais páginas). As "
                          "cópias a mais já não entram nas exportações RIS e podem ser postas de parte na "
                          "subpasta «{folder}»: nada é apagado.",
                          groups=plural(len(groups), "{n} artigo", "{n} artigos"),
                          files=n_files, folder=DUPLICATES_FOLDER))
        intro.setWordWrap(True)

        self.tree = QTreeWidget()
        bidi_view(self.tree)
        self.tree.setAccessibleName(tr("Artigos duplicados"))
        self.tree.setHeaderLabels([tr("Artigo / ficheiro"), tr("Pasta"), tr("Págs."), tr("Tamanho"), tr("Metadados"),
                                   tr("Manter")])
        self.tree.setAlternatingRowColors(True)
        self.tree.setRootIsDecorated(True)
        header = self.tree.header()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for col in (1, 2, 3, 4, 5):
            header.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        for group in groups:
            top = QTreeWidgetItem([f"{group[0].display_title}  —  {reason_text(group[0].duplicate_reason)}"])
            font = top.font(0)
            font.setBold(True)
            top.setFont(0, font)
            keep = keeper(group) if group[0].duplicate_reason != "version" else None
            for art in group:
                folder = art.path.parent
                if root is not None:
                    try:
                        folder = folder.relative_to(root)
                    except ValueError:
                        pass
                child = QTreeWidgetItem([art.path.name, str(folder) if str(folder) != "." else "·",
                                         str(art.page_count or ""), _size(art.path),
                                         source_label(art.metadata.source),
                                         "✓" if art is keep else ""])
                child.setData(0, Qt.UserRole, art)
                child.setToolTip(0, plain_tooltip(str(art.path)))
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
        self.move_btn = QPushButton(tr("Pôr de parte"))
        self.move_btn.setToolTip(tr("Mover este PDF para a subpasta «{folder}» (não é apagado)",
                                    folder=DUPLICATES_FOLDER))
        self.move_btn.clicked.connect(lambda: self.move_selected())
        self.move_all_btn = QPushButton(tr("Pôr de parte as cópias a mais ({n})…", n=len(self.extra)))
        self.move_all_btn.setToolTip(tr("Mover para «{folder}» todas as cópias não marcadas com ✓.\n"
                                        "As «outras versões» ficam onde estão.", folder=DUPLICATES_FOLDER))
        self.move_all_btn.clicked.connect(lambda: self.move_all_extra())
        self.move_all_btn.setEnabled(bool(self.extra) and root is not None)
        close = QDialogButtonBox(QDialogButtonBox.Close)
        close.rejected.connect(self.reject)
        buttons = QHBoxLayout()
        for b in (self.open_btn, self.folder_btn, self.app_btn, self.move_btn):
            buttons.addWidget(b)
        buttons.addStretch()
        buttons.addWidget(self.move_all_btn)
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
        self.move_btn.setEnabled(on and self.root is not None)

    def _move(self, articles: list[Article], question: str, confirm: bool) -> list:
        if not articles or self.root is None:
            return []
        if confirm and QMessageBox.question(self, tr(APP_NAME), question) != QMessageBox.Yes:
            return []
        self.about_to_move.emit()
        moved = move_to_duplicates(articles, self.root)
        if confirm and len(moved) < len(articles):
            QMessageBox.warning(self, tr(APP_NAME), tr("Não foi possível mover {n} ficheiros (estão abertos noutro "
                                                       "programa?).", n=len(articles) - len(moved)))
        if moved:
            self.files_moved.emit(moved)
            self.accept()
        return moved

    def move_selected(self, confirm: bool = True) -> list:
        art = self.current_article()
        if art is None:
            return []
        return self._move([art], tr("Mover «{name}» para a subpasta «{folder}»?\nA pasta é depois reanalisada.",
                                    name=art.path.name, folder=DUPLICATES_FOLDER), confirm)

    def move_all_extra(self, confirm: bool = True) -> list:
        return self._move(self.extra, plural(
            len(self.extra), "Mover {n} cópia a mais para a subpasta «{folder}»?\nA pasta é depois reanalisada.",
            "Mover {n} cópias a mais para a subpasta «{folder}»?\nA pasta é depois reanalisada.",
            folder=DUPLICATES_FOLDER), confirm)
