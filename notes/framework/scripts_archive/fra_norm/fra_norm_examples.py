"""The value at 1 kHz that the FRA history's 1k Norm switch interpolates (framework_plan.md, Section 88, Table 210), for
four example responses on the FRA form's default grid, 100 Hz to 10 kHz in 20 log-spaced points: the gain in dB and the
phase in degrees interpolated linearly against log f between the points either side of 1 kHz (885.9 Hz and
1128.8 Hz), the true values at 1 kHz, and the errors. These are the references of frontend/checks/fra_math_check.js,
section 9, computed here by another route (NumPy's complex arithmetic).

Run:  python fra_norm_examples.py
"""
import numpy as np


def main():
    f = np.logspace(2, 4, 20)
    i = np.searchsorted(f, 1000.0)
    f1, f2 = f[i - 1], f[i]
    t = np.log(1000.0 / f1) / np.log(f2 / f1)
    print(f"points either side of 1 kHz: {f1:.4f} Hz and {f2:.4f} Hz, ratio {f2 / f1:.4f}, t = {t:.4f}")

    def resonance(q, f0):
        return lambda x: 1.0 / ((1j * x / f0) ** 2 + 1j * x / f0 / q + 1.0)

    cases = [("first-order low-pass, corner at 1 kHz", lambda x: 1.0 / (1.0 + 1j * x / 1000.0)),
             ("second order, Q = 1, at 1 kHz", resonance(1.0, 1000.0)),
             ("second order, Q = 5, at 1 kHz", resonance(5.0, 1000.0)),
             ("second order, Q = 5, at 3 kHz", resonance(5.0, 3000.0))]
    for name, h in cases:
        db = lambda x: 20.0 * np.log10(abs(h(x)))  # noqa: E731
        ph = lambda x: np.degrees(np.angle(h(x)))  # noqa: E731
        step = (ph(f2) - ph(f1) + 180.0) % 360.0 - 180.0  # the shorter way round, as fra_math.js's responseAt
        idb, ideg = db(f1) + t * (db(f2) - db(f1)), ph(f1) + t * step
        print(f"{name}: interpolated {idb:.6f} dB {ideg:.6f} deg; true {db(1000.0):.6f} dB {ph(1000.0):.6f} deg; "
              f"error {idb - db(1000.0):+.3f} dB {ideg - ph(1000.0):+.3f} deg")


if __name__ == "__main__":
    main()
