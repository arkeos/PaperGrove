"""Descarrega o modelo semântico multilingue (método de agrupamento «Semântico»).

Uso, a partir da raiz do repositório:   python packaging/get_model.py

Modelo: intfloat/multilingual-e5-small (licença MIT), versão ONNX quantizada (int8)
publicada em Xenova/multilingual-e5-small. Fica em models/multilingual-e5-small/
(~135 MB) e o instalador copia-o como componente opcional.
"""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

REPO = "https://huggingface.co/Xenova/multilingual-e5-small/resolve/main/"
FILES = {
    "model.onnx": ["onnx/model_quantized.onnx", "onnx/model_int8.onnx"],
    "tokenizer.json": ["tokenizer.json"],
}
DEST = Path(__file__).resolve().parent.parent / "models" / "multilingual-e5-small"
NOTICE = """Modelo intfloat/multilingual-e5-small (licença MIT)
https://huggingface.co/intfloat/multilingual-e5-small
Conversão ONNX quantizada: https://huggingface.co/Xenova/multilingual-e5-small
"""


def main() -> int:
    DEST.mkdir(parents=True, exist_ok=True)
    for name, sources in FILES.items():
        target = DEST / name
        if target.exists() and target.stat().st_size > 1_000_000:
            print(f"{name}: já existe")
            continue
        for src in sources:
            print(f"A descarregar {src} …")
            tmp = target.with_suffix(".part")
            try:
                urllib.request.urlretrieve(REPO + src, tmp)
            except OSError as exc:
                print(f"  falhou: {exc}")
                continue
            if tmp.stat().st_size > 1_000_000:
                tmp.replace(target)
                break
        else:
            print(f"Não foi possível obter {name}", file=sys.stderr)
            return 1
    (DEST / "LEIA-ME.txt").write_text(NOTICE, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
