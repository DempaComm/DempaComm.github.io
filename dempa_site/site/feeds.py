"""Render the RSS feed for validated papers."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone
from email.utils import format_datetime
from itertools import groupby
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape as xml_escape

from dempa_site.config import SITE_TITLE_TOP, SITE_URL
from dempa_site.dates import parse_iso_datetime
from dempa_site.manifests.model import Paper
from dempa_site.site.revisions import public_revisions


def rendered_feed(selected: Sequence[tuple[Path, Paper]]) -> str:
    items: list[tuple[datetime, str]] = []
    for _, manifest in reversed(selected):
        published = parse_iso_datetime(manifest["published_at"])
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        slug = quote(str(manifest["slug"]), safe="")
        url = f"{SITE_URL}/papers/{slug}/"
        items.append((published,
            f"""    <item>
      <title>{xml_escape(str(manifest["title"]))}</title>
      <link>{url}</link>
      <guid isPermaLink="true">{url}</guid>
      <pubDate>{format_datetime(published)}</pubDate>
      <description>{xml_escape(str(manifest["summary"]))}</description>
    </item>"""
        ))
        for date, changes in groupby(public_revisions(manifest), key=lambda note: note.date):
            notes = list(changes)
            label = "・".join(dict.fromkeys(note.label for note in notes))
            summary = " ／ ".join(dict.fromkeys(note.summary for note in notes))
            # A reader subscribed before this change keeps the original item's
            # GUID. Each public revision has a stable identity of its own.
            items.append((date, f"""    <item>
      <title>【{label}】{xml_escape(manifest.title)}</title>
      <link>{url}#corrections-title</link>
      <guid isPermaLink="false">{url}#revision-{date.isoformat()}</guid>
      <pubDate>{format_datetime(date)}</pubDate>
      <description>{xml_escape(summary)}</description>
    </item>"""))
    items.sort(key=lambda pair: pair[0], reverse=True)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>{SITE_TITLE_TOP}</title>
    <link>{SITE_URL}/</link>
    <description>{SITE_TITLE_TOP}で公開する数学原稿とPDFの更新情報</description>
    <language>ja</language>
{chr(10).join(item for _, item in items)}
  </channel>
</rss>
"""
