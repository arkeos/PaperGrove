"""Procura e instala versões novas (ver organizador/updater.py)."""

from __future__ import annotations

import os
import sys
import tempfile
import threading
from datetime import datetime, timedelta
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QSettings, QTimer, QUrl, Qt, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QMessageBox, QProgressDialog, QPushButton

from .. import APP_NAME, __version__
from .. import msstore, updater
from ..i18n import tr


def can_self_install() -> bool:
    """Só a app instalada (Windows, PyInstaller) pode correr o instalador novo."""
    return sys.platform == "win32" and getattr(sys, "frozen", False) and not msstore.is_store_app()


def auto_check_allowed() -> bool:
    if msstore.is_store_app():  # as atualizações vêm da Microsoft Store
        return False
    # Em desenvolvimento e nos testes não se vai à rede, a não ser que se peça explicitamente.
    return getattr(sys, "frozen", False) or bool(os.environ.get("ORGANIZADOR_UPDATE_URL"))


class UpdateController(QObject):
    """Verificação em segundo plano + diálogo «Há uma versão nova»."""

    _checked = Signal(object, str, bool)  # UpdateInfo | None, erro, manual

    def __init__(self, window, settings: QSettings):
        super().__init__(window)
        self.window = window
        self.settings = settings
        self.available: updater.UpdateInfo | None = None
        self._busy = False
        self._checked.connect(self._on_checked, Qt.QueuedConnection)
        self.status_btn = QPushButton()
        self.status_btn.setObjectName("primary")
        self.status_btn.hide()
        self.status_btn.clicked.connect(lambda: self.offer(manual=True))
        window.statusBar().addPermanentWidget(self.status_btn)

    # ------------------------------------------------------------ definições
    @property
    def automatic(self) -> bool:
        return self.settings.value("updates/auto", True, type=bool)

    def set_automatic(self, on: bool) -> None:
        self.settings.setValue("updates/auto", bool(on))

    def _due(self) -> bool:
        last = self.settings.value("updates/last_check", "")
        try:
            return datetime.now() - datetime.fromisoformat(last) > timedelta(hours=updater.CHECK_INTERVAL_HOURS)
        except (TypeError, ValueError):
            return True

    # ------------------------------------------------------------ verificação
    def check_on_startup(self, delay_ms: int = 4000) -> bool:
        if not (self.automatic and auto_check_allowed() and self._due()):
            return False
        QTimer.singleShot(delay_ms, lambda: self.check(manual=False))
        return True

    def check(self, manual: bool = True) -> None:
        if self._busy:
            return
        self._busy = True
        if manual:
            self.window.statusBar().showMessage(tr("A procurar atualizações…"))

        def work():
            try:
                info, error = updater.check_for_update(__version__), ""
            except updater.UpdateError as exc:
                info, error = None, str(exc)
            self._checked.emit(info, error, manual)

        threading.Thread(target=work, daemon=True).start()

    def _on_checked(self, info, error: str, manual: bool) -> None:
        self._busy = False
        if not error:
            self.settings.setValue("updates/last_check", datetime.now().isoformat(timespec="seconds"))
        if manual:
            self.window.statusBar().clearMessage()
        self.available = info
        if info is not None:
            self.status_btn.setText(tr("⬆  Nova versão {v}", v=info.version))
            self.status_btn.show()
            skipped = self.settings.value("updates/skip", "")
            if manual or skipped != info.version:
                self.offer(manual)
        elif manual:
            if error:
                QMessageBox.warning(self.window, tr(APP_NAME),
                                    tr("Não foi possível procurar atualizações:\n{error}", error=error))
            else:
                QMessageBox.information(self.window, tr(APP_NAME),
                                        tr("Está a usar a versão mais recente ({v}).", v=__version__))

    # ------------------------------------------------------------ instalação
    def offer(self, manual: bool = False) -> None:
        info = self.available
        if info is None:
            return
        box = QMessageBox(self.window)
        box.setWindowTitle(tr(APP_NAME))
        box.setIcon(QMessageBox.Information)
        box.setText(tr("<b>Está disponível a versão {new}</b> (tem a {old}).", new=info.version, old=__version__))
        if info.notes:
            notes = info.notes if len(info.notes) < 1500 else info.notes[:1500] + "…"
            box.setInformativeText(tr("Novidades:") + "\n" + notes)
        install = box.addButton(tr("Instalar agora") if can_self_install() else tr("Abrir página de transferência"),
                                QMessageBox.AcceptRole)
        box.addButton(tr("Mais tarde"), QMessageBox.RejectRole)
        skip = None if manual else box.addButton(tr("Ignorar esta versão"), QMessageBox.DestructiveRole)
        box.setDefaultButton(install)
        box.exec()
        clicked = box.clickedButton()
        if clicked is install:
            self.install()
        elif skip is not None and clicked is skip:
            self.settings.setValue("updates/skip", info.version)
            self.status_btn.hide()

    def install(self) -> bool:
        info = self.available
        if info is None:
            return False
        if not can_self_install():
            QDesktopServices.openUrl(QUrl(info.page_url or info.download_url))
            return False
        dlg = QProgressDialog(tr("A descarregar a versão {v}…", v=info.version), tr("Cancelar"), 0, 100, self.window)
        dlg.setWindowTitle(tr(APP_NAME))
        dlg.setWindowModality(Qt.WindowModal)
        dlg.setMinimumDuration(0)

        def step(done: int, total: int) -> bool:
            if total:
                dlg.setValue(int(done * 100 / total))
            QApplication.processEvents()
            return not dlg.wasCanceled()

        try:
            path = updater.download(info, Path(tempfile.gettempdir()) / "PaperGrove-update", step)
        except updater.UpdateError as exc:
            dlg.close()
            if str(exc) != "cancelled":
                QMessageBox.warning(self.window, tr(APP_NAME),
                                    tr("Não foi possível descarregar a atualização:\n{error}", error=exc))
            return False
        dlg.close()
        app_dir = Path(sys.executable).resolve().parent
        if not QProcess.startDetached(str(path), updater.installer_arguments(app_dir)):
            QMessageBox.warning(self.window, tr(APP_NAME), tr("Não foi possível iniciar o instalador:\n{file}", file=path))
            return False
        # O instalador fecha esta janela (CloseApplications) e volta a abrir a app no fim.
        QApplication.quit()
        return True
