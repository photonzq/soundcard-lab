"""Writes frontend/web/fonts/scm-icons.woff2, the icon font "SCM Icons" that stands in for the Windows icon fonts
(Segoe Fluent Icons, Segoe MDL2 Assets) where they are missing, and frontend/web/fonts/scm-icons-LICENSE.txt beside it.
It holds the twelve private-use code points the pages use, each with the Segoe code point and an outline drawn from
Microsoft's Fluent UI System Icons (MIT licence; github.com/microsoft/fluentui-system-icons, folder assets/, the
16 px regular style), with the metrics of the Segoe icon fonts: 2048 units per em, every glyph advancing 2048, ascent
2048 and descent 0 in hhea and OS/2, every outline inside the em above the baseline. Sources:
notes/framework/interfaces.md, Section 9.

The argument is a folder holding the twelve SVG files named in ICONS (ic_fluent_<name>_16_regular.svg, as in the
repository's assets/<Icon Name>/SVG/ folders) and the repository's LICENSE, which is copied unchanged beside the font;
--commit names the repository's commit they were taken from, written into the font's name table.

By default the outlines are taken unchanged: the 16 x 16 view box fills the em (128 font units a pixel), the y axis
is turned up, and each cubic Bezier becomes quadratic splines within 1 font unit; nothing else changes. With --fit,
each outline is also scaled about its centre, uniformly, so that its larger side equals the larger side of the
Segoe Fluent Icons glyph at the same code point, and moved to that glyph's centre (SEGOE_BOX; kept inside the em):
the Fluent icons keep a margin of 1 to 3 px of 16 that the Segoe glyphs do not, most of all the caption glyphs.
The output does not depend on the time of the build.

    python frontend/tools/make_icon_font.py <folder with the twelve SVGs and LICENSE> --commit <commit> [--fit]
"""
import argparse
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.boundsPen import BoundsPen, ControlBoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path

UPEM = 2048
DESIGN = 16  # px of the Fluent view box
SCALE = UPEM / DESIGN
# Segoe code point, glyph name (the name in Microsoft's Segoe Fluent Icons table), Fluent icon file.
ICONS = (
    (0xE713, "Setting", "ic_fluent_settings_16_regular.svg"),
    (0xE720, "Microphone", "ic_fluent_mic_16_regular.svg"),
    (0xE74F, "Mute", "ic_fluent_speaker_mute_16_regular.svg"),
    (0xE767, "Volume", "ic_fluent_speaker_2_16_regular.svg"),
    (0xE8BB, "ChromeClose", "ic_fluent_dismiss_16_regular.svg"),
    (0xE921, "ChromeMinimize", "ic_fluent_line_horizontal_1_16_regular.svg"),
    (0xE922, "ChromeMaximize", "ic_fluent_square_16_regular.svg"),
    (0xE923, "ChromeRestore", "ic_fluent_square_multiple_16_regular.svg"),
    (0xE946, "Info", "ic_fluent_info_16_regular.svg"),
    # the zoom buttons of the plots (interfaces.md, Section 9.8)
    (0xE71E, "Zoom", "ic_fluent_search_16_regular.svg"),
    (0xE7A7, "Undo", "ic_fluent_arrow_undo_16_regular.svg"),
    (0xE80F, "Home", "ic_fluent_home_16_regular.svg"),
)
# Bounding boxes (xMin, yMin, xMax, yMax, font units of 2048) of the Segoe Fluent Icons glyphs, version 1.54 of
# Windows 11, measured with fontTools' BoundsPen; used only by --fit.
SEGOE_BOX = {
    0xE713: (56, 0, 1992, 2048),
    0xE720: (320, 0, 1728, 2048),
    0xE74F: (0, 301, 1920, 1746),
    0xE767: (0, 161, 2048, 1887),
    0xE8BB: (0, 0, 2048, 2048),
    0xE921: (0, 1024, 2048, 1229),
    0xE922: (0, 0, 2048, 2048),
    0xE923: (0, 0, 2048, 2048),
    0xE946: (0, 128, 1920, 2048),
    0xE71E: (128, 128, 1920, 1920),
    0xE7A7: (256, 0, 1920, 2048),
    0xE80F: (128, 128, 1920, 2046),
}
WEB = Path(__file__).resolve().parents[1] / "web" / "fonts"
FIXED_TIME = 3786912000  # head.created and head.modified: 2024-01-01 00:00 UTC in seconds since 1904, for a stable file


def svg_paths(path):
    """The `d` attributes of an icon file, after checking that it is the plain form the repository uses: a 16 x 16
    view box and paths without a transform or an even-odd fill (which a TrueType outline could not keep)."""
    root = ET.parse(path).getroot()
    if root.get("viewBox") != f"0 0 {DESIGN} {DESIGN}":
        raise SystemExit(f"{path.name}: view box {root.get('viewBox')!r}, expected '0 0 16 16'")
    ds = []
    for el in root.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        if el.get("transform") or el.get("fill-rule") == "evenodd" or tag in ("g", "use", "clipPath", "mask"):
            raise SystemExit(f"{path.name}: <{tag}> with a transform, group, clip or even-odd fill is not handled")
        if tag == "path":
            ds.append(el.get("d"))
        elif tag != "svg":
            raise SystemExit(f"{path.name}: unexpected element <{tag}>")
    if not ds:
        raise SystemExit(f"{path.name}: no path")
    return ds


def fit_transform(rec, box):
    """Uniform scale about the outline's centre and a shift, so that the outline's larger side equals the larger side
    of `box` and its centre lies at the centre of `box`, kept inside the em."""
    bp, cp = BoundsPen(None), ControlBoundsPen(None)
    rec.replay(bp)
    rec.replay(cp)
    x0, y0, x1, y1 = bp.bounds  # the drawn outline
    c0, d0, c1, d1 = cp.bounds  # with the off-curve points, which a TrueType glyph's box includes
    bx0, by0, bx1, by1 = box
    s = min(max(bx1 - bx0, by1 - by0) / max(x1 - x0, y1 - y0), UPEM / (c1 - c0), UPEM / (d1 - d0))
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    # the centre where the box wants it, moved only as far as needed to keep the control points inside the em
    cx = min(max((bx0 + bx1) / 2, s * (mx - c0)), UPEM - s * (c1 - mx))
    cy = min(max((by0 + by1) / 2, s * (my - d0)), UPEM - s * (d1 - my))
    return (s, 0, 0, s, cx - s * mx, cy - s * my)


def glyph_from_svg(path, fit_box=None):
    rec = RecordingPen()
    # SVG y runs down from the top of the view box; the font's y runs up from the baseline, the view box's bottom.
    tpen = TransformPen(rec, (SCALE, 0, 0, -SCALE, 0, UPEM))
    for d in svg_paths(path):
        parse_path(d, tpen)
    tt = TTGlyphPen(None)
    out = Cu2QuPen(tt, max_err=1.0, reverse_direction=False)
    rec.replay(TransformPen(out, fit_transform(rec, fit_box)) if fit_box else out)
    return tt.glyph()


def build(folder, commit, fit=False, icons=ICONS, family="SCM Icons"):
    names = [".notdef"] + [n for _, n, _ in icons]
    glyphs = {".notdef": TTGlyphPen(None).glyph()}
    for cp, name, svg in icons:
        glyphs[name] = glyph_from_svg(folder / svg, SEGOE_BOX[cp] if fit else None)
    fb = FontBuilder(UPEM, isTTF=True)
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap({cp: name for cp, name, _ in icons})
    fb.setupGlyf(glyphs)
    glyf = fb.font["glyf"]
    metrics = {}
    for n in names:
        g = glyf[n]
        g.recalcBounds(glyf)
        if g.numberOfContours and not (0 <= g.xMin and g.xMax <= UPEM and 0 <= g.yMin and g.yMax <= UPEM):
            raise SystemExit(f"{n}: outline {g.xMin, g.yMin, g.xMax, g.yMax} leaves the em")
        metrics[n] = (UPEM, getattr(g, "xMin", 0))
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=UPEM, descent=0, lineGap=0)
    fb.setupNameTable({
        "familyName": family,
        "styleName": "Regular",
        "uniqueFontIdentifier": f"{family} Regular",
        "fullName": f"{family} Regular",
        "psName": family.replace(" ", "") + "-Regular",
        "version": "Version 1.000",
        "copyright": "Icon outlines from Fluent UI System Icons, Copyright (c) 2020 Microsoft Corporation, "
                     "MIT License.",
        "licenseDescription": "MIT License: see scm-icons-LICENSE.txt beside this font.",
        "description": f"Outlines of the 16 px regular icons of microsoft/fluentui-system-icons at commit {commit}"
                       + (", scaled to the extent of the Segoe glyphs" if fit else "")
                       + ", at the code points of the Segoe icon fonts.",
        "licenseInfoURL": f"https://github.com/microsoft/fluentui-system-icons/blob/{commit}/LICENSE",
    })
    fb.setupOS2(sTypoAscender=UPEM, sTypoDescender=0, sTypoLineGap=0, usWinAscent=UPEM, usWinDescent=0,
                usWeightClass=400, achVendID="NONE", fsType=0)
    fb.setupPost()
    font = fb.font
    font["head"].created = font["head"].modified = FIXED_TIME
    font["head"].fontRevision = 1.0
    font.recalcTimestamp = False  # keep FIXED_TIME when saving
    return font


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("folder", type=Path, help="folder with the twelve Fluent SVGs and the repository's LICENSE")
    ap.add_argument("--commit", required=True, help="the repository's commit the files were taken from (40 hex digits)")
    ap.add_argument("--fit", action="store_true", help="scale each outline to the Segoe glyph's extent")
    a = ap.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", a.commit):
        raise SystemExit("--commit: 40 lower-case hex digits")
    lic = a.folder / "LICENSE"
    if "MIT License" not in lic.read_text(encoding="utf-8"):
        raise SystemExit(f"{lic}: not the repository's MIT licence")
    font = build(a.folder, a.commit, fit=a.fit)
    WEB.mkdir(parents=True, exist_ok=True)
    font.flavor = "woff2"
    out = WEB / "scm-icons.woff2"
    font.save(out, reorderTables=False)
    shutil.copyfile(lic, WEB / "scm-icons-LICENSE.txt")
    sys.stdout.write(f"wrote {out} ({out.stat().st_size} bytes) and scm-icons-LICENSE.txt\n")


if __name__ == "__main__":
    main()
