"""Renders the page in a headless Microsoft Edge against a running engine and gateway, operates its controls, and
saves screenshots, so that the drawing can be looked at and JavaScript errors are caught.

It starts the engine (both streams in shared mode, so it plays through the default output), the gateway, and Edge
with a fresh temporary profile and its debugging port, drives the page over the DevTools protocol (set a tone, switch
on the cross-spectrum, switch the spectrogram's orientation, stop the tone), collects console errors and uncaught
exceptions, reads a few values from the page, and saves a screenshot after each step. At the end it stops Edge, the
gateway, and the engine with the SHUTDOWN command.

    python frontend/checks/page_render_check.py [--out DIR] [--dbfs -20] [--freq 1000] [--silent] [--processing default]

With --processing default the input keeps Windows' processing, so that the page shows its warning about it
(notes/framework/interfaces.md, Section 17.3) when the device applies an effect.

With --silent the engine opens no output stream and no tone is played."""
import argparse
import asyncio
import base64
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientError, ClientSession, WSMsgType

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402

EDGE = programs.browser()  # Edge on Windows, Chrome or Chromium on Linux
FAILED = []


def check(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    line = f"  {'ok  ' if ok else 'FAIL'} {name}{': ' + detail if detail else ''}"
    enc = sys.stdout.encoding or "utf-8"  # a console that cannot show a character (such as theta) gets "?"
    print(line.encode(enc, "replace").decode(enc))


def engine_bin():
    return programs.engine_dir()


class Cdp:
    """A minimal client of the DevTools protocol for one page target."""

    def __init__(self, ws):
        self.ws = ws
        self.next_id = 0
        self.pending = {}
        self.errors = []

    async def pump(self):
        async for msg in self.ws:
            if msg.type != WSMsgType.TEXT:
                continue
            m = json.loads(msg.data)
            if "id" in m and m["id"] in self.pending:
                self.pending.pop(m["id"]).set_result(m)
            elif m.get("method") == "Runtime.exceptionThrown":
                d = m["params"]["exceptionDetails"]
                self.errors.append("exception: " + d.get("exception", {}).get("description", d.get("text", "")))
            elif m.get("method") == "Runtime.consoleAPICalled" and m["params"]["type"] in ("error", "assert"):
                self.errors.append("console: " + " ".join(str(a.get("value", a.get("description", "")))
                                                           for a in m["params"]["args"]))
            elif m.get("method") == "Log.entryAdded" and m["params"]["entry"]["level"] == "error":
                self.errors.append("log: " + m["params"]["entry"]["text"])

    async def call(self, method, **params):
        self.next_id += 1
        fut = asyncio.get_running_loop().create_future()
        self.pending[self.next_id] = fut
        await self.ws.send_str(json.dumps({"id": self.next_id, "method": method, "params": params}))
        r = await asyncio.wait_for(fut, 30)
        if "error" in r:
            raise RuntimeError(f"{method}: {r['error']}")
        return r.get("result", {})

    async def js(self, expr):
        r = await self.call("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in r:
            raise RuntimeError(f"page script failed: {expr[:60]}: {r['exceptionDetails'].get('text')}")
        return r["result"].get("value")

    async def shot(self, path):
        r = await self.call("Page.captureScreenshot", format="png")
        Path(path).write_bytes(base64.b64decode(r["data"]))
        print(f"  screenshot {path}")


SET = """(function (id, value) { const el = document.getElementById(id); el.value = value;
  el.dispatchEvent(new Event('change')); return el.value; })"""

# The largest value of either channel within three bins of a frequency in the newest spectrum (dBFS).
AT = """(function (hz) { const f = specFrame; const k = Math.round(hz / f.dx); let m = -1e9;
  for (let c = 0; c < 2 && c < f.channels; c++) for (let j = k - 3; j <= k + 3; j++)
    m = Math.max(m, f.data[c * f.points + j]); return m; })"""


async def fresh_level(cdp, hz, seconds=2.0):
    """Restart the spectrum's average, let it run, and read the level near hz."""
    await cdp.js("document.getElementById('avg-restart').click()")
    await asyncio.sleep(seconds)
    return await cdp.js(f"{AT}({hz})")



def free_port(port):
    """The port asked for when nothing listens on it at 127.0.0.1, else a free one the system gives: a check must not
    reach a browser (or a server) it did not start, such as a headless Edge left from an earlier run."""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", port))
            return port
        except OSError:
            pass
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def stop_edge(profile):
    """Ends every Edge process whose command line names this temporary profile. Edge's launcher hands over to a browser
    process of its own, so ending the process a check started leaves the browser running, holding its debugging port."""
    import psutil
    key = str(profile).lower()
    for p in psutil.process_iter(["name", "cmdline"]):
        try:
            if (p.info["name"] or "").lower() in programs.BROWSER_PROCESSES and key in " ".join(p.info["cmdline"] or []).lower():
                p.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass


async def wait_for_page(http, url, timeout=30.0):
    """Return once the gateway answers `url` with 200. It prints its address before its web server listens, and Edge
    keeps its error page after a navigation that finds nothing, so a page is asked for only once the server answers."""
    t0 = time.monotonic()
    while True:
        try:
            async with http.get(url) as resp:
                if resp.status == 200:
                    print(f"  the gateway answered {url} after {time.monotonic() - t0:.1f} s")
                    return
        except (OSError, ClientError):
            pass
        if time.monotonic() - t0 > timeout:
            raise TimeoutError(f"the gateway did not answer {url} within {timeout:.0f} s")
        await asyncio.sleep(0.3)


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
        await cdp.call("Runtime.enable")
        await cdp.call("Log.enable")
        await cdp.call("Page.enable")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=args.width, height=args.height,
                       deviceScaleFactor=1, mobile=False)
        url = f"http://127.0.0.1:{args.port}/"
        print(f"page {url}")
        await wait_for_page(http, url)
        await cdp.call("Page.navigate", url=url)
        t0 = time.monotonic()
        while not await cdp.js("typeof state !== 'undefined' && state !== null && state.input !== null"):
            if time.monotonic() - t0 > 20:
                raise TimeoutError("no state with an input stream reached the page")
            await asyncio.sleep(0.2)
        await asyncio.sleep(2.5)
        # The header's status line shows trouble only (interfaces.md, Section 8.3): empty while the gateway's level is
        # "ok", the gateway's text at "warning" or "error".
        st = json.loads(await cdp.js(
            "JSON.stringify({shown: document.getElementById('status').textContent, status: state.status,"
            " level: state.level})"))
        want = st["status"] if st["level"] in ("warning", "error") else ""
        check("status line: the gateway's status at warning or error, empty at ok", st["shown"] == want, json.dumps(st))
        await cdp.shot(out / "1_start.png")
        # The Input and Output panels (Section 17.6): the device dropdowns hold the engine's list, the endpoint in use
        # selected. Both panels are opened for a screenshot and folded again.
        dev = json.loads(await cdp.js(
            "JSON.stringify({inputs: document.getElementById('in-device').options.length,"
            " in_sel: document.getElementById('in-device').value === state.input.device_id,"
            " outputs: state.output ? document.getElementById('out-device').options.length : -1,"
            " out_sel: state.output ? document.getElementById('out-device').value === state.output.device_id : null,"
            " mode: document.getElementById('in-mode').value})"))
        check("device dropdowns: the endpoints listed, those in use selected",
              dev["inputs"] >= 1 and dev["in_sel"] and (dev["outputs"] == -1 or (dev["outputs"] >= 1 and dev["out_sel"])),
              json.dumps(dev))
        await cdp.js("document.getElementById('proc-fold').open = true; document.getElementById('out-fold').open = true")
        await asyncio.sleep(0.3)
        await cdp.shot(out / "0_devices.png")
        await cdp.js("document.getElementById('proc-fold').open = false; document.getElementById('out-fold').open = false")
        before = await fresh_level(cdp, args.freq)
        if not args.silent:
            await cdp.js(f"{SET}('freq', '{args.freq}')")
            await cdp.js(f"{SET}('level', '{args.dbfs}')")
            await cdp.js("document.getElementById('tone-toggle').click()")
            await asyncio.sleep(0.5)
            tone = await cdp.js("document.getElementById('tone-state').textContent")
            check("tone playing", tone.startswith("Playing"), tone)
        await cdp.js(f"{SET}('cross', 'real')")
        await cdp.js(f"{SET}('tmode', 'auto')")
        await asyncio.sleep(4.0)
        peaks = await cdp.js("document.getElementById('peaks').textContent")
        print(f"  peaks: {peaks}")
        if not args.silent:
            during = await fresh_level(cdp, args.freq)
            check(f"level near {args.freq} Hz rises with the tone by at least 10 dB",
                  during - before >= 10, f"{before:.1f} dBFS before, {during:.1f} dBFS with the tone")
        sg = await cdp.js("({count: sg.count, cap: sg.cap, bins: sg.bins, F: sg.F})")
        check("spectrogram rows painted", sg and sg["count"] > 10, json.dumps(sg))
        frames = await cdp.js("({scope: scopeFrame && scopeFrame.points, spec: specFrame && specFrame.channels, "
                              "cross: specFrame && (specFrame.flags & 2)})")
        check("scope and spectrum frames received", bool(frames and frames["scope"] and frames["spec"]),
              json.dumps(frames))
        check("cross-spectrum row received", bool(frames and frames["cross"]), json.dumps(frames))
        await cdp.shot(out / "2_tone_cross_waterfall.png")
        # The spectrum's density view with the cross-spectrum on (framework_plan.md, Section 60): the axis, the cross
        # row and the spectrogram per sqrt(Hz), the scale's top moved with the shift, the Save CSV link asking for the
        # density and the gateway's file in dBFS/sqrt(Hz)
        await cdp.js(f"{SET}('spec-units', 'density')")
        await asyncio.sleep(1.5)
        dens = await cdp.js("({unit: specScale().rows[0][1], cross: specScale().rows.at(-1)[1], "
                            "shift: specScale().shift, top: specMap.top, sg: sgScale().unit, "
                            "href: document.getElementById('spec-csv').getAttribute('href')})")
        print(f"  density view: {json.dumps(dens, ensure_ascii=True)}")
        check("density view: the axis, the cross row and the spectrogram in dBFS/sqrt(Hz), the link asks for it",
              dens["unit"] == dens["cross"] == dens["sg"] == "dBFS/\u221aHz" and
              dens["href"] == "/api/trace/spectrum.csv?units=density" and dens["shift"] < 0 and
              dens["top"] == 10 * math.ceil(dens["shift"] / 10 - 1e-9), json.dumps(dens))
        async with http.get(f"http://127.0.0.1:{args.port}{dens['href']}") as resp:
            body = await resp.text()
        check("density view: the gateway's Save CSV in dBFS/sqrt(Hz)",
              resp.status == 200 and "# unit: dBFS/sqrt(Hz)" in body and '"units": "density"' in body,
              f"status {resp.status}, {body[:160]!r}")
        await cdp.shot(out / "2b_density_cross.png")
        await cdp.js(f"{SET}('spec-units', 'power')")
        await asyncio.sleep(0.5)
        await cdp.js(f"{SET}('sg-orient', 'classic')")
        await cdp.js(f"{SET}('sg-cmap', 'magma')")
        await cdp.js(f"{SET}('span', '0.005')")
        await asyncio.sleep(2.0)
        await cdp.shot(out / "3_classic_magma.png")
        await cdp.js(f"{SET}('avg', 'linear:count')")
        await cdp.js(f"{SET}('avg-count', '20')")
        await cdp.js("document.getElementById('avg-restart').click()")
        await asyncio.sleep(3.0)
        avg = await cdp.js("document.getElementById('avg-state').textContent")
        check("linear average of 20 FFT frames completes", "complete" in avg, avg)
        # Folded boxes (interfaces.md, Section 9.1): open both and check that only the fields that apply are shown.
        shown = "(id => document.getElementById(id).offsetParent !== null)"
        await cdp.js("(() => { for (const id of ['avg-box', 'cross-box']) document.getElementById(id).open = true; "
                     "document.getElementById('avg-box').scrollIntoView(); })()")
        await asyncio.sleep(0.5)
        st = await cdp.js(f"({{count: {shown}('avg-count'), secs: {shown}('avg-seconds'), "
                          f"hold: {shown}('avg-hold'), restart: {shown}('avg-restart'), pair: {shown}('cross-a'), "
                          f"sum: document.getElementById('avg-sum').textContent}})")
        check("averaging box: the frame count shown, the duration hidden, only Restart once complete",
              st["count"] and not st["secs"] and st["restart"] and not st["hold"] and st["pair"], json.dumps(st))
        await cdp.shot(out / "7_spectrum_boxes_open.png")
        await cdp.js(f"{SET}('avg', 'linear:unbounded')")
        await cdp.js(f"{SET}('cross', 'off')")
        await asyncio.sleep(1.0)
        st = await cdp.js(f"({{count: {shown}('avg-count'), secs: {shown}('avg-seconds'), "
                          f"pair: {shown}('cross-a'), info: {shown}('cross-info'), "
                          f"sum: document.getElementById('cross-sum').textContent}})")
        check("until stopped and cross-spectrum off: no length field, no pair, summary says off",
              not st["count"] and not st["secs"] and not st["pair"] and not st["info"] and st["sum"].endswith("off"),
              json.dumps(st))
        if not args.silent:
            await cdp.js("document.getElementById('tone-toggle').click()")
            await asyncio.sleep(0.6)
            tone = await cdp.js("document.getElementById('tone-state').textContent")
            check("tone off", tone.startswith("Off"), tone)
        await cdp.shot(out / "4_after.png")
        # Window controls: a minimized spectrogram keeps storing rows; maximize shows one panel; close unsubscribes.
        cap = "document.querySelector('.caption[data-panel=\"{}\"] button[data-act=\"{}\"]').click()"
        head0 = await cdp.js("sg.head")
        await cdp.js(cap.format("spectrogram", "min"))
        await asyncio.sleep(1.5)
        st = await cdp.js("({min: document.getElementById('spectrogram-panel').classList.contains('minimized'), "
                          "hidden: document.getElementById('spectrogram').offsetParent === null, head: sg.head})")
        check("minimized spectrogram: canvas hidden, rows still stored",
              st["min"] and st["hidden"] and st["head"] != head0, json.dumps(st))
        await cdp.shot(out / "5_spectrogram_minimized.png")
        await cdp.js(cap.format("spectrogram", "min"))
        await cdp.js(cap.format("spectrum", "max"))
        await asyncio.sleep(1.0)
        st = await cdp.js("({scope: document.getElementById('scope').offsetParent === null, "
                          "sgram: document.getElementById('spectrogram').offsetParent === null, "
                          "spec: document.getElementById('spectrum').offsetParent !== null})")
        check("maximized spectrum: the other panels hidden", st["scope"] and st["sgram"] and st["spec"], json.dumps(st))
        await cdp.shot(out / "6_spectrum_maximized.png")
        await cdp.js(cap.format("spectrum", "max"))
        await cdp.js(cap.format("scope", "close"))
        await asyncio.sleep(0.5)
        await cdp.js("window.__frameBefore = scopeFrame")
        await asyncio.sleep(1.0)
        st = await cdp.js("({unchecked: !document.getElementById('show-scope').checked, "
                          "hidden: document.getElementById('scope-panel').style.display === 'none', "
                          "same: window.__frameBefore === scopeFrame})")
        check("closed scope: unticked, hidden, no new frames", st["unchecked"] and st["hidden"] and st["same"],
              json.dumps(st))
        await cdp.js("(() => { const b = document.getElementById('show-scope'); b.checked = true; "
                     "b.dispatchEvent(new Event('change')); })()")
        await asyncio.sleep(1.0)
        st = await cdp.js("({shown: document.getElementById('scope').offsetParent !== null, "
                          "fresh: window.__frameBefore !== scopeFrame})")
        check("reopened scope: shown, frames again", st["shown"] and st["fresh"], json.dumps(st))
        # The shared header (header.js): this page marked among the links, Stop output at the right end.
        hdr = json.loads(await cdp.js(
            "JSON.stringify({current: (document.querySelector('.page-links a[aria-current=\"page\"]') || {}).textContent,"
            " links: document.querySelectorAll('.page-links a').length,"
            " stopRight: document.querySelector('.stop-engine').getBoundingClientRect().left >"
            "  document.querySelector('.page-links').getBoundingClientRect().right})"))
        check("header: eleven page links, this one marked, Stop to their right",
              hdr["links"] == 11 and hdr["current"] == "Scope and spectrum" and hdr["stopRight"], json.dumps(hdr))
        # Cursor readouts: a pointer over the scope and the spectrum.
        cur = {}
        for canvas, readout in (("scope", "scope-cursor"), ("spectrum", "spec-cursor")):  # one plot under the pointer
            cur[canvas] = await cdp.js(
                f"(() => {{ const e = document.getElementById('{canvas}'), b = e.getBoundingClientRect();"
                f" e.dispatchEvent(new PointerEvent('pointermove', {{clientX: b.left + b.width / 2,"
                f"  clientY: b.top + b.height / 3, bubbles: true}}));"
                f" return new Promise(res => requestAnimationFrame(() => requestAnimationFrame(() =>"
                f"  res(document.getElementById('{readout}').textContent)))); }})()")
        check("cursor readouts over the scope and the spectrum",
              "FS" in cur["scope"] and "Hz" in cur["spectrum"] and "dBFS" in cur["spectrum"], json.dumps(cur, ensure_ascii=False))
        await cdp.shot(out / "8_cursor.png")
        # The layout across a reload: a panel opened by the user stays open.
        await cdp.js("document.getElementById('fold-tone').open = true")
        await asyncio.sleep(0.3)
        await cdp.call("Page.reload")
        t0 = time.monotonic()
        while not await cdp.js("typeof state !== 'undefined' && state !== null && state.input !== null"):
            if time.monotonic() - t0 > 20:
                raise TimeoutError("no state after the reload")
            await asyncio.sleep(0.2)
        kept = await cdp.js("document.getElementById('fold-tone').open && !document.getElementById('fold-engine').open")
        check("layout across a reload: the panel opened stays open, the others as they were", kept, str(kept))
        await cdp.js("document.getElementById('fold-tone').open = false")
        check("no JavaScript errors", not cdp.errors, "; ".join(cdp.errors[:5]))
        task.cancel()
        await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="folder for the screenshots (default: a new temporary folder)")
    ap.add_argument("--port", type=int, default=8767)
    ap.add_argument("--cdp-port", type=int, default=9333)
    ap.add_argument("--freq", type=int, default=1000)
    ap.add_argument("--dbfs", type=float, default=-20.0)
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--height", type=int, default=1000)
    ap.add_argument("--silent", action="store_true", help="no output stream and no tone")
    ap.add_argument("--processing", choices=["raw", "default"], default="raw", help="Windows' processing of the input")
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-page-"))
    out.mkdir(parents=True, exist_ok=True)
    bindir = engine_bin()
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    logs = Path(tempfile.mkdtemp(prefix="scm-page-logs-"))
    print(f"engine {bindir / programs.ENGINE}; screenshots in {out}")
    eargs = ["--capture-shared", "--no-render"] if args.silent else ["--capture-shared", "--render-shared"]
    eargs += ["--processing", args.processing]
    elog, glog = open(logs / "engine.txt", "w"), open(logs / "gateway.txt", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE)] + eargs, stdout=elog, stderr=subprocess.STDOUT)
    gw = edge = None
    try:
        t0 = time.monotonic()
        while True:
            try:
                Engine("page-check-probe").connect().close()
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
            e = Engine("page-check-stop").connect()
            e.command(L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except Exception:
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
