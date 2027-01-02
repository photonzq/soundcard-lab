"""Live check of the frequency-response analysis (FRA) through a gateway (notes/framework/interfaces.md, Sections 8.2,
8.3, 8.5 and 13; framework_plan.md, Section 36.8, Table 76, the row "FRA through the gateway"). It starts the engine
(both streams in shared mode, so other programs keep their devices) and the gateway, connects to the gateway's
WebSocket as the FRA page does, and measures the path from the computer's built-in speaker to its microphone (no
cable):

1. The room's noise at the response input, from the live spectrum with nothing playing, as the floor that the
   measured response must rise above.
2. A stepped-sine run started with the page's `fra` message: the reply, the state's `fra_phase` and `fra_out.playing`
   through the run, the `fra_status` messages, and the `fra_result` message (its fields, the frequencies, the gain and
   phase rows); the received level must stand well above the room's noise between 300 Hz and 5 kHz.
3. A swept-sine run (method `impulse`, logarithmic sweep): the reply and the phases again, the `fra_impulse`
   message, the route `GET /fra/impulse/{run}` (the float32 samples and, with `wav=1`, the WAV file), a 404 for a run
   that does not exist, the impulse's peak against the noise before the reference origin, and two gates (`fra`
   message with action `gate`): one over the noise before the origin and one round the peak, whose `fra_gate`
   responses must differ by a wide margin in the mid band and whose gated response must agree roughly with the
   stepped sine's.
4. The Files page's CSV exports of the FRA results (`GET /api/trace/fra.csv`, `fra_impulse.csv`, `fra_gated.csv`):
   a header naming the columns and one row per point, agreeing with the messages.
5. A second page subscribing to the `fra` view gets the newest result and impulse at once (Section 13: the gateway
   replays them to a new subscriber).
6. The harmonics from the synchronised sweep (Section 13.3): the impulse kept from L ln 6 ahead of the origin, the
   swept run's `fra_harmonics` (its windows, frequencies and levels over each harmonic's range with their noise
   floors, the THD against the harmonics), and its 2nd and 3rd harmonics against the stepped sine's at the same level:
   where the sweep's level stands 10 dB or more above its floor, the median difference within 6 dB (the room's
   reflections inside the sweep's window of 92 ms are part of the one and not the other); where it is within 10 dB of
   its floor, the reading is an upper bound, and the stepped harmonic may not pass it by more than 3 dB (median).

The excitation plays at --dbfs (peak) on output 1, about 12 s of sound in all. The room enters every acoustic check,
so those are judged with margins, each stated in its line. At the end the excitation is cancelled if still running,
and the gateway and the engine are stopped (the engine with the SHUTDOWN command). Each check prints its value, the
reference or bound, the error and the tolerance.

    python frontend/checks/fra_live_check.py [--port 8781] [--dbfs -16]

The gateway is the one gateway_cmd.py finds (SCM_GATEWAY_BIN, or the preset build)."""
import argparse
import asyncio
import json
import math
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from aiohttp import ClientSession, WSMsgType

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from end_to_end_check import FAILED, check, check_at_least, engine_bin  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command, gateway_name  # noqa: E402

HEADER = struct.Struct("<IIIIdd")
RUNNING = ("aligning", "measuring", "analyzing")
ENDED = ("complete", "cancelled", "failed")
# The stepped-sine result's columns as the Files page names them for one input without normalization (Section 8.2);
# the CSV holds as many of them as the result has rows, and a calibration in force may add columns after them.
FRA_COLUMNS = ["frequency_hz", "gain_db", "phase_deg", "unused_db", "unused_deg", "unused", "thd_dbc", "hd2_dbc",
               "hd3_dbc", "hd4_dbc"]
MID_BAND = (300.0, 5000.0)  # Hz: where the laptop's speaker plays and the room's rumble does not compete


def check_at_most(name, value, maximum):
    ok = value <= maximum
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.4g}, at most {maximum:.4g}")


def check_between(name, value, low, high):
    ok = low <= value <= high
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.4g}, between {low:.4g} and {high:.4g}")


def finite(v):
    return v is not None and isinstance(v, (int, float)) and math.isfinite(v)


class Page:
    """The FRA page's side of the WebSocket: the newest state, the phases seen, the FRA messages and the spectrum."""

    def __init__(self, ws):
        self.ws = ws
        self.state = self.readout = self.spectrum = None
        self.readouts = 0
        self.phases = []  # the state's fra_phase, each change in order
        self.playing_seen = False  # the state's fra_out.playing was true at some state message
        self.statuses = []  # fra_status messages
        self.results = []  # fra_result messages
        self.impulses = []  # fra_impulse messages
        self.harmonics = []  # fra_harmonics messages (Section 13.3)
        self.rooms = []  # fra_room messages (Section 13.4)
        self.gates = {}  # fra_gate messages by revision
        self.replies = []  # fra_reply messages

    async def send(self, **m):
        await self.ws.send_str(json.dumps(m))

    async def pump(self):
        async for msg in self.ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                t = m.get("type")
                if t == "state":
                    self.state = m
                    ph = m.get("fra_phase")
                    if not self.phases or self.phases[-1] != ph:
                        self.phases.append(ph)
                    if (m.get("fra_out") or {}).get("playing"):
                        self.playing_seen = True
                elif t == "readout":
                    self.readout = m
                    self.readouts += 1
                elif t == "fra_status":
                    self.statuses.append(m)
                elif t == "fra_result":
                    self.results.append(m)
                elif t == "fra_impulse":
                    self.impulses.append(m)
                elif t == "fra_harmonics":
                    self.harmonics.append(m)
                elif t == "fra_room":
                    self.rooms.append(m)
                elif t == "fra_gate":
                    self.gates[m.get("revision")] = m
                elif t == "fra_reply":
                    self.replies.append(m)
            elif msg.type == WSMsgType.BINARY:
                kind, ch, pts, flags, x0, dx = HEADER.unpack_from(msg.data)
                if kind == 2:
                    data = np.frombuffer(msg.data, dtype="<f4", offset=32).reshape(ch, pts)
                    self.spectrum = {"channels": ch, "points": pts, "dx": dx, "data": data}

    async def wait(self, cond, timeout, what):
        t0 = time.monotonic()
        while not cond():
            if time.monotonic() - t0 > timeout:
                raise TimeoutError(what)
            await asyncio.sleep(0.05)


async def get(http, url):
    async with http.get(url) as r:
        return r.status, await r.read(), dict(r.headers)


def parse_csv(body):
    """(comment lines, header columns, rows of floats with NaN for an empty field) of a trace CSV (Section 8.2)."""
    lines = body.decode("utf-8").splitlines()
    comments = [x for x in lines if x.startswith("#")]
    rest = [x for x in lines if x and not x.startswith("#")]
    if not rest:
        return comments, [], []
    header = rest[0].split(",")
    rows = [[float(v) if v.strip() else math.nan for v in x.split(",")] for x in rest[1:]]
    return comments, header, rows


def csv_info(comments):
    for c in comments:
        if c.startswith("# info:"):
            try:
                return json.loads(c[len("# info:"):])
            except ValueError:
                return None
    return None


async def check_csv_route(http, url, key, columns, rows_expected):
    """GET /api/trace/KEY.csv: status, the header beginning with the columns given, the number of data rows, every
    row as long as the header. Returns the rows (or [])."""
    status, body, headers = await get(http, f"{url}/api/trace/{key}.csv")
    check(f"{key}.csv: HTTP status", status, 200, 0)
    if status != 200:
        return [], None
    comments, header, rows = parse_csv(body)
    print(f"    {key}.csv: {len(comments)} comment lines, header {header}, {len(rows)} rows")
    check(f"{key}.csv: comment lines before the header (title, unit, info: at least 3)", min(len(comments), 3), 3, 0)
    check(f"{key}.csv: header begins with {columns} (1 = yes)", float(header[:len(columns)] == columns), 1.0, 0)
    check(f"{key}.csv: data rows", len(rows), rows_expected, 0)
    check(f"{key}.csv: rows whose length differs from the header's (count)",
          sum(len(r) != len(header) for r in rows), 0, 0)
    return rows, csv_info(comments)


async def start_run(page, msg, what):
    """Send a start and return its fra_reply."""
    n0 = len(page.replies)
    await page.send(**msg)
    await page.wait(lambda: any(r.get("action") == "start" for r in page.replies[n0:]), 10, f"{what}: reply")
    reply = next(r for r in page.replies[n0:] if r.get("action") == "start")
    print(f"  reply: ok {reply.get('ok')}, run {reply.get('run')}, total {reply.get('total')}, "
          f"message '{reply.get('message')}', warning '{reply.get('warning')}'")
    return reply


async def follow_run(page, run, timeout, what):
    """Wait until the run's fra_status says it ended, then for the state's fra_phase to follow; returns the last
    status of the run."""
    def ended():
        return any(s.get("run") == run and s.get("phase") in ENDED for s in page.statuses)
    await page.wait(ended, timeout, f"{what}: end of the run")
    last = [s for s in page.statuses if s.get("run") == run][-1]
    try:
        await page.wait(lambda: page.state.get("fra_phase") in ENDED and not page.state["fra_out"]["playing"], 5,
                        f"{what}: state after the run")
    except TimeoutError:
        pass
    print(f"  status: {last.get('phase')}, {last.get('done')} of {last.get('total')}, '{last.get('message')}'")
    print(f"  state fra_phase in order: {page.phases}")
    # the phases the run's fra_status messages gave, each change once: the gateway reads the status every 0.25 s,
    # so a short phase (analyzing, for a sweep) may fall between two reads on either gateway
    seen = []
    for s in page.statuses:
        if s.get("run") == run and (not seen or seen[-1] != s.get("phase")):
            seen.append(s.get("phase"))
    print(f"  fra_status phases of the run in order: {seen}")
    return last


def check_run_phases(what, page, last, reply):
    """The state's FRA phase and output row through a run (Sections 8.3 and 8.5), and the run's last status."""
    check(f"{what}: start accepted (fra_reply ok, 1 = yes)", float(reply.get("ok") is True), 1.0, 0)
    check(f"{what}: no warning about other signals on the driven output (1 = none)",
          float(not reply.get("warning")), 1.0, 0)
    check(f"{what}: state fra_phase showed a running phase (aligning, measuring or analyzing; 1 = yes)",
          float(any(p in RUNNING for p in page.phases)), 1.0, 0)
    check(f"{what}: state fra_out.playing true during the run (1 = yes)", float(page.playing_seen), 1.0, 0)
    check(f"{what}: last fra_status of the run is complete (1 = yes)", float(last.get("phase") == "complete"), 1.0, 0)
    check(f"{what}: last fra_status: stages done equal to the total", last.get("done", -1), last.get("total", -2), 0)
    check(f"{what}: state fra_phase after the run is complete (1 = yes; the engine keeps it until the next run)",
          float(page.state.get("fra_phase") == "complete"), 1.0, 0)
    check(f"{what}: state fra_out.playing false after the run (1 = yes)",
          float(page.state["fra_out"]["playing"] is False), 1.0, 0)


async def noise_floor(page):
    """The room's noise at input 1, from the live spectrum with nothing playing: a linear average of 16 Hann frames
    of 8192 points (Section 11.2). Returns the spectrum (dBFS per bin, referred to a full-scale sine)."""
    await page.send(type="views", scope=False, spectrum=True, spectrogram=False, fra=True)
    await page.send(type="spectrum", nfft=8192, window="hann", overlap=0.5, average="linear", length_by="count",
                    count=16, cross="off", action="restart")
    n0 = page.readouts
    await page.wait(lambda: page.readouts > n0 and page.readout.get("complete") and page.readout["segments"] >= 16
                    and page.spectrum is not None and page.spectrum["points"] == 4097, 20, "a complete average")
    await asyncio.sleep(0.5)  # the frame of the complete average follows its readout
    sp = page.spectrum
    await page.send(type="views", scope=False, spectrum=False, spectrogram=False, fra=True)
    return sp


def noise_at(sp, f):
    """The noise per bin at f: the median of the bins within 5 % of f, or within 1.5 bins of f where that is wider,
    so that at least three bins count and a single hum line does not. At 192 kHz a bin of 8192 points is 23.4 Hz
    wide, more than 5 % of 100 Hz on either side, and the 5 % window alone would hold no bin there."""
    k = np.arange(sp["points"]) * sp["dx"]
    half = max(0.05 * f, 1.5 * sp["dx"])
    sel = (k >= f - half) & (k <= f + half)
    return float(np.median(sp["data"][0, sel]))


def stepped_checks(res, reply, args, rate, points, low, high, noise):
    print("  result fields: " + ", ".join(f"{k} {res.get(k)}" for k in (
        "run", "level_dbfs", "settle_ms", "dwell_ms", "dwell_max_ms", "offset_frames", "sample_rate", "output",
        "response", "reference", "normalized", "filtered")))
    check("stepped: result's run is the reply's", res.get("run", -1), reply.get("run", -2), 0)
    check("stepped: result's level (dBFS)", res.get("level_dbfs", math.nan), args.dbfs, 1e-6)
    check("stepped: result's sample rate (Hz), the input's", res.get("sample_rate", 0), rate, 0)
    check("stepped: result's output, response and reference (0, 0, -1; 1 = as sent)",
          float((res.get("output"), res.get("response"), res.get("reference")) == (0, 0, -1)), 1.0, 0)
    check("stepped: result neither normalized nor filtered (1 = right)",
          float(res.get("normalized") is False and res.get("filtered") is False), 1.0, 0)
    check("stepped: result's settle (ms)", res.get("settle_ms", math.nan), 70.0, 1e-3)
    check_at_least("stepped: result's dwell (ms, the minimum asked for or longer)", res.get("dwell_ms", 0.0), 240.0 - 1e-3)
    # Each point dwells max(minimum, 16 periods of its own frequency), framework_plan.md Eq. 335: the shortest at the
    # highest frequency, the longest at the lowest; one frame of rounding allowed.
    check("stepped: shortest point's dwell, max(240 ms, 16 periods at the highest frequency) (ms, Eq. 335)",
          res.get("dwell_ms", math.nan), max(240.0, 16000.0 / high), 1000.0 / rate)
    check("stepped: longest point's dwell, max(240 ms, 16 periods at the lowest frequency) (ms, Eq. 335)",
          res.get("dwell_max_ms", math.nan), max(240.0, 16000.0 / low), 1000.0 / rate)
    rows = res.get("rows") or []
    check_at_least("stepped: rows in the result (frequency, gain, phase, H2 gain, H2 phase, coherence, ...)",
                   len(rows), 6)
    check("stepped: rows of another length than the points asked for (count)",
          sum(len(r) != points for r in rows), 0, 0)
    if len(rows) < 3 or any(len(r) != points for r in rows[:3]):
        return None
    f = np.array([v if finite(v) else math.nan for v in rows[0]])
    g = np.array([v if finite(v) else math.nan for v in rows[1]])
    ph = np.array([v if finite(v) else math.nan for v in rows[2]])
    check("stepped: first frequency (Hz; 2 % of the start)", f[0], low, 0.02 * low)
    check("stepped: last frequency (Hz; 2 % of the stop)", f[-1], high, 0.02 * high)
    check("stepped: frequencies rising at every step (1 = yes)", float(bool(np.all(np.diff(f) > 0))), 1.0, 0)
    ratio = np.diff(np.log(f))
    check("stepped: logarithmic spacing (largest step over the mean step, 1 for equal steps; 10 %)",
          float(np.max(ratio) / np.mean(ratio)), 1.0, 0.1)
    check("stepped: gain or phase missing or not finite (count of points)",
          int(np.sum(~np.isfinite(g) | ~np.isfinite(ph))), 0, 0)
    check("stepped: phases outside -180 to 180 degrees (count)", int(np.sum(np.abs(ph) > 180.0 + 1e-6)), 0, 0)
    h2 = sum(finite(v) for r in rows[3:6] for v in r)
    print(f"  values in the H2 gain, H2 phase and coherence rows (one input, no reference): {h2}")
    received = g + args.dbfs  # the tone's peak level at the input, dBFS (gain relative to the generated sine)
    check_at_most("stepped: largest received level (dBFS; below full scale)", float(np.nanmax(received)), 0.0)
    print("    f (Hz)   gain (dB)  phase (deg)  received (dBFS)  room noise per bin (dBFS)  margin (dB)")
    margins = []
    for i in range(points):
        nz = noise_at(noise, f[i])
        mid = MID_BAND[0] <= f[i] <= MID_BAND[1]
        if mid:
            margins.append(received[i] - nz)
        print(f"    {f[i]:8.1f} {g[i]:10.2f} {ph[i]:11.1f} {received[i]:15.1f} {nz:26.1f} {received[i] - nz:11.1f}"
              f"{'  (mid band)' if mid else ''}")
    # 15 dB: at -16 dBFS through this room a tone arrives some 30 dB above a Hann bin of the noise; half of that is
    # left for a quieter room position or a weaker speaker, while a run that measured only noise would sit near 0 dB.
    check_at_least("stepped: median margin of the received level over the room's noise, 300 Hz to 5 kHz (dB)",
                   float(np.median(margins)) if margins else -math.inf, 15.0)
    check_at_least("stepped: mid-band points at least 6 dB above the room's noise (fraction)",
                   float(np.mean(np.array(margins) >= 6.0)) if margins else 0.0, 0.75)
    return f, g


def gate_checks(what, gate, run, revision, rate, start_ms, end_ms, low, high):
    if gate.get("error"):
        print(f"  {what}: error '{gate['error']}'")
    check(f"{what}: answered without an error (1 = yes)", float(not gate.get("error")), 1.0, 0)
    if gate.get("error"):
        return None
    check(f"{what}: run and revision echoed (1 = yes)",
          float(gate.get("run") == run and gate.get("revision") == revision), 1.0, 0)
    check(f"{what}: start (ms, within one sample)", gate.get("start_ms", math.nan), start_ms, 1000.0 / rate)
    check(f"{what}: end (ms, within one sample)", gate.get("end_ms", math.nan), end_ms, 1000.0 / rate)
    n = (gate["end_ms"] - gate["start_ms"]) * rate / 1000.0
    check(f"{what}: resolution (Hz, the rate over the gate's samples; 1 %)", gate.get("gate_resolution_hz", math.nan),
          rate / n, 0.01 * rate / n)
    rows = gate.get("rows") or []
    lengths = [len(r) for r in rows] + [len(gate.get("unwrapped_phase_deg") or [])]
    check(f"{what}: three rows and the unwrapped phase, all of one length (1 = yes)",
          float(len(rows) == 3 and len(set(lengths)) == 1 and lengths[0] > 10), 1.0, 0)
    if len(rows) != 3:
        return None
    f = np.array(rows[0], dtype=float)
    mag = np.array([v if finite(v) else math.nan for v in rows[1]])
    check(f"{what}: frequencies inside the sweep's range and rising (1 = yes)",
          float(bool(f[0] >= low - 1e-6 and f[-1] <= high + 1e-6 and np.all(np.diff(f) > 0))), 1.0, 0)
    check(f"{what}: magnitudes not finite (count)", int(np.sum(~np.isfinite(mag))), 0, 0)
    print(f"  {what}: {len(f)} points, {f[0]:.1f} to {f[-1]:.1f} Hz, gate {gate['start_ms']:.3f} to "
          f"{gate['end_ms']:.3f} ms, taper {gate.get('taper_ms')} ms")
    return f, mag


def harmonics_checks(h, L, low, high, stepped_res):
    """The swept run's fra_harmonics (interfaces.md, Section 13.3) and its 2nd and 3rd harmonics against the stepped
    sine's at the same level."""
    print(f"  fra_harmonics: highest {h.get('highest')}, L {h.get('rate_constant_s')} s, window {h.get('window_ms')} ms, "
          f"pre {h.get('pre_ms')} ms, cut {h.get('cut')}, message {h.get('message')!r}")
    check("harmonics: K = min(5, floor(f2/f1))", h.get("highest", -1), 5, 0)
    check("harmonics: the rate constant L (s)", h.get("rate_constant_s", math.nan), L, 1e-12)
    w = 0.8 * L * math.log(1.25)
    check("harmonics: window w = 0.8 L ln(5/4) (ms)", h.get("window_ms", math.nan), 1000 * w, 1e-9)
    check("harmonics: none cut, no message (1 = yes)", float(not h.get("cut") and h.get("message") == ""), 1.0, 0)
    f = np.array(h.get("freq_hz") or [], dtype=float)
    check("harmonics: frequencies, floor(24 log2(f2/f1)) + 1", f.size, math.floor(24 * math.log2(high / low)) + 1, 0)
    thd = np.array([v if finite(v) else math.nan for v in h.get("thd_dbc") or []], dtype=float)
    levels = {}
    for hk in h.get("harmonics") or []:
        k = hk["k"]
        v = np.array([x if finite(x) else math.nan for x in hk["dbc"]], dtype=float)
        levels[k] = v
        inside = (f >= hk["low_hz"] * (1 - 1e-12)) & (f <= hk["high_hz"] * (1 + 1e-12))
        check(f"harmonics: the {k}th read at every frequency of its range, {hk['low_hz']:.0f} to {hk['high_hz']:.0f} Hz "
              "(count not read)", int(np.sum(inside & ~np.isfinite(v))), 0, 0)
        check(f"harmonics: the {k}th read nowhere outside it (count)", int(np.sum(~inside & np.isfinite(v))), 0, 0)
    if levels and thd.size == f.size:
        stack = np.vstack([levels[k] for k in sorted(levels)])
        power = np.nansum(10 ** (stack / 10), axis=0)
        some = np.any(np.isfinite(stack), axis=0)
        check("harmonics: THD against the root sum of squares of the harmonics read (largest difference, dB)",
              float(np.nanmax(np.abs(thd[some] - 10 * np.log10(power[some])))) if some.any() else math.inf, 0.0, 1e-6)
    floors = {hk["k"]: np.array([x if finite(x) else math.nan for x in (hk.get("noise_dbc") or [])], dtype=float)
              for hk in h.get("harmonics") or []}
    check("harmonics: the noise window found (noise_from_ms finite, 1 = yes)", float(finite(h.get("noise_from_ms"))), 1.0,
          0)
    check("harmonics: levels without a noise floor (count)",
          sum(int(np.sum(np.isfinite(levels[k]) & ~np.isfinite(floors.get(k, np.full(f.size, np.nan)))))
              for k in levels), 0, 0)
    if stepped_res is None or len(stepped_res.get("rows") or []) < 10:
        print("  (no stepped result with harmonic rows to compare)")
        return
    rows = stepped_res["rows"]
    fs_ = np.array(rows[0], dtype=float)
    for k, row in ((2, 7), (3, 8)):
        if k not in levels:
            continue
        hd_step = np.array([x if finite(x) else math.nan for x in rows[row]], dtype=float)
        above, near = [], []
        print(f"  harmonic {k} (dBc): stepped, swept, the swept reading's noise floor")
        for fi, hs in zip(fs_, hd_step):
            if not math.isfinite(hs):
                continue
            j = int(np.argmin(np.abs(np.log(f / fi))))
            if not (math.isfinite(levels[k][j]) and abs(math.log(f[j] / fi)) < math.log(2) / 24):
                continue
            sw, fl = levels[k][j], floors[k][j]
            print(f"    {fi:8.1f} Hz: stepped {hs:7.2f}, swept {sw:7.2f}, floor {fl:7.2f}")
            (above if sw >= fl + 10.0 else near).append((fi, hs, sw))
        if len(above) >= 2:
            med = float(np.median([abs(b - a) for _, a, b in above]))
            check(f"harmonics: the {k}th 10 dB or more above its floor against the stepped sine's, median |difference| "
                  f"over {len(above)} frequencies (dB)", med, 0.0, 6.0)
        else:
            print(f"  (the {k}th stands 10 dB above its floor at {len(above)} frequencies: no comparison of levels)")
        if near:
            med = float(np.median([a - b for _, a, b in near]))
            check_at_most(f"harmonics: the {k}th near its floor, an upper bound: stepped minus swept, median over "
                          f"{len(near)} frequencies (dB)", med, 3.0)


def room_checks(rm, run_id, rate, low, high, tail_s):
    """The room-acoustic parameters from the swept impulse (interfaces.md, Section 13.4)."""
    check("room: run matches the impulse's", rm.get("run", -1), run_id, 0)
    check("room: sample_rate (Hz)", rm.get("sample_rate", 0), rate, 0)
    check("room: decay_step_ms", rm.get("decay_step_ms", math.nan), 5.0, 1e-9)
    check("room: end_ms at most the sweep's tail (1 = yes)",
          float(rm.get("start_ms", 0) < rm.get("end_ms", -1) <= 1000.0 * tail_s + 1.0), 1.0, 0)
    labels = ("63", "125", "250", "500", "1k", "2k", "4k", "8k")
    hi = min(high, 0.45 * rate)
    expected = ["broadband"] + [
        labels[m + 4] for m in range(-4, 4)
        if 1000.0 * (10.0 ** (0.3 * m - 0.15)) >= low and 1000.0 * (10.0 ** (0.3 * m + 0.15)) <= hi
    ]
    bands = rm.get("bands") or []
    got = [b.get("label") for b in bands]
    check(f"room: bands {expected} (1 = exact match; got {got})", float(got == expected), 1.0, 0)
    print("  room parameters (band, EDT, T20, T30, C80, D50, Ts, INR, crossing):")
    bad_decay = bad_rules = 0
    for b in bands:
        dc = b.get("decay_db") or []
        if not dc or abs(dc[0]) > 1e-6 or any(dc[i + 1] > dc[i] + 0.02 for i in range(len(dc) - 1)):
            bad_decay += 1
        inr = b.get("inr_db")
        if not finite(inr) or not finite(b.get("crossing_ms")) or b["crossing_ms"] <= 0:
            bad_rules += 1
        if finite(inr) and inr < 35.0 and b.get("t20_s") is not None:
            bad_rules += 1
        if finite(inr) and inr < 45.0 and b.get("t30_s") is not None:
            bad_rules += 1
        for k in ("edt_s", "t20_s", "t30_s"):
            if b.get(k) is not None and not (finite(b[k]) and b[k] > 0):
                bad_rules += 1
        if b.get("d50") is not None and not (finite(b["d50"]) and 0.0 <= b["d50"] <= 1.0):
            bad_rules += 1
        fv = lambda key, fmt_s: fmt_s.format(b[key]) if finite(b.get(key)) else "-"
        print(f"    {b.get('label', '?'):9s} EDT {fv('edt_s', '{:.3f}')} s, T20 {fv('t20_s', '{:.3f}')} s, "
              f"T30 {fv('t30_s', '{:.3f}')} s, C80 {fv('c80_db', '{:.2f}')} dB, "
              f"D50 {fv('d50', '{:.2f}')}, Ts {fv('ts_ms', '{:.1f}')} ms, "
              f"INR {fv('inr_db', '{:.1f}')} dB, xing {fv('crossing_ms', '{:.0f}')} ms"
              + (f" [{b['note']}]" if b.get("note") else ""))
    check("room: bands with invalid decay curve (count)", bad_decay, 0, 0)
    check("room: bands violating INR or physical bounds (count)", bad_rules, 0, 0)


async def run(args, url):
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                ws = await http.ws_connect(url + "/ws")
                break
            except OSError:
                if time.monotonic() - t0 > 15:
                    raise
                await asyncio.sleep(0.2)
        page = Page(ws)
        task = asyncio.create_task(page.pump())
        active = False  # a run may be playing: cancel it at the end
        try:
            await page.send(type="views", scope=False, spectrum=False, spectrogram=False, fra=True)
            await page.wait(lambda: page.state is not None and page.state["input"] is not None
                            and page.state["output"] is not None, 15, "state with input and output")
            st = page.state
            inp, out = st["input"], st["output"]
            rate = int(inp["rate"])
            print(f"{gateway_name()}; input {inp['device']}, {rate} Hz, {inp['channels']} channels; output "
                  f"{out['device']}, {out['rate']} Hz")
            check("state: the engine's FRA slot available (fra_available, 1 = yes)", float(st.get("fra_available") is True),
                  1.0, 0)
            check("state: fra_phase idle before any run (1 = yes)", float(st.get("fra_phase") == "idle"), 1.0, 0)
            status, _, _ = await get(http, url + "/fra")
            check("FRA page served (HTTP status)", status, 200, 0)

            print("room noise at input 1 with nothing playing (live spectrum, 16 Hann frames of 8192 points)")
            noise = await noise_floor(page)
            print(f"  bin width {noise['dx']:.3f} Hz; noise per bin at 300 Hz {noise_at(noise, 300):.1f}, 1 kHz "
                  f"{noise_at(noise, 1000):.1f}, 5 kHz {noise_at(noise, 5000):.1f} dBFS")

            # ---- stepped sine: the FRA page's start message, with the fields it sends (fra.js) -----------------
            low, high, points = 100.0, 10000.0, 16
            print(f"stepped sine: {points} points, {low:g} Hz to {high:g} Hz, {args.dbfs:g} dBFS on output 1, "
                  "response input 1, one input, not normalized")
            page.phases = [page.state.get("fra_phase")]
            page.playing_seen = False
            msg = dict(type="fra", action="start", method="stepped", output=0, outputs=1, response=0, reference=-1,
                       normalize=False, low_hz=low, high_hz=high, points=points, dbfs=args.dbfs, settle_ms=70,
                       dwell_ms=240, sweep_s=2, tail_s=1, excitation=0, order=15, repeats=4, trigger_level=0.05,
                       filtered=False)
            n_res = len(page.results)
            reply = await start_run(page, msg, "stepped")
            active = bool(reply.get("ok"))
            stepped = None
            stepped_res = None
            if reply.get("ok"):
                check("stepped: reply's total, the points asked for", reply.get("total", -1), points, 0)
                last = await follow_run(page, reply["run"], 90, "stepped")
                active = False
                await page.wait(lambda: any(r.get("run") == reply["run"] for r in page.results[n_res:]), 5,
                                "stepped: fra_result")
                check_run_phases("stepped", page, last, reply)
                res = [r for r in page.results[n_res:] if r.get("run") == reply["run"]][-1]
                stepped = stepped_checks(res, reply, args, rate, points, low, high, noise)
                stepped_res = res
                files = page.state.get("files") or {}
                print(f"  state files.available: {files.get('available')}")
                check("stepped: state files.available names fra (1 = yes)",
                      float("fra" in (files.get("available") or [])), 1.0, 0)
                nrows = len(res.get("rows") or [])
                rows, info = await check_csv_route(http, url, "fra", FRA_COLUMNS[:nrows], points)
                if rows and stepped is not None:
                    a = np.array(rows)
                    check("fra.csv: frequencies against the result (largest relative difference)",
                          float(np.max(np.abs(a[:, 0] / stepped[0] - 1))), 0.0, 1e-6)
                    check("fra.csv: gain against the result (largest difference, dB)",
                          float(np.max(np.abs(a[:, 1] - stepped[1]))), 0.0, 1e-4)
                    check("fra.csv: info names the run (1 = yes)", float(bool(info) and info.get("run") == reply["run"]),
                          1.0, 0)
            else:
                check("stepped: start accepted (fra_reply ok, 1 = yes)", 0.0, 1.0, 0)

            # ---- swept sine (method impulse, logarithmic sweep) --------------------------------------------------
            sweep_s, tail_s = 2.0, 1.0
            print(f"swept sine: logarithmic sweep {low:g} Hz to {high:g} Hz in {sweep_s:g} s, tail {tail_s:g} s, "
                  f"{args.dbfs:g} dBFS on output 1, response input 1")
            page.phases = [page.state.get("fra_phase")]
            page.playing_seen = False
            msg.update(method="impulse", sweep_s=sweep_s, tail_s=tail_s, excitation=0)
            n_imp = len(page.impulses)
            reply = await start_run(page, msg, "swept")
            active = bool(reply.get("ok"))
            if not reply.get("ok"):
                check("swept: start accepted (fra_reply ok, 1 = yes)", 0.0, 1.0, 0)
                return
            run_id = reply["run"]
            last = await follow_run(page, run_id, 60, "swept")
            active = False
            await page.wait(lambda: any(m.get("run") == run_id for m in page.impulses[n_imp:]), 5, "swept: fra_impulse")
            check_run_phases("swept", page, last, reply)
            imp = [m for m in page.impulses[n_imp:] if m.get("run") == run_id][-1]
            print("  fra_impulse: " + ", ".join(f"{k} {imp.get(k)}" for k in (
                "run", "level_dbfs", "low_hz", "high_hz", "sweep_s", "tail_s", "first_frame", "end_frame",
                "peak_frame", "sample_rate", "output", "response", "reference", "excitation")))
            check("swept: fra_impulse settings as sent (level, band, tail, excitation 0; 1 = yes)",
                  float(abs(imp.get("level_dbfs", 0) - args.dbfs) < 1e-6 and abs(imp.get("low_hz", 0) - low) < 1e-6
                        and abs(imp.get("high_hz", 0) - high) < 1e-6 and abs(imp.get("tail_s", 0) - tail_s) < 1e-6
                        and imp.get("excitation") == 0), 1.0, 0)
            # Excitation 0 is the synchronized logarithmic sweep (Section 13): its rate L = T / ln(f2 / f1) is rounded
            # so that f1 L is a whole number, and the impulse reports the length played in whole frames,
            # T = round(round(f1 T0 / ln(f2 / f1)) ln(f2 / f1) / f1 x rate) / rate, not the T0 asked for (95051 frames,
            # 1.980 s, for 2 s from 100 Hz to 10 kHz at 48 kHz; engine/src/generator.cpp, gen_sweep_frames).
            k = math.log(high / low)
            check("swept: fra_impulse sweep length (s), the synchronized sweep's", imp.get("sweep_s", math.nan),
                  round(round(low * sweep_s / k) * k / low * rate) / rate, 1e-9)
            check("swept: fra_impulse output, response and reference (0, 0, -1; 1 = as sent)",
                  float((imp.get("output"), imp.get("response"), imp.get("reference")) == (0, 0, -1)), 1.0, 0)
            check("swept: fra_impulse sample rate (Hz), the input's", imp.get("sample_rate", 0), rate, 0)
            first, end, peak = imp["first_frame"], imp["end_frame"], imp["peak_frame"]
            # Section 13.3: the synchronised sweep's impulse is kept from b = max(0.1 s, L ln(K + 1)) ahead of the
            # origin, K = min(5, floor(f2/f1)) = 5 here, for its harmonics' responses, at most what fits in the impulse
            # result with its end_frame frames after the origin: kImpulseMaxFrames = 524288 frames
            # (engine/src/results_layout.h; sweep_harmonics_before in engine/src/fra_run.cpp). That bound holds at
            # 192 kHz, where the 384000 frames kept after the origin (the delay search's window and the 1 s tail) leave
            # 140288 frames ahead for the 147928 of L ln 6 (framework_plan.md, Section 36.10); at 48 kHz it does not.
            L = round(low * sweep_s / k) / low
            kept = min(math.ceil(L * math.log(6) * rate), 524288 - end)
            check("swept: first frame, max(0.1 s, L ln 6) before the origin, at most what fits in the impulse result "
                  "(one frame)", first, -max(round(0.1 * rate), kept), 1)
            check("swept: peak inside the record (1 = yes)", float(first <= peak < end), 1.0, 0)
            # the reference keeps the estimated interface latency: the peak lies after the origin, by the acoustic path
            # and what the time stamps do not cover; 200 ms bounds any shared-mode stream
            check_between("swept: peak's time after the origin (ms)", 1000.0 * peak / rate, -2.0, 200.0)

            status, body, headers = await get(http, f"{url}/fra/impulse/{run_id}")
            check("GET /fra/impulse/{run}: HTTP status", status, 200, 0)
            x = np.frombuffer(body, dtype="<f4") if status == 200 and len(body) % 4 == 0 else np.zeros(0, "<f4")
            check("GET /fra/impulse/{run}: samples (end_frame - first_frame)", x.size, end - first, 0)
            check("GET /fra/impulse/{run}: samples not finite (count)", int(np.sum(~np.isfinite(x))), 0, 0)
            if x.size == end - first and x.size:
                check("GET /fra/impulse/{run}: strongest sample at peak_frame (frames)",
                      int(np.argmax(np.abs(x))) + first, peak, 0)
                pre = x[:max(0, min(-first, peak - first - round(0.005 * rate)))]  # before the origin and the peak
                pk_db = 20 * math.log10(max(abs(float(x[peak - first])), 1e-30))
                rms_db = 20 * math.log10(max(float(np.sqrt(np.mean(pre.astype(float) ** 2))) if pre.size else 0, 1e-30))
                print(f"  impulse: peak {pk_db:.1f} dB, rms before the origin {rms_db:.1f} dB over {pre.size} samples")
                # 20 dB: a 2 s sweep gains some 40 dB over the room's noise through this path; an impulse lost in the
                # noise would sit within about 12 dB (the largest of a few thousand Gaussian samples) of its rms
                check_at_least("swept: impulse peak over the rms before the origin (dB)", pk_db - rms_db, 20.0)
            status, wav, headers = await get(http, f"{url}/fra/impulse/{run_id}?wav=1")
            check("GET /fra/impulse/{run}?wav=1: HTTP status", status, 200, 0)
            if status == 200 and wav[:4] == b"RIFF" and wav[8:12] == b"WAVE":
                chunks, pos = {}, 12
                while pos + 8 <= len(wav):
                    cid, size = wav[pos:pos + 4], struct.unpack_from("<I", wav, pos + 4)[0]
                    chunks[cid] = (pos + 8, size)
                    pos += 8 + size + (size & 1)
                fmt = struct.unpack_from("<HHII", wav, chunks[b"fmt "][0]) if b"fmt " in chunks else (0, 0, 0, 0)
                check("WAV: float32 format, one channel, the sample rate (1 = yes)",
                      float(fmt[0] == 3 and fmt[1] == 1 and fmt[2] == rate), 1.0, 0)
                check("WAV: data bytes (4 per sample)", chunks.get(b"data", (0, 0))[1], 4 * (end - first), 0)
                if b"data" in chunks and x.size:
                    d0, dn = chunks[b"data"]
                    w = np.frombuffer(wav[d0:d0 + dn], dtype="<f4")
                    check("WAV: samples as the binary route's (largest difference)",
                          float(np.max(np.abs(w - x))) if w.size == x.size else math.inf, 0.0, 0)
            else:
                check("WAV: RIFF/WAVE header (1 = yes)", 0.0, 1.0, 0)
            status, _, _ = await get(http, f"{url}/fra/impulse/{run_id + 1000}")
            check("GET /fra/impulse/{another run}: HTTP status (not found)", status, 404, 0)

            # ---- the harmonics from the synchronised sweep (Section 13.3) ----------------------------------------
            await page.wait(lambda: any(m.get("run") == run_id for m in page.harmonics), 5, "swept: fra_harmonics")
            hm = [m for m in page.harmonics if m.get("run") == run_id]
            check("swept: fra_harmonics for the run (count)", len(hm), 1, 0)
            if hm:
                harmonics_checks(hm[-1], L, low, high, stepped_res)

            # ---- room acoustics from the swept impulse (Section 13.4) --------------------------------------------
            await page.wait(lambda: any(m.get("run") == run_id for m in page.rooms), 5, "swept: fra_room")
            rm = [m for m in page.rooms if m.get("run") == run_id]
            check("swept: fra_room for the run (count)", len(rm), 1, 0)
            if rm:
                room_checks(rm[-1], run_id, rate, low, high, tail_s)

            # ---- gates: the noise before the origin, then the page's first gate round the peak ------------------
            ms = 1000.0 / rate
            peak_ms, first_ms, end_ms = peak * ms, first * ms, end * ms
            length = 55.0  # ms, as the page's first gate: 5 ms before the peak to 50 ms after it
            n_start = first_ms + 1.0
            n_end = min(n_start + length, peak_ms - 5.0, 0.0)
            sig_start, sig_end = max(first_ms, peak_ms - 5.0), min(end_ms, peak_ms + 50.0)
            gates = []
            for rev, (what, a, b) in enumerate((("noise gate", n_start, n_end), ("gate round the peak", sig_start,
                                                                                  sig_end)), start=101):
                await page.send(type="fra", action="gate", run=run_id, revision=rev, start_ms=a, end_ms=b,
                                taper_ms=1.0, at_peak=False)
                await page.wait(lambda: rev in page.gates, 10, f"{what}: fra_gate")
                gates.append(gate_checks(what, page.gates[rev], run_id, rev, rate, a, b, low, high))
            if all(g is not None for g in gates):
                (fn, mn), (fs, msig) = gates
                band = (fs >= MID_BAND[0]) & (fs <= MID_BAND[1])
                nz = np.interp(np.log(fs[band]), np.log(fn), mn)
                diff = msig[band] - nz
                print(f"  gated magnitude, 300 Hz to 5 kHz: median {np.median(msig[band]):.1f} dB round the peak, "
                      f"{np.median(nz):.1f} dB over the noise")
                # 20 dB, as for the impulse's peak: the gated response through this path stands some 40 dB above the
                # gated noise; half is left for the room
                check_at_least("gated: median margin of the response over the gated noise, 300 Hz to 5 kHz (dB)",
                               float(np.median(diff)), 20.0)
                if stepped is not None:
                    f_st, g_st = stepped
                    sel = (f_st >= MID_BAND[0]) & (f_st <= MID_BAND[1])
                    g_gate = np.interp(np.log(f_st[sel]), np.log(fs), msig)
                    d = g_st[sel] - g_gate
                    print("  stepped gain minus gated gain at the stepped frequencies (dB): "
                          + " ".join(f"{v:.1f}" for v in d))
                    # the stepped sine keeps the room's reflections that the 55 ms gate cuts, and the two runs are
                    # seconds apart; both measure the same path in FS/FS, so their medians agree within some dB
                    check("gated against stepped: median gain difference, 300 Hz to 5 kHz (dB)",
                          float(np.median(d)), 0.0, 6.0)

            # ---- the Files page's exports of the swept run -------------------------------------------------------
            files = page.state.get("files") or {}
            print(f"  state files.available: {files.get('available')}")
            rows, info = await check_csv_route(http, url, "fra_impulse", ["time_s", "impulse"], end - first)
            if rows and x.size == len(rows):
                a = np.array(rows)
                check("fra_impulse.csv: first time (s), the first frame over the rate", a[0, 0], first / rate, 1e-9)
                check("fra_impulse.csv: values against the binary route (largest difference over the peak)",
                      float(np.max(np.abs(a[:, 1] - x)) / max(float(np.max(np.abs(x))), 1e-30)), 0.0, 1e-6)
            if gates[1] is not None:
                fs, msig = gates[1]
                rows, info = await check_csv_route(http, url, "fra_gated",
                                                   ["frequency_hz", "gain_db", "phase_deg", "unwrapped_phase_deg"],
                                                   len(fs))
                if rows and len(rows) == len(fs):
                    a = np.array(rows)
                    check("fra_gated.csv: the newest gate's frequencies (largest relative difference)",
                          float(np.max(np.abs(a[:, 0] / fs - 1))), 0.0, 1e-6)
                    check("fra_gated.csv: the newest gate's gain (largest difference, dB)",
                          float(np.max(np.abs(a[:, 1] - msig))), 0.0, 1e-4)

            # ---- a second page subscribing to the fra view gets the newest result and impulse at once -----------
            ws2 = await http.ws_connect(url + "/ws")
            page2 = Page(ws2)
            task2 = asyncio.create_task(page2.pump())
            await page2.send(type="views", scope=False, spectrum=False, spectrogram=False, fra=True)
            try:
                await page2.wait(lambda: page2.results and page2.impulses and page2.rooms, 3, "replay")
            except TimeoutError:
                pass
            check("second page: newest fra_result replayed within 3 s (its run; the stepped run's)",
                  page2.results[-1].get("run", -1) if page2.results else -1,
                  page.results[-1].get("run", -2) if page.results else -2, 0)
            check("second page: newest fra_impulse replayed within 3 s (its run; the swept run's)",
                  page2.impulses[-1].get("run", -1) if page2.impulses else -1, run_id, 0)
            check("second page: newest fra_room replayed within 3 s (its run; the swept run's)",
                  page2.rooms[-1].get("run", -1) if page2.rooms else -1, run_id, 0)
            task2.cancel()
            await ws2.close()
        finally:
            if active and not ws.closed:  # stop the excitation if the check stopped while it played
                await page.send(type="fra", action="cancel")
                await asyncio.sleep(0.5)
            task.cancel()
            await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8781)
    ap.add_argument("--dbfs", type=float, default=-16.0,
                    help="the excitation's peak level (dBFS); the built-in speaker needs it this loud to be heard")
    args = ap.parse_args()
    bindir = engine_bin()
    try:  # only one engine can run on a computer: never start a second one or stop another program's
        probe = Engine("fra-live-probe").connect()
        pid = probe.pid
        probe.close()
        print(f"an engine is already running (process {pid}); not started. Run this check when no engine runs.")
        return 2
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    logdir = Path(tempfile.mkdtemp(prefix="scm-fra-live-"))
    print(f"engine {bindir / programs.ENGINE}; logs in {logdir}")
    elog = open(logdir / "engine.txt", "w")
    glog = open(logdir / "gateway.txt", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT)
    gw = None
    try:
        t0 = time.monotonic()
        while True:  # the engine is up once its directory names it
            pid = None
            try:
                probe = Engine("fra-live-probe").connect()
                pid = probe.pid
                probe.close()
            except (EngineGone, FileNotFoundError, ValueError, OSError):
                pass
            if pid == eng.pid:
                break
            if eng.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError(f"the engine did not start; see {logdir / 'engine.txt'}")
            time.sleep(0.2)
        time.sleep(1.0)  # the streams settle
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        asyncio.run(run(args, f"http://127.0.0.1:{args.port}"))
    except (TimeoutError, RuntimeError) as e:
        FAILED.append(f"stopped early: {e}")
        print(f"  FAIL stopped early: {e}")
    finally:
        if gw is not None:
            gw.terminate()
            try:
                gw.wait(5)
            except subprocess.TimeoutExpired:
                gw.kill()
        try:
            e = Engine("fra-live-stop").connect()
            if e.pid == eng.pid:  # SHUTDOWN only to the engine this check started
                r = e.command(L.CMD_SHUTDOWN)
                print(f"engine: {r['reply']}")
            e.close()
            eng.wait(10)
        except Exception as ex:
            print(f"engine did not stop by command ({ex}); terminating it")
            eng.terminate()
        elog.close()
        glog.close()
    if not FAILED:
        shutil.rmtree(logdir, ignore_errors=True)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}; logs in {logdir}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
