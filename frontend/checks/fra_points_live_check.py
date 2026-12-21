"""Live check of a stepped sine with more points than one window of the engine's FRA result (128 columns;
notes/framework/interfaces.md, Section 13.2; framework_plan.md, Section 57). It starts the engine (both streams in
shared mode) and a gateway, and measures 300 points from 200 Hz to 10 kHz through the computer's speaker and
microphone, normalized at 1 kHz:

1. Gateway A starts the run. Its partial results must grow past 128 columns, never shrink, and end in a complete
   table of 301 columns (the 300 points and the 1 kHz point added between them) whose frequencies rise from 200 Hz
   to 10 kHz and whose 1 kHz column reads 0 dB, its phase as measured (the gain alone is normalized, plan Section 115).
2. Gateway B, started while the run measures, first sees only the newest window. It asks with the status command for
   the columns it lacks, the engine's worker serves them, and at the end B must hold the same 301 columns as A.
3. Gateway C, started after the run, gets the earlier windows from the engine's command thread and must hold the
   same 301 columns too.

About 40 s of tones play at --dbfs (peak) on output 1. The gateways and the engine are stopped at the end (the engine
with the SHUTDOWN command, only if this check started it). Each check prints its value, the reference, the error and
the tolerance.

    python frontend/checks/fra_points_live_check.py [--port 8781] [--dbfs -16]

The engine and the gateway are those SCM_ENGINE_BIN and SCM_GATEWAY_BIN name, or the preset builds."""
import argparse
import asyncio
import math
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from end_to_end_check import FAILED, check, engine_bin  # noqa: E402
from fra_live_check import Page, follow_run, start_run  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command, gateway_name  # noqa: E402

POINTS, LOW, HIGH = 300, 200.0, 10000.0


def columns(res):
    return len(res["rows"][0]) if res and res.get("rows") else 0


def same_table(a, b):
    """The largest difference between two results' rows (NaN where only one of them is missing, 0 where both are)."""
    worst = 0.0
    if len(a["rows"]) != len(b["rows"]):
        return math.nan
    for ra, rb in zip(a["rows"], b["rows"]):
        if len(ra) != len(rb):
            return math.nan
        for x, y in zip(ra, rb):
            if x is None and y is None:
                continue
            if x is None or y is None:
                return math.nan
            worst = max(worst, abs(x - y))
    return worst


async def connect(http, url):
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
    await page.send(type="views", scope=False, spectrum=False, spectrogram=False, fra=True)
    await page.wait(lambda: page.state is not None and page.state["input"] is not None, 15, "state with input")
    return page, task


def complete_of(page, run):
    done = [r for r in page.results if r.get("run") == run and not r.get("partial")]
    return done[-1] if done else None


async def run(args, start_gateway):
    async with ClientSession() as http:
        page_a, task_a = await connect(http, f"http://127.0.0.1:{args.port}")
        tasks = [task_a]
        try:
            print(f"{gateway_name()}; stepped sine: {POINTS} points, {LOW:g} Hz to {HIGH:g} Hz, {args.dbfs:g} dBFS on "
                  "output 1, response input 1, normalized at 1 kHz")
            msg = dict(type="fra", action="start", method="stepped", output=0, outputs=1, response=0, reference=-1,
                       normalize=True, low_hz=LOW, high_hz=HIGH, points=POINTS, dbfs=args.dbfs, settle_ms=10,
                       dwell_ms=50, sweep_s=2, tail_s=1, excitation=0, order=15, repeats=4, trigger_level=0.05,
                       filtered=False)
            reply = await start_run(page_a, msg, "stepped")
            check("A: the start accepted (1 = yes)", float(bool(reply.get("ok"))), 1.0, 0)
            if not reply.get("ok"):
                return
            run_id = reply["run"]
            want = POINTS + 1  # the 1 kHz point lies inside the range and is added as a column
            check("A: the reply's total, the points and the 1 kHz point (inside the range, not hidden)",
                  reply.get("total", -1), POINTS + 1, 0)

            # 2. a second gateway while the run measures, once A holds more than one window
            await page_a.wait(lambda: any(r.get("run") == run_id and columns(r) > 140 for r in page_a.results), 120,
                              "A: a partial result past 140 columns")
            start_gateway(args.port + 1)
            page_b, task_b = await connect(http, f"http://127.0.0.1:{args.port + 1}")
            tasks.append(task_b)
            print("  gateway B started while the run measures")

            last = await follow_run(page_a, run_id, 300, "stepped")
            check("A: the run complete (1 = yes)", float(last.get("phase") == "complete"), 1.0, 0)
            await page_a.wait(lambda: complete_of(page_a, run_id) is not None, 10, "A: the complete result")
            await page_b.wait(lambda: complete_of(page_b, run_id) is not None, 30, "B: the complete result")
            a, b = complete_of(page_a, run_id), complete_of(page_b, run_id)

            partial = [columns(r) for r in page_a.results if r.get("run") == run_id and r.get("partial")]
            print(f"  A: {len(partial)} partial results, columns {partial[:3]} ... {partial[-3:]}")
            check("A: the partial results grew past one window (largest columns, at least 129)",
                  float(max(partial) >= 129), 1.0, 0)
            check("A: the partial results never shrank (1 = yes)",
                  float(all(x <= y for x, y in zip(partial, partial[1:]))), 1.0, 0)
            check("A: the complete table's columns, the points and the 1 kHz point", columns(a), want, 0)
            f = a["rows"][0]
            check("A: the frequencies rise (1 = yes)", float(all(x < y for x, y in zip(f, f[1:]))), 1.0, 0)
            check("A: the first frequency (Hz)", f[0], LOW, 1e-3)
            check("A: the last frequency (Hz)", f[-1], HIGH, 1e-2)
            check("A: normalized (1 = yes)", float(a.get("normalized") is True), 1.0, 0)
            k = min(range(len(f)), key=lambda i: abs(f[i] - 1000.0))
            check("A: a column at 1 kHz (Hz)", f[k], 1000.0, 1e-3)
            check("A: the 1 kHz column's gain after normalizing (dB)", a["rows"][1][k], 0.0, 1e-4)
            # the 1k Norm divides the gain only, the phase stays as measured (framework_plan.md, Section 115.1, Eq. 471)
            check("A: the phase not divided at 1 kHz (norm_deg, deg)", a.get("norm_deg", math.nan), 0.0, 1e-9)
            p1k = a["rows"][2][k]
            check("A: the 1 kHz column's phase as measured, an angle within +-180 deg (1 = yes)",
                  float(p1k is not None and math.isfinite(p1k) and abs(p1k) <= 180.0), 1.0, 0)
            print(f"  A: the phase at 1 kHz as measured {p1k} deg")
            valid = sum(1 for v in a["rows"][1] if v is not None)
            print(f"  A: {valid} of {columns(a)} columns with a gain; gain at 300 Hz "
                  f"{a['rows'][1][min(range(len(f)), key=lambda i: abs(f[i] - 300))]}, at 5 kHz "
                  f"{a['rows'][1][min(range(len(f)), key=lambda i: abs(f[i] - 5000))]} dB")
            check("B (started during the run): the complete table's columns", columns(b), want, 0)
            check("B: its table against A's (largest difference)", same_table(a, b), 0.0, 1e-9)

            # 3. a third gateway after the run
            start_gateway(args.port + 2)
            page_c, task_c = await connect(http, f"http://127.0.0.1:{args.port + 2}")
            tasks.append(task_c)
            print("  gateway C started after the run")
            await page_c.wait(lambda: complete_of(page_c, run_id) is not None and columns(complete_of(page_c, run_id))
                              == want, 30, "C: the complete result with all columns")
            c = complete_of(page_c, run_id)
            check("C (started after the run): the complete table's columns", columns(c), want, 0)
            check("C: its table against A's (largest difference)", same_table(a, c), 0.0, 1e-9)
        finally:
            for t in tasks:
                t.cancel()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8781)
    ap.add_argument("--dbfs", type=float, default=-16.0,
                    help="the excitation's peak level (dBFS); the built-in speaker needs it this loud to be heard")
    args = ap.parse_args()
    bindir = engine_bin()
    try:  # only one engine can run on a computer: never start a second one or stop another program's
        probe = Engine("fra-points-probe").connect()
        pid = probe.pid
        probe.close()
        print(f"an engine is already running (process {pid}); not started. Run this check when no engine runs.")
        return 2
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    logdir = Path(tempfile.mkdtemp(prefix="scm-fra-points-"))
    print(f"engine {bindir / programs.ENGINE}; logs in {logdir}")
    elog = open(logdir / "engine.txt", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT)
    gateways, glogs = [], []

    def start_gateway(port):
        log = open(logdir / f"gateway-{port}.txt", "w")
        glogs.append(log)
        gateways.append(subprocess.Popen(gateway_command() + ["--port", str(port)], stdout=log,
                                         stderr=subprocess.STDOUT))

    try:
        t0 = time.monotonic()
        while True:  # the engine is up once its directory names it
            pid = None
            try:
                probe = Engine("fra-points-probe").connect()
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
        start_gateway(args.port)
        asyncio.run(run(args, start_gateway))
    except (TimeoutError, RuntimeError) as e:
        FAILED.append(f"stopped early: {e}")
        print(f"  FAIL stopped early: {e}")
    finally:
        for gw in gateways:
            gw.terminate()
            try:
                gw.wait(5)
            except subprocess.TimeoutExpired:
                gw.kill()
        try:
            e = Engine("fra-points-stop").connect()
            if e.pid == eng.pid:  # SHUTDOWN only to the engine this check started
                r = e.command(L.CMD_SHUTDOWN)
                print(f"engine: {r['reply']}")
            e.close()
            eng.wait(10)
        except Exception as ex:
            print(f"engine did not stop by command ({ex}); terminating it")
            eng.terminate()
        elog.close()
        for log in glogs:
            log.close()
    if not FAILED:
        shutil.rmtree(logdir, ignore_errors=True)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}; logs in {logdir}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
