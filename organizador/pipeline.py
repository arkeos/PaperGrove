"""Análise completa de uma pasta: ler PDFs, completar metadados e agrupar por tema."""

from __future__ import annotations

import copy
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

from .clustering import cluster_articles
from .crossref import CrossRefClient, merge
from .duplicates import find_duplicates
from .extract import apply_ocr, extract_article, find_pdfs
from .i18n import tr
from .models import Article, Cluster
from .ocr import find_tessdata, ocr_pdf
from .semantic import shared_embedder
from .store import LocalStore

Progress = Callable[[int, int, str], None]  # (feitos, total, mensagem)


def default_cache_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base) / "OrganizadorArtigos"


def enrich(article: Article, client: CrossRefClient) -> None:
    """Substitui os metadados heurísticos pelos do CrossRef quando possível."""
    local = article.metadata
    online = None
    if local.doi:
        online = client.by_doi(local.doi)
    if online is None and local.title:
        first_author = local.authors[0].split(",")[0] if local.authors else ""
        online = client.by_title(local.title, first_author)
    if online is not None:
        article.metadata = merge(online, local)


def apply_saved_edits(articles: list[Article], store: LocalStore) -> int:
    """Guarda os metadados automáticos e aplica as correções manuais de sessões anteriores."""
    n = 0
    for art in articles:
        art.auto_metadata = copy.deepcopy(art.metadata)
        saved = store.get_edit(art.key) if art.key else None
        if saved is not None:
            art.metadata = saved
            n += 1
        art.note = store.get_note(art.key) if art.key else ""
    return n


def apply_group_names(clusters: list[Cluster], store: LocalStore) -> int:
    """Repõe os nomes que o utilizador deu aos grupos em sessões anteriores."""
    names = store.group_names([{a.key for a in c.all_articles if a.key} for c in clusters])
    n = 0
    for cluster, name in zip(clusters, names):
        cluster.auto_label = cluster.label
        if name:
            cluster.label = name
            n += 1
    return n


def run_ocr(articles: list[Article], store: LocalStore, language: str, tessdata: Path,
            report: Progress) -> None:
    pending = [a for a in articles if a.needs_ocr and not a.error]
    for i, art in enumerate(pending, 1):
        report(i - 1, len(pending), tr("OCR ({i}/{n}): {name}", i=i, n=len(pending), name=art.path.name))
        result = store.get_ocr(art.key, language) if art.key else None
        if result is None:
            try:
                result = ocr_pdf(art.path, language, tessdata)
            except Exception:
                continue  # o artigo fica no grupo «Sem texto»
            if art.key:
                store.save_ocr(art.key, language, result)
        apply_ocr(art, result)
    if pending:
        report(len(pending), len(pending), tr("OCR concluído"))


def analyse_folder(
    folder: Path,
    online: bool = True,
    n_clusters: int = 0,
    recursive: bool = True,
    progress: Progress | None = None,
    client: CrossRefClient | None = None,
    store: LocalStore | None = None,
    ocr_language: str | None = "por+eng",
    tessdata: Path | None = None,
    method: str = "classic",
    embedder=None,
) -> tuple[list[Article], list[Cluster]]:
    """Analisa uma pasta. ``ocr_language=None`` desliga o OCR.

    ``method``: "classic", "topics" ou "semantic" (ver clustering.cluster_articles).
    """
    report = progress or (lambda *_: None)
    store = store or LocalStore(default_cache_dir())
    paths = find_pdfs(folder, recursive)
    total = len(paths)
    if not total:
        return [], []

    articles: list[Article] = []
    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
        for i, art in enumerate(pool.map(extract_article, paths), 1):
            articles.append(art)
            report(i, total, tr("A ler {name}", name=art.path.name))

    if ocr_language:
        tessdata = tessdata or find_tessdata()
        if tessdata is not None:
            run_ocr(articles, store, ocr_language, tessdata, report)

    if online:
        client = client or CrossRefClient(default_cache_dir() / "crossref.json")
        readable = [a for a in articles if not a.error and not a.needs_ocr]
        with ThreadPoolExecutor(max_workers=4) as pool:  # o CrossRef pede uso moderado
            for i, _ in enumerate(pool.map(lambda a: enrich(a, client), readable), 1):
                report(i, len(readable), tr("A obter metadados no CrossRef"))

    apply_saved_edits(articles, store)
    find_duplicates(articles)

    report(1, 1, tr("A agrupar por tema"))
    if method == "semantic" and embedder is None:
        report(0, 0, tr("A carregar o modelo semântico"))
        embedder = shared_embedder()
    clusters = cluster_articles(articles, n_clusters=n_clusters, method=method, embedder=embedder,
                                progress=lambda d, t: report(d, t, tr("A calcular o significado de cada artigo")))
    apply_group_names(clusters, store)
    return articles, clusters
