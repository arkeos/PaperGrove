"""Descarrega o modelo semântico multilingue (método de agrupamento «Semântico»).

Uso, a partir da raiz do repositório:   python packaging/get_model.py

Modelo: intfloat/multilingual-e5-small (licença MIT), versão ONNX quantizada (int8)
publicada em Xenova/multilingual-e5-small. Fica em models/multilingual-e5-small/
(~135 MB) e o instalador copia-o como componente opcional.
"""

from __future__ import annotations

import sys
from pathlib import Path

from fetch import fetch

REPO = "https://huggingface.co/Xenova/multilingual-e5-small/resolve/main/"
# SHA-256 de cada ficheiro: se o modelo publicado mudar, o build para em vez de o incluir sem aviso.
FILES = {
    "model.onnx": ("onnx/model_quantized.onnx", "POR-PREENCHER"),
    "tokenizer.json": ("tokenizer.json", "POR-PREENCHER"),
}
DEST = Path(__file__).resolve().parent.parent / "models" / "multilingual-e5-small"
NOTICE = """Modelo intfloat/multilingual-e5-small (licença MIT)
https://huggingface.co/intfloat/multilingual-e5-small
Conversão ONNX quantizada: https://huggingface.co/Xenova/multilingual-e5-small
"""


def main() -> int:
    DEST.mkdir(parents=True, exist_ok=True)
    ok = [fetch(REPO + src, DEST / name, digest) for name, (src, digest) in FILES.items()]
    if not all(ok):
        return 1
    (DEST / "LEIA-ME.txt").write_text(NOTICE, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
