"""make_icons.py: the badge letters from packaging/icons/badge_letters.svg (Consolas outlines, the user's choice) in
place of the hand-drawn pixel and stroke letters. Each replaced text must occur exactly once."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
p = ROOT / "packaging/make_icons.py"
t = p.read_text(encoding="utf-8")

REPLACEMENTS = [
    # the docstring
    ("""size and averaged down. The badge's edges fall on whole pixels; up to 24 px its letter is a 5 x 7 pixel letter drawn
pixel by pixel, so that it stays sharp, and from 32 px it is drawn with round strokes. The badge stays below the
trace's left end (half the height, 54 dp), apart from 16 to 24 px, where it covers that end.

Run it after a change of the two drawables, and commit what it writes (the build reads the files, it does not run
this script):
  python packaging/make_icons.py [--preview sheet.png]
It needs Pillow. --preview also writes a sheet of every size of every icon, enlarged, for a look by eye.
""",
     """size and averaged down. The badge's edges fall on whole pixels. Its letter is Consolas Bold (the user's choice),
from the outlines in packaging/icons/badge_letters.svg, which scripts_archive/app_icons/extract_badge_glyphs.py wrote
once from the font; this script needs no font. The letter's cap height is a whole number of pixels and its baseline and
left edge lie on pixel edges, so that its straight strokes stay sharp at the small sizes. The badge stays below the
trace's left end (half the height, 54 dp), apart from 16 to 24 px, where it covers that end.

Run it after a change of the two drawables or of the letters, and commit what it writes (the build reads the files,
it does not run this script):
  python packaging/make_icons.py [--preview sheet.png] [--letters other.svg]
It needs Pillow. --preview also writes a sheet of every size of every icon, enlarged, for a look by eye.
"""),
    # the constants
    ("""ROOT = Path(__file__).resolve().parent.parent
DRAWABLES""", """ROOT = Path(__file__).resolve().parent.parent
LETTERS = ROOT / "packaging/icons/badge_letters.svg"
DRAWABLES"""),
    ("""BADGE_SIDE = {16: 8, 20: 9, 24: 10, 32: 13, 40: 16, 48: 19, 64: 26}
PIXEL_LETTER_MAX = 24   # the largest size with the pixel letter

# The pixel letters (5 columns x 7 rows), for 24 px and below.
PIXEL_LETTERS = {
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "G": [".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".###."],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
}
""", """BADGE_SIDE = {16: 8, 20: 9, 24: 10, 32: 13, 40: 16, 48: 19, 64: 26}
LETTER_CAP = 0.62       # the letter's cap height as a part of the badge's side, rounded to whole pixels
"""),
    # the path parser: quadratic curves, which TrueType outlines use
    ("""            x, y = p[4], p[5]
        elif c == "A":""", """            x, y = p[4], p[5]
        elif c == "Q":
            p = [num() for _ in range(4)]
            if rel:
                p = [p[k] + (x if k % 2 == 0 else y) for k in range(4)]
            x0, y0 = x, y
            for k in range(1, 17):
                t = k / 16
                a, b, e = (1 - t) ** 2, 2 * (1 - t) * t, t * t
                cur[0].append((a * x0 + b * p[0] + e * p[2], a * y0 + b * p[1] + e * p[3]))
            x, y = p[2], p[3]
        elif c == "A":"""),
    ("""    \"\"\"Path data (the SVG syntax Android's pathData uses: M L H V C A Z, absolute and relative) as subpaths, each a""",
     """    \"\"\"Path data (the SVG syntax Android's pathData uses: M L H V C Q A Z, absolute and relative) as subpaths, each a"""),
]

# the hand-drawn letters out, the outline letters in
start = t.index("def draw_letter_vector(")
end = t.index("def render(")
REPLACEMENTS.append((t[start:end], '''def read_letters(path):
    """The badge letters' outlines: {letter: (subpaths, width)} in font units (y down from the cap height), and the
    cap height."""
    root = ET.parse(path).getroot()
    cap = float(root.get("data-cap-height"))
    letters = {}
    for p in root.iter("{http://www.w3.org/2000/svg}path"):
        letters[p.get("id")] = (parse_path(p.get("d")), float(p.get("data-width")))
    return letters, cap


def draw_letter(img, letters, letter, box, size):
    """The badge's letter, white, filled by the even-odd rule (each contour XOR the others, so that the counters of
    G and R stay open). box = (x0, y0, side) of the badge in pixels of the target size; img is the supersampled
    canvas. The cap height is a whole number of pixels, the baseline and the left edge lie on pixel edges."""
    outlines, cap = letters
    subpaths, width = outlines[letter]
    x0, y0, side = box
    cap_px = max(5, round(side * LETTER_CAP))
    k = cap_px / cap                                    # target pixels per font unit
    left = x0 + round((side - width * k) / 2)
    top = y0 + round((side - cap_px) / 2)
    mask = Image.new("1", img.size, 0)
    for pts, _closed in subpaths:
        one = Image.new("1", img.size, 0)
        ImageDraw.Draw(one).polygon([((left + u * k) * SS, (top + v * k) * SS) for u, v in pts], fill=1)
        mask = ImageChops.logical_xor(mask, one)
    img.paste(WHITE, (0, 0), mask.convert("L"))


'''))
REPLACEMENTS += [
    ("""def render(paths, size, letter=None):
    \"\"\"One size of one icon as an RGBA image.\"\"\"""", """def render(paths, size, letter=None, letters=None):
    \"\"\"One size of one icon as an RGBA image; letters: read_letters' outlines, for a badge.\"\"\""""),
    ("""        if size <= PIXEL_LETTER_MAX:
            rows = PIXEL_LETTERS[letter]
            k = 1
            gx = x0 + (side - 5 * k) // 2
            gy = y0 + (side - 7 * k + 1) // 2
            for r, row in enumerate(rows):
                for c, ch in enumerate(row):
                    if ch == "#":
                        px, py = (gx + c * k) * SS, (gy + r * k) * SS
                        draw.rectangle([px, py, px + k * SS - 1, py + k * SS - 1], fill=WHITE)
        else:
            draw_letter_vector(draw, letter, (x0 * SS, y0 * SS, side * SS), WHITE)
""", """        draw_letter(img, letters, letter, (x0, y0, side), size)
"""),
    ("from PIL import Image, ImageDraw", "from PIL import Image, ImageChops, ImageDraw"),
    # the callers
    ("""def preview(paths, out):""", """def preview(paths, letters, out):"""),
    ("""                im = render(paths, n, letter)
                big = im.resize""", """                im = render(paths, n, letter, letters)
                big = im.resize"""),
    ("""    ap.add_argument("--preview", type=Path, help="also write a sheet of every size of every icon, enlarged")
    a = ap.parse_args()
    paths = read_drawables()""", """    ap.add_argument("--preview", type=Path, help="also write a sheet of every size of every icon, enlarged")
    ap.add_argument("--letters", type=Path, default=LETTERS, help="the badge letters' outlines (default: %(default)s)")
    a = ap.parse_args()
    paths = read_drawables()
    letters = read_letters(a.letters)"""),
    ("""              ico_bytes([render(paths, n, letter) for n in WINDOWS_SIZES], png_from=256))""",
     """              ico_bytes([render(paths, n, letter, letters) for n in WINDOWS_SIZES], png_from=256))"""),
    ("""        preview(paths, a.preview)""", """        preview(paths, letters, a.preview)"""),
]

for old, new in REPLACEMENTS:
    n = t.count(old)
    if n != 1:
        raise SystemExit(f"found {n} times: {old[:70]!r}")
    t = t.replace(old, new)
p.write_bytes(t.encode("utf-8"))
print(f"{p}: {len(REPLACEMENTS)} replacements")
