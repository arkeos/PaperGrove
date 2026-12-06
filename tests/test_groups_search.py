"""Grupos renomeados, RIS por grupo e pesquisa no texto integral."""

from __future__ import annotations

from pathlib import Path

import pymupdf as fitz

from conftest import make_pdf
from organizador.clustering import NO_TEXT_LABEL
from organizador.extract import extract_article
from organizador.pipeline import analyse_folder
from organizador.ris import safe_filename, write_ris_per_group
from organizador.search import SearchIndex, fold, parse_query
from organizador.store import LocalStore


def _group_with(clusters, prefix):
    return next(c for c in clusters if c.articles and all(a.path.stem.startswith(prefix) for a in c.articles))


def test_group_names_persist_and_follow_changes(pdf_folder: Path, tmp_path: Path):
    store = LocalStore(tmp_path / "dados")
    _, clusters = analyse_folder(pdf_folder, online=False, store=store)
    hist = _group_with(clusters, "historia")
    auto = hist.label
    assert hist.auto_label == auto and not hist.renamed
    assert store.save_group_name({a.key for a in hist.articles}, "História medieval")

    # Junta-se mais um artigo à pasta: o grupo muda um pouco mas o nome mantém-se.
    make_pdf(pdf_folder / "historia_9.pdf", "Royal charters and the medieval crown", "historia", seed=99)
    _, clusters = analyse_folder(pdf_folder, online=False, store=LocalStore(tmp_path / "dados"))
    hist = _group_with(clusters, "historia")
    assert hist.label == "História medieval" and hist.renamed and hist.auto_label
    assert sum(c.label == "História medieval" for c in clusters) == 1
    assert all(c.label != "História medieval" for c in clusters if c is not hist)

    # Nome vazio = repor o automático.
    store2 = LocalStore(tmp_path / "dados")
    store2.save_group_name({a.key for a in hist.articles}, "")
    _, clusters = analyse_folder(pdf_folder, online=False, store=LocalStore(tmp_path / "dados"))
    assert not _group_with(clusters, "historia").renamed


def test_ris_per_group(pdf_folder: Path, tmp_path: Path):
    _, clusters = analyse_folder(pdf_folder, online=False, store=LocalStore(tmp_path / "d"))
    clusters[0].label = 'Clima: "oceano"/mar?'
    out = tmp_path / "ris"
    written = write_ris_per_group(clusters, out)
    # O grupo «Sem texto» só tem o PDF corrompido: não gera ficheiro.
    assert len(written) == len([c for c in clusters if c.label != NO_TEXT_LABEL])
    assert sum(n for _, n in written) == 12
    names = sorted(p.name for p, _ in written)
    assert "Clima oceano mar.ris" in names
    text = (out / "Clima oceano mar.ris").read_text(encoding="utf-8")
    assert text.count("ER  - ") == len(clusters[0].articles)
    assert 'LB  - Clima: "oceano"/mar?' in text


def test_safe_filename():
    assert safe_filename("Ocean · Carbon · Warming") == "Ocean - Carbon - Warming"
    assert safe_filename("CON") == "grupo" and safe_filename(" .. ") == "grupo"
    assert safe_filename("a" * 200) == "a" * 80


def test_fold_and_query():
    assert fold("Alterações Climáticas") == "alteracoes climaticas"
    assert len(fold("Ação ÇÃ")) == len("Ação ÇÃ")
    assert parse_query('Clima "nível do  mar" x') == ["nivel do mar", "clima"]


def _multipage_pdf(path: Path) -> None:
    doc = fitz.open()
    texts = [
        "Introdução geral ao estudo da costa portuguesa.",
        "Métodos: medições da erosão costeira entre 2000 e 2020.",
        "Resultados: a subida do nível do mar acelera a erosão costeira em Aveiro.\n"
        "A monitori-\nzação contínua é essencial.",
        "Conclusão sobre o nível do mar.",
    ]
    for t in texts:
        page = doc.new_page()
        page.insert_textbox(fitz.Rect(72, 72, 520, 760), t, fontsize=12)
    doc.save(path)
    doc.close()


def test_full_text_search(pdf_folder: Path, tmp_path: Path):
    _multipage_pdf(pdf_folder / "costa.pdf")
    art = extract_article(pdf_folder / "costa.pdf")
    assert len(art.pages) == 4
    others = [extract_article(pdf_folder / n) for n in ("ml_0.pdf", "clima_0.pdf", "broken.pdf")]
    index = SearchIndex([art, *others])

    [hit] = index.search('"nivel do mar" erosao')  # sem acentos
    assert hit.article is art
    assert [p.page for p in hit.pages] == [1, 2, 3]
    assert hit.pages[0].page == 1
    page3 = next(p for p in hit.pages if p.page == 2)
    assert "nível do mar" in page3.snippet and page3.count == 2

    assert index.search("monitorização")[0].pages[0].page == 2  # hifenização na quebra de linha
    assert index.search("erosão inexistente") == []  # exige todos os termos
    assert {h.article.path.name for h in index.search("neural")} == {"ml_0.pdf"}
    assert index.search("") == []
