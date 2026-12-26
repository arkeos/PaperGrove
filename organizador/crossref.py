"""Consulta de metadados no CrossRef (https://api.crossref.org), com cache local.

- Com DOI: GET /works/{doi} (muito fiável).
- Sem DOI: pesquisa bibliográfica pelo título; só é aceite se o título devolvido
  for quase idêntico, para evitar associar o artigo errado.
"""

from __future__ import annotations

import html
import json
import re
import os
import threading
import time
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import quote

import requests

from . import __version__
from .models import Metadata

API = "https://api.crossref.org/works"
USER_AGENT = f"PaperGrove/{__version__} (https://github.com/arkeos/organizador-de-artigos)"
TIMEOUT = 15
SAVE_INTERVAL = 5.0  # segundos entre gravações da cache durante uma análise
TITLE_MATCH_THRESHOLD = 0.9

# Tipos CrossRef -> tipos RIS
_TYPE_MAP = {
    "journal-article": "JOUR",
    "proceedings-article": "CPAPER",
    "book": "BOOK",
    "monograph": "BOOK",
    "edited-book": "EDBOOK",
    "book-chapter": "CHAP",
    "book-section": "CHAP",
    "reference-entry": "CHAP",
    "dissertation": "THES",
    "report": "RPRT",
    "posted-content": "UNPB",
    "dataset": "DATA",
    "standard": "STAND",
}


# O que parse_work usa. O resto (sobretudo a lista de referências) multiplicava o tamanho da cache.
_KEPT_FIELDS = ("title", "subtitle", "author", "editor", "published-print", "published-online", "issued", "created",
                "container-title", "type", "event", "volume", "issue", "page", "DOI", "URL", "abstract", "subject",
                "publisher", "ISSN", "ISBN", "language")


def _slim(msg: dict) -> dict:
    if isinstance(msg.get("items"), list):
        return {"items": [_slim(i) for i in msg["items"] if isinstance(i, dict)]}
    return {k: msg[k] for k in _KEPT_FIELDS if k in msg}


class CrossRefClient:
    def __init__(self, cache_file: Path | None = None, session: requests.Session | None = None):
        self.cache_file = cache_file
        self.session = session or requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self._lock = threading.Lock()
        self._cache: dict[str, dict] = {}
        self._dirty = False
        self._saved_at = -SAVE_INTERVAL
        self.thread = threading.local()  # .offline: o último pedido desta tarefa falhou por falta de rede
        self.network_errors = 0  # pedidos falhados por falta de rede (não ficam em cache)
        if cache_file and cache_file.exists():
            try:
                data = json.loads(cache_file.read_text(encoding="utf-8"))
                self._cache = data if isinstance(data, dict) else {}
            except (OSError, ValueError):
                self._cache = {}

    # ---------------------------------------------------------------- cache
    def _save_cache(self) -> None:
        if not self.cache_file:
            return
        try:
            self.cache_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.cache_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._cache, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.cache_file)
        except (OSError, ValueError):
            pass
        self._dirty = False
        self._saved_at = time.monotonic()

    def flush(self) -> None:
        """Grava o que falta da cache (chamado no fim de cada análise)."""
        with self._lock:
            if self._dirty:
                self._save_cache()

    def _get_json(self, key: str, url: str, params: dict | None = None, refresh: bool = False) -> dict | None:
        with self._lock:
            if key in self._cache and not refresh:
                return self._cache[key] or None
        try:
            resp = self.session.get(url, params=params, timeout=TIMEOUT)
        except requests.RequestException:
            with self._lock:
                self.network_errors += 1
            self.thread.offline = True
            return None  # sem rede: não guardar em cache para tentar de novo mais tarde
        try:
            data = resp.json().get("message") if resp.status_code == 200 else {}
            data = _slim(data or {})
        except (ValueError, AttributeError):
            return None  # resposta inválida (ex.: página de erro de um proxy)
        if resp.status_code in (200, 404):
            with self._lock:
                self._cache[key] = data
                self._dirty = True
                # A cache é um só ficheiro: gravá-lo a cada artigo tornava lentas as pastas grandes.
                if time.monotonic() - self._saved_at >= SAVE_INTERVAL:
                    self._save_cache()
        return data or None

    # ---------------------------------------------------------------- API
    def by_doi(self, doi: str, refresh: bool = False) -> Metadata | None:
        """Metadados de um DOI. ``refresh=True`` ignora a cache e volta a perguntar."""
        doi = normalize_doi(doi)
        if not doi:
            return None
        msg = self._get_json(f"doi:{doi}", f"{API}/{quote(doi, safe='/')}", refresh=refresh)
        return parse_work(msg) if msg else None

    def by_title(self, title: str, author: str = "") -> Metadata | None:
        if len(title) < 15:
            return None
        params = {"query.bibliographic": f"{title} {author}".strip(), "rows": 3}
        msg = self._get_json(f"title:{title.lower()}|{author.lower()}", API, params)
        if not msg:
            return None
        for item in msg.get("items", []):
            found = (item.get("title") or [""])[0]
            if similarity(found, title) >= TITLE_MATCH_THRESHOLD:
                return parse_work(item)
        return None


_DOI_PREFIX = re.compile(r"^\s*(?:https?://)?(?:dx\.)?(?:doi\.org/|doi:\s*)", re.I)


def normalize_doi(value: str) -> str:
    """Aceita «10.x/y», «doi:10.x/y» ou «https://doi.org/10.x/y» e devolve «10.x/y» em minúsculas."""
    doi = _DOI_PREFIX.sub("", (value or "").strip()).strip().rstrip(".,;")
    return doi.lower() if re.match(r"^10\.\d{4,9}/\S+$", doi) else ""


_shared: dict[str, CrossRefClient] = {}
_shared_lock = threading.Lock()


def shared_client(cache_file: Path) -> CrossRefClient:
    """Um único cliente por ficheiro de cache (a análise e a interface escrevem no mesmo)."""
    with _shared_lock:
        key = str(cache_file)
        if key not in _shared:
            _shared[key] = CrossRefClient(cache_file)
        return _shared[key]


def similarity(a: str, b: str) -> float:
    norm = lambda s: re.sub(r"[^a-z0-9à-ÿ]+", " ", s.lower()).strip()
    return SequenceMatcher(None, norm(a), norm(b)).ratio()


def _strip_jats(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = html.unescape(text)
    text = re.sub(r"^\s*(abstract|resumo)\s*", "", text, flags=re.I)
    return re.sub(r"\s+", " ", text).strip()


def parse_work(msg: dict) -> Metadata:
    """Converte uma resposta do CrossRef num objeto Metadata."""
    meta = Metadata(source="crossref")
    meta.title = _strip_jats((msg.get("title") or [""])[0])
    subtitle = (msg.get("subtitle") or [""])
    if subtitle and subtitle[0] and subtitle[0].lower() not in meta.title.lower():
        meta.title = f"{meta.title}: {_strip_jats(subtitle[0])}"
    for a in msg.get("author", []):
        if a.get("family"):
            meta.authors.append(f"{a['family']}, {a.get('given', '')}".strip().rstrip(","))
        elif a.get("name"):
            meta.authors.append(a["name"])
    for a in msg.get("editor", []) or []:
        if a.get("family"):
            meta.editors.append(f"{a['family']}, {a.get('given', '')}".strip().rstrip(","))
        elif a.get("name"):
            meta.editors.append(a["name"])
    for key in ("published-print", "published-online", "issued", "created"):
        parts = (msg.get(key) or {}).get("date-parts") or [[None]]
        if parts[0] and parts[0][0]:
            meta.year = str(parts[0][0])
            date = [str(parts[0][0])] + [f"{int(p):02d}" for p in parts[0][1:3] if p]
            meta.date = "/".join(date) if len(date) > 1 else ""
            break
    meta.journal = _strip_jats((msg.get("container-title") or [""])[0])
    if not meta.journal and msg.get("type") == "proceedings-article":
        meta.journal = _strip_jats((msg.get("event") or {}).get("name", ""))
    meta.volume = str(msg.get("volume", "") or "")
    meta.issue = str(msg.get("issue", "") or "")
    meta.pages = str(msg.get("page", "") or "")
    meta.doi = (msg.get("DOI") or "").lower()
    meta.url = f"https://doi.org/{meta.doi}" if meta.doi else msg.get("URL", "")
    meta.abstract = _strip_jats(msg.get("abstract", ""))
    meta.keywords = list(msg.get("subject", []) or [])
    meta.publisher = msg.get("publisher", "") or ""
    meta.issn = ", ".join(msg.get("ISSN", []) or [])
    meta.isbn = ", ".join(msg.get("ISBN", []) or [])
    meta.language = str(msg.get("language", "") or "")
    meta.ris_type = _TYPE_MAP.get(msg.get("type", ""), "JOUR")
    return meta


# Campos que o CrossRef pode completar (por esta ordem, para mostrar ao utilizador).
FIELDS = ("title", "authors", "year", "journal", "volume", "issue", "pages", "doi", "url", "abstract",
          "keywords", "publisher", "issn", "isbn", "editors", "language", "date")


def fill_missing(target: Metadata, source: Metadata, fields: tuple[str, ...] = FIELDS) -> list[str]:
    """Copia para ``target`` os campos de ``source`` que em ``target`` estão vazios.

    Nunca apaga nem substitui o que já existe. Devolve os nomes dos campos preenchidos.
    """
    filled = []
    for name in fields:
        value = getattr(source, name)
        if value and not getattr(target, name):
            setattr(target, name, list(value) if isinstance(value, list) else value)
            filled.append(name)
    if "journal" in filled and target.ris_type == "JOUR" and source.ris_type:
        target.ris_type = source.ris_type
    return filled


def merge(online: Metadata, local: Metadata) -> Metadata:
    """Usa os dados do CrossRef e completa campos em falta com os heurísticos."""
    fill_missing(online, local, tuple(f for f in FIELDS if f != "keywords"))
    # As palavras-chave do autor (no PDF) são mais úteis do que as áreas do CrossRef.
    if local.keywords:
        online.keywords = local.keywords
    return online
