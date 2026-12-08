"""Scope and spectrum computed from the frames a StreamReader returns.

The spectrum follows the conventions of engine/src/spectrum.h, which are those of scipy.signal.welch: periodic
windows, the mean of each segment removed, segments of nfft samples advanced by nfft / 2, and the one-sided power
spectrum, in which a sine of amplitude A centred on a bin reads A^2 / 2 (full scale = sample value 1). It is shown in
dB relative to full scale with a full-scale sine at 0 dBFS (AES17), that is 10 log10(P / 0.5)."""
from collections import deque

import numpy as np

WINDOWS = {  # cosine-sum coefficients, as in scipy.signal.windows and engine/src/spectrum.cpp
    "rect": (1.0,),
    "hann": (0.5, 0.5),
    "blackmanharris": (0.35875, 0.48829, 0.14128, 0.01168),
    "flattop": (0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368),
}
LOBE_HALF_WIDTH = {"rect": 1, "hann": 2, "blackmanharris": 4, "flattop": 5}  # main-lobe half width in bins


def window(kind, n):
    """Periodic ("DFT-even") cosine-sum window of n samples."""
    a = WINDOWS[kind]
    x = 2.0 * np.pi * np.arange(n) / n
    w = np.zeros(n)
    for k, ak in enumerate(a):
        w += (-1) ** k * ak * np.cos(k * x)
    return w


class History:
    """The newest frames of one stream, continuous, for the scope; cleared at a break."""

    def __init__(self, channels, frames):
        self.buf = np.zeros((frames, channels), dtype=np.float32)
        self.n = 0  # valid frames at the end of buf
        self.end_index = 0  # engine index one past the newest frame

    def clear(self):
        self.n = 0

    def add(self, first_index, data, after_break):
        if after_break or first_index != self.end_index:
            self.n = 0
        m = len(data)
        cap = len(self.buf)
        if m >= cap:
            self.buf[:] = data[-cap:]
            self.n = cap
        else:
            self.buf[:-m] = self.buf[m:]
            self.buf[-m:] = data
            self.n = min(cap, self.n + m)
        self.end_index = first_index + m

    def newest(self, frames):
        frames = min(frames, self.n)
        return self.buf[len(self.buf) - frames:]


def minmax(y, pixels):
    """Minimum-maximum pairs of y (values x channels) over `pixels` columns: an array (channels, 2 * pixels)."""
    n, ch = y.shape
    edges = (np.arange(pixels + 1) * n) // pixels
    out = np.empty((ch, 2 * pixels), dtype=np.float32)
    starts = edges[:-1]
    out[:, 0::2] = np.minimum.reduceat(y, starts, axis=0).T
    out[:, 1::2] = np.maximum.reduceat(y, starts, axis=0).T
    return out


class Scope:
    """Triggered scope. Modes: 'auto' (trigger, else free-running after a timeout), 'normal' (trigger only, the last
    trace stays), 'free' (no trigger, newest data). The trigger is a rising crossing of `level` on `channel`, placed
    one tenth of the span from the left edge and located between samples by linear interpolation."""

    PRETRIGGER = 0.1

    def __init__(self, rate, channels):
        self.rate = rate
        self.channels = channels
        self.span = 0.01  # s
        self.mode = "auto"
        self.level = 0.0
        self.channel = 0
        self.history = History(channels, int(rate * 2.2))  # spans up to 1 s with room to find a trigger
        self.last = None
        self.untriggered = 0  # updates without a trigger in auto mode
        self.triggered = False

    def configure(self, span=None, mode=None, level=None, channel=None):
        if span is not None:
            self.span = float(min(max(span, 1e-4), 1.0))
        if mode in ("auto", "normal", "free"):
            self.mode = mode
        if level is not None:
            self.level = float(min(max(level, -1.0), 1.0))
        if channel is not None:
            self.channel = int(min(max(channel, 0), self.channels - 1))

    def feed(self, first_index, data, pieces):
        for p_first, p_frames, after_break in pieces:
            a = p_first - first_index
            self.history.add(p_first, data[a:a + p_frames], after_break)

    def trace(self, pixels):
        """(x0, dx, values channels x points, minmax flag) or None if there is nothing new to show."""
        n_span = max(2, int(round(self.span * self.rate)))
        n_pre = int(round(self.PRETRIGGER * n_span))
        n_post = n_span - n_pre
        h = self.history
        if h.n < n_span:
            return self.last
        y = h.newest(h.n)
        x0 = -n_pre / self.rate
        seg = None
        if self.mode != "free":
            s = y[:, self.channel]
            lo = n_pre  # a crossing needs n_pre frames before it and n_post after it
            hi = len(s) - n_post
            if hi > lo + 1:
                c = np.nonzero((s[lo - 1:hi - 1] < self.level) & (s[lo:hi] >= self.level))[0]
                if len(c):
                    k = int(c[-1]) + lo  # newest crossing between frames k-1 and k
                    d = float(s[k] - s[k - 1])
                    frac = (self.level - float(s[k - 1])) / d if d != 0 else 0.0  # crossing at k-1+frac
                    seg = y[k - n_pre:k - n_pre + n_span]
                    x0 = (-n_pre - (frac - 1.0)) / self.rate
            self.triggered = seg is not None
            if seg is None:
                if self.mode == "normal":
                    return self.last
                self.untriggered += 1
                if self.untriggered < 10:  # auto: keep the last trace for a third of a second
                    return self.last
            else:
                self.untriggered = 0
        if seg is None:
            seg = y[len(y) - n_span:]
            x0 = -n_pre / self.rate
        dx = 1.0 / self.rate
        if n_span > 2 * pixels:
            self.last = (x0, n_span * dx / pixels, minmax(seg, pixels), True)
        else:
            self.last = (x0, dx, np.ascontiguousarray(seg.T), False)
        return self.last


class Spectrum:
    """Averaged spectrum of every channel, from continuous pieces of data; the partial segment is dropped at a break
    and the average keeps the newest `averages` segments."""

    def __init__(self, rate, channels):
        self.rate = rate
        self.channels = channels
        self.configure(nfft=8192, window_kind="flattop", averages=4)

    def configure(self, nfft=None, window_kind=None, averages=None):
        changed = False
        if nfft is not None:
            nfft = int(nfft)
            if nfft & (nfft - 1) == 0 and 256 <= nfft <= 1 << 18:
                changed |= nfft != getattr(self, "nfft", None)
                self.nfft = nfft
        if window_kind in WINDOWS:
            changed |= window_kind != getattr(self, "window_kind", None)
            self.window_kind = window_kind
        if averages is not None:
            self.averages = int(min(max(averages, 1), 1000))
            if hasattr(self, "segs"):
                while len(self.segs) > self.averages:
                    self.segs.popleft()
        if changed or not hasattr(self, "segs"):
            self.w = window(self.window_kind, self.nfft)
            self.sum_w = self.w.sum()
            self.enbw_bins = self.nfft * np.sum(self.w ** 2) / self.sum_w ** 2
            self.seg = np.zeros((self.nfft, self.channels), dtype=np.float64)
            self.fill = 0
            self.next_index = None
            self.segs = deque()
            self.total = 0  # segments completed since this configuration
            self.version = getattr(self, "version", 0) + 1

    def clear(self):
        self.segs.clear()
        self.fill = 0
        self.version += 1

    def _segment_done(self):
        x = self.seg - self.seg.mean(axis=0)
        X = np.fft.rfft(x * self.w[:, None], axis=0)
        p = (np.abs(X) ** 2) / self.sum_w ** 2
        p[1:-1] *= 2.0  # one-sided; the Nyquist bin of an even nfft is not doubled
        self.segs.append(p.T.copy())
        self.total += 1
        while len(self.segs) > self.averages:
            self.segs.popleft()
        hop = self.nfft // 2
        self.seg[:hop] = self.seg[hop:]
        self.fill = hop

    def feed(self, first_index, data, pieces):
        for p_first, p_frames, after_break in pieces:
            if after_break or p_first != self.next_index:
                self.fill = 0
            a = p_first - first_index
            d = data[a:a + p_frames]
            i = 0
            while i < len(d):
                m = min(len(d) - i, self.nfft - self.fill)
                self.seg[self.fill:self.fill + m] = d[i:i + m]
                self.fill += m
                i += m
                if self.fill == self.nfft:
                    self._segment_done()
            self.next_index = p_first + p_frames

    def power(self):
        """Mean one-sided power spectrum, channels x bins (FS^2), or None before the first segment."""
        if not self.segs:
            return None
        return np.mean(np.stack(self.segs), axis=0)

    def dbfs(self):
        p = self.power()
        if p is None:
            return None
        return (10.0 * np.log10(np.maximum(p, 1e-30) / 0.5)).astype(np.float32)

    def peak(self, p, channel, skip_hz=10.0):
        """Largest tone of a channel above skip_hz: frequency (power-weighted centre of its main lobe) and level in
        dBFS (the power in the main lobe divided by the window's equivalent noise bandwidth in bins, so that the
        level does not depend on where the tone falls between bins)."""
        df = self.rate / self.nfft
        row = p[channel]
        k0 = max(1, int(np.ceil(skip_hz / df)))
        if k0 >= len(row) - 1:
            return None
        k = k0 + int(np.argmax(row[k0:]))
        h = LOBE_HALF_WIDTH[self.window_kind]
        a, b = max(0, k - h), min(len(row), k + h + 1)
        lobe = row[a:b]
        total = lobe.sum()
        f = float(np.sum(np.arange(a, b) * lobe) / total * df) if total > 0 else k * df
        level = 10.0 * np.log10(max(total / self.enbw_bins, 1e-30) / 0.5)
        return {"freq_hz": f, "level_dbfs": float(level)}
