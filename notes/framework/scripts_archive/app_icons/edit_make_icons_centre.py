"""make_icons.py: the badge letter at the badge's geometric centre (the user: "the fonts are not really centered at
the blue block"). Before, the left edge and the top were rounded to whole pixels, which left the letter up to half a
pixel off the centre each way (6 % of the badge at 16 px). Now, for each size, a search over the badge's side (within a
pixel of the table's) and the cap height (near 0.62 of the side) keeps the badge's side and the cap height of the same
parity, so that the letter is centred vertically with its baseline on a pixel edge, places each letter exactly at the
centre horizontally, and of those combinations takes the one whose E, G and R left edges lie nearest to pixel edges
(the sharpest stems). Each replaced text must occur exactly once."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
p = ROOT / "packaging/make_icons.py"
t = p.read_text(encoding="utf-8")

R = [
    ("""# The badge's side in pixels for each size, 0.40 of the icon (0.5 at 16 px, where the letter needs 7 rows and a
# margin); beyond the table, 0.40 of the size.
BADGE_SIDE = {16: 8, 20: 9, 24: 10, 32: 13, 40: 16, 48: 19, 64: 26}
LETTER_CAP = 0.62       # the letter's cap height as a part of the badge's side, rounded to whole pixels: up to
ODD_CAP_MAX = 64        # this size to the nearest odd number, so that the E's three bars fall on whole pixel rows
""", """# The badge's planned side in pixels for each size, 0.40 of the icon (0.5 at 16 px, where the letter needs room);
# beyond the table, 0.40 of the size. badge_geometry() takes a side within a pixel of it.
BADGE_SIDE = {16: 8, 20: 9, 24: 10, 32: 13, 40: 16, 48: 19, 64: 26}
LETTER_CAP = 0.62       # the letter's cap height as a part of the badge's side
CAP_SPAN = 0.07         # how far the cap height may stray from that part in badge_geometry()'s search
ODD_CAP_MAX = 64        # up to this size the cap height is odd, so that the E's three bars fall on whole pixel rows
"""),
    ("""def draw_letter(img, letters, letter, box, size):
    \"\"\"The badge's letter, white, filled by the even-odd rule (each contour XOR the others, so that the counters of
    G and R stay open). box = (x0, y0, side) of the badge in pixels of the target size; img is the supersampled
    canvas. The cap height is a whole number of pixels (an odd one up to ODD_CAP_MAX), the baseline and the left edge
    lie on pixel edges.\"\"\"
    outlines, cap = letters
    subpaths, width = outlines[letter]
    x0, y0, side = box
    want = side * LETTER_CAP
    cap_px = max(5, 2 * round((want - 1) / 2) + 1 if size <= ODD_CAP_MAX else round(want))
    k = cap_px / cap                                    # target pixels per font unit
    left = x0 + round((side - width * k) / 2)
    top = y0 + round((side - cap_px) / 2)
""", """def badge_geometry(size, letters):
    \"\"\"The badge's side and the letter's cap height in pixels for one size, the same for the three letters.

    The letter is put at the badge's geometric centre: its ink box's centre on the badge's centre. Vertically that puts
    the baseline on a pixel edge when the side and the cap height have the same parity (the E's bars then fill whole
    rows); horizontally the left edge falls wherever the centre puts it. So the search keeps the parity, an odd cap
    height up to ODD_CAP_MAX, a side within a pixel of BADGE_SIDE's and a cap height within CAP_SPAN of LETTER_CAP of
    the side, and takes the combination whose three left edges lie nearest to pixel edges in sum (the sharpest
    stems); ties go to the side nearest the planned one, then to the cap height nearest LETTER_CAP.\"\"\"
    outlines, cap = letters
    planned = BADGE_SIDE.get(size, round(size * 0.40))
    best = None
    for side in (planned - 1, planned, planned + 1):
        for cap_px in range(5, side):
            if abs(cap_px / side - LETTER_CAP) > CAP_SPAN or (side - cap_px) % 2:
                continue
            if size <= ODD_CAP_MAX and cap_px % 2 == 0:
                continue
            k = cap_px / cap
            blur = sum(abs((f := (side - w * k) / 2) - round(f)) for _, w in outlines.values())
            score = (round(blur, 6), abs(side - planned), abs(cap_px / side - LETTER_CAP))
            if best is None or score < best[0]:
                best = (score, side, cap_px)
    if best is None:
        raise SystemExit(f"{size} px: no badge side and cap height fit the rules")
    return best[1], best[2]


def draw_letter(img, letters, letter, box):
    \"\"\"The badge's letter, white, filled by the even-odd rule (each contour XOR the others, so that the counters of
    G and R stay open), its ink box centred on the badge. box = (x0, y0, side, cap_px) in pixels of the target size
    (badge_geometry); img is the supersampled canvas.\"\"\"
    outlines, cap = letters
    subpaths, width = outlines[letter]
    x0, y0, side, cap_px = box
    k = cap_px / cap                                    # target pixels per font unit
    top_ink, bottom_ink = INK_ROWS[letter]
    left = x0 + (side - width * k) / 2
    top = y0 + side / 2 - (top_ink + bottom_ink) / 2 * k
"""),
    ("""        letters[p.get("id")] = (parse_path(p.get("d")), float(p.get("data-width")))
    return letters, cap""", """        letters[p.get("id")] = (parse_path(p.get("d")), float(p.get("data-width")))
        INK_ROWS[p.get("id")] = (float(p.get("data-top")), float(p.get("data-bottom")))
    return letters, cap"""),
    ("""def read_letters(path):""", """INK_ROWS = {}   # each letter's ink from its top to its bottom, font units below the cap height (G overshoots)


def read_letters(path):"""),
    ("""        side = BADGE_SIDE.get(size, round(size * 0.40))
        x0, y0 = 0, size - side                    # whole pixels at the target size""",
     """        side, cap_px = badge_geometry(size, letters)
        x0, y0 = 0, size - side                    # whole pixels at the target size"""),
    ("""        draw_letter(img, letters, letter, (x0, y0, side), size)""",
     """        draw_letter(img, letters, letter, (x0, y0, side, cap_px))"""),
    ("""so
that the E's three bars each fall on one pixel row) and its baseline and left edge lie on pixel edges, so that its
straight strokes stay sharp at the small sizes.""", """so
that the E's three bars each fall on one pixel row). The letter's ink box is centred on the badge exactly; for each
size the badge's side and the cap height are searched so that the baseline lies on a pixel edge and the letters' left
edges lie as near to pixel edges as can be (badge_geometry)."""),
]
for old, new in R:
    n = t.count(old)
    if n != 1:
        raise SystemExit(f"found {n} times: {old[:70]!r}")
    t = t.replace(old, new)
p.write_bytes(t.encode("utf-8"))
print(f"{p}: {len(R)} replacements")

# Second step (run after the first): at 32 px the planned side 13 left no odd cap height within 0.07 of 0.62 x 13
# (7.15 to 8.97 px), and the sides 12 and 14 cannot hold an odd cap height with the same parity; 0.08 lets 9 px in.
t = p.read_text(encoding="utf-8")
old = "CAP_SPAN = 0.07         # how far"
if t.count(old) == 1:
    t = t.replace(old, "CAP_SPAN = 0.08         # how far")
    p.write_bytes(t.encode("utf-8"))
    print(f"{p}: CAP_SPAN 0.08")
