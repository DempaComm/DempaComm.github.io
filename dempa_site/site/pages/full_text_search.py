"""Render the Pagefind-backed full-text search page."""

from __future__ import annotations

import html
from collections.abc import Sequence
from pathlib import Path

from dempa_site.config import SITE_TITLE_TOP
from dempa_site.manifests.model import Paper
from dempa_site.site.cards import has_matsushima_errata, has_urysohn_catalogue, paper_search_text
from dempa_site.site.layout import page_head, site_footer, site_header


def rendered_full_text_search_page(
    selected: Sequence[tuple[Path, Paper]],
) -> str:
    indexed = sum(bool(paper.html_versions) for _, paper in selected)
    guides = ['<a data-material-index href="../kodama-nagami/">児玉・永見の文献案内</a>']
    for _, paper in selected:
        if has_matsushima_errata(paper):
            guides.append(f'<a data-material-index href="../papers/{paper.slug}/by-page/">松島の誤植表</a>')
        if has_urysohn_catalogue(paper):
            guides.append(f'<a data-material-index href="../papers/{paper.slug}/catalogue/">ウリゾーン論文目録</a>')
    catalog_rows = "\n".join(
        f'<li data-search="{html.escape(paper_search_text(paper, expand=False), quote=True)}" hidden>'
        f'<a href="../papers/{html.escape(paper.slug, quote=True)}/">{html.escape(paper.title)}</a></li>'
        for _, paper in reversed(selected)
    )
    description = (
        f"{SITE_TITLE_TOP}の全{len(selected)}原稿の題名・説明・タグ・キーワードと、"
        f"HTML版{indexed}件の本文、定理・定義、文献案内・目録・誤植表の各項目を一度に検索します。"
    )
    header = site_header(
        eyebrow_html="FULL-TEXT SEARCH",
        title_html="原稿・本文・資料を検索",
        lead_html=f"全{len(selected)}原稿の題名・説明・タグ・キーワードと、HTML版{indexed}件の本文、定理・定義、文献・誤植の個別項目を検索します。",
        prefix="../",
        current_navigation="search",
    )
    return f"""<!doctype html>
<html lang="ja">
<head>
{page_head(f"原稿・本文・資料を検索 — {SITE_TITLE_TOP}", description, "/search/", "../styles.css")}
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
          <input id="fulltext-query" name="q" type="search" placeholder="語句・原稿番号・項目番号" autocomplete="off">
          <button type="submit">検索</button>
        </div>
        <label class="phrase-choice"><input id="fulltext-exact" name="exact" value="1" type="checkbox">完全一致（入力した語句をそのまま探す）</label>
        <button id="fulltext-reset" class="fulltext-reset" type="button">検索を解除</button>
      </form>
      <p class="search-examples">検索例　<a href="?q=Urysohnの補題">Urysohnの補題</a>　<a href="?q=MATS-0001">MATS-0001</a>　<a href="?q=UR34">UR34</a></p>
      <p id="body-shortcut" hidden><a href="#body-title">HTML本文の検索結果へ</a></p>
      <section id="statement-matches" aria-labelledby="statement-title" hidden>
        <h2 id="statement-title">定理・定義などで一致</h2>
        <p id="statement-match-status" role="status"></p>
        <ul id="statement-match-results"></ul>
        <a id="statement-all" href="../statements/">定理・定義の索引で詳しく見る</a>
      </section>
      <section id="metadata-matches" aria-labelledby="metadata-title" hidden>
        <h2 id="metadata-title">原稿情報で一致</h2>
        <p id="metadata-status" role="status"></p>
        <ul id="metadata-results">{catalog_rows}</ul>
        <button id="metadata-more" type="button" class="more-results" hidden>原稿情報の一致をすべて表示</button>
      </section>
      <section id="material-matches" aria-labelledby="material-title" hidden>
        <h2 id="material-title">文献・目録・誤植表で一致</h2>
        <p id="material-status" role="status"></p>
        <ul id="material-results"></ul>
        <button id="material-more" type="button" class="more-results" hidden>資料をさらに20件表示</button>
      </section>
      <h2 id="body-title" class="body-matches-title" tabindex="-1">HTML本文で一致</h2>
      <p id="fulltext-status" class="fulltext-status" aria-live="polite">検索語を入力してください。</p>
      <ol id="fulltext-results" class="fulltext-results"></ol>
      <button id="fulltext-more" class="more-results" type="button" hidden>さらに20件表示</button>
      <noscript><p class="paper-empty">本文全文検索にはJavaScriptが必要です。</p></noscript>
    </section>

    <aside class="fulltext-search-note">
      <h2>検索範囲</h2>
      <p>通常は入力した語句を含む本文を先に表示し、関連する結果も表示します。「完全一致」または半角の引用符（例「"コンパクト開位相"」）で、語句が続けて現れる結果に絞れます。全角・半角と英字の大小は区別しません。</p>
      <p>{"、".join(guides)}の各項目に直接移動できます。ウリゾーンと Urysohn など、人名の異なる表記も検索します。</p>
      <p>本文全文検索はHTML版{indexed}件が対象です。全{len(selected)}件を年やタグでも絞るには、<a id="fulltext-archive-link" href="../archive/">全原稿の題名・タグ検索</a>を利用できます。</p>
    </aside>
  </main>

{site_footer()}
  <script src="../full-text-search.js" type="module" defer></script>
</body>
</html>
"""
