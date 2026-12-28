"""Análise completa de uma pasta: ler PDFs, completar metadados e agrupar por tema."""

from __future__ import annotations

import copy
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import DATA_ID, linux
from .clustering import cluster_articles

from .crossref import CrossRefClient, fill_missing, merge, normalize_doi, shared_client
from .duplicates import find_duplicates
from .extract import apply_ocr, extract_article, find_pdfs
from .i18n import tr
from .models import Article, Cluster
from .moves import apply_moves
from .ocr import find_tessdata, ocr_pdf
from .semantic import shared_embedder
from .store import LocalStore

Progress = Callable[[int, int, str], None]  # (feitos, total, mensagem)


@contextmanager
def _pool(workers: int):
    """ThreadPoolExecutor que, se a análise for interrompida, desiste do que ainda não começou."""
    pool = ThreadPoolExecutor(max_workers=workers)
    try:
        yield pool
    except BaseException:
        pool.shutdown(wait=True, cancel_futures=True)
        raise
    pool.shutdown()


def default_cache_dir() -> Path:
    if linux.is_linux() and not os.environ.get("LOCALAPPDATA"):
        return linux.data_dir(DATA_ID)
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base) / DATA_ID


def default_client() -> CrossRefClient:
    return shared_client(default_cache_dir() / "crossref.json")


def enrich(article: Article, client: CrossRefClient) -> None:
    """Substitui os metadados heurísticos pelos do CrossRef quando possível."""
    online = lookup(article, client)
    if online is not None:
        article.metadata = merge(online, article.metadata)


def _try_enrich(article: Article, client: CrossRefClient) -> None:
    try:
        enrich(article, client)
    except Exception:  # um registo estranho do CrossRef não pode parar a análise da pasta
        pass


def lookup(article: Article, client: CrossRefClient, refresh: bool = False):
    """Procura o artigo no CrossRef: pelo DOI e, sem resultado, pelo título."""
    meta = article.metadata
    online = client.by_doi(meta.doi, refresh=refresh) if normalize_doi(meta.doi) else None
    if online is None and meta.title:
        first_author = meta.authors[0].split(",")[0] if meta.authors else ""
        online = client.by_title(meta.title, first_author)
    return online


@dataclass
class CompletionReport:
    """Resultado de «Completar referências no CrossRef»."""

    updated: list[Article] = field(default_factory=list)  # artigos que ganharam dados
    fields_filled: int = 0
    not_found: int = 0  # sem DOI nem título reconhecido no CrossRef
    unreached: int = 0  # não consultados: a ligação falhou
    offline: bool = False  # houve pedidos que falharam por falta de rede
    cancelled: bool = False


def complete_article(article: Article, client: CrossRefClient, store: LocalStore | None = None,
                     refresh: bool = False) -> list[str] | None:
    """Completa os metadados de um artigo com o CrossRef.

    - metadados estimados (heurística): passam a ser os do CrossRef, como na análise online;
    - metadados do CrossRef, revistos ou corrigidos à mão: só se preenchem os campos vazios, e as
      correções manuais assim completadas ficam guardadas.

    Devolve os campos preenchidos, ou ``None`` se o artigo não foi encontrado.
    """
    online = lookup(article, client, refresh)
    if online is None:
        return None
    meta = article.metadata
    if meta.source == "heurística":
        before = copy.deepcopy(meta)
        article.metadata = merge(online, meta)
        filled = [f for f in ("title", "authors", "year", "journal", "volume", "issue", "pages", "doi",
                              "publisher", "issn", "isbn", "editors", "language", "date")
                  if getattr(article.metadata, f) != getattr(before, f)]
        article.auto_metadata = copy.deepcopy(article.metadata)
        return filled
    filled = fill_missing(meta, online)
    if filled and meta.source in ("manual", "revisto"):
        if store is not None and article.key:
            store.save_edit(article.key, meta, article.path)
    elif filled and article.auto_metadata is not None:
        article.auto_metadata = copy.deepcopy(meta)
    return filled


def complete_references(articles: list[Article], client: CrossRefClient, store: LocalStore | None = None,
                        refresh: bool = False, progress: Progress | None = None,
                        cancelled: Callable[[], bool] = lambda: False) -> CompletionReport:
    """Completa no CrossRef os metadados em falta de vários artigos (ação «Completar referências»).

    Se ``cancelled()`` passar a ser verdade, os pedidos em curso acabam e os outros não chegam a ser feitos.
    """
    report = progress or (lambda *_: None)
    todo = [a for a in articles if not a.error and (a.metadata.doi or a.metadata.title)]
    result = CompletionReport()
    errors_before = client.network_errors

    def complete(article: Article) -> tuple[list[str] | None, bool]:
        client.thread.offline = False
        filled = complete_article(article, client, store, refresh)
        return filled, client.thread.offline

    with _pool(4) as pool:
        futures = [pool.submit(complete, a) for a in todo]
        for i, (art, fut) in enumerate(zip(todo, futures), 1):
            if cancelled():
                result.cancelled = True
                if fut.cancel():
                    continue
            try:
                filled, unreached = fut.result()
            except Exception:  # um registo estranho não pode perder o resultado dos outros
                filled, unreached = None, False
            report(i, len(todo), tr("A completar referências no CrossRef"))
            if filled is None and unreached:
                result.unreached += 1
            elif filled is None:
                result.not_found += 1
            elif filled:
                result.updated.append(art)
                result.fields_filled += len(filled)
    client.flush()
    result.offline = client.network_errors > errors_before
    return result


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
        art.tags = store.get_tags(art.key) if art.key else []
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
                continue  # o artigo fica no grupo «Por ler»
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
    with _pool(min(8, os.cpu_count() or 2)) as pool:
        for i, art in enumerate(pool.map(extract_article, paths), 1):
            articles.append(art)
            report(i, total, tr("A ler {name}", name=art.path.name))

    if ocr_language:
        tessdata = tessdata or find_tessdata()
        if tessdata is not None:
            run_ocr(articles, store, ocr_language, tessdata, report)

    if online:
        client = client or default_client()
        readable = [a for a in articles if not a.error and not a.needs_ocr]
        with _pool(4) as pool:  # o CrossRef pede uso moderado
            for i, _ in enumerate(pool.map(lambda a: _try_enrich(a, client), readable), 1):
                report(i, len(readable), tr("A obter metadados no CrossRef"))
        client.flush()

    apply_saved_edits(articles, store)
    find_duplicates(articles)

    report(1, 1, tr("A agrupar por tema"))
    if method == "semantic" and embedder is None:
        report(0, 0, tr("A carregar o modelo semântico"))
        embedder = shared_embedder()
    clusters = cluster_articles(articles, n_clusters=n_clusters, method=method, embedder=embedder,
                                progress=lambda d, t: report(d, t, tr("A calcular o significado de cada artigo")))
    apply_moves(clusters, store)
    apply_group_names(clusters, store)
    return articles, clusters
