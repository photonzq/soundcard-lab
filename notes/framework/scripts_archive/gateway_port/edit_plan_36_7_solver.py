"""Section 36.7 after the equaliser fit's port of scipy's least_squares (trf): the numerical replacements, Table 75
(eqfit_check, calibration_check's new count), the live result of the calibration check and the first open item.

Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
s = p.read_text(encoding="utf-8")
edits = [
    ("""and polynomial roots in `filter_design.cpp`, and the calibration's fit in `calibration_calc.cpp`. The FFT is the
engine's pocketfft.""",
     """and polynomial roots in `filter_design.cpp`, and the calibration's fit in `calibration_calc.cpp` with
`lsq_trf.cpp`, a port of the path scipy's `least_squares` takes for that fit (the trust-region reflective method with
bounds, the two-point Jacobian, the exact trust-region solver on a thin SVD; BSD-3-Clause, the SciPy developers). The
FFT is the engine's pocketfft."""),
    ("""| `calibration_check` | Calibration, its files and exports | 142 |""",
     """| `calibration_check` | Calibration, its files (unknown keys kept) and exports | 152 |
| `eqfit_check` | The equaliser fit and its solver against scipy (17 designs, 3 solver problems) | 119 |"""),
    ("""The one live
difference that belongs to the compiled gateway is the calibration's equaliser fit, which needed more biquads than
scipy's (see the open items).""",
     """The calibration
check's step 4 compares the engine's filtered ring with SciPy's filter using an equaliser that the check designs
itself in Python. Against the compiled gateway the two designs now have the same number of sections (2 and 2), but
their coefficients differ within the rounding spread described below, so the ring differs by $3.4\\times10^{-5}$
against the check's tolerance of $10^{-6}$. The check would need the coefficients the gateway loaded, which neither
gateway publishes (open item 1)."""),
    ("""1. The calibration's equaliser fit. The compiled bounded Levenberg-Marquardt solver falls into poor local minima: on
   a shelf of 6 dB above 3 kHz its two starting shelves leave errors of 0.83 to 2.25 dB where scipy's leave 0.02 to
   0.33 dB, and the full fit then uses up to 9 biquads where scipy's uses 2 to 5. A faithful port of scipy's
   trust-region reflective method (`least_squares(method="trf")`) is in progress, checked against scipy's fits.""",
     """1. The calibration's equaliser fit agrees with Python's only within Python's own spread. The first compiled solver,
   a bounded Levenberg-Marquardt method, fell into poor local minima (9 biquads where scipy's fit used 2 on a shelf
   of 6 dB above 3 kHz) and was replaced by the port of scipy's method. On three solver problems that both sides
   round alike, the port takes the same number of evaluations and ends at the same point. On the equaliser itself
   the paths part: the fits are ill-conditioned, and at a "taper" start the shelves' frequency and Q have no effect,
   so their gradient entries are rounding noise whose signs set the path. Python's own result moves just as much
   when its residuals are perturbed by 2 units in the last place or its start by $10^{-12}$. `eqfit_check` therefore
   accepts a design whose number of biquads is the reference's or that of one of two perturbed Python runs, and whose
   coefficients lie within ten times the perturbed runs' spread. Of 17 designs, 14 have Python's number of biquads
   and 3 that of a perturbed run. The calibration live check's step 4 needs the loaded coefficients to pass against
   the compiled gateway: either both gateways publish them (for example as a CSV part of the Calibration page), or
   the check compares within a tolerance; the choice is the user's."""),
]
for old, new in edits:
    n = s.count(old)
    if n != 1:
        sys.exit(f"expected one match, found {n}: {old[:70]!r}")
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8", newline="")
print("framework_plan.md: %d edits" % len(edits))
