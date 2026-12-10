"""Stand-ins for the engine and its input, for the checks of the sweeper and of the meters' harmonic readings
(sweeper_check.py, meters_harmonics_check.py) and for screenshots of the Sweeps page without an engine. Nothing is
played and no shared memory is opened.

The stand-in engine answers the commands the gateway sends for a sweep: tone 0 (codes 20, 21), the sources (codes 40
to 43, a multitone of up to four tones on the bins of its period), the harmonic demodulator (code 97, publishing its
rows in a stand-in for results slot 8 as interfaces.md, Section 26.2 lays them out) and the meters' harmonic readings
(code 82). Its input is computed frame by frame from what the outputs play, through the modelled device of
framework_plan.md, Section 33.2: y = g u - c u^3 + n, where u is the output through an optional first-order low-pass
(corner fc) and n white noise of rms sigma that depends on the frame's index alone, so that the same frames read twice
are the same. A single tone whose third harmonic lies beyond fs / 2 gives its fundamental alone, as the converter's
anti-alias filter would leave it. The device's output goes to the response input, its input to the reference input.
The offset between output and input is 0 frames. A filtered ring, when a filter is given, holds the raw ring through
it.

The harmonic demodulator fits the range, as engine/src/harmonics.h does, to a constant and the cosines and sines of
k phi(n), k = 1 to K below 0.49 fs, by weighted least squares: weight 1 over the largest whole number of periods
(round(m fs / f) frames from the range's start) or a Hann window over the range; a_k = hypot(C_k, S_k) and
theta_k = atan2(C_k, S_k), so that the range holds a_k sin(k phi(n) + theta_k). phi(n) is tone 0's phase at frame n
when it is the reference, or 2 pi f (n - first) / fs for none."""
import math
import sys
from pathlib import Path

import numpy as np
from scipy import signal

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
from scm_client import layout as L  # noqa: E402
from scm_client import calibration as CAL  # noqa: E402
from scm_client.results import Result  # noqa: E402

# The codes of Sections 26.2 and 26.6 (layout.py, results layout version 3).
CMD_HARMONICS_MEASURE = L.CMD_HARMONICS_MEASURE
CMD_METERS_HARMONICS = L.CMD_METERS_HARMONICS
RES_HARMONICS = L.RES_HARMONICS

NOISE_BLOCK = 4096


class Device:
    """y = g u - c u^3 + n (plan, Section 33.2), u the input through a first-order low-pass at fc (None: none), y
    clipped at +-clip (None: not clipped)."""

    def __init__(self, g=0.5, c=0.2, sigma=3e-6, fc=None, clip=None, seed=11):
        self.g, self.c, self.sigma, self.fc, self.clip, self.seed = g, c, sigma, fc, clip, seed

    def h(self, f):
        return 1.0 if self.fc is None else 1.0 / complex(1.0, f / self.fc)

    def noise(self, a, b):
        """The noise of frames a .. b - 1, a function of each frame's index alone."""
        if self.sigma <= 0:
            return np.zeros(b - a)
        out = np.empty(b - a)
        k0, k1 = a // NOISE_BLOCK, (b - 1) // NOISE_BLOCK
        for k in range(k0, k1 + 1):
            blk = np.random.default_rng([self.seed, k]).standard_normal(NOISE_BLOCK) * self.sigma
            lo, hi = max(a, k * NOISE_BLOCK), min(b, (k + 1) * NOISE_BLOCK)
            out[lo - a:hi - a] = blk[lo - k * NOISE_BLOCK:hi - k * NOISE_BLOCK]
        return out


class FakeStream:
    """A ring the gateway reads: rate, channels, capacity, a name, and a write count that moves on at every look, so
    that the runner's waits end at once."""

    def __init__(self, engine, name):
        self.engine, self.name = engine, name
        self.rate, self.channels = int(engine.fs), engine.in_channels
        self.capacity, self.largest_write = int(engine.fs * 10), 4800
        self.closed = False

    def write_count(self):
        return self.engine.tick()

    def close(self):
        self.closed = True


class FakeResults:
    """The results mapping's slots the sweeper and the meters use: the newest result of each, as ResultsMapping.read
    returns it."""

    def __init__(self, channels):
        self.slots = {"harmonics": {"index": 8, "kind": RES_HARMONICS, "max_channels": channels, "max_points": 50},
                      "meters": {"index": 5, "kind": 6, "max_channels": channels, "max_points": 48}}
        self.latest = {}

    def publish(self, slot, result):
        self.latest[slot] = result

    def published(self, slot):
        r = self.latest.get(slot)
        return 0 if r is None else int(r.h["number"])

    def read(self, slot, newer_than=0, tries=8):
        r = self.latest.get(slot)
        return r if r is not None and int(r.h["number"]) > newer_than else None

    def close(self):
        pass


def make_result(kind, number, values, first=0, end=0, fs=48000.0, info=b"", flags=0):
    hdr = np.zeros(1, dtype=L.RESULT_BUFFER)[0]
    hdr["seq"], hdr["number"], hdr["kind"], hdr["flags"] = 2, number, kind, flags
    hdr["channels"], hdr["points"] = values.shape
    hdr["first_index"], hdr["end_index"], hdr["sample_rate"] = first, end, fs
    raw = bytearray(hdr.tobytes())
    raw[152:152 + len(info)] = info
    return Result(hdr, values, bytes(raw))


class StandInEngine:
    def __init__(self, fs=48000.0, in_channels=2, out_channels=2, device=None, dut_output=0, response=1,
                 reference=0, filter_sos=None, step_s=1.0, start=10 ** 6):
        self.fs, self.in_channels, self.out_channels = float(fs), in_channels, out_channels
        self.device = device or Device()
        self.dut_output, self.response, self.reference = dut_output, response, reference
        self.filter_sos = filter_sos
        self.count = start
        self.pid, self.heartbeat_ms = 4242, 100  # what the state message shows of an engine
        self.step = int(step_s * fs)
        self.timeline = [(0, {"tone": None, "src7": None})]  # (input index, what plays from there)
        self.sources = {}
        self.sent = []  # (code, target, args, iargs, text)
        self.results = FakeResults(in_channels)
        self.request = 0
        self.refuse = {}  # code -> (result_code, reply) to refuse a command with
        self.flag_break = False  # code 97 marks its results as holding a break in the data (RESF_BREAK)
        self.meters_on = True
        self.meters_harm = {"on": False, "tone": 0, "window": 0}
        self.raw = FakeStream(self, "Local\\scm-str-1-2-3")
        self.flt = FakeStream(self, "Local\\scm-flt-1-2-3") if filter_sos is not None else None

    # ---- time and the output ----
    def tick(self):
        self.count += self.step
        return self.count

    def _now(self):
        return dict(self.timeline[-1][1])

    def _change(self, **kw):
        s = self._now()
        s.update(kw)
        self.timeline.append((self.count, s))

    def alive(self):
        return True

    def close(self):
        pass

    # ---- the commands ----
    @staticmethod
    def _reply(results=(0.0, 0.0, 0.0, 0.0), reply="", code=0):
        return {"status": L.CS_DONE, "result_code": code, "reply": reply, "results": list(results)}

    async def cmd(self, code, target=0, args=(), iargs=(), text=""):
        return self.command(code, target, args, iargs, text)

    def command(self, code, target=0, args=(), iargs=(), text="", timeout=None):
        self.sent.append((code, target, tuple(args), tuple(iargs), text))
        if code in self.refuse:
            rc, why = self.refuse[code]
            return self._reply(code=rc, reply=why)
        if code == L.CMD_TONE_SET and target == 0:
            self._change(tone=(float(args[0]), float(args[1]), float(args[2]) if len(args) > 2 else 0.0,
                               int(iargs[0]) if iargs else 0))
            return self._reply((self.count, args[1], 0, 0))
        if code == L.CMD_TONE_OFF and target == 0:
            self._change(tone=None)
            return self._reply((self.count, 0, 0, 0))
        if code == L.CMD_SOURCE_SET:
            kind = int(iargs[0]) & 255
            self.sources[target] = {"kind": kind, "args": tuple(args), "iargs": tuple(iargs), "text": text}
            if target == 7:
                if kind == L.SOURCE_KINDS["multitone"]:
                    period = int(iargs[2])
                    v = [float(x) for x in text.split()]
                    tones = [(math.floor(f * period / self.fs + 0.5) * self.fs / period, a)
                             for f, a in zip(v[0::2], v[1::2])][:int(iargs[3])]
                    self._change(src7=(tones, int(iargs[1])))
                else:
                    self._change(src7=None)  # a pass-through or another kind: nothing of the model's
            return self._reply((self.count, args[1] if len(args) > 1 else 0, 0, 0))
        if code == L.CMD_SOURCE_OFF:
            self.sources.pop(target, None)
            if target == 7:
                self._change(src7=None)
            return self._reply()
        if code == CMD_HARMONICS_MEASURE:
            return self._harmonics(args, iargs)
        if code == CMD_METERS_HARMONICS:
            on = int(iargs[0])
            if on and not self.meters_on:
                return self._reply(code=1, reply="the meters are off")
            if on and not 0 <= int(iargs[1]) <= 3:
                return self._reply(code=3, reply="tone must be 0 to 3")
            self.meters_harm = {"on": bool(on), "tone": int(iargs[1]), "window": int(iargs[2])}
            return self._reply((1.0 if on else 0.0, 0, 0, 0))
        return self._reply()

    # ---- the input ----
    def _components(self, state):
        """The sinusoids on the device's output channel as (amplitude, frequency, phase, is_sine)."""
        out = []
        t = state["tone"]
        if t is not None and (t[3] == 0 or t[3] >> self.dut_output & 1):
            out.append((t[1], t[0], t[2], True))
        s = state["src7"]
        if s is not None and (s[1] == 0 or s[1] >> self.dut_output & 1):
            out += [(a, f, 0.0, False) for f, a in s[0]]  # the multitone's tones are cosines of zero phase
        return out

    def raw_frames(self, a, b):
        out = np.zeros((b - a, self.in_channels))
        bounds = [idx for idx, _ in self.timeline]
        for j, (idx, state) in enumerate(self.timeline):
            lo, hi = max(a, idx), min(b, bounds[j + 1] if j + 1 < len(bounds) else b)
            if lo >= hi:
                continue
            n = np.arange(lo, hi, dtype=np.float64)
            x = np.zeros(hi - lo)
            u = np.zeros(hi - lo)
            d = self.device
            comps = self._components(state)
            for amp, f, ph, sine in comps:
                w = 2.0 * math.pi * f * n / self.fs + ph
                trig = np.sin if sine else np.cos
                x += amp * trig(w)
                h = complex(d.h(f))
                u += amp * abs(h) * trig(w + math.atan2(h.imag, h.real))
            if len(comps) == 1 and comps[0][3] and 3 * comps[0][1] >= self.fs / 2:
                # one sine whose third harmonic lies beyond fs / 2: the converter's anti-alias filter removes it,
                # so the fundamental of Eq. (100) alone, where the cubic computed sample by sample would alias it
                amp, f, ph, _ = comps[0]
                h = complex(d.h(f))
                uu = amp * abs(h)
                y = (d.g * uu - 0.75 * d.c * uu ** 3) * np.sin(2.0 * math.pi * f * n / self.fs + ph +
                                                               math.atan2(h.imag, h.real))
            else:
                y = d.g * u - d.c * u ** 3
            out[lo - a:hi - a, self.response] = y
            if self.reference is not None:
                out[lo - a:hi - a, self.reference] = x
        out[:, self.response] += self.device.noise(a, b)
        if self.device.clip is not None:
            out[:, self.response] = np.clip(out[:, self.response], -self.device.clip, self.device.clip)
        return out

    def frames(self, a, b, filtered):
        if not filtered:
            return self.raw_frames(a, b)
        pre = int(0.2 * self.fs)
        x = self.raw_frames(a - pre, b)
        zi = signal.sosfilt_zi(self.filter_sos)
        y = np.column_stack([signal.sosfilt(self.filter_sos, x[:, c], zi=zi * x[0, c])[0]
                             for c in range(x.shape[1])])
        return y[pre:]

    def copy_range(self, stream, first, end):
        if end > self.count or first < self.count - stream.capacity + stream.largest_write or end <= first:
            return None
        return self.frames(first, end, stream is self.flt).astype(np.float32)

    # ---- code 97 ----
    def _harmonics(self, args, iargs):
        f, kmax = float(args[0]), int(args[1]) or 10
        first, n, packed, ref = (int(v) for v in iargs)
        mask, window, filtered = packed & 0xFFFF, (packed >> 16) & 15, (packed >> 20) & 1
        fs = self.fs
        if not 0 < f < 0.49 * fs:
            return self._reply(code=3, reply="f not in 0 to 0.49 fs")
        if n * f / fs < 2:
            return self._reply(code=3, reply="fewer than two periods")
        if mask == 0 or mask >> self.in_channels:
            return self._reply(code=3, reply="no such channel")
        if filtered and self.flt is None:
            return self._reply(code=3, reply="no filtered stream")
        if first + n > self.count or first < self.count - self.raw.capacity + self.raw.largest_write:
            return self._reply(code=3, reply="frames not in the ring")
        x = self.frames(first, first + n, bool(filtered))
        k_n = max(k for k in range(1, min(kmax, 10) + 1) if k * f < 0.49 * fs or k == 1)
        if window == 0:
            m = int(math.floor(n * f / fs))
            used = int(round(m * fs / f))
            w = np.ones(used)
        else:
            m, used = 0, n
            w = 0.5 - 0.5 * np.cos(2.0 * math.pi * np.arange(n) / n)
        idx = np.arange(first, first + used, dtype=np.float64)
        tone = self._now()["tone"]
        if 0 <= ref <= 3 and tone is not None and ref == 0:
            phi = 2.0 * math.pi * tone[0] * idx / fs + tone[2]
        else:
            phi = 2.0 * math.pi * f * (idx - first) / fs
        basis = [np.ones(used)]
        for k in range(1, k_n + 1):
            basis += [np.cos(k * phi), np.sin(k * phi)]
        B = np.column_stack(basis)
        sw = np.sqrt(w)
        values = np.zeros((self.in_channels, 25))
        for c in range(self.in_channels):
            if not mask >> c & 1:
                continue
            coef = np.linalg.lstsq(B * sw[:, None], x[:used, c] * sw, rcond=None)[0]
            amps = [math.hypot(coef[2 * k - 1], coef[2 * k]) for k in range(1, k_n + 1)]
            phases = [math.atan2(coef[2 * k - 1], coef[2 * k]) for k in range(1, k_n + 1)]
            thd = math.sqrt(sum(a * a for a in amps[1:])) / amps[0] if amps[0] > 0 and k_n > 1 else 0.0
            row = [1.0, f, used, m, thd]
            for k in range(10):
                row += [amps[k], phases[k]] if k < k_n else [0.0, 0.0]
            values[c] = row
        self.request += 1
        info = np.zeros(1, dtype=L.HARMONICS_INFO)[0]
        info["request"], info["first_index"], info["frames"] = self.request, first, n
        info["window"], info["input"] = window, filtered
        info["reference"], info["mask"], info["harmonics"], info["frequency"] = ref, mask, kmax, f
        info = info.tobytes()
        self.results.publish("harmonics", make_result(RES_HARMONICS, self.request, values, first, first + used, fs,
                                                      info, L.RESF_BREAK if self.flag_break else 0))
        low = (mask & -mask).bit_length() - 1
        return self._reply((self.request, used, values[low][5], values[low][4]))


def install(gw, sweeper, engine):
    """The gateway gw (not started) wired to the stand-in engine: its commands, its rings and results, and a calibration
    of its own (none), so that no file of the data folder changes what the checks read."""
    gw.engine = engine
    gw.stream = engine.flt if engine.flt is not None else engine.raw
    gw.stream_key = (engine.raw.name, 1)
    gw.results = engine.results
    gw.results_name = "Local\\scm-res-standin"
    gw._cmd = engine.cmd
    gw.calibration.cal = CAL.new_file()
    gw.calibration.eq = {}
    sweeper.copy_range = engine.copy_range
    sweeper.StreamMapping = lambda name: engine.raw if name == engine.raw.name else (_ for _ in ()).throw(
        FileNotFoundError(name))
    return gw
