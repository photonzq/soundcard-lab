"""The numbers of plan Section 110.10 (where the fast path runs with ASIO): the loop's delay of Eq. (448) and the
crossover of Eq. (42) for buffer sizes N of 64, 256 and 2048 frames at 192 kHz, with the fast path in the callback
(m = 0), in a thread fed by the callback that finishes in time (m = 1) and in one that misses a callback (m = 2); and
the two counts of work not bounded by the half. Prints only; writes nothing.

Inputs, each with its source:
- f_s = 192 000 Hz: the rate of the E2x2's runs (e2x2_frame_drops.md).
- L_in = L_out = N: one half each, the latencies the SDK's header calls usual for the input and the least for the
  output (common/asio.h, the comment of ASIOGetLatencies; plan reference [L3]). A driver's own values come from the
  probe of phase 2.
- tau = 0: the converters' filters and the path (Eq. 43); not measured for the E2x2, so left out, which shortens
  every row by the same tau.
- T_f = 1.0 ms: the filter example of plan Section 24.1 (two poles of 0.5 ms).
- phase margin 45 degrees: Eq. (42) then gives f_c = 1 / (8 T_loop), as in Section 24.1.
- T_loop = 134.5 ms: the best measured row of Table 27 (Section 24.1), for scale.
- f_d = 1 Hz: kFastMeanMinHz, the lowest frequency whose period the one-period mean holds (engine/src/feedback.h).
- gap_max = 2 s: csz.gap_max_seconds (engine/apps/engine_main.cpp); a gap up to it is filled with zeros.

    python fast_path_numbers.py"""

FS = 192_000.0
T_F = 1.0e-3
TAU = 0.0
PHI_M = 45.0
T_TODAY = 134.5e-3


def t_loop(n, m):
    """Eq. (448): (D + m N) / f_s + tau + T_f, with D = L_in + L_out = 2 N."""
    d = 2 * n
    return (d + m * n) / FS + TAU + T_F


def f_c(t):
    """Eq. (42): (90 - phi_m) / (360 T_loop)."""
    return (90.0 - PHI_M) / (360.0 * t)


print("Eq. (42) on the measured row of Table 27: T_loop = 134.5 ms, f_c = %.3f Hz" % f_c(T_TODAY))
print()
print("N      N/f_s (ms)  D/f_s (ms)   m=0: T (ms), f_c (Hz)   m=1: T, f_c        m=2: T, f_c     f_c(1)/f_c(0)")
for n in (64, 256, 2048):
    row = [f"{n:<6d} {n / FS * 1e3:10.4f} {2 * n / FS * 1e3:11.4f}"]
    for m in (0, 1, 2):
        t = t_loop(n, m)
        row.append(f"   {t * 1e3:8.4f}, {f_c(t):8.3f}")
    ratio = f_c(t_loop(n, 1)) / f_c(t_loop(n, 0))
    row.append(f"   {ratio:.4f} ({(ratio - 1) * 100:+.1f} %)")
    print("".join(row))
print()
# the substitution shown in the text, N = 2048
n = 2048
print("N = 2048, m = 0: (4096 + 0) / 192000 s = %.4f ms; + 1.0 ms = %.4f ms; f_c = 1 / (8 x %.6f s) = %.3f Hz"
      % (2 * n / FS * 1e3, t_loop(n, 0) * 1e3, t_loop(n, 0), f_c(t_loop(n, 0))))
print("N = 2048, m = 1: (4096 + 2048) / 192000 s = %.4f ms; + 1.0 ms = %.4f ms; f_c = 1 / (8 x %.6f s) = %.3f Hz"
      % (3 * n / FS * 1e3, t_loop(n, 1) * 1e3, t_loop(n, 1), f_c(t_loop(n, 1))))
print()
# work not bounded by the half
L = round(FS / 1.0)
print("one-period mean at f_d = 1 Hz: L = round(192000 / 1) = %d frames; against a half of 64 frames: %.0f times" % (
    L, L / 64))
print("one-period mean history per demodulator: %d frames x 2 values x 8 bytes = %.2f MB; two demodulators %.2f MB" % (
    L, L * 2 * 8 / 1e6, 2 * L * 2 * 8 / 1e6))
g = round(0.100 * FS)
print("a drop-out of 100 ms at 192 kHz: G = %d frames of zeros, %.0f halves of 64 frames" % (g, g / 64))
print("the longest gap filled with zeros: 2 s x 192000 = %d frames" % round(2.0 * FS))
