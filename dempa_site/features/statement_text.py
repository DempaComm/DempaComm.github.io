"""Read a LaTeXML statement independently of its proof and neighbouring text."""

from __future__ import annotations

import html
import re
from html.parser import HTMLParser
from xml.etree import ElementTree as ET

_VOID = set("area base br col embed hr img input link meta param source track wbr".split())
_MATH_TAGS = set("math mi mn mo mtext mrow mstyle mfrac msqrt mroot msub msup msubsup munder mover munderover mmultiscripts mprescripts none mtable mtr mtd mspace menclose mpadded mphantom mfenced semantics".split())
_MATH_ATTRS = set("mathvariant stretchy symmetric largeop movablelimits accent accentunder fence separator lspace rspace linethickness bevelled rowalign columnalign columnspan rowspan notation width height depth open close separators".split())
_OMIT = {"ltx_title_theorem", "ltx_theorem", "ltx_proof", "ltx_note", "ltx_tag_equation"}
_BLOCK = {"p", "div", "li", "br", "tr", "td"}


class StatementParser(HTMLParser):
    """Keep only theorem subtrees, using HTML void-element semantics."""

    def __init__(self):
        super().__init__()
        self.trees: list[ET.Element] = []
        self.stack: list[ET.Element] = []

    def handle_starttag(self, tag, attrs):
        attrs = {name: value or "" for name, value in attrs}
        theorem = tag == "div" and "ltx_theorem" in attrs.get("class", "").split()
        if not self.stack and not theorem:
            return
        node = ET.Element(tag, attrs)
        if self.stack:
            self.stack[-1].append(node)
        if theorem:
            self.trees.append(node)
        if tag not in _VOID:
            self.stack.append(node)

    def handle_endtag(self, tag):
        if self.stack and self.stack[-1].tag == tag:
            self.stack.pop()

    def handle_data(self, data):
        if self.stack:
            node = self.stack[-1]
            if len(node):
                node[-1].tail = (node[-1].tail or "") + data
            else:
                node.text = (node.text or "") + data


def math_markup(node: ET.Element) -> str:
    if node.tag not in _MATH_TAGS and node.tag not in {"a", "span"}:
        return ""
    content = html.escape(node.text or "") + "".join(
        math_markup(child) + html.escape(child.tail or "") for child in node
    )
    if node.tag in {"a", "span"}:
        # LaTeXML may wrap a cross-reference number inside mtext.
        return content
    attributes = "".join(
        f' {key}="{html.escape(value, quote=True)}"'
        for key, value in node.attrib.items() if key in _MATH_ATTRS
    )
    return f"<{node.tag}{attributes}>{content}</{node.tag}>"


def _body_parts(node):
    if node.text:
        yield node.text, None
    for child in node:
        classes = child.get("class", "").split()
        if child.tag == "math":
            plain = child.get("alttext") or "".join(child.itertext())
            yield plain, math_markup(child)
        elif child.tag not in {"script", "style"} and not _OMIT.intersection(classes):
            if child.tag in _BLOCK:
                yield " ", None
            yield from _body_parts(child)
            if child.tag in _BLOCK:
                yield " ", None
        if child.tail:
            yield child.tail, None


def statement_body(node: ET.Element) -> tuple[str, str]:
    parts = list(_body_parts(node))
    text = " ".join("".join(value for value, _ in parts).split())
    excerpt = []
    length = 0
    for value, math in parts:
        if length >= 160:
            excerpt.append("…")
            break
        if math:
            excerpt.append(math)
            length += len(value)
            continue
        value = re.sub(r"\s+", " ", value)
        stop = re.search(r"[。．]|\.(?=\s|$)", value)
        prefix = value[:stop.end()] if stop else value
        room = 160 - length
        excerpt.append(html.escape(prefix[:room]))
        if len(prefix) > room:
            excerpt.append("…")
            break
        length += len(prefix)
        if stop:
            break
    return text, "".join(excerpt).strip()
