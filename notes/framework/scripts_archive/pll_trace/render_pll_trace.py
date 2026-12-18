"""A look at the Lock-in page's PLL lines and Show tickboxes (plan Section 92), without an engine or a gateway: the pages
served by zoom_render_check's stand-in, a headless Edge with a fresh temporary profile on free ports, driven over the
DevTools protocol. The script gives the page a snapshot with demodulator 1 and PLL 1 on and 40 s of synthetic frames at
100 Sa/s (24 channels: X of demodulator 1 near 4e-5 FS; PLL 1 at 12 kHz plus a slow wander of a few mHz, as two 32-bit
parts, locked, a phase error near 2 mrad), then saves: pll_plots_panel.png (the Plots panel with the Show row),
pll_strip_freq.png (Strip chart shows PLL frequency), pll_strip_err.png (PLL phase error), in the folder given.
Uncaught exceptions are printed. Edge is stopped by its profile.

    python render_pll_trace.py <repository root> [<output folder>]
"""
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web

root = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2] if len(sys.argv) > 2 else ".").resolve()
sys.path.insert(0, str(root / "frontend"))
sys.path.insert(0, str(root / "frontend" / "checks"))
import zoom_render_check as zr  # noqa: E402
from page_render_check import stop_edge  # noqa: E402

FEED = """(() => {
  const ch = 24, n = 4000, buf = new ArrayBuffer(32 + 4 * ch * n), dv = new DataView(buf);
  dv.setUint32(0, 4, true); dv.setUint32(4, ch, true); dv.setUint32(8, n, true);
  dv.setFloat64(16, 0, true); dv.setFloat64(24, 0.01, true);
  const d = new Float32Array(buf, 32, ch * n).fill(NaN);
  for (let k = 0; k < n; k++) {
    const t = k / 100, f = 12000.0001234 + 0.003 * Math.sin(2 * Math.PI * t / 25) + 0.0004 * Math.sin(2 * Math.PI * t / 1.3);
    const hi = Math.fround(f);
    d[k] = 4e-5 + 1e-6 * Math.sin(t); d[n + k] = 1e-6 * Math.cos(t);
    d[16 * n + k] = hi; d[17 * n + k] = Math.fround(f - hi); d[18 * n + k] = 1;
    d[19 * n + k] = 0.002 + 0.0003 * Math.sin(2 * Math.PI * t / 7);
  }
  snap = Object.assign({}, snap || {}, {demods: Array.from({length: 8}, (_, j) => Object.assign({}, (snap && snap.demods && snap.demods[j]) || {}, {enabled: j === 0})),
                                        plls: [{enabled: true, channel: 1, freq_hz: 12000.0001, locked: true}, {enabled: false}]});
  histClear(); addFrames(buf);
  return chart.n;
})()"""


async def main():
    port, cdp_port = zr.free_port(8799), zr.free_port(9259)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1600,1000", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        async with ClientSession() as session:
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
            for method in ("Runtime.enable", "Log.enable", "Page.enable"):
                await cdp.call(method)
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1,
                           mobile=False)
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/lockin")
            await asyncio.sleep(2.5)
            print("frames held:", await cdp.js(FEED))
            await cdp.js("document.getElementById('li-quantity').value = 'pllf'; requestDraw()")
            await cdp.frames(4)
            await cdp.shot(out / "pll_strip_freq.png", "#li-strip")
            await cdp.js("document.getElementById('li-quantity').value = 'pllerr'; stripAuto = null; requestDraw()")
            await cdp.frames(4)
            await cdp.shot(out / "pll_strip_err.png", "#li-strip")
            box = await cdp.js("(() => { const q = document.getElementById('li-quantity'); "
                               "const p = q.closest('.panel'); p.scrollIntoView(); return !!p; })()")
            await cdp.frames(2)
            if box:
                await cdp.shot(out / "pll_plots_panel.png", "#li-quantity")  # placeholder, replaced below
                await cdp.js("document.getElementById('li-quantity').closest('.panel').id = 'li-plots-panel'")
                await cdp.shot(out / "pll_plots_panel.png", "#li-plots-panel")
            print("uncaught exceptions:", cdp.exceptions or "none")
            task.cancel()
            await ws.close()
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
        await runner.cleanup()


asyncio.run(main())
