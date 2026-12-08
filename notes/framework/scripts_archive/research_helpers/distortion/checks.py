import math
import numpy as np


def window_props(c, N=4096, pad=64):
    """Cosine-sum window w_j = sum c_k cos(2 pi k j / N) with signs given in c (periodic form)."""
    j = np.arange(N)
    z = 2 * np.pi * j / N
    w = sum(ck * np.cos(k * z) for k, ck in enumerate(c))
    S1, S2 = w.sum(), (w ** 2).sum()
    nenbw = N * S2 / S1 ** 2
    W = np.abs(np.fft.rfft(w, N * pad))
    W = W / W[0]
    WdB = 20 * np.log10(np.maximum(W, 1e-300))
    # find first local minimum (end of main lobe) then max beyond it
    k = 1
    while k < len(WdB) - 1 and not (WdB[k] < WdB[k - 1] and WdB[k] <= WdB[k + 1]):
        k += 1
    psll = WdB[k:].max()
    first_null_bins = k / pad
    scallop = WdB[pad // 2]  # half-bin offset
    return nenbw, psll, first_null_bins, scallop


wins = {
    "Hann (Heinzel C.4)": [0.5, -0.5],
    "BH92 4-term (Heinzel C.6 eq 80)": [0.35875, -0.48829, 0.14128, -0.01168],
    "HFT90D (Heinzel D.3.3 eq 170)": [1, -1.942604, 1.340318, -0.440811, 0.043097],
    "BH 7-term (coefficients from memory, Albrecht 2001; UNVERIFIED)": [
        0.27105140069342, -0.43329793923448, 0.21812299954311, -0.06592544638803,
        0.01081174209837, -0.00077658482522, 0.00001388721735],
}
print("window: NENBW [bins], PSLL [dB], first null [bins], half-bin scallop [dB]")
for name, c in wins.items():
    n, p, fn, s = window_props(c)
    print(f"{name}: NENBW={n:.4f}, PSLL={p:.1f}, null={fn:.2f}, scallop={s:.4f}")

# ENOB from SINAD (MT-003 Eq. 1)
for sinad in (98.09, 74.0, 110.0):
    print("SINAD", sinad, "-> ENOB", round((sinad - 1.76) / 6.02, 3))
print("ideal 16-bit SNR = 6.02*16+1.76 =", 6.02 * 16 + 1.76)

# 997 Hz versus common sample rates
for fs in (44100, 48000, 88200, 96000, 192000):
    g = math.gcd(997, fs)
    print(f"fs={fs}: gcd(997,fs)={g}; waveform repeats after {fs // g} samples = {997 // g} cycles; distinct phases {fs // g}")
for f in (1000,):
    for fs in (44100, 48000):
        g = math.gcd(f, fs)
        print(f"1000 Hz at fs={fs}: gcd={g}; repeats after {fs // g} samples ({f // g} cycles)")

# Two-tone crest factors
for ratio in (1.0, 4.0):
    a1, a2 = 1.0, 1.0 / ratio
    peak = a1 + a2
    rms = math.sqrt((a1 ** 2 + a2 ** 2) / 2)
    print(f"{ratio}:1 twin tone crest factor = {20*math.log10(peak/rms):.2f} dB (sine 3.01 dB); clips {20*math.log10(peak/rms)-3.0103:.2f} dB below a full-scale sine rms")
print("4:1 -> HF tone level re LF tone:", 20 * math.log10(0.25), "dB")

# A-weighting analytical form (constants from memory, UNVERIFIED against IEC 61672-1 Annex E)
f1, f2, f3, f4 = 20.598997, 107.65265, 737.86223, 12194.217
def RA(f):
    return (f4 ** 2 * f ** 4) / ((f ** 2 + f1 ** 2) * math.sqrt((f ** 2 + f2 ** 2) * (f ** 2 + f3 ** 2)) * (f ** 2 + f4 ** 2))
A1000 = 20 * math.log10(RA(1000.0))
print("un-normalised A at 1 kHz =", round(A1000, 4), "dB")
for f in (31.5, 100, 1000, 10000, 20000):
    print(f"A({f}) = {20*math.log10(RA(f)) - A1000:.2f} dB")

# DIM product frequencies (fq = 3.15 kHz square, fs = 15 kHz sine)
fq, fsn = 3.15, 15.0
prods = sorted({abs(m * fq - fsn) for m in range(1, 10)} | {abs(fsn - m * fq) for m in range(1, 10)})
print("DIM |m*fq - fs| (m=1..9) below 15 kHz:", [round(p, 2) for p in prods if p < 15])

# Farina / Novak harmonic delays for an example sweep
f_1, f_2, T = 20.0, 20000.0, 10.0
L = T / math.log(f_2 / f_1)
print("L =", round(L, 4), "s; dt_k = L ln k:", [round(L * math.log(k), 4) for k in range(2, 6)])
