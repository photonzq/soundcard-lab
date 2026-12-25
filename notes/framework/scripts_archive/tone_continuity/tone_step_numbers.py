"""The numbers of plan Section 154: what one step of a playing tone's frequency does now (a cross-fade into the tone at
its phase from output frame 0) and what a phase-continuous step, a glide back to that phase, or a switch at the
moment the two phases agree would give instead.

The engine's model is mirrored in integers: a tone's 64-bit phase at output frame n is phase0 + n * step (mod 2^64),
step = round(f / fs * 2^64) (engine/src/nco.h, nco_step), a phase in radians becomes a 64-bit phase as
engine/src/generator.cpp's phase_of does, and a change of frequency or phase by the tone command starts a new tone on
the frame-0 grid at index n_k while the old one stops there, the two raised-cosine ramps of R frames adding to one
(engine/src/gen_commands.cpp, tone_set; engine/src/generator.cpp, envelope). R is the engine's ramp, 10 ms by default
(engine/apps/engine_main.cpp, o->ramp_ms = 10), 480 frames at 48 kHz.

Printed:
  1. The cross-fade's dip: the smallest envelope over the ramp, |w_out e^{i theta_old} + w_in e^{i theta_new}|, for
     steps at random output indices, against Eq. (541), P(dip deeper than D dB) = 1 - (2/pi) arccos(10^(-D/20)),
     for the knob's digits 1 mHz to 100 Hz at 1 kHz.
  2. A phase-continuous step (gen_retune) is a tone on the frame-0 grid with the phase of Eq. (542): checked in
     integers for random cases, and the error of the phase as a double in radians sent back as degrees.
  3. A glide back to the frame-0 phase over T: the largest frequency offset 1/(2T), Eq. (543), in Hz and in cents.
  4. A switch where the two grids agree: the longest wait 1/|df| and the largest phase left, pi |df| / fs, Eq. (544).

Run with the Anaconda interpreter (a few seconds):  python tone_step_numbers.py
"""
import math

import numpy as np

FS = 48000                 # Hz, the output rate of the examples
R = 480                    # frames, the engine's ramp at 10 ms (engine_main.cpp, o->ramp_ms = 10)
TWO64 = 2 ** 64
MASK = TWO64 - 1


def step_of(f, fs=FS):
    """engine/src/nco.h, nco_step: llround(f / fs * 2^64)."""
    return int(round(f / fs * TWO64)) & MASK


def phase_of(rad):
    """engine/src/generator.cpp, phase_of: the fraction of a cycle times 2^64, truncated."""
    cycles = rad / (2.0 * math.pi)
    cycles -= math.floor(cycles)
    return int(cycles * TWO64) & MASK


def radians(p):
    """engine/src/nco.h, nco_radians."""
    return p * (2.0 * math.pi / TWO64)


def crossfade_min_envelope(phi0, n_k, f_old, f_new):
    """The smallest envelope over the ramp of tone_set's cross-fade at index n_k: the old tone (phase from the origin,
    f_old) ramps out from n_k while the new one (the same phase phi0 at frame 0, f_new) ramps in."""
    s_old, s_new = step_of(f_old), step_of(f_new)
    p0 = phase_of(phi0)
    j = np.arange(R + 1)
    # each grid's phase at n_k exactly in integers, then j frames on in double (j <= R: an error near 1e-13 rad)
    th_old = radians((p0 + n_k * s_old) & MASK) + 2.0 * np.pi * (s_old / TWO64) * j
    th_new = radians((p0 + n_k * s_new) & MASK) + 2.0 * np.pi * (s_new / TWO64) * j
    u = j / R
    w_out, w_in = 0.5 + 0.5 * np.cos(np.pi * u), 0.5 - 0.5 * np.cos(np.pi * u)
    env = np.abs(w_out * np.exp(1j * th_old) + w_in * np.exp(1j * th_new))
    return env.min()


def dip_probability(d_db):
    """Eq. (541): the share of steps whose cross-fade dips deeper than d_db, the phase difference at the step being
    uniform over a cycle and the ramp short against the beat 1/df."""
    a = 10.0 ** (-d_db / 20.0)
    return 1.0 - (2.0 / math.pi) * math.acos(a)


def part1(rng):
    print("1. The cross-fade's dip at a step of a playing 1 kHz tone, steps at random output indices")
    print("   (the share of steps whose smallest envelope over the 10 ms ramp lies D dB or more below the level)")
    depths = [1, 3, 6, 10, 20, 40]
    print("   Eq. (541):            " + "  ".join(f"{d:>2d} dB {dip_probability(d):6.3f}" for d in depths))
    trials = 4000
    for df in (0.001, 0.01, 0.1, 1.0, 10.0, 100.0):
        mins = []
        for _ in range(trials):
            n_k = int(rng.integers(10 ** 6, 10 ** 10))  # 21 s to 58 h into the output session
            mins.append(crossfade_min_envelope(0.0, n_k, 1000.0, 1000.0 + df))
        mins = np.array(mins)
        dips = -20.0 * np.log10(np.maximum(mins, 1e-12))
        shares = "  ".join(f"{d:>2d} dB {np.mean(dips >= d):6.3f}" for d in depths)
        print(f"   step {df:>7g} Hz, {trials} steps: {shares}; median dip {np.median(dips):5.2f} dB")
    print()


def part2(rng):
    print("2. A phase-continuous step is a tone on the frame-0 grid with phi0' = phase(n_k) - n_k step' (Eq. 542)")
    worst_rad = 0.0
    for _ in range(100000):
        p0 = int(rng.integers(0, TWO64, dtype=np.uint64))
        f_old = float(rng.uniform(1.0, 23999.0))
        f_new = float(rng.uniform(1.0, 23999.0))
        s_old, s_new = step_of(f_old), step_of(f_new)
        n_k = int(rng.integers(0, 2 ** 40))
        # gen_retune folded at n_k (generator.cpp, tone_fold): phase0 = phase(n_k), index0 = n_k, step = s_new
        at_k = (p0 + n_k * s_old) & MASK
        phi0_new = (at_k - n_k * s_new) & MASK                        # Eq. (542)
        for dn in (0, 1, 12345, 2 ** 33):
            n = n_k + dn
            cont = (at_k + dn * s_new) & MASK
            grid = (phi0_new + n * s_new) & MASK
            if cont != grid:
                raise SystemExit("the equivalence failed")
        # the gateway would hold phi0' in degrees as a double and send it back in radians (TONE_SET args[2])
        deg = radians(phi0_new) * 180.0 / math.pi
        back = phase_of(deg * math.pi / 180.0)
        err = abs(((back - phi0_new + 2 ** 63) & MASK) - 2 ** 63) * 2.0 * math.pi / TWO64
        worst_rad = max(worst_rad, err)
    print("   100000 random cases, frames 0 to 2^33 after the step: equal in all 64 bits")
    print(f"   phi0' through degrees as a double and back: largest error {worst_rad:.2e} rad")
    print()


def part3():
    print("3. A glide back to the frame-0 phase over T: the largest frequency offset 1/(2T) (Eq. 543)")
    for T in (0.1, 0.25, 0.5, 1.0, 2.0):
        d = 1.0 / (2.0 * T)
        cents = [1200.0 * math.log2(1.0 + d / f) for f in (20.0, 1000.0, 20000.0)]
        print(f"   T = {T:4.2f} s: {d:5.2f} Hz; {cents[0]:6.1f} cents at 20 Hz, {cents[1]:5.2f} at 1 kHz, "
              f"{cents[2]:6.3f} at 20 kHz")
    for cycles in (10, 100, 1000):
        print(f"   T = {cycles} cycles of the tone: offset at most {100.0 / (2 * cycles):.3g} % of the frequency; "
              f"T = {cycles / 20.0:g} s at 20 Hz, {cycles / 1000.0:g} s at 1 kHz")
    print()


def part4():
    print("4. A switch where the old and new frame-0 grids agree: the longest wait 1/|df| and the phase left (Eq. 544)")
    for df in (0.001, 0.01, 0.1, 1.0, 10.0, 100.0, 1000.0):
        left = math.pi * df / FS
        print(f"   step {df:>7g} Hz: wait up to {1.0 / df:>8g} s; phase left at most {left:.2e} rad "
              f"({math.degrees(left):.2e} degree)")
    print()


def main():
    rng = np.random.default_rng(20261225)
    part1(rng)
    part2(rng)
    part3()
    part4()


if __name__ == "__main__":
    main()
