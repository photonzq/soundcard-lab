"""A downscaled copy of a 600-dpi figure PNG for viewing (flow_style.preview), as used to look at plan Section 159's
Figure 471 after each drawing.

Usage: python preview.py <figure PNG> <output PNG> [scale, default 0.32]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import flow_style  # noqa: E402

png, out = sys.argv[1], sys.argv[2]
scale = float(sys.argv[3]) if len(sys.argv) > 3 else 0.32
print(flow_style.preview(png, out, scale))
