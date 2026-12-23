"""Renomear os PDFs a partir dos metadados, com um padrão configurável (0.16.0).

O padrão usa campos entre chavetas, por exemplo ``{autor}_{ano}_{titulo}``:

* ``{autor}``: apelido do 1.º autor;
* ``{autores}``: Silva, Silva_Costa ou Silva_et_al (3 ou mais autores);
* ``{ano}``, ``{titulo}`` (até 8 palavras), ``{titulo_completo}``, ``{revista}``.

Os campos vazios desaparecem com o separador que os acompanha. Os nomes são válidos no
Windows (sem ``<>:"/\\|?*``, nomes reservados, pontos ou espaços no fim) e o caminho completo
fica abaixo dos 260 caracteres. As correções, notas e etiquetas não se perdem: estão
ligadas ao conteúdo do PDF, não ao nome.
"""

from __future__ import annotations

import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from .models import Article

DEFAULT_PATTERN = "{autor}_{ano}_{titulo}"
PRESETS = [
    "{autor}_{ano}_{titulo}",
    "{autores}_{ano}_{titulo}",
    "{ano}_{autor}_{titulo}",
    "{autor} ({ano}) {titulo}",
    "{autor}_{ano}_{revista}",
]
FIELDS = ("autor", "autores", "ano", "titulo", "titulo_completo", "revista")
TITLE_WORDS = 8
MAX_NAME = 120  # caracteres do nome, sem «.pdf»
MAX_PATH = 250  # o Windows clássico não aceita caminhos com 260 ou mais

_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
_FIELD_RE = re.compile(r"\{(\w+)\}")
_SEPS = "_- ."


def _ascii(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()


def _clean(text: str) -> str:
    text = _INVALID.sub(" ", text or "")
    return re.sub(r"\s+", " ", text).strip()


def _surname(name: str) -> str:
    name = _clean(name)
    if "," in name:
        return name.split(",", 1)[0].strip()
    return name.split(" ")[-1] if name else ""


def field_values(article: Article) -> dict[str, str]:
    m = article.metadata
    surnames = [s for s in (_surname(a) for a in m.authors) if s]
    if len(surnames) >= 3:
        authors = f"{surnames[0]}_et_al"
    else:
        authors = "_".join(surnames)
    year = (re.search(r"\d{4}", m.year or "") or re.search(r"\d{4}", m.date or ""))
    title = _clean(re.sub(r"[.:;?!]+\s.*$", "", m.title or ""))  # sem o subtítulo
    words = title.split(" ")
    return {
        "autor": surnames[0] if surnames else "",
        "autores": authors,
        "ano": year.group() if year else "",
        "titulo": " ".join(words[:TITLE_WORDS]) if title else "",
        "titulo_completo": _clean(m.title),
        "revista": _clean(m.journal),
    }


def unknown_fields(pattern: str) -> list[str]:
    return [f for f in _FIELD_RE.findall(pattern) if f not in FIELDS]


def format_name(article: Article, pattern: str = DEFAULT_PATTERN, ascii_only: bool = False,
                max_len: int = MAX_NAME) -> str:
    """Nome novo (sem extensão) ou "" se os metadados não chegam (sem título nem autor)."""
    values = field_values(article)
    if not (values["titulo"] or values["autor"]) or not any(f in FIELDS for f in _FIELD_RE.findall(pattern)):
        return ""
    if ascii_only:
        values = {k: _ascii(v) for k, v in values.items()}
    # Campos vazios desaparecem com o separador que os antecede (e os parênteses à volta).
    name = _FIELD_RE.sub(lambda m: values.get(m.group(1), "") or "\x00", pattern)
    name = re.sub(r"[_\-\s.]*\(?\s*\x00\s*\)?", "", name)
    name = re.sub(r"\(\s*\)", "", name)  # «()» de um campo vazio
    if ascii_only:
        name = re.sub(r"[^A-Za-z0-9_\-().]+", "_", name)
    name = _clean(name)
    name = re.sub(r"([_\-])\1+", r"\1", name)
    name = name.strip(_SEPS)
    if len(name) > max_len:
        name = name[:max_len].rsplit(" ", 1)[0] if " " in name[:max_len] else name[:max_len]
        name = name.rstrip(_SEPS)
    if not name or name.lower() in _RESERVED:
        return ""
    return name


@dataclass
class RenamePlan:
    article: Article
    old: Path
    new: Path
    status: str  # "rename", "same" (já tem o nome), "skip" (metadados insuficientes)

    @property
    def changes(self) -> bool:
        return self.status == "rename"


def plan_renames(articles: list[Article], pattern: str = DEFAULT_PATTERN, ascii_only: bool = False) -> list[RenamePlan]:
    """Nomes novos para cada PDF, sem colisões entre si nem com ficheiros que já existem."""
    moving = {a.path.resolve() for a in articles}
    taken: dict[Path, set[str]] = {}  # pasta -> nomes ocupados (minúsculas: o Windows não distingue)

    def occupied(folder: Path) -> set[str]:
        if folder not in taken:
            try:
                names = {p.name.lower() for p in folder.iterdir() if p.resolve() not in moving}
            except OSError:
                names = set()
            taken[folder] = names
        return taken[folder]

    bases: list[str] = []
    for art in articles:
        base = "" if art.error else format_name(art, pattern, ascii_only)
        room = MAX_PATH - len(str(art.path.parent)) - len(".pdf") - len(" (99)") - 1
        if base and room < 10:
            base = ""
        bases.append(base[:room].rstrip(_SEPS) if base else "")
    # Quem fica com o nome que tem (sem metadados, ou já com o nome certo) ocupa-o primeiro.
    keep = [not base or art.path.name.lower() == f"{base}.pdf".lower() for art, base in zip(articles, bases)]
    for art, k in zip(articles, keep):
        if k:
            occupied(art.path.parent).add(art.path.name.lower())
    plans: list[RenamePlan] = []
    for art, base, k in zip(articles, bases, keep):
        old = art.path
        if not base:
            plans.append(RenamePlan(art, old, old, "skip"))
            continue
        if k and old.name == f"{base}.pdf":
            plans.append(RenamePlan(art, old, old, "same"))
            continue
        names = occupied(old.parent)
        names.discard(old.name.lower()) if k else None  # só muda maiúsculas: o nome é dele
        name, n = f"{base}.pdf", 2
        while name.lower() in names:
            name, n = f"{base} ({n}).pdf", n + 1
        names.add(name.lower())
        new = old.parent / name
        plans.append(RenamePlan(art, old, new, "same" if new.name == old.name else "rename"))
    return plans


@dataclass
class RenameResult:
    renamed: list[tuple[Article, Path, Path]]
    failed: list[tuple[Article, str]]


def _free_name(path: Path) -> Path:
    """``path`` ou, se já existir, «nome (2).pdf», «nome (3).pdf»…"""
    candidate, n = path, 2
    while candidate.exists():
        candidate, n = path.with_name(f"{path.stem} ({n}){path.suffix}"), n + 1
    return candidate


def _move(old: Path, new: Path) -> None:
    """Muda o nome sem nunca substituir outro ficheiro."""
    if new.exists() and not os.path.samefile(old, new):
        raise FileExistsError(f"{new.name}: já existe")
    if old.name.lower() == new.name.lower() and old.parent == new.parent:
        # Só muda maiúsculas/minúsculas: no Windows é preciso passar por um nome temporário.
        tmp = _free_name(old.with_name(old.name + ".renomear.tmp"))
        os.rename(old, tmp)
        try:
            os.rename(tmp, new)
        except OSError:
            os.rename(tmp, old)
            raise
    else:
        os.rename(old, new)


def _rename_all(plans: list[RenamePlan]) -> RenameResult:
    """Executa as mudanças de nome, incluindo trocas (A↔B) e cadeias (A→B→C).

    Os ficheiros cujo nome antigo é o nome novo de outro saem primeiro do caminho. Antes de dar
    qualquer nome definitivo confirma-se que todos os destinos ficaram livres: se um ficheiro não
    puder ser mudado (aberto noutro programa), quem dependia dele volta ao nome que tinha.
    """
    targets = {p.new.resolve() for p in plans}
    staged: list[tuple[RenamePlan, Path]] = []
    renamed: list[tuple[Article, Path, Path]] = []
    failed: list[tuple[Article, str]] = []
    for p in plans:
        src = p.old
        if src.resolve() in targets:
            tmp = _free_name(src.with_name(src.name + ".renomear.tmp"))
            try:
                os.rename(src, tmp)
                src = tmp
            except OSError as exc:
                failed.append((p.article, str(exc)))
                continue
        staged.append((p, src))

    def give_up(p: RenamePlan, src: Path, why: str) -> None:
        failed.append((p.article, why))
        if src != p.old:
            back = _free_name(p.old)
            try:
                os.rename(src, back)
            except OSError:
                back = src
            p.article.path = back

    blocked = True
    while blocked:
        blocked = [(p, src) for p, src in staged
                   if p.new.exists() and not (src.exists() and os.path.samefile(src, p.new))]
        for p, src in blocked:
            give_up(p, src, f"{p.new.name}: já existe")
        staged = [s for s in staged if s not in blocked]
    for p, src in staged:
        try:
            _move(src, p.new)
        except OSError as exc:
            give_up(p, src, str(exc))
            continue
        renamed.append((p.article, p.old, p.new))
        p.article.path = p.new
    return RenameResult(renamed, failed)


def apply_renames(plans: list[RenamePlan], store=None) -> RenameResult:
    """Renomeia os ficheiros, atualiza ``article.path`` e os registos locais. Nada é apagado."""
    result = _rename_all([p for p in plans if p.changes])
    if store is not None and result.renamed:
        store.update_file_paths({a.key: new for a, _old, new in result.renamed if a.key})
        store.save_rename_batch([(old, new) for _a, old, new in result.renamed])
    return result


def undo_renames(store, articles: list[Article] | None = None) -> RenameResult:
    """Desfaz a última renomeação guardada. Os ficheiros que entretanto mudaram ficam como estão.

    Os que não foi possível repor (abertos noutro programa) continuam guardados, para tentar de novo.
    """
    by_path = {a.path.resolve(): a for a in (articles or [])}
    plans, missing = [], []
    for old, new in store.last_rename_batch():
        art = by_path.get(new.resolve()) or Article(path=new)
        if new.exists():
            plans.append(RenamePlan(art, new, old, "rename"))
        else:
            missing.append((art, f"{new.name}: não existe"))
    result = _rename_all(plans)
    if result.renamed:
        store.update_file_paths({a.key: old for a, _new, old in result.renamed if a.key})
    done = {id(a) for a, _new, _old in result.renamed}
    left = [(p.new, p.old) for p in plans if id(p.article) not in done and p.old.exists()]
    if left:
        store.save_rename_batch(left)
    else:
        store.clear_rename_batch()
    return RenameResult(result.renamed, missing + result.failed)
