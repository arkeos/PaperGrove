"""Agrupamento temático: TF-IDF + LSA + KMeans, com escolha automática do n.º de grupos.

Opção deliberada por TF-IDF em vez de embeddings: o instalador fica leve
(sem modelos de ~300 MB) e funciona sem internet.
"""

from __future__ import annotations

import re

import numpy as np
from sklearn.cluster import KMeans
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import normalize

from .models import Article, Cluster
from .stopwords import STOP_WORDS

MAX_BODY_CHARS = 30000
MAX_CLUSTERS = 12
NO_TEXT_LABEL = "Sem texto (precisa de OCR ou não foi lido)"

_URL_RE = re.compile(r"https?://\S+|www\.\S+|\S+@\S+|\b10\.\d{4,9}/\S+")


def document_text(article: Article) -> str:
    """Texto usado para a análise: título e palavras-chave pesam mais do que o corpo."""
    m = article.metadata
    parts = [m.title] * 3 + [" ; ".join(m.keywords)] * 3 + [m.abstract] * 2 + [article.text[:MAX_BODY_CHARS]]
    text = "\n".join(p for p in parts if p)
    text = _URL_RE.sub(" ", text)
    # Palavras hifenizadas na quebra de linha: "classi-\nfication" -> "classification"
    return re.sub(r"(\w)-\n(\w)", r"\1\2", text)


def _distinct_terms(scores: np.ndarray, vocab: np.ndarray, n: int) -> list[str]:
    chosen: list[str] = []
    for idx in np.argsort(scores)[::-1]:
        if scores[idx] <= 0:
            break
        term = vocab[idx]
        words = set(term.split())
        # Evita "machine learning" + "machine" + "learning" no mesmo rótulo.
        if any(words & set(c.split()) for c in chosen):
            continue
        chosen.append(term)
        if len(chosen) == n:
            break
    return chosen


def _choose_k(x: np.ndarray, n_docs: int, random_state: int) -> tuple[int, np.ndarray]:
    k_max = min(MAX_CLUSTERS, max(2, n_docs // 2))
    best = (-1.0, 2, None)
    for k in range(2, k_max + 1):
        km = KMeans(n_clusters=k, n_init=10, random_state=random_state).fit(x)
        if len(set(km.labels_)) < 2:
            continue
        score = silhouette_score(x, km.labels_, metric="cosine")
        # Pequena penalização para não fragmentar demasiado coleções pequenas.
        score -= 0.01 * k
        if score > best[0]:
            best = (score, k, km.labels_)
    if best[2] is None:
        return 1, np.zeros(n_docs, dtype=int)
    return best[1], best[2]


def cluster_articles(articles: list[Article], n_clusters: int = 0, random_state: int = 42) -> list[Cluster]:
    """Agrupa os artigos. n_clusters=0 escolhe automaticamente (índice de silhueta)."""
    usable = [a for a in articles if not a.error and len(document_text(a)) > 200]
    unusable = [a for a in articles if a not in usable]
    clusters: list[Cluster] = []

    if usable:
        n = len(usable)
        vectorizer = TfidfVectorizer(
            stop_words=STOP_WORDS,
            token_pattern=r"(?u)\b[^\W\d_]{3,}\b",
            ngram_range=(1, 2),
            min_df=2 if n >= 10 else 1,
            max_df=0.85 if n >= 5 else 1.0,
            max_features=20000,
            sublinear_tf=True,
            strip_accents=None,
            lowercase=True,
        )
        tfidf = vectorizer.fit_transform([document_text(a) for a in usable])
        vocab = vectorizer.get_feature_names_out()

        for i, art in enumerate(usable):
            art.top_terms = _distinct_terms(tfidf[i].toarray().ravel(), vocab, 6)

        if n < 4 or tfidf.shape[1] < 3:
            labels = np.zeros(n, dtype=int)
        else:
            dims = min(100, n - 1, tfidf.shape[1] - 1)
            x = TruncatedSVD(n_components=dims, random_state=random_state).fit_transform(tfidf)
            x = normalize(x)
            if n_clusters and n_clusters > 0:
                k = min(n_clusters, n)
                labels = KMeans(n_clusters=k, n_init=10, random_state=random_state).fit(x).labels_
            else:
                _, labels = _choose_k(x, n, random_state)

        dense = tfidf.toarray()
        overall = dense.mean(axis=0)
        for cid in sorted(set(int(l) for l in labels)):
            members = [usable[i] for i in range(n) if labels[i] == cid]
            centroid = dense[labels == cid].mean(axis=0)
            # Termos característicos do grupo (acima da média geral) dão rótulos mais distintos.
            distinct = centroid - overall if len(set(labels)) > 1 else centroid
            terms = _distinct_terms(distinct, vocab, 8)
            label = " · ".join(t.capitalize() for t in terms[:3]) or f"Grupo {cid + 1}"
            for a in members:
                a.cluster = cid
            clusters.append(Cluster(id=cid, label=label, terms=terms, articles=members))

    clusters.sort(key=lambda c: len(c.articles), reverse=True)
    for new_id, c in enumerate(clusters):
        c.id = new_id
        for a in c.articles:
            a.cluster = new_id

    if unusable:
        cid = len(clusters)
        for a in unusable:
            a.cluster = cid
        clusters.append(Cluster(id=cid, label=NO_TEXT_LABEL, terms=[], articles=unusable))
    return clusters
