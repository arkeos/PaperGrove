"""Conversão de artigos para Markdown (.md), offline.

Cada artigo dá um ficheiro com:
- um cabeçalho YAML (title, authors, year, doi, keywords, group…) que o Obsidian, o Zotero
  (via plugins), o Pandoc e outras ferramentas leem;
- o título, os metadados e o resumo, já com as correções feitas na aplicação;
- o texto integral convertido do PDF: parágrafos reconstruídos, palavras hifenizadas
  juntas, títulos de secção detetados pelo tamanho da letra, cabeçalhos e rodapés
  repetidos (e números de página) removidos. Marcas ``<!-- p. N -->`` (invisíveis)
  indicam onde começa cada página, para citar.

Tabelas, figuras e fórmulas não são convertidas (ficam como texto, quando o têm).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Callable, Iterable

import pymupdf as fitz

from . import __version__
from .extract import _join_spans, span_text
from .i18n import tr
from .models import Article, Cluster
from .ris import safe_filename
from .writing import is_arabic_page, join_han, rebuild_lines

GroupOf = Callable[[Article], str]
Progress = Callable[[int, int, str], bool | None]  # devolve False para cancelar

HEADING_RATIO = 1.18  # letra ≥ 18 % maior do que o corpo do texto = título de secção
MARGIN = 0.07  # faixa de cima/baixo da página onde se procuram cabeçalhos/rodapés
_NUMBERED_HEADING = re.compile(r"^(\d+(\.\d+)*\.?|[IVX]+\.)\s+\S")
_HYPHEN_END = re.compile(r"(\w)-$")


# --------------------------------------------------------------------- texto do PDF
def reading_order(blocks: list[dict], width: float, height: float) -> list[dict]:
    """Ordena os blocos como se lê um artigo a duas colunas.

    Ordenar só por y intercala as colunas (esq., dir., esq., …). Aqui, entre dois blocos de largura total
    (título, figura larga, cabeçalho), lê-se primeiro toda a coluna esquerda e depois toda a direita.
    """
    mid = width / 2
    tol = 0.05 * width

    def kind(block: dict) -> str:
        x0, y0, x1, y1 = block["bbox"]
        if y1 < height * MARGIN or y0 > height * (1 - MARGIN) or x1 - x0 > 0.55 * width:
            return "F"
        if x1 <= mid + tol:
            return "L"
        if x0 >= mid - tol:
            return "R"
        return "F"

    ordered: list[dict] = []
    band: list[tuple[str, dict]] = []

    def flush() -> None:
        for side in ("L", "R"):
            ordered.extend(b for k, b in band if k == side)
        band.clear()

    for block in sorted(blocks, key=lambda b: (round(b["bbox"][1]), b["bbox"][0])):
        k = kind(block)
        if k == "F":
            flush()
            ordered.append(block)
        else:
            band.append((k, block))
    flush()
    return ordered


def _lines_of(page: "fitz.Page") -> list[dict]:
    """Linhas da página com tamanho de letra, negrito e posição, agrupadas por bloco."""
    out = []
    height = page.rect.height or 1
    data = page.get_text("rawdict")
    if is_arabic_page(page.get_text()):
        return [{"block": ln["block"], "text": ln["text"], "size": round(ln["size"], 1), "bold": ln["bold"],
                 "chars": len(ln["text"]), "top": ln["bbox"][1] / height, "bottom": ln["bbox"][3] / height}
                for ln in rebuild_lines(data)]
    blocks = [b for b in data.get("blocks", []) if b.get("lines")]
    for b_no, block in enumerate(reading_order(blocks, page.rect.width or 1, height)):
        for line in block.get("lines", []):
            spans = [s for s in line.get("spans", []) if span_text(s).strip()]
            if not spans:
                continue
            text = _join_spans(spans)
            lengths = [len(span_text(s)) for s in spans]
            chars = sum(lengths)
            size = sum(s["size"] * n for s, n in zip(spans, lengths)) / max(chars, 1)
            bold = all(s.get("flags", 0) & 16 or "bold" in s.get("font", "").lower() for s in spans)
            y0, y1 = line["bbox"][1], line["bbox"][3]
            out.append({"block": b_no, "text": text, "size": round(size, 1), "bold": bold, "chars": chars,
                        "top": y0 / height, "bottom": y1 / height})
    return out


def _furniture_key(text: str) -> str:
    """Cabeçalhos/rodapés repetem-se com números diferentes (página, volume…)."""
    return re.sub(r"\d+", "#", text.strip().lower())


def _clean_paragraph(lines: list[str]) -> str:
    text = ""
    for line in lines:
        line = line.strip()
        if not text:
            text = line
        elif _HYPHEN_END.search(text) and line[:1].islower():
            text = text[:-1] + line  # «classi-» + «fication»
        else:
            text += " " + line
    return join_han(re.sub(r"\s+", " ", text)).strip()


def _escape(text: str) -> str:
    # Evita que uma linha de texto seja lida como título, lista ou citação em Markdown.
    if re.match(r"^(#|>|[-*+]\s|\d+[.)]\s|={3,}|-{3,})", text):
        return "\\" + text
    return text


def _inert(text: str) -> str:
    """Texto do PDF sem HTML nem imagens ativos: ao abrir o .md, uma imagem escondida num título
    era pedida à rede. «p < 0,05» fica como está."""
    return re.sub(r"<(?=[A-Za-z/!?])", r"\\<", text).replace("![", "!\\[")


def _simple(text: str) -> str:
    return re.sub(r"[\W_]+", "", text.lower())


def pdf_to_markdown_body(path: Path, max_pages: int | None = None, title: str = "") -> str:
    """Texto integral do PDF em Markdown (sem metadados). ``title`` evita repetir o título."""
    with fitz.open(path) as doc:
        n = doc.page_count if max_pages is None else min(doc.page_count, max_pages)
        pages = [_lines_of(doc[i]) for i in range(n)]

    sizes = Counter()
    for lines in pages:
        for ln in lines:
            sizes[ln["size"]] += ln["chars"]
    body = sizes.most_common(1)[0][0] if sizes else 10.0

    # Texto que se repete no topo ou no fundo de muitas páginas = cabeçalho/rodapé.
    edge = Counter()
    for lines in pages:
        keys = {_furniture_key(ln["text"]) for ln in lines if ln["top"] < MARGIN or ln["bottom"] > 1 - MARGIN}
        edge.update(keys)
    repeated = {k for k, c in edge.items() if len(pages) >= 3 and c >= max(3, len(pages) // 2)}

    out: list[str] = []
    for p_no, lines in enumerate(pages, 1):
        out.append(f"<!-- p. {p_no} -->")
        para: list[str] = []
        current_block = None

        def flush():
            if para:
                out.append(_escape(_inert(_clean_paragraph(para))))
                para.clear()

        for ln in lines:
            text = ln["text"].strip()
            at_edge = ln["top"] < MARGIN or ln["bottom"] > 1 - MARGIN
            if at_edge and (_furniture_key(text) in repeated or re.fullmatch(r"[\d\s\-–—|/]+", text)):
                continue
            is_heading = len(text) <= 150 and (
                ln["size"] >= body * HEADING_RATIO
                or (ln["bold"] and _NUMBERED_HEADING.match(text) and ln["size"] >= body * 0.95)
            )
            if is_heading and p_no == 1 and title and _simple(text) and _simple(text) in _simple(title):
                continue  # o título já está no topo do documento
            if is_heading:
                flush()
                if out and out[-1].startswith("## ") and current_block == ln["block"]:
                    out[-1] += " " + _inert(text)  # título de secção em duas linhas
                else:
                    out.append("## " + _inert(text.rstrip(":")))
                current_block = ln["block"]
                continue
            if ln["block"] != current_block:
                flush()
                current_block = ln["block"]
            para.append(text)
        flush()
    return "\n\n".join(out).strip() + "\n"


# --------------------------------------------------------------------- documento completo
def _yaml(meta: dict) -> str:
    lines = ["---"]
    for key, value in meta.items():
        if value in ("", None, []):
            continue
        if isinstance(value, list):
            lines.append(f"{key}:")
            lines += [f"  - {json.dumps(v, ensure_ascii=False)}" for v in value]
        else:
            lines.append(f"{key}: {json.dumps(value, ensure_ascii=False)}")
    lines.append("---")
    return "\n".join(lines)


def article_to_markdown(article: Article, group: str = "", full_text: bool = True) -> str:
    m = article.metadata
    front = _yaml({
        "title": m.title or article.path.stem,
        "authors": m.authors,
        "year": m.year,
        "journal": m.journal,
        "volume": m.volume,
        "issue": m.issue,
        "pages": m.pages,
        "doi": m.doi,
        "url": m.url,
        "keywords": m.keywords,
        "tags": article.tags,
        "group": group,
        "type": m.ris_type,
        "metadata_source": m.source,
        "pdf": article.path.as_posix(),
        "exported_by": f"PaperGrove {__version__}",
    })
    parts = [front, "", f"# {_inert(m.title or article.path.stem)}", ""]
    facts = []
    if m.authors:
        facts.append(f"**{tr('Autores')}:** " + _inert("; ".join(m.authors)))
    if m.year:
        facts.append(f"**{tr('Ano')}:** {m.year}")
    if m.journal:
        where = m.journal + (f", {m.volume}" if m.volume else "") + (f"({m.issue})" if m.issue else "") \
            + (f", {m.pages}" if m.pages else "")
        facts.append(f"**{tr('Revista')}:** {_inert(where)}")
    if m.doi:
        facts.append(f"**DOI:** [{_inert(m.doi)}](https://doi.org/{m.doi})")
    if m.keywords:
        facts.append(f"**{tr('Palavras-chave')}:** " + _inert("; ".join(m.keywords)))
    if article.tags:
        facts.append(f"**{tr('Etiquetas')}:** " + ", ".join(article.tags))
    if group:
        facts.append(f"**{tr('Grupo')}:** {group}")
    if facts:
        parts += ["  \n".join(facts), ""]
    if m.abstract:
        parts += [f"## {tr('Resumo')}", "", _inert(m.abstract), ""]
    if article.note:
        parts += [f"## {tr('Notas pessoais')}", "", article.note.strip(), ""]
    if full_text:
        parts += ["---", "", f"## {tr('Texto integral')}", ""]
        if article.ocr_used:
            # PDF digitalizado: só há o texto das páginas lidas por OCR.
            parts += [f"> {tr('Texto obtido por OCR das primeiras {n} páginas (PDF digitalizado).', n=len(article.pages))}",
                      ""]
            for i, page in enumerate(article.pages, 1):
                paras = [_escape(_inert(_clean_paragraph(p.splitlines()))) for p in re.split(r"\n\s*\n", page) if p.strip()]
                parts += [f"<!-- p. {i} -->", "", "\n\n".join(paras), ""]
        elif article.error or article.needs_ocr:
            parts += [f"> {tr('Sem texto extraível (PDF digitalizado sem OCR ou ilegível).')}", ""]
        else:
            try:
                parts.append(pdf_to_markdown_body(article.path, title=m.title))
            except Exception as exc:  # um PDF apagado ou danificado não pode parar a exportação dos outros
                parts += [f"> {tr('Não foi possível ler o PDF: {error}', error=exc)}", ""]
    return "\n".join(parts).rstrip() + "\n"


def markdown_filename(article: Article) -> str:
    m = article.metadata
    first = m.authors[0].split(",")[0].strip() if m.authors else ""
    base = " - ".join(p for p in (" ".join(p for p in (first, m.year) if p), m.title or article.path.stem) if p)
    return safe_filename(base, article.path.stem or "artigo", max_len=120) + ".md"


def write_markdown(articles: Iterable[Article], folder: Path, group_of: GroupOf | None = None,
                   full_text: bool = True, progress: Progress | None = None) -> list[Path]:
    """Um .md por artigo na pasta indicada. Devolve os ficheiros criados."""
    folder.mkdir(parents=True, exist_ok=True)
    arts = [a for a in articles if not a.error]
    written: list[Path] = []
    used: set[str] = set()
    for i, art in enumerate(arts):
        if progress and progress(i, len(arts), art.path.name) is False:
            break
        name = markdown_filename(art)
        stem, n = name[:-3], 2
        while name.lower() in used:
            name, n = f"{stem} ({n}).md", n + 1
        used.add(name.lower())
        target = folder / name
        target.write_text(article_to_markdown(art, group_of(art) if group_of else "", full_text),
                          encoding="utf-8", newline="\n")
        written.append(target)
    if progress:
        progress(len(arts), len(arts), "")
    return written


def write_markdown_per_group(clusters: Iterable[Cluster], folder: Path, full_text: bool = True,
                             progress: Progress | None = None) -> list[tuple[Path, int]]:
    """Uma subpasta por grupo temático, com um .md por artigo. Devolve [(pasta, n.º)]."""
    clusters = [c for c in clusters if any(not a.error for a in c.all_articles)]
    total = sum(len([a for a in c.all_articles if not a.error]) for c in clusters)
    done = 0
    result: list[tuple[Path, int]] = []
    used: set[str] = set()
    for i, c in enumerate(clusters, 1):
        name, n = safe_filename(c.label, f"grupo {i}"), 2
        base = name
        while name.lower() in used:
            name, n = f"{base} ({n})", n + 1
        used.add(name.lower())

        def sub_progress(d, t, msg, offset=done):
            return progress(offset + d, total, msg) if progress else None

        files = write_markdown(c.all_articles, folder / name, lambda _a, lbl=c.label: lbl, full_text, sub_progress)
        done += len(files)
        result.append((folder / name, len(files)))
        if progress and len(files) < len([a for a in c.all_articles if not a.error]):
            break  # cancelado
    return result
