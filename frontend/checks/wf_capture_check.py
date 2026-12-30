"""The 3D waterfall's picture (frontend/web/capture.js and waterfall.js; framework_plan.md, Section 170.13) in a headless
Edge, the window served without an engine or a gateway (zoom_render_check's static server) and fed the made-up rows of
waterfall_render_check.py, drawing on the processor (--disable-gpu, where WebGL draws with the software renderer when
chosen):

- drawn in 2D, in the oblique view: the picture's plot as the screen shows it, pixel for pixel within a small tolerance
  (capture_check.compare), and the bar's Settings line (the rows: input, FFT and window; the slices held, their
  spacing and span; the view and how the slices are drawn) and Shown line (the ranges of X, Y and Z as drawn);
- drawn by WebGL, in the oblique view and in the perspective view, where the labels inside the plot area are page text
  (waterfall.js, labelAdd): those labels shown, and the picture's plot as the screen shows it with them, the labels
  drawn into the picture at their places; the same two lines, the view named.

A browser without WebGL2 skips the WebGL parts with the reason (zoom_render_check.skip). Each check prints its value or
its detail, as the other render checks do. The file server and the browser's debugging port take free random ports.

    python wf_capture_check.py [--out DIR]
"""
import argparse
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import zoom_render_check as zr  # noqa: E402  (its static server, DevTools client, WebGL probe, skips)
import waterfall_render_check as wr  # noqa: E402  (its made-up rows, SYNTH)
import wf_gl_render_check as wg  # noqa: E402  (READY, set_wf, set_view, fresh, random_port)
import capture_check as cc  # noqa: E402  (the picture, and its plot against a screenshot)
from page_render_check import stop_edge  # noqa: E402  (the browser processes of the temporary profile)

CANVAS = "plot.canvas"
LABELS_SHOWN = "[...document.querySelectorAll('.wf-label')].filter(e => !e.hidden && e.textContent.trim()).length"
# the boxes of the labels shown as page text, in the canvas's CSS pixels
LABEL_BOXES = """(() => { const c = plot.canvas.getBoundingClientRect();
  return [...document.querySelectorAll('.wf-label')].filter(e => !e.hidden && e.textContent.trim()).map(e => {
    const r = e.getBoundingClientRect(); return [r.left - c.left, r.top - c.top, r.right - c.left, r.bottom - c.top]; });
})()"""
LABEL_SHARE = 0.10  # the share of the labels' pixels allowed to differ: the text drawn by the canvas, not the page


def check(name, ok, detail=""):
    zr.check(name, ok, str(detail))


async def picture_case(cdp, who, out, view_word):
    """A picture with the pointer in the bottom margin (no cursor), its plot against the screen, its bar's lines."""
    g = await cdp.js(cc.RECT.format(canvas=CANVAS))
    pic = await cc.picture(cdp, CANVAS, g["l"] + 0.4 * g["pw"], g["t"] + g["ph"] + 10)
    await cc.compare(cdp, CANVAS, pic, who, out)
    boxes = await cdp.js(LABEL_BOXES) if g["gl"] else []
    if boxes:
        # the labels alone: the pixels of their boxes in the picture against the screen's, where a picture without
        # them differs in most of the text's pixels while the whole plot's comparison allows that share
        shot = await cc.sg.shot(cdp, g["x"], g["y"], g["w"], g["h"])
        img = cc.decode(pic["url"])
        s, top = pic["s"], round(pic["bar"] * pic["s"])
        n = bad = 0
        for x0, y0, x1, y1 in boxes:
            for v in range(max(0, round(y0 * s)), min(shot.height, round(y1 * s))):
                for u in range(max(0, round(x0 * s)), min(shot.width, round(x1 * s))):
                    a, b = img.getpixel((u, v + top)), shot.getpixel((u, v))
                    n += 1
                    bad += max(abs(c1 - c2) for c1, c2 in zip(a[:3], b[:3])) > cc.TOL
        share = bad / max(1, n)
        check(f"{who}: the {len(boxes)} labels drawn into the picture at their places ({100 * share:.1f} % of their "
              f"{n} pixels differ by more than {cc.TOL}, at most {100 * LABEL_SHARE:.0f} %)", share <= LABEL_SHARE, share)
    lines = pic["lines"]
    settings = next((ln for ln in lines if ln.startswith("Settings: ")), "")
    shown = next((ln for ln in lines if ln.startswith("Shown: ")), "")
    check(f"{who}: the bar's Settings line names the rows (input 1, a 4096-point FFT, Hann)",
          settings.startswith("Settings: Input 1, 4096-point FFT, Hann"), settings)
    check(f"{who}: and the slices held, their spacing and span", " slices " in settings and " apart, over " in settings,
          settings)
    check(f"{who}: and the view ({view_word})", view_word in settings, settings)
    check(f"{who}: the bar's Shown line gives the ranges of X, Y and Z as drawn",
          shown.startswith("Shown: X ") and " · Y " in shown and " · Z " in shown, shown)
    return pic


async def run(out):
    port, cdp_port = wg.random_port(), wg.random_port()
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    base = f"http://127.0.0.1:{port}"
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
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
            await zr.open_page(cdp, base, "/static/waterfall.html", wg.READY + " && typeof ScmCapture === 'object'")
            await cdp.js(wr.SYNTH)
            await wg.set_wf(cdp, "2d")
            await cdp.js("__rows(40, true)")
            await wg.settle(cdp)
            await wg.fresh(cdp)
            print("drawn in 2D, oblique view")
            await picture_case(cdp, "2D, oblique", out, "oblique view")
            why = zr.no_webgl2(await zr.webgl2(cdp), "force")
            if why:
                zr.skip("the waterfall's pictures drawn by WebGL", why)
            else:
                for view in ("oblique", "perspective"):
                    print(f"drawn by WebGL, {view} view")
                    await wg.set_wf(cdp, "webgl")
                    await wg.set_view(cdp, view)
                    g = await cdp.js(cc.RECT.format(canvas=CANVAS))
                    check(f"WebGL, {view}: drawn by WebGL", g["gl"], g)
                    n = await cdp.js(LABELS_SHOWN)
                    check(f"WebGL, {view}: labels inside the plot area shown as page text ({n})", n > 0, n)
                    await picture_case(cdp, f"WebGL, {view}", out, f"{view} view")
                await wg.set_view(cdp, "oblique")
            check("no exception in the page", not cdp.exceptions, cdp.exceptions[:3])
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path(tempfile.gettempdir()) / "wf-capture-check"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    asyncio.run(run(out))
    print(zr.summary())
    return 1 if zr.FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
