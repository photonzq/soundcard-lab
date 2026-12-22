"""Numbers and figures of plan Section 142.3: where a slice of the 3D waterfall drains, and the cases.

Numbers (printed, and written to ../research_records/waterfall_redraw/local/drain_numbers.txt):
  The geometry of Wf3d.geometry and Wf3d.spill (frontend/web/wf3d.js; plan Eqs. 295, 296 and 369) for the window's
  default settings (Slices 60, Angle 45 degrees, Height 55 %, from frontend/web/waterfall.html) on an example canvas of
  1200 by 600 CSS px at a device pixel ratio of 1, with the margins the window sets (left 64 px and right 72 px in
  waterfall.js, draw; top 18 px and bottom 30 px from plot.js, Plot's constructor). The places past the front kept now
  (case A) and with the picture over the left and lower margins (case B). Eq. 522: the slices and the pixels the pile
  moves between two draws, for the gateway's ceiling of 100 rows a second (kSgramMaxRowsPerS, gateway/src/processing.h)
  and its 30 passes a second (main.cpp, --fps default) or the page's redraw cap of 10 a second (display.js,
  REDRAW_CHOICES).

Figures:
  framework_waterfall_drain_edges: the stack and its pile in the plot box, drawn as the window draws them (a toy
      geometry of 12 slices so that each shows), the edges past which a slice is dropped now and in case B, and the
      margins. The slices are synthetic: a floor, two low-frequency lines and one tone.
  framework_waterfall_drain_now, framework_waterfall_drain_margins, framework_waterfall_drain_check: the flow of
      cases A (as now), B (the picture under the margins) and C (a drop of slices still in view reported), drawn with
      flow_style.py, whose layout check must pass.

The PNGs (600 dpi) go to ../figures/ and the PDFs with editable text to ../research_records/waterfall_redraw/local/,
which git does not keep.
Run:  python fig_waterfall_drain.py
"""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Polygon, Rectangle  # noqa: E402

FIG = HERE.parents[1] / "figures"
LOCAL = HERE.parents[1] / "research_records" / "waterfall_redraw" / "local"
HIGHLIGHT_ALPHA = 0.24


def js_round(x):
    """JavaScript's Math.round: halves go up."""
    return math.floor(x + 0.5)


# ---- the geometry, as wf3d.js computes it ---------------------------------------------------------------------------

def geometry(pw, ph, dpr, n, eta, angle_deg):
    """Wf3d.geometry (wf3d.js): the plan's Eqs. (295) and (296) in device pixels of the plot area."""
    W = max(2, js_round(pw * dpr))
    H = max(2, js_round(ph * dpr))
    steps = max(1, n - 1)
    hs = max(1, js_round(eta * H))
    dy = max(1, (H - hs) // steps)
    want = js_round(dy * math.tan(angle_deg * math.pi / 180))
    dx = max(0, min(want, math.floor(W / 2 / steps)))
    y_front = H - 1
    return dict(W=W, H=H, n=n, hs=hs, dy=dy, dx=dx, Mw=W - (n - 1) * dx, yFront=y_front,
                y0=y_front - (n - 1) * dy, dpr=dpr)


def spill(g, below=0, left_of=0):
    """Wf3d.spill (wf3d.js, plan Eq. 369): the places past the front whose slice still shows. below and left_of
    (device px) extend the view past the plot box's lower and left edges, as case B would."""
    line = max(1, js_round(g["dpr"]))
    down = math.ceil((g["hs"] + line + below) / g["dy"])
    left = math.ceil((g["Mw"] + left_of) / g["dx"]) if g["dx"] > 0 else math.inf
    return max(0, min(down, left)), down, left


def numbers():
    out = []
    say = out.append
    canvas_w, canvas_h, dpr = 1200, 600, 1.0
    m_l, m_r, m_t, m_b = 64, 72, 18, 30
    pw, ph = canvas_w - m_l - m_r, canvas_h - m_t - m_b
    n, eta, angle = 60, 0.55, 45
    g = geometry(pw, ph, dpr, n, eta, angle)
    say(f"Example: canvas {canvas_w} x {canvas_h} CSS px at dpr {dpr}; plot area {pw} x {ph}")
    say(f"Settings: N = {n}, Height {eta:.0%}, Angle {angle} deg")
    say("Geometry: " + ", ".join(f"{k} = {g[k]}" for k in ("W", "H", "hs", "dy", "dx", "Mw", "yFront", "y0")))
    sp, down, left = spill(g)
    say(f"Case A (now): down = ceil((hs + line) / dy) = {down}, left = ceil(Mw / dx) = {left}, j_max = {sp}; "
        f"kept = N + j_max = {n + sp}")
    sp_b, down_b, left_b = spill(g, below=js_round(m_b * dpr), left_of=js_round(m_l * dpr))
    say(f"Case B (picture over the left and lower margins): down = ceil((hs + line + {m_b}) / dy) = {down_b}, "
        f"left = ceil((Mw + {m_l}) / dx) = {left_b}, j_max = {sp_b}; kept = {n + sp_b}; "
        f"{sp_b - sp} places more")
    pic_a, pic_b = g["W"] * g["H"], (g["W"] + m_l) * (g["H"] + m_b)
    say(f"Case B picture: {g['W'] + m_l} x {g['H'] + m_b} device px, {pic_b / pic_a:.3f} times case A's pixels")
    # the visible-count check: the last place kept is past what can show, with the stroke's half width
    line = max(1, js_round(g["dpr"]))
    last_visible_down = math.ceil((g["hs"] + 1 + line / 2) / g["dy"]) - 1
    last_visible_left = math.ceil((g["Mw"] + line / 2) / g["dx"]) - 1
    say(f"Last place that can show: through the bottom {last_visible_down}, through the left {last_visible_left}; "
        f"kept to {sp}")
    for r, e, f in ((100, 1, 30), (100, 1, 10), (100, 2, 30), (20, 1, 30)):
        s = r / (e * f)
        say(f"Eq. 522: r = {r} rows/s, e = {e}, f = {f} batches/s: s = {s:.2f} slices a draw, "
            f"delta = s dy = {s * g['dy']:.1f} px; a trace stays past the front at most j_max e / r = "
            f"{sp * e / r:.2f} s")
    text = "\n".join(out)
    print(text)
    LOCAL.mkdir(parents=True, exist_ok=True)
    (LOCAL / "drain_numbers.txt").write_text(text + "\n", encoding="utf-8")


# ---- Figure: the drain edges ----------------------------------------------------------------------------------------

def mix(rgb_hex, t):
    """The colour of a share t of rgb_hex over white, as Wf3d's mix over the plot's background."""
    c = np.array([int(rgb_hex[i:i + 2], 16) for i in (1, 3, 5)], dtype=float)
    return tuple((255 + (c - 255) * t) / 255)


def toy_heights(Mw, k, rng):
    u = (np.arange(Mw) + 0.5) / Mw
    floor = 0.10 + 0.05 * np.convolve(rng.random(Mw), np.ones(5) / 5, mode="same")
    hum = 0.86 * np.exp(-((u - 0.07) / 0.010) ** 2)
    second = 0.50 * np.exp(-((u - 0.15) / 0.010) ** 2)
    tone = (0.55 + 0.15 * math.sin(k / 3.0)) * np.exp(-((u - 0.55) / 0.008) ** 2)
    bump = 0.12 * np.exp(-((u - 0.32) / 0.08) ** 2)
    return np.clip(floor + hum + second + tone + bump, 0, 1)


def fig_drain_edges():
    flow_style.configure()
    m_l, m_r, m_t, m_b = 64, 72, 18, 30
    g = geometry(420, 220, 1.0, 12, 0.55, 45)
    sp, _, _ = spill(g)
    W, H, n, dx, dy, hs, Mw = g["W"], g["H"], g["n"], g["dx"], g["dy"], g["hs"], g["Mw"]

    fig = plt.figure(figsize=(6.5, 3.6))
    ax = fig.add_axes([0.0, 0.25, 1.0, 0.75])
    lax = fig.add_axes([0.0, 0.0, 1.0, 0.23])
    lax.axis("off")
    ax.set_aspect("equal")
    ax.set_anchor("S")
    ax.axis("off")

    # margins under the labels and the frame (case B draws the pile on into the left and lower ones)
    for x, y, w, h in ((-m_l, 0, m_l, H + m_b), (0, H, W, m_b)):
        ax.add_patch(Rectangle((x, y), w, h, facecolor=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0,
                               zorder=0))
    ax.add_patch(Rectangle((-m_l, -m_t), W + m_l + m_r, H + m_t + m_b, fill=False, edgecolor=COLORS["grey_accent"],
                           linewidth=0.8, zorder=1))

    # the floor of the stack: front and back baselines joined
    back = (n - 1) * dx
    ax.add_patch(Polygon([(0, g["yFront"]), (Mw, g["yFront"]), (Mw + back, g["y0"]), (back, g["y0"])], closed=True,
                         fill=False, edgecolor="#C8C8C8", linewidth=0.8, zorder=2))

    # the slices, back to front, each cut at the plot box's edges as the picture cuts them; the window draws the
    # slices past the front in the same colour as the stack's, here they take a second one so that the pile shows
    clip = Rectangle((0, 0), W, H, transform=ax.transData)
    rng = np.random.default_rng(7)
    fill, fill_pile = mix(COLORS["primary"], 0.15), mix(COLORS["teal_accent"], 0.18)
    for k in range(n + sp):
        h = toy_heights(Mw, k, rng)
        xo, yb = (n - 1 - k) * dx, g["y0"] + k * dy
        xs = xo + np.arange(Mw) + 0.5
        ys = yb - h * hs
        pile = k >= n
        poly = Polygon(np.column_stack([np.r_[xo, xs, xo + Mw], np.r_[yb + 0.5, ys, yb + 0.5]]), closed=True,
                       facecolor=fill_pile if pile else fill, edgecolor="none", zorder=10 + 2 * k)
        ax.add_patch(poly)
        poly.set_clip_path(clip)
        (ln,) = ax.plot(xs, ys, color=COLORS["teal_accent"] if pile else COLORS["primary"], linewidth=0.6,
                        zorder=11 + 2 * k)
        ln.set_clip_path(clip)
    top = 10 + 2 * (n + sp) + 2

    # the plot box and the edges past which a slice is dropped: now (case A) and in case B. Line widths 1.6 and 1.2
    # (not the guide's 1.5 for data) mark edges of the drawing, not data.
    ax.add_patch(Rectangle((0, 0), W, H, fill=False, edgecolor=COLORS["axes"], linewidth=0.8, zorder=top))
    ax.plot([0, 0, W], [0, H, H], color=COLORS["warm_accent"], linewidth=1.6, zorder=top + 1,
            solid_capstyle="butt")
    ax.plot([-m_l, -m_l, W], [0, H + m_b, H + m_b], color=COLORS["warm_accent"], linewidth=1.2,
            linestyle=(0, (5, 2)), zorder=top + 1)

    # what the margins hold
    ax.text(-m_l / 2, H - hs / 2, "level\nlabels", ha="center", va="center", color=COLORS["annotation"],
            zorder=top + 2, linespacing=1.3)
    ax.text(W * 0.55, H + m_b / 2, "frequency labels", ha="center", va="center", color=COLORS["annotation"],
            zorder=top + 2)

    # the parts named, from a column right of the canvas
    xt = W + m_r + 22
    arrow = dict(arrowstyle="-", color=COLORS["annotation"], linewidth=0.7, shrinkA=2, shrinkB=2)
    notes = [
        ((back + Mw * 0.86, g["y0"] - hs * 0.15), (xt, 20), "Back slice, the newest"),
        ((Mw * 0.90, g["yFront"] - hs * 0.16), (xt, 120), "Front slice: its baseline on\nthe plot box's lower edge"),
        ((34, H - 10), (-m_l, H + m_b + 26),
         "Pile: the slices past the front, one step (−Δx, Δy) further at each new slice"),
    ]
    for xy, xyt, text in notes:
        ax.annotate(text, xy=xy, xytext=xyt, ha="left", va="center", color=COLORS["text"], arrowprops=arrow,
                    zorder=top + 3, linespacing=1.3)
    ax.set_xlim(-m_l - 6, xt + 165)
    ax.set_ylim(H + m_b + 38, -m_t - 6)

    handles = [
        Patch(facecolor=fill, edgecolor=COLORS["primary"], linewidth=0.6, label="Slice in the stack"),
        Patch(facecolor=fill_pile, edgecolor=COLORS["teal_accent"], linewidth=0.6,
              label="Slice past the front, in the pile (the window draws it in the stack's colour)"),
        Line2D([0], [0], color=COLORS["warm_accent"], linewidth=1.6,
               label="Edges a slice's whole render must pass to be dropped, now (case A)"),
        Line2D([0], [0], color=COLORS["warm_accent"], linewidth=1.2, linestyle=(0, (5, 2)),
               label="The same edges with the picture under the margins (case B)"),
        Patch(facecolor=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, edgecolor="none",
              label="Margins under the labels and the frame"),
    ]
    lax.legend(handles=handles, loc="upper left", ncol=1, frameon=False, handlelength=2.2,
               bbox_to_anchor=(0.02, 1.0), borderaxespad=0.0)
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_waterfall_drain_edges.png", dpi=600)
    fig.savefig(LOCAL / "framework_waterfall_drain_edges.pdf")
    plt.close(fig)
    print("framework_waterfall_drain_edges: saved")


# ---- Figures: the cases' flows ---------------------------------------------------------------------------------------

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "main": ("Main page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "window": ("3D waterfall window", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "check": ("Test in the window", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "plot": ("What the plot shows", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "text": ("Line said to the user", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "limit": ("What limits the case", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Rows, slices or pictures",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("A decision",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.22, cell_h=0.80, gap_x=0.36, gap_y=0.42, legend_rows=2, legend_ncol=3)


def save(d, name):
    d.legend()
    problems = d.check()
    for p in problems:
        print("   PROBLEM:", p)
    if problems:
        raise SystemExit(f"{name}: {len(problems)} layout problems")
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    d.fig.savefig(FIG / f"{name}.png", dpi=600)
    d.fig.savefig(LOCAL / f"{name}.pdf")
    flow_style.plt.close(d.fig)
    print(f"{name}: saved")


def rows_in(d):
    d.block("main", 0, 0, "Main page", ["rows in batches,", "one per pass of", "the gateway"], role="main")
    d.block("new", 1, 0, "New slices", ["each moves the", "stack one step", "toward the front"], role="window")
    d.link("main", "new", label="rows")


def now_case():
    d = Diagram(cols=4, rows=2, verdict="Case A, open: as now; a slice is dropped once its whole render has left "
                                        "the plot box", verdict_kind="open", **GRID)
    rows_in(d)
    d.block("kept", 2, 0, "Slices kept", ["the stack, and the", "places past its", "front still shown"],
            role="window")
    d.block("plot", 3, 0, "Plot", ["the picture, cut", "at the plot box's", "edges"], role="plot")
    d.block("steps", 3, 1, "Steps per draw", ["a low trace sinks", "out between", "two draws"], role="limit")
    d.link("new", "kept")
    d.link("kept", "plot", label="picture")
    d.link("plot", "steps", sa="b", sb="t", label="once a batch", label_side="right")
    save(d, "framework_waterfall_drain_now")


def margins_case():
    d = Diagram(cols=4, rows=2, verdict="Case B, limited: the pile sinks on under the labels, a few steps longer "
                                        "before it is dropped", verdict_kind="limited", **GRID)
    rows_in(d)
    d.block("kept", 2, 0, "Slices kept", ["until wholly past", "the margins'", "outer edges"], role="window")
    d.block("plot", 3, 0, "Plot", ["the picture over", "the box and its left", "and lower margins"],
            role="plot")
    d.block("labels", 3, 1, "Labels on top", ["traces behind the", "level and", "frequency labels"],
            role="limit")
    d.link("new", "kept")
    d.link("kept", "plot", label="picture")
    d.link("plot", "labels", sa="b", sb="t", label="then", label_side="right")
    save(d, "framework_waterfall_drain_margins")


def check_case():
    d = Diagram(cols=4, rows=2, verdict="Case C, open: a slice dropped while it still shows is reported with its "
                                        "cause", verdict_kind="open", **dict(GRID, legend_rows=3))
    d.block("drop", 0, 0, "Slices dropped", ["a trim, a rebuilt", "stack, or rows of", "other settings"],
            role="window")
    d.block("test", 1, 0, "Still in view?", ["in the picture", "as last drawn"], role="check")
    d.block("say", 2, 0, "Report", ["console and side", "panel: the count,", "the cause, the time"],
            role="text")
    d.block("quiet", 1, 1, "Nothing said", ["a drain past", "the box's edges"], role="plot")
    d.block("wait", 3, 0, "Next loss", ["the cause known", "only when it", "happens again"], role="limit")
    d.link("drop", "test")
    d.link("test", "say", label="yes", kind="control")
    d.link("test", "quiet", sa="b", sb="t", label="no", kind="control", label_side="right")
    d.link("say", "wait")
    save(d, "framework_waterfall_drain_check")


if __name__ == "__main__":
    numbers()
    fig_drain_edges()
    now_case()
    margins_case()
    check_case()
