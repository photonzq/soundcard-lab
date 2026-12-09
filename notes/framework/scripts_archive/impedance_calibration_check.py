"""Checks the calibration algebra of impedance_plan.md (Section 5) on a simulated fixture, without the engine.

Both modes are simulated with every linear imperfection the plan names, at random complex values per trial: the
gain ratio g of input 2 to input 1 (gain and phase), crosstalk k from input 1 into input 2, input 2's admittance
(a resistance and a capacitance), a stray admittance across the device's clips, a lead impedance in series with the
device, and a reference resistor with a parasitic capacitance. The simulated ratio H_m of input 2 to input 1 is then
corrected as the plan says, and the result is compared with the device's true impedance:

  1. the thru step gives g (with crosstalk, g (1 + k)), and H = H_m / H_thru;
  2. series mode, the coordinate w = 1/H - 1: open gives Y_sh = w_o / R', short Z_L = R' / (w_s - w_o), load
     R' = R_std (w_l - w_o)(w_s - w_o) / (w_s - w_l), and Z = R' [1/(w_x - w_o) - 1/(w_s - w_o)];
  3. shunt mode, the coordinate v = 1/H - 1: short gives Z_L = R' v_s, open Y_p = 1 / (R' (v_o - v_s)), load
     R' = R_std [1/(v_l - v_s) - 1/(v_o - v_s)], and Z = R' / [1/(v_x - v_s) - 1/(v_o - v_s)];
  4. the open/short/load formula of Keysight (Eq. 14 of the handbook) applied to the raw H_m, without the thru, gives
     the same Z;
  5. LIMP's open-only correction (series mode, R || Z_in entered, no leads, no strays) gives Z exactly when its
     assumptions hold.

Each check prints its value, the reference, the error and the tolerance; the script ends with a summary line. The
fixture values are random numbers for testing the algebra, not estimates of a real fixture.

    python impedance_calibration_check.py
"""
import cmath
import math
import random

FAILED = []


def check(name, value, reference, tolerance):
    # relative error, or the absolute one when the reference is 0
    err = abs(value - reference) / abs(reference) if reference != 0 else abs(value)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.9g}, reference {reference:.9g}, "
          f"error {err:.2e}, tolerance {tolerance:.0e}")


def par(*zs):
    """Parallel impedances."""
    return 1 / sum(1 / z for z in zs)


def rnd(lo, hi):
    """A positive number spread logarithmically between lo and hi."""
    return math.exp(random.uniform(math.log(lo), math.log(hi)))


class Fixture:
    """One simulated fixture at one angular frequency w: every value complex where it can be."""

    def __init__(self, w):
        self.w = w
        self.g = rnd(0.9, 1.1) * cmath.exp(1j * random.uniform(-0.05, 0.05))   # gain ratio of input 2 to input 1
        self.k = rnd(1e-6, 1e-4) * cmath.exp(1j * random.uniform(-math.pi, math.pi))   # crosstalk 1 -> 2
        self.z_in2 = par(rnd(1e4, 1e6), 1 / (1j * w * rnd(50e-12, 500e-12)))   # input 2 with its cable
        self.y_p = 1j * w * rnd(0.2e-12, 5e-12) + 1 / rnd(1e9, 1e12)            # stray across the clips
        self.z_l = rnd(0.01, 0.5) + 1j * w * rnd(0.1e-6, 1e-6)                  # lead in series with the device
        self.r = par(rnd(10, 1e4), 1 / (1j * w * rnd(0.1e-12, 2e-12)))          # reference with its capacitance

    def measured(self, mode, z):
        """H_m = g (U2/U1 + k) for a device z (None: open circuit; 0: short)."""
        if mode == "series":     # output - R - node B (input 2, stray) - device - lead - ground
            dev = None if z is None else z + self.z_l
            y_b = 1 / self.z_in2 + self.y_p + (0 if dev is None else 1 / dev)
            h = (1 / y_b) / (self.r + 1 / y_b)
        else:                    # output - lead - device with stray across it - node B (input 2) - R - ground
            r_eff = par(self.r, self.z_in2)
            y_dev = self.y_p + (0 if z is None else (math.inf if z == 0 else 1 / z))
            z_d = self.z_l + (0 if y_dev == math.inf else 1 / y_dev)
            h = r_eff / (r_eff + z_d)
        return self.g * (h + self.k)

    def thru(self):
        """Both input probes on one node: U2 = U1."""
        return self.g * (1 + self.k)


def series_correct(h_o, h_s, h_l, h_x, r_std):
    w = lambda h: 1 / h - 1
    w_o, w_s, w_l, w_x = w(h_o), w(h_s), w(h_l), w(h_x)
    r_eff = r_std * (w_l - w_o) * (w_s - w_o) / (w_s - w_l)
    return r_eff * (1 / (w_x - w_o) - 1 / (w_s - w_o)), r_eff


def shunt_correct(h_o, h_s, h_l, h_x, r_std):
    v = lambda h: 1 / h - 1
    v_o, v_s, v_l, v_x = v(h_o), v(h_s), v(h_l), v(h_x)
    r_eff = r_std * (1 / (v_l - v_s) - 1 / (v_o - v_s))
    return r_eff / (1 / (v_x - v_s) - 1 / (v_o - v_s)), r_eff


def keysight_osl(m_o, m_s, m_l, m_x, z_std):
    """Keysight's Eq. (14): Z = (Zs - Zxm)(Zsm - Zo) / ((Zxm - Zo)(Zs - Zsm)) Zstd, in any Moebius coordinate."""
    return (m_s - m_x) * (m_l - m_o) / ((m_x - m_o) * (m_s - m_l)) * z_std


def main():
    random.seed(20261209)
    print("the full correction, both modes, 200 random fixtures and devices each, the load a resistance alone, with a parallel C or with a series L")
    worst = {"series": 0.0, "shunt": 0.0, "keysight": 0.0}
    for trial in range(200):
        w = 2 * math.pi * rnd(20, 20000)
        f = Fixture(w)
        for mode in ("series", "shunt"):
            z_true = rnd(0.1, 1e6) * cmath.exp(1j * random.uniform(-1.5, 1.5))
            # the load standard as the page takes it: a resistance alone, with a parallel capacitance, or with a series
            # inductance (Eq. 30 of the plan); the corrections take its complex impedance in place of R_std
            r_std = rnd(10, 1e5)
            kind = trial % 3
            if kind == 1:
                r_std = r_std / (1 + 1j * w * r_std * rnd(0.5e-12, 20e-12))
            elif kind == 2:
                r_std = r_std + 1j * w * rnd(5e-9, 1e-6)
            raw = {name: f.measured(mode, z) for name, z in (("o", None), ("s", 0), ("l", r_std), ("x", z_true))}
            h = {name: m / f.thru() for name, m in raw.items()}
            if mode == "series":
                z, _ = series_correct(h["o"], h["s"], h["l"], h["x"], r_std)
            else:
                z, _ = shunt_correct(h["o"], h["s"], h["l"], h["x"], r_std)
            worst[mode] = max(worst[mode], abs(z - z_true) / abs(z_true))
            zk = keysight_osl(raw["o"], raw["s"], raw["l"], raw["x"], r_std)
            worst["keysight"] = max(worst["keysight"], abs(zk - z_true) / abs(z_true))
    check("series mode, thru then open, short and load: largest relative error", worst["series"], 0.0, 1e-9)
    check("shunt mode, thru then short, open and load: largest relative error", worst["shunt"], 0.0, 1e-9)
    check("Keysight's Eq. 14 on the raw ratio, no thru: largest relative error", worst["keysight"], 0.0, 1e-9)

    print("the parameters each standard yields, one fixture at 1 kHz")
    random.seed(7)
    f = Fixture(2 * math.pi * 1000)
    f.k = 0.0   # without crosstalk the parameters are the physical ones
    r_std = 100.0
    h = {name: f.measured("series", z) / f.thru() for name, z in (("o", None), ("s", 0), ("l", r_std))}
    w_ = {n: 1 / v - 1 for n, v in h.items()}
    r_eff = r_std * (w_["l"] - w_["o"]) * (w_["s"] - w_["o"]) / (w_["s"] - w_["l"])
    check("series: load gives R' (the reference)", abs(r_eff), abs(f.r), 1e-9)
    check("series: open gives Y_sh = input 2 plus stray", abs(w_["o"] / r_eff), abs(1 / f.z_in2 + f.y_p), 1e-9)
    check("series: short gives Z_L (the return lead)", abs(r_eff / (w_["s"] - w_["o"])), abs(f.z_l), 1e-9)
    h = {name: f.measured("shunt", z) / f.thru() for name, z in (("o", None), ("s", 0), ("l", r_std))}
    v_ = {n: 1 / v - 1 for n, v in h.items()}
    r_eff = r_std * (1 / (v_["l"] - v_["s"]) - 1 / (v_["o"] - v_["s"]))
    check("shunt: load gives R' = R || input 2", abs(r_eff), abs(par(f.r, f.z_in2)), 1e-9)
    check("shunt: short gives Z_L", abs(r_eff * v_["s"]), abs(f.z_l), 1e-9)
    check("shunt: open gives Y_p (the stray across the clips)", abs(1 / (r_eff * (v_["o"] - v_["s"]))), abs(f.y_p), 1e-9)

    print("LIMP's open-only correction where its assumptions hold (no leads, no stray, R || Z_in entered)")
    f = Fixture(2 * math.pi * 1000)
    f.k, f.z_l, f.y_p = 0.0, 0.0, 0.0
    f.z_in2 = rnd(1e4, 1e5)            # a real input impedance, as LIMP assumes
    f.r = rnd(10, 100)
    z_true = 7.5 + 2.0j
    u2u1_cal = f.measured("series", None)
    u2u1 = f.measured("series", z_true)
    r_par = par(f.r, f.z_in2)
    z_limp = r_par / ((1 / u2u1) * u2u1_cal - 1)
    check("LIMP's Eq. (Fig. 4.22) gives the device", abs(z_limp), abs(z_true), 1e-9)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
