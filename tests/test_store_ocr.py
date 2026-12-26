"""Edições guardadas entre sessões e OCR de PDFs digitalizados."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from conftest import TOPICS, make_scanned_pdf
from organizador import pipeline
from organizador.extract import extract_article
from organizador.ocr import find_tessdata, language_choices
from organizador.pipeline import analyse_folder
from organizador.store import LocalStore, file_key


def test_file_key_survives_rename(pdf_folder: Path, tmp_path: Path):
    src = pdf_folder / "ml_0.pdf"
    moved = tmp_path / "outra pasta" / "renomeado.pdf"
    moved.parent.mkdir()
    shutil.copy(src, moved)
    assert file_key(src) == file_key(moved)
    assert file_key(src) != file_key(pdf_folder / "ml_1.pdf")


def test_store_roundtrip(tmp_path: Path):
    store = LocalStore(tmp_path)
    art = extract_article(Path(__file__).parent / "nao-existe.pdf")
    assert art.error and not art.key  # ficheiro inexistente: sem chave, sem crash
    from organizador.models import Metadata
    assert store.save_edit("abc", Metadata(title="Corrigido", authors=["Silva, Ana"], year="1999"))
    again = LocalStore(tmp_path)  # nova sessão
    m = again.get_edit("abc")
    assert m.title == "Corrigido" and m.authors == ["Silva, Ana"] and m.source == "manual"
    assert again.remove_edit("abc") and LocalStore(tmp_path).get_edit("abc") is None


def test_edits_are_reapplied_in_next_session(pdf_folder: Path, tmp_path: Path):
    store = LocalStore(tmp_path / "dados")
    articles, _ = analyse_folder(pdf_folder, online=False, store=store)
    art = next(a for a in articles if a.path.name == "clima_1.pdf")
    original_title = art.metadata.title
    art.metadata.title, art.metadata.journal = "Título revisto", "Revista Portuguesa"
    store.save_edit(art.key, art.metadata, art.path)

    # O PDF muda de nome: a correção acompanha-o.
    (pdf_folder / "clima_1.pdf").rename(pdf_folder / "clima_renomeado.pdf")
    articles, _ = analyse_folder(pdf_folder, online=False, store=LocalStore(tmp_path / "dados"))
    art = next(a for a in articles if a.path.name == "clima_renomeado.pdf")
    assert art.metadata.title == "Título revisto"
    assert art.metadata.journal == "Revista Portuguesa"
    assert art.metadata.source == "manual"
    assert art.auto_metadata.title == original_title  # permite «Repor»


# ------------------------------------------------------------------ OCR
@pytest.fixture
def tessdata() -> Path:
    found = find_tessdata()
    if found is None:
        pytest.skip("tessdata não disponível (python packaging/get_tessdata.py)")
    return found


@pytest.fixture
def scanned_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "digitalizados"
    folder.mkdir()
    body = ("Abstract\n" + TOPICS["clima"] + ". " + TOPICS["clima"] + ".\n"
            "Keywords: climate change, ocean temperature, sea level\n\n1. Introduction\n" + TOPICS["clima"] * 3)
    make_scanned_pdf(folder / "scan.pdf", "Coastal flooding and sea level rise in Portugal", body,
                     doi="10.5555/scan.2020.7")
    return folder


def test_ocr_reads_scanned_pdf(scanned_folder: Path, tessdata: Path, tmp_path: Path, monkeypatch):
    assert extract_article(scanned_folder / "scan.pdf").needs_ocr
    assert ("eng", "Inglês") in language_choices(tessdata)

    store = LocalStore(tmp_path / "dados")
    lang = "por+eng" if "por" in {c for c, _ in language_choices(tessdata)} else "eng"
    [art], _ = analyse_folder(scanned_folder, online=False, store=store, ocr_language=lang)
    assert art.ocr_used and not art.needs_ocr
    assert art.metadata.doi == "10.5555/scan.2020.7"
    assert "sea level" in art.metadata.title.lower()
    assert "climate" in art.text.lower()

    # Segunda análise: o resultado vem da cache, o OCR não volta a correr.
    def boom(*_a, **_k):
        raise AssertionError("OCR repetido")
    monkeypatch.setattr(pipeline, "ocr_pdf", boom)
    [again], _ = analyse_folder(scanned_folder, online=False, store=store, ocr_language=lang)
    assert again.ocr_used and again.metadata.doi == art.metadata.doi


def test_ocr_can_be_disabled(scanned_folder: Path, tmp_path: Path):
    [art], clusters = analyse_folder(scanned_folder, online=False, store=LocalStore(tmp_path), ocr_language=None)
    assert art.needs_ocr and not art.ocr_used


def test_renamed_app_keeps_the_researchers_data_folder():
    """A app mudou de nome para PaperGrove na 0.20.0; os dados ficam na pasta do nome antigo."""
    from organizador import APP_NAME, DATA_ID
    from organizador.pipeline import default_cache_dir
    assert APP_NAME == "PaperGrove"
    assert DATA_ID == "OrganizadorArtigos"
    assert default_cache_dir().name == "OrganizadorArtigos"
