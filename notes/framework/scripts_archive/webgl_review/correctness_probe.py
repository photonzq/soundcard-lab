"""Probe of two correctness cases of notes/framework/webgl_drawing_review.md in a headless Edge with the graphics
processor allowed (its own ports, a fresh profile; the pages served statically from frontend/web, as
webgl_review_bench.py serves them):

  case 2, a retired tile's context loss: the main page's spectrogram under Automatic, then the display setting switched
  to WebGL ("webgl" in ScmDisplay.set, as the display dialog sets it); the renderer the spectrogram ends with, read after 10
  frames and 300 ms, then the setting switched back. The disposed tile's loseContext() fires webglcontextlost later,
  in a task of its own, and its listener calls sgGlLost, which selects 2D (app.js, sgGlLost; sgramgl.js, the area's
  listener);
  case 1, the colour index converted to int before the clamp (sgramgl.js, PICTURE_FS): every kept row a tone of 0 dBFS
  at bin 500 over a floor of -120 dBFS, the linear Top at its smallest step (10^-9 of the first step above full
  scale), so that the tone's index is 255 / (sqrt(2) 10^-9), about 1.8e11, beyond int, and the floor's about 1.8e5;
  then a screenshot, and the colours along a line across the middle of the picture, counted, against the palette's
  first and last entries; with the renderer WebGL reports (WEBGL_debug_renderer_info).

    python correctness_probe.py

Prints the two results as JSON.
"""
import asyncio
import base64
import io
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web
from PIL import Image

import webgl_review_bench as wrb  # its imports put frontend/checks and waterfall_webgl on the path

sdb, zr = wrb.sdb, wrb.zr

CASE2 = """(async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms)), frame = () => new Promise(r => requestAnimationFrame(() => r()));
  const now = () => ({setting: ScmDisplay.settings.gl, mode: sgGl.mode, failed: sgGl.failed, gl: !!sgramPlot.glArea});
  const out = {start: now()};
  ScmDisplay.set({gl: "webgl"});
  out.switched = now();
  for (let k = 0; k < 10; k++) await frame();
  await wait(300);
  out.later = now();
  ScmDisplay.set({gl: "auto"});
  for (let k = 0; k < 10; k++) await frame();
  await wait(300);
  out.back = now();
  return out;
})()"""

CASE1_SET = """(async () => {
  const frame = () => new Promise(r => requestAnimationFrame(() => r()));
  const sel = $("sg-top-lin");
  sel.value = sel.options[sel.options.length - 1].value;
  sel.dispatchEvent(new Event("change"));
  const tone = __mk(4, (j, i) => (i === 500 ? 0 : -120));
  for (let k = 0; k < sg.cap / 4 + 4; k++) sgAddRows(tone);
  requestDraw("spectrogram");
  for (let k = 0; k < 5; k++) await frame();
  const P = sgramPlot, R = P.inner(), c = P.canvas.getBoundingClientRect();
  const map = COLORMAPS[$("sg-cmap").value], rgb = e => e.map(v => Math.round(255 * v));
  const probe = document.createElement("canvas").getContext("webgl2");
  const info = probe.getExtension("WEBGL_debug_renderer_info");
  const renderer = info ? probe.getParameter(info.UNMASKED_RENDERER_WEBGL) : probe.getParameter(probe.RENDERER);
  return {renderer, top: sel.value, gl: !!P.glArea, mode: sgGl.mode, count: sg.count, cap: sg.cap,
          rect: [c.left + R.l, c.top + R.t, R.w, R.h], first: rgb(map[0]), last: rgb(map[255]),
          autoTop: sg.autoTop, aTop: sg.scale && sg.scale.aTop};
})()"""


async def run():
    zr.WEB = wrb.REPO / "frontend" / "web"
    port, cdp_port = zr.free_port(8891), zr.free_port(9351)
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
    out = {}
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
            await zr.open_page(cdp, base, "/", sdb.READY)
            await cdp.js(sdb.SETUP)
            await cdp.js(wrb.CONFIG)
            await cdp.js("__fill(), true")
            await cdp.frames(5)
            out["case2"] = await cdp.js(CASE2)
            # case 1 with the renderer Automatic chose again (case 2 ends with the setting back on Automatic)
            info = await cdp.js(CASE1_SET)
            shot = await cdp.call("Page.captureScreenshot", format="png")
            img = Image.open(io.BytesIO(base64.b64decode(shot["data"]))).convert("RGB")
            x0, y0, w, h = info["rect"]
            y = int(round(y0 + h / 2))
            line = [img.getpixel((x, y)) for x in range(int(round(x0)) + 1, int(round(x0 + w)) - 1)]
            counts = {}
            for px in line:
                counts[str(px)] = counts.get(str(px), 0) + 1
            info["line_y"] = y
            info["colours_along_the_line"] = dict(sorted(counts.items(), key=lambda kv: -kv[1]))
            info["odd_columns"] = [i for i, px in enumerate(line) if list(px) != info["last"]][:20]
            out["case1"] = info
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
    print(json.dumps(asyncio.run(run()), indent=1))


if __name__ == "__main__":
    main()
