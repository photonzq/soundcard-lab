"""Plan Section 155's comparison for the drawn trace at short spans (case B): the windowed sinc read at the plot's
pixels against a cascade of half-band steps to a fixed grid of 4, 8 or 16 points a frame followed by a short
interpolator (straight lines or a Catmull-Rom cubic) between the grid's points.

1. The error of each step: a sinc with Kaiser's window of 2H taps (plan Eq. 211's form, beta the best of a scan) read
   at half a point of the stream it reads; the step that makes the g-times grid reads the (g/2)-times stream, whose
   band is 0.9/g of its rate (0.45, 0.225, 0.1125 and 0.05625 for the 2x, 4x, 8x and 16x grids). And the straight lines
   and the Catmull-Rom cubic read at any place between a grid's points, where the band is 0.45/g of the grid's rate;
   the largest |G - 1| over the shift and the band (plan Eq. 212).
2. The multiplies a frame for each grid: every half-band step adds one point between each two of its input, with
   symmetric taps, H multiplies a new point (plan Eq. 551 for two steps).
3. Multiply-adds per channel per trace at 48 kHz on a plot 1200 px wide, at 2 points a pixel: the sinc at the pixels
   (2 W x 2H, H = 16) against the cascade (frames x its multiplies a frame) plus the interpolator at the pixels.

Prints only. Run with the Anaconda interpreter (a few seconds):  python halfband_drawing_numbers.py
"""
import math

import numpy as np


def kaiser(u, H, beta):
    u = np.asarray(u, dtype=float)
    w = np.where(np.abs(u) < H, np.i0(beta * np.sqrt(np.clip(1 - (u / H) ** 2, 0, None))) / np.i0(beta), 0.0)
    return np.sinc(u) * w


def err_halfband(H, beta, fmax):
    """The step's error at half a point (mu = 0.5), the case a half-band step computes, up to fmax (cycles a point)."""
    f = np.linspace(0, fmax, 301)
    ks = np.arange(-H + 1, H + 1)
    u = ks - 0.5
    G = (kaiser(u, H, beta)[None, :] * np.exp(1j * 2 * np.pi * f[:, None] * u[None, :])).sum(axis=1)
    return float(np.abs(G - 1).max())


def best_halfband(H, fmax):
    best = None
    for beta in np.arange(0.0, 10.01, 0.25):
        e = err_halfband(H, beta, fmax)
        if best is None or e < best[1]:
            best = (beta, e)
    return best


def err_local(kind, fmax):
    """Straight lines or the Catmull-Rom cubic between grid points, the largest |G - 1| over the shift and the band."""
    f = np.linspace(0, fmax, 301)
    worst = 0.0
    for mu in np.linspace(0, 1, 41)[:-1]:
        if kind == "lines":
            ks = np.arange(0, 2)
            u = ks - mu
            w = np.clip(1 - np.abs(u), 0, None)
        else:
            ks = np.arange(-1, 3)
            u = ks - mu
            x = np.abs(u)
            w = np.where(x < 1, 1.5 * x ** 3 - 2.5 * x ** 2 + 1,
                         np.where(x < 2, -0.5 * x ** 3 + 2.5 * x ** 2 - 4 * x + 2, 0))
        G = (w[None, :] * np.exp(1j * 2 * np.pi * f[:, None] * u[None, :])).sum(axis=1)
        worst = max(worst, float(np.abs(G - 1).max()))
    return worst


def main():
    print("1. The error of each step (largest |G - 1|), the input's band 0.45 of its rate")
    steps = {}
    for grid, fmax in ((2, 0.45), (4, 0.225), (8, 0.1125), (16, 0.05625)):
        row = []
        for H in (2, 3, 4, 6, 8, 12, 16):
            beta, e = best_halfband(H, fmax)
            row.append(f"H={H} {e:.1e}")
            steps[(grid, H)] = e
        print(f"   the step to the {grid:2d}x grid (band {fmax:.5f} of the rate it reads): " + ", ".join(row))
    print("   between the grid's points:")
    for grid, fmax in ((4, 0.1125), (8, 0.05625), (16, 0.028125)):
        print(f"     {grid:2d}x grid: straight lines {err_local('lines', fmax):.1e}, Catmull-Rom "
              f"{err_local('cr', fmax):.1e}")
    print()
    # the cascades: the first step a 32-tap sinc (H = 16, as Eq. 545), each later step the shortest that keeps its
    # error below 1e-3
    def shortest(grid):
        for H in (2, 3, 4, 6, 8):
            if steps[(grid, H)] < 1e-3:
                return H
        return 8
    print("2. Multiplies a frame for each grid (the first step H = 16; each later step the shortest with error < 1e-3)")
    casc = {}
    m, new_points, hs = 16, 1, [16]
    casc[2] = m
    for grid in (4, 8, 16):
        H = shortest(grid)
        new_points *= 2
        m += new_points * H
        hs.append(H)
        casc[grid] = m
        print(f"   {grid:2d}x: steps H = {hs}, {m} multiplies a frame")
    print()
    print("3. Multiply-adds per channel per trace, 48 kHz, 1200 px, 2 points a pixel (2400 points)")
    W, H = 1200, 16
    direct = 2 * W * 2 * H
    for span in (0.0005, 0.001, 0.005, 0.01, 0.025, 0.05):
        F = int(round(span * 48000))
        c8 = F * casc[8] + 2 * W * 4
        c16 = F * casc[16] + 2 * W * 2
        print(f"   span {span * 1000:5.1f} ms, {F:5d} frames ({F / W:5.2f} a pixel): sinc at the pixels {direct:6d}; "
              f"8x and Catmull-Rom {c8:6d}; 16x and lines {c16:6d}")
    s8 = (direct - 2 * W * 4) / casc[8] / W
    s16 = (direct - 2 * W * 2) / casc[16] / W
    print(f"   the cascade costs less below {s8:.2f} frames a pixel (8x and Catmull-Rom) or {s16:.2f} (16x and lines)")
    print()
    print("4. The largest gap between drawn points of each cascade, a span of 24 frames on 1200 px (50 px a frame):")
    for grid in (4, 8, 16):
        print(f"   {grid:2d}x: {50 / grid:.1f} px between grid points")


if __name__ == "__main__":
    main()
