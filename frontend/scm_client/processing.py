"""Scope, spectrum and spectrogram computed from the frames a StreamReader returns.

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
    """The newest frames of one stream, continuous, for the scope; cleared at a break. `epoch` counts the clearings,
    so that a user of the history notices that the data no longer follow on."""

    def __init__(self, channels, frames):
        self.buf = np.zeros((frames, channels), dtype=np.float32)
        self.n = 0  # valid frames at the end of buf
        self.end_index = 0  # engine index one past the newest frame
        self.epoch = 0

    def clear(self):
        self.n = 0
        self.epoch += 1

    def add(self, first_index, data, after_break):
        if after_break or first_index != self.end_index:
            self.clear()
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
    """Triggered scope.

    Modes: 'auto' (trigger, else free-running after a third of a second), 'normal' (trigger only, the last trace
    stays), 'free' (no trigger, newest data). The trigger is a crossing of `level` on `channel` with the chosen slope,
    located between samples by linear interpolation and placed at `position` (fraction of the span before the
    trigger). Holdoff: after an accepted trigger, crossings within `holdoff` seconds are ignored, as in an
    oscilloscope; the triggers are accepted in time order over all the data, and the newest accepted trigger with a
    full span of data around it is shown. Run states: 'running', 'armed' (single: waiting for the first trigger after
    the arming), 'stopped' (the last trace stays)."""

    def __init__(self, rate, channels):
        self.rate = rate
        self.channels = channels
        self.span = 0.01  # s
        self.mode = "auto"
        self.level = 0.0
        self.channel = 0
        self.slope = "rising"
        self.position = 0.1
        self.holdoff = 0.0  # s
        self.run_state = "running"
        self.history = History(channels, int(rate * 2.2))  # spans up to 1 s with room to find a trigger
        self.last = None
        self.untriggered = 0  # updates without a trigger in auto mode
        self.triggered = False
        self._reset_chain()

    def _reset_chain(self):
        self.epoch = self.history.epoch
        self.scanned_to = None  # engine index up to which crossings were examined
        self.accepted = []  # accepted triggers, oldest first: (index of the frame after the crossing, crossing time)
        self.arm_index = None

    def configure(self, span=None, mode=None, level=None, channel=None, slope=None, position=None, holdoff=None):
        old = (self.level, self.channel, self.slope, self.holdoff)
        if span is not None:
            self.span = float(min(max(span, 1e-4), 1.0))
        if mode in ("auto", "normal", "free"):
            self.mode = mode
        if level is not None:
            self.level = float(min(max(level, -1.0), 1.0))
        if channel is not None:
            self.channel = int(min(max(channel, 0), self.channels - 1))
        if slope in ("rising", "falling"):
            self.slope = slope
        if position is not None:
            self.position = float(min(max(position, 0.0), 1.0))
        if holdoff is not None:
            self.holdoff = float(min(max(holdoff, 0.0), 1.0))
        if (self.level, self.channel, self.slope, self.holdoff) != old:
            arm = self.arm_index
            self._reset_chain()  # the accepted triggers depend on these settings
            self.arm_index = arm

    def run(self):
        self.run_state = "running"
        self.untriggered = 0

    def stop(self):
        self.run_state = "stopped"

    def single(self):
        self.run_state = "armed"
        self.arm_index = self.history.end_index

    def feed(self, first_index, data, pieces):
        for p_first, p_frames, after_break in pieces:
            a = p_first - first_index
            self.history.add(p_first, data[a:a + p_frames], after_break)

    def _crossings(self, s, base):
        """Crossings in s (one channel of the history, whose first frame has engine index `base`) not examined yet:
        a list of (index of the frame after the crossing, crossing time in frames, interpolated)."""
        start = 1 if self.scanned_to is None else max(1, self.scanned_to - base)
        if start >= len(s):
            return []
        a, b = s[start - 1:-1], s[start:]
        if self.slope == "rising":
            hit = (a < self.level) & (b >= self.level)
        else:
            hit = (a > self.level) & (b <= self.level)
        out = []
        for j in np.nonzero(hit)[0]:
            k = start + int(j)
            d = float(s[k] - s[k - 1])
            frac = (self.level - float(s[k - 1])) / d if d != 0 else 1.0
            out.append((base + k, base + k - 1 + frac))
        return out

    def _accept(self, crossings):
        hold = self.holdoff * self.rate
        for k_abs, c in crossings:
            if not self.accepted or c >= self.accepted[-1][1] + hold:
                self.accepted.append((k_abs, c))
        if len(self.accepted) > 4096:
            del self.accepted[:-1024]

    def trace(self, pixels):
        """(x0, dx, values channels x points, minmax flag), or the previous trace if there is nothing new to show."""
        if self.run_state == "stopped":
            return self.last
        h = self.history
        if h.epoch != self.epoch:  # a break: the triggers found before it no longer apply
            arm = self.arm_index
            self._reset_chain()
            self.arm_index = arm
        n_span = max(2, int(round(self.span * self.rate)))
        n_pre = int(round(self.position * n_span))
        if h.n < n_span:
            return self.last
        y = h.newest(h.n)
        base = h.end_index - h.n  # engine index of y[0]
        seg, x0 = None, -n_pre / self.rate
        if self.mode == "free":
            if self.run_state == "armed":  # single, free running: the first full span after the arming
                s0 = max(self.arm_index, base)
                if s0 + n_span <= h.end_index:
                    seg = y[s0 - base:s0 - base + n_span]
                else:
                    return self.last
            else:
                seg = y[len(y) - n_span:]
        else:
            self._accept(self._crossings(y[:, self.channel], base))
            self.scanned_to = h.end_index
            # Accepted triggers with n_pre frames of data before them and a full span after their start.
            ok = [(k, c) for k, c in self.accepted if k - n_pre >= base and k - n_pre + n_span <= h.end_index]
            if self.run_state == "armed":
                ok = [(k, c) for k, c in ok if k > self.arm_index]
                pick = ok[0] if ok else None  # the first trigger after the arming
            else:
                pick = ok[-1] if ok else None  # the newest
            if pick is not None:
                k, c = pick
                s0 = k - n_pre
                seg = y[s0 - base:s0 - base + n_span]
                x0 = (s0 - c) / self.rate
            self.triggered = pick is not None
            if pick is None:
                if self.mode == "normal" or self.run_state == "armed":
                    return self.last
                self.untriggered += 1
                if self.untriggered < 10:  # auto: keep the last trace for a third of a second
                    return self.last
                seg = y[len(y) - n_span:]
                x0 = -n_pre / self.rate
            else:
                self.untriggered = 0
        if self.run_state == "armed":
            self.run_state = "stopped"
        dx = 1.0 / self.rate
        if n_span > 2 * pixels:
            self.last = (x0, n_span * dx / pixels, minmax(seg, pixels), True)
        else:
            self.last = (x0, dx, np.ascontiguousarray(seg.T), False)
        return self.last


class Spectrogram:
    """Rows of the short-time power spectrum of one channel, in dBFS, for the spectrogram: one windowed FFT segment of
    nfft samples every hop = nfft (1 - overlap) samples, with the conventions of Spectrum. When segments come faster
    than MAX_ROWS_PER_S, consecutive segments are averaged (power) into one row. At a break the partial segment and the
    partial average are dropped, and the next row is flagged as following a break."""

    MAX_ROWS_PER_S = 100
    OVERLAPS = (0.0, 0.5, 0.75, 0.875)
    PENDING_MAX = 2000

    def __init__(self, rate, channels):
        self.rate = rate
        self.channels = channels
        self.version = 0
        self.nfft, self.window_kind, self.overlap, self.channel = 2048, "hann", 0.75, 0
        self._setup()

    def configure(self, nfft=None, window_kind=None, overlap=None, channel=None):
        new = [self.nfft, self.window_kind, self.overlap, self.channel]
        if nfft is not None:
            nfft = int(nfft)
            if nfft & (nfft - 1) == 0 and 256 <= nfft <= 16384:
                new[0] = nfft
        if window_kind in WINDOWS:
            new[1] = window_kind
        if overlap is not None and float(overlap) in self.OVERLAPS:
            new[2] = float(overlap)
        if channel is not None:
            new[3] = int(min(max(int(channel), 0), self.channels - 1))
        if new != [self.nfft, self.window_kind, self.overlap, self.channel]:
            self.nfft, self.window_kind, self.overlap, self.channel = new
            self._setup()

    def _setup(self):
        self.w = window(self.window_kind, self.nfft)
        self.sum_w = self.w.sum()
        self.hop = int(round(self.nfft * (1.0 - self.overlap)))
        self.average = max(1, int(np.ceil(self.rate / self.hop / self.MAX_ROWS_PER_S)))
        self.seg = np.zeros(self.nfft)
        self.fill = 0
        self.next_index = None
        self.acc = np.zeros(self.nfft // 2 + 1)
        self.acc_n = 0
        self.after_break = True
        self.rows, self.flags, self.times = [], [], []
        self.version += 1

    @property
    def row_interval(self):
        return self.average * self.hop / self.rate

    @property
    def bins(self):
        return self.nfft // 2 + 1

    def feed(self, first_index, data, pieces):
        ch = self.channel
        for p_first, p_frames, after_break in pieces:
            if after_break or p_first != self.next_index:
                self.fill = 0
                self.acc[:] = 0.0
                self.acc_n = 0
                self.after_break = True
            a = p_first - first_index
            d = data[a:a + p_frames, ch]
            i = 0
            while i < len(d):
                m = min(len(d) - i, self.nfft - self.fill)
                self.seg[self.fill:self.fill + m] = d[i:i + m]
                self.fill += m
                i += m
                if self.fill == self.nfft:
                    self._segment_done(p_first + i)
            self.next_index = p_first + p_frames

    def _segment_done(self, end_index):
        x = self.seg - self.seg.mean()
        X = np.fft.rfft(x * self.w)
        p = (X.real ** 2 + X.imag ** 2) / self.sum_w ** 2
        p[1:-1] *= 2.0
        self.acc += p
        self.acc_n += 1
        if self.acc_n == self.average:
            row = 10.0 * np.log10(np.maximum(self.acc / self.average, 1e-30) / 0.5)
            self.rows.append(row.astype(np.float32))
            self.flags.append(1 if self.after_break else 0)
            self.times.append(end_index / self.rate)
            self.after_break = False
            self.acc[:] = 0.0
            self.acc_n = 0
            if len(self.rows) > self.PENDING_MAX:
                del self.rows[0], self.flags[0], self.times[0]
        keep = self.nfft - self.hop
        if keep > 0:
            self.seg[:keep] = self.seg[self.hop:]
        self.fill = keep

    def take(self):
        """The rows made since the last call: (rows x bins float32, flags uint8, time of the first row in s), or None."""
        if not self.rows:
            return None
        rows = np.stack(self.rows)
        flags = np.array(self.flags, dtype=np.uint8)
        t0 = self.times[0]
        self.rows, self.flags, self.times = [], [], []
        return rows, flags, t0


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
