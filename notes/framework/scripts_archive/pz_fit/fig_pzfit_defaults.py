"""Figure 372 of plan Section 120: the automatic fit on the E2x2's analog loop measured from 1 Hz to 95 kHz
(research_records/pz_fit/local/example_loop_1hz_95khz_stepped.json) with the dialog's old defaults (the floor 0, no
delay, the poles free) and with its new ones (the floor 3e-3, the delay fitted from three starts, stable poles): each
point's deviation from the fit, |H_fit/H - 1|, against the point's relative noise from its SNR, 10^(-SNR/20), and the
floor 3e-3. The fits are the gateway's own (pzfit_check --reply).
The PNG (600 dpi) into notes/framework/figures, the PDF into the ignored research_records/pz_fit/local/.

Run:  python fig_pzfit_defaults.py PZFIT_CHECK
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
FIGURES = FW / "figures"
LOCAL = FW / "research_records" / "pz_fit" / "local"
OLD = dict(mode="max", poles=20, zeros=20, test="chi2", k=3, s0=2, weights="snr", floor=0, delay_mode="none",
           delay=0, f_lo=None, f_hi=None, cancel=False, fixed_poles=[], fixed_zeros=[], stable=False)
NEW = dict(OLD, floor=3e-3, delay_mode="fitted", stable=True)

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}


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
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True, "pdf.fonttype": 42,
        "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def main():
    configure_plot_style()
    exe = sys.argv[1]
    result = json.loads((LOCAL / "example_loop_1hz_95khz_stepped.json").read_text(encoding="utf-8"))
    rows = result["rows"]
    f = np.asarray(rows[0], dtype=float)
    h = 10 ** (np.asarray(rows[1], dtype=float) / 20) * np.exp(1j * np.radians(np.asarray(rows[2], dtype=float)))
    snr = np.asarray(rows[10], dtype=float)
    def fit(settings):
        q = {"type": "fra", "action": "fit", "id": 1, "f": list(f), "re": list(h.real), "im": list(h.imag),
             "snr_db": list(snr), "settings": settings}
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / "q.json", Path(d) / "a.json"
            a.write_text(json.dumps(q), encoding="utf-8")
            subprocess.run([exe, "--reply", str(a), str(b)], check=True, capture_output=True)
            rep = json.loads(b.read_text(encoding="utf-8"))
        hm = np.asarray(rep["synth"]["re"], dtype=float) + 1j * np.asarray(rep["synth"]["im"], dtype=float)
        n = (sum(2 if y else 1 for _, y in rep["poles"]), sum(2 if y else 1 for _, y in rep["zeros"]))
        rhp = sum(2 if y else 1 for x, y in rep["poles"] if x > 0)
        return rep, np.abs(hm / h - 1), n, rhp

    rep, dev, n, rhp = fit(OLD)
    rep3, dev3, n3, rhp3 = fit(NEW)
    noise = 10 ** (-snr / 20)

    fig = plt.figure(figsize=(4.2 + 2.2, 3.24), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[4.2, 2.2])
    notes_ax.axis("off")
    ax.loglog(f, dev, "o-", color=COLORS["primary"], markersize=2.5, linewidth=1.5,
              label=rf"Old defaults: {n[0]} poles, {n[1]} zeros")
    ax.loglog(f, dev3, "s-", color=COLORS["cool_accent"], markersize=2.2, linewidth=1.5,
              label=rf"New defaults: {n3[0]} poles, {n3[1]} zeros")
    ax.loglog(f, noise, color=COLORS["neutral"], linewidth=1.5, linestyle=(0, (5, 2)),
              label=r"Noise: $10^{-\mathrm{SNR}/20}$")
    ax.axhline(3e-3, color=COLORS["warm_accent"], linewidth=1.0, linestyle="-.",
               label=r"Floor $\epsilon = 3 \times 10^{-3}$")
    ax.set_xlim(f[0], f[-1])
    ax.set_xlabel(r"Frequency, $f$ (Hz)")
    ax.set_ylabel(r"$|H_\mathrm{fit}/H - 1|$, or the noise")
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    notes = ["The automatic fit, Max Order to", "20 and 20 over all points",
             "Old: floor 0, no delay, poles free;",
             rf"at the bounds, $\chi^2_\nu$ {rep['chi2_nu']:.1f}, {rhp} poles on the right",
             r"New: floor $3 \times 10^{-3}$, delay fitted,",
             rf"stable poles; good, $\chi^2_\nu$ {rep3['chi2_nu']:.2f},",
             (rf"$T$ = {rep3['delay'] * 1e6:.2f} $\mu$s, {rhp3} poles on the right").replace("-", "\u2212")]
    notes_ax.annotate("\n".join(notes), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "framework_pzfit_defaults.png", dpi=600)
    fig.savefig(LOCAL / "framework_pzfit_defaults.pdf")
    plt.close(fig)
    print(f"Figure 372: old defaults {rep['why']} {n}, chi2/nu {rep['chi2_nu']:.4g}, {rhp} poles right, deviation "
          f"{dev.min():.2g} to {dev.max():.2g}; new defaults {rep3['why']} {n3}, chi2/nu {rep3['chi2_nu']:.4g}, T "
          f"{rep3['delay']:.4g} s, {rhp3} poles right, deviation {dev3.min():.2g} to {dev3.max():.2g}; noise "
          f"{noise.min():.2g} to {noise.max():.2g}")


if __name__ == "__main__":
    main()
