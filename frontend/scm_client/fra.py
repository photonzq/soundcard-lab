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
        nfft = 1 << (max(n, self.rate // 2) - 1).bit_length()
        df = self.rate / nfft
        lo, hi = math.ceil(self.low_hz / df), math.floor(self.high_hz / df)
        bins = np.unique(np.rint(np.geomspace(lo, hi, 1800)).astype(int))
        f = df * bins
        # An FFT of the selected samples uses the first gate frame as time zero. Restore the chosen origin.
        offset = start - (self.peak if at_peak else 0)
        h = np.fft.rfft(x, nfft)[bins] * np.exp(-2j * np.pi * f * offset / self.rate)
        mag = 20.0 * np.log10(np.maximum(np.abs(h), 1e-15))
        phase = np.angle(h, deg=True)
        return {**self.message(), "type": "fra_gate", "method": "impulse", "start_ms": start / scale,
                "end_ms": end / scale, "taper_ms": taper / scale, "at_peak": at_peak,
                "gate_resolution_hz": self.rate / n, "rows": [f.tolist(), mag.tolist(), phase.tolist()]}

    def wav(self):
        data = self.samples.tobytes()
        fmt = struct.pack("<4sIHHIIHH", b"fmt ", 16, 3, 1, self.rate, 4 * self.rate, 4, 32)
        fact = struct.pack("<4sII", b"fact", 4, self.samples.size)
        zero = -self.first
        # The reference origin is stored as a cue, even when a player starts at the first saved sample.
        cue = struct.pack("<4sIIII4sIII", b"cue ", 28, 1, 1, zero, b"data", 0, 0, zero)
        chunks = fmt + fact + cue + struct.pack("<4sI", b"data", len(data))
        return struct.pack("<4sI4s", b"RIFF", 4 + len(chunks) + len(data), b"WAVE") + chunks + data
