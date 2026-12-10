"""Figures and numbers of the section on a map of poles and zeros for measured responses (framework_plan.md).
  framework_mpz_fit: a synthetic FRA result (a first-order high-pass at 20 Hz times a resonance at 1 kHz with Q 5,
      behind a residual delay of 0.25 ms, with 1 % noise, at 128 points from 20 Hz to 20 kHz) fitted by a rational
      model in s, once taking the delay as part of the device and once with the delay fitted as well; magnitude and
      phase of the data and both fits, and both fits' roots in the s-plane in hertz with a logarithmic radius (the
      editor's map).
  framework_mpz_gateway: the fit in the gateway, on the FRA page (suggested).
  framework_mpz_page: the fit in the page's script, as Tonebench does it (alternative).
The numbers of the section's equations are printed: the conditioning of the linear least-squares problem with and
without the frequency normalised, the fits' roots against the device's, the residuals, the delay found.
Diagrams with flow_style.py (the layout check must pass); the plot in the style of the plotting guide.
Run:  python fig_measured_polezero.py
"""
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
RNG = np.random.default_rng(20261210)

# ---- the device and the measurement ----------------------------------------------------------------------------------
F_H, F_0, Q_0, T_RES = 20.0, 1000.0, 5.0, 0.25e-3
NOISE = 0.01  # relative, per point (-40 dB)
F = np.geomspace(20.0, 20000.0, 128)  # the FRA's largest stepped sine


def device(f):
    s = 2j * np.pi * f
    wh, w0 = 2 * np.pi * F_H, 2 * np.pi * F_0
    return s / (s + wh) * w0 ** 2 / (s * s + w0 / Q_0 * s + w0 * w0)


def measured():
    h = device(F) * np.exp(-2j * np.pi * F * T_RES)
    n = NOISE * np.abs(h) * (RNG.standard_normal(F.size) + 1j * RNG.standard_normal(F.size)) / math.sqrt(2)
    return h + n


# ---- the fit: Levy's linear least squares, Sanathanan-Koerner reweighting, frequency normalised ------------------------
def levy_sk(f, h, nb, na, w0, iters=12, weight=None):
    """Fit N(s')/D(s'), s' = j 2 pi f / w0, numerator of degree nb, denominator of degree na with D's constant term 1:
    minimise sum |N - h D|^2 / |D_prev|^2 (Sanathanan-Koerner), starting from Levy's unweighted problem. Returns
    (b, a) in powers of s' (ascending), and the condition number of the last design matrix."""
    sp = 2j * np.pi * f / w0
    wt = np.ones(f.size) if weight is None else np.asarray(weight, float)
    dprev = np.ones(f.size, complex)
    cond = 0.0
    for _ in range(iters):
        cols = [sp ** k for k in range(nb + 1)] + [-h * sp ** k for k in range(1, na + 1)]
        A = np.stack(cols, axis=1) / dprev[:, None] * np.sqrt(wt)[:, None]
        rhs = h / dprev * np.sqrt(wt)
        Ar = np.vstack([A.real, A.imag])
        rr = np.concatenate([rhs.real, rhs.imag])
        cond = np.linalg.cond(Ar)
        x, *_ = np.linalg.lstsq(Ar, rr, rcond=None)
        b = x[:nb + 1]
        a = np.concatenate([[1.0], x[nb + 1:]])
        dprev = np.polyval(a[::-1], sp)
    return b, a, cond


def model(f, b, a, w0, t=0.0):
    sp = 2j * np.pi * f / w0
    return np.polyval(b[::-1], sp) / np.polyval(a[::-1], sp) * np.exp(-2j * np.pi * f * t)


def residual(f, h, b, a, w0, t):
    """rms of the relative complex error |h - model| / |h|."""
    return float(np.sqrt(np.mean(np.abs(h - model(f, b, a, w0, t)) ** 2 / np.abs(h) ** 2)))


def fit_with_delay(f, h, nb, na, w0, t_max=1e-3):
    """The delay T scanned over -t_max .. t_max, each T fitted by levy_sk on h e^{j omega T}, then refined by golden
    section around the best scan point; returns (b, a, T, residual)."""
    def at(t):
        b, a, _ = levy_sk(f, h * np.exp(2j * np.pi * f * t), nb, na, w0)
        return residual(f, h, b, a, w0, t), b, a
    ts = np.linspace(-t_max, t_max, 81)
    rs = [at(t)[0] for t in ts]
    k = int(np.argmin(rs))
    lo, hi = ts[max(k - 1, 0)], ts[min(k + 1, len(ts) - 1)]
    g = (math.sqrt(5) - 1) / 2
    c, d = hi - g * (hi - lo), lo + g * (hi - lo)
    for _ in range(40):
        if at(c)[0] < at(d)[0]:
            hi = d
        else:
            lo = c
        c, d = hi - g * (hi - lo), lo + g * (hi - lo)
    t = (lo + hi) / 2
    r, b, a = at(t)
    return b, a, t, r


def roots_hz(b, a, w0):
    """Zeros and poles in s / 2 pi (Hz) of N(s')/D(s'), s' = s / w0."""
    z = np.roots(np.trim_zeros(b[::-1], "f")) * w0 / (2 * np.pi) if np.count_nonzero(b[1:]) else np.zeros(0)
    p = np.roots(a[::-1]) * w0 / (2 * np.pi)
    return z, p


def natural(r):
    """f_n (Hz) and Q of a root r in s / 2 pi."""
    fn = abs(r)
    q = fn / (-2 * r.real) if r.real < 0 and abs(r.imag) > 1e-9 * fn else None
    return fn, q


def numbers(h):
    fmin, fmax = F[0], F[-1]
    w0 = 2 * np.pi * math.sqrt(fmin * fmax)
    print(f"Normalising frequency: omega_0 = 2 pi sqrt({fmin:g} x {fmax:g}) = 2 pi x {w0 / (2 * np.pi):.2f} Hz")
    for n in (3, 5):
        _, _, c1 = levy_sk(F, h, n, n, 1.0, iters=1)
        _, _, c2 = levy_sk(F, h, n, n, w0, iters=1)
        print(f"  order {n}/{n}: condition of Levy's design matrix, s in rad/s: {c1:.3g}; normalised: {c2:.3g}")
        print(f"    largest power of the unnormalised s: (2 pi {fmax:g})^{n} = {(2 * np.pi * fmax) ** n:.3g}; "
              f"of the normalised: (fmax / f0)^{n} = {(fmax / math.sqrt(fmin * fmax)) ** n:.3g}")
    nb, na = 3, 3
    b0, a0, _ = levy_sk(F, h, nb, na, w0)
    r0 = residual(F, h, b0, a0, w0, 0.0)
    b1, a1, t1, r1 = fit_with_delay(F, h, nb, na, w0)
    print(f"Fit of order {nb}/{na}, delay taken as part of the device: rms relative residual {r0:.4f}")
    z0, p0 = roots_hz(b0, a0, w0)
    print("  poles (Hz):", "; ".join(f"{p.real:.2f}{p.imag:+.2f}j" for p in p0))
    print("  zeros (Hz):", "; ".join(f"{z.real:.2f}{z.imag:+.2f}j" for z in z0))
    print(f"  poles right of the frequency axis: {int(np.sum(p0.real > 0))}; zeros: {int(np.sum(z0.real > 0))}")
    print(f"Fit of order {nb}/{na} with the delay fitted: T = {t1 * 1e3:.4f} ms (device {T_RES * 1e3:g} ms), rms relative "
          f"residual {r1:.4f} (noise {NOISE:g})")
    z1, p1 = roots_hz(b1, a1, w0)
    print("  poles (Hz):", "; ".join(f"{p.real:.3f}{p.imag:+.3f}j" for p in p1))
    print("  zeros (Hz):", "; ".join(f"{z.real:.3f}{z.imag:+.3f}j" for z in z1))
    for p in p1:
        if p.imag >= 0:
            fn, q = natural(p)
            print(f"    pole f_n = {fn:.3f} Hz" + (f", Q = {q:.4f}" if q else " (real)"))
    print(f"  device: high-pass pole at {F_H:g} Hz (real), resonance at {F_0:g} Hz with Q {Q_0:g}; zero at 0 Hz")
    # The device's own orders, numerator 1 and denominator 3, with the delay fitted: no root to spare.
    b2, a2, t2, r2 = fit_with_delay(F, h, 1, 3, w0)
    z2, p2 = roots_hz(b2, a2, w0)
    print(f"Fit of order 1/3 with the delay fitted: T = {t2 * 1e3:.4f} ms, rms relative residual {r2:.4f}")
    print("  poles (Hz):", "; ".join(f"{p.real:.3f}{p.imag:+.3f}j" for p in p2))
    print("  zeros (Hz):", "; ".join(f"{z.real:.4f}{z.imag:+.4f}j" for z in z2))
    for p in p2:
        if p.imag >= 0:
            fn, q = natural(p)
            print(f"    pole f_n = {fn:.3f} Hz" + (f", Q = {q:.4f}" if q else " (real)"))
    return (b0, a0, r0), (b2, a2, t2, r2), w0


# ---- the figure ----------------------------------------------------------------------------------------------------------
def logpolar(r_hz, f_top=20000.0, f_min=0.1):
    """The editor's map: a root s / 2 pi at radius log10(|s| / f_min) / log10(f_top / f_min), at its own angle."""
    rad = np.abs(r_hz)
    rho = np.where(rad > f_min, np.log10(np.maximum(rad, f_min) / f_min) / math.log10(f_top / f_min), 0.0)
    ang = np.angle(r_hz)
    return rho * np.cos(ang), rho * np.sin(ang)


def fit_figure(h, fit0, fit1, w0):
    flow_style.configure()
    b0, a0, r0 = fit0
    b1, a1, t1, r1 = fit1
    fd = np.geomspace(20.0, 20000.0, 600)
    fig = plt.figure(figsize=(3.6 + 3.0 + 2.0, 3.6), constrained_layout=True)
    gs = fig.add_gridspec(2, 3, width_ratios=[3.6, 3.0, 2.0])
    am, ap, az = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[1, 0]), fig.add_subplot(gs[:, 1])
    notes = fig.add_subplot(gs[:, 2])
    notes.axis("off")
    c_data, c0, c1 = COLORS["neutral"], COLORS["warm_accent"], COLORS["primary"]
    m0 = model(fd, b0, a0, w0)
    m1 = model(fd, b1, a1, w0, t1)
    am.semilogx(F, 20 * np.log10(np.abs(h)), "o", markersize=2.0, color=c_data, label="Measured (synthetic)")
    am.semilogx(fd, 20 * np.log10(np.abs(m0)), color=c0, linewidth=1.5, linestyle=(0, (5, 2)),
                label="Fit, delay in the device")
    am.semilogx(fd, 20 * np.log10(np.abs(m1)), color=c1, linewidth=1.5, label="Fit with the delay")
    am.set_ylabel("Magnitude (dB)")
    am.tick_params(labelbottom=False)
    unwrap = lambda x: np.degrees(np.unwrap(np.angle(x)))
    ap.semilogx(F, unwrap(h), "o", markersize=2.0, color=c_data)
    ap.semilogx(fd, unwrap(m0), color=c0, linewidth=1.5, linestyle=(0, (5, 2)))
    ap.semilogx(fd, unwrap(m1), color=c1, linewidth=1.5)
    ap.set_xlabel("Frequency (Hz)")
    ap.set_ylabel("Phase (degrees)")
    # the map
    t = np.linspace(0, 2 * np.pi, 361)
    for f_ring in (1, 10, 100, 1000, 10000):
        rr = math.log10(f_ring / 0.1) / math.log10(20000 / 0.1)
        az.plot(rr * np.cos(t), rr * np.sin(t), color=COLORS["annotation"], linewidth=0.5)
        az.text(rr * math.cos(math.pi / 4) + 0.02, rr * math.sin(math.pi / 4), f"{f_ring:g} Hz" if f_ring < 1000
                else f"{f_ring / 1000:g} kHz", color=COLORS["text"])
    az.axhline(0, color=COLORS["annotation"], linewidth=0.6)
    az.axvline(0, color=COLORS["annotation"], linewidth=0.6)
    true_p = np.array([-F_H, F_0 / (2 * Q_0) * -1 + 1j * F_0 * math.sqrt(1 - 1 / (4 * Q_0 ** 2)),
                       -F_0 / (2 * Q_0) - 1j * F_0 * math.sqrt(1 - 1 / (4 * Q_0 ** 2))])
    z0, p0 = roots_hz(b0, a0, w0)
    z1, p1 = roots_hz(b1, a1, w0)
    for pts, col, mk, lab, ms in ((true_p, COLORS["cool_accent"], "s", "Device's poles", 6),
                                  (p1, c1, "x", "Poles, fit with the delay", 6),
                                  (z1, c1, "o", "Zeros, fit with the delay", 5),
                                  (p0, c0, "+", "Poles, delay in the device", 7),
                                  (z0, c0, "D", "Zeros, delay in the device", 4)):
        x, y = logpolar(pts)
        face = "none" if mk in ("s", "o", "D") else col
        az.plot(x, y, mk, markersize=ms, markerfacecolor=face, markeredgecolor=col, color=col, linestyle="none",
                markeredgewidth=1.0, label=lab)
    az.set_aspect("equal")
    az.set_xlim(-1.08, 1.08)
    az.set_ylim(-1.08, 1.08)
    az.set_xticks([])
    az.set_yticks([])
    az.set_title("s-plane, log radius", loc="left")
    handles = am.get_legend_handles_labels()[0] + az.get_legend_handles_labels()[0]
    labels = am.get_legend_handles_labels()[1] + az.get_legend_handles_labels()[1]
    leg = notes.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, borderpad=0.0)
    lines = ["Orders: 3/3 without, 1/3 with", "the delay; 128 points",
             r"Noise 1 %; delay 0.25 ms",
             f"Delay in the device: rms {r0:.3f}",
             f"With the delay: rms {r1:.4f},",
             f"T = {t1 * 1e3:.3f} ms"]
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)
    stem = FIG / "framework_mpz_fit"
    fig.savefig(stem.with_suffix(".png"), dpi=600)
    fig.savefig(stem.with_suffix(".pdf"))
    plt.close(fig)


# ---- the designs -----------------------------------------------------------------------------------------------------
flow_style.ROLES.clear()
flow_style.ROLES.update({
    "hw": ("Audio interface", COLORS["neutral"], "#FFFFFF", "-"),
    "native": ("As built", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "new": ("New", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    "ui": ("Shared with the filter editor", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "cost": ("Consequence", COLORS["grey_accent"], "#FFFFFF", ":"),
})
flow_style.LINES["data"] = ("Response or model",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Settings",) + flow_style.LINES["control"][1:]
GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.30, gap_y=0.46, legend_rows=2, legend_ncol=3)


def chain(d, keys, **kw):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b, **kw)


def gateway_design():
    d = Diagram(cols=5, rows=2, verdict="Suggested: the gateway fits the FRA result with NumPy; the page draws the "
                                         "fit, the map and the list", verdict_kind="open", **GRID)
    d.block("fra", 0, 0, "FRA result", ["H at each point,", "coherence"], role="native")
    d.block("fit", 1, 0, "Gateway fit", ["order, band,", "delay; Levy,", "SK reweighting"], role="new")
    d.block("msg", 2, 0, "Model message", ["poles, zeros,", "delay, residual"], role="new")
    d.block("page", 3, 0, "FRA page", ["fit on the Bode", "plot, residual"], role="new")
    d.block("map", 4, 0, "polezero.js", ["the map and", "the list"], role="ui")
    chain(d, ["fra", "fit", "msg", "page", "map"])
    d.block("set", 1, 1, "Settings", ["from the page's", "Model box"], role="new")
    d.link("set", "fit", sa="t", sb="b", kind="control")
    d.block("one", 2, 1, "One fit", ["also for files,", "exports and", "checks in Python"], role="cost")
    d.link("msg", "one", sa="b", sb="t", kind="optional")
    return d


def page_design():
    d = Diagram(cols=5, rows=2, verdict="Alternative: the page's script fits the response it has, as Tonebench "
                                         "does", verdict_kind="open", **GRID)
    d.block("fra", 0, 0, "FRA result", ["H at each point,", "coherence"], role="native")
    d.block("msg", 1, 0, "fra_result", ["as now"], role="native")
    d.block("fit", 2, 0, "Page fit", ["fra_math.js:", "Levy,", "SK reweighting"], role="new")
    d.block("page", 3, 0, "FRA page", ["fit on the Bode", "plot, residual"], role="new")
    d.block("map", 4, 0, "polezero.js", ["the map and", "the list"], role="ui")
    chain(d, ["fra", "msg", "fit", "page", "map"])
    d.block("two", 2, 1, "Two codes", ["a JavaScript fit", "beside the Python", "checks' fit"], role="cost")
    d.link("fit", "two", sa="b", sb="t", kind="optional")
    return d


DIAGRAMS = {"framework_mpz_gateway": gateway_design, "framework_mpz_page": page_design}

if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    h_meas = measured()
    fit0_, fit1_, w0_ = numbers(h_meas)
    fit_figure(h_meas, fit0_, fit1_, w0_)
    print("saved framework_mpz_fit")
    print("total problems:", total)
