"""A look at the linear Level axis (plan Section 96) without an engine or a gateway: the main page served by
zoom_render_check's stand-in, a headless Edge with a fresh temporary profile on free ports, driven over the DevTools
protocol. The script gives the spectrum a synthetic frame (two channels: a tone at -6 dBFS with sidebands at -32 dBFS
100 Hz away and a floor near -140 dBFS; and the signed real part of their cross-spectrum, negative at the tone) and the
spectrogram 120 rows of a tone sweeping slowly with the same floor, puts both Level axes on Linear, the pointer on the
spectrum, and saves the plots' column (linear_plots.png), the Spectrum panel (linear_spectrum_panel.png) and the
Spectrogram panel (linear_spectrogram_panel.png) in the folder given; then the dB axes again (db_plots.png).
Edge is stopped by its profile.

    python render_linear_axis.py <repository root> [<output folder>]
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

FILL = """(() => {
  const n = 4097, df = 48000 / 8192, ch = 3, data = new Float32Array(ch * n);
  const tone = (f0, L, f) => L - 40 * Math.min(1, Math.abs(f - f0) / df / 3) ** 2 * 3;  // a narrow peak in dB
  for (let i = 0; i < n; i++) {
    const f = i * df;
    let p = Math.pow(10, (-140 + 3 * Math.sin(i * 1.7)) / 10);
    for (const [f0, L] of [[1000, -6], [900, -32], [1100, -32]])
      if (Math.abs(f - f0) < 4 * df) p += Math.pow(10, tone(f0, L, f) / 10);
    data[i] = 10 * Math.log10(p);
    data[n + i] = 10 * Math.log10(p * 0.5);
    // the signed real part of the pair's cross-spectrum: the tone in opposite phase, the sidebands in phase
    const near = f0 => Math.abs(f - f0) < 4 * df;
    data[2 * n + i] = near(1000) ? -Math.pow(10, tone(1000, -9, f) / 10) :
        near(900) || near(1100) ? Math.pow(10, tone(near(900) ? 900 : 1100, -35, f) / 10) : 1e-15 * Math.sin(i);
  }
  const f = {kind: KIND_SPECTRUM, channels: ch, points: n, data, x0: 0, dx: df, flags: FLAG_CROSS | FLAG_CROSS_LINEAR};
  splitSignedCross(f);
  specFrame = f;
  // the spectrogram: 120 rows, a tone moving from 2 to 3 kHz over a floor
  const bins = 1025, dx = 48000 / 2048;
  sgReset(bins, dx, 0.05, 0);
  for (let r = 0; r < 120; r++) {
    const row = new Float32Array(bins), f0 = 2000 + 1000 * r / 120;
    for (let i = 0; i < bins; i++) row[i] = -130 + 3 * Math.sin(i * 0.7 + r) + (Math.abs(i * dx - f0) < 2 * dx ? 120 : 0);
    sg.rows.set(row, sg.head * bins);
    sg.flags[sg.head] = 0;
    sg.head = (sg.head + 1) % sg.cap; sg.count = Math.min(sg.count + 1, sg.cap); sg.total++;
  }
  sg.key = "";
  for (const id of ["fold-spectrum", "fold-spectrogram"]) document.getElementById(id).open = true;
  return specFrame.crossLin.length;
})()"""

SET = """((lin) => {
  for (const id of ["spec-laxis", "sg-laxis"]) setField(document.getElementById(id), lin ? "lin" : "db");
  const P = specPlot;
  hover = {plot: 'spectrum', x: P.m.l + P.pw * 0.5, y: P.m.t + P.ph * 0.4};
  requestDraw();
  return [document.getElementById('spec-laxis').value, specMap ? specMap.top : null];
})"""


async def main():
    port, cdp_port = zr.free_port(8813), zr.free_port(9273)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1400,1000", "about:blank"],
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
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=1000, deviceScaleFactor=1,
                           mobile=False)
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/")
            await asyncio.sleep(2.5)
            print("frame filled:", await cdp.js(FILL))
            print("linear:", await cdp.js(SET + "(true)"))
            await cdp.frames(4)
            await cdp.js("requestDraw()")
            await cdp.frames(4)
            print("readout:", await cdp.js("document.getElementById('spec-cursor').textContent"))
            print("spectrum top, bottom:", await cdp.js("[specMap.top, specMap.bottom]"),
                  "spectrogram top:", await cdp.js("sgScale().aTop"))
            await cdp.shot(out / "linear_plots.png", ".plots")
            await cdp.shot(out / "linear_spectrum_panel.png", "#fold-spectrum")
            await cdp.shot(out / "linear_spectrogram_panel.png", "#fold-spectrogram")
            print("dB:", await cdp.js(SET + "(false)"))
            await cdp.frames(4)
            await cdp.js("requestDraw()")
            await cdp.frames(4)
            await cdp.shot(out / "db_plots.png", ".plots")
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
