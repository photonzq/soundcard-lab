"""Scope, spectrum and spectrogram computed from the frames a StreamReader returns.

The spectrum follows the conventions of engine/src/spectrum.h, which are those of scipy.signal.welch: periodic
windows, the mean of each segment removed, segments of nfft samples advanced by nfft / 2, and the one-sided power
spectrum, in which a sine of amplitude A centred on a bin reads A^2 / 2 (full scale = sample value 1). It is shown in
dB relative to full scale with a full-scale sine at 0 dBFS (AES17), that is 10 log10(P / 0.5)."""
import math

import numpy as np

# The windows: periodic cosine sums w = a0 - a1 cos x + a2 cos 2x - ..., x = 2 pi n / N, with engine/src/spectrum.cpp's
# coefficients (window_fill_d, where the sources are given in full); a source's signed c_k (w = sum c_k cos(k x)) give
# a_k = (-1)^k c_k. [H] Heinzel, Ruediger and Schilling 2002, hdl:11858/00-001M-0000-0013-557A-5, printed pages;
# [S] SciPy 1.18.1, scipy/signal/windows/_windows.py; [K] github.com/hukenovs/blackman_harris_win, README.md at
# commit c40ce8078ebe962a15b3f82b6f933950a98685b7, lines 45 to 51; [A] H.-H. Albrecht, ICASSP 2001, vol. 5,
# pp. 3081-3084, doi:10.1109/ICASSP.2001.940309.
WINDOWS = {
    "rect": (1.0,),  # [H] Section C.1, p. 30, Eq. 55
    "hann": (0.5, 0.5),  # [H] Section C.4, p. 31, Eq. 70; [S] hann
    "blackmanharris": (0.35875, 0.48829, 0.14128, 0.01168),  # [H] Section C.6, p. 32, Eq. 80; [S] blackmanharris
    "flattop": (0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368),  # SciPy's flat top: [S] flattop
    "blackmanharris7": (0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803,  # [K]
                        0.01081174209837, 0.00077658482522, 0.00001388721735),
    "hft90d": (1.0, 1.942604, 1.340318, 0.440811, 0.043097),  # [H] Section D.3.3, p. 46, Eq. 170
    "hft116d": (1.0, 1.9575375, 1.4780705, 0.6367431, 0.1228389, 0.0066288),  # [H] Section D.3.4, p. 47, Eq. 174
    "hft144d": (1.0, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848,  # [H] Section D.3.5, p. 47, Eq. 178
                0.00090360),
    # Albrecht's minimum-sidelobe window, 7 terms: [A], Table 1, p. 3084, "7-term window", as printed
    "albrecht7": (2.712203605850388e-001, 4.334446123274422e-001, 2.180041228929303e-001, 6.578534329560609e-002,
                  1.076186730534183e-002, 7.700127105808265e-004, 1.368088305992921e-005),
}
# Main-lobe half width in bins, the first zero of each window's response: rect, hann, blackmanharris [H] pp. 30, 31
# and 33 (1.00, 2.00 and 4.00 bins); hft90d, hft116d, hft144d [H] pp. 46, 47 and 47 (5.00, 6.00 and 7.00 bins);
# flattop and blackmanharris7 the number of terms, 5 and 7 (framework_plan.md, Section 63); albrecht7 7 bins ([A],
# Section 2, p. 3082: zeros at every whole Q >= G + 1).
LOBE_HALF_WIDTH = {"rect": 1, "hann": 2, "blackmanharris": 4, "flattop": 5, "blackmanharris7": 7, "hft90d": 5,
                   "hft116d": 6, "hft144d": 7, "albrecht7": 7}


def hop_from_overlap(nfft, overlap):
    """Frames between segment starts: round(nfft (1 - overlap)), at least 1 (welch_hop_from_overlap)."""
    return max(1, int(round(nfft * (1.0 - overlap))))


def snap_to_fft_bin(freq_hz, fs, nfft):
    """Snap a requested tone frequency to the nearest interior FFT bin k * fs / nfft (1 <= k <= nfft // 2 - 1)."""
    if fs <= 0 or nfft < 4 or not math.isfinite(freq_hz):
        return float(freq_hz), None
    k = int(round(float(freq_hz) * nfft / fs))
    k = max(1, min(k, nfft // 2 - 1))
    return k * fs / nfft, k


def window_enbw_bins(kind):
    """Equivalent noise bandwidth of a periodic cosine-sum window, in bins."""
    a = WINDOWS[kind]
    return 1.0 + sum(ak * ak for ak in a[1:]) / (2.0 * a[0] * a[0])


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
        self.last_raw = None
        self.last_first_index = None
        self.last_seq = 0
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
                s0 = h.end_index - n_span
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
                s0 = h.end_index - n_span
                seg = y[len(y) - n_span:]
                x0 = -n_pre / self.rate
            else:
                self.untriggered = 0
        if self.run_state == "armed":
            self.run_state = "stopped"
        self.last_raw = seg  # the raw frames of the trace, for the waveform measurements
        self.last_first_index = s0
        self.last_seq += 1
        dx = 1.0 / self.rate
        if n_span > 2 * pixels:
            self.last = (x0, n_span * dx / pixels, minmax(seg, pixels), True)
        else:
            self.last = (x0, dx, np.ascontiguousarray(seg.T), False)
        return self.last


class Spectrogram:
    """Rows of the short-time power spectrum of one channel, in dBFS, for the spectrogram: one windowed FFT segment of
    nfft samples every hop = nfft (1 - overlap) samples, with the conventions of Spectrum. When segments come faster
    than max_rows a second (MAX_ROWS_PER_S by default, one of MAX_ROWS), consecutive segments are combined into one row:
    the mean of their power, or with combine "peak" each bin's largest power (framework_plan.md, Section 156.7). At a
    break the partial segment and the partial row are dropped, and the next row is flagged as following a break."""

    MAX_ROWS_PER_S = 100
    MAX_ROWS = (100, 50, 25, 10, 5)
    OVERLAPS = (0.0, 0.5, 0.75, 0.875)
    PENDING_MAX = 2000

    def __init__(self, rate, channels):
        self.rate = rate
        self.channels = channels
        self.version = 0
        self.nfft, self.window_kind, self.overlap, self.channel = 2048, "hann", 0.75, 0
        self.max_rows, self.combine = self.MAX_ROWS_PER_S, "mean"
        self._setup()

    def configure(self, nfft=None, window_kind=None, overlap=None, channel=None, max_rows=None, combine=None):
        new = [self.nfft, self.window_kind, self.overlap, self.channel, self.max_rows, self.combine]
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
        if max_rows is not None and max_rows in self.MAX_ROWS:
            new[4] = int(max_rows)
        if combine in ("mean", "peak"):
            new[5] = combine
        if new != [self.nfft, self.window_kind, self.overlap, self.channel, self.max_rows, self.combine]:
            self.nfft, self.window_kind, self.overlap, self.channel, self.max_rows, self.combine = new
            self._setup()

    def _setup(self):
        self.w = window(self.window_kind, self.nfft)
        self.sum_w = self.w.sum()
        self.hop = int(round(self.nfft * (1.0 - self.overlap)))
        self.average = max(1, int(np.ceil(self.rate / self.hop / self.max_rows)))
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
        if self.combine == "peak":
            np.maximum(self.acc, p, out=self.acc)
        else:
            self.acc += p
        self.acc_n += 1
        if self.acc_n == self.average:
            combined = self.acc if self.combine == "peak" else self.acc / self.average
            row = 10.0 * np.log10(np.maximum(combined, 0.5e-30) / 0.5)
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


AVERAGE_MODES = ("linear", "exponential", "peak", "none")
LENGTHS = ("unbounded", "count", "seconds")
CROSS_KINDS = ("off", "magnitude", "real")


def segments_for_seconds(seconds, rate, nfft, hop):
    """Segments whose data lie within `seconds` of continuous data: max(1, floor((T fs - nfft) / hop) + 1)."""
    return max(1, int(np.floor((seconds * rate - nfft) / hop)) + 1)


class Spectrum:
    """Averaged spectrum of every channel and, if asked, the averaged cross-spectrum of a pair of channels.

    Segments of nfft samples advance by the hop, round(nfft (1 - overlap)); at a break the partial segment is dropped and
    the average goes on.
    The averaging follows engine/src/spectrum.cpp (process_segment, welch_feed) step for step:

    - 'linear': the mean of the segments since the last clear; with a length N > 0 it stops at N segments
      (complete) and later segments are formed but not added;
    - 'exponential': the mean up to N segments, then each new segment weighted by 1/N (time constant N segments);
    - 'peak': the largest value of each bin;
    - 'none': the latest segment.

    The length is unbounded (linear only: the average runs until it is stopped), a number of segments, or a duration
    converted to segments with segments_for_seconds. `hold` stops adding segments without clearing.

    The cross-spectrum of channels a and b is G_ab = conj(X_a) X_b, averaged as a complex number with the same
    weights (peak hold averages it linearly, as engine/src/xspectrum.cpp does), in the one-sided power scaling of
    the spectrum: the same sine of amplitude A on both channels reads A^2 / 2. Noise that the two channels do not
    share averages out of it as 1 / sqrt(N) in magnitude, while what they share stays (E. Rubiola, F. Vernotte, "The
    cross-spectrum experimental method", arXiv:1003.0113, Section 3). It is shown as |G_ab| or as max(Re G_ab, 0+),
    the real part of the average with negative values replaced by the smallest positive number (Section 6.6)."""

    def __init__(self, rate, channels):
        self.rate = rate
        self.channels = channels
        self.nfft, self.window_kind, self.overlap = 8192, "hft144d", 0.5
        self.mode, self.length_by, self.count, self.seconds = "linear", "unbounded", 100, 1.0
        self.cross, self.pair = "off", (0, min(1, channels - 1))
        self.hold = False
        self.version = 0
        self._setup()

    def configure(self, nfft=None, window_kind=None, mode=None, length_by=None, count=None, seconds=None, cross=None,
                  pair=None, overlap=None):
        setup = clear = False
        if overlap is not None and 0.0 <= float(overlap) <= 0.875 and float(overlap) != self.overlap:
            self.overlap, setup = float(overlap), True
        if nfft is not None:
            nfft = int(nfft)
            if nfft & (nfft - 1) == 0 and 256 <= nfft <= 1 << 18 and nfft != self.nfft:
                self.nfft, setup = nfft, True
        if window_kind in WINDOWS and window_kind != self.window_kind:
            self.window_kind, setup = window_kind, True
        if mode in AVERAGE_MODES and mode != self.mode:
            self.mode, clear = mode, True
        if length_by in LENGTHS:
            self.length_by = length_by
        if count is not None:
            self.count = int(min(max(int(count), 1), 10 ** 7))
        if seconds is not None:
            self.seconds = float(min(max(float(seconds), 1e-3), 86400.0))
        if cross in CROSS_KINDS and cross != self.cross:
            self.cross, clear = cross, True
        if pair is not None:
            a, b = (int(pair[0]), int(pair[1]))
            if 0 <= a < self.channels and 0 <= b < self.channels and a != b and (a, b) != self.pair:
                self.pair, clear = (a, b), True
        if self.channels < 2:
            self.cross = "off"  # a cross-spectrum needs two channels
        if setup:
            self._setup()
        elif clear:
            self.clear()

    def _setup(self):
        self.w = window(self.window_kind, self.nfft)
        self.sum_w = self.w.sum()
        self.enbw_bins = self.nfft * np.sum(self.w ** 2) / self.sum_w ** 2
        self.hop = hop_from_overlap(self.nfft, self.overlap)
        self.seg = np.zeros((self.nfft, self.channels), dtype=np.float64)
        self.fill = 0
        self.next_index = None
        scale = np.full(self.nfft // 2 + 1, 2.0 / self.sum_w ** 2)
        scale[0] = scale[-1] = 1.0 / self.sum_w ** 2  # DC and Nyquist are not doubled
        self.scale = scale
        self.clear()

    def clear(self):
        """Drop the average (the partial segment is kept, as the data still follow on)."""
        self.acc = None
        self.accx = None
        self.segments = 0
        self.total = 0  # segments added since the last clear (as segments, but counting on in 'none')
        self.hold = False
        self.version += 1

    @property
    def target(self):
        """N, the engine's average_count: 0 for an unbounded linear average."""
        if self.length_by == "seconds":
            return segments_for_seconds(self.seconds, self.rate, self.nfft, self.hop)
        if self.length_by == "unbounded" and self.mode == "linear":
            return 0
        return self.count

    @property
    def complete(self):
        return self.mode == "linear" and self.target > 0 and self.segments >= self.target

    @property
    def equivalent_segments(self):
        """Equivalent count of independent segments, including the exponential average's startup."""
        m, n = self.segments, self.target
        if self.mode != "exponential" or n <= 0 or m <= n:
            return float(m)
        a = 1.0 / n
        steady = a / (2.0 - a)
        return 1.0 / (steady + (a - steady) * (1.0 - a) ** (2 * (m - n)))

    @property
    def data_seconds(self):
        """Length of continuous data the averaged segments span (without breaks)."""
        return 0.0 if self.segments == 0 else ((self.segments - 1) * self.hop + self.nfft) / self.rate

    def _segment_done(self):
        if not (self.complete or self.hold):
            x = self.seg - self.seg.mean(axis=0)
            X = np.fft.rfft(x * self.w[:, None], axis=0)  # bins x channels
            p = (X.real ** 2 + X.imag ** 2).T  # channels x bins, not yet scaled (as the engine's accumulator)
            m, n = self.segments, self.target
            w = 1.0 / (m + 1)  # the mean of m + 1 segments
            if self.mode == "exponential" and n > 0 and m + 1 > n:
                w = 1.0 / n
            replace = self.mode == "none" or m == 0
            if replace:
                self.acc = p
            elif self.mode == "peak":
                np.maximum(self.acc, p, out=self.acc)
            else:
                self.acc += (p - self.acc) * w
            if self.cross != "off":
                a, b = self.pair
                c = np.conj(X[:, a]) * X[:, b]
                if replace:
                    self.accx = c
                else:
                    self.accx += (c - self.accx) * w
            self.segments = 1 if self.mode == "none" else m + 1
            self.total += 1
        keep = self.nfft - self.hop
        self.seg[:keep] = self.seg[self.hop:]
        self.fill = keep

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

    def feed_triggered(self, frames):
        """Process one exact nfft-frame block aligned to a scope trigger as a single segment."""
        if len(frames) < self.nfft:
            return False
        self.seg[:] = frames[:self.nfft]
        self.fill = self.nfft
        self._segment_done()
        self.fill = 0
        return True

    def power(self):
        """One-sided power spectrum of every channel, channels x bins (FS^2), or None before the first segment."""
        if self.acc is None:
            return None
        return self.acc * self.scale

    def cross_power(self):
        """Averaged cross-spectrum G_ab of the pair, complex, bins (FS^2), or None."""
        if self.accx is None or self.cross == "off":
            return None
        return self.accx * self.scale

    def dbfs(self):
        """dBFS of every channel, and as a last row the cross-spectrum if it is on: (rows x bins float32, cross?)."""
        p = self.power()
        if p is None:
            return None, False
        rows = [p]
        g = self.cross_power()
        if g is not None:
            v = np.abs(g) if self.cross == "magnitude" else np.maximum(g.real, 0.0)
            rows.append(v[None, :])
        db = 10.0 * np.log10(np.maximum(np.vstack(rows), 0.5e-30) / 0.5)
        return db.astype(np.float32), g is not None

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


def fractional_octave_bands(p, fs, nfft, enbw_bins, bands_per_octave=3, f_min=10.0, f_max=None):
    """Integrate one-sided FFT bin powers p (bins 0 .. nfft/2, sine-scaled FS^2) into IEC 61260-1 base-10
    fractional-octave bands (1, 3, 6, 12 or 24 bands per octave).

    Returns (fc, f_lo, f_hi, level_dbfs) as 1-D float64 arrays for all bands whose centre >= max(f_min, df) and
    upper edge <= f_max (default fs / 2). Fractional bin overlap at each band edge conserves total power across
    adjacent bands, so a full-scale sine reads 0 dBFS in its band, white noise rises at +3.01 dB/octave, and pink
    noise is flat."""
    b = int(bands_per_octave)
    if b < 1 or fs <= 0 or nfft < 4 or enbw_bins <= 0:
        empty = np.zeros(0, dtype=np.float64)
        return empty, empty, empty, empty
    p = np.asarray(p, dtype=np.float64)
    df = float(fs) / float(nfft)
    f_lo_lim = max(float(f_min), df)
    f_hi_lim = float(fs) / 2.0 if f_max is None else min(float(f_max), float(fs) / 2.0)
    if f_lo_lim >= f_hi_lim:
        empty = np.zeros(0, dtype=np.float64)
        return empty, empty, empty, empty
    g = 10.0 ** 0.3  # IEC 61260-1 exact base-10 octave ratio (10^(3/10))
    half = g ** (0.5 / b)
    even_shift = 0.5 if (b % 2 == 0) else 0.0
    m_min = int(math.floor(b * math.log(f_lo_lim / 1000.0, g) - even_shift)) - 1
    m_max = int(math.ceil(b * math.log(f_hi_lim / 1000.0, g) - even_shift)) + 1
    fcs, flos, fhis, dbs = [], [], [], []
    n_bins = len(p)
    for m in range(m_min, m_max + 1):
        fc = 1000.0 * (g ** ((m + even_shift) / b))
        flo = fc / half
        fhi = fc * half
        if fc < f_lo_lim or fhi > f_hi_lim:
            continue
        k0 = max(1, int(math.floor(flo / df - 0.5)))
        k1 = min(n_bins - 1, int(math.ceil(fhi / df + 0.5)))
        if k0 > k1:
            continue
        ks = np.arange(k0, k1 + 1, dtype=np.float64)
        ov = np.maximum(0.0, np.minimum((ks + 0.5) * df, fhi) - np.maximum((ks - 0.5) * df, flo)) / df
        power = float(np.dot(ov, p[k0:k1 + 1])) / float(enbw_bins)
        fcs.append(fc)
        flos.append(flo)
        fhis.append(fhi)
        dbs.append(10.0 * math.log10(max(power, 0.5e-30) / 0.5))
    return (np.array(fcs, dtype=np.float64), np.array(flos, dtype=np.float64),
            np.array(fhis, dtype=np.float64), np.array(dbs, dtype=np.float64))
