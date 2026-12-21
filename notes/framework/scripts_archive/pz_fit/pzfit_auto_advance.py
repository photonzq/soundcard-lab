"""Whether the right-half-plane poles of the automatic fit of the E2x2's analog loop stand for a time advance
(framework_plan.md, Section 118). From 16 to 50 kHz the measured gain droops while the phase leads, which a stable
causal model gives only with a negative delay; the fit makes the lead with poles in the right half-plane instead.

1. The start of the fitted delay, Eq. 460: minus the slope of the unwrapped phase against 2 pi f over the region's top
   octave, as pz_fit.cpp's delay_start computes it; and the phase measured there.
2. The automatic fit (Max Order to 20 poles and 20 zeros, all points) with the delay entered from 0 to -5 us, at the
   floor of 1e-3 and at the default floor 0: the outcome, the orders, chi2/nu, the poles in the right half-plane, and
   the largest deviation from the points in dB and degrees.

    python pzfit_auto_advance.py RESULT_JSON PZFIT_CHECK
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pzfit_auto_loopback import DEFAULTS, fit, summary  # noqa: E402
from pzfit_auto_refine import measured, model, request  # noqa: E402


def delay_start(f, h):
    """Eq. 460 as pz_fit.cpp's delay_start: a straight line through the unwrapped phase against 2 pi f, top octave."""
    up = np.unwrap(np.angle(h))
    sel = f >= f[-1] / 2
    x = 2 * np.pi * f[sel]
    return -float(np.polyfit(x, up[sel], 1)[0]), f[sel], np.degrees(up[sel])


def main():
    result, exe = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), sys.argv[2]
    f, h, snr = measured(result)
    data = request(f, h, snr)

    t0, ft, pt = delay_start(f, h)
    print(f"1. Eq. 460's start over the top octave ({ft[0]:g} to {ft[-1]:g} Hz, {len(ft)} points): T0 = {t0 * 1e6:.3g} us"
          f" ({t0 * result['sample_rate']:.3g} frames); the unwrapped phase there: "
          + ", ".join(f"{p:.1f} deg at {x / 1e3:.1f} kHz" for x, p in zip(ft, pt)))

    print("\n2. The automatic fit with the delay entered:")
    for floor in (1e-3, 0):
        for t_us in (0, -1, -2, -3, -4, -5):
            s = dict(DEFAULTS, floor=floor, delay_mode="entered", delay=t_us * 1e-6)
            rep = fit(exe, data, s)
            r = model(rep, f) / h
            print(f"   floor {floor:g}, T {t_us:+d} us: {summary(rep)}; largest deviation "
                  f"{np.max(np.abs(20 * np.log10(np.abs(r)))):.3g} dB and {np.max(np.abs(np.degrees(np.angle(r)))):.3g} deg")


if __name__ == "__main__":
    main()
