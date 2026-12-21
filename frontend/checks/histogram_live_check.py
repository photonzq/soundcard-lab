"""Live check of the histogram of the samples through a gateway (notes/framework/interfaces.md, Section 29; framework
plan, Section 42), with the built-in speaker and microphone and no cable. It starts the engine (both streams in shared
mode) and the gateway, connects to the gateway's WebSocket as frontend/web/meters.js does with the histogram panel open
(the views message with meters and histogram on, the meters interval, the histogram's settings), and checks:

  1. the room alone, counting until cleared: the state's histogram fields; the messages' layout (kind 8, the channels,
     the bins, the range, the length); at most four messages a second; the samples counted per second against the
     sample rate; every channel's bins and the samples below and above the range adding up to its samples; no frame
     missed; the RMS against the mean and the deviation; the mean from the bins against the mean counted;
  2. tone 0 at --dbfs and --freq on every output, over the last second: the samples counted (ten blocks of 0.1 s and
     the block being filled); the RMS against the meters' RMS over the same second; the tone at least 6 dB over the
     room; the skewness, and the excess kurtosis against a sine with the room's noise added (from the RMS with and
     without the tone);
  3. a range of half the tone's amplitude: a third of a sine's samples above it and a third below;
  4. Hold and Clear: the held flag, the samples counted standing still while held and growing again after, Clear
     starting the count again;
  5. 4096 bins, and settings out of range refused with the reply in the state;
  6. the view off: no more messages;
  7. the gateway's processor time per second of wall time with the view off, on with 256 bins until cleared, and on
     with 4096 bins over the last ten seconds (the largest sum per message).

Each check prints its value, the reference or bound, the error and the tolerance. At the end the engine is stopped with
the SHUTDOWN command.

    python frontend/checks/histogram_live_check.py [--port 8771] [--dbfs -16] [--freq 1000] [--cpu-seconds 10]"""
import argparse
import asyncio
import json
import math
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import psutil
from aiohttp import ClientSession, WSMsgType

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from end_to_end_check import FAILED, check, check_at_least, engine_bin  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command, gateway_name  # noqa: E402

STATS = ("n", "mean", "sd", "rms", "min", "max", "skew", "exkurt", "below", "above", "full_scale", "spare")


def check_at_most(name, value, maximum):
    ok = value <= maximum
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.4g}, at most {maximum:.4g}")


def check_true(name, ok, detail=""):
    """A yes or no check, printed as value 1 or 0 against the reference 1."""
    check(name + (f" ({detail})" if detail else "") + " (1 = yes)", float(bool(ok)), 1.0, 0)


def db(x):
    return 20.0 * math.log10(x) if x > 0 else -999.0


def parse(buf, t):
    """A binary message of kind 8 (interfaces.md, Section 29) as a dict, or None for another kind."""
    if len(buf) < 32:
        return None
    kind, C, B, flags = struct.unpack_from("<4I", buf, 0)
    if kind != 8:
        return None
    x0, dx = struct.unpack_from("<2d", buf, 16)
    seq, seconds, rate, window_s, missed, _ = struct.unpack_from("<6d", buf, 32)
    chans = [dict(zip(STATS, struct.unpack_from("<12d", buf, 80 + 96 * c))) for c in range(C)]
    off = 80 + 96 * C
    need = off + 8 * C * B
    counts = np.frombuffer(buf, "<f8", C * B, off).reshape(C, B) if len(buf) >= need else None
    return {"t": t, "len": len(buf), "need": need, "C": C, "B": B, "flags": flags, "x0": x0, "dx": dx, "seq": seq,
            "seconds": seconds, "rate": rate, "window_s": window_s, "missed": missed, "ch": chans, "counts": counts}


class Page:
    """The Meters page's side of the WebSocket with the histogram panel open: the newest state, the meters messages and
    the histogram messages, each with its arrival time."""

    def __init__(self, ws):
        self.ws = ws
        self.state = None
        self.meters = []  # (arrival time, message)
        self.hist = []  # parsed kind 8 messages
        self.other_binary = 0

    async def send(self, **m):
        await self.ws.send_str(json.dumps(m))

    async def pump(self):
        async for msg in self.ws:
            t = time.monotonic()
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m.get("type") == "state":
                    self.state = m
                elif m.get("type") == "meters":
                    self.meters.append((t, m))
            elif msg.type == WSMsgType.BINARY:
                h = parse(msg.data, t)
                if h is None:
                    self.other_binary += 1
                else:
                    self.hist.append(h)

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
            await asyncio.sleep(0.02)

    def hist_since(self, t0):
        return [h for h in self.hist if h["t"] >= t0]

    def newest(self):
        return self.hist[-1] if self.hist else None

    async def settings(self, **s):
        await self.send(type="histogram", **s)


def layout_checks(label, h, C, B, lo, hi):
    check(f"{label}: kind 8 message, channels", float(h["C"]), float(C), 0)
    check(f"{label}: points, the bins", float(h["B"]), float(B), 0)
    check(f"{label}: x0, the range's low end (FS)", h["x0"], lo, 1e-15)
    check(f"{label}: dx, the bin width (FS)", h["dx"], (hi - lo) / B, 1e-15)
    check(f"{label}: length, 32 + 48 + 96 C + 8 C B (bytes)", float(h["len"]), float(32 + 48 + 96 * C + 8 * C * B), 0)


def sum_checks(label, h):
    """Each channel's bins and the samples below and above the range add up to its samples; the RMS squared is the
    mean squared plus the deviation squared; the mean from the bins' centres is within half a bin of the mean."""
    worst_sum = worst_rms = worst_mean = 0.0
    for c, s in enumerate(h["ch"]):
        n = s["n"]
        k = h["counts"][c]
        worst_sum = max(worst_sum, abs(k.sum() + s["below"] + s["above"] - n))
        if n > 0:
            worst_rms = max(worst_rms, abs(s["rms"] ** 2 - (s["mean"] ** 2 + s["sd"] ** 2)) / max(s["rms"] ** 2, 1e-300))
            inside = k.sum()
            if inside > 0 and s["below"] == 0 and s["above"] == 0:
                centres = h["x0"] + h["dx"] * (np.arange(h["B"]) + 0.5)
                worst_mean = max(worst_mean, abs(float((k * centres).sum() / inside) - s["mean"]) / h["dx"])
    check(f"{label}: bins + below + above against the samples, largest difference (count)", worst_sum, 0.0, 0)
    check(f"{label}: RMS^2 against mean^2 + deviation^2, largest relative difference", worst_rms, 0.0, 1e-9)
    check(f"{label}: mean from the bins' centres against the mean, largest difference (bins)", worst_mean, 0.0, 0.5)


def ms_mean_rms(rows):
    """The RMS over several intervals of the same length: the root of the mean of their mean squares."""
    return math.sqrt(sum(r * r for r in rows) / len(rows)) if rows else math.nan


def cpu_rate(proc, seconds):
    """The process's processor time (user + system) per second of wall time over `seconds`, as a percentage of one
    core."""
    a = proc.cpu_times()
    t0 = time.monotonic()
    time.sleep(seconds)
    b = proc.cpu_times()
    return 100.0 * ((b.user + b.system) - (a.user + a.system)) / (time.monotonic() - t0)


async def run(args, gw_pid):
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                ws = await http.ws_connect(f"http://127.0.0.1:{args.port}/ws", max_msg_size=64 * 1024 * 1024)
                break
            except OSError:
                if time.monotonic() - t0 > 15:
                    raise
                await asyncio.sleep(0.2)
        page = Page(ws)
        task = asyncio.create_task(page.pump())
        tone_on = False
        proc = psutil.Process(gw_pid)
        try:
            # What meters.js sends when it connects with the histogram panel open.
            await page.send(type="views", scope=False, spectrum=False, spectrogram=False, meters=True, histogram=True)
            await page.send(type="meters", interval_s=0.1)
            await page.settings(bins=256, lo=-1.0, hi=1.0, window_s=0, hold=False, seq=1)
            if not await page.wait(lambda: page.state is not None and page.state["engine_live"], 15):
                raise TimeoutError("the engine did not go live in the gateway's state")
            if not await page.wait(lambda: len(page.meters) >= 3 and len(page.hist) >= 2, 10):
                raise TimeoutError("no meters or histogram messages")

            print("1. the room alone (tone off), counting until cleared")
            st = page.state["histogram"]
            check_true("state: histogram bins 256, -1 to 1, until cleared, not held, seq 1, no message",
                       st["bins"] == 256 and st["lo"] == -1 and st["hi"] == 1 and st["window_s"] == 0
                       and st["hold"] is False and st["seq"] == 1 and st["message"] == "", json.dumps(st))
            m = page.meters[-1][1]
            fs = float(m["sample_rate"])
            C = len(m["channels"])
            print(f"  {C} input channel(s) at {fs:g} Hz")
            await asyncio.sleep(0.5)
            h = page.newest()
            layout_checks("room", h, C, 256, -1.0, 1.0)
            check("room: seq carried back", h["seq"], 1.0, 0)
            check("room: sample rate in the message (Hz)", h["rate"], fs, 0)
            check("room: window_s in the message (s)", h["window_s"], 0.0, 0)
            check_true("room: not held (flags bit 0 clear)", (h["flags"] & 1) == 0)
            t_a = time.monotonic()
            await asyncio.sleep(4.0)
            msgs = page.hist_since(t_a)
            a, b = msgs[0], msgs[-1]
            per_s = (len(msgs) - 1) / (b["t"] - a["t"])
            check_at_most("room: messages per second", per_s, 4.0 * 1.05)
            check_at_least("room: messages per second", per_s, 3.0)
            # The seconds counted against the wall time between two messages: each message goes when the gateway's
            # reader has caught up, within a pass or two of the engine's blocks of about 10 ms.
            check("room: seconds counted per second of wall time", (b["seconds"] - a["seconds"]) / (b["t"] - a["t"]),
                  1.0, 0.02)
            check("room: samples counted against seconds counted x rate, channel 1 (count)", b["ch"][0]["n"],
                  b["seconds"] * fs, 1e-6)
            check("room: every channel the same samples counted (largest difference, count)",
                  max(abs(s["n"] - b["ch"][0]["n"]) for s in b["ch"]), 0.0, 0)
            check("room: frames the reader missed (count)", b["missed"], 0.0, 0)
            sum_checks("room", b)
            check_true("room: smallest <= mean <= largest, all within full scale, channel 1",
                       -1 <= b["ch"][0]["min"] <= b["ch"][0]["mean"] <= b["ch"][0]["max"] <= 1,
                       f"{b['ch'][0]['min']:.4g} {b['ch'][0]['mean']:.4g} {b['ch'][0]['max']:.4g}")
            check("room: samples at or beyond full scale, channel 1 (count)", b["ch"][0]["full_scale"], 0.0, 0)
            check("room: other binary messages to a page asking for meters and histogram (count)",
                  float(page.other_binary), 0.0, 0)

            # The room's RMS over a second, for the kurtosis with the tone below.
            await page.settings(window_s=1, seq=2)
            await asyncio.sleep(1.6)
            room = page.newest()
            check("room, last second: seq carried back", room["seq"], 2.0, 0)
            room_rms = room["ch"][0]["rms"]
            print(f"  room, channel 1, the last second: RMS {db(room_rms):.1f} dB re full scale, "
                  f"excess kurtosis {room['ch'][0]['exkurt']:.2f}")

            print(f"2. tone 0 at {args.freq:g} Hz, {args.dbfs:g} dBFS on every output, over the last second")
            await page.send(type="tone", on=True, freq_hz=args.freq, dbfs=args.dbfs, channels=0xFFFFFFFF, lock_fft_bin=False)
            tone_on = True
            ok = await page.wait(lambda: page.state["tone"]["on"], 5)
            check_true("state: tone on", ok, page.state["tone"].get("message", ""))
            await asyncio.sleep(2.0)
            t_m = time.monotonic()
            await asyncio.sleep(1.05)
            h = page.newest()
            meters = [mm for t, mm in page.meters if t_m <= t <= h["t"]][-10:]
            blk = round(0.1 * fs)
            check_at_least("tone: samples counted over the last second, channel 1 (count)", h["ch"][0]["n"], 10 * blk)
            check_at_most("tone: samples counted over the last second, channel 1 (count)", h["ch"][0]["n"], 11 * blk - 1)
            sum_checks("tone", h)
            s = h["ch"][0]
            m_rms = ms_mean_rms([mm["channels"][0]["rms"] for mm in meters])
            print(f"  channel 1: RMS {db(s['rms']):.2f} dB re full scale (meters over {len(meters)} intervals "
                  f"{db(m_rms):.2f}), mean {s['mean']:.3g}, skewness {s['skew']:.3f}, excess kurtosis {s['exkurt']:.3f}")
            # The two cover nearly the same second (the meters' intervals end before the histogram's message), so
            # they differ by the room's change over a few tenths of a second.
            check("tone: RMS against the meters' RMS over the same second, channel 1 (dB)", db(s["rms"]), db(m_rms), 0.3)
            # The tone must stand well over the room for the kurtosis and the range below to test the sine's shape;
            # unweighted, through the built-in microphone, the room's rumble keeps the rise near 10 dB.
            check_at_least("tone: RMS over the room's, channel 1 (dB)", db(s["rms"]) - db(room_rms), 6.0)
            # A sine of power Ps with uncorrelated noise of power Pn: the fourth central moment is
            # 1.5 Ps^2 + 6 Ps Pn + 3 Pn^2 for Gaussian noise, so the excess kurtosis is -1.5 Ps^2 / (Ps + Pn)^2.
            pn = room_rms ** 2
            ps = max(s["rms"] ** 2 - pn, 0.0)
            k_ref = -1.5 * ps * ps / (ps + pn) ** 2
            check("tone: excess kurtosis against a sine with the room's noise, channel 1", s["exkurt"], k_ref, 0.15)
            check("tone: skewness, channel 1", s["skew"], 0.0, 0.1)

            print("3. a range of half the tone's amplitude")
            amp = math.sqrt(2.0 * ps)
            half = 0.5 * amp
            await page.settings(lo=-half, hi=half, seq=3)
            await asyncio.sleep(1.6)
            h = page.newest()
            s = h["ch"][0]
            check("range: seq carried back", h["seq"], 3.0, 0)
            check("range: x0, the range's low end (FS)", h["x0"], -half, 1e-15)
            # A sine spends acos(1/2) / pi = 1/3 of its period above half its amplitude, and as long below minus half;
            # the room's noise moves samples across the edges both ways.
            check("range: samples above, as a fraction of the samples, channel 1", s["above"] / s["n"], 1 / 3, 0.03)
            check("range: samples below, as a fraction of the samples, channel 1", s["below"] / s["n"], 1 / 3, 0.03)
            sum_checks("range", h)

            print("4. Hold and Clear, counting until cleared")
            await page.settings(lo=-1.0, hi=1.0, window_s=0, seq=4)
            await asyncio.sleep(1.0)
            t_h = time.monotonic()
            await page.settings(hold=True, seq=5)
            ok = await page.wait(lambda: page.newest()["seq"] == 5, 2)
            held = page.newest()
            check_true("hold: a message at once with seq 5", ok)
            check_true("hold: held (flags bit 0 set)", (held["flags"] & 1) == 1)
            ok = await page.wait(lambda: page.state["histogram"]["hold"] is True, 2)  # the state follows the message
            check_true("state: histogram hold true", ok)
            await asyncio.sleep(1.5)
            later = page.hist_since(held["t"] + 1e-6)
            check("hold: samples counted after 1.5 s held, change (count)",
                  (later[-1]["ch"][0]["n"] if later else held["ch"][0]["n"]) - held["ch"][0]["n"], 0.0, 0)
            check("hold: messages while held and nothing counted (count)", float(len(later)), 0.0, 0)
            t_off = time.monotonic()
            await page.settings(hold=False, seq=6)
            # the first message that arrives at least 1 s after Hold off: the newest one 1 s after it can be up to a
            # message interval older and count only part of that second (0.77 s, 36 860 samples at 48 kHz, on the Linux
            # computer at 07cef767; framework_plan.md, Section 37.5)
            ok = await page.wait(lambda: page.hist_since(t_off + 1.0), 3)
            h = page.hist_since(t_off + 1.0)[0] if ok else page.newest()
            check_true("hold off: not held (flags bit 0 clear)", (h["flags"] & 1) == 0)
            check_at_least("hold off: samples counted grew again in 1 s (count)", h["ch"][0]["n"] - held["ch"][0]["n"],
                           0.8 * fs)
            print(f"  ({time.monotonic() - t_h:.1f} s for the hold)")
            n_before = h["ch"][0]["n"]
            t_c = time.monotonic()
            await page.settings(action="clear")
            ok = await page.wait(lambda: page.hist_since(t_c + 0.05), 2)
            h = page.hist_since(t_c + 0.05)[0] if ok else page.newest()
            check_true("clear: a message after Clear", ok)
            check_at_most("clear: samples counted after Clear, first message (count)", h["ch"][0]["n"], 0.5 * fs)
            # about 1 s before Hold and 1 s after it, each short by up to a message interval and the restart's latency;
            # a count that restarted at Hold or Hold off would hold at most about 1 s
            check_at_least("clear: samples counted before Clear, 1 s before Hold and 1 s after it (count)", n_before,
                           1.5 * fs)

            print("5. 4096 bins, and settings out of range")
            await page.settings(bins=4096, seq=7)
            await asyncio.sleep(0.8)
            h = page.newest()
            layout_checks("4096 bins", h, C, 4096, -1.0, 1.0)
            sum_checks("4096 bins", h)
            # the refusals since 1f1bf938 ("arbitrary caps removed"): bins at least 1, a range within -1 to 1 FS, a
            # time of 0 s (until cleared) or more (gateway/src/histogram.cpp)
            for name, bad, reply in (
                    ("bins 0", {"bins": 0}, "bins refused: at least 1"),
                    ("range 0.5 to 0.2", {"lo": 0.5, "hi": 0.2}, "range refused: from -1 to 1 FS, its low end below "
                                                                 "its high end"),
                    ("range -2 to 1", {"lo": -2.0}, "range refused: from -1 to 1 FS, its low end below its high end"),
                    ("time -1 s", {"window_s": -1}, "time refused: until cleared (0) or the last seconds (above 0)")):
                await page.settings(**bad)
                ok = await page.wait(lambda: page.state["histogram"]["message"] == reply, 2)
                st = page.state["histogram"]
                check_true(f"refused {name}: the reply in the state, the settings kept",
                           ok and st["bins"] == 4096 and st["lo"] == -1 and st["hi"] == 1 and st["window_s"] == 0,
                           json.dumps(st))
            await page.settings(bins=256, seq=8)
            ok = await page.wait(lambda: page.state["histogram"]["message"] == "" and
                                 page.state["histogram"]["bins"] == 256, 2)
            check_true("a good setting after: the reply empty again, bins 256", ok)

            print("6. the view off")
            await page.send(type="views", scope=False, spectrum=False, spectrogram=False, meters=True, histogram=False)
            await asyncio.sleep(0.5)
            t_off = time.monotonic()
            await asyncio.sleep(1.5)
            check("view off: histogram messages in 1.5 s (count)", float(len(page.hist_since(t_off))), 0.0, 0)

            print(f"7. the gateway's processor time, {args.cpu_seconds:g} s each, tone on, meters on")
            off = await asyncio.to_thread(cpu_rate, proc, args.cpu_seconds)
            await page.send(type="views", scope=False, spectrum=False, spectrogram=False, meters=True, histogram=True)
            await page.settings(bins=256, window_s=0, seq=9)
            await asyncio.sleep(1.0)
            on256 = await asyncio.to_thread(cpu_rate, proc, args.cpu_seconds)
            await page.settings(bins=4096, window_s=10, seq=10)
            await asyncio.sleep(11.0)  # the ring of 100 blocks full
            on4096 = await asyncio.to_thread(cpu_rate, proc, args.cpu_seconds)
            h = page.newest()
            check_at_least("4096 bins, last 10 s: samples counted, channel 1 (count)", h["ch"][0]["n"], 100 * blk)
            print(f"  gateway: view off {off:.2f} %, 256 bins until cleared {on256:.2f} %, 4096 bins over the last "
                  f"10 s {on4096:.2f} % of one core; {h['len'] / 1024:.0f} KiB a message")
            check_at_most("cpu: 256 bins until cleared minus view off (% of one core)", on256 - off, 2.0)
            check_at_most("cpu: 4096 bins over the last 10 s minus view off (% of one core)", on4096 - off, 5.0)
            args.cpu = {"off": off, "on256": on256, "on4096": on4096, "bytes4096": h["len"], "rate": fs, "channels": C}
        finally:
            if tone_on:
                await page.send(type="tone", on=False)
                await asyncio.sleep(0.3)
            task.cancel()
            await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8771)
    ap.add_argument("--dbfs", type=float, default=-16.0)
    ap.add_argument("--freq", type=float, default=1000.0)
    ap.add_argument("--cpu-seconds", type=float, default=10.0)
    ap.add_argument("--json", default=None, help="write the processor times here")
    args = ap.parse_args()
    bindir = engine_bin()
    try:  # only one engine can run on a computer: never start a second one or stop another program's
        probe = Engine("histogram-check-probe")
        probe.connect()
        pid = probe.pid
        probe.close()
        print(f"an engine is already running (process {pid}); not started. Run this check when no engine runs.")
        sys.exit(2)
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    print("gateway:", gateway_name())
    logs = Path(tempfile.mkdtemp(prefix="scm-histogram-check-"))
    elog = open(logs / "engine.log", "w")
    glog = open(logs / "gateway.log", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT)
    gw = None
    try:
        time.sleep(1.5)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog,
                              stderr=subprocess.STDOUT)
        asyncio.run(run(args, gw.pid))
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
            e = Engine("histogram-check")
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
    if args.json and getattr(args, "cpu", None):
        Path(args.json).write_text(json.dumps(args.cpu, indent=1))
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
