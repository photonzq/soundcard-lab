"""The numbers of plan Section 183 (framework_plan.md): what the E2x2 measurements of notes/lockin_performance.md give
in the quantities that commercial lock-in amplifiers specify, where that takes only arithmetic, and the unit changes
that put a specification sheet's numbers beside the note's. Nothing is measured here; every input is a number printed
in the note, or a number a benchmark instrument's manual states, each with its source below. The benchmark instruments
are named only by class, as the section does.

    python benchmark_numbers.py

The check at the end recomputes each result a second way and prints the value, the reference, the difference and the
tolerance; a difference above the tolerance is reported as a problem.
"""
import math

# --- Inputs from notes/lockin_performance.md, whose input 1 is the microphone input and input 2 the line input -------
# The test levels (Section 2, Table 2's caption): input 1 -4.05 dBFS, input 2 -3.78 dBFS.
L_T = {"input 1 looped": -4.05, "input 1 shorted": -4.05, "input 2 shorted": -3.78}
# The noise densities near 1 kHz, dBFS/sqrt(Hz) (Section 2, Table 3, row "1 kHz").
D_1K = {"input 1 looped": -143.0, "input 1 shorted": -156.8, "input 2 shorted": -156.3}
# The ranges below the test level in the lock-in's band at 1 kHz, dB (Section 3, Table 4), for four sections of
# tau = 0.1, 1 and 10 s.
TABLE4 = {"input 1 looped": (140.2, 150.1, 160.1), "input 1 shorted": (154.0, 163.9, 173.9),
          "input 2 shorted": (153.8, 163.6, 173.6)}
TAUS = (0.1, 1.0, 10.0)
# The temperature coefficients of the loop's phase, urad/K, the two inputs (Section 5, Table 1's row "Phase: drift");
# and of its level, ppm/K (Section 4, Table 1's row "Level: drift").
PHASE_TC_URAD_K = (-10.67, -6.19)
LEVEL_TC_PPM_K = (264.8, 179.7)
# The Allan deviation of the phase at 0.8 s, nrad, the microphone input (Section 5, Table 1).
PHASE_ADEV_NRAD = 74.0

# --- Inputs from the benchmark instruments' manuals (the section's benchmarks 1 to 3; the manuals are cited there) --
# Phase noise, degrees rms at 1 kHz, 100 ms, 12 dB/oct: benchmark 1 with an external synthesized reference 0.005, with
# its internal reference below 0.0001; benchmark 2 with an external TTL reference below 0.001 (typical).
PHASE_NOISE_DEG = {"benchmark 1, external": 0.005, "benchmark 1, internal": 0.0001, "benchmark 2, external": 0.001}
# Phase drift, degrees per kelvin: benchmark 1 below 0.01 (below 10 kHz); benchmark 2, sine out to signal in at
# 200 mV rms, below 0.002 (below 20 kHz, dc-coupled input).
PHASE_DRIFT_DEG_K = {"benchmark 1": 0.01, "benchmark 2": 0.002}
# Amplitude stability: benchmark 3's input 0.1 %/K; benchmark 1's sine output 50 ppm/K.
AMPL_STAB_PPM_K = {"benchmark 3, input": 0.1e-2 * 1e6, "benchmark 1, sine output": 50.0}

EPS = 0.01  # the accuracy asked of the smallest signal in Eq. (584): 1 %, a case, not a value the sheets fix
TWO_POLE_TAU = 0.1  # s, the sheets' phase-noise condition: 100 ms with 12 dB/oct, two sections


def enbw(n, tau):
    """One-sided noise bandwidth of n first-order sections (framework_plan.md, Eq. 27)."""
    return math.gamma(n - 0.5) / (4 * math.sqrt(math.pi) * math.gamma(n) * tau)


def main():
    problems = []

    def check(name, value, reference, tol):
        diff = value - reference
        ok = abs(diff) <= tol
        print(f"  check {name}: value {value:.6g}, reference {reference:.6g}, difference {diff:.3g}, "
              f"tolerance {tol:g}{'' if ok else '  PROBLEM'}")
        if not ok:
            problems.append(name)

    print("Eq. (584): the dynamic reserve that noise alone leaves, DR = (L_t - N) - 20 log10(1/eps), "
          f"eps = {EPS:g}")
    penalty = 20 * math.log10(1 / EPS)
    print(f"  20 log10(1/eps) = {penalty:.1f} dB")
    for case, ranges in TABLE4.items():
        drs = [r - penalty for r in ranges]
        print(f"  {case}: " + ", ".join(f"tau {t:g} s: {dr:.1f} dB" for t, dr in zip(TAUS, drs)))
    # Second way for one case: from the density and Eq. (27), four sections.
    for t, r in zip(TAUS, TABLE4["input 1 shorted"]):
        b = 0.757 if t == 0.1 else enbw(4, t)  # 0.757 Hz: the engine's recorded ENBW at 0.1 s (note, Section 3)
        n = D_1K["input 1 shorted"] + 10 * math.log10(b)
        # Tolerance 0.1 dB: the note prints D and the ranges rounded to 0.1 dB, so each carries up to 0.05 dB.
        check(f"range of input 1 shorted at tau {t:g} s from D and B", L_T["input 1 shorted"] - n, r, 0.1)

    print("\nEq. (585): the phase's rms from noise alone, two sections of 0.1 s (the sheets' 100 ms, 12 dB/oct)")
    b2 = enbw(2, TWO_POLE_TAU)
    print(f"  B = 1/(8 tau) = {b2:.3f} Hz")
    check("B of two sections at 0.1 s", b2, 1 / (8 * TWO_POLE_TAU), 1e-12)
    for case in D_1K:
        n = D_1K[case] + 10 * math.log10(b2)
        rng = L_T[case] - n
        sig = 10 ** (-rng / 20)
        print(f"  {case}: N = {n:.2f} dBFS, range {rng:.2f} dB, sigma_theta = {sig:.3g} rad = "
              f"{sig * 1e6:.3f} urad = {math.degrees(sig):.3g} deg")
    for name, deg in PHASE_NOISE_DEG.items():
        print(f"  sheet, {name}: {deg:g} deg = {math.radians(deg) * 1e6:.2f} urad")
    print(f"  the note's Allan deviation at 0.8 s: {PHASE_ADEV_NRAD:g} nrad = "
          f"{math.degrees(PHASE_ADEV_NRAD * 1e-9):.3g} deg")

    print("\nPhase drift in the sheets' unit and in the note's")
    for name, deg in PHASE_DRIFT_DEG_K.items():
        print(f"  sheet, {name}: {deg:g} deg/K = {math.radians(deg) * 1e6:.1f} urad/K")
    for tc in PHASE_TC_URAD_K:
        print(f"  the note's loop: {tc:g} urad/K = {math.degrees(tc * 1e-6):.3g} deg/K")
    check("0.002 deg/K in urad/K", math.radians(0.002) * 1e6, 0.002 * math.pi / 180 * 1e6, 1e-9)

    print("\nAmplitude stability")
    for name, ppm in AMPL_STAB_PPM_K.items():
        print(f"  sheet, {name}: {ppm:g} ppm/K")
    print(f"  the note's loop, output and input together: {LEVEL_TC_PPM_K[0]:g} and {LEVEL_TC_PPM_K[1]:g} ppm/K")

    print("\nEq. (583): the noise in volts per volt rms of full scale, and the range in 1 Hz")
    for case in ("input 1 shorted", "input 2 shorted"):
        per_volt = 10 ** (D_1K[case] / 20)
        r1 = L_T[case] - D_1K[case]
        print(f"  {case}: e_n = {per_volt * 1e9:.2f} nV/sqrt(Hz) per V rms of full scale; R_1 = {r1:.1f} dB")
    check("e_n per volt from S = 10^(D/10)/2 and K = sqrt(2) V_FS",
          math.sqrt(2) * math.sqrt(10 ** (D_1K["input 1 shorted"] / 10) / 2), 10 ** (D_1K["input 1 shorted"] / 20),
          1e-15)
    # The sheets: benchmark 2's 10 mV range (peak) and benchmark 3's 1 mV range, each with 2.5 nV/sqrt(Hz) typical.
    for name, vr in (("benchmark 2, 10 mV range", 0.01), ("benchmark 3, 1 mV range", 0.001)):
        r1 = 20 * math.log10(vr / (math.sqrt(2) * 2.5e-9))
        print(f"  {name}: R_1 = {r1:.1f} dB")
    check("benchmark 2's R_1 as rms over noise", 20 * math.log10((0.01 / math.sqrt(2)) / 2.5e-9),
          20 * math.log10(0.01 / (math.sqrt(2) * 2.5e-9)), 1e-9)

    print("\nOther figures the section quotes")
    print(f"  eps 5 % instead of 1 %: {20 * math.log10(0.05 / 0.01):.1f} dB more reserve")
    gap = TABLE4["input 1 shorted"][2] - 140.0  # 140.0 dB: the note's pickup bound on input 1 (Section 2)
    print(f"  lock-in noise at tau 10 s under the spectra's pickup bound: {gap:.1f} dB")
    # The second record's levels, FS rms (gain_stability.md, Section 8.4, Eq. 20's numbers), in dBFS.
    for name, r in (("line input", 0.272262), ("microphone input", 0.465052)):
        print(f"  second record, {name}: {r} FS rms = {20 * math.log10(math.sqrt(2) * r):.2f} dBFS")

    print("\nThe output's own share of the looped density near 1 kHz (power difference, referred to input 1)")
    out = 10 * math.log10(10 ** (D_1K["input 1 looped"] / 10) - 10 ** (D_1K["input 1 shorted"] / 10))
    print(f"  {out:.2f} dBFS/sqrt(Hz)")
    check("output share + input share = looped",
          10 * math.log10(10 ** (out / 10) + 10 ** (D_1K["input 1 shorted"] / 10)), D_1K["input 1 looped"], 1e-9)

    print("\nproblems:", ", ".join(problems) if problems else "none")


if __name__ == "__main__":
    main()
