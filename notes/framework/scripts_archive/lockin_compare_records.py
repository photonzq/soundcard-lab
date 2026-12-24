"""Compares the stability of two or more lock-in records (gain_stability.md) on one figure and in one table.

Each record is the Lock-in page's history saved as CSV, read and analysed with the functions of lockin_gain_stability.py
(the same loader, the same bridge for --exclude, the same overlapping Allan deviation of NIST SP 1065 Eq. (11) and
Hadamard deviation of its Eq. (20), on the same grid of averaging times), so that the numbers agree with that script's
output for each record. The figure, framework_lockin_compare_<name>, has two panels: the Allan deviation of each
input's level, relative to its mean, and of the ratio of the two levels (left, ppm), and the Allan deviation of each
input's phase and of their difference (right, nrad); each record has its own line style. The table prints, for each
record: the levels, the straight-line drift, the Allan deviation at about 1, 10, 100 and 1000 s, the smallest one from
1 s on, the Hadamard-to-Allan ratio from 1.5 to 7 s (0.901 for flicker, 1 for white noise, gain_stability.md Eq. 9),
the phases' deviations and the correlation of the two inputs' fluctuations at about 1 s,
  c = (sigma_1^2 + sigma_2^2 - sigma_12^2) / (2 sigma_1 sigma_2),
with sigma_12 the deviation of the ratio (level) or of the difference (phase). The plots follow the plotting note
(Arial, the palette, legend and notes outside the axes, 600 dpi PNG and PDF).

Run:  python lockin_compare_records.py --record CSV "LABEL" [--exclude A:B ...] [--note "line|line"]
          --record CSV "LABEL" ... [--fig-dir DIR] [--name NAME]
      --exclude (seconds from the record's first frame, repeatable) and --note (lines for the figure's notes) belong to
      the --record before them. The figure goes to DIR (default: the notes' figures folder)."""
import math
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.ticker import LogFormatterMathtext

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lockin_gain_stability as lgs  # noqa: E402  (the loader, the bridge, the deviations and the plotting style)

STYLES = ["-", (0, (5, 2)), ":", "-."]  # one line style per record, in the order given
TAU_REPORT = (1.0, 10.0, 100.0, 1000.0)  # s, the averaging times the table reports (the grid's nearest point)


def analyse(rec):
    info, a = lgs.load(rec["path"])
    t, x1, y1, x2, y2 = (np.array(c) for c in a.T)
    for a_s, b_s in rec["exclude"]:
        lgs.bridge(t, (x1, y1, x2, y2), a_s, b_s)
    n = len(t)
    R1, R2 = np.hypot(x1, y1), np.hypot(x2, y2)
    th1, th2 = np.arctan2(y1, x1), np.arctan2(y2, x2)
    Y1, Y2 = R1 / R1.mean() - 1.0, R2 / R2.mean() - 1.0
    rho = R1 / R2
    Yr = rho / rho.mean() - 1.0
    ms = np.unique(np.round(np.logspace(0, math.log10(n // 4), 28)).astype(int))  # lockin_gain_stability.py's grid
    lev = {k: np.array([lgs.oadev(v, m) for m in ms]) for k, v in (("1", Y1), ("2", Y2), ("r", Yr))}
    had = {k: np.array([lgs.ohdev(v, m) for m in ms]) for k, v in (("1", Y1), ("2", Y2), ("r", Yr))}
    ph = {k: np.array([lgs.oadev(v, m) for m in ms]) for k, v in (("1", th1), ("2", th2), ("d", th1 - th2))}
    hours = (t - t.mean()) / 3600.0
    drift = {k: np.polyfit(hours, v, 1)[0] * 1e6 for k, v in (("1", Y1), ("2", Y2), ("r", Yr))}
    return dict(info=info, n=n, span_s=t[-1] - t[0] + lgs.TAU0, taus=ms * lgs.TAU0, lev=lev, had=had, ph=ph,
                drift=drift, dbfs={k: 20 * math.log10(R.mean() * math.sqrt(2)) for k, R in (("1", R1), ("2", R2))},
                ratio=rho.mean())


def at(res, curve, tau):
    k = int(np.argmin(np.abs(np.log(res["taus"]) - math.log(tau))))
    return curve[k], res["taus"][k]


def corr(s1, s2, s12):
    return (s1 ** 2 + s2 ** 2 - s12 ** 2) / (2.0 * s1 * s2)


def table(recs, results):
    rows = []
    rows.append(("record length (h)", [f"{r['span_s'] / 3600:.2f}" for r in results]))
    rows.append(("level 1, level 2 (dBFS)", [f"{r['dbfs']['1']:.2f}, {r['dbfs']['2']:.2f}" for r in results]))
    rows.append(("ratio R1/R2", [f"{r['ratio']:.5f}" for r in results]))
    rows.append(("drift 1, 2, ratio (ppm/h)", [f"{r['drift']['1']:+.1f}, {r['drift']['2']:+.1f}, {r['drift']['r']:+.1f}"
                                               for r in results]))
    for tau in TAU_REPORT:
        vals = []
        for r in results:
            v = [at(r, r["lev"][k], tau) for k in ("1", "2", "r")]
            vals.append(f"{v[0][0] * 1e6:.3f}, {v[1][0] * 1e6:.3f}, {v[2][0] * 1e6:.3f} (tau {v[0][1]:.1f} s)")
        rows.append((f"ADEV level 1, 2, ratio at ~{tau:g} s (ppm)", vals))
    vals = []
    for r in results:
        sel = r["taus"] >= 1.0
        out = []
        for k in ("1", "2", "r"):
            c = r["lev"][k][sel]
            j = int(np.argmin(c))
            out.append(f"{c[j] * 1e6:.2f} at {r['taus'][sel][j]:.1f} s")
        vals.append("; ".join(out))
    rows.append(("smallest ADEV from 1 s, level 1; 2; ratio (ppm)", vals))
    vals = []
    for r in results:
        sel = (r["taus"] >= 1.5) & (r["taus"] <= 7.0)
        vals.append(", ".join(f"{np.median(r['had'][k][sel] / r['lev'][k][sel]):.3f}" for k in ("1", "2", "r")))
    rows.append(("HDEV/ADEV 1.5 to 7 s, level 1, 2, ratio", vals))
    for tau in (1.0, 10.0):
        vals = []
        for r in results:
            v = [at(r, r["ph"][k], tau) for k in ("1", "2", "d")]
            vals.append(f"{v[0][0] * 1e9:.1f}, {v[1][0] * 1e9:.1f}, {v[2][0] * 1e9:.1f} (tau {v[0][1]:.1f} s)")
        rows.append((f"ADEV phase 1, 2, 1 - 2 at ~{tau:g} s (nrad)", vals))
    vals = []
    for r in results:
        l1, tl = at(r, r["lev"]["1"], 1.0)
        l2, _ = at(r, r["lev"]["2"], 1.0)
        lr, _ = at(r, r["lev"]["r"], 1.0)
        p1, _ = at(r, r["ph"]["1"], 1.0)
        p2, _ = at(r, r["ph"]["2"], 1.0)
        pd, _ = at(r, r["ph"]["d"], 1.0)
        vals.append(f"level {corr(l1, l2, lr):+.2f}, phase {corr(p1, p2, pd):+.2f} (tau {tl:.1f} s)")
    rows.append(("correlation c of the inputs at ~1 s", vals))
    w0 = max(len(k) for k, _ in rows)
    print("Comparison: " + " | ".join(f"[{i + 1}] {rec['label']}" for i, rec in enumerate(recs)))
    for k, vals in rows:
        print(f"  {k:<{w0}} | " + " | ".join(f"[{i + 1}] {v}" for i, v in enumerate(vals)))


def figure(recs, results, fig_dir, name):
    lgs.configure_plot_style()
    C = lgs.COLORS
    colors = {"1": C["primary"], "2": C["warm_accent"], "r": C["cool_accent"], "d": C["cool_accent"]}
    w, h, panel = 3.4, 3.0, 2.4
    fig = plt.figure(figsize=(2 * w + panel, h), constrained_layout=True)
    gs = fig.add_gridspec(1, 3, width_ratios=[w, w, panel])
    axl, axp = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])
    nax = fig.add_subplot(gs[0, 2])
    nax.axis("off")
    for i, r in enumerate(results):
        ls = STYLES[i % len(STYLES)]
        mk = "o" if i == 0 else None
        for k in ("1", "2", "r"):
            axl.plot(r["taus"], r["lev"][k] * 1e6, ls=ls, color=colors[k], lw=1.5, marker=mk, ms=2.5)
        for k in ("1", "2", "d"):
            axp.plot(r["taus"], r["ph"][k] * 1e9, ls=ls, color=colors[k], lw=1.5, marker=mk, ms=2.5)
    for ax, lab in ((axl, r"Allan deviation of the level, $\sigma_y(\tau)$ (ppm)"),
                    (axp, r"Allan deviation of the phase (nrad)")):
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.xaxis.set_major_formatter(LogFormatterMathtext())
        ax.yaxis.set_major_formatter(LogFormatterMathtext())
        ax.set_xlim(0.08, max(r["taus"][-1] for r in results) * 1.3)
        ax.axvspan(0.08, 1.0, color=C["highlight"], alpha=lgs.HIGHLIGHT_ALPHA, linewidth=0, zorder=0)
        ax.set_xlabel(r"Averaging time, $\tau$ (s)")
        ax.set_ylabel(lab)
    handles = [Line2D([], [], color=colors["1"], lw=1.5), Line2D([], [], color=colors["2"], lw=1.5),
               Line2D([], [], color=colors["r"], lw=1.5)]
    labels = ["Input 1", "Input 2", "Ratio (level), difference (phase)"]
    for i, rec in enumerate(recs):
        handles.append(Line2D([], [], color=C["neutral"], lw=1.5, ls=STYLES[i % len(STYLES)],
                              marker="o" if i == 0 else None, ms=2.5))
        labels.append(rec["label"])
    handles.append(plt.Rectangle((0, 0), 1, 1, color=C["highlight"], alpha=lgs.HIGHLIGHT_ALPHA, linewidth=0))
    labels.append("Shaped by the lock-in's filter")
    leg = nax.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, borderpad=0.0)
    lines = []
    for rec in recs:
        lines += rec["note"]
    if lines:
        nax.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                     ha="left", va="top", linespacing=1.5)
    fig_dir.mkdir(parents=True, exist_ok=True)
    stem = f"framework_lockin_compare_{name}"
    fig.savefig(fig_dir / f"{stem}.png", dpi=600)
    fig.savefig(fig_dir / f"{stem}.pdf")
    plt.close(fig)
    print(f"  wrote {fig_dir / stem}.png and .pdf")


def main():
    args = sys.argv[1:]
    recs, fig_dir, name = [], lgs.FIG, "records"
    k = 0
    while k < len(args):
        a = args[k]
        if a == "--record":
            recs.append(dict(path=Path(args[k + 1]), label=args[k + 2], exclude=[], note=[]))
            k += 3
        elif a == "--exclude":
            a_s, b_s = (float(v) for v in args[k + 1].split(":"))
            recs[-1]["exclude"].append((min(a_s, b_s), max(a_s, b_s)))
            k += 2
        elif a == "--note":
            recs[-1]["note"] += args[k + 1].split("|")
            k += 2
        elif a == "--fig-dir":
            fig_dir = Path(args[k + 1])
            k += 2
        elif a == "--name":
            name = args[k + 1]
            k += 2
        else:
            raise SystemExit(f"unknown argument {a!r}; see the docstring")
    if len(recs) < 2:
        raise SystemExit("give at least two --record CSV LABEL")
    results = []
    for i, rec in enumerate(recs):
        print(f"[{i + 1}] {rec['label']}: {rec['path'].name}" + (
            "; bridged " + ", ".join(f"{a:g} to {b:g} s" for a, b in rec["exclude"]) if rec["exclude"] else ""))
        results.append(analyse(rec))
    table(recs, results)
    figure(recs, results, fig_dir, name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
