"""The 3D waterfall window in a headless Microsoft Edge (interfaces.md, Section 35; framework_plan.md, Section 80),
without an engine or a gateway: the page files are served from frontend/web by the static server of
zoom_render_check.py, whose DevTools client this check also uses.

The window alone: made-up spectrogram rows (three resonances that decay and start again every 80 rows, over a falling
floor) are posted to it as the main page posts them, first 40 slices as the answer to its request, then rows one at a
time. In the browser's own canvas, a slice added by design B (the picture copied one step toward the front, the slice
drawn behind what is there with destination-over) must give the picture that drawing every slice again gives (design
A), pixel for pixel but for the edges' rounding, for one row and for three rows in one message, moved by one copy of
three steps (framework_plan.md, Section 150.4, case F). Then screenshots: the stack filled in the channel's colour, after 30
more rows, as lines with the hidden parts removed, and coloured by level.

With the main page: its 3D button, clicked as a person would, opens the window; rows handed to the main page's
spectrogram code (sgAddRows, forwardWaterfall, as its WebSocket handler calls them) reach the window, which keeps one
slice per row. Screenshots of the spectrogram's heading with the button and of the window.

Each check prints what it found; screenshots go to --out. Nothing plays sound and no engine is started; Edge is
stopped and its temporary profile deleted at the end.

    python frontend/checks/waterfall_render_check.py [--out DIR] [--cdp-port 9249]"""

import argparse
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web

import zoom_render_check as zr  # its static server, DevTools client and printed checks
from zoom_render_check import check, check_close

# The made-up rows, as the main page posts them: 2049 bins of 11.72 Hz (a 4096-point FFT at 48 kHz), 42.7 ms between
# rows, input 1. Row t holds three resonances (300 Hz, Q 8; 1.6 kHz, Q 14; 6.5 kHz, Q 6) that start at -20, -10 and
# -25 dBFS every 80 rows and fall 0.6, 0.25 and 1.2 dB a row, over a floor at -110 dBFS at 100 Hz falling 6 dB a
# decade, with +-1 dB of noise; row 30 follows a break.
SYNTH = """(() => {
  const bins = 2049, dx = 48000 / 4096, ri = 2048 / 48000;
  const ctx = {rate: 48000, off: 0, shift: 0, unit: "dBFS", fLo: 0, fHi: 0, fftWindow: "Hann", held: false};
  let seed = 7;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const rowAt = t => {
    const r = new Float32Array(bins), age = t % 80;
    for (let i = 0; i < bins; i++) {
      const f = Math.max(i * dx, 1);
      let lin = Math.pow(10, (-110 - 6 * Math.log10(f / 100)) / 20);
      for (const [f0, q, a0, fall] of [[300, 8, -20, 0.6], [1600, 14, -10, 0.25], [6500, 6, -25, 1.2]])
        lin += Math.pow(10, (a0 - fall * age) / 20) / Math.sqrt(1 + (q * (f / f0 - f0 / f)) ** 2);
      r[i] = 20 * Math.log10(lin) + 2 * (rnd() - 0.5);
    }
    return r;
  };
  window.__t = 0;
  window.__rows = (n, history) => {
    const data = new Float32Array(n * bins), flags = new Uint8Array(n);
    for (let j = 0; j < n; j++) { data.set(rowAt(window.__t), j * bins); flags[j] = window.__t === 30 ? 1 : 0; window.__t++; }
    window.postMessage(Object.assign({type: "scm-wf-rows", history: !!history, seq: history ? historySeq : 0, bins, dx,
                                      rowInterval: ri, channel: 0, rows: n, flags, data}, ctx), location.origin);
  };
  window.__frame = (n, t0) => {  // a frame of n spectrogram rows (interfaces.md, Section 8), as the gateway sends it
    const pad = (4 - n % 4) % 4, buf = new ArrayBuffer(56 + n + pad + 4 * n * bins), dv = new DataView(buf);
    dv.setUint32(0, 3, true); dv.setUint32(4, 1, true); dv.setUint32(8, bins, true); dv.setUint32(12, 0, true);
    dv.setFloat64(16, 0, true); dv.setFloat64(24, dx, true);
    dv.setUint32(32, n, true); dv.setUint32(36, 0, true); dv.setFloat64(40, ri, true); dv.setFloat64(48, t0 * ri, true);
    const d = new Float32Array(buf, 56 + n + pad, n * bins);
    for (let j = 0; j < n; j++) d.set(rowAt(t0 + j), j * bins);
    return buf;
  };
  return true;
})()"""

# The picture's pixels, kept in the page, and their comparison with those kept before, as the picture is shown: each
# colour channel premultiplied by the pixel's opacity (c alpha / 255), with the opacity itself. getImageData gives the
# colours divided by the opacity, so that a pixel of opacity 1/255 can read (255, 255, 255) in one picture and
# (0, 0, 0) at opacity 0 in the other, a difference of 1 of 255 on the screen
# (notes/framework/scripts_archive/waterfall_diff_pixels.py lists them). Counted: the pixels whose largest difference
# is above 8 of 255, and the largest difference.
PIXELS = ("(() => { const p = wfView.pic.pic; window.__px = p.cx.getImageData(0, 0, p.cv.width, p.cv.height).data; "
          "return __px.length / 4; })()")
# What the window's drawing costs in this browser, the canvas drawn on the processor (--disable-gpu), as the cost of a
# stroked vertex was measured (performance_review.md, "Painting only the plot area"): a slice added by the shift
# (design B, 200 times, each by the shift), three slices of one message added by one shift (200 times), a frame drawn
# without a repaint (the floor, the picture copied into the plot, the labels; 50 times) and a full repaint of the stack
# (design A; 10 times), each followed by getImageData of one pixel, which makes the browser draw what was recorded.
# Milliseconds each, with the geometry.
COST = """(() => {
  const g = geometry(plot), row = slices[0].data, flushed = () => wfView.pic.pic.cx.getImageData(0, 0, 1, 1);
  wfView.repaint(); requestDraw.now('wf'); flushed();
  let t = performance.now();
  for (let k = 0; k < 200; k++) { addSlice({data: row, brk: false}); flushed(); }
  const added = (performance.now() - t) / 200;
  t = performance.now();
  for (let k = 0; k < 200; k++) { addSlices([0, 1, 2].map(() => ({data: row, brk: false}))); flushed(); }
  const three = (performance.now() - t) / 200;
  requestDraw.now('wf'); flushed();
  t = performance.now();
  for (let k = 0; k < 50; k++) { requestDraw.now('wf'); plot.ctx.getImageData(0, 0, 1, 1); }
  const frame = (performance.now() - t) / 50;
  t = performance.now();
  for (let k = 0; k < 10; k++) { wfView.repaint(); requestDraw.now('wf'); plot.ctx.getImageData(0, 0, 1, 1); }
  const repaint = (performance.now() - t) / 10;
  return {added, three, frame, repaint, n: g.n, Mw: g.Mw, W: g.W, H: g.H, held: slices.length};
})()"""
COMPARE = """(() => { const a = window.__before, p = wfView.pic.pic;
  const b = p.cx.getImageData(0, 0, p.cv.width, p.cv.height).data;
  if (!a || a.length !== b.length) return {n: -1};
  let n = 0, worst = 0, painted = 0;
  for (let i = 0; i < a.length; i += 4) {
    let d = Math.abs(a[i + 3] - b[i + 3]);
    for (let c = 0; c < 3; c++) d = Math.max(d, Math.abs(a[i + c] * a[i + 3] - b[i + c] * b[i + 3]) / 255);
    if (d > 8) n++;
    if (d > worst) worst = d;
    if (b[i + 3]) painted++;
  }
  return {n, worst: Math.round(worst * 10) / 10, total: a.length / 4, painted}; })()"""


async def settle(cdp, n=4):
    await asyncio.sleep(0.05)
    await cdp.frames(n)


async def window_alone(cdp, base, out):
    print("the window alone")
    await zr.open_page(cdp, base, "/static/waterfall.html", "typeof slices !== 'undefined' && typeof plot !== 'undefined'")
    await cdp.js(SYNTH)
    await cdp.js("__rows(40, true)")
    await settle(cdp)
    n = await cdp.js("slices.length")
    check("the answer's 40 rows kept as 40 slices", n == 40, f"slices {n}")
    await cdp.shot(out / "waterfall_filled.png", "#wf-panel")
    # design B against design A in the browser's canvas: a full repaint, one slice added by the shift, its pixels;
    # then every slice drawn again and the pixels compared
    await cdp.js("wfView.repaint(); requestDraw.now('wf'); true")
    await cdp.js("__rows(1)")
    await settle(cdp)
    state = await cdp.js("({n: slices.length, repaint: wfView.due})")
    check("one row: one slice added by the shift, no repaint", state == {"n": 41, "repaint": False}, str(state))
    await cdp.js(PIXELS + ", window.__before = window.__px, true")
    await cdp.js("wfView.repaint(); requestDraw.now('wf'); true")
    cmp = await cdp.js(COMPARE)
    check("the shifted picture and a full repaint compared over the whole picture", cmp.get("n", -1) >= 0,
          f"{cmp.get('total')} pixels, {cmp.get('painted')} painted")
    check_close("  pixels that differ by more than 8 of 255 as shown (share of those painted)",
                cmp["n"] / max(1, cmp["painted"]), 0, 0.0005)
    print(f"    largest difference as shown {cmp['worst']} of 255; {cmp['n']} pixels above 8")
    # three rows in one message: one copy of three steps and the three slices drawn behind, front to back, against a
    # full repaint; the spare canvas now holds an older picture, which the copy must leave nowhere
    await cdp.js("__rows(3)")
    await settle(cdp)
    state = await cdp.js("({n: slices.length, repaint: wfView.due})")
    check("three rows in one message: three slices added by one shift, no repaint", state == {"n": 44, "repaint": False},
          str(state))
    await cdp.js(PIXELS + ", window.__before = window.__px, true")
    await cdp.js("wfView.repaint(); requestDraw.now('wf'); true")
    cmp = await cdp.js(COMPARE)
    check("  the picture after the three and a full repaint compared over the whole picture", cmp.get("n", -1) >= 0,
          f"{cmp.get('total')} pixels, {cmp.get('painted')} painted")
    check_close("  pixels that differ by more than 8 of 255 as shown (share of those painted)",
                cmp["n"] / max(1, cmp["painted"]), 0, 0.0005)
    print(f"    largest difference as shown {cmp['worst']} of 255; {cmp['n']} pixels above 8")
    for _ in range(30):
        await cdp.js("__rows(1)")
        await cdp.frames(1)
    await settle(cdp)
    state = await cdp.js("({n: slices.length, keep: keepCount(), brk: slices.filter(s => s.brk).length})")
    check("30 rows more: the stack's 60 full and the slices past its front kept, one after a break (plan 80.8)",
          state["n"] == min(74, state["keep"]) and state["n"] > 60 and state["brk"] == 1, str(state))
    # the picture the shift made, with slices past the front in it, against a full repaint of the same slices: the pile
    # at the bottom left stays where it was (plan Section 80.8)
    await cdp.js(PIXELS + ", window.__before = window.__px, true")
    await cdp.js("wfView.repaint(); requestDraw.now('wf'); true")
    cmp = await cdp.js(COMPARE)
    check("with slices past the front: the shifted picture and a full repaint compared", cmp.get("n", -1) >= 0,
          f"{cmp.get('total')} pixels, {cmp.get('painted')} painted")
    check_close("  pixels that differ by more than 8 of 255 as shown (share of those painted)",
                cmp.get("n", 0) / max(1, cmp.get("painted", 1)), 0.0, 5e-4)
    print(f"    largest difference as shown {cmp.get('worst')} of 255; {cmp.get('n')} pixels above 8")
    await cdp.shot(out / "waterfall_live.png", "#wf-panel")
    cost = await cdp.js(COST)
    print(f"    cost: a slice added by the shift {cost['added']:.2f} ms, three in one message {cost['three']:.2f} ms, "
          f"a frame without a repaint {cost['frame']:.2f} ms, "
          f"a full repaint of {cost['held']} slices {cost['repaint']:.2f} ms; N = {cost['n']}, "
          f"{cost['Mw']} columns a slice, a picture of {cost['W']} x {cost['H']} px")
    check("a slice added by the shift costs less than a fifth of a full repaint",
          cost["added"] < cost["repaint"] / 5, f"{cost['added']:.2f} against {cost['repaint']:.2f} ms")
    await cdp.js("__rows(1)")  # the stack as the rows left it, for what follows
    await settle(cdp)
    await cdp.js("document.getElementById('wf-draw').value = 'lines';"
                 " document.getElementById('wf-draw').dispatchEvent(new Event('change')); true")
    await settle(cdp)
    await cdp.shot(out / "waterfall_lines.png", "#wf-panel")
    await cdp.js("document.getElementById('wf-draw').value = 'filled';"
                 " document.getElementById('wf-draw').dispatchEvent(new Event('change'));"
                 " document.getElementById('wf-colour').value = 'map';"
                 " document.getElementById('wf-colour').dispatchEvent(new Event('change')); true")
    await settle(cdp)
    await cdp.shot(out / "waterfall_by_level.png", "#wf-panel")
    await cdp.shot(out / "waterfall_window.png")
    await cdp.js("document.getElementById('wf-colour').value = 'channel';"
                 " document.getElementById('wf-colour').dispatchEvent(new Event('change')); true")
    # both axes linear: frequencies from 0 Hz, levels as amplitudes from 0 to Top's (1 FS)
    set_axes = ("for (const [id, v] of [['wf-faxis', '{f}'], ['wf-laxis', '{l}']]) {{"
                " const e = document.getElementById(id); e.value = v; e.dispatchEvent(new Event('change')); }} true")
    await cdp.js(set_axes.format(f="lin", l="lin"))
    await settle(cdp)
    axes = await cdp.js("({log: columns(geometry(plot)).ax.log, lin: scale().lin, bottom: "
                        "document.getElementById('wf-bottom').disabled})")
    check("both axes linear: a linear frequency axis, amplitudes, Bottom off", axes == {"log": False, "lin": True,
                                                                                         "bottom": True}, str(axes))
    await cdp.shot(out / "waterfall_linear.png", "#wf-panel")
    await cdp.js(set_axes.format(f="log", l="db"))
    await settle(cdp)
    # the Ranges panel: X from 200 Hz to 10 kHz, Y from -100 to -10 dBFS (-10 typed, between Top's steps), Z from 0.5
    # to 1.5 s back, at 42.7 ms a slice slices ceil(11.7) = 12 to floor(35.2) = 35, 24 of them
    await cdp.js("(() => { const set = (id, v) => { const e = document.getElementById(id); e.value = String(v);"
                 " e.dispatchEvent(new Event('change')); };"
                 " for (const [id, v] of [['wf-xlo', 200], ['wf-xhi', 10000], ['wf-zlo', 0.5], ['wf-zhi', 1.5],"
                 " ['wf-ylo', -100], ['wf-yhi', -10]]) set(id, v); return true; })()")
    await settle(cdp)
    got = await cdp.js("(() => { const g = geometry(plot), ax = columns(g).ax, s = scale();"
                       " return {x: [ax.fmin, ax.fmax], z: [g.i0, g.n], y: [s.bottom, s.top]}; })()")
    check("the ranges taken: X 200 Hz to 10 kHz, Z slices 12 to 35, Y -100 to -10 dBFS",
          got == {"x": [200, 10000], "z": [12, 24], "y": [-100, -10]}, str(got))
    await cdp.shot(out / "waterfall_ranges.png")
    await cdp.js("for (const id of ['wf-x-auto', 'wf-y-auto', 'wf-z-auto']) document.getElementById(id).click(); true")
    await settle(cdp)


async def with_main_page(cdp, base, out, session, cdp_port):
    print("with the main page")
    await zr.open_page(cdp, base, "/", "typeof sgAddRows === 'function' && document.getElementById('sg-3d')")
    await cdp.js("document.getElementById('sg-3d').scrollIntoView({block: 'center'}), true")
    box = await cdp.js("(() => { const r = document.getElementById('sg-3d').getBoundingClientRect();"
                       " return {x: r.left + r.width / 2, y: r.top + r.height / 2, w: r.width}; })()")
    check("the spectrogram's heading has the 3D button", box["w"] > 0, f"{box['w']:.0f} px wide")
    await cdp.shot(out / "main_spectrogram_heading.png", "#spectrogram-panel .plot-head")
    await cdp.mouse("mouseMoved", box["x"], box["y"])
    await cdp.mouse("mousePressed", box["x"], box["y"], 1)
    await cdp.mouse("mouseReleased", box["x"], box["y"])
    t0, target = time.monotonic(), None
    while target is None and time.monotonic() - t0 < 15:
        targets = await (await session.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()
        target = next((t for t in targets if t.get("url", "").endswith("/static/waterfall.html")), None)
        await asyncio.sleep(0.3)
    check("the button opened /static/waterfall.html in a window of its own", target is not None)
    if target is None:
        return
    ws2 = await session.ws_connect(target["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
    win = zr.Cdp(ws2)
    task = asyncio.create_task(win.pump())
    await win.call("Runtime.enable")
    await win.call("Page.enable")
    t0 = time.monotonic()
    while not await cdp.js("wfOpen()") and time.monotonic() - t0 < 10:
        await asyncio.sleep(0.3)
    check("the main page counts the window as open once it has said hello", await cdp.js("wfOpen()"))
    await cdp.js(SYNTH)
    for k in range(12):  # twelve frames of one row each, as the WebSocket handler takes them
        await cdp.js(f"(() => {{ const b = __frame(1, {k}); sgAddRows(b); forwardWaterfall(b); return true; }})()")
    t0 = time.monotonic()
    while await win.js("slices.length") < 12 and time.monotonic() - t0 < 5:
        await asyncio.sleep(0.2)
    got = await win.js("({n: slices.length, src: src && src.bins, last: slices[0] && slices[0].data[100]})")
    want = await cdp.js("(() => { const b = __frame(1, 11); return new Float32Array(b, 60, 2049)[100]; })()")
    check("the window keeps one slice per row the main page received", got["n"] == 12 and got["src"] == 2049, str(got))
    check_close("  its newest slice is the last row's (dBFS at bin 100)", got["last"], want, 2.5)
    # the window at the size the button asks for, its stack filled by 60 rows more
    await win.call("Emulation.setDeviceMetricsOverride", width=1100, height=700, deviceScaleFactor=1, mobile=False)
    for k in range(12, 72):
        await cdp.js(f"(() => {{ const b = __frame(1, {k}); sgAddRows(b); forwardWaterfall(b); return true; }})()")
    await asyncio.sleep(0.5)
    await win.frames(3)
    # The window asked for the main page's kept rows when it opened and asks again with each hello, once a second,
    # until the main page has rows; the answer rebuilds the stack from at most N = 60 of them. Where that hello falls
    # among the 72 rows decides how many live rows follow the answer, so the window holds from 60 to 72 slices: the
    # stack full in every case, with as many places past its front as came after the answer.
    n = await win.js("slices.length")
    check("60 rows more: the stack full, the answer to the opening request taken wherever it fell (60 to 72 slices)",
          60 <= n <= 72, f"slices {n}")
    await win.shot(out / "waterfall_from_main_page.png")
    check("no uncaught exception in the window", not win.exceptions, "; ".join(win.exceptions[:5]))
    task.cancel()
    await ws2.close()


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
        await cdp.call("Emulation.setDeviceMetricsOverride", width=args.width, height=args.height,
                       deviceScaleFactor=1, mobile=False)
        await window_alone(cdp, base, out)
        check("no uncaught exception in the window alone", not cdp.exceptions, "; ".join(cdp.exceptions[:5]))
        cdp.exceptions.clear()
        await with_main_page(cdp, base, out, session, args.cdp_port)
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
    ap.add_argument("--port", type=int, default=8793, help="the port of the pages' server")
    ap.add_argument("--cdp-port", type=int, default=9249)
    ap.add_argument("--width", type=int, default=1400)
    ap.add_argument("--height", type=int, default=900)
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-waterfall-"))
    out.mkdir(parents=True, exist_ok=True)
    args.port = zr.free_port(args.port)
    args.cdp_port = zr.free_port(args.cdp_port)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    print(f"pages from {zr.WEB} at http://127.0.0.1:{args.port}; screenshots in {out}")
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                             f"--window-size={args.width},{args.height}", "about:blank"],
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
