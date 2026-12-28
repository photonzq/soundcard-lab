"""Plan Section 172, Table 397: what is left of a background after it is subtracted, in a bin that holds the background
alone, for the main page's default spectrum and spectrogram.

A power estimate averaged over an equivalent count K of segments scatters by P / sqrt(K) about its mean P (the
equivalent count of interfaces.md, Section 11.2: q = sum_m sum_l v_m v_l rho(t_l - t_m), K = 1/q, with rho(s) the
square of the window's overlap correlation OC(s) at the distance s, framework_plan.md, Sections 84.4 and 101.2). The
difference of two independent estimates of the same background B, the live one with count K and the background with
count K_b, scatters by sigma = B sqrt(1/K + 1/K_b) (Eq. 569); this script prints 10 log10(sigma / B) =
5 log10(1/K + 1/K_b), the level of that scatter relative to the background, for a background averaged linearly over
T seconds and a live spectrum averaged linearly over T_live seconds (T_live = 0: the latest segment alone, K = 1).

Defaults (frontend/web/index.html, the selected options): the spectrum 8192 points, 50 % overlap, the flat top
HFT144D; the spectrogram 2048 points, 75 % overlap, Hann; a sample rate of 48 kHz. The windows are the engine's
periodic cosine sums (engine/src/spectrum.cpp, cosine_sum, w[i] = a0 - a1 cos x + a2 cos 2x - ..., x = 2 pi i / N),
with its coefficients (window_fill_d: hann {0.5, 0.5}; hft144d as below, Heinzel, Ruediger and Schilling 2002,
Section D.3.5, p. 47, Eq. 178).

usage: python -I residue_table.py
"""
import numpy as np

RATE = 48000.0                                     # Hz, the rate the table assumes
HANN = [0.5, 0.5]                                  # engine/src/spectrum.cpp, window_fill_d, hann
HFT144D = [1.0, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848, 0.00090360]  # spectrum.cpp, hft144d
CASES = {  # name: (nfft, overlap, window coefficients), index.html's selected options
    "spectrum (8192 points, 50 %, HFT144D)": (8192, 0.5, HFT144D),
    "spectrogram (2048 points, 75 %, Hann)": (2048, 0.75, HANN),
}
T_BACKGROUND = [1.0, 10.0, 60.0]                   # s, the background's duration (1 s the user's default)
T_LIVE = [0.0, 1.0, 10.0]                          # s, the live average's duration; 0 = the latest segment


def window(n, a):
    x = 2.0 * np.pi * np.arange(n) / n
    return sum(((-1) ** k) * ak * np.cos(k * x) for k, ak in enumerate(a))


def equivalent_count(w, hop, segments):
    """K = 1/q for a linear mean of `segments` segments `hop` samples apart (equal weights 1/segments)."""
    n = len(w)
    den = float(np.dot(w, w))
    rho = [1.0]
    for m in range(1, segments):
        s = m * hop
        rho.append((float(np.dot(w[:n - s], w[s:])) / den) ** 2 if s < n else 0.0)
    q = sum((segments - abs(d)) * rho[abs(d)] for d in range(-(segments - 1), segments)) / segments ** 2
    return 1.0 / q


def main():
    for name, (nfft, overlap, a) in CASES.items():
        w, hop = window(nfft, a), int(round(nfft * (1 - overlap)))
        per_s = RATE / hop
        oc = float(np.dot(w[:nfft - hop], w[hop:])) / float(np.dot(w, w))
        print(f"{name}: a segment every {hop} samples, {1000 * hop / RATE:.2f} ms, {per_s:.2f} per second; "
              f"overlap correlation at one hop {oc:.4f}")
        counts = {}
        for t in sorted(set(T_BACKGROUND + T_LIVE)):
            segs = max(1, int(t * per_s)) if t > 0 else 1
            counts[t] = equivalent_count(w, hop, segs)
            print(f"  {t:5.1f} s: {segs:5d} segments, equivalent count K = {counts[t]:.1f}")
        print("  level of the residue's scatter relative to the background, 5 log10(1/K + 1/K_b), dB:")
        print("  live \\ background " + "".join(f"{t:>9.0f} s" for t in T_BACKGROUND))
        for tl in T_LIVE:
            k = counts[tl]
            label = "latest segment" if tl == 0 else f"{tl:.0f} s linear"
            print(f"  {label:>18s} (K {k:6.1f})" +
                  "".join(f"{5 * np.log10(1 / k + 1 / counts[tb]):+10.1f}" for tb in T_BACKGROUND))


main()
