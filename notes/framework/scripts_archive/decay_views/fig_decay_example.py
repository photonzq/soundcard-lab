"""Figure 374 of plan Section 122: why decay views are wanted beside the Room acoustics panel, on a made-up room
response. Three modes lie in the 63 Hz octave (44.7 to 89.1 Hz): 50 Hz and 58 Hz ringing long (T60 0.9 s and 0.8 s)
and 54 Hz short (T60 0.15 s), over a diffuse tail (T60 0.4 s) and a direct sound. Panel (a): the octave's energy decay
(Schroeder) curve as the panel draws it, one curve for the whole octave; panel (b): slices of a sliding-window decay
view (left Hann rise 100 ms, right Tukey 0.25, 500 ms in all) at five delays, where 54 Hz is gone after 200 ms while
50 and 58 Hz stay. Also prints the check of Eq. 482: the band's backward-integrated energy equals the energy of the
spectrum of the band's response cut at the delay (Parseval), to rounding.

The response is made up for the picture, not measured. The plotting follows python_plotting_guide_to_AI.md.
PNG to ../../figures/framework_decay_example.png (600 dpi); PDF to ../../research_records/decay_views/local/.

Run:  python fig_decay_example.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy.signal import butter, sosfilt  # noqa: E402

HERE = Path(__file__).resolve().parent
FIGURES = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "decay_views" / "local"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "teal_accent": "#3F7F82", "brown_accent": "#7D5C46", "grey_accent": "#6F6F6F",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
COLOR_CYCLE = [COLORS[k] for k in ("primary", "warm_accent", "cool_accent", "purple_accent", "teal_accent")]
LW = 1.5


def configure_plot_style():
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
        "savefig.bbox": "tight"})


FS = 8000.0          # Hz, enough for an example in the bass
T = 2.0              # s, the response's length
LN1000 = 3.0 * np.log(10.0)  # an amplitude falls by 60 dB, 10^-3, when sigma t = 3 ln 10


def made_up_response():
    t = np.arange(int(FS * T)) / FS
    rng = np.random.default_rng(7)
    h = np.zeros_like(t)
    h[0] = 1.0  # the direct sound
    for f, t60, a in ((50.0, 0.9, 0.02), (54.0, 0.15, 0.03), (58.0, 0.8, 0.02)):
        h += a * np.exp(-LN1000 / t60 * t) * np.sin(2 * np.pi * f * t)
    h += 0.01 * np.exp(-LN1000 / 0.4 * t) * rng.standard_normal(t.size)  # the diffuse tail
    return t, h


def octave_63(h):
    """The 63 Hz base-10 octave, 1000 * 10^(-1.2 +- 0.15) Hz, by a 3rd-order Butterworth band-pass run on the time-
    reversed response, as room_acoustics.cpp filters (interfaces.md, Section 13.4)."""
    fm = 1000.0 * 10 ** (0.3 * -4)
    sos = butter(3, [fm * 10 ** -0.15, fm * 10 ** 0.15], btype="bandpass", fs=FS, output="sos")
    return sosfilt(sos, h[::-1])[::-1], fm


def schroeder_db(hb):
    e = np.cumsum((hb ** 2)[::-1])[::-1]
    return 10 * np.log10(e / e[0])


def window(n_rise, n_right):
    """REW's decay window (graph_waterfall.html): a Hann left side of n_rise samples ending at the reference, and a
    Tukey 0.25 right side of n_right samples."""
    left = 0.5 - 0.5 * np.cos(np.pi * np.arange(n_rise) / n_rise)
    m = int(0.25 * n_right)
    right = np.ones(n_right)
    right[n_right - m:] = 0.5 + 0.5 * np.cos(np.pi * np.arange(m) / m)
    return np.concatenate([left, right])


def slices(h, delays_s, rise_s=0.1, total_s=0.5, nfft=1 << 15):
    n_rise = int(rise_s * FS)
    w = window(n_rise, int(total_s * FS) - n_rise)
    f = np.fft.rfftfreq(nfft, 1 / FS)
    out = []
    for d in delays_s:
        start = int(d * FS) - n_rise  # the window's reference, its left side ending there, moves to the delay
        seg = np.zeros(w.size)
        lo, hi = max(start, 0), min(start + w.size, h.size)
        seg[lo - start:hi - start] = h[lo:hi]
        spec = np.fft.rfft(seg * w, nfft)
        out.append(20 * np.log10(np.abs(spec) + 1e-30))
    return f, out


def parseval_check(hb):
    """Eq. 482 in discrete form: for each cut k, sum_{n >= k} hb[n]^2 equals (1/N) sum_k |DFT of the cut response|^2."""
    worst = 0.0
    for k in (0, int(0.1 * FS), int(0.3 * FS), int(0.6 * FS)):
        cut = np.zeros_like(hb)
        cut[k:] = hb[k:]
        e_time = np.sum(cut ** 2)
        e_freq = np.sum(np.abs(np.fft.fft(cut)) ** 2) / cut.size
        worst = max(worst, abs(e_freq - e_time) / e_time)
    print(f"Eq. 482, Parseval at four cuts: largest relative difference {worst:.2e} (reference 0, tolerance 1e-12) "
          f"{'ok' if worst < 1e-12 else 'FAILED'}")


def main():
    configure_plot_style()
    t, h = made_up_response()
    hb, fm = octave_63(h)
    parseval_check(hb)
    e_db = schroeder_db(hb)
    delays = (0.0, 0.1, 0.2, 0.3, 0.4)
    f, sl = slices(h, delays)
    ref = max(np.max(s[(f > 30) & (f < 90)]) for s in sl)

    fig = plt.figure(figsize=(3.0 + 3.0 + 1.5, 2.4), constrained_layout=True)
    ax_a, ax_b, notes = fig.subplots(1, 3, width_ratios=[3.0, 3.0, 1.5])
    notes.axis("off")
    keep = t <= 1.0
    ax_a.plot(t[keep] * 1e3, e_db[keep], color=COLORS["primary"], lw=LW)
    ax_a.set_xlim(0, 1000)
    ax_a.set_ylim(-60, 2)
    ax_a.set_xlabel(r"Time, $t$ (ms)")
    ax_a.set_ylabel(r"Energy decay, $10\log_{10}E/E_0$ (dB)")
    ax_a.set_title("(a) The 63 Hz octave's energy decay, one curve", loc="left")
    band = (f >= 40) & (f <= 70)
    for d, s, c in zip(delays, sl, COLOR_CYCLE):
        ax_b.plot(f[band], s[band] - ref, color=c, lw=LW, label=rf"$\tau$ = {d * 1e3:.0f} ms")
    ax_b.set_xlim(40, 70)
    ax_b.set_ylim(-50, 3)
    ax_b.set_xlabel(r"Frequency, $f$ (Hz)")
    ax_b.set_ylabel(r"Level of the slice (dB)")
    ax_b.set_title("(b) Decay slices at five delays", loc="left")
    leg = notes.legend(*ax_b.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    notes.annotate("Modes at 50, 54\nand 58 Hz; T60\n0.9, 0.15, 0.8 s.\nWindow: Hann rise\n100 ms, 500 ms\nin all; made up,\n"
                   "not measured", xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)
    FIGURES.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "framework_decay_example.png", dpi=600)
    fig.savefig(LOCAL / "framework_decay_example.pdf")
    plt.close(fig)
    # the numbers the text quotes: each slice's level at the three modes, dB below the first slice's largest
    for d, s in zip(delays, sl):
        at = [s[np.argmin(np.abs(f - fr))] - ref for fr in (50.0, 54.0, 58.0)]
        print(f"tau {d * 1e3:4.0f} ms: 50 Hz {at[0]:6.1f} dB, 54 Hz {at[1]:6.1f} dB, 58 Hz {at[2]:6.1f} dB")
    print(f"octave centre {fm:.2f} Hz; Schroeder curve at 100, 300, 600 ms: "
          f"{e_db[int(0.1 * FS)]:.1f}, {e_db[int(0.3 * FS)]:.1f}, {e_db[int(0.6 * FS)]:.1f} dB")
    print("written framework_decay_example.png")


if __name__ == "__main__":
    main()
