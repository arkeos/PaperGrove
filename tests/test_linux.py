"""Edição para Linux (.deb): pasta de dados, idioma inicial, atualizações e ambiente dos programas abertos."""

import re
import sys
from pathlib import Path

import pytest

from organizador import linux, updater
from organizador.i18n import LANGUAGES

ROOT = Path(__file__).resolve().parent.parent


def test_data_dir_is_not_a_cache(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    assert linux.data_dir("App") == tmp_path / ".local" / "share" / "App"
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "dados"))
    assert linux.data_dir("App") == tmp_path / "dados" / "App"
    monkeypatch.setenv("XDG_DATA_HOME", "relativo")  # a especificação manda ignorar
    assert linux.data_dir("App") == tmp_path / ".local" / "share" / "App"


def test_data_dir_keeps_notes_of_earlier_versions(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    old = tmp_path / ".cache" / "App"
    old.mkdir(parents=True)
    assert linux.data_dir("App") == old
    new = tmp_path / ".local" / "share" / "App"
    new.mkdir(parents=True)
    assert linux.data_dir("App") == new


def test_first_language():
    assert linux.first_language(["pt-PT", "en"], LANGUAGES) == "pt"
    assert linux.first_language(["zh-Hans-CN"], LANGUAGES) == "zh"
    assert linux.first_language(["de-DE", "fr_CA"], LANGUAGES) == "fr"
    assert linux.first_language(["C"], LANGUAGES) == "en"


def test_opened_programs_do_not_inherit_the_app_libraries(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    env = {"LD_LIBRARY_PATH": "/opt/papergrove/_internal", "LD_LIBRARY_PATH_ORIG": "/home/ana/lib"}
    linux.restore_library_path(env)
    assert env["LD_LIBRARY_PATH"] == "/opt/papergrove/_internal"  # a correr do código-fonte, não mexe
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    linux.restore_library_path(env)
    assert env == {"LD_LIBRARY_PATH": "/home/ana/lib"}
    env = {"LD_LIBRARY_PATH": "/opt/papergrove/_internal"}
    linux.restore_library_path(env)
    assert env == {}


@pytest.mark.parametrize("platform, expected", [("linux", "papergrove_9.0.0_amd64.deb"),
                                                ("win32", "PaperGrove-Setup-9.0.0.exe")])
def test_update_is_the_file_for_this_system(monkeypatch, platform, expected):
    monkeypatch.setattr(sys, "platform", platform)
    assets = [{"name": n, "browser_download_url": f"https://example.org/{n}"}
              for n in ("PaperGrove-Setup-9.0.0.exe", "papergrove_9.0.0_amd64.deb")]
    info = updater.release_to_info({"tag_name": "organizador-v9.0.0", "assets": assets})
    assert info.asset_name == expected
    # Uma versão ainda sem ficheiro para este sistema não é anunciada.
    others = [a for a in assets if a["name"] != expected]
    assert updater.release_to_info({"tag_name": "organizador-v9.0.0", "assets": others}) is None


def test_desktop_file_matches_the_window():
    text = (ROOT / "packaging" / "linux" / f"{linux.DESKTOP_ID}.desktop").read_text(encoding="utf-8")
    assert re.search(r"^Exec=papergrove %f$", text, re.M) and "MimeType=inode/directory;" in text
