"""Render the Pagefind-backed full-text search page."""

from __future__ import annotations

import html
from collections.abc import Sequence
from pathlib import Path

from dempa_site.config import SITE_TITLE_TOP
from dempa_site.manifests.model import Paper
from dempa_site.site.cards import paper_search_text
from dempa_site.site.layout import page_head, site_footer, site_header


def rendered_full_text_search_page(
    selected: Sequence[tuple[Path, Paper]],
) -> str:
    indexed = sum(bool(paper.html_versions) for _, paper in selected)
    catalog_rows = "\n".join(
        f'<li data-search="{html.escape(paper_search_text(paper), quote=True)}" hidden>'
        f'<a href="../papers/{html.escape(paper.slug, quote=True)}/">{html.escape(paper.title)}</a></li>'
        for _, paper in reversed(selected)
    )
    description = (
        f"{SITE_TITLE_TOP}の全{len(selected)}原稿の題名・説明・タグ・キーワードと、"
        f"HTML版{indexed}件の本文・節見出し・定理名・参考文献を一度に検索します。"
    )
    header = site_header(
        eyebrow_html="FULL-TEXT SEARCH",
        title_html="原稿と本文を検索",
        lead_html=f"全{len(selected)}原稿の題名・説明・タグ・キーワードと、HTML版{indexed}件の本文を一度に検索します。",
        prefix="../",
        current_navigation="search",
    )
    return f"""<!doctype html>
<html lang="ja">
<head>
{page_head(f"原稿と本文を検索 — {SITE_TITLE_TOP}", description, "/search/", "../styles.css")}
</head>
<body class="fulltext-search-page">
  <a class="skip-link" href="#main-content">本文へ移動</a>
{header}

  <main id="main-content">
    <section class="fulltext-search-panel" aria-labelledby="fulltext-title">
      <h2 id="fulltext-title">原稿を探す</h2>
      <form id="fulltext-search-form" class="fulltext-search-form" role="search">
        <label for="fulltext-query">検索語</label>
        <div>
          <input id="fulltext-query" name="q" type="search" placeholder="探したい言葉" autocomplete="off">
          <button type="submit">検索</button>
        </div>
        <button id="fulltext-reset" class="fulltext-reset" type="button">検索を解除</button>
      </form>
      <section id="metadata-matches" aria-labelledby="metadata-title" hidden>
        <h2 id="metadata-title">題名・説明・タグ・キーワードで一致</h2>
        <p id="metadata-status" role="status"></p>
        <ul id="metadata-results">{catalog_rows}</ul>
        <button id="metadata-more" type="button" class="more-results" hidden>原稿情報の一致をすべて表示</button>
      </section>
      <h2 class="body-matches-title">HTML本文で一致</h2>
      <p id="fulltext-status" class="fulltext-status" aria-live="polite">検索語を入力してください。</p>
      <ol id="fulltext-results" class="fulltext-results"></ol>
      <button id="fulltext-more" class="more-results" type="button" hidden>さらに20件表示</button>
      <noscript><p class="paper-empty">本文全文検索にはJavaScriptが必要です。</p></noscript>
    </section>

    <aside class="fulltext-search-note">
      <h2>検索範囲</h2>
      <p>本文全文検索はHTML版{indexed}件が対象です。全{len(selected)}件を年やタグでも絞るには、<a id="fulltext-archive-link" href="../archive/">全原稿の題名・タグ検索</a>を利用できます。</p>
    </aside>
  </main>

{site_footer()}
  <script src="../full-text-search.js" type="module" defer></script>
</body>
</html>
"""
