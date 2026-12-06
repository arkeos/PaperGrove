"""Embeddings semânticos multilingues, offline (método de agrupamento «Semântico»).

Usa o modelo multilingual-e5-small (ONNX quantizado, ~120 MB) com o onnxruntime e a
biblioteca tokenizers: não precisa de PyTorch nem de internet. O instalador copia o
modelo para ``models/multilingual-e5-small`` (componente opcional).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np

from .i18n import tr

MODEL_NAME = "multilingual-e5-small"
MAX_TOKENS = 512
BATCH = 8
# O e5 espera um prefixo; «query: » é o recomendado para tarefas simétricas (agrupamento).
PREFIX = "query: "


def _candidate_dirs() -> list[Path]:
    dirs = []
    if os.environ.get("ORGANIZADOR_MODELS"):
        dirs.append(Path(os.environ["ORGANIZADOR_MODELS"]))
    if getattr(sys, "frozen", False):
        dirs.append(Path(sys.executable).parent / "models")
        dirs.append(Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "models")
    dirs.append(Path(__file__).resolve().parent.parent / "models")  # desenvolvimento
    return dirs


def find_model() -> Path | None:
    for base in _candidate_dirs():
        d = base / MODEL_NAME
        if (d / "model.onnx").is_file() and (d / "tokenizer.json").is_file():
            return d
    return None


def unavailable_reason() -> str:
    """Texto a mostrar quando o método semântico não pode ser usado ("" = disponível)."""
    try:
        import onnxruntime  # noqa: F401
        import tokenizers  # noqa: F401
    except ImportError:
        return tr("Faltam as bibliotecas onnxruntime/tokenizers.")
    if find_model() is None:
        return tr("O modelo semântico não está instalado (reinstale e escolha o componente "
                  "«Agrupamento semântico»).")
    return ""


class Embedder:
    def __init__(self, model_dir: Path | None = None):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        model_dir = model_dir or find_model()
        if model_dir is None:
            raise RuntimeError(unavailable_reason() or tr("Modelo semântico não encontrado."))
        self.tokenizer = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=MAX_TOKENS)
        pad_id = self.tokenizer.token_to_id("<pad>")
        self.tokenizer.enable_padding(pad_id=pad_id if pad_id is not None else 0)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = max(1, min(4, os.cpu_count() or 1))
        self.session = ort.InferenceSession(str(model_dir / "model.onnx"), opts,
                                            providers=["CPUExecutionProvider"])
        self.input_names = {i.name for i in self.session.get_inputs()}

    def embed(self, texts: list[str], progress=None) -> np.ndarray:
        """Um vetor normalizado (norma 1) por texto."""
        out = []
        for start in range(0, len(texts), BATCH):
            batch = [PREFIX + t for t in texts[start:start + BATCH]]
            enc = self.tokenizer.encode_batch(batch)
            ids = np.array([e.ids for e in enc], dtype=np.int64)
            mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
            feeds = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self.input_names:
                feeds["token_type_ids"] = np.zeros_like(ids)
            hidden = self.session.run(None, feeds)[0]  # (lote, tokens, dimensão)
            m = mask[..., None].astype(np.float32)
            pooled = (hidden * m).sum(axis=1) / np.clip(m.sum(axis=1), 1e-9, None)
            out.append(pooled / np.clip(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-9, None))
            if progress:
                progress(min(start + BATCH, len(texts)), len(texts))
        return np.vstack(out) if out else np.zeros((0, 0), dtype=np.float32)


_shared: Embedder | None = None


def shared_embedder() -> Embedder:
    """Carrega o modelo uma só vez por sessão (demora ~1 s)."""
    global _shared
    if _shared is None:
        _shared = Embedder()
    return _shared
