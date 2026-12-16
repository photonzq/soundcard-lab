"""HFT144D against its source (framework_plan.md, Section 84): the coefficients of the engine (engine/src/spectrum.cpp),
the gateway (gateway/src/processing.cpp) and the client (frontend/scm_client/processing.py) against G. Heinzel,
A. Ruediger, R. Schilling, "Spectrum and spectral density estimation by the Discrete Fourier transform (DFT), ...",
MPI for Gravitational Physics, 15 February 2002 ([H]), Section D.3.5, p. 47, Eq. (178); and every characteristic [H]
prints for it, computed from those coefficients: NENBW (Eq. 179), the 3 dB width (Eq. 180), the maximum amplitude
error e_max (Eq. 181, defined p. 15), the first zero and the highest sidelobe (p. 47 and Figure 44, p. 80), the
sidelobe drop rate (Table 2, p. 29), and the recommended overlap with the amplitude flatness, power flatness and
overlap correlation there (p. 47; definitions pp. 18-20, Eq. 27). Prints value, reference, difference and the
tolerance (half a unit of the last printed digit). The response is the DTFT of the periodic window of N samples,
from Dirichlet kernels, at N = 8192 (the main page's default) and N = 2^20 (near Heinzel's graphs' long-window limit).
Arguments: the repository root.

    python hft144d_verify.py <repository root>"""
import math
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(ROOT / "frontend"))
from scm_client import processing as P  # noqa: E402

# [H] Eq. (178): w_j = 1 - 1.96760033 cos z + 1.57983607 cos 2z - 0.81123644 cos 3z + 0.22583558 cos 4z
#                      - 0.02773848 cos 5z + 0.00090360 cos 6z, z = 2 pi j / N, j = 0 .. N-1 (Eq. 159)
H178 = [1.0, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848, 0.00090360]
fails = []


def check(name, value, ref, tol):
    ok = abs(value - ref) <= tol
    if not ok:
        fails.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {ref:.6g}, difference {value - ref:.3g}, "
          f"tolerance {tol:.3g}")


def parse(text, pattern):
    m = re.search(pattern, text, re.S)
    return [float(v) for v in re.findall(r"[-+]?\d+\.\d+(?:e[-+]?\d+)?", m.group(1))]


print("the coefficients, against [H] Eq. (178)")
eng = parse((ROOT / "engine/src/spectrum.cpp").read_text(encoding="utf-8"), r"hft144d\[7\] = \{([^}]*)\}")
gw = parse((ROOT / "gateway/src/processing.cpp").read_text(encoding="utf-8"), r"kHFT144D\[\] = \{([^}]*)\}")
py = list(P.WINDOWS["hft144d"])
for name, a in (("engine", eng), ("gateway", gw), ("client", py)):
    check(f"{name}: the seven coefficients equal Eq. (178)'s digits (1 = yes)", float(a == H178), 1, 0)
check("w(0) = sum (-1)^k a_k, Eq. (161) (exactly 0 for a continuous end)",
      sum((-1) ** k * v for k, v in enumerate(H178)), 0.0, 1e-15)

a = np.array(H178)
s = np.array([(-1) ** k for k in range(len(a))], dtype=float)


def response(f, n):
    """|W(f)| of the periodic window of n samples at f bins (array), from Dirichlet kernels: sum_k s_k a_k / 2
    [D(f - k) + D(f + k)], D(g) = sum_j exp(-2 pi i g j / n) = exp(-i pi g (n - 1) / n) sin(pi g) / sin(pi g / n)."""
    f = np.asarray(f, dtype=float)
    out = np.zeros(f.shape, dtype=complex)
    for k in range(len(a)):
        for g in (f - k, f + k):
            num, den = np.sin(np.pi * g), np.sin(np.pi * g / n)
            d = np.where(np.abs(den) < 1e-300, n, num / np.where(np.abs(den) < 1e-300, 1, den))
            out += s[k] * a[k] / 2 * d * np.exp(-1j * np.pi * g * (n - 1) / n)
    return np.abs(out)


for n in (8192, 2 ** 20):
    print(f"\nthe characteristics at N = {n}")
    w = P.window("hft144d", n)
    nenbw = n * np.sum(w * w) / np.sum(w) ** 2
    check("NENBW = N sum w^2 / (sum w)^2 against Eq. (179) (bins)", nenbw, 4.5386, 5e-5)
    w0 = response(np.array([0.0]), n)[0]
    check("|W(0)| = sum w (the coherent sum)", w0, np.sum(w), 1e-9 * np.sum(w))
    db = lambda f: 20 * np.log10(response(f, n) / w0)  # noqa: E731
    f = np.linspace(0, 0.5, 50001)
    e = db(f)
    i = int(np.argmax(e))
    check("e_max, the largest deviation from 0 dB within 0.5 bin, against Eq. (181) (dB)", e[i], 0.0021, 5e-5)
    print(f"    at {f[i]:.4f} bins; at 0.5 bin {e[-1]:.5f} dB; in amplitude {100 * (10 ** (e[i] / 20) - 1):.4f} %")
    check("  the same in %, against Eq. (181)'s 0.0245 %", 100 * (10 ** (e[i] / 20) - 1), 0.0245, 5e-5)
    # the 3 dB width: where 20 log10 |W| falls 3 dB, by bisection on the main lobe's flank
    for level, what in ((-3.0, "-3 dB"), (10 * math.log10(0.5), "half power, -3.0103 dB")):
        lo, hi = 0.5, 4.0
        for _ in range(80):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if db(np.array([mid]))[0] > level else (lo, mid)
        print(f"    3 dB width, twice the {what} point: {2 * lo:.6f} bins (Eq. (180): 4.4697)")
        if level == -3.0:
            check("3 dB width at -3 dB against Eq. (180), to one unit of its last digit (bins)", 2 * lo, 4.4697, 1.5e-4)
    # the first zero: |W| is 0 at 7 bins (a seven-term cosine sum is 0 at every whole f >= 7) and stays above the
    # sidelobes' level everywhere before it (the main lobe)
    check("|W(7)| / |W(0)| at 7.00 bins, the first zero", response(np.array([7.0]), n)[0] / w0, 0.0, 1e-12)
    g = np.linspace(0.33, 6.999, 66691)  # from the flat top's crest (0.32 bins) to just before 7 bins
    check("  no zero before it: the main lobe falls without a dip from 0.33 to 6.999 bins (1 = yes)",
          float(np.all(np.diff(db(g)) < 0)), 1, 0)
    # the highest sidelobe beyond the first zero, on a fine grid to 60 bins, then coarser to N / 2
    g = np.concatenate([np.linspace(7.0005, 60, 600000), np.linspace(60, min(n / 2 - 1, 4000), 400000)])
    sl = db(g)
    # the local maxima: each sidelobe's peak, refined on a finer grid around it
    peaks = [int(i) for i in np.where((sl[1:-1] > sl[:-2]) & (sl[1:-1] >= sl[2:]))[0] + 1]
    refined = []
    for i in peaks[:40]:
        h = np.linspace(g[i - 1], g[i + 1], 2001)
        v = db(h)
        refined.append((float(v.max()), float(h[int(np.argmax(v))])))
    top = sorted(refined, reverse=True)[:4]
    print("    the four highest sidelobes (dB at bins): " + ", ".join(f"{v:.3f} at {f:.4f}" for v, f in top))
    near = max((r for r in refined if r[1] < 8.0), default=(np.nan, np.nan))
    check("the near-in sidelobe against [H] p. 47's -144.1 dB (dB)", near[0], -144.1, 0.05)
    check("  its place against Figure 44's 7.073 bins (bins)", near[1], 7.073, 5e-4)
    check("the highest sidelobe anywhere, to [H]'s printed -144.1 dB within 0.06 dB (dB)", top[0][0], -144.1, 0.06)
    # the sidelobe drop rate: the sidelobes' peaks lie near the half bins; their slope from 100 to 1000 bins
    if n == 2 ** 20:
        peaks = np.arange(100.5, 1000.5, 1.0)
        pk = db(peaks)
        slope = np.polyfit(np.log10(peaks), pk, 1)[0]
        check("sidelobe drop rate n in f^-n from 100 to 1000 bins, against Table 2's 3", -slope / 20, 3.0, 0.01)

# the overlap characteristics, [H] pp. 18-20: AF the least over the largest summed window, PF the same with w^2,
# OC(r) = sum_{j < rN} w_j w_{j + (1 - r) N} / sum w_j^2 (Eq. 27), ROV the overlap of the largest AF - OC
print("\nthe overlap characteristics at N = 100000, overlaps in steps of 0.1 %")
n = 100000
w = P.window("hft144d", n)
w2s = np.sum(w * w)


def flat(v, shift):
    m = -(-n // shift) * shift
    return np.sum(np.pad(v, (0, m - n)).reshape(-1, shift), axis=0)


rs = np.arange(0.0, 0.951, 0.001)
af, pf, oc = [], [], []
for r in rs:
    shift = int(round((1 - r) * n))
    sa, sp = flat(w, shift), flat(w * w, shift)
    af.append(sa.min() / sa.max())
    pf.append(math.sqrt(sp.min() / sp.max()))  # the windows "added quadratically" ([H] p. 19): root-sum-square
    oc.append(np.dot(w[:n - shift], w[shift:]) / w2s)
af, pf, oc = map(np.array, (af, pf, oc))
k = int(np.argmax(af - oc))
check("the recommended overlap, the largest AF - OC, against [H] p. 47 (%)", 100 * rs[k], 79.9, 0.05)
check("  the amplitude flatness there against 0.942", af[k], 0.942, 1e-3)
check("  the power flatness there against 0.655", pf[k], 0.655, 5e-4)
check("  the overlap correlation there against 0.069", oc[k], 0.069, 5e-4)
# The Overlap list's choices (index.html: None, 50 % the default, 75, 87.5, 93.75, 96.875 %), as cases: AF, PF and OC
# there, and the equivalent independent averages that a white-noise power spectrum gains per frame length of input,
# K_eff / K_0 = (N / hop) / (1 + 2 sum_m OC(1 - m hop / N)^2) for many frames (the variance of a Welch average with
# correlated segments, Harris 1978 as [H] Eq. 27 cites it), relative to no overlap.
print("\n    the Overlap list's choices: overlap, AF, PF, OC, equivalent independent averages per frame length")
def oc_at(r):
    shift = int(round((1 - r) * n))
    return np.dot(w[:n - shift], w[shift:]) / w2s if shift < n else 0.0
for r in (0.0, 0.5, 0.75, 0.799, 0.875, 0.9375, 0.96875):
    shift = int(round((1 - r) * n))
    sa, sp = flat(w, shift), flat(w * w, shift)
    m = np.arange(1, int(np.ceil(n / shift)))
    corr = sum(oc_at(1 - k * shift / n) ** 2 for k in m)
    keff = (n / shift) / (1 + 2 * corr)
    print(f"    {100 * r:7.3f} %  AF {sa.min() / sa.max():+.4f}  PF {math.sqrt(sp.min() / sp.max()):.4f}  "
          f"OC {oc_at(r):.4f}  K_eff per frame length {keff:.3f}")

print("\n" + (f"{len(fails)} checks failed: " + "; ".join(fails) if fails else "all checks passed"))
