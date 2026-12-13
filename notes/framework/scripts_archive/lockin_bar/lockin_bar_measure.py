"""The Lock-in page's strip chart heading bar, served statically (no gateway): at several window widths, how far its
items reach past the panel's right edge, and each item's width. Arguments: the folder of the pages (frontend/web), the
repository's frontend/checks folder, and an output folder for screenshots.

    python lockin_bar_measure.py <web folder> <checks folder> <output folder>"""
import asyncio
import functools
import http.server
import json
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

WEB = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(Path(sys.argv[2]).resolve()))
sys.path.insert(0, str(Path(sys.argv[2]).resolve().parent))
OUT = Path(sys.argv[3]).resolve()
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession  # noqa: E402
from scm_client import programs  # noqa: E402

WIDTHS = [int(w) for w in __import__("os").environ.get("BAR_WIDTHS", "1920,1600,1440,1366,1280,1100").split(",")]
EXTRA_CSS = __import__("os").environ.get("BAR_CSS", "")  # candidate rules injected before measuring (experiments)
NATURAL = """JSON.stringify((() => { const b = document.getElementById('li-strip-rec'); const keep = [b.textContent, b.style.minWidth];
  b.style.minWidth = '0'; const out = ['Start saving', 'Stop saving'].map(t => { b.textContent = t; return [t, b.getBoundingClientRect().width]; });
  b.textContent = keep[0]; b.style.minWidth = keep[1]; const s = document.getElementById('li-span');
  return {button: out, em: parseFloat(getComputedStyle(b).fontSize), span: s.getBoundingClientRect().width}; })())"""
MEASURE = """JSON.stringify((() => {
  const head = document.getElementById('li-strip-rec').closest('.plot-head');
  const panel = head.parentElement;
  const hr = head.getBoundingClientRect(), pr = panel.getBoundingClientRect();
  const kids = [...head.children].filter(e => e.getClientRects().length && getComputedStyle(e).position !== 'absolute'
                                              && !e.matches('[popover]'));
  const right = Math.max(...kids.map(e => e.getBoundingClientRect().right));
  return {height: Math.round(hr.height), head: Math.round(hr.width), panel: Math.round(pr.width), over: Math.round(right - hr.right),
          scroll: head.scrollWidth - head.clientWidth,
          items: kids.map(e => [e.id || e.tagName.toLowerCase() + (e.className ? '.' + e.className.split(' ')[0] : ''),
                                Math.round(e.getBoundingClientRect().width)])};
})())"""


class Static(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        return super().translate_path(path[len("/static"):] if path.startswith("/static/") else path)

    def log_message(self, *args):
        pass


async def run(port, cdp_port):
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
        for width in WIDTHS:
            await cdp.call("Emulation.setDeviceMetricsOverride", width=width, height=900, deviceScaleFactor=1,
                           mobile=False)
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/lockin.html")
            await asyncio.sleep(2.0)
            if EXTRA_CSS:
                await cdp.js("(function () { const s = document.createElement('style'); s.textContent = "
                             + json.dumps(EXTRA_CSS) + "; document.head.append(s); return true; })()")
                await asyncio.sleep(0.3)
            if width == WIDTHS[0]:
                print("natural:", await cdp.js(NATURAL))
            m = json.loads(await cdp.js(MEASURE))
            print(f"{width} px: bar {m['head']} x {m['height']} px in a panel of {m['panel']} px; items reach {m['over']:+d} px past "
                  f"the bar's right edge (scroll overflow {m['scroll']} px)")
            print("   " + ", ".join(f"{k} {w}" for k, w in m["items"]))
            await cdp.shot(OUT / f"lockin_bar_{width}.png")
        task.cancel()
        await ws.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    handler = functools.partial(Static, directory=str(WEB))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    cdp_port = prc.free_port(9460)
    profile = Path(tempfile.mkdtemp(prefix="scm-lockin-bar-"))
    browser = subprocess.Popen([str(prc.EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                                "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                                f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}", "about:blank"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run(srv.server_address[1], cdp_port))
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
