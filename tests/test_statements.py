from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from dempa_site.catalog.metadata import collect_metadata
from dempa_site.features import statements as statements_feature
from dempa_site.features.statements import generate_statements, indexed_statements
from dempa_site.features.statement_text import StatementParser, statement_body, statement_content
from dempa_site.features.paper_capabilities import paper_capabilities
from dempa_site.manifests.model import Paper


class StatementIndexTest(unittest.TestCase):
    def test_new_categories_in_both_languages(self):
        for label, kind in (("事実", "fact"), ("例", "example"), ("注意", "remark"),
                            ("構成", "construction"), ("予想", "conjecture"), ("問題", "problem")):
            self.assertEqual(kind, statements_feature._kind_from_title(label + " 1."))
            self.assertEqual(kind, statements_feature._kind_from_title(kind.title() + " 1."))

    def prepared_catalog(self, root: Path):
        paper_dir = root / "papers" / "2026-07-28-01"
        html_dir = paper_dir / "html"
        html_dir.mkdir(parents=True)
        (html_dir / "index.html").write_text(
            """<!doctype html><html><body>
<div id="Thm1" class="ltx_theorem ltx_theorem_thm"><h6 class="ltx_title ltx_title_theorem"><span>定理 1</span> (名前付き).</h6><p>本文</p></div>
<div id="Def2" class="ltx_theorem ltx_theorem_df"><h6 class="ltx_title_theorem">定義 2.</h6></div>
<div id="Prop3" class="ltx_theorem ltx_theorem_prop"><h6 class="ltx_title_theorem">命題 3.</h6></div>
<div id="Ex4" class="ltx_theorem ltx_theorem_exam"><h6 class="ltx_title_theorem">例 4.</h6></div>
<div id="Lem5" class="ltx_theorem ltx_theorem_lem"><h6 class="ltx_title_theorem">補題 5.</h6></div>
<div id="Cor6" class="ltx_theorem ltx_theorem_cor"><h6 class="ltx_title_theorem">系 6.</h6></div>
<div id="Lem7" class="ltx_theorem ltx_theorem_custom"><h6 class="ltx_title_theorem">Lemma 7 (Tube lemma).</h6></div>
<div id="Cor8" class="ltx_theorem ltx_theorem_custom"><h6 class="ltx_title_theorem">Corollary 8.</h6></div>
</body></html>""",
            encoding="utf-8",
        )
        value = {
            "schema_version": 2,
            "slug": "2026-07-28-01",
            "migration_record_id": "fixture:statements",
            "legacy_slugs": [],
            "title": "索引試験",
            "published_at": "2026-07-28T12:00:00+09:00",
            "sequence": 1,
            "year": 2026,
            "kind": "単純なTeX",
            "math_section": "その他",
            "summary": "索引の試験です。",
            "original_url": "",
            "order": 2026072801,
            "tags": ["数学"],
            "keywords": ["索引"],
            "build": {"enabled": False, "engine": ""},
            "files": [],
            "approved_changes": [],
            "privacy_reviews": [],
            "html_versions": [{
                "status": "approved",
                "generator": "LaTeXML",
                "generator_version": "0.8.8",
                "generated_at": "2026-07-28T12:00:00+09:00",
                "source_path": "main.tex",
                "source_sha256": "a" * 64,
                "path": "html/index.html",
                "label": "HTML版",
                "reviewed_at": "2026-07-28T12:00:00+09:00",
            }],
            "statements": [{
                "identifier": "Ex4",
                "kind": "counterexample",
                "title": "反例 4（手動補正）",
                "anchor": "#Ex4",
            }],
        }
        manifest_path = paper_dir / "paper.json"
        manifest_path.write_text(json.dumps(value), encoding="utf-8")
        paper = Paper.from_dict(value, manifest_path)
        return collect_metadata([(manifest_path, paper)])

    def test_searchable_claim_excludes_proof_note_and_neighbours(self) -> None:
        parser = StatementParser()
        parser.feed("""<div class="ltx_theorem"><h6 class="ltx_title_theorem">定理 1</h6>
        <p>式<math alttext="x^2"><msup id="m1"><mi>x</mi><mn>2</mn></msup></math>
        と参照<math><mtext><a href="#ex"><span>(1)</span></a></mtext></math>を得る．
        <span class="ltx_note">脚注の語</span>次の文も検索できる。</p>
        <div class="ltx_proof">証明の語</div></div><p>次の原稿</p>""")
        text, excerpt = statement_body(parser.trees[0])
        self.assertIn("次の文も検索できる", text)
        for word in ("定理 1", "脚注の語", "証明の語", "次の原稿"):
            self.assertNotIn(word, text)
        self.assertIn("<msup>", excerpt)
        self.assertIn("<mtext>(1)</mtext>", excerpt)
        self.assertNotIn('href="#ex"', excerpt)
        self.assertNotIn('id="m1"', excerpt)
        self.assertNotIn("次の文", excerpt)

    def test_math_spans_follow_javascript_offsets_beyond_the_excerpt(self):
        parser = StatementParser()
        parser.feed('<div class="ltx_theorem"><p>𝑋 についての主張．</p>'
                    '<p>  さらに <math id="bad" alttext="x^2"><msup><mi>x</mi><mn>2</mn></msup></math>'
                    ' と <math><mi>𝑌</mi></math> をとる．</p></div>')
        text, excerpt, spans = statement_content(parser.trees[0])
        self.assertNotIn("msup", excerpt)
        raw = text.encode("utf-16-le")
        self.assertEqual(["x^2", "𝑌"], [raw[2*i:2*j].decode("utf-16-le") for i, j, _ in spans])
        self.assertNotIn("bad", spans[0][2])
        self.assertIn("<msup>", spans[0][2])

    def test_statement_sort_uses_document_positions_even_with_opaque_anchors(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalog = self.prepared_catalog(Path(temporary))
            path, paper = catalog.selected[0]
            document = path.parent / paper.html_version.path
            document.write_text(document.read_text().replace("Lem5", "S2.Lem8").replace("Lem7", "S2.Lem31"))
            self.assertEqual(["S2.Lem8", "S2.Lem31"], [
                row.identifier for row in indexed_statements(catalog) if row.kind == "lemma"
            ])

    def test_extracts_six_kinds_and_applies_manual_override(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            catalog = self.prepared_catalog(Path(temporary))
            statements = indexed_statements(catalog)

        self.assertEqual(
            {"theorem", "definition", "proposition", "lemma", "corollary", "counterexample"},
            {item.kind for item in statements},
        )
        self.assertEqual(8, len(statements))
        self.assertEqual({"Lem5", "Lem7"}, {s.identifier for s in statements if s.kind == "lemma"})
        self.assertEqual({"Cor6", "Cor8"}, {s.identifier for s in statements if s.kind == "corollary"})
        counterexample = next(item for item in statements if item.kind == "counterexample")
        self.assertEqual("manual", counterexample.source)
        self.assertEqual("反例 4（手動補正）", counterexample.title)

    def test_generates_html_and_machine_readable_index(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            catalog = self.prepared_catalog(root)
            output = root / "_site"
            output.mkdir()
            generate_statements(catalog, output)
            rendered = (output / "statements" / "index.html").read_text(
                encoding="utf-8"
            )
            theorem_page = (
                output / "statements" / "kinds" / "theorem" / "index.html"
            ).read_text(encoding="utf-8")
            year_page = (
                output / "statements" / "years" / "2026" / "index.html"
            ).read_text(encoding="utf-8")
            data = json.loads(
                (output / "statements" / "statements.json").read_text(
                    encoding="utf-8"
                )
            )

        self.assertIn("定理・定義・反例などの索引", rendered)
        self.assertIn('href="kinds/lemma/"', rendered)
        self.assertIn('href="kinds/corollary/"', rendered)
        self.assertIn('href="kinds/theorem/"', rendered)
        self.assertIn('href="years/2026/"', rendered)
        self.assertIn('id="statement-lookup"', rendered)
        self.assertIn('id="lookup-results" class="statement-list" hidden></ol>', rendered)
        self.assertNotIn('data-kind="theorem"', rendered)
        first = next(item for item in data["statements"] if item["identifier"] == "Thm1")
        self.assertEqual("本文", first["text"])
        self.assertEqual("本文", first["excerpt_html"])
        self.assertIn("../../../papers/2026-07-28-01/html/index.html#Thm1", theorem_page)
        self.assertIn('id="statement-filter"', theorem_page)
        self.assertIn('data-kind="theorem"', theorem_page)
        self.assertIn('data-year="2026"', year_page)
        self.assertIn('src="../../../statements.js"', year_page)
        self.assertEqual(1, data["counts"]["counterexample"])

    def test_counterexample_tag_supplies_article_level_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            catalog = self.prepared_catalog(Path(temporary))
            manifest_path, original = catalog.selected[0]
            value = original.to_dict()
            value["tags"].append("反例")
            value["statements"] = []
            paper = Paper.from_dict(value, manifest_path)
            statements = indexed_statements(
                collect_metadata([(manifest_path, paper)])
            )

        fallback = next(item for item in statements if item.kind == "counterexample")
        self.assertEqual("tag", fallback.source)
        self.assertEqual("../papers/2026-07-28-01/html/index.html", fallback.href)

    def test_shared_capabilities_summarize_html_and_statements(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            catalog = self.prepared_catalog(Path(temporary))
            capability = paper_capabilities(catalog)["2026-07-28-01"]

        self.assertEqual("html/index.html", capability.html_path)
        self.assertEqual(8, capability.statement_count)
        self.assertEqual(1, capability.statement_counts["theorem"])
        self.assertEqual(0, capability.correction_count)

    def test_statement_extraction_is_shared_within_one_publication(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            catalog = self.prepared_catalog(Path(temporary))
            indexed_statements.cache_clear()
            with patch.object(
                statements_feature,
                "_automatic_statements",
                wraps=statements_feature._automatic_statements,
            ) as extraction:
                first = indexed_statements(catalog)
                second = indexed_statements(catalog)

        self.assertIs(first, second)
        self.assertEqual(1, extraction.call_count)


if __name__ == "__main__":
    unittest.main()
