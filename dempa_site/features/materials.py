"""Index only the text and stable article links actually published in a guide."""

from html.parser import HTMLParser
import json
from pathlib import Path
from urllib.parse import quote


class MaterialIndex(HTMLParser):
    def __init__(self):
        super().__init__()
        self.records = []
        self.identifier = None
        self.field = ""

    def add_page(self, path: str, source: str, body: str) -> None:
        self.path = path
        self.source = source
        self.feed(body)
        if self.identifier:
            raise ValueError(f"資料の項目が閉じていません：{path}")

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "article" and attributes.get("id"):
            self.identifier = attributes["id"]
            self.parts = {"title": [], "byline": [], "text": []}
            self.field = "text"
        if self.identifier:
            if tag in {"h2", "h3"}:
                self.field = "title"
            elif tag == "p" and attributes.get("class") in {"kn-byline", "kn-kicker", "ur-byline"}:
                self.field = "byline"
            elif tag in {"p", "li", "dt", "dd", "h4", "summary", "br", "div"}:
                self.parts[self.field].append(" ")

    def handle_data(self, data):
        if self.identifier:
            self.parts[self.field].append(data)

    def handle_endtag(self, tag):
        if not self.identifier:
            return
        if tag in {"h2", "h3", "p"}:
            self.field = "text"
        if tag != "article":
            return
        values = {key: " ".join("".join(parts).split()) for key, parts in self.parts.items()}
        if not values["title"]:
            raise ValueError(f"資料の項目名がありません：{self.identifier}")
        self.records.append({
            "id": self.identifier, "href": self.path + "#" + quote(self.identifier),
            "source": self.source, **values,
        })
        self.identifier = None

    def write(self, target: Path) -> None:
        self.close()
        if len({entry["href"] for entry in self.records}) != len(self.records):
            raise ValueError(f"資料の項目番号に重複があります：{target}")
        (target / "search.json").write_text(
            json.dumps(self.records, ensure_ascii=False, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
