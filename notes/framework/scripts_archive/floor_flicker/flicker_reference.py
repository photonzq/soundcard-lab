"""Floor flicker with one tone (framework_plan.md, Section 63): an independent NumPy and SciPy replica of part 1 of
engine/diagnostics/floor_flicker_tool, and the same frames through flat-top windows with continuous ends.

Arguments: the folder floor_flicker_tool wrote (frames_1000.csv, frames_997.csv, spectra_1000.csv), and optionally
--repo ROOT (default: four folders up from this script), for engine/src/spectrum.cpp.

Plain checks, one at a time, each printing its value, reference, error and tolerance:
  1. The engine's window coefficients (read from spectrum.cpp) give SciPy's periodic flat-top and 4-term
     Blackman-Harris windows.
  2. My transcription of Heinzel's flat-top windows (Heinzel, Ruediger and Schilling 2002, Section D.3, Eqs. 166 to
     197) gives what the report prints for each: the NENBW, the flatness, the highest sidelobe and its offset, and for
     the windows called D the condition 1 + sum c_k = 0 (Eq. 161). HFT169D's printed coefficients (Eq. 182, eight
     decimals) meet neither the printed sidelobe level nor Eq. 161 exactly; the check states the bounds the printed
     precision allows and what the last coefficient would have to be.
  3. Every FFT frame's band levels from SciPy against the engine's frames_*.csv (all eight windows the engine has).
  4. Three frames' spectra against the engine's spectra_1000.csv, bin by bin.
Then the projection: the same frames through every window, including Heinzel's HFT95 and HFT169D to HFT248D, which the
engine does not have.
"""
import argparse
import csv
import re
from pathlib import Path

import numpy as np
from scipy.signal import windows

FS, N, HOP, AMP = 48000, 8192, 4096, 0.1
SECONDS = 12
BANDS = [("f0+300..500 Hz", 300, 500, True), ("f0+3..4 kHz", 3000, 4000, True),
         ("10..12 kHz", 10000, 12000, False), ("20..22 kHz", 20000, 22000, False)]
BIN = FS / N

# Heinzel's windows, w_j = 1 + sum_k c_k cos(k z), z = 2 pi j / N (Eqs. 159, 160): name -> (c_1 .. c_m, NENBW in bins,
# flatness e_max in dB, highest sidelobe in dB, its offset in bins), each as printed in Section D.3 (report page in
# brackets): HFT95 Eqs. 166, 167, 169 and the text after them [46]; HFT90D Eqs. 170, 171, 173 and text [46]; HFT116D
# Eqs. 174, 175, 177 and text [47]; HFT144D Eqs. 178, 179, 181 and text [47]; HFT169D Eqs. 182 [47], 183, 185 and text
# [48]; HFT196D Eqs. 186, 187, 189 and text [48]; HFT223D Eqs. 190, 191, 193 and text [48]; HFT248D Eqs. 194, 195, 197
# and text [49].
HEINZEL = {
    "HFT95": ([-1.9383379, 1.3045202, -0.4028270, 0.0350665], 3.8112, 0.0044, -95.0, 7.49),
    "HFT90D": ([-1.942604, 1.340318, -0.440811, 0.043097], 3.8832, -0.0039, -90.2, 5.58),
    "HFT116D": ([-1.9575375, 1.4780705, -0.6367431, 0.1228389, -0.0066288], 4.2186, -0.0028, -116.8, 7.52),
    "HFT144D": ([-1.96760033, 1.57983607, -0.81123644, 0.22583558, -0.02773848, 0.00090360], 4.5386, 0.0021,
                -144.1, 7.07),
    "HFT169D": ([-1.97441842, 1.65409888, -0.95788186, 0.33673420, -0.06364621, 0.00521942, -0.00010599], 4.8347,
                0.0017, -169.5, 10.41),
    "HFT196D": ([-1.979280420, 1.710288951, -1.081629853, 0.448734314, -0.112376628, 0.015122992, -0.000871252,
                 0.000011896], 5.1134, 0.0013, -196.2, 9.06),
    "HFT223D": ([-1.98298997309, 1.75556083063, -1.19037717712, 0.56155440797, -0.17296769663, 0.03233247087,
                 -0.00324954578, 0.00013801040, -0.00000132725], 5.3888, -0.0011, -223.0, 11.38),
    "HFT248D": ([-1.985844164102, 1.791176438506, -1.282075284005, 0.667777530266, -0.240160796576, 0.056656381764,
                 -0.008134974479, 0.000624544650, -0.000019808998, 0.000000132974], 5.6512, 0.0009, -248.4, 13.37),
}


def check(name, value, reference, tolerance):
    error = abs(value - reference)
    ok = error <= tolerance
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.9g}, reference {reference:.9g}, "
          f"error {error:.3g}, tolerance {tolerance:.3g}")
    return ok


def engine_coefficients(repo):
    text = (repo / "engine" / "src" / "spectrum.cpp").read_text(encoding="utf-8")
    out = {}
    for name in ("bh", "ft", "bh7"):
        m = re.search(r"static const double " + name + r"\[\d+\] = \{([^}]*)\}", text)
        out[name] = [float(v) for v in m.group(1).replace("\n", " ").split(",")]
    return out


def heinzel_window(c, n=N):
    z = 2 * np.pi * np.arange(n) / n
    return 1 + sum(ck * np.cos((k + 1) * z) for k, ck in enumerate(c))


def response_db(w, delta):
    """The window's amplitude response at offsets delta (bins), relative to delta = 0, in dB."""
    j = np.arange(len(w))
    W = np.array([abs(np.sum(w * np.exp(-2j * np.pi * d * j / len(w)))) for d in delta])
    return 20 * np.log10(W / np.sum(w))


def continuous_response(c, f):
    """The response of w(t) = 1 + sum_k c_k cos(2 pi k t) over one period (the limit of a long DFT), at offsets f
    (bins, not integers), relative to f = 0: W(f) = sin(pi f) / pi * sum_m c_m f / (f^2 - m^2), with c_0 = 1. Each
    term is the transform of one cosine over the period, (sinc(f - m) + sinc(f + m)) / 2, shifted by half a period."""
    coeffs = np.concatenate([[1.0], c])
    m = np.arange(len(coeffs))
    f = np.atleast_1d(np.asarray(f, dtype=float))
    s = np.sum(coeffs[None, :] * f[:, None] / (f[:, None] ** 2 - m[None, :] ** 2), axis=1)
    return np.sin(np.pi * f) / np.pi * s


def peak_in(c, lo, hi):
    """The largest |W| between lo and hi bins (off the whole bins), refined: (level dB, offset)."""
    f = np.arange(lo + 5e-4, hi, 1e-3)
    r = np.abs(continuous_response(c, f))
    i = int(np.argmax(r))
    fine = np.arange(f[i] - 2e-3, f[i] + 2e-3, 1e-6)
    rf = np.abs(continuous_response(c, fine))
    j = int(np.argmax(rf))
    return 20 * np.log10(rf[j]), fine[j]


def highest_sidelobe(c):
    """The highest sidelobe beyond the first zero (at as many bins as the window has terms) up to 60 bins. The flat
    tops are equiripple, many sidelobes within a few hundredths of a dB of the highest, so its offset is not the
    report's; sidelobe_at gives the one the report locates."""
    return peak_in(c, len(c) + 1, 60.0)


def sidelobe_at(c, at):
    """The sidelobe whose peak lies within 0.3 bins of the offset the report gives, beyond the first zero (HFT144D's
    and HFT196D's highest sidelobes lie 0.07 and 0.06 bins past it)."""
    return peak_in(c, max(len(c) + 1, at - 0.3), at + 0.3)


def tone(f0, seconds=SECONDS):
    n = np.arange(FS * seconds, dtype=np.int64)
    return (AMP * np.sin(2 * np.pi * ((f0 * n) % FS) / FS)).astype(np.float32)


def frame_powers(x, w):
    """Every frame's one-sided power as welch_power gives it (mean removed, power scaling, DC and Nyquist single)."""
    starts = range(0, len(x) - N + 1, HOP)
    out = []
    for s in starts:
        seg = x[s:s + N].astype(np.float64)
        seg = seg - seg.mean()
        X = np.fft.rfft(seg * w)
        p = np.abs(X) ** 2 / np.sum(w) ** 2
        p[1:-1] *= 2
        out.append(p)
    return np.array(out)


def band_levels(p, f0):
    """Frames x bands: 10 log10(2 mean P) over the bins whose centres lie in the band."""
    k = np.arange(p.shape[1]) * BIN
    cols = []
    for _, lo, hi, rel in BANDS:
        sel = (k >= lo + (f0 if rel else 0)) & (k <= hi + (f0 if rel else 0))
        cols.append(10 * np.log10(2 * p[:, sel].mean(axis=1)))
    return np.array(cols).T


def read_engine_frames(path):
    out = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            out.setdefault(row["window"], {})[(int(row["frame"]), int(row["band"]))] = float(row["level_db"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tool_out", type=Path)
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[4])
    args = ap.parse_args()
    failures = 0

    print("1. The engine's window coefficients against SciPy's windows (periodic, N = 8192)")
    coef = engine_coefficients(args.repo)
    ft_engine = windows.general_cosine(N, coef["ft"], sym=False)
    bh_engine = windows.general_cosine(N, coef["bh"], sym=False)
    failures += not check("flat top: largest difference from scipy.signal.windows.flattop",
                          np.max(np.abs(ft_engine - windows.flattop(N, sym=False))), 0, 1e-12)
    failures += not check("4-term Blackman-Harris: largest difference from scipy.signal.windows.blackmanharris",
                          np.max(np.abs(bh_engine - windows.blackmanharris(N, sym=False))), 0, 1e-12)
    # a0 - a1 + a2 - a3 + a4 of SciPy's coefficients, exactly -0.000421051 in decimals
    failures += not check("flat top: w(0)", windows.flattop(N, sym=False)[0], -4.21051e-4, 1e-15)

    print("2. Heinzel's flat-top windows as transcribed, against the values the report prints for them")
    print("   (flatness: the windows are equiripple, +e near 0.32 bins and -e at 0.5 bins, and the report prints one")
    print("   of the two extremes, so the magnitudes are compared; the highest sidelobe from the long-DFT limit)")
    for name, (c, nenbw_ref, flat_ref, psll_ref, at_ref) in HEINZEL.items():
        w = heinzel_window(c)
        nenbw = N * np.sum(w ** 2) / np.sum(w) ** 2
        failures += not check(f"{name}: NENBW (bins)", nenbw, nenbw_ref, 1e-4)
        r = response_db(w, np.linspace(0, 0.5, 501))
        failures += not check(f"{name}: flatness, largest |deviation| within half a bin (dB)", np.max(np.abs(r)),
                              abs(flat_ref), 2e-4)
        # HFT169D: its eight-decimal coefficients (Eq. 182) can each be off by 5e-9, so 1 + sum c_k by up to 7 x 5e-9
        # (c_0 = 1 is exact), and W(f) = sin(pi f) / pi sum_m c_m f / (f^2 - m^2) near its highest sidelobe (10.41
        # bins, where the seven factors f / (f^2 - m^2), m = 1 .. 7, add to 0.858) by up to 5e-9 x 0.858 / pi
        # = 1.37e-9, against the printed sidelobe's 10^(-169.5 / 20) = 3.35e-9: from +3.0 to -4.6 dB. The others carry
        # more digits than their sidelobes need.
        loose = name == "HFT169D"
        level, at = sidelobe_at(c, at_ref)
        failures += not check(f"{name}: the sidelobe near {at_ref} bins (dB)", level, psll_ref, 3.0 if loose else 0.1)
        failures += not check(f"{name}: its offset (bins)", at, at_ref, 0.02 if loose else 0.01)
        top, top_at = highest_sidelobe(c)
        failures += not check(f"{name}: no sidelobe higher, up to 60 bins (highest, at {top_at:.2f} bins, dB)",
                              max(top, psll_ref), psll_ref, 3.0 if loose else 0.1)
        if name.endswith("D"):
            failures += not check(f"{name}: w(0) = 1 + sum c_k (Eq. 161)", 1 + sum(c), 0, 3.5e-8 if loose else 1e-12)
        else:
            print(f"       w(0) = 1 + sum c_k = {1 + sum(c):.7f} (not continuous at the ends)")
        if loose:
            fixed = list(c)
            fixed[-1] -= 1 + sum(c)  # the last coefficient that meets Eq. 161 exactly
            lv, lat = sidelobe_at(fixed, at_ref)
            print(f"       with c_7 = {fixed[-1]:.8f}, which meets Eq. 161, the sidelobe near {at_ref} bins is "
                  f"{lv:.2f} dB at {lat:.3f} bins")

    all_windows = {
        "rectangular": np.ones(N),
        "hann": windows.hann(N, sym=False),
        "blackman-harris-4": windows.blackmanharris(N, sym=False),
        "flattop": windows.flattop(N, sym=False),
        "blackman-harris-7": windows.general_cosine(N, coef["bh7"], sym=False),
    }
    for name, (c, *_rest) in HEINZEL.items():
        all_windows[name.lower()] = heinzel_window(c)  # the engine's names: hft90d, hft116d, hft144d
    ft = all_windows["flattop"]
    print(f"   scipy flat top: NENBW {N * np.sum(ft ** 2) / np.sum(ft) ** 2:.4f} bins, flatness at half a bin "
          f"{response_db(ft, [0.5])[0]:.4f} dB, w(0)/mean {ft[0] / np.mean(ft):.3e}")

    print("3. Every frame's band levels, SciPy against the engine (0.01 dB above -180 dBFS; 1 dB below, where the")
    print("   float32 rounding of the tone dominates and the generator's last bit differs in 0.04 % of the samples)")
    results = {}
    for f0 in (1000, 997):
        x = tone(f0)
        engine = read_engine_frames(args.tool_out / f"frames_{f0}.csv")
        for name, w in all_windows.items():
            L = band_levels(frame_powers(x, w), f0)
            results[(f0, name)] = L
            if name not in engine:
                continue
            e = engine[name]
            hi = [abs(L[j, b] - v) for (j, b), v in e.items() if v > -180]
            lo = [abs(L[j, b] - v) for (j, b), v in e.items() if v <= -180]
            if hi:
                failures += not check(f"{f0} Hz, {name}: largest difference above -180 dBFS ({len(hi)} values, dB)",
                                      max(hi), 0, 0.01)
            if lo:
                failures += not check(f"{f0} Hz, {name}: largest difference at or below -180 dBFS ({len(lo)} values, "
                                      "dB)", max(lo), 0, 1.0)
            failures += not check(f"{f0} Hz, {name}: frames", len(L), len({j for j, _ in e}), 0)

    print("4. Three frames' spectra (1000 Hz, frames 20 to 22), SciPy against the engine, bins above -180 dBFS")
    x = tone(1000)
    spectra = {}
    with open(args.tool_out / "spectra_1000.csv", newline="") as f:
        for row in csv.DictReader(f):
            spectra.setdefault((row["window"], int(row["frame"])), []).append(float(row["level_db"]))
    for (name, frame), lv in spectra.items():
        p = frame_powers(x[frame * HOP:frame * HOP + N], all_windows[name])[0]
        mine = 10 * np.log10(np.maximum(2 * p, 1e-30))
        lv = np.array(lv)
        sel = lv > -180
        failures += not check(f"{name}, frame {frame}: largest difference over {sel.sum()} bins (dB)",
                              np.max(np.abs(mine[sel] - lv[sel])), 0, 0.01)

    print("\nProjection: every window, 12 s, no averaging; band levels in dBFS (min, max, median, spread, linear mean)")
    for f0 in (1000, 997):
        print(f"  tone {f0} Hz at {20 * np.log10(AMP):.1f} dBFS")
        for name in all_windows:
            L = results[(f0, name)]
            for b, (band, *_rest) in enumerate(BANDS):
                col = L[:, b]
                mean = 10 * np.log10(np.mean(10 ** (col / 10)))
                print(f"    {name if b == 0 else '':18s} {band:15s} {col.min():8.1f} {col.max():8.1f} "
                      f"{np.median(col):8.1f} {col.max() - col.min():7.1f} {mean:8.1f}")
    print(f"\n{failures} failed")


if __name__ == "__main__":
    main()
