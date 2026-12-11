"""Draws the nine glyphs of frontend/web/fonts/scm-icons.woff2 beside those of Segoe Fluent Icons, at 96 px with the
em box and at 10, 12, 15 and 16 px (the sizes the pages use, enlarged six times), so that the fallback icon font can be
compared with the Windows icon font by eye (interfaces.md, Section 9; make_icon_font.py). Writes one PNG.

    python notes/framework/scripts_archive/ui_fixes/render_icon_font.py <scm-icons.woff2> <SegoeIcons.ttf> <out.png>
"""
import io
import sys

from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

ICONS = [(0xE946, "Info"), (0xE74F, "Mute"), (0xE767, "Volume"), (0xE720, "Microphone"), (0xE921, "Minimize"),
         (0xE922, "Maximize"), (0xE923, "Restore"), (0xE8BB, "Close"), (0xE713, "Setting")]
SMALL = (10, 12, 15, 16)


def font_bytes(path):
    """The font as TrueType bytes (a WOFF2 decompressed), for PIL."""
    f = TTFont(path)
    f.flavor = None
    out = io.BytesIO()
    f.save(out)
    return out.getvalue()


def main():
    scm, segoe, out = sys.argv[1], sys.argv[2], sys.argv[3]
    scm_b = font_bytes(scm)
    label = ImageFont.load_default()
    big = 96
    col = big + 24
    small_w = sum(s * 6 + 12 for s in SMALL)
    width = 130 + 2 * col + 2 * small_w + 40
    row = big + 30
    img = Image.new("RGB", (width, 30 + row * len(ICONS)), "white")
    d = ImageDraw.Draw(img)
    d.text((130, 8), "Segoe 96 px", fill="black", font=label)
    d.text((130 + col, 8), "SCM 96 px", fill="black", font=label)
    d.text((130 + 2 * col, 8), "Segoe 10/12/15/16 px x6", fill="black", font=label)
    d.text((130 + 2 * col + small_w + 20, 8), "SCM 10/12/15/16 px x6", fill="black", font=label)
    for i, (cp, name) in enumerate(ICONS):
        y = 30 + i * row
        d.text((8, y + big // 2), f"U+{cp:04X} {name}", fill="black", font=label)
        for k, src in enumerate((segoe, io.BytesIO(scm_b))):
            if isinstance(src, io.BytesIO):
                src.seek(0)
            f = ImageFont.truetype(src, big)
            x = 130 + k * col
            d.rectangle((x, y, x + big, y + big), outline=(180, 180, 255))
            asc, _ = f.getmetrics()
            d.text((x, y + big - asc), chr(cp), fill="black", font=f)
        for k, src in enumerate((segoe, io.BytesIO(scm_b))):
            x = 130 + 2 * col + k * (small_w + 20)
            for s in SMALL:
                if isinstance(src, io.BytesIO):
                    src.seek(0)
                f = ImageFont.truetype(src, s)
                tile = Image.new("L", (s, s), 255)
                td = ImageDraw.Draw(tile)
                asc, _ = f.getmetrics()
                td.text((0, s - asc), chr(cp), fill=0, font=f)
                img.paste(tile.resize((s * 6, s * 6), Image.NEAREST).convert("RGB"), (x, y))
                x += s * 6 + 12
    img.save(out)
    print("wrote", out)


if __name__ == "__main__":
    main()
