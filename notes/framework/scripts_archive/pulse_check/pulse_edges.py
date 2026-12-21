"""The band-limited square and pulse of the engine's wave source (engine/src/generator.cpp: wave_value, kernel,
kFc = 0.45 cycles per frame, Kaiser beta 14.5, half-width kZ = 48 frames, h normalised to unit area; a step J at t_e
plays as naive + J r(n - t_e), r = H - u): how far a band-limited edge overshoots, and the peak of a pulse of a given
width in frames, for the headroom a pulse needs. The engine's square of duty d runs from -2A d to 2A (1 - d), so a
pulse of width w frames at frequency f has d = w f / fs and the step between its edges is 2A. No arguments.
"""
import numpy as np

KFC, BETA, KZ = 0.45, 14.5, 48
O = 2048                                     # points per frame
t = np.arange(-KZ * O, KZ * O + 1) / O
x = 2 * KFC * t
h = 2 * KFC * np.sinc(x) * np.i0(BETA * np.sqrt(np.clip(1 - (t / KZ) ** 2, 0, None))) / np.i0(BETA)
h /= np.trapezoid(h, t)                      # unit area, as the engine normalises it
H = np.concatenate([[0.0], np.cumsum((h[1:] + h[:-1]) / 2) / O])   # H(t) = integral of h from -kZ to t
PAD = 128 * O                                # H is 0 before -kZ and 1 after kZ: room for wide pulses
H = np.concatenate([np.zeros(PAD), H, np.ones(PAD)])
t = np.arange(len(H)) / O - KZ - 128
print(f"step: largest value of H {H.max():.5f} (overshoot {100 * (H.max() - 1):.3f} % of the step), "
      f"smallest {H.min():.5f}")
print("a pulse of width w frames, edges 2A apart in level: its peak above the baseline, as a share of 2A")
for w in (0.25, 0.5, 1, 2, 3, 5, 10, 48, 100):
    k = int(round(w * O))
    p = H[k:] - H[:-k] if k > 0 else np.zeros(1)   # H(t) - H(t - w): the pulse's shape above its baseline
    print(f"  w = {w:6.2f} frames: peak {p.max():.4f}, area {np.trapezoid(p, t[k:]):.4f} frames "
          f"(the naive pulse's {w:g})")

print("a 1-frame pulse as the output samples it, as a share of 2A: edges on sample instants (0 and 1), and centred on a")
print("sample (edges at -0.5 and 0.5)")
for name, t0 in (("edges on samples", 0.0), ("centred on a sample", -0.5)):
    n = np.arange(-4, 6)
    v = np.interp(n - t0, t, H) - np.interp(n - t0 - 1.0, t, H)
    print(f"  {name:20s}: " + " ".join(f"{x:+.3f}" for x in v) + f"   (samples n = {n[0]} to {n[-1]})")
