"""Extração de texto e metadados de PDFs com PyMuPDF.

Os metadados obtidos aqui são heurísticos: servem de fallback quando o artigo
não tem DOI ou quando a consulta ao CrossRef não é possível.
"""

from __future__ import annotations

import re
from pathlib import Path

import pymupdf as fitz

from .i18n import tr
from .models import Article, Metadata
from .store import file_key
from .native_fields import JOURNAL_TITLE, REFERENCES_RE, has_abstract_heading, language_of, native_fields
from .textutil import clean_text
from .writing import ARABIC_LETTERS, HAN_RE, is_arabic_page, join_han, main_script, page_text, rebuild_lines

# Número de páginas lidas para análise temática (o início do artigo chega e é rápido).
MAX_PAGES_FOR_TEXT = 12
# Páginas guardadas para a pesquisa no texto integral (limite para livros muito longos).
MAX_PAGES_FOR_SEARCH = 600
# Abaixo deste número de caracteres por página o PDF é provavelmente digitalizado.
MIN_CHARS_PER_PAGE = 200
# Onde procurar a página do título em chinês ou árabe, quando a primeira está em inglês.
MAX_PAGES_FOR_NATIVE_TITLE = 8

DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>]+)", re.IGNORECASE)
YEAR_RE = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")
KEYWORDS_RE = re.compile(
    r"^\s*(?:key\s*-?\s*words?|index terms|palavras[\s-]*chave|palabras[\s-]*clave|mots[\s-]*cl[ée]s)"
    r"\s*[:.\-—–]?\s*(.+)$",
    re.IGNORECASE | re.MULTILINE,
)
ABSTRACT_RE = re.compile(
    r"(?:^|\n)\s*(?:(?:extended\s+)?abstract|resumo|resumen|r[ée]sum[ée]|summary)\s*[:.\-—–]?\s*\n?(.{80,2500}?)"
    r"(?=\n\s*(?:key\s*-?\s*words?|index terms|palavras[\s-]*chave|palabras[\s-]*clave|"
    r"1\.?\s+introdu|introdu[cç]|\n\n))",
    re.IGNORECASE | re.DOTALL,
)

# Início da bibliografia: os DOIs daí para baixo são de outros artigos.
_REFERENCES_RE = re.compile(
    r"^\s*(?:\d+\.?\s+)?(?:references|bibliography|literature cited|works cited|"
    r"refer[êe]ncias(?: bibliogr[áa]ficas)?|bibliografia|r[ée]f[ée]rences|literatur(?:verzeichnis)?)\s*:?\s*$",
    re.IGNORECASE | re.MULTILINE,
)

# Linhas que quase nunca são o título de um artigo.
_ARABIC_VARIANTS = str.maketrans(ARABIC_LETTERS)
_NOT_TITLE = re.compile(
    r"(journal|vol\.|volume|issn|doi|http|www\.|©|copyright|received|accepted|"
    r"published|elsevier|springer|wiley|taylor|licen[cs]e|downloaded|university|"
    r"universidade|department|abstract|resumo|article|artigo|pp\.)",
    re.IGNORECASE,
)


def clean_doi(raw: str) -> str:
    doi = raw.strip().rstrip(".,;:)]}>'\"")
    # Ex.: "10.1000/xyz)." ou um DOI colado a texto seguinte
    if doi.count("(") < doi.count(")"):
        doi = doi[: doi.rfind(")")]
    return doi.lower()


def find_doi(text: str) -> str:
    """Devolve o primeiro DOI plausível encontrado no texto."""
    for match in DOI_RE.finditer(text):
        doi = clean_doi(match.group(1))
        if len(doi) > 10:
            return doi
    return ""


def before_references(text: str) -> str:
    """O texto até à bibliografia (ou todo, se ela não for encontrada)."""
    starts = [m.start() for m in (_REFERENCES_RE.search(text), REFERENCES_RE.search(text)) if m]
    return text[: min(starts)] if starts else text


def _normalise_space(s: str) -> str:
    return re.sub(r"\s+", " ", join_han(s)).strip()


def _weight(text: str) -> int:
    """Comprimento de um título: um carater chinês diz tanto como duas ou três letras."""
    return len(text) + 2 * len(HAN_RE.findall(text))


def span_text(span: dict) -> str:
    """Texto de um fragmento, venha de get_text("dict") ou de get_text("rawdict")."""
    if "text" in span:
        return span["text"]
    return "".join(c.get("c", "") for c in span.get("chars", []))


def _letter_spaced(text: str) -> bool:
    """«T h e  M e t r o p o l i s»: títulos com letras espaçadas."""
    tokens = text.split()
    return len(tokens) >= 5 and sum(len(t) == 1 for t in tokens) / len(tokens) >= 0.7


def _respace(spans: list[dict]) -> str:
    """Recompõe as palavras de uma linha espaçada a partir da posição de cada letra."""
    chars = [c for s in spans for c in s.get("chars", []) if c.get("c", "").strip()]
    if len(chars) < 2:
        return ""
    gaps = [b["bbox"][0] - a["bbox"][2] for a, b in zip(chars, chars[1:])]
    base = sorted(gaps)[len(gaps) // 2]
    out = chars[0]["c"]
    for gap, ch in zip(gaps, chars[1:]):
        if gap > max(2 * base, base + 1.5) or gap < -5:  # salto grande ou mudança de linha
            out += " "
        out += ch["c"]
    return out


def _join_spans(spans: list[dict]) -> str:
    """Junta os fragmentos de uma linha; o OCR devolve palavras soltas, sem espaços entre elas."""
    out = ""
    prev = None
    for span in spans:
        t = span_text(span)
        if prev is not None and not out.endswith(" ") and not t.startswith(" "):
            gap = span["bbox"][0] - prev["bbox"][2]
            if gap > 0.15 * max(span.get("size", 10), 1):
                out += " "
        out += t
        prev = span
    out = _normalise_space(out)
    if _letter_spaced(out):
        out = _normalise_space(_respace(spans)) or out
    return out


def is_journal_name(title: str) -> bool:
    """«مجلة … نصف سنوية», «…学报»: o nome da revista em chinês ou árabe, não o título do artigo."""
    return bool(JOURNAL_TITLE.search(title.translate(_ARABIC_VARIANTS)))


def title_from_layout(page: "fitz.Page", textpage=None) -> str:
    """O título é normalmente o texto de maior tamanho na metade superior da 1.ª página."""
    try:
        data = page.get_text("rawdict", textpage=textpage)
    except Exception:
        return ""
    height = page.rect.height or 1
    lines: list[tuple[float, float, str]] = []  # (tamanho, y, texto)
    if is_arabic_page(page.get_text(textpage=textpage)):
        lines = [(round(ln["size"], 1), ln["bbox"][1], ln["text"]) for ln in rebuild_lines(data, ocr=textpage is not None)
                 if ln["bbox"][1] < height * 0.6 and len(ln["text"]) >= 3]
        data = {}
    for block in data.get("blocks", []):
        for line in block.get("lines", []):
            spans = [s for s in line.get("spans", []) if span_text(s).strip()]
            if not spans:
                continue
            text = _join_spans(spans)
            size = max(s["size"] for s in spans)
            y = line["bbox"][1]
            if y < height * 0.6 and len(text) >= 3:
                lines.append((round(size, 1), y, text))
    script = main_script(" ".join(t for _, _, t in lines))
    if script:  # o título vem antes do resumo
        lines.sort(key=lambda l: l[1])
        lines = lines[:next((i for i, l in enumerate(lines) if has_abstract_heading(l[2] + "\n", script)), None)]
    if not lines:
        return ""
    # No OCR a altura da letra varia de linha para linha; em chinês o título ocupa muitas vezes duas.
    slack = 0.12 if textpage is not None and script == "han" else 0
    candidates = sorted({size for size, _, _ in lines}, reverse=True)
    for size in candidates[:4]:
        chunk = [t for s, _, t in sorted(lines, key=lambda l: l[1]) if abs(s - size) <= slack * size]
        title = _normalise_space(" ".join(chunk))
        if (15 <= _weight(title) and len(title) <= 300 and not _NOT_TITLE.search(title)
                and not is_journal_name(title) and _weight("".join(filter(str.isalpha, title))) > 10):
            return title
    return ""


def _authors_from_metadata(raw: str) -> list[str]:
    if not raw:
        return []
    parts = re.split(r";|\band\b|\be\b|&|,(?=\s*[A-ZÀ-Ý][a-zà-ÿ]+\s+[A-ZÀ-Ý])", raw)
    authors = []
    for p in parts:
        name = _normalise_space(p)
        if len(name) < 3 or any(ch.isdigit() for ch in name):
            continue
        authors.append(to_last_first(name))
    return authors


def to_last_first(name: str) -> str:
    """'Maria João Silva' -> 'Silva, Maria João' (formato preferido pelo RIS)."""
    name = _normalise_space(name)
    if "," in name or " " not in name:
        return name
    first, _, last = name.rpartition(" ")
    return f"{last}, {first}"


def _year_from_pdf_date(raw: str) -> str:
    # Formato PDF: "D:20190314120000+01'00'"
    m = re.search(r"(19|20)\d{2}", raw or "")
    return m.group(0) if m else ""


def _native_title_page(pages: list[str], title: str, script: str) -> int:
    """Página com o título na língua do artigo: a primeira, ou a do resumo se a primeira estiver em inglês."""
    if main_script(title) == script or not pages or has_abstract_heading(pages[0], script):
        return 0
    return next((i for i, p in enumerate(pages[:MAX_PAGES_FOR_NATIVE_TITLE]) if has_abstract_heading(p, script)), 0)


def heuristic_metadata(doc: "fitz.Document", text: str, pages: list[str] | None = None) -> Metadata:
    pages = pages or [page_text(doc[i]) for i in range(min(doc.page_count, 1))]
    first_page_text = pages[0] if pages else ""
    layout_title = title_from_layout(doc[0]) if doc.page_count else ""
    info = dict(doc.metadata or {})
    try:
        info["xmp"] = doc.get_xml_metadata() or ""
    except Exception:
        pass
    native_page, script = "", main_script(text)
    if script:
        n = _native_title_page(pages, layout_title, script)
        if n:
            layout_title = title_from_layout(doc[n]) or layout_title
        native_page = pages[n] if pages else ""
    return metadata_from_text(info, first_page_text, text, layout_title, native_page)


# Nos metadados XMP, as editoras guardam o DOI em prism:doi, dc:identifier ou pdfx:doi.
_XMP_DOI_RE = re.compile(r"<(?:prism:doi|pdfx:doi|dc:identifier|prism:url)[^>]*>\s*(?:<rdf:li>\s*)?"
                         r"(?:doi:|https?://(?:dx\.)?doi\.org/)?(10\.\d{4,9}/[^\s<\"]+)", re.I)


def doi_from_pdf_info(info: dict) -> str:
    """DOI declarado nos metadados do próprio PDF (XMP, assunto ou palavras-chave).

    É mais fiável do que procurar no texto todo, onde aparecem os DOIs da bibliografia.
    """
    match = _XMP_DOI_RE.search(info.get("xmp") or "")
    if match:
        doi = clean_doi(match.group(1))
        if len(doi) > 10:
            return doi
    return find_doi(" ".join(str(info.get(k) or "") for k in ("subject", "keywords")))


_JUNK_PDF_TITLE = re.compile(
    r"\.(docx?|odt|rtf|pdf|tex|dvi|indd|qxd)$|^untitled|microsoft word|sans titre|sem t[íi]tulo|sin t[íi]tulo"
    r"|^(document|documento|doc)\s*\d*$|^document\s*\d+\b",
    re.I,
)


def metadata_from_text(info: dict, first_page_text: str, text: str, layout_title: str = "",
                       native_page: str = "") -> Metadata:
    """Metadados a partir do texto (extraído do PDF ou obtido por OCR).

    ``native_page`` é a página do título em chinês ou árabe, se não for a primeira.
    """
    meta = Metadata(source="heurística")
    info = {k: clean_text(str(v)) if v else "" for k, v in info.items()}
    first_page_text, text, layout_title = clean_text(first_page_text), clean_text(text), clean_text(layout_title)

    # Sem a bibliografia: um artigo sem DOI não pode ficar com o de um artigo que cita.
    meta.doi = (find_doi(before_references(first_page_text)) or doi_from_pdf_info(info)
                or find_doi(before_references(text[:20000])))
    if meta.doi:
        meta.url = f"https://doi.org/{meta.doi}"

    pdf_title = _normalise_space(info.get("title") or "").strip(" :;,.-–—|")
    # O título dos metadados do PDF é muitas vezes lixo ("Microsoft Word - doc1.docx", "Document 1 sans titre").
    if pdf_title and len(pdf_title) > 15 and not _JUNK_PDF_TITLE.search(pdf_title):
        meta.title = pdf_title
    else:
        meta.title = layout_title
    meta.authors = _authors_from_metadata(info.get("author") or "")

    years = YEAR_RE.findall(first_page_text)
    meta.year = years[0] if years else _year_from_pdf_date(info.get("creationDate", ""))

    kw = KEYWORDS_RE.search(text[:15000])
    if kw:
        raw = kw.group(1)
        meta.keywords = [
            _normalise_space(k) for k in re.split(r"[;,·•]", raw) if 2 <= len(k.strip()) <= 60
        ][:12]
    elif info.get("keywords"):
        meta.keywords = [k.strip() for k in re.split(r"[;,]", info["keywords"]) if k.strip()]

    ab = ABSTRACT_RE.search(text[:20000])
    if ab:
        meta.abstract = _normalise_space(ab.group(1))

    script = main_script(text)
    if script:
        _prefer_native(meta, script, text, clean_text(native_page) or first_page_text, layout_title)
    return meta


def _prefer_native(meta: Metadata, script: str, text: str, native_page: str, layout_title: str) -> None:
    """Num artigo em chinês ou árabe, a versão nessa língua fica à frente do resumo em inglês."""
    if main_script(meta.title) != script or is_journal_name(meta.title):
        meta.title = layout_title or meta.title
    found = native_fields(text, native_page, layout_title, script)
    if main_script(found.title) == script:
        meta.title = found.title
    # Aqui o autor do ficheiro é quase sempre o nome de utilizador de quem o fez («Admin», «SoWise»).
    meta.authors = ([to_last_first(a) for a in found.authors]
                    or [a for a in meta.authors if main_script(a) == script or "," in a and "admin" not in a.lower()])
    for name in ("abstract", "keywords", "journal", "year", "volume", "issue", "pages"):
        if getattr(found, name):
            setattr(meta, name, getattr(found, name))
    meta.language = meta.language or language_of(text)


def apply_ocr(article: Article, result: dict) -> None:
    """Substitui o texto (vazio) de um PDF digitalizado pelo texto reconhecido por OCR."""
    pages = [clean_text(p) for p in result.get("pages") or []]
    text = "\n".join(pages)
    if len(text.strip()) < 50:  # o OCR não encontrou texto útil
        return
    try:
        with fitz.open(article.path) as doc:
            info = dict(doc.metadata or {})
            info["xmp"] = doc.get_xml_metadata() or ""
    except Exception:
        info = {}
    article.text = text
    article.pages = list(pages)
    article.metadata = metadata_from_text(info, pages[0] if pages else "", text, result.get("title", ""))
    article.needs_ocr = False
    article.ocr_used = True


def read_error(path: Path, exc: Exception) -> tuple[str, str]:
    """(tipo, explicação) de um PDF que não abriu, sem a mensagem em inglês do PyMuPDF."""
    if isinstance(exc, FileNotFoundError) or not path.exists():
        return "missing", tr("Não foi possível ler o PDF: o ficheiro já não está na pasta.")
    if isinstance(exc, fitz.FileDataError):
        return "damaged", tr("Não foi possível ler o PDF: o ficheiro está danificado ou não é um PDF.")
    return "", tr("Não foi possível ler o PDF: {error}", error=exc)


def extract_article(path: Path) -> Article:
    """Lê um PDF e devolve o texto inicial e metadados heurísticos."""
    article = Article(path=path)
    try:
        article.key = file_key(path)
        with fitz.open(path) as doc:
            if doc.needs_pass:
                article.error, article.error_kind = tr("PDF protegido por palavra-passe"), "protected"
                return article
            article.page_count = doc.page_count
            article.pages = [clean_text(page_text(doc[i]))
                             for i in range(min(doc.page_count, MAX_PAGES_FOR_SEARCH))]
            pages = min(doc.page_count, MAX_PAGES_FOR_TEXT)
            article.text = "\n".join(article.pages[:pages])
            if pages and len(article.text.strip()) < MIN_CHARS_PER_PAGE * pages:
                article.needs_ocr = True
            article.metadata = heuristic_metadata(doc, article.text, article.pages)
    except Exception as exc:  # PDFs corrompidos não devem parar a análise
        article.error_kind, article.error = read_error(path, exc)
    return article


def find_pdfs(folder: Path, recursive: bool = True) -> list[Path]:
    from .duplicates import DUPLICATES_FOLDER
    pattern = "**/*" if recursive else "*"
    # A subpasta «_Duplicados» (cópias postas de parte pela aplicação) não é analisada.
    return sorted(p for p in folder.glob(pattern) if p.is_file() and p.suffix.lower() == ".pdf"
                  and DUPLICATES_FOLDER.lower() not in (part.lower() for part in p.relative_to(folder).parts[:-1]))
