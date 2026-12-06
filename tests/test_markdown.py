"""Conversão de artigos para Markdown."""

from __future__ import annotations

from pathlib import Path

import pymupdf as fitz

from organizador.extract import extract_article
from organizador.markdown import (article_to_markdown, markdown_filename, pdf_to_markdown_body,
                                  write_markdown, write_markdown_per_group)
from organizador.pipeline import analyse_folder
from organizador.store import LocalStore

BODY = "Climate change affects coastal regions through sea level rise and erosion. " * 5


def make_article_pdf(path: Path, pages: int = 4) -> Path:
    doc = fitz.open()
    for p in range(pages):
        page = doc.new_page()
        page.insert_text((72, 30), f"Journal of Coastal Studies 12 (2021) {100 + p}", fontsize=8)
        y = 80
        if p == 0:
            page.insert_textbox(fitz.Rect(72, 60, 520, 110), "Sea level rise and coastal erosion in Portugal",
                                fontsize=18)
            y = 130
        page.insert_text((72, y), f"{p + 1}. Section {p + 1}", fontsize=13, fontname="hebo")
        page.insert_textbox(fitz.Rect(72, y + 20, 520, y + 170), BODY + "The monitori-\nzation is essential.",
                            fontsize=10)
        page.insert_textbox(fitz.Rect(72, y + 190, 520, y + 300), "# not a heading. " + BODY, fontsize=10)
        page.insert_text((290, 820), str(p + 101), fontsize=8)
    doc.set_metadata({"title": "Sea level rise and coastal erosion in Portugal", "author": "Ana Silva"})
    doc.save(path)
    doc.close()
    return path


def test_pdf_body_structure(tmp_path: Path):
    md = pdf_to_markdown_body(make_article_pdf(tmp_path / "a.pdf"), title="Sea level rise and coastal erosion in Portugal")
    assert "## 1. Section 1" in md and "## 4. Section 4" in md
    assert "<!-- p. 3 -->" in md
    assert "monitorization is essential" in md  # hifenização na quebra de linha
    assert "Journal of Coastal Studies" not in md  # cabeçalho repetido removido
    assert "\n101\n" not in md and "\n\n104" not in md  # números de página removidos
    assert "\\# not a heading" in md  # texto que começa por # não vira título
    assert "## Sea level rise" not in md  # o título não se repete no corpo


def test_article_markdown_uses_corrected_metadata(tmp_path: Path):
    art = extract_article(make_article_pdf(tmp_path / "a.pdf"))
    art.metadata.authors = ["Silva, Ana", "Costa, Bruno"]
    art.metadata.year, art.metadata.doi = "2021", "10.1234/xyz"
    art.metadata.keywords = ["erosão", "nível do mar"]
    art.metadata.abstract = "Resumo corrigido à mão."
    art.metadata.source = "manual"
    md = article_to_markdown(art, group="Costa e clima")
    front = md.split("---")[1]
    assert 'title: "Sea level rise and coastal erosion in Portugal"' in front
    assert '  - "Silva, Ana"' in front and 'group: "Costa e clima"' in front
    assert 'metadata_source: "manual"' in front
    assert "# Sea level rise and coastal erosion in Portugal" in md
    assert "[10.1234/xyz](https://doi.org/10.1234/xyz)" in md
    assert "## Resumo\n\nResumo corrigido à mão." in md
    assert "## Texto integral" in md and "## 2. Section 2" in md
    assert markdown_filename(art) == "Silva 2021 - Sea level rise and coastal erosion in Portugal.md"


def test_write_markdown_and_per_group(pdf_folder: Path, tmp_path: Path):
    articles, clusters = analyse_folder(pdf_folder, online=False, store=LocalStore(tmp_path / "d"))
    files = write_markdown(articles, tmp_path / "md")
    assert len(files) == 12 and len({f.name for f in files}) == 12  # o PDF corrompido fica de fora
    assert all(f.read_text(encoding="utf-8").startswith("---\n") for f in files)

    calls = []
    result = write_markdown_per_group(clusters, tmp_path / "grupos", progress=lambda d, t, m: calls.append((d, t)))
    assert sum(n for _, n in result) == 12 and len(result) == 3
    assert all(folder.is_dir() and len(list(folder.glob("*.md"))) == n for folder, n in result)
    assert calls[-1] == (12, 12)


def test_markdown_cancel(pdf_folder: Path, tmp_path: Path):
    articles, _ = analyse_folder(pdf_folder, online=False, store=LocalStore(tmp_path / "d"))
    files = write_markdown(articles, tmp_path / "md", progress=lambda d, t, m: d < 3)
    assert len(files) == 3


def test_two_columns_are_read_left_then_right(tmp_path):
    import re
    import fitz
    from organizador.markdown import pdf_to_markdown_body

    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    y = 80
    for i in range(4):
        page.insert_htmlbox(fitz.Rect(50, y, 290, y + 110), f"<p style='font-size:10pt'>ESQ{i} " + "coluna esquerda " * 15 + "</p>")
        y += 120
    y = 140
    for i in range(3):
        page.insert_htmlbox(fitz.Rect(305, y, 545, y + 110), f"<p style='font-size:10pt'>DIR{i} " + "coluna direita " * 15 + "</p>")
        y += 120
    path = tmp_path / "colunas.pdf"
    doc.save(path)
    order = re.findall(r"(ESQ\d|DIR\d)", pdf_to_markdown_body(path, max_pages=1, title=""))
    assert order == ["ESQ0", "ESQ1", "ESQ2", "ESQ3", "DIR0", "DIR1", "DIR2"]
