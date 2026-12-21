"""The user's question on the automatic fit of the E2x2's analog loop (framework_plan.md, Section 118): "isn't 0.04 dB
already very good, or it can still be refined with the same number of pz (not overfitting)". Four checks on the
acquisition of pzfit_auto_loopback.py, each fit made by the gateway's own code (pzfit_check --reply):

1. The closest fit of the dialog's defaults (Max Order to 20 poles and 20 zeros, floor 0) refined again at its own
   orders, as the dialog's Refine does it (Eq. 454, at most 100 evaluations a run), until chi2 falls by less than 0.1 %
   in a run: chi2/nu, the largest deviation per band, the poles in the right half-plane.
2. The roots that fit spends on near-cancelling pairs: each pole whose nearest zero lies within 1 % of the pole's
   modulus, with the change that deleting both makes at most (Eq. 473).
3. The automatic fit at the floor of 1e-3 (Eq. 459) judged as the defaults' fit is: its chi2/nu against the points'
   own noise, floor 0, and its largest deviation per band.
4. Overfitting tested directly: each automatic fit, the defaults and the floor of 1e-3, made again on the
   even-numbered points alone (50 of the 100) and judged on the odd-numbered points it never saw between the lowest
   and the highest point fitted (49; the highest point, 95 kHz, lies beyond them): chi2/nu against the points' own
   noise and the median and largest |H_fit/H - 1|, on the points fitted and on the points held out, also below 50
   kHz alone and per band.

chi2/nu here is Eq. 455, 2/nu times the sum of |H_m - H_fit|^2 / sigma_m^2, with sigma_m = |H_m| max(10^(-SNR/20),
floor) (Eq. 459) and nu = 2M - (P + Z + 1), P and Z counting a pair as two, and nu = 2M for points held out; the script
checks it against the gateway's own value for each fit's own setting.

    python pzfit_auto_refine.py RESULT_JSON PZFIT_CHECK
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pzfit_auto_loopback import BANDS, DEFAULTS, fit, summary  # noqa: E402


def measured(result):
    rows = result["rows"]
    f = np.asarray(rows[0], dtype=float)
    h = 10 ** (np.asarray(rows[1], dtype=float) / 20) * np.exp(1j * np.radians(np.asarray(rows[2], dtype=float)))
    return f, h, np.asarray(rows[10], dtype=float)


def request(f, h, snr):
    return {"f": list(f), "re": list(h.real), "im": list(h.imag), "snr_db": list(snr)}


def expand(roots):
    out = []
    for x, y in roots:
        out += [complex(x, y), complex(x, -y)] if y else [complex(x, 0)]
    return np.asarray(out)


def model(rep, f):
    """Eq. 449 from the reply: K prod(jf - z) / prod(jf - p) exp(-j 2 pi f T), roots in hertz."""
    jf = 1j * np.asarray(f, dtype=float)
    h = np.full(jf.shape, complex(rep["gain"]))
    for z in expand(rep["zeros"]):
        h *= jf - z
    for p in expand(rep["poles"]):
        h /= jf - p
    return h * np.exp(-2j * np.pi * np.asarray(f) * rep["delay"])


def n_params(rep):
    return len(expand(rep["poles"])) + len(expand(rep["zeros"])) + 1


def chi2_nu(f, h, snr, hm, floor, n_par):
    sigma = np.abs(h) * np.maximum(10 ** (-snr / 20), floor)
    return float(2 * np.sum(np.abs(h - hm) ** 2 / sigma ** 2) / (2 * len(f) - n_par))


def per_band(f, h, hm, snr):
    dev = np.abs(hm / h - 1)
    ratio = dev / 10 ** (-snr / 20)
    for lo, hi in BANDS:
        sel = (f >= lo) & (f < hi)
        if not sel.any():
            continue
        r = hm[sel] / h[sel]
        print(f"      {lo:>6g} to {min(hi, f[-1]):>6g} Hz: largest deviation "
              f"{np.max(np.abs(20 * np.log10(np.abs(r)))):.3g} dB and {np.max(np.abs(np.degrees(np.angle(r)))):.3g} deg,"
              f" up to {np.max(ratio[sel]):.3g} times the noise")


def check(rep, f, h, snr, floor):
    hm = model(rep, f)
    synth = np.asarray(rep["synth"]["re"], dtype=float) + 1j * np.asarray(rep["synth"]["im"], dtype=float)
    mine = chi2_nu(f, h, snr, hm, floor, n_params(rep))
    print(f"      (checks: the synthesis from the roots against the gateway's, {np.max(np.abs(hm / synth - 1)):.1e}; "
          f"chi2/nu {mine:.6g} against the gateway's {rep['chi2_nu']:.6g})")
    return hm


def doublets(rep):
    zeros = expand(rep["zeros"])
    out = []
    for x, y in rep["poles"]:
        p = complex(x, y)
        z = zeros[np.argmin(np.abs(zeros - p))]
        d = abs(p - z)
        if d < 0.01 * abs(p):
            out.append((p, z, d / abs(p), 20 * math.log10(1 + d / abs(p.real)) * (2 if y else 1)))
    return out


def main():
    result, exe = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), sys.argv[2]
    f, h, snr = measured(result)
    data = request(f, h, snr)

    print("1. The closest fit of the dialog's defaults, refined again at its own orders:")
    rep = fit(exe, data, DEFAULTS)
    print(f"   the automatic fit: {summary(rep)}")
    hm = check(rep, f, h, snr, 0)
    per_band(f, h, hm, snr)
    first = rep
    for run in range(1, 21):
        start = {"poles": rep["poles"], "zeros": rep["zeros"], "delay": rep["delay"]}
        new = fit(exe, data, DEFAULTS, start)
        drop = 1 - new["chi2_nu"] / rep["chi2_nu"]
        print(f"   Refine {run}: chi2/nu {new['chi2_nu']:.6g} ({100 * drop:.3g} % less)")
        if new["chi2_nu"] < rep["chi2_nu"]:
            rep = new
        if drop < 1e-3:
            break
    print(f"   after the Refines: {summary(rep)}")
    hm = check(rep, f, h, snr, 0)
    per_band(f, h, hm, snr)

    print("\n2. The near-cancelling pairs of the defaults' fit (a pole and its nearest zero within 1 % of the pole's "
          "modulus):")
    pairs = doublets(first)
    for p, z, rel, bound in pairs:
        print(f"   pole {p.real:.6g} {p.imag:+.6g}j Hz, zero {z.real:.6g} {z.imag:+.6g}j Hz: "
              f"{100 * rel:.3g} % apart; deleting both changes the band by at most {bound:.3g} dB (Eq. 473)")
    n_roots = len(expand([r for r in first["poles"]]))
    n_pair = sum(2 if p.imag else 1 for p, *_ in pairs)
    print(f"   {n_pair} of its {n_roots} poles have such a zero")

    print("\n3. The automatic fit at the floor of 1e-3, judged also as the defaults' fit is (floor 0):")
    s3 = dict(DEFAULTS, floor=1e-3)
    rep3 = fit(exe, data, s3)
    print(f"   {summary(rep3)}")
    hm3 = check(rep3, f, h, snr, 1e-3)
    print(f"   chi2/nu against the points' own noise (floor 0): {chi2_nu(f, h, snr, hm3, 0, n_params(rep3)):.4g}")
    per_band(f, h, hm3, snr)

    print("\n4. Each automatic fit made on the even-numbered points and judged on the odd-numbered ones it never saw, "
          "between the lowest and the highest point fitted:")
    even = np.arange(0, len(f), 2)
    odd = np.array([i for i in range(1, len(f), 2) if f[even[0]] < f[i] < f[even[-1]]])
    for name, s in (("defaults, floor 0", DEFAULTS), ("floor 1e-3", s3)):
        rep4 = fit(exe, request(f[even], h[even], snr[even]), s)
        hm4 = model(rep4, f)
        print(f"   {name}: {summary(rep4)}")
        for label, idx, n_par in (("fitted", even, n_params(rep4)), ("held out", odd, 0)):
            dev = np.abs(hm4[idx] / h[idx] - 1)
            c = chi2_nu(f[idx], h[idx], snr[idx], hm4[idx], 0, n_par)
            print(f"      {label:>8}, {len(idx)} points: chi2/nu {c:.4g} against the points' own noise; deviation "
                  f"median {np.median(dev):.2g}, largest {np.max(dev):.2g} "
                  f"({20 * math.log10(1 + np.max(dev)):.3g} dB) at {f[idx][np.argmax(dev)]:g} Hz")
            below = idx[f[idx] < 50e3]
            c50 = chi2_nu(f[below], h[below], snr[below], hm4[below], 0, n_par if label == "fitted" else 0)
            print(f"      {label:>8}, the {len(below)} of them below 50 kHz: chi2/nu {c50:.4g}")
            per_band(f[idx], h[idx], hm4[idx], snr[idx])


if __name__ == "__main__":
    main()
