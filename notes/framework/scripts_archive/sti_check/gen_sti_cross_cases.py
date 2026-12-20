"""The synthetic impulse responses and level cases of the STI cross-check against MATLAB (plan Section 106.11).

Writes, into the folder given, one little-endian float32 file per response and `cases.txt`, one line per case:
    id  file  fs  has_speech  has_noise  absolute  matlab_offset  S1..S7  N1..N7
with the speech alone S and the noise N in dB per octave from 125 Hz to 8 kHz ("nan" where absent), `absolute` 1 when
the levels are dB SPL (masking and threshold apply), and `matlab_offset` the dB that MATLAB adds to both (the relative
case is given to the program in dB re full scale, to MATLAB in dB SPL with its auditory terms off). Both the MATLAB
script (sti_matlab_cross.m) and the program's driver (sti_matlab_cross.cpp) read this file.

Responses, 4 s each after a lead of zeros, from fixed seeds. MATLAB filters the record backward from its first
sample, so the band energy its filters move ahead of the response must find room there: the lead is 0.3 s, longer
than the 125 Hz octave filter's ringing (a first run with 20 ms cut MATLAB's 125 Hz band; LEAD_S sets it):
  r1, r2, r3  white Gaussian noise decaying with T = 0.5, 1 and 2 s (energy exp(-13.8 t/T)), 48 kHz
  r4          noise decaying with a T per octave, 2.5 s at 125 Hz down to 0.6 s at 8 kHz (bands cut from the
              spectrum at the base-10 octave edges; 1.0 s outside them), 48 kHz
  r5          a direct spike, a diffuse decay with T = 0.6 s and an echo spike 150 ms later at 0.7 of the direct
  r6          a decay with T = 1 s over a steady noise floor 40 dB under the decay's start
  r7          a single spike (no reverberation: every transfer 1, STI 1)
  r8          as r2 at 44.1 kHz
Level cases (dB; Table A.4 of IEC 60268-16 as AIJ benchmark A-21 prints it: -2.5, 0.5, 0, -6, -12, -18, -24):
  L0  none: the response alone
  L1  A-21's: speech alone from L_k = 50 45 42 40 36 36 30 less L_N = 48 40 34 30 27 25 23, noise L_N, dB SPL
  L2  loud: Table A.4 at 80 dB(A), noise 60 55 50 45 40 35 30 dB SPL (masking from the octave below matters)
  L3  quiet: Table A.4 at 40 dB(A), no noise (the reception threshold matters)
  L4  moderate: Table A.4 at 60 dB(A), noise 50 dB SPL in every octave
  L5  L4 without a calibration: both 100 dB lower, relative, masking and threshold left out
Usage: python gen_sti_cross_cases.py <output folder>
"""
import math
import sys
from pathlib import Path

import numpy as np

A4 = np.array([-2.5, 0.5, 0.0, -6.0, -12.0, -18.0, -24.0])
LEAD_S, LEN_S = 0.300, 4.0
NAN7 = [math.nan] * 7


def octave_edges():
    fm = 1000.0 * 10.0 ** (0.3 * np.arange(-3, 4))
    return fm * 10.0 ** -0.15, fm * 10.0 ** 0.15


def decay(fs, t60, seed):
    rng = np.random.default_rng(seed)
    n = int(round(LEN_S * fs))
    t = np.arange(n) / fs
    x = rng.standard_normal(n) * np.exp(-6.9078 * t / t60)   # amplitude exp(-3 ln10 t/T): energy -60 dB at T
    return x


def band_decay(fs, t60s, seed):
    rng = np.random.default_rng(seed)
    n = int(round(LEN_S * fs))
    t = np.arange(n) / fs
    w = rng.standard_normal(n)
    spec = np.fft.rfft(w)
    f = np.fft.rfftfreq(n, 1.0 / fs)
    lo, hi = octave_edges()
    out = np.zeros(n)
    taken = np.zeros(f.size, bool)
    for k in range(7):
        sel = (f >= lo[k]) & (f < hi[k])
        taken |= sel
        out += np.fft.irfft(np.where(sel, spec, 0), n) * np.exp(-6.9078 * t / t60s[k])
    out += np.fft.irfft(np.where(~taken, spec, 0), n) * np.exp(-6.9078 * t / 1.0)
    return out


def with_lead(x, fs):
    return np.concatenate([np.zeros(int(round(LEAD_S * fs))), x]).astype("<f4")


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    resp = {}
    resp["r1"] = (48000, with_lead(decay(48000, 0.5, 101), 48000))
    resp["r2"] = (48000, with_lead(decay(48000, 1.0, 102), 48000))
    resp["r3"] = (48000, with_lead(decay(48000, 2.0, 103), 48000))
    resp["r4"] = (48000, with_lead(band_decay(48000, [2.5, 2.0, 1.6, 1.3, 1.1, 0.9, 0.6], 104), 48000))
    fs = 48000
    x = 0.05 * decay(fs, 0.6, 105)
    x[0] += 2.0
    x[int(round(0.150 * fs))] += 1.4
    resp["r5"] = (fs, with_lead(x, fs))
    rng = np.random.default_rng(106)
    x = decay(fs, 1.0, 107) + 10.0 ** (-40.0 / 20.0) * rng.standard_normal(int(round(LEN_S * fs)))
    resp["r6"] = (fs, with_lead(x, fs))
    x = np.zeros(int(round(LEN_S * fs)))
    x[0] = 1.0
    resp["r7"] = (fs, with_lead(x, fs))
    resp["r8"] = (44100, with_lead(decay(44100, 1.0, 108), 44100))
    for name, (fs, x) in resp.items():
        x.tofile(out / f"{name}.f32")

    lk = np.array([50, 45, 42, 40, 36, 36, 30], float)
    ln = np.array([48, 40, 34, 30, 27, 25, 23], float)
    levels = {
        "L0": (0, 0, 0, 0, NAN7, NAN7),
        "L1": (1, 1, 1, 0, list(10 * np.log10(10 ** (lk / 10) - 10 ** (ln / 10))), list(ln)),
        "L2": (1, 1, 1, 0, list(A4 + 80), [60, 55, 50, 45, 40, 35, 30]),
        "L3": (1, 0, 1, 0, list(A4 + 40), NAN7),
        "L4": (1, 1, 1, 0, list(A4 + 60), [50] * 7),
        "L5": (1, 1, 0, 100, list(A4 + 60 - 100), [50 - 100] * 7),
    }
    lines = []
    for name, (fs, _) in resp.items():
        for lname, (hs, hn, ab, off, s, n) in levels.items():
            vals = " ".join("nan" if math.isnan(v) else f"{v:.6f}" for v in list(s) + list(n))
            lines.append(f"{name}_{lname} {name}.f32 {fs} {hs} {hn} {ab} {off} {vals}")
    (out / "cases.txt").write_text("\n".join(lines) + "\n", encoding="ascii")
    print(len(resp), "responses,", len(lines), "cases written to", out.name)


if __name__ == "__main__":
    main()
