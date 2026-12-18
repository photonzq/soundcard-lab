"""Pictures of the Meters page's Note panels and of the frequency readings in samples, s and RPM (frontend/web/meters.js;
framework_plan.md, Section 93.9), for a look by eye and for the plan's figure. No engine and no gateway run: the pages
are served as plain files (the gateway's /static/ paths mapped onto frontend/web), a headless Edge with a temporary
profile loads the Meters page with a stand-in WebSocket that is open and sends nothing, and the handler of the page's
own socket (meters.js, ws) is handed readouts as the gateway would send them.

Pictures: the panels (a Note of the Peak frequency at 463 Hz, a Note of the crossings at E2, a Note gated off, the Peak
frequency in RPM, in samples and in s), a Note panel with its settings open, the trend with a Note trace through A4
to B4, and meters_note.png, the panels above the trend, the plan's Figure 238. It also prints where the panels stand
with a panel's settings open, with and without a Note panel (the grid's rows shrink below a panel's height).

    python render_meters_note.py <repository root> <output folder> [--width 1400 --height 900]
"""
import argparse
import asyncio
import base64
import functools
import http.server
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import aiohttp


def serve(web, port):
    """A plain file server for the pages: / and /<page> give <page>.html, /static/<file> gives the file."""
    class Handler(http.server.SimpleHTTPRequestHandler):
        def translate_path(self, p):
            p = p.split("?")[0]
            if p.startswith("/static/"):
                return str(web / p[len("/static/"):])
            name = p.strip("/") or "index"
            return str(web / f"{name}.html")

        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Handler, directory=str(web)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


# A WebSocket that is open at once, sends nothing and keeps itself in window.__ws, so that the page's handler can be
# handed messages; set before the page's scripts run.
FAKE_SOCKET = """
window.WebSocket = class {
    constructor(url) { this.url = url; this.readyState = 1; this.binaryType = 'blob'; window.__ws = this;
                       setTimeout(() => this.onopen && this.onopen(), 0); }
    send() {}
    close() {}
};
window.WebSocket.OPEN = 1;
"""

PANELS = [
    {"reading": "note", "ch": 0, "unit": "note", "digits": 1, "history": True},
    {"reading": "note", "ch": 0, "unit": "note", "digits": 1, "history": False, "source": "crossings"},
    {"reading": "note", "ch": 1, "unit": "note", "digits": 1, "history": False},
    {"reading": "peak_freq", "ch": 0, "unit": "RPM", "digits": 0, "history": False, "kind": "four", "count": 4},
    {"reading": "peak_freq", "ch": 0, "unit": "samples", "digits": 2, "history": False},
    {"reading": "freq", "ch": 0, "unit": "s", "digits": 3, "history": False},
]


def readout(f1, xf):
    """Channel 1's spectrum gives f1 Hz at -20 dBFS and its crossings xf Hz; channel 2's fundamental is at -70 dBFS."""
    return {"type": "readout", "peaks": [], "rate": 48000, "run_state": "running", "measurements": {
        "spectrum": [{"f1_hz": f1, "level_dbfs": -20.0, "thd_pct": 0.01, "thdn_pct": 0.02, "snr_db": 90.0},
                     {"f1_hz": 440.0, "level_dbfs": -70.0, "thd_pct": 0.01, "thdn_pct": 0.02, "snr_db": 90.0}],
        "waveform": [{"freq_hz": xf}, {"freq_hz": 440.0}]}}


class Cdp:
    def __init__(self, ws):
        self.ws, self.next, self.pending, self.errors = ws, 0, {}, []

    async def pump(self):
        async for msg in self.ws:
            m = json.loads(msg.data)
            if "id" in m and m["id"] in self.pending:
                self.pending.pop(m["id"]).set_result(m)
            elif m.get("method") == "Runtime.exceptionThrown":
                self.errors.append(m["params"]["exceptionDetails"].get("exception", {}).get("description", "?"))

    async def call(self, method, **params):
        self.next += 1
        fut = asyncio.get_running_loop().create_future()
        self.pending[self.next] = fut
        await self.ws.send_str(json.dumps({"id": self.next, "method": method, "params": params}))
        r = await asyncio.wait_for(fut, 30)
        if "error" in r:
            raise RuntimeError(f"{method}: {r['error']}")
        return r.get("result", {})

    async def js(self, expr):
        r = await self.call("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in r:
            raise RuntimeError(f"{expr[:60]}: {r['exceptionDetails']}")
        return r["result"].get("value")

    async def shot(self, path, clip=None):
        params = {"format": "png"}
        if clip:
            params["clip"] = dict(clip, scale=1)
        r = await self.call("Page.captureScreenshot", **params)
        Path(path).write_bytes(base64.b64decode(r["data"]))
        print("  picture", path)


async def run(port, cdp_port, out):
    async with aiohttp.ClientSession() as http:
        for _ in range(100):
            try:
                async with http.get(f"http://127.0.0.1:{cdp_port}/json") as r:
                    target = next(t for t in await r.json() if t["type"] == "page")
                    break
            except (OSError, aiohttp.ClientError, StopIteration):
                await asyncio.sleep(0.2)
        async with http.ws_connect(target["webSocketDebuggerUrl"], max_msg_size=0) as ws:
            cdp = Cdp(ws)
            pump = asyncio.create_task(cdp.pump())
            await cdp.call("Runtime.enable")
            await cdp.call("Page.enable")
            await cdp.call("Page.addScriptToEvaluateOnNewDocument", source=FAKE_SOCKET)
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/meters")
            await asyncio.sleep(2.0)

            async def deliver(m):
                await cdp.js(f"ws.onmessage({{data: {json.dumps(json.dumps(m))}}})")  # the Meters page's own socket

            # the panels, made as a layout from the gateway would make them, and no trend traces yet
            await cdp.js("panels.forEach(p => { forgetPanel(p); p.el.remove(); }); panels = []; "
                         f"{json.dumps(PANELS)}.forEach(p => addPanel(p, false)); "
                         "for (const t of [...trend.traces]) removeTrace(t.id);")
            for k in range(12):  # a few values, so that the history line has a stroke
                await deliver(readout(463.0 + 0.4 * (k % 3), 82.40689))
                await asyncio.sleep(0.1)
            r = await cdp.js("(() => { const g = document.getElementById('mt-grid').getBoundingClientRect();"
                             " return {x: g.left, y: g.top, width: g.width, height: g.height}; })()")
            await deliver(readout(463.0, 82.40689))
            await cdp.shot(out / "meters_note_panels.png", r)
            # a Note panel's settings
            await cdp.js("document.querySelector('#mt-grid .meter .meter-set').click()")
            await deliver(readout(463.0, 82.40689))
            await asyncio.sleep(0.3)
            r = await cdp.js("(() => { const g = document.querySelector('#mt-grid .meter').getBoundingClientRect();"
                             " return {x: g.left - 4, y: g.top - 4, width: g.width + 8, height: g.height + 8}; })()")
            await cdp.shot(out / "meters_note_settings.png", r)
            await cdp.shot(out / "meters_note_settings_whole.png")
            print("  panel rects with the settings open:", await cdp.js(
                "[...document.querySelectorAll('#mt-grid .meter')].map(e => { const b = e.getBoundingClientRect();"
                " return [Math.round(b.left), Math.round(b.top), Math.round(b.width), Math.round(b.height)]; })"))
            print("  the grid:", await cdp.js(
                "(() => { const g = document.getElementById('mt-grid'), b = g.getBoundingClientRect();"
                " return [Math.round(b.top), Math.round(b.height), g.scrollHeight, getComputedStyle(g).gridTemplateRows]; })()"))
            await cdp.js("document.querySelector('#mt-grid .meter .meter-set').click()")
            # the trend: a Note trace through A4 to B4 over 4 s
            await cdp.js("document.getElementById('mt-trend-box').open = true; "
                         "document.querySelector('#mt-grid .meter [data-act=\"trend\"]').click()")
            for k in range(40):
                f = 430.0 * (500.0 / 430.0) ** (k / 39)
                await deliver(readout(f, 82.40689))
                await asyncio.sleep(0.1)
            await asyncio.sleep(0.5)
            r = await cdp.js("(() => { const g = document.getElementById('mt-trend-box').getBoundingClientRect();"
                             " return {x: g.left, y: g.top, width: g.width, height: g.height}; })()")
            await cdp.shot(out / "meters_note_trend.png", r)
            await cdp.shot(out / "meters_note_whole.png")
            # six panels without a Note, in two rows, the first one's settings open: whether a panel's settings stay
            # inside its row of the grid without a Note panel too
            await cdp.js("panels.forEach(p => { forgetPanel(p); p.el.remove(); }); panels = []; "
                         "[...DEFAULTS, DEFAULTS[0], DEFAULTS[2]].forEach(p => addPanel(p, false)); "
                         "document.querySelector('#mt-grid .meter .meter-set').click()")
            await asyncio.sleep(0.3)
            print("  six panels without a Note, the first one's settings open:", await cdp.js(
                "[...document.querySelectorAll('#mt-grid .meter')].map(e => { const b = e.getBoundingClientRect();"
                " return [Math.round(b.left), Math.round(b.top), Math.round(b.width), Math.round(b.height)]; })"),
                await cdp.js("getComputedStyle(document.getElementById('mt-grid')).gridTemplateRows"))
            pump.cancel()
            if cdp.errors:
                print("page errors:")
                for e in cdp.errors:
                    print("  ", e)
            else:
                print("no page errors")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("out")
    ap.add_argument("--width", type=int, default=1400)
    ap.add_argument("--height", type=int, default=900)
    a = ap.parse_args()
    root = Path(a.repo).resolve()
    sys.path.insert(0, str(root / "frontend"))
    from scm_client import programs
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    port, cdp_port = 8951, 9351
    srv = serve(root / "frontend" / "web", port)
    profile = Path(tempfile.mkdtemp(prefix="scm-note-render-"))
    edge = subprocess.Popen([str(programs.browser()), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             f"--window-size={a.width},{a.height}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run(port, cdp_port, out))
        # the plan's figure (Section 93.10): the panels above the trend, on the page's own background
        from PIL import Image
        top, bottom = Image.open(out / "meters_note_panels.png"), Image.open(out / "meters_note_trend.png")
        bg = top.convert("RGB").getpixel((top.width - 3, top.height - 3))
        fig = Image.new("RGB", (max(top.width, bottom.width), top.height + 12 + bottom.height), bg)
        fig.paste(top, (0, 0))
        fig.paste(bottom, (0, top.height + 12))
        fig.save(out / "meters_note.png")
        print("  picture", out / "meters_note.png")
    finally:
        edge.terminate()
        time.sleep(1)
        import psutil
        for p in psutil.process_iter(["name", "cmdline"]):
            try:
                if str(profile).lower() in " ".join(p.info["cmdline"] or []).lower():
                    p.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        srv.shutdown()
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
