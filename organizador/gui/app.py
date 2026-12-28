"""Arranque da aplicação gráfica."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QLocale, QSettings, Qt, QTranslator
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from .. import APP_NAME, DATA_ID, __version__, msstore
from ..i18n import DEFAULT, LANGUAGES, is_rtl, language, set_language, tr
from .main_window import MainWindow
from .style import stylesheet

ICON = Path(__file__).resolve().parent.parent / "assets" / "icon.png"


def _set_windows_app_id() -> None:
    """Faz a barra de tarefas do Windows usar o ícone da aplicação (e não o do Python)."""
    if sys.platform == "win32" and not msstore.is_store_app():  # o pacote da Store já tem o seu
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PaperGrove.App")
        except Exception:
            pass


def _install_qt_translations(app: QApplication, lang: str) -> None:
    """Botões e diálogos do próprio Qt (Sim/Não, Cancelar, escolher pasta) no idioma da app."""
    path = QLibraryInfo.path(QLibraryInfo.TranslationsPath)
    translator = QTranslator(app)
    # O Qt só traz português do Brasil; nos botões padrão (Sim, Não, Cancelar) é igual.
    names = {"pt": ["qtbase_pt_PT", "qtbase_pt", "qtbase_pt_BR"], "zh": ["qtbase_zh_CN"]}.get(lang, [f"qtbase_{lang}"])
    if any(translator.load(name, path) for name in names):
        app.installTranslator(translator)
        app._qt_translator = translator  # manter a referência


def _initial_language() -> str:
    saved = QSettings(DATA_ID, DATA_ID).value("language")
    if saved:
        return saved
    if msstore.is_store_app():  # no instalador, é ele que grava o idioma escolhido
        return msstore.first_language(QLocale.system().uiLanguages(), LANGUAGES)
    return DEFAULT


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv if argv is None else argv
    _set_windows_app_id()
    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName(DATA_ID)
    if ICON.exists():
        app.setWindowIcon(QIcon(str(ICON)))
    set_language(_initial_language())
    _install_qt_translations(app, language())
    # Em árabe, toda a janela fica espelhada (grupos à direita, pré-visualização à esquerda).
    app.setLayoutDirection(Qt.RightToLeft if is_rtl() else Qt.LeftToRight)
    app.setApplicationDisplayName(tr(APP_NAME))
    if hasattr(app.styleHints(), "setColorScheme"):  # Qt >= 6.8
        # O tema é claro: com o Windows em modo escuro, o Qt misturava-lhe cores escuras.
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setStyle("Fusion")
    app.setStyleSheet(stylesheet(is_rtl()))
    window = MainWindow()
    window.show()
    # «Organizar com o PaperGrove» no menu de contexto das pastas passa a pasta aqui.
    folders = [Path(a) for a in argv[1:] if not a.startswith("-") and Path(a).is_dir()]
    if folders:
        window.open_folder(folders[0])
    return app.exec()
