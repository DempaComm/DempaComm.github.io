import json
import re
import tempfile
import unittest
from pathlib import Path

from dempa_site.catalog.metadata import collect_metadata
from dempa_site.features.matsushima_errata import generate_matsushima_errata
from dempa_site.manifests.model import Paper

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "papers/2026-11-08-01"


class ErrataPageTest(unittest.TestCase):
    def test_all_issues_have_one_canonical_anchor_and_keep_the_published_judgment(self):
        source = PAPER / "paper.json"
        paper = Paper.from_dict(json.loads(source.read_bytes()), source)
        issues = json.loads((PAPER / "ERRATA.json").read_bytes())["issues"]
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            generate_matsushima_errata(collect_metadata([(source, paper)]), directory)
            reader = directory / "papers" / paper.slug / "by-page"
            pages = {int(file.parent.name): file.read_text() for file in reader.glob("[0-9]*/index.html")}
            ids = [key for page in pages.values() for key in re.findall(r'<article class="erratum" id="([^"]+)"', page)]
            self.assertCountEqual(ids, [issue["id"] for issue in issues])
            records = json.loads((reader / "search.json").read_text())
            self.assertCountEqual(ids, [row["id"] for row in records])
            expected = [(number, identifier) for number, page in pages.items()
                        for identifier in re.findall(r'href="\.\./\d+/#(MATS-\d+)"', page)]
            indexed = [(number, row["id"]) for row in records for number in row.get("mentioned_pages", [])]
            self.assertIn((222, "MATS-0285"), indexed)
            self.assertCountEqual(indexed, expected)
            self.assertIn("/papers/2026-11-08-01/by-page/4/#MATS-0001", [row["href"] for row in records])
            for issue in issues:
                page = pages[issue["printed_page"]]
                self.assertIn(f'id="{issue["id"]}"', page)
                self.assertIn(issue["display_status"], page)
            self.assertIn("局所連結性", pages[4])
            self.assertIn("条件・解釈を要確認", pages[4])
            self.assertIn("条件を区別する反例", pages[4])
            self.assertIn("§1", pages[4])
            self.assertIn("<math", pages[4])
            self.assertIn('../191/#MATS-0170', pages[195])
