"""Write the reference values of the calibration's equaliser fit from the Python code (frontend/scm_client/
calibration.py, design_equaliser, and scipy.optimize.least_squares) into gateway/checks/data/eqfit_reference.json, for
gateway/checks/eqfit_check.cpp, which compares the compiled port (calibration_calc.cpp, cal_design_equaliser, and its
least-squares solver lsq_trf.cpp). Run on a desktop computer with the Python gateway's packages, from the repository
root (it takes about half a minute):

    python gateway/tools/eqfit_reference.py

Why runs with rounding noise: least_squares estimates the Jacobian by forward differences with a step of about 1.5e-8,
so a difference of one unit in the last place of a residual becomes a difference of about 1e-8 in the Jacobian, and
the equaliser's fits are ill-conditioned (and at the start of a "taper" fit the shelves have 0 dB gain, where their
frequency and Q have no effect and their gradient is rounding noise alone). Two correct implementations, which round
differently, therefore follow different paths, and Python's own result changes when its arithmetic changes by a few
units in the last place. Each fit and design is run once as it is (the reference) and twice perturbed at the level of
rounding: once with each residual multiplied by (1 + k eps), k a random integer from -2 to 2 drawn afresh for every
element and evaluation (seed 1), which stands for another implementation's rounding, and once with the start of every
least_squares call moved by 1e-12 times max(1, |x0|). Two perturbed runs only sample the spread of Python's results;
the check compares the port with the reference and with this sample.

Contents:
  curves     the curves' points as design_equaliser receives them: a 6 dB shelf above 3 kHz written as the live check
             writes it (calibration_end_to_end_check.py, step 4), a measurement-microphone-like curve, a loopback-like
             curve with a gentle roll-off at both ends and a rippled cheap-microphone curve.
  designs    design_equaliser for combinations of curve, sample rate (44.1, 48, 96 kHz), range rule ("taper", "hold"),
             boost limit (none, 6, 3 dB) and tolerance (0.02, 0.1, 0.5 dB): the sections' kinds, the sos coefficients
             and max_error_db; for the perturbed runs the number of sections, max_error_db and the largest relative
             difference of their coefficients from the reference's (null when the numbers of sections differ).
  shelf_fits the solver alone: the first fit of design_equaliser (the two shelves, max_nfev 200) for a few cases,
             with its grid, target, weights, start and bounds, and least_squares' x, cost, nfev, njev and status; for
             the perturbed runs the cost, nfev and the largest relative difference of x from the reference's.
  exact      least_squares on problems whose residuals are computed with +, -, * and / only, so that NumPy and C++
             round them alike: Rosenbrock's function with bounds, and a rational model fitted to data made beyond the
             upper bounds of two of its parameters, whose fit ends on one bound and on the way twice takes a step
             other than the trust-region step (select_step's reflected or anti-gradient step).
  svd        numpy.linalg.svd's singular values of a fixed ill-conditioned 30 x 6 matrix.
"""
import json
import math
import sys
import types
from pathlib import Path

import numpy as np
from scipy import optimize

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "frontend"))
from scm_client import calibration as C  # noqa: E402

OUT = ROOT / "gateway" / "checks" / "data" / "eqfit_reference.json"
PERTURBATIONS = ("residual noise", "start moved")


def shelf_curve():
    """The live check's curve: a 6 dB shelf above 3 kHz, frequencies written with {:g} and gains with 6 decimals."""
    text = "\n".join(f"{f:g} {6.0 / (1 + (3000.0 / f) ** 4):.6f}" for f in np.geomspace(20, 20000, 40))
    return C.read_curve(text)["points"]


def rounded(f, g, decimals=2):
    return [[float(f"{a:.6g}"), round(float(b), decimals)] for a, b in zip(f, g)]


def measurement_mic_curve():
    """Flat within a few tenths of a dB from 30 Hz to 5 kHz, a second-order roll-off below 10 Hz, a 2 dB rise at
    about 12 kHz and a fall above 18 kHz: the shape of a small measurement microphone's free-field curve."""
    f = np.geomspace(10, 20000, 48)
    g = (-10 * np.log10(1 + (8.0 / f) ** 4) + 2.0 * np.exp(-(np.log2(f / 12000.0) / 0.7) ** 2)
         - 10 * np.log10(1 + (f / 22000.0) ** 6) + 0.15 * np.sin(np.log2(f / 50.0) * 1.3))
    return rounded(f, g)


def loopback_curve():
    """An output wired to an input: a first-order high-pass at 5 Hz and a fourth-order roll-off at 40 kHz, a few
    tenths of a dB down at 20 Hz and at 20 kHz."""
    f = np.geomspace(10, 40000, 40)
    g = -10 * np.log10(1 + (5.0 / f) ** 2) - 10 * np.log10(1 + (f / 40000.0) ** 8)
    return rounded(f, g, 3)


def cheap_mic_curve():
    """A cheap electret microphone: a second-order roll-off at 80 Hz, a 5 dB presence peak at 4.5 kHz, a third-order
    fall above 12 kHz and a ripple of about 1 dB."""
    f = np.geomspace(30, 18000, 60)
    g = (-10 * np.log10(1 + (80.0 / f) ** 4) + 5.0 * np.exp(-(np.log2(f / 4500.0) / 0.6) ** 2)
         - 10 * np.log10(1 + (f / 12000.0) ** 6) + 1.0 * np.sin(np.log2(f / 100.0) * 2.0 * math.pi / 1.5))
    return rounded(f, g)


CURVES = {"shelf": shelf_curve, "measurement_mic": measurement_mic_curve, "loopback": loopback_curve,
          "cheap_mic": cheap_mic_curve}

# (curve, fs, range rule, boost limit or None, tolerance)
DESIGNS = [
    ("shelf", 44100.0, "taper", None, 0.1),
    ("shelf", 48000.0, "taper", None, 0.1),
    ("shelf", 96000.0, "taper", None, 0.1),
    ("shelf", 48000.0, "hold", None, 0.1),
    ("shelf", 44100.0, "taper", 6.0, 0.02),
    ("measurement_mic", 48000.0, "taper", None, 0.1),
    ("measurement_mic", 48000.0, "hold", None, 0.02),
    ("measurement_mic", 44100.0, "taper", 6.0, 0.1),
    ("measurement_mic", 96000.0, "hold", None, 0.5),
    ("measurement_mic", 96000.0, "taper", 3.0, 0.1),
    ("loopback", 48000.0, "taper", None, 0.1),
    ("loopback", 48000.0, "hold", 3.0, 0.1),
    ("loopback", 44100.0, "hold", None, 0.02),
    ("loopback", 96000.0, "taper", 6.0, 0.5),
    ("cheap_mic", 48000.0, "taper", None, 0.1),
    ("cheap_mic", 44100.0, "hold", 3.0, 0.5),
    ("cheap_mic", 96000.0, "taper", None, 0.5),
]

# the solver alone on design_equaliser's first fit: (curve, fs, range rule, boost limit or None)
SHELF_FITS = [
    ("shelf", 44100.0, "taper", None),
    ("shelf", 96000.0, "taper", None),
    ("measurement_mic", 48000.0, "taper", None),
    ("loopback", 96000.0, "taper", 6.0),
    ("cheap_mic", 48000.0, "hold", 3.0),
]


def perturbed_least_squares(kind):
    """least_squares perturbed at the level of rounding. "residual noise": each residual multiplied by (1 + k eps), k
    from -2 to 2 drawn afresh for every element and evaluation (seed 1), the rounding of another implementation.
    "start moved": the start moved up by 1e-12 max(1, |x0|), within the upper bounds."""
    rng = np.random.default_rng(1)
    eps = np.finfo(float).eps

    def lsq(fun, x0, args=(), bounds=None, **kw):
        if kind == "start moved":
            x0 = np.asarray(x0, dtype=float)
            x0 = np.minimum(x0 + 1e-12 * np.maximum(1.0, np.abs(x0)), bounds[1])
            return optimize.least_squares(fun, x0, args=args, bounds=bounds, **kw)

        def noisy(x, *a):
            r = np.asarray(fun(x, *a), dtype=float)
            return r * (1.0 + eps * rng.integers(-2, 3, r.shape))
        return optimize.least_squares(noisy, x0, args=args, bounds=bounds, **kw)

    return lsq


def max_rel_diff(a, b):
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    if a.shape != b.shape:
        return None
    return float(np.max(np.abs(a - b) / np.maximum(1.0, np.abs(b))))


def shelf_fit(points, fs, range_rule, boost_limit_db, lsq=optimize.least_squares, f_cal=1000.0, grid_points=160):
    """design_equaliser's first fit, step by step as there (calibration.py, design_equaliser up to its first
    least_squares call), returning its inputs and least_squares' result."""
    f = np.geomspace(10.0, 0.45 * fs, grid_points)
    t = C.target_db(points, f, f_cal, range_rule, boost_limit_db)
    inside = (f >= points[0][0]) & (f <= points[-1][0])
    weight = np.where(inside, 1.0, 0.3)
    fa = np.append(f, f_cal)
    e1 = np.exp(-2j * np.pi * fa / fs)
    e2 = e1 * e1
    lo_f, hi_f = math.log10(10.0), math.log10(0.49 * fs)
    kinds = ["low_shelf", "high_shelf"]

    def residual(p):
        b0, b1, b2, a1, a2 = (x[:, None] for x in C._coefficients(p, kinds, fs))
        h = np.prod((b0 + b1 * e1 + b2 * e2) / (1.0 + a1 * e1 + a2 * e2), axis=0)
        m = 20.0 * np.log10(np.maximum(np.abs(h), 1e-12))
        r = m[:-1] - m[-1]
        out = weight * (r - t)
        if boost_limit_db is None:
            return out
        return np.concatenate([out, 10.0 * np.maximum(r - float(boost_limit_db), 0.0)])

    lb = np.tile([lo_f, -30.0, math.log10(0.2)], 2)
    ub = np.tile([hi_f, 30.0, math.log10(20.0)], 2)
    p0 = np.array([math.log10(max(points[0][0], 20.0)), float(np.clip(t[0], -29, 29)), math.log10(0.707),
                   math.log10(min(points[-1][0], 0.4 * fs)), float(np.clip(t[-1], -29, 29)), math.log10(0.707)])
    res = lsq(residual, p0, bounds=(lb, ub), max_nfev=200)
    return {"fs": fs, "f_cal": f_cal, "range_rule": range_rule, "boost_limit_db": boost_limit_db,
            "f": f.tolist(), "target_db": t.tolist(), "weight": weight.tolist(), "x0": p0.tolist(),
            "lb": lb.tolist(), "ub": ub.tolist(), "x": res.x.tolist(), "cost": float(res.cost),
            "nfev": int(res.nfev), "njev": int(res.njev), "status": int(res.status)}


def exact_problems():
    """least_squares where NumPy and C++ round the residuals alike (+, -, *, / only)."""
    def rosenbrock(x):
        return np.array([10.0 * (x[1] - x[0] * x[0]), 1.0 - x[0]])

    t = np.arange(20) / 4.0
    y = 2.0 / (1.0 + 0.5 * t) + 0.3 * t + 0.01 * ((np.arange(20) * 7) % 5 - 2)

    def rational(x):  # data made with (2, 0.5, 0.3), beyond the upper bounds of x[0] and x[2]
        return x[0] / (1.0 + x[1] * t) + x[2] * t - y

    out = []
    for name, fun, x0, lb, ub in [
        ("rosenbrock", rosenbrock, [2.0, 2.0], [-5.0, 1.5], [5.0, 10.0]),
        ("rosenbrock", rosenbrock, [-1.2, 1.0], [-2.0, -2.0], [0.5, 3.0]),
        ("rational", rational, [1.0, 1.0, 0.0], [0.0, 0.0, -1.0], [1.5, 2.0, 0.2]),
    ]:
        res = optimize.least_squares(fun, np.array(x0), bounds=(lb, ub))
        out.append({"problem": name, "x0": x0, "lb": lb, "ub": ub, "x": res.x.tolist(), "cost": float(res.cost),
                    "nfev": int(res.nfev), "njev": int(res.njev), "status": int(res.status)})
    out[-1]["t"] = t.tolist()
    out[-1]["y"] = y.tolist()
    return out


def svd_case():
    rng = np.random.default_rng(12345)
    a = rng.standard_normal((30, 6)) * np.logspace(0, -7, 6)  # column scales down to 1e-7
    a = a @ np.linalg.qr(rng.standard_normal((6, 6)))[0]       # mixed, so that the columns are not orthogonal
    s = np.linalg.svd(a, compute_uv=False)
    return {"m": 30, "n": 6, "a": a.ravel().tolist(), "s": s.tolist()}


def main():
    curves = {name: make() for name, make in CURVES.items()}
    designs = []
    for name, fs, rule, blim, tol in DESIGNS:
        d = C.design_equaliser(curves[name], fs, 1000.0, rule, blim, tol)
        entry = {"curve": name, "fs": fs, "range_rule": rule, "boost_limit_db": blim, "tolerance_db": tol,
                 "kinds": list(d["kinds"]), "sos": np.asarray(d["sos"]).tolist(),
                 "max_error_db": float(d["max_error_db"]), "noisy": []}
        for kind in PERTURBATIONS:
            C.optimize = types.SimpleNamespace(least_squares=perturbed_least_squares(kind))
            try:
                dn = C.design_equaliser(curves[name], fs, 1000.0, rule, blim, tol)
            finally:
                C.optimize = optimize
            entry["noisy"].append({"perturbation": kind, "biquads": len(dn["kinds"]),
                                   "max_error_db": float(dn["max_error_db"]),
                                   "sos_rel_diff": max_rel_diff(dn["sos"], d["sos"])})
        designs.append(entry)
        print(f"{name:16s} fs {fs:6.0f} {rule:5s} limit {blim} tol {tol}: {len(d['kinds'])} biquads, max error "
              f"{d['max_error_db']:.4f} dB; perturbed "
              + ", ".join(f"{e['biquads']} ({e['max_error_db']:.4f} dB)" for e in entry["noisy"]))
    fits = []
    for n, fs, rule, blim in SHELF_FITS:
        r = shelf_fit(curves[n], fs, rule, blim)
        r["noisy"] = []
        for kind in PERTURBATIONS:
            rn = shelf_fit(curves[n], fs, rule, blim, lsq=perturbed_least_squares(kind))
            r["noisy"].append({"perturbation": kind, "cost": rn["cost"], "nfev": rn["nfev"],
                               "x_rel_diff": max_rel_diff(rn["x"], r["x"])})
        fits.append(r)
        print(f"two shelves, {n} fs {fs:.0f}: cost {r['cost']:.6g}, nfev {r['nfev']}, status {r['status']}; "
              "perturbed " + ", ".join(f"cost {e['cost']:.6g} nfev {e['nfev']}" for e in r["noisy"]))
    data = {"curves": curves, "designs": designs, "shelf_fits": fits, "exact": exact_problems(), "svd": svd_case()}
    OUT.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
