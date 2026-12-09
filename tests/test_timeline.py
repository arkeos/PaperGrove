"""0.14.0: linha temporal (artigos por ano e evolução dos temas)."""

from __future__ import annotations

import csv
import os
from pathlib import Path

import pytest

from organizador.models import Article, Cluster, Metadata
from organizador.timeline import build_timeline, write_csv, year_of


def _art(name: str, year: str, keywords=()) -> Article:
    return Article(path=Path(name), metadata=Metadata(title=name, year=year, keywords=list(keywords)))


def _collection():
    a = [_art("a1", "2015", ["clima"]), _art("a2", "2016", ["clima", "oceano"]), _art("a3", "2020", ["clima"])]
    b = [_art("b1", "2019", ["redes neuronais"]), _art("b2", "2020", ["redes neuronais"]),
         _art("b3", "2020"), _art("b4", "c. 2021")]
    nodate = [_art("x", ""), _art("y", "1066"), _art("z", "3000")]
    a[0].top_terms = ["ignorado"]
    b[2].top_terms = ["transformer"]
    clusters = [Cluster(0, "Clima", [], a + nodate[:1]), Cluster(1, "IA", [], b + nodate[1:])]
    return a + b + nodate, clusters


def test_year_of():
    assert year_of(_art("x", "2020")) == 2020 and year_of(_art("x", "c. 2021")) == 2021
    assert year_of(_art("x", "")) is None and year_of(_art("x", "3000")) is None


def test_timeline_per_year_and_periods():
    articles, clusters = _collection()
    tl = build_timeline(articles, clusters)
    assert [p.label for p in tl.periods] == [str(y) for y in range(2015, 2022)]  # anos sem artigos incluídos
    by_year = {p.start: p for p in tl.periods}
    assert by_year[2020].count(0) == 1 and by_year[2020].count(1) == 2 and by_year[2020].total == 3
    assert by_year[2017].total == 0
    assert len(tl.undated) == 3 and tl.max_total == 3
    assert by_year[2016].terms[0] == ("clima", 1)
    assert ("transformer", 1) in by_year[2020].terms  # sem palavras-chave: termos do agrupamento
    assert tl.trend(1) > 0 > tl.trend(0)  # IA a crescer, clima a perder peso

    tl5 = build_timeline(articles, clusters, 5)
    assert [p.label for p in tl5.periods] == ["2015–2019", "2020–2021"]
    assert tl5.periods[0].total == 3 and round(tl5.periods[1].share(1), 2) == 0.75
    assert tl5.periods[0].terms[0] == ("clima", 2)


def test_timeline_csv(tmp_path: Path):
    articles, clusters = _collection()
    out = tmp_path / "t.csv"
    write_csv(build_timeline(articles, clusters, 5), out)
    rows = list(csv.reader(out.open(encoding="utf-8-sig"), delimiter=";"))
    assert rows[0][:4] == ["Período", "Clima", "IA", "Total"]
    assert rows[1][:4] == ["2015–2019", "2", "1", "3"]
    assert rows[-1][0] == "Sem ano" and rows[-1][3] == "3"


def test_empty_timeline():
    tl = build_timeline([_art("x", "")], [])
    assert tl.periods == [] and len(tl.undated) == 1


QtWidgets = pytest.importorskip("PySide6.QtWidgets")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture(autouse=True)
def default_timeline_settings():
    """A janela lembra a vista e o período escolhidos (QSettings): começar sempre do mesmo sítio."""
    from PySide6.QtCore import QSettings
    settings = QSettings("OrganizadorArtigos", "OrganizadorArtigos")
    saved = {k: settings.value(k) for k in ("timeline_view", "timeline_period")}
    settings.setValue("timeline_view", "count")
    settings.setValue("timeline_period", 1)
    yield
    for k, v in saved.items():
        settings.remove(k) if v is None else settings.setValue(k, v)


def test_timeline_window(app, tmp_path: Path):
    from organizador.gui.timeline_view import COUNT, SHARE, TimelineWindow, nice_step

    assert nice_step(23) == 5 and nice_step(4) == 1 and nice_step(180) == 50
    articles, clusters = _collection()
    win = TimelineWindow(articles, clusters, tmp_path)
    win.show()
    assert "2015" in win.info.text() and "3 artigos sem ano" in win.info.text()
    assert "Clima" in win.legend.text() and "IA" in win.legend.text()
    win.show_period(5)  # 2020
    assert win.article_list.count() == 3 and "2020" in win.period_title.text()
    opened = []
    win.article_requested.connect(opened.append)
    win.article_list.itemClicked.emit(win.article_list.item(0))
    assert opened and opened[0].metadata.year == "2020"
    assert "IA" in win.chart.tooltip_text(5)

    win.view.setCurrentIndex(win.view.findData(SHARE))
    assert win.chart.mode == SHARE
    win.period.setCurrentIndex(win.period.findData(5))
    assert len(win.timeline.periods) == 2 and win.chart.selected == -1
    png = win.export_png(tmp_path / "t.png")
    assert png.exists() and png.stat().st_size > 1000
    assert win.export_csv(tmp_path / "t.csv").exists()
    win.view.setCurrentIndex(win.view.findData(COUNT))
    win.chart.grab()  # desenha sem erros
    win.close()


def test_main_window_opens_timeline(app, pdf_folder: Path):
    from organizador.gui.main_window import MainWindow
    from organizador.pipeline import analyse_folder

    win = MainWindow()
    win._on_finished(*analyse_folder(pdf_folder, online=False))
    assert win.timeline_act.isEnabled()
    tw = win.show_timeline()
    assert tw is not None and sum(p.total for p in tw.timeline.periods) == 12
    # Corrigir o ano de um artigo atualiza a linha temporal.
    art = next(a for a in win.articles if not a.error)
    art.metadata.year = "1999"
    win._on_metadata_changed(art)
    assert tw.timeline.periods[0].start == 1999
    win.close()
