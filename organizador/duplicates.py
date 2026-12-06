"""Deteção de artigos duplicados numa pasta.

Três sinais, do mais ao menos seguro:
1. o mesmo ficheiro (impressão digital igual), mesmo com outro nome ou noutra subpasta;
2. o mesmo DOI;
3. o mesmo título (ignorando maiúsculas, acentos e pontuação), o mesmo título com subtítulo
   acrescentado, ou ≥ 97 % de semelhança (gralhas) — e o mesmo ano, ou ano desconhecido.
   Apanha a versão do editor e o preprint do mesmo artigo, mas não «… in the Alps» / «… in the Andes».
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher

from .i18n import tr
from .models import Article
from .search import fold

TITLE_SIMILARITY = 0.97
MIN_TITLE_CHARS = 20
MIN_PREFIX_CHARS = 30


def _norm_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", fold(title)).strip()


def _norm_doi(doi: str) -> str:
    return doi.strip().lower().removeprefix("https://doi.org/").removeprefix("doi:")


def _same_title(a: str, b: str) -> bool:
    if a == b:
        return True
    short, long_ = sorted((a, b), key=len)
    if len(short) >= MIN_PREFIX_CHARS and long_.startswith(short + " "):
        return True  # «Título» e «Título: subtítulo»
    return SequenceMatcher(None, a, b).ratio() >= TITLE_SIMILARITY


class _Union:
    def __init__(self, n: int):
        self.parent = list(range(n))

    def find(self, i: int) -> int:
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def join(self, a: int, b: int) -> None:
        self.parent[self.find(a)] = self.find(b)


def find_duplicates(articles: list[Article]) -> list[list[Article]]:
    """Agrupa os artigos repetidos. Preenche ``duplicates`` e ``duplicate_reason`` em cada um.

    Devolve só os conjuntos com 2 ou mais artigos, cada um ordenado pelo caminho do ficheiro.
    """
    arts = [a for a in articles if not a.error]
    for a in articles:
        a.duplicates, a.duplicate_reason = [], ""
    union = _Union(len(arts))
    reason: dict[tuple[int, int], str] = {}

    def link(i: int, j: int, why: str) -> None:
        ri, rj = union.find(i), union.find(j)
        if ri != rj:
            union.join(i, j)
        reason.setdefault((min(i, j), max(i, j)), why)

    by_key: dict[str, int] = {}
    by_doi: dict[str, int] = {}
    for i, a in enumerate(arts):
        if a.key:
            if a.key in by_key:
                link(by_key[a.key], i, "file")
            else:
                by_key[a.key] = i
        doi = _norm_doi(a.metadata.doi)
        if doi:
            if doi in by_doi:
                link(by_doi[doi], i, "doi")
            else:
                by_doi[doi] = i

    titles = [(_norm_title(a.metadata.title), a.metadata.year) for a in arts]
    years: dict[int, set[str]] = {}
    for i, a in enumerate(arts):
        root = union.find(i)
        years.setdefault(root, set())
        if a.metadata.year:
            years[root].add(a.metadata.year)
    for i in range(len(arts)):
        years.setdefault(i, set())
    # Compara só títulos com o mesmo início (evita n² comparações caras em pastas grandes).
    buckets: dict[str, list[int]] = {}
    for i, (t, _) in enumerate(titles):
        if len(t) >= MIN_TITLE_CHARS:
            buckets.setdefault(t[:8], []).append(i)
    for members in buckets.values():
        for x, i in enumerate(members):
            for j in members[x + 1:]:
                (ti, yi), (tj, yj) = titles[i], titles[j]
                if yi and yj and yi != yj:
                    continue
                ri, rj = union.find(i), union.find(j)
                if ri == rj or len(years[ri] | years[rj]) > 1:  # não juntar, em cadeia, anos diferentes
                    continue
                if _same_title(ti, tj):
                    link(i, j, "title")
                    years[union.find(i)] = years[ri] | years[rj]

    groups: dict[int, list[int]] = {}
    for i in range(len(arts)):
        groups.setdefault(union.find(i), []).append(i)
    result: list[list[Article]] = []
    for members in groups.values():
        if len(members) < 2:
            continue
        # O motivo mais forte encontrado dentro do conjunto.
        whys = {why for (i, j), why in reason.items() if i in members and j in members}
        why = next(w for w in ("file", "doi", "title") if w in whys)
        group = sorted((arts[i] for i in members), key=lambda a: str(a.path).lower())
        for a in group:
            a.duplicates = [b for b in group if b is not a]
            a.duplicate_reason = why
        result.append(group)
    return sorted(result, key=lambda g: g[0].display_title.lower())


def reason_text(reason: str) -> str:
    return {
        "file": tr("ficheiro idêntico"),
        "doi": tr("mesmo DOI"),
        "title": tr("título quase igual"),
    }.get(reason, reason)
