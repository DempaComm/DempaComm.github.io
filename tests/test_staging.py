from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.support import prepare_styles

from dempa_site.catalog.metadata import collect_metadata, rendered_keywords
from dempa_site.errors import PaperToolError
from dempa_site.features import FunctionFeature
from dempa_site.features.registry import SITE_FEATURES
from dempa_site.files import sha256_file, write_json
from dempa_site.manifests.model import Paper
from dempa_site.paths import RepositoryPaths
from dempa_site.site.links import local_link_errors
from dempa_site.site.rendering import rendered_home_page
from dempa_site.site.staging import (
    StageContext,
    StageFeature,
    check_generated_links,
    copy_public_files,
    generate_discovery_files,
    generate_static_pages,
    stage_site,
    validate_stage_sources,
)


class StagingPipelineTest(unittest.TestCase):
    CORE_FEATURE_NAMES = {
        "reading-paths",
        "lineage",
        "relation-graph",
        "explore",
        "statements",
        "github-tools",
        "kodama-nagami",
        "matsushima-errata",
        "urysohn-catalogue",
    }

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.paths = RepositoryPaths(self.root)
        paper_dir = self.root / "papers" / "2026-07-22-01"
        paper_dir.mkdir(parents=True)
        source = paper_dir / "source.tex"
        source.write_bytes(b"\\documentclass{article}\n")
        digest = sha256_file(source)
        manifest_data = {
            "schema_version": 1,
            "slug": "2026-07-22-01",
            "migration_record_id": "fixture:0000000000000001",
            "legacy_slugs": [],
            "title": "公開処理の試験原稿",
            "published_at": "2026-07-22T12:00:00+09:00",
            "sequence": 1,
            "year": 2026,
            "kind": "単純なTeX",
            "math_section": "その他",
            "summary": "公開処理を段階別に検査する原稿です。",
            "original_url": "",
            "order": 2026072201,
            "tags": ["数学", "試験"],
            "keywords": ["公開処理"],
            "build": {"enabled": False, "engine": "", "root": None},
            "files": [
                {
                    "path": "source.tex",
                    "role": "manuscript",
                    "label": "TeX原稿",
                    "public": True,
                    "original_sha256": digest,
                    "sha256": digest,
                }
            ],
            "approved_changes": [],
            "privacy_reviews": [],
        }
        manifest_path = paper_dir / "paper.json"
        write_json(manifest_path, manifest_data)
        self.paper = Paper.from_dict(manifest_data, manifest_path)
        self.selected = [(manifest_path, self.paper)]
        self.paths.index.write_text(
            rendered_home_page(self.selected), encoding="utf-8"
        )
        (paper_dir / "keywords.txt").write_text(
            rendered_keywords(self.paper), encoding="utf-8"
        )
        prepare_styles(self.root)
        (self.root / "search.js").write_text("// fixture\n", encoding="utf-8")
        (self.root / "full-text-search.js").write_text(
            "// full-text fixture\n", encoding="utf-8"
        )
        (self.root / "statements.js").write_text(
            "// statements fixture\n", encoding="utf-8"
        )
        for asset in (
            "favicon.ico",
            "favicon-16.png",
            "favicon-32.png",
            "apple-touch-icon.png",
            "icon-192.png",
            "icon-512.png",
            "og-image.png",
        ):
            (self.root / asset).write_bytes(b"fixture")
        (self.root / "site.webmanifest").write_text("{}", encoding="utf-8")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def custom_results(self, report):
        return [
            result
            for result in report.feature_results
            if result.name not in self.CORE_FEATURE_NAMES
        ]

    def test_publication_stages_can_be_run_and_checked_independently(self) -> None:
        validate_stage_sources(self.paths, self.selected)
        catalog = collect_metadata(self.selected)
        self.assertEqual((self.paper,), catalog.tags["試験"])
        self.assertEqual((self.paper,), catalog.math_sections["その他"])

        working = self.root / "working"
        working.mkdir()
        context = StageContext(
            self.paths, self.root / "_site", working, catalog
        )
        generate_static_pages(context)
        self.assertTrue((working / "archive" / "index.html").is_file())
        self.assertTrue(
            (working / "papers" / self.paper.slug / "index.html").is_file()
        )
        self.assertFalse((working / "styles.css").exists())
        self.assertFalse((working / "feed.xml").exists())

        copy_public_files(context)
        self.assertTrue((working / "styles.css").is_file())
        self.assertTrue(
            (working / "papers" / self.paper.slug / "source.tex").is_file()
        )
        self.assertFalse((working / "feed.xml").exists())

        generate_discovery_files(context)
        self.assertTrue((working / "feed.xml").is_file())
        self.assertTrue((working / "sitemap.xml").is_file())
        summaries = json.loads(
            (working / "papers-summary.json").read_text(encoding="utf-8")
        )
        self.assertEqual(1, summaries["schema_version"])
        self.assertEqual(self.paper.slug, summaries["papers"][0]["slug"])
        self.assertEqual(["数学", "試験"], summaries["papers"][0]["tags"])
        discovery_script = (working / "discovery.js").read_text(encoding="utf-8")
        self.assertIn("断片ではないもの", discovery_script)
        check_generated_links(context)
        self.assertEqual([], local_link_errors(working))

    def test_catalog_given_to_features_is_deeply_read_only(self) -> None:
        selected = list(self.selected)
        catalog = collect_metadata(selected)
        selected.clear()

        self.assertEqual((self.selected[0],), catalog.selected)
        with self.assertRaises(TypeError):
            catalog.tags["new"] = ()
        with self.assertRaises(TypeError):
            catalog.tags["試験"][0] = self.paper

    def test_optional_feature_failure_keeps_the_basic_site(self) -> None:
        destination = self.root / "_site"
        destination.mkdir()
        (destination / "old-site.txt").write_text("old", encoding="utf-8")

        def failing_optional(catalog, output: Path) -> None:
            self.assertEqual(1, len(catalog.selected))
            (output / "derived").mkdir()
            (output / "derived" / "partial.html").write_text(
                "partial", encoding="utf-8"
            )
            raise RuntimeError("converter unavailable")

        report = stage_site(
            self.paths,
            self.selected,
            destination,
            [
                StageFeature(
                    name="html-conversion",
                    generate=failing_optional,
                    paper_slug=self.paper.slug,
                )
            ],
        )

        self.assertFalse((destination / "old-site.txt").exists())
        self.assertTrue(
            (destination / "papers" / self.paper.slug / "index.html").is_file()
        )
        self.assertFalse((destination / "derived").exists())
        result = self.custom_results(report)[0]
        self.assertEqual("failed", result.status)
        self.assertEqual(self.paper.slug, result.paper_slug)
        self.assertIn("converter unavailable", result.error)

    def test_required_feature_failure_does_not_replace_existing_site(self) -> None:
        destination = self.root / "_site"
        destination.mkdir()
        marker = destination / "published-site.txt"
        marker.write_text("still published", encoding="utf-8")

        def failing_required(_catalog, output: Path) -> None:
            (output / "partial.html").write_text("partial", encoding="utf-8")
            raise RuntimeError("required generator failed")

        with self.assertRaisesRegex(PaperToolError, "required site feature failed"):
            stage_site(
                self.paths,
                self.selected,
                destination,
                [StageFeature("required-index", failing_required, required=True)],
            )

        self.assertEqual("still published", marker.read_text(encoding="utf-8"))
        self.assertEqual(
            [],
            list(self.root.glob("._site.stage-*")),
            "failed working directories must be removed",
        )
        self.assertEqual(
            [],
            list(self.root.glob("._site.required-index-*")),
            "failed feature directories must be removed",
        )

    def test_disabled_feature_does_not_block_basic_or_other_features(self) -> None:
        destination = self.root / "_site"

        def must_not_run(_catalog, _output: Path) -> None:
            self.fail("a disabled feature must not be generated")

        def active_feature(_catalog, output: Path) -> None:
            target = output / "extras" / "active.txt"
            target.parent.mkdir(parents=True)
            target.write_text("active", encoding="utf-8")

        report = stage_site(
            self.paths,
            self.selected,
            destination,
            [
                FunctionFeature("disabled-index", must_not_run, enabled=False),
                FunctionFeature("active-index", active_feature),
            ],
        )

        self.assertTrue((destination / "index.html").is_file())
        self.assertEqual(
            "active",
            (destination / "extras" / "active.txt").read_text(encoding="utf-8"),
        )
        self.assertEqual(
            ["disabled", "generated"],
            [result.status for result in self.custom_results(report)],
        )

    def test_normal_stage_uses_the_central_feature_registry(self) -> None:
        destination = self.root / "_site"

        def registered_feature(_catalog, output: Path) -> None:
            (output / "registered.txt").write_text("registered", encoding="utf-8")

        with patch(
            "dempa_site.site.staging.configured_features",
            return_value=(
                *SITE_FEATURES,
                FunctionFeature("registered", registered_feature),
            ),
        ):
            report = stage_site(self.paths, self.selected, destination)

        self.assertEqual(
            "registered",
            (destination / "registered.txt").read_text(encoding="utf-8"),
        )
        registered = next(
            result for result in report.feature_results
            if result.name == "registered"
        )
        self.assertEqual("generated", registered.status)

    def test_optional_validation_failure_does_not_run_or_block_next_feature(
        self,
    ) -> None:
        destination = self.root / "_site"

        def reject_catalog(_catalog) -> None:
            raise ValueError("missing relation metadata")

        def rejected_generator(_catalog, _output: Path) -> None:
            self.fail("generation must not run after failed validation")

        def fallback_generator(_catalog, output: Path) -> None:
            (output / "fallback.txt").write_text("ok", encoding="utf-8")

        report = stage_site(
            self.paths,
            self.selected,
            destination,
            [
                FunctionFeature(
                    "relation-check",
                    rejected_generator,
                    validator=reject_catalog,
                ),
                FunctionFeature("fallback", fallback_generator),
            ],
        )

        failed, generated = self.custom_results(report)
        self.assertEqual(("failed", "validation"), (failed.status, failed.phase))
        self.assertIn("missing relation metadata", failed.error)
        self.assertEqual("generated", generated.status)
        self.assertEqual("ok", (destination / "fallback.txt").read_text())

    def test_optional_feature_cannot_replace_basic_site_files(self) -> None:
        destination = self.root / "_site"

        def colliding_feature(_catalog, output: Path) -> None:
            (output / "index.html").write_text("replacement", encoding="utf-8")

        def independent_feature(_catalog, output: Path) -> None:
            (output / "independent.txt").write_text("ok", encoding="utf-8")

        report = stage_site(
            self.paths,
            self.selected,
            destination,
            [
                FunctionFeature("collision", colliding_feature),
                FunctionFeature("independent", independent_feature),
            ],
        )

        self.assertNotEqual(
            "replacement", (destination / "index.html").read_text(encoding="utf-8")
        )
        self.assertEqual("ok", (destination / "independent.txt").read_text())
        self.assertEqual(
            ["failed", "generated"],
            [result.status for result in self.custom_results(report)],
        )


if __name__ == "__main__":
    unittest.main()
