"""Figures of the plan's section on the harmonics from a synchronised sweep (framework_plan.md, Section 46).
  framework_sweepharm_gateway: the engine keeps the deconvolved response from far enough ahead of the linear one to
      hold the harmonics' responses; the gateway cuts out each one, transforms it and divides it by the linear
      response's level; the FRA page draws the levels against frequency (chosen).
  framework_sweepharm_page: the page computes the levels from the impulse samples it fetches (limited: the levels
      live only in that page, outside the Files page, the snapshots and the gateway's input-filter correction).
  framework_sweepharm_engine: the engine computes the levels after the deconvolution (rejected: a command and a
      results slot of its own, in the real-time program, for work that needs no real time).
  framework_sweepharm_response: the deconvolved response of a simulated device (sweep_harmonics_prototype.py), its
      magnitude against time, with the window of every harmonic's response.
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams. The plot follows the plotting
note (Arial, the palette, 600 dpi PNG and PDF).
Run:  python fig_sweep_harmonics.py [prototype.npz]   (the .npz from sweep_harmonics_prototype.py --save; without it
      the prototype is run here)
"""
import sys
from pathlib import Path

import numpy as np

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "eng": ("Engine", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "new": ("The harmonics' processing", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "-"),
    "page": ("Page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Data",) + flow_style.LINES["data"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=1, legend_ncol=4, top_extra=0.06)


def gateway():
    d = Diagram(cols=5, rows=1, verdict="Chosen: the gateway cuts out and transforms each harmonic's response",
                verdict_kind="good", **GRID)
    d.block("sweep", 0, 0, "Sweep", ["synchronised,", "played and", "recorded"], role="eng")
    d.block("dec", 1, 0, "Deconvolution", ["the whole", "response, its", "harmonics ahead"], role="eng")
    d.block("keep", 2, 0, "Impulse result", ["kept from", "ahead of the", "last harmonic"], role="eng")
    d.block("cut", 3, 0, "Gateway", ["a window per", "harmonic, its", "level by band"], role="new")
    d.block("page", 4, 0, "FRA page", ["harmonics and", "THD against", "frequency"], role="page")
    d.link("sweep", "dec")
    d.link("dec", "keep")
    d.link("keep", "cut")
    d.link("cut", "page")
    return d


def page():
    d = Diagram(cols=5, rows=1, verdict="Limited: the levels would live in one page only",
                verdict_kind="limited", **GRID)
    d.block("sweep", 0, 0, "Sweep", ["synchronised,", "played and", "recorded"], role="eng")
    d.block("dec", 1, 0, "Deconvolution", ["the whole", "response, its", "harmonics ahead"], role="eng")
    d.block("keep", 2, 0, "Impulse result", ["kept from", "ahead of the", "last harmonic"], role="eng")
    d.block("cut", 3, 0, "FRA page", ["fetches the", "samples, cuts", "and transforms"], role="page")
    d.block("show", 4, 0, "Plot", ["no CSV of the", "gateway, no", "filter correction"], role="new")
    d.link("sweep", "dec")
    d.link("dec", "keep")
    d.link("keep", "cut")
    d.link("cut", "show")
    return d


def engine():
    d = Diagram(cols=5, rows=1, verdict="Rejected: a command and a results slot in the real-time program",
                verdict_kind="bad", **GRID)
    d.block("sweep", 0, 0, "Sweep", ["synchronised,", "played and", "recorded"], role="eng")
    d.block("dec", 1, 0, "Deconvolution", ["the whole", "response, its", "harmonics ahead"], role="eng")
    d.block("cut", 2, 0, "Engine", ["a window per", "harmonic, its", "level by band"], role="new")
    d.block("slot", 3, 0, "Results slot", ["new rows,", "a new layout"], role="eng")
    d.block("page", 4, 0, "FRA page", ["harmonics and", "THD against", "frequency"], role="page")
    d.link("sweep", "dec")
    d.link("dec", "cut")
    d.link("cut", "slot")
    d.link("slot", "page")
    return d


DIAGRAMS = {"framework_sweepharm_gateway": gateway, "framework_sweepharm_page": page,
            "framework_sweepharm_engine": engine}


# The plotting note's palette and style (python_plotting_guide_to_AI.md, "Standard style").
C = {"primary": "#385C9E", "highlight": "#EED671", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
HIGHLIGHT_ALPHA = 0.24


def configure_plot_style():
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "figure.facecolor": C["background"], "axes.facecolor": C["background"], "axes.edgecolor": C["axes"],
        "axes.labelcolor": C["text"], "text.color": C["text"], "xtick.color": C["axes"], "ytick.color": C["axes"],
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0,
        "axes.labelsize": 8.0, "axes.titlesize": 8.0, "xtick.labelsize": 8.0, "ytick.labelsize": 8.0,
        "legend.fontsize": 8.0, "axes.linewidth": 0.8, "axes.spines.top": True, "axes.spines.right": True,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
        "savefig.bbox": "tight"})


def response_figure(npz):
    """The deconvolved response's magnitude against time (dB re its peak), the windows shaded, one label each. The
    trace is drawn at 0.6 pt, thinner than the note's 1.5 pt, so that the responses' fine structure stays visible."""
    import matplotlib.pyplot as plt

    configure_plot_style()
    z = np.load(npz)
    ir, fs, L, peak, w, p = z["ir"], float(z["fs"]), float(z["L"]), int(z["peak"]), float(z["w"]), float(z["p"])
    n = len(ir)
    t_ms = np.arange(-int(0.62 * fs), int(0.08 * fs))
    seg = ir[(peak + t_ms) % n]
    mag = 20 * np.log10(np.maximum(np.abs(seg), 1e-12) / np.max(np.abs(seg)))
    fig, ax = plt.subplots(figsize=(7.0, 2.6), constrained_layout=True)
    for k in range(1, 6):
        tk = -L * np.log(k) * 1e3
        ax.axvspan(tk - p * 1e3, tk + w * 1e3, color=C["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0, zorder=0)
        ax.text(tk + 0.5 * (w - p) * 1e3, 3.0, "linear" if k == 1 else f"$k = {k}$", ha="center", va="bottom")
    ax.plot(t_ms / fs * 1e3, mag, color=C["primary"], linewidth=0.6)
    ax.set_xlim(t_ms[0] / fs * 1e3, t_ms[-1] / fs * 1e3)
    ax.set_ylim(-160, 12)
    ax.set_xlabel(r"Time from the linear response's peak, $t$ (ms)")
    ax.set_ylabel(r"$|h(t)|$ (dB re its peak)")
    out = FIG / "framework_sweepharm_response"
    fig.savefig(out.with_suffix(".png"), dpi=600)
    fig.savefig(out.with_suffix(".pdf"))
    plt.close(fig)
    print("saved", out.name)


if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
        for p_ in problems:
            print("  ", p_)
    npz = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if npz is None:
        import subprocess
        import tempfile
        npz = Path(tempfile.mkdtemp()) / "sweep_harmonics.npz"
        subprocess.run([sys.executable, str(HERE / "sweep_harmonics_prototype.py"), "--save", str(npz)], check=True)
    response_figure(npz)
    raise SystemExit(1 if total else 0)
