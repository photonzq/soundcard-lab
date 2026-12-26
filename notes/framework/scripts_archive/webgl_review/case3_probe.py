"""Probe of correctness case 3 of notes/framework/webgl_drawing_review.md in a headless Edge with the graphics processor
allowed (its own ports, a fresh profile; the main page served statically from frontend/web, as the spectrogram's render
check serves it, and fed its steady rows): WebGL's textures made too small (the area's fits() false) and the key
cleared, then one drawSpectrogram() called at once, with every drawImage of a 2D context and every call of
drawSpectrogram logged, and the colours of the plot area's context counted over the picture, inset by 3 CSS px, right
after the draw and before any frame. Tells which draw paints the picture into the new context.

    python case3_probe.py [--in-check OUT]

Prints the result as JSON. With --in-check, the spectrogram's render check runs whole on the graphics processor, its
screenshots into OUT, with this probe in place of its case-3 draw (FALLBACK), so that the draw comes after the check's
earlier steps; its line for case 3 then prints this probe's result.
"""
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "frontend" / "checks"))
import sgram_gl_render_check as sgc  # noqa: E402  (its page, rows and helpers)

zr = sgc.zr

PROBE = """(() => {
  const P = sgramPlot, log = [], proto = CanvasRenderingContext2D.prototype, di = proto.drawImage;
  const where = () => new Error().stack.split("\\n").slice(2, 6).map(s => s.trim()).join(" < ");
  proto.drawImage = function (...a) {
    log.push({what: "drawImage", own: this === P.own, ctx: this === P.ctx, w: this.canvas.width, h: this.canvas.height,
              src: [a[0].width, a[0].height], at: where()});
    return di.apply(this, a);
  };
  const ds = window.drawSpectrogram;
  let calls = 0;
  window.drawSpectrogram = function () { calls++; log.push({what: "drawSpectrogram", at: where()}); return ds(); };
  const before = {gl: !!P.glArea, ctxIsOwn: P.ctx === P.own, mode: sgGl.mode};
  P.glArea.fits = () => false;
  sg.key = "";
  try { ds(); } finally { proto.drawImage = di; window.drawSpectrogram = ds; }
  const R = P.inner(), g = P.ctx, m = g.getTransform();
  const x0 = Math.ceil(m.a * (R.l + 3) + m.e), y0 = Math.ceil(m.d * (R.t + 3) + m.f);
  const x1 = Math.floor(m.a * (R.l + R.w - 3) + m.e), y1 = Math.floor(m.d * (R.t + R.h - 3) + m.f);
  const d = g.getImageData(x0, y0, x1 - x0, y1 - y0).data, seen = new Set();
  for (let i = 0; i < d.length; i += 4) seen.add((d[i] << 16) | (d[i + 1] << 8) | d[i + 2]);
  return {gl: !!P.glArea, mode: sgGl.mode, colours: seen.size, before,
          after: {ctxIsOwn: P.ctx === P.own, tiles: !!P.tiles}, calls, box: [x0, y0, x1 - x0, y1 - y0], log};
})()"""


async def run():
    port, cdp_port = zr.free_port(8893), zr.free_port(9353)
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    base = f"http://127.0.0.1:{port}"
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1400,900", "about:blank"],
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
            for method in ("Runtime.enable", "Page.enable"):
                await cdp.call(method)
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1,
                           mobile=False)
            await zr.open_page(cdp, base, "/", sgc.READY)
            await cdp.js(sgc.SETUP)
            await sgc.set_gl(cdp, "auto")
            await sgc.fill_steady(cdp)
            out = await cdp.js(PROBE)
            out["exceptions"] = cdp.exceptions[:3]
            task.cancel()
            await ws.close()
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        shutil.rmtree(profile, ignore_errors=True)
        await runner.cleanup()
    return out


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--in-check":
        sgc.FALLBACK = PROBE
        out = Path(sys.argv[2])
        out.mkdir(parents=True, exist_ok=True)
        asyncio.run(sgc.one_run(True, out))
        return
    print(json.dumps(asyncio.run(run()), indent=1))


if __name__ == "__main__":
    main()
