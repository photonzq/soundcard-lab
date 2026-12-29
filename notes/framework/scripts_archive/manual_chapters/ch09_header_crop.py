"""A quick look first typed inline: the top right of a page picture, cropped, to see whether its header holds a
warning (Chapter 9's ch09_page.png after the streams' counters were cleared before the run: it reads "192 kHz ·
exclusive · Gaps 0 · Underruns 0" and nothing else).

Usage: python ch09_header_crop.py <page.png> <out.png> [--box 1500 0 3200 90]
"""
import argparse

from PIL import Image

ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
ap.add_argument("page")
ap.add_argument("out")
ap.add_argument("--box", type=int, nargs=4, default=[1500, 0, 3200, 90], help="left, top, right, bottom in pixels")
args = ap.parse_args()
im = Image.open(args.page)
print(im.size)
im.crop(tuple(args.box)).save(args.out)
