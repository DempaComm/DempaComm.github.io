"""Render the archive's public HTML pages without performing I/O."""

from __future__ import annotations

import html
from collections.abc import Sequence
from typing import TYPE_CHECKING
from urllib.parse import quote

from dempa_site.config import BLOG_ONLY_KIND, SITE_TITLE_TOP
from dempa_site.manifests.model import Paper
if TYPE_CHECKING:
    from dempa_site.features.reading_paths import ReadingPath
from dempa_site.site.cards import (
    original_article_action,
    public_file_actions,
)
from dempa_site.site.revisions import public_revisions
from dempa_site.site.layout import page_head, site_footer, site_header


def rendered_paper_page(
    manifest: Paper, reading_paths: Sequence[ReadingPath] = (), statement_count: int = 0,
    related_html: str = "",
    citations_html: str = "",
) -> str:
    slug = html.escape(manifest["slug"], quote=True)
    title = html.escape(manifest["title"])
    summary = html.escape(manifest["summary"])
    published_date = html.escape(str(manifest["published_at"])[:10])
    year = int(manifest["year"])
    tag_chips = "\n".join(
        f'          <a class="paper-tag" href="../../tags/{quote(tag, safe="")}/">'
        f"{html.escape(tag)}</a>"
        for tag in manifest["tags"]
    )
    tags_html = (
        f"""      <section aria-labelledby="paper-tags-title">
        <p class="section-number">TAGS</p>
        <h2 id="paper-tags-title">{"電波通信のタグ" if manifest.original_url else "タグ"}</h2>
        <div class="paper-tags">
{tag_chips}
        </div>
      </section>"""
        if manifest.tags else ""
    )
    keyword_chips = "\n".join(
        f'          <span class="keyword-chip">{html.escape(keyword)}</span>'
        for keyword in manifest["keywords"]
    )
    actions = public_file_actions(manifest, "", "          ")
    if statement_count:
        actions.append(
            f'          <a href="../../statements/years/{year}/?paper={slug}">'
            f'この原稿の定理等（{statement_count}件）</a>'
        )
    if manifest["kind"] == BLOG_ONLY_KIND:
        original_action = original_article_action(manifest, "          ", primary=True)
        if original_action:
            actions.append(original_action)
    actions.append('          <a href="keywords.txt">検索語テキスト</a>')
    if manifest["kind"] != BLOG_ONLY_KIND:
        original_action = original_article_action(manifest, "          ")
        if original_action:
            actions.append(original_action)
    eyebrow = "BLOG ARTICLE LINK" if manifest["kind"] == BLOG_ONLY_KIND else "PUBLIC MANUSCRIPT"
    section_number = "ARTICLE" if manifest["kind"] == BLOG_ONLY_KIND else "FILES"
    section_title = "ブログ記事へのリンク" if manifest["kind"] == BLOG_ONLY_KIND else "公開ファイル"
    action_label = "ブログ記事へのリンク" if manifest["kind"] == BLOG_ONLY_KIND else "公開ファイル"
    kind_badge = (
        f"\n        <span>{BLOG_ONLY_KIND}</span>"
        if manifest["kind"] == BLOG_ONLY_KIND
        else ""
    )
    correction_items = []
    notes = public_revisions(manifest)
    revision_heading = "改訂・訂正・追記" if any(note.label == "改訂" for note in notes) else "訂正・追記"
    for note in notes:
        location = ""
        if note.anchor and manifest.html_version is not None:
            href = f"{manifest.html_version.path}{note.anchor}"
            location = f' <a href="{html.escape(href, quote=True)}">該当箇所</a>'
        date = note.date.date().isoformat()
        correction_items.append(
            f'          <li><time datetime="{note.date.isoformat()}">{date}</time> '
            f'<strong>{note.label}</strong><p>{html.escape(note.summary)}{location}</p></li>'
        )
    if correction_items:
        corrections = '<ol class="correction-list">\n' + "\n".join(correction_items) + "\n        </ol>"
    else:
        corrections = '<p class="correction-empty">現在、登録された訂正・追記はありません。</p>'
    issue_title = quote(f"[{manifest.slug}] {manifest.title}の訂正・追記", safe="")
    issue_body = quote(
        f"対象記事: https://dempacomm.github.io/papers/{manifest.slug}/\n\n"
        "訂正または追記の候補:\n",
        safe="",
    )
    issue_url = (
        "https://github.com/DempaComm/DempaComm.github.io/issues/new"
        f"?title={issue_title}&body={issue_body}"
    )
    issue_url = html.escape(issue_url, quote=True)
    path_links = []
    for path in reading_paths:
        step = next(index for index, entry in enumerate(path.papers, 1) if entry.slug == manifest.slug)
        path_links.append(
            f'<li><a href="../../reading-paths/{html.escape(path.slug, quote=True)}/#step-{step}">'
            f'{html.escape(path.title)}（第{step}記事）</a></li>'
        )
    paths_html = (
        '<ul class="paper-reading-paths">' + ''.join(path_links) + '</ul>'
        if path_links else '<p>この原稿を含む読書経路は、まだ登録されていません。</p>'
    )
    header = site_header(
        eyebrow_html=eyebrow,
        title_html=title,
        lead_html=summary,
        prefix="../../",
        current_navigation="",
    )
    return f"""<!doctype html>
<html lang="ja">
<head>
{page_head(f"{manifest['title']} — {SITE_TITLE_TOP}", manifest["summary"], f"/papers/{slug}/", "../../styles.css")}
</head>
<body class="paper-page">
  <a class="skip-link" href="#main-content">本文へ移動</a>
{header}
  <main id="main-content">
    <article class="paper-detail">
      <div class="paper-meta">
        <span>{"初出" if manifest.original_url else "数識電収で初出"} <a class="paper-year-link" href="../../archive/{year}/" aria-label="{year}年の記事一覧">{published_date}</a></span>
        <span>原稿番号 {slug}</span>{kind_badge}
      </div>
      <section aria-labelledby="files-title">
        <p class="section-number">{section_number}</p>
        <h2 id="files-title">{section_title}</h2>
        <nav class="paper-actions" aria-label="{html.escape(manifest['title'], quote=True)}の{action_label}">
{chr(10).join(actions)}
        </nav>
      </section>
{tags_html}
      <section aria-labelledby="keywords-title">
        <p class="section-number">KEYWORDS</p>
        <h2 id="keywords-title">検索キーワード</h2>
        <div class="keyword-list">
{keyword_chips}
        </div>
      </section>
      <section aria-labelledby="explore-paper-title">
        <p class="section-number">EXPLORE</p>
        <h2 id="explore-paper-title">この原稿からたどる</h2>
        <nav class="paper-actions" aria-label="この原稿の探索機能">
          <a href="../../lineage/#paper-{slug}">この原稿の系譜</a>
          <a href="../../graph/?paper={slug}">この原稿の関係図</a>
        </nav>
        {related_html}{citations_html}
        <h3>この原稿を含む読書経路</h3>
        {paths_html}
        <p><a href="../../reading-paths/">すべての読書経路を見る</a></p>
      </section>
      <section aria-labelledby="corrections-title">
        <p class="section-number">CORRECTIONS &amp; ADDENDA</p>
        <h2 id="corrections-title">{revision_heading}</h2>
        {corrections}
        <p class="correction-report"><a href="{issue_url}">訂正・追記の候補をGitHubで報告する <span aria-hidden="true">↗</span></a></p>
      </section>
    </article>
  </main>
{site_footer()}
</body>
</html>
"""
