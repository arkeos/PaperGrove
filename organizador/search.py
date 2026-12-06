"""Pesquisa no texto integral dos artigos.

A pesquisa ignora maiúsculas e acentos («alteracoes» encontra «Alterações») e junta
palavras hifenizadas na quebra de linha. Um artigo é resultado se contiver todos os
termos (palavras ou "expressões entre aspas"); para cada um indicam-se as páginas
onde os termos aparecem, com um excerto.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache

from .models import Article

SNIPPET_CONTEXT = 50
MAX_PAGES_PER_ARTICLE = 5

_HYPHEN_RE = re.compile(r"(\w)-\s*\n\s*(\w)")
_SPACE_RE = re.compile(r"\s+")


@lru_cache(maxsize=4096)
def _fold_char(ch: str) -> str:
    base = unicodedata.normalize("NFD", ch)[0].lower()
    return base[0] if base else ch


def fold(text: str) -> str:
    """Minúsculas e sem acentos, mantendo o comprimento (as posições coincidem com o original)."""
    if text.isascii():
        return text.lower()
    return "".join(map(_fold_char, text))


def clean_page(text: str) -> str:
    return _SPACE_RE.sub(" ", _HYPHEN_RE.sub(r"\1\2", text)).strip()


def parse_query(query: str) -> list[str]:
    """'clima "nível do mar"' -> ['clima', 'nivel do mar'] (já normalizados)."""
    terms = [fold(_SPACE_RE.sub(" ", p).strip()) for p in re.findall(r'"([^"]+)"', query)]
    rest = re.sub(r'"[^"]*"?', " ", query)
    terms += [fold(w) for w in rest.split() if len(w) >= 2]
    seen: set[str] = set()
    return [t for t in terms if t and not (t in seen or seen.add(t))]


def highlight_terms(query: str) -> list[str]:
    """Termos tal como escritos (para destacar na página do PDF)."""
    terms = [p.strip() for p in re.findall(r'"([^"]+)"', query) if p.strip()]
    terms += [w for w in re.sub(r'"[^"]*"?', " ", query).split() if len(w) >= 2]
    return terms


@dataclass
class PageHit:
    page: int  # 0 = primeira página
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

    def search(self, query: str) -> list[ArticleHit]:
        terms = parse_query(query)
        if not terms:
            return []
        results: list[ArticleHit] = []
        for art in self.articles:
            pages = self._prepared(art)
            found = {t: False for t in terms}
            hits: list[tuple[int, int, PageHit]] = []
            for no, (orig, norm) in enumerate(pages):
                counts = {t: norm.count(t) for t in terms}
                present = [t for t, c in counts.items() if c]
                if not present:
                    continue
                for t in present:
                    found[t] = True
                total = sum(counts.values())
                hits.append((len(present), total, PageHit(no, total, _snippet(orig, norm, present))))
            if hits and all(found.values()):
                hits.sort(key=lambda h: (-h[0], -h[1], h[2].page))
                best = sorted((h[2] for h in hits[:MAX_PAGES_PER_ARTICLE]), key=lambda p: p.page)
                results.append(ArticleHit(art, sum(h[1] for h in hits), best))
        results.sort(key=lambda r: -r.count)
        return results


def _snippet(orig: str, norm: str, terms: list[str]) -> str:
    pos = min(norm.find(t) for t in terms if t in norm)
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
