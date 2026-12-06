"""Arranque da aplicação gráfica."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from .. import APP_NAME, __version__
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


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv if argv is None else argv
    _set_windows_app_id()
    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName("OrganizadorArtigos")
    if ICON.exists():
        app.setWindowIcon(QIcon(str(ICON)))
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)
    window = MainWindow()
    window.show()
    # «Organizar com o Organizador de Artigos» no menu de contexto das pastas passa a pasta aqui.
    folders = [Path(a) for a in argv[1:] if not a.startswith("-") and Path(a).is_dir()]
    if folders:
        window.open_folder(folders[0])
    return app.exec()
