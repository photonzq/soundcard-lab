"""Check runner (instant) for plan Section 47's scatter and bias of the decay times (Eqs. 226 to 230, Tables 109 and
110): the constants k of Eq. (227), the fits c of Eq. (229), the Jensen term against the fixed window's bias, and, for
each statistical check of room_acoustics_check.cpp, the old and the new tolerance, its margin in standard deviations
and the chance that a fresh set of rooms fails it (Gaussian scatter, octave bands independent)."""

import math

from room_stats_data import (BANDS, CLARITY, FIXED_BIAS, FIXED_SE, SD, T, T30_BIAS, T30_SE, band_width, constant,
                             inverse_bt_fit)


def tail(z: float) -> float:
    """P(Z > z) for a standard normal Z."""
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def fail_chance(bias: float, sd: float, tol: float) -> float:
    """The chance that |X| > tol for X ~ N(bias, sd)."""
    return tail((tol - bias) / sd) + tail((tol + bias) / sd)


def main() -> None:
    print("Eq. (227): one room's sd / T = k / sqrt(B T), k the mean over the nine bands")
    for name in ("EDT", "T20", "T30"):
        ks = [s * math.sqrt(band_width(i) * T) for i, s in enumerate(SD[name])]
        print(f"  {name}: k = {constant(name):.3f} (bands {min(ks):.3f} to {max(ks):.3f})")
    kt = constant("T30")
    print("Eq. (228): Jensen's term for T30, (sd / T)^2 = k^2 / (B T): k^2 = %.3f" % (kt * kt))
    print("Eq. (229): the measured T30 bias as c / (B T), weighted by 1 / se^2")
    print(f"  ISO 3382's range on the curve itself: c = {inverse_bt_fit(T30_BIAS, T30_SE):.2f}")
    print(f"  the fixed window:                     c = {inverse_bt_fit(FIXED_BIAS, FIXED_SE):.2f}")
    print("per band: B (Hz), B T, sd T30 / T, k / sqrt(BT), bias (ISO range), bias (fixed), Jensen (sd/T)^2, "
          "(fixed - Jensen) / se")
    for i, b in enumerate(BANDS):
        bt = band_width(i) * T
        jensen = SD["T30"][i] ** 2
        print(f"  {b:9s} {band_width(i):7.1f} {bt:8.1f} {SD['T30'][i]:.4f} {kt / math.sqrt(bt):.4f} "
              f"{100 * T30_BIAS[i]:+.2f} % {100 * FIXED_BIAS[i]:+.2f} % {100 * jensen:.2f} % "
              f"{(FIXED_BIAS[i] - jensen) / FIXED_SE[i]:+.1f}")

    print("the substitution for the 63 Hz octave")
    bt = band_width(1) * T
    print(f"  B = {band_width(1):.2f} Hz, B T = {bt:.2f}, k / sqrt(B T) = {kt / math.sqrt(bt):.4f} "
          f"(measured {SD['T30'][1]:.4f}), Jensen {100 * SD['T30'][1] ** 2:.2f} %")

    print("the old checks (before the fix): margin = (tol - |bias|) / sd, the chance a fresh set of rooms fails")
    rows = []
    # one room, octaves 250 Hz to 8 kHz, largest relative error at most 5 %
    ps = [fail_chance(T30_BIAS[i], SD["T30"][i], 0.05) for i in range(3, 9)]
    rows.append(("one room, T30 of 250 Hz to 8 kHz, largest error 5 %",
                 (0.05 - T30_BIAS[3]) / SD["T30"][3], 1 - math.prod(1 - p for p in ps)))
    rows.append(("one room, T30 of 125 Hz, 15 %", (0.15 - T30_BIAS[2]) / SD["T30"][2],
                 fail_chance(T30_BIAS[2], SD["T30"][2], 0.15)))
    rows.append(("one room, T30 of the broadband, 0.04 s (5 %)", (0.05 - T30_BIAS[0]) / SD["T30"][0],
                 fail_chance(T30_BIAS[0], SD["T30"][0], 0.05)))
    se8 = [s / math.sqrt(8) for s in SD["T30"]]
    ps = [fail_chance(T30_BIAS[i], se8[i], 0.04) for i in range(2, 9)]
    worst = min(range(2, 9), key=lambda i: (0.04 - T30_BIAS[i]) / se8[i])
    rows.append((f"eight rooms, mean T30 of 125 Hz to 8 kHz, largest error 4 % (narrowest: {BANDS[worst]} Hz)",
                 (0.04 - T30_BIAS[worst]) / se8[worst], 1 - math.prod(1 - p for p in ps)))
    rows.append(("eight rooms, mean T30 of 63 Hz, 8 %", (0.08 - T30_BIAS[1]) / se8[1],
                 fail_chance(T30_BIAS[1], se8[1], 0.08)))
    for name, tol in (("C50 (dB)", 0.3), ("C80 (dB)", 0.3), ("D50", 0.02), ("Ts (ms)", 2.0)):
        _, bias, sd = CLARITY[name]
        rows.append((f"one room, {name}, {tol:g}", (tol - abs(bias)) / sd, fail_chance(bias, sd, tol)))
    total_pass = 1.0
    for name, margin, p in rows:
        total_pass *= 1 - p
        print(f"  {name}: margin {margin:.2f} sd, fails {100 * p:.2f} %")
    print(f"  at least one of them fails: {100 * (1 - total_pass):.1f} %")
    z = (0.0549 - T30_BIAS[3]) / se8[3]
    print(f"gcc's eight rooms: 250 Hz mean +5.49 %, {z:.2f} standard errors above the bias")

    print("the new checks: tol = |bias| + 4 sd / sqrt(N) (Eq. 230); a fresh set of rooms fails each with")
    p1 = fail_chance(0.0, 1.0, 4.0)
    # T30 of nine bands in one room and as the mean of 32, the mean clarity (4), one room's clarity (4 + C80 and Ts
    # over the 60 dB floor)
    n_checks = 9 + 9 + 4 + 6
    print(f"  at most {100 * p1:.4f} % (4 sd on each side); the {n_checks} checks together: at most "
          f"{100 * (1 - (1 - p1) ** n_checks):.3f} %")
    for i, b in enumerate(BANDS):
        t1 = T30_BIAS[i] + 4 * SD["T30"][i]
        t32 = T30_BIAS[i] + 4 * SD["T30"][i] / math.sqrt(32)
        print(f"  {b:9s} one room {100 * t1:5.2f} % = {T * t1:.4f} s, mean of 32 {100 * t32:5.2f} % = {T * t32:.4f} s")
    for name, (exact, bias, sd) in CLARITY.items():
        print(f"  {name}: one room {abs(bias) + 4 * sd:.4f}, mean of 32 {abs(bias) + 4 * sd / math.sqrt(32):.4f}")


if __name__ == "__main__":
    main()
