"""The numbers of plan Section 155's part on the Meters page's peaks: how far each way of reading a peak can miss the
true peak of a band-limited signal, and what it costs per frame.

The methods, all read from one channel's samples x[n] (full scale 1):
  samples       the largest sample, as the engine's meter bank reads Peak now (meters.cpp, meters_feed)
  samples+par   a parabola through the largest sample and its two neighbours (plan Eq. 549)
  2x+par        2x oversampling by a Kaiser-windowed sinc of 32 taps (H = 16, beta 5), a parabola through the largest
                point and its neighbours
  4x            4x oversampling by the same sinc, the largest point
  4x+par        as 4x, with the parabola
  BS.1770       4x oversampling by the 48-tap FIR printed in ITU-R BS.1770-4 (10/2015), Annex 2, p. 17, the largest
                point (the standard's own true-peak meter)
  BS.1770+par   as BS.1770, with the parabola
  halfband+par  4x in two steps: 2x by the 32-tap sinc (its taps at half a frame are symmetric), then 2x again on the
                2x stream by a short sinc (H = 4, 8 taps, beta 7, the best of part 4's scan), with the parabola
A single peak is read: a tone cos(2 pi f (n - delta)), its peak at t = delta, read over the points between delta - 1
and delta + 1 frames (only this peak lies there, f <= 0.45), the worst and the best over delta in [0, 1). This is the
case of a transient, or of a tone whose peaks keep their place against the samples (f a simple fraction of f_s, as in
BS.1770-4's 3 dB under-read of a tone at f_s/4, Appendix 1 to Annex 2, p. 18); a tone that drifts against the samples
is read over many peaks at many places and reads closer to its amplitude (p. 19).

Prints only. Run with the Anaconda interpreter (about half a minute):  python meter_peak_numbers.py
"""
import math

import numpy as np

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
# The prototype h[4k + q] = phase q's tap k is symmetric (48 taps, delay 23.5 points of the 4x rate): output point
# 4m + q, sum_k h[4k + q] x[m - k], lies at the time m - (23.5 - q)/4 frames.
H_BS = np.zeros(48)
for _q in range(4):
    H_BS[_q::4] = BS1770[_q]

PAD = 80
N = np.arange(-PAD, PAD + 1)
HB_H, HB_BETA = 4, 7.0  # the cascade's second step: H = 4 with the best beta of part 4's scan


def kaiser(u, H, beta):
    """Plan Eq. 211's form: sinc(u) times Kaiser's window over |u| < H."""
    u = np.asarray(u, dtype=float)
    w = np.where(np.abs(u) < H, np.i0(beta * np.sqrt(np.clip(1 - (u / H) ** 2, 0, None))) / np.i0(beta), 0.0)
    return np.sinc(u) * w


_MATS = {}


def recon(x, t, H=16, beta=5.0):
    """x (at frames N) read at the times t by the windowed sinc (the matrix of taps kept for each grid of times)."""
    key = (tuple(np.round(t, 6)), H, beta)
    if key not in _MATS:
        _MATS[key] = kaiser(np.asarray(t)[:, None] - N[None, :], H, beta)
    return _MATS[key] @ x


def vertex(ym, y0, yp):
    """Plan Eq. 549: the top of the parabola through three points equally spaced, or y0 where it is no maximum."""
    den = ym - 2 * y0 + yp
    if den < 0 and y0 >= ym and y0 >= yp:
        return y0 - (yp - ym) ** 2 / (8 * den)
    return y0


def peak(t, y, delta, parabola):
    """The largest point within a frame of the peak (t sorted), refined by the parabola if asked."""
    inside = np.nonzero((t >= delta - 1) & (t <= delta + 1))[0]
    i = int(inside[np.argmax(y[inside])])
    if not parabola or i == 0 or i == len(y) - 1:
        return float(y[i])
    return float(vertex(y[i - 1], y[i], y[i + 1]))


def points(method, x, delta):
    """The method's points (times t in frames, values y) around the peak at delta."""
    if method in ("samples", "samples+par"):
        keep = (N >= -2) & (N <= 3)
        return N[keep].astype(float), x[keep]
    if method == "2x+par":
        t = np.arange(-4, 7) / 2
        return t, recon(x, t)
    if method in ("4x", "4x+par"):
        t = np.arange(-8, 13) / 4
        return t, recon(x, t)
    if method in ("BS.1770", "BS.1770+par"):
        t, y = [], []
        for j in range(-10, 14):  # points at (j + 0.5)/4 frames
            q = j % 4
            m = (j + 24 - q) // 4
            idx = m - np.arange(12) + PAD
            t.append((j + 0.5) / 4)
            y.append(float(np.sum(H_BS[q::4] * x[idx])))
        return np.array(t), np.array(y)
    if method == "halfband+par":
        t2 = np.arange(-12, 17) / 2  # the 2x stream: samples and the 32-tap sinc at half frames
        y2 = recon(x, t2)
        t = np.arange(-8, 13) / 4
        key = ("hb2", HB_H, HB_BETA)
        if key not in _MATS:
            _MATS[key] = kaiser((t[:, None] - t2[None, :]) * 2, HB_H, HB_BETA)
        return t, _MATS[key] @ y2
    raise ValueError(method)


METHODS = ["samples", "samples+par", "2x+par", "4x", "4x+par", "BS.1770", "BS.1770+par", "halfband+par"]
# multiply-adds per frame per channel; the multiplies where symmetric taps are added first
COST = {"samples": (0, 0), "samples+par": (0, 0), "2x+par": (32, 16), "4x": (96, 80), "4x+par": (96, 80),
        "BS.1770": (48, 48), "BS.1770+par": (48, 48), "halfband+par": (48, 24)}


def db(r):
    return 20 * math.log10(r) if r > 0 else -math.inf


def part1():
    print("1. The BS.1770-4 FIR as printed (Annex 2, p. 17): each phase's gain at 0 Hz and its place")
    for q in range(4):
        c = np.array(BS1770[q])
        print(f"   phase {q}: taps sum to {c.sum():.6f} ({db(c.sum()):+.3f} dB), point at {(23.5 - q) / 4:.3f} frames "
              f"back, i.e. {1 - ((23.5 - q) / 4 - 5):.3f} of a frame after a sample")
    print(f"   prototype symmetric: {np.allclose(H_BS, H_BS[::-1])}; its 48 taps sum to {H_BS.sum():.6f} (4 for unit "
          f"gain)")
    print()


def part2():
    print("2. A single peak read by each method: the reading against the true peak, worst and best over its place")
    fgrid = np.round(np.arange(0.005, 0.4501, 0.005), 3)
    deltas = np.linspace(0, 1, 80, endpoint=False)
    bands = (0.02, 0.10, 0.25, 0.40, 0.45)
    res = {m: {} for m in METHODS}
    for f in fgrid:
        for m in METHODS:
            lo, hi = math.inf, -math.inf
            for d in deltas:
                x = np.cos(2 * math.pi * f * (N - d))
                t, y = points(m, x, d)
                r = peak(t, y, d, m.endswith("+par"))
                lo, hi = min(lo, r), max(hi, r)
            res[m][f] = (lo, hi)
    for m in METHODS:
        cells = []
        for b in bands:
            lo = min(v[0] for f, v in res[m].items() if f <= b + 1e-9)
            hi = max(v[1] for f, v in res[m].items() if f <= b + 1e-9)
            cells.append(f"to {b:.2f} fs {db(lo):+8.3f}/{db(hi):+6.3f}")
        print(f"   {m:13s} " + "; ".join(cells))
    print("   (each cell: the lowest and the highest reading in dB against the true peak, over f up to the band and "
          "over the peak's place)")
    for m in ("4x+par", "BS.1770", "BS.1770+par", "halfband+par"):
        for f in (0.01, 0.25, 0.40, 0.45):
            lo, hi = res[m][f]
            print(f"     {m:13s} at {f:.2f} fs: {db(lo):+.3f} to {db(hi):+.3f} dB")
    print()
    return res


def part3():
    print("3. Closed forms for one tone (plan Eqs. 548 and 550): points 1/L frame apart, the peak midway between two")
    print("   points; L = 1 is the samples themselves")
    for L in (1, 2, 4, 8):
        row = []
        for f in (0.05, 0.10, 0.20, 0.25, 0.40, 0.45):
            a = math.pi * f / L  # half the phase step h/2
            pts = math.cos(a)
            par = math.cos(a) * (1 + 0.5 * math.sin(a) ** 2)
            row.append(f"{f:.2f}: {db(pts):+7.3f} / {db(par):+7.4f}")
        print(f"   L = {L}: " + "; ".join(row))
    print("   (each cell: f / f_s: the largest point / with the parabola, dB)")
    print()


def part4():
    print("4. The second step of the halfband cascade: a short sinc on the 2x stream, whose tones lie below 0.225 of its")
    print("   rate (0.45 f_s); the largest |G - 1| over the shift, the best beta of a scan")
    fs_ = np.linspace(0, 0.225, 226)
    for H in (2, 3, 4, 6, 8):
        best = None
        for beta in np.arange(0.0, 8.01, 0.25):
            worst = 0.0
            for mu in np.linspace(0, 1, 21)[:-1]:
                ks = np.arange(-H + 1, H + 1)
                u = ks - mu
                w = kaiser(u, H, beta)
                G = (w[None, :] * np.exp(1j * 2 * np.pi * fs_[:, None] * u[None, :])).sum(axis=1)
                worst = max(worst, float(np.abs(G - 1).max()))
            if best is None or worst < best[1]:
                best = (beta, worst)
        print(f"   H = {H} ({2 * H} taps, {H} multiplies a point by symmetry at mu = 0.5): beta {best[0]:.2f}, "
              f"error {best[1]:.2e} ({db(best[1]):.1f} dB)")
    print()


def part5():
    print("5. Cost per channel: multiply-adds (MACs) a frame, and a second at two settings")
    print("   the meter bank now: about 35 MACs and 20 additions and comparisons a frame (A: 3 biquads, C: 2, Fast,")
    print("   Slow and Leq for Z, A and C; meters.cpp, meters_feed)")
    for m in METHODS:
        mac, mul = COST[m]
        print(f"   {m:13s} {mac:3d} MACs a frame ({mul:3d} multiplies with symmetric taps added first); "
              f"48 kHz x 2 ch: {mac * 96000 / 1e6:6.2f} M/s; 384 kHz x 8 ch: {mac * 3072000 / 1e6:7.1f} M/s")
    print("   samples+par: a parabola (about 10 operations) at each local largest magnitude near the running peak only")
    print()


def main():
    part1()
    part3()
    part4()
    part2()
    part5()


if __name__ == "__main__":
    main()
