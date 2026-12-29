"""make_icons.py: the letter's cap height rounded to an odd number of pixels up to 64 px, so that the three bars of
the E (and the G's bar, the R's bowl) fall on whole pixel rows; with an even cap height the middle bar straddles two
rows and smears (seen at 20 and 24 px)."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
p = ROOT / "packaging/make_icons.py"
t = p.read_text(encoding="utf-8")
R = [
("""LETTER_CAP = 0.62       # the letter's cap height as a part of the badge's side, rounded to whole pixels
""", """LETTER_CAP = 0.62       # the letter's cap height as a part of the badge's side, rounded to whole pixels: up to
ODD_CAP_MAX = 64        # this size to the nearest odd number, so that the E's three bars fall on whole pixel rows
"""),
("""    cap_px = max(5, round(side * LETTER_CAP))
""", """    want = side * LETTER_CAP
    cap_px = max(5, 2 * round((want - 1) / 2) + 1 if size <= ODD_CAP_MAX else round(want))
"""),
("""canvas. The cap height is a whole number of pixels, the baseline and the left edge lie on pixel edges.\"\"\"""",
 """canvas. The cap height is a whole number of pixels (an odd one up to ODD_CAP_MAX), the baseline and the left edge
    lie on pixel edges.\"\"\""""),
("""The letter's cap height is a whole number of pixels and its baseline and
left edge lie on pixel edges, so that its straight strokes stay sharp at the small sizes.""",
 """The letter's cap height is a whole number of pixels (an odd number up to 64 px, so
that the E's three bars each fall on one pixel row) and its baseline and left edge lie on pixel edges, so that its
straight strokes stay sharp at the small sizes."""),
]
for a, b in R:
    n = t.count(a)
    if n != 1:
        raise SystemExit(f"found {n} times: {a[:70]!r}")
    t = t.replace(a, b)
p.write_bytes(t.encode("utf-8"))
print(f"{p}: {len(R)} replacements")
