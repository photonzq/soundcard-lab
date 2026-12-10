"""The calibration live check's step 4 against either gateway (framework_plan.md, Section 36.7).

The check filters the raw ring with the equaliser it designs itself (Python's design_equaliser) and compares the result
with the engine's filtered ring sample by sample, within the rounding of 32-bit floats. That holds only when the gateway
designed the same equaliser, which the Python gateway does. The compiled gateway designs its own, with a port of scipy's
solver whose path parts from Python's at the rounding level; the two designs then differ, mainly below the curve's
range where the curve has no points and the design's error is not counted. So:

1. Against the Python gateway the sample-by-sample comparison stays a check; against the compiled gateway it is printed
   as information.
2. Against both, a new check measures the engine's equaliser from the two rings, as the ratio of the filtered ring's
   power to the raw ring's in each third-octave band lying wholly inside the curve's range, and compares it with the
   same band of the design made here. Each design is within tolerance_db of one target at every point of its grid
   inside the range (interfaces.md, Section 22.2), so their magnitudes differ there by at most 2 tolerance_db, and a
   band's power ratio, a weighted mean of |H|^2 with the input's spectrum as weight, keeps that bound; 0.01 dB is
   added for the measurement (0.0005 dB on a simulated run).

Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend" / "checks" / "calibration_end_to_end_check.py"
s = p.read_text(encoding="utf-8")
edits = [
    ("""  4. The compensation in the engine: a curve (a 6 dB shelf above 3 kHz) given to input 1, the equaliser designed and
     loaded, the engine's filter slot set on input 1 alone, and the filtered ring against SciPy on the raw ring with
     the same equaliser designed here, within the rounding of 32-bit floats.""",
     """  4. The compensation in the engine: a curve (a 6 dB shelf above 3 kHz) given to input 1, the equaliser designed and
     loaded, the engine's filter slot set on input 1 alone, and the filtered ring against SciPy on the raw ring with
     the same equaliser designed here, within the rounding of 32-bit floats (information only against the compiled
     gateway, which designs its own equaliser: framework_plan.md, Section 36.7). Against either gateway, the engine's
     equaliser measured from the rings in the third-octave bands inside the curve's range lies within twice the
     equaliser's tolerance of the one designed here, since each is within the tolerance of the same target."""),
    ("""            tol = 1e-6 + 2e-7 * peak * max(1.0, float(np.max(np.abs(C.response(sos, np.geomspace(10, 0.45 * fs, 200),
                                                                               fs)))))
            check("4. the filtered ring against SciPy with the equaliser", err <= tol,
                  f"{n - skip} frames from index {first + skip} ({skip} frames skipped for the starting state, largest "
                  f"pole radius {r_max:.4f}; difference before them {float(np.max(dev[:skip])):.3g}), largest error "
                  f"{err:.3g} (input peak {peak:.3g}), tolerance {tol:.3g}")""",
     """            tol = 1e-6 + 2e-7 * peak * max(1.0, float(np.max(np.abs(C.response(sos, np.geomspace(10, 0.45 * fs, 200),
                                                                               fs)))))
            detail = (f"{n - skip} frames from index {first + skip} ({skip} frames skipped for the starting state, "
                      f"largest pole radius {r_max:.4f}; difference before them {float(np.max(dev[:skip])):.3g}), "
                      f"largest error {err:.3g} (input peak {peak:.3g}), tolerance {tol:.3g}")
            if not os.environ.get("SCM_GATEWAY_BIN"):
                check("4. the filtered ring against SciPy with the equaliser", err <= tol, detail)
            else:
                # The compiled gateway designs its own equaliser (a port of scipy's solver whose path parts from
                # Python's at the rounding level): the designs differ, mainly below the curve's range, where the curve
                # has no points and their error is not counted. The bands below judge it instead.
                print(f"INFO  4. the filtered ring against SciPy with the equaliser designed here (the compiled "
                      f"gateway designs its own): {detail}")
            # The engine's equaliser measured from the rings: in each third-octave band wholly inside the curve's
            # range, the filtered ring's power over the raw ring's, against the same band of the design made here.
            # Each design is within tol_db of one target at every point of its grid inside the range (interfaces.md,
            # Section 22.2), so their magnitudes differ there by at most 2 tol_db, and a band's power ratio, a mean of
            # |H|^2 weighted by the input's spectrum, keeps that bound; 0.01 dB is allowed for the measurement.
            tol_db = 0.1
            fw, sxx = signal.welch(xr[skip:, 0], fs, nperseg=16384)
            _, syy = signal.welch(yf[skip:, 0], fs, nperseg=16384)
            hw2 = np.abs(C.response(sos, fw, fs)) ** 2
            worst_band, at_band, bands = 0.0, 0.0, 0
            for k in range(-20, 15):
                fc = 1000.0 * 2.0 ** (k / 3.0)
                lo_b, hi_b = fc * 2.0 ** (-1.0 / 6.0), fc * 2.0 ** (1.0 / 6.0)
                b = (fw >= lo_b) & (fw < hi_b)
                if lo_b < pts[0][0] or hi_b > pts[-1][0] or not b.any() or float(np.sum(sxx[b])) <= 0.0:
                    continue
                d_band = abs(10.0 * math.log10(float(np.sum(syy[b])) / float(np.sum(sxx[b]))) -
                             10.0 * math.log10(float(np.sum(hw2[b] * sxx[b])) / float(np.sum(sxx[b]))))
                bands += 1
                if d_band > worst_band:
                    worst_band, at_band = d_band, fc
            band_tol = 2.0 * tol_db + 0.01
            check("4. the engine's equaliser, measured from the rings in third-octave bands inside the curve's range, "
                  "against the one designed here", bands > 0 and worst_band <= band_tol,
                  f"{bands} bands, largest difference {worst_band:.4f} dB (band at {at_band:.0f} Hz), tolerance "
                  f"{band_tol:.2f} dB = twice the equaliser's tolerance + 0.01 dB for the measurement")"""),
]
for old, new in edits:
    n = s.count(old)
    if n != 1:
        sys.exit(f"expected one match, found {n}: {old[:70]!r}")
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8", newline="")
print("calibration_end_to_end_check.py: %d edits" % len(edits))
