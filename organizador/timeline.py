"""Linha temporal: artigos por ano de publicação e evolução dos temas.

Cada artigo conta uma vez, no seu grupo temático principal. Os anos são agrupados em
períodos (1, 2, 5 ou 10 anos) para coleções com poucos artigos por ano. Para cada período
indicam-se também os termos mais frequentes (palavras-chave do autor ou, na falta delas,
os termos característicos do agrupamento), o que mostra como o vocabulário muda.
"""

from __future__ import annotations

import csv
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .i18n import tr
from .models import Article, Cluster

MIN_YEAR = 1600
PERIODS = (1, 2, 5, 10)
TOP_TERMS = 6


def year_of(article: Article) -> int | None:
    """Ano de publicação plausível do artigo, ou None."""
    match = re.search(r"\b(1[6-9]\d\d|20\d\d)\b", article.metadata.year or "")
    if not match:
        return None
    year = int(match.group(1))
    return year if MIN_YEAR <= year <= date.today().year + 1 else None


@dataclass
class Period:
    start: int
    end: int  # inclusive
    articles: dict[int, list[Article]] = field(default_factory=dict)  # id do grupo -> artigos
    terms: list[tuple[str, int]] = field(default_factory=list)

    @property
    def label(self) -> str:
        return str(self.start) if self.start == self.end else f"{self.start}–{self.end}"

    @property
    def total(self) -> int:
        return sum(len(v) for v in self.articles.values())

    def count(self, cluster_id: int) -> int:
        return len(self.articles.get(cluster_id, []))

    def share(self, cluster_id: int) -> float:
        return self.count(cluster_id) / self.total if self.total else 0.0

    def all_articles(self) -> list[Article]:
        return sorted((a for arts in self.articles.values() for a in arts),
                      key=lambda a: (a.metadata.year, a.display_title.lower()))


@dataclass
class Timeline:
    periods: list[Period]
    clusters: list[Cluster]  # grupos que têm pelo menos um artigo com ano
    undated: list[Article]
    period_years: int = 1

    @property
    def max_total(self) -> int:
        return max((p.total for p in self.periods), default=0)

    def trend(self, cluster_id: int) -> float:
        """Variação da quota do grupo entre a primeira e a segunda metade do intervalo (pontos %)."""
        dated = [p for p in self.periods if p.total]
        if len(dated) < 2:
            return 0.0
        half = len(dated) // 2
        def share(ps):
            total = sum(p.total for p in ps)
            return sum(p.count(cluster_id) for p in ps) / total if total else 0.0
        return 100 * (share(dated[half:]) - share(dated[:half]))


def _article_terms(article: Article) -> list[str]:
    terms = article.metadata.keywords or article.top_terms
    seen, out = set(), []
    for t in terms:
        key = " ".join(t.lower().split())
        if key and key not in seen:
            seen.add(key)
            out.append(key)
    return out


def build_timeline(articles: list[Article], clusters: list[Cluster], period_years: int = 1) -> Timeline:
    """Distribui os artigos (grupo principal) por períodos de ``period_years`` anos."""
    period_years = max(1, int(period_years))
    owner: dict[int, int] = {}
    for c in clusters:
        for a in c.articles:
            owner.setdefault(id(a), c.id)
    dated: list[tuple[int, Article]] = []
    undated: list[Article] = []
    for a in articles:
        if a.error:
            continue
        y = year_of(a)
        (dated.append((y, a)) if y is not None else undated.append(a))
    if not dated:
        return Timeline([], [], undated, period_years)
    first = min(y for y, _ in dated)
    last = max(y for y, _ in dated)
    if period_years > 1:  # períodos alinhados: 2010–2014, 2015–2019…
        first -= first % period_years
    periods = [Period(s, min(s + period_years - 1, last)) for s in range(first, last + 1, period_years)]
    for y, a in dated:
        p = periods[(y - first) // period_years]
        p.articles.setdefault(owner.get(id(a), -1), []).append(a)
    for p in periods:
        counts = Counter(t for a in p.all_articles() for t in _article_terms(a))
        p.terms = counts.most_common(TOP_TERMS)
    used = {cid for p in periods for cid in p.articles}
    return Timeline(periods, [c for c in clusters if c.id in used], undated, period_years)


def write_csv(timeline: Timeline, target: Path, labels: dict[int, str] | None = None) -> None:
    """Tabela período × grupo (contagens), lida pelo Excel (UTF-8 com BOM, separador «;»)."""
    names = labels or {c.id: c.label for c in timeline.clusters}
    names.setdefault(-1, tr("sem grupo"))
    ids = [c.id for c in timeline.clusters]
    if any(-1 in p.articles for p in timeline.periods):
        ids.append(-1)
    with open(target, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow([tr("Período"), *(names.get(i, "—") for i in ids), tr("Total"), tr("Termos mais frequentes")])
        for p in timeline.periods:
            w.writerow([p.label, *(p.count(i) for i in ids), p.total, ", ".join(t for t, _ in p.terms)])
        if timeline.undated:
            w.writerow([tr("Sem ano"), *([""] * len(ids)), len(timeline.undated), ""])
