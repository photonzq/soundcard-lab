"""A label cropped from a picture of wf_capture_check.py and from the screenshot beside it, both enlarged six times, one
above the other (framework_plan.md, Section 170.13): the coloured fringes that the picture's opaque canvas gave its
text, against the page's grey, were seen this way. The regions are the perspective view's level scale and frequency
unit, in the plot's CSS pixels; the picture's bar is the difference of the two images' heights.

    python label_zoom.py <the check's output folder>
"""
import sys
from pathlib import Path

from PIL import Image

out = Path(sys.argv[1])
pic = Image.open(out / "capture_WebGL_perspective.png").convert("RGB")
scr = Image.open(out / "screen_WebGL_perspective.png").convert("RGB")
top = pic.height - scr.height
for name, (x0, y0, x1, y1) in {"left": (150, 265, 230, 330), "hz": (780, 620, 880, 660)}.items():
    a = pic.crop((x0, y0 + top, x1, y1 + top)).resize(((x1 - x0) * 6, (y1 - y0) * 6), Image.NEAREST)
    b = scr.crop((x0, y0, x1, y1)).resize(((x1 - x0) * 6, (y1 - y0) * 6), Image.NEAREST)
    both = Image.new("RGB", (a.width, a.height * 2 + 6), (255, 0, 0))
    both.paste(a, (0, 0))
    both.paste(b, (0, a.height + 6))
    both.save(out / f"zoom_{name}.png")
    print("saved", out / f"zoom_{name}.png")
