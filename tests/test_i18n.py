"""Idioma da interface: todos os textos marcados têm tradução inglesa."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from organizador import i18n

SRC = Path(__file__).resolve().parent.parent / "organizador"


def _marked_strings():
    """Textos literais passados a tr() ou plural() em todo o código."""
    for path in SRC.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("tr", "plural"):
                args = node.args[1:3] if node.func.id == "plural" else node.args[:1]
                for a in args:
                    if isinstance(a, ast.Constant) and isinstance(a.value, str):
                        yield path.name, a.value
                    elif isinstance(a, ast.Dict):  # tr({...}.get(...)) nos rótulos de origem
                        pass


def test_every_marked_string_has_english():
    missing = sorted({(f, s) for f, s in _marked_strings() if s not in i18n.EN})
    assert not missing, "\n".join(f"{f}: {s!r}" for f, s in missing)


def test_english_placeholders_match():
    import string
    fmt = string.Formatter()
    for pt, en in i18n.EN.items():
        names = lambda s: {f for _, f, _, _ in fmt.parse(s) if f}
        assert names(pt) == names(en), pt


@pytest.fixture
def english():
    i18n.set_language("en")
    yield
    i18n.set_language("pt")


def test_tr_and_plural(english):
    assert i18n.tr("A ler {name}", name="a.pdf") == "Reading a.pdf"
    assert i18n.plural(1, "{n} artigo", "{n} artigos") == "1 article"
    assert i18n.tr("texto sem tradução") == "texto sem tradução"
    i18n.set_language("xx")
    assert i18n.language() == "pt"


def test_pipeline_messages_in_english(english, pdf_folder: Path, tmp_path: Path):
    from organizador.clustering import NO_TEXT_LABEL
    from organizador.pipeline import analyse_folder
    from organizador.store import LocalStore

    seen = []
    articles, clusters = analyse_folder(pdf_folder, online=False, store=LocalStore(tmp_path / "d"),
                                        progress=lambda d, t, m: seen.append(m))
    assert "Grouping by topic" in seen and any(m.startswith("Reading ") for m in seen)
    assert clusters[-1].label == i18n.EN[NO_TEXT_LABEL]
    assert next(a for a in articles if a.error).error.startswith("Could not read the PDF")


def test_main_window_in_english(english, pdf_folder: Path, tmp_path: Path):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])  # noqa: F841
    from organizador.gui.main_window import MainWindow
    from organizador.pipeline import analyse_folder
    from organizador.store import LocalStore

    store = LocalStore(tmp_path / "d")
    win = MainWindow(store=store)
    assert win.windowTitle().startswith("Organizador de Artigos")  # o nome é uma marca
    assert win.open_act.text() == "📂  Open folder…"
    assert win.method_combo.itemText(0) == "Classic (keywords)"
    assert win.lang_combo.currentData() == "en"
    win._on_finished(*analyse_folder(pdf_folder, online=False, store=store))
    assert "articles in" in win.statusBar().currentMessage()
    panel = win.panels[0]
    from PySide6.QtCore import Qt
    assert panel.model.headerData(0, Qt.Horizontal) == "Title"
    panel.table.selectRow(0)
    assert win.preview.tabs.tabText(1) == "Metadata / RIS"
    assert "Page 1 of" in win.preview.page_lbl.text()
    win.close()


def test_no_duplicate_keys():
    src = (SRC / "i18n.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    d = next(n.value for n in ast.walk(tree) if isinstance(n, ast.AnnAssign) and getattr(n.target, "id", "") == "EN")
    keys = [k.value for k in d.keys]
    assert len(keys) == len(set(keys)), [k for k in keys if keys.count(k) > 1]
