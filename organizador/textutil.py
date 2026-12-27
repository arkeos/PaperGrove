"""Limpeza de texto vindo de PDFs."""

from __future__ import annotations

import re

from .writing import plain_arabic

_SURROGATES = re.compile("[\ud800-\udfff]")
_CONTROL = re.compile("[\x00-\x08\x0e-\x1f\x7f\ufffe\uffff]")
_BREAKS = re.compile("[\x0b\x0c]")


def clean_text(text: str) -> str:
    """Tira os carateres que alguns PDFs trazem e que nenhum ficheiro exportado aceita.

    Os de controlo tornam o GraphML inválido; os «surrogates» isolados fazem falhar a
    gravação em UTF-8 (e com ela a exportação inteira).
    """
    if not text:
        return ""
    if _SURROGATES.search(text):
        # Os pares completos (ex.: letras matemáticas) recompõem-se; os isolados saem.
        text = text.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "ignore")
    return plain_arabic(_CONTROL.sub("", _BREAKS.sub("\n", text)))
