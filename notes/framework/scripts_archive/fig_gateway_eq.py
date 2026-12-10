"""The two gateways' equalisers for the calibration live check's curve (framework_plan.md, Section 36.7).

  framework_port_eq: the magnitude of the compiled gateway's equaliser over the Python gateway's, in dB, against
      frequency, for the check's curve (a 6 dB shelf above 3 kHz, 40 points from 20 Hz to 20 kHz, taper rule,
      tolerance 0.1 dB) at 48 kHz; the curve's range shaded and the bound of twice the tolerance drawn.

The Python design is computed here (frontend/scm_client/calibration.py). The compiled design's sections are copied
from the compiled gateway (cal_design_equaliser, gateway/src/calibration_calc.cpp with lsq_trf.cpp), printed at full
precision for the same curve text and rate. The script also prints the numbers the section quotes: the magnitude
ratio inside and outside the curve's range, the l1 norm of the impulse responses' difference (Eq. 116) and the
low shelf's pole radii.
Run:  python fig_gateway_eq.py
"""
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import signal

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
sys.path.insert(0, str(HERE.parents[2] / "frontend"))
from scm_client import calibration as C  # noqa: E402

import flow_style  # noqa: E402
from flow_style import COLORS  # noqa: E402

FS = 48000.0
TOL_DB = 0.1
# The compiled gateway's design for the same curve text at 48 kHz (b0, b1, b2, a0, a1, a2 per section)
SOS_COMPILED = np.array([
    [1.0091470843997183, -2.0180242111324356, 1.0088788605650281, 1.0, -1.9997332522750677, 0.9997349606662661],
    [0.55211844203702254, -0.75001773908281411, 0.28633702859550897, 1.0, -1.536597573014943, 0.62503530456466072],
])
MAX_ERROR_COMPILED = 0.02239575351682177


def main():
    flow_style.configure()
    curve = "\n".join(f"{f:g} {6.0 / (1 + (3000.0 / f) ** 4):.6f}" for f in np.geomspace(20, 20000, 40))
    pts = C.read_curve(curve)["points"]
    d = C.design_equaliser(pts, FS, 1000.0, "taper", None, TOL_DB, C.MAX_SECTIONS)
    sos_p = np.asarray(d["sos"], dtype=float)
    f = np.geomspace(1.0, 0.4999 * FS, 4000)
    hp, hc = C.response(sos_p, f, FS), C.response(SOS_COMPILED, f, FS)
    ratio_db = 20 * np.log10(np.abs(hc) / np.abs(hp))
    inside = (f >= pts[0][0]) & (f <= pts[-1][0])
    imp = np.zeros(1 << 17)
    imp[0] = 1.0
    dh = signal.sosfilt(SOS_COMPILED, imp) - signal.sosfilt(sos_p, imp)
    l1 = float(np.sum(np.abs(dh)))
    r_p = max(float(np.max(np.abs(np.roots([1.0, s[4], s[5]])))) for s in sos_p)
    r_c = max(float(np.max(np.abs(np.roots([1.0, s[4], s[5]])))) for s in SOS_COMPILED)
    print(f"sections: Python {len(sos_p)}, compiled {len(SOS_COMPILED)}; max error in the range: Python "
          f"{d['max_error_db']:.4f} dB, compiled {MAX_ERROR_COMPILED:.4f} dB")
    print(f"|H_c/H_p| inside the range {ratio_db[inside].min():+.4f} to {ratio_db[inside].max():+.4f} dB; "
          f"over 1 Hz to fs/2 {ratio_db.min():+.4f} to {ratio_db.max():+.4f} dB (largest at {f[np.argmax(ratio_db)]:.2f} Hz)")
    print(f"||h_c - h_p||_1 = {l1:.4e}; largest pole radius: Python {r_p:.6f}, compiled {r_c:.6f}")
    for peak in (0.013, 0.0214):
        print(f"  bound on the ring difference for an input peak of {peak}: {l1 * peak:.3e}")
    k = 16320
    print(f"compiled pole after {k} frames: r^k = {r_c ** k:.3f}; Python pole: {r_p ** k:.2e}")

    fig = plt.figure(figsize=(6.4, 2.6), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    notes.axis("off")
    ax.axvspan(pts[0][0], pts[-1][0], color=COLORS["highlight"], alpha=0.24, linewidth=0, zorder=0,
               label="The curve's range (its points)")
    # the bound holds only where both designs follow the curve (its range)
    ax.hlines([2 * TOL_DB, -2 * TOL_DB], pts[0][0], pts[-1][0], colors=COLORS["neutral"], lw=1.5, ls=(0, (5, 2)),
              label="Twice the tolerance, Eq. (117)")
    ax.plot(f, ratio_db, color=COLORS["primary"], lw=1.5, label="Compiled over Python")
    ax.set_xscale("log")
    ax.set_xlim(1.0, 0.5 * FS)
    ax.set_ylim(-0.3, 0.3)
    ax.set_xlabel(r"Frequency, $f$ (Hz)")
    ax.set_ylabel(r"$20\,\log_{10}|H_\mathrm{c}/H_\mathrm{p}|$ (dB)")
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0, frameon=False)
    notes.annotate("\n".join(["Curve: 6 dB shelf above 3 kHz,", "taper rule, tolerance 0.1 dB,",
                              "48 kHz; two sections each"]),
                   xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                   linespacing=1.5)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"framework_port_eq.{ext}", dpi=600)
    plt.close(fig)
    print("saved framework_port_eq.png")


if __name__ == "__main__":
    main()
