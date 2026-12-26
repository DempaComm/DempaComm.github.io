"""Publication contracts for addressable references, revision dates and stable RSS IDs."""

import json
from pathlib import Path
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET

from dempa_site.catalog.metadata import collect_metadata
from dempa_site.features.lineage import _events, _rendered_timeline
from dempa_site.features.urysohn_catalogue import generate_urysohn_catalogue
from dempa_site.manifests.loader import load_manifest
from dempa_site.manifests.model import Paper
from dempa_site.site.feeds import rendered_feed
from dempa_site.site.pages.home import rendered_home_page
from dempa_site.site.sitemap import rendered_sitemap
from tests.test_rendering import paper


ROOT = Path(__file__).resolve().parents[1]


class ArchiveNavigationTest(unittest.TestCase):
    def test_lineage_orders_instants_and_uses_japanese_calendar_dates(self):
        base = paper("2026-11-01-01", "記事")
        value = base.to_dict()
        value["original_url"] = ""
        value["corrections"] = [
            {"kind": "addendum", "recorded_at": "2026-11-01T15:12:00Z", "summary": "翌日"},
            {"kind": "correction", "recorded_at": "2026-11-01T04:00:00Z", "summary": "同日"},
        ]
        item = Paper.from_dict(value, base.source_path)
        self.assertEqual(["数識電収で初出", "同日", "翌日"], [e["summary"] for e in _events(item)])
        self.assertIn(">2026-11-02</time>", _rendered_timeline(item))
        self.assertIn("電波通信で初出", _rendered_timeline(Paper.from_dict(
            dict(value, original_url="https://example.test/old/"), base.source_path)))

    def test_public_feed_keeps_original_id_and_groups_simultaneous_notes(self):
        base = paper("2025-11-01-01", "記事")
        value = base.to_dict()
        value["corrections"] = [
            {"kind": "correction", "recorded_at": "2026-11-01T16:05:00Z", "summary": "A & B"},
            {"kind": "addendum", "recorded_at": "2026-11-02T01:05:00+09:00", "summary": "補足"},
        ]
        item = Paper.from_dict(value, base.source_path)
        entries = [(base.source_path, item)]
        feed = ET.fromstring(rendered_feed(entries)).findall(".//item")
        self.assertEqual(2, len(feed))
        self.assertEqual(feed[1].findtext("link"), feed[1].findtext("guid"))
        self.assertEqual("false", feed[0].find("guid").get("isPermaLink"))
        self.assertIn("A & B ／ 補足", feed[0].findtext("description"))
        self.assertIn("#corrections-title", feed[0].findtext("link"))
        self.assertIn("2026-11-02", rendered_home_page(entries))
        self.assertIn("<lastmod>2026-11-02</lastmod>", rendered_sitemap(entries))

    def test_urysohn_catalogue_cites_real_entries_and_keeps_different_sections(self):
        path = ROOT / "papers/2026-11-13-01/paper.json"
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            generate_urysohn_catalogue(collect_metadata([(path, load_manifest(path))]), output)
            target = output / "papers/2026-11-13-01/catalogue"
            document = (target / "index.html").read_text()
            index = json.loads((target / "search.json").read_text())
        ids = {row["id"] for row in index}
        self.assertEqual(39 + 9 + 15 + 36, len(ids))
        self.assertTrue({"PR01", "AN01", "RE03", "AL01", "UR-B015", "O34"} <= ids)
        self.assertEqual(ids, set(re.findall(r'<article class="ur-entry" id="([^"]+)"', document)))
        record = next(row for row in index if row["id"] == "UR34")
        self.assertEqual("/papers/2026-11-13-01/catalogue/#UR34", record["href"])
        self.assertEqual("Über nulldimensionale Punktmengen", record["title"])
        self.assertNotIn(r"\cite", document)
        self.assertNotIn("/Users/", document)
