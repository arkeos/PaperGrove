"""Idioma da interface: todos os textos marcados têm tradução em todas as línguas."""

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


TRANSLATIONS = pytest.mark.parametrize("texts", [i18n.EN, i18n.FR, i18n.ZH, i18n.AR], ids=["en", "fr", "zh", "ar"])


@TRANSLATIONS
def test_every_marked_string_is_translated(texts):
    missing = sorted({(f, s) for f, s in _marked_strings() if s not in texts})
    assert not missing, "\n".join(f"{f}: {s!r}" for f, s in missing)


@TRANSLATIONS
def test_every_language_covers_the_same_texts_as_english(texts):
    # Inclui os textos que chegam a tr() por variáveis (métodos, idiomas do OCR…).
    assert set(texts) == set(i18n.EN)


@TRANSLATIONS
def test_spaces_at_the_ends_are_kept(texts):
    # « · {n} com nota» junta-se a outros textos: sem o espaço, as palavras ficavam coladas.
    for pt, other in texts.items():
        assert pt.startswith(" ") == other.startswith(" ") and pt.endswith(" ") == other.endswith(" "), pt


@TRANSLATIONS
def test_placeholders_match(texts):
    import string
    fmt = string.Formatter()
    for pt, other in texts.items():
        names = lambda s: {f for _, f, _, _ in fmt.parse(s) if f}
        assert names(pt) == names(other), pt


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


@pytest.fixture
def french():
    i18n.set_language("fr")
    yield
    i18n.set_language("pt")


def test_french_plural_and_typography(french):
    assert i18n.plural(0, "{n} artigo", "{n} artigos") == "0 article"
    assert i18n.plural(1, "{n} artigo", "{n} artigos") == "1 article"
    assert i18n.plural(2, "{n} artigo", "{n} artigos") == "2 articles"
    # Espaço inseparável antes de «:» e dentro das aspas.
    assert i18n.tr("Correções guardadas: «{title}»", title="X") == "Corrections enregistrées\u00a0: «\u00a0X\u00a0»"


def test_main_window_in_french(french, pdf_folder: Path, tmp_path: Path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])  # noqa: F841
    from organizador.gui.main_window import MainWindow
    from organizador.pipeline import analyse_folder
    from organizador.store import LocalStore

    store = LocalStore(tmp_path / "d")
    win = MainWindow(store=store)
    assert win.open_act.text() == "📂  Ouvrir un dossier…"
    assert [win.lang_combo.itemData(i) for i in range(win.lang_combo.count())] == list(i18n.LANGUAGES)
    assert win.lang_combo.currentData() == "fr"
    win._on_finished(*analyse_folder(pdf_folder, online=False, store=store))
    assert "articles dans" in win.statusBar().currentMessage()
    win.panels[0].table.selectRow(0)
    assert win.preview.tabs.tabText(0) == "Aperçu"
    assert "Page 1 sur" in win.preview.page_box.text()
    win.close()


def test_qt_dialogs_have_a_translation_in_every_language():
    pytest.importorskip("PySide6.QtWidgets")
    from PySide6.QtCore import QLibraryInfo
    folder = Path(QLibraryInfo.path(QLibraryInfo.TranslationsPath))
    for name in ("fr", "pt_BR", "zh_CN", "ar"):
        assert (folder / f"qtbase_{name}.qm").exists(), name


def test_installer_has_every_language():
    iss = (SRC.parent / "packaging" / "installer.iss").read_text(encoding="utf-8")
    messages = {lang: {line.split(".", 1)[1].split("=")[0] for line in iss.splitlines() if line.startswith(lang + ".")}
                for lang in ("portuguese", "english", "french", "chinese", "arabic")}
    assert messages["portuguese"] and all(m == messages["portuguese"] for m in messages.values())
    for code in i18n.LANGUAGES:
        assert f".AppLanguageCode={code}\n" in iss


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
    assert win.windowTitle().startswith("PaperGrove")  # o nome é uma marca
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
    assert "Page 1 of" in win.preview.page_box.text()
    win.close()


@pytest.mark.parametrize("file, name", [("i18n.py", "EN"), ("i18n_fr.py", "_TEXTS"),
                                        ("i18n_zh.py", "ZH"), ("i18n_ar.py", "AR")])
def test_no_duplicate_keys(file, name):
    src = (SRC / file).read_text(encoding="utf-8")
    tree = ast.parse(src)
    d = next(n.value for n in ast.walk(tree) if isinstance(n, ast.AnnAssign) and getattr(n.target, "id", "") == name)
    keys = [k.value for k in d.keys]
    assert len(keys) == len(set(keys)), [k for k in keys if keys.count(k) > 1]
