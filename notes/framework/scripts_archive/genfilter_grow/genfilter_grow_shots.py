"""Screenshots of the Generator page's filter editor after the user's choice that its block list takes the height its
blocks need and that its status lines keep no room (frontend/web/genfilter.js, generator.css; interfaces.md, Section
25.5). The page is served by generator_render_check.py's stand-in gateway (synthetic messages, no engine, nothing
played) to a headless Microsoft Edge with a fresh temporary profile. Source 3's editor is opened and given six more
blocks; the script prints the dialog's and the block list's heights, whether the block list scrolls on its own, and the
heights of the empty status lines, then saves the editor at the top and scrolled to its end.

Usage: python genfilter_grow_shots.py <repository root> <out dir> [--width 1600] [--height 1000]
"""
import argparse
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("repo")
ap.add_argument("out")
ap.add_argument("--width", type=int, default=1600)
ap.add_argument("--height", type=int, default=1000)
ARGS = ap.parse_args()
REPO = Path(ARGS.repo)
sys.path.insert(0, str(REPO / "frontend"))
sys.path.insert(0, str(REPO / "frontend" / "checks"))
import generator_render_check as grc  # noqa: E402
from aiohttp import ClientSession, web  # noqa: E402
from page_render_check import EDGE, Cdp, free_port  # noqa: E402
from scm_client import programs  # noqa: E402

OUT = Path(ARGS.out)
ADD = """(function (kinds) { const sel = document.getElementById('gf-kind');
  for (const k of kinds) { sel.value = k; document.getElementById('gf-add').click(); } return kinds.length; })"""
MEASURE = """(function () {
  const d = document.getElementById('gf-dialog'), b = document.getElementById('gf-blocks');
  const h = id => { const e = document.getElementById(id); return e ? [e.textContent.length, e.getBoundingClientRect().height] : null; };
  const cs = getComputedStyle(d), bt = d.querySelector('.dialog-buttons');
  return {dialog: [d.getBoundingClientRect().height, d.scrollHeight, d.clientHeight],
          padding: [cs.paddingTop, cs.paddingBottom, cs.fontSize],
          buttons: [bt.getBoundingClientRect().bottom, d.getBoundingClientRect().bottom,
                    getComputedStyle(bt).paddingBottom],
          blocks: [b.getBoundingClientRect().height, b.scrollHeight, b.clientHeight, getComputedStyle(b).overflowY],
          rows: b.querySelectorAll('.gf-block').length,
          lines: {applied: h('gf-applied'), design: h('gf-design'), problems: h('gf-problems'), pz: h('gf-pz-list'),
                  note: h('gf-note'), msg: h('gf-msg')}};
})()"""


async def run(port, cdp_port):
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await http.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()
                target = next(t for t in targets if t.get("type") == "page")
                break
            except (OSError, StopIteration, ValueError):
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        ws = await http.ws_connect(target["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
        cdp = Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        for domain in ("Runtime", "Log", "Page"):
            await cdp.call(f"{domain}.enable")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=ARGS.width, height=ARGS.height,
                       deviceScaleFactor=1, mobile=False)
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/generator")
        await asyncio.sleep(2.0)
        # source 3's filter editor, as its filter box on the diagram opens it (generator.js: GenFilter.open)
        await cdp.js("GenFilter.open('source2', 'Source 3', document.getElementById('diagram')); true")
        await asyncio.sleep(0.5)
        print("  before adding:", await cdp.js(MEASURE))
        await cdp.js(f"{ADD}(['peaking', 'notch', 'lowpass', 'lowshelf', 'highshelf', 'peaking'])")
        await asyncio.sleep(1.5)
        print("  after six more:", await cdp.js(MEASURE))
        await cdp.shot(OUT / "genfilter_grow_1_top.png")
        await cdp.js("document.getElementById('gf-dialog').scrollTop = 1e6; true")
        await asyncio.sleep(0.5)
        await cdp.shot(OUT / "genfilter_grow_2_end.png")
        print("  errors:", cdp.errors or "none")
        task.cancel()
        await ws.close()


async def serve_and_run(port, cdp_port):
    runner = web.AppRunner(grc.make_app([]))
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", port)
    await site.start()
    try:
        await run(port, cdp_port)
    finally:
        await runner.cleanup()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    port, cdp_port = free_port(8771), free_port(9337)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             f"--window-size={ARGS.width},{ARGS.height}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(serve_and_run(port, cdp_port))
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
