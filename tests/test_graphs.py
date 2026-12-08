"""Grafos de coautoria e de palavras-chave."""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from organizador.graphs import (
    AUTHORS,
    KEYWORDS,
    author_groups,
    build_coauthor_graph,
    build_keyword_graph,
    dominant_cluster,
    keyword_key,
    layout,
    split_name,
    write_graphml,
)
from organizador.models import Article, Metadata


def art(name: str, authors=(), keywords=(), terms=(), cluster=0) -> Article:
    a = Article(path=Path(f"{name}.pdf"), metadata=Metadata(title=name, authors=list(authors), keywords=list(keywords)))
    a.top_terms, a.cluster = list(terms), cluster
    return a


def test_split_name_forms():
    assert split_name("Silva, João") == ("Silva", "João")
    assert split_name("João Silva") == ("Silva", "João")
    assert split_name("Maria da Silva") == ("da Silva", "Maria")
    assert split_name("Silva, Maria da") == ("da Silva", "Maria")  # forma criada por to_last_first
    assert split_name("Smith JP") == ("Smith", "J P")
    assert split_name("Carlos Pereira Jr.") == ("Pereira", "Carlos")


def test_author_variants_are_merged_but_homonyms_kept_apart():
    m = author_groups(["Silva, J.", "João Silva", "Silva, João", "Silva J", "José Silva",
                       "Costa, Bruno", "B. Costa", "Maria da Silva", "Silva, Maria da"])
    assert m["Silva, J."] == m["João Silva"] == m["Silva, João"] == m["Silva J"]
    assert m["José Silva"] != m["João Silva"]
    assert m["Costa, Bruno"] == m["B. Costa"]
    assert m["Maria da Silva"] == m["Silva, Maria da"] != m["João Silva"]


def test_accents_and_case_do_not_split_authors():
    m = author_groups(["Gonçalves, Inês", "GONCALVES, Ines", "I. Gonçalves"])
    assert len(set(m.values())) == 1


def test_coauthor_graph():
    arts = [
        art("a", ["Silva, João", "Costa, Bruno"]),
        art("b", ["J. Silva", "B. Costa", "Pereira, Ana"]),
        art("c", ["Pereira, Ana"]),
        art("d", []),
    ]
    g = build_coauthor_graph(arts)
    assert g.kind == AUTHORS and g.covered == 3 and g.total == 4
    assert len(g.nodes) == 3
    silva = next(n for n in g.nodes.values() if "Silva" in n.label)
    assert silva.label == "Silva, João"  # a forma mais completa
    assert "Silva, J." in silva.variants and silva.size == 2
    weights = sorted(e.weight for e in g.edges.values())
    assert weights == [1, 1, 2]  # Silva–Costa em 2 artigos
    assert [n for n, _ in g.neighbours(silva.key)][0] == next(k for k, n in g.nodes.items() if "Costa" in n.label)
    assert len(g.filtered(min_weight=2).edges) == 1
    assert len(g.filtered(min_weight=2, hide_isolated=True).nodes) == 2
    assert len(g.filtered(max_nodes=1).nodes) == 1


def test_keyword_graph_normalises_and_falls_back_to_terms():
    arts = [
        art("a", keywords=["Neural Networks", "Deep learning"]),
        art("b", keywords=["neural network", "Transformers"]),
        art("c", terms=["glacier", "warming"], cluster=1),
    ]
    g = build_keyword_graph(arts)
    assert g.kind == KEYWORDS and g.covered == 3
    nn = g.nodes[keyword_key("neural networks")]
    assert nn.size == 2 and not nn.inferred
    assert g.nodes["glacier"].inferred
    assert ("glacier", "warming") in g.edges
    g2 = build_keyword_graph(arts, use_terms=False)
    assert "glacier" not in g2.nodes and g2.covered == 2


def test_layout_is_deterministic_and_bounded():
    arts = [art(str(i), [f"Autor{i}, A", f"Autor{i + 1}, B"]) for i in range(12)]
    g = build_coauthor_graph(arts)
    p1, p2 = layout(g), layout(g)
    assert p1 == p2 and set(p1) == set(g.nodes)
    assert all(-1.0001 <= v <= 1.0001 for xy in p1.values() for v in xy)
    assert layout(build_coauthor_graph([])) == {}


def test_graphml(tmp_path: Path):
    g = build_coauthor_graph([art("a", ["Silva, João", "Costa & Filhos, Bruno"])])
    out = tmp_path / "g.graphml"
    write_graphml(g, out, group_of=lambda a: "Tema <1>")
    root = ET.parse(out).getroot()
    ns = {"g": "http://graphml.graphdrawing.org/xmlns"}
    assert len(root.findall(".//g:node", ns)) == 2 and len(root.findall(".//g:edge", ns)) == 1
    assert "Tema <1>" in out.read_text(encoding="utf-8").replace("&lt;", "<").replace("&gt;", ">")


# ------------------------------------------------------------------ interface
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="module")
def app():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_graph_window_flow(app, pdf_folder: Path, tmp_path: Path):
    from organizador.gui.main_window import MainWindow
    from organizador.pipeline import analyse_folder

    win = MainWindow()
    assert not win.graph_act.isEnabled()
    articles, clusters = analyse_folder(pdf_folder, online=False)
    for i, a in enumerate(a for a in articles if not a.error):
        a.metadata.authors = ["Silva, Ana", "Costa, Bruno"] if i % 2 else ["A. Silva", f"Autor{i}, X"]
    win.folder = pdf_folder
    win._on_finished(articles, clusters)
    assert win.graph_act.isEnabled()

    gw = win.show_graphs()
    assert gw is win.show_graphs()  # uma só janela
    assert gw.kind.currentData() in (AUTHORS, KEYWORDS)
    gw.kind.setCurrentIndex(gw.kind.findData(AUTHORS))
    silva = next(k for k, n in gw.graph.nodes.items() if n.label == "Silva, Ana")
    assert len(gw.graph.nodes[silva].articles) == len([a for a in articles if not a.error])
    gw.select_node(silva)
    assert gw.node_title.text() == "Silva, Ana"
    assert gw.article_list.count() == len(gw.graph.nodes[silva].articles)
    assert gw.neighbour_list.count() >= 2

    # Clicar num artigo abre-o na janela principal.
    item = gw.article_list.item(0)
    gw._on_article_item(item)
    assert win.preview.article is item.data(0x0100)

    gw.kind.setCurrentIndex(gw.kind.findData(KEYWORDS))
    assert gw.graph.nodes and gw.graph.edges
    gw.min_weight.setValue(2)
    assert all(e.weight >= 2 for e in gw.graph.edges.values())
    gw.find.setText("neural")
    gw._find_node()
    assert "neural" in gw.node_title.text().lower()

    assert gw.export_png(tmp_path / "g.png").stat().st_size > 1000
    assert gw.export_graphml(tmp_path / "g.graphml").exists()

    # Corrigir os autores atualiza o grafo.
    gw.kind.setCurrentIndex(gw.kind.findData(AUTHORS))
    a0 = next(a for a in articles if not a.error)
    a0.metadata.authors = ["Nova, Autora"]
    win._on_metadata_changed(a0)
    assert any(n.label == "Nova, Autora" for n in gw.full.nodes.values())

    # Renomear um grupo atualiza a legenda.
    win.rename_group(win.panels[0], "Tema renomeado")
    shown = {dominant_cluster(n) for n in gw.graph.nodes.values()}
    assert win.panels[0].cluster.id not in shown or "Tema renomeado" in gw.legend.text()
    gw.close()
    win.close()
