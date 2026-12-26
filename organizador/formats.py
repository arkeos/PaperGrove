"""Exportação em BibTeX e CSL-JSON, além do RIS (0.15.0).

* BibTeX (.bib): LaTeX/BibLaTeX, JabRef, Zotero, Mendeley, Overleaf.
* CSL-JSON (.json): Zotero, Mendeley, Pandoc/Quarto e qualquer processador CSL.

Os registos têm a mesma informação que o RIS: metadados (com as correções manuais),
palavras-chave + etiquetas, nota pessoal, grupo temático e o PDF anexo.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Iterable

from .duplicates import skip_extra_copies
from .models import Article, Cluster, Metadata
from .ris import GroupOf, articles_to_ris, safe_filename
from .textutil import clean_text

# Formatos: chave -> (extensão, nome para o utilizador)
FORMATS: dict[str, tuple[str, str]] = {
    "ris": (".ris", "RIS"),
    "bibtex": (".bib", "BibTeX"),
    "csljson": (".json", "CSL-JSON"),
}


def format_from_path(path: Path, default: str = "ris") -> str:
    ext = path.suffix.lower()
    for key, (fext, _name) in FORMATS.items():
        if ext == fext:
            return key
    return default


def file_filter(fmt: str) -> str:
    ext, name = FORMATS[fmt]
    return f"{name} (*{ext})"


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", clean_text(value)).strip()


_ORGANISATION_RE = re.compile(
    r"\b(?:(?:and|for|of the)\b|organi[sz]a|institut|universi|committee|comiss|commission|consorti|associa|society|sociedade|"
    r"agency|ag[êe]ncia|minist|collaboration|working group|network|council|foundation|funda[çc])", re.I)


def _is_organisation(name: str) -> bool:
    """Autores coletivos («Food and Agriculture Organization»): não têm apelido nem nome próprio."""
    return "," not in name and " " in name.strip() and bool(_ORGANISATION_RE.search(name))


def _split_name(name: str) -> tuple[str, str]:
    """«Apelido, Nome» -> (apelido, nome). Sem vírgula: a última palavra é o apelido."""
    name = _clean(name)
    if "," in name:
        family, given = name.split(",", 1)
        return family.strip(), given.strip()
    parts = name.split(" ")
    if len(parts) == 1:
        return name, ""
    return parts[-1], " ".join(parts[:-1])


def _date_parts(meta: Metadata) -> list[int]:
    """[ano, mês, dia] a partir de ``date`` («AAAA/MM/DD», parcial) ou do ano."""
    nums = [int(x) for x in re.findall(r"\d+", meta.date or "")][:3]
    m = re.search(r"\d{4}", meta.year or "")
    # Se o ano foi corrigido à mão e já não bate certo com a data completa, manda o ano.
    if nums and 1000 <= nums[0] <= 2999 and (not m or int(m.group()) == nums[0]):
        return [n for n in nums if n] or nums[:1]
    return [int(m.group())] if m else []


def _keywords(meta: Metadata, tags: list[str]) -> list[str]:
    seen: set[str] = set()
    out = []
    for kw in [*meta.keywords, *(tags or [])]:
        kw = _clean(kw)
        if kw and kw.lower() not in seen:
            seen.add(kw.lower())
            out.append(kw)
    return out


def _pages(pages: str, sep: str) -> str:
    return re.sub(r"\s*[-–—]+\s*", sep, _clean(pages))


def _articles(articles: Iterable[Article], skip_duplicates: bool) -> list[Article]:
    arts = [a for a in articles if not a.error]
    return skip_extra_copies(arts) if skip_duplicates else arts


# ------------------------------------------------------------------ BibTeX
_BIB_TYPES = {
    "JOUR": "article", "BOOK": "book", "EDBOOK": "book", "CHAP": "incollection",
    "CPAPER": "inproceedings", "CONF": "inproceedings", "THES": "phdthesis", "RPRT": "techreport",
    "UNPB": "unpublished",
}
_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
_BIB_ESCAPES = {
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "&": r"\&", "%": r"\%", "$": r"\$",
    "#": r"\#", "_": r"\_", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
}


def _bib_escape(value: str) -> str:
    """Escapa os caracteres especiais do LaTeX. Acentos ficam em UTF-8 (BibLaTeX, Zotero, JabRef)."""
    return "".join(_BIB_ESCAPES.get(ch, ch) for ch in _clean(value))


def _bib_verbatim(value: str) -> str:
    """DOI e URL: não levam escapes do LaTeX, mas uma chaveta (vinda do PDF) fechava o campo e
    deixava acrescentar outros. Passam a %7B, %7D e %5C, válidos num endereço."""
    return _clean(value).replace("\\", "%5C").replace("{", "%7B").replace("}", "%7D")


def _balanced(value: str) -> bool:
    depth = 0
    for ch in value:
        depth += (ch == "{") - (ch == "}")
        if depth < 0:
            return False
    return depth == 0


def _bib_name(name: str) -> str:
    # Chavetas: sem elas o BibTeX parte «Food and Agriculture Organization» em dois autores.
    return f"{{{_bib_escape(name)}}}" if _is_organisation(name) else _bib_escape(name)


def _ascii(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]", "", text)


_KEY_STOP = {"a", "an", "the", "o", "os", "as", "um", "uma", "de", "do", "da", "on", "of", "in", "la", "le", "el"}


def citation_key(meta: Metadata, fallback: str = "ref") -> str:
    """Chave de citação «apelidoAnoPalavra», ex.: silva2021climate."""
    family = _ascii(_split_name(meta.authors[0])[0]).lower() if meta.authors else ""
    year = (re.search(r"\d{4}", meta.year or "") or [""])[0] if meta.year else ""
    word = ""
    for w in re.findall(r"\w+", meta.title or ""):
        if w.lower() not in _KEY_STOP and len(_ascii(w)) > 2:
            word = _ascii(w).lower()
            break
    key = f"{family}{year}{word}"
    return key or _ascii(fallback).lower() or "ref"


def _unique_keys(articles: list[Article]) -> list[str]:
    keys: list[str] = []
    used: dict[str, int] = {}
    for a in articles:
        base = citation_key(a.metadata, a.path.stem)
        n = used.get(base, 0)
        used[base] = n + 1
        if n == 0:
            keys.append(base)
            continue
        # Repetidas: silva2021a, silva2021b, … (a 1.ª fica sem sufixo, como no JabRef).
        suffix, k = "", n
        while True:
            suffix = chr(ord("a") + (k - 1) % 26) + suffix
            k = (k - 1) // 26
            if not k:
                break
        candidate = base + suffix
        while candidate in used:
            candidate += "x"
        used[candidate] = 1
        keys.append(candidate)
    return keys


def _bib_file(path: Path) -> str:
    # Formato do JabRef/Mendeley («descrição:caminho:tipo»), lido também pelo Zotero.
    p = path.resolve().as_posix().replace("\\", "\\\\").replace(":", "\\:")
    return f":{p}:PDF"


def metadata_to_bibtex(meta: Metadata, key: str, file_path: Path | None = None, group: str = "",
                       note: str = "", tags: list[str] | None = None) -> str:
    entry = _BIB_TYPES.get(meta.ris_type or "JOUR", "misc")
    fields: list[tuple[str, str]] = []
    if meta.authors:
        fields.append(("author", " and ".join(_bib_name(a) for a in meta.authors)))
    if meta.editors:
        fields.append(("editor", " and ".join(_bib_name(e) for e in meta.editors)))
    fields.append(("title", _bib_escape(meta.title)))
    container = {"article": "journal", "incollection": "booktitle", "inproceedings": "booktitle"}.get(entry)
    if meta.journal:
        if container:
            fields.append((container, _bib_escape(meta.journal)))
        elif entry in ("book", "techreport", "phdthesis"):
            fields.append(("series" if entry == "book" else "institution" if entry == "techreport" else "school",
                           _bib_escape(meta.journal)))
        else:
            fields.append(("howpublished", _bib_escape(meta.journal)))
    parts = _date_parts(meta)
    if parts:
        fields.append(("year", str(parts[0])))
        if len(parts) > 1 and 1 <= parts[1] <= 12:
            fields.append(("month", _MONTHS[parts[1] - 1]))
    fields += [("volume", _bib_escape(meta.volume)), ("number", _bib_escape(meta.issue)),
               ("pages", _bib_escape(_pages(meta.pages, "--"))), ("publisher", _bib_escape(meta.publisher)),
               ("issn", _bib_escape(meta.issn)), ("isbn", _bib_escape(meta.isbn)),
               ("doi", _bib_verbatim(meta.doi)), ("url", _bib_verbatim(meta.url)), ("language", _bib_escape(meta.language)),
               ("abstract", _bib_escape(meta.abstract)),
               ("keywords", ", ".join(_bib_escape(k) for k in _keywords(meta, tags or [])))]
    if note:
        # annote: nota pessoal (o Zotero e o JabRef importam-na como nota).
        fields.append(("annote", _bib_escape(note)))
    if group:
        # groups: grupos do JabRef; o Zotero guarda-o no campo «Extra».
        fields.append(("groups", _bib_escape(group)))
    # Um nome de ficheiro com chavetas desemparelhadas estragava o registo: fica sem o anexo.
    if file_path is not None and _balanced(str(file_path.resolve())):
        fields.append(("file", _bib_file(file_path)))
    body = ",\n".join(f"  {name} = {{{value}}}" for name, value in fields if value)
    return f"@{entry}{{{key},\n{body}\n}}\n"


def articles_to_bibtex(articles: Iterable[Article], attach_pdf: bool = True, group_of: GroupOf | None = None,
                       skip_duplicates: bool = True) -> str:
    arts = _articles(articles, skip_duplicates)
    keys = _unique_keys(arts)
    return "\n".join(
        metadata_to_bibtex(a.metadata, k, a.path if attach_pdf else None, group_of(a) if group_of else "",
                           a.note, a.tags)
        for a, k in zip(arts, keys))


# ------------------------------------------------------------------ CSL-JSON
_CSL_TYPES = {
    "JOUR": "article-journal", "BOOK": "book", "EDBOOK": "book", "CHAP": "chapter",
    "CPAPER": "paper-conference", "CONF": "paper-conference", "THES": "thesis", "RPRT": "report",
    "UNPB": "manuscript", "DATA": "dataset", "STAND": "standard",
}


def _csl_name(name: str) -> dict:
    if _is_organisation(name):
        return {"literal": _clean(name)}
    family, given = _split_name(name)
    return {"family": family, "given": given} if given else {"literal": family}


def metadata_to_csl(meta: Metadata, key: str, file_path: Path | None = None, group: str = "",
                    note: str = "", tags: list[str] | None = None) -> dict:
    item: dict = {"id": key, "type": _CSL_TYPES.get(meta.ris_type or "JOUR", "document"),
                  "citation-key": key, "title": _clean(meta.title)}
    if meta.authors:
        item["author"] = [_csl_name(a) for a in meta.authors]
    if meta.editors:
        item["editor"] = [_csl_name(e) for e in meta.editors]
    parts = _date_parts(meta)
    if parts:
        item["issued"] = {"date-parts": [parts]}
    for name, value in (("container-title", meta.journal), ("volume", meta.volume), ("issue", meta.issue),
                        ("page", _pages(meta.pages, "-")), ("publisher", meta.publisher), ("ISSN", meta.issn),
                        ("ISBN", meta.isbn), ("DOI", meta.doi), ("URL", meta.url), ("language", meta.language),
                        ("abstract", meta.abstract)):
        if _clean(value):
            item[name] = _clean(value)
    kws = _keywords(meta, tags or [])
    if kws:
        item["keyword"] = ", ".join(kws)
    if _clean(note):
        item["note"] = note.strip()
    custom = {}
    if group:
        custom["group"] = group
    if file_path is not None:
        custom["file"] = str(file_path.resolve())
    if custom:
        # «custom»: campos próprios do CSL-JSON 1.0.2; os programas que não os conhecem ignoram-nos.
        item["custom"] = custom
    return item


def articles_to_csl(articles: Iterable[Article], attach_pdf: bool = True, group_of: GroupOf | None = None,
                    skip_duplicates: bool = True) -> list[dict]:
    arts = _articles(articles, skip_duplicates)
    return [metadata_to_csl(a.metadata, k, a.path if attach_pdf else None, group_of(a) if group_of else "",
                            a.note, a.tags)
            for a, k in zip(arts, _unique_keys(arts))]


# ------------------------------------------------------------------ escrita
def render(articles: Iterable[Article], fmt: str, attach_pdf: bool = True, group_of: GroupOf | None = None,
           skip_duplicates: bool = True) -> str:
    if fmt == "bibtex":
        return articles_to_bibtex(articles, attach_pdf, group_of, skip_duplicates)
    if fmt == "csljson":
        return json.dumps(articles_to_csl(articles, attach_pdf, group_of, skip_duplicates),
                          ensure_ascii=False, indent=2) + "\n"
    return articles_to_ris(articles, attach_pdf, group_of, skip_duplicates)


def write_references(articles: Iterable[Article], target: Path, fmt: str | None = None, attach_pdf: bool = True,
                     group_of: GroupOf | None = None, skip_duplicates: bool = True) -> int:
    """Escreve o ficheiro no formato pedido (ou deduzido da extensão). Devolve o n.º de registos."""
    fmt = fmt or format_from_path(target)
    arts = _articles(articles, skip_duplicates)
    # O RIS usa CRLF (como o EndNote); os outros usam fins de linha normais.
    target.write_text(render(arts, fmt, attach_pdf, group_of, False), encoding="utf-8", newline="")
    return len(arts)


def per_group_names(clusters: Iterable[Cluster], fmt: str = "ris") -> list[tuple[Cluster, str]]:
    """Nome de ficheiro de cada grupo (sem repetições), na ordem dos grupos com artigos."""
    ext = FORMATS[fmt][0]
    out, used = [], set()
    for i, cluster in enumerate(clusters, 1):
        if not any(not a.error for a in cluster.all_articles):
            continue
        base = safe_filename(cluster.label, f"grupo {i}")
        name, n = base, 2
        while name.lower() in used:
            name, n = f"{base} ({n})", n + 1
        used.add(name.lower())
        out.append((cluster, f"{name}{ext}"))
    return out


def write_per_group(clusters: Iterable[Cluster], folder: Path, fmt: str = "ris",
                    attach_pdf: bool = True) -> list[tuple[Path, int]]:
    """Um ficheiro por grupo temático no formato pedido. Devolve [(ficheiro, n.º de registos)]."""
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for cluster, name in per_group_names(clusters, fmt):
        target = folder / name
        count = write_references(cluster.all_articles, target, fmt, attach_pdf,
                                 group_of=lambda _a, c=cluster: c.label)
        written.append((target, count))
    return written
