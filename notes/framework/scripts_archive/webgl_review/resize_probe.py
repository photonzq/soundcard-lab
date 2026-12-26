"""Probe for webgl_review_bench.py's third part (a change of the time axis alone): whether the spectrogram canvas's
inline height, or the scope's panel minimized, changes the plot's height, the picture's rectangle (P.inner()) and the
keys that sgPrepare compares (sg.key, sg.glColKey), with app.js as HEAD holds it (before) and as the working tree holds it
(after). Headless Edge with the graphics processor allowed, its own ports and a fresh profile; the pages served
statically from copies of frontend/web, as webgl_review_bench.py does.

    python resize_probe.py [--disable-gpu]

Prints, for each copy, the plot's state at the start, after each change with resize(), after the draw, two frames
later and with the panel restored.
"""
import argparse
import asyncio
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web

import webgl_review_bench as wrb  # make_webs, CONFIG; its imports put frontend/checks and waterfall_webgl on the path

sdb, zr = wrb.sdb, wrb.zr

PROBE = """(async () => {
  const P = sgramPlot, frame = () => new Promise(r => requestAnimationFrame(() => r()));
  const snap = () => { const R = P.inner();
    return {h: P.h, ph: P.ph, R: [R.l, R.t, R.w, R.h].map(v => +v.toFixed(2)), F: sg.F,
            key: sg.key.split(",").slice(0, 2).join(","), col: sg.glColKey.split(",").slice(0, 2).join(",")}; };
  const out = {start: snap()};
  // the inline height of the canvas, which the panel's flex layout overrides (canvas { flex: 1 } in style.css)
  const h0 = P.canvas.getBoundingClientRect().height;
  P.canvas.style.height = (h0 + 24) + "px";
  P.resize();
  out.inline_height = snap();
  P.canvas.style.height = "";
  P.resize();
  // the scope's panel minimized (.panel.minimized { flex: none } in index.css): the spectrogram takes the height freed
  $("scope-panel").classList.add("minimized");
  P.resize();
  out.scope_minimized = snap();
  drawSpectrogram();
  out.drawn = snap();
  await frame(); await frame();
  out.later = snap();
  $("scope-panel").classList.remove("minimized");
  P.resize();
  drawSpectrogram();
  out.restored = snap();
  return out;
})()"""


async def probe(web_dir, gpu):
    zr.WEB = web_dir
    port, cdp_port = zr.free_port(8871), zr.free_port(9331)
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    base = f"http://127.0.0.1:{port}"
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new",
                             *([] if gpu else ["--disable-gpu"]), "--no-first-run", "--no-default-browser-check",
                             "--disable-extensions", "--mute-audio", f"--remote-debugging-port={cdp_port}",
                             f"--user-data-dir={profile}", "--window-size=1400,900", "about:blank"],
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
            await zr.open_page(cdp, base, "/", sdb.READY)
            await cdp.js(sdb.SETUP)
            await cdp.js(wrb.CONFIG)
            await cdp.js("__fill(), true")
            await cdp.frames(5)
            out = await cdp.js(PROBE)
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
    ap = argparse.ArgumentParser()
    ap.add_argument("--disable-gpu", action="store_true")
    args = ap.parse_args()
    tmp = Path(tempfile.mkdtemp(prefix="scm-resize-probe-"))
    try:
        webs = wrb.make_webs(tmp)
        for tag in ("before", "after"):
            out = asyncio.run(probe(webs[tag], not args.disable_gpu))
            print(tag, json.dumps(out, indent=1))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
