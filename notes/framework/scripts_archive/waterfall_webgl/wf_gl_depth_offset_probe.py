"""How far the 3D waterfall's WebGL drawing pushes its fills back (framework_plan.md, Section 156.13): the window drawn
in a headless Edge as frontend/checks/wf_gl_render_check.py draws it, with the fills' polygonOffset units set in the
page to 1 (as first built) or 64 (as built now), each picture compared with the 2D drawing pixel by pixel and over 5 by
5 pixels with the labels left out (the render check's comparison).

With the graphics processor allowed (the default): the oblique view with 1 and 64 units against the 2D canvas, and the
perspective view from three azimuths (30, -160 and 95 degrees) with 1 and 64 units against each other. With --cpu
(--disable-gpu): the oblique view by the software renderer and by the 2D canvas drawn on the processor, and the label
mask, saved for wf_gl_picture_compare.py.

    python wf_gl_depth_offset_probe.py OUT [--cpu]

OUT: a folder for the pictures. Nothing plays sound and no engine is started; Edge is stopped and its temporary
profile deleted at the end.
"""
import argparse
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "frontend" / "checks"))
import wf_gl_render_check as c  # noqa: E402  (its pictures, comparisons and page helpers)
from aiohttp import ClientSession, web  # noqa: E402

# polygonOffset with the units given, whatever the renderer asks for
UNITS = """(() => { const P = WebGL2RenderingContext.prototype; P.__orig ??= P.polygonOffset;
  P.polygonOffset = function (a, b) { return P.__orig.call(this, a, %d); }; return true; })()"""


async def gpu_probe(cdp, out):
    info = await cdp.js("(() => { const g = plot.glArea.webgl; return {depth: g.getParameter(g.DEPTH_BITS),"
                        " samples: g.getParameter(g.SAMPLES)}; })()")
    print("the context:", info)
    pics = {}
    for units in (1, 64):
        await cdp.js(UNITS % units)
        await c.set_wf(cdp, "2d")
        await c.set_wf(cdp, "auto")  # a new context, which takes the units from its first draw
        g = await cdp.js(c.GEOMETRY)
        pics[units] = await c.plot_area(cdp, g)
        pics[units].save(out / f"probe_oblique_units{units}.png")
        mask = c.label_mask(await cdp.js(c.LABELS), g["x"] + g["l"] + 2, g["y"] + g["t"] + 2, *pics[units].size)
    await c.set_wf(cdp, "2d")
    d2 = await c.plot_area(cdp, await cdp.js(c.GEOMETRY))
    d2.save(out / "probe_oblique_2d.png")
    mask.save(out / "probe_oblique_mask.png")
    for units in (1, 64):
        share, worst = c.differ(pics[units], d2)
        n, worst_b = c.blurred_differ(pics[units], d2, mask)
        word = "unit" if units == 1 else "units"
        print(f"oblique, {units} {word}, against the 2D canvas: {100 * share:.2f} % differ by more than 8 of 255 "
              f"(largest {worst}); over 5 by 5 pixels, the labels left out, {n} by more than {c.BLURRED_TOL}")
    share, worst = c.differ(pics[1], pics[64])
    print(f"oblique, 1 unit against 64: {100 * share:.3f} % differ by more than 8 of 255, largest {worst}")
    await c.set_wf(cdp, "auto")
    await c.set_view(cdp, "perspective")
    for az in (30, -160, 95):
        p = {}
        for units in (1, 64):
            await cdp.js(UNITS % units)
            await cdp.js(f"camera = clampCamera({{az: {az}, el: 25, zoom: 1}}), true")
            await c.fresh(cdp)
            p[units] = await c.plot_area(cdp, await cdp.js(c.GEOMETRY))
            p[units].save(out / f"probe_persp_az{az}_units{units}.png")
        share, worst = c.differ(p[1], p[64])
        print(f"perspective at {az} degrees, 1 unit against 64: {100 * share:.3f} % differ by more than 8 of 255, "
              f"largest {worst}")


async def cpu_probe(cdp, out):
    await c.set_wf(cdp, "webgl")
    g = await cdp.js(c.GEOMETRY)
    sw = await c.plot_area(cdp, g)
    mask = c.label_mask(await cdp.js(c.LABELS), g["x"] + g["l"] + 2, g["y"] + g["t"] + 2, *sw.size)
    await c.set_wf(cdp, "2d")
    d2 = await c.plot_area(cdp, await cdp.js(c.GEOMETRY))
    sw.save(out / "cpu_oblique_webgl.png")
    d2.save(out / "cpu_oblique_2d.png")
    mask.save(out / "cpu_oblique_mask.png")
    n, worst_b = c.blurred_differ(sw, d2, mask)
    print(f"the software renderer against the 2D canvas drawn on the processor: {n} pixels differ by more than "
          f"{c.BLURRED_TOL} over 5 by 5 (largest {worst_b})")


async def main(out, cpu):
    port, cdp_port = c.random_port(), c.random_port()
    runner = web.AppRunner(c.zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    base = f"http://127.0.0.1:{port}"
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(c.zr.programs.browser()), *c.zr.programs.BROWSER_FLAGS, "--headless=new",
                             *(["--disable-gpu"] if cpu else []), "--no-first-run", "--no-default-browser-check",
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
            cdp = c.zr.Cdp(ws)
            task = asyncio.create_task(cdp.pump())
            for method in ("Runtime.enable", "Page.enable"):
                await cdp.call(method)
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1,
                           mobile=False)
            await c.zr.open_page(cdp, base, "/static/waterfall.html", c.READY)
            await cdp.js(c.wr.SYNTH)
            await cdp.js("__rows(40, true)")  # the render check's rows
            await c.settle(cdp)
            await cdp.js("__rows(3)")
            await c.settle(cdp)
            await c.fresh(cdp)
            await (cpu_probe(cdp, out) if cpu else gpu_probe(cdp, out))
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


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--cpu", action="store_true")
    a = ap.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    asyncio.run(main(Path(a.out), a.cpu))
