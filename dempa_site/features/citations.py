"""Match explicit URLs in LaTeXML bibliographies to archived originals."""

from collections import defaultdict
from functools import lru_cache
from html import escape
from html.parser import HTMLParser
from pathlib import Path
import re

from dempa_site.catalog.metadata import SiteCatalog


_ENTRY = re.compile(r"https?://concious4410\.hatenablog\.com/entry/\d{4}/\d{2}/\d{2}/\d+(?![\w/?#-]|\.\w)", re.ASCII)
_VOID = set("area base br col embed hr img input link meta param source track wbr".split())


class Bibliography(HTMLParser):
    """Record explicit references, preserving the closest existing HTML target."""

    def __init__(self):
        super().__init__()
        self.stack = []
        self.entries = defaultdict(list)
        self.mentions = defaultdict(list)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        _, target, bib = self.stack[-1] if self.stack else ("", "", "")
        identifier = attrs.get("id", "")
        if tag == "li" and "ltx_bibitem" in attrs.get("class", "").split():
            bib = identifier
        href = attrs.get("href", "")
        if bib and href:
            self.entries[bib].append(href)
        elif tag == "a" and href.startswith("#") and (identifier or target):
            self.mentions[href[1:]].append(identifier or target)
        if tag not in _VOID:
            self.stack.append((tag, identifier or target, bib))

    def handle_endtag(self, tag):
        if self.stack and self.stack[-1][0] == tag:
            self.stack.pop()

    def handle_data(self, data):
        if self.stack and self.stack[-1][2]:
            self.entries[self.stack[-1][2]].append(data)


@lru_cache(maxsize=256)
def _evidence(path: Path, modified: int):
    parser = Bibliography()
    text = path.read_text(encoding="utf-8")
    if "ltx_bibitem" not in text or "hatenablog.com/entry/" not in text:
        return ()
    parser.feed(text)
    parser.close()
    return tuple(
        (url, anchor, tuple(dict.fromkeys(parser.mentions[anchor])))
        for anchor, parts in parser.entries.items()
        for url in dict.fromkeys(_ENTRY.findall(" ".join(parts)))
    )


def citation_edges(catalog: SiteCatalog) -> list[dict]:
    originals = {paper.original_url.rstrip("/"): paper.slug
                 for _, paper in catalog.selected if getattr(paper, "original_url", "")}
    edges = {}
    for manifest, paper in catalog.selected:
        version = getattr(paper, "html_version", None)
        if not version:
            continue
        path = manifest.parent / version.path
        for url, bib, mentions in _evidence(path, path.stat().st_mtime_ns):
            target = originals.get(url)
            if not target or target == paper.slug:
                continue
            edge = edges.setdefault((paper.slug, target), {
                "source": paper.slug, "target": target, "weight": 2, "bibliography": [], "passages": [],
            })
            prefix = f"/papers/{paper.slug}/{version.path}#"
            edge["bibliography"].append(prefix + bib)
            for mention in mentions:
                if prefix + mention not in edge["passages"]:
                    edge["passages"].append(prefix + mention)
    return list(edges.values())


def bibliography_links(catalog: SiteCatalog) -> dict[str, dict[str, str]]:
    """Link a bibliography item to the archived edition, keeping its original URL."""
    links = defaultdict(dict)
    titles = {paper.slug: paper.title for _, paper in catalog.selected}
    for edge in citation_edges(catalog):
        slug, target = edge["source"], edge["target"]
        for url in edge["bibliography"]:
            identifier = url.partition("#")[2]
            links[slug].setdefault(identifier, "")
            links[slug][identifier] += (
                f'<a class="archive-reference" data-pagefind-ignore href="/papers/{escape(target)}/">'
                f'数識電収で読む　{escape(titles[target])}</a>'
            )
    return dict(links)


def rendered_citations(catalog: SiteCatalog) -> dict[str, str]:
    titles = {p.slug: p.title for _, p in catalog.selected}
    incoming, outgoing = defaultdict(list), defaultdict(list)
    for edge in citation_edges(catalog):
        source, target = edge["source"], edge["target"]
        links = []
        for key, label in (("bibliography", "参考文献"), ("passages", "引用箇所")):
            for i, href in enumerate(edge[key], 1):
                number = str(i) if len(edge[key]) > 1 else ""
                links.append(f'<a href="{escape(href)}">{label}{number}</a>')
        if not edge["passages"]:
            links.append("参考文献欄で確認")
        details = " · ".join(links)
        for group, slug, other in ((outgoing, source, target), (incoming, target, source)):
            group[slug].append(
                f'<li><a href="../{escape(other)}/">{escape(titles[other])}</a>'
                f'<div>{details}</div></li>'
            )
    result = {}
    for slug in sorted(set(incoming) | set(outgoing)):
        sections = "".join(
            f'<h4>{title}（{len(rows)}件）</h4><ul>{"".join(rows)}</ul>'
            for title, rows in (("この原稿が引用した原稿", outgoing[slug]),
                                ("この原稿を引用した原稿", incoming[slug])) if rows
        )
        result[slug] = (
            '<section class="paper-citations" aria-labelledby="citations-title">'
            '<h3 id="citations-title">数識電収内の引用</h3>'
            f'<a href="../../graph/?citations=1&amp;paper={escape(slug)}">引用だけの関係図を見る</a>'
            '<p>参考文献にある元記事のURLが一致する原稿を掲載しています。引用箇所は引用した側の本文です。</p>'
            + sections + '</section>'
        )
    return result
