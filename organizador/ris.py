"""Escrita de ficheiros RIS (importáveis no EndNote, Zotero, Mendeley, etc.)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

from .models import Article, Metadata


def _clean(value: str) -> str:
    # RIS é um formato de uma linha por campo.
    return re.sub(r"\s+", " ", value or "").strip()


def _split_pages(pages: str) -> tuple[str, str]:
    parts = re.split(r"\s*[-–—]\s*", pages.strip(), maxsplit=1)
    return (parts[0], parts[1] if len(parts) > 1 else "")


def metadata_to_ris(meta: Metadata, file_path: Path | None = None) -> str:
    lines: list[tuple[str, str]] = [("TY", meta.ris_type or "JOUR")]
    for author in meta.authors:
        lines.append(("AU", author))
    lines.append(("TI", meta.title))
    if meta.year:
        lines.append(("PY", meta.year))
    if meta.journal:
        lines.append(("T2", meta.journal))
        if meta.ris_type == "JOUR":
            lines.append(("JO", meta.journal))
    lines += [("VL", meta.volume), ("IS", meta.issue)]
    if meta.pages:
        sp, ep = _split_pages(meta.pages)
        lines += [("SP", sp), ("EP", ep)]
    lines += [("PB", meta.publisher), ("SN", meta.issn), ("DO", meta.doi), ("UR", meta.url)]
    lines.append(("AB", meta.abstract))
    for kw in meta.keywords:
        lines.append(("KW", kw))
    if file_path is not None:
        # L1 = ficheiro anexo; o EndNote associa o PDF ao importar.
        lines.append(("L1", f"file:///{file_path.resolve().as_posix().lstrip('/')}"))
    out = [f"{tag}  - {_clean(val)}" for tag, val in lines if _clean(val)]
    out.append("ER  - ")
    return "\r\n".join(out) + "\r\n"


def articles_to_ris(articles: Iterable[Article], attach_pdf: bool = True) -> str:
    return "\r\n".join(
        metadata_to_ris(a.metadata, a.path if attach_pdf else None) for a in articles if not a.error
    )


def write_ris(articles: Iterable[Article], target: Path, attach_pdf: bool = True) -> int:
    """Escreve o ficheiro RIS (UTF-8) e devolve o número de registos."""
    articles = [a for a in articles if not a.error]
    target.write_text(articles_to_ris(articles, attach_pdf), encoding="utf-8", newline="")
    return len(articles)
