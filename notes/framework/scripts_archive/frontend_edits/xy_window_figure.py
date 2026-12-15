"""The plan's figure of the X-Y window (framework_plan.md, Section 76): two screenshots from xy_window_shots.py side by
side, the same trace on equal scales (left) and on independent scales (right), into ../../figures/xy_window_scales.png.
Arguments: the folder xy_window_shots.py wrote the screenshots to.

    python xy_window_figure.py <screenshot folder>"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "figures" / "xy_window_scales.png"
GAP = 16  # pixels of white between the two screenshots

shots = Path(sys.argv[1])
left, right = (Image.open(shots / name).convert("RGB") for name in ("xy_ellipse_equal.png", "xy_ellipse_independent.png"))
w, h = left.width + GAP + right.width, max(left.height, right.height)
sheet = Image.new("RGB", (w, h), "white")
sheet.paste(left, (0, 0))
sheet.paste(right, (left.width + GAP, 0))
draw = ImageDraw.Draw(sheet)
for x0, im in ((0, left), (left.width + GAP, right)):  # a thin frame round each window
    draw.rectangle([x0, 0, x0 + im.width - 1, im.height - 1], outline="#B0B0B0")
sheet.save(OUT)
print(f"wrote {OUT} ({w} x {h} px)")
