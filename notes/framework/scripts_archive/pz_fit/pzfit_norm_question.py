"""Should the curve fit take a measurement normalized at 1 kHz? Response A of plan Section 111.3 (the reference's
points with each one's SNR, gateway/checks/data/pzfit_reference.json) fitted by the gateway's own code
(`pzfit_check --reply`) with the dialog's defaults, in three forms:

  1. as measured (what the dialog fits);
  2. divided by the magnitude of its value at 1 kHz only;
  3. divided by its complex value at 1 kHz, gain and phase, as the 1k Norm switch shows it.

The value at 1 kHz is interpolated in log f between the two points around it, the gain in dB and the unwrapped phase,
as the page does (fra_math.js). Each form is fitted with the delay entered as A's 0.25 ms and with the delay fitted.
Prints each fit's outcome, orders, chi2/nu, gain, delay and roots (a pair by its frequency and Q), and the phase of
each form at the lowest and the highest point.

    python pzfit_norm_question.py PZFIT_CHECK
"""
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REF = HERE.parents[3] / "gateway" / "checks" / "data" / "pzfit_reference.json"


def value_at_1k(f, h):
    """H at 1 kHz: the gain in dB and the unwrapped phase interpolated in log f between the points around it."""
    lf = np.log(f)
    db = 20 * np.log10(np.abs(h))
    ph = np.unwrap(np.angle(h))
    g = np.interp(np.log(1000.0), lf, db)
    p = np.interp(np.log(1000.0), lf, ph)
    return 10 ** (g / 20) * np.exp(1j * p)


def root_text(r):
    re, im = r
    if im == 0:
        return f"{-re:.4g} Hz real" if re < 0 else f"{re:.4g} Hz real, right half-plane"
    w = math.hypot(re, im)
    side = "" if re < 0 else ", right half-plane"
    return f"{w:.5g} Hz, Q {w / (2 * abs(re)):.4g}{side}"


def fit(exe, f, h, snr, settings, tmp, tag):
    req = {"type": "fra", "action": "fit", "id": 1, "f": list(f), "re": list(h.real), "im": list(h.imag),
           "snr_db": list(snr), "settings": settings}
    rq, rp = tmp / f"{tag}_request.json", tmp / f"{tag}_reply.json"
    rq.write_text(json.dumps(req), encoding="utf-8")
    subprocess.run([exe, "--reply", str(rq), str(rp)], check=True)
    return json.loads(rp.read_text(encoding="utf-8"))


def main():
    exe = sys.argv[1]
    ref = json.loads(REF.read_text(encoding="utf-8"))
    a = ref["cases"]["A"]
    f = np.array(a["f"], float)
    h = np.array(a["re"], float) + 1j * np.array(a["im"], float)
    snr = np.array(a["snr_db"], float)
    base = dict(ref["fits"][0]["settings"])  # "A, delay entered": Max Order 20/20, chi2 k = 3, SNR weights
    c = value_at_1k(f, h)
    print(f"response A: {len(f)} points from {f[0]:g} to {f[-1]:g} Hz; its value at 1 kHz {abs(c):.6g} "
          f"({20 * math.log10(abs(c)):.3f} dB) at {math.degrees(math.atan2(c.imag, c.real)):.3f} degrees")
    forms = [("as measured", h), ("magnitude at 1 kHz divided out", h / abs(c)),
             ("gain and phase at 1 kHz divided out (1k Norm)", h / c)]
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for name, data in forms:
            lo, hi = math.degrees(np.angle(data[0])), math.degrees(np.angle(data[-1]))
            print(f"\n== {name}: phase {lo:.2f} degrees at {f[0]:g} Hz, {hi:.2f} at {f[-1]:g} Hz")
            for delay in ("entered", "fitted"):
                s = dict(base, delay_mode=delay)
                rep = fit(exe, f, data, snr, s, tmp, f"{name[:4]}_{delay}")
                if not rep.get("ok"):
                    print(f"  delay {delay}: error {rep.get('error')}")
                    continue
                print(f"  delay {delay}: {rep['why']}, {rep['free_poles']} poles and {rep['free_zeros']} zeros, "
                      f"chi2/nu {rep['chi2_nu']:.4g}, {len(rep['steps'])} fits, gain K {rep['gain']:.6g}, "
                      f"delay {rep['delay'] * 1e3:.4f} ms")
                print("    poles: " + "; ".join(root_text(r) for r in rep["poles"]))
                print("    zeros: " + ("; ".join(root_text(r) for r in rep["zeros"]) or "none"))
        # the same response with its 0.25 ms delay taken out: its phase at 1 kHz is then near -90 degrees, a rotation
        # that no sign of the gain gives
        h0 = h * np.exp(2j * np.pi * f * 0.25e-3)
        c0 = value_at_1k(f, h0)
        print(f"\nresponse A without its delay: its value at 1 kHz at {math.degrees(math.atan2(c0.imag, c0.real)):.3f} "
              "degrees")
        for name, data in (("without the delay, as measured", h0), ("without the delay, 1k Norm", h0 / c0)):
            lo, hi = math.degrees(np.angle(data[0])), math.degrees(np.angle(data[-1]))
            print(f"\n== {name}: phase {lo:.2f} degrees at {f[0]:g} Hz, {hi:.2f} at {f[-1]:g} Hz")
            for delay in ("none", "fitted"):
                s = dict(base, delay_mode=delay, delay=0.0)
                rep = fit(exe, f, data, snr, s, tmp, f"nd_{name[-4:]}_{delay}")
                if not rep.get("ok"):
                    print(f"  delay {delay}: error {rep.get('error')}")
                    continue
                print(f"  delay {delay}: {rep['why']}, {rep['free_poles']} poles and {rep['free_zeros']} zeros, "
                      f"chi2/nu {rep['chi2_nu']:.4g}, {len(rep['steps'])} fits, gain K {rep['gain']:.6g}, "
                      f"delay {rep['delay'] * 1e3:.4f} ms")
                print("    poles: " + "; ".join(root_text(r) for r in rep["poles"]))
                print("    zeros: " + ("; ".join(root_text(r) for r in rep["zeros"]) or "none"))


if __name__ == "__main__":
    main()
