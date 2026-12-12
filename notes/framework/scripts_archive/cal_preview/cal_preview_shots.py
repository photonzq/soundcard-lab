"""The Calibration page's curve preview rendered (interfaces.md, Section 22.5), in the headless Microsoft Edge and plain
file server of knob_shots.py (no gateway, no engine): the page is given a stand-in state with two inputs, input 1
holding a microphone curve without phase, and its calibration_view; then a preview of an FRA loopback curve on input 2,
with gain and phase, is opened, shown under each Show choice, replaced by a preview whose equaliser could not be
designed, and closed. Before, during and after the preview it records every element's box in the page, and reports
the elements that moved or changed size: none may (the preview line and the small curves keep their room). Writes
screenshots of the curves panel and of the plot, and prints the page's JavaScript errors (the refused WebSocket
connection is expected). The data are stand-ins shaped like a first-order high-pass and low-pass loopback and REW's
example microphone file, not a measurement.

Usage: python cal_preview_shots.py <repository root> <out dir>"""
import asyncio
import json
import math
import sys
from pathlib import Path

sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2]]
sys.path.insert(0, sys.argv[1] + "/notes/framework/scripts_archive/knob")
import knob_shots as ks  # noqa: E402
from aiohttp import web  # noqa: E402

REPO = Path(sys.argv[1])
OUT = Path(sys.argv[2])
FS = 48000.0
F = [10.0 * (0.45 * FS / 10.0) ** (i / 199) for i in range(200)]  # the view's grid (calibration.cpp, view_grid)
REW = [(20, -15.38), (50, -3.69), (100, -1.34), (200, -0.62), (500, -0.26), (1000, 0.0), (2000, 1.80), (5000, 3.95),
       (10000, -0.71), (20000, -6.28)]


def interp_log(points, f):
    """Linear in log f between the points, the end values held (np.interp of the gateway)."""
    lf = math.log10(f)
    xs = [math.log10(p[0]) for p in points]
    if lf <= xs[0]:
        return points[0][1]
    if lf >= xs[-1]:
        return points[-1][1]
    for k in range(len(xs) - 1):
        if xs[k] <= lf <= xs[k + 1]:
            u = (lf - xs[k]) / (xs[k + 1] - xs[k])
            return points[k][1] + u * (points[k + 1][1] - points[k][1])
    return points[-1][1]


def wrap(d):
    w = math.fmod(d + 180.0, 360.0)
    if w <= 0:
        w += 360.0
    return w - 180.0


def traces(gain, phase, lo, hi, residual=0.03):
    """The traces of one curve on the grid, as calibration_view gives them: the curve within [lo, hi], a target that
    tapers to 0 dB over a third of an octave outside it, an equaliser that follows the target with a small ripple, and
    the result; the phase where the curve has it."""
    out = {k: [] for k in ("f", "target_db", "realised_db", "response_db", "compensated_db", "response_deg",
                           "realised_deg", "compensated_deg")}
    for i, f in enumerate(F):
        inside = lo <= f <= hi
        g = gain(f)
        below = max(0.0, min(1.0, math.log2(lo / f) * 3))
        above = max(0.0, min(1.0, math.log2(f / hi) * 3))
        w = 0.5 * (1 + math.cos(math.pi * max(below, above)))
        t = -g * w
        r = t + residual * math.sin(i / 7.0)
        out["f"].append(round(f, 3))
        out["target_db"].append(round(t, 4))
        out["realised_db"].append(round(r, 4))
        out["response_db"].append(round(g, 4) if inside else None)
        out["compensated_db"].append(round(g + r, 4) if inside else None)
        p = phase(f) if phase else None
        rp = -0.95 * phase(f) if phase else -8.0 * math.sin(math.log10(f))  # a minimum-phase equaliser undoes most of it
        out["realised_deg"].append(round(wrap(rp), 2))
        out["response_deg"].append(round(wrap(p), 2) if (p is not None and inside) else None)
        out["compensated_deg"].append(round(wrap(p + rp), 2) if (p is not None and inside) else None)
    return out


def loopback_gain(f):
    h = complex(0, f / 15.0) / complex(1, f / 15.0) / complex(1, f / 40000.0)
    h1k = complex(0, 1000 / 15.0) / complex(1, 1000 / 15.0) / complex(1, 1000 / 40000.0)
    return 20 * math.log10(abs(h) / abs(h1k))


def loopback_phase(f):
    h = complex(0, f / 15.0) / complex(1, f / 15.0) / complex(1, f / 40000.0)
    return math.degrees(math.atan2(h.imag, h.real))


STATE = {
    "type": "state", "level": "ok", "status": "running",
    "input": {"channels": 2, "volume": {"known": True, "db": 0.0, "mute": False}},
    "output": {"channels": 2, "volume": {"known": True, "db": 0.0, "mute": False}},
    "calibration": {
        "name": "bench", "note": "", "f_cal_hz": 1000, "instruments": "", "files": ["bench"], "unsaved": False,
        "outputs": [], "inputs": [{"channel": 0, "k_v_per_fs": None, "fs_spl_db": 120.0, "curve": {
            "source": "mic", "file": "rew.cal", "points": 10, "f_lo": 20, "f_hi": 20000, "range_rule": "taper",
            "boost_limit_db": None, "biquads": 9, "max_error_db": 0.071, "fs": FS}}],
        "compensation": {"on": True, "tolerance_db": 0.1, "loaded": [0]},
        "volume_ok": True, "volume_message": "", "message": "",
        "messages": {p: {"text": "", "level": "ok", "channel": None}
                     for p in ("file", "outputs", "inputs", "spl", "curves", "compensation")},
        "reading": None, "devices": {}},
}
VIEW = {"type": "calibration_view", "fs": FS, "inputs": [dict(channel=0, curve_f=[p[0] for p in REW],
                                                               curve_db=[p[1] for p in REW],
                                                               **traces(lambda f: interp_log(REW, f), None, 20, 20000))]}
PREVIEW = dict(type="calibration_preview", input=1, source="loopback", file="FRA run 12", run=12, points=301, f_lo=20,
               f_hi=20000, range_rule="taper", boost_limit_db=None, biquads=6, max_error_db=0.081, design_error=None,
               note="", **traces(loopback_gain, loopback_phase, 20, 20000, residual=0.02))

# every element of the page with a box, but the key's names and the small curves' lines, which come and go inside
# boxes of fixed size (the key's line and the 64 x 20 px curve boxes, both measured themselves)
BOXES_JS = """JSON.stringify([...document.querySelectorAll('main *')]
    .filter(e => e.getClientRects().length && !e.closest('#cal-plot-info > *, .cal-thumb > *'))
    .map(e => { const r = e.getBoundingClientRect();
                return [e.id || e.tagName + ':' + (e.className || ''), Math.round(r.x * 2) / 2, Math.round(r.y * 2) / 2,
                        Math.round(r.width * 2) / 2, Math.round(r.height * 2) / 2]; }))"""


def moved(a, b):
    """The elements whose box differs (by position in the document order, which a preview does not change)."""
    if len(a) != len(b):
        return [f"element count {len(a)} -> {len(b)}"]
    return [f"{x[0]}: {x[1:]} -> {y[1:]}" for x, y in zip(a, b) if x[1:] != y[1:]]


async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/calibration")
        cdp, ws, task = await ks.page(http, "/calibration")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1200, deviceScaleFactor=1, mobile=False)
        errors = []

        async def js(code):
            r = await cdp.js("(() => { try { " + code + "; return 'ok'; } catch (e) { return 'error: ' + e; } })()")
            if r != "ok":
                errors.append(r)
            return r

        await js(f"state = {json.dumps(STATE)}; render()")
        await js(f"view = {json.dumps(VIEW)}; drawThumbs(); requestDraw()")
        await asyncio.sleep(0.6)
        before = json.loads(await cdp.js(BOXES_JS))
        thumb0 = await cdp.js("document.getElementById('cal-thumb-0').querySelector('title')?.textContent || '(none)'")
        print(f"small curve of input 1: {thumb0}")

        # a preview of input 2's loopback curve
        await js(f"pending = {{input: 1, src: {{from: 'fra'}}}}; preview = {{input: 1, src: pending.src, "
                 f"data: {json.dumps(PREVIEW)}}}; showPreview(); requestDraw()")
        await asyncio.sleep(0.6)
        during = json.loads(await cdp.js(BOXES_JS))
        line = await cdp.js("document.getElementById('cal-preview-text').textContent")
        print(f"preview line: {line}")
        print(f"elements that moved when the preview opened: {moved(before, during) or 'none'}")
        for show in ("result", "eq", "all"):
            await js(f"document.getElementById('cal-show').value = '{show}'; requestDraw()")
            await asyncio.sleep(0.5)
            await ks.shot(cdp, OUT / f"cal_plot_preview_{show}.png", "cal-plot-panel", 4)
        await js("document.getElementById('cal-show').value = 'result'; requestDraw()")
        curves_panel = "(() => { const s = document.getElementById('cal-curves').closest('section'); " \
                       "s.id = s.id || 'cal-curves-panel'; return s.id; })()"
        pid = await cdp.js(curves_panel)
        await ks.shot(cdp, OUT / "cal_curves_preview.png", pid, 4)

        # a preview without an equaliser: the caution colour, nothing moves
        bad = dict(PREVIEW, design_error="the input filter leaves no room for the equaliser", biquads=None,
                   max_error_db=None, realised_db=None, compensated_db=[None] * 200, compensated_deg=[None] * 200)
        await js(f"preview = {{input: 1, src: {{from: 'fra'}}, data: {json.dumps(bad)}}}; showPreview(); requestDraw()")
        await asyncio.sleep(0.5)
        during_bad = json.loads(await cdp.js(BOXES_JS))
        cls = await cdp.js("document.getElementById('cal-preview-text').className")
        print(f"preview without an equaliser: class '{cls}'; moved against no preview: "
              f"{moved(before, during_bad) or 'none'}")
        await ks.shot(cdp, OUT / "cal_curves_preview_no_eq.png", pid, 4)

        # closed again
        await js("closePreview()")
        await asyncio.sleep(0.5)
        after = json.loads(await cdp.js(BOXES_JS))
        print(f"elements that moved after the preview closed: {moved(before, after) or 'none'}")
        await ks.shot(cdp, OUT / "cal_plot_no_preview.png", "cal-plot-panel", 4)
        overflow = await cdp.js("[...document.querySelectorAll('.cal-thumb')].map(s => { const r = s.getBoundingClientRect();"
                                " return Math.round(r.width) + 'x' + Math.round(r.height); }).join(', ')")
        print(f"small-curve boxes: {overflow}")
        print(f"page errors in the calls: {errors or 'none'}")
        task.cancel()
        await ws.close()


def static_server():
    root = REPO / "frontend" / "web"
    app = web.Application()
    app.router.add_get("/calibration", lambda r: web.FileResponse(root / "calibration.html"))
    app.router.add_get("/theme.css", lambda r: web.Response(text="", content_type="text/css"))
    app.router.add_static("/static/", root)
    return app


async def run_static():
    runner = web.AppRunner(static_server())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", ks.PORT).start()
    try:
        await run()
    finally:
        await runner.cleanup()


ks.static_server = static_server
ks.run = run
ks.run_static = run_static

if __name__ == "__main__":
    ks.main()
