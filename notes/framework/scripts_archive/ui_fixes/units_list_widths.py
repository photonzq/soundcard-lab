"""Text widths in px of some labels in Segoe UI (14 px or 12 px), with tabular figures ignored (no shaping)."""
import sys
from PIL import ImageFont

FONTS = {"Segoe UI": r"C:\Windows\Fonts\segoeui.ttf"}
TEXTS = [(14, t) for t in sys.argv[1].split("|")] + [(12, t) for t in sys.argv[2].split("|")]
for name, path in FONTS.items():
    for size, text in TEXTS:
        f = ImageFont.truetype(path, size)
        print(f"{name} {size}px  {f.getlength(text):7.1f} px  {text}")
