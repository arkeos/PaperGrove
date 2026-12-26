"""Janela «Sobre» e estatísticas da IA usada no desenvolvimento."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from organizador import COPYRIGHT, SOURCE_URL, __version__, i18n
from organizador.gui.about import about_html, load_stats, stats_html

ROOT = Path(__file__).resolve().parent.parent

SAMPLE = {
    "generated": "2026-12-06T20:00:00+00:00", "commits_total": 7, "commits_ai": 6, "commits_human": 1,
    "models": {"Claude Opus 5.5": 6}, "sessions": 2, "first_ai": "2026-12-04T12:00:00+00:00",
    "last_ai": "2026-12-06T14:00:00+00:00", "active_days": 2, "lines_added_ai": 4781, "lines_removed_ai": 319,
    "versions": [{"version": "0.1.0", "date": "2026-12-04", "subject": "MVP"},
                 {"version": "0.5.0", "date": "2026-12-06", "subject": "Inglês <b>"}],
    "pull_requests": {"total": 2, "by_ai": 2, "merged": 0, "list": []},
    "code": {"python_files": 22, "python_lines": 3041, "test_functions": 34},
    "commits": [{"sha": "abc1234", "date": "2026-12-04T12:00:00+00:00", "subject": "MVP", "model": "Claude Opus 5.5",
                 "added": 10, "removed": 1},
                {"sha": "def5678", "date": "2026-12-05T12:00:00+00:00", "subject": "Ajuste à mão", "model": "",
                 "added": 2, "removed": 2}],
}


def test_stats_html_pt():
    page = stats_html(SAMPLE)
    assert "6 / 7" in page and "86% do total" in page
    assert "Claude Opus 5.5 (6)" in page
    assert "0.1.0 → 0.5.0" in page
    assert "Inglês &lt;b&gt;" in page  # texto do git é escapado
    assert "sem IA" in page  # commit humano identificado
    assert "Tokens consumidos" in page  # diz o que não está disponível, em vez de inventar


def test_stats_html_en_and_missing():
    i18n.set_language("en")
    try:
        assert "commits made with AI" in stats_html(SAMPLE)
        assert "not included" in stats_html(None)
    finally:
        i18n.set_language("pt")


@pytest.mark.parametrize("lang, heading", [("pt", "Licença"), ("en", "Licence"), ("fr", "Licence")])
def test_about_shows_the_licence(lang, heading):
    i18n.set_language(lang)
    try:
        page = about_html()
    finally:
        i18n.set_language("pt")
    assert f"<h3>{heading}</h3>" in page and COPYRIGHT in page
    assert f"<a href='{SOURCE_URL}/blob/main/LICENSE'>GNU AGPL v3</a>" in page


def test_licence_goes_with_the_installer():
    assert "GNU AFFERO GENERAL PUBLIC LICENSE" in (ROOT / "LICENSE").read_text(encoding="utf-8")
    script = (ROOT / "packaging" / "installer.iss").read_text(encoding="utf-8")
    assert "InfoBeforeFile=..\\LICENSE" in script and 'Source: "..\\LICENSE"' in script
    assert f"AppCopyright={COPYRIGHT}" in script


def test_citation_has_the_current_version():
    assert f'version: "{__version__}"' in (ROOT / "CITATION.cff").read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("git") is None, reason="sem git")
def test_generator_reads_real_history(tmp_path: Path):
    out = tmp_path / "stats.json"
    r = subprocess.run([sys.executable, str(ROOT / "packaging" / "dev_stats.py"), "--out", str(out)],
                       capture_output=True, text=True, env={**os.environ, "GITHUB_TOKEN": ""})
    assert r.returncode == 0, r.stderr
    if not out.exists():
        pytest.skip("sem histórico git (cópia sem .git)")
    stats = json.loads(out.read_text(encoding="utf-8"))
    assert stats["commits_total"] >= 1 and stats["commits_ai"] <= stats["commits_total"]
    assert stats["code"]["test_functions"] > 10
    assert stats["pull_requests"] is None  # sem --github não consulta a internet


def test_bundled_stats_file_is_valid():
    stats = load_stats()
    if stats is None:
        pytest.skip("dev_stats.json não gerado")
    assert stats["commits_ai"] >= 1 and stats["models"]


def test_about_dialog(pdf_folder):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from organizador.gui.about import AboutDialog

    dlg = AboutDialog(stats=SAMPLE, start_tab=1)
    assert dlg.tabs.count() == 2 and dlg.tabs.currentIndex() == 1
    assert "Claude Opus 5.5" in dlg.ai_view.toPlainText()
    dlg.close()
