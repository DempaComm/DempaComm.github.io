"""Extract and publish an index of selected mathematical statements."""

from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass, fields
from functools import lru_cache
from pathlib import Path

from dempa_site.catalog.metadata import SiteCatalog
from dempa_site.features.statement_text import StatementParser, heading_markup, statement_content
from dempa_site.features.exploration_common import rendered_exploration_page, repository_root
from dempa_site.features.proof_comparisons import proof_comparisons
from dempa_site.files import write_json
from dempa_site.manifests.model import Paper


KIND_LABELS = {
    "theorem": "定理",
    "definition": "定義",
    "proposition": "命題",
    "lemma": "補題",
    "corollary": "系",
    "counterexample": "反例",
    "fact": "事実",
    "example": "例",
    "remark": "注意",
    "construction": "構成",
    "conjecture": "予想",
    "problem": "問題",
}
KIND_ORDER = tuple(KIND_LABELS)
_CLASS_KINDS = {
    "thm": "theorem",
    "theorem": "theorem",
    "df": "definition",
    "definition": "definition",
    "defnition": "definition",
    "prop": "proposition",
    "proposition": "proposition",
    "lem": "lemma",
    "lemma": "lemma",
    "cor": "corollary",
    "corollary": "corollary",
    "counterexample": "counterexample",
}


@dataclass(frozen=True)
class IndexedStatement:
    identifier: str
    kind: str
    title: str
    paper_slug: str
    paper_title: str
    href: str
    source: str
    text: str = ""
    excerpt_html: str = ""
    title_html: str = ""
    formulas: tuple = ()

    @property
    def symbols(self) -> list[str]:
        # Keep the same order as the lazy MathML spans. The original TeX
        # remains searchable independently of the displayed symbols.
        return [html.unescape(re.sub(r"<[^>]+>", "", markup)) for _, _, markup in self.formulas]


def _kind_from_title(title: str, fallback: str = "") -> str:
    compact = title.lstrip()
    for kind, label in KIND_LABELS.items():
        if compact.startswith(label):
            return kind
        if re.match(rf"{kind}\b", compact, re.IGNORECASE):
            return kind
    return fallback


def _automatic_statements(manifest_path: Path, paper: Paper) -> list[IndexedStatement]:
    version = paper.html_version
    if version is None:
        return []
    parser = StatementParser()
    parser.feed((manifest_path.parent / version.path).read_text(encoding="utf-8"))
    parser.close()
    result = []
    for node in parser.trees:
        heading = next((child for child in node if "ltx_title_theorem" in child.get("class", "").split()), None)
        if heading is None or not node.get("id"):
            continue
        title = " ".join("".join(heading.itertext()).split())
        fallback = ""
        for name in node.get("class", "").split():
            if name.startswith("ltx_theorem_"):
                fallback = _CLASS_KINDS.get(name.removeprefix("ltx_theorem_"), fallback)
        kind = _kind_from_title(title, fallback)
        text, excerpt, formulas = statement_content(node)
        result.append(IndexedStatement(
            identifier=node.get("id"), kind=kind, title=title, paper_slug=paper.slug,
            paper_title=paper.title, href=f"../papers/{paper.slug}/{version.path}#{node.get('id')}",
            source="automatic", text=text, excerpt_html=excerpt,
            title_html=heading_markup(heading), formulas=formulas,
        ))
    return result


def _counterexamples(catalog: SiteCatalog) -> dict[str, list[IndexedStatement]]:
    if not catalog.selected:
        return {}
    path = repository_root(catalog) / "content/counterexamples.json"
    if not path.is_file():
        return {}
    papers = {paper.slug: paper for _, paper in catalog.selected}
    guides: dict[str, list[IndexedStatement]] = {}
    seen = set()
    for row in json.loads(path.read_text(encoding="utf-8")):
        slug, anchor, source = row["slug"], row["anchor"], row["source"]
        if slug not in papers or (slug, anchor) in seen:
            raise ValueError(f"反例案内の原稿または重複を確認してください：{slug}#{anchor}")
        seen.add((slug, anchor))
        paper = papers[slug]
        if source == "original" and not anchor and paper.original_url.startswith("https://"):
            href = paper.original_url
        elif source in {"guide", "supplement"} and paper.html_version and re.fullmatch(r"[\w.-]+", anchor):
            href = f"../papers/{slug}/{paper.html_version.path}#{anchor}"
        else:
            raise ValueError(f"反例案内の参照先を確認してください：{slug}#{anchor}")
        guides.setdefault(slug, []).append(IndexedStatement(
            identifier="counterexample-" + (anchor or "original"), kind="counterexample",
            title=row["title"], paper_slug=slug, paper_title=paper.title, href=href,
            source=source, text=row["text"], excerpt_html=html.escape(row["text"]),
        ))
    return guides


@lru_cache(maxsize=8)
def indexed_statements(catalog: SiteCatalog) -> tuple[IndexedStatement, ...]:
    """Combine LaTeXML extraction with explicit manifest overrides."""
    result: list[IndexedStatement] = []
    guides = _counterexamples(catalog)
    for manifest_path, paper in catalog.selected:
        extracted = {
            item.identifier: item
            for item in _automatic_statements(manifest_path, paper)
        }
        version = paper.html_version
        base = f"../papers/{paper.slug}/"
        if version is not None:
            base += version.path
        by_id = {key: value for key, value in extracted.items() if value.kind in KIND_LABELS}
        for statement in paper.statements:
            if statement.kind not in KIND_LABELS:
                continue
            anchor = statement.anchor
            href = anchor if anchor.startswith(("/", "http://", "https://")) else base + anchor
            original = extracted.get(anchor.removeprefix("#"))
            by_id[statement.identifier] = IndexedStatement(
                identifier=statement.identifier,
                kind=statement.kind,
                title=statement.title,
                paper_slug=paper.slug,
                paper_title=paper.title,
                href=href,
                source="manual",
                text=original.text if original else "",
                excerpt_html=original.excerpt_html if original else "",
                formulas=original.formulas if original else (),
            )
        for guide in guides.get(paper.slug, []):
            by_id[guide.identifier] = guide
        if "反例" in paper.tags and not any(
            item.kind == "counterexample" for item in by_id.values()
        ):
            by_id["tag-counterexample"] = IndexedStatement(
                identifier="tag-counterexample",
                kind="counterexample",
                title=f"反例を扱う原稿：{paper.title}",
                paper_slug=paper.slug,
                paper_title=paper.title,
                href=base,
                source="tag",
            )
        result.extend(by_id.values())
    order = {kind: index for index, kind in enumerate(KIND_ORDER)}
    # Stable sort preserves source order within each paper and kind. HTML
    # identifiers are opaque anchors, including numbers such as 2.8 and 2.31.
    return tuple(sorted(result, key=lambda item: (order[item.kind], item.paper_slug)))


def _render_statement(item: IndexedStatement, prefix: str, comparison: str) -> str:
    source_labels = {
        "manual": "手動登録",
        "automatic": "HTMLから抽出",
        "tag": "反例タグから補完",
        "guide": "反例の解説",
        "original": "元記事（はてなブログ）",
        "supplement": "索引での補足・本文の定義へ",
    }
    source = source_labels[item.source]
    href = item.href
    if href.startswith("../"):
        href = prefix + href.removeprefix("../")
    excerpt = f'<p class="statement-excerpt">{item.excerpt_html}</p>' if item.excerpt_html else ""
    compare_link = f' · <a href="{comparison}">証明を読み比べる</a>' if comparison else ""
    symbols = html.escape(json.dumps(item.symbols, ensure_ascii=False), quote=True)
    rich = f' data-formulas data-symbols="{symbols}"' if item.formulas else ""
    return f"""        <li id="statement-{html.escape(item.paper_slug, quote=True)}-{html.escape(item.identifier, quote=True)}" data-kind="{item.kind}" data-year="{item.paper_slug[:4]}" data-paper="{html.escape(item.paper_slug, quote=True)}">
          <a href="{html.escape(href, quote=True)}" data-claim="{html.escape(item.text, quote=True)}"{rich}>{item.title_html or html.escape(item.title)}</a>
          {excerpt}
          <span><a href="{prefix}papers/{html.escape(item.paper_slug, quote=True)}/">{html.escape(item.paper_title)}</a> · {source}{compare_link}</span>
        </li>"""


def _statement_sections(
    statements: tuple[IndexedStatement, ...], prefix: str, links: dict[tuple[str, str], str]
) -> str:
    sections = []
    for kind, label in KIND_LABELS.items():
        matching = tuple(item for item in statements if item.kind == kind)
        if not matching:
            continue
        items = "\n".join(
            _render_statement(item, prefix, links.get((item.paper_slug, item.identifier), ""))
            for item in matching
        )
        sections.append(
            f"""    <section class="statement-section" id="{kind}" aria-labelledby="{kind}-title">
      <div class="section-heading"><h2 id="{kind}-title">{label}</h2><p data-statement-count>{len(matching)}件</p></div>
      <ol class="statement-list">
{items}
      </ol>
    </section>"""
        )
    return "\n".join(sections)


def _filter_panel(
    statements: tuple[IndexedStatement, ...], *, fixed_kind: bool, fixed_year: bool
) -> str:
    years = sorted({item.paper_slug[:4] for item in statements}, reverse=True)
    year_options = "".join(
        f'<option value="{year}">{year}年</option>' for year in years
    )
    papers = sorted({(item.paper_slug, item.paper_title) for item in statements})
    paper_options = "".join(
        f'<option value="{html.escape(slug, quote=True)}">'
        f'{html.escape(title)}（{html.escape(slug)}）</option>'
        for slug, title in papers
    )
    kind_options = "".join(f'<option value="{kind}">{label}</option>' for kind, label in KIND_LABELS.items())
    kind_control = "" if fixed_kind else f'<label>種類<select id="statement-kind"><option value="">すべて</option>{kind_options}</select></label>'
    year_control = "" if fixed_year else f'<label>公開年<select id="statement-year"><option value="">すべて</option>{year_options}</select></label>'
    return f"""    <section class="statement-filter-panel" aria-labelledby="statement-filter-title">
      <div class="section-heading">
        <h2 id="statement-filter-title">索引を絞り込む</h2>
        <p>このページに含まれる項目を絞り込みます。</p>
      </div>
      <form id="statement-filter" class="statement-filter" role="search">
        <label>検索語<input id="statement-query" type="search" placeholder="名前・主張の全文・原稿名"></label>
        {kind_control}
        {year_control}
        <label>原稿<select id="statement-paper"><option value="">すべて</option>{paper_options}</select></label>
        <button id="statement-reset" type="button">条件を消す</button>
      </form>
      <label class="phrase-choice"><input id="statement-exact" type="checkbox">完全一致</label>
      <label class="phrase-choice"><input id="statement-claims" type="checkbox">見出し・主張だけを検索</label>
      <p id="statement-filter-status" class="statement-filter-status" role="status" aria-live="polite">{len(statements)}件を表示しています。</p>
    </section>"""


def _directory_card(href: str, number: str, title: str, count: int) -> str:
    return f'<a class="explore-card" href="{href}"><span class="section-number">{number}</span><strong>{title}</strong><span>{count}件</span></a>'


def generate_statements(catalog: SiteCatalog, output: Path) -> None:
    statements = indexed_statements(catalog)
    comparisons = proof_comparisons(catalog, statements)
    jump = '<p><a href="#compare-title">同じ定理の証明を読み比べる</a></p>' if comparisons.directory else ""
    counts = {kind: sum(item.kind == kind for item in statements) for kind in KIND_ORDER}
    years = sorted({item.paper_slug[:4] for item in statements}, reverse=True)
    kind_cards = "\n".join(
        _directory_card(f"kinds/{kind}/", kind.upper(), label, counts[kind])
        for kind, label in KIND_LABELS.items()
    )
    year_cards = "\n".join(
        _directory_card(
            f"years/{year}/", year, f"{year}年",
            sum(item.paper_slug[:4] == year for item in statements),
        )
        for year in years
    )
    body = f"""    <section class="statement-filter-panel" aria-labelledby="lookup-title">
      <h2 id="lookup-title">すべての種類から探す</h2>
      <form id="statement-lookup" class="fulltext-search-form" role="search">
        <label for="lookup-query">名前・主張に含まれる言葉・原稿名</label>
        <div><input id="lookup-query" type="search" name="q" placeholder="例：ウリゾーンの補題"><button>検索</button></div>
        <label class="phrase-choice"><input id="lookup-exact" type="checkbox" name="exact" value="1">完全一致</label>
        <label class="phrase-choice"><input id="lookup-claims" type="checkbox" name="claims" value="1">見出し・主張だけを検索</label>
      </form>
      <p class="search-examples">数式は記号（∅、≤、π など）と原稿のTeX表記のどちらでも検索できます。</p>
      <p id="lookup-status" role="status" aria-live="polite"></p>
      <nav id="lookup-facets" aria-label="一致した項目を種類で絞る" hidden></nav>
      <ol id="lookup-results" class="statement-list" hidden></ol>
      <button type="button" id="lookup-more" class="more-results" hidden>さらに20件表示</button>
      <noscript>種類別・公開年別の索引から各項目を読めます。</noscript>
      {jump}
    </section>
    <section data-statement-directory aria-labelledby="statement-kind-title">
      <div class="section-heading"><h2 id="statement-kind-title">種類から選ぶ</h2><p>主張の全文を{len(KIND_LABELS)}種類に分けて検索できます。</p></div>
      <div class="explore-grid statement-shortcuts">{kind_cards}</div>
    </section>
    <section aria-labelledby="statement-year-title">
      <div class="section-heading"><h2 id="statement-year-title">公開年から選ぶ</h2><p>原稿の初出年ごとの索引です。</p></div>
      <div class="explore-grid statement-year-directory">{year_cards}</div>
    </section>
    {comparisons.directory}
    <section><p>原稿の主HTML版から見出しと主張を抽出しています。反例には、成り立たない主張と構成の説明を添え、元記事への案内や索引で補った例を区別しました。</p></section>
    <script src="../statements.js" type="module"></script>
    <script src="../statement-lookup.js" type="module"></script>"""
    target = output / "statements"
    target.mkdir(parents=True)
    (target / "index.html").write_text(
        rendered_exploration_page(
            title="定理・定義・反例などの索引",
            eyebrow="MATHEMATICAL STATEMENTS",
            description=f"{len(statements)}件の数学的記述を、種類と原稿からたどります。",
            canonical_path="/statements/",
            body=body,
            body_class="statements-page",
            current_navigation="statements",
        ),
        encoding="utf-8",
    )
    kinds_dir = target / "kinds"
    years_dir = target / "years"
    kinds_dir.mkdir()
    years_dir.mkdir()
    for kind, label in KIND_LABELS.items():
        subset = tuple(item for item in statements if item.kind == kind)
        page_body = (
            f'    <p class="breadcrumb"><a href="../../">定理等索引</a> / {label}</p>\n'
            + _filter_panel(subset, fixed_kind=True, fixed_year=False)
            + "\n"
            + _statement_sections(subset, "../../../", comparisons.links)
            + '\n    <script src="../../../statements.js" type="module"></script>'
        )
        kind_dir = kinds_dir / kind
        kind_dir.mkdir()
        (kind_dir / "index.html").write_text(
            rendered_exploration_page(
                title=f"{label}索引", eyebrow="STATEMENT BY KIND",
                description=f"{label}として登録された{len(subset)}件を掲載します。",
                canonical_path=f"/statements/kinds/{kind}/", body=page_body,
                prefix="../../../", body_class="statements-page",
                current_navigation="statements",
            ), encoding="utf-8"
        )
    for year in years:
        subset = tuple(item for item in statements if item.paper_slug[:4] == year)
        page_body = (
            f'    <p class="breadcrumb"><a href="../../">定理等索引</a> / {year}年</p>\n'
            + _filter_panel(subset, fixed_kind=False, fixed_year=True)
            + "\n"
            + _statement_sections(subset, "../../../", comparisons.links)
            + '\n    <script src="../../../statements.js" type="module"></script>'
        )
        year_dir = years_dir / year
        year_dir.mkdir()
        # Most queries need only the leading excerpts. Load additional MathML
        # for deeper matches on demand, grouped by publication year.
        formulas = {
            f"{item.paper_slug}-{item.identifier}": item.formulas
            for item in subset if item.formulas
        }
        if formulas:
            (year_dir / "formulas.json").write_text(
                json.dumps(formulas, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
            )
        (year_dir / "index.html").write_text(
            rendered_exploration_page(
                title=f"{year}年の定理等索引", eyebrow="STATEMENT BY YEAR",
                description=f"{year}年公開の原稿から抽出した{len(subset)}件を掲載します。",
                canonical_path=f"/statements/years/{year}/", body=page_body,
                prefix="../../../", body_class="statements-page",
                current_navigation="statements",
            ), encoding="utf-8"
        )
    write_json(
        target / "statements.json",
        {
            "schema_version": 1,
            "counts": counts,
            "statements": [
                {**{field.name: getattr(item, field.name) for field in fields(item) if field.name != "formulas"},
                 "has_formulas": bool(item.formulas),
                 "symbols": item.symbols,
                 "comparison": comparisons.links.get((item.paper_slug, item.identifier), "")}
                for item in statements
            ],
        },
    )
