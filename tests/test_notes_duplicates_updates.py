"""Notas pessoais, deteção de duplicados e atualizações automáticas (0.8.0)."""

from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

import pytest

from conftest import make_pdf
from organizador import updater
from organizador.duplicates import find_duplicates
from organizador.markdown import article_to_markdown
from organizador.models import Article, Metadata
from organizador.pipeline import analyse_folder
from organizador.ris import articles_to_ris
from organizador.store import LocalStore


# ------------------------------------------------------------------ notas
def test_notes_persist_and_are_exported(pdf_folder: Path, tmp_path: Path):
    store = LocalStore(tmp_path / "dados")
    articles, _ = analyse_folder(pdf_folder, online=False, store=store)
    art = next(a for a in articles if a.path.name == "ml_0.pdf")
    assert store.save_note(art.key, "  Usar no capítulo 2.\nCitar a tabela 3.  ", art.path)

    again = LocalStore(tmp_path / "dados")  # nova sessão
    articles, _ = analyse_folder(pdf_folder, online=False, store=again)
    art = next(a for a in articles if a.path.name == "ml_0.pdf")
    assert art.note == "Usar no capítulo 2.\nCitar a tabela 3."
    assert sum(1 for a in articles if a.note) == 1

    ris = articles_to_ris([art])
    assert "N1  - Usar no capítulo 2. Citar a tabela 3." in ris
    md = article_to_markdown(art, full_text=False)
    assert "## Notas pessoais" in md and "Citar a tabela 3." in md

    assert again.save_note(art.key, "")  # apagar
    assert LocalStore(tmp_path / "dados").get_note(art.key) == ""


# ------------------------------------------------------------------ duplicados
def _art(name: str, title: str = "", doi: str = "", year: str = "", key: str = "") -> Article:
    return Article(path=Path(name), key=key or name, metadata=Metadata(title=title, doi=doi, year=year))


def test_duplicates_by_file_doi_and_title():
    a = _art("a.pdf", "Deep neural networks for image classification", key="K1")
    b = _art("sub/a (1).pdf", "Deep neural networks for image classification", key="K1")
    c = _art("c.pdf", "Ocean warming", doi="10.1/X", year="2020")
    d = _art("d.pdf", "Ocean warming and coastal regions", doi="https://doi.org/10.1/x", year="2021")
    e = _art("e.pdf", "Glacier retreat and greenhouse gas emissions in the Alps", year="2019")
    f = _art("f.pdf", "Glacier retreat and greenhouse-gas emissions in the Alps.", year="")
    g = _art("g.pdf", "Glacier retreat and greenhouse gas emissions in the Andes", year="2023")  # outro ano
    h = _art("h.pdf", "Medieval chronicles of the Portuguese crown")
    groups = find_duplicates([a, b, c, d, e, f, g, h])
    as_names = sorted(sorted(x.path.name for x in grp) for grp in groups)
    assert as_names == [["a (1).pdf", "a.pdf"], ["c.pdf", "d.pdf"], ["e.pdf", "f.pdf"]]
    assert a.duplicate_reason == "file" and c.duplicate_reason == "doi" and e.duplicate_reason == "title"
    assert a.duplicates == [b] and not g.duplicates and not h.duplicates


def test_duplicates_found_in_real_folder(pdf_folder: Path):
    sub = pdf_folder / "copias"
    sub.mkdir()
    shutil.copy(pdf_folder / "clima_0.pdf", sub / "clima_0 - copia.pdf")
    make_pdf(sub / "preprint.pdf", "Medieval chronicles of the Portuguese crown", "historia", seed=99)
    articles, _ = analyse_folder(pdf_folder, online=False)
    dup = {a.path.name: a.duplicate_reason for a in articles if a.duplicates}
    assert dup == {"clima_0.pdf": "file", "clima_0 - copia.pdf": "file",
                   "historia_0.pdf": "title", "preprint.pdf": "title"}


# ------------------------------------------------------------------ atualizações
def test_version_comparison():
    assert updater.parse_version("organizador-v0.10.2") == (0, 10, 2)
    assert updater.is_newer("0.10.0", "0.9.9")
    assert updater.is_newer("organizador-v1.0", "0.8.0")
    assert not updater.is_newer("0.8", "0.8.0")
    assert not updater.is_newer("", "0.8.0")


class _Response:
    def __init__(self, status=200, data=None, content=b""):
        self.status_code, self._data, self.content = status, data, content
        self.headers = {"Content-Length": str(len(content))}

    def json(self):
        return self._data

    def iter_content(self, n):
        for i in range(0, len(self.content), n):
            yield self.content[i:i + n]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _Session:
    def __init__(self, response):
        self.response = response
        self.urls = []

    def get(self, url, **kw):
        self.urls.append(url)
        return self.response


def _release(tag, content=b"", digest=True, name=None):
    return {"tag_name": tag, "body": "Novidades da versão", "html_url": f"https://example.org/{tag}",
            "assets": [{"name": name or f"PaperGrove-Setup-{tag.split('v')[-1]}.exe",
                        "browser_download_url": f"https://example.org/{tag}.exe", "size": len(content),
                        "digest": "sha256:" + hashlib.sha256(content).hexdigest() if digest else None}]}


@pytest.fixture
def on_windows(monkeypatch):
    """As publicações destes testes só têm o instalador do Windows."""
    monkeypatch.setattr(updater.linux, "is_linux", lambda: False)


def test_check_for_update_picks_newest_app_release(on_windows):
    releases = [_release("tema-sobrio-v9.0"), _release("organizador-v0.9.0"), _release("organizador-v0.8.5"),
                _release("organizador-v0.1.0")]
    info = updater.check_for_update("0.8.0", url="x", session=_Session(_Response(data=releases)))
    assert info is not None and info.version == "0.9.0" and info.notes == "Novidades da versão"
    assert updater.check_for_update("0.9.0", url="x", session=_Session(_Response(data=releases))) is None
    # Repositório privado ou sem versões publicadas: não é um erro.
    assert updater.check_for_update("0.8.0", url="x", session=_Session(_Response(status=404))) is None
    with pytest.raises(updater.UpdateError):
        updater.check_for_update("0.8.0", url="x", session=_Session(_Response(status=500)))


def test_download_verifies_checksum(on_windows, tmp_path: Path):
    content = b"MZ" + os.urandom(200_000)
    info = updater.release_to_info(_release("organizador-v0.9.0", content))
    seen = []
    path = updater.download(info, tmp_path, lambda d, t: seen.append((d, t)),
                            session=_Session(_Response(content=content)))
    assert path.read_bytes() == content and seen[-1] == (len(content), len(content))

    bad = updater.release_to_info(_release("organizador-v0.9.0", content))
    with pytest.raises(updater.UpdateError):
        updater.download(bad, tmp_path / "x", session=_Session(_Response(content=content[:-1] + b"!")))
    assert not list((tmp_path / "x").glob("*"))  # nada deixado para trás


def test_installer_arguments_keep_install_mode(monkeypatch):
    monkeypatch.setenv("ProgramFiles", r"C:\Program Files")
    args = updater.installer_arguments(Path(r"C:\Program Files\PaperGrove"))
    assert "/SILENT" in args and "/RELAUNCH=1" in args and "/ALLUSERS" in args
    args = updater.installer_arguments(Path(r"C:\Users\ana\AppData\Local\Programs\PaperGrove"))
    assert "/CURRENTUSER" in args


# ------------------------------------------------------------------ duplicados (0.12.0)
def test_versions_keeper_and_ris_without_extra_copies(tmp_path: Path):
    from organizador.duplicates import is_extra_copy, keeper, skip_extra_copies

    pre = _art("arxiv.pdf", "Ocean warming and sea level rise in coastal regions", year="2019")
    pub = _art("journal.pdf", "Ocean warming and sea level rise in coastal regions", year="2020")
    far = _art("old.pdf", "Ocean warming and sea level rise in coastal regions", year="2010")  # longe demais
    a = _art("a.pdf", "Medieval chronicles of the Portuguese crown", key="K")
    b = _art("copias/a (1).pdf", "Medieval chronicles of the Portuguese crown", key="K")
    b.note = "a minha nota está nesta cópia"
    groups = find_duplicates([pre, pub, far, a, b])
    assert sorted(sorted(x.path.name for x in g) for g in groups) == [["a (1).pdf", "a.pdf"],
                                                                       ["arxiv.pdf", "journal.pdf"]]
    assert pre.duplicate_reason == "version" and not far.duplicates
    assert keeper([a, b]) is b  # a cópia com a nota
    assert is_extra_copy(a) and not is_extra_copy(b)
    assert not is_extra_copy(pre) and not is_extra_copy(pub)  # versões: as duas ficam
    assert skip_extra_copies([pre, pub, a, b]) == [pre, pub, b]
    assert skip_extra_copies([a]) == [a]  # sem a cópia a manter na lista, exporta-se a que há
    ris = articles_to_ris([a, b])
    assert ris.count("ER  - ") == 1 and "a minha nota" in ris
    assert articles_to_ris([a, b], skip_duplicates=False).count("ER  - ") == 2


def test_move_extra_copies_and_reanalyse(pdf_folder: Path):
    from organizador.duplicates import DUPLICATES_FOLDER, move_to_duplicates

    sub = pdf_folder / "copias"
    sub.mkdir()
    shutil.copy(pdf_folder / "clima_0.pdf", sub / "clima_0.pdf")
    articles, _ = analyse_folder(pdf_folder, online=False)
    extra = [a for a in articles if a.duplicates and a.path.parent == sub]
    moved = move_to_duplicates(extra, pdf_folder)
    assert moved == [(sub / "clima_0.pdf", pdf_folder / DUPLICATES_FOLDER / "copias" / "clima_0.pdf")]
    assert (pdf_folder / DUPLICATES_FOLDER / "copias" / "clima_0.pdf").exists()
    # A subpasta «_Duplicados» é ignorada na análise seguinte.
    articles, _ = analyse_folder(pdf_folder, online=False)
    assert not any(a.duplicates for a in articles)
    assert len(articles) == 13
    # Um segundo ficheiro com o mesmo nome não substitui o primeiro.
    shutil.copy(pdf_folder / "clima_0.pdf", sub / "clima_0.pdf")
    again = [a for a in analyse_folder(pdf_folder, online=False)[0] if a.path.parent == sub]
    [(_, dst)] = move_to_duplicates(again, pdf_folder)
    assert dst.name == "clima_0 (2).pdf"


def test_duplicates_dialog_moves_and_window_reanalyses(pdf_folder: Path, monkeypatch):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from organizador.gui.main_window import MainWindow

    sub = pdf_folder / "copias"
    sub.mkdir()
    shutil.copy(pdf_folder / "ml_0.pdf", sub / "ml_0 - copia.pdf")
    win = MainWindow()
    win.folder = pdf_folder
    win._on_finished(*analyse_folder(pdf_folder, online=False))
    dlg = win.show_duplicates(modal=False)
    assert dlg.move_all_btn.isEnabled() and len(dlg.extra) == 1
    keep_col = [dlg.tree.topLevelItem(0).child(i).text(5) for i in range(2)]
    assert sorted(keep_col) == ["", "✓"]
    started = []
    monkeypatch.setattr(win, "start_analysis", lambda: started.append(True))
    moved = dlg.move_all_extra(confirm=False)
    assert len(moved) == 1 and not moved[0][0].exists()
    app.processEvents()
    assert started  # a pasta é reanalisada
    win.close()
