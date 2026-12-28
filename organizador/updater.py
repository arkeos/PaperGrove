"""Atualizações automáticas a partir das versões publicadas no GitHub (Releases).

O fluxo é: perguntar ao GitHub qual a versão mais recente → se for mais nova do que a instalada,
descarregar o instalador (``PaperGrove-Setup-x.y.z.exe``) para uma pasta temporária,
confirmar o tamanho e o SHA-256 quando o GitHub os indica, e correr o instalador em modo silencioso.

O endereço pode ser mudado com a variável de ambiente ``ORGANIZADOR_UPDATE_URL`` (útil para testes
ou para publicar as versões noutro sítio). O formato esperado é o da API do GitHub:
``{"tag_name": "v0.8.0", "body": "...", "html_url": "...", "assets": [{"name", "browser_download_url",
"size", "digest"}]}``.
"""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import requests

from . import __version__, linux

# Até à 0.21.0 era «organizador-de-artigos»: o GitHub reencaminha esse endereço para as versões já
# instaladas, desde que não se crie outro repositório com o nome antigo.
REPOSITORY = "arkeos/PaperGrove"
# Só contam as versões com etiqueta «organizador-v…» (pode haver outras publicações no repositório).
DEFAULT_URL = f"https://api.github.com/repos/{REPOSITORY}/releases?per_page=30"
# Mantém o nome antigo: é o que as versões já instaladas procuram.
TAG_PREFIX = "organizador-v"
CHECK_INTERVAL_HOURS = 24


class UpdateError(Exception):
    pass


@dataclass
class UpdateInfo:
    version: str
    notes: str
    download_url: str
    page_url: str
    size: int = 0
    sha256: str = ""
    asset_name: str = ""


def update_url() -> str:
    return os.environ.get("ORGANIZADOR_UPDATE_URL") or DEFAULT_URL


def parse_version(text: str) -> tuple[int, ...]:
    """«organizador-v0.10.2» → (0, 10, 2). Texto sem versão → ()."""
    m = re.search(r"(\d+(?:\.\d+)*)", text or "")
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def is_newer(candidate: str, current: str = __version__) -> bool:
    a, b = parse_version(candidate), parse_version(current)
    if not a:
        return False
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


def is_installer(name: str) -> bool:
    """É o ficheiro para este sistema? (``PaperGrove-Setup-x.y.z.exe`` ou ``papergrove_x.y.z_amd64.deb``)"""
    name = name.lower()
    if linux.is_linux():
        return name.startswith("papergrove") and name.endswith(".deb")
    return name.endswith(".exe") and "setup" in name


def release_to_info(data: dict) -> UpdateInfo | None:
    """Converte a resposta do GitHub; None se não houver instalador para este sistema."""
    if not isinstance(data, dict) or data.get("draft") or data.get("prerelease"):
        return None
    version = ".".join(map(str, parse_version(data.get("tag_name") or data.get("name") or "")))
    for asset in data.get("assets") or []:
        name = asset.get("name", "")
        if is_installer(name):
            digest = asset.get("digest") or ""
            return UpdateInfo(
                version=version,
                notes=(data.get("body") or "").strip(),
                download_url=asset.get("browser_download_url", ""),
                page_url=data.get("html_url", ""),
                size=int(asset.get("size") or 0),
                sha256=digest.split(":", 1)[1].lower() if digest.startswith("sha256:") else "",
                asset_name=name,
            )
    return None


def check_for_update(current: str = __version__, url: str | None = None, timeout: float = 10,
                     session: requests.Session | None = None) -> UpdateInfo | None:
    """Devolve a versão nova disponível, ou None se a instalada já for a mais recente.

    Lança UpdateError se não for possível consultar o servidor.
    """
    http = session or requests
    try:
        r = http.get(url or update_url(), timeout=timeout,
                     headers={"Accept": "application/vnd.github+json",
                              "User-Agent": f"PaperGrove/{__version__}"})
    except requests.RequestException as exc:
        raise UpdateError(str(exc)) from exc
    if r.status_code == 404:
        return None  # ainda não há versões publicadas (ou o repositório é privado)
    if r.status_code != 200:
        raise UpdateError(f"HTTP {r.status_code}")
    try:
        data = r.json()
    except ValueError as exc:
        raise UpdateError(str(exc)) from exc
    releases = data if isinstance(data, list) else [data]
    best: UpdateInfo | None = None
    for rel in releases:
        tag = (rel or {}).get("tag_name", "") if isinstance(rel, dict) else ""
        if isinstance(data, list) and not tag.startswith(TAG_PREFIX):
            continue
        info = release_to_info(rel)
        if info and is_newer(info.version, current) and (best is None or is_newer(info.version, best.version)):
            best = info
    return best


def download(info: UpdateInfo, folder: Path, progress: Callable[[int, int], bool | None] | None = None,
             session: requests.Session | None = None, timeout: float = 30) -> Path:
    """Descarrega o instalador e confirma-o. ``progress`` devolve False para cancelar."""
    http = session or requests
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (info.asset_name or f"PaperGrove-Setup-{info.version}.exe")
    partial = target.with_suffix(".part")
    digest = hashlib.sha256()
    done = 0
    try:
        with http.get(info.download_url, stream=True, timeout=timeout,
                      headers={"User-Agent": f"PaperGrove/{__version__}"}) as r:
            if r.status_code != 200:
                raise UpdateError(f"HTTP {r.status_code}")
            total = info.size or int(r.headers.get("Content-Length") or 0)
            with open(partial, "wb") as f:
                for chunk in r.iter_content(1 << 16):
                    f.write(chunk)
                    digest.update(chunk)
                    done += len(chunk)
                    if progress and progress(done, total) is False:
                        raise UpdateError("cancelled")
    except (requests.RequestException, OSError) as exc:  # sem rede, disco cheio…
        partial.unlink(missing_ok=True)
        raise UpdateError(str(exc)) from exc
    except UpdateError:
        partial.unlink(missing_ok=True)
        raise
    if info.size and done != info.size:
        partial.unlink(missing_ok=True)
        raise UpdateError(f"size {done} != {info.size}")
    if info.sha256 and digest.hexdigest() != info.sha256:
        partial.unlink(missing_ok=True)
        raise UpdateError("sha256")
    os.replace(partial, target)
    return target


def installer_arguments(app_dir: Path | None = None) -> list[str]:
    """Instalação silenciosa: fecha a app aberta e volta a abri-la no fim (ver installer.iss).

    Mantém o modo da instalação anterior: para todos os utilizadores (Program Files, pede
    autorização de administrador) ou só para o utilizador atual.
    """
    args = ["/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", "/RELAUNCH=1"]
    if app_dir is not None:
        roots = [os.environ.get(v, "") for v in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432")]
        here = str(app_dir).lower()
        all_users = any(r and here.startswith(r.lower().rstrip("\\") + "\\") for r in roots)
        args.append("/ALLUSERS" if all_users else "/CURRENTUSER")
    return args
