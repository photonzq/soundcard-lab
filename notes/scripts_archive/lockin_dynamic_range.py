"""The dynamic range of the E2x2's two analog inputs in frequency bands, from four spectra saved with the main page's
Save CSV, for ../lockin_performance.md, Section 2. The spectra themselves are not kept in the repository; the note names
them by the time they were saved, and the pictures taken with them are in ../figures/.

The four spectra, all at 192 kHz, 65 536 points, the HFT144D flat-top window, 50 % overlap, linear averaging:

1. input 1 (the microphone input, XLR driven single-ended, gain at its minimum) looped from line output 1, a 1 kHz tone
   near -4 dBFS set by the output's level: the noise of the output and the input together;
2. input 1 as in 1, its input shorted: the input's own noise;
3. input 2 (the line input, driven single-ended, gain low but not at its minimum) from an external generator at 5 Vpp,
   a 1 kHz tone near -4 dBFS: only the tone's level is used, since the generator's own noise and hum set the rest;
4. input 2 as in 3, its input shorted: the input's own noise.

How a spectrum's value is read (interfaces.md, Section 24.2, the spectrum's values): in the power scaling a bin reads
L = 10 log10(2P), P the one-sided power in the bin in FS^2, so that a full-scale sine reads 0 dBFS, and noise of the
one-sided density S (FS^2/Hz) reads 10 log10(2 S ENBW df), ENBW the window's noise bandwidth in bins and df the bin
spacing. Hence
  - the noise in a band, in dBFS (a full-scale sine's power as 0 dB):  N_B = 10 log10( sum_k 10^(L_k/10) / ENBW ),
    the sum over the band's bins; bins inside a tone's or a harmonic's main lobe are replaced by the mean of the band's
    other bins (the band's kept bins' mean times the band's count of bins);
  - the density, in dB relative to a full-scale sine per root hertz (dBFS/sqrt(Hz), as the loopback check of
    ../framework/framework_plan.md, Section 65.2, writes it):  D = 10 log10( mean_k 10^(L_k/10) ) - 10 log10(ENBW df);
  - the noise in a lock-in's noise bandwidth B (Hz) at that frequency:  N = D + 10 log10(B).
The factor 2: every level here, the tone's, a band's noise, D and N, is referred to a full-scale sine's power,
P_FS = 1/2 FS^2, as dBFS is (a full-scale sine reads 0 dBFS). D = 10 log10(2S) = 10 log10(S / P_FS) is therefore the
density relative to that power, and no further division by two enters a dynamic range or a signal-to-noise ratio: the
tone's A^2/2 and the noise's S B both stand over the same P_FS. Only the density's absolute value in FS^2/Hz (one-sided,
FS the converter's peak) needs it: S = 10^(D/10) / 2, 3.01 dB below D. The lock-in's own reading agrees:
../manual/ch22_lockin.md's example, S = 1e-15 FS^2/Hz and four sections of tau = 1 s (0.0781 Hz), reads -158.1 dBFS
on the page, 20 log10(sqrt(2) sigma_X) with sigma_X = sqrt(S B); here D = 10 log10(2e-15) = -147.0 and
N = -147.0 + 10 log10(0.0781) = -158.1 dBFS, the same.
The range in a band is the test level L_t less the noise, L_t - N_B: the ratio of the tone as it was measured, near
-4 dBFS, to the noise. It is not taken to full scale, since a level nearer full scale may clip the input or raise its
harmonics well before the converter's full scale (the user's choice).
Crosstalk from the output: while each input was shorted, the interface's output kept playing its tone, so whatever
reaches a shorted input from the output is inside spectra 2 and 4. At the output tone's frequency and its harmonics the
script takes the highest bin within 2 bins of the line's place as an upper bound on that crosstalk. A line within 1.5
bins of that place has a bin within half a bin of it, where the flat top reads the line's level within 0.01 dB, and no
bin reads a line higher than that; the bin's noise is counted as crosstalk too, so the bound is conservative. The floor
beside it (the median of 30 bins each side, beyond the main lobe) shows how far any line rises above the noise.

Constants, with their sources:
  - HFT144D's main lobe reaches its first zero 7 bins from its centre: a sum of 7 cosine terms (G. Heinzel, A. Rudiger
    and R. Schilling, "Spectrum and spectral density estimation by the Discrete Fourier transform (DFT), including a
    comprehensive list of window functions and some new flat-top windows", Max-Planck-Institut fur Gravitationsphysik,
    2002, Section D.2, HFT144D), as the gateway's own table of main lobes gives it (gateway/src/processing.cpp,
    kLobeHalfWidth: 7 for HFT144D); LOBE = 8 bins leaves one bin to spare. Its ENBW, 4.5386 bins in the same table, is
    what the file's info line gives (enbw_bins), and the script takes it from there.
  - The lock-in's noise bandwidths: 0.757 Hz, the engine's recorded ENBW of four sections of tau = 0.1 s with the bank's
    two means (../framework/gain_stability.md, Section 1); 5/(64 tau) for four sections (../framework/framework_plan.md,
    Eq. 27), 0.0781 Hz at tau = 1 s and 0.00781 Hz at tau = 10 s.
  - The bands: the audio band 20 Hz to 20 kHz (AES17's measurement band for a 48 kHz converter) and its three decades,
    the octave from 20 to 40 kHz, the rest up to 90 kHz, below the floor's rise toward the Nyquist frequency of 96 kHz,
    and 20 Hz to 90 kHz whole.

    python lockin_dynamic_range.py <spectrum 1> <spectrum 2> <spectrum 3> <spectrum 4>
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

LOBE = 8  # bins either side of a tone's or a harmonic's centre left out: HFT144D's main lobe is 7 bins wide each side
LOCKIN_B = [("four sections, tau = 0.1 s (engine's ENBW)", 0.757), ("four sections, tau = 1 s", 5 / (64 * 1.0)),
            ("four sections, tau = 10 s", 5 / (64 * 10.0))]
BANDS = [("20 Hz to 200 Hz", 20, 200), ("200 Hz to 2 kHz", 200, 2000), ("2 kHz to 20 kHz", 2000, 20000),
         ("20 Hz to 20 kHz", 20, 20000), ("20 kHz to 40 kHz", 20000, 40000), ("40 kHz to 90 kHz", 40000, 90000),
         ("20 Hz to 90 kHz", 20, 90000)]
DENSITY_AT = [100.0, 1000.0, 10000.0]  # Hz: the density near these, over +-15 % of the frequency
FLOOR_BINS = 30  # bins each side of a line, beyond its main lobe, whose median is the floor beside it


def load(path, column):
    """A saved spectrum's frequencies and one column's levels (dBFS), with the info line's settings."""
    info, names, rows = None, None, []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("# info:"):
                info = json.loads(line[len("# info:"):])
            elif line.startswith("#"):
                continue
            elif names is None:
                names = line.strip().split(",")
            else:
                rows.append(line)
    data = np.loadtxt(rows, delimiter=",", usecols=(0, names.index(column)))
    return data[:, 0], data[:, 1], info


def tone(f, level, lo=900.0, hi=1100.0):
    """The strongest bin between lo and hi: its frequency and level (a flat top reads a tone within 0.01 dB)."""
    sel = np.flatnonzero((f >= lo) & (f <= hi))
    k = sel[np.argmax(level[sel])]
    return f[k], level[k], k


def lobes(n, df, f0):
    """A mask of the bins inside the main lobes of the tone at f0 and of its harmonics up to the last bin."""
    mask = np.zeros(n, dtype=bool)
    h = 1
    while h * f0 < (n - 1) * df:
        c = int(round(h * f0 / df))
        mask[max(0, c - LOBE):min(n, c + LOBE + 1)] = True
        h += 1
    return mask


def band_noise(f, level, enbw, excluded, lo, hi):
    """N_B (dBFS): the noise in [lo, hi], lobes replaced by the mean of the band's other bins."""
    band = (f >= lo) & (f <= hi)
    keep = band & ~excluded
    mean = np.mean(10 ** (level[keep] / 10))
    return 10 * math.log10(mean * np.count_nonzero(band) / enbw)


def density(f, level, enbw, df, excluded, f0):
    """D (dBFS/sqrt(Hz)): the mean density over f0 +- 15 %, lobes left out."""
    sel = (f >= 0.85 * f0) & (f <= 1.15 * f0) & ~excluded
    return 10 * math.log10(np.mean(10 ** (level[sel] / 10))) - 10 * math.log10(enbw * df)


def crosstalk_bound(level, c):
    """At bin c: the highest bin within 2 bins, an upper bound on a line there, and the floor beside it (dBFS)."""
    peak = float(np.max(level[c - 2:c + 3]))
    side = np.r_[level[c - LOBE - FLOOR_BINS:c - LOBE], level[c + LOBE + 1:c + LOBE + 1 + FLOOR_BINS]]
    floor = 10 * math.log10(np.median(10 ** (side / 10)))
    return peak, floor


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # the density's unit, dBFS/\u221aHz, in any console or file
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    p = [Path(a) for a in sys.argv[1:]]
    f, loop1, info1 = load(p[0], "ch1")
    _, short1, info2 = load(p[1], "ch1")
    _, gen2, info3 = load(p[2], "ch2")
    _, short2, info4 = load(p[3], "ch2")
    for name, info in zip(p, (info1, info2, info3, info4)):
        print(f"{name.name}: {info['nfft']} points, {info['window']}, ENBW {info['enbw_bins']:.4f} bins, "
              f"{info['segments']} segments, {info['sample_rate']:.0f} Hz")
    enbw, fs, nfft = info1["enbw_bins"], info1["sample_rate"], info1["nfft"]
    df = fs / nfft
    print(f"bin spacing {df:.4f} Hz, noise bandwidth {enbw * df:.3f} Hz\n")

    f1, l1, k1 = tone(f, loop1)
    f3, l3, _ = tone(f, gen2)
    print(f"input 1, looped: tone {f1:.2f} Hz at {l1:.2f} dBFS")
    for h in (2, 3, 4, 5):
        c = int(round(h * f1 / df))
        peak = np.max(loop1[c - LOBE:c + LOBE + 1])
        print(f"  harmonic {h}: {peak:.1f} dBFS, {peak - l1:.1f} dBc")
    print(f"input 2, generator: tone {f3:.2f} Hz at {l3:.2f} dBFS\n")

    none = np.zeros(f.size, dtype=bool)
    cases = [("Input 1, microphone, minimum gain, looped from line output 1 (output and input together)",
              loop1, lobes(f.size, df, f1), l1),
             ("Input 1, microphone, minimum gain, shorted (the input alone)", short1, none, l1),
             ("Input 2, line, low gain, shorted (the input alone)", short2, none, l3)]
    for title, level, excl, sig in cases:
        print(title)
        print(f"  test level {sig:.2f} dBFS")
        print(f"  {'band':<22} {'noise (dBFS)':>13} {'range below the test level (dB)':>32}")
        for name, lo, hi in BANDS:
            n = band_noise(f, level, enbw, excl, lo, hi)
            print(f"  {name:<22} {n:>13.1f} {sig - n:>32.1f}")
        for f0 in DENSITY_AT:
            d = density(f, level, enbw, df, excl, f0)
            print(f"  density near {f0:g} Hz: {d:.1f} dBFS/\u221aHz")
        d1k = density(f, level, enbw, df, excl, 1000.0)
        for name, b in LOCKIN_B:
            n = d1k + 10 * math.log10(b)
            print(f"  at 1 kHz in {b:.4g} Hz ({name}): noise {n:.1f} dBFS, range below the test level "
                  f"{sig - n:.1f} dB")
        if level is not loop1:
            for h in (1, 2, 3):
                bound, floor = crosstalk_bound(level, int(round(h * f1 / df)))
                print(f"  crosstalk at {h} x the output's tone ({h * f1:.0f} Hz): at most {bound:.1f} dBFS, "
                      f"{sig - bound:.1f} dB below the test level, {10 ** ((bound - sig) / 20) * 1e6:.2f} ppm of it; "
                      f"the floor beside it {floor:.1f} dBFS, {bound - floor:.1f} dB under the bound")
        print()


if __name__ == "__main__":
    main()
