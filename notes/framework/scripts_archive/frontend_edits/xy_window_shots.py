"""Render check of the X-Y window (framework_plan.md, Section 76; interfaces.md, Section 33), with the pages served
statically (no gateway, so nothing attaches to an engine): xy.html in a headless Edge or Chrome with a fresh profile,
given a stand-in opener before its scripts run (it counts the hellos and can be marked closed) and synthetic scope
traces posted to the page at its own origin, as the main page posts them. For each case it prints the axes drawn, the
units per pixel of each axis, the box of the pixels drawn in the Y input's colour, the side panel's lines and what it
expects, and saves a screenshot. Arguments: the repository root and the folder for the screenshots.

    python xy_window_shots.py <repository root> <output folder>"""
import asyncio
import functools
import http.server
import json
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
sys.path.insert(0, str(ROOT / "frontend" / "checks"))
sys.path.insert(0, str(ROOT / "frontend"))
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession  # noqa: E402
from scm_client import programs  # noqa: E402

WEB = ROOT / "frontend" / "web"

# The stand-in opener: what xy.js uses of window.opener (closed, postMessage); and window.close counted, not done, so
# that the page stays for the cases after the main page's closing.
OPENER = """window.opener = {closed: false, hellos: 0, byes: 0,
  postMessage(m) { if (m && m.type === 'scm-xy-hello') this.hellos++; if (m && m.type === 'scm-xy-bye') this.byes++; }};
window.closes = 0; window.close = () => { window.closes++; };"""

# A synthetic trace as the main page forwards it (app.js, forwardXY): X = a sin(2 pi f t), Y = b sin(2 pi f t + phase),
# or, with noise, X = a g1 and Y = b (rho g1 + sqrt(1 - rho^2) g2) from a fixed pseudo-random sequence.
SEND = """(function (o) {
  const n = o.n || 4800, rate = o.rate || 48000, f = o.f || 1000, a = o.a ?? 0.5, b = o.b ?? 0.5;
  const ph = (o.phase ?? 90) * Math.PI / 180, data = new Float32Array(2 * n);
  let s = 12345; const u = () => { s = (s * 1103515245 + 12345) % 2147483648; return (s + 0.5) / 2147483648; };
  const g = () => Math.sqrt(-2 * Math.log(u())) * Math.cos(2 * Math.PI * u());
  for (let i = 0; i < n; i++) {
    if (o.rho !== undefined) { const g1 = g(), g2 = g(); data[i] = a * g1;
      data[n + i] = b * (o.rho * g1 + Math.sqrt(1 - o.rho * o.rho) * g2); }
    else { const t = i / rate; data[i] = a * Math.sin(2 * Math.PI * f * t);
      data[n + i] = b * Math.sin(2 * Math.PI * f * t + ph); }
  }
  window.postMessage({type: 'scm-xy-trace', channels: 2, points: n, minmax: !!o.minmax, x0: 0, dx: 1 / rate, rate,
    data, factors: o.factors || [1, 1], units: o.units || ['FS', 'FS'], stopped: !!o.stopped, held: !!o.held},
    location.origin);
  return true; })"""

SET = """(function (id, value) { const el = document.getElementById(id); el.value = value;
  el.dispatchEvent(new Event('change')); return el.value; })"""

# What was drawn: the axes, the units per pixel, the box of the pixels in the Y input's colour inside the plot area
# (CSS pixels, from the area's left and top) and the side panel's lines.
MEASURE = """(function () {
  const P = plot, c = P.canvas, k = c.width / c.clientWidth;
  const probe = document.createElement('canvas').getContext('2d');
  probe.fillStyle = cssVar(TRACES[parseInt(document.getElementById('xy-y').value, 10) % TRACES.length]);
  probe.fillRect(0, 0, 1, 1);
  const [r0, g0, b0] = probe.getImageData(0, 0, 1, 1).data;
  const L = Math.round(P.m.l * k), T = Math.round(P.m.t * k), W = Math.round(P.pw * k), H = Math.round(P.ph * k);
  const img = P.ctx.getImageData(L, T, W, H).data;
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity, count = 0;
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const i = 4 * (y * W + x);
    if (Math.abs(img[i] - r0) + Math.abs(img[i + 1] - g0) + Math.abs(img[i + 2] - b0) < 40) {
      count++; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
  }
  const t = id => document.getElementById(id).textContent;
  return JSON.stringify({pw: P.pw, ph: P.ph, x: drawn && drawn.x, y: drawn && drawn.y,
    ux: drawn ? (drawn.x[1] - drawn.x[0]) / P.pw : null, uy: drawn ? (drawn.y[1] - drawn.y[0]) / P.ph : null,
    box: count ? [x0 / k, x1 / k, y0 / k, y1 / k] : null, count, equal: zoom.equal,
    trace: t('xy-trace'), stats: t('xy-stats'), message: t('xy-message'), hellos: window.opener && window.opener.hellos,
    closes: window.closes ?? null,
    xOptions: document.getElementById('xy-x').options.length, handHidden: document.getElementById('xy-hand').hidden,
    overlaps: overlaps()}); })()"""

# The header's links that the right-hand group (Display, the output indicator, Stop output) lies over.
OVERLAPS = """function overlaps() {
  const hit = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
  const ends = [...document.querySelectorAll('.header-end > *')].map(e => e.getBoundingClientRect()).filter(r => r.width);
  return [...document.querySelectorAll('.page-links a')].filter(a => ends.some(r => hit(a.getBoundingClientRect(), r)))
    .map(a => a.textContent); }"""


class Static(http.server.SimpleHTTPRequestHandler):
    """The pages' folder as the gateway serves it: /static/<file> is frontend/web/<file>; /theme.css (the gateway's
    accent colours) is missing, so the pages keep their fallback colours."""

    def translate_path(self, path):
        return super().translate_path(path[len("/static"):] if path.startswith("/static/") else path)

    def log_message(self, *args):
        pass


class Server(http.server.ThreadingHTTPServer):
    """Quiet about the connections the browser drops when it leaves a page."""

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


def serve():
    handler = functools.partial(Static, directory=str(WEB))
    srv = Server(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def line(name, m, expect):
    box = m["box"]
    bw = box[1] - box[0] if box else None
    bh = box[3] - box[2] if box else None
    upp = f"{m['ux']:.6g} / {m['uy']:.6g} (ratio {m['ux'] / m['uy']:.6f})" if m["ux"] else "none"
    print(f"{name}\n   axes X {m['x']} Y {m['y']}, plot area {m['pw']} x {m['ph']} px, equal {m['equal']}"
          f"\n   units per pixel X / Y: {upp}"
          f"\n   trace pixels: {m['count']}, box {box}, width {bw}, height {bh}"
          f"\n   side panel: {m['trace']!r} | {m['stats']!r} | {m['message']!r} | hellos {m['hellos']}, closes {m['closes']}"
          f"\n   header links under the right-hand group: {m['overlaps'] or 'none'}"
          f"\n   expected: {expect}")


async def run(port, cdp_port):
    base = f"http://127.0.0.1:{port}/static/xy.html"
    async with ClientSession() as http:
        targets = None
        for _ in range(100):
            try:
                targets = await (await http.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()
                break
            except Exception:
                await asyncio.sleep(0.2)
        tgt = next(t for t in targets if t.get("type") == "page")
        ws = await http.ws_connect(tgt["webSocketDebuggerUrl"], max_msg_size=0)
        cdp = prc.Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        await cdp.call("Page.enable")
        await cdp.call("Runtime.enable")
        stub = (await cdp.call("Page.addScriptToEvaluateOnNewDocument", source=OPENER))["identifier"]
        await cdp.call("Page.addScriptToEvaluateOnNewDocument", source=OVERLAPS)

        async def size(w, h):
            await cdp.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)
            await asyncio.sleep(0.6)

        async def case(name, expect, send=None, settle=0.5):
            if send is not None:
                await cdp.js(f"{SEND}({json.dumps(send)})")
            await asyncio.sleep(settle)
            m = json.loads(await cdp.js(MEASURE))
            line(name, m, expect)
            await cdp.shot(OUT / f"xy_{name}.png")
            return m

        async def setv(id_, value):
            await cdp.js(f"{SET}({json.dumps(id_)}, {json.dumps(value)})")

        await size(964, 620)  # the inside of the 980 x 680 window app.js opens
        await cdp.call("Page.navigate", url=base)
        await asyncio.sleep(2.0)
        await case("waiting", "no trace: 'Waiting for a trace from the main page' on the plot; hellos counted")
        circle = {"a": 0.5, "b": 0.5, "phase": 90}
        await case("circle_equal", "equal: ratio 1, box width = height = 1.0/u px (a circle)", circle)
        ell = {"a": 0.8, "b": 0.2, "phase": 45}
        await case("ellipse_equal", "equal: ratio 1, box width / height = 4 (1.6/u by 0.4/u px)", ell)
        await setv("xy-scale", "independent")
        await case("ellipse_independent", "independent: ratio not 1, the ellipse fills both axes' ranges", ell)
        await setv("xy-range", "hand")
        for id_, v in (("xy-xlo", "-1"), ("xy-xhi", "1"), ("xy-ylo", "-0.25"), ("xy-yhi", "0.25")):
            await setv(id_, v)
        await case("hand_independent", "by hand, independent: axes exactly X [-1, 1], Y [-0.25, 0.25]", ell)
        await setv("xy-scale", "equal")
        await case("hand_equal", "by hand, equal: ratio 1, axes hold X [-1, 1] and Y [-0.25, 0.25] about their centres",
                   ell)
        await setv("xy-yhi", "-0.5")
        await case("hand_bad", "by hand, Y to below Y from: the message on the plot, nothing drawn", ell)
        await setv("xy-yhi", "0.25")
        await setv("xy-range", "auto")
        await case("units_differ", "equal asked, units V and Pa (a calibrated microphone on input 2): independent "
                   "axes, Y in µPa (0.2 FS x 0.001 Pa/FS), the message in the side panel", {**ell, "units": ["V", "Pa"], "factors": [2, 0.001]})
        await setv("xy-draw", "points")
        await case("points_noise", "points, correlated noise: r near 0.6 in the side panel",
                   {"a": 0.3, "b": 0.3, "rho": 0.6, "n": 20000})
        await setv("xy-draw", "lines")
        await case("circle_again", "back to the circle: ratio 1, box width = height", circle)
        await cdp.js("zoom.take({l: 0.30 * plot.pw, r: 0.75 * plot.pw, t: 0.40 * plot.ph, b: 0.55 * plot.ph}),"
                     " requestDraw.now('xy'), true")
        await case("zoom_equal", "a wide zoom rectangle, equal: ratio 1, the circle cut by the view", None)
        await cdp.js("zoom.home(), true")
        await case("minmax", "a min-max trace: the message on the plot, nothing drawn", {**circle, "minmax": True})
        await case("held", "held: the held mark on the plot", {**circle, "held": True})
        # the mark is drawn at the hellos, once a second: 3 to 4 s after the last trace
        await case("stale", "no trace for 4.5 s: 'no new trace for 3 s' on the plot", circle, settle=4.5)
        await cdp.js("window.opener.closed = true")
        await case("opener_closed", "opener closed: the window closes itself (closes 1 or more); where the browser "
                   "keeps it, 'The main page is closed: no new traces come.'", None, settle=1.3)
        await size(1200, 480)
        await cdp.call("Page.navigate", url=base)
        await asyncio.sleep(2.0)
        await case("wide_circle", "a wide window, equal: ratio 1, box width = height", circle)
        await size(760, 600)
        await cdp.call("Page.navigate", url=base)
        await asyncio.sleep(2.0)
        await case("narrow_circle", "a narrow window (760 px): ratio 1; the shared header's right-hand group over the "
                   "last links", circle)
        clear = None  # the narrowest window, in steps of 4 px, whose header has no link under its right-hand group
        for w in range(760, 968, 4):
            await cdp.call("Emulation.setDeviceMetricsOverride", width=w, height=600, deviceScaleFactor=1, mobile=False)
            await asyncio.sleep(0.15)
            if not await cdp.js("overlaps().length") and clear is None:
                clear = w
            elif await cdp.js("overlaps().length"):
                clear = None
        print(f"header: no link under the right-hand group from {clear} px wide (760 to 964 px in steps of 4)")
        await cdp.call("Page.removeScriptToEvaluateOnNewDocument", identifier=stub)
        await size(964, 620)
        await cdp.call("Page.navigate", url=base)
        await asyncio.sleep(2.0)
        await case("no_opener", "no opener: the plot asks to open it from the main page; the same in the side panel")
        print("page errors:", cdp.errors or "none")
        task.cancel()
        await ws.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    srv = serve()
    port = srv.server_address[1]
    cdp_port = prc.free_port(9460)
    profile = Path(tempfile.mkdtemp(prefix="scm-xy-shot-"))
    browser = subprocess.Popen([str(prc.EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                                "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                                f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}", "about:blank"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run(port, cdp_port))
    finally:
        browser.terminate()
        try:
            browser.wait(10)
        except subprocess.TimeoutExpired:
            browser.kill()
        prc.stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
        srv.shutdown()


if __name__ == "__main__":
    main()
