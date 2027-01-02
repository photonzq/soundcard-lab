"""Which output reaches which input, and at what gain: the loop's matrix before the live suite (framework_plan.md,
Section 36.10). Starts the engine in shared mode on the system's default devices and the gateway (gateway_cmd.py, a
data folder of its own), plays a 1 kHz tone at --dbfs on each output alone, then on none, and prints each input's level
at 1 kHz from the input spectrum (flat top, 8192 points, three new segments), and the gain from the tone's level. Plays
sound on the default output.

    python loop_probe.py [--dbfs -30] [--port 8799]"""
import argparse
import asyncio
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession

CHECKS = Path(__file__).resolve().parents[4] / "frontend" / "checks"
sys.path.insert(0, str(CHECKS))
sys.path.insert(0, str(CHECKS.parent))
from end_to_end_check import Page, engine_bin  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

FREQ = 1000.0


async def probe(port, dbfs):
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                ws = await http.ws_connect(f"http://127.0.0.1:{port}/ws")
                break
            except OSError:
                if time.monotonic() - t0 > 15:
                    raise
                await asyncio.sleep(0.2)
        page = Page(ws)
        task = asyncio.create_task(page.pump())
        await page.wait(lambda: page.state is not None and page.state["input"] is not None, 15, "state with input")
        inp, out = page.state["input"], page.state["output"]
        n_in, n_out = inp["channels"], (out or {}).get("channels", 0)
        print(f"input {inp['device']}, {inp['rate']} Hz, {n_in} channels; output {out['device'] if out else None}, "
              f"{n_out} channels")
        await page.send(type="views", scope=False, spectrum=True, spectrogram=False)
        await page.send(type="spectrum", nfft=8192, window="flattop", average="linear", length_by="unbounded")

        async def levels():
            sp = await page.fresh_spectrum(3)
            k = int(round(FREQ / sp["dx"]))
            return [float(sp["data"][c, max(0, k - 3):k + 4].max()) for c in range(n_in)]

        await page.send(type="tone", on=False)
        await asyncio.sleep(0.8)
        floor = await levels()
        print("tone off:        " + "  ".join(f"in {c + 1} {v:7.1f} dBFS" for c, v in enumerate(floor)))
        for o in range(n_out):
            await page.send(type="tone", on=True, freq_hz=FREQ, dbfs=dbfs, channels=1 << o)
            await asyncio.sleep(0.8)  # the output's queue, both buffers and the cable
            lv = await levels()
            print(f"out {o + 1} at {dbfs:.0f} dBFS: " +
                  "  ".join(f"in {c + 1} {v:7.1f} dBFS (gain {v - dbfs:+6.1f} dB, {v - floor[c]:5.1f} dB over "
                            f"the floor)" for c, v in enumerate(lv)))
        await page.send(type="tone", on=False)
        await asyncio.sleep(0.3)
        task.cancel()
        await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dbfs", type=float, default=-30.0)
    ap.add_argument("--port", type=int, default=8799)
    a = ap.parse_args()
    logdir = Path(tempfile.mkdtemp(prefix="scm-loop-probe-"))
    elog, glog = open(logdir / "engine.txt", "w"), open(logdir / "gateway.txt", "w")
    eng = subprocess.Popen([str(engine_bin() / programs.ENGINE), "--capture-shared", "--render-shared"],
                           stdout=elog, stderr=subprocess.STDOUT)
    gw = None
    try:
        t0 = time.monotonic()
        while True:
            pid = None
            try:
                e = Engine("loop-probe").connect()
                pid = e.pid
                e.close()
            except EngineGone:
                pass
            if pid == eng.pid:
                break
            if eng.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError(f"the engine did not start; see {logdir / 'engine.txt'}")
            time.sleep(0.2)
        gw = subprocess.Popen(gateway_command() + ["--port", str(a.port)], stdout=glog, stderr=subprocess.STDOUT)
        asyncio.run(probe(a.port, a.dbfs))
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("loop-probe-stop").connect()
            e.command(L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except Exception:
            eng.terminate()
        elog.close()
        glog.close()
    print(f"logs in {logdir}")


if __name__ == "__main__":
    main()
