"""End-to-end check of the lock-in (notes/framework/interfaces.md, Section 16) through the gateway: starts the engine
(both streams in shared mode) and the gateway, connects to the gateway's WebSocket as the page does, and checks the
"lockin" messages, the lock-in stream's binary frames (kind 4), the history across a demodulator that raises the
output rate (the frames' capture time going on, Save CSV keeping the frames from before) and the replies to the page's
lock-in actions. Without --silent it also plays a quiet tone from the speakers to the microphone for about ten
seconds and checks a demodulator referenced to the generator tone (its rise with the tone on, the phase after
auto-phase), a PLL locking onto the tone, and a demodulator referenced to that PLL. At the end the engine is
stopped with the SHUTDOWN command. Each check prints its value, the reference, the error and the tolerance.

    python frontend/checks/lockin_end_to_end_check.py [--silent] [--port 8768] [--dbfs -30] [--freq 1500]"""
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
from aiohttp import ClientSession, WSMsgType

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from end_to_end_check import FAILED, check, check_at_least, engine_bin  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402

HEADER = struct.Struct("<IIIIdd")


class Page:
    def __init__(self, ws):
        self.ws = ws
        self.state = self.snap = None
        self.snaps = 0
        self.frames = []  # (x0, dx, channels x points)

    async def send(self, **m):
        await self.ws.send_str(json.dumps(m))

    async def pump(self):
        async for msg in self.ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m["type"] == "state":
                    self.state = m
                elif m["type"] == "lockin":
                    self.snap = m
                    self.snaps += 1
            elif msg.type == WSMsgType.BINARY:
                kind, ch, pts, flags, x0, dx = HEADER.unpack_from(msg.data)
                if kind == 4:
                    self.frames.append((x0, dx, np.frombuffer(msg.data, dtype="<f4", offset=32).reshape(ch, pts)))

    async def wait(self, cond, timeout, what):
        t0 = time.monotonic()
        while not cond():
            if time.monotonic() - t0 > timeout:
                raise TimeoutError(what)
            await asyncio.sleep(0.05)

    async def message_after(self, **m):
        """Send a lock-in action and return the gateway's message about it (the next state message that differs)."""
        old = self.state["lockin"]["message"] if self.state else None
        n0 = self.snaps
        await self.send(type="lockin", **m)
        await self.wait(lambda: self.state["lockin"]["message"] != old or self.snaps > n0 + 20, 5, "lock-in reply")
        return self.state["lockin"]["message"]

    async def settled(self, j, timeout):
        await self.wait(lambda: self.snap is not None and self.snap["demods"][j]["settled"], timeout,
                        f"demodulator {j + 1} settled")
        n0 = self.snaps
        await self.wait(lambda: self.snaps >= n0 + 2, 3, "fresh snapshot")
        return self.snap["demods"][j]


async def history_across_rates(page, http, args):
    """A demodulator switched on that raises the output rate, then off again: the frames' time (capture time) goes on
    across both new streams, and the gateway's history for Save CSV keeps the frames from before each (interfaces.md,
    Section 16.2)."""
    print("demodulator 4 on with tau 1 ms (a higher output rate), then off again")
    page.frames.clear()
    await asyncio.sleep(1.0)
    before = list(page.frames)
    t_switch = before[-1][0] + before[-1][2].shape[1] * before[-1][1] if before else float("nan")
    await page.message_after(action="set", index=3, rate=100, settings=dict(DEMOD, tau=0.001))
    await asyncio.sleep(1.5)
    rate_hi = page.snap["demods"][3]["rate"] if page.snap["demods"][3]["enabled"] else float("nan")
    check_at_least("demodulator 4 on: the output rate rose above 100 Sa/s (Sa/s)", rate_hi, 200.0)
    await page.message_after(action="off", index=3)
    await asyncio.sleep(1.5)
    fr = list(page.frames)
    back = sum(1 for a, b in zip(fr, fr[1:]) if b[0] < a[0] + (a[2].shape[1] - 1) * a[1] - 1e-9)
    check("across the two rate changes: frames whose time went back (messages)", float(back), 0.0, 0)
    spacings = sorted({round(1.0 / f[1]) for f in fr})
    check("across the two rate changes: two output rates among the frames (count)", float(len(spacings)), 2.0, 0)
    gaps = [b[0] - (a[0] + a[2].shape[1] * a[1]) for a, b in zip(fr, fr[1:])]
    check("across the two rate changes: the longest pause between messages (s)", max(gaps) if gaps else 0.0, 0.0, 0.5)
    pre = np.concatenate([f[2] for f in before], axis=1) if before else np.zeros((16, 0))
    check("before the switch: demodulator 4's frames NaN (values that are not NaN)",
          float(np.count_nonzero(np.isfinite(pre[6:8]))), 0.0, 0)
    async with http.get(f"http://127.0.0.1:{args.port}/api/trace/lockin_stream.csv") as resp:
        body = await resp.text()
    lines = body.splitlines()
    info = json.loads(next(ln for ln in lines if ln.startswith("# info: "))[len("# info: "):])
    head = next(i for i, ln in enumerate(lines) if ln.startswith("time_s,"))
    cols = lines[head].split(",")
    rows = [ln.split(",") for ln in lines[head + 1:] if ln]
    times = [float(r[0]) for r in rows]
    check("Save CSV: the time basis is capture time (1 = yes)", float("capture" in info.get("time_basis", "")), 1.0, 0)
    check("Save CSV: columns of demodulators 1 and 4 (1 = yes)", float({"X1", "Y1", "X4", "Y4"} <= set(cols)), 1.0, 0)
    check("Save CSV: frames from before the switch kept (1 = yes)", float(bool(times) and times[0] < t_switch), 1.0, 0)
    c4 = cols.index("X4") if "X4" in cols else None
    n4 = sum(1 for r in rows if c4 is not None and r[c4] != "")
    check_at_least("Save CSV: demodulator 4's values while it was on (frames)", float(n4), 0.5 * rate_hi)
    check("Save CSV: demodulator 4 off at the download (1 = yes)",
          float(info.get("demodulators", {}).get("4", {}).get("on") is False), 1.0, 0)
    check("Save CSV: times never go back (frames)", float(sum(1 for a, b in zip(times, times[1:]) if b < a)), 0.0, 0)
    print(f"  output rate with demodulator 4 on {rate_hi:g} Sa/s; CSV {len(rows)} frames from {times[0]:.3f} s, "
          f"demodulator 4 from {info['demodulators']['4']['first_s']:.3f} to {info['demodulators']['4']['last_s']:.3f} s"
          if times and "4" in info.get("demodulators", {}) else "  CSV without demodulator 4")


DEMOD = {"input": "single", "a": 0, "b": 1, "ref": "oscillator", "ref_index": 0, "freq_hz": 1000.0, "harmonic": 1,
         "phase_deg": 0.0, "poles": 4, "tau": 0.05, "periods": 1, "ratio_to": -1, "window": 0.5}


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
        await page.send(type="views", scope=False, spectrum=False, spectrogram=False, lockin=True)
        await page.wait(lambda: page.state is not None and page.state["engine_live"], 15, "engine live")
        check("state carries the lock-in settings (1 = yes)", float("lockin" in page.state), 1.0, 0)
        print("demodulator 1: fixed oscillator at", args.freq, "Hz on input 1, 4 poles, tau 50 ms, 100 Sa/s")
        msg = await page.message_after(action="set", index=0, rate=100, settings=dict(DEMOD, freq_hz=args.freq))
        print("  gateway:", msg)
        check("set: demodulator 1 on in the state (1 = yes)", float(page.state["lockin"]["demods"][0]["on"]), 1.0, 0)
        d = await page.settled(0, 5)
        check("snapshot: demodulator 1 enabled (1 = yes)", float(d["enabled"]), 1.0, 0)
        check("snapshot: reference frequency (Hz)", d["ref_hz"], args.freq, 1e-9)
        check("snapshot: output rate (Sa/s)", d["rate"], 100.0, 1e-9)
        tau, n = 0.05, 4  # ENBW of n poles: Gamma(n - 1/2) / (4 sqrt(pi) Gamma(n) tau)
        enbw = math.gamma(n - 0.5) / (4 * math.sqrt(math.pi) * math.gamma(n) * tau)
        # with the bank's two means before each output (Section 16.7) the noise bandwidth is a little below the
        # filter's own; the snapshot and the reply to the set give the same figure
        check("snapshot: ENBW (Hz), as the reply to the set", d["enbw"], page.state["lockin"]["demods"][0]["enbw"],
              1e-9 * enbw)
        check("snapshot: ENBW with the means below the filter's own by less than 1 % (%)",
              min(max(100.0 * (1.0 - d["enbw"] / enbw), 0.0), 1.0), 100.0 * (1.0 - d["enbw"] / enbw), 0.0)
        check("state: the means before each output (2 by default)", float(page.state["lockin"]["means"]), 2.0, 0)
        page.frames.clear()
        await asyncio.sleep(2.0)
        fr = list(page.frames)
        pts = sum(f[2].shape[1] for f in fr)
        check_at_least("stream: frames in 2 s at 100 Sa/s", pts, 150)
        if fr:
            # X and Y of the 8 demodulators, then four values of each of the 2 PLLs (interfaces.md, Section 16.2)
            check("stream: channels (X and Y of 8 demodulators, then 4 of each of 2 PLLs)", fr[0][2].shape[0], 24, 0)
            check("stream: frame interval (s)", fr[0][1], 0.01, 1e-12)
            gaps = [round((b[0] - (a[0] + a[2].shape[1] * a[1])) / a[1]) for a, b in zip(fr, fr[1:])]
            check("stream: frames missing between messages", float(sum(abs(g) for g in gaps)), 0.0, 0)
            last = np.concatenate([f[2] for f in fr], axis=1)
            check("stream: demodulators 2 to 8 off, NaN in their columns (values that are not NaN)",
                  float(np.count_nonzero(np.isfinite(last[2:16]))), 0.0, 0)
            check("stream: both PLLs off, NaN in their 8 columns (values that are not NaN)",
                  float(np.count_nonzero(np.isfinite(last[16:24]))), 0.0, 0)
        await history_across_rates(page, http, args)
        if not args.silent:
            print(f"tone {args.freq} Hz at {args.dbfs} dBFS on output 1; demodulator 2 referenced to generator tone 1")
            await page.message_after(action="set", index=1, rate=100,
                                     settings=dict(DEMOD, ref="generator", ref_index=0))
            await page.settled(1, 5)
            off = (await page.settled(0, 5))["r"]  # the fixed oscillator at the same frequency, before the tone
            await page.send(type="tone", on=True, freq_hz=args.freq, dbfs=args.dbfs, channels=0xFFFFFFFF)
            await page.wait(lambda: page.state["tone"]["on"], 5, "tone on")
            await asyncio.sleep(1.0)
            on = (await page.settled(1, 5))
            print(f"  R with the tone off {20 * math.log10(max(off, 1e-12)):.1f} dBFS, on "
                  f"{20 * math.log10(max(on['r'], 1e-12)):.1f} dBFS, reference {on['ref_hz']:.6g} Hz")
            check_at_least("generator reference: rise of R with the tone on (dB)", 20 * math.log10(on["r"] / off), 20.0)
            check("generator reference: no 'reference missing' flag (1 = absent)", float(not on["ref_missing"]), 1.0, 0)
            osc = page.snap["demods"][0]
            check("fixed oscillator against the generator reference: R (dB)", 20 * math.log10(osc["r"] / on["r"]),
                  0.0, 1.0)
            msg = await page.message_after(action="autophase", index=1)
            print("  gateway:", msg)
            await asyncio.sleep(0.6)
            d = await page.settled(1, 5)
            check("after auto-phase: theta (deg)", math.degrees(d["phase"]), 0.0, 5.0)
            print("PLL 1 on input 1, starting 1 % off the tone; demodulator 3 referenced to PLL 1")
            msg = await page.message_after(action="pll_set", index=0, settings={
                # lock limit 0.5 rad rms: through a noisy room the phase error of a -57 dBFS tone stays between
                # 0.12 and 0.42 rad rms while the frequency is right (the user lowered it from 0.05)
                "channel": 0, "f_start": args.freq * 1.01, "bandwidth": 10.0, "lock_limit": 0.5,
                "min_amplitude": 1e-4})
            print("  gateway:", msg)
            for _ in range(20):  # the PLL's state every half second until it locks
                await asyncio.sleep(0.5)
                q = page.snap["plls"][0]
                print(f"    PLL: locked {q['locked']}, {q['freq_hz']:.4f} Hz, phase error {q['phase_err']:.3g} rad rms, "
                      f"amplitude {q['amplitude']:.3g}")
                if q["locked"]:
                    break
            check("PLL locked within 10 s (1 = yes)", float(page.snap["plls"][0]["locked"]), 1.0, 0)
            await asyncio.sleep(1.0)
            q = page.snap["plls"][0]
            print(f"  PLL: {q['freq_hz']:.6f} Hz, phase error {q['phase_err']:.3g} rad rms")
            # the output and input clocks of the two devices may differ by up to about 100 ppm
            # 0.5 Hz: through a noisy room the locked loop's frequency wanders by a few tenths of a hertz
            check("PLL frequency (Hz)", q["freq_hz"], args.freq, 0.5)
            # PLL 1 in the stream's frames (interfaces.md, Section 16.2): its frequency as f_hi + f_lo in channels 16
            # and 17, its lock in 18, its phase error (rad rms) in 19; PLL 2, off, NaN in 20 to 23
            page.frames.clear()
            await asyncio.sleep(1.0)
            fr = list(page.frames)
            check_at_least("stream with PLL 1 locked: frames in 1 s", sum(f[2].shape[1] for f in fr), 1)
            if fr:
                last = np.concatenate([f[2] for f in fr], axis=1).astype(np.float64)[:, -1]
                check("stream, PLL 1: f_hi + f_lo in the last frame (Hz)", last[16] + last[17], args.freq, 0.5)
                check("stream, PLL 1: f_hi + f_lo against the snapshot's frequency (Hz)", last[16] + last[17],
                      page.snap["plls"][0]["freq_hz"], 0.5)
                check("stream, PLL 1: lock in the last frame (1 = locked)", last[18], 1.0, 0)
                check("stream, PLL 1: phase error under the lock limit of 0.5 rad rms (1 = yes)",
                      float(np.isfinite(last[19]) and last[19] < 0.5), 1.0, 0)
                check("stream, PLL 2 off: NaN in its 4 columns (values that are not NaN)",
                      float(np.count_nonzero(np.isfinite(last[20:24]))), 0.0, 0)
            await page.message_after(action="set", index=2, rate=100, settings=dict(DEMOD, ref="pll", ref_index=0))
            d3 = await page.settled(2, 5)
            d2 = page.snap["demods"][1]
            check("PLL reference: R against the generator reference (dB)",
                  20 * math.log10(d3["r"] / d2["r"]), 0.0, 1.0)
            await page.send(type="tone", on=False)
            await page.message_after(action="pll_off", index=0)
            for j in (1, 2):
                await page.message_after(action="off", index=j)
        await page.message_after(action="off", index=0)
        await asyncio.sleep(0.5)
        check("off: no demodulator enabled in the snapshot (count)",
              float(sum(d["enabled"] for d in page.snap["demods"])), 0.0, 0)
        task.cancel()
        await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8768)
    ap.add_argument("--dbfs", type=float, default=-30.0)
    ap.add_argument("--freq", type=float, default=1500.0)
    ap.add_argument("--silent", action="store_true", help="no output stream and no tone")
    args = ap.parse_args()
    bindir = engine_bin()
    try:  # only one engine can run on a computer: never start a second one or stop another program's
        probe = Engine("lockin-check-probe")
        probe.connect()
        pid = probe.pid
        probe.close()
        print(f"an engine is already running (process {pid}); not started. Run this check when no engine runs.")
        sys.exit(2)
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    logs = Path(tempfile.mkdtemp(prefix="scm-lockin-check-"))
    elog = open(logs / "engine.log", "w")
    glog = open(logs / "gateway.log", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared"] +
                           (["--no-render"] if args.silent else ["--render-shared"]), stdout=elog,
                           stderr=subprocess.STDOUT)
    gw = None
    try:
        time.sleep(1.5)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog,
                              stderr=subprocess.STDOUT)
        asyncio.run(run(args))
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("lockin-check")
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
