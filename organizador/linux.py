"""O que é próprio da edição para Linux (pacote .deb, ver packaging/linux/)."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Iterable

# Nome do ficheiro .desktop: é por ele que o Ubuntu associa a janela ao ícone da aplicação.
DESKTOP_ID = "papergrove"


def is_linux() -> bool:
    return sys.platform.startswith("linux")


def data_dir(name: str) -> Path:
    """Pasta das notas, correções e etiquetas.

    Fica em ``~/.local/share`` e não em ``~/.cache``, que os programas de limpeza apagam. Até à
    0.23.1 quem corria o código-fonte no Linux tinha os dados em ``~/.cache``: continuam a ser usados.
    """
    # A especificação XDG manda ignorar caminhos relativos.
    def base(variable: str, default: Path) -> Path:
        value = os.environ.get(variable, "")
        return Path(value) if os.path.isabs(value) else default

    target = base("XDG_DATA_HOME", Path.home() / ".local" / "share") / name
    previous = base("XDG_CACHE_HOME", Path.home() / ".cache") / name
    return previous if previous.is_dir() and not target.is_dir() else target


def restore_library_path(env=os.environ) -> None:
    """Repõe o LD_LIBRARY_PATH do utilizador antes de abrir outros programas.

    O PyInstaller aponta-o para as bibliotecas da aplicação; o leitor de PDF e o navegador,
    abertos a partir daqui, herdavam-no e podiam não arrancar.
    """
    if not (is_linux() and getattr(sys, "frozen", False)):
        return
    original = env.pop("LD_LIBRARY_PATH_ORIG", None)
    if original:
        env["LD_LIBRARY_PATH"] = original
    else:
        env.pop("LD_LIBRARY_PATH", None)


def first_language(preferred: Iterable[str], available: Iterable[str]) -> str:
    """Primeiro idioma do sistema que a aplicação tem («fr-CA» → «fr»); sem nenhum, inglês."""
    known = set(available)
    for name in preferred:
        code = name.replace("_", "-").split("-")[0].lower()
        if code in known:
            return code
    return "en"
