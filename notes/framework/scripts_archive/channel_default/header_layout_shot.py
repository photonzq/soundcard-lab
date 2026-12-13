"""Screenshots of the shared header after the acquisition summary moved to row 1 (framework_plan.md, Section 68), with
the pages served statically (no gateway, so nothing attaches to an engine): the main page and the Generator page in a
headless Edge or Chrome with a fresh profile, at 1600 and 1100 px wide, the summary set to a long text, the Clear
shown and hidden. Prints the positions of the Display button, the output indicator and Stop output in each case, which
must not move when the summary's text or the Clear changes. Arguments: the repository root and the folder for the
screenshots.

    python header_layout_shot.py <repository root> <output folder>"""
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
PAGES = [("index", "/index.html"), ("generator", "/generator.html")]
TEXTS = ["192 kHz · exclusive · Gaps 0 · Underruns 0", "176.4 kHz · exclusive · Gaps 12345 · Underruns 678",
         "No input"]
POS = """JSON.stringify(['hdr-health', 'hdr-health-clear', 'hdr-display-open', 'hdr-output'].map(id => {
  const r = document.getElementById(id)?.getBoundingClientRect(); return r ? [id, Math.round(r.left), Math.round(r.top),
  Math.round(r.width)] : [id, null]; }).concat([[ 'stop', Math.round(document.querySelector('.stop-engine')
  .getBoundingClientRect().left), Math.round(document.querySelector('.header-line').getBoundingClientRect().top) ]]))"""


class Static(http.server.SimpleHTTPRequestHandler):
    """The pages' folder as the gateway serves it: /static/<file> is frontend/web/<file>; /theme.css (the gateway's
    accent colours) is missing, so the pages keep their fallback colours."""

    def translate_path(self, path):
        return super().translate_path(path[len("/static"):] if path.startswith("/static/") else path)

    def log_message(self, *args):
        pass


def serve():
    handler = functools.partial(Static, directory=str(WEB))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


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
        for width in (1600, 1100):
            await cdp.call("Emulation.setDeviceMetricsOverride", width=width, height=700, deviceScaleFactor=1,
                           mobile=False)
            for name, path in PAGES:
                await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}{path}")
                await asyncio.sleep(2.0)
                rows = []
                for i, text in enumerate(TEXTS):
                    for clear in (False, True):
                        await cdp.js(f"(function () {{ const h = document.getElementById('hdr-health'); "
                                     f"h.textContent = {json.dumps(text)}; h.title = h.textContent; "
                                     f"document.getElementById('hdr-health-clear').classList.toggle('slot-hidden', "
                                     f"{'false' if clear else 'true'}); return true; }})()")
                        await asyncio.sleep(0.2)
                        pos = json.loads(await cdp.js(POS))
                        rows.append((text, clear, pos))
                        if i == 0:
                            await cdp.shot(OUT / f"header_{name}_{width}_{'clear' if clear else 'plain'}.png")
                fixed = {json.dumps([p for p in pos if p[0] in ("hdr-display-open", "hdr-output", "stop")])
                         for _, _, pos in rows}
                print(f"{name} at {width} px: the Display button, the output indicator, Stop output and row 2 "
                      f"{'stay in place' if len(fixed) == 1 else 'MOVE'} over {len(rows)} summaries")
                for text, clear, pos in rows[:2]:
                    print(f"   {text!r} clear={clear}: {pos}")
        task.cancel()
        await ws.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    srv = serve()
    port = srv.server_address[1]
    cdp_port = prc.free_port(9450)
    profile = Path(tempfile.mkdtemp(prefix="scm-header-shot-"))
    browser = subprocess.Popen([str(prc.EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                                "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                                f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}", "about:blank"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run(port, cdp_port))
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
