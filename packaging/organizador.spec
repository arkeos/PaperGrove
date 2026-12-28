# -*- mode: python ; coding: utf-8 -*-
# Gera dist/PaperGrove/ (modo "onedir": arranque rápido, ideal para o instalador).
# Uso (a partir da raiz do repositório):
#   python packaging/get_tessdata.py        (ficheiros de idioma do OCR)
#   python packaging/get_model.py           (modelo semântico; o instalador copia-o à parte)
#   pyinstaller packaging/organizador.spec --noconfirm

import re
from pathlib import Path

ROOT = Path(SPECPATH).parent
INIT = (ROOT / "organizador" / "__init__.py").read_text(encoding="utf-8")
VERSION = re.search(r'__version__ = "([^"]+)"', INIT).group(1)
COPYRIGHT = re.search(r'COPYRIGHT = "([^"]+)"', INIT).group(1)

# Módulos Qt grandes que a aplicação não usa.
EXCLUDES = [
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.Qt3DCore", "PySide6.QtQuick", "PySide6.QtQml", "PySide6.QtMultimedia",
    "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "tkinter", "matplotlib", "pandas", "IPython", "pytest", "PIL", "onnx",
]

datas = [(str(ROOT / "organizador" / "assets"), "organizador/assets")]
tessdata = ROOT / "tessdata"
if any(tessdata.glob("*.traineddata")):
    datas.append((str(tessdata), "tessdata"))
else:
    print("AVISO: sem tessdata/ — o executável não terá OCR (python packaging/get_tessdata.py)")

a = Analysis(
    [str(ROOT / "run.py")],
    pathex=[str(ROOT)],
    datas=datas,
    hiddenimports=["rjieba", "sklearn.utils._typedefs", "sklearn.utils._heap", "sklearn.utils._sorting",
                   "sklearn.utils._vector_sentinel", "sklearn.neighbors._partition_nodes"],
    excludes=EXCLUDES,
    noarchive=False,
)
# Conjuntos de dados de exemplo e de teste do scikit-learn: a aplicação não os usa e o Windows App
# Certification Kit assinala os ficheiros comprimidos (.gz) dentro do pacote.
a.datas = [d for d in a.datas
           if not d[0].replace("\\", "/").startswith(("sklearn/datasets/data/", "sklearn/datasets/tests/"))]
pyz = PYZ(a.pure)

# Informação de versão visível em Propriedades › Detalhes do .exe (só no Windows).
version_info = None
try:
    from PyInstaller.utils.win32.versioninfo import (
        FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo)

    nums = tuple(int(n) for n in (VERSION.split(".") + ["0"] * 4)[:4])
    version_info = VSVersionInfo(
        ffi=FixedFileInfo(filevers=nums, prodvers=nums),
        kids=[
            StringFileInfo([StringTable("081604B0", [
                StringStruct("CompanyName", "PaperGrove"),
                StringStruct("FileDescription", "PaperGrove"),
                StringStruct("FileVersion", VERSION),
                StringStruct("InternalName", "PaperGrove"),
                StringStruct("LegalCopyright", f"{COPYRIGHT}. GNU AGPL v3"),
                StringStruct("OriginalFilename", "PaperGrove.exe"),
                StringStruct("ProductName", "PaperGrove"),
                StringStruct("ProductVersion", VERSION),
            ])]),
            VarFileInfo([VarStruct("Translation", [0x0816, 1200])]),
        ],
    )
except ImportError:
    pass

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PaperGrove",
    console=False,
    icon=str(ROOT / "packaging" / "icon.ico"),
    version=version_info,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="PaperGrove", upx=False)
