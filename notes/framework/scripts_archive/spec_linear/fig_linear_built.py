"""Figure 258 of plan Section 96.12: the spectrum and the spectrogram on their linear Level axes as built, cut from the
render of render_linear_axis.py (linear_plots.png: the plots' column, 1058 px wide; the scope at the top is left out).
Arguments: the render's folder, the repository root.
"""
import sys
from pathlib import Path

from PIL import Image

src = Path(sys.argv[1]) / "linear_plots.png"
dst = Path(sys.argv[2] if len(sys.argv) > 2 else ".") / "notes" / "framework" / "figures" / "framework_spec_linear_built.png"
im = Image.open(src)
w, h = im.size
top = 318  # the spectrum's panel starts here in the 1400 x 1000 render, below the scope's
im.crop((0, top, w, h)).save(dst)
print("saved", dst, im.crop((0, top, w, h)).size)
