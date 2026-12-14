"""Screenshot of the Generator page's Preview settings with the output tickboxes (framework_plan.md, Section 68.3), the
pages served statically (no gateway, so nothing attaches to an engine): the box opened, the tickboxes built for six
outputs, and the two rows' and the form's right edges printed, which must stay inside the form. Arguments: the
repository root and the output folder.

    python generator_ticks_shot.py <repository root> <output folder>"""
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

ROOT = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
sys.path.insert(0, str(ROOT / "frontend" / "checks"))
sys.path.insert(0, str(ROOT / "frontend"))
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession  # noqa: E402
from scm_client import programs  # noqa: E402

WEB = ROOT / "frontend" / "web"
SETUP = """(function () { document.getElementById('pv-box').open = true; showPreviewChannels({output: {channels: 6}});
  document.getElementById('pv-box').scrollIntoView(); return true; })()"""
MEASURE = """JSON.stringify((() => { const f = document.querySelector('.pv-form').getBoundingClientRect();
  return ['pvt-lab', 'pvt-chs', 'pvf-lab', 'pvf-chs'].map(id => { const r = document.getElementById(id)
    .getBoundingClientRect(); return [id, Math.round(r.left), Math.round(r.right), Math.round(r.height)]; })
    .concat([['form', Math.round(f.left), Math.round(f.right)]]); })())"""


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
        for width in (1600, 1280):
            await cdp.call("Emulation.setDeviceMetricsOverride", width=width, height=1000, deviceScaleFactor=1,
                           mobile=False)
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/generator.html")
            await asyncio.sleep(2.0)
            await cdp.js(SETUP)
            await asyncio.sleep(0.4)
            print(f"{width} px:", json.loads(await cdp.js(MEASURE)))
            await cdp.shot(OUT / f"generator_ticks_{width}.png")
        task.cancel()
        await ws.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Static, directory=str(WEB)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    cdp_port = prc.free_port(9470)
    profile = Path(tempfile.mkdtemp(prefix="scm-gen-ticks-"))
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
