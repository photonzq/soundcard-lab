"""Render check of the Meters page's trend tools (interfaces.md, Section 19; framework_plan.md, Section 55.5), with the
pages served statically (no gateway, so nothing attaches to an engine): meters.html in a headless Edge or Chrome with
a fresh profile. For each case it gives the page a state's meters_log (showLog, as a state message would), prints the
box of each control and status of the row in CSS pixels (left, top, width, height), the font size and padding of the
buttons and the status texts, and saves a screenshot of the trend panel. Arguments: the repository root and the
folder for the screenshots.

    python meters_log_row_shots.py <repository root> <output folder>"""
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
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
sys.path.insert(0, str(ROOT / "frontend" / "checks"))
sys.path.insert(0, str(ROOT / "frontend"))
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession  # noqa: E402
from scm_client import programs  # noqa: E402

WEB = ROOT / "frontend" / "web"
IDS = ["mt-tr-span", "mt-tr-clear", "mt-log-rec", "mt-tr-csv", "mt-log-clear", "mt-log-h", "mt-log-info", "mt-log-err",
       "mt-tr-info", "mt-tr-list"]

# The boxes, fonts and paddings of the row's elements that exist, and the box of the trend tools.
MEASURE = """(function (ids) {
  const out = {};
  for (const id of ids) { const el = document.getElementById(id); if (!el) continue;
    const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    out[id] = {box: [r.left, r.top, r.width, r.height].map(v => Math.round(v * 10) / 10), font: s.fontSize,
               pad: s.padding, text: el.tagName === 'SELECT' || el.tagName === 'INPUT' ? el.value : el.textContent, tag: el.tagName.toLowerCase(),
               shown: !el.hidden && r.width > 0}; }
  const t = document.querySelector('.trend .trend-tools').getBoundingClientRect();
  out.tools = [t.left, t.top, t.width, t.height].map(v => Math.round(v * 10) / 10);
  return JSON.stringify(out); })"""

# The width each label would give a button of the row without a minimum width (CSS pixels).
NATURAL = """(function (labels) { const host = document.querySelector('.trend .trend-tools'), out = {};
  for (const t of labels) { const b = document.createElement('button'); b.type = 'button'; b.textContent = t;
    b.style.minWidth = '0'; host.appendChild(b); out[t] = Math.round(b.getBoundingClientRect().width * 10) / 10;
    b.remove(); }
  return JSON.stringify(out); })"""

CASES = [
    ("no_log", "a gateway without the log (meters_log missing)", "null"),
    ("not_saving", "the log at 10 h, not saving, nothing kept", "{seconds: 36000, recording: false, kept: 0}"),
    ("saving", "the log at 10 h, saving, 123 456 values, 2 traces, 4.2 MB",
     "{seconds: 36000, recording: true, kept: 123456, traces: 2, bytes: 4.2e6}"),
    ("error", "the log at 10 h, saving, with the gateway's reason it cannot write",
     "{seconds: 36000, recording: true, kept: 10, traces: 1, bytes: 1e4, "
     "error: 'the log could not be written to D:/data/meters_log (the disk may be full)'}"),
]


class Static(http.server.SimpleHTTPRequestHandler):
    """The pages' folder as the gateway serves it: /static/<file> is frontend/web/<file>."""

    def translate_path(self, path):
        return super().translate_path(path[len("/static"):] if path.startswith("/static/") else path)

    def log_message(self, *args):
        pass


class Server(http.server.ThreadingHTTPServer):
    """Quiet about the connections the browser drops when it leaves a page."""

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


def serve():
    handler = functools.partial(Static, directory=str(WEB))
    srv = Server(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


async def run(port, cdp_port, widths):
    base = f"http://127.0.0.1:{port}/static/meters.html"
    async with ClientSession() as http:
        targets = None
        for _ in range(100):
            try:
                targets = await (await http.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()
                break
            except Exception:
                await asyncio.sleep(0.2)
        tgt = next(t for t in targets if t.get("type") == "page")
        ws = await http.ws_connect(tgt["webSocketDebuggerUrl"], max_msg_size=0)
        cdp = prc.Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        await cdp.call("Page.enable")
        await cdp.call("Runtime.enable")
        for w in widths:
            await cdp.call("Emulation.setDeviceMetricsOverride", width=w, height=900, deviceScaleFactor=1,
                           mobile=False)
            await cdp.call("Page.navigate", url=base)
            await asyncio.sleep(2.0)
            nat = await cdp.js(f"{NATURAL}({json.dumps(['Start saving', 'Stop saving', 'Clear', 'Clear CSV'])})")
            print(f"{w} px: the buttons' widths without a minimum width {nat}")
            for name, what, log in CASES:
                await cdp.js(f"showLog({log}), true")
                await asyncio.sleep(0.2)
                m = json.loads(await cdp.js(f"{MEASURE}({json.dumps(IDS)})"))
                print(f"{w} px, {name}: {what}\n   trend tools box {m.pop('tools')}")
                for id_, e in m.items():
                    print(f"   {id_:13s} {e['tag']:6s} box {e['box']}, font {e['font']}, padding {e['pad']}, "
                          f"shown {e['shown']}, text {e['text'][:90]!r}")
                t = await cdp.js("JSON.stringify((r => [r.left, r.top, r.width, r.height])("
                                 "document.querySelector('.trend .trend-tools').getBoundingClientRect()))")
                x, y, cw, ch = json.loads(t)
                r = await cdp.call("Page.captureScreenshot", format="png",
                                   clip={"x": 0, "y": max(0, y - 30), "width": w, "height": ch + 90, "scale": 1})
                path = OUT / f"meters_log_row_{w}_{name}.png"
                path.write_bytes(base64.b64decode(r["data"]))
                print(f"   screenshot {path}")
                if name == "not_saving":  # the whole trend panel once per width, its plot's heading included
                    gap = await cdp.js("(() => { const t = document.querySelector('.trend .trend-tools')"
                                       ".getBoundingClientRect(), l = document.getElementById('mt-tr-list')"
                                       ".getBoundingClientRect(), b = [...document.querySelectorAll('.trend .trend-tools "
                                       "button')].map(e => e.getBoundingClientRect().bottom); return JSON.stringify("
                                       "{buttonsBottom: Math.max(...b), toolsBottom: t.bottom, listTop: l.top}); })()")
                    print(f"   the row's buttons, the tools' bottom and the trace list's top (px): {gap}")
                    sec = json.loads(await cdp.js("JSON.stringify((r => [r.left, r.top, r.width, r.height])("
                                                  "document.querySelector('section.trend').getBoundingClientRect()))"))
                    r = await cdp.call("Page.captureScreenshot", format="png",
                                       clip={"x": 0, "y": sec[1], "width": w, "height": sec[3], "scale": 1})
                    path = OUT / f"meters_trend_panel_{w}.png"
                    path.write_bytes(base64.b64decode(r["data"]))
                    print(f"   screenshot {path}")
                    # a reply of the trend in its plot's heading: the plot and the zoom buttons must not move
                    where = ("JSON.stringify({plot: document.getElementById('mt-tr-plot').getBoundingClientRect().top, "
                             "zoom: document.getElementById('mt-tr-plot-zoom').getBoundingClientRect().left, "
                             "info: (r => [r.left, r.top, r.width, r.height])(document.getElementById('mt-tr-info')"
                             ".getBoundingClientRect())})")
                    before = await cdp.js(where)
                    await cdp.js("trendSay('The plot has two axes, in dBFS and V; remove the traces of one first.'), true")
                    after = await cdp.js(where)
                    print(f"   a reply in the plot's heading: without {before}, with {after}")
                    r = await cdp.call("Page.captureScreenshot", format="png",
                                       clip={"x": 0, "y": sec[1], "width": w, "height": sec[3], "scale": 1})
                    path = OUT / f"meters_trend_panel_{w}_reply.png"
                    path.write_bytes(base64.b64decode(r["data"]))
                    print(f"   screenshot {path}")
                    await cdp.js("trendSay(''), true")
        print("page errors:", [e for e in cdp.errors if "WebSocket" not in e and "ERR_CONNECTION" not in e] or "none")
        task.cancel()
        await ws.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    srv = serve()
    port = srv.server_address[1]
    cdp_port = prc.free_port(9470)
    profile = Path(tempfile.mkdtemp(prefix="scm-meters-shot-"))
    browser = subprocess.Popen([str(prc.EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                                "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                                f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}", "about:blank"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run(port, cdp_port, [1920, 1280, 900, 700]))
    finally:
        browser.terminate()
        try:
            browser.wait(10)
        except subprocess.TimeoutExpired:
            browser.kill()
        prc.stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
        srv.shutdown()


if __name__ == "__main__":
    main()
