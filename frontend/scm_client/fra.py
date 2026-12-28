"""The saved impulse response and the frequency response of a selected time gate."""
import math
import struct

import numpy as np


IMPULSE_INFO = struct.Struct("<QdddddqqIIiI")


class ImpulseResponse:
    def __init__(self, result):
        (self.run, self.level_dbfs, self.low_hz, self.high_hz, self.sweep_s, self.tail_s,
         self.first, self.peak, self.output, self.response, self.reference, self.excitation) = IMPULSE_INFO.unpack_from(result.raw, 152)
        self.rate = int(result.sample_rate)
        self.samples = result.values[0]
        self.end = self.first + self.samples.size

    def message(self):
        return {"type": "fra_impulse", "run": self.run, "level_dbfs": self.level_dbfs, "low_hz": self.low_hz,
                "high_hz": self.high_hz, "sweep_s": self.sweep_s, "tail_s": self.tail_s,
                "first_frame": self.first, "end_frame": self.end, "peak_frame": self.peak,
                "sample_rate": self.rate, "output": self.output, "response": self.response,
                "reference": self.reference, "excitation": self.excitation}

    def gate(self, start_ms, end_ms, taper_ms, at_peak):
        scale = self.rate / 1000
        if not all(math.isfinite(x) for x in (start_ms, end_ms, taper_ms)):
            raise ValueError("Enter finite gate times.")
        if not self.first / scale - 0.5 / scale <= start_ms < end_ms <= self.end / scale + 0.5 / scale:
            raise ValueError("Put the start and end of the gate inside the recorded impulse.")
        start = max(self.first, round(start_ms * scale))
        end = min(self.end, round(end_ms * scale))
        n = end - start
        if n < 16 or not 0 <= taper_ms <= (n / 2) / scale:
            raise ValueError("The gate needs at least 16 samples and room for both tapers.")
        taper = min(round(taper_ms * scale), n // 2)
        x = self.samples[start - self.first:end - self.first].astype(np.float64)
        if taper:
            weights = 0.5 - 0.5 * np.cos(np.pi * (np.arange(taper) + 0.5) / taper)
            x[:taper] *= weights
            x[-taper:] *= weights[::-1]
        nfft = 1 << (max(2 * n, self.rate // 2) - 1).bit_length()
        df = self.rate / nfft
        lo, hi = math.ceil(self.low_hz / df), math.floor(self.high_hz / df)
        f = df * np.arange(lo, hi + 1)
        # Unwrap the full FFT grid near the impulse, then add the reference delay analytically.
        # This avoids losing phase turns when reducing the display to logarithmically spaced points.
        centre = self.peak if start <= self.peak < end else start + n // 2
        h = np.fft.rfft(x, nfft)[lo:hi + 1] * np.exp(-2j * np.pi * f * (start - centre) / self.rate)
        magnitude = np.abs(h)
        delay_phase = -360.0 * f * (centre - (self.peak if at_peak else 0)) / self.rate
        phase = np.angle(h * np.exp(1j * np.deg2rad(delay_phase)), deg=True)
        unwrapped = np.full(f.shape, np.nan)
        valid = np.flatnonzero(magnitude > 32 * np.finfo(float).eps * magnitude.max())
        for segment in np.split(valid, np.flatnonzero(np.diff(valid) > 1) + 1):
            if segment.size:
                p = np.rad2deg(np.unwrap(np.angle(h[segment]))) + delay_phase[segment]
                branch = 360.0 * np.rint((p[0] - phase[segment[0]]) / 360.0)
                unwrapped[segment] = p - branch
        phase[~np.isfinite(unwrapped)] = np.nan
        bins = np.unique(np.rint(np.geomspace(lo, hi, 1800)).astype(int)) - lo
        mag = 20.0 * np.log10(np.maximum(magnitude[bins], 1e-15))
        def phase_row(values):
            return [float(v) if np.isfinite(v) else None for v in values[bins]]

        return {**self.message(), "type": "fra_gate", "method": "impulse", "start_ms": start / scale,
                "end_ms": end / scale, "taper_ms": taper / scale, "at_peak": at_peak,
                "gate_resolution_hz": self.rate / n, "rows": [f[bins].tolist(), mag.tolist(), phase_row(phase)],
                "unwrapped_phase_deg": phase_row(unwrapped)}

    def wav(self):
        data = self.samples.tobytes()
        # 18 bytes: a non-PCM format (3, IEEE float) carries cbSize, 0 here (the gateway's fra_calc.cpp gives sources)
        fmt = struct.pack("<4sIHHIIHHH", b"fmt ", 18, 3, 1, self.rate, 4 * self.rate, 4, 32, 0)
        fact = struct.pack("<4sII", b"fact", 4, self.samples.size)
        zero = -self.first
        # The reference origin is stored as a cue, even when a player starts at the first saved sample.
        cue = struct.pack("<4sIIII4sIII", b"cue ", 28, 1, 1, zero, b"data", 0, 0, zero)
        chunks = fmt + fact + cue + struct.pack("<4sI", b"data", len(data))
        return struct.pack("<4sI4s", b"RIFF", 4 + len(chunks) + len(data), b"WAVE") + chunks + data


def smooth_fractional_octave(freqs, mag_db, bands_per_octave):
    """Constant-Q fractional-octave power smoothing of a frequency response (magnitude in dB).

    Uses a raised-cosine (Hann) window of width 1 / bands_per_octave in log2-frequency, weighted by local
    log-frequency spacing so non-uniformly spaced points (such as linear FFT bins) remain unbiased.
    """
    f = np.asarray(freqs, dtype=np.float64)
    db = np.asarray(mag_db, dtype=np.float64)
    out = db.copy()
    b = float(bands_per_octave)
    if b <= 0 or f.size < 2:
        return out
    valid = np.isfinite(f) & (f > 0) & np.isfinite(db)
    idx = np.flatnonzero(valid)
    if idx.size < 2:
        return out
    u = np.log2(f[idx])
    p = np.power(10.0, db[idx] / 10.0)
    # Local log-frequency spacing per point (trapezoidal quadrature weights).
    du = np.empty_like(u)
    du[0] = u[1] - u[0]
    du[-1] = u[-1] - u[-2]
    if u.size > 2:
        du[1:-1] = 0.5 * (u[2:] - u[:-2])
    du = np.maximum(du, 1e-12)
    half = 0.5 / b
    lo = 0
    hi = 0
    n = u.size
    smoothed = np.empty_like(p)
    for i in range(n):
        ui = u[i]
        while lo < n and u[lo] < ui - half:
            lo += 1
        while hi < n and u[hi] <= ui + half:
            hi += 1
        seg_u = u[lo:hi]
        w = 0.5 * (1.0 + np.cos(np.pi * (seg_u - ui) / half)) * du[lo:hi]
        wsum = float(w.sum())
        if wsum > 0:
            smoothed[i] = float(np.dot(w, p[lo:hi])) / wsum
        else:
            smoothed[i] = p[i]
    out[idx] = 10.0 * np.log10(np.maximum(smoothed, 1e-30))
    return out
