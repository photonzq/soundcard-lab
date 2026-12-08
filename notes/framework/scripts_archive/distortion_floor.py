"""Check runner (a few seconds): the floor that an FFT estimator of THD+N reaches for a pure tone, against the tone's
distance from a bin centre, for the windows a distortion measurement can use; and the quantisation floors of ideal
converters. Numbers for Section 21 of ../framework_plan.md and the data of its leakage figure.

The estimator is the one of Section 21: power spectrum of the windowed record; the fundamental is the power inside its
main lobe (the bins within m of the tone, m set per window); THD+N is the power of every other bin inside the
measurement band (20 Hz to 20 kHz) divided by the fundamental. For a pure tone every bit of that ratio is leakage, so
it is the floor that the analysis alone sets.

Each check prints its value, the reference, the error and the tolerance, one check at a time.

Run:  python distortion_floor.py          (prints; writes ../research_records/distortion_floor_output.txt and
                                           ../research_records/distortion_floor_curves.csv)
"""

from pathlib import Path

import numpy as np
from scipy.signal import windows

HERE = Path(__file__).resolve().parent
REC = HERE.parent / "research_records"

FS = 48_000.0          # sample rate, Hz
N = 65_536             # record length, frames
F_TONE = 1_000.0       # nominal tone, Hz
BAND = (20.0, 20_000.0)

# 7-term Blackman-Harris coefficients (cosine-sum window); its highest sidelobe is checked below.
BH7 = [0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803, 0.01081174209837,
       0.00077658482522, 0.00001388721735]

# name -> (window function of n, main-lobe half-width in bins excluded with the fundamental,
#          reference highest sidelobe in dB used by the check, tolerance in dB)
WINDOWS = {
    "Rectangular": (lambda n: np.ones(n), 1, -13.26, 0.1),
    "Hann": (lambda n: windows.hann(n, sym=False), 2, -31.47, 0.1),
    "Blackman-Harris, 4 terms": (lambda n: windows.blackmanharris(n, sym=False), 4, -92.0, 0.5),
    "Blackman-Harris, 7 terms": (lambda n: windows.general_cosine(n, BH7, sym=False), 7, -180.0, 5.0),
    "Flat top (SciPy)": (lambda n: windows.flattop(n, sym=False), 5, -93.0, 3.0),
}

lines = []


def out(s=""):
    print(s)
    lines.append(s)


def check(name, value, reference, tol, unit=""):
    err = value - reference
    ok = abs(err) <= tol
    out(f"{'PASS' if ok else 'FAIL'}  {name}: value {value:.4g}{unit}, reference {reference:.4g}{unit}, "
        f"error {err:+.3g}{unit}, tolerance {tol:.3g}{unit}")
    return ok


def highest_sidelobe_db(w, m, pad=64):
    """Highest sidelobe of a window, in dB relative to its main-lobe peak, from a zero-padded spectrum. The main lobe
    is taken to end at its first null, m bins from the centre (a flat top's lobe is not monotonic, so the null is not
    searched for)."""
    n = len(w)
    W = np.abs(np.fft.rfft(w, n * pad))
    W = W / W[0]
    i = m * pad
    while i < len(W) - 1 and W[i + 1] < W[i]:  # step to the exact null if it lies slightly beyond m bins
        i += 1
    return 20 * np.log10(np.max(W[i:]))


def thdn_floor_db(win, m, delta, f_nominal=F_TONE, n=N, fs=FS):
    """THD+N floor (dB) of the FFT estimator for a unit cosine whose frequency lies delta bins from a bin centre."""
    df = fs / n
    k0 = round(f_nominal / df)
    k = np.arange(n)
    x = np.cos(2 * np.pi * (k0 + delta) * k / n + 0.3)
    P = np.abs(np.fft.rfft(win * x)) ** 2
    lo, hi = int(np.ceil(BAND[0] / df)), int(np.floor(BAND[1] / df))
    lobe = np.zeros(len(P), bool)
    centre = k0 + int(np.round(delta))
    lobe[max(centre - m, 0):centre + m + 1] = True
    band = np.zeros(len(P), bool)
    band[lo:hi + 1] = True
    p_fund = P[lobe].sum()
    p_rest = P[band & ~lobe].sum()
    return 10 * np.log10(max(p_rest, 1e-300) / p_fund)


def main():
    out("Distortion-analysis floors, fs = 48 kHz, N = 65536, tone near 1 kHz, band 20 Hz to 20 kHz")
    out(f"bin spacing = fs/N = {FS / N:.6f} Hz")
    out()

    out("1. Highest sidelobe of each window (zero-padded 64x)")
    for name, (fn, m, ref, tol) in WINDOWS.items():
        check(f"{name}", highest_sidelobe_db(fn(4096), m), ref, tol, " dB")
    out()

    out("2. Quantisation floor of an ideal B-bit converter for a full-scale sine: SNR = 6.02 B + 1.76 dB")
    for bits, ref in ((16, 98.09), (24, 146.26)):
        q = 2.0 ** (1 - bits)                       # step for a full scale of +-1
        noise_rms = q / np.sqrt(12)
        sig_rms = 1 / np.sqrt(2)
        snr = 20 * np.log10(sig_rms / noise_rms)
        check(f"{bits}-bit SNR from q/sqrt(12)", snr, ref, 0.01, " dB")
        out(f"      as THD+N of a full-scale tone: {100 * 10 ** (-snr / 20):.5f} %")
    out()

    out("3. Bin offset that a 100 ppm clock difference gives at 1 kHz")
    delta_100ppm = F_TONE * 100e-6 / (FS / N)
    check("offset = f * 1e-4 / (fs/N)", delta_100ppm, 0.1365, 0.001, " bins")
    out()

    out("4. THD+N floor of the FFT estimator for a pure tone (dB below the fundamental)")
    deltas = np.round(np.arange(0.0, 0.5001, 0.01), 4)
    curves = {}
    for name, (fn, m, _, _) in WINDOWS.items():
        w = fn(N)
        curves[name] = np.array([thdn_floor_db(w, m, d) for d in deltas])
        at = {d: thdn_floor_db(w, m, d) for d in (0.0, delta_100ppm, 0.5)}
        out(f"   {name:26s} m = {m}:  offset 0: {at[0.0]:8.1f} dB   offset {delta_100ppm:.3f}: "
            f"{at[delta_100ppm]:8.1f} dB   offset 0.5: {at[0.5]:8.1f} dB")
    out()
    out("5. Checks of the estimator")
    rect0 = thdn_floor_db(WINDOWS["Rectangular"][0](N), 1, 0.0)
    check("rectangular window, tone on a bin centre: floor below -250 dB (arithmetic only)",
          float(rect0 < -250), 1.0, 0.0)
    # A tone with a known second harmonic at -100 dB, on a bin centre: the estimator must return -100 dB.
    df = FS / N
    k0 = round(F_TONE / df)
    n = np.arange(N)
    x = np.cos(2 * np.pi * k0 * n / N) + 1e-5 * np.cos(2 * np.pi * 2 * k0 * n / N)
    P = np.abs(np.fft.rfft(x)) ** 2
    lo, hi = int(np.ceil(BAND[0] / df)), int(np.floor(BAND[1] / df))
    p_f = P[k0 - 1:k0 + 2].sum()
    mask = np.zeros(len(P), bool)
    mask[lo:hi + 1] = True
    mask[k0 - 1:k0 + 2] = False
    check("bin-centred tone with a -100 dB second harmonic, rectangular window", 10 * np.log10(P[mask].sum() / p_f),
          -100.0, 1e-6, " dB")
    # The same with white noise of known level: THD+N = noise in band / signal, with the band fraction.
    rng = np.random.default_rng(1)
    sigma = 1e-4
    xn = np.cos(2 * np.pi * k0 * n / N) + sigma * rng.standard_normal(N)
    P = np.abs(np.fft.rfft(xn)) ** 2
    ratio = P[mask].sum() / P[k0 - 1:k0 + 2].sum()
    expected = sigma ** 2 * (hi - lo + 1 - 3) / (N / 2) / 0.5
    check("bin-centred tone with white noise, THD+N against the noise in the band",
          10 * np.log10(ratio), 10 * np.log10(expected), 0.1, " dB")

    out()
    out("6. Floors set by the number formats, for a full-scale bin-centred tone (rectangular window, m = 1)")
    x64 = np.cos(2 * np.pi * k0 * n / N + 0.3)
    x32 = x64.astype(np.float32)

    def floor_of(P):
        p_f = P[k0 - 1:k0 + 2].sum()
        return 10 * np.log10(P[mask].sum() / p_f)

    f_samples = floor_of(np.abs(np.fft.rfft(x32.astype(np.float64))) ** 2)
    out(f"   samples rounded to 32-bit float, FFT in double precision: {f_samples:7.1f} dB")
    try:
        import scipy.fft as sfft
        X32 = sfft.rfft(x32)                       # pocketfft in single precision for float32 input
        assert X32.dtype == np.complex64
        f_fft32 = floor_of(np.abs(X32.astype(np.complex128)) ** 2)
        out(f"   samples in 32-bit float, FFT in single precision:          {f_fft32:7.1f} dB")
        check("single-precision FFT floor lies above the ideal 24-bit floor (-146.3 dB)",
              float(f_fft32 > -146.26), 1.0, 0.0)
    except ImportError:
        out("   scipy.fft not available; single-precision FFT not checked")
    check("32-bit float samples lie below the ideal 24-bit floor (-146.3 dB)", float(f_samples < -146.26), 1.0, 0.0)

    out()
    out("7. Daqarta's published digital floors (THD_Meter, dw_0d0t) against the white-noise model")
    # 16-bit full-scale quantisation noise spread over the bins below Nyquist; THD sums only the harmonic bins.
    thdn_16 = 100 * 10 ** (-98.09 / 20)
    n_bins = 1024 // 2 - 2            # bins 1..511 without the fundamental
    k_harm = 23                       # harmonics 2..24 of 984.375 Hz lie below 24 kHz
    thd_from_noise = thdn_16 * np.sqrt(k_harm / n_bins)
    check("THD+N of an ideal 16-bit full-scale tone against Daqarta's 0.0012 %", thdn_16, 0.0012, 0.0001, " %")
    check("THD from the same noise in 23 harmonic bins against Daqarta's 0.0002 %", thd_from_noise, 0.0002,
          0.0001, " %")

    out()
    out("8. The test frequency of 997 Hz on a bin centre: a record of fs frames, and the 64-bit phase increment")
    n48 = 48_000
    D = (997 * 2 ** 64 + 24_000) // 48_000                # the phase increment per frame, rounded in integers
    D_float = round(997 * 2 ** 64 / 48_000)               # the same rounded through a double, as C++ may do
    e_float = abs((D_float * n48) % 2 ** 64) / 2 ** 64
    e_float = min(e_float, 1 - e_float)
    out(f"   phase error after {n48} frames with the increment computed in double precision: {e_float:.3e} cycles")
    err_cycles = abs((D * n48) % 2 ** 64 - 0) / 2 ** 64
    err_cycles = min(err_cycles, 1 - err_cycles)
    out(f"   phase error after {n48} frames: {err_cycles:.3e} cycles")
    check("phase error of the rounded 64-bit increment over one record, below 1e-12 cycles", float(err_cycles < 1e-12),
          1.0, 0.0)
    from math import gcd
    check("gcd(997, 48000) = 1, so the record visits 48000 distinct phases", float(gcd(997, 48_000)), 1.0, 0.0)
    k = np.arange(n48)
    acc = k.astype(np.uint64) * np.uint64(D)              # 64-bit accumulator, wraps modulo 2^64 as in the engine
    phase = (acc >> np.uint64(11)).astype(np.float64) / 2.0 ** 53
    x997 = np.cos(2 * np.pi * phase)
    P = np.abs(np.fft.rfft(x997)) ** 2                     # non-power-of-two length
    m997 = np.zeros(len(P), bool)
    m997[20:20_001] = True
    m997[996:999] = False
    f997 = 10 * np.log10(P[m997].sum() / P[996:999].sum())
    out(f"   THD+N floor of the 997 Hz tone over 48000 frames, rectangular window: {f997:.1f} dB")
    check("997 Hz over a record of fs frames lies below -250 dB", float(f997 < -250), 1.0, 0.0)

    out()
    out("9. A-weighting with the published pole frequencies (IEC 61672-1, Annex E; the standard itself not read)")
    f1, f2, f3, f4 = 20.598997, 107.65265, 737.86223, 12194.217

    def a_weight_db(f):
        f = np.asarray(f, float)
        ra = (f4 ** 2 * f ** 4) / ((f ** 2 + f1 ** 2) * np.sqrt((f ** 2 + f2 ** 2) * (f ** 2 + f3 ** 2)) * (f ** 2 + f4 ** 2))
        return 20 * np.log10(ra)

    a1k = float(a_weight_db(1000.0))
    check("un-normalised A(1 kHz), the normalisation offset", a1k, -2.00, 0.01, " dB")
    for fq, ref in ((31.5, -39.4), (100.0, -19.1), (10_000.0, -2.5), (20_000.0, -9.3)):
        check(f"A({fq:g} Hz) against the rounded value of the usual tables", float(a_weight_db(fq) - a1k), ref, 0.15,
              " dB")
    fgrid = np.linspace(20.0, 20_000.0, 2_000_001)
    gain2 = 10 ** ((a_weight_db(fgrid) - a1k) / 10)
    enbw = np.trapezoid(gain2, fgrid)
    out(f"   noise bandwidth of the A-weighting over 20 Hz to 20 kHz: {enbw:.0f} Hz")
    check("white noise reads lower A-weighted than flat 20 Hz to 20 kHz by 10 log10(19980 / ENBW)",
          10 * np.log10(19_980.0 / enbw), 2.05, 0.03, " dB")

    out()
    out("10. SMPTE intermodulation of a known nonlinearity y = x + a2 x^2 + a3 x^3, tones on bin centres")
    df = FS / N
    k1, k2 = round(60 / df), round(7000 / df)
    A1, A2, a2, a3 = 0.8, 0.2, 1e-3, 1e-3
    n = np.arange(N)
    x = A1 * np.cos(2 * np.pi * k1 * n / N) + A2 * np.cos(2 * np.pi * k2 * n / N)
    y = x + a2 * x ** 2 + a3 * x ** 3
    Y = np.abs(np.fft.rfft(y)) * 2 / N
    side = [Y[k2 + k1], Y[k2 - k1], Y[k2 + 2 * k1], Y[k2 - 2 * k1]]
    imd_fft = np.sqrt(np.sum(np.square(side))) / Y[k2]
    s1, s2 = a2 * A1 * A2, 0.75 * a3 * A1 ** 2 * A2
    a2_out = A2 + 0.75 * a3 * A2 ** 3 + 1.5 * a3 * A1 ** 2 * A2
    imd_ref = np.sqrt(2 * s1 ** 2 + 2 * s2 ** 2) / a2_out
    out(f"   tones {k1 * df:.3f} Hz and {k2 * df:.3f} Hz, 4:1")
    check("IMD (rss of the four sidebands over the upper tone) from the FFT against the analytic value",
          100 * imd_fft, 100 * imd_ref, 1e-9, " %")

    REC.mkdir(exist_ok=True)
    (REC / "distortion_floor_output.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    header = "offset_bins," + ",".join(f'"{k}"' for k in curves)
    rows = [",".join([f"{d:.2f}"] + [f"{curves[k][i]:.2f}" for k in curves]) for i, d in enumerate(deltas)]
    (REC / "distortion_floor_curves.csv").write_text(header + "\n" + "\n".join(rows) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
