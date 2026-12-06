"""Os três métodos de agrupamento."""

from __future__ import annotations

from pathlib import Path

import pytest

from conftest import make_fake_embedding_model
from organizador.clustering import NO_TEXT_LABEL, cluster_articles
from organizador.extract import extract_article, find_pdfs
from organizador.pipeline import analyse_folder
from organizador.store import LocalStore


def _articles(folder: Path):
    return [extract_article(p) for p in find_pdfs(folder)]


def _assert_topics_recovered(clusters):
    real = [c for c in clusters if c.label != NO_TEXT_LABEL]
    assert len(real) == 3
    for c in real:
        assert len({a.path.stem.split("_")[0] for a in c.articles}) == 1, c.label
        assert c.terms and c.label


@pytest.mark.parametrize("method", ["classic", "topics"])
def test_methods_recover_topics(pdf_folder: Path, method: str):
    clusters = cluster_articles(_articles(pdf_folder), method=method)
    _assert_topics_recovered(clusters)
    # Cada artigo tem um só tema principal, e o seu índice aponta para esse grupo.
    for c in clusters:
        for a in c.articles:
            assert clusters[a.cluster] is c


def test_topics_allow_secondary_membership(pdf_folder: Path):
    from conftest import make_pdf
    # Um artigo que mistura dois temas deve aparecer também no segundo tópico.
    make_pdf(pdf_folder / "misto_0.pdf", "Climate change and deep learning models", "clima", seed=7)
    arts = _articles(pdf_folder)
    mixed = next(a for a in arts if a.path.stem == "misto_0")
    from conftest import TOPICS
    # Metade do artigo sobre aprendizagem automática: título e palavras-chave mistos.
    mixed.text += " " + " ".join([TOPICS["ml"]] * 12)
    mixed.metadata.keywords += ["neural network", "deep learning", "transformer"]
    clusters = cluster_articles(arts, method="topics", n_clusters=3)
    primary = clusters[mixed.cluster]
    others = [c for c in clusters if mixed in c.secondary]
    assert others and primary not in others
    assert all(mixed in c.all_articles for c in others)
    assert mixed not in [a for c in clusters for a in c.articles if c is not primary]


def test_semantic_method_with_fake_model(pdf_folder: Path, tmp_path: Path, monkeypatch):
    pytest.importorskip("onnx")
    pytest.importorskip("onnxruntime")
    models_dir = tmp_path / "models"
    make_fake_embedding_model(models_dir / "multilingual-e5-small")
    monkeypatch.setenv("ORGANIZADOR_MODELS", str(models_dir))
    from organizador import semantic
    monkeypatch.setattr(semantic, "_shared", None)
    assert semantic.unavailable_reason() == ""

    emb = semantic.Embedder()
    v = emb.embed(["neural network training", "ocean warming drought"])
    assert v.shape == (2, 16)
    assert abs(float((v[0] ** 2).sum()) - 1) < 1e-4

    seen = []
    _, clusters = analyse_folder(pdf_folder, online=False, store=LocalStore(tmp_path / "d"), method="semantic",
                                 progress=lambda d, t, m: seen.append(m))
    _assert_topics_recovered([c for c in clusters])
    assert any("significado" in m for m in seen)


def test_semantic_unavailable_without_model(tmp_path: Path, monkeypatch):
    from organizador import semantic
    monkeypatch.setenv("ORGANIZADOR_MODELS", str(tmp_path / "vazio"))
    monkeypatch.setattr(semantic, "_candidate_dirs", lambda: [tmp_path / "vazio"])
    assert semantic.find_model() is None
    assert "modelo" in semantic.unavailable_reason().lower()


def test_real_semantic_model_if_installed(pdf_folder: Path, tmp_path: Path):
    """Corre no CI do Windows, onde o modelo real é descarregado antes dos testes."""
    from organizador import semantic
    if semantic.find_model() is None or semantic.find_model().stat().st_size == 0:
        pytest.skip("modelo semântico real não instalado (python packaging/get_model.py)")
    emb = semantic.Embedder()
    v = emb.embed(["Alterações climáticas e subida do nível do mar",
                   "Climate change and sea level rise",
                   "Redes neuronais profundas para classificar imagens"])
    assert v.shape[0] == 3 and v.shape[1] >= 128
    assert float(v[0] @ v[1]) > float(v[0] @ v[2])  # multilingue: mesmo assunto, línguas diferentes
    _, clusters = analyse_folder(pdf_folder, online=False, store=LocalStore(tmp_path / "d"), method="semantic")
    _assert_topics_recovered(clusters)
