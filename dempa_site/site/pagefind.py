"""Build and verify the static Pagefind bundle after staging the site."""

from __future__ import annotations

import gzip
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

from dempa_site.errors import PaperToolError
from dempa_site.features.statement_text import math_markup


# Date-shaped canonical slugs exclude compatibility copies such as
# ``papers/infinitude-of-primes/`` from duplicate search results.
PAGEFIND_GLOB = "papers/20??-??-??-??/html/index.html"


@dataclass(frozen=True)
class PagefindReport:
    page_count: int
    bundle: Path


CommandRunner = Callable[..., subprocess.CompletedProcess[str]]


def _formula_ranges(parts: list[str], headings: list[tuple], anchors: list[dict],
                    source: str) -> tuple[dict, list]:
    """Align the Pagefind words with MathML, never guess at unmatched tokens."""
    nodes = {}
    for raw in re.findall(r"<math\b.*?</math>", source, re.S):
        node = ET.fromstring(raw)
        if node.get("id"):
            nodes[node.get("id")] = node
    starts = [offset for offset, _, _ in headings]
    offsets = [0]
    for part in parts:
        offsets.append(offsets[-1] + len(part.encode("utf-16-le")) // 2)
    ranges, formulas = {}, []
    for anchor in anchors:
        node = nodes.get(anchor["id"])
        if node is None:
            continue
        location = anchor["location"]
        section = bisect_right(starts, location) - 1
        start, key, _ = headings[section]
        expected = "".join(node.itertext()).strip()
        if not expected:
            continue
        sample = "".join(parts[location:min(starts[section + 1], location + len(expected) + 6)])
        value = sample.lstrip()
        if not value.startswith(expected):
            # Spaces around mathematical tokens can change during indexing.
            pattern = r"\s*".join(re.escape(c) for c in expected if not c.isspace())
            match = re.match(pattern, value)
            if not match:
                continue
            expected = match[0]
        first = offsets[location] - offsets[start] + len(sample) - len(value)
        first -= len(parts[start]) - len(parts[start].lstrip())
        last = first + len(expected.encode("utf-16-le")) // 2
        ranges.setdefault(key, []).append([first, last, len(formulas)])
        formulas.append(math_markup(node))
    return ranges, formulas


def phrase_record(identifier: str, record: dict, bundle: Path | None = None) -> dict:
    """Keep adjoining words together while preserving Pagefind's heading links."""
    parts = record["content"].split("\u200b")
    headings = [(0, "", "")]
    for anchor in record.get("anchors", []):
        if re.fullmatch(r"h[1-6]", anchor["element"]) and anchor["text"]:
            headings.append((anchor["location"], anchor["id"], anchor["text"]))
    headings.append((len(parts), "", ""))
    sections = []
    for (start, anchor, label), (end, _, _) in zip(headings, headings[1:]):
        text = "".join(parts[start:end]).strip()
        if text:
            sections.append([anchor, label, text])
    meta = {k: v for k, v in record.get("meta", {}).items()
            if k == "title" or k.startswith("heading_html_")}
    result = {"id": identifier, "url": record["url"], "meta": meta, "sections": sections}
    anchors = [a for a in record.get("anchors", []) if a["element"] == "math"]
    if anchors and bundle:
        path = record["url"].strip("/") + "/index.html"
        if not re.fullmatch(r"papers/20\d\d-\d\d-\d\d-\d\d/html/index\.html", path):
            raise PaperToolError("数式検索の対象が主HTML版と一致しません")
        source = (bundle.parent / path).read_text(encoding="utf-8")
        ranges, formulas = _formula_ranges(parts, headings, anchors, source)
        if formulas:
            result["ranges"] = ranges
            directory = bundle / "math"
            directory.mkdir(exist_ok=True)
            (directory / f"{identifier}.json").write_text(
                json.dumps(formulas, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return result


def adapt_japanese_queries(bundle: Path) -> None:
    """Bridge the pinned Pagefind 1.5.2 query splitter and its indexed words.

    Pagefind has no query-segmentation hook. Patch the same narrow call in its
    main-thread and worker bundles; stop the build if their format changes.
    """
    call = "for(const{segment:word}of wordSegmenter.segment(term))"
    fragment_call = re.compile(r"this\.loadFragment\(([^,]+),([^,]+),term\)")
    scripts = {name: (bundle / name).read_text(encoding="utf-8")
               for name in ("pagefind.js", "pagefind-worker.js")}
    if any(source.count(call) != 1 or len(fragment_call.findall(source)) != 1
           for source in scripts.values()):
        raise PaperToolError("Pagefindの検索処理が想定と異なります。日本語分割の補正を確認してください")
    words: set[str] = set()
    phrases = []
    for fragment in sorted((bundle / "fragment").glob("*.pf_fragment")):
        raw = gzip.decompress(fragment.read_bytes()).decode("utf-8")
        record = json.loads(raw[raw.index("{"):])
        content = record["content"]
        phrases.append(phrase_record(fragment.stem, record, bundle))
        words.update(word for word in re.split(r"[\s\u200b]+", content)
                     if re.fullmatch(r"[\u30a1-\u30fa\u30fc]+", word))
    phrases.sort(key=lambda item: item["url"], reverse=True)
    (bundle / "phrases.json").write_text(
        json.dumps(phrases, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    helper = Path(__file__).with_name("pagefind_query.js").read_text(encoding="utf-8")
    # Pagefind starts a classic worker, so inline the shared helper instead of
    # adding an ES-module import that would silently disable worker searching.
    helper = helper.replace("export function indexedKatakanaSegments", "function indexedKatakanaSegments")
    helper += "\nconst indexedKatakana = new Set(" + json.dumps(sorted(words), ensure_ascii=False) + ");\n"
    helper += "const segmentQuery = (term, language, segmenter) => indexedKatakanaSegments(term, language, segmenter, indexedKatakana);\n"
    replacement = "for(const{segment:word}of segmentQuery(term,trueLanguage,wordSegmenter))"
    for name, source in scripts.items():
        # The folded search term drops dakuten. Carry the original segmented
        # term to the reader so that highlighting still finds ディリクレ, etc.
        source = fragment_call.sub(r"this.loadFragment(\1,\2,originalTerm)", source)
        (bundle / name).write_text(
            helper + source.replace(call, replacement),
            encoding="utf-8",
        )


def missing_bundle_parts(bundle: Path) -> tuple[str, ...]:
    """Return missing fixed files or generated-file groups in a Pagefind bundle."""
    fixed = (
        "pagefind.js",
        "pagefind-entry.json",
        "pagefind-worker.js",
        "wasm.unknown.pagefind",
    )
    missing = [name for name in fixed if not (bundle / name).is_file()]
    groups = (
        ("pagefind.*.pf_meta", tuple(bundle.glob("pagefind.*.pf_meta"))),
        ("index/*.pf_index", tuple((bundle / "index").glob("*.pf_index"))),
        ("fragment/*.pf_fragment", tuple((bundle / "fragment").glob("*.pf_fragment"))),
    )
    missing.extend(label for label, matches in groups if not matches)
    return tuple(missing)


def pagefind_command(
    site_root: Path,
    executable: Sequence[str] = (sys.executable, "-m", "pagefind"),
) -> tuple[str, ...]:
    return (
        *executable,
        "--site",
        str(site_root),
        "--output-subdir",
        "pagefind",
        "--glob",
        PAGEFIND_GLOB,
        "--force-language",
        "ja",
        "--quiet",
    )


def build_pagefind_index(
    site_root: Path,
    *,
    executable: Sequence[str] = (sys.executable, "-m", "pagefind"),
    run_command: CommandRunner = subprocess.run,
) -> PagefindReport:
    """Index primary LaTeXML HTML pages and require a complete bundle."""
    site_root = site_root.resolve()
    if not (site_root / "search" / "index.html").is_file():
        raise PaperToolError(
            f"Pagefind検索ページを含む公開サイトがありません: {site_root}"
        )
    pages = tuple(sorted(site_root.glob(PAGEFIND_GLOB)))
    if not pages:
        raise PaperToolError("Pagefindで索引できるLaTeXML HTML版がありません")

    bundle = site_root / "pagefind"
    if bundle.exists():
        shutil.rmtree(bundle)
    command = pagefind_command(site_root, executable)
    try:
        completed = run_command(
            command,
            cwd=site_root.parent,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as error:
        raise PaperToolError(f"Pagefindを起動できません: {error}") from error
    if completed.returncode != 0:
        details = (completed.stderr or completed.stdout or "").strip()
        suffix = f"\n{details}" if details else ""
        raise PaperToolError(
            "Pagefind索引を生成できません。"
            " `python3 -m pip install --user -r requirements-pagefind.txt` を"
            f"実行してください。{suffix}"
        )
    missing = missing_bundle_parts(bundle)
    if missing:
        raise PaperToolError(
            "Pagefind索引の必須ファイルがありません: "
            + ", ".join(f"pagefind/{name}" for name in missing)
        )
    adapt_japanese_queries(bundle)
    if len(list((bundle / "fragment").glob("*.pf_fragment"))) != len(pages):
        raise PaperToolError("語句検索の原稿数がHTML版の件数と一致しません")
    return PagefindReport(len(pages), bundle)
