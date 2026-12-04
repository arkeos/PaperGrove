# -*- mode: python ; coding: utf-8 -*-
# Gera dist/OrganizadorArtigos/ (modo "onedir": arranque rápido, ideal para o instalador).
# Uso (a partir da pasta pdf-organizer):  pyinstaller packaging/organizador.spec --noconfirm

from pathlib import Path

ROOT = Path(SPECPATH).parent

# Módulos Qt grandes que a aplicação não usa.
EXCLUDES = [
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.Qt3DCore", "PySide6.QtQuick", "PySide6.QtQml", "PySide6.QtMultimedia",
    "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "tkinter", "matplotlib", "pandas", "IPython", "pytest",
]

a = Analysis(
    [str(ROOT / "run.py")],
    pathex=[str(ROOT)],
    hiddenimports=["sklearn.utils._typedefs", "sklearn.utils._heap", "sklearn.utils._sorting",
                   "sklearn.utils._vector_sentinel", "sklearn.neighbors._partition_nodes"],
    excludes=EXCLUDES,
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="OrganizadorArtigos",
    console=False,
    icon=str(ROOT / "packaging" / "icon.ico") if (ROOT / "packaging" / "icon.ico").exists() else None,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="OrganizadorArtigos", upx=False)
