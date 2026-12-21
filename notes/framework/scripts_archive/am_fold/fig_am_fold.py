"""Figures 387 to 390 of plan Section 129.
  Figure 387, framework_am_fold_lines: the lines of am_fold_probe.cpp's output for a 997 Hz square at 48 kHz modulated
    100 % by a sine of 5003 Hz, re the fundamental: the product's own lines (k 997, |k 997 +- f_m| below fs/2) and the
    lines folded back.
  Figure 388, framework_am_fold_flow: the proposed design as a flow diagram (flow_style.py; the layout check must pass;
    no numbers in the diagram): the modulator's top line set by the gateway, the wave played from its harmonics below
    the band less that line, then the product.
  Figure 389, framework_am_fold_built_flow: the fix as built, with the user's choices of Table 322 (Section 129.4).
  Figure 390, framework_am_fold_fixed: the lines of Figure 387 before the fix and as built (the probe's `harmonic`
    mode, the wave from its harmonics below 0.45 fs - f_m), the band edge marked.
The PNGs to ../../figures/, the PDFs to ../../research_records/am_fold/local/ (git-ignored).
Usage: python fig_am_fold.py <folder of the probe's .f32 files> [built]  (built: Figures 389 and 390 alone)
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402
import am_fold_lines as al  # noqa: E402  (own_lines, F0)

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "am_fold" / "local"
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "annotation": "#767676", "text": "#272727",
          "axes": "#000000", "background": "#FFFFFF"}


def style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0, "axes.labelsize": 8.0,
        "xtick.labelsize": 8.0, "ytick.labelsize": 8.0, "legend.fontsize": 8.0, "axes.linewidth": 0.8,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
        "savefig.bbox": "tight"})


def lines_plot(folder):
    style()
    fm = 5003
    x = np.fromfile(Path(folder) / f"am_{fm}.f32", dtype=np.float32).astype(np.float64)
    amp = 2 * np.abs(np.fft.rfft(x)) / len(x)
    db = 20 * np.log10(np.maximum(amp / amp[al.F0], 1e-30))
    own = sorted(al.own_lines(fm))
    folded = [f for f in range(1, len(amp)) if f not in set(own) and db[f] > -160]
    fig = plt.figure(figsize=(4.2 + 1.8, 3.24), constrained_layout=True)
    ax, nax = fig.subplots(1, 2, width_ratios=[4.2, 1.8])
    nax.axis("off")
    own_f = [f for f in own if db[f] > -200]
    ax.vlines(np.array(own_f) / 1000, -200, db[own_f], color=COLORS["primary"], linewidth=1.0,
              label="The product's own lines")
    ax.vlines(np.array(folded) / 1000, -200, db[folded], color=COLORS["warm_accent"], linewidth=1.5,
              label="Lines folded back")
    ax.axvline(20, color=COLORS["annotation"], linewidth=0.8, linestyle=(0, (5, 2)), label="20 kHz")
    ax.set_xlim(0, 24)
    ax.set_ylim(-200, 10)
    ax.set_xlabel("Frequency (kHz)")
    ax.set_ylabel("Level re the fundamental (dB)")
    leg = nax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                     borderaxespad=0.0, borderpad=0.0)
    nax.annotate("997 Hz square, 48 kHz,\nAM 100 % by a sine\nof 5003 Hz, as the\nengine plays it", xy=(0.0, 0.0),
                 xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top", linespacing=1.5)
    fig.savefig(FIG / "framework_am_fold_lines.png", dpi=600)
    fig.savefig(LOCAL / "framework_am_fold_lines.pdf")
    plt.close(fig)
    print("wrote framework_am_fold_lines")


def flow():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "user": ("Set by the user", FCOL["brown_accent"], _tint(FCOL["brown_accent"], 0.86), "-"),
        "gw": ("Gateway", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "eng": ("Engine step", FCOL["cool_accent"], _tint(FCOL["cool_accent"], 0.86), "-"),
        "out": ("Output", FCOL["teal_accent"], _tint(FCOL["teal_accent"], 0.86), "-"),
    })
    flow_style.LINES["data"] = ("Samples or lines",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Setting",) + flow_style.LINES["control"][1:]
    d = Diagram(cols=5, rows=2, verdict="Proposed: an amplitude-modulated wave plays from its harmonics, leaving room "
                "for the sidebands", verdict_kind="open", legend_ncol=2, cell_w=1.08, cell_h=0.86, gap_x=0.34,
                gap_y=0.46, legend_rows=3, top_extra=0.06)
    d.block("set", 0, 0, "AM setting", ["modulator's shape,", "frequency, depth"], role="user")
    d.block("gw", 1, 0, "Gateway", ["the modulator's", "top line"], role="gw")
    d.block("harm", 2, 0, "Wave", ["its harmonics", "below the band", "less that line"], role="eng")
    d.block("prod", 3, 0, "Product", ["times the", "modulating factor"], role="eng")
    d.block("out", 4, 0, "Output", ["no line", "folds back"], role="out")
    d.block("warn", 1, 1, "Warning", ["a modulator whose", "band is unknown"], role="gw")
    d.link("set", "gw", sa="r", sb="l", kind="control")
    d.link("gw", "harm", sa="r", sb="l", kind="control")
    d.link("harm", "prod", sa="r", sb="l")
    d.link("prod", "out", sa="r", sb="l")
    d.link("gw", "warn", sa="b", sb="t", kind="control")
    return d


def spectrum(folder, name):
    x = np.fromfile(Path(folder) / name, dtype=np.float32).astype(np.float64)
    amp = 2 * np.abs(np.fft.rfft(x)) / len(x)
    return 20 * np.log10(np.maximum(amp / amp[al.F0], 1e-30))


def before_after_plot(folder):
    """Figure 390: the lines for f_m = 5003 Hz before the fix (am_5003.f32) and as built (am_5003_harmonic.f32, the
    probe's `harmonic` mode), the band edge 0.45 fs - f_m marked in the lower panel."""
    style()
    fm = 5003
    own = sorted(al.own_lines(fm))
    fig = plt.figure(figsize=(4.2 + 1.9, 4.6), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, width_ratios=[4.2, 1.9])
    axes = [fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[1, 0])]
    nax = fig.add_subplot(gs[:, 1])
    nax.axis("off")
    for ax, name, title in ((axes[0], f"am_{fm}.f32", "Before the fix"),
                            (axes[1], f"am_{fm}_harmonic.f32", "As built: the wave from its harmonics")):
        db = spectrum(folder, name)
        folded = [f for f in range(1, len(db)) if f not in set(own) and db[f] > -160]
        own_f = [f for f in own if db[f] > -200]
        ax.vlines(np.array(own_f) / 1000, -200, db[own_f], color=COLORS["primary"], linewidth=1.0,
                  label="The product's own lines")
        if folded:
            ax.vlines(np.array(folded) / 1000, -200, db[folded], color=COLORS["warm_accent"], linewidth=1.5,
                      label="Lines folded back")
        ax.set_xlim(0, 24)
        ax.set_ylim(-200, 10)
        ax.set_title(title, fontsize=8.0, loc="left")
        ax.set_ylabel("Level re the fundamental (dB)")
    axes[1].axvline((0.45 * al.FS - fm) / 1000, color=COLORS["annotation"], linewidth=0.8, linestyle=(0, (5, 2)),
                    label=r"$0.45\,f_s - f_m$")
    axes[0].tick_params(labelbottom=False)
    axes[1].set_xlabel("Frequency (kHz)")
    handles, labels = axes[0].get_legend_handles_labels()
    h1, l1 = axes[1].get_legend_handles_labels()
    for h, lab in zip(h1, l1):
        if lab not in labels:
            handles.append(h)
            labels.append(lab)
    leg = nax.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, borderpad=0.0)
    nax.annotate("997 Hz square, 48 kHz,\nAM 100 % by a sine\nof 5003 Hz, as the\nengine plays it; lines\nnot "
                 "the product's own\nlie at $-181$ dB and\nbelow after the fix", xy=(0.0, 0.0), xycoords=leg,
                 xytext=(0, -10), textcoords="offset points", ha="left", va="top", linespacing=1.5)
    fig.savefig(FIG / "framework_am_fold_fixed.png", dpi=600)
    fig.savefig(LOCAL / "framework_am_fold_fixed.pdf")
    plt.close(fig)
    print("wrote framework_am_fold_fixed")


def flow_built():
    """Figure 389: the fix as built, with the user's choices (plan Table 322): half the band each for a shape on a
    wave's row, a band stated by the user for another row or an input (its Band field)."""
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "user": ("Set by the user", FCOL["brown_accent"], _tint(FCOL["brown_accent"], 0.86), "-"),
        "gw": ("Gateway", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "eng": ("Engine step", FCOL["cool_accent"], _tint(FCOL["cool_accent"], 0.86), "-"),
        "out": ("Output", FCOL["teal_accent"], _tint(FCOL["teal_accent"], 0.86), "-"),
    })
    flow_style.LINES["data"] = ("Samples or lines",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Setting",) + flow_style.LINES["control"][1:]
    d = Diagram(cols=5, rows=2, verdict="Built: an amplitude-modulated wave plays from its harmonics below the band "
                "less the modulator's top line", verdict_kind="good", legend_ncol=2, cell_w=1.08, cell_h=0.86,
                gap_x=0.34, gap_y=0.46, legend_rows=3, top_extra=0.06)
    d.block("set", 0, 0, "AM setting", ["modulator's shape,", "frequency, depth"], role="user")
    d.block("gw", 1, 0, "Gateway", ["the modulator's", "band, half for", "a shape"], role="gw")
    d.block("harm", 2, 0, "Wave", ["its harmonics", "below the band", "less the top line"], role="eng")
    d.block("prod", 3, 0, "Product", ["times the", "modulating factor"], role="eng")
    d.block("out", 4, 0, "Output", ["no line", "folds back"], role="out")
    d.block("band", 1, 1, "Band field", ["another row's", "or an input's"], role="user")
    d.link("set", "gw", sa="r", sb="l", kind="control")
    d.link("band", "gw", sa="t", sb="b", kind="control")
    d.link("gw", "harm", sa="r", sb="l", kind="control")
    d.link("harm", "prod", sa="r", sb="l")
    d.link("prod", "out", sa="r", sb="l")
    return d


def save_flow(d, name):
    d.save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


def main():
    """`fig_am_fold.py <folder>` writes Figures 387 and 388; `fig_am_fold.py <folder> built` writes Figures 389 and
    390 of Section 129.4 alone."""
    LOCAL.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) > 2 and sys.argv[2] == "built":
        before_after_plot(sys.argv[1])
        save_flow(flow_built(), "framework_am_fold_built_flow")
        return
    lines_plot(sys.argv[1])
    save_flow(flow(), "framework_am_fold_flow")


if __name__ == "__main__":
    main()
