"""Artigos mudados de grupo à mão (0.21.0).

O agrupamento é refeito a cada análise, por isso guarda-se com que artigos o investigador quis juntar
cada artigo mudado (``movidos.json``), e não o número nem o nome do grupo. Na análise seguinte, o artigo
vai para o grupo onde estiver pelo menos metade deles.
"""

from __future__ import annotations

from .clustering import NO_TEXT_LABEL
from .i18n import tr
from .models import Article, Cluster
from .store import GROUP_MATCH_THRESHOLD


def is_unread(cluster: Cluster) -> bool:
    """O grupo dos PDFs por ler não é um tema: não se mudam artigos para lá."""
    return tr(NO_TEXT_LABEL) in (cluster.label, cluster.auto_label)


def renumber(clusters: list[Cluster]) -> None:
    for i, c in enumerate(clusters):
        c.id = i
        for a in c.articles:
            a.cluster = i


def drop_empty(clusters: list[Cluster]) -> list[Cluster]:
    """Tira os grupos sem artigos próprios e acerta os números. Devolve os retirados."""
    emptied = [c for c in clusters if not c.articles]
    clusters[:] = [c for c in clusters if c.articles]
    renumber(clusters)
    return emptied


def _place(article: Article, target: Cluster, clusters: list[Cluster]) -> bool:
    current = next((c for c in clusters if any(a is article for a in c.articles)), None)
    if current is target:
        return False
    if current is not None:
        current.articles[:] = [a for a in current.articles if a is not article]
        if article.auto_cluster is None:
            article.auto_cluster = current
    target.articles.append(article)
    target.secondary[:] = [a for a in target.secondary if a is not article]
    if article.auto_cluster is target:
        article.auto_cluster = None  # voltou ao grupo da análise
    return True


def move_articles(articles: list[Article], target: Cluster | None, clusters: list[Cluster],
                  everything: list[Article], store) -> tuple[list[Article], bool]:
    """Muda artigos para ``target``, ou para o grupo automático de cada um se for ``None``.

    Cópias do mesmo ficheiro mudam juntas, porque na análise seguinte não se distinguem. Devolve os
    artigos mudados e se foi possível guardar em disco.
    """
    keys = {a.key for a in articles if a.key}
    chosen = [a for a in everything if a.key in keys or any(a is b for b in articles)]
    moved: list[Article] = []
    for a in chosen:
        goal = target or a.auto_cluster
        if goal is None:
            continue
        if not any(c is goal for c in clusters):
            clusters.append(goal)  # o grupo tinha ficado vazio e fora retirado
        if _place(a, goal, clusters):
            moved.append(a)
    records: dict[str, list[str] | None] = {}
    moved_ids = {id(a) for a in moved}
    for a in moved:
        if not a.key:
            continue
        goal = next(c for c in clusters if any(b is a for b in c.articles))
        # Os que já lá estavam é que identificam o grupo na próxima análise.
        anchors = {b.key for b in goal.articles if b.key and id(b) not in moved_ids and b.auto_cluster is None}
        others = {b.key for b in goal.articles if b.key and b.key != a.key}
        records[a.key] = None if a.auto_cluster is None else sorted(anchors or others)
    ok = store.save_moves(records) if records else True
    drop_empty(clusters)
    return moved, ok


def apply_moves(clusters: list[Cluster], store, only: list[Article] | None = None) -> int:
    """Repõe as mudanças guardadas depois de uma análise. ``only``: só estes artigos (PDFs novos)."""
    saved = store.moves()
    if not saved:
        return 0
    members = [{a.key for a in c.articles if a.key} for c in clusters]
    wanted = {id(a) for a in only} if only is not None else None
    n = 0
    for a in [a for c in clusters for a in c.articles if a.key in saved]:
        if wanted is not None and id(a) not in wanted:
            continue
        present = [saved[a.key] & m for m in members]
        total = sum(len(p) for p in present)
        if not total:
            continue
        best = max(range(len(clusters)), key=lambda i: len(present[i]))
        if len(present[best]) / total >= GROUP_MATCH_THRESHOLD and not is_unread(clusters[best]):
            n += _place(a, clusters[best], clusters)
    if n:
        drop_empty(clusters)
    return n
