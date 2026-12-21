"""Figure of plan Section 114, the curve fit relative to the reference marked:

  365  the FRA page with the measurement H (response A of Section 111.3 times a known response L) shown relative to
       L, marked Ref, its fit relative to L drawn over it, and the curve-fit dialog naming the reference; cropped from
       pzfit_dialog_render.py's screenshot fit_relative.png (the page without engine or gateway; the fit asked for by
       the page and made by the gateway's own code), as Figure 357 is cropped from that script's end-to-end screenshot.

The PNG into notes/framework/figures.

Run:  python fig_pzfit_relative.py RENDER_PNG
"""
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
FIGURES = HERE.parents[1] / "figures"


def main():
    im = Image.open(sys.argv[1])
    out = FIGURES / "framework_pzfit_relative.png"
    im.crop((330, 40, 1600, 950)).save(out)
    print(f"Figure 365: {out.name}, {im.size[0]} x {im.size[1]} cropped to 1270 x 910")


if __name__ == "__main__":
    main()
