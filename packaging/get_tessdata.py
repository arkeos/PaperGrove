"""Descarrega os ficheiros de idioma do OCR (tessdata "fast", licença Apache 2.0).

Uso, a partir da raiz do repositório:   python packaging/get_tessdata.py

Ficam em ``tessdata/`` (~15 MB no total) e são incluídos no instalador pelo PyInstaller.
O motor de OCR (Tesseract) já vem dentro do PyMuPDF; só faltam estes ficheiros.
"""

from __future__ import annotations

import sys
from pathlib import Path

from fetch import fetch

# Versão fixa e SHA-256 de cada ficheiro: o que entra no instalador é sempre o que foi verificado.
COMMIT = "87416418657359cb625c412a48b6e1d6d41c29bd"
LANGS = {
    "eng": "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2",
    "por": "c4932b937207a9514b7514d518b931a99938c02a28a5a5a553f8599ed58b7deb",
    "spa": "6f2e04d02774a18f01bed44b1111f2cd7f3ba7ac9dc4373cd3f898a40ea6b464",
    "fra": "ced037562e8c80c13122dece28dd477d399af80911a28791a66a63ac1e3445ca",
    "deu": "19d219bbb6672c869d20a9636c6816a81eb9a71796cb93ebe0cb1530e2cdb22d",
    "chi_sim": "a5fcb6f0db1e1d6d8522f39db4e848f05984669172e584e8d76b6b3141e1f730",
    "ara": "e3206d3dc87fd50c24a0fb9f01838615911d25168f4e64415244b67d2bb3e729",
}
BASE = f"https://github.com/tesseract-ocr/tessdata_fast/raw/{COMMIT}/"
DEST = Path(__file__).resolve().parent.parent / "tessdata"


def main() -> int:
    DEST.mkdir(exist_ok=True)
    ok = [fetch(f"{BASE}{lang}.traineddata", DEST / f"{lang}.traineddata", digest) for lang, digest in LANGS.items()]
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
