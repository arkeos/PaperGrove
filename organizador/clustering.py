"""Agrupamento temático, com três métodos e escolha automática do n.º de grupos.

- Clássico: TF-IDF (título, palavras-chave e resumo pesam mais) + LSA, KMeans ou
  agrupamento hierárquico, o que tiver melhor índice de silhueta. Rápido e leve.
- Tópicos: NMF sobre o TF-IDF; um artigo pode pertencer a vários tópicos.
- Semântico: embeddings multilingues (ver semantic.py), agrupados como no clássico;
  os rótulos saem de um TF-IDF por grupo (como no BERTopic).
"""

from __future__ import annotations

import re

import numpy as np
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.decomposition import NMF, TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import normalize

from .i18n import tr
from .models import Article, Cluster
from .stopwords import STOP_WORDS
from .writing import HAN, join_words, segment

MAX_BODY_CHARS = 30000
MAX_CLUSTERS = 12
NO_TEXT_LABEL = "Por ler"  # digitalizados sem OCR, protegidos, danificados ou quase sem texto

# Três letras no mínimo; em chinês, as palavras têm quase todas duas.
TOKEN_PATTERN = rf"(?u)\b(?:[^\W\d_]{{3,}}|[{HAN}]{{2,}})\b"

_URL_RE = re.compile(r"https?://\S+|www\.\S+|\S+@\S+|\b10\.\d{4,9}/\S+")


def document_text(article: Article) -> str:
    """Texto usado para a análise: título e palavras-chave pesam mais do que o corpo."""
    m = article.metadata
    parts = [m.title] * 3 + [" ; ".join(m.keywords)] * 3 + [m.abstract] * 2 + [article.text[:MAX_BODY_CHARS]]
    text = "\n".join(p for p in parts if p)
    text = _URL_RE.sub(" ", text)
    # Palavras hifenizadas na quebra de linha: "classi-\nfication" -> "classification"
    return segment(re.sub(r"(\w)-\n(\w)", r"\1\2", text))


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
    return [join_words(t) for t in chosen]


def _choose_labels(x: np.ndarray, n_clusters: int, random_state: int,
                   algorithms: tuple[str, ...] = ("kmeans", "hierarchical")) -> np.ndarray:
    """Agrupa os vetores (normalizados) com KMeans e/ou agrupamento hierárquico.

    Com ``n_clusters`` = 0 experimenta vários números de grupos e fica com o de melhor
    índice de silhueta (cosseno); o mesmo critério escolhe entre os algoritmos.
    """
    n = x.shape[0]
    if n_clusters and n_clusters > 0:
        ks = [min(n_clusters, n)]
    else:
        ks = list(range(2, min(MAX_CLUSTERS, max(2, n // 2)) + 1))
    best: tuple[float, np.ndarray | None] = (-2.0, None)
    unscored: np.ndarray | None = None
    for k in ks:
        for algo in algorithms:
            if algo == "kmeans":
                labels = KMeans(n_clusters=k, n_init=10, random_state=random_state).fit(x).labels_
            else:
                labels = AgglomerativeClustering(n_clusters=k, linkage="ward").fit(x).labels_
            if len(ks) == 1 and len(algorithms) == 1:
                return labels
            if not 2 <= len(set(labels)) < n:
                # O índice de silhueta não existe com um só grupo nem com um grupo por artigo.
                if len(ks) == 1 and unscored is None:
                    unscored = labels
                continue
            score = silhouette_score(x, labels, metric="cosine")
            # Pequena penalização para não fragmentar demasiado coleções pequenas.
            score -= 0.01 * k if len(ks) > 1 else 0
            if score > best[0]:
                best = (score, labels)
    if best[1] is not None:
        return best[1]
    return unscored if unscored is not None else np.zeros(n, dtype=int)


def _make_vectorizer(n: int, prune: bool = True) -> TfidfVectorizer:
    return TfidfVectorizer(
        stop_words=STOP_WORDS,
        token_pattern=TOKEN_PATTERN,
        ngram_range=(1, 2),
        min_df=2 if prune and n >= 10 else 1,
        max_df=0.85 if prune and n >= 5 else 1.0,
        max_features=20000,
        sublinear_tf=True,
        strip_accents=None,
        lowercase=True,
    )


def _vectorize(texts: list[str]):
    """(TF-IDF, vocabulário) ou ``None`` se os textos não tiverem palavras aproveitáveis."""
    for prune in (True, False):  # artigos quase iguais: sem cortes, senão não sobra nenhum termo
        vectorizer = _make_vectorizer(len(texts), prune)
        try:
            return vectorizer.fit_transform(texts), vectorizer.get_feature_names_out()
        except ValueError:
            continue
    return None


def _lsa(tfidf, n: int, random_state: int) -> np.ndarray:
    dims = min(100, n - 1, tfidf.shape[1] - 1)
    return normalize(TruncatedSVD(n_components=dims, random_state=random_state).fit_transform(tfidf))


def _topic_model(tfidf, n: int, n_clusters: int, random_state: int):
    """NMF: cada artigo é uma mistura de tópicos. Devolve (rótulos, pesos W, componentes H)."""
    if n_clusters and n_clusters > 0:
        ks = [min(n_clusters, n)]
    else:
        ks = list(range(2, min(MAX_CLUSTERS, max(2, n // 2)) + 1))
    x_eval = _lsa(tfidf, n, random_state)
    best = None
    for k in ks:
        model = NMF(n_components=k, init="nndsvda", random_state=random_state, max_iter=500)
        w = model.fit_transform(tfidf)
        labels = w.argmax(axis=1)
        if len(ks) == 1:
            return labels, w, model.components_
        if not 2 <= len(set(labels)) < n:
            continue
        score = silhouette_score(x_eval, labels, metric="cosine") - 0.01 * k
        if best is None or score > best[0]:
            best = (score, labels, w, model.components_)
    if best is None:
        return np.zeros(n, dtype=int), np.ones((n, 1)), None
    return best[1], best[2], best[3]


METHODS = {
    "classic": "Clássico (palavras-chave)",
    "topics": "Tópicos (NMF)",
    "semantic": "Semântico (significado)",
}
# Um artigo também aparece noutro tópico se o peso desse tópico for pelo menos esta
# fração do peso do tópico principal.
SECONDARY_TOPIC_RATIO = 0.5


def cluster_articles(articles: list[Article], n_clusters: int = 0, random_state: int = 42,
                     method: str = "classic", embedder=None, progress=None) -> list[Cluster]:
    """Agrupa os artigos. n_clusters=0 escolhe automaticamente (índice de silhueta).

    Métodos: ``classic`` (TF-IDF + LSA, KMeans ou hierárquico), ``topics`` (NMF, um
    artigo pode pertencer a vários tópicos) e ``semantic`` (embeddings multilingues;
    os rótulos vêm de um TF-IDF por grupo, como no BERTopic).
    """
    usable = [a for a in articles if not a.error and len(document_text(a)) > 200]
    vectors = _vectorize([document_text(a) for a in usable]) if usable else None
    if vectors is None:  # texto só com números ou símbolos
        usable = []
    usable_ids = {id(a) for a in usable}
    unusable = [a for a in articles if id(a) not in usable_ids]
    clusters: list[Cluster] = []
    for a in articles:
        a.cluster = -1

    if usable:
        n = len(usable)
        tfidf, vocab = vectors

        for i, art in enumerate(usable):
            art.top_terms = _distinct_terms(tfidf[i].toarray().ravel(), vocab, 6)

        weights = components = None
        if n < 4 or tfidf.shape[1] < 3:
            labels = np.zeros(n, dtype=int)
        elif method == "topics":
            labels, weights, components = _topic_model(tfidf, n, n_clusters, random_state)
        elif method == "semantic":
            if embedder is None:
                from .semantic import Embedder
                embedder = Embedder()
            x = embedder.embed([semantic_text(a) for a in usable], progress)
            labels = _choose_labels(x, n_clusters, random_state)
        else:
            labels = _choose_labels(_lsa(tfidf, n, random_state), n_clusters, random_state)

        # Rótulos compactos 0..k-1 (o NMF pode deixar tópicos sem artigo principal).
        used = sorted(set(int(l) for l in labels))
        remap = {old: new for new, old in enumerate(used)}
        labels = np.array([remap[int(l)] for l in labels])

        dense = tfidf.toarray()
        overall = dense.mean(axis=0)
        for cid in range(len(used)):
            members = [usable[i] for i in range(n) if labels[i] == cid]
            if components is not None:
                # Tópicos: as palavras mais pesadas do tópico dão-lhe o nome.
                terms = _distinct_terms(components[used[cid]], vocab, 8)
            else:
                # Termos característicos do grupo (acima da média geral) dão rótulos distintos.
                centroid = dense[labels == cid].mean(axis=0)
                distinct = centroid - overall if len(used) > 1 else centroid
                terms = _distinct_terms(distinct, vocab, 8)
            label = " · ".join(t.capitalize() for t in terms[:3]) or tr("Grupo {n}", n=cid + 1)
            clusters.append(Cluster(id=cid, label=label, terms=terms, articles=members))

        if weights is not None and len(used) > 1:
            for i, art in enumerate(usable):
                row = weights[i]
                top = row.max()
                if top <= 0:
                    continue
                for old in used:
                    cid = remap[old]
                    if cid != labels[i] and row[old] >= SECONDARY_TOPIC_RATIO * top:
                        clusters[cid].secondary.append(art)
        for c in clusters:
            for a in c.articles:
                a.cluster = c.id

    clusters.sort(key=lambda c: len(c.articles), reverse=True)
    for new_id, c in enumerate(clusters):
        c.id = new_id
        for a in c.articles:
            a.cluster = new_id

    if unusable:
        cid = len(clusters)
        for a in unusable:
            a.cluster = cid
        clusters.append(Cluster(id=cid, label=tr(NO_TEXT_LABEL), terms=[], articles=unusable))
    return clusters


def semantic_text(article: Article, max_chars: int = 3000) -> str:
    """Texto para o modelo semântico (só lê ~512 tokens): título, palavras-chave, resumo, início."""
    m = article.metadata
    parts = [m.title, "; ".join(m.keywords), m.abstract, article.text[:max_chars]]
    text = ". ".join(p.strip() for p in parts if p and p.strip())
    text = _URL_RE.sub(" ", text)
    return re.sub(r"\s+", " ", re.sub(r"(\w)-\n(\w)", r"\1\2", text))[:max_chars]
