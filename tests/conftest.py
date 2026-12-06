"""Gera PDFs de exemplo com três temas distintos para os testes."""

from __future__ import annotations

import random
from pathlib import Path

import pymupdf as fitz
import pytest

TOPICS = {
    "ml": (
        "neural network deep learning training gradient descent convolutional layers "
        "backpropagation classification accuracy dataset overfitting regularization "
        "transformer attention embeddings optimizer"
    ),
    "clima": (
        "climate change ocean temperature sea level carbon emissions warming "
        "precipitation drought glacier atmospheric circulation greenhouse gases "
        "coastal ecosystems rainfall anomalies"
    ),
    "historia": (
        "medieval manuscripts monastery chronicle kingdom portugal crown nobility "
        "archives parchment scribes charters church bishops dynasty reign "
        "royal court"
    ),
}


def make_pdf(path: Path, title: str, topic: str, doi: str = "", seed: int = 0, author: str = "") -> None:
    rnd = random.Random(seed)
    words = TOPICS[topic].split()
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 60), "Journal of Testing Studies, Vol. 3 (2021)", fontsize=8)
    page.insert_textbox(fitz.Rect(72, 90, 520, 160), title, fontsize=18)
    page.insert_text((72, 180), "Ana Silva, Bruno Costa", fontsize=10)
    y = 205
    if doi:
        page.insert_text((72, y), f"https://doi.org/{doi}", fontsize=8)
        y += 20
    page.insert_text((72, y), "Abstract", fontsize=11)
    abstract = " ".join(rnd.choice(words) for _ in range(60)) + "."
    page.insert_textbox(fitz.Rect(72, y + 10, 520, y + 120), abstract, fontsize=9)
    page.insert_text((72, y + 130), "Keywords: " + ", ".join(words[:4]), fontsize=9)
    body = " ".join(rnd.choice(words + ["the", "of", "and", "results"]) for _ in range(500))
    page.insert_textbox(fitz.Rect(72, y + 150, 520, 800), "1. Introduction\n" + body, fontsize=9)
    doc.set_metadata({"author": author, "title": "", "creationDate": "D:20210101000000"})
    doc.save(path)
    doc.close()


@pytest.fixture
def pdf_folder(tmp_path: Path) -> Path:
    titles = {
        "ml": ["Deep neural networks for image classification", "Attention mechanisms in transformer training",
               "Regularization strategies against overfitting in deep learning", "Gradient descent optimizers compared"],
        "clima": ["Ocean warming and sea level rise in coastal regions", "Drought and precipitation anomalies under climate change",
                  "Glacier retreat and greenhouse gas emissions", "Atmospheric circulation changes and rainfall"],
        "historia": ["Medieval chronicles of the Portuguese crown", "Monastic scribes and parchment charters",
                     "Nobility and royal court in medieval Portugal", "Bishops, church archives and the dynasty"],
    }
    seed = 0
    for topic, ts in titles.items():
        for i, t in enumerate(ts):
            seed += 1
            doi = f"10.1234/test.{topic}.{i}" if i % 2 == 0 else ""
            make_pdf(tmp_path / f"{topic}_{i}.pdf", t, topic, doi=doi, seed=seed)
    (tmp_path / "broken.pdf").write_bytes(b"isto nao e um pdf")
    return tmp_path


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path_factory, monkeypatch) -> Path:
    """Edições e cache de OCR/CrossRef vão para uma pasta temporária, nunca para a do utilizador."""
    cache = tmp_path_factory.mktemp("cache")
    monkeypatch.setenv("LOCALAPPDATA", str(cache))
    monkeypatch.setenv("XDG_CACHE_HOME", str(cache))
    return cache / "OrganizadorArtigos"


def make_scanned_pdf(path: Path, title: str, body: str, doi: str = "") -> None:
    """PDF «digitalizado»: as páginas são apenas imagens, sem texto selecionável."""
    src = fitz.open()
    page = src.new_page()
    page.insert_textbox(fitz.Rect(60, 70, 540, 140), title, fontsize=20)
    page.insert_text((60, 165), "Ana Silva, Bruno Costa", fontsize=11)
    if doi:
        page.insert_text((60, 185), f"https://doi.org/{doi}", fontsize=10)
    page.insert_textbox(fitz.Rect(60, 210, 540, 780), body, fontsize=11)
    pix = page.get_pixmap(dpi=150)
    out = fitz.open()
    p = out.new_page(width=page.rect.width, height=page.rect.height)
    p.insert_image(p.rect, pixmap=pix)
    out.save(path)
    out.close()
    src.close()
