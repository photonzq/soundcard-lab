"""Checks of the impedance analyser's formulas (frontend/scm_client/impedance.py; notes/framework/impedance_plan.md),
without the engine: simulated fixtures in both modes with every linear imperfection of the plan's Figure 6, corrected
as the gateway corrects a sweep.

  1. The raw impedance of Eqs. (1) and (2): the plan's worked case.
  2. The full calibration (thru, open, short, load) on random fixtures and devices from 0.1 Ohm to 1 MOhm, 20 Hz to
     20 kHz, with a load standard alone, with a parallel C or with a series L: the device back to 1e-9 in both modes,
     and the same as the open/short/load formula of Eq. (5) on the raw ratio.
  3. Every one of the 16 combinations of skipped steps in each mode, on a fixture whose skipped elements equal their
     stand-ins of Table 3: the device back to 1e-9 (this reaches every branch of the parameters, the quadratic of the
     series mode with the open skipped included).
  4. A skipped step on a fixture that does not match its stand-in leaves the error Section 5.5 predicts: the lead in
     full when the short is skipped.
  5. The interpolation in log f: linear reproduces a function linear in log f, PCHIP the data points; a frequency
     outside the range is marked.
  6. The representations of Eq. (27) for a series R-C and a parallel R-C.
  7. The swap check catches swapped inputs and passes the right wiring, in both modes.
  8. The flags: the ratio window and the coherence limit chosen by the owner, the calibration range.
  9. The ZMA and CSV writers: the values read back.

Each check prints its value, the reference, the error and the tolerance; the script ends with a summary line. The
fixture values are random numbers for testing the algebra, not estimates of a real fixture.

    python frontend/checks/impedance_check.py"""
import cmath
import itertools
import math
import random
import sys
from pathlib import Path

import numpy as np

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
from scm_client import impedance as IM  # noqa: E402

FAILED = []


def check(name, value, reference, tolerance):
    """Relative error, or the absolute one when the reference is 0."""
    err = abs(value - reference) / abs(reference) if reference != 0 else abs(value)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.9g}, reference {reference:.9g}, "
          f"error {err:.2e}, tolerance {tolerance:.0e}")


def check_true(name, value, detail=""):
    if not value:
        FAILED.append(name)
    print(f"  {'ok  ' if value else 'FAIL'} {name}{': ' + detail if detail else ''}")


def par(a, b):
    return a * b / (a + b)


def rnd(lo, hi):
    return math.exp(random.uniform(math.log(lo), math.log(hi)))


class Fixture:
    """A simulated fixture over an array of frequencies f; each element can be set to its stand-in of Table 3."""

    def __init__(self, f, mode, input_type="line", ideal=(), crosstalk=True):
        self.f, self.mode = f, mode
        w = 2 * np.pi * f
        r_in2 = IM.INPUT_TYPES[input_type]
        self.r_spec = {"ohm": rnd(10, 1e4), "extra": "c", "c_pf": rnd(0.1, 2.0)}
        z_r = IM.element_z(self.r_spec, f)
        self.g = rnd(0.9, 1.1) * cmath.exp(1j * random.uniform(-0.05, 0.05))
        self.k = rnd(1e-6, 1e-4) * cmath.exp(1j * random.uniform(-math.pi, math.pi))
        if "thru" in ideal:
            self.g, self.k = 1.0, 0.0
        if not crosstalk:  # crosstalk has no stand-in: only the three standards together remove it
            self.k = 0.0
        self.z_in2 = par(rnd(1e4, 1e6), 1 / (1j * w * rnd(50e-12, 500e-12)))
        self.y_p = 1j * w * rnd(0.2e-12, 5e-12) + 1 / rnd(1e9, 1e12)
        self.z_l = rnd(0.01, 0.5) + 1j * w * rnd(0.1e-6, 1e-6)
        self.r = z_r * rnd(0.98, 1.02) + 1j * w * rnd(1e-10, 1e-7)  # the true reference: not quite as entered
        if mode == "series":
            if "open" in ideal:          # Y_sh = Y_in2 + Y_p = 1/R_in2
                self.z_in2, self.y_p = np.full(f.shape, r_in2, complex), np.zeros(f.shape, complex)
            if "load" in ideal:          # R' = R as entered
                self.r = z_r
        else:
            if "open" in ideal:          # Y_p = 0
                self.y_p = np.zeros(f.shape, complex)
            if "load" in ideal:          # R' = R || R_in2, R as entered
                self.r, self.z_in2 = z_r, np.full(f.shape, r_in2, complex)
        if "short" in ideal:
            self.z_l = np.zeros(f.shape, complex)

    def measured(self, z):
        """H_m = g (U2/U1 + k) for a device z (None: open; 0: short)."""
        with np.errstate(divide="ignore", invalid="ignore"):
            if self.mode == "series":
                y_b = 1 / self.z_in2 + self.y_p + (0 if z is None else 1 / (z + self.z_l))
                h = (1 / y_b) / (self.r + 1 / y_b)
            else:
                r_eff = par(self.r, self.z_in2)
                if z is None:
                    z_d = self.z_l + 1 / self.y_p
                elif np.all(np.asarray(z) == 0):
                    z_d = self.z_l
                else:
                    z_d = self.z_l + 1 / (self.y_p + 1 / z)
                h = r_eff / (r_eff + z_d)
        return self.g * (h + self.k)

    def steps(self, z_std, skip=()):
        out = {"thru": {"f": self.f, "h": self.g * (1 + self.k) * np.ones(self.f.shape)},
               "open": {"f": self.f, "h": self.measured(None)},
               "short": {"f": self.f, "h": self.measured(np.zeros(self.f.shape))},
               "load": {"f": self.f, "h": self.measured(z_std)}}
        for s in skip:
            out[s] = None
        return out


def random_std(f):
    kind = random.choice(["none", "c", "l"])
    spec = {"ohm": rnd(10, 1e5), "extra": kind, "c_pf": rnd(0.1, 3.0), "l_nh": rnd(1, 50)}
    return spec, IM.element_z(spec, f)


def main():
    random.seed(7)
    print("1. The raw impedance (Eqs. 1 and 2)")
    h = 0.0741 * cmath.exp(1j * math.radians(2.0))
    z = complex(IM.raw_z(h, 100.0, "series"))
    check("series, plan's worked case, Re Z", z.real, 8.00, 5e-3)
    check("series, plan's worked case, Im Z", z.imag, 0.30, 2e-2)
    zs = complex(IM.raw_z(h, 100.0, "shunt"))
    check("shunt, Z = R (1 - H)/H", zs.real, (100 * (1 - h) / h).real, 1e-12)

    print("2. The full calibration on random fixtures")
    f = np.geomspace(20, 20e3, 31)
    worst = {"series": 0.0, "shunt": 0.0}
    worst_osl = 0.0
    for trial in range(100):
        for mode in IM.MODES:
            fx = Fixture(f, mode)
            spec, z_std = random_std(f)
            z_dev = rnd(0.1, 1e6) * np.exp(1j * np.random.default_rng(trial).uniform(-1.5, 1.5, f.shape))
            res = IM.correct(mode, f, fx.measured(z_dev), fx.steps(z_std), fx.r_spec, spec, "line")
            worst[mode] = max(worst[mode], float(np.max(np.abs(res["z"] / z_dev - 1))))
            st = fx.steps(z_std)
            z5 = IM.osl(st["open"]["h"], st["short"]["h"], st["load"]["h"], fx.measured(z_dev), z_std)
            worst_osl = max(worst_osl, float(np.max(np.abs(z5 / res["z"] - 1))))
    check("series mode, worst relative error over 100 fixtures x 31 frequencies", worst["series"], 0.0, 1e-9)
    check("shunt mode, worst relative error over 100 fixtures x 31 frequencies", worst["shunt"], 0.0, 1e-9)
    check("Eq. (5) on the raw ratio against Eqs. (28)/(29), worst relative difference", worst_osl, 0.0, 1e-9)

    print("3. Every combination of skipped steps, on fixtures matching the stand-ins")
    for mode in IM.MODES:
        for n in range(5):
            for skip in itertools.combinations(IM.STEPS, n):
                worst_c = 0.0
                for trial in range(20):
                    itype = random.choice(list(IM.INPUT_TYPES))
                    fx = Fixture(f, mode, itype, ideal=skip, crosstalk=not skip)
                    spec, z_std = random_std(f)
                    z_dev = rnd(0.1, 1e6) * np.exp(1j * random.uniform(-1.5, 1.5))
                    res = IM.correct(mode, f, fx.measured(z_dev), fx.steps(z_std, skip), fx.r_spec, spec, itype)
                    worst_c = max(worst_c, float(np.max(np.abs(res["z"] / z_dev - 1))))
                check(f"{mode}, skipped: {', '.join(skip) or 'none'}", worst_c, 0.0, 1e-9)

    print("4. A skipped short on a real fixture leaves the lead in full (series mode)")
    fx = Fixture(f, "series", crosstalk=False)
    spec, z_std = random_std(f)
    z_dev = np.full(f.shape, 4.0 + 0j)
    res = IM.correct("series", f, fx.measured(z_dev), fx.steps(z_std, ("short",)), fx.r_spec, spec, "line")
    # With Z_L = 0 assumed, the load gives R'_f = R' Z_std/(Z_std + Z_L), and the device reads
    # Z_f = (Z + Z_L) Z_std/(Z_std + Z_L): an error Z_L (1 - Z/Z_std) / (1 + Z_L/Z_std), the lead in full for Z << Z_std.
    predicted = (z_dev + fx.z_l) * z_std / (z_std + fx.z_l) - z_dev
    err = res["z"] - z_dev
    check("error against the predicted Z_L (1 - Z/Z_std)/(1 + Z_L/Z_std), worst relative difference",
          float(np.max(np.abs(err / predicted - 1))), 0.0, 1e-6)
    check("the error's size at 1 kHz relative to |Z_L| (Ohm/Ohm)", float(np.interp(1e3, f, np.abs(err))),
          float(np.interp(1e3, f, np.abs(fx.z_l * (1 - z_dev / z_std)))), 1e-3)

    print("5. Interpolation in log f")
    fc = np.geomspace(20, 20e3, 7)
    vals = (2 + 3j) * np.log(fc) + 1
    fi = np.geomspace(25, 18e3, 13)
    lin, out = IM.interpolate(fc, vals, fi, "linear")
    check("linear, a function linear in log f, worst error", float(np.max(np.abs(lin - ((2 + 3j) * np.log(fi) + 1)))), 0.0,
          1e-12)
    pc, _ = IM.interpolate(fc, np.exp(1j * np.log(fc)), fc, "pchip")
    check("PCHIP reproduces its data points", float(np.max(np.abs(pc - np.exp(1j * np.log(fc))))), 0.0, 1e-12)
    _, out2 = IM.interpolate(fc, vals, np.array([10.0, 100.0, 30e3]), "linear")
    check_true("frequencies outside the calibrated range are marked", list(out2) == [True, False, True], str(list(out2)))
    check_true("frequencies inside are not", not out.any())

    print("6. The representations of Eq. (27)")
    fr = np.array([1e3])
    w = 2 * np.pi * 1e3
    r, c = 50.0, 1e-6
    rep = IM.representations(fr, r + 1 / (1j * w * c))
    check("series R-C: Cs", float(rep["cs"][0]), c, 1e-12)
    check("series R-C: Rs", float(rep["rs"][0]), r, 1e-12)
    check("series R-C: D = omega R C", float(rep["d"][0]), w * r * c, 1e-12)
    rp_, cp_ = 1e5, 1e-9
    rep = IM.representations(fr, 1 / (1 / rp_ + 1j * w * cp_))
    check("parallel R-C: Cp", float(rep["cp"][0]), cp_, 1e-12)
    check("parallel R-C: Rp", float(rep["rp"][0]), rp_, 1e-12)
    check("parallel R-C: Cs = Cp (1 + D^2)", float(rep["cs"][0]), cp_ * (1 + float(rep["d"][0]) ** 2), 1e-12)
    rl = IM.representations(fr, 2.0 + 1j * w * 1e-3)
    check("series R-L: Ls", float(rl["ls"][0]), 1e-3, 1e-12)
    check("series R-L: Q = omega L / R", float(rl["q"][0]), w * 1e-3 / 2.0, 1e-12)

    print("7. The swap check")
    for mode in IM.MODES:
        fx = Fixture(f, mode)
        st = fx.steps(IM.element_z({"ohm": 100.0}, f))
        check_true(f"{mode}: the right wiring passes", IM.swap_check(mode, st["open"]["h"], st["short"]["h"]) is None)
        reason = IM.swap_check(mode, 1 / st["open"]["h"], 1 / st["short"]["h"])
        check_true(f"{mode}: swapped inputs are caught", reason is not None, reason or "")
        other = "shunt" if mode == "series" else "series"
        check_true(f"{mode} wiring measured as the {other} mode is caught",
                   IM.swap_check(other, st["open"]["h"], st["short"]["h"]) is not None)

    print("8. The flags")
    fr = np.array([100.0, 1e3, 1e4])
    zz = np.array([0.5, 50.0, 2e4], dtype=complex)
    res = {"z": zz, "z_raw": zz, "coords": {"open": None, "short": None}, "x": zz, "y": np.zeros(3, complex),
           "z_l": np.zeros(3, complex), "outside": np.array([False, False, True])}
    fl = IM.flags("shunt", fr, res, 100.0, coherence=np.array([0.95, 0.85, 0.99]), sample_rate=48000)
    check_true("|Z|/R = 0.005 is below the window (0.01)", bool(fl[0] & IM.FLAG_RATIO))
    check_true("|Z|/R = 0.5 is inside", not fl[1] & IM.FLAG_RATIO)
    check_true("|Z|/R = 200 is above the window (100)", bool(fl[2] & IM.FLAG_RATIO))
    check_true("gamma^2 = 0.85 is below the limit (0.9)", bool(fl[1] & IM.FLAG_COHERENCE))
    check_true("gamma^2 = 0.95 is not", not fl[0] & IM.FLAG_COHERENCE)
    check_true("a frequency outside the calibration is flagged", bool(fl[2] & IM.FLAG_CALIBRATION))
    res2 = {"z": np.array([0.5, 50.0, 5e5], dtype=complex), "z_raw": np.array([0.5, 50.0, 5e5], dtype=complex),
            "coords": {}, "x": None, "y": np.full(3, 1e-6 + 0j), "z_l": np.full(3, 0.1 + 0j),
            "outside": np.zeros(3, bool)}
    fl2 = IM.flags("shunt", fr, res2, 1e4)
    check_true("|Z| = 0.5 Ohm against a lead of 0.1 Ohm: near the short (factor 10)", bool(fl2[0] & IM.FLAG_NEAR_STANDARD))
    check_true("|Z| = 50 Ohm: not near either", not fl2[1] & IM.FLAG_NEAR_STANDARD)
    check_true("shunt, |Z| |Y_p| = 0.5: near the open", bool(fl2[2] & IM.FLAG_NEAR_STANDARD))
    check_true("the flags' names", IM.flag_text(IM.FLAG_RATIO | IM.FLAG_COHERENCE) == "ratio, coherence",
               IM.flag_text(IM.FLAG_RATIO | IM.FLAG_COHERENCE))

    print("9. ZMA and CSV")
    fz = np.array([20.0, 1e3, 2e4])
    zv = np.array([8.0 + 0.3j, 6.5 - 1.0j, np.nan])
    lines = IM.zma_text(fz, zv).strip().splitlines()
    check_true("ZMA: one line per point with a value", len(lines) == 2, str(lines))
    a, b, c3 = map(float, lines[0].split())
    check("ZMA: |Z| read back", b, abs(zv[0]), 1e-8)
    check("ZMA: phase read back (deg)", c3, math.degrees(cmath.phase(zv[0])), 1e-5)
    text = IM.csv_text(fz, zv, np.array([0.1, 0.2, 0.3]), None, np.array([0, IM.FLAG_RATIO, 0]),
                       ["calibration set: test"])
    rows = [ln for ln in text.splitlines() if not ln.startswith("#")]
    head = rows[0].split(",")
    check_true("CSV: header with every column", head == IM.CSV_COLUMNS)
    first = rows[1].split(",")
    check("CSV: Re Z read back", float(first[1]), 8.0, 1e-9)
    check_true("CSV: the flag names", '"ratio"' in rows[2], rows[2])
    check_true("CSV: the comment line", text.startswith("# calibration set: test"))

    print()
    print("FAILED: " + ", ".join(FAILED) if FAILED else "All impedance checks passed.")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
