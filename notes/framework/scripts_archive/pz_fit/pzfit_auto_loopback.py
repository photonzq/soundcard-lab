"""The automatic fit on a simple measured case, and why it fails (framework_plan.md, Section 118; the user: "let's do a
full automatic pole fitting, if it fails, we should consider our model needs improvement (or larger tolerance)"). The
case is the E2x2's analog loop, line output 1 cabled to line input 1 at 192 kHz, measured by stepped sine from 1 Hz to
95 kHz (pzfit_loopback_live.py; the result in the ignored research_records/pz_fit/local/).

1. The automatic fit with the dialog's defaults (Max Order to 20 poles and 20 zeros, the test of Eq. 456 with k = 3,
   weights from each point's SNR, floor 0, no delay, all points), by the gateway's own code (pzfit_check --reply).
2. Where its closest fit leaves the data: per point the deviation |H_fit/H - 1| against the point's relative noise
   10^(-SNR/20) (Eq. 459 with no floor), and per band the largest deviation in dB and degrees, the largest ratio and
   the points beyond three times their noise.
3. The automatic fit again with the tolerance raised, the floor of Eq. 459 from 1e-4 to 1e-2, without and with the
   delay fitted: the outcome, the orders, chi2/nu and the poles in the right half-plane, which make a model unstable as
   a causal system.
4. Whether a stable model lies near each passing fit: every pole moved to the left half-plane (its real part's sign
   changed, its frequency kept) and the table refined from there as the dialog's Refine does (Eq. 454).

    python pzfit_auto_loopback.py RESULT_JSON PZFIT_CHECK
"""
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

DEFAULTS = dict(mode="max", poles=20, zeros=20, test="chi2", k=3, s0=2, weights="snr", floor=0, delay_mode="none",
                delay=0, f_lo=None, f_hi=None, cancel=False, fixed_poles=[], fixed_zeros=[])
BANDS = [(0, 20), (20, 2000), (2000, 20000), (20000, 40000), (40000, 1e9)]


def fit(exe, data, settings, start=None):
    q = {"type": "fra", "action": "fit", "id": 1, **data, "settings": settings}
    if start:
        q["start"] = start
    with tempfile.TemporaryDirectory() as d:
        a, b = Path(d) / "q.json", Path(d) / "a.json"
        a.write_text(json.dumps(q), encoding="utf-8")
        subprocess.run([exe, "--reply", str(a), str(b)], check=True, capture_output=True)
        return json.loads(b.read_text(encoding="utf-8"))


def summary(rep):
    n_p = sum(2 if y else 1 for _, y in rep["poles"])
    n_z = sum(2 if y else 1 for _, y in rep["zeros"])
    rhp = sum(2 if y else 1 for x, y in rep["poles"] if x > 0)
    text = (f"{rep['why']}, {n_p} poles and {n_z} zeros, chi2/nu {rep['chi2_nu']:.4g}, T {rep['delay']:.3g} s, "
            f"{rhp} poles in the right half-plane")
    where = rhp_poles(rep)
    return text + (f"\n      (at {where})" if where else "")


def hz(v):
    return f"{v / 1e3:.4g} kHz" if abs(v) >= 1e3 else f"{v:.4g} Hz"


def rhp_poles(rep):
    """Each pole in the right half-plane in hertz: a real one by its value, a pair by its real and imaginary parts,
    its modulus and |Q| = |p| / (2 |Re p|)."""
    out = []
    for x, y in rep["poles"]:
        if x <= 0:
            continue
        if y:
            m = math.hypot(x, y)
            out.append(f"+{hz(x)} +- j{hz(y)}, |p| {hz(m)}, |Q| {m / (2 * x):.3g}")
        else:
            out.append(f"+{hz(x)}")
    return "; ".join(out)


def main():
    result, exe = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), sys.argv[2]
    rows = result["rows"]
    f = np.asarray(rows[0], dtype=float)
    h = 10 ** (np.asarray(rows[1], dtype=float) / 20) * np.exp(1j * np.radians(np.asarray(rows[2], dtype=float)))
    snr = np.asarray(rows[10], dtype=float)
    data = {"f": list(f), "re": list(h.real), "im": list(h.imag), "snr_db": list(snr)}
    print(f"The acquisition: {len(f)} points from {f[0]:g} to {f[-1]:g} Hz at {result['sample_rate']:g} Hz, "
          f"{result['level_dbfs']} dBFS; SNR {snr.min():.1f} to {snr.max():.1f} dB, so a point's relative noise is "
          f"{10 ** (-snr.max() / 20):.2g} to {10 ** (-snr.min() / 20):.2g} "
          f"({20 * math.log10(1 + 10 ** (-snr.max() / 20)):.2g} to {20 * math.log10(1 + 10 ** (-snr.min() / 20)):.2g} dB)")

    rep = fit(exe, data, DEFAULTS)
    print(f"\n1. The automatic fit with the dialog's defaults: {summary(rep)}")
    hm = np.asarray(rep["synth"]["re"], dtype=float) + 1j * np.asarray(rep["synth"]["im"], dtype=float)
    dev = np.abs(hm / h - 1)
    noise = 10 ** (-snr / 20)
    ratio = dev / noise
    print("\n2. Where its closest fit leaves the data (each point's deviation |H_fit/H - 1| against its relative noise):")
    for lo, hi in BANDS:
        sel = (f >= lo) & (f < hi)
        if not sel.any():
            continue
        r = hm[sel] / h[sel]
        print(f"   {lo:>6g} to {min(hi, f[-1]):>6g} Hz, {sel.sum():3d} points: largest deviation "
              f"{np.max(np.abs(20 * np.log10(np.abs(r)))):.3g} dB and {np.max(np.abs(np.degrees(np.angle(r)))):.3g} deg; "
              f"noise {np.median(noise[sel]):.2g} (median); deviation over noise up to {np.max(ratio[sel]):.3g}, "
              f"{int(np.sum(ratio[sel] > 3))} points beyond 3")

    print("\n3. The automatic fit with the tolerance raised (the floor of Eq. 459), without and with the delay fitted:")
    passing = []
    for floor in (1e-4, 3e-4, 1e-3, 3e-3, 1e-2):
        for delay in ("none", "fitted"):
            s = dict(DEFAULTS, floor=floor, delay_mode=delay)
            rep = fit(exe, data, s)
            print(f"   floor {floor:g}, delay {delay}: {summary(rep)}")
            if rep["why"] == "good":
                passing.append((floor, delay, s, rep))

    print("\n4. Each passing fit with every pole moved to the left half-plane, then refined (the dialog's Refine):")
    for floor, delay, s, rep in passing:
        flipped = [[-abs(x), y] for x, y in rep["poles"]]
        ref = fit(exe, data, s, {"poles": flipped, "zeros": rep["zeros"], "delay": rep["delay"]})
        print(f"   floor {floor:g}, delay {delay}: {summary(ref)}")


if __name__ == "__main__":
    main()
