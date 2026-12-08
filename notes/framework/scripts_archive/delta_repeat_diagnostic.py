"""Diagnostic behind the 2 ms guard of the offset's measurement (framework_plan.md, Section 24.5): six offset
measurements in one engine session, printing the gateway's message for each (offset, peak ratio, where the next peak
lies). Starts its own engine and gateway (refuses if an engine runs) and plays six noise bursts of 0.5 s at -20 dBFS.
The engine comes from SCM_ENGINE_BIN or the build folder of frontend/checks/end_to_end_check.py.
Run:  python delta_repeat_diagnostic.py"""
import asyncio
import subprocess
import sys
import tempfile
import time
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[3] / "frontend"
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(FRONTEND / "checks"))
from aiohttp import ClientSession  # noqa: E402
from delta_end_to_end_check import Page  # noqa: E402
from end_to_end_check import engine_bin  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

PORT = 8775


class Args:
    dbfs, seconds = -20.0, 0.5


async def run():
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                ws = await http.ws_connect(f"http://127.0.0.1:{PORT}/ws")
                break
            except OSError:
                if time.monotonic() - t0 > 15:
                    raise
                await asyncio.sleep(0.2)
        p = Page(ws)
        task = asyncio.create_task(p.pump())
        await p.until(lambda: p.state is not None and p.state["input"] is not None and "delta" in p.state, 20, "state")
        for k in range(6):
            d = await p.measure(Args)
            print(f"    run {k + 1}: ratio {d['ratio']:.2f}, next {d.get('next_ms', float('nan')):+.2f} ms, "
                  f"quality {d['quality']:.3f}")
            await asyncio.sleep(0.5)
        task.cancel()
        await ws.close()


def main():
    try:
        e = Engine("diag-probe")
        e.connect()
        print("an engine is running; not started")
        return
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    logs = Path(tempfile.mkdtemp(prefix="scm-delta-diag-"))
    eng = subprocess.Popen([str(engine_bin() / "engine.exe"), "--capture-shared", "--render-shared"],
                           stdout=open(logs / "engine.log", "w"), stderr=subprocess.STDOUT)
    gw = None
    try:
        time.sleep(1.5)
        gw = subprocess.Popen([sys.executable, str(FRONTEND / "gateway.py"), "--port", str(PORT)],
                              stdout=open(logs / "gateway.log", "w"), stderr=subprocess.STDOUT)
        asyncio.run(run())
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("diag-stop")
            e.connect()
            if e.pid == eng.pid:  # SHUTDOWN only to the engine this script started
                e.command(L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except (EngineGone, FileNotFoundError, ValueError, OSError, subprocess.TimeoutExpired):
            if eng.poll() is None:
                eng.kill()


if __name__ == "__main__":
    main()
