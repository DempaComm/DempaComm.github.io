"""Render the public sitemap for validated papers."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape as xml_escape

from dempa_site.catalog.metadata import grouped_tags
from dempa_site.config import MATH_SECTION_DETAILS, MATH_SECTIONS, MATH_TOPICS, SITE_URL
from dempa_site.manifests.model import Paper
from dempa_site.features.statements import KIND_LABELS
from dempa_site.site.cards import has_matsushima_errata, has_urysohn_catalogue
from dempa_site.site.revisions import public_revisions


def rendered_sitemap(
    selected: Sequence[tuple[Path, Paper]],
    statement_years: Sequence[str] = (),
) -> str:
    urls: list[tuple[str, str | None]] = [
        (f"{SITE_URL}/", None),
        (f"{SITE_URL}/archive/", None),
        (f"{SITE_URL}/math/", None),
        (f"{SITE_URL}/explore/", None),
        (f"{SITE_URL}/reading-paths/", None),
        (f"{SITE_URL}/search/", None),
        (f"{SITE_URL}/statements/", None),
        (f"{SITE_URL}/lineage/", None),
        (f"{SITE_URL}/graph/", None),
        (f"{SITE_URL}/tools/", None),
        (f"{SITE_URL}/kodama-nagami/", None),
        (f"{SITE_URL}/kodama-nagami/references/", None),
        (f"{SITE_URL}/kodama-nagami/correspondence/", None),
        (f"{SITE_URL}/kodama-nagami/afterword/", None),
        (f"{SITE_URL}/kodama-nagami/notes/", None),
    ]
    for year in sorted({str(paper.year) for _, paper in selected}, reverse=True):
        urls.append((f"{SITE_URL}/archive/{year}/", None))
    for kind in KIND_LABELS:
        urls.append((f"{SITE_URL}/statements/kinds/{kind}/", None))
    for year in sorted(set(statement_years), reverse=True):
        urls.append((f"{SITE_URL}/statements/years/{year}/", None))
    for section in MATH_SECTIONS:
        section_slug = MATH_SECTION_DETAILS[section]["slug"]
        urls.append((f"{SITE_URL}/math/{section_slug}/", None))
    for topic in MATH_TOPICS:
        urls.append((f"{SITE_URL}/math/topics/{topic.slug}/", None))
    for tag in grouped_tags(selected):
        urls.append((f"{SITE_URL}/tags/{quote(tag, safe='')}/", None))
    for _, manifest in selected:
        revisions = public_revisions(manifest)
        lastmod = manifest.published_at_text[:10]
        if revisions:
            lastmod = max(lastmod, revisions[0].date.date().isoformat())
        urls.append(
            (
                f"{SITE_URL}/papers/{quote(str(manifest['slug']), safe='')}/",
                lastmod,
            )
        )
        if has_urysohn_catalogue(manifest):
            urls.append((f"{SITE_URL}/papers/{manifest.slug}/catalogue/", lastmod))
        if has_matsushima_errata(manifest):
            urls.append((f"{SITE_URL}/papers/{manifest.slug}/by-page/", lastmod))
        for version in manifest.html_versions:
            urls.append(
                (
                    f"{SITE_URL}/papers/{quote(manifest.slug, safe='')}/"
                    f"{quote(str(Path(version.path).parent), safe='/')}/",
                    version.generated_at[:10],
                )
            )
    entries = []
    for location, last_modified in urls:
        lastmod = f"\n    <lastmod>{last_modified}</lastmod>" if last_modified else ""
        entries.append(
            f"""  <url>
    <loc>{xml_escape(location)}</loc>{lastmod}
  </url>"""
        )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{chr(10).join(entries)}
</urlset>
"""
