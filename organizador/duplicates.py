"""Deteção de artigos duplicados numa pasta.

Três sinais, do mais ao menos seguro:
1. o mesmo ficheiro (impressão digital igual), mesmo com outro nome ou noutra subpasta;
2. o mesmo DOI;
3. o mesmo título (ignorando maiúsculas, acentos e pontuação), o mesmo título com subtítulo
   acrescentado, ou ≥ 97 % de semelhança (gralhas) — e o mesmo ano, ou ano desconhecido.
   Apanha a versão do editor e o preprint do mesmo artigo, mas não «… in the Alps» / «… in the Andes».
4. «Outra versão»: exatamente o mesmo título, com anos diferentes até 2 anos de distância
   (tipicamente o preprint e a versão publicada). É só um aviso: as duas podem interessar.

Em cada conjunto escolhe-se a cópia a manter (``keeper``): a que tem correções ou notas,
metadados do CrossRef, mais páginas e o nome mais simples. As outras podem ser movidas para
a subpasta «_Duplicados» (nunca apagadas), que a análise ignora, e não entram nas exportações.
"""

from __future__ import annotations

import os
import re
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

from .i18n import tr
from .models import Article
from .search import fold

TITLE_SIMILARITY = 0.97
MAX_VERSION_YEARS = 2
DUPLICATES_FOLDER = "_Duplicados"
REASONS = ("file", "doi", "title", "version")  # do mais ao menos seguro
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
    # Outra versão: o mesmo título exato, anos próximos mas diferentes. Só entre artigos que
    # não são já cópias de outros (não misturar «cópia a mais» com «versão a manter»).
    roots = [union.find(i) for i in range(len(arts))]
    strong = {r for r, n in Counter(roots).items() if n > 1}
    for members in buckets.values():
        for x, i in enumerate(members):
            for j in members[x + 1:]:
                (ti, yi), (tj, yj) = titles[i], titles[j]
                if roots[i] in strong or roots[j] in strong:
                    continue
                if ti == tj and yi.isdigit() and yj.isdigit() and 0 < abs(int(yi) - int(yj)) <= MAX_VERSION_YEARS:
                    link(i, j, "version")

    groups: dict[int, list[int]] = {}
    for i in range(len(arts)):
        groups.setdefault(union.find(i), []).append(i)
    result: list[list[Article]] = []
    for members in groups.values():
        if len(members) < 2:
            continue
        # O motivo mais forte encontrado dentro do conjunto.
        whys = {why for (i, j), why in reason.items() if i in members and j in members}
        why = next(w for w in REASONS if w in whys)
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
        "version": tr("outra versão (ex.: preprint e publicado)"),
    }.get(reason, reason)


def _keep_score(a: Article) -> tuple:
    try:
        size = a.path.stat().st_size
    except OSError:
        size = 0
    return (a.metadata.source in ("manual", "revisto"), bool(a.note), a.metadata.source == "crossref", not a.ocr_used,
            a.page_count, size, -len(str(a.path)))


def keeper(group: list[Article]) -> Article:
    """A cópia a manter num conjunto de duplicados."""
    return max(group, key=_keep_score)


def is_extra_copy(article: Article) -> bool:
    """True se o artigo é uma cópia a mais (duplicado certo que não é a cópia a manter).

    As «outras versões» não contam: o investigador pode querer as duas.
    """
    if not article.duplicates or article.duplicate_reason == "version":
        return False
    return keeper([article, *article.duplicates]) is not article


def skip_extra_copies(articles: list[Article]) -> list[Article]:
    """Tira as cópias a mais cuja cópia a manter também está na lista (para exportar sem repetidos)."""
    present = {id(a) for a in articles}
    out = []
    for a in articles:
        if is_extra_copy(a) and id(keeper([a, *a.duplicates])) in present:
            continue
        out.append(a)
    return out


def move_to_duplicates(articles: list[Article], root: Path) -> list[tuple[Path, Path]]:
    """Move os PDFs para ``root/_Duplicados``, mantendo as subpastas. Devolve [(origem, destino)].

    Nada é apagado; um nome já ocupado recebe « (2)», « (3)»… Ficheiros que não é possível
    mover (abertos noutro programa, por exemplo) são ignorados.
    """
    moved = []
    target_root = root / DUPLICATES_FOLDER
    for a in articles:
        src = a.path
        try:
            rel = src.relative_to(root)
        except ValueError:
            rel = Path(src.name)
        dst = target_root / rel
        n = 2
        while dst.exists():
            dst = dst.with_name(f"{src.stem} ({n}){src.suffix}")
            n += 1
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            # Sem recorrer a copiar + apagar: com o PDF aberto noutro programa, isso deixava uma
            # cópia em «_Duplicados» e o original no sítio.
            os.rename(src, dst)
        except OSError:
            continue
        moved.append((src, dst))
    return moved
