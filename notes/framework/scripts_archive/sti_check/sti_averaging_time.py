"""Numbers of plan Section 125: how long Measure noise and Measure speech must average.

1. Each STI octave filter's statistical bandwidth B_s = (int |H|^2 df)^2 / int |H|^4 df (one-sided), for the filter the
   gateway uses (gateway/src/sti.cpp, sti_octave_sos: Butterworth prototype of order 8, low-pass to band-pass at the
   geometric centre of the edges f_m 10^(-+0.15), bilinear with both edges prewarped; scipy's butter(8, band) is the
   same design) at 48 kHz.
2. The random error of an octave level of stationary Gaussian noise averaged over T: eps = 1/sqrt(B_s T) (Eq. 489),
   sigma_L = (10/ln 10) eps dB, against a Monte Carlo of the meter itself (gateway/src/sti_levels.cpp: 0.25 s skipped
   for the filters to settle, then L = 10 log10(2 mean y^2)) in the 125 Hz, 1 kHz and 8 kHz octaves.
3. The periodic test noise (the Generator's speech-spectrum periodic noise, engine/src/generator.cpp periodic_noise:
   lines on the bins of a period of N frames, random phases): its 125 Hz octave level over T from a random start, the
   part of a period left over being the only randomness.
4. The error of the speech-to-noise ratio S = 10 log10(10^(D/10) - 1) (Eq. 490) from both measured levels, D the
   speech-with-noise level above the noise, and a bound on the STI's standard deviation (Eq. 491) with the male
   weights alpha_k (sti.cpp, kStiAlpha, IEC 60268-16 Table A.1).
Prints the tables; with --json writes the numbers to the path given for fig_sti_averaging.py.
"""
import json
import math
import sys

import numpy as np
import scipy.signal as ss

FS = 48000.0
SKIP_S = 0.25                                    # sti_levels.cpp, kSkipS
FM = [1000.0 * 10 ** (0.3 * (k - 3)) for k in range(7)]  # sti_levels.cpp, sti_meter_init: base-10 midbands
NAMES = ["125", "250", "500", "1k", "2k", "4k", "8k"]
ALPHA = [0.085, 0.127, 0.230, 0.233, 0.309, 0.224, 0.173]  # gateway/src/sti.cpp kStiAlpha (Table A.1, male)
DB = 10.0 / math.log(10.0)                       # dB per unit of relative power error, 4.343
TS = [1.0, 3.0, 10.0, 30.0, 60.0]
DS = [1.0, 3.0, 10.0]


def octave_sos(fm):
    return ss.butter(8, [fm * 10 ** -0.15, fm * 10 ** 0.15], btype="bandpass", fs=FS, output="sos")


def stat_bandwidth(sos):
    w, h = ss.sosfreqz(sos, worN=2 ** 21, fs=FS)
    p = np.abs(h) ** 2
    df = w[1] - w[0]
    return (p.sum() * df) ** 2 / ((p ** 2).sum() * df), p.sum() * df


def level(sos, x):
    y = ss.sosfilt(sos, x)
    return 10 * math.log10(2 * np.mean(y[int(SKIP_S * FS):] ** 2))


def main():
    rng = np.random.default_rng(20261221)
    out = {"bands": NAMES, "fm": FM, "T": TS}
    sos = [octave_sos(f) for f in FM]
    bs = []
    print("1. statistical bandwidth of each octave filter (48 kHz)")
    for k, f in enumerate(FM):
        b, enb = stat_bandwidth(sos[k])
        bs.append(b)
        print(f"  {NAMES[k]:>4}: edges {f * 10 ** -0.15:8.1f} to {f * 10 ** 0.15:8.1f} Hz, width "
              f"{f * (10 ** 0.15 - 10 ** -0.15):8.1f} Hz, noise bandwidth {enb:8.1f} Hz, B_s {b:8.1f} Hz")
    out["Bs"] = bs
    print("2. sigma_L = 4.343 / sqrt(B_s T) dB, stationary Gaussian noise")
    sig = [[DB / math.sqrt(b * t) for t in TS] for b in bs]
    out["sigma_L"] = sig
    print("  band " + "".join(f"{t:>9.0f} s" for t in TS))
    for k in range(7):
        print(f"  {NAMES[k]:>4} " + "".join(f"{s:>9.3f}  " for s in sig[k]))
    mc = []
    trials = 60
    for k in (0, 3, 6):
        for t in (1.0, 10.0):
            n = int((SKIP_S + t) * FS)
            lv = [level(sos[k], rng.standard_normal(n)) for _ in range(trials)]
            s = float(np.std(lv, ddof=1))
            ref = DB / math.sqrt(bs[k] * t)
            mc.append({"band": k, "T": t, "sigma": s, "pm": s / math.sqrt(2 * (trials - 1)), "formula": ref})
            print(f"  Monte Carlo {NAMES[k]:>4}, T = {t:4.0f} s: sigma {s:.3f} dB +- {s / math.sqrt(2 * (trials - 1)):.3f}"
                  f" ({trials} trials), formula {ref:.3f} dB")
    out["mc"] = mc
    print("3. the periodic test noise in the 125 Hz octave (lines 60 to 260 Hz, random phases, period 65536)")
    N = 65536
    spec = np.zeros(N // 2 + 1, complex)
    k0, k1 = round(60 * N / FS), round(260 * N / FS)
    spec[k0:k1 + 1] = np.exp(2j * np.pi * rng.random(k1 + 1 - k0))
    period = np.fft.irfft(spec, N)
    per = []
    for t in (1.0, 10.0, 7 * N / FS):
        n = int((SKIP_S + t) * FS)
        lv = []
        for _ in range(40):
            start = int(rng.integers(0, N))
            reps = (start + n) // N + 2
            x = np.tile(period, reps)[start:start + n]
            lv.append(level(sos[0], x))
        s = float(np.std(lv, ddof=1))
        per.append({"T": t, "sigma": s})
        print(f"  T = {t:6.3f} s ({t * FS / N:5.2f} periods): sigma {s:.4f} dB (40 starts)")
    out["periodic"] = per
    print("4. the speech-to-noise ratio and the STI")
    print("  D = speech-with-noise above noise; g = 1/(1 - 10^(-D/10)), g - 1 = 1/(10^(D/10) - 1);")
    print("  sigma_S = 4.343 eps sqrt(g^2 + (g - 1)^2) (Eq. 490); sigma_STI <= sqrt(sum (alpha_k sigma_S,k / 30)^2)")
    rows = []
    for d in DS:
        g = 1 / (1 - 10 ** (-d / 10))
        amp = math.sqrt(g ** 2 + (g - 1) ** 2)
        s_val = 10 * math.log10(10 ** (d / 10) - 1)
        line = []
        for t in TS:
            ss_k = [DB / math.sqrt(b * t) * amp for b in bs]
            sti = math.sqrt(sum((a * s / 30) ** 2 for a, s in zip(ALPHA, ss_k)))
            line.append({"T": t, "sigma_S_125": ss_k[0], "sigma_S_2k": ss_k[4], "sigma_STI": sti})
        rows.append({"D": d, "S": s_val, "g": g, "amp": amp, "cols": line})
        print(f"  D = {d:4.1f} dB (S = {s_val:6.2f} dB, g = {g:.3f}, factor {amp:.3f}): " +
              ", ".join(f"T {c['T']:.0f} s: S 125 Hz {c['sigma_S_125']:.3f} dB, STI {c['sigma_STI']:.4f}"
                        for c in line))
    out["sti"] = rows
    if len(sys.argv) > 2 and sys.argv[1] == "--json":
        with open(sys.argv[2], "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1)
        print("numbers written to", sys.argv[2])


if __name__ == "__main__":
    main()
