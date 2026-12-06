"""Regenerate the committed icon subset after npm ci in webapp.

uv run --no-project --python 3.12 --with 'fonttools[woff]==4.63.0' python scripts/build_icon_font.py
"""

import json
import shutil
import subprocess
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    webapp = root / "webapp"
    node = shutil.which("node")
    if node is None:
        raise RuntimeError("Node is required")
    subprocess.run([node, str(webapp / "scripts/check-icons.mjs"), "--write"], check=True)
    names = json.loads((webapp / "src/assets/icon-names.json").read_text())
    source = webapp / "node_modules/material-symbols/material-symbols-rounded.woff2"
    with TTFont(source, recalcTimestamp=False) as font:
        available = set(font.getGlyphOrder())
        missing = set(names) - available
        if missing:
            raise ValueError(f"Missing source glyphs: {sorted(missing)}")
        options = subset.Options()
        # Explicit output glyphs keep only selected ligatures. Default closure
        # over the alphabet would retain practically the entire icon font.
        options.layout_closure = False
        subsetter = subset.Subsetter(options=options)
        glyphs = names + [name + ".fill" for name in names if name + ".fill" in available]
        subsetter.populate(glyphs=glyphs, text="".join(names))
        subsetter.subset(font)
        font.flavor = "woff2"
        font.save(webapp / "src/assets/material-symbols-rounded-subset.woff2")
    shutil.copyfile(
        webapp / "node_modules/material-symbols/LICENSE",
        webapp / "src/assets/MaterialSymbols-LICENSE",
    )


if __name__ == "__main__":
    main()
