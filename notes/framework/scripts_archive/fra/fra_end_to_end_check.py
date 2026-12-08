"""Measure a stepped sine through the default speakers and microphones with other views subscribed.

Use a quiet room and two capture channels for the acoustic H1/H2 smoke test. This checks delivery,
normalization and the estimator identities, not the physical response of the two microphones.
"""
import argparse
import asyncio
import io
import json
import struct
import subprocess
import sys
import tempfile
import time
import wave
import winsound
from pathlib import Path

import numpy as np
from aiohttp import ClientSession, WSMsgType

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "frontend" / "checks"))
from end_to_end_check import FRONTEND, Engine, EngineGone, L, Page, engine_bin
from lockin_end_to_end_check import DEMOD, Page as LockinPage
from scm_client.reader import copy_range


async def wait_until(condition, timeout=20):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = condition()
        if value:
            return value
        await asyncio.sleep(0.05)
    raise TimeoutError("Timed out waiting for a page response.")


async def drain(ws, latest):
    async for msg in ws:
        if msg.type == WSMsgType.TEXT:
            m = json.loads(msg.data)
            latest[m["type"]] = m


async def exercise(port, level, engine):
    base = f"http://127.0.0.1:{port}"
    async with ClientSession() as http:
        for _ in range(80):
            try:
                async with http.get(base + "/fra") as response:
                    assert response.status == 200
                    assert "/static/fra.js" in await response.text()
                break
            except OSError:
                await asyncio.sleep(0.125)
        else:
            raise TimeoutError("Gateway did not start.")

        async with (http.ws_connect(base + "/ws") as scope_ws,
                    http.ws_connect(base + "/ws") as gen_ws,
                    http.ws_connect(base + "/ws") as lockin_ws,
                    http.ws_connect(base + "/ws") as fra_ws):
            scope, generator = Page(scope_ws), Page(gen_ws)
            lockin = LockinPage(lockin_ws)
            fra = {}
            async with asyncio.TaskGroup() as tasks:
                tasks.create_task(scope.pump())
                tasks.create_task(generator.pump())
                tasks.create_task(lockin.pump())
                tasks.create_task(drain(fra_ws, fra))
                await generator.send(type="views", scope=False, spectrum=False, spectrogram=False,
                                     out_scope=True, out_spectrum=True)
                views = dict(type="views", scope=False, spectrum=False, spectrogram=False, fra=True)
                await fra_ws.send_json(views)
                await lockin.send(type="views", scope=False, spectrum=False, spectrogram=False, lockin=True)
                await wait_until(lambda: scope.scope is not None and generator.out_scope is not None and
                                 fra.get("state", {}).get("fra_available") and lockin.state is not None)
                await lockin.message_after(action="set", index=0, rate=100, settings=DEMOD)
                await wait_until(lambda: lockin.frames)
                await wait_until(lambda: "fra_status" in fra)
                settings = dict(type="fra", action="start", low_hz=200, high_hz=5000, dbfs=level,
                                settle_ms=75, dwell_ms=210, points=9, output=0, response=0,
                                reference=-1, normalize=True)

                async def start_run(**overrides):
                    fra.pop("fra_reply", None)
                    await fra_ws.send_json(settings | overrides)
                    reply = await wait_until(lambda: fra.get("fra_reply"))
                    assert reply["ok"], reply
                    return reply["run"]

                async def terminal(run, phase):
                    status = await wait_until(lambda: fra.get("fra_status", {}).get("run") == run and
                                              fra["fra_status"]["phase"] in ("complete", "failed", "cancelled") and
                                              fra["fra_status"])
                    assert status["phase"] == phase, status

                run = await start_run()
                counts = (scope.spectra, generator.out_frames, len(lockin.frames))
                reply = await asyncio.to_thread(engine.command, L.CMD_TONE_SET, args=(900, -45))
                assert reply["result_code"] != 0 and "FRA" in reply["reply"], reply
                await terminal(run, "complete")
                single = fra["fra_result"]
                assert single["run"] == run and single["normalized"], single
                f, db, phase, *_ = single["rows"]
                i = f.index(1000.0)
                assert db[i] == phase[i] == 0.0
                assert (scope.spectra > counts[0] + 2 and generator.out_frames > counts[1] + 2 and
                        len(lockin.frames) > counts[2] + 2)
                print("Single channel: exact 1 kHz anchor at 0 dB and 0°. Scope, generator and lock-in kept receiving.")

                if fra["state"]["input"]["channels"] >= 2:
                    run = await start_run(reference=0, response=1)
                    await terminal(run, "complete")
                    pair = fra["fra_result"]
                    assert pair["run"] == run and not pair["normalized"] and pair["reference"] == 0, pair
                    _, h1, p1, h2, p2, coherence = np.asarray(pair["rows"], dtype=float)
                    valid = np.isfinite(h1)
                    assert valid.sum() >= 2 and np.all((coherence[valid] > 0) & (coherence[valid] <= 1))
                    np.testing.assert_allclose(h1[valid] - h2[valid], 20 * np.log10(coherence[valid]), atol=2e-5)
                    np.testing.assert_allclose(p1[valid], p2[valid], atol=2e-5)
                    print(f"Two channels: H1, H2 and coherence delivered for {valid.sum()} points.")
                else:
                    print("Two-channel acoustic check skipped for a one-channel input.")

                run = await start_run(low_hz=2500, high_hz=5500, points=5)
                await terminal(run, "complete")
                off_band = fra["fra_result"]
                assert off_band["run"] == run and off_band["normalized"]
                assert len(off_band["rows"][0]) == 5 and min(off_band["rows"][0]) == 2500.0
                assert fra["fra_status"]["total"] == 6
                print("An out-of-band 1 kHz anchor was measured and excluded from the displayed points.")

                completed = fra["fra_result"]["run"]
                run = await start_run()
                await fra_ws.send_json({"type": "fra", "action": "cancel"})
                await terminal(run, "cancelled")
                assert fra["fra_result"]["run"] == completed
                async with http.ws_connect(base + "/ws") as late_ws:
                    late = {}
                    task = tasks.create_task(drain(late_ws, late))
                    await late_ws.send_json(views)
                    result = await wait_until(lambda: late.get("fra_result"))
                    assert result["run"] == completed
                    task.cancel()
                print("Cancellation left the last completed result available to a new page.")

                for reference, response_input in ((-1, 0), (0, 1)):
                    if reference >= 0 and fra["state"]["input"]["channels"] < 2:
                        continue
                    run = await start_run(method="impulse", sweep_s=1.15, tail_s=0.35, low_hz=100, high_hz=9000,
                                          reference=reference, response=response_input)
                    await terminal(run, "complete")
                    ir = fra["fra_impulse"]
                    assert ir["run"] == run and ir["reference"] == reference, ir
                    async with http.get(base + f"/fra/impulse/{run}") as payload:
                        assert payload.status == 200
                        wire = await payload.read()
                    x = np.frombuffer(wire, dtype="<f4")
                    assert x.size == ir["end_frame"] - ir["first_frame"] and np.isfinite(x).all()
                    assert np.argmax(abs(x)) + ir["first_frame"] == ir["peak_frame"]
                    async with http.get(base + f"/fra/impulse/{run}?wav=1") as payload:
                        assert payload.status == 200 and payload.content_type == "audio/wav"
                        wav = await payload.read()
                    cue = wav.index(b"cue ")
                    assert struct.unpack_from("<I", wav, cue + 32)[0] == -ir["first_frame"]
                    data = wav.index(b"data", cue + 36)
                    assert wav[data + 8:] == wire

                    ms_per_frame = 1000 / ir["sample_rate"]
                    peak_ms = ir["peak_frame"] * ms_per_frame
                    gate = dict(type="fra", action="gate", run=run,
                                start_ms=max(peak_ms - 3, ir["first_frame"] * ms_per_frame),
                                end_ms=min(peak_ms + 35, ir["end_frame"] * ms_per_frame), taper_ms=1)
                    await fra_ws.send_json(gate | dict(revision=1, at_peak=False))
                    absolute = await wait_until(lambda: fra.get("fra_gate", {}).get("revision") == 1 and
                                                fra["fra_gate"])
                    await fra_ws.send_json(gate | dict(revision=2, at_peak=True))
                    relative = await wait_until(lambda: fra.get("fra_gate", {}).get("revision") == 2 and
                                                fra["fra_gate"])
                    f, db, phase = np.asarray(absolute["rows"])
                    np.testing.assert_allclose(db, relative["rows"][1], atol=1e-10)
                    difference = (np.asarray(relative["rows"][2]) - phase - 0.36 * f * peak_ms + 180) % 360 - 180
                    np.testing.assert_allclose(difference, 0, atol=1e-9)
                    print(f"Impulse with reference {reference}: peak {peak_ms:.2f} ms, WAV cue and gate phase verified.")

                last_impulse = fra["fra_impulse"]["run"]
                run = await start_run(method="impulse", sweep_s=3, tail_s=0.35)
                await wait_until(lambda: fra.get("fra_status", {}).get("run") == run and
                                 fra["fra_status"]["phase"] == "measuring")
                await fra_ws.send_json({"type": "fra", "action": "cancel"})
                await terminal(run, "cancelled")
                assert fra["fra_impulse"]["run"] == last_impulse
                print("A sweep cancelled during playback without replacing the completed impulse.")

                run = await start_run(method="impulse", sweep_s=3, tail_s=0.35)
                await wait_until(lambda: fra.get("fra_status", {}).get("run") == run and
                                 fra["fra_status"]["phase"] == "measuring")
                with engine._lock:
                    generation = await asyncio.wait_for(asyncio.to_thread(engine.stop_now), 0.5)
                async with http.post(base + "/stop", json={}) as posted:
                    assert posted.status == 200
                    assert (await posted.json())["generation"] == generation + 1
                assert engine.stop_state() == (generation + 1, True)
                await terminal(run, "cancelled")
                assert fra["fra_impulse"]["run"] == last_impulse
                state = engine.state()
                slot = next(i for i, stream in enumerate(state["streams"])
                            if stream["in_use"] and int(stream["direction"]) == 1)
                output = engine.stream(slot)
                try:
                    first = output.write_count()
                    await wait_until(lambda: output.write_count() >= first + output.rate // 3)
                    end = output.write_count()
                    assert np.count_nonzero(copy_range(output, end - 480, end)) == 0
                finally:
                    output.close()
                reply = await asyncio.to_thread(engine.command, L.CMD_RESUME, iargs=(generation,))
                assert reply["result_code"] != 0
                async with http.post(base + "/resume", json={}) as posted:
                    assert posted.status == 200, await posted.text()
                assert engine.stop_state() == (generation + 1, False)
                print("Urgent Stop bypassed the command lock, cancelled playback, and required a matching Resume.")

                for excitation in (1, 2, 3, 4, 5):
                    run = await start_run(method="impulse", excitation=excitation, sweep_s=0.5, tail_s=0.2,
                                          low_hz=120, high_hz=8000, order=14, repeats=2)
                    await terminal(run, "complete")
                    assert fra["fra_impulse"]["run"] == run and fra["fra_impulse"]["excitation"] == excitation
                print("Linear sweep, periodic white, pink and speech-shaped noise, and MLS returned impulses.")

                run = await start_run(method="impulse", excitation=6, sweep_s=0.3, tail_s=0.2, trigger_level=0.99)
                await terminal(run, "failed")
                assert "timed out" in fra["fra_status"]["message"], fra["fra_status"]
                run = await start_run(method="impulse", excitation=6, sweep_s=4, tail_s=0.2, trigger_level=0.003)
                sound = io.BytesIO()
                t = np.arange(2400) / 48000
                with wave.open(sound, "wb") as wav:
                    wav.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
                    wav.writeframes((4000 * np.sin(2 * np.pi * 1000 * t) * np.hanning(t.size)).astype("<i2").tobytes())
                await asyncio.to_thread(winsound.PlaySound, sound.getvalue(), winsound.SND_MEMORY)
                await terminal(run, "complete")
                assert fra["fra_impulse"]["run"] == run and fra["fra_impulse"]["excitation"] == 6
                print("External trigger timed out when idle and captured a separately played pulse.")
                await scope_ws.close()
                await gen_ws.close()
                await lockin_ws.close()
                await fra_ws.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8774)
    parser.add_argument("--dbfs", type=float, default=-24.0)
    args = parser.parse_args()
    logdir = Path(tempfile.mkdtemp(prefix="scm-fra-e2e-"))
    print(f"Logs in {logdir}")
    gateway = engine = None
    with (logdir / "engine.txt").open("w") as elog, (logdir / "gateway.txt").open("w") as glog:
        proc = subprocess.Popen([str(engine_bin() / "engine.exe"), "--capture-shared", "--render-shared"],
                                stdout=elog, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 10
            while engine is None and proc.poll() is None and time.monotonic() < deadline:
                try:
                    candidate = Engine("fra-test").connect()
                except EngineGone:
                    time.sleep(0.1)
                    continue
                if candidate.pid != proc.pid:
                    candidate.close()
                    raise RuntimeError("Another engine holds the directory.")
                engine = candidate
            if engine is None:
                raise RuntimeError("The test engine failed to start.")
            gateway = subprocess.Popen([sys.executable, str(FRONTEND / "gateway.py"), "--port", str(args.port)],
                                       stdout=glog, stderr=subprocess.STDOUT)
            asyncio.run(exercise(args.port, args.dbfs, engine))
        finally:
            if gateway is not None:
                gateway.terminate()
                gateway.wait(5)
            if engine is not None:
                try:
                    engine.command(L.CMD_SHUTDOWN)
                    proc.wait(5)
                finally:
                    engine.close()
            if proc.poll() is None:
                proc.terminate()
                proc.wait(5)


if __name__ == "__main__":
    main()
