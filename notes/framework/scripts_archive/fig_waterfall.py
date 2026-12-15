"""Figures of the plan's section on drawing a waterfall of spectra (framework_plan.md, Section 80).

  framework_waterfall_geometry: the oblique stack of slices (Eqs. 295 and 296 of the plan), running from the front at
    the bottom left to the back at the top right: the newest slice at the back, each older one k steps (-dx, dy)
    toward the front; a slice's height is a fraction eta of the plot's height. The slices are synthetic (three
    decaying resonances over a falling floor), drawn back to front with filled polygons so that each covers what lies
    behind it.
  One flow diagram per design considered, drawn with flow_style.py (its layout check must pass; no numbers in them):
  framework_waterfall_repaint: limited. Every slice repainted back to front at each new slice or change.
  framework_waterfall_shift: good. The picture shifted by the offset and only the newest slice drawn, behind what is
    there (the canvas's "destination-over").
  framework_waterfall_horizon: limited. A floating horizon per pixel column; a slice drawn only where it rises above.
  framework_waterfall_webgl: open. The slices in a texture, drawn by the GPU with a depth test.
  framework_waterfall_gateway: bad. The gateway draws the picture and sends it; every change of view waits for it.

Run:  python fig_waterfall.py
"""
from pathlib import Path

import numpy as np

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "server": ("Engine and gateway", COLORS["neutral"], "#FFFFFF", "-"),
    "main": ("Main page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "draw": ("Drawing of the waterfall", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.88), "-"),
    "limit": ("What limits the design", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Spectra, slices or pictures",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Settings of the view",) + flow_style.LINES["control"][1:]
GRID = dict(cell_w=1.35, cell_h=0.86, gap_x=0.95, gap_y=0.7, legend_rows=2, legend_ncol=2, top_extra=0.06)


def repaint_flow():
    d = Diagram(cols=4, rows=2, verdict="Limited: every slice repainted for each new one; fits views drawn once",
                verdict_kind="limited", **GRID)
    d.block("gw", 0, 0, "Gateway", ["spectrogram rows,", "as now"], role="server")
    d.block("ring", 1, 0, "Rows kept", ["the page's ring;", "a slice every", "k rows"], role="main")
    d.block("all", 2, 0, "All slices drawn", ["back to front,", "each covering", "what lies behind"], role="limit")
    d.block("plot", 3, 0, "Plot", ["the picture", "copied in"], role="draw")
    d.block("set", 2, 1, "View settings", ["count, offset,", "height, colours"], role="main")
    d.link("gw", "ring", label="rows")
    d.link("ring", "all", label="N slices")
    d.link("all", "plot", label="picture")
    d.link("set", "all", sa="t", sb="b", label="any change", kind="control", label_side="right")
    return d


def shift_flow():
    d = Diagram(cols=4, rows=2, verdict="Good: one slice and one copy per new slice; an oblique view only",
                verdict_kind="good", **GRID)
    d.block("gw", 0, 0, "Gateway", ["spectrogram rows,", "as now"], role="server")
    d.block("ring", 1, 0, "Rows kept", ["the page's ring;", "a slice every", "k rows"], role="main")
    d.block("shift", 2, 0, "Picture shifted", ["by the offset,", "whole pixels"], role="draw")
    d.block("plot", 3, 0, "Plot", ["the picture", "copied in"], role="draw")
    d.block("new", 2, 1, "Newest slice", ["drawn behind", "what is there"], role="draw")
    d.block("set", 1, 1, "View settings", ["a change: every", "slice drawn again"], role="limit")
    d.link("gw", "ring", label="rows")
    d.link("ring", "shift", label="new slice")
    d.link("shift", "plot", label="picture")
    d.link("shift", "new", sa="b", sb="t", label="then", label_side="right")
    d.link("new", "plot", sa="r", sb="b", label="added")
    d.link("set", "new", label="all slices", kind="control", label_side="below")
    return d


def horizon_flow():
    d = Diagram(cols=4, rows=2, verdict="Limited: exact for lines, but drawn in pixels without smoothing",
                verdict_kind="limited", **GRID)
    d.block("gw", 0, 0, "Gateway", ["spectrogram rows,", "as now"], role="server")
    d.block("ring", 1, 0, "Rows kept", ["the page's ring;", "a slice every", "k rows"], role="main")
    d.block("hz", 2, 0, "Horizon", ["the highest point", "per pixel column,", "shifted"], role="draw")
    d.block("plot", 3, 0, "Plot", ["the picture", "copied in"], role="draw")
    d.block("px", 2, 1, "Pixels written", ["only above the", "horizon; no", "smoothing"], role="limit")
    d.link("gw", "ring", label="rows")
    d.link("ring", "hz", label="new slice")
    d.link("hz", "px", sa="b", sb="t", label="visible runs", label_side="right")
    d.link("px", "plot", sa="r", sb="b", label="image data")
    return d


def webgl_flow():
    d = Diagram(cols=4, rows=2, verdict="Open: any view on the GPU; brings WebGL into the pages",
                verdict_kind="open", **GRID)
    d.block("gw", 0, 0, "Gateway", ["spectrogram rows,", "as now"], role="server")
    d.block("ring", 1, 0, "Rows kept", ["the page's ring;", "a slice every", "k rows"], role="main")
    d.block("tex", 2, 0, "Texture", ["one row uploaded", "per new slice"], role="draw")
    d.block("plot", 3, 0, "GPU draws", ["strips with a", "depth test, every", "frame"], role="draw")
    d.block("gl", 2, 1, "WebGL", ["new to the pages;", "a fallback and", "context loss"], role="limit")
    d.link("gw", "ring", label="rows")
    d.link("ring", "tex", label="new slice")
    d.link("tex", "plot", label="all slices")
    d.link("gl", "tex", sa="t", sb="b", label="needs", kind="control", label_side="right")
    return d


def gateway_flow():
    d = Diagram(cols=4, rows=2, verdict="Bad: every change of view waits for the gateway's next picture",
                verdict_kind="bad", **GRID)
    d.block("gw", 0, 0, "Gateway", ["draws the", "waterfall", "picture"], role="limit")
    d.block("send", 1, 0, "Picture sent", ["coded bytes,", "the plot's size"], role="server")
    d.block("main", 2, 0, "Main page", ["decodes the", "picture"], role="main")
    d.block("plot", 3, 0, "Plot", ["the picture", "copied in"], role="draw")
    d.block("set", 2, 1, "View settings", ["angle, scale,", "front slice"], role="main")
    d.link("gw", "send", label="picture")
    d.link("send", "main", label="bytes")
    d.link("main", "plot", label="picture")
    d.link("set", "gw", sa="l", sb="b", label="each change", kind="control", label_side="below")
    return d


def synthetic_slices(n_slices, n_points):
    """dB levels of n_slices decaying spectra on a log frequency grid: three resonances (300 Hz, 1.6 kHz, 6.5 kHz)
    whose levels fall at 60, 25 and 90 dB per 10 slices over a floor that falls faster. Illustration only."""
    f = np.geomspace(100.0, 20000.0, n_points)
    out = np.empty((n_slices, n_points))
    for k in range(n_slices):
        floor = 10 ** ((-12.0 - 2.4 * k - 6.0 * np.log10(f / 100.0)) / 20.0)
        lin = floor.copy()
        for f0, q, rate in ((300.0, 8.0, 6.0), (1600.0, 14.0, 2.5), (6500.0, 6.0, 9.0)):
            shape = 1.0 / np.sqrt(1.0 + (q * (f / f0 - f0 / f)) ** 2)
            lin += 10 ** ((-6.0 - rate * k) / 20.0) * shape
        out[k] = 20.0 * np.log10(lin)
    return f, out


def geometry_figure():
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyArrowPatch, Polygon

    flow_style.configure()
    n, m = 24, 360
    f, db = synthetic_slices(n, m)
    top, bottom = 0.0, -60.0
    width, height, eta = 4.2, 2.6, 0.55          # plot box in inches; the slice's height is eta of the plot's
    depth_x, depth_y = 1.3, (1.0 - eta) * height  # the stack's total offset from the oldest to the newest slice
    dx, dy = depth_x / (n - 1), depth_y / (n - 1)
    x0 = (np.log10(f) - np.log10(f[0])) / (np.log10(f[-1]) - np.log10(f[0])) * (width - depth_x)
    fig = plt.figure(figsize=(6.6, 3.3))
    ax = fig.add_axes([0.01, 0.02, 0.98, 0.96])
    ax.set_xlim(-1.0, width + 1.4)
    ax.set_ylim(-0.42, height + 0.32)
    ax.axis("off")
    # k = 0 is the newest slice, at the back (top right); each older slice lies dy lower and dx further left, so that
    # the stack runs from the front at the bottom left to the back at the top right
    for k in range(n):
        s = np.clip((db[k] - bottom) / (top - bottom), 0.0, 1.0)
        xs = x0 + (n - 1 - k) * dx
        base = depth_y - k * dy
        ys = base + eta * height * s
        poly = np.column_stack([np.r_[xs[0], xs, xs[-1]], np.r_[base, ys, base]])
        newest = k == 0
        ax.add_patch(Polygon(poly, closed=True, facecolor=_tint(COLORS["cool_accent"], 0.82 if newest else 0.94),
                             edgecolor="none", zorder=2 * k + 1))
        ax.plot(xs, ys, color=COLORS["warm_accent"] if newest else COLORS["primary"], lw=1.2 if newest else 0.7,
                zorder=2 * k + 2, solid_capstyle="butt")
        ax.plot([xs[0], xs[-1]], [base, base], color=COLORS["grey_accent"], lw=0.4, zorder=2 * k + 2)
    zt = 2 * n + 5
    by = depth_y - (n - 1) * dy  # the oldest slice's baseline, at the front
    # six offsets along the stack's free right edge, from the newest slice's right end down to the seventh slice's
    rx = width + 0.12
    ax.add_patch(FancyArrowPatch((rx, depth_y), (rx - 6 * dx, depth_y - 6 * dy), arrowstyle="-|>",
                                 mutation_scale=7, lw=0.8, color=COLORS["text"], zorder=zt))
    ax.text(rx + 0.07, depth_y - 3 * dy, "six offsets\n" + r"$(-\Delta x, \Delta y)$", ha="left",
            va="center", fontsize=8, color=COLORS["text"], linespacing=1.3, zorder=zt)
    # the height of one slice, beside the oldest slice's left end, where no slice lies
    hx = x0[0] - 0.1
    ax.add_patch(FancyArrowPatch((hx, by), (hx, by + eta * height), arrowstyle="<|-|>", mutation_scale=7, lw=0.8,
                                 color=COLORS["text"], zorder=zt))
    ax.text(hx - 0.06, by + eta * height / 2, r"$\eta H$", ha="right", va="center", fontsize=8,
            color=COLORS["text"], zorder=zt)
    ax.text(x0[0] + depth_x + 0.02, depth_y + eta * height + 0.12,
            "newest slice, at the back: drawn behind what is there", ha="left", va="bottom", fontsize=8,
            color=COLORS["warm_accent"], zorder=zt)
    ax.text(x0[-1] + 0.1, by - 0.04, "oldest slice,\nat the front", ha="left", va="top", fontsize=8,
            color=COLORS["text"], linespacing=1.3, zorder=zt)
    for fx, lab in ((100.0, "100 Hz"), (1000.0, "1 kHz"), (10000.0, "10 kHz")):
        u = (np.log10(fx) - np.log10(f[0])) / (np.log10(f[-1]) - np.log10(f[0])) * (width - depth_x)
        ax.plot([u] * 2, [by, by - 0.05], color=COLORS["text"], lw=0.6, zorder=zt)
        ax.text(u, by - 0.09, lab, ha="center", va="top", fontsize=8, color=COLORS["text"], zorder=zt)
    out = FIG / "framework_waterfall_geometry"
    fig.savefig(out.with_suffix(".png"), dpi=600)
    fig.savefig(out.with_suffix(".pdf"))
    plt.close(fig)
    print("saved framework_waterfall_geometry")


if __name__ == "__main__":
    geometry_figure()
    for name, make in [("framework_waterfall_repaint", repaint_flow), ("framework_waterfall_shift", shift_flow),
                       ("framework_waterfall_horizon", horizon_flow), ("framework_waterfall_webgl", webgl_flow),
                       ("framework_waterfall_gateway", gateway_flow)]:
        problems = make().save(FIG / name)
        print(f"saved {name} problems:", len(problems))
