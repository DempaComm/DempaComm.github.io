"""Addressable entries derived from the already published Urysohn catalogue."""

from html import escape
import json
from pathlib import Path
import re
from zipfile import ZipFile

from dempa_site.features.exploration_common import rendered_exploration_page
from dempa_site.features.materials import MaterialIndex
from dempa_site.site.cards import URYSOHN_ARCHIVE, has_urysohn_catalogue


def _external(url: str, label: str) -> str:
    if not url.startswith("https://"):
        raise ValueError("目録の外部リンクを確認してください")
    return f'<a href="{escape(url)}">{escape(label)}</a>'


def _inline(text: str) -> str:
    """Render the small set of inline commands used in the published records."""
    def citation(match):
        links = ", ".join(f'<a href="#{key.strip()}">{key.strip()}</a>'
                          for key in match[2].split(","))
        return "[" + links + (", " + match[1] if match[1] else "") + "]"

    text = text.strip().replace(r"\_", "_").replace(r"\%", "%")
    parts = []
    # Keep URL punctuation out of the typographic replacements.
    for i, part in enumerate(re.split(r"\\href\{([^{}]+)\}\{([^{}]+)\}", text)):
        if i % 3 == 1:
            url = part
        elif i % 3 == 2:
            parts.append(_external(url, part))
        else:
            part = escape(part).replace("~", " ").replace("--", "–")
            part = re.sub(r"\\cite(?:\[([^\]]+)\])?\{([A-Za-z0-9, ]+)\}", citation, part)
            part = re.sub(r"\\ur\{([A-Z0-9]+)\}", r'<a href="#\1">\1</a>', part)
            part = re.sub(r"\\textit\{([^{}]*)\}", r'<cite>\1</cite>', part)
            part = re.sub(r"\\textbf\{([^{}]*)\}", r'<strong>\1</strong>', part)
            if "\\" in part:
                raise ValueError(f"目録の未対応の組版命令：{part[:100]}")
            parts.append(part)
    return "".join(parts)


def _article(key, title, body, byline=""):
    if not re.fullmatch(r"[A-Z0-9-]+", key):
        raise ValueError(f"目録番号を確認してください：{key}")
    return (f'<article class="ur-entry" id="{key}"><a class="ur-id" href="#{key}">{key}</a>'
            f'<h3>{_inline(title)}</h3><p class="ur-byline">{_inline(byline)}</p>'
            f'<p>{body}</p></article>')


def _work(key, year, authors, title, publication, evidence, doi=None):
    body = _inline(publication)
    if doi:
        body += " · " + _external(doi, doi.removeprefix("https://doi.org/"))
    return _article(key, title, body + "</p><p>" + _inline(evidence), f"{authors}（{year}）")


def _groups(archive):
    def read(name):
        return archive.read(name).decode("utf-8")

    works = json.loads(read("entries.json"))
    yield "主表", [(r["id"], _work(
        r["id"], r["year_display"], r["authors_display"], r["title"],
        r["publication_display"], r["evidence_tex"], r["doi_url"],
    )) for r in works]

    blocks = re.split(r"\\subsection\{([^{}]*)\}", read("supplement.tex"))
    for title, block in zip(blocks[1::2], blocks[2::2]):
        rows = []
        for line in block.splitlines():
            if line.startswith(r"\entry"):
                match = re.fullmatch(r"\\entry" + r"\{([^{}]*)\}" * 5 + r"\{(.*)\}", line)
                if not match:
                    raise ValueError("ウリゾーン目録の別掲項目の形式が変わりました")
                rows.append((match[1], _work(*match.groups())))
        yield title, rows

    issues = re.findall(r"\\issue\{([^{}]+)\}\{([^{}]+)\}(.*?)(?=\\issue|\Z)",
                        read("issues-body.tex"), re.S)
    yield "書誌疑義・確認ノート", [
        (key, _article(key, title, _inline(body))) for key, title, body in issues
    ]
    refs = re.findall(r"\\bibitem\[[^\]]+\]\{([^{}]+)\}(.*?)(?=\\bibitem|\\end)",
                      read("references.tex"), re.S)
    yield "参考文献", [(key, _article(key, f"参考文献 {key}", _inline(body))) for key, body in refs]


def generate_urysohn_catalogue(catalog, output: Path) -> None:
    selected = next(((path, p) for path, p in catalog.selected if has_urysohn_catalogue(p)), None)
    if not selected:
        return
    path, paper = selected
    base = f"papers/{paper.slug}/catalogue/"
    target = output / base
    target.mkdir(parents=True)
    index = MaterialIndex()
    directory, sections = [], []
    with ZipFile(path.parent / URYSOHN_ARCHIVE) as archive:
        for title, rows in _groups(archive):
            if not rows:
                raise ValueError(f"目録に項目がありません：{title}")
            label = escape(title)
            links = "".join(f'<a href="#{key}">{key}</a>' for key, _ in rows)
            directory.append(f'<li><strong>{label}</strong><div>{links}</div></li>')
            items = "".join(entry for _, entry in rows)
            index.add_page("/" + base, f"ウリゾーン論文目録・{title}", items)
            sections.append(f'<section><h2>{label}</h2>{items}<a href="#contents">項目番号へ戻る</a></section>')
    body = f"""<nav class="ur-nav" aria-label="目録の原稿">
      <a href="../">原稿ページ</a><a href="../main.pdf">目録のPDF</a>
      <a href="../issue-notes.pdf">書誌疑義・確認ノートのPDF</a></nav>
    <section id="contents"><h2>項目番号から引く</h2>
      <p>公開版の書誌と照合の記録を、主表と別掲資料に分けて掲載します。
      問題欄の DOI は欄全体を指します。確認ノートでは書誌上の不一致と確認範囲を扱います。
      収録方針と凡例は目録のPDFをご覧ください。</p>
      <ul class="ur-directory">{"".join(directory)}</ul>
    </section>{"".join(sections)}"""
    (target / "index.html").write_text(rendered_exploration_page(
        title="ウリゾーン論文目録", description="項目番号から書誌、照合の根拠、参考文献をたどれます。",
        eyebrow="URYSOHN · BIBLIOGRAPHY", canonical_path="/" + base,
        body=body, prefix="../../../", body_class="ur-page", current_navigation="",
    ), encoding="utf-8")
    for record in index.records:
        record["catalogue_number"] = True
    index.write(target)
