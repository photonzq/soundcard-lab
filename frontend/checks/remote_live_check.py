"""Live check of the REST front end (notes/framework/interfaces.md, Section 39; framework_plan.md, Section 50.9). It
starts an engine (both streams in shared mode, so other programs keep their devices) and a gateway on its own port,
opens one page connection as a page does, and drives the instrument over the three routes as a program does:

- the state over GET /api/v1/state, whole and one field;
- a tone set over POST /api/v1/message and read back from the state, the page connection's state following it, with
  the program's last change (its address and the message's type) that every page's header shows for 5 s;
- the spectrum's average restarted, the readout followed with after= and wait= until the average is complete (or
  holds a segment), and the spectrum then fetched as the binary frame the pages get: its header (kind 2, nfft / 2 + 1
  bins of rate / nfft), a newer sequence number than before the restart, and its input span later than the last
  spectrum's before it; the scope fetched the same way (kind 1, the input's channels);
- an FRA run (stepped, 5 points from 200 Hz to 2 kHz at --dbfs on output 1, response input 1, reference the
  generator) started with wait=, answered once it has ended: done, its reply among the messages, its status complete
  under fra_status, its result under fra_result (Section 13's fifteen rows over the 5 points, H_r's gain and phase of
  Section 13.13 among them, without values here since the reference is the generator);
- a refused message's reply: an FRA start without its channels, answered "Invalid measurement settings.";
- a preflight of a page of another site answered with an ok status and the CORS headers, and a POST that carries
  another site's Origin taken;
- the example programs run once each against the gateway, their PNGs and PDFs written to the log folder:
  frontend/examples/rest_example.py, frontend/examples/rest_fra_example.py and rest_fra_progress_example.py with 7
  points from 200 Hz to 2 kHz, which exit 0 for a complete run (their CSVs then written too) and 2 for a run that ended
  without a result (without a loopback the alignment through the room may fail), and
  frontend/examples/rest_persist_example.py, which takes the scope's persistence picture after 2 s of traces; after it
  the persistence is off again;
- the persistence set as a page sets it, with a range of its own on each channel: the state's persist.ranges as sent,
  and rest_persist_example.py --read-only reading that picture with those ranges and leaving the persistence on.

The tone and the FRA's excitation play on outputs 1 and 2 at --dbfs (-30 dBFS by default) for a few seconds each.
With a loopback (an output wired to an input) the spectrum shows the tone; without one the check passes as well, and
says what the strongest bin was.

    python frontend/checks/remote_live_check.py [--port 8797] [--dbfs -30]

The engine is the one scm_client.programs finds (SCM_ENGINE_BIN, or the preset build), the gateway the one
gateway_cmd.py finds (SCM_GATEWAY_BIN, or the preset build)."""
import argparse
import asyncio
import json
import struct
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

from aiohttp import ClientSession, ClientTimeout, WSMsgType

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command, gateway_name  # noqa: E402

FAILED = []
HEADER = struct.Struct("<IIIIdd")  # a binary frame's header (interfaces.md, Section 8)
ANOTHER_SITE = "http://plugin.example"


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


def check_text(name, value, reference):
    ok = value == reference
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value!r}, reference {reference!r}")


def check_yes(name, cond, detail=""):
    if not cond:
        FAILED.append(name)
    print(f"  {'ok  ' if cond else 'FAIL'} {name}{': ' + str(detail) if detail else ''}")


class Page:
    """One page connection: the newest state it was sent."""

    def __init__(self, ws):
        self.ws = ws
        self.state = None

    async def pump(self):
        async for msg in self.ws:
            if msg.type == WSMsgType.TEXT and msg.data.startswith('{"type":"state"'):
                self.state = json.loads(msg.data)

    async def wait(self, cond, timeout, what):
        t0 = time.monotonic()
        while not cond():
            if time.monotonic() - t0 > timeout:
                raise TimeoutError(f"no {what} within {timeout} s")
            await asyncio.sleep(0.05)


class Rest:
    """The three routes, as a program uses them."""

    def __init__(self, http, url):
        self.http, self.url = http, url

    async def message(self, wait=0.0, headers=None, **fields):
        h = {"Content-Type": "application/json", **(headers or {})}
        async with self.http.post(f"{self.url}/api/v1/message?wait={wait}", data=json.dumps(fields), headers=h,
                                  timeout=ClientTimeout(total=wait + 30)) as r:
            return r.status, r.headers, await r.json(content_type=None)

    async def state(self, field=""):
        q = f"?field={field}" if field else ""
        async with self.http.get(f"{self.url}/api/v1/state{q}") as r:
            return r.status, await r.json(content_type=None)

    async def trace(self, name, after=0, wait=0.0):
        async with self.http.get(f"{self.url}/api/v1/traces/{name}?after={after}&wait={wait}",
                                 timeout=ClientTimeout(total=wait + 30)) as r:
            body = await r.read()
            return r.status, r.headers, body


def frame_of(body):
    kind, channels, points, flags, x0, dx = HEADER.unpack_from(body, 0)
    return {"kind": kind, "channels": channels, "points": points, "flags": flags, "x0": x0, "dx": dx,
            "bytes": len(body)}


async def fresh_spectrum(rest, before_seq, timeout=60):
    """The spectrum after a restart: the readout followed until its average is complete or holds a segment."""
    st, _, ans = await rest.message(type="spectrum", action="restart")
    seq = ans["sequences"].get("readout", 0)
    t0 = time.monotonic()
    segments = 0
    while time.monotonic() - t0 < timeout:
        st, h, body = await rest.trace("readout", after=seq, wait=5)
        if st != 200:
            continue
        seq = int(h["Message-Sequence"])
        r = json.loads(body)
        segments, target = r.get("segments", 0), r.get("target", 0)
        if segments >= max(target, 1):
            break
    st, h, body = await rest.trace("spectrum", after=before_seq, wait=5)
    return st, h, body, segments


async def run(args, logdir):
    url = f"http://127.0.0.1:{args.port}"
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
        await ws.send_str(json.dumps({"type": "views", "scope": False, "spectrum": False, "spectrogram": False,
                                      "readout": False}))
        await page.wait(lambda: page.state is not None and page.state.get("input") is not None, 15,
                        "a state with the input")
        rest = Rest(http, url)
        print(f"{gateway_name()}, its REST routes")

        # the state
        st, state = await rest.state()
        check("GET /api/v1/state: status", st, 200, 0)
        inp = state["input"]
        rate, nin = float(inp["rate"]), int(inp["channels"])
        print(f"  input {inp['device']!r}, {rate:g} Hz, {nin} channels")
        st, running = await rest.state("running")
        check_text("GET /api/v1/state?field=running", running, True)

        # views and a tone
        st, _, ans = await rest.message(type="views", scope=True, spectrum=True, spectrogram=False, readout=True)
        check("the views message: status", st, 200, 0)
        st, h, ans = await rest.message(type="tone", freq_hz=1000.0, dbfs=args.dbfs, on=True)
        check("the tone message: status", st, 200, 0)
        check_text("the tone's reply for the program", ans["replies"].get("tone.message", "(none)")
                   .lower().startswith("refused"), False)
        st, asked = await rest.state("tone.requested_freq_hz")
        check("the state's tone, asked for (Hz)", float(asked), 1000.0, 0.0)
        st, on = await rest.state("tone.on")
        check_text("the state's tone on", on, True)
        await page.wait(lambda: (page.state.get("remote") or {}).get("type") == "tone" and page.state["tone"]["on"],
                        5, "the page's state with the program's tone")
        remote = page.state["remote"]
        check_text("the page's state: the program's last change, its type", remote["type"], "tone")
        check_text("the page's state: the program's last change, its address", remote["address"], "127.0.0.1")
        check_yes("the page's state: the tone on, as the program set it", page.state["tone"]["on"])

        # the spectrum after a restart, and the scope
        st, h, body = await rest.trace("spectrum", wait=10)
        check("a spectrum before the restart: status", st, 200, 0)
        seq0 = int(h["Message-Sequence"])
        end0 = int(h.get("Message-End-Index", -1))
        st, h, body, segments = await fresh_spectrum(rest, seq0)
        check("the spectrum after the restart: status", st, 200, 0)
        if st == 200:
            f = frame_of(body)
            nfft = int(state["spectrum"]["nfft"])
            check("the spectrum's kind", f["kind"], 2, 0)
            check("the spectrum's bins (nfft / 2 + 1)", f["points"], nfft // 2 + 1, 0)
            check("the spectrum's bin width (Hz)", f["dx"], rate / nfft, 1e-9 * rate)
            check("the spectrum's bytes (32 + 4 x channels x bins)", f["bytes"], 32 + 4 * f["channels"] * f["points"], 0)
            check_yes("a newer sequence number than before the restart", int(h["Message-Sequence"]) > seq0,
                      f"{h['Message-Sequence']} after {seq0}")
            first, end = int(h.get("Message-First-Index", -1)), int(h.get("Message-End-Index", -1))
            check_yes("its input span later than the spectrum's before the restart", end > end0 and end > first >= 0,
                      f"{first} to {end}, before {end0}")
            print(f"  segments averaged: {segments}")
        st, h, body = await rest.trace("scope", wait=10)
        check("the scope: status", st, 200, 0)
        if st == 200:
            f = frame_of(body)
            check("the scope's kind", f["kind"], 1, 0)
            check("the scope's channels", f["channels"], nin, 0)
        await rest.message(type="tone", on=False)

        # an FRA run with wait=
        await rest.message(type="views", scope=True, spectrum=True, spectrogram=False, readout=True, fra=True)
        t1 = time.monotonic()
        st, h, ans = await rest.message(wait=120, type="fra", action="start", method="stepped", low_hz=200,
                                        high_hz=2000, points=5, dbfs=args.dbfs, settle_ms=20, dwell_ms=100,
                                        output=0, response=0, reference=-1)
        waited = time.monotonic() - t1
        check("the FRA start: status", st, 200, 0)
        check_text("the FRA start with wait: done", ans.get("done"), True)
        replies = [m for m in ans["messages"] if m.get("type") == "fra_reply"]
        check_yes("the FRA's reply among the answer's messages", len(replies) == 1 and replies[0].get("ok"),
                  replies)
        print(f"  the FRA run took {waited:.1f} s")
        st, h, body = await rest.trace("fra_status")
        status = json.loads(body) if st == 200 else {}
        # the wait ends at an end state (interfaces.md, Section 8, fra_status); without a loopback the run's alignment
        # through the room may fail, which is an end as well
        check_yes("the FRA's status after the wait: an end state", status.get("phase") in ("complete", "cancelled", "failed"),
                  f"{status.get('phase')}: {status.get('message')}")
        check_yes("the status names the run the reply named", replies and status.get("run") == replies[0].get("run"))
        if status.get("phase") != "complete":
            print("  the run did not complete, so its result is not read (an output wired to an input makes it complete)")
            st = None
        else:
            st, h, body = await rest.trace("fra_result")
            check("the FRA's result: status", st, 200, 0)
        if st == 200:  # the fifteen rows of Section 13 (frequency, gain, phase, ..., H_r's gain and phase of Section
            # 13.13, results layout version 17), each over the 5 points
            rows = json.loads(body).get("rows") or []
            check("the FRA's result: its rows (Section 13's fifteen)", len(rows), 15, 0)
            check("the FRA's result: the frequency row's points", len(rows[0]) if rows else 0, 5, 0)

        # a refused message's reply
        st, h, ans = await rest.message(type="fra", action="start", method="stepped", low_hz=200, high_hz=2000,
                                        points=5, dbfs=args.dbfs)
        replies = [m for m in ans["messages"] if m.get("type") == "fra_reply"]
        check_text("a refused FRA start's reply", replies[0].get("message") if replies else None,
                   "Invalid measurement settings.")

        # CORS: a page of another site
        async with http.options(f"{url}/api/v1/message", headers={
                "Origin": ANOTHER_SITE, "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type"}) as r:
            check_yes("a preflight of another site: an ok status", r.status in (200, 204), r.status)
            check_text("the preflight: Access-Control-Allow-Origin", r.headers.get("Access-Control-Allow-Origin"), "*")
            check_yes("the preflight allows Content-Type",
                      "content-type" in r.headers.get("Access-Control-Allow-Headers", "").lower())
        st, h, ans = await rest.message(headers={"Origin": ANOTHER_SITE}, type="run", running=True)
        check("a POST with another site's Origin: status", st, 200, 0)
        check_text("its Access-Control-Allow-Origin", h.get("Access-Control-Allow-Origin"), "*")
        st, remote = await rest.state("remote")
        check_text("the program's last change: its type", remote["type"], "run")

        await ws.close()
        task.cancel()

    # the example program, once
    out = logdir / "rest_example"
    r = subprocess.run([sys.executable, str(FRONTEND / "examples" / "rest_example.py"), "--url", url,
                        "--dbfs", str(args.dbfs), "--save", str(out), "--no-show"],
                       capture_output=True, text=True, timeout=180)
    print("  " + (r.stdout + r.stderr).strip().replace("\n", "\n  "))
    check("the example program's exit code", r.returncode, 0, 0)
    check_yes("the example's PNG and PDF written", out.with_suffix(".png").is_file() and out.with_suffix(".pdf").is_file(),
              out)

    # the FRA example programs, once each: 7 points, a run of a few seconds; the second shows each point as it comes
    for name in ("rest_fra_example", "rest_fra_progress_example"):
        out = logdir / name
        r = subprocess.run([sys.executable, str(FRONTEND / "examples" / f"{name}.py"), "--url", url,
                            "--dbfs", str(args.dbfs), "--low", "200", "--high", "2000", "--points", "7", "--timeout",
                            "120", "--save", str(out), "--no-show"],
                           capture_output=True, text=True, timeout=300)
        print("  " + (r.stdout + r.stderr).strip().replace("\n", "\n  "))
        check_yes(f"{name}'s exit code: 0, or 2 for a run that ended without a result", r.returncode in (0, 2),
                  r.returncode)
        if r.returncode == 0:
            check_yes(f"{name}'s PNG, PDF and CSV written", all(out.with_suffix(s).is_file()
                                                                for s in (".png", ".pdf", ".csv")), out)

    # the persistence example, once: 2 s of traces, then the persistence switched off at its end
    out = logdir / "rest_persist_example"
    r = subprocess.run([sys.executable, str(FRONTEND / "examples" / "rest_persist_example.py"), "--url", url,
                        "--dbfs", str(args.dbfs), "--seconds", "2", "--save", str(out), "--no-show"],
                       capture_output=True, text=True, timeout=180)
    print("  " + (r.stdout + r.stderr).strip().replace("\n", "\n  "))
    check("the persistence example's exit code", r.returncode, 0, 0)
    check_yes("the persistence example's PNG and PDF written",
              out.with_suffix(".png").is_file() and out.with_suffix(".pdf").is_file(), out)
    async with ClientSession() as http:
        st, persist = await Rest(http, url).state("persist")
    check_text("the persistence after the example", str(persist.get("on")), "False")

    # a reader of a page's persistence (framework_plan.md, Section 50.13): the settings set as a page sets them, each
    # channel with a range of its own, then the example reading them with --read-only and changing nothing
    async with ClientSession() as http:
        rest = Rest(http, url)
        st, inp = await rest.state("input")
        nch = min(8, int(inp["channels"]))
        sent = [[-0.5 / (c + 1), 0.5 / (c + 1)] for c in range(nch)]
        await rest.message(type="persist", on=True, count="record", length_by="records", length=16, width=640,
                           height=200, ranges=sent, seq=77)
        st, persist = await rest.state("persist")
        check_yes("the state's persist.ranges, as sent", persist.get("ranges") == sent, persist.get("ranges"))
        out = logdir / "rest_persist_read_only"
        r = subprocess.run([sys.executable, str(FRONTEND / "examples" / "rest_persist_example.py"), "--url", url,
                            "--read-only", "--seconds", "2", "--save", str(out), "--no-show"],
                           capture_output=True, text=True, timeout=180)
        print("  " + (r.stdout + r.stderr).strip().replace("\n", "\n  "))
        check("the read-only example's exit code", r.returncode, 0, 0)
        want = "640 x 200 pixels over " + ", ".join(f"input {c + 1} {lo:g} to {hi:g} FS" for c, (lo, hi) in
                                                    enumerate(sent)) if nch > 1 else f"640 x 200 pixels over +-0.5 FS"
        check_yes("its picture read with the page's size and ranges", want in r.stdout, want)
        st, persist = await rest.state("persist")
        check_text("the persistence after the read-only example: still on", str(persist.get("on")), "True")
        await rest.message(type="persist", on=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8797)
    ap.add_argument("--dbfs", type=float, default=-30.0, help="the tone's and the FRA's level, dB re full scale")
    args = ap.parse_args()
    if programs.engines_running():
        print("an engine runs already: this check starts its own, and a gateway attaches to any engine; stop it first")
        sys.exit(2)
    bindir = programs.engine_dir()
    logdir = Path(tempfile.mkdtemp(prefix="scm-remote-"))
    print(f"engine {bindir / programs.ENGINE}; gateway {gateway_name()}; logs in {logdir}")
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
                probe = Engine("remote-probe").connect()
                pid = probe.pid
                probe.close()
            except EngineGone:
                pass
            if pid == eng.pid:
                break
            if eng.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError(f"the engine did not start; see {logdir / 'engine.txt'}")
            time.sleep(0.2)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        try:
            asyncio.run(run(args, logdir))
        except Exception as e:  # a failed check; the cleanup below still runs
            FAILED.append(f"the run stopped: {e!r}")
            print(f"  FAIL the run stopped early: {e!r}")
            traceback.print_exc()
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("remote-stop").connect()
            r = e.command(L.CMD_SHUTDOWN)
            print(f"engine: {r['reply']}")
            e.close()
            eng.wait(10)
        except Exception as ex:
            print(f"engine did not stop by command ({ex}); terminating it")
            eng.terminate()
        elog.close()
        glog.close()
    logged = "a program reached /api/v1/" in (logdir / "gateway.txt").read_text(errors="replace")
    check_yes("the gateway's console names the remote page", logged)
    print(f"{len(FAILED)} failed" if FAILED else "all checks passed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
