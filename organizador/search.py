"""Pesquisa no texto integral dos artigos.

A pesquisa ignora maiúsculas e acentos («alteracoes» encontra «Alterações») e junta
palavras hifenizadas na quebra de linha. Cada termo é procurado no início das palavras
(«clima» encontra «climáticas»). Um artigo é resultado se contiver todos os termos
(palavras ou "expressões entre aspas"), pelo menos um de cada alternativa (``seca OU
cheia``) e nenhum dos excluídos (``-glaciar``). Procura-se também na nota pessoal. Para
cada artigo indicam-se as páginas onde os termos aparecem, com um excerto.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache

from .models import Article
from .writing import ARABIC_LETTERS, ARABIC_MARKS, ARABIC_RE, HAN, join_han, plain_arabic, rebuild_lines

SNIPPET_CONTEXT = 50
MAX_PAGES_PER_ARTICLE = 5

_HYPHEN_RE = re.compile(r"(\w)-\s*\n\s*(\w)")
_SPACE_RE = re.compile(r"\s+")


@lru_cache(maxsize=4096)
def _fold_char(ch: str) -> str:
    ch = "ه" if ch == "ة" else ARABIC_LETTERS.get(ch, ch)  # «دراسه» e «دراسة» escrevem-se das duas formas
    base = unicodedata.normalize("NFD", ch)[0].lower()
    return base[0] if base else ch


def fold(text: str) -> str:
    """Minúsculas e sem acentos, mantendo o comprimento (as posições coincidem com o original)."""
    if text.isascii():
        return text.lower()
    return "".join(map(_fold_char, text))


def clean_page(text: str) -> str:
    text = join_han(ARABIC_MARKS.sub("", text))
    return _SPACE_RE.sub(" ", _HYPHEN_RE.sub(r"\1\2", text)).strip()


_TOKEN_RE = re.compile(r'(-?)"([^"]*)"?|(\S+)')
_OR_WORDS = {"ou", "or", "|"}
_HAN_START = re.compile(f"[{HAN}]")
_ARABIC_PREFIX = "[وف]?(?:[بكل]?ال|لل|[بكل])?"


@dataclass
class Query:
    """Pesquisa interpretada: todos os grupos têm de aparecer; num grupo, basta um dos termos.

    ``clima "nível do mar" -glaciar seca OU cheia`` ->
    groups = [["clima"], ["nivel do mar"], ["seca", "cheia"]], excluded = ["glaciar"].
    """

    groups: list[list[str]] = field(default_factory=list)
    excluded: list[str] = field(default_factory=list)

    @property
    def terms(self) -> list[str]:
        return [t for g in self.groups for t in g]

    def __bool__(self) -> bool:
        return bool(self.groups)


def parse(query: str) -> Query:
    """Interpreta a pesquisa: palavras, "expressões", -exclusões e alternativas com OU/OR."""
    q = Query()
    join_next = False
    seen: set[str] = set()
    for minus, phrase, word in _TOKEN_RE.findall(query):
        if word and word.lower() in _OR_WORDS:
            join_next = bool(q.groups)
            continue
        negative = bool(minus) or (bool(word) and word.startswith("-") and len(word) > 1)
        raw = phrase if phrase or minus else word.lstrip("-") if negative else word
        term = fold(_SPACE_RE.sub(" ", ARABIC_MARKS.sub("", plain_arabic(join_han(raw)))).strip().strip("*"))
        if not term or (not phrase and len(term) < 2 and not _HAN_START.match(term)):
            join_next = False
            continue
        if negative:
            if term not in q.excluded:
                q.excluded.append(term)
        elif term not in seen:
            seen.add(term)
            if join_next:
                q.groups[-1].append(term)
            else:
                q.groups.append([term])
        join_next = False
    return q


def parse_query(query: str) -> list[str]:
    """'clima "nível do mar" x' -> ['clima', 'nivel do mar'] (termos a procurar, já normalizados)."""
    return parse(query).terms


@lru_cache(maxsize=512)
def _term_re(term: str) -> re.Pattern:
    # O termo tem de começar no início de uma palavra: «clima» encontra «climáticas»,
    # mas «rat» não encontra «generation». O chinês não separa as palavras: procura-se em todo o lado.
    # Em árabe, o artigo e as partículas vêm colados: «مناخ» encontra «المناخ» e «والمناخ».
    start = "" if _HAN_START.match(term) else rf"(?<!\w)(?:{_ARABIC_PREFIX})?" if ARABIC_RE.match(term) else r"(?<!\w)"
    return re.compile(start + re.escape(term).replace(r"\ ", r"\s+"))


def count_term(norm: str, term: str) -> int:
    return sum(1 for _ in _term_re(term).finditer(norm))


def highlight_terms(query: str) -> list[str]:
    """Termos tal como escritos (para destacar na página do PDF), sem as exclusões."""
    terms = []
    for minus, phrase, word in _TOKEN_RE.findall(query):
        if minus or (word and (word.startswith("-") or word.lower() in _OR_WORDS)):
            continue
        t = (phrase or word).strip().strip("*")
        if (phrase and t) or len(t) >= 2 or _HAN_START.match(t):
            terms.append(t)
    return terms


def find_on_page(page, term: str) -> list[tuple[float, float, float, float]]:
    """Retângulos a destacar na página. Em árabe o PDF pode ter as letras noutra ordem: marca-se a linha."""
    rects = [(r.x0, r.y0, r.x1, r.y1) for r in page.search_for(term)]
    if rects or not ARABIC_RE.search(term):
        return rects
    wanted = _term_re(fold(ARABIC_MARKS.sub("", plain_arabic(term))))
    return [ln["bbox"] for ln in rebuild_lines(page.get_text("rawdict")) if wanted.search(fold(clean_page(ln["text"])))]


NOTE_PAGE = -1  # PageHit.page de um resultado encontrado na nota pessoal


@dataclass
class PageHit:
    page: int  # 0 = primeira página; NOTE_PAGE = nota pessoal
    count: int
    snippet: str


@dataclass
class ArticleHit:
    article: Article
    count: int
    pages: list[PageHit] = field(default_factory=list)


class SearchIndex:
    """Mantém o texto normalizado de cada página para pesquisas rápidas e repetidas."""

    def __init__(self, articles: list[Article]):
        self.articles = [a for a in articles if not a.error]
        self._pages: dict[int, list[tuple[str, str]]] = {}  # id(artigo) -> [(original, normalizado)]

    def _prepared(self, article: Article) -> list[tuple[str, str]]:
        key = id(article)
        if key not in self._pages:
            pages = article.pages or ([article.text] if article.text else [])
            cleaned = [clean_page(p) for p in pages]
            self._pages[key] = [(c, fold(c)) for c in cleaned]
        return self._pages[key]

    def search(self, query: str | Query) -> list[ArticleHit]:
        q = parse(query) if isinstance(query, str) else query
        if not q:
            return []
        terms = q.terms
        results: list[ArticleHit] = []
        for art in self.articles:
            pages = list(enumerate(self._prepared(art)))
            if art.note:
                note = clean_page(art.note)
                pages.append((NOTE_PAGE, (note, fold(note))))
            if q.excluded and any(count_term(norm, t) for _, (_, norm) in pages for t in q.excluded):
                continue
            found: set[str] = set()
            hits: list[tuple[int, int, PageHit]] = []
            for no, (orig, norm) in pages:
                counts = {t: count_term(norm, t) for t in terms}
                present = [t for t, c in counts.items() if c]
                if not present:
                    continue
                found.update(present)
                total = sum(counts.values())
                hits.append((len(present), total, PageHit(no, total, _snippet(orig, norm, present))))
            if hits and all(any(t in found for t in g) for g in q.groups):
                note_hits = [h[2] for h in hits if h[2].page == NOTE_PAGE]
                page_hits = [h for h in hits if h[2].page != NOTE_PAGE]
                page_hits.sort(key=lambda h: (-h[0], -h[1], h[2].page))
                best = sorted((h[2] for h in page_hits[:MAX_PAGES_PER_ARTICLE]), key=lambda p: p.page)
                results.append(ArticleHit(art, sum(h[1] for h in hits), note_hits + best))
        results.sort(key=lambda r: -r.count)
        return results


def _snippet(orig: str, norm: str, terms: list[str]) -> str:
    matches = [m for m in (_term_re(t).search(norm) for t in terms) if m]
    pos = min(m.start() for m in matches)
    start = max(0, pos - SNIPPET_CONTEXT)
    end = min(len(orig), pos + SNIPPET_CONTEXT + max(len(t) for t in terms))
    # Não cortar palavras a meio.
    if start > 0:
        sp = orig.find(" ", start)
        start = sp + 1 if 0 <= sp < pos else start
    if end < len(orig):
        sp = orig.rfind(" ", pos, end)
        end = sp if sp > pos else end
    return ("…" if start > 0 else "") + orig[start:end] + ("…" if end < len(orig) else "")
