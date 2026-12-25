"""Escrita de ficheiros RIS (importáveis no EndNote, Zotero, Mendeley, etc.)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Callable, Iterable

from .duplicates import skip_extra_copies
from .models import Article, Cluster, Metadata
from .textutil import clean_text


def _clean(value: str) -> str:
    # RIS é um formato de uma linha por campo.
    return re.sub(r"\s+", " ", clean_text(value)).strip()


def _split_pages(pages: str) -> tuple[str, str]:
    parts = re.split(r"\s*[-–—]\s*", pages.strip(), maxsplit=1)
    return (parts[0], parts[1] if len(parts) > 1 else "")


def metadata_to_ris(meta: Metadata, file_path: Path | None = None, group: str = "", note: str = "",
                    tags: list[str] | None = None) -> str:
    lines: list[tuple[str, str]] = [("TY", meta.ris_type or "JOUR")]
    for author in meta.authors:
        lines.append(("AU", author))
    lines.append(("TI", meta.title))
    for editor in meta.editors:
        # A2 = «Editor» nos livros e capítulos do EndNote.
        lines.append(("A2", editor))
    if meta.year:
        lines.append(("PY", meta.year))
    if meta.date and (not meta.year or meta.date.startswith(meta.year)):  # um ano corrigido à mão manda
        lines.append(("DA", meta.date))
    if meta.journal:
        lines.append(("T2", meta.journal))
        if meta.ris_type == "JOUR":
            lines.append(("JO", meta.journal))
    lines += [("VL", meta.volume), ("IS", meta.issue)]
    if meta.pages:
        sp, ep = _split_pages(meta.pages)
        lines += [("SP", sp), ("EP", ep)]
    # SN: ISBN nos livros e capítulos, ISSN nas revistas.
    book = meta.ris_type in ("BOOK", "EDBOOK", "CHAP")
    sn = (meta.isbn or meta.issn) if book else (meta.issn or meta.isbn)
    lines += [("PB", meta.publisher), ("SN", sn), ("DO", meta.doi), ("UR", meta.url), ("LA", meta.language)]
    lines.append(("AB", meta.abstract))
    seen_kw: set[str] = set()
    # KW: palavras-chave do artigo e, a seguir, as etiquetas do investigador (o EndNote junta-as
    # em «Keywords», o Zotero e o Mendeley transformam-nas em etiquetas).
    for kw in [*meta.keywords, *(tags or [])]:
        if _clean(kw) and _clean(kw).lower() not in seen_kw:
            seen_kw.add(_clean(kw).lower())
            lines.append(("KW", kw))
    if note:
        # N1 = «Notes» no EndNote: a nota pessoal do investigador.
        lines.append(("N1", note))
    if group:
        # LB = «Label» no EndNote: permite criar grupos inteligentes pelo tema.
        lines.append(("LB", group))
    if file_path is not None:
        # L1 = ficheiro anexo; o EndNote associa o PDF ao importar.
        lines.append(("L1", f"file:///{file_path.resolve().as_posix().lstrip('/')}"))
    out = [f"{tag}  - {_clean(val)}" for tag, val in lines if _clean(val)]
    out.append("ER  - ")
    return "\r\n".join(out) + "\r\n"


GroupOf = Callable[[Article], str]


def articles_to_ris(articles: Iterable[Article], attach_pdf: bool = True, group_of: GroupOf | None = None,
                    skip_duplicates: bool = True) -> str:
    """Registos RIS. Com ``skip_duplicates``, as cópias a mais de um artigo repetido não entram."""
    articles = list(articles)
    if skip_duplicates:
        articles = skip_extra_copies(articles)
    return "\r\n".join(
        metadata_to_ris(a.metadata, a.path if attach_pdf else None, group_of(a) if group_of else "", a.note, a.tags)
        for a in articles if not a.error
    )


def write_ris(articles: Iterable[Article], target: Path, attach_pdf: bool = True,
              group_of: GroupOf | None = None, skip_duplicates: bool = True) -> int:
    """Escreve o ficheiro RIS (UTF-8) e devolve o número de registos."""
    articles = [a for a in articles if not a.error]
    if skip_duplicates:
        articles = skip_extra_copies(articles)
    target.write_text(articles_to_ris(articles, attach_pdf, group_of, False), encoding="utf-8", newline="")
    return len(articles)


_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


def safe_filename(name: str, default: str = "grupo", max_len: int = 80) -> str:
    """Nome de ficheiro válido no Windows a partir do nome de um grupo."""
    name = _INVALID.sub(" ", name.replace(" · ", " - "))
    name = re.sub(r"\s+", " ", name).strip(" .")[:max_len].strip(" .")
    if not name or name.lower() in _RESERVED:
        return default
    return name


def write_ris_per_group(clusters: Iterable[Cluster], folder: Path, attach_pdf: bool = True) -> list[tuple[Path, int]]:
    """Um ficheiro RIS por grupo temático. Devolve [(ficheiro, n.º de registos)]."""
    folder.mkdir(parents=True, exist_ok=True)
    written: list[tuple[Path, int]] = []
    used: set[str] = set()
    for i, cluster in enumerate(clusters, 1):
        if not any(not a.error for a in cluster.all_articles):
            continue
        base = safe_filename(cluster.label, f"grupo {i}")
        name, n = base, 2
        while name.lower() in used:
            name, n = f"{base} ({n})", n + 1
        used.add(name.lower())
        target = folder / f"{name}.ris"
        count = write_ris(cluster.all_articles, target, attach_pdf, group_of=lambda _a, c=cluster: c.label)
        written.append((target, count))
    return written
