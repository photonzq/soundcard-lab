"""Figures: three ways to bring spectrograms and colour-graded displays to a web page, one flow diagram each.

  image_path_gpu_page      the engine accumulates; the service sends 8-bit rows and snapshots; the page keeps them
                           as WebGL textures and applies levels and colour map in a shader (suggested)
  image_path_server_color  the service applies the colour map and sends coloured images (limited)
  image_path_page_accum    every trace or spectrum goes to the page, which accumulates in JavaScript (rejected)

Writes figures/<name>.png (600 dpi) and .pdf with flow_style.py; the layout check must pass for every figure.
Run:  python fig_image_paths.py
"""

from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "native": ("Native code (C, C++ or Rust)", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "python": ("Python", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "js": ("JavaScript in the page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "gpu": ("Graphics card (WebGL shader)", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
})
flow_style.LINES["data"] = ("Samples, results or images",) + flow_style.LINES["data"][1:]

GRID = dict(cell_w=1.02, cell_h=0.86, gap_x=0.30, gap_y=0.42, legend_rows=2, legend_ncol=3)


def chain(d, keys):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b)


def gpu_page():
    d = Diagram(cols=5, rows=1, verdict="Suggested: accumulate in the engine, send 8-bit rows and snapshots, colour "
                                         "them on the graphics card", verdict_kind="good", **GRID)
    d.block("acc", 0, 0, "Engine", ["every trace and", "spectrum into", "density map and", "spectrogram"],
            role="native")
    d.block("svc", 1, 0, "Service", ["new rows,", "snapshots at", "display rate;", "8-bit, zlib"], role="python")
    d.block("tex", 2, 0, "Page", ["rows into a", "ring texture,", "snapshot into", "a texture"], role="js")
    d.block("shd", 3, 0, "Shader", ["levels and", "colour map;", "changes need", "no new data"], role="gpu")
    d.block("scr", 4, 0, "Screen", ["spectrogram,", "colour-graded", "display"], role="gpu")
    chain(d, ["acc", "svc", "tex", "shd", "scr"])
    return d


def server_color():
    d = Diagram(cols=5, rows=1, verdict="Limited: colouring costs the service CPU time and sends four times the data; "
                                         "a new colour map needs new images", verdict_kind="limited", **GRID)
    d.block("acc", 0, 0, "Engine", ["every trace and", "spectrum into", "density map and", "spectrogram"],
            role="native")
    d.block("col", 1, 0, "Service", ["levels and", "colour map on", "the CPU"], role="python")
    d.block("enc", 2, 0, "Service", ["RGBA image or", "compressed", "picture"], role="python")
    d.block("cnv", 3, 0, "Page", ["Canvas 2D:", "image drawn", "as it is"], role="js")
    d.block("scr", 4, 0, "Screen", ["spectrogram,", "colour-graded", "display"], role="gpu")
    chain(d, ["acc", "col", "enc", "cnv", "scr"])
    return d


def page_accum():
    d = Diagram(cols=5, rows=1, verdict="Rejected: every trace crosses the network, and a hidden or reloaded page "
                                         "loses the accumulation", verdict_kind="bad", **GRID)
    d.block("eng", 0, 0, "Engine", ["every trace", "and spectrum"], role="native")
    d.block("svc", 1, 0, "Service", ["forwards all", "of them"], role="python")
    d.block("acc", 2, 0, "Page", ["accumulates in", "JavaScript;", "throttled when", "hidden"], role="js")
    d.block("shd", 3, 0, "Page or shader", ["levels and", "colour map"], role="js")
    d.block("scr", 4, 0, "Screen", ["spectrogram,", "colour-graded", "display"], role="gpu")
    chain(d, ["eng", "svc", "acc", "shd", "scr"])
    return d


FIGURES = {
    "image_path_gpu_page": gpu_page,
    "image_path_server_color": server_color,
    "image_path_page_accum": page_accum,
}

if __name__ == "__main__":
    total = 0
    for name, build in FIGURES.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", (FIG / name).with_suffix(".png").name, "problems:", len(problems))
    print("total problems:", total)
