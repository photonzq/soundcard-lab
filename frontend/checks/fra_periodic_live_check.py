"""Live check of the impulse method's periodic stimuli through a gateway (notes/framework/framework_plan.md, Section 40;
interfaces.md, Section 13). Like fra_live_check.py it starts the engine (both streams shared) and the gateway, connects
as the FRA page does, and measures the path from the computer's built-in speaker to its microphone (no cable):

1. Periodic white noise of order 15 with the level set as the rms, averaged over 1 period and over 8 periods, then an
   MLS of order 15 over 4 periods: each run's reply and its period count while it measures (`fra_status`: done up to
   P, total P + 1), the `fra_impulse` record (the periods averaged, the level asked as the rms, the rms as played equal
   to the level asked, the peak as played above it for the noise and 3.01 dB below it for the MLS, the impulse one
   period long from min(0.1 s, N/4) before the origin), the samples from `GET /fra/impulse/{run}`, and the impulse's
   peak over its floor: the rms over the quarter of the period that lies half a period after the peak.
2. The floor with 8 periods against the floor with 1, from two more runs of the periodic white noise 20 dB under
   --rms: noise that is not locked to the stimulus falls by 10 log10 8 = 9 dB; the room, the speaker's distortion and
   its drift are locked or slow, so the check asks for 3 dB. At --rms itself a loop of little noise leaves a floor
   locked to the stimulus, its own distortion of the noise, which no average lowers (framework_plan.md, Section 37.5,
   the fourth run); 20 dB under it noise sets the floor through a cable as through the air.
3. A synchronized sweep of the same band at the same rms (a sine: its peak level), and the gate of the page round the
   peak (5 ms before it to 50 ms after it) applied to it and, before the sweep replaces it in the gateway, to the
   8-period noise run: the two gated responses
   measure the same path, so their median difference from 300 Hz to 5 kHz stays within 1.5 dB.

About 18 s of sound in all, at --rms dBFS re a full-scale sine on output 1 and 20 dB under it. Each check prints its
value, the reference or bound, the error and the tolerance; the room enters every acoustic check, so each is judged
with the margin its line states. At the end the gateway and the engine are stopped (the engine with the SHUTDOWN
command).

    python frontend/checks/fra_periodic_live_check.py [--port 8782] [--rms -22]

The engine and the gateway are the ones programs.py and gateway_cmd.py find (SCM_ENGINE_BIN, SCM_GATEWAY_BIN, or the
preset builds)."""
import argparse
import asyncio
import math
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from aiohttp import ClientSession

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fra_live_check import (FAILED, MID_BAND, Page, check, check_at_least, check_between, engine_bin,  # noqa: E402
                            follow_run, gate_checks, get, start_run)
from fra_live_check import Engine, EngineGone, L, gateway_command, programs  # noqa: E402

LOW, HIGH, ORDER = 100.0, 10000.0, 15
# The floors of 1 and 8 periods are compared this far under --rms, where noise sets the floor through a cable as
# through the air (framework_plan.md, Section 37.5, the fourth run: through the USB interface's loop at -22 dBFS rms the
# floor, 80.7 dB under the impulse's peak, repeated with the stimulus and fell by 0.24 dB; at -42 dBFS rms by 6.3 dB).
QUIET_DB = 20.0


async def periodic_run(http, url, page, rate, args, excitation, periods, what, rms=None):
    """One periodic run at rms dBFS (--rms when not given): its checks, and (run, samples, first frame, peak frame,
    floor in dB). The impulse's peak over its floor is checked at --rms only: a run under it is for its floor."""
    level = args.rms if rms is None else rms
    N = (1 << ORDER) - (1 if excitation == 4 else 0)
    print(f"{what}: order {ORDER} ({N} frames, {N / rate:.3f} s), {periods} period(s) averaged after one lead-in, "
          f"{level:g} dBFS rms on output 1")
    msg = dict(type="fra", action="start", method="impulse", low_hz=LOW, high_hz=HIGH, dbfs=level, outputs=1,
               output=0, response=0, reference=-1, filtered=False, sweep_s=2.0, tail_s=1.0, trigger_level=0.05,
               excitation=excitation, order=ORDER, repeats=periods, level="rms")
    n_imp = len(page.impulses)
    reply = await start_run(page, msg, what)
    if not reply.get("ok"):
        check(f"{what}: start accepted (fra_reply ok, 1 = yes)", 0.0, 1.0, 0)
        return None
    check(f"{what}: total in the reply (the periods averaged and the analysis)", reply.get("total", 0), periods + 1, 0)
    run_id = reply["run"]
    last = await follow_run(page, run_id, 30 + 2 * (periods + 1) * N / rate, what)
    check(f"{what}: ended complete (1 = yes)", float(last.get("phase") == "complete"), 1.0, 0)
    measuring = [s.get("done", -1) for s in page.statuses if s.get("run") == run_id and s.get("phase") == "measuring"]
    print(f"  periods counted while measuring: {measuring}")
    check(f"{what}: counts while measuring rise and stay within the periods (1 = yes)",
          float(all(0 <= d <= periods for d in measuring) and measuring == sorted(measuring)), 1.0, 0)
    await page.wait(lambda: any(m.get("run") == run_id for m in page.impulses[n_imp:]), 5, f"{what}: fra_impulse")
    imp = [m for m in page.impulses[n_imp:] if m.get("run") == run_id][-1]
    print("  fra_impulse: " + ", ".join(f"{k} {imp.get(k)}" for k in (
        "level_dbfs", "rms_dbfs", "level", "periods", "first_frame", "end_frame", "peak_frame", "sweep_s", "excitation")))
    check(f"{what}: periods averaged and level asked as the rms (1 = yes)",
          float(imp.get("periods") == periods and imp.get("level") == "rms" and imp.get("excitation") == excitation),
          1.0, 0)
    check(f"{what}: rms as played (dBFS re a full-scale sine)", imp.get("rms_dbfs", math.nan), level, 1e-6)
    if excitation == 4:
        check(f"{what}: peak as played, 3.01 dB below the rms level (dBFS)", imp.get("level_dbfs", math.nan),
              level - 20 * math.log10(math.sqrt(2)), 1e-6)
    else:  # the periodic noises' crest factor, 11.5 to 12 dB at order 14 (Section 40.4)
        check_between(f"{what}: peak as played less the rms level (dB; 20 log10 C - 3.01)",
                      imp.get("level_dbfs", math.nan) - level, 6.0, 11.0)
    first, end, peak = imp["first_frame"], imp["end_frame"], imp["peak_frame"]
    check(f"{what}: first frame, min(0.1 s, N/4) before the origin", first, -min(round(0.1 * rate), N // 4), 0)
    check(f"{what}: the impulse one period long (frames)", end - first, N, 0)
    check_between(f"{what}: peak's time after the origin (ms)", 1000.0 * peak / rate, -2.0, 200.0)
    status, body, _ = await get(http, f"{url}/fra/impulse/{run_id}")
    x = np.frombuffer(body, dtype="<f4").astype(float) if status == 200 and len(body) % 4 == 0 else np.zeros(0)
    check(f"{what}: GET /fra/impulse/{{run}} samples (one period)", x.size, N, 0)
    if x.size != N:
        return None
    i0 = peak - first
    idx = (i0 + N // 2 + np.arange(N // 4)) % N  # a quarter period, half a period after the peak
    floor_db = 20 * math.log10(max(float(np.sqrt(np.mean(x[idx] ** 2))), 1e-30))
    pk_db = 20 * math.log10(max(abs(float(x[i0])), 1e-30))
    print(f"  impulse: peak {pk_db:.1f} dB, floor {floor_db:.1f} dB half a period after it")
    if rms is None:
        check_at_least(f"{what}: impulse peak over its floor (dB)", pk_db - floor_db, 20.0)
    return run_id, x, first, peak, floor_db


async def gated(page, run_id, rate, first, peak, revision, what):
    ms = 1000.0 / rate
    a, b = max(first * ms, peak * ms - 5.0), peak * ms + 50.0
    await page.send(type="fra", action="gate", run=run_id, revision=revision, start_ms=a, end_ms=b, taper_ms=1.0,
                    at_peak=False)
    await page.wait(lambda: revision in page.gates, 10, f"{what}: fra_gate")
    return gate_checks(what, page.gates[revision], run_id, revision, rate, a, b, LOW, HIGH)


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
            rate = int(page.state["input"]["rate"])
            print(f"input {page.state['input']['device']} at {rate} Hz, output {page.state['output']['device']}")
            one = await periodic_run(http, url, page, rate, args, 2, 1, "periodic white noise, 1 period")
            eight = await periodic_run(http, url, page, rate, args, 2, 8, "periodic white noise, 8 periods")
            # the gateway keeps the newest impulse only: gate this one before another run replaces it
            gp = await gated(page, eight[0], rate, eight[2], eight[3], 202, "8-period gate") if eight else None
            await periodic_run(http, url, page, rate, args, 4, 4, "MLS, 4 periods")
            if one and eight:
                print(f"  at {args.rms:g} dBFS rms: floor with 1 period {one[4]:.1f} dB, "
                      f"with 8 periods {eight[4]:.1f} dB")
            # the floors compared where noise sets them, QUIET_DB under --rms
            quiet = args.rms - QUIET_DB
            one_q = await periodic_run(http, url, page, rate, args, 2, 1,
                                       f"periodic white noise at {quiet:g} dBFS rms, 1 period", quiet)
            eight_q = await periodic_run(http, url, page, rate, args, 2, 8,
                                         f"periodic white noise at {quiet:g} dBFS rms, 8 periods", quiet)
            if one_q and eight_q:
                gain = one_q[4] - eight_q[4]
                print(f"  at {quiet:g} dBFS rms: floor with 1 period {one_q[4]:.1f} dB, "
                      f"with 8 periods {eight_q[4]:.1f} dB")
                check_at_least(f"periodic white noise at {quiet:g} dBFS rms: floor lowered by averaging 8 periods (dB; "
                               "9 dB for noise alone)", gain, 3.0)
            # the reference: a synchronized sweep at the same rms (a sine's rms level is its peak level)
            print(f"synchronized sweep, 2 s, {args.rms:g} dBFS (peak = rms re a full-scale sine)")
            msg = dict(type="fra", action="start", method="impulse", low_hz=LOW, high_hz=HIGH, dbfs=args.rms,
                       outputs=1, output=0, response=0, reference=-1, filtered=False, sweep_s=2.0, tail_s=1.0,
                       trigger_level=0.05, excitation=0, order=ORDER, repeats=4, level="peak")
            n_imp = len(page.impulses)
            reply = await start_run(page, msg, "sweep")
            if reply.get("ok") and eight:
                last = await follow_run(page, reply["run"], 60, "sweep")
                check("sweep: ended complete (1 = yes)", float(last.get("phase") == "complete"), 1.0, 0)
                await page.wait(lambda: any(m.get("run") == reply["run"] for m in page.impulses[n_imp:]), 5,
                                "sweep: fra_impulse")
                simp = [m for m in page.impulses[n_imp:] if m.get("run") == reply["run"]][-1]
                gs = await gated(page, reply["run"], rate, simp["first_frame"], simp["peak_frame"], 201, "sweep gate")
                if gs is not None and gp is not None:
                    (fs, ms_), (fp, mp) = gs, gp
                    band = (fp >= MID_BAND[0]) & (fp <= MID_BAND[1])
                    d = mp[band] - np.interp(np.log(fp[band]), np.log(fs), ms_)
                    print(f"  gated magnitude, 300 Hz to 5 kHz: median {np.median(mp[band]):.1f} dB (8 periods), "
                          f"difference to the sweep: median {np.median(d):.2f} dB, 10th to 90th percentile "
                          f"{np.percentile(d, 10):.2f} to {np.percentile(d, 90):.2f} dB")
                    check("8 periods against the sweep: median gated gain difference, 300 Hz to 5 kHz (dB)",
                          float(np.median(d)), 0.0, 1.5)
            elif not reply.get("ok"):
                check("sweep: start accepted (fra_reply ok, 1 = yes)", 0.0, 1.0, 0)
        finally:
            if page.state and page.state.get("fra_phase") in ("aligning", "measuring", "analyzing"):
                await page.send(type="fra", action="cancel")
            task.cancel()
            await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8782)
    ap.add_argument("--rms", type=float, default=-22.0, help="the stimulus's rms level (dBFS re a full-scale sine)")
    args = ap.parse_args()
    bindir = engine_bin()
    try:  # only one engine can run on a computer: never start a second one or stop another program's
        probe = Engine("fra-periodic-probe").connect()
        pid = probe.pid
        probe.close()
        print(f"an engine is already running (process {pid}); not started. Run this check when no engine runs.")
        return 2
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    logdir = Path(tempfile.mkdtemp(prefix="scm-fra-periodic-"))
    print(f"engine {bindir / programs.ENGINE}; logs in {logdir}")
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
                probe = Engine("fra-periodic-probe").connect()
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
            e = Engine("fra-periodic-stop").connect()
            if e.pid == eng.pid:  # SHUTDOWN only to the engine this check started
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
