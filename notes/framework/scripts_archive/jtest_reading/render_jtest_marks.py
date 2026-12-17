"""A look at the J-test's marks on the main page's spectrum (interfaces.md, Section 18.1), without an engine or a
gateway: the pages served by zoom_render_check's stand-in, a headless Edge with a fresh temporary profile on free
ports, driven over the DevTools protocol. The script hands the page a synthetic spectrum (65 536 points at 48 kHz, a
floor at -150 dBFS per bin, the tone at 12 kHz at -3.01 dBFS and every odd line k f_s / 192 at its level by Eq. (187)
for the pattern's word length) and the J-test reading the gateway would give (the 16 lines, each above the floor when
its level is), then saves the spectrum panel: jtest_marks_16.png (16 bit: the lines stand clear, the marks filled) and
jtest_marks_24.png (24 bit: the lines beside the tone below the floor, their marks open), in the folder given.
Uncaught exceptions are printed. Edge is stopped by its profile.

    python render_jtest_marks.py <repository root> [<output folder>]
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

SHOW = """((bits) => {
  const fs = 48000, n = 65536, points = n / 2 + 1, dx = fs / n, floor = -150;
  const data = new Float32Array(points);
  for (let i = 0; i < points; i++) data[i] = floor + 2 * Math.sin(i * 12.9898) * Math.sin(i * 78.233);
  const tone = 20 * Math.log10(Math.SQRT2 / 2);
  const line = k => 20 * Math.log10(4 * Math.pow(2, -bits) / (192 * Math.sin(Math.PI * k / 192))) - tone;
  const put = (f, db) => { const b = Math.round(f / dx); for (let j = -2; j <= 2; j++) data[b + j] = Math.max(data[b + j], db - 6 * j * j); };
  for (let k = 1; k < 96; k += 2) put(k * fs / 192, tone + line(k));
  put(fs / 4, tone);
  specFrame = {kind: KIND_SPECTRUM, x0: 0, dx, points, channels: 1, flags: 0, data};
  const ks = [1, 3, 35, 37, 39, 41, 43, 45, 47, 49, 51, 53, 55, 57, 59, 61];
  jtestMarks = [{bits, tone_dbfs: tone, tone_hz: fs / 4, lines: ks.map(k => ({k, freq_hz: k * fs / 192,
      expected_dbc: line(k), above: tone + line(k) > floor + 10}))}];
  requestDraw("spectrum");
  return jtestMarks[0].lines.filter(l => l.above).length;
})"""


async def main():
    port, cdp_port = zr.free_port(8797), zr.free_port(9257)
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
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/")
            await asyncio.sleep(2.0)
            for bits in (16, 24):
                print(f"{bits} bit: lines above the floor", await cdp.js(f"{SHOW}({bits})"))
                await cdp.frames(4)
                await cdp.shot(out / f"jtest_marks_{bits}.png", "#spectrum-panel")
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
