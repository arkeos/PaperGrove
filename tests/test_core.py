from __future__ import annotations

from pathlib import Path

from organizador.clustering import NO_TEXT_LABEL, cluster_articles
from organizador.crossref import CrossRefClient, parse_work
from organizador.extract import extract_article, find_doi, find_pdfs, to_last_first
from organizador.models import Metadata
from organizador.pipeline import analyse_folder
from organizador.ris import metadata_to_ris, write_ris

CROSSREF_SAMPLE = {
    "DOI": "10.1038/NATURE14539",
    "type": "journal-article",
    "title": ["Deep learning"],
    "author": [{"given": "Yann", "family": "LeCun"}, {"given": "Yoshua", "family": "Bengio"}],
    "container-title": ["Nature"],
    "volume": "521",
    "issue": "7553",
    "page": "436-444",
    "published-print": {"date-parts": [[2015, 5, 28]]},
    "abstract": "<jats:p>Deep learning allows &amp; models</jats:p>",
    "publisher": "Springer",
    "ISSN": ["0028-0836"],
}


def test_find_doi_strips_punctuation():
    assert find_doi("see doi:10.1038/nature14539.") == "10.1038/nature14539"
    assert find_doi("(https://doi.org/10.1000/ABC-12)") == "10.1000/abc-12"
    assert find_doi("sem identificador") == ""


def test_to_last_first():
    assert to_last_first("Maria João Silva") == "Silva, Maria João"
    assert to_last_first("Silva, Maria") == "Silva, Maria"


def test_extract_heuristics(pdf_folder: Path):
    art = extract_article(pdf_folder / "ml_0.pdf")
    assert not art.error
    m = art.metadata
    assert m.title == "Deep neural networks for image classification"
    assert m.doi == "10.1234/test.ml.0"
    assert m.year == "2021"
    assert "neural" in m.keywords
    assert m.abstract


def test_broken_pdf_is_reported(pdf_folder: Path):
    art = extract_article(pdf_folder / "broken.pdf")
    assert art.error


def test_clusters_recover_topics(pdf_folder: Path):
    articles = [extract_article(p) for p in find_pdfs(pdf_folder)]
    clusters = cluster_articles(articles)
    real = [c for c in clusters if c.label != NO_TEXT_LABEL]
    assert len(real) == 3
    for c in real:
        topics = {a.path.stem.split("_")[0] for a in c.articles}
        assert len(topics) == 1, c.label
        assert c.terms
    assert clusters[-1].label == NO_TEXT_LABEL  # o PDF corrompido fica à parte


def test_fixed_number_of_clusters(pdf_folder: Path):
    articles = [extract_article(p) for p in find_pdfs(pdf_folder) if p.name != "broken.pdf"]
    assert len(cluster_articles(articles, n_clusters=2)) == 2


def test_parse_crossref():
    m = parse_work(CROSSREF_SAMPLE)
    assert m.title == "Deep learning"
    assert m.authors == ["LeCun, Yann", "Bengio, Yoshua"]
    assert m.year == "2015"
    assert m.doi == "10.1038/nature14539"
    assert m.abstract == "Deep learning allows & models"
    assert m.source == "crossref"


def test_ris_output():
    m = parse_work(CROSSREF_SAMPLE)
    ris = metadata_to_ris(m, Path("/tmp/a b.pdf"))
    lines = ris.split("\r\n")
    assert lines[0] == "TY  - JOUR"
    assert "AU  - LeCun, Yann" in lines
    assert "SP  - 436" in lines and "EP  - 444" in lines
    assert "DO  - 10.1038/nature14539" in lines
    assert any(l.startswith("L1  - file:///") for l in lines)
    assert lines[-2] == "ER  - "


def test_ris_skips_empty_fields():
    ris = metadata_to_ris(Metadata(title="Só título"))
    assert ris == "TY  - JOUR\r\nTI  - Só título\r\nER  - \r\n"


class FakeResponse:
    def __init__(self, status: int, payload: dict):
        self.status_code = status
        self._payload = payload

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self):
        self.headers = {}
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        if "/works/10.1234/test.ml.0" in url:
            return FakeResponse(200, {"message": {**CROSSREF_SAMPLE, "DOI": "10.1234/test.ml.0"}})
        if params:  # pesquisa por título: devolve um resultado diferente (não deve ser aceite)
            return FakeResponse(200, {"message": {"items": [{"title": ["Something unrelated entirely"]}]}})
        return FakeResponse(404, {})


def test_pipeline_with_crossref(pdf_folder: Path, tmp_path: Path):
    session = FakeSession()
    client = CrossRefClient(tmp_path / "cache.json", session=session)
    articles, clusters = analyse_folder(pdf_folder, online=True, client=client)
    assert len(articles) == 13
    by_name = {a.path.name: a for a in articles}
    enriched = by_name["ml_0.pdf"].metadata
    assert enriched.source == "crossref" and enriched.journal == "Nature"
    assert "neural" in enriched.keywords  # palavras-chave do autor preservadas
    assert by_name["ml_1.pdf"].metadata.source == "heurística"  # título não coincide

    # Segunda execução usa a cache: nenhum pedido novo.
    n_calls = len(session.calls)
    client2 = CrossRefClient(tmp_path / "cache.json", session=session)
    analyse_folder(pdf_folder, online=True, client=client2)
    assert len(session.calls) == n_calls

    out = tmp_path / "todos.ris"
    assert write_ris(articles, out) == 12
    assert out.read_text(encoding="utf-8").count("ER  - ") == 12


def test_letter_spaced_title_is_rejoined(tmp_path):
    import fitz
    from organizador.extract import title_from_layout
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 100), "A   N e w   M o d e l   o f   S o i l   E r o s i o n", fontsize=20)
    page.insert_text((72, 200), "Body text of the article goes here, in a smaller font.", fontsize=10)
    assert title_from_layout(page) == "A New Model of Soil Erosion"


def test_placeholder_pdf_titles_are_ignored():
    from organizador.extract import metadata_from_text
    for junk in (": Document 1 sans titre", "Microsoft Word - artigo_final.docx", "Documento sem título"):
        meta = metadata_from_text({"title": junk}, "", "", "Título verdadeiro do artigo científico")
        assert meta.title == "Título verdadeiro do artigo científico", junk
