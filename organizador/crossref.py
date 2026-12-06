"""Consulta de metadados no CrossRef (https://api.crossref.org), com cache local.

- Com DOI: GET /works/{doi} (muito fiável).
- Sem DOI: pesquisa bibliográfica pelo título; só é aceite se o título devolvido
  for quase idêntico, para evitar associar o artigo errado.
"""

from __future__ import annotations

import html
import json
import re
import threading
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import quote

import requests

from . import __version__
from .models import Metadata

API = "https://api.crossref.org/works"
USER_AGENT = f"OrganizadorArtigos/{__version__} (https://github.com/arkeos/organizador-de-artigos)"
TIMEOUT = 15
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


class CrossRefClient:
    def __init__(self, cache_file: Path | None = None, session: requests.Session | None = None):
        self.cache_file = cache_file
        self.session = session or requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self._lock = threading.Lock()
        self._cache: dict[str, dict] = {}
        if cache_file and cache_file.exists():
            try:
                self._cache = json.loads(cache_file.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self._cache = {}

    # ---------------------------------------------------------------- cache
    def _save_cache(self) -> None:
        if not self.cache_file:
            return
        try:
            self.cache_file.parent.mkdir(parents=True, exist_ok=True)
            self.cache_file.write_text(json.dumps(self._cache, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    def _get_json(self, key: str, url: str, params: dict | None = None) -> dict | None:
        with self._lock:
            if key in self._cache:
                return self._cache[key] or None
        try:
            resp = self.session.get(url, params=params, timeout=TIMEOUT)
        except requests.RequestException:
            return None  # sem rede: não guardar em cache para tentar de novo mais tarde
        data = resp.json().get("message") if resp.status_code == 200 else {}
        if resp.status_code in (200, 404):
            with self._lock:
                self._cache[key] = data or {}
                self._save_cache()
        return data or None

    # ---------------------------------------------------------------- API
    def by_doi(self, doi: str) -> Metadata | None:
        doi = doi.strip().lower()
        msg = self._get_json(f"doi:{doi}", f"{API}/{quote(doi, safe='/')}")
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
    for key in ("published-print", "published-online", "issued", "created"):
        parts = (msg.get(key) or {}).get("date-parts") or [[None]]
        if parts[0] and parts[0][0]:
            meta.year = str(parts[0][0])
            break
    meta.journal = _strip_jats((msg.get("container-title") or [""])[0])
    meta.volume = str(msg.get("volume", "") or "")
    meta.issue = str(msg.get("issue", "") or "")
    meta.pages = str(msg.get("page", "") or "")
    meta.doi = (msg.get("DOI") or "").lower()
    meta.url = f"https://doi.org/{meta.doi}" if meta.doi else msg.get("URL", "")
    meta.abstract = _strip_jats(msg.get("abstract", ""))
    meta.keywords = list(msg.get("subject", []) or [])
    meta.publisher = msg.get("publisher", "") or ""
    meta.issn = ", ".join(msg.get("ISSN", []) or [])
    meta.ris_type = _TYPE_MAP.get(msg.get("type", ""), "JOUR")
    return meta


def merge(online: Metadata, local: Metadata) -> Metadata:
    """Usa os dados do CrossRef e completa campos em falta com os heurísticos."""
    for field in ("title", "year", "abstract", "doi", "url"):
        if not getattr(online, field):
            setattr(online, field, getattr(local, field))
    if not online.authors:
        online.authors = local.authors
    # As palavras-chave do autor (no PDF) são mais úteis do que as áreas do CrossRef.
    if local.keywords:
        online.keywords = local.keywords
    return online
