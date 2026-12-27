"""Artigos novos na pasta: análise e colocação no grupo mais próximo (0.16.0).

A janela vigia a pasta (QFileSystemWatcher). Quando aparece um PDF novo, ele é lido como
na análise completa (texto, OCR, CrossRef, correções guardadas) e posto no grupo existente
cujo vocabulário mais se parece com o dele (semelhança do cosseno entre o TF-IDF do artigo e
o centro de cada grupo). Os grupos e os nomes que o investigador lhes deu não mudam.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from .clustering import NO_TEXT_LABEL, TOKEN_PATTERN, _distinct_terms, document_text
from .duplicates import find_duplicates
from .extract import extract_article, find_pdfs
from .i18n import tr
from .models import Article, Cluster
from .moves import apply_moves
from .stopwords import STOP_WORDS


def new_pdfs(folder: Path, known: set[Path], recursive: bool = True) -> list[Path]:
    """PDFs da pasta que ainda não fazem parte da análise."""
    known_r = {p.resolve() for p in known}
    return [p for p in find_pdfs(folder, recursive) if p.resolve() not in known_r]


def gone_articles(articles: list[Article]) -> list[Article]:
    """Artigos cujo ficheiro deixou de existir (apagado ou movido para fora da pasta)."""
    return [a for a in articles if not a.path.exists()]


def _usable(article: Article) -> bool:
    return not article.error and len(document_text(article)) > 200


@dataclass
class Placement:
    article: Article
    cluster: Cluster
    score: float  # semelhança (0..1) com o grupo escolhido; 0 para «Por ler»
    created: bool = False  # True se foi preciso criar o grupo (ex.: «Por ler» ou pasta vazia)


def assign_to_groups(new: list[Article], clusters: list[Cluster]) -> list[Placement]:
    """Põe cada artigo novo no grupo mais parecido. Altera ``clusters`` e devolve as colocações."""
    placements: list[Placement] = []
    no_text_label = tr(NO_TEXT_LABEL)
    themed = [c for c in clusters if c.label != no_text_label and c.auto_label != no_text_label
              and any(_usable(a) for a in c.articles)]
    usable = [a for a in new if _usable(a)]
    if usable and themed:
        corpus_arts = [a for c in themed for a in c.articles if _usable(a)]
        # Como na análise (clustering._make_vectorizer), mas sem min_df: um termo raro também conta.
        vectorizer = TfidfVectorizer(stop_words=list(STOP_WORDS), token_pattern=TOKEN_PATTERN,
                                     ngram_range=(1, 2), max_features=20000, sublinear_tf=True)
        vectorizer.fit([document_text(a) for a in corpus_arts + usable])
        vocab = vectorizer.get_feature_names_out()
        centroids = np.vstack([
            np.asarray(vectorizer.transform([document_text(a) for a in c.articles if _usable(a)]).mean(axis=0))
            for c in themed])
        centroids = normalize(centroids)
        x = vectorizer.transform([document_text(a) for a in usable])
        sims = (normalize(x) @ centroids.T)
        sims = np.asarray(sims.todense() if hasattr(sims, "todense") else sims)
        for i, art in enumerate(usable):
            j = int(np.argmax(sims[i]))
            cluster = themed[j]
            art.top_terms = _distinct_terms(x[i].toarray().ravel(), vocab, 6)
            cluster.articles.append(art)
            art.cluster = cluster.id
            placements.append(Placement(art, cluster, float(sims[i, j])))
    elif usable:
        # Ainda não havia grupos temáticos: o primeiro grupo nasce com os artigos novos.
        cluster = Cluster(id=len(clusters), label=tr("Artigos novos"), terms=[], articles=list(usable))
        cluster.auto_label = cluster.label
        clusters.insert(0, cluster)
        for k, c in enumerate(clusters):
            c.id = k
            for a in c.articles:
                a.cluster = k
        placements += [Placement(a, cluster, 0.0, created=True) for a in usable]
    rest = [a for a in new if a not in usable]
    if rest:
        no_text = next((c for c in clusters if c.label == no_text_label or c.auto_label == no_text_label), None)
        created = no_text is None
        if created:
            no_text = Cluster(id=len(clusters), label=no_text_label, terms=[], articles=[])
            no_text.auto_label = no_text_label
            clusters.append(no_text)
        for a in rest:
            no_text.articles.append(a)
            a.cluster = no_text.id
            placements.append(Placement(a, no_text, 0.0, created=created))
            created = False
    return placements


def remove_articles(gone: list[Article], articles: list[Article], clusters: list[Cluster]) -> list[Cluster]:
    """Tira artigos da análise. Devolve os grupos que ficaram vazios (e foram retirados)."""
    ids = {id(a) for a in gone}
    articles[:] = [a for a in articles if id(a) not in ids]
    emptied = []
    for c in clusters:
        c.articles[:] = [a for a in c.articles if id(a) not in ids]
        c.secondary[:] = [a for a in c.secondary if id(a) not in ids]
        if not c.articles:
            emptied.append(c)
    clusters[:] = [c for c in clusters if c not in emptied]
    for k, c in enumerate(clusters):
        c.id = k
        for a in c.articles:
            a.cluster = k
    return emptied


Progress = Callable[[int, int, str], None]


def analyse_new(paths: list[Path], store, online: bool = False, client=None, ocr_language: str | None = None,
                tessdata: Path | None = None, progress: Progress | None = None) -> list[Article]:
    """Lê os PDFs novos como a análise completa: texto, OCR, CrossRef e correções guardadas."""
    from .pipeline import apply_saved_edits, default_client, enrich, run_ocr
    from .ocr import find_tessdata

    report = progress or (lambda *_: None)
    articles = []
    for i, p in enumerate(paths, 1):
        report(i - 1, len(paths), tr("A ler {name}", name=p.name))
        articles.append(extract_article(p))
    if ocr_language:
        tessdata = tessdata or find_tessdata()
        if tessdata is not None:
            run_ocr(articles, store, ocr_language, tessdata, report)
    if online:
        client = client or default_client()
        for a in articles:
            if not a.error and not a.needs_ocr:
                try:
                    enrich(a, client)
                except Exception:
                    pass
        client.flush()
    apply_saved_edits(articles, store)
    report(len(paths), len(paths), "")
    return articles


def add_new_articles(new: list[Article], articles: list[Article], clusters: list[Cluster],
                     store=None) -> list[Placement]:
    """Junta os artigos novos à análise, procura duplicados de novo e coloca-os nos grupos.

    Com ``store``, um PDF que já tinha sido mudado de grupo à mão volta para o grupo escolhido.
    """
    articles.extend(new)
    find_duplicates(articles)
    placements = assign_to_groups(new, clusters)
    if store is not None and apply_moves(clusters, store, only=new):
        for p in placements:
            p.cluster = clusters[p.article.cluster]
    return placements
