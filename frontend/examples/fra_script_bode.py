"""Plots the measurement and the curve fit's model from Python scripts that the FRA page saved (Save .py in the
measurements' list or in the curve-fit dialog): the gain and the phase of the data as points and of the model as a line,
and the model's deviation from the data in gain and in phase. Several files are drawn together, each in a colour of its
own.

    python fra_script_bode.py [FILE.py ...] [--no-delay] [--wrap] [--save STEM] [--no-show]

Without FILE it takes fra_loopback_e2x2.py beside it: the E2x2's analog loop, line output 1 cabled to line input 1 at
192 kHz, measured by stepped sine and fitted by the program.

Each file is run as Python runs a script (runpy.run_path), and its variables are read back: f_hz and H, and where the
file holds a model, H_model (its response at the same frequencies, the delay T applied as exp(-j w T)) and region_hz
(the band it was fitted over, drawn as dotted lines). Open only files you saved yourself. The deviation is drawn and
printed over the region's points, where the model holds; beyond them a model may leave the data freely.

--no-delay divides the delay's factor exp(-j w T) out of the data and the model, which leaves the phase of the poles
and zeros alone; --wrap draws the phase within +-180 degrees instead of unwrapped. --save writes STEM.png (600 dpi) and
STEM.pdf; --no-show draws no window.

It needs Python 3.9 or later with NumPy and Matplotlib."""
import argparse
import runpy
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

COLOURS = ["#385C9E", "#9E403D", "#477A57", "#6B5B95", "#3F7F82", "#7D5C46", "#6F6F6F"]
DEFAULT = Path(__file__).resolve().parent / "fra_loopback_e2x2.py"


def load(path):
    """The variables a saved script leaves, as a dict (runpy runs the file)."""
    g = runpy.run_path(str(path))
    if "f_hz" not in g or "H" not in g:
        raise SystemExit(f"{path}: not a script that the FRA page saved (no f_hz and H in it)")
    return g


def unwrap_deg(h):
    """The phase of h in degrees, unwrapped over each run of points that have a value, NaN where none."""
    ph = np.full(h.shape, np.nan)
    ok = np.isfinite(h)
    start = None
    for i in range(len(h) + 1):
        if i < len(h) and ok[i]:
            start = i if start is None else start
        elif start is not None:
            ph[start:i] = np.degrees(np.unwrap(np.angle(h[start:i])))
            start = None
    return ph


def same_branch(model_deg, data_deg):
    """The model's unwrapped phase moved by whole turns onto the data's branch, at their first common point."""
    common = np.isfinite(model_deg) & np.isfinite(data_deg)
    if not common.any():
        return model_deg
    i = int(np.argmax(common))
    return model_deg - 360.0 * np.round((model_deg[i] - data_deg[i]) / 360.0)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("files", nargs="*", type=Path, default=[DEFAULT])
    ap.add_argument("--no-delay", action="store_true", help="divide the delay's factor out of the data and the model")
    ap.add_argument("--wrap", action="store_true", help="draw the phase within +-180 degrees")
    ap.add_argument("--save", metavar="STEM", help="write STEM.png and STEM.pdf")
    ap.add_argument("--no-show", action="store_true", help="draw no window")
    args = ap.parse_args()

    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"],
                         "font.size": 8, "axes.linewidth": 0.8, "xtick.direction": "in", "ytick.direction": "in",
                         "xtick.top": True, "ytick.right": True, "legend.frameon": False,
                         "savefig.bbox": "tight", "pdf.fonttype": 42, "axes.formatter.use_mathtext": True})
    fig = plt.figure(figsize=(6.4, 6.4), constrained_layout=True)
    grid = fig.add_gridspec(4, 2, width_ratios=[4.2, 2.2], height_ratios=[1.0, 1.0, 0.6, 0.6])
    ax_gain = fig.add_subplot(grid[0, 0])
    axes = [ax_gain] + [fig.add_subplot(grid[i, 0], sharex=ax_gain) for i in (1, 2, 3)]
    ax_phase, ax_dgain, ax_dphase = axes[1:]
    ax_notes = fig.add_subplot(grid[:, 1])
    ax_notes.axis("off")

    for n, path in enumerate(args.files):
        g = load(path)
        colour = COLOURS[n % len(COLOURS)]
        f, h = np.asarray(g["f_hz"], dtype=float), np.asarray(g["H"], dtype=complex)
        hm = np.asarray(g["H_model"], dtype=complex) if "H_model" in g else None
        if args.no_delay and "T" in g:
            undo = np.exp(2j * np.pi * f * float(g["T"]))  # the delay's factor exp(-j w T) divided out
            h = h * undo
            hm = hm * undo if hm is not None else None
        name = path.stem
        ok = np.isfinite(h)
        ax_gain.semilogx(f[ok], 20 * np.log10(np.abs(h[ok])), "o", markersize=2.5, color=colour,
                         label=f"{name}, data")
        data_deg = np.degrees(np.angle(h)) if args.wrap else unwrap_deg(h)
        ax_phase.semilogx(f[ok], data_deg[ok], "o", markersize=2.5, color=colour)
        line = f"{name}: {ok.sum()} points"
        if hm is None:
            print(line + "; no model in the file")
            continue
        ax_gain.semilogx(f, 20 * np.log10(np.abs(hm)), "-", linewidth=1.5, color=colour, label=f"{name}, model")
        model_deg = np.degrees(np.angle(hm)) if args.wrap else same_branch(unwrap_deg(hm), data_deg)
        ax_phase.semilogx(f, model_deg, "-", linewidth=1.5, color=colour)
        # the band the model was fitted over, where it holds; the deviation is drawn there only
        lo, hi = (float(v) for v in g.get("region_hz", (np.nan, np.nan)))
        inside = ok & (f >= lo) & (f <= hi) if np.isfinite(lo) and np.isfinite(hi) else ok
        if np.isfinite(lo) and np.isfinite(hi):
            for ax in axes:
                for edge in (lo, hi):
                    ax.axvline(edge, color=colour, linestyle=":", linewidth=0.8)
            line += f"; fitted over {lo:.4g} to {hi:.4g} Hz ({inside.sum()} points)"
        # the model's deviation from the data, in gain and in phase
        ratio = hm / h
        dev_db, dev_deg = 20 * np.log10(np.abs(ratio[inside])), np.degrees(np.angle(ratio[inside]))
        ax_dgain.semilogx(f[inside], dev_db, "-", linewidth=1.5, color=colour)
        ax_dphase.semilogx(f[inside], dev_deg, "-", linewidth=1.5, color=colour)
        line += (f"; there the model is within {np.max(np.abs(dev_db)):.3g} dB (rms "
                 f"{np.sqrt(np.mean(dev_db ** 2)):.3g}) and {np.max(np.abs(dev_deg)):.3g} deg (rms "
                 f"{np.sqrt(np.mean(dev_deg ** 2)):.3g}) of the data")
        if "K_hz" in g:
            n_p, n_z = len(g["p_hz"]), len(g["z_hz"])
            line += (f"; K_hz {float(g['K_hz']):.6g}, {n_p} pole{'' if n_p == 1 else 's'} and {n_z} "
                     f"zero{'' if n_z == 1 else 's'}, "
                     f"T {float(g['T']):.4g} s")
        print(line)

    ax_gain.set_ylabel("Gain (dB)")
    ax_phase.set_ylabel("Phase (deg)" + ("" if args.wrap else ", unwrapped"))
    ax_dgain.set_ylabel("Model / data\n(dB)")
    ax_dphase.set_ylabel("Model / data\n(deg)")
    ax_dphase.set_xlabel("Frequency (Hz)")
    for ax in axes[:3]:
        ax.tick_params(labelbottom=False)
    ax_notes.legend(*ax_gain.get_legend_handles_labels(), loc="upper left", borderaxespad=0.0)
    notes = ["Dotted lines: the band each", "model was fitted over; the", "deviation is drawn there"]
    if args.no_delay:
        notes += ["The delay T divided out of", "the data and the model"]
    ax_notes.text(0.0, 0.55, "\n".join(notes), va="top", linespacing=1.5, transform=ax_notes.transAxes)
    if args.save:
        fig.savefig(args.save + ".png", dpi=600)
        fig.savefig(args.save + ".pdf")
    if not args.no_show:
        plt.show()


if __name__ == "__main__":
    main()
