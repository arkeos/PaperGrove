"""Cria PDFs inventados para o test_deb.sh:   python packaging/linux/make_test_pdfs.py PASTA"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))

from conftest import TOPICS, make_pdf, make_scanned_pdf  # noqa: E402

folder = Path(sys.argv[1])
folder.mkdir(parents=True, exist_ok=True)
for i in range(12):
    topic = sorted(TOPICS)[i % len(TOPICS)]
    make_pdf(folder / f"{topic}_{i}.pdf", f"A study of {topic} number {i} in Portugal", topic, seed=i)
make_scanned_pdf(folder / "digitalizado.pdf", "Scanned maps of the Atlantic coast",
                 "Historical cartography of the Atlantic coast and its harbours. " * 20)
