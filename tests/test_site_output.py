from __future__ import annotations

import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from dempa_site.features.relation_graph import GRAPH_SCRIPT_PATH
from tests.support import (
    add_privacy_review_receipt as add_review_receipt,
    prepare_paper_repository as prepare_root,
    run_paper_tool as run_tool,
)


def import_fixture_paper(
    root: Path,
    environment: dict[str, str],
    name: str,
    spec: dict,
    files: dict[str, bytes] | None = None,
) -> None:
    files = files or {}
    if files:
        source_dir = root / f"incoming-{name}"
        source_dir.mkdir()
        for relative, content in files.items():
            source = source_dir / relative
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_bytes(content)
            if source.suffix.casefold() in {".tex", ".pdf"}:
                add_review_receipt(root, source)
        spec["source_dir"] = str(source_dir)
    spec_path = root / f"{name}.json"
    spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    arguments = ["import-paper", str(spec_path)]
    if any(Path(relative).suffix.casefold() in {".tex", ".pdf"} for relative in files):
        arguments.append("--privacy-reviewed")
    run_tool(environment, *arguments)


class SiteOutputContractTest(unittest.TestCase):
    """Lock the routes and visible structure that later refactors must preserve."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.temporary = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temporary.name)
        cls.environment = prepare_root(cls.root)

        import_fixture_paper(
            cls.root,
            cls.environment,
            "normal",
            {
                "title": "通常原稿",
                "published_at": "2023-04-04T10:00:00+09:00",
                "sequence": 1,
                "migration_record_id": "fixture:0000000000000001",
                "legacy_slugs": ["old-normal-paper"],
                "kind": "図や参照を含むTeX",
                "math_section": "位相・距離・幾何",
                "summary": "PDF、TeX、補助資料を持つ通常原稿です。",
                "original_url": "https://example.hatenablog.com/entry/normal",
                "tags": ["数学", "位相空間"],
                "keywords": ["通常原稿", "位相"],
                "build_enabled": False,
                "files": [
                    {
                        "source": "article.tex",
                        "path": "article.tex",
                        "role": "manuscript",
                        "label": "TeX原稿",
                        "public": True,
                    },
                    {
                        "source": "article.pdf",
                        "path": "published.pdf",
                        "role": "published-pdf",
                        "label": "",
                        "public": True,
                    },
                    {
                        "source": "図版_日本語.txt",
                        "path": "図版_日本語.txt",
                        "role": "supporting-file",
                        "label": "日本語名の補助資料",
                        "public": True,
                    },
                ],
            },
            {
                "article.tex": b"\\documentclass{article}\n",
                "article.pdf": b"%PDF-1.4\n%%EOF\n",
                "図版_日本語.txt": "日本語名の公開ファイル\n".encode(),
            },
        )
        import_fixture_paper(
            cls.root,
            cls.environment,
            "blog",
            {
                "title": "ブログ本文だけの記事",
                "published_at": "2024-05-05T11:00:00+09:00",
                "sequence": 1,
                "migration_record_id": "fixture:0000000000000002",
                "kind": "ブログ本文のみ",
                "math_section": "その他",
                "summary": "公開ファイルを持たない記事です。",
                "original_url": "https://example.hatenablog.com/entry/blog",
                "tags": ["数学", "読み物"],
                "keywords": ["ブログ本文"],
                "build_enabled": False,
                "files": [],
            },
        )
        import_fixture_paper(
            cls.root,
            cls.environment,
            "pdf",
            {
                "title": "PDFだけの原稿",
                "published_at": "2025-06-06T12:00:00+09:00",
                "sequence": 1,
                "migration_record_id": "fixture:0000000000000003",
                "kind": "PDFのみ",
                "math_section": "解析・測度・確率",
                "summary": "PDFだけが残っている原稿です。",
                "original_url": "",
                "tags": ["数学", "解析"],
                "keywords": ["PDFのみ"],
                "build_enabled": False,
                "files": [
                    {
                        "source": "paper.pdf",
                        "path": "published.pdf",
                        "role": "published-pdf",
                        "label": "",
                        "public": True,
                    }
                ],
            },
            {"paper.pdf": b"%PDF-1.4\n%%EOF\n"},
        )
        import_fixture_paper(
            cls.root,
            cls.environment,
            "tex",
            {
                "title": "TeXだけの原稿",
                "published_at": "2026-07-07T13:00:00+09:00",
                "sequence": 1,
                "migration_record_id": "fixture:0000000000000004",
                "kind": "単純なTeX",
                "math_section": "代数・組合せ",
                "summary": "TeXだけが残っている原稿です。",
                "original_url": "",
                "tags": ["数学", "位相空間"],
                "keywords": ["TeXのみ"],
                "build_enabled": False,
                "files": [
                    {
                        "source": "source.tex",
                        "path": "source.tex",
                        "role": "manuscript",
                        "label": "TeX原稿",
                        "public": True,
                    }
                ],
            },
            {"source.tex": b"\\documentclass{article}\n"},
        )

        cls.site = cls.root / "_site"
        run_tool(cls.environment, "stage", str(cls.site))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temporary.cleanup()

    def read(self, relative: str) -> str:
        return (self.site / relative).read_text(encoding="utf-8")

    def test_home_and_archive_keep_latest_limit_search_and_year_routes(self) -> None:
        home = self.read("index.html")
        self.assertEqual(3, home.count('class="paper-card"'))
        self.assertNotIn("通常原稿", home)
        self.assertIn("TeXだけの原稿", home)
        self.assertIn('href="archive/"', home)
        self.assertIn('href="math/"', home)
        self.assertIn('href="search/"', home)

        archive = self.read("archive/index.html")
        self.assertEqual(4, archive.count('class="paper-card"'))
        for year in range(2023, 2027):
            self.assertIn(f'href="{year}/"', archive)
            self.assertIn(f"{year}年", archive)
            year_page = self.read(f"archive/{year}/index.html")
            self.assertIn('id="paper-query"', year_page)
            self.assertNotIn('id="paper-year"', year_page)
            self.assertEqual(1, year_page.count('class="paper-card"'))

    def test_japanese_tag_page_is_grouped_by_year(self) -> None:
        tag_page = self.read("tags/位相空間/index.html")
        self.assertIn("位相空間", tag_page)
        self.assertIn('id="year-2026"', tag_page)
        self.assertIn('id="year-2023"', tag_page)
        self.assertIn("TeXだけの原稿", tag_page)
        self.assertIn("通常原稿", tag_page)
        archive = self.read("archive/index.html")
        self.assertIn('href="../tags/%E4%BD%8D%E7%9B%B8%E7%A9%BA%E9%96%93/"', archive)

    def test_math_directory_and_all_section_pages_are_present(self) -> None:
        math = self.read("math/index.html")
        self.assertIn("テーマから探す", math)
        self.assertIn('href="topics/metric-metrization/"', math)
        for route, title in (
            ("algebra-combinatorics", "代数・組合せ"),
            ("topology-geometry", "位相・距離・幾何"),
            ("analysis-probability", "解析・測度・確率"),
            ("other", "その他"),
        ):
            self.assertIn(f'href="{route}/"', math)
            section = self.read(f"math/{route}/index.html")
            self.assertIn(title, section)
            self.assertIn("年", section)
        topic = self.read("math/topics/metric-metrization/index.html")
        self.assertIn("距離空間・距離化", topic)
        self.assertIn("数学記事総覧へ戻る", topic)

    def test_each_paper_kind_has_the_correct_primary_action(self) -> None:
        normal = self.read("papers/2023-04-04-01/index.html")
        self.assertIn('class="primary-action" href="main.pdf"', normal)
        self.assertIn('href="article.tex"', normal)

        blog = self.read("papers/2024-05-05-01/index.html")
        self.assertIn('class="primary-action"', blog)
        self.assertIn("電波通信で読む", blog)
        self.assertNotIn("main.pdf", blog)
        self.assertNotIn("TeX原稿", blog)

        pdf = self.read("papers/2025-06-06-01/index.html")
        self.assertIn('class="primary-action" href="main.pdf"', pdf)
        self.assertNotIn("TeX原稿", pdf)

        tex = self.read("papers/2026-07-07-01/index.html")
        self.assertIn('class="primary-action" href="source.tex"', tex)
        self.assertNotIn("main.pdf", tex)

    def test_feed_sitemap_robots_and_not_found_page_keep_contract(self) -> None:
        rss = ET.fromstring(self.read("feed.xml"))
        items = rss.findall("./channel/item")
        self.assertEqual(4, len(items))
        self.assertEqual("TeXだけの原稿", items[0].findtext("title"))
        self.assertEqual(
            "https://dempacomm.github.io/papers/2026-07-07-01/",
            items[0].findtext("link"),
        )

        sitemap = ET.fromstring(self.read("sitemap.xml"))
        namespace = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locations = {node.text for node in sitemap.findall("s:url/s:loc", namespace)}
        self.assertIn("https://dempacomm.github.io/", locations)
        self.assertIn("https://dempacomm.github.io/archive/", locations)
        self.assertIn("https://dempacomm.github.io/math/", locations)
        self.assertIn("https://dempacomm.github.io/search/", locations)
        self.assertIn("https://dempacomm.github.io/statements/", locations)
        self.assertIn("https://dempacomm.github.io/tools/", locations)
        self.assertIn(
            "https://dempacomm.github.io/tags/%E4%BD%8D%E7%9B%B8%E7%A9%BA%E9%96%93/",
            locations,
        )
        self.assertIn(
            "https://dempacomm.github.io/papers/2023-04-04-01/", locations
        )

        self.assertEqual(
            "User-agent: *\nAllow: /\n"
            "Sitemap: https://dempacomm.github.io/sitemap.xml\n",
            self.read("robots.txt"),
        )
        not_found = self.read("404.html")
        self.assertIn("404 NOT FOUND", not_found)
        self.assertIn('name="robots" content="noindex"', not_found)
        self.assertIn('href="/archive/"', not_found)
        self.assertIn('href="/math/"', not_found)

    def test_legacy_slug_and_japanese_filename_remain_public(self) -> None:
        canonical = self.site / "papers" / "2023-04-04-01"
        legacy = self.site / "papers" / "old-normal-paper"
        self.assertEqual(
            (canonical / "index.html").read_bytes(),
            (legacy / "index.html").read_bytes(),
        )
        self.assertEqual(
            (canonical / "main.pdf").read_bytes(),
            (legacy / "main.pdf").read_bytes(),
        )
        self.assertTrue((canonical / "図版_日本語.txt").is_file())
        self.assertIn('href="図版_日本語.txt"', self.read("papers/2023-04-04-01/index.html"))

    def test_staged_routes_and_broken_link_detection_are_fixed(self) -> None:
        routes = {
            str(path.relative_to(self.site))
            for path in self.site.rglob("index.html")
        }
        self.assertEqual(
            {
                "index.html",
                "archive/index.html",
                "archive/2023/index.html",
                "archive/2024/index.html",
                "archive/2025/index.html",
                "archive/2026/index.html",
                "explore/index.html",
                "tools/index.html",
                "kodama-nagami/index.html",
                "kodama-nagami/references/index.html",
                "kodama-nagami/correspondence/index.html",
                "kodama-nagami/afterword/index.html",
                "kodama-nagami/notes/index.html",
                "graph/index.html",
                "lineage/index.html",
                "math/index.html",
                "math/algebra-combinatorics/index.html",
                "math/topology-geometry/index.html",
                "math/analysis-probability/index.html",
                "math/other/index.html",
                "math/topics/algebraic-topology/index.html",
                "math/topics/complex-analysis/index.html",
                "math/topics/counterexamples-set-theoretic-topology/index.html",
                "math/topics/dimension-manifold-embedding/index.html",
                "math/topics/fixed-points/index.html",
                "math/topics/functional-linear/index.html",
                "math/topics/measure-probability/index.html",
                "math/topics/metric-metrization/index.html",
                "math/topics/separation-compactness/index.html",
                "papers/2023-04-04-01/index.html",
                "papers/2024-05-05-01/index.html",
                "papers/2025-06-06-01/index.html",
                "papers/2026-07-07-01/index.html",
                "papers/old-normal-paper/index.html",
                "reading-paths/index.html",
                "search/index.html",
                "statements/index.html",
                "statements/kinds/counterexample/index.html",
                "statements/kinds/fact/index.html",
                "statements/kinds/example/index.html",
                "statements/kinds/remark/index.html",
                "statements/kinds/construction/index.html",
                "statements/kinds/conjecture/index.html",
                "statements/kinds/problem/index.html",
                "statements/kinds/definition/index.html",
                "statements/kinds/lemma/index.html",
                "statements/kinds/corollary/index.html",
                "statements/kinds/proposition/index.html",
                "statements/kinds/theorem/index.html",
                "tags/数学/index.html",
                "tags/位相空間/index.html",
                "tags/読み物/index.html",
                "tags/解析/index.html",
            },
            routes,
        )
        run_tool(self.environment, "check-links", str(self.site))

        fulltext = self.read("search/index.html")
        self.assertIn("本文全文検索", fulltext)
        self.assertIn('src="../full-text-search.js"', fulltext)
        self.assertTrue((self.site / "full-text-search.js").is_file())

        broken_page = self.site / "broken.html"
        broken_page.write_text('<a href="missing-page/">broken</a>', encoding="utf-8")
        try:
            result = run_tool(
                self.environment, "check-links", str(self.site), check=False
            )
            self.assertNotEqual(0, result.returncode)
            self.assertIn("missing target missing-page/", result.stderr)
        finally:
            broken_page.unlink()

    def test_exploration_pages_and_machine_readable_data_are_generated(self) -> None:
        explore = self.read("explore/index.html")
        self.assertIn("読書経路", explore)
        self.assertIn("原稿の系譜", explore)
        self.assertIn("原稿関係図", explore)
        reading_paths = self.read("reading-paths/index.html")
        self.assertNotIn("難易度", reading_paths)

        graph = json.loads(self.read("graph/paper-graph.json"))
        self.assertEqual(4, len(graph["nodes"]))
        normal_node = next(node for node in graph["nodes"] if node["title"] == "通常原稿")
        self.assertEqual("", normal_node["html_path"])
        self.assertEqual(0, normal_node["statement_count"])
        self.assertEqual(0, normal_node["correction_count"])
        self.assertEqual([], normal_node["reading_paths"])
        self.assertNotIn("数学", [tag["name"] for tag in graph["tags"]])
        graph_page = self.read("graph/index.html")
        self.assertNotIn("調整中", graph_page)
        self.assertEqual(2, graph["schema_version"])
        self.assertEqual(4, len(graph["groups"]))
        self.assertIn("summary", normal_node)
        self.assertIn("group", normal_node)
        self.assertIn("graph-zoom-in", graph_page)
        self.assertIn("全体が見える位置に戻す", graph_page)
        self.assertIn("Tab・Enterと表示ボタンでも操作できます", graph_page)
        self.assertIn('src="graph.js" type="module"', graph_page)
        self.assertIn('rel="preload" as="fetch" href="paper-graph.json" crossorigin', graph_page)
        self.assertNotIn('rel="modulepreload" href="graph-worker.js"', graph_page)
        self.assertIn('href="graph.css"', graph_page)
        self.assertIn('id="graph-content"', graph_page)
        self.assertIn('id="graph-detail"', graph_page)
        self.assertEqual(
            GRAPH_SCRIPT_PATH.read_text(encoding="utf-8"),
            self.read("graph/graph.js"),
        )
        for source, output in (("graph_model.js", "graph-model.js"), ("graph_worker.js", "graph-worker.js"),
                               ("relation_graph.css", "graph.css")):
            self.assertEqual(GRAPH_SCRIPT_PATH.with_name(source).read_text(encoding="utf-8"),
                             self.read(f"graph/{output}"))

        lineage = json.loads(self.read("lineage/lineage.json"))
        normal = next(item for item in lineage["papers"] if item["slug"] == "2023-04-04-01")
        self.assertEqual("published", normal["events"][0]["kind"])
        paper_page = self.read("papers/2023-04-04-01/index.html")
        self.assertIn("../../lineage/#paper-2023-04-04-01", paper_page)

    def test_home_page_daily_and_random_discovery_data_are_generated(self) -> None:
        home = self.read("index.html")
        self.assertIn("この日・ランダム記事", home)
        self.assertIn('src="discovery.js"', home)
        summaries = json.loads(self.read("papers-summary.json"))
        self.assertEqual(1, summaries["schema_version"])
        self.assertEqual(4, len(summaries["papers"]))
        self.assertEqual(
            {"slug", "title", "published_at", "year", "math_section", "summary", "tags"},
            set(summaries["papers"][0]),
        )
        script = self.read("discovery.js")
        self.assertIn('paper.published_at.slice(5) === monthDay', script)
        self.assertIn('paper.tags.includes("断片ではないもの")', script)


if __name__ == "__main__":
    unittest.main()
