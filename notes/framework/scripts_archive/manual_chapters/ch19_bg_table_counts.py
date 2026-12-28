"""The scatter of a background subtraction's residue, recomputed for the manual's table tbl:spec-bg (Chapter 19, a
background subtracted) from the frame counts that the page's code gives.

The design log's Table 397 (P172) takes 1 s of background as 11 segments and a 1 s linear average as 11.0. The page
counts otherwise, and this script gives the counts and the table's entries:
- The background: frontend/web/app.js, bgFeedSpectrum, feeds each spectrum frame with the time since the frame before
  and the first with none, and frontend/web/bgsub.js, feed, ends the measurement once the time fed reaches the length;
  so that n frames coming every hop cover (n - 1) hops, and the length takes 1 + ceil(T / hop) frames. Measured on the
  latest FFT frame, these are independent segments (HFT144D's overlap correlation at 50 % is 0.001, P84.4's
  Table 191), so that K_b is that count.
- The live average over a duration: the count of interfaces.md Section 14.4, max(1, floor((T f_s - N) / h) + 1).
- The spectrogram: app.js feeds each row with the row interval (sg.rowInterval), so that the length takes
  ceil(T / interval) rows, whose equivalent count follows the manual's eq:spec-meq-equal with Hann's overlap
  correlation at the hops that a 75 % overlap spans ((N - 1) / h = 3).
- The scatter: the manual's eq:spec-bg-scatter (the design log's Eq. 569), 5 log10(1/K + 1/K_b) dB.
Usage: python ch19_bg_table_counts.py
"""
import math

import numpy as np

# The main page's spectrum defaults (frontend/web/index.html; Chapter 19, the transform and its scaling): 48 kHz,
# 8192 points, 50 % overlap, so a hop of 4096 frames.
FS, N, HOP = 48000, 8192, 4096
HOP_S = HOP / FS
LENGTHS = [1, 10, 60]  # the background lengths of the table, in seconds (the dialog takes 0.1 to 600 s, P172.6)


def kb_frames(t):
    """Frames that a background of t seconds takes (app.js bgFeedSpectrum, bgsub.js feed)."""
    return 1 + math.ceil(t / HOP_S - 1e-9)


def k_duration(t):
    """Segments that a linear average over t seconds holds (interfaces.md Section 14.4)."""
    return max(1, math.floor((t * FS - N) / HOP) + 1)


def scatter(k, kb):
    """eq:spec-bg-scatter: the residue's standard deviation over the background, in dB."""
    return 5 * math.log10(1 / k + 1 / kb)


print("K_b frames:", [kb_frames(t) for t in LENGTHS], " K for a linear average of 1 s and 10 s:",
      k_duration(1), k_duration(10))
for name, k in [("latest", 1), ("1 s linear", k_duration(1)), ("10 s linear", k_duration(10))]:
    print(f"{name:12s} K={k:4d}", [f"{scatter(k, kb_frames(t)):+.2f}" for t in LENGTHS])

# The spectrogram's defaults (frontend/web/index.html; Chapter 19, the spectrogram): 2048 points, Hann, 75 %.
NS, OVERLAP = 2048, 0.75
HS = round(NS * (1 - OVERLAP))
ROW_S = HS / FS  # one segment a row at the default limit of 100 rows a second (k = 1, eq:spec-sgram-combine)
n = np.arange(NS)
w = 0.5 - 0.5 * np.cos(2 * np.pi * n / NS)  # periodic Hann (Heinzel et al. 2002, Section C.4, Eq. 70, p. 31)


def oc(shift):
    """The overlap correlation at a shift of `shift` samples (Heinzel et al. 2002, Eq. 27, p. 19)."""
    return float(np.dot(w[:NS - shift], w[shift:]) / np.dot(w, w)) if shift < NS else 0.0


rho = [oc(j * HS) ** 2 for j in range(1, 4)]
print("Hann's overlap correlation at 75 %:", round(oc(HS), 4), " rho at 1, 2 and 3 hops:", [round(r, 5) for r in rho])
for t in LENGTHS:
    m = math.ceil(t / ROW_S - 1e-9)
    meq = m / (1 + 2 * sum((1 - j / m) * rho[j - 1] for j in range(1, 4)))
    print(f"spectrogram {t:3d} s: rows {m}, equivalent {meq:.1f}, scatter with K = 1: {scatter(1, meq):+.3f} dB")
print("the text's two cases: 1 s against the latest frame", f"{scatter(1, 13):+.3f} dB;",
      "10 s against a 10 s average", f"{scatter(116, 119):.3f} dB")
