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
GEOMETRY = """(() => {{ const Q = {plot}; Q.canvas.scrollIntoView({{block: 'center'}});
  const r = Q.canvas.getBoundingClientRect();
  return {{left: r.left, top: r.top, ml: Q.m.l, mt: Q.m.t, pw: Q.pw, ph: Q.ph,
          last: Q.zoom.last, active: Q.zoom.active}}; }})()"""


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


async def open_page(cdp, base, path, ready):
    """Navigates to a page and waits until the page script `ready` holds."""
    await cdp.call("Page.navigate", url=f"{base}{path}")
    t0 = time.monotonic()
    while not await cdp.js(f"(() => {{ try {{ return !!({ready}); }} catch (_) {{ return false; }} }})()"):
        if time.monotonic() - t0 > 20:
            raise TimeoutError(f"{path} did not load; exceptions: {cdp.exceptions[:3]}")
        await asyncio.sleep(0.2)


def same_range(a, b):
    """The largest relative difference between the ends of two ranges (inf where one is missing)."""
    return max(abs(x / y - 1) for x, y in zip(a, b)) if a and b else math.inf


# ---- the Filters page ------------------------------------------------------------------------------------------------

# A made-up filter_view: a second-order Butterworth high-pass at 20 Hz times a low-pass at 10 kHz, from 1 Hz to 24 kHz,
# with a decaying impulse over 10 ms and a step response over 10 us to 1 s; no filter being edited.
FILTERS_VIEW = """(() => {
  const n = 200, f = Array.from({length: n}, (_, k) => Math.pow(24000, k / (n - 1)));
  const mul = (p, q) => [p[0] * q[0] - p[1] * q[1], p[0] * q[1] + p[1] * q[0]];
  const div = (p, q) => { const d = q[0] * q[0] + q[1] * q[1]; return [(p[0] * q[0] + p[1] * q[1]) / d, (p[1] * q[0] - p[0] * q[1]) / d]; };
  const h = f.map(x => { const a = x / 20, b = x / 10000;
    return div([-a * a, 0], mul([1 - a * a, Math.SQRT2 * a], [1 - b * b, Math.SQRT2 * b])); });
  const mag = h.map(([r, i]) => 10 * Math.log10(r * r + i * i));
  const ph = h.map(([r, i]) => Math.atan2(i, r) * 180 / Math.PI);
  for (let k = 1; k < n; k++) { while (ph[k] - ph[k - 1] > 180) ph[k] -= 360; while (ph[k] - ph[k - 1] < -180) ph[k] += 360; }
  const gd = ph.map((v, k) => { const j = Math.max(1, k); return -(ph[j] - ph[j - 1]) / 360 / (f[j] - f[j - 1]); });
  const w = 2 * Math.PI * 10000 / Math.SQRT2;
  const ti = Array.from({length: 480}, (_, k) => k / 48000);
  const imp = ti.map(t => 2 * w * Math.exp(-t * w) * Math.sin(t * w) - 180 * Math.exp(-t * 180));
  const ts = Array.from({length: 300}, (_, k) => 1e-5 * Math.pow(1e5, k / 299));
  const st = ts.map(t => (1 - Math.exp(-t * w) * Math.cos(t * w)) * Math.exp(-t * 180));
  view = {type: 'filter_view', fs: 48000, applied: {cfg: {}, summary: 'high-pass 20 Hz, low-pass 10 kHz', problems: [],
    plots: {f, mag_db: mag, phase_deg: ph, group_delay_s: gd, impulse_t_s: ti, impulse_per_s: imp, step_t_s: ts, step: st}},
    preview: null};
  const gdBox = document.getElementById('f-show-gd'); gdBox.checked = true;
  requestDraw();
  return n;
})()"""


async def filters(cdp, base, out):
    print("Filters page")
    await open_page(cdp, base, "/filters", "typeof freqZoom === 'object' && typeof requestDraw === 'function'")
    await cdp.js(FILTERS_VIEW)
    await cdp.frames()
    ids = await cdp.js("['mag', 'phase', 'gd', 'imp', 'step'].filter(k => ['zoom', 'undo', 'home'].every(p =>"
                       " document.getElementById('f-' + k + '-' + p))).join(',')")
    check("Zoom, Undo and Home in the headings of the five plots", ids == "mag,phase,gd,imp,step", ids)
    await cdp.shot(out / "filters_01_home.png")

    # rule 1 on the magnitude: x shared with the phase and the group delay
    g, px, py = await zoom_rect(cdp, "P.mag", "f-mag", 0.55, 0.85, 0.10, 0.60)
    nx, ny = expected_view(g, px, py)
    got = json.loads(await cdp.js("JSON.stringify({x: freqZoom.x, y: P.mag.zoom.yView, phase: P.phase.zoom.last.x,"
                                  " gd: P.gd.zoom.last.x})"))
    check("magnitude: the rectangle became its view", got["x"] is not None and got["y"] is not None, json.dumps(got))
    if got["x"] and got["y"]:
        check_close("magnitude: x view's ends against the rectangle's, px", px_error(g, "x", got["x"], nx), 0, 1.0)
        check_close("magnitude: y view's ends against the rectangle's, px", px_error(g, "y", got["y"], ny), 0, 1.0)
        check_close("phase drawn over the shared x view (relative)", same_range(got["phase"], got["x"]), 0, 1e-12)
        check_close("group delay drawn over the shared x view (relative)", same_range(got["gd"], got["x"]), 0, 1e-12)
    # rule 3 on the group delay's log10-of-seconds axis
    g, px, py = await zoom_rect(cdp, "P.gd", "f-gd", 0.50, 0.502, 0.15, 0.55)
    gdz = json.loads(await cdp.js("JSON.stringify({y: P.gd.zoom.yView, x: freqZoom.x})"))
    check("group delay: a narrow rectangle zooms its y alone", gdz["y"] is not None and same_range(gdz["x"], got["x"]) < 1e-12,
          json.dumps(gdz))
    await cdp.shot(out / "filters_02_freq_zoomed.png")
    # wrapping the phase drops its y view
    await zoom_rect(cdp, "P.phase", "f-phase", 0.40, 0.60, 0.20, 0.70)
    before = await cdp.js("P.phase.zoom.yView !== null")
    await cdp.js("document.getElementById('f-wrap').click()")
    await cdp.frames()
    check("phase: wrapping drops its y view", before and await cdp.js("P.phase.zoom.yView === null"))
    await cdp.js("document.getElementById('f-wrap').click()")
    await cdp.js("document.getElementById('f-mag-home').click()")
    await cdp.frames()

    # the time plots: the step's logarithmic time zoomed in x (rule 2), the impulse in both
    g, px, py = await zoom_rect(cdp, "P.step", "f-step", 0.20, 0.55, 0.50, 0.505)
    nx, _ = expected_view(g, px, py)
    sx = await cdp.js("P.step.zoom.group.x")
    check("step: a flat rectangle zooms its logarithmic time", sx is not None, json.dumps(sx))
    if sx:
        check_close("step: x view's ends against the rectangle's, px", px_error(g, "x", sx, nx), 0, 1.0)
    g, px, py = await zoom_rect(cdp, "P.imp", "f-imp", 0.00, 0.30, 0.05, 0.60)
    nx, ny = expected_view(g, px, py)
    iz = json.loads(await cdp.js("JSON.stringify({x: P.imp.zoom.group.x, y: P.imp.zoom.yView, step: P.step.zoom.group.x})"))
    check("impulse: zoomed on its own, the step's view kept apart", iz["x"] is not None and iz["y"] is not None and
          iz["step"] is not None and iz["x"] != iz["step"], json.dumps(iz))
    if iz["x"] and iz["y"]:
        check_close("impulse: x view's ends against the rectangle's, px", px_error(g, "x", iz["x"], nx), 0, 1.0)
        check_close("impulse: y view's ends against the rectangle's, px", px_error(g, "y", iz["y"], ny), 0, 1.0)
    await cdp.shot(out / "filters_03_time_zoomed.png")

    # a corner's drag waits while Zoom is on: the press on the low-pass corner's line becomes a rectangle
    await cdp.js("document.getElementById('f-lowpass-on').checked = true;"
                 "document.getElementById('f-lowpass-corner').value = '1000'; requestDraw()")
    await cdp.frames()
    await cdp.js("document.getElementById('f-mag-zoom').click()")
    g = await geometry(cdp, "P.mag")
    cx = await cdp.js("P.mag.m.l + xFraction(P.mag, 1000) * P.mag.pw")
    x0, y0 = round(g["left"] + cx), round(g["top"] + g["mt"] + 0.3 * g["ph"])
    await cdp.mouse("mouseMoved", x0, y0)
    await cdp.mouse("mousePressed", x0, y0, 1)
    await cdp.mouse("mouseMoved", x0 + 60, y0 + 40, 1)
    corner_drag = await cdp.js("drag")
    await cdp.mouse("mouseMoved", x0 + 120, y0 + 60, 1)
    await cdp.mouse("mouseReleased", x0 + 120, y0 + 60)
    await cdp.frames()
    check("magnitude: with Zoom on, a press on a corner's line starts no corner drag", corner_drag is None,
          f"drag {corner_drag}")
    check_close("magnitude: the low-pass corner unchanged, Hz",
                float(await cdp.js("document.getElementById('f-lowpass-corner').value")), 1000.0, 0)
    check("magnitude: the press became a zoom", await cdp.js("freqZoom.x !== null"))


# ---- the generator's filter editor --------------------------------------------------------------------------------------

# Opens the editor for tone 1 and gives it a made-up view: a peaking response on 600 points from 10 Hz to 21.6 kHz,
# and two pole pairs and a zero pair near z = 1 for the map.
EDITOR_VIEW = """(() => {
  GenFilter.update({type: 'state', fra_phase: 'idle', generator: {filters: {}, filter_messages: {}}});
  GenFilter.open('tone0', 'Tone 1', null);
  const grid = Array.from({length: 600}, (_, i) => 10 * Math.pow(21600 / 10, i / 599));
  const fs = 48000, z = (f0, q) => { const w = 2 * Math.PI * f0, s = [-w / (2 * q), w * Math.sqrt(1 - 1 / (4 * q * q))];
    const m = Math.exp(s[0] / fs), a = s[1] / fs; return [[m * Math.cos(a), m * Math.sin(a)], [m * Math.cos(a), -m * Math.sin(a)]]; };
  GenFilter.view({type: 'genfilter_view', slot: 'tone0', fs, output: true, ok: true, summary: 'peaking 1 kHz', sections: 2,
    parallel: 0, taps: 0, delay_ms: 0, streaming_ok: true, problems: [], f: grid,
    mag_db: grid.map(x => 6 * Math.exp(-Math.pow(Math.log10(x / 1000) / 0.15, 2))),
    phase_deg: grid.map(x => 30 * Math.sin(Math.log10(x / 1000) * 4) * Math.exp(-Math.pow(Math.log10(x / 1000) / 0.3, 2))),
    gd_ms: grid.map(x => 0.2 * Math.exp(-Math.pow(Math.log10(x / 1000) / 0.2, 2))),
    roots: {poles: [...z(1000, 0.7), ...z(5000, 2)], zeros: z(1000, 3), blocks: [], fir_zeros: 0, parallel_zeros: false}});
  return GenFilter.isOpen();
})()"""


async def editor(cdp, base, out):
    print("Generator page: the filter editor")
    await open_page(cdp, base, "/generator", "typeof GenFilter === 'object' && typeof requestDraw === 'function'")
    check("the editor opened", await cdp.js(EDITOR_VIEW) is True)
    await cdp.frames()
    ids = await cdp.js("['mag', 'phase', 'gd', 'pz'].filter(k => { const b = document.getElementById('gf-' + k + '-zoom');"
                       " return b && b.closest('.gf-plot') === document.getElementById('gf-' + k).parentElement; }).join(',')")
    check("Zoom, Undo and Home in the headings of the editor's four plots", ids == "mag,phase,gd,pz", ids)
    await cdp.shot(out / "editor_01_home.png", "#gf-dialog")

    # the map of poles and zeros: a rectangle about the upper pole pairs and zero on the s-plane's log radius. The editor's plots live inside its
    # closure, so the zoom is read from its buttons' state and the equal scales from the screenshot (the logic check
    # and the Nyquist plot above check them in numbers)
    box = json.loads(await cdp.js("""(() => { const c = document.getElementById('gf-pz'); c.scrollIntoView({block: 'center'});
        const r = c.getBoundingClientRect(); return JSON.stringify({left: r.left, top: r.top, w: r.width, h: r.height}); })()"""))
    await cdp.js("document.getElementById('gf-pz-zoom').click()")
    pressed = await cdp.js("document.getElementById('gf-pz-zoom').getAttribute('aria-pressed')")
    check("map: Zoom pressed", pressed == "true", str(pressed))
    x0, y0 = round(box["left"] + 0.36 * box["w"]), round(box["top"] + 0.14 * box["h"])
    x1, y1 = round(box["left"] + 0.52 * box["w"]), round(box["top"] + 0.36 * box["h"])
    await cdp.drag(x0, y0, x1, y1)
    await cdp.frames()
    st = json.loads(await cdp.js("JSON.stringify({pressed: document.getElementById('gf-pz-zoom').getAttribute('aria-pressed'),"
                                 " home: !document.getElementById('gf-pz-home').disabled})"))
    check("map: the rectangle taken (Zoom off, Home on)", st["pressed"] == "false" and st["home"], json.dumps(st))
    await cdp.shot(out / "editor_02_map_zoomed.png", "#gf-dialog")
    # another plane drops the map's view
    await cdp.js("{ const s = document.getElementById('gf-pz-mode'); s.value = 'z'; s.dispatchEvent(new Event('change')); }")
    await cdp.frames()
    check("map: another plane drops its view (Home greyed)", await cdp.js("document.getElementById('gf-pz-home').disabled"))

    # Escape with Zoom on turns Zoom off and leaves the editor open
    await cdp.js("document.getElementById('gf-mag-zoom').click()")
    await cdp.key("Escape")
    st = json.loads(await cdp.js("JSON.stringify({pressed: document.getElementById('gf-mag-zoom').getAttribute('aria-pressed'),"
                                 " open: GenFilter.isOpen()})"))
    check("Escape with Zoom on: Zoom off, the editor still open", st["pressed"] == "false" and st["open"], json.dumps(st))
    await cdp.key("Escape")
    check("Escape again: the editor closes, as before", await cdp.js("GenFilter.isOpen()") is False)


# ---- the Impedance page -------------------------------------------------------------------------------------------------

# A made-up device sweep: a loudspeaker-like impedance, 6 ohm and 0.5 mH in series with a resonance of 30 ohm at 60 Hz
# (Q 3), on 100 points from 20 Hz to 20 kHz, in every representation.
IMPEDANCE_RESULT = """(() => {
  const n = 100, f = Array.from({length: n}, (_, k) => 20 * Math.pow(1000, k / (n - 1)));
  const z = f.map(x => { const w = 2 * Math.PI * x, u = 3 * (x / 60 - 60 / x), d = 1 + u * u;
    return [6 + 30 / d, w * 0.5e-3 - 30 * u / d]; });
  const re = z.map(c => c[0]), im = z.map(c => c[1]), w = f.map(x => 2 * Math.PI * x);
  const g = z.map(([a, b]) => a / (a * a + b * b)), b = z.map(([a, c]) => -c / (a * a + c * c));
  const rep = {abs: z.map(([a, c]) => Math.hypot(a, c)), phase_deg: z.map(([a, c]) => Math.atan2(c, a) * 180 / Math.PI),
    rs: re, xs: im, cs: im.map((x, k) => -1 / (w[k] * x)), ls: im.map((x, k) => x / w[k]), gp: g, bp: b,
    cp: b.map((x, k) => x / w[k]), lp: b.map((x, k) => -1 / (w[k] * x)), rp: g.map(x => 1 / x),
    q: z.map(([a, c]) => Math.abs(c) / a), d: z.map(([a, c]) => a / Math.abs(c))};
  showResult({type: 'impedance_result', run: 5, measured_at: Date.now() / 1000, mode: 'series', r: {ohm: 10},
    used: ['thru'], skipped: [], set_name: '', f, rep, raw_re: re.map(v => v * 1.02), raw_im: im.map(v => v * 1.02),
    flags: f.map(() => 0), flag_names: {}, z_re: re, z_im: im, params: {}, coherence: f.map(() => 1),
    h_re: f.map(() => 0.5), h_im: f.map(() => 0)});
  return n;
})()"""


async def impedance(cdp, base, out):
    print("Impedance page")
    await open_page(cdp, base, "/impedance", "typeof impZoom === 'object' && typeof showResult === 'function'")
    await cdp.js(IMPEDANCE_RESULT)
    await cdp.frames()
    ids = await cdp.js("['abs', 'phase', 'primary', 'secondary', 'nyquist'].filter(k => ['zoom', 'undo', 'home'].every(p =>"
                       " document.getElementById('imp-' + k + '-' + p))).join(',')")
    check("Zoom, Undo and Home in the headings of the five result plots", ids == "abs,phase,primary,secondary,nyquist", ids)
    await cdp.shot(out / "impedance_01_home.png")
    # rule 1 on |Z| (log y): x shared with the three others; the click after the release pins no cursor
    g, px, py = await zoom_rect(cdp, "plots.abs", "imp-abs", 0.05, 0.45, 0.05, 0.55)
    nx, ny = expected_view(g, px, py)
    z = json.loads(await cdp.js("JSON.stringify({x: impZoom.x, y: plots.abs.zoom.yView, pinned,"
                                " others: ['phase', 'primary', 'secondary'].map(k => plots[k].zoom.last.x)})"))
    check("|Z|: the rectangle became its view", z["x"] is not None and z["y"] is not None, json.dumps(z))
    if z["x"] and z["y"]:
        check_close("|Z|: x view's ends against the rectangle's, px", px_error(g, "x", z["x"], nx), 0, 1.0)
        check_close("|Z|: y view's ends (log axis) against the rectangle's, px", px_error(g, "y", z["y"], ny), 0, 1.0)
        check_close("the three other plots drawn over the shared x view (largest relative difference)",
                    max(same_range(o, z["x"]) for o in z["others"]), 0, 1e-12)
    check("the click after the rectangle's release pins no cursor", z["pinned"] is False, f"pinned {z['pinned']}")
    # with Zoom off, a click pins the cursor as before, and another releases it
    gg = await geometry(cdp, "plots.phase")
    cx, cy = gg["left"] + gg["ml"] + gg["pw"] / 2, gg["top"] + gg["mt"] + gg["ph"] / 2
    await cdp.mouse("mouseMoved", cx, cy)
    await cdp.mouse("mousePressed", cx, cy, 1)
    await cdp.mouse("mouseReleased", cx, cy)
    pinned = await cdp.js("pinned")
    await cdp.mouse("mousePressed", cx, cy, 1)
    await cdp.mouse("mouseReleased", cx, cy)
    check("with Zoom off a click pins the cursor and another releases it", pinned is True and
          await cdp.js("pinned") is False)
    await cdp.mouse("mouseMoved", 5, 5)
    await cdp.shot(out / "impedance_02_zoomed.png")
    # the complex plane: a linear zoom of both axes
    g, px, py = await zoom_rect(cdp, "plots.nyquist", "imp-nyquist", 0.10, 0.60, 0.20, 0.80)
    nx, ny = expected_view(g, px, py)
    nz = json.loads(await cdp.js("JSON.stringify({x: plots.nyquist.zoom.group.x, y: plots.nyquist.zoom.yView})"))
    check("complex plane: the rectangle became its view", nz["x"] is not None and nz["y"] is not None, json.dumps(nz))
    if nz["x"] and nz["y"]:
        check_close("complex plane: x view's ends against the rectangle's, px", px_error(g, "x", nz["x"], nx), 0, 1.0)
        check_close("complex plane: y view's ends against the rectangle's, px", px_error(g, "y", nz["y"], ny), 0, 1.0)
    await cdp.shot(out / "impedance_03_complex_plane_zoomed.png", ".panel:has(#imp-nyquist)")
    # another representation drops the primary's and secondary's y views
    await zoom_rect(cdp, "plots.primary", "imp-primary", 0.30, 0.70, 0.20, 0.70)
    had = await cdp.js("plots.primary.zoom.yView !== null")
    await cdp.js("{ const r = document.getElementById('imp-rep'); r.selectedIndex = (r.selectedIndex + 1) % r.options.length;"
                 " r.dispatchEvent(new Event('change')); }")
    await cdp.frames()
    check("another representation drops the primary's y view", had and await cdp.js("plots.primary.zoom.yView === null"))


# ---- the Calibration page -----------------------------------------------------------------------------------------------

# A made-up calibration view: two inputs' measured responses, compensated results, targets and equalisers, in gain and
# phase, on 200 points from 20 Hz to 20 kHz.
CALIBRATION_VIEW = """(() => {
  const n = 200, f = Array.from({length: n}, (_, k) => 20 * Math.pow(1000, k / (n - 1)));
  const resp = (ch, x) => -3 * ch + 4 * Math.exp(-Math.pow(Math.log10(x / 3000) / 0.2, 2)) - 6 * Math.max(0, Math.log10(40 / x));
  view = {type: 'calibration_view', fs: 48000, inputs: [0, 1].map(channel => ({channel, f,
    response_db: f.map(x => resp(channel, x)), compensated_db: f.map(x => 0.2 * Math.sin(Math.log10(x) * 9)),
    target_db: f.map(() => 0), realised_db: f.map(x => -resp(channel, x)),
    response_deg: f.map(x => -30 * Math.log10(x / 20)), compensated_deg: f.map(x => 5 * Math.sin(Math.log10(x) * 5)),
    realised_deg: f.map(x => 30 * Math.log10(x / 20) - 90)}))};
  requestDraw();
  return n;
})()"""


async def calibration(cdp, base, out):
    print("Calibration page")
    await open_page(cdp, base, "/calibration", "typeof calZoom === 'object' && typeof requestDraw === 'function'")
    await cdp.js(CALIBRATION_VIEW)
    await cdp.frames()
    st = json.loads(await cdp.js("JSON.stringify({sets: document.querySelectorAll('#cal-plot-panel .zoom-tools, "
                                 ".panel .zoom-tools').length, ids: ['zoom', 'undo', 'home'].every(p =>"
                                 " document.getElementById('cal-plot-' + p))})"))
    check("one set of Zoom, Undo and Home for the gain and the phase, in their one heading",
          st["sets"] == 1 and st["ids"], json.dumps(st))
    await cdp.js("document.getElementById('cal-plot-zoom').click()")
    armed = json.loads(await cdp.js("JSON.stringify([plot.zoom.active, phasePlot.zoom.active,"
                                    " document.getElementById('cal-plot-zoom').getAttribute('aria-pressed')])"))
    check("Zoom arms both plots", armed == [True, True, "true"], json.dumps(armed))
    g, px, py = await zoom_rect(cdp, "phasePlot", "cal-plot", 0.30, 0.70, 0.20, 0.60, press=False)
    nx, ny = expected_view(g, px, py)
    cz = json.loads(await cdp.js("JSON.stringify({x: calZoom.x, phase: phasePlot.zoom.yView, gain: plot.zoom.yView,"
                                 " gainX: plot.zoom.last.x, active: [plot.zoom.active, phasePlot.zoom.active]})"))
    check("a rectangle on the phase: its y and the shared x taken, the gain's y not, Zoom off on both",
          cz["x"] is not None and cz["phase"] is not None and cz["gain"] is None and cz["active"] == [False, False],
          json.dumps(cz))
    if cz["x"] and cz["phase"]:
        check_close("phase: x view's ends against the rectangle's, px", px_error(g, "x", cz["x"], nx), 0, 1.0)
        check_close("phase: y view's ends against the rectangle's, px", px_error(g, "y", cz["phase"], ny), 0, 1.0)
        check_close("the gain drawn over the shared x view (relative)", same_range(cz["gainX"], cz["x"]), 0, 1e-12)
    await cdp.shot(out / "calibration_01_zoomed.png", "#cal-plot-panel")


# ---- the Sweeps page ----------------------------------------------------------------------------------------------------

# A made-up level sweep at 100 Hz and 1 kHz, -60 to 0 dBFS in 2 dB steps, of a device with gain 0.5 and a cubic term
# (the model of the Sweeps page check).
SWEEPS_RESULT = """(() => {
  const G = 0.5, C = 0.2, PN = 7.493e-12, db20 = x => 20 * Math.log10(x);
  const point = (index, outer, level, freq) => { const a = 10 ** (level / 20), b1 = G * a - 0.75 * C * a ** 3, h3 = C * a ** 3 / 4;
    const thdn = 10 * Math.log10((h3 * h3 / 2 + PN) / (b1 * b1 / 2));
    return {index, outer, level_dbfs: level, freq_hz: freq, tones_hz: null, input_dbfs: db20(b1), gain_db: db20(b1 / a),
      phase_deg: 0, thdn_db: thdn, thdn_pct: 100 * 10 ** (thdn / 20), thd_db: db20(h3 / b1), thd_pct: 100 * h3 / b1,
      snr_db: 10 * Math.log10(b1 * b1 / 2 / PN), noise_dbfs: 10 * Math.log10(2 * PN),
      hd_dbc: [-130, db20(h3 / b1), -140, -150, null, null, null, null, null], imd_pct: null, d2_pct: null, d3_pct: null,
      ref_dbfs: level, clipped: false, stopped_by: null, frames: 24000}; };
  const LEVELS = Array.from({length: 31}, (_, i) => -60 + 2 * i), FREQS = [100, 1000];
  const points = FREQS.flatMap((f, j) => LEVELS.map((lv, i) => point(31 * j + i, j, lv, f)));
  const settings = {levels: {start_dbfs: -60, stop_dbfs: 0, step_db: 2}, freqs: {start_hz: 100, stop_hz: 1000, per_decade: 1},
    order: 'levels_inner', stimulus: 'tone', outputs: 1, response: 1, reference: 0, input: 'raw', settle_ms: 300,
    dwell_ms: 500, window: 'periods', harmonics: 10, stops: {}, thdn_target_pct: 1, levels_dbfs: LEVELS, freqs_hz: FREQS,
    band_hz: [20, 20000]};
  onResult({type: 'sweep_result', run: 1, settings, sample_rate: 48000, phase: 'complete', message: 'Sweep complete.',
    total: 62, points, readings: []});
  return points.length;
})()"""


async def sweeps(cdp, base, out):
    print("Sweeps page")
    await open_page(cdp, base, "/sweeps", "typeof sweepZoom === 'object' && typeof onResult === 'function'")
    await cdp.js("{ const a = document.getElementById('sw-axis'); a.value = 'gen'; a.dispatchEvent(new Event('change')); }")
    await cdp.js(SWEEPS_RESULT)
    await cdp.frames()
    shown = await cdp.js("plots.filter(i => i.plot.visible).map(i => i.q).join(',')")
    ids = await cdp.js("plots.filter(i => ['zoom', 'undo', 'home'].every(p => document.getElementById('sw-c-' + i.q + '-' + p)))"
                       ".length + ' of ' + plots.length")
    check("Zoom, Undo and Home in every plot's heading", ids.split(" of ")[0] == ids.split(" of ")[1], ids)
    gain = "plots.find(i => i.q === 'gain').plot"
    g, px, py = await zoom_rect(cdp, gain, "sw-c-gain", 0.50, 0.95, 0.10, 0.80)
    nx, ny = expected_view(g, px, py)
    sz = json.loads(await cdp.js("JSON.stringify({x: sweepZoom.x, y: %s.zoom.yView, others: plots.filter(i => i.q !== 'gain'"
                                 " && i.plot.visible && i.geom && i.geom.hits).map(i => [i.geom.x0, i.geom.x1])})" % gain))
    check("gain: the rectangle became its view", sz["x"] is not None and sz["y"] is not None, json.dumps(sz)[:300])
    if sz["x"] and sz["y"]:
        check_close("gain: x view's ends against the rectangle's, px", px_error(g, "x", sz["x"], nx), 0, 1.0)
        check_close("gain: y view's ends against the rectangle's, px", px_error(g, "y", sz["y"], ny), 0, 1.0)
        check_close("the other plots shown drawn over the shared x view (largest difference, dB)",
                    max(max(abs(o[0] - sz["x"][0]), abs(o[1] - sz["x"][1])) for o in sz["others"]) if sz["others"]
                    else math.inf, 0, 1e-9)
    await cdp.shot(out / "sweeps_01_zoomed.png")
    print(f"  (plots shown: {shown})")
    # another quantity on the x axis drops the shared x view
    await cdp.js("{ const a = document.getElementById('sw-axis'); a.value = 'recv'; a.dispatchEvent(new Event('change')); }")
    await cdp.frames()
    check("another quantity on x drops the shared x view", await cdp.js("sweepZoom.x === null"))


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
        for page_check in (fra, filters, editor, impedance, calibration, sweeps):
            await page_check(cdp, base, out)
            check("no uncaught exception in the page", not cdp.exceptions, "; ".join(cdp.exceptions[:5]))
            cdp.exceptions.clear()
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
