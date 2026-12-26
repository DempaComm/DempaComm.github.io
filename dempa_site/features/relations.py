"""Describe a documented relationship from either manuscript's point of view."""

from dataclasses import dataclass
from html import escape

from dempa_site.catalog.metadata import SiteCatalog


# The source records the earlier work or the prerequisite as its target.
DIRECTIONS = {
    "sequel": ("前編", "続編"),
    "development": ("もとになった原稿", "発展"),
    "alternative-proof": ("別証明", "別証明"),
    "prerequisite": ("前提となる原稿", "応用"),
    "literature": ("関連文献", "関連文献"),
    "companion": ("併せて読む", "併せて読む"),
    "archive-history": ("ブログの沿革", "ブログの沿革"),
}


@dataclass(frozen=True)
class Related:
    slug: str
    title: str
    description: str


def related_by_paper(catalog: SiteCatalog) -> dict[str, list[Related]]:
    papers = {p.slug: p for _, p in catalog.selected}
    results = {slug: [] for slug in papers}
    for paper in papers.values():
        for relation in paper.relations:
            other = papers[relation.target_slug]
            labels = DIRECTIONS.get(relation.kind, (relation.kind, relation.kind))
            note = getattr(relation, "label", "")
            for source, target, label in ((paper, other, labels[0]), (other, paper, labels[1])):
                results[source.slug].append(Related(
                    target.slug, target.title, f"{label}　{note}" if note else label,
                ))
    return results


def rendered_related(related: list[Related], prefix: str, suffix: str = "") -> str:
    if not related:
        return ""
    links = "".join(
        f'<li><a href="{prefix}{escape(item.slug)}{suffix}">{escape(item.title)}</a>'
        f'<span>{escape(item.description)}</span></li>' for item in related
    )
    return f'<h3>関連する原稿</h3><ul class="lineage-relations">{links}</ul>'
