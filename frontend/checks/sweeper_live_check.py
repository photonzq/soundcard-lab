"""Live check of the engine's harmonic demodulator, the meters' harmonic readings and the sweeper (interfaces.md,
Section 26), against the real engine and gateway. It starts its own engine (both streams in shared mode) and gateway,
and refuses to start while another engine runs. Tone 1 plays on output 1 and input 1 picks it up, through a cable or
through the room; the readings are printed, and the checks test that each path answers and is consistent, not the
device's own figures.

  1. Command 97 on half a second of input 1 against tone 1, with whole periods and with Hann: accepted, the frames and
     periods used, the fundamental and THD as the reply and the harmonics slot give them, and the time the command
     took (the engine's main loop waits for it).
  2. Command 82 on: the meters' harmonic readings of input 1 for tone 1 (flags, frequency, level, phase, THD,
     harmonics 2 to 5); off again: the readings stop.
  3. Through the gateway, as a page: a level sweep of tone 1 from -40 to -10 dBFS in 5 dB steps at 1 kHz, read on
     input 1; its points, its readings, and tone 1 put back as it was (off).

Each check prints its value, the reference, the error and the tolerance. Sound plays for about 15 seconds, at
-10 dBFS at most.

    python frontend/checks/sweeper_live_check.py [--port 8791]          (SCM_ENGINE_BIN: the folder of engine.exe)"""
import argparse
import asyncio
import json
import math
import os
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
from scm_client import layout as L  # noqa: E402
from scm_client import meters as M  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from scm_client.results import ResultsMapping  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402

FAILED = []
F = 1000.0


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


def engine_bin():
    """The folder of engine.exe: SCM_ENGINE_BIN, else the engine's preset builds, as the other live checks find it."""
    env = os.environ.get("SCM_ENGINE_BIN")
    if env:
        return Path(env)
    root = Path(os.environ.get("LOCALAPPDATA", "")) / "soundcard-engine-build"
    for name in ("msvc-release", "msvc-debug", "msvc-asan"):
        if (root / name / "engine.exe").is_file():
            return root / name
    raise FileNotFoundError("engine.exe not found: build the engine with its presets or set SCM_ENGINE_BIN")


def engines_running():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq engine.exe", "/FO", "CSV", "/NH"], capture_output=True,
                         text=True).stdout
    return out.count("engine.exe")


def slots(eng):
    st = eng.state()
    inp = out = None
    for i in range(int(st["stream_count"])):
        s = st["streams"][i]
        if int(s["in_use"]):
            if int(s["direction"]) == 1:
                out = i
            elif inp is None:
                inp = i
    return st, inp, out


def db(x):
    return 20 * math.log10(x) if x > 0 else -999.0


def engine_part(eng):
    st, inp, out = slots(eng)
    if inp is None or out is None:
        raise RuntimeError("the engine needs an input and an output stream")
    sm = eng.stream(inp)
    fs = sm.rate
    res = ResultsMapping(bytes(st["results_mapping"]).split(b"\0", 1)[0].decode())
    print(f"1. command 97 (input {sm.channels} channels at {fs} Hz)")
    r = eng.command(L.CMD_TONE_SET, target=0, args=(F, 10 ** (-20 / 20), 0.0), iargs=(1,))
    check("tone 1 at -20 dBFS accepted (result code)", float(r["result_code"]), 0.0, 0.0)
    time.sleep(1.2)
    frames = int(0.5 * fs)
    for window, name in ((0, "whole periods"), (1, "Hann")):
        end = sm.write_count() - int(0.05 * fs)
        t0 = time.perf_counter()
        r = eng.command(L.CMD_HARMONICS_MEASURE, target=inp, args=(F, 10.0),
                        iargs=(end - frames, frames, 1 + 65536 * window, 0))
        dt = time.perf_counter() - t0
        print(f"  {name}: reply '{r['reply']}', results {[round(v, 9) for v in r['results']]}, "
              f"round trip {dt * 1e3:.1f} ms")
        check(f"{name}: accepted (result code)", float(r["result_code"]), 0.0, 0.0)
        if r["result_code"] != 0:
            continue
        got = res.read("harmonics")
        row = np.asarray(got.values[0], dtype=float)
        request = struct.unpack_from("<Q", got.raw, 152)[0]  # HarmonicsResultInfo.request
        check(f"{name}: the slot holds this request (number)", float(request), float(r["results"][0]), 0.0)
        a = row[5::2][:10]
        check(f"{name}: slot a1 equals the reply's (FS)", float(a[0]), float(r["results"][2]), 1e-12)
        check(f"{name}: frames used, at most the frames asked", float(min(row[2], frames)), float(row[2]), 0.0)
        hd = [db(a[k] / a[0]) if a[0] > 0 else -999 for k in range(1, 5)]
        print(f"    fundamental {db(a[0]):.2f} dBFS, THD {db(row[4]):.2f} dB, H2..H5 "
              f"{', '.join(f'{v:.1f}' for v in hd)} dBc, periods {row[3]:.0f}, frames {row[2]:.0f}")
        check(f"{name}: the command took under 100 ms", min(dt, 0.1), dt, 0.0)
    print("2. command 82, the meters' harmonics")
    r = eng.command(L.CMD_METERS_HARMONICS, iargs=(1, 0, 0))
    check("on: accepted (result code)", float(r["result_code"]), 0.0, 0.0)
    time.sleep(1.5)
    m = M.decode(res.read("meters"))
    h = m["channels"][0]["harmonics"]
    print(f"  input 1: {h}")
    check("input 1: a reading of the interval (flag bit 0)", float(bool(h and h["reading"])), 1.0, 0)
    check("input 1: the readings are on (flag bit 1)", float(bool(h and h["on"])), 1.0, 0)
    r = eng.command(L.CMD_METERS_HARMONICS, iargs=(0, 0, 0))
    check("off: accepted (result code)", float(r["result_code"]), 0.0, 0.0)
    time.sleep(0.6)
    m = M.decode(res.read("meters"))
    h = m["channels"][0]["harmonics"]
    check("off: no reading", float(bool(h and h["reading"])), 0.0, 0)
    check("off: flag bit 1 clear", float(bool(h and h["on"])), 0.0, 0)
    eng.command(L.CMD_TONE_OFF, target=0)
    time.sleep(0.3)
    res.close()
    sm.close()


async def gateway_part(port):
    url = f"http://127.0.0.1:{port}"
    print("3. a level sweep through the gateway")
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
        await ws.send_str(json.dumps({"type": "views", "sweep": True, "scope": False, "spectrum": False,
                                      "spectrogram": False}))
        state = None
        while state is None or state.get("input") is None or state.get("output") is None:
            msg = await ws.receive(timeout=15)
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m.get("type") == "state":
                    state = m
        tone_before = bool(state["tone"]["on"])
        await ws.send_str(json.dumps({
            "type": "sweep", "action": "start", "levels": {"start_dbfs": -40, "stop_dbfs": -10, "step_db": 5},
            "freqs": {"start_hz": F}, "order": "levels_inner", "stimulus": "tone", "outputs": 1, "response": 0,
            "reference": None, "input": "raw", "settle_ms": 300, "dwell_ms": 500, "window": "periods",
            "harmonics": 10, "stops": {"thdn_db": None, "compression_db": None, "max_vrms": None, "max_w": None,
                                        "load_ohm": None}, "thdn_target_pct": 1.0}))
        result, reply = None, None
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            msg = await ws.receive(timeout=60)
            if msg.type != WSMsgType.TEXT:
                continue
            m = json.loads(msg.data)
            if m.get("type") == "sweep_reply":
                reply = m
                print(f"  reply: ok {m.get('ok')}, {m.get('message')}, total {m.get('total')}")
                if not m.get("ok"):
                    break
            elif m.get("type") == "sweep_result" and m.get("phase") in ("complete", "failed", "cancelled"):
                result = m
                break
            elif m.get("type") == "state":
                state = m
        check("the sweep was accepted (1 = yes)", float(bool(reply and reply.get("ok"))), 1.0, 0)
        check("the sweep completed (1 = yes)", float(bool(result and result["phase"] == "complete")), 1.0, 0)
        if result:
            print(f"  {result['phase']}: {result.get('message')}")
            for p in result["points"]:
                print(f"    {p['level_dbfs']:6.1f} dBFS: input {p.get('input_dbfs')}, gain {p.get('gain_db')}, "
                      f"phase {p.get('phase_deg')}, THD+N {p.get('thdn_db')}, THD {p.get('thd_db')}, "
                      f"H2..H5 {p.get('hd_dbc', [])[:4]}, frames {p.get('frames')}")
            check("points measured", float(len(result["points"])), 7.0, 0.0)
            for rd in result.get("readings", []):
                print(f"  readings: {rd}")
        await asyncio.sleep(0.5)
        for _ in range(20):
            msg = await ws.receive(timeout=5)
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m.get("type") == "state":
                    state = m
                    break
        check("tone 1 put back as it was (on: 1)", float(bool(state["tone"]["on"])), float(tone_before), 0)
        await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8791)
    args = ap.parse_args()
    if engines_running():
        print("another engine is running: this check starts its own engine and would collide with it; not started")
        return 2
    bindir = engine_bin()
    logdir = Path(tempfile.mkdtemp(prefix="scm-sweeper-live-"))
    print(f"engine {bindir / 'engine.exe'}; logs in {logdir}")
    elog, glog = open(logdir / "engine.txt", "w"), open(logdir / "gateway.txt", "w")
    eng_p = subprocess.Popen([str(bindir / "engine.exe"), "--capture-shared", "--render-shared"], stdout=elog,
                             stderr=subprocess.STDOUT)
    gw = None
    try:
        t0 = time.monotonic()
        while True:
            try:
                eng = Engine("sweeper-live-check").connect()
                if eng.pid == eng_p.pid:
                    break
                eng.close()
            except EngineGone:
                pass
            if eng_p.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError(f"the engine did not start; see {logdir / 'engine.txt'}")
            time.sleep(0.2)
        time.sleep(0.5)
        engine_part(eng)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog,
                              stderr=subprocess.STDOUT)
        asyncio.run(gateway_part(args.port))
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            eng.command(L.CMD_SHUTDOWN)
            eng.close()
        except Exception:
            pass
        try:
            eng_p.wait(10)
        except subprocess.TimeoutExpired:
            eng_p.terminate()
        elog.close()
        glog.close()
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}; logs in {logdir}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
