"""0.10.0: completar referências no CrossRef (pelo DOI), sem rede (respostas simuladas)."""

from __future__ import annotations

import copy
import os
from pathlib import Path

import pymupdf as fitz
import pytest
import requests

from organizador.crossref import CrossRefClient, fill_missing, normalize_doi, parse_work
from organizador.extract import doi_from_pdf_info, extract_article
from organizador.models import Article, Metadata
from organizador.pipeline import analyse_folder, complete_article, complete_references
from organizador.ris import metadata_to_ris
from organizador.store import LocalStore

CHAPTER = {
    "DOI": "10.1007/978-3-030-00001-1_2",
    "type": "book-chapter",
    "title": ["Monastic scribes and parchment charters"],
    "author": [{"given": "Ana", "family": "Silva"}],
    "editor": [{"given": "João", "family": "Mattoso"}],
    "container-title": ["Medieval Archives Revisited"],
    "page": "21-40",
    "published-print": {"date-parts": [[2020, 3]]},
    "publisher": "Springer",
    "ISBN": ["978-3-030-00001-1"],
    "ISSN": ["1234-5678"],
    "language": "en",
}

JOURNAL = {
    "DOI": "10.1234/test.ml.0",
    "type": "journal-article",
    "title": ["Deep neural networks for image classification"],
    "author": [{"given": "Ana", "family": "Silva"}, {"given": "Bruno", "family": "Costa"}],
    "container-title": ["Journal of Testing Studies"],
    "volume": "3",
    "issue": "2",
    "page": "10-25",
    "published-online": {"date-parts": [[2021, 6, 15]]},
    "publisher": "Test Press",
    "ISSN": ["0000-0001"],
}


class FakeResponse:
    def __init__(self, status: int, payload: dict):
        self.status_code = status
        self._payload = payload

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, works: dict[str, dict], offline: bool = False):
        self.headers = {}
        self.works = works
        self.offline = offline
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        if self.offline:
            raise requests.ConnectionError("sem rede")
        for doi, work in self.works.items():
            if url.endswith("/" + doi):
                return FakeResponse(200, {"message": work})
        if params:
            return FakeResponse(200, {"message": {"items": []}})
        return FakeResponse(404, {})


def test_normalize_doi():
    assert normalize_doi("https://doi.org/10.1038/NATURE14539") == "10.1038/nature14539"
    assert normalize_doi("doi: 10.1000/abc.") == "10.1000/abc"
    assert normalize_doi("http://dx.doi.org/10.1000/x") == "10.1000/x"
    assert normalize_doi("isto não é um doi") == ""


def test_parse_chapter_extra_fields_and_ris():
    m = parse_work(CHAPTER)
    assert m.ris_type == "CHAP"
    assert m.editors == ["Mattoso, João"]
    assert m.isbn == "978-3-030-00001-1" and m.language == "en" and m.date == "2020/03"
    lines = metadata_to_ris(m).split("\r\n")
    assert "A2  - Mattoso, João" in lines
    assert "SN  - 978-3-030-00001-1" in lines  # ISBN, não o ISSN da coleção, num capítulo
    assert "T2  - Medieval Archives Revisited" in lines
    assert "DA  - 2020/03" in lines and "LA  - en" in lines

    j = metadata_to_ris(parse_work(JOURNAL)).split("\r\n")
    assert "SN  - 0000-0001" in j and "DA  - 2021/06/15" in j


def test_fill_missing_never_overwrites():
    target = Metadata(title="Título corrigido", journal="", authors=["Eu, Mesmo"], source="manual")
    filled = fill_missing(target, parse_work(JOURNAL))
    assert target.title == "Título corrigido" and target.authors == ["Eu, Mesmo"]
    assert target.journal == "Journal of Testing Studies" and target.pages == "10-25"
    assert {"journal", "volume", "issue", "pages", "publisher", "issn", "date"} <= set(filled)
    assert "title" not in filled and "authors" not in filled
    assert fill_missing(target, parse_work(JOURNAL)) == []  # segunda vez: nada a fazer


def _pdf_with_xmp(path: Path, doi: str) -> None:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "A paper without a DOI printed on the first page", fontsize=14)
    page = doc.new_page()
    page.insert_text((72, 400), "References: see https://doi.org/10.9999/other.paper", fontsize=8)
    doc.set_xml_metadata(
        '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description xmlns:prism="http://prismstandard.org/namespaces/basic/2.0/">'
        f"<prism:doi>{doi}</prism:doi></rdf:Description></rdf:RDF></x:xmpmeta>")
    doc.save(path)
    doc.close()


def test_doi_from_xmp_beats_bibliography(tmp_path: Path):
    pdf = tmp_path / "xmp.pdf"
    _pdf_with_xmp(pdf, "10.5555/From.XMP")
    assert extract_article(pdf).metadata.doi == "10.5555/from.xmp"
    assert doi_from_pdf_info({"subject": "Revista X, doi:10.1000/subj.1"}) == "10.1000/subj.1"


def test_complete_references_by_kind(pdf_folder: Path, tmp_path: Path):
    store = LocalStore(tmp_path / "dados")
    articles, _ = analyse_folder(pdf_folder, online=False, store=store)
    by_name = {a.path.name: a for a in articles}
    heur = by_name["ml_0.pdf"]  # tem DOI no PDF, metadados estimados
    manual = by_name["historia_0.pdf"]
    manual.metadata.title = "Título que eu corrigi"
    manual.metadata.doi = "https://doi.org/" + CHAPTER["DOI"]  # colado do browser
    manual.metadata.source = "manual"
    store.save_edit(manual.key, manual.metadata, manual.path)

    session = FakeSession({JOURNAL["DOI"]: JOURNAL, CHAPTER["DOI"]: CHAPTER})
    client = CrossRefClient(tmp_path / "cache.json", session=session)
    report = complete_references(articles, client, store)

    assert heur in report.updated and manual in report.updated
    assert heur.metadata.source == "crossref" and heur.metadata.volume == "3"
    assert heur.auto_metadata.volume == "3"  # «Repor» volta aos dados do CrossRef
    # A correção manual mantém-se; só os campos vazios são completados, e ficam guardados.
    assert manual.metadata.title == "Título que eu corrigi"
    assert manual.metadata.source == "manual" and manual.metadata.isbn == "978-3-030-00001-1"
    saved = LocalStore(tmp_path / "dados").get_edit(manual.key)
    assert saved.title == "Título que eu corrigi" and saved.editors == ["Mattoso, João"]
    assert report.not_found >= 1 and not report.offline
    assert report.fields_filled > 0

    # Repetir não muda nada (e usa a cache).
    n_calls = len(session.calls)
    again = complete_references(articles, client, store)
    assert again.updated == [] and len(session.calls) == n_calls


def test_complete_offline_is_reported(tmp_path: Path):
    art = Article(path=tmp_path / "x.pdf", metadata=Metadata(title="Um título suficientemente longo", doi="10.1234/abc"))
    client = CrossRefClient(None, session=FakeSession({}, offline=True))
    report = complete_references([art], client)
    assert report.offline and report.unreached == 1 and report.not_found == 0 and art.metadata.source == "heurística"
    # Sem rede nada fica em cache: com rede, volta a perguntar.
    client.session = FakeSession({"10.1234/abc": {**JOURNAL, "DOI": "10.1234/abc"}})
    assert complete_article(art, client) and art.metadata.source == "crossref"


def test_old_saved_edits_still_load(tmp_path: Path):
    import json
    folder = tmp_path / "dados"
    folder.mkdir()
    (folder / "edicoes.json").write_text(json.dumps({"k": {"metadata": {"title": "Antigo", "authors": []}}}))
    m = LocalStore(folder).get_edit("k")
    assert m.title == "Antigo" and m.editors == [] and m.isbn == ""


# ------------------------------------------------------------------ interface
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_preview_complete_from_doi(app, pdf_folder: Path, tmp_path: Path):
    from organizador.gui.preview import PreviewPanel

    store = LocalStore(tmp_path / "dados")
    articles, _ = analyse_folder(pdf_folder, online=False, store=store)
    art = next(a for a in articles if a.path.name == "historia_1.pdf")  # sem DOI no PDF
    panel = PreviewPanel(store)
    panel.set_article(art)
    panel.f_doi.setText("lixo")
    assert not panel.lookup_doi()  # DOI inválido: não consulta

    # Metadados estimados: o CrossRef substitui-os.
    filled = panel.apply_lookup(art, parse_work(CHAPTER))
    assert {"journal", "pages", "doi", "isbn", "editors"} <= set(filled)
    assert panel.f_journal.text() == "Medieval Archives Revisited"
    assert "Repor" in panel.lookup_lbl.text()
    panel.save_metadata()
    m = store.get_edit(art.key)
    assert m.ris_type == "CHAP" and m.isbn == "978-3-030-00001-1" and m.editors == ["Mattoso, João"]
    assert m.doi == CHAPTER["DOI"].lower()

    # Metadados já corrigidos: só se completam os campos vazios.
    panel.f_title.setText("O meu título")
    panel.f_volume.setText("")
    panel.save_metadata()
    filled = panel.apply_lookup(art, parse_work({**CHAPTER, "volume": "7", "title": ["Outro"]}))
    assert filled == ["volume"] and panel.f_title.text() == "O meu título"

    # Resposta que chega depois de mudar de artigo é ignorada; sem rede, uma mensagem clara.
    other = next(a for a in articles if a is not art and not a.error)
    panel.set_article(other)
    assert panel.apply_lookup(art, parse_work(JOURNAL)) == []
    panel.apply_lookup(other, None, offline=True)
    assert "internet" in panel.lookup_lbl.text()


def test_window_complete_references(app, pdf_folder: Path, tmp_path: Path):
    from organizador.gui.main_window import MainWindow

    store = LocalStore(tmp_path / "dados")
    win = MainWindow(store=store)
    win._on_finished(*analyse_folder(pdf_folder, online=False, store=store))
    assert win.complete_act.isEnabled()
    client = CrossRefClient(tmp_path / "cache.json", session=FakeSession({JOURNAL["DOI"]: JOURNAL}))
    report = complete_references(win.articles, client, store)
    msg = win._on_completed(report, show=False)
    assert "1 referência completada" in msg
    art = next(a for a in win.articles if a.path.name == "ml_0.pdf")
    assert art.metadata.journal == "Journal of Testing Studies"
    win.close()
