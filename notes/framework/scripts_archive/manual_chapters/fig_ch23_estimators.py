"""The figure of Chapter 23 that compares the two-input estimates H1 and H2 with the ratio of the two inputs' mean
demodulated amplitudes, H_r = sum(Y_m) / sum(X_m), for the program's own sine (fig:fr-estimators): (a) the bias of
the gain against the per-segment signal-to-noise ratio of the input whose noise biases the estimate, (b) the scatter
of the gain with noise on both inputs. Lines are the chapter's expressions, markers a Monte Carlo of four segments
with a fixed seed. Style as python_plotting_guide_to_AI.md asks.

Model: X_m = U + M_m on the reference, Y_m = H U + N_m on the response, the noises circular complex Gaussian and
independent, S_x = |U|^2 / E|M_m|^2, S_y = |H U|^2 / E|N_m|^2, m = 1 .. 4.

Usage: python fig_ch23_estimators.py <PNG path> <PDF path>
The PNG goes into the manual (notes/manual/figures/ch23_estimators.png), the PDF to a git-ignored local folder.
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.ticker import FixedLocator, FuncFormatter, NullFormatter  # noqa: E402

FONT_SIZE = 8.0
COLORS = {
    "primary": "#385C9E",
    "neutral": "#4D4D4D",
    "warm_accent": "#9E403D",
    "cool_accent": "#477A57",
    "purple_accent": "#6B5B95",
    "teal_accent": "#3F7F82",
    "brown_accent": "#7D5C46",
    "grey_accent": "#6F6F6F",
    "highlight": "#EED671",
    "annotation": "#767676",
    "text": "#272727",
    "axes": "#000000",
    "background": "#FFFFFF",
}
COLOR_CYCLE = [COLORS[k] for k in ("primary", "warm_accent", "cool_accent", "purple_accent", "teal_accent",
                                   "brown_accent", "grey_accent")]
LINEWIDTH = 1.5


def configure_plot_style() -> None:
    """The guide's Matplotlib style, without external LaTeX."""
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8,
        "axes.prop_cycle": plt.cycler(color=COLOR_CYCLE), "axes.spines.top": True, "axes.spines.right": True,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
        "savefig.bbox": "tight",
    })


M = 4                     # segments per point, the chapter's M_gamma
TRIALS = 100000           # sets of four segments per marker
SEED = 20261230
H = 0.3 * np.exp(0.7j)    # any gain: the results are relative to it
U = 1.0
S_DB_LINE = np.linspace(0.0, 24.0, 481)
S_DB_MC = np.arange(0, 25, 3)
rng = np.random.default_rng(SEED)


def noise(var, shape):
    return np.sqrt(var / 2) * (rng.standard_normal(shape) + 1j * rng.standard_normal(shape))


def estimates(s_x, s_y):
    """H1, H2 and H_r over TRIALS sets of M segments; s_x or s_y None means no noise on that input."""
    x = U + (noise(abs(U) ** 2 / s_x, (TRIALS, M)) if s_x else np.zeros((TRIALS, M)))
    y = H * U + (noise(abs(H * U) ** 2 / s_y, (TRIALS, M)) if s_y else np.zeros((TRIALS, M)))
    h1 = np.sum(np.conj(x) * y, axis=1) / np.sum(np.abs(x) ** 2, axis=1)
    h2 = np.sum(np.abs(y) ** 2, axis=1) / np.sum(x * np.conj(y), axis=1)
    hr = np.sum(y, axis=1) / np.sum(x, axis=1)
    return h1 / H, h2 / H, hr / H


def bias_db(ratio):
    return 20 * np.log10(np.abs(np.mean(ratio)))


def scatter_db(ratio):
    return np.std(20 * np.log10(np.abs(ratio)))


def main():
    png, pdf = Path(sys.argv[1]), Path(sys.argv[2])
    configure_plot_style()
    s_line = 10 ** (S_DB_LINE / 10)

    # (a) each estimate under the noise that biases it
    mc_a = {"h1": [], "h2": [], "hr": []}
    for s_db in S_DB_MC:
        s = 10 ** (s_db / 10)
        h1, _, hr = estimates(s, None)    # noise on the reference
        _, h2, _ = estimates(None, s)     # noise on the response
        mc_a["h1"].append(bias_db(h1))
        mc_a["h2"].append(bias_db(h2))
        mc_a["hr"].append(bias_db(hr))

    # (b) noise on both inputs, S_x = S_y = S
    mc_b = {"h1": [], "h2": [], "hr": []}
    for s_db in S_DB_MC:
        s = 10 ** (s_db / 10)
        h1, h2, hr = estimates(s, s)
        mc_b["h1"].append(scatter_db(h1))
        mc_b["h2"].append(scatter_db(h2))
        mc_b["hr"].append(scatter_db(hr))

    # markers of three sizes, the larger two open, so that all three stay visible where they coincide in (b)
    style = {
        "h1": dict(color=COLORS["primary"], marker="o", markersize=7, markerfacecolor="none", markeredgewidth=1.1,
                   label=r"$\hat{H}_1$"),
        "h2": dict(color=COLORS["warm_accent"], marker="s", markersize=5, markerfacecolor="none",
                   markeredgewidth=1.1, label=r"$\hat{H}_2$"),
        "hr": dict(color=COLORS["cool_accent"], marker="^", markersize=3.5,
                   label=r"$\hat{H}_\mathrm{r} = \sum Y_m / \sum X_m$"),
    }
    marks = {key: {k: v for k, v in style[key].items() if k != "label"} for key in style}

    fig = plt.figure(figsize=(7.0, 3.55), constrained_layout=True)
    grid = fig.add_gridspec(2, 2, height_ratios=[2.6, 0.95])
    ax_a = fig.add_subplot(grid[0, 0])
    ax_b = fig.add_subplot(grid[0, 1])
    notes_ax = fig.add_subplot(grid[1, :])
    notes_ax.axis("off")

    lines_a = {
        "h1": -20 * np.log10(1 + 1 / s_line),
        "h2": 20 * np.log10(1 + 1 / s_line),
        "hr": 20 * np.log10(1 - np.exp(-M * s_line)),
    }
    for key in ("h1", "h2", "hr"):
        ax_a.plot(S_DB_LINE, lines_a[key], color=style[key]["color"], linewidth=LINEWIDTH)
        ax_a.plot(S_DB_MC, mc_a[key], linestyle="none", **marks[key])
    ax_a.axhline(0.0, color=COLORS["annotation"], linewidth=0.6, zorder=0)
    ax_a.set_xlim(-1, 25)
    ax_a.set_ylim(-7, 7)
    ax_a.set_xlabel(r"Signal-to-noise ratio per segment, $S$ (dB)")
    ax_a.set_ylabel("Bias of the gain (dB)")
    ax_a.set_title("(a) Bias", loc="left")

    first_order = 20 / np.log(10) * np.sqrt((1 / s_line + 1 / s_line) / (2 * M))
    ax_b.plot(S_DB_LINE, first_order, color=COLORS["neutral"], linewidth=LINEWIDTH, linestyle=(0, (5, 2)))
    for key in ("h1", "h2", "hr"):
        ax_b.plot(S_DB_MC, mc_b[key], linestyle="none", **marks[key])
    ax_b.set_yscale("log")
    ax_b.set_ylim(0.2, 6.0)
    ax_b.yaxis.set_major_locator(FixedLocator([0.2, 0.3, 0.5, 1, 2, 3, 5]))
    ax_b.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:g}"))
    ax_b.yaxis.set_minor_formatter(NullFormatter())
    ax_b.set_xlim(-1, 25)
    ax_b.set_xlabel(r"Signal-to-noise ratio per segment, $S_x = S_y = S$ (dB)")
    ax_b.set_ylabel("Scatter of the gain (dB)")
    ax_b.set_title("(b) Noise rejection", loc="left")

    handles = [Line2D([], [], linewidth=LINEWIDTH, **style[key]) for key in ("h1", "h2", "hr")]
    handles.append(Line2D([], [], color=COLORS["neutral"], linewidth=LINEWIDTH, linestyle=(0, (5, 2)),
                          label="First order, all three"))
    legend = notes_ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                             borderpad=0.0, ncol=2)
    # the notes to the right of the legend, top-aligned with it (the guide's bottom panel)
    notes = [
        r"Lines: the expressions of the text; $\hat{H}_1$ and $\hat{H}_2$ for many segments.",
        "Markers: Monte Carlo of {} segments, {} sets each.".format(M, f"{TRIALS:,}".replace(",", "\u2009")),
        r"(a) Noise on the reference for $\hat{H}_1$ and $\hat{H}_\mathrm{r}$, on the response for $\hat{H}_2$.",
        r"(b) Noise on both inputs; standard deviation of $20\,\log_{10}|\hat{H}/H|$.",
    ]
    notes_ax.annotate("\n".join(notes), xy=(1.0, 1.0), xycoords=legend, xytext=(14, 0), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)

    png.parent.mkdir(parents=True, exist_ok=True)
    pdf.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(png, dpi=600)
    fig.savefig(pdf)
    plt.close(fig)
    for key in ("h1", "h2", "hr"):
        print(key, "bias (dB):", " ".join(f"{v:+.4f}" for v in mc_a[key]))
    for key in ("h1", "h2", "hr"):
        print(key, "scatter (dB):", " ".join(f"{v:.4f}" for v in mc_b[key]))
    print("first order at the markers (dB):",
          " ".join(f"{20 / np.log(10) * np.sqrt(1 / (M * 10 ** (s / 10))):.4f}" for s in S_DB_MC))


if __name__ == "__main__":
    main()
