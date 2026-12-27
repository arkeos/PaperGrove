"""Estruturas de dados partilhadas."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Metadata:
    """Metadados bibliográficos de um artigo (o necessário para um registo RIS)."""

    title: str = ""
    authors: list[str] = field(default_factory=list)  # "Apelido, Nome"
    year: str = ""
    journal: str = ""
    volume: str = ""
    issue: str = ""
    pages: str = ""  # "123-145"
    doi: str = ""
    url: str = ""
    abstract: str = ""
    keywords: list[str] = field(default_factory=list)
    publisher: str = ""
    issn: str = ""
    ris_type: str = "JOUR"
    editors: list[str] = field(default_factory=list)  # "Apelido, Nome" (livros, atas)
    isbn: str = ""
    language: str = ""  # código ISO, ex. "en"
    date: str = ""  # data completa de publicação, "AAAA/MM/DD"
    source: str = "heurística"  # "crossref", "heurística", "manual" ou "revisto" (estimado e confirmado)


@dataclass
class Article:
    path: Path
    text: str = ""
    page_count: int = 0
    metadata: Metadata = field(default_factory=Metadata)
    needs_ocr: bool = False
    pages: list[str] = field(default_factory=list)  # texto de todas as páginas (pesquisa)
    ocr_used: bool = False
    key: str = ""  # impressão digital do ficheiro (ver store.file_key)
    auto_metadata: Metadata | None = None  # metadados antes das correções manuais
    error: str = ""
    error_kind: str = ""  # "protected", "damaged" ou "missing", quando se sabe
    top_terms: list[str] = field(default_factory=list)
    cluster: int = -1
    auto_cluster: "Cluster | None" = field(default=None, repr=False, compare=False)  # grupo da análise, se foi mudado à mão
    note: str = ""  # nota pessoal do investigador (guardada em notas.json)
    tags: list[str] = field(default_factory=list)  # etiquetas do investigador (etiquetas.json)
    duplicate_reason: str = ""  # preenchido quando o artigo tem duplicados na pasta
    duplicates: list["Article"] = field(default_factory=list, repr=False, compare=False)

    @property
    def display_title(self) -> str:
        return self.metadata.title or self.path.stem


@dataclass
class Cluster:
    id: int
    label: str
    terms: list[str]
    articles: list[Article] = field(default_factory=list)
    auto_label: str = ""  # nome automático, guardado quando o utilizador renomeia o grupo
    # Artigos cujo tema principal é outro mas que também pertencem a este (método «Tópicos»).
    secondary: list[Article] = field(default_factory=list)

    @property
    def all_articles(self) -> list[Article]:
        return self.articles + [a for a in self.secondary if a not in self.articles]

    @property
    def renamed(self) -> bool:
        return bool(self.auto_label) and self.label != self.auto_label
