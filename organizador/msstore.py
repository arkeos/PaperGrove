"""Edição da Microsoft Store (pacote MSIX, ver packaging/msix/).

A aplicação é a mesma; muda só o que o Windows trata de outra forma num pacote:

- as atualizações vêm da Store, por isso a procura no GitHub fica desligada;
- não há instalador que escolha o idioma: na primeira vez usa-se o do Windows;
- o que um pacote escreve em ``%LOCALAPPDATA%`` é apagado ao desinstalar. As notas e correções são
  trabalho do investigador, por isso ficam em ``%USERPROFILE%\\PaperGrove\\data``. Quem já usava a
  versão do instalador leva uma cópia dos seus dados na primeira vez.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Iterable

_NO_PACKAGE = 15700  # APPMODEL_ERROR_NO_PACKAGE


@lru_cache(maxsize=1)
def is_store_app() -> bool:
    """A aplicação está a correr a partir de um pacote MSIX?"""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        length = ctypes.c_uint32(0)
        return ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(length), None) != _NO_PACKAGE
    except (AttributeError, OSError):
        return False


def data_dir(previous: Path, home: Path | None = None) -> Path:
    """Pasta de dados da edição da Store, criada a partir de ``previous`` se ainda não existir."""
    target = (home or Path.home()) / "PaperGrove" / "data"
    if target.is_dir() or not previous.is_dir():
        return target
    tmp = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        # Copia para o lado e só depois muda o nome: uma cópia interrompida não passa por completa.
        tmp = Path(tempfile.mkdtemp(prefix="data-", dir=target.parent))
        shutil.copytree(previous, tmp, dirs_exist_ok=True)
        os.rename(tmp, target)
    except OSError:
        if tmp is not None:
            shutil.rmtree(tmp, ignore_errors=True)
        if not target.is_dir():
            return previous  # sem cópia, continua com os dados antigos e tenta de novo na próxima vez
    return target


def first_language(preferred: Iterable[str], available: Iterable[str]) -> str:
    """Primeiro idioma do Windows que a aplicação tem («fr-CA» → «fr»); sem nenhum, inglês."""
    known = set(available)
    for name in preferred:
        code = name.replace("_", "-").split("-")[0].lower()
        if code in known:
            return code
    return "en"
