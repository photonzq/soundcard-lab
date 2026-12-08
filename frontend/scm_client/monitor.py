"""The generator page's preview (notes/framework/interfaces.md, Section 8): an oscilloscope trace, an averaged spectrum
and a few measurements of the frames that the engine gives its output device.

The engine writes every block it renders into the output stream's ring after the sources are summed and held within
the level limit, and the same block then goes to the device (engine/src/output.cpp, output_render). Reading that ring
shows what the device is given, with the sum and the limit, rather than what the settings ask for. The ring is read
without the engine waiting (interfaces.md, Section 2), so a slow reader only misses frames; the scope and the spectrum
start again at a break, as for the input."""
import numpy as np

from . import measure
from .processing import Scope, Spectrum
from .reader import StreamReader

MEASURE_SECONDS = 0.5  # the waveform measurements use the newest half second of output


class OutputMonitor:
    def __init__(self, stream):
        """stream: the output stream's mapping (scm_client.engine.StreamMapping, or an object with the same members)."""
        self.stream = stream
        self.rate, self.channels = stream.rate, stream.channels
        self.reader = StreamReader(stream, stream.rate)  # at most one second per poll
        self.scope = Scope(self.rate, self.channels)
        self.spectrum = Spectrum(self.rate, self.channels)
        self.sent_scope = None
        self.sent_spec = None
        self.fresh = True  # frames arrived or the settings changed since the last trace

    def configure(self, cfg):
        """cfg: span (s), trigger ('auto': a rising edge through `level` on output `channel`, free-running after a
        third of a second without one; 'free': the newest span), channel, level (FS), nfft, window, average (0: the
        latest FFT frame; N > 0: exponential average with a time constant of N frames). Segments overlap by half."""
        self.scope.configure(span=cfg["span"], mode="free" if cfg["trigger"] == "free" else "auto",
                             level=cfg["level"], channel=cfg["channel"], slope="rising", position=0.1, holdoff=0.0)
        n = int(cfg["average"])
        self.spectrum.configure(nfft=cfg["nfft"], window_kind=cfg["window"], overlap=0.5,
                                mode="exponential" if n > 0 else "none", length_by="count", count=max(n, 1),
                                cross="off")

    def poll(self):
        for _ in range(4):  # catch up if more than a second is waiting
            r = self.reader.poll()
            if len(r.data):
                self.fresh = True
                self.scope.feed(r.first_index, r.data, r.pieces)
                self.spectrum.feed(r.first_index, r.data, r.pieces)
            if len(r.data) < self.reader.max_frames:
                break

    def scope_trace(self, pixels):
        """(x0, dx, values channels x points, minmax flag) of a trace not sent yet, or None. Without new frames
        there is no new trace."""
        if not self.fresh:
            return None
        self.fresh = False
        tr = self.scope.trace(pixels)
        if tr is None or tr is self.sent_scope:
            return None
        self.sent_scope = tr
        return tr

    def spectrum_rows(self):
        """dBFS rows (channels x bins, float32) of a spectrum not sent yet, or None."""
        key = (self.spectrum.version, self.spectrum.total)
        if not self.spectrum.segments or key == self.sent_spec:
            return None
        self.sent_spec = key
        db, _ = self.spectrum.dbfs()
        return db

    def resend(self):
        """Send the newest trace and spectrum again (to a page that has just asked for them)."""
        self.sent_scope = self.sent_spec = None
        self.fresh = True

    def readout(self):
        """Per output channel: the waveform measurements of scm_client.measure over the newest MEASURE_SECONDS, `peak`
        (the largest magnitude), and the largest tone above 10 Hz of the spectrum (`tone_hz`, `tone_dbfs`)."""
        h = self.scope.history
        n = min(h.n, int(MEASURE_SECONDS * self.rate))
        w = measure.waveform(h.newest(n), self.rate) if n >= 2 else []
        p = self.spectrum.power()
        chans = []
        for c in range(self.channels):
            d = dict(w[c]) if w else {}
            if d:
                d["peak"] = max(abs(d["max"]), abs(d["min"]))
            t = self.spectrum.peak(p, c) if p is not None else None
            d["tone_hz"] = t["freq_hz"] if t else None
            d["tone_dbfs"] = t["level_dbfs"] if t else None
            chans.append(d)
        sp = self.spectrum
        return {"channels": chans, "seconds": n / self.rate, "triggered": bool(self.scope.triggered),
                "segments": int(sp.segments), "missed_frames": int(self.reader.missed_total),
                "bin_hz": self.rate / sp.nfft, "enbw_bins": float(sp.enbw_bins)}
