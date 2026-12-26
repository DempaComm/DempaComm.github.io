"""Curated proof guides tied to the published statement anchors."""

from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from html import escape
import json
import re

from dempa_site.catalog.metadata import SiteCatalog
from dempa_site.features.exploration_common import repository_root


@dataclass(frozen=True)
class Comparisons:
    directory: str
    by_paper: dict[str, dict[str, str]]
    links: dict[tuple[str, str], str]


@lru_cache(maxsize=8)
def proof_comparisons(catalog: SiteCatalog, statements: tuple) -> Comparisons:
    source = repository_root(catalog) / "content/proof-comparisons.json"
    if not source.is_file():
        return Comparisons("", {}, {})

    index = {(s.paper_slug, s.identifier): s for s in statements}
    directory = []
    by_paper = defaultdict(dict)
    links = {}
    seen = set()
    for group in json.loads(source.read_text(encoding="utf-8")):
        key = group["id"]
        if not re.fullmatch(r"[a-z0-9-]+", key) or key in seen:
            raise ValueError(f"読み比べの識別子を確認してください：{key}")
        seen.add(key)
        title = escape(group["title"])
        rows = []
        targets = []
        for entry in group["entries"]:
            slug = entry["slug"]
            theorem = index.get((slug, entry["theorem"]))
            preparation = index.get((slug, entry["preparation"]))
            if not theorem or not preparation or group["title"] not in theorem.title:
                raise ValueError(f"読み比べの定理と準備を確認してください：{key} {slug}")
            targets.append((slug, theorem.identifier))
            destination = escape(theorem.href.removeprefix(".."))
            prerequisite = escape(preparation.href.removeprefix(".."))
            rows.append(
                f'<li><a href="{destination}">{escape(theorem.paper_title)}'
                f'　{escape(theorem.title)}</a><p>{escape(entry["guide"])}</p>'
                f'<a class="proof-preparation" href="{prerequisite}">'
                f'準備から読む　{escape(preparation.title)}</a></li>'
            )
        if len(set(s for s, _ in targets)) != len(targets) or len(targets) < 2:
            raise ValueError(f"読み比べには異なる原稿が必要です：{key}")
        body = f'<p>{escape(group["guide"])}</p><ol>{"".join(rows)}</ol>'
        directory.append(f'<article class="proof-guide" id="compare-{key}"><h3>{title}</h3>{body}</article>')
        for slug, identifier in targets:
            if (slug, identifier) in links:
                raise ValueError(f"読み比べの重複：{slug} {identifier}")
            links[slug, identifier] = f"/statements/#compare-{key}"
            by_paper[slug][identifier] = (
                '<details class="proof-guide" data-pagefind-ignore>'
                f'<summary>{title}の証明を読み比べる（{len(rows)}本）</summary>'
                f'{body}</details>'
            )
    directory_html = (
        '<section class="comparison-directory" aria-labelledby="compare-title">'
        '<h2 id="compare-title">同じ定理の証明を読み比べる</h2>'
        + "".join(directory) + '</section>'
    )
    return Comparisons(directory_html, dict(by_paper), links)
