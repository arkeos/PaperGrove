"""Janela «Renomear PDFs»: padrão, pré-visualização e confirmação (0.16.0)."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHeaderView, QLabel, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout,
)

from .. import APP_NAME
from ..i18n import plural, tr
from ..models import Article
from .bidi import bidi_view
from .plain import plain_label, plain_tooltip
from .style import MUTED
from ..rename import DEFAULT_PATTERN, PRESETS, RenamePlan, plan_renames, unknown_fields


class RenameDialog(QDialog):
    """Mostra o nome atual e o nome novo de cada PDF. Só os marcados são renomeados."""

    def __init__(self, articles: list[Article], pattern: str = DEFAULT_PATTERN, ascii_only: bool = False,
                 parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Renomear PDFs") + f" · {tr(APP_NAME)}")
        self.resize(900, 560)
        self.articles = articles
        self.plans: list[RenamePlan] = []

        self.pattern = QComboBox()
        self.pattern.setEditable(True)
        self.pattern.addItems(PRESETS if pattern in PRESETS else [pattern, *PRESETS])
        self.pattern.setCurrentText(pattern)
        self.pattern.setMinimumWidth(320)
        self.ascii_cb = QCheckBox(tr("Só letras sem acentos e sem espaços (para programas antigos)"))
        self.ascii_cb.setChecked(ascii_only)
        fields = QLabel(tr("Campos: {autor} apelido do 1.º autor · {autores} Silva, Silva_Costa ou Silva_et_al · "
                           "{ano} · {titulo} primeiras 8 palavras, sem subtítulo · {titulo_completo} · "
                           "{revista}. Os campos vazios desaparecem com o separador."))
        fields.setObjectName("hint")
        fields.setWordWrap(True)
        form = QFormLayout()
        form.addRow(tr("Padrão do nome"), self.pattern)
        form.addRow("", self.ascii_cb)
        form.addRow("", fields)

        self.tree = QTreeWidget()
        bidi_view(self.tree)
        self.tree.setAccessibleName(tr("Renomear PDFs"))
        self.tree.setHeaderLabels([tr("Nome atual"), tr("Nome novo")])
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Interactive)
        self.tree.header().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tree.setColumnWidth(0, 330)
        self.tree.itemChanged.connect(lambda *_: self._update_count())
        self.summary = plain_label()
        self.summary.setObjectName("hint")
        self.summary.setWordWrap(True)
        note = QLabel(tr("Só muda o nome dos ficheiros, na mesma pasta. As correções, notas e etiquetas "
                         "acompanham o PDF. Pode desfazer em «Pasta › Desfazer a última renomeação»."))
        note.setObjectName("hint")
        note.setWordWrap(True)

        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.buttons.button(QDialogButtonBox.Cancel).setText(tr("Cancelar"))
        self.buttons.button(QDialogButtonBox.Ok).setObjectName("primary")

        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(self.tree, 1)
        lay.addWidget(self.summary)
        lay.addWidget(note)
        lay.addWidget(self.buttons)

        self._timer = QTimer(self, singleShot=True, interval=250, timeout=self.refresh)
        self.pattern.editTextChanged.connect(lambda *_: self._timer.start())
        self.ascii_cb.toggled.connect(lambda *_: self.refresh())
        self.refresh()

    @property
    def pattern_text(self) -> str:
        return self.pattern.currentText().strip()

    def refresh(self) -> None:
        self.tree.blockSignals(True)
        self.tree.clear()
        bad = unknown_fields(self.pattern_text)
        self.plans = [] if bad else plan_renames(self.articles, self.pattern_text, self.ascii_cb.isChecked())
        grey = QBrush(QColor(MUTED))
        for i, plan in enumerate(self.plans):
            if plan.status == "same":
                continue
            item = QTreeWidgetItem([plan.old.name, plan.new.name if plan.changes else
                                    tr("(fica igual: faltam o título e o autor)")])
            item.setData(0, Qt.UserRole, i)
            item.setToolTip(0, plain_tooltip(str(plan.old)))
            if plan.changes:
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                item.setCheckState(0, Qt.Checked)
            else:
                item.setFlags(item.flags() & ~Qt.ItemIsUserCheckable)
                for col in (0, 1):
                    item.setForeground(col, grey)
            self.tree.addTopLevelItem(item)
        self.tree.blockSignals(False)
        if bad:
            self.summary.setText(tr("Campo desconhecido: {fields}", fields=", ".join("{" + f + "}" for f in bad)))
        self._update_count()

    def selected_plans(self) -> list[RenamePlan]:
        out = []
        for k in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(k)
            if item.checkState(0) == Qt.Checked:
                out.append(self.plans[item.data(0, Qt.UserRole)])
        return out

    def _update_count(self) -> None:
        n = len(self.selected_plans())
        ok = self.buttons.button(QDialogButtonBox.Ok)
        ok.setText(plural(n, "Renomear {n} ficheiro", "Renomear {n} ficheiros"))
        ok.setEnabled(n > 0)
        if unknown_fields(self.pattern_text):
            return
        same = sum(1 for p in self.plans if p.status == "same")
        skip = sum(1 for p in self.plans if p.status == "skip")
        text = plural(sum(1 for p in self.plans if p.changes), "{n} PDF com nome novo", "{n} PDFs com nome novo")
        if same:
            text += plural(same, " · {n} já tem este nome", " · {n} já têm este nome")
        if skip:
            text += plural(skip, " · {n} fica como está (sem título nem autor)",
                           " · {n} ficam como estão (sem título nem autor)")
        self.summary.setText(text)
