"""OCR de PDFs digitalizados, totalmente offline.

O PyMuPDF já traz o motor Tesseract compilado: basta-lhe a pasta ``tessdata`` com os
ficheiros de idioma (``*.traineddata``, versão "fast", ~2–4 MB cada). O instalador
inclui essa pasta, por isso não é preciso instalar o Tesseract no Windows.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pymupdf as fitz

from .writing import join_han, page_text

# Páginas lidas por OCR: a 1.ª (título, autores, DOI) e as seguintes chegam para o tema.
MAX_OCR_PAGES = 4
OCR_DPI = 300

LANGUAGES = [
    ("por+eng", "Português + Inglês"),
    ("eng", "Inglês"),
    ("spa+eng", "Espanhol + Inglês"),
    ("fra+eng", "Francês + Inglês"),
    ("deu+eng", "Alemão + Inglês"),
    ("chi_sim+eng", "Chinês + Inglês"),
    ("ara+eng", "Árabe + Inglês"),
]


def _candidate_dirs() -> list[Path]:
    dirs = []
    if getattr(sys, "frozen", False):  # aplicação instalada (PyInstaller)
        dirs.append(Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "tessdata")
        dirs.append(Path(sys.executable).parent / "tessdata")
    dirs.append(Path(__file__).resolve().parent.parent / "tessdata")  # desenvolvimento
    if os.environ.get("TESSDATA_PREFIX"):
        dirs.append(Path(os.environ["TESSDATA_PREFIX"]))
    return dirs


def find_tessdata() -> Path | None:
    for d in _candidate_dirs():
        if d.is_dir() and any(d.glob("*.traineddata")):
            return d
    try:  # Tesseract instalado no sistema
        found = fitz.get_tessdata()
        if found and Path(found).is_dir():
            return Path(found)
    except Exception:
        pass
    return None


def installed_languages(tessdata: Path | None = None) -> set[str]:
    tessdata = tessdata or find_tessdata()
    if tessdata is None:
        return set()
    return {p.stem for p in tessdata.glob("*.traineddata")}


def language_choices(tessdata: Path | None = None) -> list[tuple[str, str]]:
    """Combinações de idiomas cujos ficheiros estão todos disponíveis."""
    have = installed_languages(tessdata)
    return [(code, label) for code, label in LANGUAGES if set(code.split("+")) <= have]


def ocr_pdf(path: Path, language: str = "por+eng", tessdata: Path | None = None,
            max_pages: int = MAX_OCR_PAGES, dpi: int = OCR_DPI) -> dict:
    """Reconhece o texto das primeiras páginas.

    Devolve ``{"pages": [texto por página], "title": título estimado pelo tamanho da letra}``.
    """
    from .extract import title_from_layout  # evita importação circular

    tessdata = tessdata or find_tessdata()
    if tessdata is None:
        raise RuntimeError("Ficheiros de idioma do OCR (tessdata) não encontrados.")
    pages: list[str] = []
    title = ""
    with fitz.open(path) as doc:
        for i in range(min(doc.page_count, max_pages)):
            page = doc[i]
            tp = page.get_textpage_ocr(language=language, dpi=dpi, full=True, tessdata=str(tessdata))
            pages.append(join_han(page_text(page, tp), keep_lines=True))
            if i == 0:
                title = title_from_layout(page, textpage=tp)
    return {"pages": pages, "title": title}
