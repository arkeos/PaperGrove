"""Janela de grafos: rede de coautoria e rede de palavras-chave.

Cada nó é um autor ou uma palavra-chave; a cor é o grupo temático mais comum entre os
seus artigos. Clicar num nó mostra os PDFs associados; clicar num PDF abre-o na janela
principal.
"""

from __future__ import annotations

import math
from html import escape
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSettings, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGraphicsEllipseItem,
    QGraphicsItem,
    QGraphicsLineItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, DATA_ID
from ..graphs import AUTHORS, KEYWORDS, Graph, build_graph, dominant_cluster, layout, strip_accents, write_graphml
from ..i18n import heading, isolate, plural, tr
from ..models import Article, Cluster
from .bidi import bidi_view, rich
from .plain import plain_label, plain_tooltip
from .style import MUTED

# Paleta categórica (ordem fixa, validada para daltonismo). Grupos a partir do 9.º ficam a cinzento.
PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
OTHER = "#a3a9b5"
EDGE = QColor(120, 130, 150, 70)
EDGE_HI = QColor(36, 87, 197, 200)
SCENE_SIZE = 900.0


def cluster_color(cluster: int) -> str:
    return PALETTE[cluster] if 0 <= cluster < len(PALETTE) else OTHER


class NodeItem(QGraphicsEllipseItem):
    def __init__(self, key: str, radius: float, color: str, canvas: "GraphCanvas"):
        super().__init__(-radius, -radius, 2 * radius, 2 * radius)
        self.key, self.canvas, self.radius = key, canvas, radius
        self.edges: list[tuple[QGraphicsLineItem, "NodeItem"]] = []
        self.label: QGraphicsSimpleTextItem | None = None
        self.always_label = False
        self.setBrush(QBrush(QColor(color)))
        self.setPen(QPen(QColor("#ffffff"), 1.5))  # anel da cor do fundo entre nós sobrepostos
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setZValue(2)

    def hoverEnterEvent(self, event):
        self.canvas.highlight(self.key)
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self.canvas.highlight(self.canvas.selected)
        super().hoverLeaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.canvas.select(self.key)
        super().mousePressEvent(event)


class GraphCanvas(QGraphicsView):
    node_clicked = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._zoomed = False
        self.setScene(QGraphicsScene(self))
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setBackgroundBrush(QColor("#ffffff"))
        self.setStyleSheet("border: 1px solid #e1e4ea; border-radius: 8px;")
        self.items_by_key: dict[str, NodeItem] = {}
        self.graph: Graph | None = None
        self.selected = ""
        self.lines: list[tuple[QGraphicsLineItem, NodeItem, NodeItem]] = []
        self.ranked: list[str] = []
        self.n_labels = 0

    def show_graph(self, graph: Graph, positions: dict[str, tuple[float, float]], n_labels: int = 25) -> None:
        scene = self.scene()
        scene.clear()
        self.items_by_key, self.graph, self.selected = {}, graph, ""
        self.ranked, self.n_labels = [], n_labels
        self.lines: list[tuple[QGraphicsLineItem, NodeItem, NodeItem]] = []
        if not graph.nodes:
            return
        biggest = max(n.size for n in graph.nodes.values())
        half = SCENE_SIZE / 2
        for key, node in graph.nodes.items():
            x, y = positions.get(key, (0.0, 0.0))
            radius = 5 + 13 * math.sqrt(node.size / biggest)
            item = NodeItem(key, radius, cluster_color(dominant_cluster(node)), self)
            item.setPos(x * half, y * half)
            if node.inferred:
                item.setBrush(QBrush(QColor(cluster_color(dominant_cluster(node))), Qt.Dense3Pattern))
            item.setToolTip(plain_tooltip(self._tooltip(node)))
            scene.addItem(item)
            self.items_by_key[key] = item
        max_w = max((e.weight for e in graph.edges.values()), default=1)
        for (a, b), edge in graph.edges.items():
            ia, ib = self.items_by_key.get(a), self.items_by_key.get(b)
            if ia is None or ib is None:
                continue
            line = QGraphicsLineItem(ia.pos().x(), ia.pos().y(), ib.pos().x(), ib.pos().y())
            width = 1 + 3 * (edge.weight - 1) / max(max_w - 1, 1)
            line.setPen(QPen(EDGE, width))
            line.setData(0, width)
            line.setZValue(0)
            line.setToolTip(plain_tooltip(tr("{a} — {b}: {n} artigo(s) em comum",
                                             a=graph.nodes[a].label, b=graph.nodes[b].label, n=edge.weight)))
            scene.addItem(line)
            self.lines.append((line, ia, ib))
            ia.edges.append((line, ib))
            ib.edges.append((line, ia))
        font = QFont()
        font.setPointSizeF(8.5)
        ranked = sorted(graph.nodes, key=lambda k: (-graph.nodes[k].size, -len(self.items_by_key[k].edges)))
        self.ranked = ranked
        for key in ranked:
            item = self.items_by_key[key]
            label = QGraphicsSimpleTextItem(graph.nodes[key].label)
            label.setFont(font)
            label.setBrush(QColor("#1f2430"))
            label.setFlag(QGraphicsItem.ItemIgnoresTransformations)
            label.setPos(item.pos() + QPointF(item.radius + 2, -item.radius - 2))
            label.setZValue(3)
            item.label = label
            label.hide()  # _place_labels escolhe os que cabem
            scene.addItem(label)
        # Só os nós contam: os nomes têm tamanho fixo no ecrã e, medidos na cena, encolhiam o grafo.
        xs = [i.pos().x() for i in self.items_by_key.values()]
        ys = [i.pos().y() for i in self.items_by_key.values()]
        scene.setSceneRect(QRectF(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)).adjusted(-60, -40, 130, 40))
        self.fit()

    def _tooltip(self, node) -> str:
        text = f"{node.label}\n" + plural(node.size, "{n} artigo", "{n} artigos")
        others = [v for v in node.variants if v != node.label]
        if others:
            text += "\n" + tr("Também escrito: {names}", names="; ".join(others[:6]))
        if node.inferred:
            text += "\n" + tr("(termo característico: os artigos não indicam palavras-chave)")
        return text

    def fit(self) -> None:
        if self.scene().items():
            self.fitInView(self.scene().sceneRect(), Qt.KeepAspectRatio)
        self._zoomed = False
        self._place_labels()

    def _free_labels(self, keys: list[str], limit: int | None = None) -> set[str]:
        """Os nomes que cabem sem se sobrepor, por ordem de importância."""
        placed: list[QRectF] = []
        out: set[str] = set()
        for key in keys:
            if limit is not None and len(out) >= limit:
                break
            label = self.items_by_key[key].label
            size = label.boundingRect()
            corner = self.viewportTransform().map(label.pos())
            rect = QRectF(corner.x(), corner.y(), size.width() + 4, size.height())
            if not any(rect.intersects(other) for other in placed):
                placed.append(rect)
                out.add(key)
        return out

    def _place_labels(self) -> None:
        """Ao aproximar há mais espaço, por isso aparecem mais nomes."""
        if not self.ranked:
            return
        zoom = max(1.0, self.transform().m11() / max(self._fit_scale(), 1e-6))
        free = self._free_labels(self.ranked, int(self.n_labels * zoom ** 2))
        for key, item in self.items_by_key.items():
            item.always_label = key in free
        self.highlight(self.selected)

    def _fit_scale(self) -> float:
        rect, view = self.scene().sceneRect(), self.viewport().size()
        return min(view.width() / max(rect.width(), 1), view.height() / max(rect.height(), 1))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._zoomed:
            self._place_labels()
        else:
            self.fit()  # ocupa a área toda, a não ser que a pessoa já tenha escolhido o zoom

    def wheelEvent(self, event):
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.scale(factor, factor)
        self._zoomed = True
        self._place_labels()

    def select(self, key: str) -> None:
        self.selected = key
        self.highlight(key)
        self.node_clicked.emit(key)

    def center_on(self, key: str) -> None:
        item = self.items_by_key.get(key)
        if item is not None:
            self.centerOn(item)

    def highlight(self, key: str) -> None:
        """Realça o nó e os vizinhos; os restantes ficam esbatidos."""
        focus = self.items_by_key.get(key)
        near = ({focus} | {n for _, n in focus.edges}) if focus else set()
        named = self._free_labels([key, *(k for k in self.ranked if k != key and self.items_by_key[k] in near)]
                                  ) if focus else set()
        for item in self.items_by_key.values():
            item.setOpacity(1.0 if focus is None or item in near else 0.25)
            ring = QColor("#13306e") if item is focus else QColor("#ffffff")
            item.setPen(QPen(ring, 2.5 if item is focus else 1.5))
            if item.label is not None:
                item.label.setVisible(item.always_label if focus is None else item.key in named)
        for line, a, b in self.lines:
            width = line.data(0)
            if focus is not None and focus in (a, b):
                line.setPen(QPen(EDGE_HI, width + 0.5))
                line.setOpacity(1.0)
            else:
                line.setPen(QPen(EDGE, width))
                line.setOpacity(1.0 if focus is None else 0.3)

    def save_png(self, path: Path) -> bool:
        rect = self.scene().sceneRect()
        scale = 2.0
        image = QImage(int(rect.width() * scale), int(rect.height() * scale), QImage.Format_ARGB32)
        image.fill(QColor("#ffffff"))
        painter = QPainter(image)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        self.scene().render(painter, QRectF(image.rect()), rect)
        painter.end()
        return image.save(str(path))


class GraphWindow(QWidget):
    """Janela independente com os grafos de autores e de palavras-chave."""

    article_requested = Signal(object)  # Article

    def __init__(self, articles: list[Article], clusters: list[Cluster], group_of, folder: Path | None = None,
                 parent=None):
        super().__init__(parent, Qt.Window)
        self.setWindowTitle(tr("Grafos — {app}", app=tr(APP_NAME)))
        self.resize(1250, 780)
        self.settings = QSettings(DATA_ID, DATA_ID)
        self.articles, self.clusters, self.group_of, self.folder = articles, clusters, group_of, folder
        self.full: Graph | None = None
        self.graph: Graph | None = None

        self.kind = QComboBox()
        self.kind.addItem(tr("Coautoria (autores)"), AUTHORS)
        self.kind.addItem(tr("Palavras-chave"), KEYWORDS)
        self.kind.setToolTip(tr("Coautoria: autores ligados quando assinam o mesmo artigo.\n"
                                "Palavras-chave: termos ligados quando aparecem no mesmo artigo."))
        self.min_weight = QSpinBox()
        self.min_weight.setRange(1, 20)
        self.min_weight.setToolTip(tr("Mostrar só ligações com pelo menos este número de artigos em comum"))
        self.max_nodes = QSpinBox()
        self.max_nodes.setRange(10, 600)
        self.max_nodes.setSingleStep(25)
        self.max_nodes.setValue(150)
        self.max_nodes.setToolTip(tr("Número máximo de nós (ficam os que têm mais artigos)"))
        self.hide_isolated = QCheckBox(tr("Esconder nós sem ligações"))
        self.use_terms = QCheckBox(tr("Completar com termos característicos"))
        self.use_terms.setChecked(True)
        self.use_terms.setToolTip(tr("Os artigos sem palavras-chave usam os termos que o agrupamento temático "
                                     "encontrou (nós com padrão)."))
        self.find = QLineEdit()
        self.find.setPlaceholderText(tr("Procurar nó…"))
        self.find.setClearButtonEnabled(True)
        self.find.setFixedWidth(200)
        self.find.returnPressed.connect(self._find_node)
        fit_btn = QPushButton(tr("Ajustar"))
        fit_btn.setToolTip(tr("Ver o grafo inteiro (a roda do rato aproxima, arrastar desloca)"))
        png_btn = QPushButton(tr("Imagem (PNG)…"))
        gml_btn = QPushButton(tr("GraphML (Gephi)…"))
        gml_btn.setToolTip(tr("Exportar para o Gephi, Cytoscape ou yEd"))

        top = QHBoxLayout()
        for w in (QLabel(tr("Grafo:")), self.kind, QLabel(tr("  Ligações mín.:")), self.min_weight,
                  QLabel(tr("  Máx. nós:")), self.max_nodes):
            top.addWidget(w)
        top.addStretch(1)
        for w in (fit_btn, png_btn, gml_btn):
            top.addWidget(w)
        # Em duas linhas: numa só, a janela não cabia num portátil (sobretudo em francês).
        options = QHBoxLayout()
        for w in (self.hide_isolated, self.use_terms):
            options.addWidget(w)
        options.addStretch(1)
        options.addWidget(self.find)

        self.info = plain_label()
        self.info.setObjectName("hint")
        self.info.setWordWrap(True)
        self.legend = QLabel()
        self.legend.setObjectName("hint")
        self.legend.setWordWrap(True)
        self.legend.setTextFormat(Qt.RichText)

        self.canvas = GraphCanvas()
        self.canvas.node_clicked.connect(self._show_node)
        fit_btn.clicked.connect(self.canvas.fit)
        png_btn.clicked.connect(lambda: self.export_png())
        gml_btn.clicked.connect(lambda: self.export_graphml())

        side = QWidget()
        side.setMinimumWidth(300)
        self.node_title = plain_label(tr("Clique num nó para ver os artigos."))
        self.node_title.setObjectName("panelTitle")
        self.node_title.setWordWrap(True)
        self.node_info = plain_label()
        self.node_info.setObjectName("hint")
        self.node_info.setWordWrap(True)
        self.article_list = QListWidget()
        bidi_view(self.article_list)
        self.article_list.setWordWrap(True)
        self.article_list.setAccessibleName(tr("Artigos"))
        self.article_list.itemClicked.connect(self._on_article_item)
        self.article_list.itemActivated.connect(self._on_article_item)  # Enter
        self.article_list.setToolTip(tr("Clique para abrir o artigo na janela principal"))
        self.neighbour_list = QListWidget()
        bidi_view(self.neighbour_list)
        self.neighbour_list.itemClicked.connect(lambda it: self.select_node(it.data(Qt.UserRole)))
        self.neighbour_list.itemActivated.connect(lambda it: self.select_node(it.data(Qt.UserRole)))  # Enter
        self.neighbour_list.setAccessibleName(tr("Nós ligados"))
        self.neighbour_title = QLabel()
        self.neighbour_title.setObjectName("hint")
        sl = QVBoxLayout(side)
        sl.addWidget(self.node_title)
        sl.addWidget(self.node_info)
        sl.addWidget(QLabel(tr("Artigos:")))
        sl.addWidget(self.article_list, 3)
        sl.addWidget(self.neighbour_title)
        sl.addWidget(self.neighbour_list, 2)

        split = QSplitter(Qt.Horizontal)
        split.addWidget(self.canvas)
        split.addWidget(side)
        split.setSizes([880, 340])
        split.setChildrenCollapsible(False)

        layout_ = QVBoxLayout(self)
        layout_.addLayout(top)
        layout_.addLayout(options)
        layout_.addWidget(self.info)
        layout_.addWidget(split, 1)
        layout_.addWidget(self.legend)

        saved = self.settings.value("graph_kind", AUTHORS)
        self.kind.setCurrentIndex(max(0, self.kind.findData(saved)))
        self.kind.currentIndexChanged.connect(self.rebuild)
        self.use_terms.toggled.connect(self.rebuild)
        self.min_weight.valueChanged.connect(self.redraw)
        self.max_nodes.valueChanged.connect(self.redraw)
        self.hide_isolated.toggled.connect(self.redraw)
        self.rebuild()

    # ------------------------------------------------------------ dados
    def set_data(self, articles: list[Article], clusters: list[Cluster], folder: Path | None = None) -> None:
        self.articles, self.clusters, self.folder = articles, clusters, folder
        self.rebuild()

    def rebuild(self) -> None:
        kind = self.kind.currentData()
        self.settings.setValue("graph_kind", kind)
        self.use_terms.setVisible(kind == KEYWORDS)
        self.full = build_graph(kind, self.articles, self.use_terms.isChecked())
        self.redraw()

    def redraw(self) -> None:
        if self.full is None:
            return
        self.graph = self.full.filtered(self.min_weight.value(), self.max_nodes.value(),
                                        self.hide_isolated.isChecked())
        self.canvas.show_graph(self.graph, layout(self.graph))
        self._clear_side()
        self._update_info()
        self._update_legend()

    def _update_info(self) -> None:
        full, g = self.full, self.graph
        kind = self.kind.currentData()
        what = tr("autores") if kind == AUTHORS else tr("palavras-chave")
        text = tr("{shown} de {total} {what} · {links} ligações · {covered} de {n} artigos com {what}",
                  shown=len(g.nodes), total=len(full.nodes), what=what, links=len(g.edges),
                  covered=full.covered, n=full.total)
        if kind == AUTHORS and full.covered < full.total:
            text += tr(". Os autores vêm do CrossRef (com DOI e modo online) ou dos metadados do PDF; "
                       "pode acrescentá-los no separador «Metadados / RIS» da pré-visualização.")
        comps = [c for c in g.components() if len(c) > 1]
        if comps:
            text += " · " + plural(len(comps), "{n} comunidade ligada", "{n} comunidades ligadas")
        self.info.setText(text)

    def refresh_legend(self) -> None:
        self._update_legend()

    def _update_legend(self) -> None:
        used = {dominant_cluster(n) for n in (self.graph.nodes.values() if self.graph else [])}
        parts = []
        for c in self.clusters:
            if c.id in used:
                parts.append(f'<span style="color:{cluster_color(c.id)}">●</span> {isolate(escape(c.label))}')
        if any(i >= len(PALETTE) or i < 0 for i in used):
            parts.append(f'<span style="color:{OTHER}">●</span> {tr("outros grupos")}')
        self.legend.setText(rich(tr("Cor = grupo temático mais comum: ") + " &nbsp; ".join(parts)) if parts else "")

    # ------------------------------------------------------------ painel lateral
    def _clear_side(self) -> None:
        self.node_title.setText(tr("Clique num nó para ver os artigos."))
        self.node_info.clear()
        self.article_list.clear()
        self.neighbour_list.clear()
        self.neighbour_title.clear()

    def select_node(self, key: str) -> None:
        if self.graph is not None and key in self.graph.nodes:
            self.canvas.select(key)
            self.canvas.center_on(key)

    def _show_node(self, key: str) -> None:
        node = self.graph.nodes[key]
        self.node_title.setText(heading(node.label))
        info = plural(node.size, "{n} artigo", "{n} artigos")
        others = [v for v in node.variants if v != node.label]
        if others:
            info += " · " + tr("Também escrito: {names}", names="; ".join(others))
        if node.inferred:
            info += " · " + tr("(termo característico: os artigos não indicam palavras-chave)")
        self.node_info.setText(info)
        self.article_list.clear()
        for art in sorted(node.articles, key=lambda a: (a.metadata.year or "9999", a.display_title.lower())):
            year = f" ({art.metadata.year})" if art.metadata.year else ""
            item = QListWidgetItem(f"{art.display_title}{year}\n{art.path.name}")
            item.setData(Qt.UserRole, art)
            item.setToolTip(plain_tooltip(str(art.path)))
            self.article_list.addItem(item)
        self.neighbour_list.clear()
        neighbours = self.full.neighbours(key)
        self.neighbour_title.setText(
            tr("Coautores:") if self.kind.currentData() == AUTHORS else tr("Aparece com:"))
        for other, edge in neighbours:
            item = QListWidgetItem(f"{self.full.nodes[other].label}  ({edge.weight})")
            item.setData(Qt.UserRole, other)
            if other not in self.graph.nodes:
                item.setForeground(QColor(MUTED))
                item.setToolTip(tr("Escondido pelos filtros atuais"))
            self.neighbour_list.addItem(item)

    def _on_article_item(self, item: QListWidgetItem) -> None:
        self.article_requested.emit(item.data(Qt.UserRole))

    def _find_node(self) -> None:
        needle = self.find.text().strip().lower()
        if not needle or self.graph is None:
            return
        needle = strip_accents(needle)
        for key, node in sorted(self.graph.nodes.items(), key=lambda kv: -kv[1].size):
            if any(needle in strip_accents(v).lower() for v in [node.label, *node.variants]):
                self.select_node(key)
                return
        self.node_title.setText(tr("Nenhum nó corresponde a «{text}».", text=self.find.text().strip()))

    # ------------------------------------------------------------ exportação
    def _target(self, title: str, suffix: str, filt: str) -> Path | None:
        name = tr("coautoria") if self.kind.currentData() == AUTHORS else tr("palavras-chave")
        start = str((self.folder or Path.home()) / f"{name}{suffix}")
        target, _ = QFileDialog.getSaveFileName(self, title, start, filt)
        return Path(target) if target else None

    def export_graphml(self, path: Path | None = None) -> Path | None:
        if self.graph is None:
            return None
        interactive = path is None
        path = path or self._target(tr("Exportar GraphML"), ".graphml", "GraphML (*.graphml)")
        if path is None:
            return None
        try:
            write_graphml(self.graph, path, self.group_of)
        except OSError as exc:
            if interactive:
                QMessageBox.critical(self, tr(APP_NAME), tr("Não foi possível escrever os ficheiros:\n{error}", error=exc))
            return None
        return path

    def export_png(self, path: Path | None = None) -> Path | None:
        interactive = path is None
        path = path or self._target(tr("Guardar imagem"), ".png", "PNG (*.png)")
        if path is None:
            return None
        if not self.canvas.save_png(path):
            if interactive:
                QMessageBox.critical(self, tr(APP_NAME), tr("Não foi possível guardar a imagem."))
            return None
        return path
