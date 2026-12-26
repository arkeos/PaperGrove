"""Descarrega um ficheiro para o instalador e só o aceita se o SHA-256 for o esperado."""

from __future__ import annotations

import hashlib
import sys
import urllib.request
from pathlib import Path


def sha256(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(url: str, target: Path, expected: str) -> bool:
    """Devolve False (sem deixar o ficheiro) se o conteúdo não for exatamente o esperado."""
    if target.exists() and sha256(target) == expected:
        print(f"{target.name}: já existe")
        return True
    print(f"A descarregar {target.name} …")
    tmp = target.with_suffix(".part")
    try:
        urllib.request.urlretrieve(url, tmp)
    except OSError as exc:
        tmp.unlink(missing_ok=True)
        print(f"Não foi possível obter {url}: {exc}", file=sys.stderr)
        return False
    found = sha256(tmp)
    if found != expected:
        tmp.unlink()
        print(f"{target.name}: SHA-256 inesperado\n  esperado: {expected}\n  obtido:   {found}", file=sys.stderr)
        return False
    tmp.replace(target)
    return True
