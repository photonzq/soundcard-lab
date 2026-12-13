"""The offset Delta between the output and input indices, n_in = n_out + Delta (framework_plan.md, Eq. 14 and Sections
24.3 to 24.5; interfaces.md, Section 8): a coarse value from the block records of the two rings, and the fine value
from the cross-correlation of the output frames of a noise burst with the input frames. The fractional estimate uses
the cross-spectrum phase slope with a parabolic fallback. The method follows the loopback probe
(engine/diagnostics/loopback_probe.cpp,
coarse_offset and fine_offset, with engine/src/xcorr.cpp, estimate_delay_curve), here in NumPy for the gateway."""
import numpy as np

from . import atomics
from . import layout as L
from .reader import copy_range


def recent_records(s, n=64):
    """The newest block records of a stream mapping that cannot have been overwritten, newest first (structured
    array of layout.BLOCK_RECORD)."""
    cap = s.block_capacity
    c1 = s.block_count()
    limit = min(c1, cap - 1, n)
    if limit <= 0:
        return s.blocks[:0].copy()
    idx = (c1 - 1 - np.arange(limit, dtype=np.int64)) & (cap - 1)
    recs = s.blocks[idx].copy()
    atomics.fence()
    c2 = s.block_count()
    oldest = c2 + 1 - cap if c2 + 1 > cap else 0
    keep = max(0, min(limit, c1 - oldest))  # recs[j] has sequence number c1 - 1 - j
    return recs[:keep]


def coarse_offset(out_stream, in_stream, rate):
    """Delta from time stamps: an output record says which output index plays at its time (its play position, the
    output ring's index following the device's time line), an input record which input index was recorded at its.
    None if either ring has no usable record."""
    ro = [r for r in recent_records(out_stream)
          if int(r["qpc_100ns"]) != 0 and int(r["frames"]) > 0 and not int(r["flags"]) & (L.BLK_GAP | L.BLK_TIMESTAMP_ERROR)]
    ri = [r for r in recent_records(in_stream)
          if int(r["qpc_100ns"]) != 0 and int(r["frames"]) > 0 and not int(r["flags"]) & (L.BLK_GAP | L.BLK_TIMESTAMP_ERROR)]
    if not ro or not ri:
        return None
    # Project both streams to the same timestamp before taking medians.
    epoch = int(ro[0]["qpc_100ns"])

    def position(records, field):
        return np.median([int(r[field]) + (epoch - int(r["qpc_100ns"])) * 1e-7 * rate for r in records])

    return float(position(ri, "first_index") - position(ro, "device_position"))


def output_queue(out_stream, rate):
    """The median output queue in seconds over the newest block records: output index minus play position at each
    write (the T_q of framework_plan.md, Eq. 41), or None without records."""
    q = [int(r["first_index"]) - int(r["device_position"]) for r in recent_records(out_stream)
         if int(r["qpc_100ns"]) != 0 and int(r["frames"]) > 0 and not int(r["flags"]) & (L.BLK_GAP | L.BLK_TIMESTAMP_ERROR)]
    return float(np.median(q)) / rate if q else None


def loop_estimate(t_q, t_x, polls=0.004, margin_deg=45.0):
    """Eq. (41) without the filter's delay, T_q + T_x + T_c + T_p with the two poll intervals (2 ms each by default),
    and Eq. (42), the crossover of an integrating loop with that delay for a phase margin: (loop s, crossover Hz)."""
    t = t_q + t_x + polls
    return t, (90.0 - margin_deg) / (360.0 * t)


def correlate(x, y, min_lag, max_lag, guard):
    """Cross-correlation r[l] = sum_m x[m] y[m + l] over the lags min_lag .. max_lag (FFT, no circular wrap). Returns a
    dict: lag (frames; the fraction of a frame from the slope of the cross-spectrum's phase once the integer lag is
    removed, which a parabola through the correlation's peak would bias by up to about a tenth of a frame for
    broadband noise; the parabola is the fallback), peak, quality
    (|peak| over sqrt(sum x^2 sum y^2), y over the frames that line up with x: 1 for a scaled, delayed copy), and
    ratio (|peak| over the largest |r| more than `guard` lags away from it), or None if no lag can be searched."""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    nx, ny = len(x), len(y)
    if nx == 0 or ny == 0:
        return None
    n = 1
    while n < nx + ny:
        n <<= 1
    S = np.conj(np.fft.rfft(x, n)) * np.fft.rfft(y, n)
    r = np.fft.irfft(S, n)
    lo, hi = max(min_lag, -(nx - 1)), min(max_lag, ny - 1)
    if lo > hi:
        return None
    lags = np.arange(lo, hi + 1)
    vals = r[lags % n]
    j = int(np.argmax(np.abs(vals)))
    best = int(lags[j])
    peak = float(vals[j])
    inverted = peak < 0.0
    frac = 0.0
    if 0 < j < len(vals) - 1:
        sgn = -1.0 if inverted else 1.0
        a, b, c = sgn * vals[j - 1], sgn * peak, sgn * vals[j + 1]
        den = a - 2.0 * b + c
        if den < 0.0:
            frac = 0.5 * (a - c) / den
    slope = phase_slope_fraction(S, best, n, inverted=inverted)
    if slope is not None:
        frac = slope
    m = np.arange(nx)
    jj = m + best
    ok = (jj >= 0) & (jj < ny)
    ey = float(np.sum(y[jj[ok]] ** 2))
    ex = float(np.sum(x ** 2))
    quality = abs(peak) / np.sqrt(ex * ey) if ex > 0 and ey > 0 else 0.0
    away = np.abs(lags - best) > guard
    if np.any(away):
        ja = int(np.argmax(np.where(away, np.abs(vals), -1.0)))
        second, second_lag = float(abs(vals[ja])), int(lags[ja])
    else:
        second, second_lag = 0.0, best
    ratio = (abs(peak) / second if second > 0 else float("inf")) if quality > 0 else 0.0
    return {"lag": best + frac, "peak": peak, "quality": float(quality), "ratio": float(ratio),
            "next_from_peak": second_lag - best, "at_edge": j == 0 or j == len(vals) - 1}


def phase_slope_fraction(S, lag, n, rel=0.1, *, inverted=False):
    """The fraction of a frame beyond the integer `lag` from the cross-spectrum S (rfft length n): with the integer lag
    and any polarity inversion removed, the phase is -2 pi k frac / n, which cannot wrap for |frac| <= 0.5. Fit a
    least-squares slope through the origin over bins whose magnitude is at least `rel` of the largest, weighted by
    magnitude. None if too few bins or
    the slope lies beyond half a frame."""
    k = np.arange(len(S))
    R = S * np.exp(2j * np.pi * k * lag / n)
    if inverted:
        R = -R  # remove the pi offset before taking the principal phase
    mag = np.abs(R)
    use = (k > 0) & (mag >= rel * mag.max())
    if not mag.max() > 0 or np.count_nonzero(use) < 8:
        return None
    phi = np.angle(R[use])
    w, kk = mag[use], k[use].astype(np.float64)
    slope = np.sum(w * kk * phi) / np.sum(w * kk * kk)  # radians per bin
    frac = -slope * n / (2 * np.pi)
    return float(frac) if abs(frac) <= 0.5 else None


def fine_offset(out_stream, in_stream, out_channel, in_channel, start, frames, coarse, window, guard):
    """Delta from the burst: output frames start .. start + frames (the burst's middle half is used) against input
    frames around where `coarse` puts them, searching coarse +- window. Returns the dict of `correlate` with `delta`
    (input index minus output index) added, None if the frames are not (or no longer) in both rings, or the dict with
    lag at the window's edge (the caller widens the window)."""
    a, n = start + frames // 4, frames // 2
    x = copy_range(out_stream, a, a + n)
    center = a + int(round(coarse))
    frm = max(0, center - window)
    last = center + window - frm
    if x is None or last < 1:
        return None
    y = copy_range(in_stream, frm, frm + n + last)
    if y is None:
        return None
    res = correlate(x[:, out_channel], y[:, in_channel], 0, last, guard)
    if res is None:
        return None
    res["delta"] = frm + res["lag"] - a
    return res
