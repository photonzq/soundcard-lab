"""Figure 367 of plan Section 116: the scripts' buttons on the FRA page, the measurements' list's Save .m and Save .py
beside Save and Save norm. and the curve-fit dialog's beside Add to the list, cropped from pzfit_dialog_render.py's
screenshot fit_norm_on.png (the page without engine or gateway, response A picked last with its 1k Norm switch on and
the fit the gateway's own code made of it) and set side by side on white.

The PNG into notes/framework/figures.

Run:  python fig_fra_export_buttons.py RENDER_PNG
"""
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
FIGURES = HERE.parents[1] / "figures"
LIST_BOX = (0, 660, 330, 960)      # the measurements' panel and its buttons
DIALOG_BOX = (1040, 50, 1600, 910)  # the curve-fit dialog
GAP = 24


def main():
    im = Image.open(sys.argv[1]).convert("RGB")
    left, right = im.crop(LIST_BOX), im.crop(DIALOG_BOX)
    out = Image.new("RGB", (left.width + GAP + right.width, max(left.height, right.height)), "white")
    out.paste(left, (0, 0))
    out.paste(right, (left.width + GAP, 0))
    path = FIGURES / "framework_fra_export_buttons.png"
    out.save(path)
    print(f"Figure 367: {path.name}, {out.width} x {out.height}")


if __name__ == "__main__":
    main()
