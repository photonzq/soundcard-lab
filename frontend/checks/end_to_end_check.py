"""End-to-end check: starts the engine (both streams in shared mode, so other programs keep their devices) and the
gateway, connects to the gateway's WebSocket as the page does, and checks the scope, spectrum and spectrogram
messages, the scope's run states and the views, and a quiet tone from the speakers to the microphone: its level at
its frequency with the tone on and off, and after a change of frequency. The tone plays for about four seconds at
-36 dBFS. With --silent the engine opens no output stream and nothing is played; the tone part is left out. With
--quiet-output the engine opens the output stream but nothing is played: the generator page's preview of the output
(kinds 5 and 6, Section 8) is checked on the silence, and the tone part is left out. With
--exclusive-input the input is opened in exclusive mode, which bypasses the processing that Windows may apply to a
shared input (the output stays shared). At the end the engine is stopped with the SHUTDOWN command.

    python frontend/checks/end_to_end_check.py [--silent | --quiet-output] [--exclusive-input] [--port 8766] [--dbfs -36]
                                               [--gateway-bin PATH]

With --gateway-bin that gateway.exe runs in place of the preset build gateway_cmd.py finds."""
import argparse
import asyncio
import json
import math
import os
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
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402

HEADER = struct.Struct("<IIIIdd")
SGRAM = struct.Struct("<IIdd")
FAILED = []


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


def check_at_least(name, value, minimum):
    ok = value >= minimum
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.4g}, at least {minimum:.4g}")


def engine_bin():
    return programs.engine_dir()


class Page:
    """The page's side of the WebSocket: keeps the newest state, readout and traces."""

    def __init__(self, ws):
        self.ws = ws
        self.state = self.readout = self.scope = self.spectrum = None
        self.spectra = 0
        self.readouts = 0
        self.sgram_rows = 0
        self.sgram = None
        self.out_scope = self.out_spectrum = self.out_readout = None
        self.out_frames = 0  # preview frames (kinds 5 and 6) received

    async def send(self, **m):
        await self.ws.send_str(json.dumps(m))

    async def pump(self):
        async for msg in self.ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m["type"] == "state":
                    self.state = m
                elif m["type"] == "readout":
                    self.readout = m
                    self.readouts += 1
                elif m["type"] == "out_readout":
                    self.out_readout = m
            elif msg.type == WSMsgType.BINARY:
                kind, ch, pts, flags, x0, dx = HEADER.unpack_from(msg.data)
                if kind == 3:
                    rows, channel, interval, t0 = SGRAM.unpack_from(msg.data, 32)
                    off = 56 + rows + (-rows) % 4
                    if flags & (1 << 21):
                        # 16-bit levels in hundredths of a dB, -32768 for NaN and anything below -327.68 dB
                        # (interfaces.md, Section 8, the spectrogram rows; framework_plan.md, Section 162)
                        codes = np.frombuffer(msg.data, dtype="<i2", count=rows * pts, offset=off).reshape(rows, pts)
                        data = np.where(codes == -32768, np.nan, codes / 100.0).astype(np.float32)
                    else:
                        data = np.frombuffer(msg.data, dtype="<f4", offset=off).reshape(rows, pts)
                    self.sgram = {"bins": pts, "dx": dx, "rows": rows, "channel": channel, "interval": interval,
                                  "t0": t0, "data": data,
                                  "flags": np.frombuffer(msg.data, dtype=np.uint8, count=rows, offset=56)}
                    self.sgram_rows += rows
                    continue
                if kind not in (1, 2, 5, 6):  # pictures, histograms and zoom frames are not float rows at 32
                    continue
                data = np.frombuffer(msg.data, dtype="<f4", offset=32).reshape(ch, pts)
                if kind == 1 and flags & (1 << 20):  # the frames beyond each end of the span (interfaces.md, Section 8)
                    m = (flags >> 24) & 0xFF
                    data = data[:, m:pts - m]
                    pts -= 2 * m
                frame = {"channels": ch, "points": pts, "flags": flags, "x0": x0, "dx": dx, "data": data}
                if kind == 1:
                    self.scope = frame
                elif kind == 2:
                    self.spectrum = frame
                    self.spectra += 1
                elif kind in (5, 6):
                    self.out_frames += 1
                    if kind == 5:
                        self.out_scope = frame
                    else:
                        self.out_spectrum = frame

    async def wait(self, cond, timeout, what):
        t0 = time.monotonic()
        while not cond():
            if time.monotonic() - t0 > timeout:
                raise TimeoutError(what)
            await asyncio.sleep(0.05)

    async def fresh_spectrum(self, segments):
        """Wait until the average holds `segments` new segments, and return the newest spectrum."""
        await self.send(type="spectrum", action="restart")
        n0 = self.spectra
        await self.wait(lambda: self.spectra >= n0 + segments, 10, "spectra")
        return self.spectrum

    def level_at(self, spec, f):
        k = int(round(f / spec["dx"]))
        return float(np.max(spec["data"][:, max(0, k - 3):k + 4]))


async def run(args):
    page_url = f"http://127.0.0.1:{args.port}"
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                ws = await http.ws_connect(page_url + "/ws")
                break
            except OSError:
                if time.monotonic() - t0 > 15:
                    raise
                await asyncio.sleep(0.2)
        page = Page(ws)
        task = asyncio.create_task(page.pump())
        print("gateway and page")
        await page.wait(lambda: page.state is not None and page.state["input"] is not None, 15, "state with input")
        st = page.state
        inp, out = st["input"], st["output"]
        print(f"  input: {inp['device']}, {inp['rate']} Hz, {inp['channels']} channels, {inp['share_mode']}")
        print(f"  output: {out['device'] if out else None}")
        check("input stream running (1 = yes)", float(inp["state"] == "running"), 1.0, 0)
        check("output stream present (1 = yes; 0 with --silent)", float(out is not None), 0.0 if args.silent else 1.0, 0)
        r = await http.get(page_url + "/theme.css")
        css = await r.text()
        check("theme.css carries the accent variables (1 = yes)", float("--accent-dark1:" in css), 1.0, 0)
        r = await http.get(page_url + "/")
        check("page served (HTTP status)", r.status, 200, 0)
        r = await http.get(page_url + "/generator")
        check("generator page served (HTTP status)", r.status, 200, 0)
        await page.send(type="scope", span=0.01, mode="free", pixels=1000)
        await page.send(type="spectrum", nfft=8192, window="flattop", average="linear", length_by="unbounded")
        # 10 ms of the input's rate (480 values at 48 kHz, 1920 at the E2x2's shared 192 kHz)
        await page.wait(lambda: page.scope is not None and page.scope["points"] == round(0.01 * inp["rate"]), 5,
                        "scope frame")
        sc = page.scope
        rate = inp["rate"]
        check("scope: channels", sc["channels"], inp["channels"], 0)
        check("scope: values per channel in 10 ms", sc["points"], round(0.01 * rate), 0)
        check("scope: spacing (s)", sc["dx"], 1.0 / rate, 1e-12)
        sp = await page.fresh_spectrum(3)
        check("spectrum: bins", sp["points"], 8192 // 2 + 1, 0)
        check("spectrum: bin width (Hz)", sp["dx"], rate / 8192, 1e-9)
        print("spectrum averaging and cross-spectrum")

        async def readout_where(cond, what):
            n = page.readouts
            await page.wait(lambda: page.readouts > n and cond(page.readout), 10, what)
            return page.readout

        await page.send(type="spectrum", average="linear", length_by="count", count=5, action="restart")
        r = await readout_where(lambda r: r.get("complete"), "a complete average")
        check("linear, 5 FFT frames: complete with 5 segments", r["segments"], 5, 0)
        n0 = page.spectra
        await asyncio.sleep(1.0)
        check("complete: no new spectrum sent in 1 s (count)", page.spectra - n0, 0, 0)
        await page.send(type="spectrum", average="linear", length_by="unbounded", action="restart")
        await readout_where(lambda r: r["segments"] >= 2, "a running average")
        await page.send(type="spectrum", action="stop")
        try:
            r = await readout_where(lambda r: r.get("hold"), "a stopped average")
            check("stop: the readout says the average is held (1 = yes)", 1.0, 1.0, 0)
        except TimeoutError:  # a failed check, and the rest of the run goes on
            check("stop: the readout says the average is held within 10 s (1 = yes)", 0.0, 1.0, 0)
            r = page.readout
        seg_stop = r["segments"]
        await asyncio.sleep(0.5)
        r = await readout_where(lambda r: True, "a readout")
        check("stop: the average does not grow (segments)", r["segments"], seg_stop, 0)
        await page.send(type="spectrum", action="continue")
        r = await readout_where(lambda r: r["segments"] > seg_stop, "the average growing again")
        check("continue: the average grows again (1 = yes)", float(r["segments"] > seg_stop), 1.0, 0)
        if inp["channels"] >= 2:
            await page.send(type="spectrum", cross="real", pair=[0, 1], action="restart")
            await page.wait(lambda: page.spectrum is not None and page.spectrum["flags"] & 2, 5, "cross row")
            check("cross-spectrum on: rows = channels + 1", page.spectrum["channels"], inp["channels"] + 1, 0)
            await page.send(type="spectrum", cross="off", action="restart")
        print("spectrogram")
        await page.send(type="spectrogram", nfft=2048, window="hann", overlap=0.75, channel=inp["channels"] - 1)
        await page.wait(lambda: page.sgram is not None and page.sgram["bins"] == 1025 and
                        page.sgram["channel"] == inp["channels"] - 1, 5, "spectrogram rows")
        g = page.sgram
        check("spectrogram: bins", g["bins"], 1025, 0)
        check("spectrogram: bin width (Hz)", g["dx"], rate / 2048, 1e-9)
        # A row combines ceil((rate / hop) / max_rows) segments of hop = 512 frames, so that the rows stay at or below
        # the row limit, 100 a second by default (framework_plan.md, Section 156.7; processing.cpp, sgram_setup): one
        # segment at 48 kHz (93.75 rows a second), four at the E2x2's shared 192 kHz.
        max_rows = ((page.state or {}).get("spectrogram") or {}).get("max_rows", 100)
        row_interval = math.ceil(rate / 512 / max_rows) * 512 / rate
        check("spectrogram: row interval (s)", g["interval"], row_interval, 1e-12)
        check("spectrogram: channel (the last input channel)", g["channel"], inp["channels"] - 1, 0)
        check("spectrogram: levels finite and below full scale (1 = yes)",
              float(bool(np.all(np.isfinite(g["data"])) and np.all(g["data"] < 10))), 1.0, 0)
        n0, t0 = page.sgram_rows, time.monotonic()
        await asyncio.sleep(2.0)
        rate_rows = (page.sgram_rows - n0) / (time.monotonic() - t0)
        check("spectrogram: rows per second (1 / row interval)", rate_rows, 1 / row_interval, 0.1 / row_interval)
        await page.send(type="views", scope=True, spectrum=True, spectrogram=False)
        await asyncio.sleep(0.8)  # output queue, both buffers and the room: no segment of the old tone
        n0 = page.sgram_rows
        await asyncio.sleep(0.6)
        check("spectrogram hidden: rows received", page.sgram_rows - n0, 0, 0)
        await page.send(type="views", scope=True, spectrum=True, spectrogram=True)
        print("scope run states")

        async def run_state(want):
            n = page.readouts
            await page.wait(lambda: page.readouts > n and page.readout.get("run_state") == want, 3, want)
            return page.readout["run_state"]

        await page.send(type="scope", mode="normal", level=0.99, slope="rising", action="single")
        check("single with a level never reached: armed (1 = yes)", float(await run_state("armed") == "armed"), 1.0, 0)
        await page.send(type="scope", mode="free", action="single")
        check("single, free running: stopped after one span (1 = yes)",
              float(await run_state("stopped") == "stopped"), 1.0, 0)
        await page.send(type="scope", action="run")
        check("run: running again (1 = yes)", float(await run_state("running") == "running"), 1.0, 0)
        if out is not None:
            await check_preview(http, page_url, out)
            check("the main page's socket got no preview frames (count)", page.out_frames, 0, 0)
        if args.silent or args.quiet_output:
            c = page.state["input"]["counters"]
            print(f"  input counters: {c}; frames missed by the gateway: {page.readout['missed_frames']}")
            task.cancel()
            await ws.close()
            return
        # 1.5 and 2 kHz rather than 1 kHz: on a laptop's built-in speakers and microphone the path near 1 kHz can be
        # weak with room noise close to the tone, which fails the rise for reasons of the room, not of the program.
        f1, f2 = 1500.0, 2000.0
        off1, off2 = page.level_at(sp, f1), page.level_at(sp, f2)
        print(f"tone at {args.dbfs} dBFS from the speakers to the microphone")
        print(f"  tone off: {off1:.1f} dBFS at {f1:.0f} Hz, {off2:.1f} dBFS at {f2:.0f} Hz")
        await page.send(type="tone", on=True, freq_hz=f1, dbfs=args.dbfs, channels=0xFFFFFFFF)
        await page.wait(lambda: page.state["tone"]["on"], 5, "tone on")
        check("tone: engine reply level (dBFS)", page.state["tone"]["applied_dbfs"], args.dbfs, 1e-9)
        await asyncio.sleep(0.8)  # output queue, both buffers and the room: no segment of the old tone
        sp = await page.fresh_spectrum(3)
        on1 = page.level_at(sp, f1)
        print(f"  tone on at {f1:.0f} Hz: {on1:.1f} dBFS")
        # 12 dB rises and 10 dB falls: through a noisy room a -36 dBFS tone arrives about 16 dB over the floor
        check_at_least(f"tone at {f1:.0f} Hz: rise of the level at its frequency (dB)", on1 - off1, 12.0)
        # The largest line between 200 Hz and 5 kHz, where room rumble does not compete (bins of either channel).
        k_lo, k_hi = int(200 / sp["dx"]), int(5000 / sp["dx"])
        band = sp["data"][:, k_lo:k_hi].max(axis=0)
        f_peak = (k_lo + int(np.argmax(band))) * sp["dx"]
        check("largest line between 200 Hz and 5 kHz (Hz, within one bin)", f_peak, f1, sp["dx"])
        n0 = page.readouts
        await page.wait(lambda: page.readouts > n0 and page.readout["segments"] >= 2, 3, "readout")
        pk = max(page.readout["peaks"], key=lambda p: p["level_dbfs"])
        print(f"  readout's largest tone above 10 Hz: {pk['freq_hz']:.2f} Hz at {pk['level_dbfs']:.1f} dBFS")
        await page.send(type="tone", on=True, freq_hz=f2, dbfs=args.dbfs, channels=0xFFFFFFFF)
        await asyncio.sleep(0.8)  # output queue, both buffers and the room: no segment of the old tone
        sp = await page.fresh_spectrum(3)
        on2, after1 = page.level_at(sp, f2), page.level_at(sp, f1)
        print(f"  changed to {f2:.0f} Hz: {on2:.1f} dBFS there, {after1:.1f} dBFS at {f1:.0f} Hz")
        check_at_least(f"tone moved to {f2:.0f} Hz: rise at the new frequency (dB)", on2 - off2, 12.0)
        check_at_least(f"tone moved: fall at {f1:.0f} Hz (dB)", on1 - after1, 10.0)
        await page.send(type="tone", on=False)
        await page.wait(lambda: not page.state["tone"]["on"], 5, "tone off")
        await asyncio.sleep(0.8)  # output queue, both buffers and the room: no segment of the old tone
        sp = await page.fresh_spectrum(3)
        end2 = page.level_at(sp, f2)
        print(f"  tone off again: {end2:.1f} dBFS at {f2:.0f} Hz")
        check_at_least(f"tone off: fall at {f2:.0f} Hz (dB)", on2 - end2, 10.0)
        c = page.state["input"]["counters"]
        print(f"  input counters: {c}; frames missed by the gateway: {page.readout['missed_frames']}")
        task.cancel()
        await ws.close()


async def check_preview(http, page_url, out):
    """A second page that shows only the generator page's preview: frames of kinds 5 and 6 of the output stream, the
    preview's settings in the state, and the output readout. Nothing plays here, so the output is silence."""
    ws = await http.ws_connect(page_url + "/ws")
    gen = Page(ws)
    task = asyncio.create_task(gen.pump())
    await gen.send(type="views", scope=False, spectrum=False, spectrogram=False, out_scope=True, out_spectrum=True)
    await gen.send(type="preview", trigger="free", span=0.01, nfft=4096, window="hann", average=0, pixels=1000)
    rate, ch = out["rate"], out["channels"]
    await gen.wait(lambda: gen.out_spectrum is not None and gen.out_spectrum["points"] == 2049 and
                   gen.out_scope is not None and gen.out_scope["points"] == round(0.01 * rate) and
                   gen.out_readout is not None and gen.out_readout["channels"], 10, "preview frames")
    check("preview: the state says the monitor is open (1 = yes)", float(bool(gen.state["preview"]["open"])), 1.0, 0)
    check("preview trace: one row per output channel", gen.out_scope["channels"], ch, 0)
    check("preview trace: spacing (s)", gen.out_scope["dx"], 1.0 / rate, 1e-12)
    check("preview trace: silence (largest magnitude, FS)", float(np.max(np.abs(gen.out_scope["data"]))), 0.0, 1e-7)
    check("preview spectrum: bin width (Hz)", gen.out_spectrum["dx"], rate / 4096, 1e-9)
    check("preview spectrum: silence at the floor (1 = every bin at or below -250 dBFS)",
          float(np.all(gen.out_spectrum["data"] <= -250.0)), 1.0, 0)
    # A new socket gets the newest input traces at once (it starts with the main page's views); once its views
    # message has taken effect, no more come.
    gen.scope = gen.spectrum = None
    await asyncio.sleep(0.5)
    check("after its views message: no scope or spectrum frames of the input on this socket in 0.5 s (1 = none)",
          float(gen.scope is None and gen.spectrum is None), 1.0, 0)
    check("output readout: one record per output channel", len(gen.out_readout["channels"]), ch, 0)
    task.cancel()
    await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8766)
    ap.add_argument("--dbfs", type=float, default=-36.0)
    ap.add_argument("--silent", action="store_true", help="no output stream and no tone")
    ap.add_argument("--quiet-output", action="store_true",
                    help="open the output stream but play nothing: check the preview of the output, no tone")
    ap.add_argument("--exclusive-input", action="store_true", help="open the input in exclusive mode")
    ap.add_argument("--gateway-bin", default="",
                    help="run this gateway.exe instead of the preset build (gateway_cmd.py)")
    args = ap.parse_args()
    bindir = engine_bin()
    logdir = Path(tempfile.mkdtemp(prefix="scm-e2e-"))
    print(f"engine {bindir / programs.ENGINE}; logs in {logdir}")
    elog = open(logdir / "engine.txt", "w")
    glog = open(logdir / "gateway.txt", "w")
    cap = [] if args.exclusive_input else ["--capture-shared"]
    eargs = cap + (["--no-render"] if args.silent else ["--render-shared"])
    eng = subprocess.Popen([str(bindir / programs.ENGINE)] + eargs, stdout=elog, stderr=subprocess.STDOUT)
    gw = None
    try:
        t0 = time.monotonic()
        while True:  # the engine is up once its directory names it (another engine may run on the same computer)
            pid = None
            try:
                probe = Engine("e2e-probe").connect()
                pid = probe.pid
                probe.close()
            except EngineGone:
                pass
            if pid == eng.pid:
                break
            if eng.poll() is not None or time.monotonic() - t0 > 10:
                other = f" (the directory names another engine, process {pid})" if pid else ""
                raise RuntimeError(f"the engine did not start{other}; see {logdir / 'engine.txt'}")
            time.sleep(0.2)
        if args.gateway_bin:  # as SCM_GATEWAY_BIN does for every live check (gateway_cmd.py)
            os.environ["SCM_GATEWAY_BIN"] = args.gateway_bin
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        asyncio.run(run(args))
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("e2e-stop").connect()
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
