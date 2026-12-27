"""Janela da linha temporal: artigos por ano e evolução dos temas.

Duas vistas do mesmo período: barras empilhadas (n.º de artigos de cada grupo) e linhas
com a quota de cada grupo (%). A cor de cada grupo é a mesma dos grafos. Clicar num
período mostra os seus artigos e termos mais frequentes; clicar num artigo abre-o na
janela principal.
"""

from __future__ import annotations

import math
from html import escape
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSettings, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, DATA_ID
from ..i18n import isolate, plural, tr
from ..models import Article, Cluster
from ..timeline import PERIODS, Timeline, build_timeline, write_csv
from .graph_view import OTHER, cluster_color
from .bidi import bidi_view, rich
from .plain import plain_label, plain_tooltip
from .style import ACCENT

COUNT, SHARE = "count", "share"
SURFACE = QColor("#ffffff")
INK = QColor("#1f2430")
INK_SOFT = QColor("#5b6375")
GRID = QColor("#e8ebf0")
HIGHLIGHT = QColor(36, 87, 197, 22)


def series_color(cluster_id: int) -> QColor:
    return QColor(cluster_color(cluster_id) if cluster_id >= 0 else OTHER)


def nice_step(max_value: float, ticks: int = 5) -> float:
    """Passo «redondo» (1, 2, 5 × 10^k) para as linhas da grelha."""
    if max_value <= 0:
        return 1
    raw = max_value / ticks
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 5, 10):
        if raw <= m * mag:
            return max(1, m * mag) if max_value >= 1 else m * mag
    return 10 * mag


def spread_labels(ends: list[tuple[float, int]], step: float, top: float,
                  bottom: float) -> list[tuple[float, float, int]]:
    """Afasta os nomes que ficariam sobrepostos. Devolve (y da linha, y do nome, grupo)."""
    order = sorted(ends)
    ys = []
    for y, _ in order:
        ys.append(max(y, ys[-1] + step) if ys else max(y, top))
    limit = bottom
    for i in range(len(ys) - 1, -1, -1):  # os que passaram do fundo sobem
        ys[i] = min(ys[i], limit)
        limit = ys[i] - step
    return [(y, new, cid) for (y, cid), new in zip(order, ys)]


class TimelineChart(QWidget):
    period_clicked = Signal(int)

    MARGIN = (52, 18, 18, 40)  # esquerda, topo, direita, baixo
    FADED = 0.18  # opacidade dos outros grupos quando há um realçado

    def __init__(self, parent=None):
        super().__init__(parent)
        self.timeline: Timeline | None = None
        self.mode = COUNT
        self.selected = -1
        self.series: list[int] = []
        self.emphasis: int | None = None  # grupo realçado a partir da legenda
        self.setMouseTracking(True)
        self.setMinimumSize(520, 320)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(tr("Artigos por período"))

    def set_data(self, timeline: Timeline, mode: str) -> None:
        self.timeline, self.mode = timeline, mode
        self.series = [c.id for c in timeline.clusters]
        if any(-1 in p.articles for p in timeline.periods):
            self.series.append(-1)
        if self.emphasis not in self.series:
            self.emphasis = None
        if self.selected >= len(timeline.periods):
            self.selected = -1
        self.update()

    # ------------------------------------------------------------ geometria
    def _plot(self) -> QRectF:
        l, t, r, b = self.MARGIN
        if self.mode == SHARE:
            r = self._label_width() + 34  # nomes dos grupos no fim das linhas
        return QRectF(l, t, max(10, self.width() - l - r), max(10, self.height() - t - b))

    def _label_width(self) -> int:
        return int(min(210, self.width() * 0.24))

    def _opacity(self, cid: int) -> float:
        return 1.0 if self.emphasis is None or cid == self.emphasis else self.FADED

    def emphasise(self, cid: int | None) -> None:
        self.emphasis = cid if cid in self.series else None
        self.update()

    def series_name(self, cid: int) -> str:
        return next((c.label for c in self.timeline.clusters if c.id == cid), tr("sem grupo"))

    def _slot(self) -> float:
        n = len(self.timeline.periods) if self.timeline else 1
        return self._plot().width() / max(1, n)

    def _x(self, i: int) -> float:
        return self._plot().left() + (i + 0.5) * self._slot()

    def _y_max(self) -> float:
        if self.mode == SHARE:
            return 100.0
        top = self.timeline.max_total if self.timeline else 1
        step = nice_step(top)
        return max(step, math.ceil(top / step) * step)

    def _y(self, value: float) -> float:
        p = self._plot()
        return p.bottom() - value / self._y_max() * p.height()

    def period_at(self, x: float) -> int:
        if not self.timeline or not self.timeline.periods:
            return -1
        i = int((x - self._plot().left()) // self._slot())
        return i if 0 <= i < len(self.timeline.periods) else -1

    # ------------------------------------------------------------ desenho
    def paintEvent(self, _event):
        painter = QPainter(self)
        self.paint(painter, self.width(), self.height())
        if self.hasFocus():  # só no ecrã: não entra na imagem exportada
            painter.setPen(QPen(QColor(ACCENT), 2))
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(QRectF(1, 1, self.width() - 2, self.height() - 2))

    def paint(self, painter: QPainter, width: int, height: int) -> None:
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setLayoutDirection(Qt.LeftToRight)  # o tempo corre para a direita, também em árabe
        painter.fillRect(QRectF(0, 0, width, height), SURFACE)
        tl = self.timeline
        if tl is None or not tl.periods:
            painter.setPen(INK_SOFT)
            painter.drawText(QRectF(0, 0, width, height), Qt.AlignCenter,
                             tr("Nenhum artigo tem ano de publicação conhecido."))
            return
        plot = self._plot()
        font = QFont(painter.font())
        font.setPointSizeF(max(7.5, font.pointSizeF() * 0.9))
        painter.setFont(font)
        fm = painter.fontMetrics()

        if 0 <= self.selected < len(tl.periods):
            s = self._slot()
            painter.fillRect(QRectF(plot.left() + self.selected * s, plot.top(), s, plot.height()), HIGHLIGHT)

        # Grelha e eixo y (recessivos).
        y_max = self._y_max()
        step = 20.0 if self.mode == SHARE else nice_step(y_max)
        v = 0.0
        while v <= y_max + 1e-9:
            y = self._y(v)
            painter.setPen(QPen(GRID, 1))
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            painter.setPen(INK_SOFT)
            text = f"{v:.0f}%" if self.mode == SHARE else f"{v:g}"
            painter.drawText(QRectF(0, y - 8, plot.left() - 8, 16), Qt.AlignRight | Qt.AlignVCenter, text)
            v += step

        # Rótulos do eixo x: saltam quando não cabem.
        labels = [p.label for p in tl.periods]
        widest = max(fm.horizontalAdvance(t) for t in labels) + 10
        every = max(1, math.ceil(widest / self._slot()))
        painter.setPen(INK_SOFT)
        for i, text in enumerate(labels):
            if i % every == 0 or i == len(labels) - 1 and (len(labels) - 1) % every >= every / 2:
                painter.drawText(QRectF(self._x(i) - widest, plot.bottom() + 6, 2 * widest, 18),
                                 Qt.AlignHCenter | Qt.AlignTop, text)
        painter.setPen(QPen(QColor("#c9ced8"), 1))
        painter.drawLine(QPointF(plot.left(), plot.bottom()), QPointF(plot.right(), plot.bottom()))

        if self.mode == COUNT:
            self._paint_bars(painter)
        else:
            self._paint_lines(painter)

    def _paint_bars(self, painter: QPainter) -> None:
        width = min(46.0, max(3.0, self._slot() * 0.68))
        gap = 2.0 if width > 6 else 0.0
        for i, p in enumerate(self.timeline.periods):
            bottom = self._y(0)
            segments = [(cid, p.count(cid)) for cid in self.series if p.count(cid)]
            for k, (cid, n) in enumerate(segments):
                top = self._y(self._value_below(p, cid) + n)
                rect = QRectF(self._x(i) - width / 2, top, width, bottom - top - (gap if k else 0))
                if rect.height() <= 0:
                    continue
                path = QPainterPath()
                if k == len(segments) - 1:  # extremo de dados arredondado
                    r = min(4.0, rect.height() / 2, width / 2)
                    path.moveTo(rect.bottomLeft())
                    path.lineTo(rect.left(), rect.top() + r)
                    path.quadTo(rect.topLeft(), QPointF(rect.left() + r, rect.top()))
                    path.lineTo(rect.right() - r, rect.top())
                    path.quadTo(rect.topRight(), QPointF(rect.right(), rect.top() + r))
                    path.lineTo(rect.bottomRight())
                    path.closeSubpath()
                else:
                    path.addRect(rect)
                painter.setOpacity(self._opacity(cid))
                painter.fillPath(path, series_color(cid))
                painter.setOpacity(1.0)
                bottom = top - gap
            if p.total:  # total por cima da barra (rótulo seletivo: só o total)
                painter.setPen(INK_SOFT)
                painter.drawText(QRectF(self._x(i) - 30, self._y(p.total) - 17, 60, 15),
                                 Qt.AlignHCenter | Qt.AlignBottom, str(p.total) if self._slot() > 18 else "")

    def _value_below(self, period, cid: int) -> int:
        total = 0
        for other in self.series:
            if other == cid:
                return total
            total += period.count(other)
        return total

    def _paint_lines(self, painter: QPainter) -> None:
        periods = self.timeline.periods
        ends: list[tuple[float, int]] = []
        for cid in sorted(self.series, key=lambda c: c == self.emphasis):  # o realçado por cima
            color = series_color(cid)
            points = [QPointF(self._x(i), self._y(100 * p.share(cid))) for i, p in enumerate(periods) if p.total]
            if not points:
                continue
            ends.append((points[-1].y(), cid))
            painter.setOpacity(self._opacity(cid))
            painter.setPen(QPen(color, 3 if cid == self.emphasis else 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            for a, b in zip(points, points[1:]):
                painter.drawLine(a, b)
            painter.setPen(QPen(SURFACE, 2))  # anel da cor do fundo
            painter.setBrush(color)
            for pt in points:
                painter.drawEllipse(pt, 4.5, 4.5)
            painter.setBrush(Qt.NoBrush)
            painter.setOpacity(1.0)
        if ends:
            last = max(i for i, p in enumerate(periods) if p.total)
            self._paint_names(painter, self._x(last), ends)

    def _paint_names(self, painter: QPainter, x: float, ends: list[tuple[float, int]]) -> None:
        """Nome de cada grupo no fim da sua linha: a cor sozinha não chega para as distinguir."""
        plot, fm = self._plot(), painter.fontMetrics()
        for y_line, y, cid in spread_labels(ends, fm.height() + 1, plot.top(), plot.bottom()):
            painter.setOpacity(self._opacity(cid))
            left = plot.right() + 22
            painter.setPen(QPen(series_color(cid), 1.5))
            painter.drawLine(QPointF(x + 6, y_line), QPointF(left - 4, y))
            painter.setPen(INK)
            painter.drawText(QRectF(left, y - fm.height() / 2, self._label_width(), fm.height()),
                             Qt.AlignLeft | Qt.AlignVCenter,
                             fm.elidedText(self.series_name(cid), Qt.ElideRight, self._label_width()))
        painter.setOpacity(1.0)

    # ------------------------------------------------------------ interação
    def tooltip_text(self, index: int) -> str:
        p = self.timeline.periods[index]
        lines = [f"<b>{p.label}</b> — " + plural(p.total, "{n} artigo", "{n} artigos")]
        names = {c.id: c.label for c in self.timeline.clusters}
        for cid in self.series:
            n = p.count(cid)
            if n:
                dot = f'<span style="color:{series_color(cid).name()}">■</span>'
                share = f" ({100 * p.share(cid):.0f}%)"
                lines.append(f"{dot} {escape(names.get(cid, tr('sem grupo')))}: {n}{share}")
        if p.terms:
            lines.append(tr("Termos: {terms}", terms=", ".join(escape(t) for t, _ in p.terms[:4])))
        return "<br>".join(lines)

    def mouseMoveEvent(self, event):
        i = self.period_at(event.position().x())
        if i >= 0 and self.timeline.periods[i].total:
            QToolTip.showText(event.globalPosition().toPoint(), self.tooltip_text(i), self)
            self.setCursor(Qt.PointingHandCursor)
        else:
            QToolTip.hideText()
            self.unsetCursor()

    def select(self, i: int) -> None:
        self.selected = i
        p = self.timeline.periods[i]
        self.setAccessibleDescription(f"{p.label}: " + plural(p.total, "{n} artigo", "{n} artigos"))
        self.update()
        self.period_clicked.emit(i)

    def mousePressEvent(self, event):
        i = self.period_at(event.position().x())
        if i >= 0:
            self.select(i)

    def keyPressEvent(self, event):
        """Setas, Início e Fim escolhem o período (os vazios são saltados)."""
        filled = [i for i, p in enumerate(self.timeline.periods) if p.total] if self.timeline else []
        after = [i for i in filled if i > self.selected]
        before = [i for i in filled if i < self.selected]
        targets = {Qt.Key_Right: after[:1], Qt.Key_Left: before[-1:], Qt.Key_Home: filled[:1],
                   Qt.Key_End: filled[-1:]}
        if event.key() not in targets:
            super().keyPressEvent(event)
        elif targets[event.key()]:
            self.select(targets[event.key()][0])

    def to_image(self, width: int = 1600, height: int = 800) -> QImage:
        image = QImage(width, height, QImage.Format_ARGB32)
        old = self.size()
        self.resize(width, height)
        painter = QPainter(image)
        self.paint(painter, width, height)
        painter.end()
        self.resize(old)
        return image


class TimelineWindow(QWidget):
    """Janela independente com a linha temporal da coleção."""

    article_requested = Signal(object)  # Article

    def __init__(self, articles: list[Article], clusters: list[Cluster], folder: Path | None = None, parent=None):
        super().__init__(parent, Qt.Window)
        self.setWindowTitle(tr("Linha temporal — {app}", app=tr(APP_NAME)))
        self.resize(1250, 720)
        self.settings = QSettings(DATA_ID, DATA_ID)
        self.articles, self.clusters, self.folder = articles, clusters, folder
        self.timeline: Timeline | None = None

        self.view = QComboBox()
        self.view.addItem(tr("Artigos por ano"), COUNT)
        self.view.addItem(tr("Evolução dos temas (%)"), SHARE)
        self.view.setToolTip(tr("Artigos por ano: quantos artigos de cada grupo em cada período.\n"
                                "Evolução dos temas: que parte dos artigos de cada período pertence a cada grupo."))
        self.period = QComboBox()
        for n in PERIODS:
            self.period.addItem(plural(n, "{n} ano", "{n} anos"), n)
        self.period.setToolTip(tr("Juntar os anos em períodos (útil com poucos artigos por ano)"))
        png_btn = QPushButton(tr("Imagem (PNG)…"))
        png_btn.clicked.connect(lambda: self.export_png())
        csv_btn = QPushButton(tr("Tabela (CSV)…"))
        csv_btn.setToolTip(tr("Contagens por período e grupo, para abrir no Excel"))
        csv_btn.clicked.connect(lambda: self.export_csv())
        top = QHBoxLayout()
        for w in (QLabel(tr("Vista:")), self.view, QLabel(tr("  Períodos de:")), self.period):
            top.addWidget(w)
        top.addStretch(1)
        top.addWidget(png_btn)
        top.addWidget(csv_btn)

        self.info = plain_label()
        self.info.setObjectName("hint")
        self.info.setWordWrap(True)
        self.chart = TimelineChart()
        self.chart.period_clicked.connect(self.show_period)
        self.legend = QLabel()
        self.legend.setObjectName("hint")
        self.legend.setWordWrap(True)
        self.legend.setTextFormat(Qt.RichText)
        self.legend.setTextInteractionFlags(Qt.LinksAccessibleByMouse | Qt.LinksAccessibleByKeyboard)
        self.legend.setToolTip(tr("Clique num grupo para o realçar (de novo para voltar a ver todos)"))
        self.legend.linkActivated.connect(self._toggle_emphasis)

        side = QWidget()
        side.setMinimumWidth(300)
        self.period_title = plain_label(tr("Clique num período para ver os artigos."))
        self.period_title.setObjectName("panelTitle")
        self.period_title.setWordWrap(True)
        self.period_terms = plain_label()
        self.period_terms.setObjectName("hint")
        self.period_terms.setWordWrap(True)
        self.article_list = QListWidget()
        bidi_view(self.article_list)
        self.article_list.setWordWrap(True)
        self.article_list.setAccessibleName(tr("Artigos"))
        self.article_list.setToolTip(tr("Clique para abrir o artigo na janela principal"))
        self.article_list.itemClicked.connect(lambda it: self.article_requested.emit(it.data(Qt.UserRole)))
        self.article_list.itemActivated.connect(lambda it: self.article_requested.emit(it.data(Qt.UserRole)))
        sl = QVBoxLayout(side)
        sl.addWidget(self.period_title)
        sl.addWidget(self.period_terms)
        sl.addWidget(self.article_list, 1)

        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.addWidget(self.chart, 1)
        ll.addWidget(self.legend)
        split = QSplitter(Qt.Horizontal)
        split.addWidget(left)
        split.addWidget(side)
        split.setSizes([900, 330])
        split.setChildrenCollapsible(False)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.info)
        layout.addWidget(split, 1)

        self.view.setCurrentIndex(max(0, self.view.findData(self.settings.value("timeline_view", COUNT))))
        self.period.setCurrentIndex(max(0, self.period.findData(int(self.settings.value("timeline_period", 1)))))
        self.view.currentIndexChanged.connect(self.redraw)
        self.period.currentIndexChanged.connect(self.rebuild)
        self.rebuild()

    # ------------------------------------------------------------ dados
    def set_data(self, articles: list[Article], clusters: list[Cluster], folder: Path | None = None) -> None:
        self.articles, self.clusters, self.folder = articles, clusters, folder
        self.rebuild()

    def rebuild(self) -> None:
        years = self.period.currentData() or 1
        self.settings.setValue("timeline_period", years)
        self.timeline = build_timeline(self.articles, self.clusters, years)
        self.chart.selected = -1
        self._clear_side()
        self.redraw()

    def redraw(self) -> None:
        self.settings.setValue("timeline_view", self.view.currentData())
        tl = self.timeline
        self.chart.set_data(tl, self.view.currentData())
        n = sum(p.total for p in tl.periods)
        if tl.periods:
            info = tr("{n} artigos com ano, de {first} a {last}.", n=n,
                      first=tl.periods[0].start, last=tl.periods[-1].end)
        else:
            info = ""
        if tl.undated:
            info += " " + plural(len(tl.undated), "{n} artigo sem ano não aparece (pode corrigi-lo em Metadados / RIS).",
                                 "{n} artigos sem ano não aparecem (podem corrigir-se em Metadados / RIS).")
        self.info.setText(info.strip())
        self._update_legend()

    def _toggle_emphasis(self, link: str) -> None:
        cid = int(link)
        self.chart.emphasise(None if self.chart.emphasis == cid else cid)
        self._update_legend()

    def _legend_item(self, cid: int, text: str) -> str:
        weight = "bold" if cid == self.chart.emphasis else "normal"
        return (f'<a href="{cid}" style="color:{INK_SOFT.name()}; text-decoration:none; font-weight:{weight}">'
                f'<span style="color:{series_color(cid).name()}">■</span> {text}</a>')

    def _update_legend(self) -> None:
        tl = self.timeline
        parts = []
        for c in tl.clusters:
            trend = tl.trend(c.id)
            arrow = ""
            if len([p for p in tl.periods if p.total]) >= 4 and abs(trend) >= 10:
                arrow = tr(" ↑ a crescer") if trend > 0 else tr(" ↓ a perder peso")
            parts.append(self._legend_item(c.id, isolate(escape(c.label)) + arrow))
        if -1 in self.chart.series:
            parts.append(self._legend_item(-1, tr("sem grupo")))
        self.legend.setText(rich(" &nbsp; ".join(parts)))

    # ------------------------------------------------------------ painel lateral
    def _clear_side(self) -> None:
        self.period_title.setText(tr("Clique num período para ver os artigos."))
        self.period_terms.clear()
        self.article_list.clear()

    def show_period(self, index: int) -> None:
        p = self.timeline.periods[index]
        self.chart.selected = index
        self.chart.update()
        self.period_title.setText(f"{p.label} · " + plural(p.total, "{n} artigo", "{n} artigos"))
        self.period_terms.setText(tr("Termos mais frequentes: {terms}", terms=", ".join(
            f"{t} ({n})" for t, n in p.terms)) if p.terms else "")
        self.article_list.clear()
        for art in p.all_articles():
            item = QListWidgetItem(f"{art.metadata.year} · {art.display_title}\n{art.path.name}")
            item.setData(Qt.UserRole, art)
            item.setForeground(INK)
            item.setToolTip(plain_tooltip(str(art.path)))
            self.article_list.addItem(item)

    # ------------------------------------------------------------ exportação
    def export_png(self, target: Path | None = None) -> Path | None:
        interactive = target is None
        if interactive:
            start = str((self.folder or Path.home()) / tr("linha temporal.png"))
            name, _ = QFileDialog.getSaveFileName(self, tr("Guardar imagem"), start, "PNG (*.png)")
            if not name:
                return None
            target = Path(name)
        if not self.chart.to_image().save(str(target)):
            if interactive:
                QMessageBox.critical(self, tr(APP_NAME), tr("Não foi possível guardar a imagem."))
            return None
        return target

    def export_csv(self, target: Path | None = None) -> Path | None:
        interactive = target is None
        if interactive:
            start = str((self.folder or Path.home()) / tr("linha temporal.csv"))
            name, _ = QFileDialog.getSaveFileName(self, tr("Guardar tabela"), start, "CSV (*.csv)")
            if not name:
                return None
            target = Path(name)
        try:
            write_csv(self.timeline, target)
        except OSError as exc:  # o caso habitual: a tabela anterior está aberta no Excel
            if interactive:
                QMessageBox.critical(self, tr(APP_NAME), tr("Não foi possível escrever o ficheiro:\n{error}", error=exc))
            return None
        return target
