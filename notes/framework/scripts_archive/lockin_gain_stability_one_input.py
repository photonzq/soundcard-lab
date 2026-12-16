"""The protocol of lockin_gain_stability.py (gain_stability.md) for a lock-in record with one demodulator only, such as
the record of 14 December at 192 kHz on the E2x2 with Linux's playback-first flag; framework_plan.md, Section 67.4,
draws that record's phase (its Figure 186, framework_lockin_stab_phase_e2x2_192k_pf) and quotes the step search.

lockin_gain_stability.py is written for two demodulators (two inputs): their ratio, the difference of their phases and
their correlation need both. This script imports its functions unchanged and repeats, with the same parameters, every
step that one input allows: the record's frames and gaps, the level and the phase (gain_stability.md, Eq. 1), the float32
quantisation, the straight-line drift with the first and last 100 s, the search for lasting steps in the level and in
the phase (the mean of the 2 s after each frame from 0.5 s on minus that of the 2 s before it, less the drift; a step
is a local extreme beyond five robust standard deviations), sized against a slip of two USB packets (Eqs. 258 and 259),
the short excursions (residual from a 21-frame moving median, events beyond six robust standard deviations, their
width, area and phase), the overlapping Allan and Hadamard deviations with flicker error bars, the drift as an Allan
deviation, the flicker level from the deviation at 2 s, the spectrum's slope, and the phase's deviation at 1 and 10 s.
It writes the same four figures with one input: framework_lockin_stab_{record,minute,adev,phase}_<suffix>.

    python lockin_gain_stability_one_input.py CSV SUFFIX "SETUP LINE 1|SETUP LINE 2" """
import math
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import LogFormatterMathtext, NullFormatter
from scipy.signal import welch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lockin_gain_stability as lg  # noqa: E402  the protocol's functions, unchanged

TAU0 = lg.TAU0
C1 = lg.C1


def steps_of(t, v, slope):
    """The protocol's step statistic and the steps beyond five robust standard deviations (lockin_gain_stability.py)."""
    n = len(v)
    wn, gd = 20, 5
    dstep = np.full(n, np.nan)
    for i in range(wn + gd, n - wn - gd):
        dstep[i] = v[i + gd:i + gd + wn].mean() - v[i - gd - wn:i - gd].mean()
    dstep -= slope * (wn + 2 * gd) * TAU0
    ok_ = np.isfinite(dstep)
    sd = lg.robust_sigma(dstep[ok_])
    steps = [i for i in range(n) if ok_[i] and abs(dstep[i]) > 5 * sd and
             abs(dstep[i]) >= np.nanmax(np.abs(dstep[max(0, i - 15):i + 16]))]
    return dstep, sd, steps


def main():
    csv = Path(sys.argv[1])
    lg.SUFFIX = sys.argv[2]
    setup = sys.argv[3].split("|") if len(sys.argv) > 3 else []
    lab1 = "Input 1"
    lg.configure_plot_style()
    info, a = lg.load(csv)
    t, x1, y1 = a.T[:3]
    n = len(t)
    print(f"The record: {csv.name}")
    print(f"  {n} frames at {info['sample_rate']} Sa/s, t = {t[0]:.1f} to {t[-1]:.1f} s of the lock-in stream "
          f"({(t[-1] - t[0] + TAU0):.0f} s); steps {np.unique(np.round(np.diff(t), 6))} s; index rate "
          f"{info.get('index_rate')} Hz")
    for k, d in info["demodulators"].items():
        print(f"  demodulator {k}: reference {d['ref_hz']} Hz, tau {d['tau']} s, {d['poles']} poles, "
              f"ENBW {d['enbw']:.4f} Hz")
    tau_f = info["demodulators"]["1"]["tau"]
    enbw_eq27 = math.gamma(4 - 0.5) / (4 * math.sqrt(math.pi) * math.gamma(4) * tau_f)
    print(f"  Eq. (27) of the plan for four sections: ENBW {enbw_eq27:.4f} Hz; the recorded one is "
          f"{100 * (info['demodulators']['1']['enbw'] / enbw_eq27 - 1):+.1f} % (the bank's two means, Section 26)")

    R = np.hypot(x1, y1)
    TH = np.arctan2(y1, x1)
    Y = R / R.mean() - 1.0
    print("\nLevel")
    ulp = float(np.spacing(np.float32(abs(x1).mean())))
    print(f"  input 1: R = {R.mean():.6f} FS rms = {20 * math.log10(R.mean() * math.sqrt(2)):.2f} dBFS "
          f"(sine peak {R.mean() * math.sqrt(2):.4f} FS); theta mean {TH.mean() * 1e6:+.3f} urad = "
          f"{math.degrees(TH.mean()):+.4f} degrees")
    print(f"     float32 step at |X|: {ulp:.3e} FS = {ulp / R.mean() * 1e9:.1f} ppb of the level; its quantisation "
          f"noise step/sqrt(12) = {ulp / math.sqrt(12) / R.mean() * 1e9:.1f} ppb; X bit-exact float32: "
          f"{bool(np.all(np.float32(x1) == x1))}")

    print("\nDrift (straight-line fit over the record)")
    _, b = lg.detrend(t, Y)
    first = np.polyfit(t[:1000], Y[:1000], 1)[0]
    last = np.polyfit(t[-1000:], Y[-1000:], 1)[0]
    print(f"  input 1: {b * 3600e6:+.1f} ppm/h ({b * 1e6:+.4f} ppm/s); first 100 s {first * 3600e6:+.0f}, last 100 s "
          f"{last * 3600e6:+.0f} ppm/h; peak to peak {np.ptp(Y) * 1e6:.1f} ppm")
    bp = np.polyfit(t, TH, 1)[0]
    print(f"  phase 1: {bp * 60e9:+.1f} nrad/min = {bp * 60e9 / (2 * math.pi * 1000.0) * 1e3:+.2f} ps/min at 1 kHz; "
          f"std {TH.std() * 1e9:.1f} nrad, peak to peak {np.ptp(TH) * 1e9:.0f} nrad")
    dstep, sd, steps = steps_of(t, Y, b)
    print(f"  input 1: lasting steps beyond 5 robust standard deviations ({5 * sd * 1e6:.1f} ppm): " +
          (", ".join(f"{dstep[i] * 1e6:+.1f} ppm at {t[i] - t[0]:.1f} s of the record" for i in steps) or "none") +
          f"; largest {np.nanmax(np.abs(dstep)) * 1e6:.1f} ppm")

    f_ref = info["demodulators"]["1"]["ref_hz"]
    fs_idx = float(info.get("index_rate", 0) or 0)
    n_slip = 2 * fs_idx * 125e-6
    slip = -2 * math.pi * f_ref * n_slip / fs_idx
    print(f"\nPhase steps: a slip of two USB packets ({n_slip:.0f} frames at {fs_idx:.0f} Hz) would step the phase at "
          f"{f_ref:g} Hz by {math.degrees(slip):+.1f} degrees = {slip:+.4f} rad")
    pstep, psd, psteps = steps_of(t, TH, bp)
    big = float(np.nanmax(np.abs(pstep)))
    print(f"  phase 1: lasting steps beyond 5 robust standard deviations ({5 * psd * 1e9:.0f} nrad): " +
          (", ".join(f"{pstep[i] * 1e9:+.0f} nrad at {t[i] - t[0]:.1f} s of the record" for i in psteps) or "none") +
          f"; largest step {big * 1e9:.0f} nrad = {big / abs(slip):.2e} of the two-packet step; the phase spans "
          f"{(TH.min() - TH.mean()) * 1e6:+.2f} to {(TH.max() - TH.mean()) * 1e6:+.2f} urad about its mean")
    jumps = np.abs(np.diff(np.unwrap(TH)))
    print(f"  largest change of the phase between two frames: {jumps.max() * 1e9:.0f} nrad "
          f"({jumps.max() / abs(slip):.2e} of the two-packet step)")

    print("\nShort term: residual from a moving median of 21 frames (2 s)")
    res = Y - lg.movmed(Y, 21)
    rth = TH - lg.movmed(TH, 21)
    s = lg.robust_sigma(res)
    kurt = float(np.mean(res ** 4) / np.var(res) ** 2)
    counts = {k: int(np.sum(np.abs(res) > k * s)) for k in (4, 6)}
    print(f"  input 1: robust sigma {s * 1e9:.0f} ppb, standard deviation {res.std() * 1e9:.0f} ppb, kurtosis "
          f"{kurt:.1f} (3 for Gaussian noise); points beyond 4 sigma {counts[4]}, beyond 6 sigma {counts[6]}; first "
          f"differences: robust sigma {lg.robust_sigma(np.diff(Y)) * 1e9:.0f} ppb")
    bigi = np.flatnonzero(np.abs(res) > 6 * s)
    groups = []
    for i in bigi:
        if groups and i - groups[-1][-1] <= 3:
            groups[-1].append(i)
        else:
            groups.append([i])
    events = []
    for g in groups:
        i = g[int(np.argmax(np.abs(res[g])))]
        peak = res[i]
        j0, j1 = i, i
        while j0 > 0 and res[j0 - 1] / peak > 0.1:
            j0 -= 1
        while j1 < n - 1 and res[j1 + 1] / peak > 0.1:
            j1 += 1
        half = np.flatnonzero(res[j0:j1 + 1] / peak >= 0.5)
        fwhm = (half[-1] - half[0] + 1) * TAU0
        area = float(np.sum(res[j0:j1 + 1]) * TAU0)
        ph = float(np.max(np.abs(rth[max(0, i - 5):i + 6])))
        events.append(dict(i=i, t=t[i], peak=peak, fwhm=fwhm, area=area, phase=ph))
    print(f"     events beyond 6 sigma: {len(events)} in {(t[-1] - t[0] + TAU0):.0f} s")
    for e in events:
        print(f"       t = {e['t']:.1f} s: peak {e['peak'] * 1e6:+.2f} ppm, width at half height {e['fwhm']:.1f} s, "
              f"area {e['area'] * 1e6:+.2f} ppm s; largest phase residual within 0.5 s {e['phase'] * 1e9:.0f} nrad "
              f"({e['phase'] / abs(e['peak']):.3f} of the level's)")

    print("\nAllan deviations (overlapping, SP 1065 Eq. 11), level in ppm, phase in nrad")
    ms = np.unique(np.round(np.logspace(0, math.log10(n // 4), 28)).astype(int))
    level = np.array([lg.oadev(Y, m) for m in ms])
    level_d = np.array([lg.oadev(lg.detrend(t, Y)[0], m) for m in ms])
    had = np.array([lg.ohdev(Y, m) for m in ms])
    phase = np.array([lg.oadev(TH, m) for m in ms])
    print("  tau (s) | input 1 | input 1, drift removed | HDEV input 1 | phase 1")
    for k, m in enumerate(ms):
        print(f"  {m * TAU0:7.1f} | {level[k] * 1e6:7.3f} | {level_d[k] * 1e6:7.3f} | {had[k] * 1e6:7.3f} | "
              f"{phase[k] * 1e9:7.1f}")
    sel = ms * TAU0 >= 1.0
    for name, c in (("input 1", level), ("input 1, drift removed", level_d)):
        k = int(np.argmin(np.where(sel, c, np.inf)))
        print(f"  {name}: smallest ADEV at tau >= 1 s: {c[k] * 1e6:.2f} ppm at {ms[k] * TAU0:.1f} s")
    for m in (ms[0], ms[len(ms) // 2], ms[-1]):
        lo, hi = lg.interval68(1.0, n + 1, int(m))
        print(f"  68 % interval at tau = {m * TAU0:.1f} s (flicker edf {lg.edf_flicker(n + 1, int(m)):.1f}): "
              f"{lo:.2f} to {hi:.2f} times the value")
    D = abs(b)
    print(f"  the drift as an Allan deviation, |D| tau / sqrt(2) (Eq. 8 of gain_stability.md): " + ", ".join(
        f"{D * tau / math.sqrt(2) * 1e6:.2f} ppm at {tau:g} s" for tau in (1, 10, 100)))
    sig = float(np.interp(math.log(2.0), np.log(ms * TAU0), level_d))
    h1 = sig ** 2 / (2 * math.log(2))
    print(f"  input 1: ADEV {sig * 1e6:.2f} ppm at 2 s read as flicker of the level, h_-1 = sigma^2 / (2 ln 2) = "
          f"{h1:.2e}; single-sideband AM noise 10 log10(S_a / 2) = {10 * math.log10(h1 / 2):.1f} dBc/Hz at 1 Hz, "
          f"{10 * math.log10(h1 / 2 / 0.1):.1f} dBc/Hz at 0.1 Hz")
    f, p = welch(lg.detrend(t, Y)[0], fs=1 / TAU0, nperseg=1000, window="hann", detrend="linear")
    band = (f >= 0.02) & (f <= 0.3)
    slope = np.polyfit(np.log10(f[band]), np.log10(p[band]), 1)[0]
    print(f"  input 1: spectrum of the level from 0.02 to 0.3 Hz: slope {slope:+.2f} (flicker -1), median f S(f) "
          f"{float(np.median(f[band] * p[band])):.2e} (the h_-1 of the spectrum)")
    k1 = int(np.argmin(np.abs(ms * TAU0 - 1.0)))
    k10 = int(np.argmin(np.abs(ms * TAU0 - 10.0)))
    print(f"  phase 1: ADEV {phase[k1] * 1e9:.1f} nrad at {ms[k1] * TAU0:.1f} s, {phase[k10] * 1e9:.1f} nrad at "
          f"{ms[k10] * TAU0:.1f} s ({phase[k1] / (2 * math.pi * 1000) * 1e12:.1f} and "
          f"{phase[k10] / (2 * math.pi * 1000) * 1e12:.1f} ps at 1 kHz)")
    for tq in (0.9, 1.3):
        k = int(np.argmin(np.abs(ms * TAU0 - tq)))
        print(f"  input 1 near {tq:g} s: ADEV {level[k] * 1e6:.2f} ppm at {ms[k] * TAU0:.1f} s")

    # ---- the figures: the record, one minute, the deviations, the phase (as the protocol's, one input) -------------
    tr = t - t[0]
    span_s = t[-1] - t[0] + TAU0
    w0 = float(np.round(t[0] + 0.65 * span_s)); w1 = w0 + 60.0  # the protocol's place for another record's minute
    fig = plt.figure(figsize=(4.2 + 2.0, 3.24), constrained_layout=True)
    ax, nax = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    nax.axis("off")
    ax.axvspan(w0 - t[0], w1 - t[0], color=lg.COLORS["highlight"], alpha=lg.HIGHLIGHT_ALPHA, linewidth=0, zorder=0)
    l1, = ax.plot(tr, Y * 1e6, color=C1, lw=lg.LW, label=lab1)
    ax.set_xlim(0, span_s)
    ax.set_xlabel(r"Time from the start of the record, $t$ (s)")
    ax.set_ylabel("Level relative to its mean (ppm)")
    lg.add_notes(nax, [l1], [lab1], [*setup, r"Lock-in: $\tau$ = 0.1 s, 4 sections, 10 Sa/s",
                                     f"Drift: {b * 3600e6:+.0f} ppm/h", "Shaded: the minute drawn separately"])
    lg.export(fig, "framework_lockin_stab_record")

    win = (t >= w0) & (t < w1)
    tw = t[win] - w0

    def line_removed(v):
        c = np.polyfit(tw, v[win], 1)
        return v[win] - np.polyval(c, tw)
    lw_, pw_ = line_removed(Y), line_removed(TH)
    print(f"\nThe minute drawn (t = {w0:.0f} to {w1:.0f} s, record {w0 - t[0]:.1f} to {w1 - t[0]:.1f} s), each trace with "
          f"its own straight line removed: level rms {lw_.std() * 1e6:.2f} ppm, peak to peak {np.ptp(lw_) * 1e6:.1f} ppm; "
          f"phase rms {pw_.std() * 1e9:.0f} nrad, peak to peak {np.ptp(pw_) * 1e9:.0f} nrad")
    fig = plt.figure(figsize=(6.6, 2 * 1.35 + 0.75), constrained_layout=True)
    axs = fig.subplots(3, 1, height_ratios=[1.35, 1.35, 0.75])
    lim = 8.0
    axs[0].plot(tw, lw_ * 1e6, color=C1, lw=lg.LW)
    for e in events:
        if w0 <= e["t"] < w1:
            axs[0].plot(e["t"] - w0, np.sign(e["peak"]) * (lim - 0.9), marker="v" if e["peak"] > 0 else "^", ms=4,
                        color=lg.COLORS["annotation"], ls="none")
    axs[0].set_ylabel("Level 1 (ppm)")
    pa, = axs[1].plot(tw, pw_ * 1e6, color=C1, lw=lg.LW, label=lab1)
    axs[1].set_ylabel(r"Phase ($\mu$rad)")
    for axk in axs[:2]:
        axk.set_xlim(0, 60)
        axk.set_ylim(-lim, lim)
    axs[0].tick_params(labelbottom=False)
    axs[1].set_xlabel(f"Time from t = {w0 - t[0]:.0f} s of the record (s)")
    axs[2].axis("off")
    mk, = axs[2].plot([], [], marker="v", ms=4, color=lg.COLORS["annotation"], ls="none",
                      label="Event beyond 6 robust sigma")
    lg.add_notes(axs[2], [pa, mk], [pa.get_label(), mk.get_label()], [
        "Each trace with its own straight-line fit over the minute removed;",
        r"one scale for the level (ppm) and the phase ($\mu$rad);",
        f"phase rms {pw_.std() * 1e9:.0f} nrad, level rms {lw_.std() * 1e6:.1f} ppm"], side="bottom", ncol=1)
    lg.export(fig, "framework_lockin_stab_minute")

    taus = ms * TAU0
    nphase = n + 1
    fig = plt.figure(figsize=(3.3 + 3.3 + 2.1, 3.0), constrained_layout=True)
    a1, a2, nax = fig.subplots(1, 3, width_ratios=[3.3, 3.3, 2.1])
    nax.axis("off")
    for axk in (a1, a2):
        axk.axvspan(taus[0] * 0.9, 1.0, color=lg.COLORS["highlight"], alpha=lg.HIGHLIGHT_ALPHA, linewidth=0, zorder=0)
    lohi = np.array([lg.interval68(sv, nphase, m) for sv, m in zip(level, ms)]) * 1e6
    v = level * 1e6
    hl = a1.errorbar(taus, v, yerr=[v - lohi[:, 0], lohi[:, 1] - v], color=C1, lw=lg.LW, marker="o", ms=2.5,
                     elinewidth=0.8, capsize=0)
    hdash, = a1.plot(taus, level_d * 1e6, color=C1, lw=lg.LW, ls=lg.DASH)
    td = taus[taus >= 1.0]
    dline, = a1.plot(td, D * td / math.sqrt(2) * 1e6, color=lg.COLORS["grey_accent"], lw=lg.LW, ls=":")
    a1.set_xscale("log")
    a1.set_yscale("log")
    a1.set_xlabel(r"Averaging time, $\tau$ (s)")
    a1.set_ylabel(r"Allan deviation of the level, $\sigma_y(\tau)$ (ppm)")
    v = phase * 1e9
    lohi = np.array([lg.interval68(sv, nphase, m) for sv, m in zip(phase, ms)]) * 1e9
    a2.errorbar(taus, v, yerr=[v - lohi[:, 0], lohi[:, 1] - v], color=C1, lw=lg.LW, marker="o", ms=2.5,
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
    span = plt.Rectangle((0, 0), 1, 1, color=lg.COLORS["highlight"], alpha=lg.HIGHLIGHT_ALPHA, linewidth=0)
    lg.add_notes(nax, [hl, hdash, dline, span],
                 [lab1, "Linear drift removed", r"Drift, $|D|\,\tau/\sqrt{2}$", "Shaped by the lock-in's filter"],
                 ["Error bars: 68 %, flicker", "degrees of freedom", "(SP 1065, Table 5)"])
    lg.export(fig, "framework_lockin_stab_adev")

    fig = plt.figure(figsize=(4.2 + 2.0, 3.24), constrained_layout=True)
    ax, nax = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    nax.axis("off")
    q1, = ax.plot(tr, (TH - TH.mean()) * 1e6, color=C1, lw=lg.LW, label=lab1)
    ax.set_xlim(0, span_s)
    ax.set_xlabel(r"Time from the start of the record, $t$ (s)")
    ax.set_ylabel(r"Phase relative to its mean, $\theta - \langle\theta\rangle$ ($\mu$rad)")
    lg.add_notes(nax, [q1], [lab1], setup + [
        "Lasting phase steps: " + ("none" if not psteps else str(len(psteps))),
        f"A slip of two USB packets ({n_slip:.0f} frames)",
        f"would step the phase by {math.degrees(slip):+.0f}" + r"$^\circ$,",
        lg.fmt_scientific(abs(slip) / np.ptp(TH)) + " times the span shown"])
    lg.export(fig, "framework_lockin_stab_phase")


if __name__ == "__main__":
    main()
