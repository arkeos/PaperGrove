"""Edição da Microsoft Store: dados fora de AppData, idioma inicial e atualizações desligadas."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from organizador import msstore, pipeline
from organizador.i18n import LANGUAGES

MSIX = Path(__file__).resolve().parent.parent / "packaging" / "msix"


def test_not_a_store_app_outside_a_package():
    assert not msstore.is_store_app()


def test_data_is_copied_once_and_kept_outside_appdata(tmp_path: Path):
    old, home = tmp_path / "AppData" / "OrganizadorArtigos", tmp_path / "home"
    (old / "ocr").mkdir(parents=True)
    (old / "notas.json").write_text("antiga")
    (old / "ocr" / "a.json").write_text("{}")
    new = msstore.data_dir(old, home)
    assert new == home / "PaperGrove" / "data"
    assert (new / "notas.json").read_text() == "antiga" and (new / "ocr" / "a.json").exists()
    assert [p.name for p in new.parent.iterdir()] == ["data"]  # sem pastas temporárias

    (new / "notas.json").write_text("nova")
    assert msstore.data_dir(old, home) == new
    assert (new / "notas.json").read_text() == "nova"  # não volta a copiar por cima
    assert (old / "notas.json").read_text() == "antiga"


def test_data_dir_without_previous_version(tmp_path: Path):
    assert msstore.data_dir(tmp_path / "nada", tmp_path) == tmp_path / "PaperGrove" / "data"


def test_failed_copy_keeps_using_the_old_data(tmp_path: Path, monkeypatch):
    old = tmp_path / "antiga"
    old.mkdir()

    def fail(*args, **kwargs):
        raise OSError("disco cheio")

    with monkeypatch.context() as m:
        m.setattr(shutil, "copytree", fail)
        assert msstore.data_dir(old, tmp_path) == old
    assert not list((tmp_path / "PaperGrove").iterdir())
    assert msstore.data_dir(old, tmp_path) == tmp_path / "PaperGrove" / "data"  # tenta de novo


def test_first_language_follows_windows():
    assert msstore.first_language(["fr-CA", "en-US"], LANGUAGES) == "fr"
    assert msstore.first_language(["de-DE", "pt_BR"], LANGUAGES) == "pt"
    assert msstore.first_language(["zh-Hans-CN"], LANGUAGES) == "zh"
    assert msstore.first_language(["de-DE"], LANGUAGES) == "en"
    assert msstore.first_language([], LANGUAGES) == "en"


def test_store_window_leaves_updates_to_the_store(monkeypatch, tmp_path: Path):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from organizador.gui import updates
    from organizador.gui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(msstore, "is_store_app", lambda: True)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("ORGANIZADOR_UPDATE_URL", "https://example.org")
    assert pipeline.default_cache_dir() == tmp_path / "PaperGrove" / "data"
    win = MainWindow()
    assert not win.check_updates_act.isVisible() and not win.auto_updates_act.isVisible()
    assert not updates.auto_check_allowed() and not updates.can_self_install()
    win.close()
    app.processEvents()


def test_manifest_declares_every_language():
    manifest = (MSIX / "AppxManifest.xml").read_text(encoding="utf-8")
    declared = re.findall(r'<Resource Language="([^"]+)"', manifest)
    assert {d.split("-")[0] for d in declared} == set(LANGUAGES)
    assert set(json.loads((MSIX / "identity.json").read_text(encoding="utf-8"))) == {
        "name", "publisher", "publisherDisplayName"}
    for asset in re.findall(r"Assets\\([\w.-]+)\.png", manifest):
        assert list((MSIX / "Assets").glob(f"{asset}.*png")), asset
