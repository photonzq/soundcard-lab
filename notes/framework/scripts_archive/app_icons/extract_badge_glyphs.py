"""Run once: the outlines of the badge letters E, G and R as SVG path data (framework_plan.md, Section 177).

The engine's, the gateway's and the recorder's icons carry a badge with a letter (packaging/make_icons.py). The user
chose Consolas for the letters. This script reads the three glyphs' outlines from a Consolas font file of the
computer it runs on and writes them, as plain path data, into packaging/icons/badge_letters.svg, which the repository
keeps; make_icons.py reads that file and needs no font. The font file itself is not copied anywhere.

  python extract_badge_glyphs.py [--font C:/Windows/Fonts/consolab.ttf] [--out packaging/icons/badge_letters.svg]

Coordinates: font units, x from the glyph's left edge (its bounding box), y downwards from the cap height, so that the
cap height is y = 0 and the baseline y = capHeight. Each <path> carries its letter as id; the <svg> element carries
the font's cap height and units per em. TrueType outlines are quadratic, so the path data holds M, L, Q and Z only.
"""

import argparse
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[4]   # scripts_archive/app_icons -> the repository
LETTERS = "EGR"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--font", default="C:/Windows/Fonts/consolab.ttf", help="the font file (default: Consolas Bold)")
    ap.add_argument("--out", type=Path, default=ROOT / "packaging/icons/badge_letters.svg")
    a = ap.parse_args()

    font = TTFont(a.font)
    name = font["name"].getDebugName(4)
    upem = font["head"].unitsPerEm
    cap = font["OS/2"].sCapHeight
    glyphs = font.getGlyphSet()
    cmap = font.getBestCmap()

    paths = []
    for ch in LETTERS:
        g = glyphs[cmap[ord(ch)]]
        bounds = BoundsPen(glyphs)
        g.draw(bounds)
        xmin, ymin, xmax, ymax = bounds.bounds
        svg = SVGPathPen(glyphs, ntos=lambda v: f"{v:g}")
        g.draw(TransformPen(svg, (1, 0, 0, -1, -xmin, cap)))   # x from the left edge, y down from the cap height
        d = svg.getCommands()
        paths.append(f'<path id="{ch}" data-width="{xmax - xmin:g}" data-top="{cap - ymax:g}" '
                     f'data-bottom="{cap - ymin:g}" d="{d}"/>')
        print(f"  {ch}: width {xmax - xmin:g}, from {cap - ymax:g} to {cap - ymin:g} below the cap height, "
              f"{len(d)} characters of path data")

    text = "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" data-cap-height="{cap}" data-units-per-em="{upem}">',
        f"<!-- The badge letters of the program's icons: the outlines of {name} for {LETTERS}, in font units, y down "
        "from the cap height. Written once by notes/framework/scripts_archive/app_icons/extract_badge_glyphs.py; read "
        "by packaging/make_icons.py. -->",
        *paths,
        "</svg>",
        "",
    ])
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_bytes(text.encode("utf-8"))
    print(f"  {a.out}: {len(text)} bytes ({name}, cap height {cap} of {upem} units per em)")


if __name__ == "__main__":
    main()
