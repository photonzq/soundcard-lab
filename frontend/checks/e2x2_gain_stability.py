"""Record the E2x2 analog loop with the existing lock-in. Plays a loud 1 kHz sine
on outputs 1 and 2. Wire these to inputs 1 and 2 before running. See plan §53.

Linux, with the usual builds or SCM_ENGINE_BIN and SCM_GATEWAY_BIN set:
    python frontend/checks/e2x2_gain_stability.py gain.csv [--seconds 3600]
For a detached run from the build staging directory on Linux:
    systemd-run --user --collect --unit=scm-gain-e2x2 --working-directory="$PWD" \\
        -p KillMode=mixed -p TimeoutStopSec=10 -p RuntimeMaxSec=3640 \\
        --setenv=SCM_ENGINE_BIN="$PWD/eng" --setenv=SCM_GATEWAY_BIN="$PWD/gw" \\
        "$HOME/anaconda3/bin/python" -u frontend/checks/e2x2_gain_stability.py gain.csv
    systemctl --user stop scm-gain-e2x2
SIGTERM or Ctrl+C stops the owned engine and gateway and keeps the CSV so far.
The four header lines and columns match scripts_archive/lockin_gain_stability.py.
"""
import argparse
import asyncio
import json
import math
import os
import signal
import socket
import subprocess
import time
from contextlib import suppress
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from aiohttp import ClientSession

from lockin_end_to_end_check import DEMOD, Page, gateway_command
from scm_client import layout as L, programs
from scm_client.engine import Engine, EngineGone
from scm_client.reader import copy_range

FS, RATE, FREQ, LEVEL = 192000, 10, 1000, -1.0


def require(ok, why):
    if not ok:
        raise RuntimeError(why)


def dbfs(rms):
    return 20 * math.log10(max(math.sqrt(2) * rms, 1e-12))


def check_audio(page):
    for side in ("input", "output"):
        s = page.state[side]
        require(s and "E2x2" in s["device"] and s["rate"] == FS and s["share_mode"] == "exclusive",
                f"Unexpected {side} device or rate")
        c = s["counters"]
        require(not (c["gap_events"] or c["clipped_samples"] or c["discontinuities"]),
                f"{side} stream error: {c}")
    tone = page.state["tone"]
    require(tone["on"] and tone["channels"] == 3 and tone["freq_hz"] == FREQ
            and abs(tone["applied_dbfs"] - LEVEL) < 0.001, f"Unexpected tone: {tone}")


async def setup(page, engine):
    await page.send(type="views", scope=False, spectrum=False, spectrogram=False, lockin=True)
    await page.wait(lambda: page.state and page.state["engine_live"] and page.state["input"]
                    and page.state["output"], 10, "engine streams")
    st = engine.state()
    for direction in (0, 1):
        slot = next(i for i, s in enumerate(st["streams"]) if s["in_use"] and s["direction"] == direction)
        s = st["streams"][slot]
        require(b"E2x2" in s["device_id"] and s["sample_rate"] == FS, "Wrong interface")
        if direction == 0:
            capture_slot = slot
    for i in range(2):
        settings = dict(DEMOD, a=i, ref="generator", freq_hz=FREQ, tau=0.1, poles=4)
        await page.send(type="lockin", action="set", index=i, rate=RATE, means=2, history_s=10, settings=settings)
        await page.wait(lambda: page.state["lockin"]["demods"][i]["on"], 5, f"demodulator {i+1}")

    # Check the actual ADC samples before increasing the level. Never adjust hardware gain.
    stream = engine.stream(capture_slot)
    try:
        for level in (-20.0, LEVEL):
            await page.send(type="tone", on=True, channels=3, freq_hz=FREQ, dbfs=level, lock_fft_bin=False)
            await page.wait(lambda: page.state["tone"]["on"] and page.state["tone"]["dbfs"] == level,
                            5, "tone level")
            await asyncio.sleep(0.7)
            end = stream.write_count()
            data = copy_range(stream, end - FS // 4, end)[:, :2].astype(float)
            peaks = np.max(np.abs(data), axis=0)
            levels = [dbfs(v) for v in np.sqrt(np.mean(data * data, axis=0))]
            print(f"Output {level:g} dBFS, analog inputs {levels[0]:.3f}, {levels[1]:.3f} dBFS, peaks {peaks}")
            require(min(levels) > level - 50 and max(peaks) * 10 ** ((LEVEL - level) / 20) < 0.995,
                    "No usable return or insufficient headroom")
    finally:
        stream.close()
    check_audio(page)
    await asyncio.sleep(2)
    for i in range(2):
        d = await page.settled(i, 5)
        require(d["rate"] == RATE and d["ref_hz"] == FREQ and not d["ref_missing"], f"Bad reference: {d}")
        require(abs(dbfs(d["r"]) - levels[i]) < 0.5, "Lock-in and ADC levels disagree")
        await page.send(type="lockin", action="autophase", index=i)
        await asyncio.sleep(1.3)
    await asyncio.sleep(1)
    for d in page.snap["demods"][:2]:
        require(abs(d["phase"]) < 0.02, f"Auto-phase failed: {d['phase']} rad")
    page.frames.clear()


async def record(page, fp, seconds):
    info = dict(sample_rate=RATE, index_rate=FS, device="E2x2", tone_hz=FREQ, tone_dbfs=LEVEL,
                outputs=[1, 2], start_utc=datetime.now(timezone.utc).isoformat(),
                time_basis="capture index divided by capture rate",
                demodulators={str(i+1): dict(input=i+1, ref_hz=FREQ, tau=0.1, poles=4, enbw=d["enbw"])
                              for i, d in enumerate(page.snap["demods"][:2])})
    fp.write("# E2x2 lock-in gain stability\n# unit: FS rms\n# info: " + json.dumps(info) + "\n"
             "time_s,X1,Y1,X2,Y2\n")
    count, start = 0, None
    deadline = time.monotonic() + seconds
    print(f"Recording {fp.name} at {RATE} Hz for up to {seconds} s")
    while count < seconds * RATE and time.monotonic() < deadline + 0.5:
        await page.wait(lambda: page.frames, 3, "lock-in frames")
        check_audio(page)
        x0, dx, values = page.frames.pop(0)
        require(abs(dx - 1/RATE) < 1e-10 and np.isfinite(values[:4]).all(), "Bad lock-in frame")
        if start is None:
            start = x0
        require(abs(x0 - start - count / RATE) < 1e-5, f"Time discontinuity at row {count}")
        for k, row in enumerate(values[:4].T):
            fp.write(f"{x0 + k*dx:.7f}," + ",".join(f"{x:.9g}" for x in row) + "\n")
            count += 1
            if count == seconds * RATE:
                break
        fp.flush()
    require(count == seconds * RATE, f"Only {count} frames captured")
    print(f"Complete: {count} rows")


def terminate(child):
    if child and child.poll() is None:
        child.terminate()
        try:
            child.wait(3)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


async def run(args, home):
    current = asyncio.current_task()
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, current.cancel)
    try:
        other = Engine("gain-probe").connect()
    except (EngineGone, FileNotFoundError):
        pass
    else:
        other.close()
        raise RuntimeError("An engine is already running")
    # Never send a tone to a gateway that is already using this port.
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe.bind(("127.0.0.1", args.port))
    env = dict(os.environ, SCM_ENGINE_ARGS="")
    engine = gateway = None
    child = subprocess.Popen([programs.engine_dir() / programs.ENGINE, "--capture-device", "E2x2",
                              "--render-device", "E2x2", "--rate", str(FS)], env=env, stdout=subprocess.DEVNULL)
    try:
        for _ in range(100):
            require(child.poll() is None, "Engine exited")
            try:
                engine = Engine("gain-stability").connect()
                break
            except (EngineGone, FileNotFoundError):
                await asyncio.sleep(0.1)
        require(engine and engine.pid == child.pid, "Could not attach to our engine")
        # Isolate the gateway's short rolling history from the user's data folder.
        gateway = subprocess.Popen(gateway_command() + ["--port", str(args.port)],
                                   env=dict(env, HOME=home), stdout=subprocess.DEVNULL)
        async with ClientSession() as http:
            for _ in range(100):
                require(gateway.poll() is None, "Gateway exited")
                try:
                    ws = await http.ws_connect(f"http://127.0.0.1:{args.port}/ws")
                    break
                except OSError:
                    await asyncio.sleep(0.1)
            else:
                raise TimeoutError("Gateway unavailable")
            async with ws:
                page = Page(ws)
                pump = asyncio.create_task(page.pump())
                try:
                    with args.csv.open("x", encoding="utf-8") as fp:
                        await setup(page, engine)
                        await record(page, fp, args.seconds)
                finally:
                    pump.cancel()
    finally:
        try:
            if engine and engine.pid == child.pid:
                engine.stop_now()
                with suppress(Exception):
                    engine.command(L.CMD_SHUTDOWN)
                    child.wait(2)
        finally:
            terminate(child)
            terminate(gateway)
            if engine:
                engine.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--seconds", type=int, default=3600)
    parser.add_argument("--port", type=int, default=8796)
    args = parser.parse_args()
    if not 1 <= args.seconds <= 3600:
        parser.error("--seconds must be from 1 to 3600")
    with TemporaryDirectory(prefix="e2x2-gain-") as home, suppress(asyncio.CancelledError, KeyboardInterrupt):
        asyncio.run(run(args, home))
