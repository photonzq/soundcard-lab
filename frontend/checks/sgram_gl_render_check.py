"""The main page's spectrogram drawn by WebGL2 (frontend/web/sgramgl.js; framework_plan.md, Section 156.9) against its
2D drawing, in a headless Edge: the main page served without an engine or a gateway (zoom_render_check.pages_app) and
fed made-up spectrogram messages in the gateway's format through its own handling of them (sgAddRows, requestDraw).

With the graphics processor allowed:
- Automatic draws with WebGL (sgramPlot.glArea), and Edge reports WebGL2 on the graphics processor.
- Rows whose levels depend on frequency only: the plot area as WebGL draws it and as the 2D canvas draws it, from
  screenshots, pixel by pixel; the margins too.
- One row at the top of the colour scale among floor rows, moved one row a draw from the draw in which it is the
  newest row, just under the frame: WebGL shows it in every draw (each pixel row the largest of its rows), the 2D canvas
  in about h / cap of them (the nearest row).
- The cursor's two elements at the pointer; the text canvas shown with "no data" only.
- A change of the colour map: the time of the draw that follows, WebGL against 2D.
- The display setting switched from Automatic to WebGL and back: WebGL draws 300 ms after each switch, the retired
  context's loss, whose event comes in a task of its own, not taken for the new one's (webgl_drawing_review.md,
  correctness case 2).
- WebGL's textures too small for the picture, found in the middle of a draw: the same draw paints the picture in 2D,
  read back before any frame (webgl_drawing_review.md, correctness case 3).
- A linear Top of 1e-9 FS over rows of 0 dBFS: the picture all the colour map's last colour, none of it the first
  (webgl_drawing_review.md, correctness case 1).
- A lost context: the drawing goes back to 2D and still draws.
With the drawing on the processor (--disable-gpu): Automatic draws in 2D; WebGL draws with the software renderer, the
linear Top of 1e-9 FS as with the graphics processor.

    python sgram_gl_render_check.py [--out DIR]

Screenshots go to --out (default: notes/framework/research_records/webgl2d_prototype/local/, ignored).
"""
import argparse
import asyncio
import base64
import io
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import zoom_render_check as zr  # noqa: E402  (its static server, DevTools client, Edge's path and flags)

READY = "typeof sgramPlot === 'object' && typeof sgAddRows === 'function' && typeof KIND_SPECTROGRAM !== 'undefined'"

# Made-up messages in the gateway's format (sgAddRows: bins at 8, dx at 24, rows at 32, channel at 36, the row interval
# at 40, the flags from 56, the levels after them padded to 4 bytes): 2048 points at 48 kHz, a row every 512 samples.
SETUP = """(() => {
  const BINS = 1025, DX = 48000 / 2048, RI = 512 / 48000;
  window.__mk = (nrows, level) => {
    const pad = (4 - nrows % 4) % 4, buf = new ArrayBuffer(56 + nrows + pad + 4 * nrows * BINS), dv = new DataView(buf);
    dv.setUint32(0, KIND_SPECTROGRAM, true); dv.setUint32(4, 1, true); dv.setUint32(8, BINS, true);
    dv.setFloat64(24, DX, true); dv.setUint32(32, nrows, true); dv.setUint32(36, 0, true); dv.setFloat64(40, RI, true);
    const data = new Float32Array(buf, 56 + nrows + pad, nrows * BINS);
    for (let j = 0; j < nrows; j++) for (let i = 0; i < BINS; i++) data[j * BINS + i] = level(j, i);
    return buf;
  };
  // levels by frequency only: a slope from -130 to -10 dBFS with two narrow lines, the same in every row
  window.__steady = (j, i) => (i === 300 || i === 301 || i === 700) ? -15 : -130 + 120 * i / BINS;
  window.__hand = buf => { sgAddRows(buf); requestDraw("spectrogram"); };
  return sgramPlot.visible;
})()"""

FRAMES = "new Promise(r => { let k = 3; const f = () => (--k ? requestAnimationFrame(f) : r()); requestAnimationFrame(f); })"

GEOMETRY = """(() => { const P = sgramPlot, r = P.canvas.getBoundingClientRect();
  return {x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height, l: P.m.l, t: P.m.t, pw: P.pw, ph: P.ph,
          dpr: P.dpr, cap: sg.cap, gl: !!P.glArea}; })()"""


def check(name, ok, detail=""):
    zr.check(name, ok, str(detail))


async def shot(cdp, x, y, w, h):
    r = await cdp.call("Page.captureScreenshot", format="png",
                       clip={"x": x, "y": y, "width": w, "height": h, "scale": 1})
    return Image.open(io.BytesIO(base64.b64decode(r["data"]))).convert("RGB")


def differ(a, b, tol=8):
    """The share of pixels whose largest channel difference exceeds tol, and the largest difference."""
    pa, pb = a.load(), b.load()
    n = bad = worst = 0
    for y in range(min(a.height, b.height)):
        for x in range(min(a.width, b.width)):
            d = max(abs(pa[x, y][c] - pb[x, y][c]) for c in range(3))
            n += 1
            bad += d > tol
            worst = max(worst, d)
    return bad / max(1, n), worst


async def set_gl(cdp, choice):
    await cdp.js(f"ScmDisplay.set({{gl: '{choice}'}}), true")
    await cdp.js("requestDraw('spectrogram'), true")
    await cdp.js(FRAMES)
    await cdp.js(FRAMES)


async def fill_steady(cdp):
    await cdp.js("(() => { for (let k = 0; k < 330; k++) __hand(__mk(3, __steady)); return true; })()")
    await cdp.js(FRAMES)


async def plot_area(cdp, g, inset=2):
    """The plot area's screenshot, inset by a few pixels from the frame."""
    return await shot(cdp, g["x"] + g["l"] + inset, g["y"] + g["t"] + inset, g["pw"] - 2 * inset, g["ph"] - 2 * inset)


# A linear Top of 1e-9 FS over rows of 0 dBFS (webgl_drawing_review.md, correctness case 1): every kept row a tone of
# 0 dBFS at bin 500 over a floor of -120 dBFS, the linear Top at its smallest step (1e-9 of the first step above full
# scale). The colour index, 255 A / A_top, is then about 1.8e11 at the tone, beyond the range of int, and 1.8e5 at the
# floor, so that every pixel of the picture takes the colour map's last colour, the grid's lines apart; an index
# converted to int before its clamp may give the first instead, since the conversion is not defined beyond int's range.
# The Top list is filled for the linear axis by sgScale. NEAR: the largest channel difference of a pixel counted as one
# of the two colours.
HUGE = """(() => {
  const set = (id, v) => { const e = $(id); e.value = v; e.dispatchEvent(new Event("change")); };
  window.__was = {laxis: $("sg-laxis").value, top: $("sg-top-lin").value};
  set("sg-laxis", "lin");
  sgScale();
  const sel = $("sg-top-lin");
  set("sg-top-lin", sel.options[sel.options.length - 1].value);
  const tone = __mk(4, (j, i) => (i === 500 ? 0 : -120));
  for (let k = 0; k < sg.cap / 4 + 4; k++) sgAddRows(tone);
  requestDraw("spectrogram");
  const map = COLORMAPS[$("sg-cmap").value], rgb = e => e.map(v => Math.round(255 * v));
  return {top: sel.options[sel.selectedIndex].text, first: rgb(map[0]), last: rgb(map[255])};
})()"""
UNDO_HUGE = """(() => {
  const set = (id, v) => { const e = $(id); e.value = v; e.dispatchEvent(new Event("change")); };
  set("sg-laxis", __was.laxis);
  set("sg-top-lin", __was.top || "auto");
  return true;
})()"""
NEAR = 24


async def huge_index(cdp, who):
    info = await cdp.js(HUGE)
    await cdp.js(FRAMES)
    g = await cdp.js(GEOMETRY)
    img = await plot_area(cdp, g)
    p, n = img.load(), img.width * img.height

    def count(ref):
        return sum(1 for y in range(img.height) for x in range(img.width)
                   if max(abs(p[x, y][c] - ref[c]) for c in range(3)) <= NEAR)
    first, last = count(info["first"]), count(info["last"])
    check(f"{who}, a linear Top of {info['top']} over rows of 0 dBFS: the picture the colour map's last colour "
          f"({100 * last / n:.1f} %), none of it the first ({first} pixels)",
          g["gl"] and first == 0 and last > 0.8 * n, f"WebGL {g['gl']}, {first} {last / n:.3f}")
    await cdp.js(UNDO_HUGE)
    await fill_steady(cdp)


# The display setting switched from Automatic to WebGL and back (webgl_drawing_review.md, correctness case 2): the
# renderer read after 10 frames and 300 ms, once the retired area's loss has come.
SWITCH = """(async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const frame = () => new Promise(r => requestAnimationFrame(() => r()));
  const out = {};
  for (const gl of ["webgl", "auto"]) {
    ScmDisplay.set({gl});
    for (let k = 0; k < 10; k++) await frame();
    await wait(300);
    out[gl] = {mode: sgGl.mode, failed: sgGl.failed, gl: !!sgramPlot.glArea};
  }
  return out;
})()"""


# WebGL's textures too small for the picture, found in the middle of a draw (webgl_drawing_review.md, correctness case
# 3): the area's fits() made false and the key cleared, so that sgPrepare asks it and goes over to 2D; the picture read
# back from the plot area's context after the draw, before any frame (the switch asks for another draw at the next
# frame), and its colours counted, inset by 3 CSS px from the frame. began: the renderer the draw begins with, WebGL's
# recorder as the plot area's context, or null.
FALLBACK = """(() => {
  const P = sgramPlot, began = P.glArea && P.ctx === P.glArea ? sgGl.mode : null;
  if (!began) return {began, gl: !!P.glArea, mode: sgGl.mode, colours: 0};
  P.glArea.fits = () => false;
  sg.key = "";
  drawSpectrogram();
  const R = P.inner(), g = P.ctx, m = g.getTransform();
  const x0 = Math.ceil(m.a * (R.l + 3) + m.e), y0 = Math.ceil(m.d * (R.t + 3) + m.f);
  const x1 = Math.floor(m.a * (R.l + R.w - 3) + m.e), y1 = Math.floor(m.d * (R.t + R.h - 3) + m.f);
  const d = g.getImageData(x0, y0, x1 - x0, y1 - y0).data, seen = new Set();
  for (let i = 0; i < d.length; i += 4) seen.add((d[i] << 16) | (d[i + 1] << 8) | d[i + 2]);
  return {began, gl: !!P.glArea, mode: sgGl.mode, colours: seen.size, box: [x0, y0, x1 - x0, y1 - y0]};
})()"""


async def gpu_checks(cdp, base, out):
    await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1, mobile=False)
    await zr.open_page(cdp, base, "/", READY)
    why = zr.no_webgl2(await zr.webgl2(cdp), "auto")
    if why:  # a browser without WebGL2 on a graphics processor, as headless Chrome on a computer without one
        zr.skip("the spectrogram's checks with the graphics processor", why)
        return None
    await cdp.js(SETUP)
    await set_gl(cdp, "auto")
    g0 = await cdp.js(GEOMETRY)
    # no rows yet: "no data" on the text canvas over the plot area
    text_shown = await cdp.js("(() => { const t = sgramPlot.glArea && sgramPlot.glArea.textCanvas;"
                              " return !!t && !t.hidden; })()")
    check("Automatic with the graphics processor: the spectrogram drawn by WebGL (glArea)", g0["gl"], g0["gl"])
    check("  with no rows, the text canvas over the plot area shown (no data)", text_shown, text_shown)
    await fill_steady(cdp)
    g = await cdp.js(GEOMETRY)
    # the texts drawn over the plot area in one draw, recorded (none expected with rows and nothing to say)
    texts = await cdp.js("(() => { const g = sgramPlot.glArea, f = g.fillText, log = [];"
                         " g.fillText = (s, ...a) => { log.push(String(s)); return f(s, ...a); };"
                         " drawSpectrogram(); g.fillText = f; return log; })()")
    text_hidden = await cdp.js("sgramPlot.glArea.textCanvas.hidden")
    check("  with rows and nothing to say, the text canvas hidden: nothing blended over the picture", text_hidden,
          f"texts drawn: {texts}")
    gl_img = await plot_area(cdp, g)
    gl_full = await shot(cdp, g["x"], g["y"], g["w"], g["h"])
    gl_img.save(out / "sgram_gl_plot.png")
    gl_full.save(out / "sgram_gl_full.png")
    # the frequency axis exact inside the frame (framework_plan.md, Section 156.10): the steady rows' two lines (bins 300
    # and 301, bin 700) where the axis puts their frequencies, along a row of pixels across the middle of the picture
    want = await cdp.js("[300.5, 700].map(b => sgramPlot.m.l + sgMap.ax.frac(b * sg.dx) * sgramPlot.pw)")
    row = await shot(cdp, g["x"] + g["l"], g["y"] + g["t"] + g["ph"] / 2, g["pw"], 1)
    bright = [x for x in range(row.width) if row.getpixel((x, 0))[0] > 150 and row.getpixel((x, 0))[1] > 150]
    runs, start = [], None
    for x in bright:
        if start is None or x != prev + 1:
            if start is not None:
                runs.append((start + prev + 1) / 2)
            start = x
        prev = x
    if start is not None:
        runs.append((start + prev + 1) / 2)
    found = [g["l"] + r for r in runs]  # each run's centre, in the plot's CSS pixels
    near = [min((abs(f - w) for f in found), default=99) for w in want]
    check(f"the frequency axis exact inside the frame: the lines at {[round(w, 1) for w in want]} px, found at "
          f"{[round(f, 1) for f in found]} (largest distance {max(near):.2f} px, at most 1)", max(near) <= 1.0, near)
    await set_gl(cdp, "2d")
    g2 = await cdp.js(GEOMETRY)
    check("2D canvas chosen: the spectrogram drawn in 2D", not g2["gl"], g2["gl"])
    d2_img = await plot_area(cdp, g2)
    d2_full = await shot(cdp, g2["x"], g2["y"], g2["w"], g2["h"])
    d2_img.save(out / "sgram_2d_plot.png")
    d2_full.save(out / "sgram_2d_full.png")
    share, worst = differ(gl_img, d2_img)
    check(f"steady rows: the plot area by WebGL as by the 2D canvas (pixels differing by more than 8 of 255: "
          f"{100 * share:.2f} %, largest {worst})", share < 0.01, f"{share:.4f}")
    share_m, worst_m = differ(gl_full, d2_full)
    check(f"  the whole plot with its margins and frame, the picture inside the frame both ways (differing: "
          f"{100 * share_m:.2f} %, largest {worst_m})", share_m < 0.001, f"{share_m:.4f}")

    # one row at the top of the colour scale among floor rows, moved one row a draw
    for choice in ("auto", "2d"):
        await set_gl(cdp, choice)
        g = await cdp.js(GEOMETRY)
        await cdp.js("(() => { const f = __mk(1, () => -150); for (let k = 0; k < sg.cap + 10; k++) sgAddRows(f);"
                     " sgAddRows(__mk(1, () => 0)); window.__floor = f; drawSpectrogram(); return true; })()")
        # the colour map's top (viridis: 253, 231, 37) against its bottom (68, 1, 84): red and green both above 150,
        # also where a translucent grid line lies over the event
        h = int(g["ph"] * g["dpr"])
        steps = int(3 * g["cap"] / h) + 3
        # the picture lies inside the frame (framework_plan.md, Section 156.10): the event counted from the draw in which
        # it is the newest row, just under the frame
        seen = 0
        for _ in range(steps):
            await cdp.js(FRAMES)
            col = await shot(cdp, g["x"] + g["l"] + g["pw"] / 2, g["y"] + g["t"] + 1, 1, g["ph"] - 2)
            px = [col.getpixel((0, yy)) for yy in range(col.height)]
            seen += any(p[0] > 150 and p[1] > 150 for p in px)
            await cdp.js("(() => { sgAddRows(window.__floor); drawSpectrogram(); return true; })()")
        word = "WebGL" if choice == "auto" else "2D canvas"
        if choice == "auto":
            check(f"one row at 0 dBFS among floor rows, moved a row a draw: {word} shows it in every draw "
                  f"({seen} of {steps})", seen == steps, f"{seen}/{steps}")
        else:
            check(f"  the 2D canvas, the nearest row: in {seen} of {steps} draws (h / cap = {h / g['cap']:.2f})",
                  0 < seen < steps, f"{seen}/{steps}")

    # the cursor's elements; the colour map's change
    await set_gl(cdp, "auto")
    await fill_steady(cdp)
    g = await cdp.js(GEOMETRY)
    hx, hy = g["l"] + 0.37 * g["pw"], g["t"] + 0.61 * g["ph"]
    cur = await cdp.js(f"(() => {{ hover = {{plot: 'spectrogram', x: {hx}, y: {hy}}}; drawSpectrogram();"
                       " const e = ['.sg-gl-cursor-v', '.sg-gl-cursor-h'].map(s => document.querySelector(s));"
                       " return e.map(x => ({hidden: x.hidden, left: parseFloat(x.style.left), top: parseFloat(x.style.top)})); })()")
    ok = len(cur) == 2 and not cur[0]["hidden"] and not cur[1]["hidden"]
    check("the cursor: two elements shown at the pointer", ok, cur)
    if ok:
        ox, oy = await cdp.js("[sgramPlot.canvas.offsetLeft, sgramPlot.canvas.offsetTop]")
        zr.check_close("  the vertical line at the pointer's x (CSS px in the plot's parent)", cur[0]["left"], hx + ox, 0.01)
        zr.check_close("  the horizontal line at the pointer's y", cur[1]["top"], hy + oy, 0.01)
    hidden = await cdp.js("(() => { hover = null; drawSpectrogram();"
                          " return [...document.querySelectorAll('.sg-gl-cursor')].every(x => x.hidden); })()")
    check("  the pointer gone: both hidden", hidden, hidden)
    times = {}
    for choice in ("auto", "2d"):
        await set_gl(cdp, choice)
        await cdp.js("drawSpectrogram(), true")
        t = []
        for cm in ("magma", "viridis", "inferno", "viridis", "plasma", "viridis"):
            t.append(await cdp.js(f"(() => {{ $('sg-cmap').value = '{cm}'; const t0 = performance.now(); "
                                  "drawSpectrogram(); return performance.now() - t0; })()"))
        times[choice] = sorted(t)[len(t) // 2]
    check(f"a change of the colour map: the draw after it took {times['auto']:.1f} ms with WebGL against "
          f"{times['2d']:.1f} ms in 2D (938 rows coloured again)", times["auto"] < times["2d"] / 4,
          f"{times['auto']:.2f} {times['2d']:.2f}")

    # the display setting switched from Automatic to WebGL and back (webgl_drawing_review.md, correctness case 2): each
    # switch disposes the area in use, whose context dispose() loses; the browser brings that loss's event later, in a
    # task of its own, which the retired area does not pass on, so that WebGL draws after each switch
    await set_gl(cdp, "auto")
    sw = await cdp.js(SWITCH)
    check(f"the setting switched from Automatic to WebGL and back: WebGL draws 300 ms after each switch "
          f"({sw['webgl']['mode']}, then {sw['auto']['mode']})",
          sw["webgl"] == {"mode": "gl-any", "failed": False, "gl": True} and
          sw["auto"] == {"mode": "gl-gpu", "failed": False, "gl": True}, sw)

    # WebGL's textures too small for the picture, found in the middle of a draw (webgl_drawing_review.md, correctness
    # case 3): sgPrepare goes over to 2D, and the same draw paints the picture with the new context; the steady rows'
    # slope gives the picture many colours, the backdrop and the grid's lines a few. WebGL is chosen again from 2D
    # first, a switch that retires no WebGL area, so that the draw begins with WebGL.
    await set_gl(cdp, "2d")
    await set_gl(cdp, "auto")
    await fill_steady(cdp)
    fb = await cdp.js(FALLBACK)
    check(f"WebGL's textures too small, found in the middle of a draw begun with WebGL ({fb['began']}): that draw "
          f"paints the picture in 2D ({fb['colours']} colours in it)",
          fb["began"] == "gl-gpu" and not fb["gl"] and fb["mode"] == "2d" and fb["colours"] > 50, fb)
    await set_gl(cdp, "2d")
    await set_gl(cdp, "auto")

    # a linear Top of 1e-9 FS over rows of 0 dBFS (webgl_drawing_review.md, correctness case 1)
    await set_gl(cdp, "auto")
    await huge_index(cdp, "WebGL on the graphics processor")

    # a lost context
    await set_gl(cdp, "auto")
    await cdp.js("(() => { sgramPlot.glArea.canvas.getContext('webgl2').getExtension('WEBGL_lose_context')"
                 ".loseContext(); return true; })()")
    await asyncio.sleep(0.3)
    await cdp.js(FRAMES)
    after = await cdp.js("(() => { drawSpectrogram(); return {gl: !!sgramPlot.glArea, count: sg.count}; })()")
    check("a lost context: the spectrogram drawn in 2D again", not after["gl"], after)
    return times


async def cpu_checks(cdp, base):
    await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1, mobile=False)
    await zr.open_page(cdp, base, "/", READY)
    await cdp.js(SETUP)
    await set_gl(cdp, "auto")
    g = await cdp.js(GEOMETRY)
    check("drawing on the processor: Automatic draws in 2D (no WebGL on a graphics processor)", not g["gl"], g["gl"])
    why = zr.no_webgl2(await zr.webgl2(cdp), "force")
    if why:  # no software renderer either: WebGL chosen draws in 2D, which the check above already saw
        zr.skip("the spectrogram drawn by WebGL's software renderer", why)
        return
    await set_gl(cdp, "webgl")
    await fill_steady(cdp)
    g = await cdp.js(GEOMETRY)
    check("  WebGL chosen: drawn by WebGL with the software renderer", g["gl"], g["gl"])
    if g["gl"]:
        a = await plot_area(cdp, g)
        await set_gl(cdp, "2d")
        b = await plot_area(cdp, await cdp.js(GEOMETRY))
        share, worst = differ(a, b)
        check(f"  steady rows: the software renderer's picture as the 2D canvas's (differing: {100 * share:.2f} %, "
              f"largest {worst})", share < 0.01, f"{share:.4f}")
        await set_gl(cdp, "webgl")
        await huge_index(cdp, "  the software renderer")


async def one_run(gpu, out):
    port, cdp_port = zr.free_port(8841), zr.free_port(9301)
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    base = f"http://127.0.0.1:{port}"
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    flags = [] if gpu else ["--disable-gpu"]
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", *flags,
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
            print("with the graphics processor allowed" if gpu else "drawing on the processor (--disable-gpu)")
            result = await (gpu_checks(cdp, base, out) if gpu else cpu_checks(cdp, base))
            check("no exception in the page", not cdp.exceptions, cdp.exceptions[:3])
            task.cancel()
            await ws.close()
            return result
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        shutil.rmtree(profile, ignore_errors=True)
        await runner.cleanup()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE.parents[1] / "notes" / "framework" / "research_records" /
                                         "webgl2d_prototype" / "local"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    asyncio.run(one_run(True, out))
    asyncio.run(one_run(False, out))
    print(zr.summary())
    return 1 if zr.FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
