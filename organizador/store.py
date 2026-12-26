"""Dados guardados neste computador entre sessões.

- ``edicoes.json``: metadados corrigidos à mão (sobrepõem-se aos do PDF e do CrossRef);
- ``grupos.json``: nomes dados à mão aos grupos temáticos;
- ``movidos.json``: artigos mudados de grupo à mão;
- ``notas.json``: notas pessoais sobre cada artigo;
- ``etiquetas.json``: etiquetas que o investigador dá a cada artigo;
- ``ocr/<chave>.json``: texto obtido por OCR (o OCR é lento, só se faz uma vez por PDF).

Cada PDF é identificado por uma impressão digital do conteúdo (tamanho + início + fim
do ficheiro), não pelo caminho: as edições continuam válidas se o PDF for renomeado
ou mudado de pasta.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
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


def _read_json(path: Path, default):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, type(default)) else default
    except (OSError, ValueError):
        return default


def _set_aside(path: Path) -> bool:
    """Guarda um ficheiro ilegível com outro nome, para a próxima gravação não o apagar."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    try:
        os.replace(path, path.with_name(f"{path.stem}.ilegivel-{stamp}{path.suffix}"))
        return True
    except OSError:
        return False


def clean_tags(tags) -> list[str]:
    """Etiquetas sem espaços a mais, sem «#» inicial e sem repetições (ignorando maiúsculas)."""
    out: list[str] = []
    seen: set[str] = set()
    for t in tags:
        t = " ".join(str(t).split()).lstrip("#").strip(" ,;")
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out


def parse_tags(text: str) -> list[str]:
    """«método; revisão, cap. 2» -> ["método", "revisão", "cap. 2"]."""
    return clean_tags(re.split(r"[;,]", text or ""))


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


# Um grupo renomeado é reconhecido numa nova análise se partilhar pelo menos
# metade dos artigos (os grupos mudam um pouco quando se juntam PDFs à pasta).
GROUP_MATCH_THRESHOLD = 0.5


def _write_json_atomic(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=1))
        f.flush()
        os.fsync(f.fileno())  # senão uma falha de energia pode deixar o ficheiro vazio
    os.replace(tmp, path)  # nunca deixa um ficheiro meio escrito


class LocalStore:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.edits_file = self.folder / "edicoes.json"
        self.groups_file = self.folder / "grupos.json"
        self._lock = threading.Lock()
        self._protected: set[Path] = set()  # ficheiros que não foi possível ler nem pôr de lado
        self._edits: dict[str, dict] = self._load(self.edits_file, {})
        self._groups: list[dict] = self._load(self.groups_file, [])
        self.moves_file = self.folder / "movidos.json"
        self._moves: dict[str, dict] = self._load(self.moves_file, {})
        self.notes_file = self.folder / "notas.json"
        self._notes: dict[str, dict] = self._load(self.notes_file, {})
        self.tags_file = self.folder / "etiquetas.json"
        self._tags: dict[str, dict] = self._load(self.tags_file, {})

    def _load(self, path: Path, default):
        """Lê um ficheiro do investigador. Se não se conseguir ler, nunca se escreve por cima dele."""
        for attempt in range(4):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, type(default)):
                    return data
                break
            except FileNotFoundError:
                return default
            except OSError:  # ocupado por momentos (antivírus, sincronização)
                if attempt < 3:
                    time.sleep(0.15)
            except ValueError:
                break
        if not _set_aside(path):
            self._protected.add(path)
        return default

    def _write(self, path: Path, data) -> None:
        if path in self._protected:
            raise OSError(f"{path} não foi lido: não se escreve por cima")
        _write_json_atomic(path, data)

    # ------------------------------------------------------------ edições manuais
    def get_edit(self, key: str) -> Metadata | None:
        entry = self._edits.get(key)
        if not entry:
            return None
        meta = metadata_from_dict(entry.get("metadata", {}))
        if meta.source != "revisto":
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
            self._write(self.edits_file, self._edits)
            return True
        except OSError:
            return False

    # ------------------------------------------------------------ nomes dos grupos
    def _find_group(self, members: set[str]) -> int:
        best, best_i = 0.0, -1
        for i, g in enumerate(self._groups):
            score = jaccard(members, set(g.get("membros", [])))
            if score > best:
                best, best_i = score, i
        return best_i if best >= GROUP_MATCH_THRESHOLD else -1

    def save_group_name(self, members: set[str], name: str) -> bool:
        """Guarda (ou, com ``name`` vazio, apaga) o nome dado a um grupo com estes artigos."""
        members = {m for m in members if m}
        if not members:
            return False
        with self._lock:
            i = self._find_group(members)
            if i >= 0:
                self._groups.pop(i)
            if name.strip():
                self._groups.append({"nome": name.strip(), "membros": sorted(members),
                                     "guardado": datetime.now().isoformat(timespec="seconds")})
            try:
                self._write(self.groups_file, self._groups)
                return True
            except OSError:
                return False

    def group_names(self, clusters: list[set[str]]) -> list[str | None]:
        """Para cada grupo (conjunto de chaves), o nome guardado que lhe corresponde.

        Cada nome guardado é atribuído no máximo a um grupo: o que mais se lhe assemelha.
        """
        pairs = []
        for ci, members in enumerate(clusters):
            for gi, g in enumerate(self._groups):
                score = jaccard(members, set(g.get("membros", [])))
                if score >= GROUP_MATCH_THRESHOLD:
                    pairs.append((score, ci, gi))
        result: list[str | None] = [None] * len(clusters)
        used: set[int] = set()
        for _, ci, gi in sorted(pairs, reverse=True):
            if result[ci] is None and gi not in used:
                result[ci] = self._groups[gi]["nome"]
                used.add(gi)
        return result

    # ------------------------------------------------------------ artigos mudados de grupo (0.21.0)
    def moves(self) -> dict[str, set[str]]:
        """Chave do artigo -> chaves dos artigos com que o investigador o quis juntar."""
        return {k: set(e.get("membros", [])) for k, e in self._moves.items() if isinstance(e, dict)}

    def save_moves(self, records: dict[str, list[str] | None]) -> bool:
        """Guarda as mudanças de grupo (``None`` apaga a do artigo). Devolve False se o disco falhar."""
        with self._lock:
            for key, members in records.items():
                if members is None:
                    self._moves.pop(key, None)
                else:
                    self._moves[key] = {"membros": members,
                                        "guardado": datetime.now().isoformat(timespec="seconds")}
            try:
                self._write(self.moves_file, self._moves)
                return True
            except OSError:
                return False

    # ------------------------------------------------------------ notas pessoais
    def get_note(self, key: str) -> str:
        entry = self._notes.get(key)
        return entry.get("nota", "") if isinstance(entry, dict) else ""

    def save_note(self, key: str, text: str, path: Path | None = None) -> bool:
        """Guarda a nota de um artigo (texto vazio apaga-a). Devolve False se o disco falhar."""
        if not key:
            return False
        text = text.strip()
        with self._lock:
            if not text and key not in self._notes:
                return True
            if text:
                self._notes[key] = {"nota": text, "ficheiro": str(path) if path else "",
                                    "guardado": datetime.now().isoformat(timespec="seconds")}
            else:
                self._notes.pop(key, None)
            try:
                self._write(self.notes_file, self._notes)
                return True
            except OSError:
                return False

    def note_count(self) -> int:
        return len(self._notes)

    # ------------------------------------------------------------ etiquetas
    def get_tags(self, key: str) -> list[str]:
        entry = self._tags.get(key)
        tags = entry.get("etiquetas", []) if isinstance(entry, dict) else []
        return [t for t in tags if isinstance(t, str)]

    def save_tags(self, key: str, tags: list[str], path: Path | None = None) -> bool:
        """Guarda as etiquetas de um artigo (lista vazia apaga-as). Devolve False se o disco falhar."""
        if not key:
            return False
        tags = clean_tags(tags)
        with self._lock:
            if not tags and key not in self._tags:
                return True
            if tags:
                self._tags[key] = {"etiquetas": tags, "ficheiro": str(path) if path else "",
                                   "guardado": datetime.now().isoformat(timespec="seconds")}
            else:
                self._tags.pop(key, None)
            try:
                self._write(self.tags_file, self._tags)
                return True
            except OSError:
                return False

    def known_tags(self) -> list[str]:
        """Todas as etiquetas já usadas, das mais às menos frequentes."""
        counts: dict[str, int] = {}
        names: dict[str, str] = {}
        for key in self._tags:
            for t in self.get_tags(key):
                counts[t.lower()] = counts.get(t.lower(), 0) + 1
                names.setdefault(t.lower(), t)
        return [names[k] for k in sorted(counts, key=lambda k: (-counts[k], k))]

    # ------------------------------------------------------------ ficheiros renomeados (0.16.0)
    def update_file_paths(self, moves: dict[str, Path]) -> bool:
        """Atualiza o campo «ficheiro» das correções, notas e etiquetas depois de renomear PDFs.

        ``moves``: chave do artigo -> caminho novo. As chaves (impressão digital do conteúdo)
        não mudam com o nome, por isso nada se perde; isto só mantém os ficheiros JSON legíveis.
        """
        ok = True
        with self._lock:
            for data, target in ((self._edits, self.edits_file), (self._notes, self.notes_file),
                                 (self._tags, self.tags_file)):
                changed = False
                for key, path in moves.items():
                    entry = data.get(key)
                    if isinstance(entry, dict) and entry.get("ficheiro") != str(path):
                        entry["ficheiro"] = str(path)
                        changed = True
                if changed:
                    try:
                        self._write(target, data)
                    except OSError:
                        ok = False
        return ok

    @property
    def renames_file(self) -> Path:
        return self.folder / "renomeacoes.json"

    def save_rename_batch(self, pairs: list[tuple[Path, Path]]) -> bool:
        """Guarda a última renomeação [(antes, depois)], para poder ser desfeita."""
        data = {"feito": datetime.now().isoformat(timespec="seconds"),
                "ficheiros": [[str(a), str(b)] for a, b in pairs]}
        try:
            _write_json_atomic(self.renames_file, data)
            return True
        except OSError:
            return False

    def last_rename_batch(self) -> list[tuple[Path, Path]]:
        data = _read_json(self.renames_file, {})
        pairs = data.get("ficheiros", []) if isinstance(data, dict) else []
        return [(Path(a), Path(b)) for a, b in pairs if isinstance(a, str) and isinstance(b, str)]

    def clear_rename_batch(self) -> None:
        try:
            self.renames_file.unlink()
        except OSError:
            pass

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
