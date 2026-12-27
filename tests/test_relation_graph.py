from __future__ import annotations

from collections import Counter
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from dempa_site.features.relation_graph import _graph_data, _precompute_layouts, _tag_connections
from dempa_site.features.citations import citation_edges, rendered_citations

ROOT = Path(__file__).resolve().parents[1]


def paper(index: int, tags: tuple[str, ...] = ("数学", "位相空間", "距離空間")):
    return SimpleNamespace(
        slug=f"paper-{index:02}", title=f"試験原稿 {index}", summary="公開用の概要",
        year=2026, order=index, math_section="位相・距離・幾何", tags=tags, relations=[],
    )


class RelationGraphTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node.js is needed to precompute layouts")
    def test_precomputed_maps_are_deterministic_and_citations_only_include_linked_papers(self):
        data = {
            "nodes": [{"slug": slug, "group": "topology"} for slug in ("a", "b", "c")],
            "edges": [{"source": "a", "target": "b", "tags": ["位相"], "weight": 1}],
            "citations": [{"source": "b", "target": "c", "weight": 2}],
        }
        layouts = _precompute_layouts(data)
        self.assertEqual(layouts, _precompute_layouts(data))
        self.assertEqual({"a", "b", "c"}, set(layouts["all"]))
        self.assertEqual({"b", "c"}, set(layouts["citations"]))
        for positions in layouts.values():
            self.assertEqual(len(positions), len({tuple(xy) for xy in positions.values()}))
            for x, y in positions.values():
                self.assertTrue(abs(x) < 1000 and abs(y) < 1000)
        self.assertNotEqual(layouts["all"]["b"], layouts["citations"]["b"])

    def test_python_only_preview_can_fall_back_to_browser_layout(self):
        with patch("dempa_site.features.relation_graph.shutil.which", return_value=None):
            self.assertEqual({}, _precompute_layouts({}))

    def test_citations_require_an_exact_bibliography_url_and_preserve_direction(self):
        source, target, absent = [paper(i) for i in range(3)]
        url = "https://concious4410.hatenablog.com/entry/2023/06/20/"
        source.original_url, target.original_url, absent.original_url = [url + str(i) for i in range(3)]
        source.html_version = SimpleNamespace(path="html/index.html")
        with tempfile.TemporaryDirectory() as folder:
            manifest = Path(folder) / "paper.json"
            (manifest.parent / "html").mkdir()
            (manifest.parent / source.html_version.path).write_text(f"""
                <div id="p3"><p><a href="#bib.1">1</a> {absent.original_url}</p></div>
                <li id="bib.1" class="ltx_bibitem"><span>{target.original_url}.</span></li>
                <li id="bib.2" class="ltx_bibitem"><a href="{target.original_url}">link</a></li>
                <li id="bib.3" class="ltx_bibitem">{absent.original_url}23 {source.original_url}</li>
            """, encoding="utf-8")
            catalog = SimpleNamespace(selected=[(manifest, item) for item in (source, target, absent)])
            edge, = citation_edges(catalog)
            self.assertEqual((source.slug, target.slug), (edge["source"], edge["target"]))
            self.assertEqual(2, len(edge["bibliography"]))
            self.assertEqual(["/papers/paper-00/html/index.html#p3"], edge["passages"])
            pages = rendered_citations(catalog)
            self.assertIn("この原稿が引用した原稿", pages[source.slug])
            self.assertIn("この原稿を引用した原稿", pages[target.slug])
            self.assertNotIn(absent.slug, pages)

    def test_tag_suggestions_are_sparse_and_never_invent_tags(self):
        papers = [paper(index) for index in range(20)] + [paper(20, ("数学", "雑談"))]
        counts = Counter(tag for item in papers for tag in item.tags)
        edges = _tag_connections(papers, counts)
        degree = Counter(slug for pair in edges for slug in pair)
        self.assertTrue(edges)
        self.assertLessEqual(max(degree.values()), 4)
        self.assertNotIn("paper-20", degree)
        self.assertEqual(edges, _tag_connections(list(reversed(papers)), counts))
        for tags, affinity in edges.values():
            self.assertEqual({"位相空間", "距離空間"}, set(tags))
            self.assertGreater(affinity, 0)
            self.assertLessEqual(affinity, 1)

    def test_authored_relations_and_paths_survive_suggestion_cap(self):
        papers = [paper(index) for index in range(10)] + [paper(10, ("数学",))]
        papers[0].relations = [SimpleNamespace(target_slug=papers[10].slug, kind="prerequisite")]
        path = SimpleNamespace(slug="sample", title="試験経路", papers=[papers[9], papers[10]])
        capability = SimpleNamespace(html_path="html/index.html", statement_counts={}, statement_count=0, correction_count=0)
        catalog = SimpleNamespace(selected=[(None, item) for item in papers])
        with patch("dempa_site.features.relation_graph.paper_capabilities", return_value={item.slug: capability for item in papers}), \
             patch("dempa_site.features.relation_graph.load_reading_paths", return_value=[path]):
            graph = _graph_data(catalog)
        edges = {(edge["source"], edge["target"]): edge for edge in graph["edges"]}
        self.assertEqual(["prerequisite"], edges[(papers[0].slug, papers[10].slug)]["explicit"])
        labels = edges[(papers[0].slug, papers[10].slug)]["descriptions"]
        self.assertEqual("前提となる原稿", labels[papers[0].slug])
        self.assertEqual("応用", labels[papers[10].slug])
        self.assertEqual(["sample"], edges[(papers[9].slug, papers[10].slug)]["reading_paths"])
        self.assertEqual([], edges[(papers[0].slug, papers[10].slug)]["tags"])
        self.assertEqual(len(papers), len(graph["nodes"]))
        self.assertEqual("公開用の概要", graph["nodes"][0]["summary"])
        self.assertEqual([{"slug": "sample", "title": "試験経路"}], graph["nodes"][-1]["reading_paths"])

    def test_tag_selection_is_stable_across_python_hash_seeds(self):
        script = """
import json
from collections import Counter
from types import SimpleNamespace
from dempa_site.features.relation_graph import _tag_connections
papers = [SimpleNamespace(slug=str(i), tags=['数学', '位相', '距離', str(i % 3)]) for i in range(18)]
counts = Counter(tag for paper in papers for tag in paper.tags)
print(json.dumps([(key, value) for key, value in _tag_connections(papers, counts).items()]))
"""
        results = [subprocess.check_output([sys.executable, "-c", script], cwd=ROOT,
            env={**os.environ, "PYTHONHASHSEED": str(seed)}) for seed in (1, 72)]
        self.assertEqual(*results)

    def test_search_aliases_derive_only_from_titles_and_tags(self):
        papers = [paper(index) for index in range(3)]
        papers[0].title = "アルツェラ・アスコリの定理"
        papers[1].tags = ("バナッハ",)
        papers[2].summary = "アスコリ"
        capability = SimpleNamespace(html_path="", statement_counts={}, statement_count=0, correction_count=0)
        catalog = SimpleNamespace(selected=[(None, item) for item in papers])
        with patch("dempa_site.features.relation_graph.paper_capabilities", return_value={item.slug: capability for item in papers}), \
             patch("dempa_site.features.relation_graph.load_reading_paths", return_value=[]):
            nodes = _graph_data(catalog)["nodes"]
        self.assertIn("Ascoli", nodes[0]["search_text"])
        self.assertIn("Arzelà", nodes[0]["search_text"])
        self.assertIn("アスコリ", nodes[0]["search_text"])
        self.assertIn("Banach", nodes[1]["search_text"])
        self.assertNotIn("Brouwer", nodes[1]["search_text"])
        self.assertNotIn("Ascoli", nodes[2]["search_text"])
        self.assertEqual("アルツェラ・アスコリの定理", nodes[0]["title"])

    @unittest.skipUnless(shutil.which("node"), "Node.js is needed for graph model checks")
    def test_browser_graph_filter_and_layout_contracts(self):
        result = subprocess.run(["node", str(ROOT / "tests" / "graph_model.mjs")],
            cwd=ROOT, text=True, capture_output=True, check=False)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
