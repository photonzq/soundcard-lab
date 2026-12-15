"""Basic measurements of a waveform and of a spectrum (notes/framework/interfaces.md, Section 15).

Waveform measurements work on the raw frames of a trace (full scale = 1). Spectrum measurements work on the one-sided
power spectrum P_k of one channel in FS^2 per bin (a sine of peak amplitude A centred on a bin reads A^2/2), with the
window's equivalent noise bandwidth B in bins: the power of a tone is the sum of P_k over its main lobe divided by B,
and the power of noise in a band is the sum of P_k over the band divided by B. Levels in dBFS refer to a full-scale
sine, so a power P reads 10 log10(2 P) and an rms value s reads 20 log10(s sqrt(2)) (AES17)."""
import math

import numpy as np

# Main-lobe half width in bins of the windows, by the engine's window code, the first zero of each window's response
# (sources in processing.py, LOBE_HALF_WIDTH): rectangular, Hann, Blackman-Harris (4 terms), SciPy's flat top
# (5 terms), Blackman-Harris (7 terms), HFT90D, HFT116D, HFT144D, Albrecht's minimum-sidelobe window (7 terms).
LOBE_BY_CODE = {0: 1, 1: 2, 2: 4, 3: 5, 4: 7, 5: 5, 6: 6, 7: 7, 8: 7}


def _db(x):
    return 10.0 * math.log10(x) if x > 0 else None


# A-weighting: the analytic expression of IEC 61672-1, Annex E, with the pole frequencies as commonly published
# (20.598997, 107.65265, 737.86223 and 12194.217 Hz), normalised to 0 dB at 1 kHz. The standard's own table is the
# check still to make (notes/framework/framework_plan.md, Section 21).
_A_POLES = (20.598997, 107.65265, 737.86223, 12194.217)


def _a_ratio(f):
    f1, f2, f3, f4 = _A_POLES
    s = np.asarray(f, dtype=np.float64) ** 2
    return (f4 ** 2 * s * s) / ((s + f1 ** 2) * np.sqrt((s + f2 ** 2) * (s + f3 ** 2)) * (s + f4 ** 2))


_A_1K = float(_a_ratio(1000.0))


def a_weighting_power(f):
    """Power gain of the A-weighting at the frequencies f (Hz), 1 at 1 kHz."""
    return (_a_ratio(f) / _A_1K) ** 2


def _lobe_power(p, k, h, k_lo, k_hi, enbw_bins):
    """Power of the line at bin k: the sum over its main lobe of 2 h + 1 bins, inside the band, over the window's
    equivalent noise bandwidth; None if the lobe leaves the band."""
    a, b = k - h, k + h + 1
    if a < k_lo or b > k_hi + 1:
        return None
    return float(p[a:b].sum()) / enbw_bins


def intermod(p, fs, nfft, enbw_bins, lobe, f_lo=20.0, f_hi=20000.0, within_db=20.0):
    """Intermodulation of the two largest tones in the band, or None when no second tone lies within `within_db` of
    the largest (a harmonic of the largest, 2 to 5 times its frequency, does not count as a second tone).

    With f_a < f_b the two tones and P_a, P_b their powers, the method follows the frequency ratio f_b / f_a, as in
    ARTA's automatic choice:

    - above 7, modulation distortion (SMPTE 60 Hz and 7 kHz, DIN 250 Hz and 8 kHz, AES17 41 Hz and 7993 Hz, all 4:1):
      the sidebands f_b +- f_a (second order) and f_b +- 2 f_a (third order); IMD = sqrt(sum of the four sideband
      powers / P_b), and d2, d3 the same over the two sidebands of each order (root-sum-square, as REW,
      Multi-Instrument and the R&S analysers report; adding the two sideband amplitudes instead reads 3 dB higher for
      equal sidebands);
    - below 2, difference-frequency distortion (CCIF twin tone, 19 and 20 kHz, 1:1): d2 = A(f_b - f_a) / (A_a + A_b),
      d3 = (A(2 f_a - f_b) + A(2 f_b - f_a)) / (A_a + A_b) with A = sqrt(2 P) the amplitudes, and IMD the
      root-sum-square of the three products over sqrt(P_a + P_b);
    - in between, the power method: IMD = sqrt(sum of the products of orders 2 and 3, f_b +- f_a, 2 f_a +- f_b and
      2 f_b +- f_a, over P_a + P_b).

    A product whose lobe leaves the band or overlaps a tone's lobe is left out and listed with dbc None."""
    p = np.asarray(p, dtype=np.float64)
    df = fs / nfft
    k_lo = max(int(lobe) + 1, int(math.ceil(f_lo / df)))  # above DC's main lobe (measure.cpp, band_limits)
    k_hi = min(len(p) - 1, int(math.floor(min(f_hi, fs / 2) / df)))
    h = int(lobe)
    if k_hi - k_lo < 4 * h + 4:
        return None
    band = p[k_lo:k_hi + 1].copy()
    i1 = int(np.argmax(band))
    k1 = k_lo + i1
    masked = band.copy()
    masked[max(0, i1 - 2 * h):i1 + 2 * h + 1] = 0.0
    for n in range(2, 6):  # harmonics of the largest tone are not a second tone
        kn = int(round(n * k1))
        a, b = kn - h - k_lo, kn + h + 1 - k_lo
        if 0 <= a < len(masked):
            masked[max(0, a):max(0, b)] = 0.0
    i2 = int(np.argmax(masked))
    k2 = k_lo + i2
    p1 = _lobe_power(p, k1, h, k_lo, k_hi, enbw_bins)
    p2 = _lobe_power(p, k2, h, k_lo, k_hi, enbw_bins)
    if not p1 or not p2 or 10.0 * math.log10(p2 / p1) < -within_db:
        return None

    def centre(k):
        seg = p[k - h:k + h + 1]
        return float(np.sum(np.arange(k - h, k + h + 1) * seg) / seg.sum() * df)

    (ka, pa, fa), (kb, pb, fb) = sorted([(k1, p1, centre(k1)), (k2, p2, centre(k2))], key=lambda x: x[2])
    ratio = fb / fa
    tones = {ka, kb}

    def product(f):
        k = int(round(f / df))
        if any(abs(k - kt) <= 2 * h for kt in tones):
            return None
        return _lobe_power(p, k, h, k_lo, k_hi, enbw_bins)

    out = {"f_low_hz": fa, "f_high_hz": fb, "level_low_dbfs": _db(2 * pa), "level_high_dbfs": _db(2 * pb),
           "products": []}

    def add(f, order, pw, ref):
        out["products"].append({"freq_hz": f, "order": order, "dbc": _db(pw / ref) if pw else None})

    if ratio > 7:
        out["method"] = "modulation"
        s2 = [product(fb - fa), product(fb + fa)]
        s3 = [product(fb - 2 * fa), product(fb + 2 * fa)]
        for f, pw in zip((fb - fa, fb + fa), s2):
            add(f, 2, pw, pb)
        for f, pw in zip((fb - 2 * fa, fb + 2 * fa), s3):
            add(f, 3, pw, pb)
        d2 = sum(x for x in s2 if x)
        d3 = sum(x for x in s3 if x)
        out["d2_pct"] = 100.0 * math.sqrt(d2 / pb)
        out["d3_pct"] = 100.0 * math.sqrt(d3 / pb)
        out["imd_pct"] = 100.0 * math.sqrt((d2 + d3) / pb)
        out["imd_db"] = _db((d2 + d3) / pb)
    elif ratio < 2:
        out["method"] = "difference"
        amp = math.sqrt(2 * pa) + math.sqrt(2 * pb)
        q2 = product(fb - fa)
        q3 = [product(2 * fa - fb), product(2 * fb - fa)]
        add(fb - fa, 2, q2, pa + pb)
        for f, pw in zip((2 * fa - fb, 2 * fb - fa), q3):
            add(f, 3, pw, pa + pb)
        out["d2_pct"] = 100.0 * math.sqrt(2 * q2) / amp if q2 else 0.0
        out["d3_pct"] = 100.0 * sum(math.sqrt(2 * x) for x in q3 if x) / amp
        tot = (q2 or 0.0) + sum(x for x in q3 if x)
        out["imd_pct"] = 100.0 * math.sqrt(tot / (pa + pb))
        out["imd_db"] = _db(tot / (pa + pb))
    else:
        out["method"] = "power"
        tot = 0.0
        for f, order in ((fb - fa, 2), (fb + fa, 2), (abs(2 * fa - fb), 3), (2 * fa + fb, 3), (2 * fb - fa, 3),
                         (2 * fb + fa, 3)):
            pw = product(f)
            add(f, order, pw, pa + pb)
            tot += pw or 0.0
        out["d2_pct"] = out["d3_pct"] = None
        out["imd_pct"] = 100.0 * math.sqrt(tot / (pa + pb))
        out["imd_db"] = _db(tot / (pa + pb))
    return out


def dim(p, fs, nfft, enbw_bins, lobe, f_lo=20.0, f_hi=20000.0):
    """Dynamic intermodulation (DIM 30 / DIM 100): 3.15 kHz square wave plus 15 kHz sine (4:1). Detects the square
    fundamental (~3150 Hz) with its 3rd/5th harmonics and the 15 kHz sine, reads the nine products from 0.75 to
    13.35 kHz (5 fq - fs .. 9 fq - fs and fs - 4 fq .. fs - fq), and returns their root-sum-square over the 15 kHz sine."""
    p = np.asarray(p, dtype=np.float64)
    df = fs / nfft
    k_lo = max(int(lobe) + 1, int(math.ceil(f_lo / df)))  # above DC's main lobe (measure.cpp, band_limits)
    k_hi = min(len(p) - 1, int(math.floor(min(f_hi, fs / 2) / df)))
    h = int(lobe)
    f_top = min(f_hi, 0.5 * fs)
    if k_hi - k_lo < 6 * h + 6 or f_lo > 3150.0 - h * df or f_top < 15000.0 + h * df or (2 * h + 1) * df >= 750.0:
        return None
    band = p[k_lo:k_hi + 1]
    p_band_max = float(band.max())
    if p_band_max <= 0:
        return None
    med = float(np.median(band))

    def peak_in(fa, fb):
        ka = max(k_lo, int(math.floor(fa / df)))
        kb = min(k_hi, int(math.ceil(fb / df)))
        return None if ka > kb else ka + int(np.argmax(p[ka:kb + 1]))

    kq, ks = peak_in(3050.0, 3250.0), peak_in(14700.0, 15300.0)
    if kq is None or ks is None or abs(ks - kq) <= 2 * h:
        return None
    if med > 0 and (p[kq] < 100.0 * med or p[ks] < 100.0 * med):
        return None
    pq = _lobe_power(p, kq, h, k_lo, k_hi, enbw_bins)
    ps = _lobe_power(p, ks, h, k_lo, k_hi, enbw_bins)
    if not pq or not ps:
        return None

    def centre(k):
        seg = p[k - h:k + h + 1]
        s = float(seg.sum())
        return float(np.sum(np.arange(k - h, k + h + 1) * seg) / s * df) if s > 0 else k * df

    fq, fs_tone = centre(kq), centre(ks)
    if abs(fq - 3150.0) > max(30.0, 2.0 * df) or abs(fs_tone - 15000.0) > max(80.0, 2.0 * df):
        return None
    if p[kq] < 0.25 * p_band_max:
        return None
    s_rel = _db(ps / pq)
    if s_rel is None or not (-28.0 <= s_rel <= 3.0):
        return None
    k3 = int(round(3.0 * fq / df))
    p3 = _lobe_power(p, k3, h, k_lo, k_hi, enbw_bins)
    if not p3 or (med > 0 and p[k3] < 100.0 * med):
        return None
    h3_rel = _db(p3 / pq)
    if h3_rel is None or not (-22.0 <= h3_rel <= -3.0):
        return None
    if 5.0 * fq <= f_top - h * df:
        k5 = int(round(5.0 * fq / df))
        if abs(k5 - ks) <= 2 * h:
            return None
        p5 = _lobe_power(p, k5, h, k_lo, k_hi, enbw_bins)
        if not p5 or (med > 0 and p[k5] < 100.0 * med):
            return None
        h5_rel = _db(p5 / pq)
        if h5_rel is None or not (-28.0 <= h5_rel <= -6.0):
            return None

    block = {kq, int(round(2.0 * fq / df)), k3, int(round(4.0 * fq / df)), int(round(5.0 * fq / df)), ks}

    def product(f):
        k = int(round(f / df))
        if any(abs(k - kb) <= 2 * h for kb in block):
            return None
        return _lobe_power(p, k, h, k_lo, k_hi, enbw_bins)

    specs = (
        (5.0 * fq - fs_tone, 2), (fs_tone - 4.0 * fq, 3), (6.0 * fq - fs_tone, 3),
        (fs_tone - 3.0 * fq, 2), (7.0 * fq - fs_tone, 2), (fs_tone - 2.0 * fq, 3),
        (8.0 * fq - fs_tone, 3), (fs_tone - fq, 2), (9.0 * fq - fs_tone, 2),
    )
    products, tot2, tot3 = [], 0.0, 0.0
    for f, order in specs:
        pw = product(f)
        products.append({"freq_hz": f, "order": order, "dbc": _db(pw / ps) if pw else None})
        if pw:
            if order == 2:
                tot2 += pw
            else:
                tot3 += pw
    tot = tot2 + tot3
    return {
        "fq_hz": fq, "fs_hz": fs_tone,
        "level_q_dbfs": _db(2.0 * pq), "level_s_dbfs": _db(2.0 * ps),
        "products": products,
        "d2_pct": 100.0 * math.sqrt(tot2 / ps),
        "d3_pct": 100.0 * math.sqrt(tot3 / ps),
        "dim_pct": 100.0 * math.sqrt(tot / ps),
        "dim_db": _db(tot / ps),
    }


def multitone_tdn(p, fs, nfft, enbw_bins, lobe, f_lo=20.0, f_hi=20000.0, within_db=12.0, min_tones=3, max_tones=64):
    """Total distortion + noise (TD+N) of a multitone signal in the band f_lo .. f_hi, or None when fewer than
    `min_tones` strong tones are present.

    Finds all tones within `within_db` of the strongest tone (and at least 20 dB above the band's median bin power
    so broadband noise is not mistaken for tones), sums their main-lobe powers P_tones, and reports
    TD+N = sqrt((P_band - P_tones) / P_tones) in % and dB."""
    p = np.asarray(p, dtype=np.float64)
    df = fs / nfft
    k_lo = max(int(lobe) + 1, int(math.ceil(f_lo / df)))  # above DC's main lobe (measure.cpp, band_limits)
    k_hi = min(len(p) - 1, int(math.floor(min(f_hi, fs / 2) / df)))
    h = int(lobe)
    if k_hi - k_lo < 6 * h + 6:
        return None
    band = p[k_lo:k_hi + 1]
    med = float(np.median(band))
    masked = band.copy()
    tones = []
    p_max = None
    for _ in range(max_tones):
        i = int(np.argmax(masked))
        peak_val = float(masked[i])
        if peak_val <= 0 or (med > 0 and peak_val < 100.0 * med):
            break
        k = k_lo + i
        pk = _lobe_power(p, k, h, k_lo, k_hi, enbw_bins)
        masked[max(0, i - 2 * h):i + 2 * h + 1] = 0.0
        if not pk:
            continue
        if p_max is None:
            p_max = pk
        elif 10.0 * math.log10(pk / p_max) < -within_db:
            break
        tones.append((k, pk))
    if len(tones) < min_tones:
        return None
    p_tones = sum(pk for _, pk in tones)
    p_band = float(band.sum()) / enbw_bins
    p_tdn = max(0.0, p_band - p_tones)
    return {
        "tones": len(tones),
        "total_dbfs": _db(2.0 * p_tones),
        "tdn_pct": 100.0 * math.sqrt(p_tdn / p_tones) if p_tdn > 0 else 0.0,
        "tdn_db": _db(p_tdn / p_tones) if p_tdn > 0 else None,
    }


def crosstalk(p_channels, fs, nfft, enbw_bins, lobe, f_lo=20.0, f_hi=20000.0, min_separation_db=20.0):
    """Inter-channel crosstalk from the loudest driven channel to each quieter channel at the driven tone's
    frequency. Returns a list (one entry per channel) of {'from_channel', 'freq_hz', 'db'} or None."""
    p_ch = np.asarray(p_channels, dtype=np.float64)
    n_ch = p_ch.shape[0]
    out = [None] * n_ch
    if n_ch < 2:
        return out
    df = fs / nfft
    k_lo = max(int(lobe) + 1, int(math.ceil(f_lo / df)))  # above DC's main lobe (measure.cpp, band_limits)
    k_hi = min(p_ch.shape[1] - 1, int(math.floor(min(f_hi, fs / 2) / df)))
    h = int(lobe)
    if k_hi - k_lo < 2 * h + 2:
        return out
    best_ch, best_k, best_p = -1, -1, 0.0
    for c in range(n_ch):
        band = p_ch[c, k_lo:k_hi + 1]
        k = k_lo + int(np.argmax(band))
        pk = _lobe_power(p_ch[c], k, h, k_lo, k_hi, enbw_bins)
        if pk and pk > best_p:
            best_ch, best_k, best_p = c, k, pk
    if best_ch < 0 or best_p <= 0:
        return out
    seg = p_ch[best_ch, best_k - h:best_k + h + 1]
    f_src = float(np.sum(np.arange(best_k - h, best_k + h + 1) * seg) / seg.sum() * df)
    for c in range(n_ch):
        if c == best_ch:
            continue
        p_leak = _lobe_power(p_ch[c], best_k, h, k_lo, k_hi, enbw_bins)
        if p_leak is None:
            continue
        ratio_db = _db(p_leak / best_p) if p_leak > 0 else None
        if ratio_db is not None and ratio_db <= -min_separation_db:
            out[c] = {"from_channel": best_ch, "freq_hz": f_src, "db": ratio_db}
    return out


def peak_frequency(y, fs):
    """Frequency of the largest line of y, from a Hann-windowed FFT zero-padded four times, with a parabola through
    the logarithms of the three highest bins; lines below two periods per record are ignored. None if y is too short
    or holds no line."""
    y = np.asarray(y, dtype=np.float64)
    n = len(y)
    if n < 16:
        return None
    nfft = 4 * (1 << int(math.ceil(math.log2(n))))
    spec = np.abs(np.fft.rfft((y - y.mean()) * np.hanning(n), nfft))
    k_min = int(math.ceil(2.0 * nfft / n))  # two periods in the record
    if k_min + 2 >= len(spec):
        return None
    k = k_min + int(np.argmax(spec[k_min:-1]))
    if spec[k] <= 0:
        return None
    a, b, c = (math.log(max(v, 1e-300)) for v in spec[k - 1:k + 2])
    den = a - 2 * b + c
    off = 0.5 * (a - c) / den if den != 0 else 0.0
    return (k + off) * fs / nfft


def _crossings(y, fs):
    """Frequency from the rising crossings of the mean with a hysteresis of a tenth of the half peak-to-peak value,
    each crossing located between frames by linear interpolation: (crossings - 1) periods over the time from the
    first crossing to the last. None with fewer than two crossings."""
    y = np.asarray(y, dtype=np.float64)
    if len(y) < 3:
        return None
    m = float(y.mean())
    h = 0.1 * 0.5 * float(y.max() - y.min())
    if h <= 0:
        return None
    # A rising crossing between frames i - 1 and i counts if the signal was below m - h at some frame since the
    # previous crossing (counted or not), or since the start for the first one: the hysteresis, without a loop.
    cand = np.nonzero((y[:-1] < m) & (y[1:] >= m))[0] + 1
    if len(cand) < 2:
        return None
    idx = np.arange(len(y))
    last_lo = np.maximum.accumulate(np.where(y < m - h, idx, -1))
    prev = np.concatenate(([0], cand[:-1]))
    cand = cand[last_lo[cand - 1] >= prev]
    if len(cand) < 2:
        return None
    a, b = y[cand - 1], y[cand]
    d = b - a
    times = cand - 1 + np.where(d != 0, (m - a) / np.where(d != 0, d, 1.0), 1.0)
    return (len(times) - 1) * fs / (times[-1] - times[0])


def crossing_frequency(y, fs, f_hint=None):
    """Frequency of a line of the trace from its rising crossings (_crossings, whose hysteresis rule is kept as it
    is), after the components slower than that line are removed. The line is f_hint when given (the gateway passes
    the averaged spectrum's fundamental), otherwise the trace's own largest line (peak_frequency); a moving average
    over one period of it, round(fs / f0) frames, is subtracted. The moving average passes everything well below f0
    and nothing at f0 and its harmonics, so a slow disturbance no longer moves the crossings: a 1 kHz tone at
    -43 dBFS beside room noise below 60 Hz gained or lost a cycle per 60 ms trace without it. Falls back to f0 when
    fewer than two crossings remain, and returns None when the trace holds fewer than two periods of any line."""
    y = np.asarray(y, dtype=np.float64)
    f0 = f_hint if f_hint and f_hint > 0 and len(y) * f_hint / fs >= 2 else peak_frequency(y, fs)
    if f0 is None or f0 <= 0:
        return _crossings(y, fs)
    L = int(round(fs / f0))
    if 2 <= L < len(y) // 2:
        ma = np.convolve(y, np.ones(L) / L, mode="valid")  # mean of frames i .. i + L - 1
        z = y[L // 2:L // 2 + len(ma)] - ma  # centred, so that the subtraction adds no delay
    else:
        z = y
    f = _crossings(z, fs)
    return f if f is not None else f0


def waveform(x, fs, f_hints=None):
    """Per channel of x (frames x channels): mean, rms, ac_rms (the rms after removing the mean), max, min, pp, crest
    (largest magnitude over rms), rms_dbfs and freq_hz (None if the trace holds fewer than two periods). f_hints, if
    given, holds per channel the frequency of the line whose crossings freq_hz follows (crossing_frequency)."""
    x = np.asarray(x, dtype=np.float64)
    out = []
    for c in range(x.shape[1]):
        hint = f_hints[c] if f_hints is not None and c < len(f_hints) else None
        y = x[:, c]
        mean = float(y.mean())
        rms = float(np.sqrt(np.mean(y * y)))
        ac = float(np.sqrt(max(rms * rms - mean * mean, 0.0)))
        mx, mn = float(y.max()), float(y.min())
        peak = max(abs(mx), abs(mn))
        out.append({"mean": mean, "rms": rms, "ac_rms": ac, "max": mx, "min": mn, "pp": mx - mn,
                    "crest": peak / rms if rms > 0 else None,
                    "rms_dbfs": 20.0 * math.log10(rms * math.sqrt(2.0)) if rms > 0 else None,
                    "freq_hz": crossing_frequency(y, fs, hint)})
    return out


def spectrum(p, fs, nfft, enbw_bins, lobe, f_lo=20.0, f_hi=20000.0, harmonics=9):
    """Measurements of one channel's power spectrum p (bins 0 .. nfft/2) in the band f_lo .. f_hi (limited to fs/2):

    - the fundamental: the largest line in the band, its frequency (power-weighted centre of its main lobe) and its
      level in dBFS;
    - harmonics 2 .. harmonics + 1 that lie in the band, each as the power in a main lobe around n f1, in dB relative
      to the fundamental (dBc);
    - THD = sqrt(sum of harmonic powers / P1), in % and dB;
    - THD+N = sqrt((band power - P1) / P1), in % and dB, and SINAD = -THD+N in dB;
    - SNR = P1 / noise power, the noise being the mean power of the band's bins outside the fundamental's and the
      harmonics' lobes and a guard of one more lobe half width on each side, times the band's bins (the window's
      leakage just outside a strong line is not noise; SciPy's flat top's far sidelobes can still lie above a low
      noise floor, so a window with continuous ends, HFT144D or the 7-term Blackman-Harris, suits noise, SNR and
      THD+N next to a strong tone);
    - ENOB = (SINAD_FS - 1.76) / 6.02, with SINAD_FS the ratio of a full-scale sine's power (0.5) to the band power
      outside the fundamental: the effective resolution referred to full scale (equal to the usual ENOB for a
      full-scale tone);
    - the noise as an rms level in the band (dBFS) and as a mean one-sided density in dBFS/sqrt(Hz), dB relative to
      a full-scale sine's power (0.5 FS^2) in 1 Hz (framework_plan.md, Section 60);
    - the same noise A-weighted (every bin's power times the A-weighting's power gain), and the SNR against it with
      the fundamental weighted too;
    - the dynamic range of AES17, measured with a tone at -60 dBFS: 10 log10(0.5 / (band power - P1)), which is
      THD+N in dB plus 60 dB referred to full scale, unweighted and A-weighted; None unless the fundamental lies
      within 1 dB of -60 dBFS;
    - the intermodulation of the two largest tones (intermod), None with a single tone.

    None if the band holds too few bins."""
    p = np.asarray(p, dtype=np.float64)
    df = fs / nfft
    k_lo = max(int(lobe) + 1, int(math.ceil(f_lo / df)))  # above DC's main lobe (measure.cpp, band_limits)
    k_hi = min(len(p) - 1, int(math.floor(min(f_hi, fs / 2) / df)))
    h = int(lobe)
    if k_hi - k_lo < 2 * h + 2:
        return None
    band = p[k_lo:k_hi + 1]
    k1 = k_lo + int(np.argmax(band))
    used = np.zeros(len(p), dtype=bool)
    guarded = np.zeros(len(p), dtype=bool)  # lobes and guards, left out of the noise
    guarded[max(0, k1 - 2 * h):k1 + 2 * h + 1] = True
    a, b = max(0, k1 - h), min(len(p), k1 + h + 1)
    lobe1 = p[a:b]
    s1 = float(lobe1.sum())
    if s1 <= 0:
        return None
    p1 = s1 / enbw_bins
    f1 = float(np.sum(np.arange(a, b) * lobe1) / s1 * df)
    used[a:b] = True
    hs = []
    p_h = 0.0
    for n in range(2, harmonics + 2):
        fn = n * f1
        if fn > min(f_hi, fs / 2):
            break
        k = int(round(fn / df))
        a, b = max(k_lo, k - h), min(k_hi + 1, k + h + 1)
        if a >= b or used[a:b].any():  # outside the band, or its lobe overlaps one already counted
            continue
        pn = float(p[a:b].sum()) / enbw_bins
        used[a:b] = True
        guarded[max(0, k - 2 * h):k + 2 * h + 1] = True
        p_h += pn
        hs.append({"n": n, "freq_hz": fn, "dbc": _db(pn / p1)})
    p_band = float(band.sum()) / enbw_bins
    free = ~guarded[k_lo:k_hi + 1]
    n_free = int(free.sum())
    p_noise = float(band[free].sum()) / enbw_bins * (len(band) / n_free) if n_free else 0.0
    p_rest = p_band - p1  # harmonics and noise outside the fundamental's lobe
    bw = (k_hi - k_lo + 1) * df
    sinad_fs = _db(0.5 / p_rest) if p_rest > 0 else None
    # A-weighted: every bin's power times the weighting's power gain at its frequency.
    wa = a_weighting_power(np.arange(len(p)) * df)
    pw = p * wa
    band_a = pw[k_lo:k_hi + 1]
    k1a, k1b = max(0, k1 - h), min(len(p), k1 + h + 1)
    p_rest_a = (float(band_a.sum()) - float(pw[k1a:k1b].sum())) / enbw_bins
    # The lobes and guards left out of the noise lie where the weighting is high (1 to 10 kHz for a 1 kHz tone), so
    # the weighted noise is scaled up by the weighting's share of the band, not by the count of bins: exact for a
    # white floor, where scaling by the count read 0.12 dB low.
    wa_band = wa[k_lo:k_hi + 1]
    w_free = float(wa_band[free].sum())
    p_noise_a = float(band_a[free].sum()) / enbw_bins * (float(wa_band.sum()) / w_free) if w_free > 0 else 0.0
    level = _db(2.0 * p1)
    near_60 = level is not None and -61.0 <= level <= -59.0  # AES17: a tone at -60 dBFS
    dyn = {"dynamic_range_db": sinad_fs if near_60 else None,
           "dynamic_range_a_db": _db(0.5 / p_rest_a) if near_60 and p_rest_a > 0 else None}
    dm = dim(p, fs, nfft, enbw_bins, lobe, f_lo, f_hi)
    return {
        "f1_hz": f1, "level_dbfs": _db(2.0 * p1), "harmonics": hs,
        "thd_pct": 100.0 * math.sqrt(p_h / p1), "thd_db": _db(p_h / p1),
        "thdn_pct": 100.0 * math.sqrt(p_rest / p1) if p_rest > 0 else None,
        "thdn_db": _db(p_rest / p1) if p_rest > 0 else None,
        "sinad_db": _db(p1 / p_rest) if p_rest > 0 else None,
        "snr_db": _db(p1 / p_noise) if p_noise > 0 else None,
        "enob": (sinad_fs - 1.76) / 6.02 if sinad_fs is not None else None,
        "noise_dbfs": _db(2.0 * p_noise) if p_noise > 0 else None,
        "noise_density_db": _db(p_noise / bw) + _db(2.0) if p_noise > 0 else None,
        "noise_a_dbfs": _db(2.0 * p_noise_a) if p_noise_a > 0 else None,
        "snr_a_db": _db(p1 * float(a_weighting_power(f1)) / p_noise_a) if p_noise_a > 0 else None,
        **dyn,
        "intermod": None if dm is not None else intermod(p, fs, nfft, enbw_bins, lobe, f_lo, f_hi),
        "multitone": multitone_tdn(p, fs, nfft, enbw_bins, lobe, f_lo, f_hi),
        "dim": dm,
        "band_hz": [k_lo * df, k_hi * df],
    }
