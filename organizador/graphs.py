"""Grafos de coautoria e de coocorrência de palavras-chave.

Sem Qt: constrói os nós e as ligações a partir dos metadados que já servem para o RIS
(autores e palavras-chave), junta as variantes do mesmo nome e calcula uma disposição
(Fruchterman-Reingold, determinística) para a vista gráfica. Também exporta GraphML,
que o Gephi, o Cytoscape e o VOSviewer leem.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import combinations
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np

from .models import Article
from .textutil import clean_text

AUTHORS = "authors"
KEYWORDS = "keywords"

# Partículas que pertencem ao apelido ("Maria da Silva", "Ludwig van Beethoven").
_PARTICLES = {"da", "das", "de", "del", "della", "der", "di", "do", "dos", "du", "la", "le", "van", "von", "y", "e"}
_SUFFIXES = {"jr", "jr.", "sr", "sr.", "ii", "iii", "iv", "junior", "júnior", "neto", "filho"}


@dataclass
class Node:
    key: str
    label: str
    articles: list[Article] = field(default_factory=list)
    variants: list[str] = field(default_factory=list)  # formas encontradas nos artigos
    inferred: bool = False  # palavra-chave vinda dos termos característicos (o artigo não tinha nenhuma)

    @property
    def size(self) -> int:
        return len(self.articles)


@dataclass
class Edge:
    a: str
    b: str
    articles: list[Article] = field(default_factory=list)

    @property
    def weight(self) -> int:
        return len(self.articles)


@dataclass
class Graph:
    kind: str
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: dict[tuple[str, str], Edge] = field(default_factory=dict)
    covered: int = 0  # artigos com pelo menos um autor / palavra-chave
    total: int = 0

    def neighbours(self, key: str) -> list[tuple[str, Edge]]:
        out = []
        for (a, b), e in self.edges.items():
            if a == key:
                out.append((b, e))
            elif b == key:
                out.append((a, e))
        return sorted(out, key=lambda x: (-x[1].weight, self.nodes[x[0]].label.lower()))

    def degree(self) -> dict[str, int]:
        deg = Counter()
        for a, b in self.edges:
            deg[a] += 1
            deg[b] += 1
        return {k: deg.get(k, 0) for k in self.nodes}

    def filtered(self, min_weight: int = 1, max_nodes: int = 0, hide_isolated: bool = False) -> "Graph":
        """Cópia só com ligações de peso >= ``min_weight`` e (opcionalmente) os ``max_nodes`` maiores nós."""
        keys = sorted(self.nodes, key=lambda k: (-self.nodes[k].size, self.nodes[k].label.lower()))
        if max_nodes and len(keys) > max_nodes:
            keys = keys[:max_nodes]
        keep = set(keys)
        edges = {k: e for k, e in self.edges.items() if e.weight >= min_weight and k[0] in keep and k[1] in keep}
        if hide_isolated:
            linked = {k for pair in edges for k in pair}
            keep &= linked
        nodes = {k: self.nodes[k] for k in keys if k in keep}
        return Graph(self.kind, nodes, edges, self.covered, self.total)

    def components(self) -> list[set[str]]:
        adj = defaultdict(set)
        for a, b in self.edges:
            adj[a].add(b)
            adj[b].add(a)
        seen, comps = set(), []
        for k in self.nodes:
            if k in seen:
                continue
            stack, comp = [k], set()
            while stack:
                n = stack.pop()
                if n in comp:
                    continue
                comp.add(n)
                stack.extend(adj[n] - comp)
            seen |= comp
            comps.append(comp)
        return sorted(comps, key=len, reverse=True)


# ------------------------------------------------------------------ normalização
def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip(" ,;.")


def split_name(name: str) -> tuple[str, str]:
    """Devolve (apelido, nomes próprios) de "Silva, João", "João Silva", "J. Silva" ou "Silva J"."""
    name = _clean(name)
    if not name:
        return "", ""
    if "," in name:
        last, _, first = name.partition(",")
        last, first = _clean(last), _clean(first)
        # "Silva, Maria da" (vindo de to_last_first): a partícula volta para o apelido.
        words = first.split()
        while words and words[-1].lower() in _PARTICLES:
            last = f"{words.pop()} {last}"
        return last, " ".join(words)
    words = name.split()
    while len(words) > 1 and words[-1].lower().strip(".,") in _SUFFIXES:
        words.pop()
    if len(words) == 1:
        return words[0], ""
    # "Silva J" / "Silva JP" (estilo Vancouver): iniciais em maiúsculas no fim.
    if re.fullmatch(r"[A-Z]{1,3}", words[-1]) and len(words) == 2:
        return words[0], " ".join(words[1])
    last = [words.pop()]
    while len(words) > 1 and words[-1].lower() in _PARTICLES:
        last.insert(0, words.pop())
    return " ".join(last), " ".join(words)


def _surname_key(last: str) -> str:
    words = [w for w in strip_accents(last).lower().replace("’", "'").split() if w not in _PARTICLES]
    return re.sub(r"[^\w'\- ]|[\d_]", "", " ".join(words)).strip()


def _given_names(first: str) -> list[str]:
    """Nomes próprios por extenso (sem iniciais), sem acentos e em minúsculas."""
    out = []
    for w in re.split(r"[\s.\-]+", strip_accents(first).lower()):
        if len(w) > 1 and w not in _PARTICLES:
            out.append(w)
    return out


def _initial(first: str) -> str:
    m = re.search(r"[^\W\d_]", strip_accents(first))
    return m.group(0).lower() if m else ""


def _display_name(last: str, first: str) -> str:
    return f"{last}, {first}" if first else last


def _completeness(name: str) -> tuple[int, int]:
    last, first = split_name(name)
    return (len(_given_names(first)), len(first))


def author_groups(names: list[str]) -> dict[str, str]:
    """Associa cada forma de nome a uma chave comum.

    "Silva, J.", "João Silva" e "Silva, João" ficam juntos (mesmo apelido, mesma inicial).
    Se houver dois nomes próprios diferentes com a mesma inicial ("João Silva" e "José
    Silva"), ficam separados e as formas só com iniciais vão para o mais frequente.
    """
    by_base: dict[tuple[str, str], list[str]] = defaultdict(list)
    mapping: dict[str, str] = {}
    for name in names:
        last, first = split_name(name)
        surname = _surname_key(last)
        if not surname:
            continue
        by_base[(surname, _initial(first))].append(name)
    for (surname, initial), forms in by_base.items():
        base = f"{surname}|{initial}"
        full = Counter()
        for f in forms:
            given = _given_names(split_name(f)[1])
            if given:
                full[given[0]] += 1
        if len(full) <= 1:
            for f in forms:
                mapping[f] = base
            continue
        main = full.most_common(1)[0][0]
        for f in forms:
            given = _given_names(split_name(f)[1])
            mapping[f] = f"{base}|{given[0] if given else main}"
    # Nomes sem nome próprio ("Silva") juntam-se a um único "Silva, X" quando não há ambiguidade.
    for (surname, initial), forms in by_base.items():
        if initial:
            continue
        others = {mapping[f] for (s, i), fs in by_base.items() if s == surname and i for f in fs}
        if len(others) == 1:
            target = others.pop()
            for f in forms:
                mapping[f] = target
    return mapping


_STOP_KEYWORDS = {"keywords", "key words", "palavras-chave", "palavras chave", "index terms", "jel", "and", "e"}


def keyword_key(keyword: str) -> str:
    k = strip_accents(_clean(keyword)).lower()
    k = re.sub(r"[\"'“”‘’()\[\]{}]", "", k)
    k = re.sub(r"[\s\-_/]+", " ", k).strip(" .;:,")
    words = k.split()
    if words:
        w = words[-1]
        # Plural simples (inglês e português): "networks" = "network", "redes" ≠ "rede" fica igual.
        if len(w) > 4 and w.endswith("s") and not w.endswith(("ss", "is", "us", "ics")):
            words[-1] = w[:-1]
    return " ".join(words)


def _choose_label(variants: Counter) -> str:
    # A forma mais frequente; em empate, a mais completa (mais longa).
    return max(variants.items(), key=lambda kv: (kv[1], len(kv[0]), kv[0]))[0]


# ------------------------------------------------------------------ construção
def _add_edges(graph: Graph, keys: list[str], article: Article) -> None:
    for a, b in combinations(sorted(set(keys)), 2):
        edge = graph.edges.setdefault((a, b), Edge(a, b))
        edge.articles.append(article)


def build_coauthor_graph(articles: list[Article]) -> Graph:
    graph = Graph(AUTHORS, total=len(articles))
    names = [n for a in articles for n in a.metadata.authors if _clean(n)]
    mapping = author_groups(names)
    variants: dict[str, Counter] = defaultdict(Counter)
    for art in articles:
        keys = []
        for name in art.metadata.authors:
            key = mapping.get(name)
            if not key:
                continue
            last, first = split_name(name)
            variants[key][_display_name(last, first)] += 1
            node = graph.nodes.setdefault(key, Node(key, ""))
            if art not in node.articles:
                node.articles.append(art)
            keys.append(key)
        if keys:
            graph.covered += 1
        _add_edges(graph, keys, art)
    for key, node in graph.nodes.items():
        forms = variants[key]
        best = max(forms, key=lambda f: (_completeness(f), forms[f], f))
        node.label = best
        node.variants = sorted(forms)
    return graph


def build_keyword_graph(articles: list[Article], use_terms: bool = True, max_terms: int = 5) -> Graph:
    """Palavras-chave ligadas quando aparecem no mesmo artigo.

    Com ``use_terms``, um artigo sem palavras-chave usa os seus termos característicos
    (os que o agrupamento temático calculou), marcados como inferidos.
    """
    graph = Graph(KEYWORDS, total=len(articles))
    variants: dict[str, Counter] = defaultdict(Counter)
    explicit: set[str] = set()
    for art in articles:
        raw = [k for k in art.metadata.keywords if _clean(k)]
        inferred = False
        if not raw and use_terms:
            raw, inferred = list(art.top_terms[:max_terms]), True
        keys = []
        for kw in raw:
            key = keyword_key(kw)
            if len(key) < 2 or key in _STOP_KEYWORDS or len(key) > 80:
                continue
            variants[key][_clean(kw)] += 1
            node = graph.nodes.setdefault(key, Node(key, ""))
            if art not in node.articles:
                node.articles.append(art)
            if not inferred:
                explicit.add(key)
            keys.append(key)
        if keys:
            graph.covered += 1
        _add_edges(graph, keys, art)
    for key, node in graph.nodes.items():
        node.label = _choose_label(variants[key])
        node.variants = sorted(variants[key])
        node.inferred = key not in explicit
    return graph


def build_graph(kind: str, articles: list[Article], use_terms: bool = True) -> Graph:
    return build_coauthor_graph(articles) if kind == AUTHORS else build_keyword_graph(articles, use_terms)


def dominant_cluster(node: Node) -> int:
    """Grupo temático mais comum entre os artigos do nó (para a cor)."""
    counts = Counter(a.cluster for a in node.articles if a.cluster >= 0)
    return counts.most_common(1)[0][0] if counts else -1


# ------------------------------------------------------------------ disposição
def _force_layout(keys: list[str], graph: Graph, iterations: int, seed: int) -> np.ndarray:
    """Fruchterman-Reingold de uma componente ligada; devolve posições centradas em (0, 0)."""
    n = len(keys)
    if n == 1:
        return np.zeros((1, 2))
    iterations = min(iterations, max(40, int(iterations * 150 / n)))  # grafos grandes: menos passos
    index = {k: i for i, k in enumerate(keys)}
    rng = np.random.default_rng(seed)
    pos = rng.uniform(-1, 1, (n, 2)).astype(np.float32)
    w = np.zeros((n, n), dtype=np.float32)
    for (a, b), e in graph.edges.items():
        if a in index and b in index:
            i, j = index[a], index[b]
            w[i, j] = w[j, i] = 1 + np.log(e.weight)
    k = 1.0 / np.sqrt(n)
    temp = 0.15
    for _ in range(iterations):
        delta = pos[:, None, :] - pos[None, :, :]
        dist = np.linalg.norm(delta, axis=2)
        np.fill_diagonal(dist, 1.0)
        dist = np.maximum(dist, 0.01)
        force = ((k * k / dist ** 2 - w * dist / k)[:, :, None] * delta).sum(axis=1)
        force -= 0.5 * pos  # gravidade fraca: mantém a componente compacta
        length = np.maximum(np.linalg.norm(force, axis=1), 1e-9)
        pos += force / length[:, None] * np.minimum(length, temp)[:, None]
        temp = max(temp * 0.97, 0.003)
    return pos - pos.mean(axis=0)


def layout(graph: Graph, iterations: int = 200, seed: int = 7) -> dict[str, tuple[float, float]]:
    """Disposição de cada componente ligada por forças, arrumadas lado a lado (maiores primeiro).

    Os nós sem ligações ficam numa grelha no fim. Devolve coordenadas em [-1, 1]
    (proporções preservadas). Determinística para o mesmo grafo.
    """
    if not graph.nodes:
        return {}
    comps = graph.components()
    linked = [sorted(c) for c in comps if len(c) > 1]
    isolated = sorted((k for c in comps if len(c) == 1 for k in c),
                      key=lambda k: (-graph.nodes[k].size, graph.nodes[k].label.lower()))
    blocks: list[tuple[list[str], np.ndarray]] = []
    for keys in linked:
        pos = _force_layout(keys, graph, iterations, seed)
        pos = pos - np.median(pos, axis=0)
        far = np.linalg.norm(pos, axis=1)
        # Um nó muito afastado encolhia todos os outros: passa a ficar logo a seguir ao conjunto.
        limit = 1.25 * np.percentile(far, 90)
        if limit > 0:
            pos = pos * np.minimum(1.0, limit / np.maximum(far, 1e-9))[:, None]
        span = np.abs(pos).max() or 1.0
        pos = pos / span * np.sqrt(len(keys)) * 0.5  # componentes maiores ocupam mais espaço
        blocks.append((keys, pos))
    if isolated:
        cols = int(np.ceil(np.sqrt(len(isolated))))
        grid = np.array([(i % cols, i // cols) for i in range(len(isolated))], dtype=float) * 0.45
        blocks.append((isolated, grid - grid.mean(axis=0)))
    # Arrumação em prateleiras: linhas com largura total ~ raiz da área.
    sizes = [(p.max(axis=0) - p.min(axis=0)) + 0.6 for _, p in blocks]
    width = max(np.sqrt(sum(w * h for w, h in sizes)) * 1.2, max(w for w, _ in sizes))
    x = y = row_h = 0.0
    out: dict[str, np.ndarray] = {}
    for (keys, pos), (w, h) in zip(blocks, sizes):
        if x > 0 and x + w > width:
            x, y, row_h = 0.0, y + row_h, 0.0
        offset = np.array([x, y]) - pos.min(axis=0) + 0.3
        for k, p in zip(keys, pos + offset):
            out[k] = p
        x += w
        row_h = max(row_h, h)
    allpos = np.array(list(out.values()))
    centre = (allpos.max(axis=0) + allpos.min(axis=0)) / 2
    scale = np.abs(allpos - centre).max() or 1.0
    return {k: (float((p[0] - centre[0]) / scale), float((p[1] - centre[1]) / scale)) for k, p in out.items()}


# ------------------------------------------------------------------ exportação
def write_graphml(graph: Graph, path: Path, group_of=None) -> None:
    """GraphML (Gephi, Cytoscape, yEd). ``group_of(article)`` dá o nome do tema."""
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<graphml xmlns="http://graphml.graphdrawing.org/xmlns">',
        '  <key id="label" for="node" attr.name="label" attr.type="string"/>',
        '  <key id="articles" for="node" attr.name="articles" attr.type="int"/>',
        '  <key id="theme" for="node" attr.name="theme" attr.type="string"/>',
        '  <key id="inferred" for="node" attr.name="inferred" attr.type="boolean"/>',
        '  <key id="weight" for="edge" attr.name="weight" attr.type="double"/>',
        f'  <graph id="{graph.kind}" edgedefault="undirected">',
    ]
    ids = {k: f"n{i}" for i, k in enumerate(graph.nodes)}
    for key, node in graph.nodes.items():
        theme = ""
        if group_of is not None and node.articles:
            theme = Counter(group_of(a) for a in node.articles).most_common(1)[0][0]
        lines += [
            f'    <node id="{ids[key]}">',
            f'      <data key="label">{escape(clean_text(node.label))}</data>',
            f'      <data key="articles">{node.size}</data>',
            f'      <data key="theme">{escape(clean_text(theme))}</data>',
            f'      <data key="inferred">{"true" if node.inferred else "false"}</data>',
            '    </node>',
        ]
    for i, ((a, b), e) in enumerate(graph.edges.items()):
        if a in ids and b in ids:
            lines += [f'    <edge id="e{i}" source="{ids[a]}" target="{ids[b]}">',
                      f'      <data key="weight">{e.weight}</data>', '    </edge>']
    lines += ["  </graph>", "</graphml>", ""]
    path.write_text("\n".join(lines), encoding="utf-8")
