"""The pictures of wf_gl_depth_offset_probe.py read closely (framework_plan.md, Section 156.13): where the 3D
waterfall's oblique view by WebGL differs from the 2D canvas's, and why.

- A map of a line's coverage in quarters around the pale line (0 the fill's colour, 4 the line's whole), WebGL with
  one depth unit beside the 2D canvas: four samples a pixel give quarters, and a run of 1s and 2s where the 2D canvas
  has 3s and 4s is a line that lost samples.
- Six-fold zooms of the same place: WebGL with 1 and with 64 units, and the 2D canvas.
- The oblique differences split by their size, and where those above 60 of 255 lie (the labels' text).
- The software renderer's picture (--cpu run) against the graphics processor's, and the 2D canvas drawn on the
  processor against the one drawn with the graphics processor.

    python wf_gl_picture_compare.py OUT

OUT: the folder of the probe's pictures (both runs); the zooms are written there.
"""
import collections
import sys
from pathlib import Path

from PIL import Image

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "frontend" / "checks"))
import wf_gl_render_check as c  # noqa: E402

FILL, LINE = (232, 235, 253), (99, 124, 239)  # the channel colour's fill at 15 % over white, and the line
PALE = (600, 255)  # the pale line's place in the plot area's picture (inset 2 px), found by eye in the first run


def load(out, name):
    return Image.open(out / name).convert("RGB")


def quarters(p):
    """A pixel between the fill and the line in quarters of the line's contrast; 'o' for another colour."""
    return str(round(4 * (FILL[0] - p[0]) / (FILL[0] - LINE[0]))) if p[2] > 200 else "o"


def side_by_side(pics, box, k, path):
    w, h = box[2] - box[0], box[3] - box[1]
    img = Image.new("RGB", (len(pics) * (w * k + 8) - 8, h * k), "white")
    for i, p in enumerate(pics):
        img.paste(p.crop(box).resize((w * k, h * k), Image.NEAREST), (i * (w * k + 8), 0))
    img.save(path)
    print("written", path.name)


def main(out):
    one, sixty_four, d2 = (load(out, n) for n in ("probe_oblique_units1.png", "probe_oblique_units64.png",
                                                    "probe_oblique_2d.png"))
    x0, y0 = PALE
    print(f"coverage in quarters around ({x0}, {y0}): WebGL with one unit, then the 2D canvas")
    pa, pb = one.load(), d2.load()
    for y in range(y0, y0 + 16):
        print(" ".join(quarters(pa[x, y]) for x in range(x0, x0 + 24)), "   ",
              " ".join(quarters(pb[x, y]) for x in range(x0, x0 + 24)))
    side_by_side([one, sixty_four, d2], (560, 250, 700, 340), 6, out / "zoom_pale_line_1_64_2d.png")

    pa, pb = sixty_four.load(), d2.load()
    sizes, cells = [0] * 9, collections.Counter()
    for y in range(d2.height):
        for x in range(d2.width):
            d = max(abs(pa[x, y][i] - pb[x, y][i]) for i in range(3))
            if d > 8:
                sizes[min(8, d // 20)] += 1
            if d > 60:
                cells[(x // 25 * 25, y // 25 * 25)] += 1
    print("64 units against the 2D canvas, the pixels differing by more than 8, by size in steps of 20 of 255:", sizes)
    print("those above 60, by 25-pixel cells (the time labels lie near x 725-900, y 500-650):", cells.most_common(8))

    cpu = [out / n for n in ("cpu_oblique_webgl.png", "cpu_oblique_2d.png", "cpu_oblique_mask.png")]
    if all(p.is_file() for p in cpu):
        sw, d2cpu = load(out, cpu[0].name), load(out, cpu[1].name)
        mask = Image.open(cpu[2]).convert("1")
        print("the software renderer against the graphics processor (64 units):", c.differ(sw, sixty_four),
              "over 5 by 5:", c.blurred_differ(sw, sixty_four, mask))
        print("the 2D canvas drawn on the processor against the one with the graphics processor:", c.differ(d2cpu, d2),
              "over 5 by 5:", c.blurred_differ(d2cpu, d2, mask))
        side_by_side([sw, d2cpu], (560, 250, 700, 340), 6, out / "zoom_software_webgl_cpu_2d.png")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
