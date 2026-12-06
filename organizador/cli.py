"""Modo de linha de comandos (útil para testes e processamento em lote)."""

from __future__ import annotations

import argparse
from pathlib import Path

from .pipeline import analyse_folder
from .ris import write_ris


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="organizador", description="Agrupa PDFs por tema e exporta RIS.")
    parser.add_argument("pasta", type=Path)
    parser.add_argument("--ris", type=Path, help="ficheiro RIS a criar com todos os artigos")
    parser.add_argument("--offline", action="store_true", help="não consultar o CrossRef")
    parser.add_argument("--sem-ocr", action="store_true", help="não fazer OCR de PDFs digitalizados")
    parser.add_argument("--ocr-idioma", default="por+eng", help="idiomas do OCR (ex.: por+eng, eng, spa+eng)")
    parser.add_argument("-m", "--metodo", choices=["classic", "topics", "semantic"], default="classic",
                        help="agrupamento: classic (palavras-chave), topics (NMF) ou semantic (embeddings)")
    parser.add_argument("-k", "--grupos", type=int, default=0, help="n.º de grupos (0 = automático)")
    args = parser.parse_args(argv)

    articles, clusters = analyse_folder(args.pasta, online=not args.offline, n_clusters=args.grupos,
                                       ocr_language=None if args.sem_ocr else args.ocr_idioma,
                                       method=args.metodo)
    print(f"{len(articles)} PDFs, {len(clusters)} grupos\n")
    for c in clusters:
        print(f"## {c.label}  ({len(c.all_articles)})")
        for a in c.all_articles:
            m = a.metadata
            print(f"   - {a.display_title} [{m.year or 's/d'}] {('DOI ' + m.doi) if m.doi else ''}")
        print()
    if args.ris:
        n = write_ris(articles, args.ris)
        print(f"RIS escrito em {args.ris} ({n} registos)")
    return 0
