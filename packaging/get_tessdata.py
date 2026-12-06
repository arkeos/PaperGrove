"""Descarrega os ficheiros de idioma do OCR (tessdata "fast", licença Apache 2.0).

Uso, a partir da raiz do repositório:   python packaging/get_tessdata.py

Ficam em ``tessdata/`` (~11 MB no total) e são incluídos no instalador pelo PyInstaller.
O motor de OCR (Tesseract) já vem dentro do PyMuPDF; só faltam estes ficheiros.
"""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

LANGS = ["eng", "por", "spa", "fra", "deu"]
BASE = "https://github.com/tesseract-ocr/tessdata_fast/raw/main/{}.traineddata"
DEST = Path(__file__).resolve().parent.parent / "tessdata"


def main() -> int:
    DEST.mkdir(exist_ok=True)
    for lang in LANGS:
        target = DEST / f"{lang}.traineddata"
        if target.exists() and target.stat().st_size > 100_000:
            print(f"{target.name}: já existe")
            continue
        print(f"A descarregar {target.name} …")
        tmp = target.with_suffix(".part")
        urllib.request.urlretrieve(BASE.format(lang), tmp)
        if tmp.stat().st_size < 100_000:
            print(f"Ficheiro inválido: {target.name}", file=sys.stderr)
            return 1
        tmp.replace(target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
