"""Screenshots of the FRA page's Impulse response plot after its time axis was labelled at both ends, "← earlier" at
the left and "later →" at the right, with "Time (ms)" in the middle, or beside "later →" where the middle has no room
(frontend/web/fra.js, drawImpulse). The page and the synthetic impulse with its harmonic markers are those of
fra_ir_markers_shot.py, whose INJECT this script reuses; the page is drawn at two window widths, 1600 px and a narrow
720 px. Prints the texts the plot drew at each width and saves the panel as fra_ir_earlier_later_<width>.png. Then
opens the plot's information tip (fra-ir-help), with the paragraph on how H1 to H5 are found and used, freed of its
height limit so that the whole of it shows, and saves it as fra_ir_help_tip.png.

Usage: python fra_ir_earlier_later_shot.py <repository root> <out dir>
"""
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fra_ir_markers_shot as base  # noqa: E402  (reads the same two arguments)

zr = base.zr
OUT = base.OUT
WIDTHS = (1600, 720)
# the tip opened as info_tips_shots.py opens one, placed at the top left and freed of its height limit
TIP = """(() => { const p = document.getElementById('fra-ir-help');
  p.showPopover(); p.style.position = 'fixed'; p.style.left = '8px'; p.style.top = '8px'; p.style.margin = '0';
  p.style.maxHeight = 'none';
  const r = p.getBoundingClientRect();
  return JSON.stringify({w: r.width, h: r.height, maths: p.querySelectorAll('math').length}); })()"""


async def browse(port, cdp_port):
    async with base.ClientSession() as session:
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await session.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()
                page = next(t for t in targets if t.get("type") == "page")
                break
            except (OSError, StopIteration, ValueError):
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        ws = await session.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
        cdp = zr.Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        for domain in ("Runtime", "Log", "Page"):
            await cdp.call(f"{domain}.enable")
        for width in WIDTHS:
            await cdp.call("Emulation.setDeviceMetricsOverride", width=width, height=1100, deviceScaleFactor=1,
                           mobile=False)
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/fra")
            await asyncio.sleep(0.5)
            t0 = time.monotonic()
            while not await cdp.js("typeof drawImpulse === 'function' && typeof showResult === 'function'"):
                if time.monotonic() - t0 > 20:
                    raise TimeoutError("the FRA page did not load")
                await asyncio.sleep(0.2)
            print(f"width {width}: samples", await cdp.js(base.INJECT))
            await asyncio.sleep(1.0)
            texts = await cdp.js("""(() => { const c = impulsePlot.ctx, got = [], f = c.fillText;
                c.fillText = function (t, x, y) { got.push(String(t)); return f.apply(this, arguments); };
                drawImpulse(); c.fillText = f; return JSON.stringify(got) + ' pw=' + impulsePlot.pw; })()""")
            print("  texts drawn:", texts)
            await cdp.shot(OUT / f"fra_ir_earlier_later_{width}.png", "#fra-impulse-panel")
        # the Impulse response tip, opened as its icon opens it, without its height limit so that all of it shows
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=4000, deviceScaleFactor=1, mobile=False)
        box = await cdp.js(TIP)
        print("  tip:", box)
        await asyncio.sleep(0.5)
        await cdp.shot(OUT / "fra_ir_help_tip.png", "#fra-ir-help")
        print("  exceptions:", cdp.exceptions or "none")
        task.cancel()
        await ws.close()


async def run(port, cdp_port):
    runner = base.web.AppRunner(zr.pages_app())
    await runner.setup()
    await base.web.TCPSite(runner, "127.0.0.1", port).start()
    try:
        await browse(port, cdp_port)
    finally:
        await runner.cleanup()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    port, cdp_port = zr.free_port(8793), zr.free_port(9249)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(base.programs.browser()), *base.programs.BROWSER_FLAGS, "--headless=new",
                             "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                             "--mute-audio", f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1600,1100", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run(port, cdp_port))
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
