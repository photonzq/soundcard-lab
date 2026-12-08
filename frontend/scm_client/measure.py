"""Basic measurements of a waveform and of a spectrum (notes/framework/interfaces.md, Section 15).

Waveform measurements work on the raw frames of a trace (full scale = 1). Spectrum measurements work on the one-sided
power spectrum P_k of one channel in FS^2 per bin (a sine of peak amplitude A centred on a bin reads A^2/2), with the
window's equivalent noise bandwidth B in bins: the power of a tone is the sum of P_k over its main lobe divided by B,
and the power of noise in a band is the sum of P_k over the band divided by B. Levels in dBFS refer to a full-scale
sine, so a power P reads 10 log10(2 P) and an rms value s reads 20 log10(s sqrt(2)) (AES17)."""
import math

import numpy as np

# Main-lobe half width in bins of the windows, by the engine's window code (a K-term cosine sum has its first zero at
# K bins): rectangular, Hann, Blackman-Harris (4 terms), flat top (5 terms), Blackman-Harris (7 terms).
LOBE_BY_CODE = {0: 1, 1: 2, 2: 4, 3: 5, 4: 7}


def _db(x):
    return 10.0 * math.log10(x) if x > 0 else None


def crossing_frequency(y, fs):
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


def waveform(x, fs):
    """Per channel of x (frames x channels): mean, rms, ac_rms (the rms after removing the mean), max, min, pp, crest
    (largest magnitude over rms), rms_dbfs and freq_hz (None if the trace holds fewer than two periods)."""
    x = np.asarray(x, dtype=np.float64)
    out = []
    for c in range(x.shape[1]):
        y = x[:, c]
        mean = float(y.mean())
        rms = float(np.sqrt(np.mean(y * y)))
        ac = float(np.sqrt(max(rms * rms - mean * mean, 0.0)))
        mx, mn = float(y.max()), float(y.min())
        peak = max(abs(mx), abs(mn))
        out.append({"mean": mean, "rms": rms, "ac_rms": ac, "max": mx, "min": mn, "pp": mx - mn,
                    "crest": peak / rms if rms > 0 else None,
                    "rms_dbfs": 20.0 * math.log10(rms * math.sqrt(2.0)) if rms > 0 else None,
                    "freq_hz": crossing_frequency(y, fs)})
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
      leakage just outside a strong line is not noise; the flat-top window's far sidelobes can still lie above a low
      noise floor, so the 7-term Blackman-Harris window suits noise, SNR and THD+N next to a strong tone);
    - ENOB = (SINAD_FS - 1.76) / 6.02, with SINAD_FS the ratio of a full-scale sine's power (0.5) to the band power
      outside the fundamental: the effective resolution referred to full scale (equal to the usual ENOB for a
      full-scale tone);
    - the noise as an rms level in the band (dBFS) and as a mean one-sided density (dB relative to FS^2/Hz).

    None if the band holds too few bins."""
    p = np.asarray(p, dtype=np.float64)
    df = fs / nfft
    k_lo = max(1, int(math.ceil(f_lo / df)))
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
    return {
        "f1_hz": f1, "level_dbfs": _db(2.0 * p1), "harmonics": hs,
        "thd_pct": 100.0 * math.sqrt(p_h / p1), "thd_db": _db(p_h / p1),
        "thdn_pct": 100.0 * math.sqrt(p_rest / p1) if p_rest > 0 else None,
        "thdn_db": _db(p_rest / p1) if p_rest > 0 else None,
        "sinad_db": _db(p1 / p_rest) if p_rest > 0 else None,
        "snr_db": _db(p1 / p_noise) if p_noise > 0 else None,
        "enob": (sinad_fs - 1.76) / 6.02 if sinad_fs is not None else None,
        "noise_dbfs": _db(2.0 * p_noise) if p_noise > 0 else None,
        "noise_density_db": _db(p_noise / bw) if p_noise > 0 else None,
        "band_hz": [k_lo * df, k_hi * df],
    }
