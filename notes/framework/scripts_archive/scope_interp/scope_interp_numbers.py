"""The numbers of plan Section 155: the scope's trace reconstructed between its samples and its true peaks at long spans.

1. Interpolation kernels for the trace between samples. For a component e^{i 2 pi f n} (f in cycles per frame) a kernel
   h read at the fractional position mu gives G(f, mu) = sum_k h(k - mu) e^{i 2 pi f (k - mu)} (plan Eq. 212); the
   error |G - 1|, the largest over mu in [0, 1) and over f up to 0.40 and up to 0.45, is printed for: straight lines
   (the trace as drawn now), Catmull-Rom cubic, Lanczos-3 and -4, and Kaiser-windowed sincs of 2H taps (plan Eq. 211),
   beta the best of a scan, with Eq. 211's own H = 16, beta = 7 (the scope average's kernel, scope_average.h).
2. The true peak missed: a sine read only at points 1/n frame apart reads at least cos(pi f / n) of its peak (ITU-R
   BS.1770-4, Appendix 1 to Annex 2, p. 19; its table, p. 20); with a parabola through the largest point and its two
   neighbours the miss is far smaller: one peak, the worst over its place, by search and by plan Eq. 550, n = 1 to 8.
3. The false envelope that the raw samples' column extremes draw: a tone near f_s / 2 read at whole frames, columns of
   k frames, the smallest and largest column maximum against the tone's amplitude; and the beat period f_s / (f_s - 2f).
4. Multiply-adds per channel per trace for spans of 0.5 ms to 10 s at 48 kHz on a plot 1200 px wide: the trace at 2
   points a pixel while the page gets samples (up to 2 frames a pixel), the true-peak envelope beyond (n = 4, three new
   points a frame); each multiply-add counted as two operations against a real FFT of 32768 points (about
   2.5 N log2 N operations) as a scale; and the most per second when every trace is reconstructed, since traces never
   overlap (interfaces.md, Section 24: at most f_s / S traces a second of S frames each).

Prints only. Run with the Anaconda interpreter (a few seconds):  python scope_interp_numbers.py
"""
import math

import numpy as np

FS = 48000.0


def kaiser_sinc(H, beta):
    """Plan Eq. 211: h(u) = sinc(u) I0(beta sqrt(1 - (u/H)^2)) / I0(beta), taps k = -H+1 .. H around the point."""
    def h(u):
        u = np.asarray(u, dtype=float)
        w = np.where(np.abs(u) < H, np.i0(beta * np.sqrt(np.clip(1 - (u / H) ** 2, 0, None))) / np.i0(beta), 0.0)
        return np.sinc(u) * w
    return h, np.arange(-H + 1, H + 1)


def lanczos(a):
    def h(u):
        u = np.asarray(u, dtype=float)
        return np.where(np.abs(u) < a, np.sinc(u) * np.sinc(u / a), 0.0)
    return h, np.arange(-a + 1, a + 1)


def linear():
    def h(u):
        u = np.asarray(u, dtype=float)
        return np.clip(1 - np.abs(u), 0, None)
    return h, np.arange(0, 2)


def catmull_rom():
    def h(u):
        x = np.abs(np.asarray(u, dtype=float))
        return np.where(x < 1, 1.5 * x ** 3 - 2.5 * x ** 2 + 1, np.where(x < 2, -0.5 * x ** 3 + 2.5 * x ** 2 - 4 * x + 2, 0))
    return h, np.arange(-1, 3)


def worst_error(kernel, fmax):
    h, ks = kernel
    mus = np.linspace(0, 1, 51)[:-1]
    fs_ = np.linspace(0, fmax, 451)
    worst = 0.0
    for mu in mus:
        u = ks - mu
        w = h(u)
        G = (w[None, :] * np.exp(1j * 2 * np.pi * fs_[:, None] * u[None, :])).sum(axis=1)
        worst = max(worst, float(np.abs(G - 1).max()))
    return worst


def db(x):
    return 20 * math.log10(x) if x > 0 else -math.inf


# ITU-R BS.1770-4 (10/2015), Annex 2, p. 17: the four phases of its 48-tap interpolating FIR, 12 taps each, as printed.
BS1770 = [
    [0.0017089843750, 0.0109863281250, -0.0196533203125, 0.0332031250000, -0.0594482421875, 0.1373291015625,
     0.9721679687500, -0.1022949218750, 0.0476074218750, -0.0266113281250, 0.0148925781250, -0.0083007812500],
    [-0.0291748046875, 0.0292968750000, -0.0517578125000, 0.0891113281250, -0.1665039062500, 0.4650878906250,
     0.7797851562500, -0.2003173828125, 0.1015625000000, -0.0582275390625, 0.0330810546875, -0.0189208984375],
    [-0.0189208984375, 0.0330810546875, -0.0582275390625, 0.1015625000000, -0.2003173828125, 0.7797851562500,
     0.4650878906250, -0.1665039062500, 0.0891113281250, -0.0517578125000, 0.0292968750000, -0.0291748046875],
    [-0.0083007812500, 0.0148925781250, -0.0266113281250, 0.0476074218750, -0.1022949218750, 0.9721679687500,
     0.1373291015625, -0.0594482421875, 0.0332031250000, -0.0196533203125, 0.0109863281250, 0.0017089843750],
]


def bs1770_error(fmax):
    """Each phase as an interpolator at its own place: the 48-tap prototype is symmetric with its centre 23.5 points of
    the 4x rate from its first tap, so phase q, sum_k c_k x[m - k], stands for the time m - (23.5 - q)/4 frames. The
    error |G - 1|, G = sum_k c_k e^{i 2 pi f (d_q - k)} with d_q = (23.5 - q)/4, up to fmax, the largest over the four
    phases; and the largest gain error at 0 Hz."""
    fs_ = np.linspace(0, fmax, 451)
    worst, dc = 0.0, 0.0
    for q, c in enumerate(BS1770):
        c = np.array(c)
        m = np.arange(len(c))
        d = (23.5 - q) / 4
        G = (c[None, :] * np.exp(1j * 2 * np.pi * fs_[:, None] * (d - m)[None, :])).sum(axis=1)
        worst = max(worst, float(np.abs(G - 1).max()))
        dc = max(dc, abs(float(c.sum()) - 1))
    return worst, dc


def part1():
    print("1. Reconstruction filters for the trace: accuracy and operations")
    print("   error: the largest |G(f, mu) - 1| over the shift mu; operations: multiply-adds (MACs), T taps")
    print("   cost columns: MACs per drawn point (T, coefficients from a table of the M phases a trace uses);")
    print("   MACs per frame for the 4x true-peak envelope (3 T: the fourth point is the sample itself); a 10 ms trace")
    print("   at 1200 px drawn with 2 points a pixel (2400 points); the envelope of every frame, per second at 48 kHz")
    print("   (3 T x 48000)")
    rows = [("straight lines (now)", linear(), 2), ("Catmull-Rom cubic", catmull_rom(), 4),
            ("Lanczos-3", lanczos(3), 6), ("Lanczos-4", lanczos(4), 8)]
    best = {}
    for H in (4, 6, 8, 12, 16, 24, 32):
        b = None
        for beta in np.arange(0.0, 14.01, 0.5):
            e = worst_error(kaiser_sinc(H, beta), 0.45)
            if b is None or e < b[1]:
                b = (beta, e)
        best[H] = b[0]
        rows.append((f"Kaiser sinc H={H}, beta {b[0]:.1f}", kaiser_sinc(H, b[0]), 2 * H))
    rows.append(("Eq. 211 sinc H=16, beta 7", kaiser_sinc(16, 7.0), 32))
    for name, k, T in rows:
        e40, e45 = worst_error(k, 0.40), worst_error(k, 0.45)
        print(f"   {name:28s} T={T:2d}: to 0.40 fs {e40:.2e} ({db(e40):6.1f} dB), to 0.45 fs {e45:.2e} "
              f"({db(e45):6.1f} dB); MACs: {T} a point, {3 * T} a frame, {2400 * T / 1e3:6.1f} k a 10 ms trace, "
              f"{3 * T * 48000 / 1e6:5.2f} M a second")
    e40, dc = bs1770_error(0.40)
    e45, _ = bs1770_error(0.45)
    print(f"   {'BS.1770-4 FIR, 4 phases x 12':28s} T=12: to 0.40 fs {e40:.2e} ({db(e40):6.1f} dB), to 0.45 fs {e45:.2e} "
          f"({db(e45):6.1f} dB) at its four positions only; gain at 0 Hz off by at most {dc:.4f}; MACs: 12 a point, "
          f"48 a frame (none of its phases is the sample itself)")
    print("   coefficient memory: M phases x T taps (a 10 ms trace: M = 5, T = 32: 160 values); with taps worked out "
          "per point instead,\n   a windowed sinc costs a sine and a Bessel series per tap, about ten times the MACs")
    print()


def part2():
    print("2. The true peak missed by a sine read at points 1/n frame apart (worst case over the phase)")
    print("   BS.1770-4's formula, 20 log10 cos(pi f / n) dB:")
    for n in (1, 2, 4, 8, 16):
        print(f"     n = {n:2d}: at 0.25 fs {db(math.cos(math.pi * 0.25 / n)):8.3f} dB, at 0.45 fs "
              f"{db(math.cos(math.pi * 0.45 / n)):8.3f} dB, at 0.50 fs {db(math.cos(math.pi * 0.5 / n)):8.3f} dB")
    print("   with a parabola through the largest point and its neighbours: one peak, the points within a frame of it")
    print("   (only this peak lies there for f <= 0.45), worst over its place, by search and by plan Eq. 550:")
    for n in (1, 2, 4, 8):
        out = []
        for f in (0.25, 0.40, 0.45):
            worst = 1.0
            t = np.arange(-2 * n, 2 * n + 1) / n  # frames, points 1/n apart
            for dl in np.linspace(0, 1 / n, 2000, endpoint=False):  # the peak at t = dl, between two points
                y = np.cos(2 * math.pi * f * (t - dl))
                inside = np.nonzero(np.abs(t - dl) <= 1)[0]
                i = int(inside[np.argmax(y[inside])])
                ym, y0, yp = y[i - 1], y[i], y[i + 1]
                den = ym - 2 * y0 + yp
                peak = y0 - (yp - ym) ** 2 / (8 * den) if den < 0 else y0
                worst = min(worst, peak)
            a = math.pi * f / n
            closed = math.cos(a) * (1 + 0.5 * math.sin(a) ** 2)
            out.append(f"at {f:.2f} fs {db(worst):8.4f} dB (Eq. 550 {db(closed):8.4f})")
        print(f"     n = {n}: " + ", ".join(out))
    print()


def part3():
    print("3. The false envelope of raw-sample column extremes, a full-scale tone near f_s/2 at 48 kHz")
    for f_hz, k in ((23300.0, 2), (23300.0, 4), (23900.0, 4), (20000.0, 3)):
        f = f_hz / FS
        n = np.arange(0, 200000)
        x = np.cos(2 * math.pi * f * n + 0.3)
        cols = len(n) // k
        colmax = np.abs(x[: cols * k]).reshape(cols, k).max(axis=1)
        beat = 1.0 / abs(1 - 2 * f) if abs(1 - 2 * f) > 0 else math.inf
        print(f"   {f_hz / 1000:5.1f} kHz, {k} frames a column: column maxima from {colmax.min():.3f} to "
              f"{colmax.max():.3f} of the amplitude; beat period of |x[n]| {beat:.1f} frames ({beat / k:.1f} columns)")
    print()


def part3b():
    print("3b. Raw-sample column maxima against the waveform's own maximum in the same column, any tone up to 0.45 fs")
    print("    (the largest shortfall, a fraction of the amplitude, over frequency, phase and the column's start)")
    fgrid = np.linspace(0.005, 0.45, 179)
    phases = np.linspace(0, 2 * math.pi, 240, endpoint=False)
    for k in (1, 2, 3, 4, 6, 8, 10, 12, 16, 24, 32):
        worst = 0.0
        tdense = np.linspace(0, k, 64 * k + 1)[:-1]  # the column's time, frames 0 .. k
        tn = np.arange(k)
        where = 0.0
        for f in fgrid:
            cont = np.cos(2 * math.pi * f * tdense[None, :] + phases[:, None]).max(axis=1)
            raw = np.cos(2 * math.pi * f * tn[None, :] + phases[:, None]).max(axis=1)
            w = float((cont - raw).max())
            if w > worst:
                worst, where = w, f
        print(f"    {k:3d} frames a column: shortfall at most {worst:.4f} of the amplitude, at {where:.4f} fs")
    for m in (3, 4, 5, 6):  # tones at fs/m: their samples repeat m phases, whatever the column's width
        print(f"    a tone at fs/{m} read only at its samples: at worst {math.cos(math.pi / m):.4f} of its amplitude "
              f"({db(math.cos(math.pi / m)):.2f} dB), at any width")
    print()


def part4():
    print("4. Multiply-adds per channel per trace at 48 kHz, a plot 1200 px wide")
    print("   short spans: the trace at 2 points a pixel, 32 taps each; long spans: the true-peak envelope, 3 new points a")
    print("   frame (the fourth is the sample) by the 32-tap sinc, 96 MACs a frame, or 48 in two half-band steps; and")
    print("   the most per second over every trace, which never overlap (at most f_s / S traces a second, S frames each)")
    px = 1200
    H, L = 16, 4
    fft = 2.5 * 32768 * 15
    print(f"   a real FFT of 32768 points as a scale: about {fft / 1e6:.2f} million operations")
    for span in (0.0005, 0.001, 0.01, 0.025, 0.1, 1.0, 10.0):
        frames = int(round(span * FS))
        s = frames / px
        if frames <= 2 * px:
            mac = 2 * px * 2 * H
            what = "2 points a pixel"
        else:
            mac = frames * (L - 1) * 2 * H
            what = f"envelope, {L} points a frame"
        per_s = mac * FS / frames
        print(f"   span {span * 1000:7.1f} ms: {frames:6d} frames, {s:7.2f} frames a pixel, {what}: "
              f"{mac / 1e6:8.3f} M MACs a trace ({2 * mac / fft:6.2f} FFTs); every trace: {per_s / 1e6:7.2f} M MACs/s")
    print()


def main():
    part1()
    part2()
    part3()
    part3b()
    part4()


if __name__ == "__main__":
    main()
