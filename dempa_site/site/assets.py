"""Deterministic public assets; source file layout does not change public URLs."""
import json
from pathlib import Path
import shutil

from dempa_site.catalog.search_terms import SEARCH_ALIASES

STATIC_ASSETS = (
    "favicon.ico",
    "favicon-16.png",
    "favicon-32.png",
    "apple-touch-icon.png",
    "icon-192.png",
    "icon-512.png",
    "og-image.png",
    "site.webmanifest",
)

STYLE_PARTS = ('00-base.css', '10-catalog.css', '20-exploration.css', '30-reader.css', '40-search.css', '50-responsive.css')
ROOT_SCRIPTS = ("search.js", "full-text-search.js", "statements.js")
PACKAGE_SCRIPTS = {
    "html-reader.js": "html_reader.js",
    "discovery.js": "discovery.js",
    "search-engine.js": "search_engine.js",
    "phrase-search.js": "phrase_search.js",
    "search-results.js": "search_results.js",
    "statement-lookup.js": "statement_lookup.js",
    "statement-search.js": "statement_search.js",
    "material-search.js": "material_search.js",
    "search-terms.js": "search_terms.js",
}


def stylesheet_bytes(root: Path) -> bytes:
    """Keep the established cascade order, including whitespace between rules."""
    return b"".join((root / "assets" / "styles" / name).read_bytes() for name in STYLE_PARTS)


def write_search_aliases(output: Path) -> None:
    (output / "search-aliases.js").write_text(
        "export const aliases = " + json.dumps(SEARCH_ALIASES, ensure_ascii=False) + ";\n",
        encoding="utf-8",
    )


def copy_site_assets(root: Path, output: Path) -> None:
    (output / "styles.css").write_bytes(stylesheet_bytes(root))
    write_search_aliases(output)
    for name in (*ROOT_SCRIPTS, *STATIC_ASSETS):
        shutil.copy2(root / name, output / name)
    for name, source in PACKAGE_SCRIPTS.items():
        shutil.copy2(Path(__file__).with_name(source), output / name)
