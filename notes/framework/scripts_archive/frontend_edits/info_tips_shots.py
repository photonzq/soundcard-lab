"""Screenshots of chosen information tips (interfaces.md, Section 9.3) with the pages served statically from a folder
(no gateway, so nothing attaches to an engine), in a headless Edge or Chrome with a fresh profile: each page opened at
1440 x 900, each tip shown with showPopover() as its icon shows it, its size and whether it scrolls printed, and the
bubble saved as a PNG. Arguments: the repository root (for the check helpers), the folder whose frontend/web is served,
the output folder, and the tips as page.html#id.

    python info_tips_shots.py <repository root> <served root> <output folder> index.html#cross-help [...]"""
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
SERVED = Path(sys.argv[2]).resolve() / "frontend" / "web"
OUT = Path(sys.argv[3]).resolve()
TIPS = [t.split("#", 1) for t in sys.argv[4:]]
sys.path.insert(0, str(ROOT / "frontend" / "checks"))
sys.path.insert(0, str(ROOT / "frontend"))
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession  # noqa: E402
from scm_client import programs  # noqa: E402


class Static(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        return super().translate_path(path[len("/static"):] if path.startswith("/static/") else path)

    def log_message(self, *args):
        pass


class Server(http.server.ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


SHOW = """(function (id) { const p = document.getElementById(id); if (!p) return 'null';
  document.querySelectorAll('.info-pop:popover-open').forEach(q => q.hidePopover());
  const i = document.getElementById(id + '-i'); if (i) { i.hidden = false; i.scrollIntoView({block: 'center'}); }
  p.showPopover(); if (i) { const r = i.getBoundingClientRect(); p.style.position = 'fixed';
    p.style.left = Math.max(8, Math.min(r.left, innerWidth - p.offsetWidth - 8)) + 'px';
    p.style.top = Math.min(r.bottom + 4, innerHeight - p.offsetHeight - 8) + 'px'; p.style.margin = '0'; }
  const r = p.getBoundingClientRect();
  return JSON.stringify({x: r.left, y: r.top, w: r.width, h: r.height, scrolls: p.scrollHeight > p.clientHeight + 1,
    maths: p.querySelectorAll('math').length, cls: p.className}); })"""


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
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=1, mobile=False)
        shown = None
        for page, pid in TIPS:
            if page != shown:
                await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/static/{page}")
                await asyncio.sleep(2.0)
                shown = page
            r = await cdp.js(f"{SHOW}({json.dumps(pid)})")
            if r == "null":
                print(f"{page}#{pid}: not found")
                continue
            m = json.loads(r)
            await asyncio.sleep(0.3)
            shot = await cdp.call("Page.captureScreenshot", format="png", clip={
                "x": max(0, m["x"] - 4), "y": max(0, m["y"] - 4), "width": m["w"] + 8, "height": m["h"] + 8, "scale": 1})
            path = OUT / f"tip_{page.replace('.html', '')}_{pid}.png"
            path.write_bytes(base64.b64decode(shot["data"]))
            print(f"{page}#{pid}: {m['w']:.0f} x {m['h']:.0f} px, scrolls {m['scrolls']}, {m['maths']} equations, "
                  f"class {m['cls']!r} -> {path.name}")
        print("page errors:", [e for e in cdp.errors if "WebSocket" not in e and "ERR_CONNECTION" not in e] or "none")
        task.cancel()
        await ws.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    srv = Server(("127.0.0.1", 0), functools.partial(Static, directory=str(SERVED)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    cdp_port = prc.free_port(9480)
    profile = Path(tempfile.mkdtemp(prefix="scm-tips-shot-"))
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
