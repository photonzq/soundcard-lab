"""Renders the curve fit over a band on the FRA page (fra_fit.js and fra.js; framework_plan.md, Section 146.5) in a
headless Microsoft Edge, without an engine or a gateway, and checks it as a person would use it. Nothing plays sound.

The check serves the page files itself (frontend/web) with a WebSocket of its own, which sends a state with an input and
an output and one stepped measurement made up here: the response of plan Section 146.2, resonances at 300 Hz with Q 8
and 2.4 kHz with Q 6, corners at 20 Hz and 20 kHz, 48 points per octave from 10 Hz to 20 kHz, SNR 60 dB. It answers the
page's fit request with the gateway's own reply for that response over 200 to 450 Hz (pzfit_check --reply, kept here:
3 poles and 2 zeros, the pair at 299.99 Hz with Q 7.97). On the page it opens Fit…, draws a zoom rectangle over the
magnitude plot around 300 Hz with the mouse, and reads: From the view's ends against the zoomed view; the fit and Add to
the list, the new entry picked and named by its band, its measurement's id kept; Undo of the zoom, the band then shaded
on the magnitude plot in the entry's colour and not beyond it, read from the canvas's pixels; the switch Fits dashed
outside their band, which leaves the fit's curve one series; Zoom to band as one more Undo step; the measurement picked
again by two clicks on its row, then Delete, which takes its fit with it and names it on the note line. It saves
screenshots of the plots with the band and of the dialog, and stops on any uncaught exception. Edge runs with a fresh
temporary profile on ports of the check's own, and is stopped at the end.

    python frontend/checks/fit_band_render_check.py [--out DIR]"""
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
from zoom_render_check import Cdp, free_port, open_page  # noqa: E402

WEB = FRONTEND / "web"
RATE = 48000
FAILED = []


def check(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}{': ' + detail if detail else ''}")


def made_up():
    """Plan Section 146.2's response without its delay: 48 points per octave from 10 Hz to 20 kHz, SNR 60 dB."""
    n = int(np.floor(48 * np.log2(20000 / 10))) + 1
    f = 10.0 * 2.0 ** (np.arange(n) / 48)
    s = 1j * f
    h = s / (s + 20.0) / (1 + s / 20000.0)
    for f0, q in ((300.0, 8.0), (2400.0, 6.0)):
        h = h * f0 ** 2 / (s ** 2 + s * f0 / q + f0 ** 2)
    rng = np.random.default_rng(146)
    sigma = np.abs(h) * 10 ** (-60 / 20) / np.sqrt(2)
    h = h + sigma * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
    return f, h


F, H = made_up()
NONE = [None] * len(F)
RESULT = {"type": "fra_result", "run": 1, "method": "stepped", "output": 0, "response": 0, "reference": -1,
          "normalized": False, "level_dbfs": -20, "settle_ms": 70, "dwell_ms": 240, "sample_rate": RATE,
          "rows": [[round(float(x), 6) for x in F], [round(float(x), 6) for x in 20 * np.log10(np.abs(H))],
                   [round(float(x), 6) for x in np.degrees(np.angle(H))], NONE, NONE, NONE, NONE, NONE, NONE, NONE,
                   [60.0] * len(F), [-20.0] * len(F), NONE]}
# the gateway's reply to this response over 200 to 450 Hz, the delay off (pzfit_check --reply)
FIT_REPLY = {"type": "fra_fit", "ok": True, "why": "good", "gain": -13.192093803228618, "delay": 0.0,
             "poles": [[-82.27813442572246, 0.0], [-18.822109217289448, 299.4003272621518]],
             "pole_fixed": [False, False], "zeros": [[-58.92339475465412, 0.0], [7053.944615797075, 0.0]],
             "zero_fixed": [False, False], "cancelled": 0, "free_poles": 3, "free_zeros": 2, "has_noise": True,
             "chi2_nu": 0.8367663893562106, "score": 0.5925764735765922, "es_db": -52.947158686496884,
             "ns_db": -50.45757490560675, "points": 56, "f_lo": 201.58736798317966, "f_hi": 446.0602443036799,
             "steps": [[1, 1, 64557.49420017317], [2, 2, 58.39552006572583], [3, 3, 0.08701486685525683]]}


def stream(direction):
    return {"direction": direction, "device": "Speakers (stand-in)" if direction == "output" else "Microphone (stand-in)",
            "state": "running", "share_mode": "shared", "wait_mode": "event", "rate": RATE, "channels": 2,
            "format": "float32", "buffer_frames": 480, "measured_rate_hz": RATE, "session": 1, "counters": {},
            "processing": {"mode": "shared", "raw_active": False}}


STATE = {"type": "state", "status": "running", "level": "ok", "engine": {"pid": 100}, "fra_available": True,
         "fra_phase": "idle", "input": stream("input"), "output": stream("output"), "filter": {"active": False},
         "fra_out": {"outputs": 1, "playing": False, "shared": {}}}


def make_app(received):
    async def ws_handler(request):
        ws = web.WebSocketResponse(max_msg_size=64 * 1024 * 1024)
        await ws.prepare(request)
        for m in (STATE, RESULT):
            await ws.send_str(json.dumps(m))
            await asyncio.sleep(0.3)
        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
            m = json.loads(msg.data)
            received.append(m)
            if m.get("type") == "fra" and m.get("action") == "fit":
                await ws.send_str(json.dumps(dict(FIT_REPLY, id=m.get("id"), settings=m.get("settings"))))
        return ws

    app = web.Application()
    app.router.add_get("/fra", lambda r: web.FileResponse(WEB / "fra.html"))
    app.router.add_get("/theme.css", lambda r: web.Response(text="", content_type="text/css"))
    app.router.add_get("/favicon.ico", lambda r: web.Response(status=204))
    app.router.add_get("/ws", ws_handler)
    app.router.add_static("/static/", WEB)
    return app


# The magnitude plot's geometry as drawn last: the canvas's place, the plot area and the view (log x).
GEOM_JS = """(() => { const P = plots.find(i => i.id === 'magnitude').plot; P.canvas.scrollIntoView({block: 'center'});
  const r = P.canvas.getBoundingClientRect(), L = P.zoom.last;
  return {left: r.left, top: r.top, ml: P.m.l, mt: P.m.t, pw: P.pw, ph: P.ph, x: L.x, y: L.y, dpr: P.dpr}; })()"""

# A pixel of the magnitude plot's canvas at plot-area coordinates (px, py), as [r, g, b].
PIXEL_JS = """((px, py) => { const P = plots.find(i => i.id === 'magnitude').plot, c = P.canvas.getContext('2d');
  const d = c.getImageData(Math.round((P.m.l + px) * P.dpr), Math.round((P.m.t + py) * P.dpr), 1, 1).data;
  return [d[0], d[1], d[2]]; })"""

RGB_JS = """(css => { const c = document.createElement('canvas'); c.width = c.height = 1; const x = c.getContext('2d');
  x.fillStyle = css; x.fillRect(0, 0, 1, 1); const d = x.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2]]; })"""


def xpos(g, f):
    lo, hi = np.log10(g["x"][0]), np.log10(g["x"][1])
    return g["pw"] * (np.log10(f) - lo) / (hi - lo)


def near(a, b, tol):
    return all(abs(p - q) <= tol for p, q in zip(a, b))


async def click_id(cdp, element_id):
    box = await cdp.js(f"(() => {{ const e = document.getElementById('{element_id}'); e.scrollIntoView({{block: 'center'}});"
                       " const r = e.getBoundingClientRect(); return {x: r.left + r.width / 2, y: r.top + r.height / 2}; })()")
    await cdp.mouse("mouseMoved", box["x"], box["y"])
    await cdp.mouse("mousePressed", box["x"], box["y"], 1)
    await cdp.mouse("mouseReleased", box["x"], box["y"])
    await cdp.frames()


async def shot(cdp, path, selector):
    box = await cdp.js(f"(() => {{ const e = document.querySelector('{selector}'); const r = e.getBoundingClientRect(); "
                       "return {x: r.left, y: r.top, w: r.width, h: r.height}; })()")
    r = await cdp.call("Page.captureScreenshot", format="png",
                       clip={"x": box["x"], "y": box["y"], "width": box["w"], "height": box["h"], "scale": 1})
    Path(path).write_bytes(base64.b64decode(r["data"]))
    print(f"  screenshot {path}")


async def band_pixels(cdp, colour):
    """The band at 300 Hz and beyond it at 120 Hz, low in the plot area where no curve runs: [inside, outside, plot]."""
    g = await cdp.js(GEOM_JS)
    plot = await cdp.js(f"{RGB_JS}(cssVar('--plot'))")
    want = [round((1 - 0.13) * b + 0.13 * c) for b, c in zip(plot, colour)]
    for frac in (0.90, 0.86, 0.82, 0.78):  # a row clear of the grid's lines at both places
        py = frac * g["ph"]
        inside = await cdp.js(f"{PIXEL_JS}({xpos(g, 300.0)}, {py})")
        outside = await cdp.js(f"{PIXEL_JS}({xpos(g, 120.0)}, {py})")
        if near(outside, plot, 3):
            return inside, outside, plot, want
    return inside, outside, plot, want


async def run(args, out):
    received = []
    runner = web.AppRunner(make_app(received))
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
            await open_page(cdp, f"http://127.0.0.1:{args.port}", "/fra",
                            "document.readyState === 'complete' && typeof fitUi === 'object' && !!result")
            await cdp.frames()
            check("no JavaScript errors while the page loads and takes the measurement", not cdp.exceptions,
                  "; ".join(cdp.exceptions[:3]))
            id_m = await cdp.js("FraHistory.last().id")
            await click_id(cdp, "fra-hist-fit")
            # a zoom rectangle over the magnitude plot around 300 Hz, drawn with the mouse (the plot's Zoom button,
            # at the right end of its heading, lies under the dialog: pressed through the page, as after moving it)
            await cdp.js("document.getElementById('fra-magnitude-zoom').click()")
            await cdp.frames()
            g = await cdp.js(GEOM_JS)
            x0, x1 = g["left"] + g["ml"] + xpos(g, 200.0), g["left"] + g["ml"] + xpos(g, 450.0)
            y0, y1 = g["top"] + g["mt"] + 0.05 * g["ph"], g["top"] + g["mt"] + 0.8 * g["ph"]
            await cdp.drag(x0, y0, x1, y1)
            await cdp.frames()
            view = await cdp.js("responseZoom.x")
            check("the rectangle became the frequency plots' view, about 200 to 450 Hz",
                  bool(view) and abs(np.log10(view[0] / 200)) < 0.01 and abs(np.log10(view[1] / 450)) < 0.01,
                  json.dumps(view))
            await click_id(cdp, "fra-fit-from-view")
            ends = await cdp.js("[document.getElementById('fra-fit-lo').value, document.getElementById('fra-fit-hi').value]")
            check("From the view: the region's ends are the view's at four significant digits",
                  bool(view) and ends == [str(float(f"{view[0]:.4g}")).rstrip("0").rstrip("."),
                                          str(float(f"{view[1]:.4g}")).rstrip("0").rstrip(".")],
                  f"{ends} from {view}")
            check("  and the view stays as it was", await cdp.js("responseZoom.x") == view)
            await click_id(cdp, "fra-fit-go")
            await asyncio.sleep(0.6)
            await cdp.frames()
            sent = [m for m in received if m.get("action") == "fit"]
            check("Fit sends the region's ends", bool(sent) and sent[-1]["settings"]["f_lo"] == float(ends[0]) and
                  sent[-1]["settings"]["f_hi"] == float(ends[1]), json.dumps(sent[-1]["settings"] if sent else {}))
            status = await cdp.js("document.getElementById('fra-fit-status').textContent")
            check("  the reply shown: a good fit of 3 poles and 2 zeros", status.startswith("Good fit: 3 poles and 2 zeros"),
                  status)
            await shot(cdp, out / "fit_band_1_dialog.png", "#fra-fit-dialog")
            await click_id(cdp, "fra-fit-add")
            entry = await cdp.js("(() => { const e = FraHistory.last(); return {id: e.id, no: e.no, "
                                 "text: document.querySelector('#fra-history-list .fra-hist-row.picked').textContent, "
                                 "from_id: e.result.synthesized && e.result.synthesized.from_id, "
                                 "region: e.result.synthesized && e.result.synthesized.region}; })()")
            check("Add to the list: the new entry picked, named by its band, its measurement's id kept",
                  "fit of #1, 201.6 to 446.1 Hz" in entry["text"] and entry["from_id"] == id_m and
                  entry["region"] == [FIT_REPLY["f_lo"], FIT_REPLY["f_hi"]], json.dumps(entry))
            which = await cdp.js("document.getElementById('fra-fit-which').options[0].textContent")
            check("  the dialog shows the entry's table", which == f"#{entry['no']} fit of #1, 201.6 to 446.1 Hz", which)
            await cdp.js("document.getElementById('fra-magnitude-undo').click()")
            await cdp.frames()
            check("Undo of the zoom: the whole span again, the fit kept", await cdp.js("responseZoom.x") is None and
                  await cdp.js("FraHistory.last().id") == entry["id"])
            colour = await cdp.js(f"{RGB_JS}(cssVar(historyColourVar({entry['id']})))")
            inside, outside, plot, want = await band_pixels(cdp, colour)
            check("the band shaded in the entry's colour at 300 Hz, the plot's own colour at 120 Hz",
                  near(inside, want, 6) and near(outside, plot, 3),
                  f"inside {inside} (want {want}), outside {outside} (plot {plot})")
            await click_id(cdp, "fra-fit-close")  # the plots seen whole, then the dialog opened again
            await shot(cdp, out / "fit_band_2_plots.png", "#fra-magnitude-panel")
            await click_id(cdp, "fra-hist-fit")
            await click_id(cdp, "fra-fit-beyond")
            n = await cdp.js("splitFit(shownResult(FraHistory.last()), [{f: [1], v: [1], label: ''}]).length")
            check("Fits dashed outside their band unticked: the fit is one series, inside its band", n == 1, str(n))
            await click_id(cdp, "fra-fit-close")
            await shot(cdp, out / "fit_band_3_inside_only.png", "#fra-magnitude-panel")
            await click_id(cdp, "fra-hist-fit")
            await click_id(cdp, "fra-fit-beyond")
            steps = await cdp.js("responseZoom.steps.length")
            await click_id(cdp, "fra-fit-zoom-band")
            z = await cdp.js("responseZoom.x")
            k = (FIT_REPLY["f_hi"] / FIT_REPLY["f_lo"]) ** 0.1
            check("Zoom to band: the band with a tenth of its log span either side, one more Undo step",
                  bool(z) and abs(z[0] - FIT_REPLY["f_lo"] / k) < 1e-6 * z[0] and
                  abs(z[1] - FIT_REPLY["f_hi"] * k) < 1e-6 * z[1] and
                  await cdp.js("responseZoom.steps.length") == steps + 1, json.dumps(z))
            await cdp.js("document.getElementById('fra-magnitude-undo').click()")
            await cdp.frames()
            # the measurement picked again: its row clicked twice (hidden, then shown and picked)
            for _ in range(2):
                await cdp.js(f"document.querySelector('#fra-history-list .fra-hist-row[data-id=\"{id_m}\"]').click()")
                await cdp.frames()
            check("the measurement picked again by two clicks on its row", await cdp.js("FraHistory.last().id") == id_m)
            await click_id(cdp, "fra-hist-del")
            gone = await cdp.js(f"FraHistory.get({id_m}) === null && FraHistory.get({entry['id']}) === null")
            note = await cdp.js("document.getElementById('fra-history-note').textContent")
            check("Delete takes the measurement's fit with it, the note line naming it",
                  gone is True and note == f"Deleted #1 and its fit, #{entry['no']}", note)
            check("no JavaScript errors", not cdp.exceptions, "; ".join(cdp.exceptions[:3]))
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
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-fit-band-"))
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
