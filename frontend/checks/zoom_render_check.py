"""Zooming the plots of the pages in a headless Microsoft Edge (interfaces.md, Section 9.8), without an engine or a
gateway: the page files are served from frontend/web by a small static server of this check, each page is given a
result made up here through the browser's debugging port, and rectangles are dragged over its canvases with the
mouse as a person would. Each check prints the value found, the value it should have, the difference and the
tolerance; a screenshot of each stage goes to --out.

FRA page: the three buttons in each plot's heading, before the window buttons; Zoom pressed and the crosshair; a
rectangle over the magnitude becomes its view on both axes and the x view of the five other plots over frequency
(rule 1), Zoom turns off and Undo and Home turn on in all six; a flat rectangle over the phase zooms x alone (rule 2);
a click leaves Zoom on and changes nothing (rule 4); Escape turns Zoom off; the frequency cursor reads the zoomed
axis; wrapping the phase drops its y view; Undo and Home; the Nyquist plot keeps equal scales under a zoom and drops
its view for a Nichols plot; on the impulse response a drag that starts on a gate edge while Zoom is on becomes a
rectangle and moves no edge, and Full record drops the view; a narrow rectangle over the room decay zooms y alone
(rule 3).

Nothing plays sound and no engine is started. At the end Edge is stopped and its temporary profile deleted.

    python frontend/checks/zoom_render_check.py [--out DIR] [--cdp-port 9247]"""
import argparse
import asyncio
import base64
import json
import math
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, WSMsgType, web

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scm_client import programs  # noqa: E402
from scm_client.accent import read_accent  # noqa: E402

WEB = Path(__file__).resolve().parent.parent / "web"
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'ok  ' if ok else 'FAIL'} {name}{': ' + detail if detail else ''}")
    if not ok:
        FAILED.append(name)


def check_close(name, value, reference, tolerance):
    """A number against its reference: the value, the reference, the difference and the tolerance, printed."""
    error = abs(value - reference) if value is not None and reference is not None else math.inf
    check(name, error <= tolerance, f"value {value:.6g}, reference {reference:.6g}, error {error:.3g}, "
                                   f"tolerance {tolerance:.3g}" if math.isfinite(error) else f"value {value}, "
                                   f"reference {reference}")


def free_port(port):
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", port))
            return port
        except OSError:
            pass
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def pages_app():
    """The gateway's routes for the pages, without a gateway: a page at /<name>, its files under /static/, the theme's
    accent colours at /theme.css, and a WebSocket at /ws that is accepted and sends nothing, so that a page loads as
    it does before its first state arrives."""
    accent = read_accent()

    async def page(request):
        f = WEB / (request.match_info["name"] + ".html")
        return web.FileResponse(f) if f.is_file() else web.Response(status=404)

    async def theme(request):
        css = (":root {\n" f"    --accent: {accent['Accent']};\n" f"    --accent-dark1: {accent['AccentDark1']};\n"
               f"    --accent-dark2: {accent['AccentDark2']};\n" "}\n")
        return web.Response(text=css, content_type="text/css")

    async def ws_handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        async for _ in ws:
            pass
        return ws

    app = web.Application()
    app.router.add_get("/theme.css", theme)
    app.router.add_get("/favicon.ico", lambda request: web.Response(status=204))  # as the gateway
    app.router.add_get("/ws", ws_handler)
    app.router.add_static("/static/", WEB)
    app.router.add_get("/{name}", page)
    return app


class Cdp:
    """A minimal client of the DevTools protocol for one page target; uncaught exceptions are kept apart from the
    console's other errors, which without a gateway include the refused WebSocket."""

    def __init__(self, ws):
        self.ws = ws
        self.next_id = 0
        self.pending = {}
        self.exceptions = []
        self.other_errors = []

    async def pump(self):
        async for msg in self.ws:
            if msg.type != WSMsgType.TEXT:
                continue
            m = json.loads(msg.data)
            if "id" in m and m["id"] in self.pending:
                self.pending.pop(m["id"]).set_result(m)
            elif m.get("method") == "Runtime.exceptionThrown":
                d = m["params"]["exceptionDetails"]
                self.exceptions.append(d.get("exception", {}).get("description", d.get("text", "")))
            elif m.get("method") == "Runtime.consoleAPICalled" and m["params"]["type"] in ("error", "assert"):
                self.other_errors.append(" ".join(str(a.get("value", a.get("description", "")))
                                                  for a in m["params"]["args"]))
            elif m.get("method") == "Log.entryAdded" and m["params"]["entry"]["level"] == "error":
                self.other_errors.append(m["params"]["entry"]["text"])

    async def call(self, method, **params):
        self.next_id += 1
        fut = asyncio.get_running_loop().create_future()
        self.pending[self.next_id] = fut
        await self.ws.send_str(json.dumps({"id": self.next_id, "method": method, "params": params}))
        r = await asyncio.wait_for(fut, 30)
        if "error" in r:
            raise RuntimeError(f"{method}: {r['error']}")
        return r.get("result", {})

    async def js(self, expr):
        r = await self.call("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in r:
            d = r["exceptionDetails"]
            raise RuntimeError(f"page script failed: {expr[:80]}: {d.get('exception', {}).get('description', d.get('text'))}")
        return r["result"].get("value")

    async def frames(self, n=3):
        """Waits for n animation frames, so that what a change asked to be drawn has been drawn."""
        await self.js(f"new Promise(r => {{ let k = {n}; const f = () => (--k ? requestAnimationFrame(f) : r()); "
                      f"requestAnimationFrame(f); }})")

    async def shot(self, path, selector=None):
        params = {"format": "png"}
        if selector:
            box = await self.js(f"(() => {{ const e = document.querySelector('{selector}'); e.scrollIntoView({{block: 'center'}});"
                                " const r = e.getBoundingClientRect(); return {x: r.left + scrollX, y: r.top + scrollY,"
                                " w: r.width, h: r.height}; })()")
            params["clip"] = {"x": box["x"], "y": box["y"], "width": box["w"], "height": box["h"], "scale": 1}
        r = await self.call("Page.captureScreenshot", **params)
        Path(path).write_bytes(base64.b64decode(r["data"]))
        print(f"  screenshot {path}")

    async def mouse(self, kind, x, y, buttons=0):
        p = {"type": kind, "x": x, "y": y, "buttons": buttons}
        if kind in ("mousePressed", "mouseReleased"):
            p.update(button="left", clickCount=1)
        await self.call("Input.dispatchMouseEvent", **p)

    async def drag(self, x0, y0, x1, y1, steps=6):
        await self.mouse("mouseMoved", x0, y0)
        await self.mouse("mousePressed", x0, y0, 1)
        for k in range(1, steps + 1):
            await self.mouse("mouseMoved", x0 + (x1 - x0) * k / steps, y0 + (y1 - y0) * k / steps, 1)
        await self.mouse("mouseReleased", x1, y1)

    async def key(self, name):
        await self.call("Input.dispatchKeyEvent", type="keyDown", key=name, code=name, windowsVirtualKeyCode=27)
        await self.call("Input.dispatchKeyEvent", type="keyUp", key=name, code=name, windowsVirtualKeyCode=27)


# The geometry of a plot as drawn last: the canvas's place in the viewport, its margins and area, and the range drawn.
GEOMETRY = """(() => {{ const P = {plot}; P.canvas.scrollIntoView({{block: 'center'}});
  const r = P.canvas.getBoundingClientRect();
  return {{left: r.left, top: r.top, ml: P.m.l, mt: P.m.t, pw: P.pw, ph: P.ph,
          last: P.zoom.last, active: P.zoom.active}}; }})()"""


async def geometry(cdp, plot):
    return await cdp.js(GEOMETRY.format(plot=plot))


def axis_value(rng, log, u):
    a, b = rng
    return a * (b / a) ** u if log else a + u * (b - a)


def axis_fraction(rng, log, v):
    a, b = rng
    return math.log(v / a) / math.log(b / a) if log else (v - a) / (b - a)


async def zoom_rect(cdp, plot, prefix, f0, f1, g0, g1, press=True):
    """Presses Zoom (unless press is False) and drags over the plot area from the fractions (f0, g0) to (f1, g1) of
    its width and height (g from the top). Returns the geometry before the drag and the drag's ends in pixels of the
    area, as the zoom reads them."""
    if press:
        await cdp.js(f"document.getElementById('{prefix}-zoom').click()")
    g = await geometry(cdp, plot)
    x0 = round(g["left"] + g["ml"] + f0 * g["pw"])
    x1 = round(g["left"] + g["ml"] + f1 * g["pw"])
    y0 = round(g["top"] + g["mt"] + g0 * g["ph"])
    y1 = round(g["top"] + g["mt"] + g1 * g["ph"])
    await cdp.drag(x0, y0, x1, y1)
    await cdp.frames()
    px = sorted([x0 - g["left"] - g["ml"], x1 - g["left"] - g["ml"]])
    py = sorted([y0 - g["top"] - g["mt"], y1 - g["top"] - g["mt"]])
    return g, px, py


def expected_view(g, px, py):
    """The view a rectangle gives by the rules of Section 9.8 (no equal scales), from the range drawn before it."""
    L = g["last"]
    nx = [axis_value(L["x"], L["xlog"], p / g["pw"]) for p in px] if px[1] - px[0] >= 5 else None
    ny = [axis_value(L["y"], L["ylog"], 1 - p / g["ph"]) for p in reversed(py)] if py[1] - py[0] >= 5 else None
    return nx, ny


def px_error(g, axis, got, want):
    """The largest distance in pixels of the drawing before the zoom between the ends of two ranges."""
    L, log = g["last"], g["last"][axis + "log"]
    size = g["pw"] if axis == "x" else g["ph"]
    return max(abs(axis_fraction(L[axis], log, a) - axis_fraction(L[axis], log, b)) * size for a, b in zip(got, want))


# ---- the FRA page --------------------------------------------------------------------------------------------------

# A made-up stepped result with a reference input: a second-order low pass at 5 kHz with Q = 2 for H1, H2 0.17 dB
# above it, a coherence dip at 50 Hz, the distortion rows and an SNR row; then an impulse, its gated result and a room
# result for the impulse method.
FRA_RESULT = """(() => {
  const n = 61, f = Array.from({length: n}, (_, k) => 20 * Math.pow(1000, k / (n - 1)));
  const h = f.map(x => { const u = x / 5000, re = 1 - u * u, im = u / 2; return [re / (re * re + im * im), -im / (re * re + im * im)]; });
  const g1 = h.map(([a, b]) => 10 * Math.log10(a * a + b * b)), p1 = h.map(([a, b]) => Math.atan2(b, a) * 180 / Math.PI);
  const g2 = g1.map(v => v + 0.17), p2 = p1.map(v => v - 0.5);
  const coh = f.map(x => 0.995 - 0.4 * Math.exp(-Math.pow((Math.log10(x) - Math.log10(50)) / 0.08, 2)));
  const thd = f.map(x => -70 + 6 * Math.log10(x / 20)), d2 = thd.map(v => v - 4), d3 = thd.map(v => v - 9), d4 = thd.map(v => v - 15);
  const snr = f.map(x => 58 + 4 * Math.sin(Math.log10(x) * 3));
  steppedResult = {type: 'fra_result', run: 7, method: 'stepped', output: 0, response: 0, reference: 1, normalized: false,
    level_dbfs: -20, settle_ms: 70, dwell_ms: 240, sample_rate: 48000,
    rows: [f, g1, p1, g2, p2, coh, thd, d2, d3, d4, snr]};
  displayResult();
  return n;
})()"""

FRA_IMPULSE = """(() => {
  method.value = 'impulse'; method.dispatchEvent(new Event('change'));
  const first = -480, end = 9600, rate = 48000;
  impulse = {type: 'fra_impulse', run: 8, sample_rate: rate, first_frame: first, end_frame: end, peak_frame: 0,
             response: 0, reference: -1, output: 0};
  impulseSamples = Float32Array.from({length: end - first}, (_, i) => { const k = i + first;
    return k < 0 ? 0 : 0.5 * Math.exp(-k / 600) * Math.cos(2 * Math.PI * 1000 * k / rate); });
  const n = 41, f = Array.from({length: n}, (_, k) => 20 * Math.pow(1000, k / (n - 1)));
  gatedResult = {type: 'fra_result', run: 8, method: 'impulse', output: 0, response: 0, reference: -1, normalized: false,
    level_dbfs: -20, sample_rate: rate, sweep_s: 1, excitation: 0, start_ms: -2, end_ms: 100,
    rows: [f, f.map(() => 0), f.map(x => -x / 100)]};
  const decay = Array.from({length: 201}, (_, k) => Math.max(-75, -70 * k / 160) + 0.3 * Math.sin(k));
  roomResult = {type: 'fra_room', run: 8, start_ms: 0, end_ms: 1000, decay_step_ms: 5,
    bands: [{label: '1k', low_hz: 707.1, high_hz: 1414.2, decay_db: decay, crossing_ms: 800, edt_s: 0.69, t20_s: 0.68,
             t30_s: 0.69, curvature_pct: 1.5, c50_db: -1.2, c80_db: 1.1, d50_pct: 43, ts_ms: 70, inr_db: 60}]};
  displayResult();
  requestDraw(['impulse', 'room']);
  return impulseSamples.length;
})()"""

RESPONSE = ["magnitude", "phase", "delay", "coherence", "snr", "distortion"]


async def fra(cdp, base, out):
    print("FRA page")
    await cdp.call("Page.navigate", url=f"{base}/fra")
    t0 = time.monotonic()
    while not await cdp.js("typeof responseZoom !== 'undefined' && typeof displayResult === 'function'"):
        if time.monotonic() - t0 > 20:
            where = await cdp.js("location.href + ' | ' + document.title + ' | ' + typeof steppedResult + ' ' + typeof responseZoom")
            raise TimeoutError(f"the FRA page did not load ({where}); exceptions: {cdp.exceptions[:3]}; "
                               f"errors: {cdp.other_errors[:3]}")
        await asyncio.sleep(0.2)
    await cdp.js("document.getElementById('fra-show-delay').checked = true;"
                 "document.getElementById('fra-show-delay').dispatchEvent(new Event('change'))")
    await cdp.js(FRA_RESULT)
    await cdp.frames()
    mag = "plots.find(i => i.id === 'magnitude').plot"
    phase = "plots.find(i => i.id === 'phase').plot"

    # the buttons: three in each heading, in a span.zoom-tools before the window buttons where a heading has them
    heads = await cdp.js("""JSON.stringify(%s.map(id => { const t = document.getElementById('fra-' + id + '-zoom');
        const tools = t && t.parentElement; const next = tools && tools.nextElementSibling;
        return {id, three: !!tools && tools.className === 'zoom-tools' && tools.children.length === 3 &&
                ['zoom', 'undo', 'home'].every((p, k) => tools.children[k].id === 'fra-' + id + '-' + p),
                caption: !!tools.parentElement.querySelector(':scope > .caption'),
                beforeCaption: !next || next.classList.contains('caption'),
                undoOff: document.getElementById('fra-' + id + '-undo').disabled,
                homeOff: document.getElementById('fra-' + id + '-home').disabled}; }))""" % json.dumps(RESPONSE))
    for h in json.loads(heads):
        check(f"{h['id']}: Zoom, Undo and Home in its heading, before its window buttons",
              h["three"] and h["beforeCaption"], json.dumps(h))
        check(f"{h['id']}: Undo and Home greyed at home", h["undoOff"] and h["homeOff"])
    imp_btn = await cdp.js("!!document.getElementById('fra-impulse-zoom') && !!document.getElementById('fra-zoom')")
    check("impulse: its zoom buttons and the Full record button both present (ids apart)", imp_btn)
    await cdp.shot(out / "fra_01_home.png")
    await cdp.shot(out / "fra_01_magnitude_heading.png", "#fra-magnitude-panel .plot-head")

    # rule 1 on the magnitude
    await cdp.js("document.getElementById('fra-magnitude-zoom').click()")
    st = json.loads(await cdp.js("JSON.stringify({pressed: document.getElementById('fra-magnitude-zoom')"
                                 ".getAttribute('aria-pressed'), cursor: %s.canvas.style.cursor})" % mag))
    check("Zoom pressed: aria-pressed true and a crosshair over the canvas",
          st["pressed"] == "true" and st["cursor"] == "crosshair", json.dumps(st))
    await cdp.shot(out / "fra_02a_zoom_pressed_heading.png", "#fra-magnitude-panel .plot-head")
    g, px, py = await zoom_rect(cdp, mag, "fra-magnitude", 0.30, 0.70, 0.20, 0.60, press=False)
    nx, ny = expected_view(g, px, py)
    got = json.loads(await cdp.js("JSON.stringify({x: responseZoom.x, y: %s.zoom.yView, steps: responseZoom.steps.length,"
                                  " pressed: document.getElementById('fra-magnitude-zoom').getAttribute('aria-pressed')})"
                                  % mag))
    check("rule 1: the magnitude takes x and y", got["x"] is not None and got["y"] is not None, json.dumps(got))
    if got["x"] and got["y"]:
        check_close("rule 1: x view's ends against the rectangle's, px", px_error(g, "x", got["x"], nx), 0, 1.0)
        check_close("rule 1: y view's ends against the rectangle's, px", px_error(g, "y", got["y"], ny), 0, 1.0)
    check("Zoom off after the rectangle", got["pressed"] == "false")
    check_close("one step in the group's list", got["steps"], 1, 0)
    shared = json.loads(await cdp.js("""JSON.stringify(plots.filter(i => i.plot.visible).map(i => ({id: i.id,
        x: i.plot.zoom.last && i.plot.zoom.last.x, y: i.plot.zoom.yView,
        undoOn: !document.getElementById('fra-' + i.id + '-undo').disabled,
        homeOn: !document.getElementById('fra-' + i.id + '-home').disabled})))"""))
    for s in shared:
        if s["id"] == "magnitude":
            continue
        rel = max(abs(a / b - 1) for a, b in zip(s["x"], got["x"])) if s["x"] else math.inf
        check_close(f"{s['id']}: drawn over the shared x view (relative difference of the ends)", rel, 0, 1e-12)
        check(f"{s['id']}: its y not zoomed", s["y"] is None)
        check(f"{s['id']}: Undo and Home on", s["undoOn"] and s["homeOn"])
    await cdp.shot(out / "fra_02_magnitude_zoomed.png")

    # the frequency cursor reads the zoomed axis: the pointer at the middle of the phase plot
    g2 = await geometry(cdp, phase)
    await cdp.mouse("mouseMoved", g2["left"] + g2["ml"] + g2["pw"] / 2, g2["top"] + g2["mt"] + g2["ph"] / 2)
    await cdp.frames()
    f_cursor = await cdp.js("cursor === null ? null : result.rows[0][cursor]")
    mid = math.sqrt(got["x"][0] * got["x"][1])
    fr = 10 ** (3 / 60)  # the ratio of neighbouring points of the made-up result: 60 steps over three decades
    check_close("cursor at the middle of the zoomed phase plot: log10 of its frequency over the view's middle",
                math.log10(f_cursor / mid) if f_cursor else 9, 0, math.log10(fr) / 2 + 1e-9)
    await cdp.mouse("mouseMoved", 5, 5)

    # rule 2 on the phase: a flat rectangle
    g, px, py = await zoom_rect(cdp, phase, "fra-phase", 0.25, 0.75, 0.50, 0.505)
    nx, _ = expected_view(g, px, py)
    got2 = json.loads(await cdp.js("JSON.stringify({x: responseZoom.x, y: %s.zoom.yView, steps: responseZoom.steps.length})"
                                   % phase))
    check("rule 2: a flat rectangle zooms x alone", got2["y"] is None and got2["x"] is not None, json.dumps(got2))
    if got2["x"]:
        check_close("rule 2: x view's ends against the rectangle's, px", px_error(g, "x", got2["x"], nx), 0, 1.0)
    check_close("two steps in the group's list", got2["steps"], 2, 0)

    # rule 4 and Escape on the coherence
    coh = "plots.find(i => i.id === 'coherence').plot"
    before = await cdp.js("JSON.stringify(responseZoom.snapshot())")
    await zoom_rect(cdp, coh, "fra-coherence", 0.5, 0.5, 0.5, 0.5)
    after = json.loads(await cdp.js("JSON.stringify({s: responseZoom.snapshot(), active: %s.zoom.active})" % coh))
    check("rule 4: a click changes nothing", after["s"] == json.loads(before), f"{after['s']} against {before}")
    check("rule 4: a click leaves Zoom on", after["active"] is True)
    await cdp.key("Escape")
    check("Escape turns Zoom off", await cdp.js("%s.zoom.active" % coh) is False)

    # Undo and Home
    await cdp.js("document.getElementById('fra-coherence-undo').click()")
    await cdp.frames()
    u = json.loads(await cdp.js("JSON.stringify({x: responseZoom.x, steps: responseZoom.steps.length})"))
    rel = max(abs(a / b - 1) for a, b in zip(u["x"], got["x"])) if u["x"] else math.inf
    check_close("Undo from another plot of the group: back to the first x view (relative)", rel, 0, 1e-12)
    check_close("Undo: one step left", u["steps"], 1, 0)
    # wrapping the phase drops the phase's y view, not the magnitude's
    await zoom_rect(cdp, phase, "fra-phase", 0.40, 0.60, 0.30, 0.70)
    await cdp.js("document.getElementById('fra-wrap-phase').checked = true;"
                 "document.getElementById('fra-wrap-phase').dispatchEvent(new Event('change'))")
    await cdp.frames()
    w = json.loads(await cdp.js("JSON.stringify({phase: %s.zoom.yView, mag: %s.zoom.yView})" % (phase, mag)))
    check("wrapping the phase drops its y view and keeps the magnitude's", w["phase"] is None and w["mag"] is not None,
          json.dumps(w))
    await cdp.js("document.getElementById('fra-wrap-phase').checked = false;"
                 "document.getElementById('fra-wrap-phase').dispatchEvent(new Event('change'))")
    await cdp.js("document.getElementById('fra-magnitude-home').click()")
    await cdp.frames()
    hm = json.loads(await cdp.js("JSON.stringify({x: responseZoom.x, y: plots.map(i => i.plot.zoom.yView),"
                                 " steps: responseZoom.steps.length, homeOff: document.getElementById('fra-phase-home').disabled,"
                                 " undoOff: document.getElementById('fra-phase-undo').disabled})"))
    check("Home: no view on any plot of the group, no steps, Undo and Home greyed",
          hm["x"] is None and all(v is None for v in hm["y"]) and hm["steps"] == 0 and hm["homeOff"] and hm["undoOff"],
          json.dumps(hm))

    # the Nyquist plot: equal scales under a zoom; a Nichols plot drops the view
    await cdp.js("document.getElementById('fra-loop').value = 'nyquist';"
                 "document.getElementById('fra-loop').dispatchEvent(new Event('change'))")
    await cdp.frames()
    g, px, py = await zoom_rect(cdp, "polarPlot", "fra-polar", 0.44, 0.56, 0.45, 0.75)
    n = json.loads(await cdp.js("JSON.stringify({last: polarPlot.zoom.last, pw: polarPlot.pw, ph: polarPlot.ph,"
                                " zoomed: polarPlot.zoom.zoomed})"))
    L = n["last"]
    upx, upy = (L["x"][1] - L["x"][0]) / n["pw"], (L["y"][1] - L["y"][0]) / n["ph"]
    check("Nyquist: zoomed", n["zoomed"] is True)
    check_close("Nyquist: equal scales under the zoom, (x per px) / (y per px) - 1", upx / upy - 1, 0, 1e-9)
    cx = axis_value(g["last"]["x"], False, (px[0] + px[1]) / 2 / g["pw"])
    check_close("Nyquist: the view centred on the rectangle's centre (x)", (L["x"][0] + L["x"][1]) / 2, cx,
                1e-9 * max(1, abs(cx)) + upx)
    await cdp.shot(out / "fra_03_nyquist_zoomed.png", "#fra-polar-panel")
    await cdp.js("document.getElementById('fra-loop').value = 'nichols';"
                 "document.getElementById('fra-loop').dispatchEvent(new Event('change'))")
    await cdp.frames()
    check("Nichols: the Nyquist view dropped", await cdp.js("polarPlot.zoom.zoomed") is False)
    await cdp.js("document.getElementById('fra-loop').value = 'off';"
                 "document.getElementById('fra-loop').dispatchEvent(new Event('change'))")

    # the impulse response: Zoom on, a drag from the gate's start edge is a rectangle; Full record drops the view
    await cdp.js(FRA_IMPULSE)
    await cdp.frames()
    await cdp.js("document.getElementById('fra-impulse-zoom').click()")
    g = await geometry(cdp, "impulsePlot")
    edge = await cdp.js("impulsePlot.m.l + impulsePlot.pw * (impulseView.gateStart / impulseView.scale - impulseView.from)"
                        " / (impulseView.to - impulseView.from)")
    x0, y0 = round(g["left"] + edge), round(g["top"] + g["mt"] + 0.2 * g["ph"])
    x1, y1 = round(g["left"] + g["ml"] + 0.45 * g["pw"]), round(g["top"] + g["mt"] + 0.8 * g["ph"])
    await cdp.mouse("mouseMoved", x0, y0)
    await cdp.mouse("mousePressed", x0, y0, 1)
    await cdp.mouse("mouseMoved", (x0 + x1) / 2, (y0 + y1) / 2, 1)
    mid_drag = await cdp.js("gateDrag")
    rect = await cdp.js("(() => { const r = document.querySelector('#fra-impulse-panel .zoom-rect');"
                        " return r && !r.hidden ? r.getBoundingClientRect().width : 0; })()")
    check("impulse: the rectangle shown over the canvas while it is dragged", rect > 0, f"width {rect} px")
    await cdp.shot(out / "fra_04a_impulse_dragging.png", "#fra-impulse-panel")
    await cdp.mouse("mouseMoved", x1, y1, 1)
    await cdp.mouse("mouseReleased", x1, y1)
    await cdp.frames()
    check("impulse: with Zoom on, a drag from the gate's edge moves no edge", mid_drag is None, f"gateDrag {mid_drag}")
    iz = json.loads(await cdp.js("JSON.stringify({x: impulsePlot.zoom.group.x, y: impulsePlot.zoom.yView,"
                                 " from: impulseView.from, to: impulseView.to, start: impulseView.gateStart})"))
    check("impulse: the rectangle became the view", iz["x"] is not None and iz["y"] is not None, json.dumps(iz))
    check_close("impulse: the gate's start unchanged, ms", iz["start"], -2.0, 1e-9)
    await cdp.shot(out / "fra_04_impulse_zoomed.png", "#fra-impulse-panel")
    await cdp.js("document.getElementById('fra-zoom').click()")
    await cdp.frames()
    check("impulse: Full record drops the view", await cdp.js("impulsePlot.zoom.zoomed") is False)
    await cdp.js("document.getElementById('fra-zoom').click()")  # back to the gate, as stored for this page

    # the room decay: a narrow rectangle zooms y alone (rule 3)
    g, px, py = await zoom_rect(cdp, "roomPlot", "fra-room-decay", 0.50, 0.502, 0.10, 0.50)
    _, ny = expected_view(g, px, py)
    rz = json.loads(await cdp.js("JSON.stringify({x: roomPlot.zoom.group.x, y: roomPlot.zoom.yView})"))
    check("rule 3: a narrow rectangle zooms y alone", rz["x"] is None and rz["y"] is not None, json.dumps(rz))
    if rz["y"]:
        check_close("rule 3: y view's ends against the rectangle's, px", px_error(g, "y", rz["y"], ny), 0, 1.0)
    await cdp.shot(out / "fra_05_room_zoomed.png", "#fra-room-panel")


async def run(args, out, base):
    runner = web.AppRunner(pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", args.port).start()
    try:
        await browse(args, out, base)
    finally:
        await runner.cleanup()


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
        cdp = Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        await cdp.call("Runtime.enable")
        await cdp.call("Log.enable")
        await cdp.call("Page.enable")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=args.width, height=args.height,
                       deviceScaleFactor=1, mobile=False)
        await fra(cdp, base, out)
        check("no uncaught exception in the page", not cdp.exceptions, "; ".join(cdp.exceptions[:5]))
        if cdp.other_errors:
            print(f"  (console errors without a gateway, not counted: {len(cdp.other_errors)}, first: "
                  f"{cdp.other_errors[0][:120]})")
        task.cancel()
        await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="folder for the screenshots (default: a new temporary folder)")
    ap.add_argument("--port", type=int, default=8791, help="the port of the pages' server")
    ap.add_argument("--cdp-port", type=int, default=9247)
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--height", type=int, default=1100)
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-zoom-"))
    out.mkdir(parents=True, exist_ok=True)
    args.port = free_port(args.port)
    args.cdp_port = free_port(args.cdp_port)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    print(f"pages from {WEB} at http://127.0.0.1:{args.port}; screenshots in {out}")
    edge = subprocess.Popen([str(programs.browser()), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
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
                    if (p.info["name"] or "").lower() in programs.BROWSER_PROCESSES and \
                            key in " ".join(p.info["cmdline"] or []).lower():
                        p.kill()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
        except ImportError:
            pass
        shutil.rmtree(profile, ignore_errors=True)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
