"""Arranque da aplicação gráfica."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QSettings, QTranslator
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from .. import APP_NAME, __version__
from ..i18n import DEFAULT, language, set_language, tr
from .main_window import MainWindow
from .style import STYLESHEET

ICON = Path(__file__).resolve().parent.parent / "assets" / "icon.png"


def _set_windows_app_id() -> None:
    """Faz a barra de tarefas do Windows usar o ícone da aplicação (e não o do Python)."""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("OrganizadorArtigos.App")
        except Exception:
            pass


def _install_qt_translations(app: QApplication, lang: str) -> None:
    """Botões e diálogos do próprio Qt (Sim/Não, Cancelar, escolher pasta) no idioma da app."""
    path = QLibraryInfo.path(QLibraryInfo.TranslationsPath)
    translator = QTranslator(app)
    # O Qt só traz português do Brasil; nos botões padrão (Sim, Não, Cancelar) é igual.
    names = ["qtbase_pt_PT", "qtbase_pt", "qtbase_pt_BR"] if lang == "pt" else [f"qtbase_{lang}"]
    if any(translator.load(name, path) for name in names):
        app.installTranslator(translator)
        app._qt_translator = translator  # manter a referência


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv if argv is None else argv
    _set_windows_app_id()
    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName("OrganizadorArtigos")
    if ICON.exists():
        app.setWindowIcon(QIcon(str(ICON)))
    lang = QSettings("OrganizadorArtigos", "OrganizadorArtigos").value("language", DEFAULT)
    set_language(lang)
    _install_qt_translations(app, language())
    app.setApplicationDisplayName(tr(APP_NAME))
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)
    window = MainWindow()
    window.show()
    # «Organizar com o Organizador de Artigos» no menu de contexto das pastas passa a pasta aqui.
    folders = [Path(a) for a in argv[1:] if not a.startswith("-") and Path(a).is_dir()]
    if folders:
        window.open_folder(folders[0])
    return app.exec()
