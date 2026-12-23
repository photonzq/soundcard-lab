"""Renders the Nyquist pop-up of the FRA page and of the Impedance page (nyquist_popup.js; interfaces.md, Section 9.12;
framework_plan.md, Section 144.7) in a headless Microsoft Edge, without an engine or a gateway, so that the pop-up can
be looked at and what it draws, reads and keeps checked. Nothing plays sound.

The check serves the page files itself (frontend/web) with a WebSocket of its own. To the FRA page it sends a state with
an input and an output, then two stepped measurements made up here: run 1, a second-order low-pass of gain 0.02, 1 kHz
and Q 2, without a reference; run 2, picked last, one of gain 0.015, 1.2 kHz and Q 1.5 with a reference input, its H2
0.42 dB above H1 and 2 degrees ahead. Both are far below 1, as the E2x2's loop of Figure 423 is. A new measurement is
shown alone, so the check shows run 1 again as a click in the history's list does, and picks run 2 last again. On the
FRA page it then clicks Nyquist… and reads: the dialog, not modal, with its title bar; the Range list; three curves; the
view fitted to the curves on equal scales; the views holding the unit circle and of ±5; the critical point at -1 and,
with Loop margins on Unstable at 0°, at +1; the pointer moving the page's cursor and the readout with it, the magnitude
plot's readout at the same frequency, and leaving; the colour scale of viridis and of magma at the scale's top; Escape
and Close; and the Range, the colour switch and the map kept across a reload. The Impedance page is given a made-up
loudspeaker-like sweep through its showResult and a T/S fit's curve, as zoom_render_check.py gives it its sweep; there
it reads the dialog without a Range list, the view on equal scales, the curves with Uncorrected off and on, the readout
against the Complex plane panel's, and a click pinning the cursor through the pointer leaving, then releasing it. On
both pages it first checks that the heading holding the button stays on one line, without overflowing, in windows 1280
and 1600 px wide. Screenshots of each pop-up with and without the colours go to a new temporary folder, or --out. Edge
runs with a fresh temporary profile on ports of the check's own, and is stopped at the end.

    python frontend/checks/nyquist_popup_render_check.py [--out DIR]"""
import argparse
import asyncio
import base64
import json
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from aiohttp import ClientSession, WSMsgType, web

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from page_render_check import EDGE, stop_edge  # noqa: E402
from scm_client import programs  # noqa: E402
from zoom_render_check import IMPEDANCE_RESULT, Cdp, free_port, open_page  # noqa: E402

WEB = FRONTEND / "web"
RATE = 48000
FAILED = []


def check(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}{': ' + detail if detail else ''}")


def check_close(name, value, reference, tolerance):
    """A number against its reference: the value, the reference, the difference and the tolerance, printed."""
    error = abs(value - reference) if value is not None else float("inf")
    check(name, error <= tolerance, f"value {value}, reference {reference}, error {error:.3g}, tolerance {tolerance:.3g}")


# ---- the made-up measurements of the FRA page --------------------------------------------------------------------------

F = np.geomspace(10.0, 100e3, 41)  # 10 points per decade


def second_order(k, f0, q):
    """A second-order low-pass, H = k / (1 + j (f/f0)/q - (f/f0)^2), as gain in dB and phase in degrees."""
    s = 1j * F / f0
    h = k / (1 + s / q + s * s)
    return 20 * np.log10(np.abs(h)), np.degrees(np.angle(h))


def fra_result(run, rows, reference):
    return {"type": "fra_result", "run": run, "method": "stepped", "output": 0, "response": 0, "reference": reference,
            "normalized": False, "level_dbfs": -20, "settle_ms": 70, "dwell_ms": 240, "sample_rate": RATE,
            "rows": [[round(float(v), 6) for v in row] for row in rows]}


DB_A, DEG_A = second_order(0.02, 1000.0, 2.0)
DB_B, DEG_B = second_order(0.015, 1200.0, 1.5)
RESULT_A = fra_result(1, [F, DB_A, DEG_A], -1)
RESULT_B = fra_result(2, [F, DB_B, DEG_B, DB_B + 0.42, DEG_B + 2.0, np.ones_like(F)], 1)


def stream(direction):
    return {"direction": direction, "device": "Speakers (stand-in)" if direction == "output" else "Microphone (stand-in)",
            "state": "running", "share_mode": "shared", "wait_mode": "event", "rate": RATE, "channels": 2,
            "format": "float32", "buffer_frames": 480, "measured_rate_hz": RATE, "session": 1, "counters": {},
            "processing": {"mode": "shared", "raw_active": False}}


STATE = {"type": "state", "status": "running", "level": "ok", "engine": {"pid": 100}, "fra_available": True,
         "fra_phase": "idle", "input": stream("input"), "output": stream("output"), "filter": {"active": False},
         "fra_out": {"outputs": 1, "playing": False, "shared": {}}}


def make_app(feed):
    """The pages at /fra and /impedance, their files under /static/, an empty theme, and a WebSocket that sends what
    feed holds when a page connects (the FRA page's state and measurements; nothing for the Impedance page)."""
    async def ws_handler(request):
        ws = web.WebSocketResponse(max_msg_size=64 * 1024 * 1024)
        await ws.prepare(request)
        for m in feed:
            await ws.send_str(json.dumps(m))
            await asyncio.sleep(0.3)
        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
        return ws

    app = web.Application()
    app.router.add_get("/fra", lambda r: web.FileResponse(WEB / "fra.html"))
    app.router.add_get("/impedance", lambda r: web.FileResponse(WEB / "impedance.html"))
    app.router.add_get("/theme.css", lambda r: web.Response(text="", content_type="text/css"))
    app.router.add_get("/favicon.ico", lambda r: web.Response(status=204))
    app.router.add_get("/ws", ws_handler)
    app.router.add_static("/static/", WEB)
    return app


# ---- page scripts read by the check --------------------------------------------------------------------------------------

# The pop-up's view as drawn last, its plot area and the canvas's place, from the page's nyquistUi.
VIEW_JS = """(() => { const P = nyquistUi.plot, L = P.zoom.last, r = P.canvas.getBoundingClientRect();
  return {x: L ? L.x : null, y: L ? L.y : null, pw: P.pw, ph: P.ph, ml: P.m.l, mt: P.m.t, mr: P.m.r,
          left: r.left, top: r.top, dpr: P.dpr}; })()"""

# Every point of the curves drawn and the main curve's point k on the screen (CSS pixels), from the page's own curves.
POINTS_JS = """(k => { const P = nyquistUi.plot, L = P.zoom.last, r = P.canvas.getBoundingClientRect();
  const cs = nyquistCurves(), main = cs.find(c => c.main);
  const all = cs.flatMap(c => c.re.map((x, i) => [x, c.im[i]])).filter(([x, y]) => Number.isFinite(x) && Number.isFinite(y));
  const X = x => r.left + P.m.l + (x - L.x[0]) / (L.x[1] - L.x[0]) * P.pw;
  const Y = y => r.top + P.m.t + (L.y[1] - y) / (L.y[1] - L.y[0]) * P.ph;
  return {n: cs.length, xs: all.map(p => p[0]), ys: all.map(p => p[1]),
          at: k === null ? null : {x: X(main.re[k]), y: Y(main.im[k])}}; })"""

# The colour of a pixel of the pop-up's canvas at CSS pixels (x, y) from the canvas's corner, as [r, g, b].
PIXEL_JS = """((x, y) => { const P = nyquistUi.plot, c = P.canvas.getContext('2d');
  const d = c.getImageData(Math.round(x * P.dpr), Math.round(y * P.dpr), 1, 1).data; return [d[0], d[1], d[2]]; })"""

# A CSS colour as [r, g, b], through a canvas of one pixel.
RGB_JS = """(css => { const c = document.createElement('canvas'); c.width = c.height = 1; const x = c.getContext('2d');
  x.fillStyle = css; x.fillRect(0, 0, 1, 1); const d = x.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2]]; })"""


def near(a, b, tol=3):
    return a is not None and b is not None and all(abs(p - q) <= tol for p, q in zip(a, b))


async def view(cdp):
    return await cdp.js(VIEW_JS)


async def pixel_at(cdp, x, y):
    return await cdp.js(f"{PIXEL_JS}({x}, {y})")


async def shot(cdp, dialog_id, path):
    box = json.loads(await cdp.js(f"JSON.stringify(document.getElementById('{dialog_id}').getBoundingClientRect())"))
    r = await cdp.call("Page.captureScreenshot", format="png",
                       clip={"x": box["x"] - 6, "y": box["y"] - 6, "width": box["width"] + 12,
                             "height": box["height"] + 12, "scale": 1})
    Path(path).write_bytes(base64.b64decode(r["data"]))
    print(f"  screenshot {path}")


async def click_at(cdp, x, y):
    await cdp.mouse("mouseMoved", x, y)
    await cdp.mouse("mousePressed", x, y, 1)
    await cdp.mouse("mouseReleased", x, y)


async def click_element(cdp, element_id):
    box = await cdp.js(f"(() => {{ const e = document.getElementById('{element_id}'); e.scrollIntoView({{block: 'center'}});"
                       " const r = e.getBoundingClientRect(); return {x: r.left + r.width / 2, y: r.top + r.height / 2}; })()")
    await click_at(cdp, box["x"], box["y"])


async def set_value(cdp, element_id, value):
    if isinstance(value, bool):
        expr = f"e.checked = {str(value).lower()}"
    else:
        expr = f"e.value = {json.dumps(value)}"
    await cdp.js(f"(() => {{ const e = document.getElementById('{element_id}'); {expr}; "
                 "e.dispatchEvent(new Event('change')); return true; })()")
    await cdp.frames()


async def heading_fits(cdp, head, button):
    """The button inside its heading, which stays on one line (one row of controls, under 40 px high) and holds its
    parts without overflowing, in a window of 1600 by 1000 pixels and of 1280 by 800, the smallest the pages' render
    checks take."""
    for width, height in ((1280, 800), (1600, 1000)):
        await cdp.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1,
                       mobile=False)
        await cdp.frames()
        g = await cdp.js(f"(() => {{ const e = document.querySelector('{head}'), h = e.getBoundingClientRect(), "
                         f"b = document.getElementById('{button}').getBoundingClientRect(); "
                         "return {hl: h.left, hr: h.right, hh: h.height, bl: b.left, br: b.right, "
                         "over: e.scrollWidth - e.clientWidth}; })()")
        check(f"  at {width} px: the button inside the heading, which stays on one line without overflowing",
              g["bl"] >= g["hl"] and g["br"] <= g["hr"] + 0.5 and g["hh"] < 40 and g["over"] <= 0, json.dumps(g))


def equal_scales(v):
    return abs((v["x"][1] - v["x"][0]) / v["pw"] - (v["y"][1] - v["y"][0]) / v["ph"]) <= \
        1e-9 * (v["x"][1] - v["x"][0]) / v["pw"]


async def scale_top(cdp, v):
    """The colour scale's top pixel: the bar right of the plot area, 14 px clear of it, 10 px wide."""
    return await pixel_at(cdp, v["ml"] + v["pw"] + 19, v["mt"] + 2)


# ---- the FRA page --------------------------------------------------------------------------------------------------------

async def fra(cdp, base, out, feed):
    print("FRA page")
    feed[:] = [STATE, RESULT_A, RESULT_B]
    await open_page(cdp, base, "/fra", "document.readyState === 'complete' && typeof nyquistUi === 'object' && "
                    "FraHistory.list().length >= 2 && !!result")
    # a new measurement is shown alone (fra_history.js): run 1 shown again, run 2 hidden and shown, so picked last
    await cdp.js("(() => { const [a, b] = [1, 2].map(n => FraHistory.list().find(e => e.result.run === n)); "
                 "FraHistory.toggle(a.id); FraHistory.toggle(b.id); FraHistory.toggle(b.id); return true; })()")
    await cdp.frames()
    check("no JavaScript errors while the page loads and takes the two measurements", not cdp.exceptions,
          "; ".join(cdp.exceptions[:3]))
    where = await cdp.js("!!document.querySelector('#fra-phase-panel .plot-head .fra-phase-controls #fra-nyquist-open')")
    check("Nyquist… in the phase plot's heading, beside the Loop plot list", where is True)
    await heading_fits(cdp, "#fra-phase-panel > .plot-head", "fra-nyquist-open")
    await cdp.shot(out / "nyquist_fra_0_heading.png", "#fra-phase-panel > .plot-head")
    await click_element(cdp, "fra-nyquist-open")
    await cdp.frames()
    st = await cdp.js("(() => { const d = document.getElementById('fra-nyq-dialog'); return {open: d.open, "
                      "modal: d.matches(':modal'), bar: !!d.querySelector(':scope > h2.dlg-bar'), "
                      "close: !!d.querySelector(':scope > h2.dlg-bar > button.dlg-close'), "
                      "ranges: [...document.getElementById('fra-nyq-range').options].map(o => o.text), "
                      "range: document.getElementById('fra-nyq-range').value, "
                      "mapOff: document.getElementById('fra-nyq-map').disabled}; })()")
    check("the button opens the pop-up, not modal, with its title bar and close glyph",
          st["open"] and not st["modal"] and st["bar"] and st["close"], json.dumps(st))
    check("the Range list: fitted to the curves first, then the unit circle, ±2, ±5, ±20",
          st["ranges"] == ["Fitted to the curves", "Holding the unit circle", "±2", "±5", "±20"] and
          st["range"] == "curves", json.dumps(st["ranges"]))
    check("the colour map's list greyed while Colour by frequency is off", st["mapOff"] is True)
    pts = await cdp.js(f"{POINTS_JS}(null)")
    check("three curves: run 1's H1, then run 2's H1 and H2", pts["n"] == 3, str(pts["n"]))
    v = await view(cdp)
    check("the view fitted to the curves, on equal scales", equal_scales(v), json.dumps(v))
    xs, ys = pts["xs"], pts["ys"]
    fill = max((max(xs) - min(xs)) / (v["x"][1] - v["x"][0]), (max(ys) - min(ys)) / (v["y"][1] - v["y"][0]))
    check_close("  the curves fill it to a tenth of the side that sets the scale (span over width)", fill, 1 / 1.1, 1e-9)
    check("  every point inside it", min(xs) > v["x"][0] and max(xs) < v["x"][1] and min(ys) > v["y"][0] and
          max(ys) < v["y"][1])
    await shot(cdp, "fra-nyq-dialog", out / "nyquist_fra_1_fitted.png")
    # the pointer: the page's cursor at the nearest point of run 2's H1, the readout and the magnitude plot's with it
    k = int(np.argmin(np.abs(F - 1200.0)))
    at = (await cdp.js(f"{POINTS_JS}({k})"))["at"]
    await cdp.mouse("mouseMoved", at["x"], at["y"])
    await cdp.frames()
    got = await cdp.js("({cursor, popup: document.getElementById('fra-nyq-readout').textContent, "
                       "mag: document.getElementById('fra-magnitude-cursor').textContent})")
    check(f"the pointer on point {k} of run 2's H1 moves the page's cursor there", got["cursor"] == k, json.dumps(got))
    freq = got["popup"].split(", Re ")[0].split(" H1 ")[-1] if ", Re " in got["popup"] else "?"
    check("  the readout: run 2's number, H1, the frequency, Re and Im in FS/FS, the gain and the phase",
          got["popup"].startswith("#") and " H1 " in got["popup"] and " FS/FS, " in got["popup"] and
          " dB, " in got["popup"] and got["popup"].endswith("°"), got["popup"])
    check("  the magnitude plot's readout at the same frequency", got["mag"].startswith(freq), f"{freq} / {got['mag']}")
    await cdp.mouse("mouseMoved", 3, 3)
    await cdp.frames()
    got = await cdp.js("({cursor, popup: document.getElementById('fra-nyq-readout').textContent})")
    check("the pointer leaving: no cursor, the readout empty", got["cursor"] is None and got["popup"] == "",
          json.dumps(got))
    # the views about the origin and the critical point
    await set_value(cdp, "fra-nyq-range", "circle")
    v = await view(cdp)
    half = min(v["x"][1] - v["x"][0], v["y"][1] - v["y"][0]) / 2
    check_close("Holding the unit circle: half-width 2 on the shorter side (1.1 times 1.2, rounded up)", half, 2, 1e-12)
    check("  about the origin, on equal scales", abs(v["x"][0] + v["x"][1]) < 1e-12 and equal_scales(v))
    error = await cdp.js(f"{RGB_JS}(cssVar('--error'))")

    async def cross(x):  # the critical mark's horizontal arm, 3 px right of its centre on the real axis
        w = await view(cdp)
        px = w["ml"] + (x - w["x"][0]) / (w["x"][1] - w["x"][0]) * w["pw"]
        py = w["mt"] + (w["y"][1] - 0) / (w["y"][1] - w["y"][0]) * w["ph"]
        return await pixel_at(cdp, px + 3, py)

    await set_value(cdp, "fra-margins", "-180")
    at_m1, at_p1 = await cross(-1), await cross(1)
    check("Loop margins Unstable at -180°: the critical point at -1, none at +1", near(at_m1, error) and
          not near(at_p1, error), f"{at_m1} {at_p1}, error colour {error}")
    await set_value(cdp, "fra-margins", "0")
    at_m1, at_p1 = await cross(-1), await cross(1)
    check("Unstable at 0°: the critical point at +1, none at -1", near(at_p1, error) and not near(at_m1, error),
          f"{at_m1} {at_p1}")
    await shot(cdp, "fra-nyq-dialog", out / "nyquist_fra_2_unit_circle.png")
    await set_value(cdp, "fra-margins", "off")
    await set_value(cdp, "fra-nyq-range", "5")
    v = await view(cdp)
    check_close("±5: half-width 5 on the shorter side", min(v["x"][1] - v["x"][0], v["y"][1] - v["y"][0]) / 2, 5, 1e-12)
    # the colours by frequency, their scale beside the plot
    await set_value(cdp, "fra-nyq-range", "curves")
    await click_element(cdp, "fra-nyq-colour")
    await cdp.frames()
    v = await view(cdp)
    st = await cdp.js("({on: document.getElementById('fra-nyq-colour').checked, "
                      "mapOn: !document.getElementById('fra-nyq-map').disabled})")
    check("Colour by frequency ticked: the map's list enabled, the right margin made room for the scale",
          st["on"] and st["mapOn"] and v["mr"] == 84, json.dumps(dict(st, mr=v["mr"])))
    for name in ("viridis", "magma"):
        await set_value(cdp, "fra-nyq-map", name)
        v = await view(cdp)
        top = await scale_top(cdp, v)
        want = await cdp.js(f"{RGB_JS}(NyquistPopup.mapColour('{name}', 63.5 / 64))")
        check(f"  the scale's top in {name}'s colour of the highest frequency", near(top, want), f"{top} / {want}")
    check("  the curves still on equal scales with the narrower area", equal_scales(v))
    await shot(cdp, "fra-nyq-dialog", out / "nyquist_fra_3_colour.png")
    # Escape and Close shut it
    await cdp.key("Escape")
    check("Escape closes the pop-up", await cdp.js("document.getElementById('fra-nyq-dialog').open") is False)
    await click_element(cdp, "fra-nyquist-open")
    await click_element(cdp, "fra-nyq-close")
    check("Close closes it", await cdp.js("document.getElementById('fra-nyq-dialog').open") is False)
    # the Range, the switch and the map kept across a reload (data-persist, header.js)
    await set_value(cdp, "fra-nyq-range", "5")
    await open_page(cdp, base, "/fra", "document.readyState === 'complete' && typeof nyquistUi === 'object'")
    kept = await cdp.js("({range: document.getElementById('fra-nyq-range').value, "
                        "colour: document.getElementById('fra-nyq-colour').checked, "
                        "map: document.getElementById('fra-nyq-map').value})")
    check("after a reload: Range ±5, Colour by frequency ticked, magma", kept == {"range": "5", "colour": True,
          "map": "magma"}, json.dumps(kept))
    await cdp.js("Object.keys(localStorage).filter(k => k.includes('fra-nyq-')).forEach(k => localStorage.removeItem(k))")
    check("no JavaScript errors on the FRA page", not cdp.exceptions, "; ".join(cdp.exceptions[:3]))


# ---- the Impedance page --------------------------------------------------------------------------------------------------

# The T/S fit's curve beside the made-up sweep: the same model with the resonance 3 % lower, as the fit's |Z| and phase.
TS_FIT = """(() => {
  const n = 60, f = Array.from({length: n}, (_, k) => 20 * Math.pow(1000, k / (n - 1)));
  const z = f.map(x => { const w = 2 * Math.PI * x, u = 3 * (x / 58.2 - 58.2 / x), d = 1 + u * u;
    return [6 + 30 / d, w * 0.5e-3 - 30 * u / d]; });
  ts = {result: {ok: true, fit_f: f, fit_abs: z.map(([a, b]) => Math.hypot(a, b)),
                 fit_phase_deg: z.map(([a, b]) => Math.atan2(b, a) * 180 / Math.PI)}};
  const box = document.getElementById('imp-ts-overlay'); box.checked = true; box.dispatchEvent(new Event('change'));
  return n; })()"""


# A T/S fit's curve made to test the dashes: 400 points along Im Z = 60 ohm from Re Z = 40 to 70 ohm, well under 1 px
# apart, in a part of the plane no other curve reaches.
DENSE_FIT = """(() => {
  const n = 400, f = Array.from({length: n}, (_, k) => 20 * Math.pow(1000, k / (n - 1)));
  const re = f.map((_, k) => 40 + 30 * k / (n - 1));
  ts = {result: {ok: true, fit_f: f, fit_abs: re.map(x => Math.hypot(x, 60)),
                 fit_phase_deg: re.map(x => Math.atan2(60, x) * 180 / Math.PI)}};
  redraw(); return n; })()"""

# The gaps (runs of at least 3 pixels like the white plot area) along the row of Im = y between Re = xa and xb.
GAPS_JS = """((xa, xb, yv) => { const P = nyquistUi.plot, L = P.zoom.last, c = P.canvas.getContext('2d');
  const X = x => P.m.l + (x - L.x[0]) / (L.x[1] - L.x[0]) * P.pw;
  const Y = y => P.m.t + (L.y[1] - y) / (L.y[1] - L.y[0]) * P.ph;
  const x0 = Math.round(X(xa) * P.dpr), x1 = Math.round(X(xb) * P.dpr), y = Math.round(Y(yv) * P.dpr);
  const d = c.getImageData(x0, y, x1 - x0, 1).data;
  let gaps = 0, run = 0;
  for (let i = 0; i < d.length; i += 4) {
    if (765 - d[i] - d[i + 1] - d[i + 2] > 60) { if (run >= 3) gaps++; run = 0; } else run++;
  }
  return gaps; })"""


async def impedance(cdp, base, out, feed):
    print("Impedance page")
    feed[:] = []
    await open_page(cdp, base, "/impedance", "document.readyState === 'complete' && typeof nyquistUi === 'object' && "
                    "typeof showResult === 'function'")
    await cdp.js(IMPEDANCE_RESULT)
    await cdp.js(TS_FIT)
    await cdp.frames()
    where = await cdp.js("!!document.querySelector('.plot-head #imp-nyquist-open') && "
                         "!!document.getElementById('imp-nyquist').closest('.panel').querySelector('#imp-nyquist-open')")
    check("Nyquist… in the Complex plane panel's heading", where is True)
    await heading_fits(cdp, ".panel:has(#imp-nyquist) > .plot-head", "imp-nyquist-open")
    await cdp.shot(out / "nyquist_impedance_0_heading.png", ".panel:has(#imp-nyquist) > .plot-head")
    await click_element(cdp, "imp-nyquist-open")
    await cdp.frames()
    st = await cdp.js("(() => { const d = document.getElementById('imp-nyq-dialog'); return {open: d.open, "
                      "modal: d.matches(':modal'), bar: !!d.querySelector(':scope > h2.dlg-bar'), "
                      "range: !!document.getElementById('imp-nyq-range')}; })()")
    check("the button opens the pop-up, not modal, with its title bar, without a Range list",
          st["open"] and not st["modal"] and st["bar"] and not st["range"], json.dumps(st))
    pts = await cdp.js(f"{POINTS_JS}(null)")
    check("Uncorrected off, the T/S overlay ticked: the fit's curve and the corrected impedance", pts["n"] == 2,
          str(pts["n"]))
    v = await view(cdp)
    check("the view fitted to the curves, on equal scales", equal_scales(v), json.dumps(v))
    xs, ys = pts["xs"], pts["ys"]
    check("  every point inside it", min(xs) > v["x"][0] and max(xs) < v["x"][1] and min(ys) > v["y"][0] and
          max(ys) < v["y"][1])
    await set_value(cdp, "imp-show-raw", True)
    pts = await cdp.js(f"{POINTS_JS}(null)")
    check("Uncorrected ticked: its curve too", pts["n"] == 3, str(pts["n"]))
    await shot(cdp, "imp-nyq-dialog", out / "nyquist_impedance_1.png")
    # the pointer, the readout against the panel's, a click pinning the cursor through the pointer leaving
    k = 30
    at = (await cdp.js(f"{POINTS_JS}({k})"))["at"]
    await cdp.mouse("mouseMoved", at["x"], at["y"])
    await cdp.frames()
    got = await cdp.js("({cursor, pinned, popup: document.getElementById('imp-nyq-readout').textContent, "
                       "panel: document.getElementById('imp-nyquist-cursor').textContent})")
    check(f"the pointer on point {k} moves the page's cursor there", got["cursor"] == k, json.dumps(got))
    check("  the readout as the Complex plane panel's", got["popup"] == got["panel"] and " j" in got["popup"],
          f"{got['popup']} / {got['panel']}")
    await click_at(cdp, at["x"], at["y"])
    await cdp.mouse("mouseMoved", 3, 3)
    await cdp.frames()
    got = await cdp.js("({cursor, pinned, popup: document.getElementById('imp-nyq-readout').textContent})")
    check("a click pins the cursor: it stays when the pointer leaves", got["pinned"] is True and got["cursor"] == k and
          got["popup"] != "", json.dumps(got))
    await click_at(cdp, at["x"], at["y"])
    check("another click releases it", await cdp.js("pinned") is False)
    await cdp.mouse("mouseMoved", 3, 3)
    await click_element(cdp, "imp-nyq-colour")
    await cdp.frames()
    v = await view(cdp)
    top = await scale_top(cdp, v)
    want = await cdp.js(f"{RGB_JS}(NyquistPopup.mapColour(document.getElementById('imp-nyq-map').value, 63.5 / 64))")
    check("Colour by frequency: the scale beside the plot", v["mr"] == 84 and near(top, want), f"{top} / {want}")
    await shot(cdp, "imp-nyq-dialog", out / "nyquist_impedance_2_colour.png")
    # a dashed curve whose points lie closer than one dash and gap keeps its dashes in colour (lineDashOffset)
    await cdp.js(DENSE_FIT)
    await cdp.frames()
    gaps = await cdp.js(f"{GAPS_JS}(42, 68, 60)")
    check("a dashed curve of 400 points under 1 px apart keeps its dashes with the colours (gaps over 26 ohm)",
          gaps >= 8, f"{gaps} gaps")
    await shot(cdp, "imp-nyq-dialog", out / "nyquist_impedance_3_dense_dashes.png")
    await cdp.key("Escape")
    check("Escape closes the pop-up", await cdp.js("document.getElementById('imp-nyq-dialog').open") is False)
    await cdp.js("Object.keys(localStorage).filter(k => k.includes('imp-nyq-')).forEach(k => localStorage.removeItem(k))")
    check("no JavaScript errors on the Impedance page", not cdp.exceptions, "; ".join(cdp.exceptions[:3]))


async def run(args, out):
    feed = []
    runner = web.AppRunner(make_app(feed))
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", args.port).start()
    try:
        async with ClientSession() as http:
            t0 = time.monotonic()
            while True:
                try:
                    targets = await (await http.get(f"http://127.0.0.1:{args.cdp_port}/json/list")).json()
                    target = next(t for t in targets if t.get("type") == "page")
                    break
                except (OSError, StopIteration, ValueError):
                    if time.monotonic() - t0 > 20:
                        raise
                    await asyncio.sleep(0.3)
            ws = await http.ws_connect(target["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
            cdp = Cdp(ws)
            task = asyncio.create_task(cdp.pump())
            for domain in ("Runtime", "Log", "Page"):
                await cdp.call(f"{domain}.enable")
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1,
                           mobile=False)
            await cdp.call("Page.bringToFront")
            base = f"http://127.0.0.1:{args.port}"
            await fra(cdp, base, out, feed)
            await impedance(cdp, base, out, feed)
            task.cancel()
            await ws.close()
    finally:
        await runner.cleanup()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="folder for the screenshots (default: a new temporary folder)")
    args = ap.parse_args()
    # ports of the check's own, so that another check's server or browser on fixed ports is never reached
    args.port = free_port(random.randint(20000, 29999))
    args.cdp_port = free_port(random.randint(30000, 39999))
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-nyquist-"))
    out.mkdir(parents=True, exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    print(f"screenshots in {out}")
    edge = subprocess.Popen([str(EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1600,1000", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run(args, out))
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
