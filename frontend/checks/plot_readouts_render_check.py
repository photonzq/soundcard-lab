"""The main page's cursor readouts in the strip above each plot area, right of its y unit (interfaces.md, Section 9.2),
in a headless Microsoft Edge without an engine or a gateway: the static server and DevTools client of
zoom_render_check.py, its made-up two-input scope trace and spectrum, and the spectrogram rows of
waterfall_render_check.py.

For the scope, the spectrum and the spectrogram, at three window widths, the pointer is moved over the plot area as a
person moves it, and the check finds: the readout's box in the strip above the plot area, from 12 px right of where
the y unit ends to the plot area's right edge, from the canvas's top to 5 px above the plot area; its text level with
the unit's (the middles of the two within 1.5 px); not cut (two inputs on the scope and the spectrum); every canvas
pixel under it the canvas's backdrop, so that nothing drawn there runs into it; no element of the page over it (the
heading, the spectrum's Save CSV and FFT column); in 11 px figures of the monospaced font. A minimized panel shows no
readout. Screenshots of each plot's top with its readout go to --out.

Nothing plays sound and no engine is started; Edge is stopped and its temporary profile deleted at the end.

    python frontend/checks/plot_readouts_render_check.py [--out DIR] [--cdp-port 9257]"""

import argparse
import asyncio
import base64
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web

import zoom_render_check as zr  # its static server, DevTools client, printed checks and the scope's and spectrum's data
from zoom_render_check import check, check_close
from waterfall_render_check import SYNTH  # the spectrogram's rows, as the gateway sends them

PLOTS = [("scope", "scopePlot", "scope-cursor"), ("spectrum", "specPlot", "spec-cursor"),
         ("spectrogram", "sgramPlot", "sgram-cursor")]

# The readout of plot P as drawn: its box and its text's box against the canvas, the plot's margins and where its y
# unit ends; how many canvas pixels under the box differ from the canvas's backdrop; the page's elements found under
# nine points along its middle line (the readout lets the pointer through, so these are what lies beneath it).
MEASURE = """(() => {{
  const P = {plot}, out = document.getElementById('{rid}'), c = P.canvas, cr = c.getBoundingClientRect();
  const r = out.getBoundingClientRect(), rg = document.createRange();
  rg.selectNodeContents(out);
  const tr = rg.getBoundingClientRect();
  const rgbOf = colour => {{ const k = document.createElement('canvas'); k.width = k.height = 1;
                            const g = k.getContext('2d'); g.fillStyle = colour; g.fillRect(0, 0, 1, 1);
                            return [...g.getImageData(0, 0, 1, 1).data.slice(0, 3)]; }};
  const bg = rgbOf(P.backdrop), d = P.dpr;
  const x0 = Math.max(0, Math.floor((r.left - cr.left) * d)), y0 = Math.max(0, Math.floor((r.top - cr.top) * d));
  const x1 = Math.ceil((r.right - cr.left) * d), y1 = Math.ceil((r.bottom - cr.top) * d);
  let odd = 0, n = 0;
  if (x1 > x0 && y1 > y0) {{
    const img = P.ctx.getImageData(x0, y0, x1 - x0, y1 - y0).data;
    for (let i = 0; i < img.length; i += 4, n++)
      if (Math.abs(img[i] - bg[0]) + Math.abs(img[i + 1] - bg[1]) + Math.abs(img[i + 2] - bg[2]) > 6) odd++;
  }}
  const over = new Set();
  for (let k = 1; k < 10; k++) {{
    const e = document.elementFromPoint(r.left + k * r.width / 10, (r.top + r.bottom) / 2);
    if (e && e !== c) over.add(e.id || e.className || e.tagName);
  }}
  const cs = getComputedStyle(out);
  return {{box: [r.left - cr.left, r.top - cr.top, r.right - cr.left, r.bottom - cr.top],
          text: out.textContent, textBox: [tr.top - cr.top, tr.bottom - cr.top], cut: out.scrollWidth > out.clientWidth,
          unitRight: P.yUnitRight, ml: P.m.l, pw: P.pw, mt: P.m.t, odd, n, over: [...over],
          font: cs.fontSize, family: cs.fontFamily, display: cs.display}};
}})()"""


async def settle(cdp, n=4):
    await cdp.frames(n)
    await asyncio.sleep(0.15)
    await cdp.frames(2)


async def hover(cdp, plot, fx=0.30, fy=0.40):
    """The pointer over the plot area at fractions fx, fy of its width and height, as a person moves it."""
    g = await cdp.js(f"(() => {{ const P = {plot}; P.canvas.scrollIntoView({{block: 'center'}});"
                     " const r = P.canvas.getBoundingClientRect();"
                     " return {l: r.left, t: r.top, ml: P.m.l, mt: P.m.t, pw: P.pw, ph: P.ph}; })()")
    x, y = g["l"] + g["ml"] + fx * g["pw"], g["t"] + g["mt"] + fy * g["ph"]
    await cdp.mouse("mouseMoved", x - 3, y)
    await cdp.mouse("mouseMoved", x, y)
    await settle(cdp)


async def one(cdp, out, width, name, plot, rid):
    tag = f"{name} at {width}"
    await hover(cdp, plot)
    m = await cdp.js(MEASURE.format(plot=plot, rid=rid))
    left, top, right, bottom = m["box"]
    check(f"{tag}: the readout shows ({m['text']!r})", bool(m["text"]), json.dumps(m["text"]))
    check_close(f"{tag}: it starts 12 px right of where the y unit ends (px from the unit)", left - m["unitRight"],
                12, 0.5)
    check(f"{tag}: it ends at or before the plot area's right edge (px short of it, at least 0)",
          m["ml"] + m["pw"] - right >= -0.5, f"{m['ml'] + m['pw'] - right:.1f} px")
    check(f"{tag}: it lies in the strip above the plot area (top {top:.1f}, bottom {bottom:.1f}; the plot area at "
          f"{m['mt']})", top >= -0.5 and bottom <= m["mt"] - 5 + 0.5, json.dumps(m["box"]))
    unit_mid = m["mt"] - 5 - 6  # the unit is drawn in 12 px with its bottom 5 px above the plot area
    check_close(f"{tag}: its text level with the unit's (middle of its text - the unit's, px)",
                (m["textBox"][0] + m["textBox"][1]) / 2 - unit_mid, 0, 1.5)
    if name != "spectrogram":
        check(f"{tag}: both inputs in it", "Ch 1" in m["text"] and "Ch 2" in m["text"], json.dumps(m["text"]))
    check(f"{tag}: not cut", m["cut"] is False, f"{m['text']!r}")
    check(f"{tag}: nothing drawn on the canvas under it (pixels off the backdrop)", m["odd"] == 0 and m["n"] > 0,
          f"{m['odd']} of {m['n']}")
    check(f"{tag}: no element of the page over it", m["over"] == [], json.dumps(m["over"]))
    print(f"  {tag}: room {right - left:.0f} px from {left:.1f} px; {m['font']} in {m['family'].split(',')[0]}")
    shot = await cdp.js(f"(() => {{ const P = {plot}, r = P.canvas.getBoundingClientRect();"
                        " return {x: r.left + scrollX, y: r.top + scrollY - 30, w: r.width, h: 70}; })()")
    clip = {"x": shot["x"], "y": shot["y"], "width": shot["w"], "height": shot["h"], "scale": 1}
    r = await cdp.call("Page.captureScreenshot", format="png", clip=clip)
    (out / f"readout_{name}_{width}.png").write_bytes(base64.b64decode(r["data"]))
    return m


async def trace_cursors(cdp):
    """Check the painted dash positions and clipping at fractional and tiled display scales."""
    for scale, tiled in ((1.5, False), (2, True)):
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1440, height=900,
                       deviceScaleFactor=scale, mobile=False)
        await cdp.js("ScmDisplay.set({lowPower: " + ("true" if tiled else "false") + "})")
        await settle(cdp, 6)
        for name, plot, rid in PLOTS[:2]:
            await hover(cdp, plot)
            state = await cdp.js("""((P, id) => {
                const hair = document.getElementById(id), cr = P.canvas.getBoundingClientRect();
                const r = hair.getBoundingClientRect(), s = getComputedStyle(hair);
                const v = getComputedStyle(hair, "::before"), h = getComputedStyle(hair, "::after");
                return {shown: !hair.hidden && s.pointerEvents === "none" && s.overflow === "hidden",
                    tiled: !!P.tiles, dashed: v.backgroundImage.includes("repeating-linear-gradient") &&
                        h.backgroundImage.includes("repeating-linear-gradient"),
                    errors: [r.width - P.pw, r.height - P.ph, r.left - cr.left - P.m.l, r.top - cr.top - P.m.t,
                        parseFloat(v.left) + 0.5 + P.m.l - lineAt(hover.x, P.dpr),
                        parseFloat(h.top) + 0.5 + P.m.t - lineAt(hover.y, P.dpr)]};
            })(""" + plot + ", '" + rid.replace("-cursor", "-hair") + "')")
            check(f"{name} at DPR {scale}: clipped dashed crosshair over the plot", state["shown"] and
                  state["dashed"] and state["tiled"] == tiled and max(map(abs, state["errors"])) <= 1,
                  json.dumps(state))


async def main_page(cdp, base, out):
    print("Main page: the cursor readouts above the plots")
    await zr.open_page(cdp, base, "/", "typeof specPlot === 'object' && typeof sgAddRows === 'function'")
    await cdp.js(zr.SCOPE_DATA)
    await cdp.js(SYNTH)
    await cdp.js("(() => { for (let k = 0; k < 40; k++) sgAddRows(__frame(1, k)); requestDraw(); return true; })()")
    await settle(cdp, 6)
    fonts = []
    for width, height in ((1600, 1000), (1440, 900), (1280, 800)):
        await cdp.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1,
                       mobile=False)
        await settle(cdp, 6)
        for name, plot, rid in PLOTS:
            fonts.append((await one(cdp, out, width, name, plot, rid))["font"])
    check("every readout in 11 px figures", set(fonts) == {"11px"}, json.dumps(sorted(set(fonts))))
    # a minimized panel: its heading alone, no readout even with a text in it
    await cdp.js("document.getElementById('spec-cursor').textContent = '1.000 kHz'; "
                 "document.querySelector('[data-panel=spectrum] [data-act=min]').click()")
    await settle(cdp)
    shown = await cdp.js("getComputedStyle(document.getElementById('spec-cursor')).display")
    check("a minimized panel shows no readout", shown == "none", shown)
    await cdp.js("document.querySelector('[data-panel=spectrum] [data-act=min]').click()")


async def browse(args, out, base):
    async with ClientSession() as session:
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await session.get(f"http://127.0.0.1:{args.cdp_port}/json/list")).json()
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
        await main_page(cdp, base, out)
        await trace_cursors(cdp)
        check("no uncaught exception in the main page", not cdp.exceptions, "; ".join(cdp.exceptions[:5]))
        task.cancel()
        await ws.close()


async def run(args, out, base):
    loop = asyncio.get_running_loop()
    loop.set_exception_handler(lambda lp, ctx: None if isinstance(ctx.get("exception"), ConnectionResetError)
                               else lp.default_exception_handler(ctx))
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", args.port).start()
    try:
        await browse(args, out, base)
    finally:
        await runner.cleanup()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="folder for the screenshots (default: a new temporary folder)")
    ap.add_argument("--port", type=int, default=8801, help="the port of the pages' server")
    ap.add_argument("--cdp-port", type=int, default=9257)
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-readouts-"))
    out.mkdir(parents=True, exist_ok=True)
    args.port = zr.free_port(args.port)
    args.cdp_port = zr.free_port(args.cdp_port)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    print(f"pages from {zr.WEB} at http://127.0.0.1:{args.port}; screenshots in {out}")
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1600,1000", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run(args, out, f"http://127.0.0.1:{args.port}"))
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        try:
            import psutil
            key = str(profile).lower()
            for p in psutil.process_iter(["name", "cmdline"]):
                try:
                    if (p.info["name"] or "").lower() in zr.programs.BROWSER_PROCESSES and \
                            key in " ".join(p.info["cmdline"] or []).lower():
                        p.kill()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
        except ImportError:
            pass
        shutil.rmtree(profile, ignore_errors=True)
    print("all checks passed" if not zr.FAILED else f"{len(zr.FAILED)} checks failed: {zr.FAILED}")
    return 1 if zr.FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
