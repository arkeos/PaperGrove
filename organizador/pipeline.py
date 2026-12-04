"""Análise completa de uma pasta: ler PDFs, completar metadados e agrupar por tema."""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

from .clustering import cluster_articles
from .crossref import CrossRefClient, merge
from .extract import extract_article, find_pdfs
from .models import Article, Cluster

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


def analyse_folder(
    folder: Path,
    online: bool = True,
    n_clusters: int = 0,
    recursive: bool = True,
    progress: Progress | None = None,
    client: CrossRefClient | None = None,
) -> tuple[list[Article], list[Cluster]]:
    report = progress or (lambda *_: None)
    paths = find_pdfs(folder, recursive)
    total = len(paths)
    if not total:
        return [], []

    articles: list[Article] = []
    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
        for i, art in enumerate(pool.map(extract_article, paths), 1):
            articles.append(art)
            report(i, total * 2 if online else total, f"A ler {art.path.name}")

    if online:
        client = client or CrossRefClient(default_cache_dir() / "crossref.json")
        readable = [a for a in articles if not a.error]
        with ThreadPoolExecutor(max_workers=4) as pool:  # o CrossRef pede uso moderado
            for i, _ in enumerate(pool.map(lambda a: enrich(a, client), readable), 1):
                report(total + i, total * 2, "A obter metadados no CrossRef")

    report(1, 1, "A agrupar por tema")
    clusters = cluster_articles(articles, n_clusters=n_clusters)
    return articles, clusters
