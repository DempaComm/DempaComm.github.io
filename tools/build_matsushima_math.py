"""Refresh the errata reader's local MathML when its published TeX changes."""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "papers/2026-11-08-01/ERRATA.json"
TARGET = ROOT / "content/matsushima-errata/mathml.json"
MATH = re.compile(r"\$[^$]+?\$|\\\[.*?\\\]", re.S)


def main() -> None:
    issues = json.loads(SOURCE.read_text(encoding="utf-8"))["issues"]
    formulas = sorted({
        match.group() for issue in issues for name, value in issue.items()
        if name.endswith("_tex") for match in MATH.finditer(value)
    })
    rendered = {}
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        for start in range(0, len(formulas), 100):
            batch = formulas[start:start + 100]
            source = "\n\\par\n".join(batch)
            (folder / "formulas.tex").write_text(
                "\\documentclass{article}\n\\usepackage{amsmath,amssymb}\n"
                "\\begin{document}\n" + source + "\n\\end{document}\n",
                encoding="utf-8",
            )
            subprocess.run([
                "latexmlc", "--quiet", "--format=xhtml", "--nodefaultresources",
                "--dest=formulas.xhtml", "formulas.tex",
            ], cwd=folder, check=True)
            root = ET.parse(folder / "formulas.xhtml")
            maths = root.findall(".//{http://www.w3.org/1998/Math/MathML}math")
            for expression, math in zip(batch, maths, strict=True):
                for node in math.iter():
                    node.tag = node.tag.rsplit("}", 1)[-1]
                    for key in ("id", "class", "alttext"):
                        node.attrib.pop(key, None)
                    if node.tail and not node.tail.strip():
                        node.tail = None
                    if node.text and not node.text.strip() and node.tag != "mtext":
                        node.text = None
                math.tail = None
                rendered[expression] = ET.tostring(math, encoding="unicode")
    TARGET.write_text(json.dumps(rendered, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(rendered)} formulas written to {TARGET.name}")


if __name__ == "__main__":
    main()
