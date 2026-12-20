"""Live check of the curve fit of poles and zeros (framework_plan.md, Section 111) on a cabled analog loop, the E2x2's
line output into its line input. It starts the engine in exclusive mode on the named endpoints at the given rate and
the gateway, measures the loop with a stepped-sine run through the gateway's WebSocket as the FRA page does, sends the
measurement to the gateway's curve fit as the fit dialog does (interfaces.md, Section 13.8: H1 as measured, each
point's SNR from the stepped result's row 10) and prints the fits' roots.

A short run at -30 dBFS first reads the loop's gain, so that the main run plays at a level that leaves the input at
-14 dBFS or below (and plays at -10 dBFS at most). A pilot run that fails, or whose points come back less than 20 dB
above their noise, stops the script with exit code 3: the cable may sit on other channels, so that another pair can be
tried (--output and --input, counted from 1).

    python pzfit_loopback_live.py --engine ENGINE --gateway GATEWAY [--capture "Analog 1/2"]
        [--render "Playback 1/2"] [--rate 192000] [--output 1] [--input 1] [--low 2] [--high 95000] [--points 81]
        [--port 8797] [--out DIR] [--name NAME] [--band LOW HIGH POINTS ...] [--no-fit] [--ring-seconds T]

Each --band is a stepped run of its own after the pilot, at the same level (the low band below 2 Hz and the band at
the converters' edge were measured this way, with --no-fit, beside the first run). The fits: Max Order (20 poles and 20 zeros at most) with the delay fitted, the same with no delay, and Fixed Order at
2 poles and 1 zero with the delay fitted. The stepped result, the fit requests and the replies are written as JSON to
--out (default ../../research_records/pz_fit/local/, which git ignores); a request can be fitted again without the
engine by `pzfit_check --reply REQUEST OUT`. The engine and the gateway are stopped at the end; the gateway's home
folder is a temporary one, so that its history stays apart from the user's."""
import argparse
import asyncio
import json
import math
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, WSMsgType

ROOT = Path(__file__).resolve().parents[4]  # pz_fit, scripts_archive, framework, notes, the repository
sys.path.insert(0, str(ROOT / "frontend"))
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

ENDED = ("complete", "cancelled", "failed")
SNR_ROW = 10  # the stepped result's row of each point's SNR in dB (fra.js, snrValues)


class Page:
    """The FRA page's side of the WebSocket: the newest state and the FRA and fit messages."""

    def __init__(self, ws):
        self.ws = ws
        self.state = None
        self.statuses, self.results, self.replies = [], [], []
        self.fits, self.progress = {}, {}

    async def send(self, **m):
        await self.ws.send_str(json.dumps(m))

    async def pump(self):
        async for msg in self.ws:
            if msg.type != WSMsgType.TEXT:
                continue
            m = json.loads(msg.data)
            t = m.get("type")
            if t == "state":
                self.state = m
            elif t == "fra_status":
                self.statuses.append(m)
            elif t == "fra_result":
                self.results.append(m)
            elif t == "fra_reply":
                self.replies.append(m)
            elif t == "fra_fit":
                self.fits[m.get("id")] = m
            elif t == "fra_fit_progress":
                self.progress[m.get("id")] = self.progress.get(m.get("id"), 0) + 1

    async def wait(self, cond, timeout, what):
        t0 = time.monotonic()
        while not cond():
            if time.monotonic() - t0 > timeout:
                raise TimeoutError(what)
            await asyncio.sleep(0.05)


def stepped_seconds(low, high, points, settle_s, dwell_s):
    """The run's length: each point settles, then dwells max(minimum, 16 periods) (framework_plan.md, Eq. 335)."""
    f = [low * (high / low) ** (k / (points - 1)) for k in range(points)]
    return sum(settle_s + max(dwell_s, 16.0 / x) for x in f)


async def stepped(page, args, low, high, points, dbfs, dwell_ms, what):
    """One stepped-sine run on the chosen output and input; returns (last status, complete result or None)."""
    out, inp = args.output - 1, args.input - 1
    msg = dict(type="fra", action="start", method="stepped", output=out, outputs=1 << out, response=inp,
               reference=-1, normalize=False, low_hz=low, high_hz=high, points=points, dbfs=dbfs, settle_ms=70,
               dwell_ms=dwell_ms, sweep_s=2, tail_s=1, excitation=0, order=15, repeats=4, trigger_level=0.05,
               filtered=False)
    n0 = len(page.replies)
    await page.send(**msg)
    await page.wait(lambda: any(r.get("action") == "start" for r in page.replies[n0:]), 10, f"{what}: reply")
    reply = next(r for r in page.replies[n0:] if r.get("action") == "start")
    print(f"  {what}: reply ok {reply.get('ok')}, run {reply.get('run')}, total {reply.get('total')}, "
          f"message '{reply.get('message')}', warning '{reply.get('warning')}'")
    if not reply.get("ok"):
        return {"phase": "failed", "message": reply.get("message")}, None
    run = reply["run"]
    timeout = 2.0 * stepped_seconds(low, high, points, 0.07, dwell_ms / 1000.0) + 30.0
    await page.wait(lambda: any(s.get("run") == run and s.get("phase") in ENDED for s in page.statuses), timeout,
                    f"{what}: end of the run")
    last = [s for s in page.statuses if s.get("run") == run][-1]
    print(f"  {what}: status {last.get('phase')}, {last.get('done')} of {last.get('total')}, '{last.get('message')}'")
    if last.get("phase") != "complete":
        return last, None
    try:
        await page.wait(lambda: any(r.get("run") == run and not r.get("partial") for r in page.results), 10,
                        f"{what}: complete result")
    except TimeoutError:
        return last, None
    return last, [r for r in page.results if r.get("run") == run and not r.get("partial")][-1]


def finite(v):
    return isinstance(v, (int, float)) and math.isfinite(v)


def fit_data(res):
    """The fit's data as fra.js's fitMeasurement makes them: H1 from gain (dB) and phase (degrees), and the SNR."""
    rows = res["rows"]
    f, db, deg = rows[0], rows[1], rows[2]
    snr = rows[SNR_ROW] if len(rows) > SNR_ROW else None
    d = {"f": [], "re": [], "im": [], "snr_db": [] if snr else None}
    for i in range(len(f)):
        ok = finite(f[i]) and finite(db[i]) and finite(deg[i])
        mag, ph = (10 ** (db[i] / 20), math.radians(deg[i])) if ok else (0.0, 0.0)
        d["f"].append(f[i] if finite(f[i]) else None)
        d["re"].append(mag * math.cos(ph) if ok else None)
        d["im"].append(mag * math.sin(ph) if ok else None)
        if snr:
            d["snr_db"].append(snr[i] if finite(snr[i]) else None)
    return d


def root_text(r):
    """A root [re, im] in Hz: a real one by its frequency, a pair by its frequency |r| and Q = |r| / (2 |re|)."""
    re, im = r
    if im == 0:
        return f"real {re:.6g} Hz ({'left' if re < 0 else 'right'} half-plane)"
    w = math.hypot(re, im)
    q = w / (2 * abs(re)) if re else math.inf
    return f"pair {re:.6g} +/- j{abs(im):.6g} Hz (|r| {w:.6g} Hz, Q {q:.4g})"


async def fit(page, data, settings, what, fid, out_dir, name):
    req = dict(type="fra", action="fit", id=fid, f=data["f"], re=data["re"], im=data["im"], snr_db=data["snr_db"],
               settings=settings)
    (out_dir / f"{name}_fit{fid}_request.json").write_text(json.dumps(req), encoding="utf-8")
    t0 = time.monotonic()
    await page.send(**req)
    await page.wait(lambda: fid in page.fits, 600, f"{what}: the fit's reply")
    rep = page.fits[fid]
    dt = time.monotonic() - t0
    (out_dir / f"{name}_fit{fid}_reply.json").write_text(json.dumps(rep), encoding="utf-8")
    print(f"fit {fid}, {what}: {dt:.2f} s, {page.progress.get(fid, 0)} progress messages")
    if not rep.get("ok"):
        print(f"  error: {rep.get('error')}")
        return rep
    print(f"  outcome {rep.get('why')}; {rep.get('free_poles')} poles and {rep.get('free_zeros')} zeros free; "
          f"chi2/nu {rep.get('chi2_nu')}; score {rep.get('score')}; {len(rep.get('steps') or [])} fits; "
          f"cancelled {rep.get('cancelled')}; points {rep.get('points')}; region {rep.get('f_lo')} to "
          f"{rep.get('f_hi')} Hz; noise known {rep.get('has_noise')}")
    print(f"  gain K {rep.get('gain')}; delay {rep.get('delay')} s; Es {rep.get('es_db')} dB; Ns {rep.get('ns_db')} dB")
    for k, r in enumerate(rep.get("poles") or []):
        print(f"  pole {k + 1}: {root_text(r)}")
    for k, r in enumerate(rep.get("zeros") or []):
        print(f"  zero {k + 1}: {root_text(r)}")
    for s in rep.get("steps") or []:
        print(f"    step: {json.dumps(s)}")
    return rep


async def run(args, url, out_dir):
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                ws = await http.ws_connect(url + "/ws", max_msg_size=64 * 1024 * 1024)
                break
            except OSError:
                if time.monotonic() - t0 > 15:
                    raise
                await asyncio.sleep(0.2)
        page = Page(ws)
        task = asyncio.create_task(page.pump())
        try:
            await page.send(type="views", scope=False, spectrum=False, spectrogram=False, fra=True)
            try:
                await page.wait(lambda: page.state is not None and page.state.get("input") is not None
                                and page.state.get("output") is not None, 15, "state with input and output")
            except TimeoutError:
                print(f"the engine has no input or output open: state input {(page.state or {}).get('input')}, "
                      f"output {(page.state or {}).get('output')}")
                return 4
            inp, outp = page.state["input"], page.state["output"]
            print(f"input {inp.get('device')}, {inp.get('rate')} Hz, {inp.get('channels')} channels, "
                  f"{inp.get('share_mode')}; output {outp.get('device')}, {outp.get('rate')} Hz, "
                  f"{outp.get('channels')} channels, {outp.get('share_mode')}")
            print(f"pilot: output {args.output} to input {args.input}, 5 points from 200 Hz to 20 kHz at -30 dBFS")
            last, res = await stepped(page, args, 200.0, 20000.0, 5, -30.0, 100, "pilot")
            if res is None:
                print("pilot run did not complete: no loop on these channels, or another fault (see the status)")
                return 3
            rows = res["rows"]
            gain = [g for g in rows[1] if finite(g)]
            snr = [s for s in (rows[SNR_ROW] if len(rows) > SNR_ROW else []) if finite(s)]
            for i in range(len(rows[0])):
                print(f"    {rows[0][i]:10.1f} Hz  gain {rows[1][i]:8.2f} dB  phase {rows[2][i]:8.2f} deg  SNR "
                      f"{rows[SNR_ROW][i] if len(rows) > SNR_ROW else float('nan'):6.1f} dB")
            if not snr or sorted(snr)[len(snr) // 2] < 20.0:
                print("pilot: the points come back less than 20 dB above their noise; no loop on these channels")
                return 3
            level = min(-10.0, -14.0 - max(gain))
            bands = args.band or [(args.low, args.high, args.points)]
            first = None
            for k, (low, high, points) in enumerate(bands):
                points = int(points)
                secs = stepped_seconds(low, high, points, 0.07, 0.24)
                print(f"main run: {points} points from {low:g} Hz to {high:g} Hz at {level:.2f} dBFS "
                      f"(largest pilot gain {max(gain):.2f} dB), about {secs:.0f} s")
                last, res = await stepped(page, args, low, high, points, level, 240, "main")
                if res is None:
                    print("main run did not complete")
                    return 1
                tag = "" if not args.band else f"_band{k + 1}"
                (out_dir / f"{args.name}{tag}_stepped.json").write_text(json.dumps(res), encoding="utf-8")
                rows = res["rows"]
                print("  result fields: " + ", ".join(f"{k} {res.get(k)}" for k in (
                    "run", "level_dbfs", "settle_ms", "dwell_ms", "dwell_max_ms", "offset_frames", "sample_rate",
                    "output", "response", "reference", "normalized", "filtered")))
                print("      f (Hz)   gain (dB)  phase (deg)  SNR (dB)")
                for i in range(len(rows[0])):
                    print(f"    {rows[0][i]:10.3f} {rows[1][i]:9.3f} {rows[2][i]:11.3f} "
                          f"{rows[SNR_ROW][i] if len(rows) > SNR_ROW else float('nan'):9.1f}")
                first = first or res
            if args.no_fit:
                return 0
            data = fit_data(first)
            base = dict(mode="max", poles=20, zeros=20, test="chi2", k=3, s0=2, weights="snr", floor=0,
                        delay_mode="fitted", delay=0, f_lo=None, f_hi=None, cancel=False, fixed_poles=[],
                        fixed_zeros=[])
            await fit(page, data, base, "Max Order 20/20, delay fitted, SNR weights", 1, out_dir, args.name)
            await fit(page, data, dict(base, delay_mode="none"), "Max Order 20/20, no delay", 2, out_dir, args.name)
            await fit(page, data, dict(base, mode="fixed", poles=2, zeros=1), "Fixed Order 2/1, delay fitted", 3,
                      out_dir, args.name)
            return 0
        finally:
            if page.state and page.state.get("fra_phase") not in (None, "idle") + ENDED:
                await page.send(type="fra", action="cancel")
                await asyncio.sleep(0.5)
            task.cancel()
            await ws.close()


def engine_pid(name):
    try:
        e = Engine(name).connect()
        pid = e.pid
        e.close()
        return pid
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True, help="the engine program")
    ap.add_argument("--gateway", required=True, help="the gateway program")
    ap.add_argument("--capture", default="Analog 1/2", help="a word of the capture endpoint's name or identifier")
    ap.add_argument("--render", default="Playback 1/2", help="a word of the render endpoint's name or identifier")
    ap.add_argument("--rate", type=int, default=192000)
    ap.add_argument("--output", type=int, default=1, help="the driven output, counted from 1")
    ap.add_argument("--input", type=int, default=1, help="the response input, counted from 1")
    ap.add_argument("--low", type=float, default=2.0)
    ap.add_argument("--high", type=float, default=95000.0)
    ap.add_argument("--points", type=int, default=81)
    ap.add_argument("--port", type=int, default=8797)
    ap.add_argument("--out", default=str(ROOT / "notes" / "framework" / "research_records" / "pz_fit" / "local"))
    ap.add_argument("--name", default="loopback", help="the prefix of the JSON files written")
    ap.add_argument("--band", nargs=3, type=float, action="append", metavar=("LOW", "HIGH", "POINTS"),
                    help="a stepped run of its own after the pilot, in place of --low, --high and --points; repeat "
                         "for several (each written as NAME_bandK_stepped.json, the first one fitted)")
    ap.add_argument("--no-fit", action="store_true", help="measure only")
    ap.add_argument("--ring-seconds", type=float, default=None,
                    help="the engine's ring length (default its own, 10 s): a step dwells 16 periods, so a start "
                         "below 1.6 Hz needs a longer ring")
    args = ap.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    pid = engine_pid("pzfit-live-probe")
    if pid is not None:
        print(f"an engine is already running (process {pid}); not started")
        return 2
    with socket.socket() as probe:  # never talk to another program's gateway on this port
        try:
            probe.bind(("127.0.0.1", args.port))
        except OSError:
            print(f"port {args.port} is taken; not started")
            return 2
    logdir = Path(tempfile.mkdtemp(prefix="pzfit-live-"))
    home = logdir / "home"
    home.mkdir()
    elog, glog = open(logdir / "engine.txt", "w"), open(logdir / "gateway.txt", "w")
    cmd = [args.engine, "--capture-device", args.capture, "--render-device", args.render, "--rate", str(args.rate)]
    if args.ring_seconds:
        cmd += ["--ring-seconds", f"{args.ring_seconds:g}"]
    print("engine: " + " ".join(f'"{c}"' if " " in c else c for c in cmd[1:]))
    eng = subprocess.Popen(cmd, stdout=elog, stderr=subprocess.STDOUT, env=dict(os.environ, SCM_ENGINE_ARGS=""))
    gw = None
    code = 1
    try:
        t0 = time.monotonic()
        while engine_pid("pzfit-live-wait") != eng.pid:
            if eng.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError("the engine did not start")
            time.sleep(0.2)
        time.sleep(1.0)  # the streams settle
        gw = subprocess.Popen([args.gateway, "--local-only", "--web", str(ROOT / "frontend" / "web"), "--port",
                               str(args.port)], stdout=glog, stderr=subprocess.STDOUT,
                              env=dict(os.environ, USERPROFILE=str(home)))
        code = asyncio.run(run(args, f"http://127.0.0.1:{args.port}", out_dir))
    except (TimeoutError, RuntimeError) as e:
        print(f"stopped early: {e}")
    finally:
        if gw is not None:
            gw.terminate()
            try:
                gw.wait(5)
            except subprocess.TimeoutExpired:
                gw.kill()
        try:
            e = Engine("pzfit-live-stop").connect()
            if e.pid == eng.pid:  # SHUTDOWN only to the engine this script started
                print(f"engine: {e.command(L.CMD_SHUTDOWN)['reply']}")
            e.close()
            eng.wait(10)
        except Exception as ex:
            print(f"engine did not stop by command ({ex}); terminating it")
            eng.terminate()
        elog.close()
        glog.close()
        print("engine log, last lines:")
        print("".join((logdir / "engine.txt").read_text(errors="replace").splitlines(True)[-12:]))
        shutil.rmtree(logdir, ignore_errors=True)
    print(f"exit code {code}")
    return code


if __name__ == "__main__":
    sys.exit(main())
