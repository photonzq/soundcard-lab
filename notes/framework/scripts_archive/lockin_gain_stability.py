"""Gain and phase stability of a sound-card loopback, measured with the program's lock-in (gain_stability.md).

The input is the Lock-in page's history saved as CSV: X and Y of demodulators 1 and 2 at 10 Sa/s, one tone at the
reference frequency reaching input 1 and input 2, the low-pass filter four sections of tau = 0.1 s. The script prints
every number of gain_stability.md and its Table 1, runs plain checks of its Allan and Hadamard deviation code on
synthetic data, and writes five figures, framework_lockin_stab_<kind>_<suffix>:
  record: the whole record, each input's level and the ratio of the two relative to their means (Figure 1)
  minute: one minute with a straight-line baseline removed from each trace: the level of each input and the phase of
      both, on one scale (Figure 2)
  adev: the overlapping Allan deviation of the level (each input, their ratio, and each with its linear drift
      removed) and of the phase (Figure 3)
  phase: the phase of each input and their difference over the whole record, with the search for lasting steps
      (Figure 4)
  line: the slow periodic lines of the phase: the spectra, and the two lines' frequencies in blocks of 1200 s, the
      lower line taken from 7.5 to 10 mHz and the upper one from 10 to 20 mHz (Figure 5)
The Allan deviation follows NIST SP 1065 (Riley 2008), Eq. (11), and the Hadamard deviation its Eq. (20), with the
level samples in the place of fractional frequency; the error bars use the flicker-noise degrees of freedom of its
Table 5 at 68 % confidence. The plots follow the plotting note (Arial, the palette, notes outside the axes, 600 dpi PNG
and PDF).

The lasting steps of the phase are sized against the step a slip of the output against the input by two USB packets
would make (framework_plan.md, Eqs. 258 and 259: 48 frames at 192 kHz, -90 degrees at 1 kHz).
Run:  python lockin_gain_stability.py [path to the CSV [figure-name suffix [setup note]]] [--labels "A|B"]
          [--minute-figure N] [--fig-dir DIR] [--exclude A:B ...]
      The columns time_s, X1, Y1, X2 and Y2 are taken by name, so records with the volt columns read the same; the
      clock times come from the info's time_zero when the record has one, else from the file's name. --fig-dir writes
      the figures to DIR instead of the notes' figures folder. --exclude A:B (seconds from the record's first frame,
      repeatable) bridges a short disturbance by a straight line in X and Y of both demodulators before any analysis, so
      that the deviations and spectra describe the record without it; the output names each span bridged.
      With no arguments it analyses the record of gain_stability.md, ../research_records/lockin_stability/local/
      lockin_stream-20261215-214810.csv (one balanced line output of a Topping E2x2, one leg to the line input 1, the
      other to the microphone input 2), with the suffix e2x2_balanced. That record (23.6 MB) is kept outside the
      repository: the local/ folder is in .gitignore, and the file has to be placed there, or its path given, to run
      the script again. The record's length is taken from the data;
      the suffix keeps another record's figures from overwriting these. The setup note, lines separated by "|", is
      printed in the figures; --labels names the two inputs (default "Input 1|Input 2"); --minute-figure gives the
      number of the figure that draws this record's minute, which the record figure's notes name (default 2).
      framework_plan.md, Section 67, draws the phase of the record at 192 kHz (its Figure 165) from
      lockin_stream-20261213-175153.csv e2x2_192k "Topping E2x2 at 192 kHz, exclusive|1 kHz from the program's pages".
"""
import json
import math
import os
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import LogFormatterMathtext, NullFormatter
from scipy.stats import chi2

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
DEFAULT_CSV = HERE.parent / "research_records" / "lockin_stability" / "local" / "lockin_stream-20261215-214810.csv"
DEFAULT_SUFFIX = "e2x2_balanced"
DEFAULT_SETUP = ["Topping E2x2, 192 kHz,", "one balanced line output:", "one leg to input 1 (line, INST off),",
                 "the other to input 2 (microphone, XLR)"]
DEFAULT_LABELS = ["Input 1 (line)", "Input 2 (microphone)"]

# ---- plotting style (python_plotting_guide_to_AI.md) -----------------------------------------------------------------
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "teal_accent": "#3F7F82", "brown_accent": "#7D5C46", "grey_accent": "#6F6F6F",
          "highlight": "#EED671", "annotation": "#767676", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF"}
HIGHLIGHT_ALPHA = 0.24
LW = 1.5
DASH = (0, (5, 2))
C1, C2, CR = COLORS["primary"], COLORS["warm_accent"], COLORS["cool_accent"]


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
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})


def add_notes(notes_ax, handles, labels, lines, side="right", ncol=1):
    """The whole legend at the notes panel's top-left corner, the notes under it (right panel) or beside it (bottom)."""
    style = dict(ha="left", va="top", linespacing=1.5)
    leg = notes_ax.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                          borderpad=0.0, ncol=ncol)
    if not lines:
        return leg
    offset, anchor = ((0, -10), (0.0, 0.0)) if side == "right" else ((14, 0), (1.0, 1.0))
    return notes_ax.annotate("\n".join(lines), xy=anchor, xycoords=leg, xytext=offset, textcoords="offset points",
                             **style)


def fmt_scientific(val, precision=1):
    """A number as $a \\times 10^{b}$ (the plotting note's notation)."""
    exponent = int(np.floor(np.log10(abs(val)))) if val != 0 else 0
    coeff = val / (10 ** exponent)
    return rf"${coeff:.{precision}f} \times 10^{{{exponent}}}$"


SUFFIX = ""


def export(fig, stem):
    stem = stem + (f"_{SUFFIX}" if SUFFIX else "")
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{stem}.png", dpi=600)
    fig.savefig(FIG / f"{stem}.pdf")
    plt.close(fig)
    where = "figures/" if FIG == HERE.parent / "figures" else str(FIG) + os.sep  # the folder --fig-dir names
    print(f"  wrote {where}{stem}.png and .pdf")


# ---- checks ----------------------------------------------------------------------------------------------------------
FAILED = []


def check(name, value, reference, tolerance):
    err = abs(value - reference) / abs(reference) if reference != 0 else abs(value)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.2e}, "
          f"tolerance {tolerance:.0e}")


# ---- the statistics --------------------------------------------------------------------------------------------------
TAU0 = 0.1  # s, the lock-in stream's frame interval at 10 Sa/s


def integrate(y):
    """The 'phase' of SP 1065: the running sum of the samples times tau0, N = M + 1 values."""
    return np.concatenate([[0.0], np.cumsum(y)]) * TAU0


def oadev(y, m):
    """Overlapping Allan deviation at tau = m tau0, SP 1065 Eq. (11)."""
    x = integrate(y)
    n = len(x)
    d = x[2 * m:] - 2 * x[m:n - m] + x[:n - 2 * m]
    return math.sqrt(np.sum(d * d) / (2.0 * (n - 2 * m) * (m * TAU0) ** 2))


def ohdev(y, m):
    """Overlapping Hadamard deviation at tau = m tau0 (third differences of the phase; SP 1065, Section 5.2.9,
    Eq. (20), p. 21): insensitive to a linear drift of y."""
    x = integrate(y)
    n = len(x)
    d = x[3 * m:] - 3 * x[2 * m:n - m] + 3 * x[m:n - 2 * m] - x[:n - 3 * m]
    return math.sqrt(np.sum(d * d) / (6.0 * (n - 3 * m) * (m * TAU0) ** 2))


def edf_flicker(n_phase, m):
    """Degrees of freedom of the overlapping Allan variance for flicker noise, SP 1065 Table 5 (N phase points)."""
    if m == 1:
        return 2.0 * (n_phase - 2) ** 2 / (2.3 * n_phase - 4.9)
    return 5.0 * n_phase ** 2 / (4.0 * m * (n_phase + 3 * m))


def interval68(sigma, n_phase, m):
    """The 68 % confidence interval of a deviation from its chi-square distribution, SP 1065 Eq. (12)."""
    df = edf_flicker(n_phase, m)
    lo = sigma * math.sqrt(df / chi2.ppf(0.841, df))
    hi = sigma * math.sqrt(df / chi2.ppf(0.159, df))
    return lo, hi


def movmed(v, w):
    h = w // 2
    return np.array([np.median(v[max(0, i - h):i + h + 1]) for i in range(len(v))])


def robust_sigma(v):
    return 1.4826 * float(np.median(np.abs(v - np.median(v))))


def detrend(t, v):
    c = np.polyfit(t - t.mean(), v, 1)
    return v - np.polyval(c, t - t.mean()), c[0]


def load(path):
    """The record's info and the columns time_s, X1, Y1, X2 and Y2, taken by name from the header row, so that records
    with more columns read the same (the volt columns X1_V to Y2_V that a record made with a calibration carries)."""
    info, names, n_head = None, None, 0
    with open(path, encoding="utf-8") as f:
        for n_head, line in enumerate(f, 1):
            if line.startswith("# info:"):
                info = json.loads(line[len("# info:"):])
            elif not line.startswith("#"):
                names = [c.strip() for c in line.strip().split(",")]
                break
    if info is None or names is None:
        raise SystemExit(f"{path}: no '# info:' line or no header row; is it the Lock-in page's history CSV?")
    want = ["time_s", "X1", "Y1", "X2", "Y2"]
    missing = [c for c in want if c not in names]
    if missing:
        raise SystemExit(f"{path}: the header row {names} has no column {missing}")
    data = np.loadtxt(path, delimiter=",", comments="#", skiprows=n_head, usecols=[names.index(c) for c in want])
    return info, data


def bridge(t, cols, a_s, b_s):
    """Replaces the frames from a_s to b_s seconds of the record (from its first frame) in each array of cols by a
    straight line between the frames just outside the span (--exclude); returns the first and last index replaced."""
    n = len(t)
    k0 = int(np.searchsorted(t - t[0], a_s))
    k1 = int(np.searchsorted(t - t[0], b_s, side="right")) - 1
    if not 0 < k0 <= k1 < n - 1:
        raise SystemExit(f"--exclude {a_s:g}:{b_s:g} lies outside the record (0 to {t[-1] - t[0]:.1f} s)")
    for v in cols:
        v[k0:k1 + 1] = np.interp(t[k0:k1 + 1], [t[k0 - 1], t[k1 + 1]], [v[k0 - 1], v[k1 + 1]])
    return k0, k1


def main():
    global SUFFIX, FIG
    args = sys.argv[1:]
    # the folder for the figures (default: the notes' figures folder), so that a record can be looked at before its
    # figures go into a note
    if "--fig-dir" in args:
        k = args.index("--fig-dir")
        FIG = Path(args[k + 1])
        del args[k:k + 2]
    excludes = []  # spans of the record (s from its first frame) to bridge, --exclude A:B
    while "--exclude" in args:
        k = args.index("--exclude")
        a_s, b_s = (float(v) for v in args[k + 1].split(":"))
        excludes.append((min(a_s, b_s), max(a_s, b_s)))
        del args[k:k + 2]
    # the number of the figure that draws this record's minute, named in the record figure's notes (Figure 2 of
    # gain_stability.md for its record); the names of the two inputs in the figures
    minute_figure = "2"
    if "--minute-figure" in args:
        k = args.index("--minute-figure")
        minute_figure = args[k + 1]
        del args[k:k + 2]
    labels = None
    if "--labels" in args:
        k = args.index("--labels")
        labels = args[k + 1].split("|")
        del args[k:k + 2]
    if len(args) == 0:  # the record of gain_stability.md
        csv, SUFFIX, setup = DEFAULT_CSV, DEFAULT_SUFFIX, DEFAULT_SETUP
        labels = labels or DEFAULT_LABELS
    else:
        csv = Path(args[0])
        SUFFIX = args[1] if len(args) > 1 else ""
        setup = args[2].split("|") if len(args) > 2 else []
    lab1, lab2 = labels or ["Input 1", "Input 2"]
    configure_plot_style()
    print("Plain checks of the deviation code on synthetic data")
    rng = np.random.default_rng(20261212)
    w = rng.normal(0.0, 1e-6, 6000)
    for m in (1, 10, 100):  # white noise: sigma0 / sqrt(m); the error allowed is about 3 standard errors
        check(f"white noise, ADEV at m = {m} against 1e-6/sqrt(m)", oadev(w, m), 1e-6 / math.sqrt(m),
              3.0 * math.sqrt(1.0 / (2 * (6000 / m - 1))) + 0.02)
    lin = 2e-7 * np.arange(6000) * TAU0
    check("linear drift D = 2e-7 per s, ADEV at tau = 1 s against D tau / sqrt(2)", oadev(lin, 10),
          2e-7 * 1.0 / math.sqrt(2.0), 1e-9)
    check("linear drift, Hadamard deviation at tau = 1 s (absolute)", ohdev(lin, 10), 0.0, 1e-15)
    # Eq. (7) of gain_stability.md: for white noise the Hadamard deviation equals the Allan deviation, sigma0/sqrt(m)
    for m in (1, 10, 100):
        check(f"white noise, HDEV at m = {m} against 1e-6/sqrt(m)", ohdev(w, m), 1e-6 / math.sqrt(m),
              3.0 * math.sqrt(1.0 / (2 * (6000 / m - 1))) + 0.02)
    # a quadratic drift y = C t^2: the second difference of neighbouring means is 2 C tau^2, so HDEV = 2 |C| tau^2 / sqrt(6)
    quad_c = 1e-9
    qd = quad_c * (np.arange(6000) * TAU0) ** 2
    check("quadratic drift C = 1e-9 per s^2, HDEV at tau = 1 s against 2 C tau^2 / sqrt(6)", ohdev(qd, 10),
          2 * quad_c * 1.0 / math.sqrt(6.0), 1e-6)
    # Eq. (9): flicker S_a = h/f gives the Allan variance 2 h int sin^4 x / x^3 dx = 2 ln 2 h and the Hadamard variance
    # (16/6) h int sin^6 x / x^3 dx = (8 ln 2 - 3 ln 3) h / 2; the integrals numerically, in pieces of pi to 2000 pi,
    # with the tail mean(sin^n) / (2 X^2)
    from scipy.integrate import quad

    def int_sin_n_xq(p, q):
        tot = sum(quad(lambda x: math.sin(x) ** p / x ** q if x > 0 else 0.0, k * math.pi, (k + 1) * math.pi)[0]
                  for k in range(2000))
        mean_p = {4: 3.0 / 8.0, 6: 5.0 / 16.0}[p]
        return tot + mean_p / ((q - 1) * (2000 * math.pi) ** (q - 1))
    i4, i6 = int_sin_n_xq(4, 3), int_sin_n_xq(6, 3)
    check("int sin^4 x / x^3 dx against ln 2", i4, math.log(2.0), 1e-6)
    check("int sin^6 x / x^3 dx against (24 ln 2 - 9 ln 3) / 16", i6, (24 * math.log(2.0) - 9 * math.log(3.0)) / 16,
          1e-6)
    print(f"  flicker: HDEV / ADEV = sqrt((8 ln 2 - 3 ln 3) / (4 ln 2)) = "
          f"{math.sqrt((8 * math.log(2.0) - 3 * math.log(3.0)) / (4 * math.log(2.0))):.4f}")
    # a random walk of the level, S_a = h_-2 / f^2: Allan 2 pi tau h int sin^4 x / x^4 dx, Hadamard (16/6) pi tau h
    # int sin^6 x / x^4 dx, with the integrals pi / 3 and pi / 8, so HDEV / ADEV = 1 / sqrt(2)
    r4, r6 = int_sin_n_xq(4, 4), int_sin_n_xq(6, 4)
    check("int sin^4 x / x^4 dx against pi / 3", r4, math.pi / 3, 1e-6)
    check("int sin^6 x / x^4 dx against pi / 8", r6, math.pi / 8, 1e-6)
    print(f"  random walk: HDEV / ADEV = sqrt((16/6) (pi/8) / (2 pi/3)) = "
          f"{math.sqrt((16 / 6) * (math.pi / 8) / (2 * math.pi / 3)):.4f}")

    if not csv.exists():
        print(f"\nThe record {csv} is not here. The note's record is kept outside the repository: place "
              f"{DEFAULT_CSV.name} in {DEFAULT_CSV.parent}, or give the path of a lock-in CSV as the first argument.")
        return 2
    info, a = load(csv)
    t, x1, y1, x2, y2 = a.T
    n = len(t)
    print(f"\nThe record: {csv.name}")
    print(f"  {n} frames at {info['sample_rate']} Sa/s, t = {t[0]:.1f} to {t[-1]:.1f} s of the lock-in stream "
          f"({(t[-1] - t[0] + TAU0):.0f} s); steps {np.unique(np.round(np.diff(t), 6))} s")
    # --exclude A:B (seconds of the record, from its first frame; repeatable): a short disturbance that would
    # otherwise dominate the deviations and the spectra is bridged, X and Y of both demodulators replaced by a straight
    # line between the frames just outside the span; every later number then describes the record without it
    for a_s, b_s in excludes:
        k0, k1 = bridge(t, (x1, y1, x2, y2), a_s, b_s)
        print(f"  --exclude: {t[k0] - t[0]:.1f} to {t[k1] - t[0]:.1f} s of the record ({k1 - k0 + 1} frames, "
              f"{100 * (k1 - k0 + 1) / n:.4f} % of the record; stream {t[k0]:.1f} to {t[k1]:.1f} s) bridged by a "
              f"straight line")
    for k, d in info["demodulators"].items():
        print(f"  demodulator {k}: reference {d['ref_hz']} Hz, tau {d['tau']} s, {d['poles']} poles, "
              f"ENBW {d['enbw']:.4f} Hz")
    # A record written since the absolute time came into every CSV gives the stream's time zero in its info (ISO 8601
    # with the offset of the computer's clock); a stream time s is then the clock time  time_zero + s. An older record
    # has only its file's name, which carries the time it was saved; if that is just after the last frame, a stream
    # time s is the clock time  saved - (last frame - s).
    import datetime as _dt
    clock = None
    stamp = csv.stem.split("-")[-2:] if csv.stem.count("-") >= 2 else None
    if info.get("time_zero"):
        zero = _dt.datetime.fromisoformat(info["time_zero"])

        def clock(s):
            return (zero + _dt.timedelta(seconds=float(s))).strftime("%Y-%m-%d %H:%M:%S")
        print(f"  the info gives the stream's time zero, {info['time_zero']}: the record runs from {clock(t[0])} to "
              f"{clock(t[-1])}" + (f"; written {info['written']}" if info.get("written") else ""))
    elif stamp and all(p.isdigit() for p in stamp) and len(stamp[1]) == 6:
        saved = _dt.datetime.strptime("".join(stamp), "%Y%m%d%H%M%S")

        def clock(s):
            return (saved - _dt.timedelta(seconds=float(t[-1] - s))).strftime("%H:%M:%S")
        print(f"  the file's name says it was saved at {saved:%H:%M:%S}; if that is just after the last frame, the "
              f"lock-in stream started at {clock(0.0)} and the record runs from {clock(t[0])} to {clock(t[-1])}")
    tau_f = info["demodulators"]["1"]["tau"]
    enbw_eq27 = math.gamma(4 - 0.5) / (4 * math.sqrt(math.pi) * math.gamma(4) * tau_f)
    print(f"  Eq. (27) of the plan for four sections: ENBW {enbw_eq27:.4f} Hz; the recorded one is "
          f"{100 * (info['demodulators']['1']['enbw'] / enbw_eq27 - 1):+.1f} % (the bank's two means, Section 26)")
    # the filter's own response, four first-order sections of time constant tau_f (without the means)
    tt = np.arange(0.0, 3.0, 1e-4)
    h = tt ** 3 * np.exp(-tt / tau_f) / (6 * tau_f ** 4)
    above = tt[h >= h.max() / 2]
    step = np.cumsum(h) * 1e-4
    print(f"  impulse response: peak at {tt[np.argmax(h)]:.3f} s, width at half height {above[-1] - above[0]:.3f} s; "
          f"step response 10 to 90 % in {tt[np.searchsorted(step, 0.9)] - tt[np.searchsorted(step, 0.1)]:.3f} s, "
          f"99 % at {tt[np.searchsorted(step, 0.99)]:.3f} s")
    print(f"  Eq. (4) of gain_stability.md: peak of the four sections' impulse response 4.5 e^-3 / tau = "
          f"{4.5 * math.exp(-3) / tau_f:.3f} per s (numerically {h.max():.3f})")
    # with the bank's two means: each a mean over the 0.1 s before an output, in cascade
    box = np.ones(int(round(TAU0 / 1e-4)))
    box /= box.sum()
    hk = np.convolve(np.convolve(h, box)[:len(tt)], box)[:len(tt)]
    for dur in (0.0, 0.1, 0.3, 0.5, 1.0):
        r = hk if dur == 0 else np.convolve(hk, np.ones(int(round(dur / 1e-4))))[:len(tt)] * 1e-4 / dur
        ab = tt[r >= r.max() / 2]
        print(f"  a pulse of {dur:.1f} s and unit area through the sections and the two means: peak {r.max():.3f} per s, "
              f"width at half height {ab[-1] - ab[0]:.3f} s")

    R = {1: np.hypot(x1, y1), 2: np.hypot(x2, y2)}
    TH = {1: np.arctan2(y1, x1), 2: np.arctan2(y2, x2)}
    Y = {c: R[c] / R[c].mean() - 1.0 for c in (1, 2)}
    rho = R[1] / R[2]
    Yr = rho / rho.mean() - 1.0
    Yc = (Y[1] + Y[2]) / 2.0
    print("\nLevels")
    for c, (xx, yy) in ((1, (x1, y1)), (2, (x2, y2))):
        ulp = float(np.spacing(np.float32(xx.mean())))
        print(f"  input {c}: R = {R[c].mean():.6f} FS rms = {20 * math.log10(R[c].mean() * math.sqrt(2)):.2f} dBFS "
              f"(sine peak {R[c].mean() * math.sqrt(2):.4f} FS); R - X at most {np.max(R[c] - xx):.2e} FS; "
              f"theta mean {TH[c].mean() * 1e6:+.3f} urad")
        print(f"     float32 step at X: {ulp:.3e} FS = {ulp / R[c].mean() * 1e9:.1f} ppb of the level; "
              f"its quantisation noise step/sqrt(12) = {ulp / math.sqrt(12) / R[c].mean() * 1e9:.1f} ppb; "
              f"X bit-exact float32: {bool(np.all(np.float32(xx) == xx))}")
    print(f"  ratio R1/R2 = {rho.mean():.6f} ({20 * math.log10(rho.mean()):+.4f} dB)")

    print("\nDrift (straight-line fit over the record)")
    drift = {}
    for name, v in (("input 1", Y[1]), ("input 2", Y[2]), ("common mode", Yc), ("ratio", Yr)):
        _, b = detrend(t, v)
        drift[name] = b
        first = np.polyfit(t[:1000], v[:1000], 1)[0]
        last = np.polyfit(t[-1000:], v[-1000:], 1)[0]
        print(f"  {name}: {b * 3600e6:+.1f} ppm/h ({b * 1e6:+.4f} ppm/s); first 100 s {first * 3600e6:+.0f}, last "
              f"100 s {last * 3600e6:+.0f} ppm/h; peak to peak {np.ptp(v) * 1e6:.1f} ppm")
    print(f"  the ratio keeps {abs(drift['ratio'] / drift['common mode']) * 100:.1f} % of the common drift")
    # the drift in blocks of 600 s: how the slope of each level, of the ratio and of each phase changes over the record
    tr0 = t - t[0]
    print("  in blocks of 600 s: slopes of level 1, level 2, ratio (ppm/h) and of phase 1, phase 2 (nrad/min); the "
          "block's means of level 1, level 2, ratio (ppm from the record's mean) and of phase 1, phase 2 (urad)")
    block_means = []
    for k in range(int(tr0[-1] // 600) + 1):
        s = (tr0 >= 600 * k) & (tr0 < 600 * (k + 1))
        if s.sum() < 1000:
            continue
        b = [np.polyfit(tr0[s], v[s], 1)[0] for v in (Y[1], Y[2], Yr, TH[1], TH[2])]
        mn = [float(v[s].mean()) for v in (Y[1], Y[2], Yr, TH[1], TH[2])]
        block_means.append(mn)
        print(f"    {600 * k:5d} to {600 * (k + 1):5d} s of the record: {b[0] * 3600e6:+6.0f} {b[1] * 3600e6:+6.0f} "
              f"{b[2] * 3600e6:+6.0f} ppm/h; {b[3] * 60e9:+6.1f} {b[4] * 60e9:+6.1f} nrad/min; means "
              f"{mn[0] * 1e6:+6.1f} {mn[1] * 1e6:+6.1f} {mn[2] * 1e6:+6.1f} ppm; {mn[3] * 1e6:+5.2f} {mn[4] * 1e6:+5.2f} urad")
    # how the phase follows the level over the record: a straight line through the 600 s block means, phase against
    # level (nrad per ppm), its correlation, and the delay per ppm at the reference (Eq. 13 of gain_stability.md)
    bm = np.array(block_means)
    for c, (iy, ith) in ((1, (0, 3)), (2, (1, 4))):
        if len(bm) >= 3:
            kap = np.polyfit(bm[:, iy] * 1e6, bm[:, ith] * 1e9, 1)[0]
            r = np.corrcoef(bm[:, iy], bm[:, ith])[0, 1]
            print(f"  input {c}: phase against level over the block means: {kap:+.1f} nrad per ppm (correlation "
                  f"{r:+.3f}), {kap / (2 * math.pi * 1000.0) * 1e3:+.2f} ps of delay per ppm at 1 kHz")
    # phase 2 against phase 1 over the block means: a delay common to both paths turns both phases by the same angle
    # (slope 1); a signal in quadrature of the same size in FS on both inputs changes Y = theta R by the same amount,
    # so that the phases change in the ratio R1 / R2 (Eq. 14 of gain_stability.md)
    if len(bm) >= 3:
        sl12 = np.polyfit(bm[:, 3], bm[:, 4], 1)[0]
        r12 = np.corrcoef(bm[:, 3], bm[:, 4])[0, 1]
        dy1 = (bm[:, 3].max() - bm[:, 3].min()) * R[1].mean()
        print(f"  phase 2 against phase 1 over the block means: slope {sl12:.3f} (correlation {r12:+.4f}); a common "
              f"delay gives 1, an equal quadrature signal in FS gives R1 / R2 = {R[1].mean() / R[2].mean():.3f}; "
              f"the block means of Y1 = theta1 R1 span {dy1:.2e} FS")
    for c in (1, 2):
        b = np.polyfit(t, TH[c], 1)[0]
        print(f"  phase {c}: {b * 60e9:+.1f} nrad/min = {b * 60e9 / (2 * math.pi * 1000.0) * 1e3:+.2f} ps/min at 1 kHz; "
              f"std {TH[c].std() * 1e9:.1f} nrad, peak to peak {np.ptp(TH[c]) * 1e9:.0f} nrad")
    print(f"  correlation of the two phases: {np.corrcoef(TH[1], TH[2])[0, 1]:.2f}; drift of their difference "
          f"{np.polyfit(t, TH[1] - TH[2], 1)[0] * 60e9:+.1f} nrad/min")
    # lasting steps: the mean of the 2 s after each frame (from 0.5 s on) minus that of the 2 s before it (to 0.5 s
    # before), less the drift over that spacing; a step is a local extreme beyond 5 robust standard deviations
    for c in (1, 2):
        wn, gd = 20, 5
        dstep = np.full(n, np.nan)
        for i in range(wn + gd, n - wn - gd):
            dstep[i] = Y[c][i + gd:i + gd + wn].mean() - Y[c][i - gd - wn:i - gd].mean()
        dstep -= drift[f"input {c}"] * (wn + 2 * gd) * TAU0
        ok_ = np.isfinite(dstep)
        sd = robust_sigma(dstep[ok_])
        steps = [i for i in range(n) if ok_[i] and abs(dstep[i]) > 5 * sd and
                 abs(dstep[i]) >= np.nanmax(np.abs(dstep[max(0, i - 15):i + 16]))]
        print(f"  input {c}: lasting steps beyond 5 robust standard deviations ({5 * sd * 1e6:.1f} ppm): " +
              (", ".join(f"{dstep[i] * 1e6:+.1f} ppm at {t[i] - t[0]:.1f} s of the record" for i in steps) or "none"))

    # The same search on the phase. A slip of the output against the input by N frames turns the phase at the
    # reference frequency f by -360 f N / f_s degrees (Eq. 258 of the plan); two USB packets of 125 us are
    # N = 2 f_s 125 us frames (Eq. 259): 48 frames and -90 degrees at 1 kHz for f_s = 192 kHz.
    f_ref = info["demodulators"]["1"]["ref_hz"]
    fs_idx = float(info.get("index_rate", 0) or 0)
    n_slip = 2 * fs_idx * 125e-6
    slip = -2 * math.pi * f_ref * n_slip / fs_idx if fs_idx else float("nan")  # rad
    print(f"\nPhase steps: a slip of two USB packets ({n_slip:.0f} frames at {fs_idx:.0f} Hz) would step the phase at "
          f"{f_ref:g} Hz by {math.degrees(slip):+.1f} degrees = {slip:+.4f} rad")
    phase_steps = {}
    for key, v in (("phase 1", TH[1]), ("phase 2", TH[2]), ("phase 1 - 2", TH[1] - TH[2])):
        wn, gd = 20, 5
        b = np.polyfit(t, v, 1)[0]
        dstep = np.full(n, np.nan)
        for i in range(wn + gd, n - wn - gd):
            dstep[i] = v[i + gd:i + gd + wn].mean() - v[i - gd - wn:i - gd].mean()
        dstep -= b * (wn + 2 * gd) * TAU0
        ok_ = np.isfinite(dstep)
        sd = robust_sigma(dstep[ok_])
        steps = [i for i in range(n) if ok_[i] and abs(dstep[i]) > 5 * sd and
                 abs(dstep[i]) >= np.nanmax(np.abs(dstep[max(0, i - 15):i + 16]))]
        phase_steps[key] = [(float(t[i]), float(dstep[i])) for i in steps]
        big = float(np.nanmax(np.abs(dstep)))
        print(f"  {key}: lasting steps beyond 5 robust standard deviations ({5 * sd * 1e9:.0f} nrad): " +
              (", ".join(f"{dstep[i] * 1e9:+.0f} nrad at {t[i] - t[0]:.1f} s of the record" for i in steps) or "none") +
              f"; largest step {big * 1e9:.0f} nrad = {big / abs(slip):.2e} of the two-packet step; the phase spans "
              f"{v.min() * 1e6:+.2f} to {v.max() * 1e6:+.2f} urad")

    print("\nShort term: residual from a moving median of 21 frames (2 s)")
    res = {c: Y[c] - movmed(Y[c], 21) for c in (1, 2)}
    rth = {c: TH[c] - movmed(TH[c], 21) for c in (1, 2)}
    events = {}
    for c in (1, 2):
        s = robust_sigma(res[c])
        kurt = float(np.mean(res[c] ** 4) / np.var(res[c]) ** 2)
        counts = {k: int(np.sum(np.abs(res[c]) > k * s)) for k in (4, 6)}
        d = np.diff(Y[c])
        print(f"  input {c}: robust sigma {s * 1e9:.0f} ppb, standard deviation {res[c].std() * 1e9:.0f} ppb, "
              f"kurtosis {kurt:.1f} (3 for Gaussian noise); points beyond 4 sigma {counts[4]}, beyond 6 sigma "
              f"{counts[6]}; first differences: robust sigma {robust_sigma(d) * 1e9:.0f} ppb")
        big = np.flatnonzero(np.abs(res[c]) > 6 * s)
        groups = []
        for i in big:
            if groups and i - groups[-1][-1] <= 3:
                groups[-1].append(i)
            else:
                groups.append([i])
        evs = []
        for g in groups:
            i = g[int(np.argmax(np.abs(res[c][g])))]
            peak = res[c][i]
            j0, j1 = i, i
            while j0 > 0 and res[c][j0 - 1] / peak > 0.1:
                j0 -= 1
            while j1 < n - 1 and res[c][j1 + 1] / peak > 0.1:
                j1 += 1
            half = np.flatnonzero(res[c][j0:j1 + 1] / peak >= 0.5)
            fwhm = (half[-1] - half[0] + 1) * TAU0
            area = float(np.sum(res[c][j0:j1 + 1]) * TAU0)
            ph = float(np.max(np.abs(rth[c][max(0, i - 5):i + 6])))
            evs.append(dict(i=i, t=t[i], peak=peak, fwhm=fwhm, area=area, span=(j0, j1), phase=ph))
        events[c] = evs
        print(f"     events beyond 6 sigma: {len(evs)} in {(t[-1] - t[0] + TAU0):.0f} s")
        # a record with many events lists the first 20 and the 20 largest, in time order; the counts and statistics
        # below use all of them
        shown = evs
        if len(evs) > 40:
            keep = {id(e) for e in evs[:20]} | {id(e) for e in sorted(evs, key=lambda e: -abs(e["peak"]))[:20]}
            shown = [e for e in evs if id(e) in keep]
            print(f"     (the first 20 and the 20 largest of the {len(evs)} events, in time order)")
        for e in shown:
            print(f"       t = {e['t']:.1f} s of the stream ({e['t'] - t[0]:.1f} s of the record): peak "
                  f"{e['peak'] * 1e6:+.2f} ppm, width at half height {e['fwhm']:.1f} s, "
                  f"area {e['area'] * 1e6:+.2f} ppm s; largest phase residual within 0.5 s {e['phase'] * 1e9:.0f} nrad "
                  f"({e['phase'] / abs(e['peak']):.3f} of the level's)")
    near = sum(1 for e in events[1] for f in events[2] if abs(e["t"] - f["t"]) <= 1.0)
    print(f"  events within 1 s of an event of the other input: {near}; correlation of the residuals "
          f"{np.corrcoef(res[1], res[2])[0, 1]:.3f}")
    allev = events[1] + events[2]
    ratio_ph = np.array([e["phase"] / abs(e["peak"]) for e in allev])
    print(f"  phase residual over level residual at the events: median {np.median(ratio_ph):.3f}, largest "
          f"{ratio_ph.max():.3f}")
    for c in (1, 2):
        evc = events[c]
        if not evc:
            continue
        span_t = [e["t"] for e in evc]
        print(f"  input {c}'s events lie between {min(span_t) - t[0]:.1f} and {max(span_t) - t[0]:.1f} s of the record; "
              f"none in the first "
              f"{min(span_t) - t[0]:.0f} s or the last {t[-1] - max(span_t):.0f} s; "
              f"{sum(e['peak'] > 0 for e in evc)} up, {sum(e['peak'] < 0 for e in evc)} down; peaks "
              f"{min(abs(e['peak']) for e in evc) * 1e6:.2f} to {max(abs(e['peak']) for e in evc) * 1e6:.2f} ppm, areas "
              f"{min(abs(e['area']) for e in evc) * 1e6:.2f} to {max(abs(e['area']) for e in evc) * 1e6:.2f} ppm s, "
              f"widths {min(e['fwhm'] for e in evc):.1f} to {max(e['fwhm'] for e in evc):.1f} s")
        lam = len(evc) / (t[-1] - t[0] + TAU0)
        a2 = float(np.mean([e["area"] ** 2 for e in evc]))
        print(f"  input {c}: rate {lam:.4f} per s, rms area {math.sqrt(a2) * 1e6:.2f} ppm s; Eq. (11) of "
              f"gain_stability.md, sigma(tau) = sqrt(lambda a^2 / tau): " + ", ".join(
                  f"{math.sqrt(lam * a2 / tau) * 1e6:.2f} ppm at {tau:g} s" for tau in (1, 3, 10)))
        # bursts: the most events in any 1200 s window, against a Poisson count of mean lambda * 1200 s; the chance of
        # so many somewhere in the record is about (record / 1200 s) times the chance in one window
        tt_ev = np.sort(np.array(span_t)) - t[0]
        best_k, best_t0 = 0, 0.0
        for j in range(len(tt_ev)):
            kk = int(np.searchsorted(tt_ev, tt_ev[j] + 1200.0) - j)
            if kk > best_k:
                best_k, best_t0 = kk, float(tt_ev[j])
        mu = lam * 1200.0
        from scipy.stats import poisson
        p_one = float(poisson.sf(best_k - 1, mu))
        print(f"  input {c}: most events in a 1200 s window: {best_k}, from {best_t0:.1f} s of the record; a Poisson "
              f"count of mean {mu:.2f} reaches that with {p_one:.1e} per window, about "
              f"{min(1.0, p_one * (t[-1] - t[0]) / 1200.0):.1e} somewhere in the record")
        # the input with its events cut out: each event's span, widened by 0.5 s, replaced by a straight line
        ycut = Y[c].copy()
        for e in evc:
            j0 = max(0, e["span"][0] - 5)
            j1 = min(n - 1, e["span"][1] + 5)
            ycut[j0:j1 + 1] = np.linspace(ycut[j0], ycut[j1], j1 - j0 + 1)
        print(f"  input {c}, ADEV with its events cut out against as measured: " + ", ".join(
            f"{oadev(ycut, m) * 1e6:.2f} against {oadev(Y[c], m) * 1e6:.2f} ppm at {m * TAU0:g} s" for m in (10, 30, 100)))

    print("\nAllan deviations (overlapping, SP 1065 Eq. 11) and Hadamard deviations (HDEV, overlapping, SP 1065 Eq. 20), "
          "level in ppm, phase in nrad")
    ms = np.unique(np.round(np.logspace(0, math.log10(n // 4), 28)).astype(int))
    curves = {}
    series = {"input 1": Y[1], "input 2": Y[2], "common mode": Yc, "ratio": Yr,
              "input 1, drift removed": detrend(t, Y[1])[0], "input 2, drift removed": detrend(t, Y[2])[0],
              "ratio, drift removed": detrend(t, Yr)[0]}
    for name, v in series.items():
        curves[name] = np.array([oadev(v, m) for m in ms])
    hd = {name: np.array([ohdev(series[name], m) for m in ms]) for name in ("input 1", "input 2", "ratio")}
    ph = {"phase 1": TH[1], "phase 2": TH[2], "phase 1 - 2": TH[1] - TH[2]}
    phc = {name: np.array([oadev(v, m) for m in ms]) for name, v in ph.items()}
    head = ["tau (s)"] + list(series) + [f"HDEV {k}" for k in hd] + list(ph)
    print("  " + " | ".join(head))
    for k, m in enumerate(ms):
        row = [f"{m * TAU0:7.1f}"] + [f"{curves[s][k] * 1e6:7.3f}" for s in series] + \
              [f"{hd[s][k] * 1e6:7.3f}" for s in hd] + [f"{phc[s][k] * 1e9:7.1f}" for s in ph]
        print("  " + " | ".join(row))
    for name in ("input 1", "input 2", "ratio", "input 1, drift removed", "input 2, drift removed"):
        sel = (ms * TAU0 >= 1.0)
        k = int(np.argmin(np.where(sel, curves[name], np.inf)))
        print(f"  {name}: smallest ADEV at tau >= 1 s: {curves[name][k] * 1e6:.2f} ppm at {ms[k] * TAU0:.1f} s")
    # the Hadamard deviation over the Allan deviation on the flicker floor (1.5 to 7 s): 1 for white noise of the level,
    # sqrt((8 ln 2 - 3 ln 3) / (4 ln 2)) = 0.901 for flicker (Eq. 9 of gain_stability.md)
    fl_sel = (ms * TAU0 >= 1.5) & (ms * TAU0 <= 7.0)
    for name in ("input 1", "input 2", "ratio"):
        q = hd[name][fl_sel] / curves[name][fl_sel]
        print(f"  {name}: HDEV / ADEV from 1.5 to 7 s: {q.min():.3f} to {q.max():.3f} (median {np.median(q):.3f}); "
              f"flicker gives 0.901, white noise 1")
    # the two inputs' correlation at each tau from the ratio's deviation: sigma_r^2 = s1^2 + s2^2 - 2 c s1 s2 (Eq. 10 of
    # gain_stability.md)
    for tau_q in [q for q in (1.1, 10.0, 100.0, 1000.0) if q <= ms[-1] * TAU0 * 1.05]:
        k = int(np.argmin(np.abs(ms * TAU0 - tau_q)))
        s1, s2, sr = curves["input 1"][k], curves["input 2"][k], curves["ratio"][k]
        c = (s1 ** 2 + s2 ** 2 - sr ** 2) / (2 * s1 * s2)
        print(f"  tau {ms[k] * TAU0:.1f} s: sigma_1 {s1 * 1e6:.3f}, sigma_2 {s2 * 1e6:.3f}, ratio {sr * 1e6:.3f} ppm; "
              f"uncorrelated would give {math.hypot(s1, s2) * 1e6:.3f} ppm; correlation c = {c:.2f}")
    for m in (ms[0], ms[len(ms) // 2], ms[-1]):
        lo, hi = interval68(1.0, n + 1, int(m))
        print(f"  68 % interval at tau = {m * TAU0:.1f} s (flicker edf {edf_flicker(n + 1, int(m)):.1f}): "
              f"{lo:.2f} to {hi:.2f} times the value")
    D = abs(drift["common mode"])
    print(f"  common drift as an Allan deviation, |D| tau / sqrt(2) (Eq. 8 of gain_stability.md): " + ", ".join(
        f"{D * tau / math.sqrt(2) * 1e6:.2f} ppm at {tau:g} s" for tau in (1, 10, 100)))
    for c, name in ((1, "input 1, drift removed"), (2, "input 2, drift removed")):
        sig = float(np.interp(math.log(2.0), np.log(ms * TAU0), curves[name]))
        h1 = sig ** 2 / (2 * math.log(2))
        print(f"  input {c}: ADEV {sig * 1e6:.2f} ppm at 2 s read as flicker of the level, h_-1 = sigma^2 / (2 ln 2) = "
              f"{h1:.2e}; S_a(1 Hz) = {h1:.2e} per Hz; single-sideband AM noise 10 log10(S_a / 2) = "
              f"{10 * math.log10(h1 / 2):.1f} dBc/Hz at 1 Hz, {10 * math.log10(h1 / 2 / 0.1):.1f} dBc/Hz at 0.1 Hz")
    # the flicker reading checked against the spectrum of the detrended level (Welch, 100 s segments, Hann)
    from scipy.signal import welch
    for c, name in ((1, "input 1, drift removed"), (2, "input 2, drift removed")):
        f, p = welch(series[name], fs=1 / TAU0, nperseg=1000, window="hann", detrend="linear")
        band = (f >= 0.02) & (f <= 0.3)
        slope = np.polyfit(np.log10(f[band]), np.log10(p[band]), 1)[0]
        fp = float(np.median(f[band] * p[band]))
        print(f"  input {c}: spectrum of the level from 0.02 to 0.3 Hz: slope {slope:+.2f} (flicker -1), median f S(f) "
              f"{fp:.2e} (the h_-1 of the spectrum)")
    for name in ph:
        k1 = int(np.argmin(np.abs(ms * TAU0 - 1.0)))
        k10 = int(np.argmin(np.abs(ms * TAU0 - 10.0)))
        print(f"  {name}: ADEV {phc[name][k1] * 1e9:.1f} nrad at 1 s, {phc[name][k10] * 1e9:.1f} nrad at 10 s "
              f"({phc[name][k1] / (2 * math.pi * 1000) * 1e12:.1f} and {phc[name][k10] / (2 * math.pi * 1000) * 1e12:.1f} "
              f"ps at 1 kHz)")
    # A noise added to the signal moves the level (relative) and the phase (rad) by the same rms (Eq. 5 of
    # gain_stability.md over random angles), so the phase's deviation bounds the added noise's share of the level's.
    print("  the phase's deviation against the level's (an added noise would make them equal), and the added noise it "
          "allows in FS:")
    for c in (1, 2):
        for tq in (0.1, 1.1, 10.0):
            k = int(np.argmin(np.abs(ms * TAU0 - tq)))
            sl, sp = curves[f"input {c}"][k], phc[f"phase {c}"][k]
            print(f"    input {c} at {ms[k] * TAU0:.1f} s: level {sl * 1e6:.3f} ppm, phase {sp * 1e9:.1f} nrad, "
                  f"level / phase {sl / sp:.1f}; an added noise at most {sp * R[c].mean():.2e} FS, its share of the "
                  f"level's variance at most {100 * (sp / sl) ** 2:.1f} %")

    # ---- the slow periodic line of the phase ------------------------------------------------------------------------
    # The largest line between 4 and 50 mHz of each phase's and level's spectrum (Welch, Hann, 16384 frames, linear
    # detrend), then, in blocks of 1200 s stepped by 300 s, the least-squares sinusoid between 5 and 20 mHz (a cubic
    # for the slow drift) in each phase and in the level of the input whose phase carries the line.
    print("\nThe slow periodic line (spectra: Welch, Hann, 16384 frames)")
    lines = {"phase 1": TH[1], "phase 2": TH[2], "phase 1 - 2": TH[1] - TH[2], "level 1": Y[1], "level 2": Y[2],
             "ratio": Yr}
    for name, v in lines.items():
        f, p = welch(v, fs=1 / TAU0, nperseg=min(16384, n), window="hann", detrend="linear")
        band = (f >= 0.004) & (f <= 0.05)
        top = np.argsort(p[band])[::-1][:3]
        print(f"  {name}: largest lines between 4 and 50 mHz: " + ", ".join(
            f"{f[band][j] * 1e3:.2f} mHz (period {1 / f[band][j]:.0f} s), {p[band][j] / np.median(p[band]):.0f} times "
            f"the band's median" for j in top))
    # In blocks of 1200 s stepped by 600 s, each with a cubic removed: the peaks between 5 and 20 mHz of the block's
    # periodogram (Hann window, zero-padded to 2^17 points) that stand above four times the band's median, at most four;
    # at each peak's frequency the least-squares sinusoid (with a cubic) gives the amplitude, in the phase and in the
    # level of the same input.
    BLOCK, STEP = 1200.0, 600.0

    def cubic_removed(tt, v):
        u = (tt - tt.mean()) / BLOCK
        return v - np.polyval(np.polyfit(u, v, 3), u)

    def sine_amp(tt, v, fq):
        u = (tt - tt.mean()) / BLOCK
        amat = np.column_stack([np.cos(2 * np.pi * fq * tt), np.sin(2 * np.pi * fq * tt)] + [u ** j for j in range(4)])
        cf, *_ = np.linalg.lstsq(amat, v, rcond=None)
        return math.hypot(cf[0], cf[1])

    def block_peaks(tt, v):
        w_ = cubic_removed(tt, v) * np.hanning(len(v))
        nfft = 1 << 17
        sp = np.abs(np.fft.rfft(w_, nfft)) ** 2
        fq = np.fft.rfftfreq(nfft, TAU0)
        bd = (fq >= 0.005) & (fq <= 0.020)
        fb, sb = fq[bd], sp[bd]
        med = float(np.median(sb))
        pk = [i for i in range(1, len(sb) - 1) if sb[i] > sb[i - 1] and sb[i] >= sb[i + 1] and sb[i] > 4 * med]
        return [(float(fb[i]), float(sb[i] / med)) for i in sorted(pk, key=lambda i: -sb[i])[:4]]

    h1_1 = float(np.interp(math.log(2.0), np.log(ms * TAU0), curves["input 1, drift removed"])) ** 2 / (2 * math.log(2))
    # The two lines of phase 1: in each block the strongest peak from 7.5 to 10 mHz is the lower line and the strongest
    # from 10 to 20 mHz the upper one (in the records so far neither crosses 10 mHz); other peaks are listed only. At
    # each line's frequency the sinusoid of phase 2 is fitted as well, against the rms amplitude sqrt(2 S / T) that
    # phase 2's own noise gives (S: the median of its Welch spectrum from 5 to 20 mHz, T = 1200 s).
    BANDS = ((0.0075, 0.010, "lower"), (0.010, 0.020, "upper"))
    f2w, p2w = welch(TH[2], fs=1 / TAU0, nperseg=min(16384, n), window="hann", detrend="linear")
    s2_med = float(np.median(p2w[(f2w >= 0.005) & (f2w <= 0.020)]))
    noise2 = math.sqrt(2 * s2_med / BLOCK)
    track = []  # (block centre in s of the record, frequency, amplitude of phase 1, band 0 lower / 1 upper / 2 other)
    lines_tab = {name: [] for _, _, name in BANDS}  # (centre, frequency, phase 1 amp, phase 2 amp, level 1 amp)
    print(f"  blocks of {BLOCK:.0f} s every {STEP:.0f} s: peaks of the phase between 5 and 20 mHz above 4 times the "
          f"band's median (frequency, height over the median, least-squares amplitude); at phase 1's peaks also the "
          f"amplitude of level 1's and of phase 2's sinusoid at that frequency")
    for s0 in np.arange(0.0, tr0[-1] - BLOCK + TAU0, STEP):
        sel = (tr0 >= s0) & (tr0 < s0 + BLOCK)
        tt = tr0[sel]
        p1 = block_peaks(tt, TH[1][sel])
        p2 = block_peaks(tt, TH[2][sel])
        taken = set()
        for bi, (lo_, hi_, name) in enumerate(BANDS):
            inb = [(fq, h) for fq, h in p1 if lo_ <= fq < hi_]
            if inb:
                fq = max(inb, key=lambda q: q[1])[0]
                taken.add(fq)
                a1_ = sine_amp(tt, TH[1][sel], fq)
                lines_tab[name].append((s0 + BLOCK / 2, fq, a1_, sine_amp(tt, TH[2][sel], fq),
                                        sine_amp(tt, Y[1][sel], fq)))
                track.append((s0 + BLOCK / 2, fq, a1_, bi))
        for fq, _ in p1:
            if fq not in taken:
                track.append((s0 + BLOCK / 2, fq, sine_amp(tt, TH[1][sel], fq), 2))
        print(f"    {s0:5.0f} to {s0 + BLOCK:5.0f} s of the record: phase 1 " + ("; ".join(
            f"{fq * 1e3:.2f} mHz x{h:.0f} {sine_amp(tt, TH[1][sel], fq) * 1e9:.0f} nrad (level 1 "
            f"{sine_amp(tt, Y[1][sel], fq) * 1e9:.0f} ppb, phase 2 {sine_amp(tt, TH[2][sel], fq) * 1e9:.0f} nrad)"
            for fq, h in p1) or "none") + " | phase 2 " + ("; ".join(
            f"{fq * 1e3:.2f} mHz x{h:.0f} {sine_amp(tt, TH[2][sel], fq) * 1e9:.0f} nrad" for fq, h in p2) or "none"))
    track = np.array(track) if track else np.zeros((0, 4))
    print(f"  phase 2's noise alone gives a fitted sinusoid of rms amplitude sqrt(2 S / T) = {noise2 * 1e9:.1f} nrad "
          f"over {BLOCK:.0f} s (S = {s2_med:.2e} rad^2/Hz, the median of its spectrum from 5 to 20 mHz)")
    for lo_, hi_, name in BANDS:
        tab = np.array(lines_tab[name])
        if len(tab) == 0:
            print(f"  the {name} line ({lo_ * 1e3:.1f} to {hi_ * 1e3:.1f} mHz): not found")
            continue
        slope = np.polyfit(tab[:, 0] / 3600.0, tab[:, 1] * 1e3, 1)[0] if len(tab) > 2 else float("nan")
        fs_ratio = np.median(tab[:, 3] * R[2].mean() / (tab[:, 2] * R[1].mean()))
        print(f"  the {name} line ({lo_ * 1e3:.1f} to {hi_ * 1e3:.1f} mHz): in {len(tab)} blocks; first "
              f"{tab[0, 1] * 1e3:.2f} mHz, last {tab[-1, 1] * 1e3:.2f} mHz, {tab[:, 1].min() * 1e3:.2f} to "
              f"{tab[:, 1].max() * 1e3:.2f} mHz (periods {1 / tab[:, 1].max():.0f} to {1 / tab[:, 1].min():.0f} s; "
              f"{tab[:, 1].min() / f_ref * 1e6:.1f} to {tab[:, 1].max() / f_ref * 1e6:.1f} ppm of the reference); "
              f"straight line through the frequencies {slope:+.3f} mHz/h")
        print(f"     phase 1 amplitude {tab[:, 2].min() * 1e9:.0f} to {tab[:, 2].max() * 1e9:.0f} nrad (median "
              f"{np.median(tab[:, 2]) * 1e9:.0f}), as a signal added to input 1 {tab[:, 2].min() * R[1].mean():.2e} to "
              f"{tab[:, 2].max() * R[1].mean():.2e} FS rms; phase 2 at the same frequency {tab[:, 3].min() * 1e9:.0f} "
              f"to {tab[:, 3].max() * 1e9:.0f} nrad (median {np.median(tab[:, 3]) * 1e9:.0f}, "
              f"{np.mean(tab[:, 3] > 2 * noise2) * 100:.0f} % of blocks above twice its noise), as a signal added to "
              f"input 2 {np.median(tab[:, 3]) * R[2].mean():.2e} FS rms at the median, {fs_ratio:.2f} of input 1's "
              f"in FS (median of the blocks); level 1 at the same frequency {np.median(tab[:, 4]) * 1e9:.0f} ppb "
              f"(median)")
    # what a sinusoid fitted to the level finds from its flicker alone: over a block of length T, each of the cosine
    # and sine coefficients scatters by sqrt(S / T) with the one-sided spectrum S = h_-1 / f, so the amplitude has the
    # rms sqrt(2 S / T)
    for fq in (0.009, 0.013):
        print(f"  the level's flicker (h_-1 = {h1_1:.2e}) alone gives a fitted sinusoid of rms amplitude sqrt(2 S / T) "
              f"= {math.sqrt(2 * h1_1 / fq / BLOCK) * 1e9:.0f} ppb at {fq * 1e3:.0f} mHz over {BLOCK:.0f} s")

    # ---- the record (Figure 1) -----------------------------------------------------------------------------------
    tr = t - t[0]
    span_s = t[-1] - t[0] + TAU0
    w0 = float(np.round(t[0] + 0.65 * span_s))  # the minute of Figure 2: at 65 % of the record
    w1 = w0 + 60.0
    fig = plt.figure(figsize=(4.2 + 2.0, 3.24), constrained_layout=True)
    ax, nax = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    nax.axis("off")
    ax.axvspan(w0 - t[0], w1 - t[0], color=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0, zorder=0)
    l1, = ax.plot(tr, Y[1] * 1e6, color=C1, lw=LW, label=lab1)
    l2, = ax.plot(tr, Y[2] * 1e6, color=C2, lw=LW, label=lab2)
    l3, = ax.plot(tr, Yr * 1e6, color=CR, lw=LW, label="Ratio, input 1 / input 2")
    ax.set_xlim(0, span_s)
    ax.set_xlabel(r"Time from the start of the record, $t$ (s)")
    ax.set_ylabel("Level relative to its mean (ppm)")
    add_notes(nax, [l1, l2, l3], [l.get_label() for l in (l1, l2, l3)], [
        *setup,
        r"Lock-in: $\tau$ = 0.1 s, 4 sections, 10 Sa/s",
        f"Drift: {drift['input 1'] * 3600e6:+.0f} and {drift['input 2'] * 3600e6:+.0f} ppm/h,",
        f"ratio {drift['ratio'] * 3600e6:+.0f} ppm/h",
        f"Shaded: the minute of Figure {minute_figure}"])
    export(fig, "framework_lockin_stab_record")

    # ---- one minute, baseline removed (Figure 2) ------------------------------------------------------------------
    win = (t >= w0) & (t < w1)
    tw = t[win] - w0

    def line_removed(v):
        c = np.polyfit(tw, v[win], 1)
        return v[win] - np.polyval(c, tw)
    fig = plt.figure(figsize=(6.6, 3 * 1.35 + 0.75), constrained_layout=True)
    axs = fig.subplots(4, 1, height_ratios=[1.35, 1.35, 1.35, 0.75], sharex=False)
    lim = 8.0
    l1w, l2w = line_removed(Y[1]), line_removed(Y[2])
    p1w, p2w = line_removed(TH[1]), line_removed(TH[2])
    print(f"\nThe minute of Figure {minute_figure} (t = {w0:.0f} to {w1:.0f} s, record {w0 - t[0]:.1f} to {w1 - t[0]:.1f} s), each trace "
          f"with its own straight line removed: level rms {l1w.std() * 1e6:.2f} and {l2w.std() * 1e6:.2f} ppm, peak to peak "
          f"{np.ptp(l1w) * 1e6:.1f} and {np.ptp(l2w) * 1e6:.1f} ppm; phase rms {p1w.std() * 1e9:.0f} and {p2w.std() * 1e9:.0f} "
          f"nrad, peak to peak {np.ptp(p1w) * 1e9:.0f} and {np.ptp(p2w) * 1e9:.0f} nrad")
    traces = [(axs[0], l1w * 1e6, C1, "Level 1 (ppm)", events[1]),
              (axs[1], l2w * 1e6, C2, "Level 2 (ppm)", events[2])]
    for axk, v, col, lab, evs in traces:
        axk.plot(tw, v, color=col, lw=LW)
        for e in evs:
            if w0 <= e["t"] < w1:
                axk.plot(e["t"] - w0, np.sign(e["peak"]) * (lim - 0.9), marker="v" if e["peak"] > 0 else "^",
                         ms=4, color=COLORS["annotation"], ls="none")
        axk.set_ylabel(lab)
    pa, = axs[2].plot(tw, p1w * 1e6, color=C1, lw=LW, label=lab1)
    pb, = axs[2].plot(tw, p2w * 1e6, color=C2, lw=LW, label=lab2)
    axs[2].set_ylabel(r"Phase ($\mu$rad)")
    for axk in axs[:3]:
        axk.set_xlim(0, 60)
        axk.set_ylim(-lim, lim)
    for axk in axs[:2]:
        axk.tick_params(labelbottom=False)
    axs[2].set_xlabel(f"Time from t = {w0 - t[0]:.0f} s of the record (s)")
    axs[3].axis("off")
    mk, = axs[3].plot([], [], marker="v", ms=4, color=COLORS["annotation"], ls="none", label="Event beyond 6 robust sigma")
    add_notes(axs[3], [pa, pb, mk], [pa.get_label(), pb.get_label(), mk.get_label()], [
        "Each trace with its own straight-line fit over the minute removed;",
        r"one scale for the level (ppm) and the phase ($\mu$rad);",
        f"phase rms {p1w.std() * 1e9:.0f} and {p2w.std() * 1e9:.0f} nrad, level rms "
        f"{l1w.std() * 1e6:.1f} and {l2w.std() * 1e6:.1f} ppm"], side="bottom", ncol=1)
    export(fig, "framework_lockin_stab_minute")

    # ---- Allan deviations (Figure 3) ------------------------------------------------------------------------------
    taus = ms * TAU0
    nphase = n + 1
    fig = plt.figure(figsize=(3.3 + 3.3 + 2.1, 3.0), constrained_layout=True)
    a1, a2, nax = fig.subplots(1, 3, width_ratios=[3.3, 3.3, 2.1])
    nax.axis("off")
    for axk in (a1, a2):
        axk.axvspan(taus[0] * 0.9, 1.0, color=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0, zorder=0)
    hs = []
    for name, col in (("input 1", C1), ("input 2", C2), ("ratio", CR)):
        v = curves[name] * 1e6
        lohi = np.array([interval68(s, nphase, m) for s, m in zip(curves[name], ms)]) * 1e6
        hl = a1.errorbar(taus, v, yerr=[v - lohi[:, 0], lohi[:, 1] - v], color=col, lw=LW, marker="o", ms=2.5,
                         elinewidth=0.8, capsize=0)
        hs.append(hl)
    for name, col in (("input 1, drift removed", C1), ("input 2, drift removed", C2)):
        hd_line, = a1.plot(taus, curves[name] * 1e6, color=col, lw=LW, ls=DASH)
    hdash, = a1.plot([], [], color=COLORS["neutral"], lw=LW, ls=DASH)
    td = taus[taus >= 1.0]
    dline, = a1.plot(td, D * td / math.sqrt(2) * 1e6, color=COLORS["grey_accent"], lw=LW, ls=":")
    a1.set_xscale("log")
    a1.set_yscale("log")
    a1.set_xlabel(r"Averaging time, $\tau$ (s)")
    a1.set_ylabel(r"Allan deviation of the level, $\sigma_y(\tau)$ (ppm)")
    for name, col in (("phase 1", C1), ("phase 2", C2), ("phase 1 - 2", CR)):
        v = phc[name] * 1e9
        lohi = np.array([interval68(s, nphase, m) for s, m in zip(phc[name], ms)]) * 1e9
        a2.errorbar(taus, v, yerr=[v - lohi[:, 0], lohi[:, 1] - v], color=col, lw=LW, marker="o", ms=2.5,
                    elinewidth=0.8, capsize=0)
    a2.set_xscale("log")
    a2.set_yscale("log")
    a2.set_xlabel(r"Averaging time, $\tau$ (s)")
    a2.set_ylabel(r"Allan deviation of the phase (nrad)")
    for axk in (a1, a2):
        axk.set_xlim(taus[0] * 0.9, taus[-1] * 1.1)
        axk.xaxis.set_major_formatter(LogFormatterMathtext())
        axk.yaxis.set_major_formatter(LogFormatterMathtext())
        axk.yaxis.set_minor_formatter(NullFormatter())
    span = plt.Rectangle((0, 0), 1, 1, color=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0)
    add_notes(nax, hs + [hdash, dline, span],
              [lab1, lab2, "Ratio (level), difference (phase)",
               "Linear drift removed", r"Common drift, $|D|\,\tau/\sqrt{2}$", "Shaped by the lock-in's filter"],
              ["Error bars: 68 %, flicker", "degrees of freedom", "(SP 1065, Table 5)"])
    export(fig, "framework_lockin_stab_adev")

    # ---- the phase over the whole record (Figure 4) -------------------------------------------------------------------
    fig = plt.figure(figsize=(4.2 + 2.0, 3.24), constrained_layout=True)
    ax, nax = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    nax.axis("off")
    q1, = ax.plot(tr, TH[1] * 1e6, color=C1, lw=LW, label=lab1)
    q2, = ax.plot(tr, TH[2] * 1e6, color=C2, lw=LW, label=lab2)
    q3, = ax.plot(tr, (TH[1] - TH[2]) * 1e6, color=CR, lw=LW, label="Difference, input 1 - input 2")
    ax.set_xlim(0, span_s)
    ax.set_xlabel(r"Time from the start of the record, $t$ (s)")
    ax.set_ylabel(r"Phase of the demodulator, $\theta$ ($\mu$rad)")
    nsteps = sum(len(v) for v in phase_steps.values())
    shown = max(np.ptp(TH[1]), np.ptp(TH[2]), np.ptp(TH[1] - TH[2]))
    add_notes(nax, [q1, q2, q3], [q1.get_label(), q2.get_label(), q3.get_label()], setup + [
        "Lasting phase steps: " + ("none" if nsteps == 0 else str(nsteps)),
        f"A slip of two USB packets ({n_slip:.0f} frames)",
        f"would step the phase by {math.degrees(slip):+.0f}" + r"$^\circ$,",
        fmt_scientific(abs(slip) / shown) + " times the span shown"])
    export(fig, "framework_lockin_stab_phase")

    # ---- the slow line of the phase (Figure 5) --------------------------------------------------------------------
    # (a) the phase's amplitude spectral density (Welch, Hann, 16384 frames, linear detrend), (b) the frequencies of
    # input 1's phase peaks in the blocks of 1200 s
    fig = plt.figure(figsize=(3.3 + 3.3 + 2.1, 3.0), constrained_layout=True)
    a1, a2, nax = fig.subplots(1, 3, width_ratios=[3.3, 3.3, 2.1])
    nax.axis("off")
    hs = []
    for c, col, lab in ((1, C1, lab1), (2, C2, lab2)):
        f, p = welch(TH[c], fs=1 / TAU0, nperseg=min(16384, n), window="hann", detrend="linear")
        k = (f >= 1e-3) & (f <= 0.5)
        hl, = a1.plot(f[k], np.sqrt(p[k]) * 1e9, color=col, lw=LW, label=lab)
        hs.append(hl)
    a1.set_xscale("log")
    a1.set_yscale("log")
    a1.set_xlim(1e-3, 0.5)
    a1.set_xlabel(r"Offset from the reference, $f$ (Hz)")
    a1.set_ylabel(r"Phase spectral density (nrad/$\sqrt{\mathrm{Hz}}$)")
    for axk in (a1,):
        axk.xaxis.set_major_formatter(LogFormatterMathtext())
        axk.yaxis.set_major_formatter(LogFormatterMathtext())
        axk.yaxis.set_minor_formatter(NullFormatter())
    a1.set_title("(a)", loc="left")
    a2.axhline(10.0, color=COLORS["annotation"], lw=0.8, ls=":", zorder=0)
    lo_sel, up_sel, ot_sel = (track[:, 3] == 0), (track[:, 3] == 1), (track[:, 3] == 2)
    hlo, = a2.plot(track[lo_sel, 0], track[lo_sel, 1] * 1e3, ls="none", marker="o", ms=3.5, color=C1,
                   label="Lower line, input 1")
    hup, = a2.plot(track[up_sel, 0], track[up_sel, 1] * 1e3, ls="none", marker="o", ms=3.5, mfc="white",
                   mec=C1, mew=1.0, label="Upper line, input 1")
    hot, = a2.plot(track[ot_sel, 0], track[ot_sel, 1] * 1e3, ls="none", marker=".", ms=3.0,
                   color=COLORS["grey_accent"], label="Other peaks, input 1")
    a2.set_xlim(0, span_s)
    a2.set_ylim(5, 20)
    a2.set_xlabel(r"Centre of the 1200 s block, $t$ (s)")
    a2.set_ylabel("Frequency of the line (mHz)")
    a2.set_title("(b)", loc="left")
    add_notes(nax, hs + [hlo, hup, hot], [lab1, lab2, hlo.get_label(), hup.get_label(), hot.get_label()], [
        "(a) Welch, Hann window,", f"16384 frames ({16384 * TAU0 / 60:.0f} min)",
        "(b) periodogram peaks from", "5 to 20 mHz above 4 times", "the band's median, blocks of",
        "1200 s every 600 s; the", "strongest from 7.5 to 10 mHz", "and from 10 to 20 mHz", "(dotted: 10 mHz)"])
    export(fig, "framework_lockin_stab_line")

    print("\nFAILED: " + ", ".join(FAILED) if FAILED else "\nAll checks passed.")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
