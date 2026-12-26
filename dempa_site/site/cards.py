"""Reusable paper cards and file actions."""

from __future__ import annotations

import html
from urllib.parse import quote

from dempa_site.config import BLOG_ONLY_KIND
from dempa_site.catalog.search_terms import expanded_search_terms
from dempa_site.files import compact_json
from dempa_site.manifests.model import Paper
from dempa_site.site.revisions import revision_link


def has_pdf(manifest: Paper) -> bool:
    """Return whether staging will provide main.pdf for this paper."""
    if manifest.build.enabled:
        return True
    return any(entry.path == "published.pdf" for entry in manifest.files)


def has_matsushima_errata(paper: Paper) -> bool:
    return paper.slug == "2026-11-08-01" and any(
        entry.public and entry.path == "ERRATA.json" for entry in paper.files
    )


URYSOHN_ARCHIVE = "urysohn-bibliography-TeX.zip"


def has_urysohn_catalogue(paper: Paper) -> bool:
    return paper.slug == "2026-11-13-01" and any(
        entry.public and entry.path == URYSOHN_ARCHIVE for entry in paper.files
    )


def reading_actions(manifest: Paper, prefix: str, *, compact: bool = False) -> list[str]:
    links = []
    if has_pdf(manifest):
        css = "" if compact else ' class="primary-action"'
        links.append(f'<a{css} href="{prefix}main.pdf">PDFを読む</a>')
    revision = revision_link(manifest, prefix)
    if revision:
        links.append(revision)
    if has_matsushima_errata(manifest):
        links.append(f'<a href="{prefix}by-page/">原本の頁から誤植表を引く</a>')
    if has_urysohn_catalogue(manifest):
        links.append(f'<a href="{prefix}catalogue/">目録を項目番号から引く</a>')
    return links


def public_file_actions(
    manifest: Paper, prefix: str, indent: str
) -> list[str]:
    """Render PDF/source actions, making a source primary when no PDF exists."""
    actions = [indent + link for link in reading_actions(manifest, prefix)]
    pdf_available = has_pdf(manifest)
    for index, version in enumerate(manifest.html_versions):
        html_path = html.escape(version.path, quote=True)
        html_label = html.escape(version.label)
        primary = ' class="primary-action"' if index == 0 else ""
        actions.append(
            f'{indent}<a{primary} href="{prefix}{html_path}">{html_label}</a>'
        )
    primary_source_added = False
    for entry in manifest.files:
        if entry.role == "derived-html":
            continue
        if is_pdf_alias(manifest, entry.path):
            continue
        if not entry.public or not entry.label:
            continue
        relative = html.escape(entry.path, quote=True)
        label = html.escape(entry.label)
        if manifest.build.enabled and entry.path == "published.pdf":
            label = "初出時のPDF"
        primary = ""
        if not pdf_available and not primary_source_added and entry.role == "manuscript":
            primary = ' class="primary-action"'
            primary_source_added = True
        actions.append(f'{indent}<a{primary} href="{prefix}{relative}">{label}</a>')
    return actions


def is_pdf_alias(manifest: Paper, path: str) -> bool:
    """Disabled builds copy this same PDF to main.pdf during staging."""
    return not manifest.build.enabled and path == "published.pdf"


def original_article_action(
    manifest: Paper, indent: str, primary: bool = False
) -> str | None:
    if not manifest.original_url:
        return None
    original_url = html.escape(manifest.original_url, quote=True)
    class_attribute = ' class="primary-action"' if primary else ""
    label = "電波通信で読む" if manifest.kind == BLOG_ONLY_KIND else "元の記事"
    return f'{indent}<a{class_attribute} href="{original_url}">{label}</a>'


def tag_href(tag: str, prefix: str = "") -> str:
    return f"{prefix}tags/{quote(tag, safe='')}/"


def paper_search_text(manifest: Paper, *, expand: bool = True) -> str:
    terms = " ".join([manifest.title, manifest.summary, manifest.published_at_text[:10], manifest.slug,
                      *manifest.tags, *manifest.keywords])
    return (expanded_search_terms(terms) if expand else terms).casefold()


def paper_card(manifest: Paper, prefix: str = "", *, compact: bool = False) -> str:
    slug = html.escape(manifest["slug"], quote=True)
    title = html.escape(manifest["title"])
    summary = html.escape(manifest["summary"])
    published_date = str(manifest["published_at"])[:10]
    year = int(manifest["year"])
    search_attribute = html.escape(paper_search_text(manifest), quote=True)
    tags_attribute = html.escape(
        compact_json(manifest["tags"]), quote=True
    )
    tag_chips = "\n".join(
        f'          <a class="paper-tag" href="{tag_href(tag, prefix)}">{html.escape(tag)}</a>'
        for tag in manifest["tags"]
    )
    actions = public_file_actions(manifest, f"{prefix}papers/{slug}/", "          ")
    if manifest["kind"] == BLOG_ONLY_KIND:
        original_action = original_article_action(manifest, "          ", primary=True)
        if original_action:
            actions.append(original_action)
    actions.append(
        f'          <a href="{prefix}papers/{slug}/keywords.txt">検索語</a>'
    )
    if manifest["kind"] != BLOG_ONLY_KIND:
        original_action = original_article_action(manifest, "          ")
        if original_action:
            actions.append(original_action)
    actions_html = "\n".join(actions)
    aria_suffix = "ブログ記事へのリンク" if manifest["kind"] == BLOG_ONLY_KIND else "ファイル"
    aria = html.escape(f"{manifest['title']}の{aria_suffix}", quote=True)
    kind_badge = (
        f"\n          <span>{BLOG_ONLY_KIND}</span>"
        if manifest["kind"] == BLOG_ONLY_KIND
        else ""
    )
    year_href = f"{prefix}archive/{year}/"
    if compact:
        links = reading_actions(manifest, f"{prefix}papers/{slug}/", compact=True)
        if manifest.html_version is not None:
            version = manifest.html_version
            links.append(
                f'<a href="{prefix}papers/{slug}/{html.escape(version.path, quote=True)}">'
                f'{html.escape(version.label)}</a>'
            )
        if manifest.kind == BLOG_ONLY_KIND:
            original_action = original_article_action(manifest, "")
            if original_action:
                links.append(original_action)
        links.append(f'<a href="{prefix}papers/{slug}/">原稿・関連資料</a>')
        return f'''      <article class="paper-card" id="paper-{slug}" data-search="{search_attribute}" data-tags="{tags_attribute}" data-year="{year}">
        <div class="paper-meta"><time datetime="{published_date}">{published_date}</time><span>{html.escape(manifest.math_section or 'その他')}</span></div>
        <h3><a href="{prefix}papers/{slug}/">{title}</a></h3>
        <p>{summary}</p>
        <nav class="compact-paper-actions" aria-label="{aria}">{' '.join(links)}</nav>
      </article>'''
    return f"""      <article class="paper-card" id="paper-{slug}" data-search="{search_attribute}" data-tags="{tags_attribute}" data-year="{year}">
        <div class="paper-meta">
          <span>初出 <a class="paper-year-link" href="{year_href}" aria-label="{year}年の記事一覧">{published_date}</a></span>{kind_badge}
        </div>
        <h3><a href="{prefix}papers/{slug}/">{title}</a></h3>
        <p>{summary}</p>
        <div class="paper-tags" aria-label="電波通信のタグ">
{tag_chips}
        </div>
        <nav class="paper-actions" aria-label="{aria}">
{actions_html}
        </nav>
      </article>"""
