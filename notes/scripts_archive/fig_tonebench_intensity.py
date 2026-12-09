"""Figure: what an intensity-graded scope shows that the newest trace does not, on a synthetic signal.

A 1 kHz sine at 48 kHz, triggered on its rising zero crossing, with white noise (0.01 FS rms) and a slow amplitude
wobble (2 %), records of 2.5 ms; one record in 40 carries a glitch of +0.6 FS over three samples near 1.02 ms. Panel (a)
draws the newest record, which has no glitch; panel (b) accumulates 300 records into a pixel buffer by Tonebench's
rule (web/src/scope/persistence.ts at commit 299c2cc): every record adds one to each pixel between the extremes of
its trace in each column, the whole buffer decays by (1/255)^(1/N) per record with N = 128, and the picture shows the
counts against the brightest pixel, the single-colour opacity being the square root of that share. The signal is made
up for the illustration; nothing is measured.

Writes ../figures/tonebench_intensity_demo.png (600 dpi) and .pdf.  Run:  python fig_tonebench_intensity.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, PowerNorm  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "figures" / "tonebench_intensity_demo"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}


def configure_plot_style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8,
        "axes.spines.top": True, "axes.spines.right": True, "xtick.top": True, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


FS, F0, SPAN = 48000.0, 1000.0, 2.5e-3       # sample rate (Hz), tone (Hz), record length (s)
N_REC, PERSIST, GLITCH_EVERY = 300, 128, 40   # records accumulated, persistence (records), glitch rate
W, H, Y_LIM = 420, 220, 1.25                  # pixel buffer: columns, rows, level range (FS)


def record(k, rng):
    """Record k: the triggered sine with noise and a slow wobble; a glitch in one record of GLITCH_EVERY."""
    t = np.arange(int(round(SPAN * FS))) / FS
    amp = 0.9 * (1.0 + 0.02 * np.sin(2 * np.pi * k / 37.0))
    x = amp * np.sin(2 * np.pi * F0 * t) + 0.01 * rng.standard_normal(t.size)
    glitch = k % GLITCH_EVERY == 7
    if glitch:
        i = int(round(1.02e-3 * FS))
        x[i:i + 3] += 0.6
    return t, x, glitch


def accumulate(rng):
    """Tonebench's rule: per record, decay the buffer, then add one to the span of each column."""
    buf = np.zeros((H, W))
    decay = (1.0 / 255.0) ** (1.0 / PERSIST)
    cols = np.linspace(0.0, SPAN, W)
    newest = None
    for k in range(N_REC):
        t, x, glitch = record(k, rng)
        buf *= decay
        v = np.interp(cols, t, x)                          # the trace at the column centres
        lo = np.minimum(v, np.concatenate(([v[0]], v[:-1])))  # the span from the previous column's value
        hi = np.maximum(v, np.concatenate(([v[0]], v[:-1])))
        r_top = np.clip(np.round((Y_LIM - hi) / (2 * Y_LIM) * (H - 1)).astype(int), 0, H - 1)
        r_bot = np.clip(np.round((Y_LIM - lo) / (2 * Y_LIM) * (H - 1)).astype(int), 0, H - 1)
        for c in range(W):
            buf[r_top[c]:r_bot[c] + 1, c] += 1.0
        if not glitch:
            newest = (t, x)
    return buf / buf.max(), newest


def main():
    configure_plot_style()
    rng = np.random.default_rng(3)
    share, (t, x) = accumulate(rng)
    fig, (ax_a, ax_b) = plt.subplots(1, 2, figsize=(7.0, 2.6), constrained_layout=True)
    ax_a.plot(t * 1e3, x, color=COLORS["primary"], linewidth=1.5)
    ax_a.set_title("(a) The newest record")
    cmap = LinearSegmentedColormap.from_list("white_to_primary", ["#FFFFFF", COLORS["primary"]], N=256)
    image = ax_b.imshow(share, aspect="auto", cmap=cmap, norm=PowerNorm(gamma=0.5, vmin=0.0, vmax=1.0),
                        extent=(0.0, SPAN * 1e3, -Y_LIM, Y_LIM), interpolation="nearest")
    ax_b.set_title(f"(b) {PERSIST} records, intensity-graded")
    for ax in (ax_a, ax_b):
        ax.set_xlim(0.0, SPAN * 1e3)
        ax.set_ylim(-Y_LIM, Y_LIM)
        ax.set_xlabel("Time from the trigger, $t$ (ms)")
    ax_a.set_ylabel("Level, $x$ (FS)")
    bar = fig.colorbar(image, ax=ax_b)
    bar.set_label("Hits, share of the brightest pixel")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT.with_suffix(".png"), dpi=600)
    fig.savefig(OUT.with_suffix(".pdf"))
    plt.close(fig)
    print("wrote", OUT.with_suffix(".png"))


if __name__ == "__main__":
    main()
