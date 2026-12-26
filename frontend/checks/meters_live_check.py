"""Live check of the Meters page's readings through a gateway (notes/framework/interfaces.md, Sections 19 and 26.6),
with the built-in speaker and microphone and no cable. It starts the engine (both streams in shared mode) and the
gateway, connects to the gateway's WebSocket as frontend/web/meters.js does (the views message with meters on, the
interval, the harmonic setting), and checks:

  1. the state's meters fields and the meters messages with the room alone (tone off);
  2. tone 0 at --dbfs and --freq on every output: the A-weighted level rising over the room by at least 15 dB; every
     level and the rms value against the power sum of the room's own reading and the tone's coherent fundamental
     (weighted by the A or C curve at the tone); the peak at least the tone's amplitude; their consistency (peak at
     least rms, crest factor, ac rms against rms, peak to peak); Leq, the largest levels and the holds after a reset;
     the harmonic readings (the tone's frequency, the fundamental's level, the periods); the peak frequency and the
     frequency from crossings of the readout; the tone's level in the state; and the CSV of the newest interval;
  3. the interval set to 0.2 s, to 0 (the meters off) and back to 0.1 s, and the Hann window of the harmonics;
  4. the tone off: the readings falling back to the room, the holds keeping the tone until a reset and then only what
     came after it, the harmonic readings ending.

The unweighted readings (rms, peak, L_Z, L_C) are not held to the 15 dB margin: through the built-in microphone the
room's noise below a few hundred hertz, which the A weighting removes, is within a few dB of the tone in them. Each
check prints its value, the reference or bound, the error and the tolerance. At the end the engine is stopped with the
SHUTDOWN command.

    python frontend/checks/meters_live_check.py [--port 8783] [--dbfs -16] [--freq 1000]"""
import argparse
import asyncio
import csv
import io
import json
import math
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, WSMsgType

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from end_to_end_check import FAILED, check, check_at_least, engine_bin  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command, gateway_name  # noqa: E402

RISE_DB = 15.0  # the margin the tone must rise over the room, and fall again when it stops
# The analytic pole frequencies of the A and C weightings (IEC 61672-1, Annex E), as interfaces.md Section 19.1 lists.
F1, F2, F3, F4 = 20.598997, 107.65265, 737.86223, 12194.217


def check_at_most(name, value, maximum):
    ok = value <= maximum
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.4g}, at most {maximum:.4g}")


def check_true(name, ok, detail=""):
    """A yes or no check, printed as value 1 or 0 against the reference 1."""
    check(name + (f" ({detail})" if detail else "") + " (1 = yes)", float(bool(ok)), 1.0, 0)


def weighting_db(kind, f):
    """The A or C weighting at f relative to 1 kHz (dB), from the analytic curves of IEC 61672-1, Annex E; the engine
    normalises its filters to a gain of 1 at 1 kHz (interfaces.md, Section 19.1)."""
    def gain(x):
        x2 = x * x
        if kind == "a":
            return F4 ** 2 * x2 * x2 / ((x2 + F1 ** 2) * math.sqrt((x2 + F2 ** 2) * (x2 + F3 ** 2)) * (x2 + F4 ** 2))
        return F4 ** 2 * x2 / ((x2 + F1 ** 2) * (x2 + F4 ** 2))
    return 20.0 * math.log10(gain(f) / gain(1000.0))


def rms_dbfs(rms):
    """The rms value in dB re a full-scale sine, 20 log10(sqrt(2) x_rms), as the Meters page shows it (Section 19.4)."""
    return 20.0 * math.log10(math.sqrt(2.0) * rms) if rms > 0 else -999.0


def peak_dbfs(peak):
    return 20.0 * math.log10(peak) if peak > 0 else -999.0


def median(xs):
    xs = sorted(x for x in xs if x is not None and math.isfinite(x))
    if not xs:
        return math.nan
    n = len(xs)
    return xs[n // 2] if n % 2 else 0.5 * (xs[n // 2 - 1] + xs[n // 2])


def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def power_sum(*levels_db):
    """The level of uncorrelated parts together: 10 log10 of the sum of their mean squares."""
    return 10.0 * math.log10(sum(10.0 ** (x / 10.0) for x in levels_db))


def since_reset_bounds(msgs, key, pick):
    """Bounds on a hold since the reset from the intervals around it (Sections 19.1 and 19.2): the newest message's
    time integrated since the reset gives the reset's capture index; the hold is at least `pick` of `key` over the
    intervals wholly after it and at most over those from the interval that holds it on. Returns (lower, upper,
    hold) for channel 1, or None when no interval lies wholly after the reset."""
    last = msgs[-1]
    fs = float(last["sample_rate"])
    c = last["channels"][0]
    idx = last["end_index"] - round(c["leq_seconds"] * fs)
    after = [m["channels"][0][key] for m in msgs if m["first_index"] >= idx]
    around = [m["channels"][0][key] for m in msgs if m["end_index"] > idx]
    if not after:
        return None
    hold = c[{"peak": "peak_hold", "max": "max_hold", "min": "min_hold"}[key]]
    return pick(after), pick(around), hold


class Page:
    """The Meters page's side of the WebSocket: the newest state, every meters message with its arrival time, and the
    readouts (Section 18) from which the page takes the peak frequency and the frequency from crossings."""

    def __init__(self, ws):
        self.ws = ws
        self.state = None
        self.meters = []  # (arrival time, message)
        self.readouts = []  # (arrival time, message)
        self.binary = 0

    async def send(self, **m):
        await self.ws.send_str(json.dumps(m))

    async def pump(self):
        async for msg in self.ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                t = time.monotonic()
                if m.get("type") == "state":
                    self.state = m
                elif m.get("type") == "meters":
                    self.meters.append((t, m))
                elif m.get("type") == "readout":
                    self.readouts.append((t, m))
            elif msg.type == WSMsgType.BINARY:
                self.binary += 1  # the meters come as JSON; a page that shows only them asks for no binary view

    async def wait(self, cond, timeout):
        """True once cond() holds, False after the timeout."""
        t0 = time.monotonic()
        while True:
            try:
                if cond():
                    return True
            except (KeyError, TypeError, IndexError):
                pass
            if time.monotonic() - t0 > timeout:
                return False
            await asyncio.sleep(0.05)

    async def collect(self, seconds):
        """The meters messages and the readouts that arrive in the next `seconds`."""
        t0 = time.monotonic()
        await asyncio.sleep(seconds)
        return ([m for t, m in self.meters if t >= t0], [m for t, m in self.readouts if t >= t0])

    def newest(self):
        return self.meters[-1][1] if self.meters else None


def ch0(msgs, key):
    return [m["channels"][0][key] for m in msgs if m["channels"]]


def lv0(msgs, key):
    return [m["channels"][0]["levels"][key] for m in msgs if m["channels"]]


def consistency(label, msgs):
    """Checks every channel of every message holds: the readings finite, the flags of Section 19.2, peak at least rms,
    peak the larger magnitude of the maximum and the minimum, and peak to peak their difference."""
    bad_finite = bad_peak = bad_pk = bad_pp = bad_valid = 0
    worst_pk = worst_pp = 0.0
    for m in msgs:
        for c in m["channels"]:
            if not all(finite(c[k]) for k in ("rms", "mean", "ac_rms", "peak", "max", "min", "pkpk", "crest",
                                              "peak_hold", "max_hold", "min_hold", "leq_seconds", "interval_s")):
                bad_finite += 1
            if c["peak"] < c["rms"]:
                bad_peak += 1
            e = abs(c["peak"] - max(abs(c["max"]), abs(c["min"])))
            worst_pk = max(worst_pk, e)
            bad_pk += e > 1e-6
            e = abs(c["pkpk"] - (c["max"] - c["min"]))
            worst_pp = max(worst_pp, e)
            bad_pp += e > 1e-6
            bad_valid += not c["valid"]
    n = sum(len(m["channels"]) for m in msgs)
    print(f"  ({label}: {len(msgs)} messages, {n} channel rows)")
    check(f"{label}: rows with a reading not finite (count)", float(bad_finite), 0.0, 0)
    check(f"{label}: rows not valid (flag bit 0 clear; count)", float(bad_valid), 0.0, 0)
    check(f"{label}: rows with peak below rms (count)", float(bad_peak), 0.0, 0)
    check(f"{label}: peak against max(|maximum|, |minimum|), largest error (FS)", worst_pk, 0.0, 1e-6)
    check(f"{label}: peak to peak against maximum - minimum, largest error (FS)", worst_pp, 0.0, 1e-6)


async def fetch_csv(http, port):
    """The Meters page's Save CSV (/api/trace/meters.csv, Section 19.4): {row name: [channel values]}."""
    async with http.get(f"http://127.0.0.1:{port}/api/trace/meters.csv") as r:
        status = r.status
        text = await r.text()
    rows = {}
    for row in csv.reader(io.StringIO(text)):
        if row and not row[0].startswith("#"):
            rows[row[0].strip()] = row[1:]
    return status, rows


async def run(args):
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                ws = await http.ws_connect(f"http://127.0.0.1:{args.port}/ws")
                break
            except OSError:
                if time.monotonic() - t0 > 15:
                    raise
                await asyncio.sleep(0.2)
        page = Page(ws)
        task = asyncio.create_task(page.pump())
        tone_on = False
        try:
            # What meters.js sends when it connects: the views (meters only), the interval, the harmonic setting.
            await page.send(type="views", scope=False, spectrum=False, spectrogram=False, meters=True)
            await page.send(type="meters", interval_s=0.1)
            await page.send(type="meters", harmonics={"on": True, "tone": 0, "window": "periods"})
            # The peak frequency the page shows follows the main page's measurement band (Sections 18 and 19.4); the
            # room's rumble near 25 Hz can be the largest line from 20 Hz up, so the band starts at half the tone.
            await page.send(type="measure", f_lo=args.freq / 2.0)
            if not await page.wait(lambda: page.state is not None and page.state["engine_live"], 15):
                raise TimeoutError("the engine did not go live in the gateway's state")
            if not await page.wait(lambda: len(page.meters) >= 3, 10):
                raise TimeoutError("no meters messages")

            print("1. the room alone (tone off)")
            st = page.state
            check("state: meters_interval (s)", float(st["meters_interval"]), 0.1, 1e-9)
            check("state: measure f_lo, the band of the readout (Hz)", float(st["measure"]["f_lo"]), args.freq / 2.0,
                  1e-9)
            check_true("state: meters_message empty", st.get("meters_message") == "", repr(st.get("meters_message")))
            ok = await page.wait(lambda: page.state["meters_harmonics"]["active"], 3)
            h = page.state["meters_harmonics"]
            check_true("state: meters_harmonics on, tone 0, periods, active, no message",
                       ok and h["on"] is True and h["tone"] == 0 and h["window"] == "periods" and h["message"] == "",
                       json.dumps(h))
            m = page.newest()
            fs = float(m["sample_rate"])
            nch = len(m["channels"])
            print(f"  {nch} input channel(s) at {fs:g} Hz")
            check_at_least("meters: input channels", nch, 1)
            check("meters: interval_s of the message (s)", float(m["interval_s"]), 0.1, 1e-9)
            check("meters: frames of the interval, end_index - first_index", float(m["end_index"] - m["first_index"]),
                  float(round(fs * 0.1)), 0)
            check("meters: channel 1 length of the interval (s)", m["channels"][0]["interval_s"],
                  round(fs * 0.1) / fs, 1e-6)
            # The Slow levels need a few of their 1 s time constants to forget the streams' start.
            await asyncio.sleep(2.0)
            room, room_ro = await page.collect(2.0)
            consistency("room", room)
            room_rms = median(rms_dbfs(x) for x in ch0(room, "rms"))
            room_lv = {k: median(lv0(room, k)) for k in ("zf", "zs", "af", "as", "cf", "cs")}
            room_peak = median(peak_dbfs(x) for x in ch0(room, "peak"))
            print(f"  room, channel 1: rms {room_rms:.1f} dBFS, peak {room_peak:.1f} dBFS, " +
                  ", ".join(f"L_{k.upper()} {v:.1f}" for k, v in room_lv.items()))
            hr = [m["channels"][0]["harmonics"] for m in room]
            check("room: harmonic readings with the tone off (count of reading true)",
                  float(sum(bool(x and x["reading"]) for x in hr)), 0.0, 0)
            check_true("room: harmonics flag bit 1 (on) in every message", all(x and x["on"] for x in hr))
            check("binary messages to a page with only the meters view (count)", float(page.binary), 0.0, 0)

            print(f"2. tone 0 at {args.freq:g} Hz, {args.dbfs:g} dBFS on every output")
            await page.send(type="tone", on=True, freq_hz=args.freq, dbfs=args.dbfs, channels=0xFFFFFFFF, lock_fft_bin=False)
            tone_on = True
            ok = await page.wait(lambda: page.state["tone"]["on"], 5)
            check_true("state: tone on", ok, page.state["tone"].get("message", ""))
            t = page.state["tone"]
            # The output is digital: the level the engine applied is the one asked for (Section 8.5).
            check("state: tone applied_dbfs (dBFS)", float(t["applied_dbfs"] if t["applied_dbfs"] is not None
                                                           else math.nan), args.dbfs, 0.01)
            check("state: tone freq_hz (Hz)", float(t["freq_hz"]), args.freq, 1e-9)
            await asyncio.sleep(3.0)  # the Slow levels' 1 s time constant, the spectrum's average
            t_reset = time.monotonic()
            await page.send(type="meters", action="reset")
            ok = await page.wait(lambda: page.state["meters_message"] == "Leq and holds started again", 3)
            check_true("reset: state meters_message 'Leq and holds started again'", ok,
                       repr(page.state["meters_message"]))
            await asyncio.sleep(0.35)  # the reset reaches the engine within an interval or two
            on, on_ro = await page.collect(3.0)
            consistency("tone on", on)
            on_rms = median(rms_dbfs(x) for x in ch0(on, "rms"))
            on_peak = median(peak_dbfs(x) for x in ch0(on, "peak"))
            levels = {k: median(lv0(on, k)) for k in ("zf", "zs", "af", "as", "cf", "cs")}
            print(f"  tone, channel 1: rms {on_rms:.1f} dBFS, peak {on_peak:.1f} dBFS, " +
                  ", ".join(f"L_{k.upper()} {v:.1f}" for k, v in levels.items()))

            # The harmonic readings of Section 26.6: the tone's frequency is the generator's own (output side), the
            # fundamental's level is read coherently from the input and leaves out the room's noise away from the
            # tone, so it serves as the tone's own level at the microphone below.
            hs = [m["channels"][0]["harmonics"] for m in on]
            reads = [x for x in hs if x and x["reading"]]
            fund = median(x["level_dbfs"] for x in reads)
            print(f"  the tone's fundamental at the microphone, coherent: {fund:.1f} dB re a full-scale sine")
            check_at_least("tone on: rise of L_AF over the room (dB)", levels["af"] - room_lv["af"], RISE_DB)
            check_at_least("tone on: rise of L_AS over the room (dB)", levels["as"] - room_lv["as"], RISE_DB)
            check_at_least("tone on: the fundamental over the room's L_AF (dB)", fund - room_lv["af"], RISE_DB)
            # Each reading with the tone is the room's reading and the tone's level, weighted at the tone's frequency,
            # added as mean squares (the two are uncorrelated). The room moves between the two windows, hence 1 dB;
            # a Slow level carries a burst of the room for seconds, hence 1.5 dB for those.
            check("tone on: rms level against room (+) fundamental (dB)", on_rms, power_sum(room_rms, fund), 1.0)
            for k in ("zf", "zs", "af", "as", "cf", "cs"):
                w = 0.0 if k[0] == "z" else weighting_db(k[0], args.freq)
                check(f"tone on: L_{k.upper()} against room (+) fundamental{'' if not w else f' {w:+.2f} dB'} (dB)",
                      levels[k], power_sum(room_lv[k], fund + w), 1.5 if k[1] == "s" else 1.0)
            # A sine of level L (dB re a full-scale sine) has the amplitude 10^(L/20) FS; with the room added, the
            # largest magnitude in an interval of a hundred periods is at least about that.
            check_at_least("tone on: peak (dBFS) minus the fundamental's amplitude (dB)", on_peak - fund, -0.5)
            nulls = sum(v is None for m in on for c in m["channels"][:1] for v in c["levels"].values())
            check("tone on: channel 1 levels null (no signal; count)", float(nulls), 0.0, 0)
            check("tone on: crest factor of channel 1, median, within 1.2 to 3", median(ch0(on, "crest")), 2.1, 0.9)
            crest_err = max(abs(c["crest"] - c["peak"] / c["rms"]) for m in on for c in m["channels"] if c["rms"] > 0)
            check("tone on: crest factor against peak / rms, largest error", crest_err, 0.0, 1e-4)
            check("tone on: ac rms against rms, channel 1, median (dB)",
                  median(rms_dbfs(a) - rms_dbfs(b) for a, b in zip(ch0(on, "ac_rms"), ch0(on, "rms"))), 0.0, 0.2)
            # L_ZF is the rms level with the Fast time weighting (Section 19.1): for a steady signal the two agree.
            check("tone on: L_ZF against the rms level, median (dB)", levels["zf"] - on_rms, 0.0, 0.5)
            clipped = sum(c["clipped"] for m in on for c in m["channels"])
            check("tone on: rows with a sample at full scale (count)", float(clipped), 0.0, 0)

            # Leq, the largest levels and the holds since the reset (Sections 19.1 and 19.2).
            last = on[-1]["channels"][0]
            elapsed = time.monotonic() - t_reset
            check_at_most("since the reset: time integrated, newest message (s), at most the time since the reset",
                          last["leq_seconds"], elapsed + 0.3)
            first = on[0]
            d_idx = (on[-1]["end_index"] - first["end_index"]) / fs
            check("since the reset: time integrated grows with the capture index (s)",
                  last["leq_seconds"] - first["channels"][0]["leq_seconds"], d_idx, 1e-3)
            check("since the reset: L_Zeq against the median L_ZF (dB)", last["levels"]["zeq"], levels["zf"], 1.0)
            check("since the reset: L_Aeq against the median L_AF (dB)", last["levels"]["aeq"], levels["af"], 1.0)
            check("since the reset: L_Ceq against the median L_CF (dB)", last["levels"]["ceq"], levels["cf"], 1.0)
            for k in ("zf", "af", "cf"):
                check_at_least(f"since the reset: L_{k.upper()}max - largest L_{k.upper()} seen (dB)",
                               last["levels"][k + "max"] - max(lv0(on, k)), -0.01)
            since = [m for t, m in page.meters if t >= t_reset]
            for key, pick, word in (("peak", max, "peak"), ("max", max, "maximum"), ("min", min, "minimum")):
                b = since_reset_bounds(since, key, pick)
                if b is None:
                    check_true(f"since the reset: {word} hold, an interval wholly after the reset", False)
                    continue
                lo, hi, hold = (b if pick is max else (b[1], b[0], b[2]))
                print(f"  {word} hold {hold:.6g} FS; intervals wholly after the reset {b[0]:.6g}, "
                      f"from the one holding it {b[1]:.6g}")
                check_true(f"since the reset: {word} hold between the intervals after the reset and those from it",
                           lo - 1e-7 <= hold <= hi + 1e-7)

            check_at_least("harmonics: intervals with a reading (share)", len(reads) / max(len(hs), 1), 0.8)
            if reads:
                check("harmonics: the tone's frequency, largest error (Hz)",
                      max(abs(x["freq_hz"] - args.freq) for x in reads), 0.0, 1e-3)
                check_at_most("harmonics: fundamental level minus the rms level, median (dB)", fund - on_rms, 0.1)
                n_int = round(fs * 0.1)
                check("harmonics: periods used (whole periods in the interval)",
                      float(median(x["periods"] for x in reads)), float(math.floor(n_int / fs * args.freq)), 0)
                check_true("harmonics: THD and phase finite",
                           all(finite(x["thd_db"]) and finite(x["phase_deg"]) for x in reads))
            else:
                check_true("harmonics: a reading with the tone on", False)

            # The readout's peak frequency and frequency from crossings, which the Meters page shows (Section 19.4).
            f1 = [r["measurements"]["spectrum"][0]["f1_hz"] for r in on_ro
                  if r["measurements"]["spectrum"] and r["measurements"]["spectrum"][0]]
            fx = [r["measurements"]["waveform"][0]["freq_hz"] for r in on_ro
                  if r["measurements"]["waveform"] and r["measurements"]["waveform"][0]]
            fl = [p["level_dbfs"] for r in on_ro for p in r.get("peaks", []) if p["channel"] == 0]
            check_at_least("readout: messages in 3 s", len(on_ro), 5)
            check("readout: peak frequency of channel 1, median (Hz)", median(f1), args.freq, 3.0)
            check("readout: frequency from crossings of channel 1, median (Hz)", median(fx), args.freq, 3.0)
            # The spectrum's peak level and the coherent fundamental both measure the tone alone.
            check("readout: spectrum peak level of channel 1 against the meters' fundamental (dB)", median(fl), fund,
                  0.5)

            # The CSV of the newest interval (Section 19.4): its values are those of one of the intervals the page
            # received around the request.
            t_csv = time.monotonic()
            status, rows = await fetch_csv(http, args.port)
            await asyncio.sleep(0.3)
            near = [m["channels"][0] for t, m in page.meters if t_csv - 0.5 <= t <= t_csv + 0.3]
            check("CSV: HTTP status", float(status), 200.0, 0)
            # While the peaks are read between the samples (the state's meters_peaks other than "samples"; plan
            # Section 155.11) the CSV names the readings the method changes "true ...".
            true_peaks = page.state.get("meters_peaks", "samples") != "samples"
            peak_row = "true peak (FS)" if true_peaks else "peak (FS)"
            check_true(f"CSV: the peak's row named as the method in force asks ('{peak_row}')", peak_row in rows,
                       repr(page.state.get("meters_peaks")))
            try:
                for row, key, lvl in (("rms (FS)", "rms", False), (peak_row, "peak", False),
                                      ("L_ZF (dB re a full-scale sine)", "zf", True)):
                    v = float(rows[row][0])
                    vals = [c["levels"][key] if lvl else c[key] for c in near]
                    err = min(abs(v - x) / max(abs(x), 1e-12) for x in vals) if vals else math.inf
                    print(f"  CSV {row}: {rows[row][0]}")
                    check(f"CSV: {row} of channel 1 against the nearest interval received (relative)", err, 0.0, 1e-4)
                check_true("CSV: harmonics rows present", "harmonics: the tone's frequency (Hz)" in rows)
            except (KeyError, IndexError, ValueError) as e:
                check_true(f"CSV: rows 'rms (FS)', '{peak_row}' and 'L_ZF (dB re a full-scale sine)' readable",
                           False, repr(e))

            print("3. the interval and the harmonic window")
            leq_before = page.newest()["channels"][0]["leq_seconds"]
            await page.send(type="meters", interval_s=0.2)
            ok = await page.wait(lambda: page.state["meters_interval"] == 0.2, 3)
            check("interval 0.2: state meters_interval (s)", float(page.state["meters_interval"]), 0.2, 1e-9)
            check_true("interval 0.2: state meters_message empty", page.state["meters_message"] == "",
                       repr(page.state["meters_message"]))
            await asyncio.sleep(0.5)
            msgs, _ = await page.collect(1.5)
            msgs = [m for m in msgs if abs(m["interval_s"] - 0.2) < 1e-9]
            check_at_least("interval 0.2: messages in 1.5 s", len(msgs), 5)
            if msgs:
                m = msgs[-1]
                check("interval 0.2: frames of the interval", float(m["end_index"] - m["first_index"]),
                      float(round(fs * 0.2)), 0)
                check("interval 0.2: channel 1 length of the interval (s)", m["channels"][0]["interval_s"],
                      round(fs * 0.2) / fs, 1e-6)
                # Code 80 leaves Leq, the largest levels and the holds running (Section 19.3).
                check_at_least("interval 0.2: time integrated went on (s)",
                               m["channels"][0]["leq_seconds"] - leq_before, 1.5)
            await page.send(type="meters", interval_s=0)
            ok = await page.wait(lambda: page.state["meters_interval"] == 0, 3)
            check("interval 0: state meters_interval (s)", float(page.state["meters_interval"]), 0.0, 0)
            ok = await page.wait(lambda: not page.state["meters_harmonics"]["active"], 3)
            check_true("interval 0: harmonics no longer active in the state", ok)
            await asyncio.sleep(0.5)
            msgs, _ = await page.collect(1.5)
            check("interval 0: meters messages in 1.5 s (the meters off)", float(len(msgs)), 0.0, 0)
            await page.send(type="meters", interval_s=0.1)
            ok = await page.wait(lambda: page.state["meters_interval"] == 0.1, 3)
            check("interval 0.1 again: state meters_interval (s)", float(page.state["meters_interval"]), 0.1, 1e-9)
            ok = await page.wait(lambda: page.state["meters_harmonics"]["active"], 3)
            check_true("interval 0.1 again: harmonics active again in the state", ok)
            msgs, _ = await page.collect(1.5)
            check_at_least("interval 0.1 again: meters messages in 1.5 s", len(msgs), 8)

            await page.send(type="meters", harmonics={"on": True, "tone": 0, "window": "hann"})
            ok = await page.wait(lambda: page.state["meters_harmonics"]["window"] == "hann", 3)
            check_true("Hann: state meters_harmonics window 'hann'", ok)
            await asyncio.sleep(0.6)
            msgs, _ = await page.collect(1.5)
            reads = [m["channels"][0]["harmonics"] for m in msgs]
            reads = [x for x in reads if x and x["reading"]]
            check_at_least("Hann: intervals with a reading", len(reads), 5)
            if reads:
                check("Hann: periods (0 for Hann)", float(max(x["periods"] for x in reads)), 0.0, 0)
                # The tone's level at the microphone drifts by several tenths of a dB over the seconds since the
                # whole-period reading (people and objects moving in the room), so the Hann reading is held against
                # L_AF of the same intervals, the room's A-weighted level added as above.
                hann = median(x["level_dbfs"] for x in reads)
                print(f"  Hann fundamental {hann:.2f} dB re a full-scale sine; whole periods earlier {fund:.2f}")
                check("Hann: L_AF of the same intervals against room (+) the Hann fundamental (dB)",
                      median(lv0(msgs, "af")), power_sum(room_lv["af"], hann + weighting_db("a", args.freq)), 1.0)
            await page.send(type="meters", harmonics={"on": True, "tone": 0, "window": "periods"})
            await page.wait(lambda: page.state["meters_harmonics"]["window"] == "periods", 3)

            print("4. tone off")
            hold_before = page.newest()["channels"][0]["peak_hold"]
            await page.send(type="tone", on=False)
            ok = await page.wait(lambda: not page.state["tone"]["on"], 5)
            check_true("state: tone off", ok)
            tone_on = not ok
            await asyncio.sleep(2.0)
            off, _ = await page.collect(2.0)
            consistency("tone off", off)
            off_rms = median(rms_dbfs(x) for x in ch0(off, "rms"))
            off_lv = {k: median(lv0(off, k)) for k in ("zf", "af", "cf")}
            print(f"  tone off, channel 1: rms {off_rms:.1f} dBFS, " +
                  ", ".join(f"L_{k.upper()} {v:.1f}" for k, v in off_lv.items()))
            check_at_least("tone off: fall of L_AF (dB)", levels["af"] - off_lv["af"], RISE_DB)
            # The unweighted readings fall back to the room's, by the tone's share of the power sum above. The room's
            # own level moves by a dB or two from one window to the next (voices, keys, a fan), hence 3 dB.
            check("tone off: rms level back to the room's (dB)", off_rms, room_rms, 3.0)
            for k in ("zf", "af", "cf"):
                check(f"tone off: L_{k.upper()} back to the room's (dB)", off_lv[k], room_lv[k], 3.0)
            hs = [m["channels"][0]["harmonics"] for m in off]
            check("tone off: harmonic readings (count of reading true)",
                  float(sum(bool(x and x["reading"]) for x in hs)), 0.0, 0)
            a = off[-1]["channels"][0]
            check_at_least("tone off: peak hold keeps the tone's peak until a reset (FS)",
                           a["peak_hold"] - hold_before, 0.0)
            check_at_least("tone off: L_AFmax keeps the tone's level until a reset (dB)",
                           a["levels"]["afmax"] - levels["af"], 0.0)
            t_reset = time.monotonic()
            await page.send(type="meters", action="reset")
            await asyncio.sleep(0.5)
            after, _ = await page.collect(1.0)
            if after:
                a = after[-1]["channels"][0]
                since = [m for t, m in page.meters if t >= t_reset]
                b = since_reset_bounds(since, "peak", max)
                if b is None:
                    check_true("tone off, after a reset: an interval wholly after the reset", False)
                else:
                    print(f"  peak hold {b[2]:.6g} FS (the tone's {hold_before:.6g}); intervals wholly after the "
                          f"reset {b[0]:.6g}, from the one holding it {b[1]:.6g}")
                    check_true("tone off, after a reset: peak hold between the intervals after the reset and those "
                               "from it", b[0] - 1e-7 <= b[2] <= b[1] + 1e-7)
                # The largest Fast level since the reset is at least every Fast level read at an interval's end
                # after it; a transient in the room may still bring it near the tone's, so it has no upper bound.
                idx = after[-1]["end_index"] - round(a["leq_seconds"] * fs)
                ends = [m["channels"][0]["levels"]["af"] for m in since if m["end_index"] > idx]
                check_at_least("tone off, after a reset: L_AFmax - largest L_AF at an interval's end since (dB)",
                               a["levels"]["afmax"] - max(ends), -0.01)
                # Without the reset L_Aeq would hold several seconds of the tone and lie within about 2 dB of its
                # level; with it, only the room's second and a half.
                check_at_least("tone off, after a reset: fall of L_Aeq below the tone's L_AF (dB)",
                               levels["af"] - a["levels"]["aeq"], 10.0)
                check_at_most("tone off, after a reset: time integrated (s)", a["leq_seconds"], 1.6)
            else:
                check_true("tone off, after a reset: meters messages", False)

            await page.send(type="meters", harmonics={"on": False, "tone": 0, "window": "periods"})
            ok = await page.wait(lambda: not page.state["meters_harmonics"]["active"]
                                 and not page.state["meters_harmonics"]["on"], 3)
            check_true("harmonics off: state on and active false", ok, json.dumps(page.state["meters_harmonics"]))
            await asyncio.sleep(0.4)
            msgs, _ = await page.collect(0.6)
            check_true("harmonics off: flag bit 1 clear in the messages",
                       bool(msgs) and not any(m["channels"][0]["harmonics"]["on"] for m in msgs))
        finally:
            if tone_on:
                try:
                    await page.send(type="tone", on=False)
                    await asyncio.sleep(0.3)
                except Exception:  # noqa: BLE001 - the gateway may be gone; the engine's shutdown stops the tone
                    pass
            task.cancel()
            await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8783)
    ap.add_argument("--dbfs", type=float, default=-16.0)
    ap.add_argument("--freq", type=float, default=1000.0)
    args = ap.parse_args()
    bindir = engine_bin()
    try:  # only one engine can run on a computer: never start a second one or stop another program's
        probe = Engine("meters-check-probe")
        probe.connect()
        pid = probe.pid
        probe.close()
        print(f"an engine is already running (process {pid}); not started. Run this check when no engine runs.")
        sys.exit(2)
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    print("gateway:", gateway_name())
    logs = Path(tempfile.mkdtemp(prefix="scm-meters-check-"))
    elog = open(logs / "engine.log", "w")
    glog = open(logs / "gateway.log", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT)
    gw = None
    try:
        time.sleep(1.5)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog,
                              stderr=subprocess.STDOUT)
        asyncio.run(run(args))
    except Exception as e:  # noqa: BLE001 - a run that stops early counts as a failed check
        FAILED.append(f"run stopped: {e!r}")
        print(f"  FAIL run stopped: {e!r}")
    finally:
        if gw is not None:
            gw.terminate()
            try:
                gw.wait(5)
            except subprocess.TimeoutExpired:
                gw.kill()
        try:
            e = Engine("meters-check")
            e.connect()
            if e.pid == eng.pid:  # SHUTDOWN only to the engine this check started
                e.command(L.CMD_SHUTDOWN)
            e.close()
        except (EngineGone, FileNotFoundError, ValueError, OSError):
            pass
        try:
            eng.wait(10)
        except subprocess.TimeoutExpired:
            eng.kill()
        print("logs in", logs)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
