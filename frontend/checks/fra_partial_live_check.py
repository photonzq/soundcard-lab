"""Live check of the FRA's results while it measures (notes/framework/interfaces.md, Section 13.2): starts the engine
(both streams in shared mode) and the gateway, connects as the FRA page does, and plays from the speakers to the
microphone:

1. a stepped sine of 9 points from 200 Hz to 5 kHz, normalized at 1 kHz (the 1 kHz point among the steps): the
   partial results come with more points each time, each unnormalized until the 1 kHz point is in it and normalized
   after; the points of a normalized partial result equal the complete result's; the complete result has no
   "partial" field;
2. a periodic white noise of 6 periods of 2^14 frames: partial impulses come with the periods averaged so far, rising
   and below 6, then the complete impulse of 6 periods without the field;
3. a stepped sine of 12 points cancelled after a few points: the run ends cancelled, its last result stays partial,
   and no complete result follows.

About 20 s of sound at --dbfs (peak). Refuses to start while another engine runs; at the end the engine is stopped
with SHUTDOWN. The engine and the gateway are found as the other live checks find them (SCM_ENGINE_BIN,
SCM_GATEWAY_BIN, else the preset builds).

    python frontend/checks/fra_partial_live_check.py [--port 8783] [--dbfs -16]"""
import argparse
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from end_to_end_check import FAILED, check, check_at_least, engine_bin  # noqa: E402
from fra_live_check import ENDED, Page, start_run  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command, gateway_name  # noqa: E402


def base(args, **over):
    m = dict(type="fra", action="start", method="stepped", output=0, outputs=1, response=0, reference=-1,
             normalize=False, low_hz=200.0, high_hz=5000.0, points=9, dbfs=args.dbfs, settle_ms=70, dwell_ms=240,
             sweep_s=2, tail_s=1, excitation=0, order=14, repeats=4, trigger_level=0.05, filtered=False)
    m.update(over)
    return m


async def ended(page, run, timeout, what):
    await page.wait(lambda: any(s.get("run") == run and s.get("phase") in ENDED for s in page.statuses), timeout, what)
    await asyncio.sleep(0.6)  # the gateway's next reads after the end
    return [s for s in page.statuses if s.get("run") == run][-1]


async def run(args, url):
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
        page = Page(ws)
        task = asyncio.create_task(page.pump())
        try:
            await page.send(type="views", scope=False, spectrum=False, spectrogram=False, fra=True)
            await page.wait(lambda: page.state is not None and page.state["input"] is not None
                            and page.state["output"] is not None, 15, "state with input and output")
            print(f"{gateway_name()}; input {page.state['input']['device']}, output {page.state['output']['device']}")

            print("1. stepped sine, 9 points from 200 Hz to 5 kHz, normalized at 1 kHz")
            reply = await start_run(page, base(args, normalize=True), "stepped")
            check("stepped: accepted (1 = yes)", float(bool(reply.get("ok"))), 1.0, 0)
            r = reply["run"]
            last = await ended(page, r, 60, "stepped: end")
            check("stepped: complete (1 = yes)", float(last.get("phase") == "complete"), 1.0, 0)
            mine = [m for m in page.results if m.get("run") == r]
            parts = [m for m in mine if m.get("partial")]
            whole = [m for m in mine if not m.get("partial")]
            counts = [len(m["rows"][0]) for m in parts]
            print(f"  partial results: {len(parts)}, their points {counts}; complete results {len(whole)}")
            check_at_least("stepped: partial results seen while it measured", len(parts), 3)
            check("stepped: their points rise each time (1 = yes)",
                  float(all(b > a for a, b in zip(counts, counts[1:]))), 1.0, 0)
            check("stepped: one complete result, without the partial field", len(whole), 1, 0)
            if whole:
                full = whole[0]
                check_at_least("stepped: the complete result has more points than any partial one",
                               len(full["rows"][0]) - max(counts or [0]), 1)
                right = all(bool(m.get("normalized")) == (1000.0 in [round(f, 3) for f in m["rows"][0]]) for m in parts)
                check("stepped: each partial result normalized exactly when its 1 kHz point is in (1 = yes)",
                      float(right), 1.0, 0)
                worst = 0.0
                for m in parts:
                    if not m.get("normalized"):
                        continue
                    for i, f in enumerate(m["rows"][0]):
                        j = full["rows"][0].index(f)
                        for row in (1, 2):
                            a, b = m["rows"][row][i], full["rows"][row][j]
                            if a is not None and b is not None:
                                worst = max(worst, abs(a - b))
                check("stepped: a normalized partial point against the complete result's (largest dB or deg)",
                      worst, 0.0, 1e-9)
                check("stepped: the complete result normalized (1 = yes)", float(bool(full.get("normalized"))), 1.0, 0)

            print("2. periodic white noise, 6 periods of 2^14 frames")
            reply = await start_run(page, base(args, method="impulse", excitation=2, order=14, repeats=6,
                                               low_hz=100.0, high_hz=10000.0), "periodic")
            check("periodic: accepted (1 = yes)", float(bool(reply.get("ok"))), 1.0, 0)
            r = reply["run"]
            last = await ended(page, r, 60, "periodic: end")
            check("periodic: complete (1 = yes)", float(last.get("phase") == "complete"), 1.0, 0)
            mine = [m for m in page.impulses if m.get("run") == r]
            parts = [m for m in mine if m.get("partial")]
            whole = [m for m in mine if not m.get("partial")]
            periods = [m.get("periods") for m in parts]
            print(f"  partial impulses: {len(parts)}, periods {periods}; complete {[m.get('periods') for m in whole]}")
            check_at_least("periodic: partial impulses seen while it measured", len(parts), 2)
            check("periodic: their periods rise and stay below 6 (1 = yes)",
                  float(all(b > a for a, b in zip(periods, periods[1:])) and all(0 < p < 6 for p in periods)), 1.0, 0)
            check("periodic: one complete impulse of 6 periods, without the partial field (1 = yes)",
                  float(len(whole) == 1 and whole[0].get("periods") == 6), 1.0, 0)

            print("3. stepped sine of 12 points, cancelled after a few points")
            reply = await start_run(page, base(args, points=12), "cancelled run")
            r = reply["run"]
            await page.wait(lambda: sum(1 for m in page.results if m.get("run") == r) >= 3, 30, "three partial results")
            await page.send(type="fra", action="cancel")
            last = await ended(page, r, 20, "cancelled run: end")
            mine = [m for m in page.results if m.get("run") == r]
            print(f"  status: {last.get('phase')}, {last.get('done')} of {last.get('total')}; results "
                  f"{[len(m['rows'][0]) for m in mine]}")
            check("cancelled: the run ended cancelled (1 = yes)", float(last.get("phase") == "cancelled"), 1.0, 0)
            check("cancelled: every result of the run partial, none complete (1 = yes)",
                  float(bool(mine) and all(m.get("partial") for m in mine)), 1.0, 0)
            check_at_least("cancelled: points kept", len(mine[-1]["rows"][0]) if mine else 0, 3)
        finally:
            if page.state and page.state.get("fra_phase") not in ENDED + ("idle",):
                await page.send(type="fra", action="cancel")
                await asyncio.sleep(0.5)
            task.cancel()
            await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8783)
    ap.add_argument("--dbfs", type=float, default=-16.0, help="the excitation's peak level (dBFS)")
    args = ap.parse_args()
    bindir = engine_bin()
    try:  # only one engine can run on a computer: never start a second one or stop another program's
        probe = Engine("fra-partial-probe").connect()
        pid = probe.pid
        probe.close()
        print(f"an engine is already running (process {pid}); not started. Run this check when no engine runs.")
        return 2
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    logdir = Path(tempfile.mkdtemp(prefix="scm-fra-partial-"))
    elog = open(logdir / "engine.txt", "w")
    glog = open(logdir / "gateway.txt", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT)
    gw = None
    try:
        t0 = time.monotonic()
        while True:  # the engine is up once its directory names it
            pid = None
            try:
                probe = Engine("fra-partial-probe").connect()
                pid = probe.pid
                probe.close()
            except (EngineGone, FileNotFoundError, ValueError, OSError):
                pass
            if pid == eng.pid:
                break
            if eng.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError(f"the engine did not start; see {logdir / 'engine.txt'}")
            time.sleep(0.2)
        time.sleep(1.0)  # the streams settle
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        asyncio.run(run(args, f"http://127.0.0.1:{args.port}"))
    except (TimeoutError, RuntimeError) as e:
        FAILED.append(f"stopped early: {e}")
        print(f"  FAIL stopped early: {e}")
    finally:
        if gw is not None:
            gw.terminate()
            try:
                gw.wait(5)
            except subprocess.TimeoutExpired:
                gw.kill()
        try:
            e = Engine("fra-partial-stop").connect()
            if e.pid == eng.pid:  # SHUTDOWN only to the engine this check started
                e.command(L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except Exception:
            eng.terminate()
        elog.close()
        glog.close()
    print(f"logs in {logdir}")
    if not FAILED:
        shutil.rmtree(logdir, ignore_errors=True)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
