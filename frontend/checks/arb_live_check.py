"""Live end-to-end check of short arbitrary waveforms (CMD_TABLE_LOAD = 46, SRK_TABLE = 13) through the engine and
gateway:

1. Data-folder listing (GET /api/generator/files) finds a 44.1 kHz stereo WAV and a recorded float32 stream sidecar.
2. Rate-mismatch options on the 44.1 kHz WAV (against a 48 kHz output stream):
   - rate_mode = "refuse" returns HTTP 400 naming the mismatch.
   - rate_mode = "resample" resamples cleanly to the output rate (500 Hz ch0) and plays via SRK_TABLE native loop,
     verified by live output readout frequency and level.
   - rate_mode = "native" via mode = "reprepare" keeps raw sample count without resampling.
3. Raw binary upload (POST /api/generator/table?slot=1&name=...&channel=1&rate_mode=resample&normalize=1) extracts
   channel 2 (1500 Hz), plays it, and verifies live output readout frequency.
4. Cycle harmonic mode (mode = "preset", preset = "harm13", sub = 0, freq = 1000 Hz) plays alias-free at 1000 Hz and
   serves GET /api/generator/table/preview.
5. Native one-shot mode (mode = "text", sub = 2) plays once and ends automatically (on becomes False, message "ended").
6. The J-test preset (24 bit) loads at gain 1 without normalisation and plays Dunn's 192-sample cycle exactly, read
   back from the engine's output ring.

Run:
    python frontend/checks/arb_live_check.py [--port 8785] [--engine PATH] [--gateway PATH]
"""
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
import wave
from pathlib import Path

import numpy as np
from aiohttp import ClientSession, WSMsgType

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from end_to_end_check import FAILED, check, engine_bin  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command, gateway_name  # noqa: E402


def write_stereo_wav(path: Path, fs: int, f0: float, f1: float, dur_s: float = 0.25):
    n = int(round(fs * dur_s))
    t = np.arange(n, dtype=np.float64) / fs
    ch0 = 0.5 * np.sin(2.0 * math.pi * f0 * t)
    ch1 = 0.5 * np.sin(2.0 * math.pi * f1 * t)
    inter = np.empty(2 * n, dtype=np.int16)
    inter[0::2] = np.round(ch0 * 32767.0).astype(np.int16)
    inter[1::2] = np.round(ch1 * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(fs)
        w.writeframes(inter.tobytes())
    return n


def write_recording_fixture(folder: Path, fs: int = 48000):
    n = int(round(fs * 0.1))
    t = np.arange(n, dtype=np.float32) / fs
    data = np.zeros((n, 2), dtype=np.float32)
    data[:, 0] = 0.4 * np.sin(2.0 * math.pi * 800.0 * t)
    data[:, 1] = 0.4 * np.sin(2.0 * math.pi * 1200.0 * t)
    (folder / "arb_rec_in.f32").write_bytes(data.tobytes())
    (folder / "arb_rec_in.json").write_text(json.dumps({
        "rate": fs, "channels": 2, "files": {"samples": "arb_rec_in.f32"},
    }), encoding="utf-8")


class GenPage:
    def __init__(self, ws):
        self.ws = ws
        self.state = None
        self.readout = None
        self._ev = asyncio.Event()
        self._task = asyncio.create_task(self._pump())

    async def _pump(self):
        async for msg in self.ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m.get("type") == "state":
                    self.state = m
                    self._ev.set()
                elif m.get("type") == "out_readout":
                    self.readout = m
                    self._ev.set()

    async def send(self, obj):
        await self.ws.send_json(obj)

    async def wait_for(self, pred, timeout=8.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if pred():
                return True
            self._ev.clear()
            rem = deadline - time.monotonic()
            if rem <= 0:
                break
            try:
                await asyncio.wait_for(self._ev.wait(), timeout=min(rem, 0.25))
            except asyncio.TimeoutError:
                pass
        return pred()

    async def close(self):
        await self.ws.close()
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass


async def run_live(port: int, engine_path: str, gateway_path: str):
    tmp = Path(tempfile.mkdtemp(prefix="scm-arb-live-"))
    data_dir = tmp / "data"
    data_dir.mkdir()
    eng_log = open(tmp / "engine.log", "wb")
    gw_log = open(tmp / "gateway.log", "wb")
    eng_proc = None
    gw_proc = None
    try:
        eng_cmd = [engine_path, "--capture-shared", "--render-shared"]
        eng_proc = subprocess.Popen(eng_cmd, stdout=eng_log, stderr=subprocess.STDOUT)
        # Wait for engine to appear in directory
        e = None
        deadline = time.monotonic() + 12.0
        while time.monotonic() < deadline:
            try:
                e = Engine("arb-live-check").connect()
                if e.pid == eng_proc.pid:
                    break
                e.close()
                e = None
            except Exception:
                await asyncio.sleep(0.15)
        if e is None:
            raise RuntimeError(f"engine did not start; log: {(tmp / 'engine.log').read_text(errors='replace')}")
        e.close()

        gw_cmd = [gateway_path, "--local-only", "--port", str(port)]
        gw_proc = subprocess.Popen(gw_cmd, stdout=gw_log, stderr=subprocess.STDOUT)
        base = f"http://127.0.0.1:{port}"
        async with ClientSession() as sess:
            # Wait for gateway HTTP + WebSocket + engine output stream
            ok = False
            deadline = time.monotonic() + 10.0
            while time.monotonic() < deadline:
                try:
                    async with sess.get(f"{base}/generator") as r:
                        if r.status == 200:
                            ok = True
                            break
                except Exception:
                    pass
                await asyncio.sleep(0.15)
            check("Generator page served (HTTP 200)", 200 if ok else 0, 200, 0)

            ws = await sess.ws_connect(f"{base}/ws")
            page = GenPage(ws)
            await page.send({"type": "views", "scope": False, "spectrum": False, "spectrogram": False,
                             "out_scope": True, "out_spectrum": True, "readout": False})
            got_out = await page.wait_for(lambda: page.state is not None and page.state.get("output") is not None, 8.0)
            check("gateway connected to engine output stream (1 = yes)", 1 if got_out else 0, 1, 0)
            out_rate = int(page.state["output"]["rate"])
            print(f"output stream: {page.state['output']['device']} at {out_rate} Hz, {page.state['output']['channels']} ch")

            # Point gateway data folder at temp dir and populate WAV + recording fixtures
            wav_rate = 44100 if out_rate != 44100 else 48000
            wav_path = data_dir / "stereo_tone.wav"
            n_wav = write_stereo_wav(wav_path, wav_rate, 500.0, 1500.0, dur_s=0.25)
            write_recording_fixture(data_dir, fs=out_rate)
            await page.send({"type": "record", "dir": str(data_dir)})
            await page.wait_for(lambda: page.state and page.state.get("record", {}).get("dir") == str(data_dir), 4.0)

            # 1. GET /api/generator/files lists both WAV and recording
            async with sess.get(f"{base}/api/generator/files") as r:
                fl = await r.json()
                names = [f["name"] for f in fl.get("files", [])]
                check("GET /api/generator/files HTTP 200", r.status, 200, 0)
                check("data folder lists WAV and recording sidecar (1 = both)",
                      1 if "stereo_tone.wav" in names and "arb_rec_in.json" in names else 0, 1, 0)

            # 2a. Rate mismatch = refuse -> HTTP 400
            async with sess.post(f"{base}/api/generator/table", json={
                "slot": 0, "mode": "folder", "file": "stereo_tone.wav",
                "channel": 0, "rate_mode": "refuse", "normalize": True,
            }) as r:
                d = await r.json()
                check("folder load with rate_mode=refuse returns 400", r.status, 400, 0)
                check("refuse error names rate mismatch (1 = yes)",
                      1 if not d.get("ok") and "does not match" in d.get("error", "") else 0, 1, 0)

            # 2b. Rate mismatch = resample (folder, ch0 = 500 Hz) -> play in native loop and verify live frequency
            async with sess.post(f"{base}/api/generator/table", json={
                "slot": 0, "mode": "folder", "file": "stereo_tone.wav",
                "channel": 0, "rate_mode": "resample", "normalize": True,
            }) as r:
                d = await r.json()
                expected_len = round(n_wav * out_rate / wav_rate)
                check("folder load rate_mode=resample HTTP 200", r.status, 200, 0)
                check("resampled flag true (1 = yes)", 1 if d.get("resampled") else 0, 1, 0)
                check("resampled sample count", d.get("len", 0), expected_len, 2)

            page.readout = None
            await page.send({"type": "source", "slot": 0, "kind": "table", "sub": 1,
                             "level_db": -20.0, "channels": 1, "ramp_ms": 5.0, "on": True})
            await page.wait_for(lambda: page.readout and page.readout.get("channels") and
                                (page.readout["channels"][0].get("tone_hz") or 0) > 100 and
                                (page.readout["channels"][0].get("rms_dbfs") or -120) > -35, 6.0)
            # Wait one more readout so the full preview window holds the resampled signal
            t0 = time.monotonic()
            while time.monotonic() - t0 < 0.7:
                await asyncio.sleep(0.1)
            ch0 = page.readout["channels"][0]
            check("resampled folder WAV ch0 live tone_hz (500 Hz)", ch0["tone_hz"], 500.0, 2.0)
            check("resampled folder WAV ch0 live rms_dbfs (-20 dBFS AES17)", ch0["rms_dbfs"], -20.0, 0.5)
            await page.send({"type": "source", "slot": 0, "on": False})

            # 2b2. Load recording sidecar from data folder (arb_rec_in.json, ch0 = 800 Hz)
            async with sess.post(f"{base}/api/generator/table", json={
                "slot": 0, "mode": "folder", "file": "arb_rec_in.json",
                "channel": 0, "rate_mode": "resample", "normalize": True,
            }) as r:
                d = await r.json()
                check("folder load recording sidecar HTTP 200", r.status, 200, 0)
                check("recording sidecar format is recording float32 (1 = yes)",
                      1 if d.get("format") == "recording float32" else 0, 1, 0)
            await page.send({"type": "source", "slot": 0, "kind": "table", "sub": 1,
                             "level_db": -20.0, "channels": 1, "ramp_ms": 5.0, "on": True})
            await asyncio.sleep(0.7)
            ch0 = page.readout["channels"][0]
            check("recording sidecar ch0 live tone_hz (800 Hz)", ch0["tone_hz"], 800.0, 2.0)
            await page.send({"type": "source", "slot": 0, "on": False})
            # Reload stereo_tone.wav into slot 0 for the reprepare test below
            async with sess.post(f"{base}/api/generator/table", json={
                "slot": 0, "mode": "folder", "file": "stereo_tone.wav",
                "channel": 0, "rate_mode": "resample", "normalize": True,
            }) as r:
                await r.json()

            # 2c. mode=reprepare switches to rate_mode=native without re-uploading
            async with sess.post(f"{base}/api/generator/table", json={
                "slot": 0, "mode": "reprepare", "rate_mode": "native", "normalize": True,
            }) as r:
                d = await r.json()
                check("reprepare native HTTP 200", r.status, 200, 0)
                check("reprepare native keeps raw sample count", d.get("len", 0), n_wav, 0)
                check("reprepare native resampled=false (0 = false)", 1 if d.get("resampled") else 0, 0, 0)

            # 3. Raw binary upload of stereo WAV, ch1 = 1500 Hz
            raw_bytes = wav_path.read_bytes()
            async with sess.post(
                f"{base}/api/generator/table?slot=1&name=stereo_tone.wav&channel=1&rate_mode=resample&normalize=1",
                data=raw_bytes, headers={"Content-Type": "application/octet-stream"},
            ) as r:
                d = await r.json()
                check("raw upload HTTP 200", r.status, 200, 0)
                check("raw upload ok (1 = yes)", 1 if d.get("ok") else 0, 1, 0)

            page.readout = None
            await page.send({"type": "source", "slot": 1, "kind": "table", "sub": 1,
                             "level_db": -20.0, "channels": 1, "ramp_ms": 5.0, "on": True})
            await asyncio.sleep(0.8)
            ch0 = page.readout["channels"][0]
            check("uploaded WAV ch1 live tone_hz (~1500 Hz)", ch0["tone_hz"], 1500.0, 12.0)
            await page.send({"type": "source", "slot": 1, "on": False})

            # 4. Cycle harmonic mode (preset harm13 at 1000 Hz) + preview route
            async with sess.post(f"{base}/api/generator/table", json={
                "slot": 0, "mode": "preset", "preset": "harm13", "normalize": True,
            }) as r:
                d = await r.json()
                check("preset harm13 HTTP 200", r.status, 200, 0)
                check("preset harm13 length 256", d.get("len", 0), 256, 0)
            async with sess.get(f"{base}/api/generator/table/preview?slot=0") as r:
                pv = await r.json()
                check("preview route returns 256 points", len(pv.get("samples", [])), 256, 0)
            page.readout = None
            await page.send({"type": "source", "slot": 0, "kind": "table", "sub": 0, "freq": 1000.0,
                             "level_db": -20.0, "phase_deg": 0.0, "channels": 1, "ramp_ms": 5.0, "on": True})
            await asyncio.sleep(0.8)
            ch0 = page.readout["channels"][0]
            check("cycle harmonic harm13 live tone_hz (~1000 Hz)", ch0["tone_hz"], 1000.0, 12.0)
            await page.send({"type": "source", "slot": 0, "on": False})

            # 5. Native one-shot mode (short 0.1 s text waveform) plays and ends automatically
            n_once = int(round(out_rate * 0.1))
            txt = "\n".join(f"{math.sin(2.0 * math.pi * 400.0 * i / out_rate):.5f}" for i in range(n_once))
            async with sess.post(f"{base}/api/generator/table", json={
                "slot": 2, "mode": "text", "name": "once_pulse", "text": txt, "normalize": True,
            }) as r:
                d = await r.json()
                check("text load HTTP 200", r.status, 200, 0)
                check("text load sample count", d.get("len", 0), n_once, 0)
            await page.send({"type": "source", "slot": 2, "kind": "table", "sub": 2,
                             "level_db": -24.0, "channels": 1, "ramp_ms": 2.0, "on": True})
            ended = await page.wait_for(
                lambda: page.state and not page.state["sources"][2]["on"] and
                page.state["sources"][2].get("message") == "ended", 5.0
            )
            check("native one-shot ends automatically with message 'ended' (1 = yes)", 1 if ended else 0, 1, 0)

            # 6. The J-test, 24 bit (plan Section 48.3; Dunn and Dennis 1994, Section 2.6): the preset loads Dunn's
            #    192-sample cycle at gain 1, unnormalised, as a native loop, and the engine's output ring repeats it
            #    exactly (C00000 C00000 400000 400000 x 24, then BFFFFF BFFFFF 3FFFFF 3FFFFF x 24, in 24-bit words).
            async with sess.post(f"{base}/api/generator/table", json={
                "slot": 3, "mode": "preset", "preset": "jtest24", "normalize": True,
            }) as r:
                d = await r.json()
            check("J-test preset: 192 samples, native loop, level 0 dB, not normalised (1 = yes)",
                  1 if d.get("ok") and d.get("len") == 192 and d.get("sub") == 1 and d.get("level_db") == 0.0
                  and d.get("normalize") is False else 0, 1, 0)
            from stream_live_check import OutputTap  # noqa: E402
            et = Engine("arb-live-jtest").connect()
            tap = OutputTap(et, int(page.state["output"]["slot"]))
            await page.send({"type": "source", "slot": 3, "kind": "table", "sub": 1, "level_db": 0.0,
                             "channels": 1, "ramp_ms": 0.0, "on": True})
            await page.wait_for(lambda: page.state and page.state["sources"][3]["on"], 5.0)
            _, out, missed = await tap.take(1.0, out_rate)
            words = np.array([-4194304, -4194304, 4194304, 4194304] * 24 + [-4194305, -4194305, 4194303, 4194303] * 24,
                             dtype=np.float64)
            got = out[:, 0].astype(np.float64) * 2.0 ** 23
            n0 = next((i for i in range(min(len(got), 400)) if np.array_equal(got[i:i + 192], words)), -1)
            exact = n0 >= 0 and len(got) - n0 > 192 * 100
            if exact:
                k = np.arange(len(got) - n0)
                exact = bool(np.array_equal(got[n0:], words[k % 192]))
            check("J-test plays: over 1 s, every output frame is Dunn's 24-bit word in order (1 = yes)",
                  1 if exact else 0, 1, 0)
            check("J-test: frames the reader missed", missed, 0, 0)
            await page.send({"type": "source", "slot": 3, "on": False})
            et.close()

            await page.close()
    finally:
        if gw_proc is not None and gw_proc.poll() is None:
            gw_proc.terminate()
            try:
                gw_proc.wait(timeout=4.0)
            except subprocess.TimeoutExpired:
                gw_proc.kill()
        if eng_proc is not None and eng_proc.poll() is None:
            try:
                e = Engine("arb-live-stop").connect()
                if e.pid == eng_proc.pid:
                    e.command(L.CMD_SHUTDOWN)
                e.close()
            except Exception:
                pass
            try:
                eng_proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                eng_proc.kill()
        eng_log.close()
        gw_log.close()
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8785)
    ap.add_argument("--engine", default=os.environ.get("SCM_ENGINE_BIN", ""))
    ap.add_argument("--gateway", default=os.environ.get("SCM_GATEWAY_BIN", ""))
    args = ap.parse_args()
    # SCM_ENGINE_BIN and engine_bin() name the engine's folder, as for every other check; --engine may name either
    eng = Path(args.engine or engine_bin())
    eng = str(eng / programs.ENGINE if eng.is_dir() else eng)
    gw = args.gateway or str(gateway_command()[0])
    asyncio.run(run_live(args.port, eng, gw))
    print("all checks passed" if not FAILED else f"FAILED: {FAILED}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
