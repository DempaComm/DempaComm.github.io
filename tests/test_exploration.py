from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

from dempa_site.features.lineage import _events
from dempa_site.features.relation_graph import GRAPH_SCRIPT_PATH
from dempa_site.manifests.model import Paper
from dempa_site.site.pages.paper import rendered_paper_page
from dempa_site.site.cards import paper_card


class ExplorationPrivacyTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node.js is needed for JavaScript syntax")
    def test_relation_graph_javascript_has_valid_syntax(self) -> None:
        completed = subprocess.run(
            ["node", "--check", str(GRAPH_SCRIPT_PATH)],
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(0, completed.returncode, completed.stderr)

    def paper_value(self) -> dict:
        digest_a = "a" * 64
        digest_b = "b" * 64
        return {
            "schema_version": 1,
            "slug": "2026-07-27-01",
            "migration_record_id": "fixture:lineage",
            "legacy_slugs": [],
            "title": "系譜の試験",
            "published_at": "2026-07-27T12:00:00+09:00",
            "sequence": 1,
            "year": 2026,
            "kind": "単純なTeX",
            "math_section": "その他",
            "summary": "系譜の公開範囲を確認します。",
            "original_url": "",
            "order": 2026072701,
            "tags": ["数学"],
            "keywords": ["系譜"],
            "build": {"enabled": True, "engine": "lualatex", "root": "main.tex"},
            "files": [{
                "path": "main.tex",
                "role": "manuscript",
                "label": "TeX原稿",
                "public": True,
                "original_sha256": digest_a,
                "sha256": digest_b,
            }],
            "approved_changes": [{
                "approved_at": "2026-07-27T13:00:00+09:00",
                "reason": "公開用コピーから本名と本名名義サイトURLを含むコメント2行を削除",
                "files": [{
                    "path": "main.tex",
                    "from_sha256": digest_a,
                    "to_sha256": digest_b,
                }],
            }],
            "privacy_reviews": [],
        }

    def test_revision_link_uses_public_notes_and_the_japanese_calendar_date(self) -> None:
        value = self.paper_value()
        value["corrections"] = [{
            "kind": "correction", "recorded_at": "2026-07-27T16:00:00+00:00",
            "summary": "終頁を修正", "anchor": "",
        }]
        paper = Paper.from_dict(value, Path("papers/2026-07-27-01/paper.json"))
        for page in (rendered_paper_page(paper), paper_card(paper, "../", compact=True)):
            self.assertIn('datetime="2026-07-28"', page)
            self.assertLess(page.index(">PDFを読む<"), page.index("最終改訂"))
            self.assertIn("#corrections-title", page)
            self.assertNotIn(value["approved_changes"][0]["reason"], page)
        detail = rendered_paper_page(paper)
        self.assertLess(detail.index("終頁を修正"), detail.index("更新したファイル"))
        self.assertIn("TeX原稿", detail)

    def test_lineage_does_not_publish_internal_approval_reason(self) -> None:
        private_reason = "公開用コピーから本名と本名名義サイトURLを含むコメント2行を削除"
        value = self.paper_value()
        paper = Paper.from_dict(value, Path("papers/2026-07-27-01/paper.json"))
        events = _events(paper)

        self.assertNotIn(private_reason, str(events))
        self.assertEqual("公開原稿を改訂（1ファイル）", events[-1]["summary"])

    def test_lineage_derives_html_review_and_correction_events(self) -> None:
        value = self.paper_value()
        value["html_versions"] = [{
            "status": "approved",
            "generator": "LaTeXML",
            "generator_version": "0.8.8",
            "generated_at": "2026-07-27T14:00:00+09:00",
            "source_path": "main.tex",
            "source_sha256": "b" * 64,
            "path": "html/index.html",
            "label": "HTML版",
            "reviewed_at": "2026-07-27T15:00:00+09:00",
        }]
        value["corrections"] = [{
            "recorded_at": "2026-07-27T16:00:00+09:00",
            "kind": "addendum",
            "summary": "別証明を追記",
            "anchor": "#Thm1",
        }]
        paper = Paper.from_dict(value, Path("papers/2026-07-27-01/paper.json"))
        events = _events(paper)

        self.assertEqual(
            ["html", "html-review", "addendum"],
            [event["kind"] for event in events[-3:]],
        )
        self.assertEqual(
            "../papers/2026-07-27-01/html/index.html#Thm1",
            events[-1]["href"],
        )


if __name__ == "__main__":
    unittest.main()
