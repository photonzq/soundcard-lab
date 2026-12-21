"""Renders the lock-in page in a headless Microsoft Edge against a running engine and gateway, operates its controls,
and saves screenshots, so that the drawing can be looked at and JavaScript errors are caught.

It starts the engine (both streams in shared mode), the gateway, and Edge with a fresh temporary profile and its
debugging port. A second WebSocket client turns on a quiet tone (it plays through the default output for about ten
seconds). On the page it sets demodulator 1 to the generator tone, starts PLL 1 on input 1, sets demodulator 2 to the
PLL, runs auto-phase on demodulator 1, and switches the strip chart between R, X and Y, and θ, with a screenshot after
each step; it reads the readout table's rows, downloads the readouts and the history as CSV, takes a snapshot with
the page's button, sets the length of the gateway's history, switches on a demodulator that raises the output rate
and off again (the plots' history kept), holds and resumes the plots (frames taken while held), and collects console
errors and uncaught exceptions. At the end it stops Edge, the gateway and the engine.

    python frontend/checks/lockin_page_render_check.py [--out DIR] [--dbfs -30] [--freq 1500] [--silent]"""
import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession

sys.path.insert(0, str(Path(__file__).resolve().parent))
from page_render_check import EDGE, FAILED, FRONTEND, SET, Cdp, L, Engine, EngineGone, check, engine_bin, free_port, stop_edge  # noqa: E402
from scm_client import programs  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402


async def _drain(ws):
    async for _ in ws:
        pass


async def run(args, out):
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await http.get(f"http://127.0.0.1:{args.cdp_port}/json/list")).json()
                page = next(t for t in targets if t.get("type") == "page")
                break
            except (OSError, StopIteration, ValueError):
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        ws = await http.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
        cdp = Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        for m in ("Runtime.enable", "Log.enable", "Page.enable"):
            await cdp.call(m)
        await cdp.call("Emulation.setDeviceMetricsOverride", width=args.width, height=args.height,
                       deviceScaleFactor=1, mobile=False)
        url = f"http://127.0.0.1:{args.port}/lockin"
        # the gateway logs its address before its web server listens: wait until the page answers, or the browser
        # would keep Edge's error page
        t_wait = time.monotonic()
        while True:
            try:
                async with http.get(url) as resp:
                    if resp.status == 200:
                        break
            except OSError:
                pass
            if time.monotonic() - t_wait > 30:
                raise TimeoutError(f"{url} did not answer within 30 s")
            await asyncio.sleep(0.2)
        print(f"page {url} (answered after {time.monotonic() - t_wait:.1f} s)")
        await cdp.call("Page.navigate", url=url)
        # The input stream runs once the gateway's status, which the page passes to the header's status line, starts
        # with "running" ("running", or "running, with breaks in the input"). The line itself shows trouble only (empty
        # at the level "ok"; interfaces.md, Section 8.3), so the status is read from the header's last call.
        gateway_status = ("(window.ScmHeader && window.ScmHeader.last && window.ScmHeader.last.fromState ?"
                          " window.ScmHeader.last.text : '')")
        t0 = time.monotonic()
        while not await cdp.js(f"document.getElementById('li-msg') !== null && {gateway_status}.startsWith('running')"):
            if time.monotonic() - t0 > 20:
                st = await cdp.js(f"location.href + ' | ' + document.title + ' | ' + {gateway_status}")
                raise TimeoutError(f"the page did not report a running engine: {st!r}; errors {cdp.errors}")
            await asyncio.sleep(0.3)
        print("  the gateway's status:", await cdp.js(gateway_status),
              "| the header shows:", repr(await cdp.js("document.getElementById('status').textContent")))
        tone = None
        if not args.silent:
            tone = await http.ws_connect(f"http://127.0.0.1:{args.port}/ws")
            # read and drop what the gateway sends this client: a client that does not read holds up the gateway's
            # sending to every page once its socket's buffers are full
            drain = asyncio.create_task(_drain(tone))
            await tone.send_str(json.dumps({"type": "tone", "on": True, "freq_hz": args.freq, "dbfs": args.dbfs,
                                            "channels": 0xFFFFFFFF}))
            await asyncio.sleep(0.8)
        # demodulator 1: generator tone 1 (or, silent, a fixed oscillator), 4 poles, 50 ms
        await cdp.js(f"{SET}('li-ref', '{'oscillator' if args.silent else 'generator'}')")
        await cdp.js(f"{SET}('li-freq', '{args.freq}')")
        await cdp.js(f"{SET}('li-tau', '0.05')")
        await cdp.js("document.getElementById('li-set').click()")
        await asyncio.sleep(2.5)
        # the gateway's "demodulator 1: ENBW ..." is a plain confirmation and not shown (ui_audit.md, LCK-2): the filter
        # as set is beside the time constant
        msg = await cdp.js("document.getElementById('li-msg').textContent")
        info = await cdp.js("document.getElementById('li-filter-info').textContent")
        print("  message:", msg, "| filter:", info)
        check("set: the filter as set names the ENBW, the plain confirmation is not on the reply line",
              "ENBW" in info and "ENBW" not in msg, f"{info} | {msg}")
        await cdp.shot(out / "lockin_1_demodulator.png")
        if not args.silent:
            await cdp.js(f"{SET}('li-pf', '{args.freq * 1.01}')")
            await cdp.js("document.getElementById('li-pset').click()")
            await asyncio.sleep(3.0)
            await cdp.js(f"{SET}('li-demod', '1')")
            await cdp.js(f"{SET}('li-ref', 'pll')")
            await cdp.js(f"{SET}('li-tau', '0.05')")
            await cdp.js("document.getElementById('li-set').click()")
            await asyncio.sleep(1.0)
            await cdp.js(f"{SET}('li-demod', '0')")
            await cdp.js("document.getElementById('li-auto').click()")
            await asyncio.sleep(2.0)
            phase = await cdp.js("document.getElementById('li-phase').value")
            print("  phase offset after auto-phase (deg):", phase)
            check("auto-phase: the phase field holds the new offset", phase not in ("", "0"), phase)
        rows = await cdp.js("document.getElementById('li-read').rows.length")
        check("readout rows (one per demodulator on)", rows == (1 if args.silent else 2), str(rows))
        # the downloads and the snapshot (interfaces.md, Section 8.2): the readouts, the gateway's history of the
        # lock-in stream, and a snapshot taken with the page's button
        base = f"http://127.0.0.1:{args.port}"
        for key, what in (("lockin", "readouts"), ("lockin_stream", "history")):
            href = await cdp.js(f"!!document.querySelector('a[href=\"/api/trace/{key}.csv\"]')")
            check(f"Save CSV link of the {what} on the page", bool(href))
            async with http.get(f"{base}/api/trace/{key}.csv") as resp:
                body = await resp.text()
                lines = [ln for ln in body.splitlines() if ln.strip()]
                check(f"{what} CSV: HTTP 200 with lines", resp.status == 200 and len(lines) > 2,
                      f"status {resp.status}, {len(lines)} lines")
                print(f"  {what} CSV, first lines:", " | ".join(lines[:3])[:240].encode("ascii", "replace").decode())
        await cdp.js("document.querySelector('[data-snapshot]').click()")
        await asyncio.sleep(2.0)
        snap = await cdp.js("document.querySelector('[data-snapshot-msg]').textContent")
        print("  snapshot reply:", snap.encode("ascii", "replace").decode())
        check("Snapshot button: the gateway replied", bool(snap.strip()) and "fail" not in snap.lower(), snap)
        # the history's length, set in the folded section of the Plots panel and read back from the gateway's state
        await cdp.js("document.getElementById('li-hist-box').open = true")
        await cdp.js(f"{SET}('li-hist', '2')")  # hours since 805396ac
        await asyncio.sleep(1.5)
        hist = await cdp.js("cfg && cfg.history_s")
        summary = await cdp.js("document.getElementById('li-hist-sum').textContent")
        print("  history setting:", summary.encode("ascii", "replace").decode())
        check("history length set from the page: 2 h, 7200 s in the gateway's state", hist == 7200, str(hist))
        # the offset's folded section (framework_plan.md, Section 24.5): its heading, set by hand, and the flag on a
        # generator-referenced row when it is set
        await cdp.js("document.getElementById('li-d-box').open = true")
        summary = await cdp.js("document.getElementById('li-d-sum').textContent")
        print("  offset section:", summary.encode("ascii", "replace").decode())
        check("offset section shows the gateway's record", summary.startswith("Output-to-input offset:"), summary)
        await cdp.js(f"{SET}('li-d-frames', '1234.5')")
        await cdp.js("document.getElementById('li-d-set').click()")
        await asyncio.sleep(1.5)
        summary = await cdp.js("document.getElementById('li-d-sum').textContent")
        stat = await cdp.js("document.getElementById('li-d-stat').textContent")
        print("  after Set:", summary.encode("ascii", "replace").decode(), "|", stat.encode("ascii", "replace").decode())
        check("offset set by hand shows in the heading", "1234.500 frames" in summary, summary)
        await cdp.shot(out / "lockin_5_offset.png")
        # the engine's statistics in the strip-chart panel, over the chart's time span (interfaces.md, Section 16.3)
        srows = await cdp.js("document.getElementById('li-stats').rows.length")
        check("statistics: one row per demodulator on, as the readout table", srows == rows, f"{srows} and {rows}")
        await cdp.js(f"{SET}('li-span', '20')")
        await asyncio.sleep(1.5)
        sw = await cdp.js("cfg.stats_window")
        check("time span 20 s: the gateway's statistics window follows", sw == 20, str(sw))
        smsg = await cdp.js("cfg.message")
        check("time span: the engine set the statistics window", "statistics window set" in smsg, smsg)
        # Clear: the history behind the strip chart and the X-Y plot starts again, and the engine's statistics
        before = await cdp.js("chart.n")
        await cdp.js("document.getElementById('li-clear').click()")
        after = await cdp.js("chart.n")
        print(f"  Clear: {before} points before, {after} right after")
        check("Clear empties the plots' history", before > 10 and after <= 5, f"{before} -> {after}")
        await asyncio.sleep(0.5)
        smsg = await cdp.js("cfg.message")
        check("Clear: the engine started the statistics again", "statistics started again" in smsg, smsg)
        await asyncio.sleep(1.5)
        await cdp.shot(out / "lockin_6_cleared.png")
        # A demodulator with a short time constant raises the output rate: the plots keep their history across the
        # new stream (the frames' time is capture time), and after it is off again, the rate back (interfaces.md,
        # Section 16.2)
        gen0, n0 = await cdp.js("chart.gen"), await cdp.js("chart.n")
        await cdp.js(f"{SET}('li-demod', '2')")
        await cdp.js(f"{SET}('li-ref', 'oscillator')")
        await cdp.js(f"{SET}('li-freq', '{args.freq}')")
        await cdp.js(f"{SET}('li-tau', '0.001')")
        await cdp.js("document.getElementById('li-set').click()")
        await asyncio.sleep(2.0)
        rate_hi, n1 = await cdp.js("chart.rate"), await cdp.js("chart.n")
        await cdp.js("document.getElementById('li-off').click()")
        await asyncio.sleep(2.0)
        gen1, n2, rate_lo = await cdp.js("chart.gen"), await cdp.js("chart.n"), await cdp.js("chart.rate")
        note = await cdp.js("document.getElementById('li-chart-info').textContent")
        print(f"  a higher rate: {n0} points, {n1} at {rate_hi:g} Sa/s, {n2} back at {rate_lo:g} Sa/s; heading {note!r}")
        check("a higher output rate: the plots' history not started again", gen1 == gen0 and n1 > n0 and n2 > n1,
              f"gen {gen0} -> {gen1}, points {n0} -> {n1} -> {n2}")
        check("a higher output rate: the chart's rate rose and fell back", rate_hi > 100 and abs(rate_lo - 100) < 1e-6,
              f"{rate_hi} then {rate_lo}")
        check("a higher output rate: no note of a start afresh", note == "", repr(note))
        await cdp.js(f"{SET}('li-span', '10')")
        await asyncio.sleep(0.5)
        await cdp.shot(out / "lockin_6b_rate_change.png")
        # Hold: the plots stay as they are while the frames go on into the history
        await cdp.js("document.getElementById('li-hold').click()")
        v0, h0 = await cdp.js("viewN()"), await cdp.js("chart.total")
        await asyncio.sleep(1.5)
        v1, h1 = await cdp.js("viewN()"), await cdp.js("chart.total")
        await cdp.js("document.getElementById('li-hold').click()")
        await asyncio.sleep(0.3)
        v2 = await cdp.js("viewN()")
        print(f"  Hold: {v0} points shown, {h1 - h0} frames taken while held, {v2} shown after Resume")
        check("Hold: the frames shown stay while held, new ones go on into the history", v1 == v0 and h1 > h0,
              f"shown {v0} -> {v1}, taken {h1 - h0}")
        check("Resume: the plots show the frames taken while held", v2 >= v0 + (h1 - h0) - 1, f"{v2}")
        await cdp.js(f"{SET}('li-span', '20')")
        # the Feedback panel (interfaces.md, Section 16.6): a fast demodulator on a fixed oscillator, silent
        await cdp.js("document.getElementById('li-fb-box').open = true")
        await cdp.js(f"{SET}('li-f-ref', 'oscillator')")
        await cdp.js(f"{SET}('li-f-freq', '{args.freq}')")
        await cdp.js("document.getElementById('li-f-set').click()")
        await asyncio.sleep(2.0)
        fread = await cdp.js("document.getElementById('li-f-read').textContent")
        fsum = await cdp.js("document.getElementById('li-fb-sum').textContent")
        print("  feedback:", fsum.encode("ascii", "replace").decode(), "|", fread.encode("ascii", "replace").decode())
        check("fast demodulator 1 shows a readout", fread.startswith("Fast 1:"), fread)
        await cdp.js("document.getElementById('li-f-off').click()")
        await asyncio.sleep(0.5)
        await cdp.shot(out / "lockin_7_feedback.png")
        pll = await cdp.js("document.getElementById('li-pll-read').textContent")
        print("  PLL line:", pll.encode("ascii", "replace").decode())
        await cdp.shot(out / "lockin_2_r.png")
        await cdp.js(f"{SET}('li-quantity', 'xy')")
        await asyncio.sleep(1.0)
        await cdp.shot(out / "lockin_3_xy.png")
        await cdp.js(f"{SET}('li-quantity', 'theta')")
        await asyncio.sleep(1.0)
        await cdp.shot(out / "lockin_4_theta.png")
        for j in (0, 1):
            await cdp.js(f"{SET}('li-demod', '{j}')")
            await cdp.js("document.getElementById('li-off').click()")
            await asyncio.sleep(0.3)
        if tone is not None:
            await cdp.js("document.getElementById('li-poff').click()")
            await tone.send_str(json.dumps({"type": "tone", "on": False}))
            await tone.close()
            drain.cancel()
        await asyncio.sleep(0.5)
        check("no console errors or uncaught exceptions", not cdp.errors, "; ".join(cdp.errors))
        task.cancel()
        await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    ap.add_argument("--port", type=int, default=8772)
    ap.add_argument("--cdp-port", type=int, default=9333)
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--height", type=int, default=1000)
    ap.add_argument("--dbfs", type=float, default=-30.0)
    ap.add_argument("--freq", type=float, default=1500.0)
    ap.add_argument("--silent", action="store_true", help="no output stream and no tone")
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-lockin-page-"))
    out.mkdir(parents=True, exist_ok=True)
    bindir = engine_bin()
    try:  # only one engine can run on a computer: never start a second one or stop another program's
        probe = Engine("lockin-page-probe")
        probe.connect()
        pid = probe.pid
        probe.close()
        print(f"an engine is already running (process {pid}); not started. Run this check when no engine runs.")
        sys.exit(2)
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    logs = Path(tempfile.mkdtemp(prefix="scm-lockin-page-logs-"))
    print(f"engine {bindir / programs.ENGINE}; screenshots in {out}")
    eargs = ["--capture-shared", "--no-render"] if args.silent else ["--capture-shared", "--render-shared"]
    elog, glog = open(logs / "engine.txt", "w"), open(logs / "gateway.txt", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE)] + eargs, stdout=elog, stderr=subprocess.STDOUT)
    gw = edge = None
    try:
        t0 = time.monotonic()
        while True:
            try:
                Engine("lockin-page-probe").connect().close()
                break
            except EngineGone:
                if eng.poll() is not None or time.monotonic() - t0 > 10:
                    raise RuntimeError("the engine did not start")
                time.sleep(0.2)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog,
                              stderr=subprocess.STDOUT)
        args.cdp_port = free_port(args.cdp_port)
        edge = subprocess.Popen([str(EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
                                 "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                                 f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                                 f"--window-size={args.width},{args.height}", "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        asyncio.run(run(args, out))
    finally:
        if edge is not None:
            edge.terminate()
            try:
                edge.wait(10)
            except subprocess.TimeoutExpired:
                edge.kill()
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("lockin-page-stop").connect()
            if e.pid == eng.pid:  # SHUTDOWN only to the engine this check started
                e.command(L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except Exception:
            if eng.poll() is None:
                eng.terminate()
        elog.close()
        glog.close()
        time.sleep(0.5)
        stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
        if not FAILED:
            shutil.rmtree(logs, ignore_errors=True)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}; logs in {logs}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
