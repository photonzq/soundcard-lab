"""Two more sets of the E2x2's spectra for ../lockin_performance.md, saved with the main page's Save CSV and kept
outside the repository, like those of lockin_dynamic_range.py, whose reading of a spectrum (its header explains the
scaling and the factor of two) this script imports.

1. The INST mode of input 2 (its combo jack with INST on) at a low gain: the interface's line output looped to it at a
   1 kHz tone near -4 dBFS, and the input shorted. The script gives the same figures as lockin_dynamic_range.py for
   the other inputs: the noise and the range below the test level in bands, the density near 100 Hz, 1 kHz and 10 kHz,
   the range in the lock-in's noise bandwidths at 1 kHz, the loop's harmonics, and the bound on the output's crosstalk
   at the shorted input.
       python lockin_inst_and_maxgain.py inst <loop spectrum> <shorted spectrum>
2. Each input at its highest gain: a tone of 5 mVpp from an external generator swept by hand from below 1 kHz to above
   90 kHz with the spectrum's peak hold (average "peak"), and the input shorted. The line input (input 2, INST off) and
   the INST mode are read in column ch2, the microphone input (input 1, XLR) in ch1.
       python lockin_inst_and_maxgain.py maxgain <line sweep> <line shorted> <mic sweep> <mic shorted>
                                                 <inst sweep> <inst shorted>
   The sweep visited the frequencies in steps, so its peak-hold trace falls to the noise between them. A moving maximum
   over +-WINDOW_HZ (the user's choice of a moving maximum; the width from the traces: the largest step between
   visited frequencies is about 1 kHz below 85 kHz and 2.1 kHz near 86 kHz on the INST trace, whose 65 536-point
   transform gives each visited tone only +-21 Hz of main lobe) closes the gaps. It reads the level highest within
   the window, so where the response falls with frequency it reads the level up to WINDOW_HZ lower in frequency; the
   script prints that bias from the envelope's own slope. Everything is cropped to 1 kHz to 90 kHz (the user's choice;
   at the highest gain the response rolls off well below the Nyquist frequency).
   From the envelope E(f) in dBFS, with the 5 mVpp tone's peak A = 2.5 mV (the generator's setting, as the user gave
   it):
     K(f) = A / 10^(E(f)/20)                 volts at the connector per full-scale unit (framework_plan.md, Eq. 75)
     V_FS(f) = K(f) / sqrt(2)                the rms voltage of a full-scale sine
     e_n(f) = V_FS(f) 10^(D(f)/20)           the input-referred noise density, D the shorted input's density in
                                             dBFS/sqrt(Hz) (framework_plan.md, Section 183.3, Eq. 583)
   The noise is the input's with its connector shorted: no source resistance, so no thermal noise of a source and no
   current noise turned into voltage.
The files carry a calibration (named maxgain_headphoneout, with one factor per input); the script prints its factors
beside those the 5 mVpp tone gives, without choosing between them.
"""
import math
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lockin_dynamic_range import (BANDS, DENSITY_AT, LOBE, LOCKIN_B, band_noise, crosstalk_bound, density,  # noqa: E402
                                  load, lobes, tone)

WINDOW_HZ = 1200.0  # half-width of the moving maximum (see the header)
F_LO, F_HI = 1000.0, 90000.0  # the crop, Hz
A_PEAK = 2.5e-3  # V: half of the 5 mVpp the generator was set to (the user's setting)
DENSITY_MAXGAIN = [1000.0, 10000.0, 20000.0, 40000.0, 80000.0]  # Hz: the densities near these, +-15 %
MAINS = 60.0  # Hz, the mains here: the INST loop carries lines at its odd multiples (the script lists them)
# The bands of the dynamic range at the highest gain: the audio band and its decades, as in Table 2 of the note; the
# bands above 20 kHz are left out, since at this gain the inputs are 3 dB down near 20 kHz.
BANDS_MAXGAIN = [b for b in BANDS if b[2] <= 20000]
TEST_LEVEL = -4.0  # dBFS: the test level of the ranges at the highest gain, as at the low gains (the user's choice)


def mains_lobes(n, df):
    """A mask of the bins within LOBE of every odd multiple of the mains frequency up to the last bin."""
    mask = np.zeros(n, dtype=bool)
    h = 1
    while h * MAINS < (n - 1) * df:
        c = int(round(h * MAINS / df))
        mask[max(0, c - LOBE):min(n, c + LOBE + 1)] = True
        h += 2
    return mask


def floor_density(f, level, enbw, df, excluded, lo, hi):
    """D (dBFS/sqrt(Hz)) from the mean of the bins in [lo, hi] that are not excluded."""
    sel = (f >= lo) & (f <= hi) & ~excluded
    return 10 * math.log10(np.mean(10 ** (level[sel] / 10))) - 10 * math.log10(enbw * df), int(sel.sum())


def inst(loop_path, short_path):
    f, loop, info = load(loop_path, "ch2")
    _, short, info2 = load(short_path, "ch2")
    for p, i in ((loop_path, info), (short_path, info2)):
        print(f"{Path(p).name}: {i['nfft']} points, {i['window']}, ENBW {i['enbw_bins']:.4f} bins, "
              f"{i['segments']} segments, {i['sample_rate']:.0f} Hz")
    enbw, df = info["enbw_bins"], info["sample_rate"] / info["nfft"]
    f1, l1, _ = tone(f, loop)
    print(f"\nINST, looped: tone {f1:.2f} Hz at {l1:.2f} dBFS")
    for h in (2, 3, 4, 5):
        c = int(round(h * f1 / df))
        peak = np.max(loop[c - LOBE:c + LOBE + 1])
        print(f"  harmonic {h}: {peak:.1f} dBFS, {peak - l1:.1f} dBc")
    print(f"  lines at odd multiples of {MAINS:g} Hz, 100 Hz to 3 kHz (the highest bin within LOBE of each):")
    for h in range(3, 51, 2):
        c = int(round(h * MAINS / df))
        pk, fl = crosstalk_bound(loop, c)
        if c - LOBE > 0 and abs(h * MAINS - f1) > 2 * LOBE * df:
            print(f"    {h} x {MAINS:g} = {h * MAINS:g} Hz: {pk:.1f} dBFS, {pk - fl:.1f} dB above the floor beside it")
    excl = lobes(f.size, df, f1) | mains_lobes(f.size, df)
    for lo, hi, what in ((0.85 * f1, 1.15 * f1, "within 15 % of the tone, between the lines"),
                         (f1 - 50.0, f1 - 25.0, "25 to 50 Hz below the tone"),
                         (f1 + 44.0, f1 + 110.0, "44 to 110 Hz above the tone, between the lines")):
        d, n = floor_density(f, loop, enbw, df, excl, lo, hi)
        print(f"  the loop's floor {what}: {d:.1f} dBFS/\u221aHz ({n} bins)")
    for f0 in DENSITY_AT:
        d, n = floor_density(f, loop, enbw, df, excl, 0.85 * f0, 1.15 * f0)
        print(f"  the loop's floor near {f0:g} Hz, between the lines: {d:.1f} dBFS/\u221aHz ({n} bins)")
    d_floor, _ = floor_density(f, loop, enbw, df, excl, 0.85 * f1, 1.15 * f1)
    for name, b in LOCKIN_B:
        n = d_floor + 10 * math.log10(b)
        print(f"  at 1 kHz in {b:.4g} Hz ({name}), from the floor between the lines: noise {n:.1f} dBFS, range "
              f"below the test level {l1 - n:.1f} dB")
    none = np.zeros(f.size, dtype=bool)
    for title, level, excl in (("INST, looped from line output 2 (output and input together)", loop,
                                lobes(f.size, df, f1)),
                               ("INST, shorted (the input alone)", short, none)):
        print(f"\n{title}\n  test level {l1:.2f} dBFS")
        print(f"  {'band':<22} {'noise (dBFS)':>13} {'range below the test level (dB)':>32}")
        for name, lo, hi in BANDS:
            n = band_noise(f, level, enbw, excl, lo, hi)
            print(f"  {name:<22} {n:>13.1f} {l1 - n:>32.1f}")
        for f0 in DENSITY_AT:
            print(f"  density near {f0:g} Hz: {density(f, level, enbw, df, excl, f0):.1f} dBFS/\u221aHz")
        d1k = density(f, level, enbw, df, excl, 1000.0)
        for name, b in LOCKIN_B:
            n = d1k + 10 * math.log10(b)
            print(f"  at 1 kHz in {b:.4g} Hz ({name}): noise {n:.1f} dBFS, range below the test level "
                  f"{l1 - n:.1f} dB")
        if level is short:
            for h in (1, 2, 3):
                bound, floor = crosstalk_bound(level, int(round(h * f1 / df)))
                print(f"  crosstalk at {h} x the output's tone ({h * f1:.0f} Hz): at most {bound:.1f} dBFS, "
                      f"{l1 - bound:.1f} dB below the test level, {10 ** ((bound - l1) / 20) * 1e6:.2f} ppm of it; "
                      f"the floor beside it {floor:.1f} dBFS, {bound - floor:.1f} dB under the bound")


def envelope(f, level):
    """The moving maximum over +-WINDOW_HZ of the bins within the crop alone (so that the level at 1 kHz is not taken
    from the sweep below 1 kHz), and the crop's mask."""
    k = int(round(WINDOW_HZ / (f[1] - f[0])))
    crop = (f >= F_LO) & (f <= F_HI)
    return maximum_filter1d(np.where(crop, level, -np.inf), size=2 * k + 1, mode="nearest"), crop


def crossing(f, rel, drop):
    """The lowest frequency in the crop where the response relative to 1 kHz falls below -drop dB, or None."""
    below = np.flatnonzero(rel <= -drop)
    return None if below.size == 0 else f[below[0]]


def maxgain(paths):
    sets = [("line input (input 2, INST off)", paths[0], paths[1], "ch2", "1"),
            ("microphone input (input 1, XLR)", paths[2], paths[3], "ch1", "0"),
            ("INST mode (input 2, INST on)", paths[4], paths[5], "ch2", "1")]
    results = {}
    for name, sw, sh, col, cal_key in sets:
        f, lvl, info = load(sw, col)
        fs_, short, info2 = load(sh, col)
        if not np.array_equal(f, fs_):
            raise SystemExit(f"{name}: the sweep and the shorted spectrum differ in frequencies")
        enbw, df = info["enbw_bins"], info["sample_rate"] / info["nfft"]
        print(f"\n{name}: sweep {info['nfft']} points, average {info['settings']['average']}, "
              f"{info['segments']} segments; shorted {info2['nfft']} points, {info2['segments']} segments; "
              f"bin {df:.4f} Hz, noise bandwidth {enbw * df:.2f} Hz")
        env, crop = envelope(f, lvl)
        i1k = int(np.argmin(np.abs(f - 1000.0)))
        e1k = env[i1k]
        rel = env - e1k
        k1k = A_PEAK / 10 ** (e1k / 20)
        print(f"  the 5 mVpp tone near 1 kHz (envelope): {e1k:.2f} dBFS; K = {k1k * 1e3:.3f} mV per full-scale unit, "
              f"a full-scale sine {k1k / math.sqrt(2) * 1e3:.3f} mV rms")
        cal = info.get("calibration", {}).get("inputs", {}).get(cal_key, {}).get("k_v_per_fs")
        if cal:
            print(f"  the files' calibration '{info['calibration']['name']}' for this column: "
                  f"K = {cal * 1e3:.3f} mV per full-scale unit, {20 * math.log10(cal / k1k):+.2f} dB from the tone's")
        for fx in (10000.0, 20000.0, 40000.0, 60000.0, 80000.0, 90000.0):
            j = int(np.argmin(np.abs(f - fx)))
            print(f"  response at {fx / 1000:g} kHz: {rel[j]:+.2f} dB re 1 kHz")
        rc = rel[crop]
        fc = f[crop]
        for drop in (1.0, 3.0, 6.0):
            x = crossing(fc, rc, drop)
            where = "not within the crop" if x is None else f"{x / 1000:.1f} kHz"
            print(f"  falls {drop:g} dB below 1 kHz at: {where}")
        # The moving maximum's bias: the envelope's fall over one window width, largest within the crop.
        k = int(round(WINDOW_HZ / df))
        idx = np.flatnonzero(crop)
        idx = idx[idx + k <= idx[-1]]  # pairs within the crop only
        fall = env[idx] - env[idx + k]
        fi = f[idx]
        print(f"  the window's bias (the envelope's fall over {WINDOW_HZ:g} Hz): at most {fall.max():.2f} dB, "
              f"at {fi[np.argmax(fall)] / 1000:.1f} kHz; below 20 kHz at most {fall[fi < 20000].max():.2f} dB; "
              f"below 40 kHz at most {fall[fi < 40000].max():.2f} dB")
        none = np.zeros(f.size, dtype=bool)
        print("  shorted input:")
        for f0 in DENSITY_MAXGAIN:
            d = density(f, short, enbw, df, none, f0)
            sel = (f >= 0.85 * f0) & (f <= 1.15 * f0) & crop
            kf = A_PEAK / 10 ** (np.mean(env[sel]) / 20)  # K from the mean envelope over the same +-15 %, cropped
            en = kf / math.sqrt(2) * 10 ** (d / 20)
            print(f"    near {f0 / 1000:g} kHz: {d:.1f} dBFS/\u221aHz, K {kf * 1e3:.3f} mV/FS, "
                  f"e_n = {en * 1e9:.2f} nV/\u221aHz")
        # The input-referred noise in 1 to 20 kHz, each bin divided by the response there.
        band = (f >= 1000.0) & (f <= 20000.0)
        kf = A_PEAK / 10 ** (env[band] / 20)
        p_fs = 10 ** (short[band] / 10) / enbw / 2  # each bin's one-sided power in FS^2 (a bin reads 10 log10(2P))
        v2 = np.sum(p_fs * kf ** 2)  # V^2
        n_fs = band_noise(f, short, enbw, none, 1000.0, 20000.0)
        print(f"    1 to 20 kHz: {n_fs:.1f} dBFS; referred to the input {math.sqrt(v2) * 1e6:.3f} uV rms")
        d1k = density(f, short, enbw, df, none, 1000.0)
        # The dynamic range at this gain, as Tables 2 and 4 of the note give it at the low gains, below a fixed test
        # level of TEST_LEVEL dBFS (the user's choice: "take still a fixed estimated lvl", "use -4dBFS to be
        # consistent"). The 5 mVpp tone's level near 1 kHz is an arbitrary value, set by the generator's setting, not a
        # test level; at this gain the clean top was not measured.
        print(f"  dynamic range below a fixed test level of {TEST_LEVEL:g} dBFS "
              f"(the 5 mVpp tone reached {e1k:.2f} dBFS)")
        print(f"    in 1 Hz near 1 kHz: noise {d1k:.1f} dBFS, range {TEST_LEVEL - d1k:.1f} dB")
        for bname, lo, hi in BANDS_MAXGAIN:
            n = band_noise(f, short, enbw, none, lo, hi)
            print(f"    {bname:<18} noise {n:7.1f} dBFS, range {TEST_LEVEL - n:6.1f} dB")
        en1k = k1k / math.sqrt(2) * 10 ** (d1k / 20)  # V/sqrt(Hz), Eq. 3 of the note near 1 kHz
        for lname, b in LOCKIN_B:
            n = d1k + 10 * math.log10(b)
            # The smallest signal in volts whose rms equals the noise in B: e_n sqrt(B), the noise of Eq. (1) of the
            # note in volts (the rms of one of X and Y).
            print(f"    at 1 kHz in {b:.4g} Hz ({lname}): noise {n:.1f} dBFS, range {TEST_LEVEL - n:.1f} dB; "
                  f"the noise in volts {en1k * math.sqrt(b) * 1e9:.3f} nV rms")
        v_t = k1k / math.sqrt(2) * 10 ** (TEST_LEVEL / 20)
        print(f"    the test level in volts: {v_t * 1e3:.4f} mV rms, {v_t * 2 * math.sqrt(2) * 1e3:.3f} mVpp "
              f"(the 5 mVpp tone scaled by {TEST_LEVEL - e1k:+.2f} dB: {5 * 10 ** ((TEST_LEVEL - e1k) / 20):.3f} mVpp)")
        print(f"    the 5 mVpp tone's rms: {A_PEAK / math.sqrt(2) * 1e3:.4f} mV")
        results[name] = (f, env, short, crop, enbw, df)
    # The line input in volts at the low gain of the note's Section 2, for comparison: the generator's 5 Vpp (the user's
    # setting, 1.768 V rms) read -3.78 dBFS there, and the shorted input's density near 1 kHz was -156.3 dBFS/sqrt(Hz)
    # (lockin_dynamic_range.py's output: the tone of spectrum 3 and the density of spectrum 4; the note's Table 3).
    v_fs = 5.0 / 2 / math.sqrt(2) * 10 ** (3.78 / 20)  # V rms of a full-scale sine at that gain
    en_low = v_fs * 10 ** (-156.3 / 20)
    print(f"\nline input at the low gain of Section 2: a full-scale sine {v_fs:.3f} V rms, "
          f"e_n = {en_low * 1e9:.1f} nV/\u221aHz near 1 kHz")
    return results


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) >= 2 and sys.argv[1] == "inst" and len(sys.argv) == 4:
        inst(sys.argv[2], sys.argv[3])
    elif len(sys.argv) >= 2 and sys.argv[1] == "maxgain" and len(sys.argv) == 8:
        maxgain(sys.argv[2:])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
