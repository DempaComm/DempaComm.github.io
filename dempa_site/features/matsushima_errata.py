"""Publish the Matsushima errata by printed page from the archived issue data."""

from __future__ import annotations

import html
import json
import re
import shutil
from collections import defaultdict
from pathlib import Path

from dempa_site.features.exploration_common import rendered_exploration_page
from dempa_site.features.materials import MaterialIndex
from dempa_site.site.cards import has_matsushima_errata

CATEGORIES = {"typographical": "単純な誤植", "mathematical": "数学的疑義・証明の補足", "notation": "参考注・撤回"}
FIELDS = (("location_tex", "原本の箇所"), ("original_tex", "原記載"), ("problem_tex", "問題点"),
          ("solution_tex", "修正・解決案"), ("status_tex", "判断"), ("evidence_tex", "根拠"))
TOKEN = re.compile(r"\$[^$]+?\$|\\\[.*?\\\]|\\textbf\{([^{}]*)\}|\\cite\{([^{}]+)\}|\\(?:par|S|prime)(?![A-Za-z])", re.S)


def field_html(value: str, mathml: dict[str, str], references: dict) -> str:
    parts = []
    position = 0
    for match in TOKEN.finditer(value):
        parts.append(html.escape(value[position:match.start()]).replace("--", "–"))
        token = match.group()
        if token.startswith(("$", r"\[")):
            if token not in mathml:
                raise ValueError(f"誤植表の数式を tools/build_matsushima_math.py で更新してください：{token}")
            parts.append(mathml[token])
        elif match[1] is not None:
            parts.append(f"<strong>{html.escape(match[1])}</strong>")
        elif match[2] is not None:
            ref = references[match[2]]
            parts.append(f'<a href="../#ref-{html.escape(ref["key"])}">〔{html.escape(ref["author"])}〕</a>')
        else:
            parts.append({r"\par": "<br><br>", r"\S": "§", r"\prime": "′"}[token])
        position = match.end()
    parts.append(html.escape(value[position:]).replace("--", "–"))
    return "".join(parts).removeprefix("<br><br>").strip()


def _lookup_form(action: str) -> str:
    return f'''<form class="fulltext-search-form" action="{action}" method="get" id="page-lookup">
      <label for="printed-page">原本の印刷頁</label>
      <div><input name="page" id="printed-page" type="text" inputmode="numeric" placeholder="例：4" required>
      <button type="submit">この頁を開く</button></div>
    </form>'''


def _reference(ref: dict) -> str:
    title = html.escape(ref["title"])
    if ref.get("url"):
        title = f'<a href="{html.escape(ref["url"], quote=True)}">{title}</a>'
    edition = ref.get("source_edition") or ref.get("target_edition", "")
    return (f'<li id="ref-{html.escape(ref["key"])}">{html.escape(ref["author"])}『{title}』'
            f'（{html.escape(edition)}）</li>')


def _entry(issue: dict, mathml: dict, references: dict) -> str:
    identifier = html.escape(issue["id"], quote=True)
    title = field_html(issue["title_tex"], mathml, references)
    values = "".join(f'<dt>{label}</dt><dd>{field_html(issue[key], mathml, references)}</dd>'
                     for key, label in FIELDS if issue.get(key))
    if issue.get("reference_key"):
        ref = references[issue["reference_key"]]
        values += f'<dt>参考文献</dt><dd><a href="../#ref-{html.escape(ref["key"])}">{html.escape(ref["title"])}</a></dd>'
    return f'''<article class="erratum" id="{identifier}">
      <h2>{title}</h2>
      <p class="erratum-meta"><a href="#{identifier}" aria-label="{identifier}の固定リンク">{identifier}</a>
      · {CATEGORIES[issue["category"]]} · <strong>{html.escape(issue["display_status"])}</strong></p>
      <dl>{values}</dl>
    </article>'''


def generate_matsushima_errata(catalog, output: Path) -> None:
    paper = next(((source, item) for source, item in catalog.selected if has_matsushima_errata(item)), None)
    if paper is None:
        return
    source, manifest = paper
    data = json.loads((source.parent / "ERRATA.json").read_text(encoding="utf-8"))
    mathml_path = Path(__file__).resolve().parents[2] / "content/matsushima-errata/mathml.json"
    mathml = json.loads(mathml_path.read_text(encoding="utf-8"))
    references = {ref["key"]: ref for ref in data["references"]}
    by_page = defaultdict(list)
    mentions = defaultdict(list)
    seen = set()
    for issue in data["issues"]:
        if issue["id"] in seen or not re.fullmatch(r"MATS-\d+", issue["id"]):
            raise ValueError(f'誤植表の項目番号を確認してください：{issue["id"]}')
        seen.add(issue["id"])
        first_page = int(issue["printed_page"])
        by_page[first_page].append(issue)
        # The location can also mention another edition. Only the original
        # pagination belongs in this directory; related passages link back
        # to the entry on its own primary page.
        location = re.sub(r"（文献[^）]*対象版[^）]*）", "", issue["location_tex"])
        mentioned = set()
        for start, end in re.findall(r"(\d+)(?:\s*(?:--|–|〜|～)\s*(\d+))?\s*頁", location):
            mentioned.update(range(int(start), int(end or start) + 1))
        for other in mentioned - {first_page}:
            mentions[other].append(issue)
    if not by_page or len(seen) != data["count"]:
        raise ValueError("誤植表の収録件数が一致しません")
    pages = sorted(by_page.keys() | mentions.keys())
    base = f"papers/{manifest.slug}/by-page/"
    target = output / base
    target.mkdir(parents=True)
    for name in ("errata.css", "errata.js"):
        shutil.copyfile(Path(__file__).with_name("matsushima_" + name), target / name)

    def write_page(directory: Path, title: str, body: str, page: int | None = None):
        relative = "../" if page is not None else ""
        directory.mkdir(exist_ok=True)
        result = rendered_exploration_page(
            title=title, description=data["edition"], eyebrow="松島与三『多様体入門』",
            canonical_path=f"/{base}" + (f"{page}/" if page is not None else ""),
            prefix=relative + "../../../", current_navigation="", body_class="errata-page",
            extra_head=f'<link rel="stylesheet" href="{relative}errata.css">\n',
            body=f'<p class="breadcrumb"><a href="{relative}../">誤植表の原稿・PDF</a></p>\n' + body,
        )
        (directory / "index.html").write_text(result, encoding="utf-8")

    links = []
    for page in pages:
        counts = []
        if by_page.get(page):
            counts.append(f"{len(by_page[page])}件")
        if mentions.get(page):
            counts.append(f"参照{len(mentions[page])}件")
        links.append(f'<li><a href="{page}/" data-page="{page}">{page}頁 <small>（{"・".join(counts)}）</small></a></li>')
    directory = "".join(links)
    body = (f'{_lookup_form("./")}<p id="lookup-message" role="status"></p>'
            f'<h2>項目のある頁</h2><p>{len(pages)}頁に計{len(seen)}項目</p>'
            f'<ul class="errata-directory">{directory}</ul><h2>参考文献</h2>'
            f'<ul>{"".join(_reference(ref) for ref in references.values())}</ul>'
            '<script src="errata.js" defer></script>')
    write_page(target, "原本の頁から誤植表を引く", body)
    index = MaterialIndex()
    for i, page in enumerate(pages):
        items = by_page.get(page, [])
        nav = ['<a href="../">頁の一覧</a>']
        if i > 0:
            nav.insert(0, f'<a rel="prev" href="../{pages[i-1]}/">前の掲載頁（{pages[i-1]}頁）</a>')
        if i + 1 < len(pages):
            nav.append(f'<a rel="next" href="../{pages[i+1]}/">次の掲載頁（{pages[i+1]}頁）</a>')
        related = ""
        if mentions.get(page):
            rows = []
            for issue in mentions[page]:
                title = field_html(issue["title_tex"], mathml, references)
                href = f'../{issue["printed_page"]}/#{issue["id"]}'
                rows.append(f'<li><a href="{href}">{issue["id"]}（原本{issue["printed_page"]}頁）</a> {title}</li>')
            related = f'<section><h2>所在欄でこの頁に言及する他頁の項目</h2><ul>{"".join(rows)}</ul></section>'
        body = (f'<nav class="errata-nav" aria-label="原本の頁を移動する">{"".join(nav)}</nav>'
                + "".join(_entry(issue, mathml, references) for issue in items)
                + related + _lookup_form("../"))
        write_page(target / str(page), f"原本{page}頁の誤植・注記", body, page)
        index.add_page(f"/{base}{page}/", f"松島与三『多様体入門』誤植表・原本{page}頁", body)
    if {record["id"] for record in index.records} != seen:
        raise ValueError("誤植表と検索項目が一致しません")
    # Reuse the same secondary pages as the printed-page directory. Do not
    # treat numbers in the erratum text (other editions, citations) as pages.
    indexed = {record["id"]: record for record in index.records}
    for page, issues in sorted(mentions.items()):
        for issue in issues:
            indexed[issue["id"]].setdefault("mentioned_pages", []).append(page)
    index.write(target)
