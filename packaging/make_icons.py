"""The program's icons, drawn from the Android launcher icon (notes/framework/framework_plan.md, Section 177).

The two vector drawables of the Android launcher, android/res/drawable/ic_scope_grid.xml (the light grid) and
ic_scope_trace.xml (the scope trace with its trigger dot), are the one drawing. This script reads them and writes:

  packaging/icons/soundcardlab.ico   the launcher's icon (soundcardlab.exe), the drawing alone
  packaging/icons/engine.ico         engine.exe: the drawing with a badge "E" at the bottom left
  packaging/icons/gateway.ico        gateway.exe: badge "G"
  packaging/icons/recorder.ico       recorder.exe: badge "R"
  packaging/icons/soundcardlab.svg   the drawing for a Linux desktop entry (hicolor/scalable/apps)
  frontend/web/favicon.ico           the pages' icon, the drawing alone

Each icon shows the central 72 dp of the 108 dp canvas under a rounded square (corner radius 12 dp), the part an
Android launcher shows; the favicon had the same crop before (scripts_archive/android_port/make_favicon.html).

The Windows icons hold 16, 20, 24, 32, 40, 48 and 64 px as 32-bit bitmaps and 256 px as PNG, the usual layout for a
program's icon; the favicon holds 16, 24, 32, 48, 64 and 128 px as PNG, as before. Each size is drawn at 16 times its
size and averaged down. The badge's edges fall on whole pixels. Its letter is Consolas Bold (the user's choice), from
the outlines in packaging/icons/badge_letters.svg, which scripts_archive/app_icons/extract_badge_glyphs.py wrote once
from the font; this script needs no font. The letter's ink box is centred on the badge exactly. For each size the
badge's side and the letter's cap height are searched (badge_geometry) so that the baseline lies on a pixel edge, the
cap height is odd up to 64 px (the E's three bars then each fall on one pixel row) and the letters' left edges lie as
near to pixel edges as can be. The badge stays below the trace's left end (half the height, 54 dp), apart from 16 to
24 px, where it covers that end.

Run it after a change of the two drawables or of the letters, and commit what it writes (the build reads the files,
it does not run this script):
  python packaging/make_icons.py [--preview sheet.png] [--letters other.svg]
It needs Pillow. --preview also writes a sheet of every size of every icon, enlarged, for a look by eye.
"""

import argparse
import io
import math
import os
import re
import struct
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
LETTERS = ROOT / "packaging/icons/badge_letters.svg"
DRAWABLES = [ROOT / "android/res/drawable/ic_scope_grid.xml", ROOT / "android/res/drawable/ic_scope_trace.xml"]
ANDROID = "{http://schemas.android.com/apk/res/android}"

VIEW = 108.0     # the drawables' viewport, dp
CROP = 18.0      # the crop's left and top edge: the central 72 dp, as an Android launcher shows
SIDE = 72.0
RADIUS = 12.0    # the rounded square's corner radius, dp (as make_favicon.html)
SS = 16          # supersampling factor

BADGE_BLUE = (0x0F, 0x6C, 0xBD)   # the trace's own colour (ic_scope_trace.xml, strokeColor)
WHITE = (255, 255, 255)

WINDOWS_SIZES = [16, 20, 24, 32, 40, 48, 64, 256]
FAVICON_SIZES = [16, 24, 32, 48, 64, 128]

# The badge's planned side in pixels for each size, 0.40 of the icon (0.5 at 16 px, where the letter needs room);
# beyond the table, 0.40 of the size. badge_geometry() takes a side within a pixel of it.
BADGE_SIDE = {16: 8, 20: 9, 24: 10, 32: 13, 40: 16, 48: 19, 64: 26}
LETTER_CAP = 0.62       # the letter's cap height as a part of the badge's side
CAP_SPAN = 0.08         # how far the cap height may stray from that part in badge_geometry()'s search
ODD_CAP_MAX = 64        # up to this size the cap height is odd, so that the E's three bars fall on whole pixel rows


# ---- the drawables' path data ----------------------------------------------------------------------------------------

TOKEN = re.compile(r"[A-Za-z]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def arc_points(x1, y1, rx, ry, phi_deg, large, sweep, x2, y2, steps_per_rad=32):
    """An SVG elliptical arc (SVG 1.1, Appendix F.6.5: endpoint to centre parameterization) as points after (x1, y1)."""
    if rx == 0 or ry == 0 or (x1 == x2 and y1 == y2):
        return [(x2, y2)]
    phi = math.radians(phi_deg)
    cp, sp = math.cos(phi), math.sin(phi)
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    x1p, y1p = cp * dx + sp * dy, -sp * dx + cp * dy
    rx, ry = abs(rx), abs(ry)
    lam = x1p * x1p / (rx * rx) + y1p * y1p / (ry * ry)
    if lam > 1:
        rx, ry = rx * math.sqrt(lam), ry * math.sqrt(lam)
    num = rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p
    den = rx * rx * y1p * y1p + ry * ry * x1p * x1p
    coef = math.sqrt(max(0.0, num / den)) * (-1 if large == sweep else 1)
    cxp, cyp = coef * rx * y1p / ry, -coef * ry * x1p / rx
    cx, cy = cp * cxp - sp * cyp + (x1 + x2) / 2, sp * cxp + cp * cyp + (y1 + y2) / 2

    def angle(ux, uy, vx, vy):
        a = math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
        return a

    t1 = angle(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    dt = angle((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not sweep and dt > 0:
        dt -= 2 * math.pi
    elif sweep and dt < 0:
        dt += 2 * math.pi
    n = max(2, int(abs(dt) * steps_per_rad))
    pts = []
    for i in range(1, n + 1):
        t = t1 + dt * i / n
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.append((cp * x - sp * y + cx, sp * x + cp * y + cy))
    return pts


def parse_path(d):
    """Path data (the SVG syntax Android's pathData uses: M L H V C Q A Z, absolute and relative) as subpaths, each a
    list of points with a closed flag. Curves are cut into short straight pieces."""
    toks = TOKEN.findall(d)
    i, cmd = 0, None
    x = y = sx = sy = 0.0
    subs, cur = [], None

    def num():
        nonlocal i
        v = float(toks[i])
        i += 1
        return v

    while i < len(toks):
        if re.fullmatch(r"[A-Za-z]", toks[i]):
            cmd = toks[i]
            i += 1
            if cmd in "Zz":
                if cur:
                    cur[1] = True
                x, y = sx, sy
                cur = None
                continue
        rel = cmd.islower()
        c = cmd.upper()
        if c == "M":
            nx, ny = num(), num()
            x, y = (x + nx, y + ny) if rel else (nx, ny)
            sx, sy = x, y
            cur = [[(x, y)], False]
            subs.append(cur)
            cmd = "l" if rel else "L"   # further pairs are lines
        elif c == "L":
            nx, ny = num(), num()
            x, y = (x + nx, y + ny) if rel else (nx, ny)
            cur[0].append((x, y))
        elif c == "H":
            nx = num()
            x = x + nx if rel else nx
            cur[0].append((x, y))
        elif c == "V":
            ny = num()
            y = y + ny if rel else ny
            cur[0].append((x, y))
        elif c == "C":
            p = [num() for _ in range(6)]
            if rel:
                p = [p[k] + (x if k % 2 == 0 else y) for k in range(6)]
            x0, y0 = x, y
            for k in range(1, 33):
                t = k / 32
                a, b, c2, e = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
                cur[0].append((a * x0 + b * p[0] + c2 * p[2] + e * p[4], a * y0 + b * p[1] + c2 * p[3] + e * p[5]))
            x, y = p[4], p[5]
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
        elif c == "A":
            rx, ry, phi, large, sweep, nx, ny = (num() for _ in range(7))
            if rel:
                nx, ny = x + nx, y + ny
            cur[0].extend(arc_points(x, y, rx, ry, phi, int(large), int(sweep), nx, ny))
            x, y = nx, ny
        else:
            raise ValueError(f"path command {cmd} is not handled")
    return [(pts, closed) for pts, closed in subs]


def read_drawables():
    """The paths of the two drawables, in drawing order: dicts with the path data and its fill or stroke."""
    paths = []
    for f in DRAWABLES:
        root = ET.parse(f).getroot()
        if float(root.get(ANDROID + "viewportWidth")) != VIEW or float(root.get(ANDROID + "viewportHeight")) != VIEW:
            sys.exit(f"{f}: the viewport is not {VIEW:g} x {VIEW:g} dp")
        for p in root.findall("path"):
            paths.append({
                "d": " ".join(p.get(ANDROID + "pathData").split()),
                "fill": p.get(ANDROID + "fillColor"),
                "stroke": p.get(ANDROID + "strokeColor"),
                "width": float(p.get(ANDROID + "strokeWidth", "0")),
                "cap": p.get(ANDROID + "strokeLineCap", "butt"),
            })
    return paths


def colour(hexstr):
    h = hexstr.lstrip("#")
    if len(h) == 8:      # Android's #AARRGGBB; every colour of the two drawables is opaque
        h = h[2:]
    return tuple(int(h[k:k + 2], 16) for k in (0, 2, 4))


# ---- drawing ---------------------------------------------------------------------------------------------------------

def stroke_polyline(draw, pts, width, fill, round_cap):
    """A stroked polyline: one quadrilateral per piece, and a disc at every point for round caps and joins."""
    r = width / 2
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        dx, dy = x2 - x1, y2 - y1
        n = math.hypot(dx, dy)
        if n == 0:
            continue
        ox, oy = -dy / n * r, dx / n * r
        draw.polygon([(x1 + ox, y1 + oy), (x2 + ox, y2 + oy), (x2 - ox, y2 - oy), (x1 - ox, y1 - oy)], fill=fill)
    if round_cap:
        for x, y in pts:
            draw.ellipse([x - r, y - r, x + r, y + r], fill=fill)


INK_ROWS = {}   # each letter's ink from its top to its bottom, font units below the cap height (G overshoots)


def read_letters(path):
    """The badge letters' outlines: {letter: (subpaths, width)} in font units (y down from the cap height), and the
    cap height."""
    root = ET.parse(path).getroot()
    cap = float(root.get("data-cap-height"))
    letters = {}
    for p in root.iter("{http://www.w3.org/2000/svg}path"):
        letters[p.get("id")] = (parse_path(p.get("d")), float(p.get("data-width")))
        INK_ROWS[p.get("id")] = (float(p.get("data-top")), float(p.get("data-bottom")))
    return letters, cap


def badge_geometry(size, letters):
    """The badge's side and the letter's cap height in pixels for one size, the same for the three letters.

    The letter is put at the badge's geometric centre: its ink box's centre on the badge's centre. Vertically that puts
    the baseline on a pixel edge when the side and the cap height have the same parity (the E's bars then fill whole
    rows); horizontally the left edge falls wherever the centre puts it. So the search keeps the parity, an odd cap
    height up to ODD_CAP_MAX, a side within a pixel of BADGE_SIDE's and a cap height within CAP_SPAN of LETTER_CAP of
    the side, and takes the combination whose three left edges lie nearest to pixel edges in sum (the sharpest
    stems); ties go to the side nearest the planned one, then to the cap height nearest LETTER_CAP."""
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
    """The badge's letter, white, filled by the even-odd rule (each contour XOR the others, so that the counters of
    G and R stay open), its ink box centred on the badge. box = (x0, y0, side, cap_px) in pixels of the target size
    (badge_geometry); img is the supersampled canvas."""
    outlines, cap = letters
    subpaths, width = outlines[letter]
    x0, y0, side, cap_px = box
    k = cap_px / cap                                    # target pixels per font unit
    top_ink, bottom_ink = INK_ROWS[letter]
    left = x0 + (side - width * k) / 2
    top = y0 + side / 2 - (top_ink + bottom_ink) / 2 * k
    mask = Image.new("1", img.size, 0)
    for pts, _closed in subpaths:
        one = Image.new("1", img.size, 0)
        ImageDraw.Draw(one).polygon([((left + u * k) * SS, (top + v * k) * SS) for u, v in pts], fill=1)
        mask = ImageChops.logical_xor(mask, one)
    img.paste(WHITE, (0, 0), mask.convert("L"))


def render(paths, size, letter=None, letters=None):
    """One size of one icon as an RGBA image; letters: read_letters' outlines, for a badge."""
    big = size * SS
    s = big / SIDE

    def tr(pts):
        return [((u - CROP) * s, (v - CROP) * s) for u, v in pts]

    img = Image.new("RGB", (big, big), WHITE)
    draw = ImageDraw.Draw(img)
    for p in paths:
        for pts, closed in parse_path(p["d"]):
            q = tr(pts)
            if p["fill"]:
                draw.polygon(q, fill=colour(p["fill"]))
            if p["stroke"]:
                stroke_polyline(draw, q + ([q[0]] if closed else []), p["width"] * s, colour(p["stroke"]),
                                p["cap"] == "round")
    mask = Image.new("L", (big, big), 0)
    radius = RADIUS * s
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, big - 1, big - 1], radius=radius, fill=255)

    if letter:
        side, cap_px = badge_geometry(size, letters)
        x0, y0 = 0, size - side                    # whole pixels at the target size
        ring = 0 if size < 32 else max(1, round(size / 32))
        if ring:   # a white rim along the badge's top and right edge, apart from the grid and the trace
            draw.rounded_rectangle([x0 * SS, (y0 - ring) * SS, (x0 + side + ring) * SS - 1, big - 1],
                                   radius=radius + ring * SS, fill=WHITE)
        draw.rounded_rectangle([x0 * SS, y0 * SS, (x0 + side) * SS - 1, big - 1], radius=radius, fill=BADGE_BLUE)
        draw_letter(img, letters, letter, (x0, y0, side, cap_px))

    small = img.reduce(SS)
    alpha = mask.reduce(SS)
    out = small.convert("RGBA")
    out.putalpha(alpha)
    return out


# ---- files -----------------------------------------------------------------------------------------------------------

def png_bytes(im):
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def bmp_entry(im):
    """A 32-bit icon bitmap: BITMAPINFOHEADER with twice the height, BGRA rows bottom up, then the 1-bit AND mask."""
    w, h = im.size
    header = struct.pack("<IiiHHIIiiII", 40, w, 2 * h, 1, 32, 0, 0, 0, 0, 0, 0)
    px = im.load()
    rows = bytearray()
    for y in range(h - 1, -1, -1):
        for x in range(w):
            r, g, b, a = px[x, y]
            rows += bytes((b, g, r, a))
    stride = ((w + 31) // 32) * 4
    mask = bytearray()
    for y in range(h - 1, -1, -1):
        line = bytearray(stride)
        for x in range(w):
            if px[x, y][3] == 0:
                line[x // 8] |= 0x80 >> (x % 8)
        mask += line
    return header + bytes(rows) + bytes(mask)


def ico_bytes(images, png_from):
    """An .ico file: images of increasing size, PNG for sizes of png_from and up, else bitmaps."""
    blobs = [png_bytes(im) if im.size[0] >= png_from else bmp_entry(im) for im in images]
    out = bytearray(struct.pack("<HHH", 0, 1, len(images)))
    offset = 6 + 16 * len(images)
    for im, blob in zip(images, blobs):
        n = im.size[0]
        out += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
    for blob in blobs:
        out += blob
    return bytes(out)


def svg_text(paths):
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" '
        f'viewBox="{CROP:g} {CROP:g} {SIDE:g} {SIDE:g}">',
        "<!-- The program's icon: android/res/drawable/ic_scope_grid.xml and ic_scope_trace.xml, the central 72 dp "
        "under a rounded square. Written by packaging/make_icons.py; not edited by hand. -->",
        f'<defs><clipPath id="m"><rect x="{CROP:g}" y="{CROP:g}" width="{SIDE:g}" height="{SIDE:g}" '
        f'rx="{RADIUS:g}"/></clipPath></defs>',
        '<g clip-path="url(#m)">',
    ]
    for p in paths:
        attrs = [f'd="{p["d"]}"']
        attrs.append(f'fill="{p["fill"]}"' if p["fill"] else 'fill="none"')
        if p["stroke"]:
            attrs += [f'stroke="{p["stroke"]}"', f'stroke-width="{p["width"]:g}"']
            if p["cap"] != "butt":
                attrs.append(f'stroke-linecap="{p["cap"]}"')
        lines.append(f'<path {" ".join(attrs)}/>')
    lines += ["</g>", "</svg>", ""]
    return "\n".join(lines)


def write(path, data):
    """Written beside the file and renamed onto it, so that a reader never sees half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)
    print(f"  {path.relative_to(ROOT).as_posix()}: {len(data)} bytes")


def preview(paths, letters, out):
    """Every size of every icon, enlarged to 4 times by whole pixels, on a light and a dark ground."""
    icons = [None, "E", "G", "R"]
    scale = {n: (4 if n <= 64 else 1) for n in WINDOWS_SIZES}     # 64 px shown at 256, 256 px at its own size
    width = 8 + sum(n * scale[n] + 12 for n in WINDOWS_SIZES)
    row = 256 + 16
    sheet = Image.new("RGB", (width, 2 * len(icons) * row), (240, 240, 240))
    y = 0
    for ground in ((240, 240, 240), (32, 32, 32)):
        for letter in icons:
            sheet.paste(Image.new("RGB", (width, row), ground), (0, y))
            x = 8
            for n in WINDOWS_SIZES:
                im = render(paths, n, letter, letters)
                big = im.resize((n * scale[n],) * 2, Image.NEAREST)
                sheet.paste(big, (x, y + 8), big)
                x += big.width + 12
            y += row
    sheet.save(out)
    print(f"  preview: {out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--preview", type=Path, help="also write a sheet of every size of every icon, enlarged")
    ap.add_argument("--letters", type=Path, default=LETTERS, help="the badge letters' outlines (default: %(default)s)")
    a = ap.parse_args()
    paths = read_drawables()
    letters = read_letters(a.letters)
    for name, letter in (("soundcardlab", None), ("engine", "E"), ("gateway", "G"), ("recorder", "R")):
        write(ROOT / f"packaging/icons/{name}.ico",
              ico_bytes([render(paths, n, letter, letters) for n in WINDOWS_SIZES], png_from=256))
    write(ROOT / "packaging/icons/soundcardlab.svg", svg_text(paths).encode("utf-8"))
    write(ROOT / "frontend/web/favicon.ico", ico_bytes([render(paths, n) for n in FAVICON_SIZES], png_from=0))
    if a.preview:
        preview(paths, letters, a.preview)


if __name__ == "__main__":
    main()
