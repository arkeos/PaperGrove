"""Dados guardados neste computador entre sessões.

- ``edicoes.json``: metadados corrigidos à mão (sobrepõem-se aos do PDF e do CrossRef);
- ``ocr/<chave>.json``: texto obtido por OCR (o OCR é lento, só se faz uma vez por PDF).

Cada PDF é identificado por uma impressão digital do conteúdo (tamanho + início + fim
do ficheiro), não pelo caminho: as edições continuam válidas se o PDF for renomeado
ou mudado de pasta.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from dataclasses import asdict, fields
from datetime import datetime
from pathlib import Path

from .models import Metadata

_CHUNK = 1 << 20  # 1 MiB


def file_key(path: Path) -> str:
    """Impressão digital estável de um ficheiro (rápida mesmo para PDFs grandes)."""
    h = hashlib.sha1()
    size = path.stat().st_size
    h.update(str(size).encode())
    with open(path, "rb") as f:
        h.update(f.read(_CHUNK))
        if size > 2 * _CHUNK:
            f.seek(-_CHUNK, os.SEEK_END)
            h.update(f.read(_CHUNK))
        elif size > _CHUNK:
            h.update(f.read())
    return h.hexdigest()


def metadata_from_dict(data: dict) -> Metadata:
    known = {f.name for f in fields(Metadata)}
    return Metadata(**{k: v for k, v in data.items() if k in known})


def _write_json_atomic(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)  # nunca deixa um ficheiro meio escrito


class LocalStore:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.edits_file = self.folder / "edicoes.json"
        self._lock = threading.Lock()
        self._edits: dict[str, dict] = {}
        try:
            self._edits = json.loads(self.edits_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self._edits = {}

    # ------------------------------------------------------------ edições manuais
    def get_edit(self, key: str) -> Metadata | None:
        entry = self._edits.get(key)
        if not entry:
            return None
        meta = metadata_from_dict(entry.get("metadata", {}))
        meta.source = "manual"
        return meta

    def save_edit(self, key: str, metadata: Metadata, path: Path | None = None) -> bool:
        """Guarda as correções. Devolve False se não for possível escrever no disco."""
        with self._lock:
            self._edits[key] = {
                "ficheiro": str(path) if path else "",
                "guardado": datetime.now().isoformat(timespec="seconds"),
                "metadata": asdict(metadata),
            }
            return self._flush()

    def remove_edit(self, key: str) -> bool:
        with self._lock:
            if self._edits.pop(key, None) is None:
                return True
            return self._flush()

    def edit_count(self) -> int:
        return len(self._edits)

    def _flush(self) -> bool:
        try:
            _write_json_atomic(self.edits_file, self._edits)
            return True
        except OSError:
            return False

    # ------------------------------------------------------------ cache de OCR
    def _ocr_file(self, key: str, language: str) -> Path:
        return self.folder / "ocr" / f"{key}.{language.replace('+', '-')}.json"

    def get_ocr(self, key: str, language: str) -> dict | None:
        try:
            return json.loads(self._ocr_file(key, language).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def save_ocr(self, key: str, language: str, data: dict) -> None:
        try:
            _write_json_atomic(self._ocr_file(key, language), data)
        except OSError:
            pass
