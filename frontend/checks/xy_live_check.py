"""End-to-end check of the X-Y window (notes/framework/framework_plan.md, Sections 76 and 76.8; interfaces.md,
Section 33) against a running engine and gateway, in a headless Microsoft Edge with a fresh temporary profile.

It starts the engine (both streams in shared mode, so that the tone plays through the default output and the default
input records it), the gateway and Edge, opens the main page, sets the scope to a span of 10 ms, and opens the X-Y
window from the scope's X-Y button. Silent, it checks that the window gets every frame of each trace and draws it on
equal scales. Then it plays a 1 kHz tone at -20 dBFS, for at most 30 s (a timer stops it then, whatever the check is
doing), turns the window's persistence on, and checks the engine's picture: its number against the window's settings,
the frames counted per second against the input's rate, the frames it holds against the rate times its length, every
sample of the newest trace on a lit pixel of the picture, the colour map, a zoom's new settings and picture, Clear.
Silent again, it turns the persistence off, reloads the main page (the window stays and its traces come again) and
closes it (the window closes itself). Each step prints what it measured and screenshots go to the output folder; at the
end it stops Edge, the gateway and the engine with the SHUTDOWN command.

    python frontend/checks/xy_live_check.py [--out DIR]

SCM_ENGINE_BIN and SCM_GATEWAY_BIN choose the builds (scm_client/programs.py, gateway_cmd.py)."""
import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession

CHECKS = Path(__file__).resolve().parent
sys.path.insert(0, str(CHECKS))
import page_render_check as PR  # noqa: E402  (its DevTools client, Edge's path and the engine's folder)

FRONTEND = CHECKS.parent
sys.path.insert(0, str(FRONTEND))
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402

SET = PR.SET
TONE_MAX_S = 30.0  # the user's limit for the tone through the speakers

# The X-Y window's newest trace and picture, as its script holds them (xy.js).
XY_STATE = """JSON.stringify({trace: trace && {channels: trace.channels, points: trace.points, minmax: trace.minmax,
  units: trace.units}, grade: grade, picture: picture && {seq: picture.seq, w: picture.w, h: picture.h,
  records: picture.records, framesHeld: picture.framesHeld, x0: picture.x0, dx: picture.dx,
  fade: picture.fade, rate: picture.rate,
  lit: picture.bytes.reduce((k, b) => k + (b > 0 ? 1 : 0), 0), top: picture.bytes.reduce((m, b) => Math.max(m, b), 0)},
  now: performance.now(), lastTraceAt, drawn: drawn && {x: drawn.x, y: drawn.y}, pw: plot.pw, ph: plot.ph,
  note: document.getElementById('xy-message').textContent, info: document.getElementById('xy-persist-info').textContent,
  stats: document.getElementById('xy-stats').textContent})"""

# Every sample of the newest trace on a lit pixel of the picture: each sample's pixel in the picture's grid (its
# settings' ranges and size), counted as lit when a byte within one pixel of it is above 0.
ON_PICTURE = """(function () {
  const g = grade, p = picture, n = trace.points, xi = parseInt(document.getElementById('xy-x').value, 10),
    yi = parseInt(document.getElementById('xy-y').value, 10);
  if (!g || !p || p.seq !== g.seq) return JSON.stringify(null);
  let on = 0, inside = 0;
  for (let i = 0; i < n; i++) {
    const x = trace.data[xi * n + i], y = trace.data[yi * n + i];
    const c = Math.floor((x - g.x_range[0]) / (g.x_range[1] - g.x_range[0]) * p.w);
    const r = Math.floor((g.y_range[1] - y) / (g.y_range[1] - g.y_range[0]) * p.h);
    if (c < 0 || r < 0 || c >= p.w || r >= p.h) continue;
    inside++;
    let lit = false;
    for (let dr = -1; dr <= 1 && !lit; dr++) for (let dc = -1; dc <= 1 && !lit; dc++) {
      const rr = r + dr, cc = c + dc;
      if (rr >= 0 && cc >= 0 && rr < p.h && cc < p.w && p.bytes[rr * p.w + cc] > 0) lit = true;
    }
    if (lit) on++;
  }
  return JSON.stringify({inside, on, n}); })()"""


async def targets(http, cdp_port):
    return await (await http.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()


async def attach(http, target):
    ws = await http.ws_connect(target["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
    cdp = PR.Cdp(ws)
    task = asyncio.create_task(cdp.pump())
    await cdp.call("Runtime.enable")
    await cdp.call("Log.enable")
    await cdp.call("Page.enable")
    return cdp, ws, task


async def until(cdp, expr, timeout, what):
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        try:
            if await cdp.js(expr):
                return True
        except RuntimeError:
            pass
        await asyncio.sleep(0.2)
    PR.check(what, False, f"not within {timeout:.0f} s")
    return False


async def xy_state(cdp):
    return json.loads(await cdp.js(XY_STATE))


async def run(args, out):
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                page = next(t for t in await targets(http, args.cdp_port) if t.get("type") == "page")
                break
            except (OSError, StopIteration, ValueError):
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        main, main_ws, main_task = await attach(http, page)
        await main.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1, mobile=False)
        url = f"http://127.0.0.1:{args.port}/"
        await PR.wait_for_page(http, url)
        await main.call("Page.navigate", url=url)
        if not await until(main, "typeof state !== 'undefined' && state !== null && state.input !== null", 20,
                           "the main page got a state with an input stream"):
            return
        await asyncio.sleep(1.5)
        fs = await main.js("state.input.rate")
        print(f"  input at {fs} Hz, {await main.js('state.input.channels')} channels")
        await main.js(f"{SET}('tmode', 'auto')")
        await main.js(f"{SET}('span', '0.01')")
        await asyncio.sleep(1.0)

        # The X-Y window from the scope's button (Edge runs without its popup blocker).
        await main.js("document.getElementById('scope-xy').click(), true")
        xy_target = None
        t0 = time.monotonic()
        while xy_target is None and time.monotonic() - t0 < 10:
            xy_target = next((t for t in await targets(http, args.cdp_port) if t.get("type") == "page" and
                              t.get("url", "").endswith("/static/xy.html")), None)
            await asyncio.sleep(0.3)
        PR.check("the X-Y button opened /static/xy.html in a window of its own", xy_target is not None)
        if xy_target is None:
            return
        xy, xy_ws, xy_task = await attach(http, xy_target)
        if not await until(xy, "typeof trace !== 'undefined' && trace !== null", 10, "the window got a trace"):
            return
        await asyncio.sleep(1.5)
        s = await xy_state(xy)
        frames = round(0.01 * fs)
        PR.check("silent: each trace holds every frame of the 10 ms span (points, not minima and maxima)",
                 s["trace"]["points"] == frames and not s["trace"]["minmax"],
                 f"{s['trace']['points']} points of {frames} frames, minmax {s['trace']['minmax']}")
        ux = (s["drawn"]["x"][1] - s["drawn"]["x"][0]) / s["pw"]
        uy = (s["drawn"]["y"][1] - s["drawn"]["y"][0]) / s["ph"]
        PR.check("silent: equal scales, one unit per pixel on both axes", abs(ux / uy - 1) < 1e-9,
                 f"{ux:.6g} and {uy:.6g} FS per pixel")
        PR.check("silent: the window's message line is empty (the main page open)", s["note"] == "", repr(s["note"]))
        over = json.loads(await xy.js("JSON.stringify({sw: document.querySelector('.plots').scrollWidth, "
                                      "cw: document.querySelector('.plots').clientWidth, w: innerWidth})"))
        PR.check("the heading fits the window (no horizontal scroll bar under the plot)", over["sw"] <= over["cw"],
                 f"content {over['sw']} px in {over['cw']} px, the window {over['w']} px wide")
        await xy.shot(out / "1_xy_silent.png")

        # The tone, at most TONE_MAX_S: a timer stops it then whatever the check does.
        await xy.js(f"{SET}('xy-persist-length', '2')")
        await main.js(f"{SET}('freq', '1000')")
        await main.js(f"{SET}('level', '-20')")
        await main.js("document.getElementById('tone-toggle').click()")
        tone_at = time.monotonic()

        async def tone_off():
            if await main.js("document.getElementById('tone-state').textContent.startsWith('Playing')"):
                await main.js("document.getElementById('tone-toggle').click()")

        async def deadline():
            await asyncio.sleep(TONE_MAX_S)
            await tone_off()
            print(f"  the tone stopped by its {TONE_MAX_S:.0f} s limit")
        limit = asyncio.create_task(deadline())
        try:
            await asyncio.sleep(0.8)
            tone = await main.js("document.getElementById('tone-state').textContent")
            PR.check("tone playing", tone.startswith("Playing"), tone)
            # On once the tone has been fitted by Auto, as a user would press it: the axes are held at the tone's range
            await asyncio.sleep(0.7)
            await xy.js("document.getElementById('xy-persist-on').click(), true")
            if not await until(xy, "!!(grade && picture && picture.seq === grade.seq)", 8,
                               "the engine's picture of the window's settings reached the window"):
                return
            await asyncio.sleep(2.0)
            a = await xy_state(xy)
            PR.check("the picture's size is the settings' (the plot area, width in steps of 4)",
                     a["picture"]["w"] == a["grade"]["width"] and a["picture"]["h"] == a["grade"]["height"],
                     f"{a['picture']['w']} x {a['picture']['h']} for {a['grade']['width']} x {a['grade']['height']}")
            PR.check("its X range is the settings' (x0 and the columns' width)",
                     abs(a["picture"]["x0"] - a["grade"]["x_range"][0]) < 1e-6 and
                     abs(a["picture"]["dx"] * a["picture"]["w"] - (a["grade"]["x_range"][1] - a["grade"]["x_range"][0])) < 1e-6,
                     f"x0 {a['picture']['x0']:.6g}, {a['picture']['w']} columns of {a['picture']['dx']:.6g}")
            PR.check("lit, its brightest byte 255; a length of 2 s fades with time (rate ln 255 / 2)",
                     a["picture"]["lit"] > 0 and a["picture"]["top"] == 255 and abs(a["picture"]["rate"] - 2.7706) < 1e-3,
                     f"{a['picture']['lit']} lit bytes, brightest {a['picture']['top']}, rate {a['picture']['rate']:.4f}")
            held = json.loads(await xy.js("JSON.stringify({x: document.getElementById('xy-x-scale-val').className, "
                                          "eq: scaleEq, sx: scaleX, sy: scaleY})"))
            PR.check("On held the axes: the shared scale has a value, the boxes not greyed as Auto",
                     held["eq"] != "auto" and "auto-range" not in held["x"], json.dumps(held))
            # Each picture as it arrives: its moment, its frames counted and its number. The frames counted per second
            # are the slope of a straight line through the pictures of one number over 3 s (least squares), so that a
            # picture read some time after it came does not skew them.
            await xy.js("window.__pics = []; window.addEventListener('message', ev => { if (ev.data && "
                        "ev.data.type === 'scm-xy-picture') window.__pics.push([performance.now(), ev.data.records, "
                        "ev.data.seq]); }), true")
            await asyncio.sleep(3.0)
            b = await xy_state(xy)
            PR.check("the axes held: the picture was not started again over 3 s with the tone (one number)",
                     b["grade"]["seq"] == a["grade"]["seq"], f"settings {a['grade']['seq']} then {b['grade']['seq']}")
            pics = [q for q in json.loads(await xy.js("JSON.stringify(window.__pics)")) if q[2] == b["grade"]["seq"]]
            per_s = float("nan")
            if len(pics) >= 3:
                n_ = len(pics)
                mt = sum(q[0] for q in pics) / n_ / 1000.0
                mr = sum(q[1] for q in pics) / n_
                per_s = sum((q[0] / 1000.0 - mt) * (q[1] - mr) for q in pics) / sum((q[0] / 1000.0 - mt) ** 2 for q in pics)
            PR.check("frames counted per second: every frame of the input, its rate (within 5 %)",
                     abs(per_s / fs - 1) < 0.05,
                     f"{per_s:.0f} a second at {fs} Hz, from {len(pics)} pictures in 3 s")
            # The frames the picture holds (plan Section 76.9): with a length in seconds those of the last length, the
            # rate times the length once the picture is older than that; with an infinite one every frame counted.
            fh, gl = b["picture"].get("framesHeld"), b["grade"]
            want = fs * gl["length"] if gl.get("length_by") == "seconds" else b["picture"]["records"]
            PR.check("frames held: the rate times the length, or every frame counted when infinite (within 1 %)",
                     fh is not None and want > 0 and abs(fh / want - 1) < 0.01,
                     f"{fh} held, {want:.0f} expected ({gl.get('length_by')}, {gl.get('length')} s, {fs} Hz)")
            # The newest trace may be newer than the newest picture (pictures 10 a second, traces up to 30), so with a
            # noisy signal a sample or two can lie where the picture has no hit yet: at least 99 % on lit pixels.
            on = json.loads(await xy.js(ON_PICTURE))
            PR.check("the newest trace's samples inside the axes on lit pixels of the picture (within one pixel; "
                     "at least 99 %)", on is not None and on["inside"] > 0 and on["on"] >= 0.99 * on["inside"],
                     f"{on and on['on']} of {on and on['inside']} samples inside ({on and on['n']} in the trace)")
            print(f"  side panel: {b['stats']!r}; persistence: {b['info']!r}")
            await xy.shot(out / "2_xy_persist_channel.png")
            await xy.js(f"{SET}('xy-colour', 'map')")
            await asyncio.sleep(0.8)
            await xy.shot(out / "3_xy_persist_map.png")
            seq = b["grade"]["seq"]
            await xy.js("zoom.take({l: 0.25 * plot.pw, r: 0.75 * plot.pw, t: 0.25 * plot.ph, b: 0.75 * plot.ph}),"
                        " requestDraw.now('xy'), true")
            ok = await until(xy, f"!!(grade && grade.seq > {seq} && picture && picture.seq === grade.seq)", 6,
                             "a zoom numbers new settings and their picture comes")
            if ok:
                z = await xy_state(xy)
                PR.check("zoomed: the picture covers the view drawn (x0 the view's left)",
                         abs(z["picture"]["x0"] - z["grade"]["x_range"][0]) < 1e-6 and
                         abs(z["grade"]["x_range"][0] - z["drawn"]["x"][0]) < 1e-6,
                         f"x0 {z['picture']['x0']:.6g}, the view from {z['drawn']['x'][0]:.6g} FS")
                await asyncio.sleep(1.5)
                await xy.shot(out / "4_xy_persist_zoomed.png")
            await xy.js("zoom.home(), true")
            await asyncio.sleep(1.0)
            c1 = await xy_state(xy)
            await xy.js("document.getElementById('xy-persist-clear').click(), true")
            ok = await until(xy, f"!!(grade && grade.seq > {c1['grade']['seq']} && picture && picture.seq === grade.seq)",
                             6, "Clear numbers the settings anew and a new picture comes")
            if ok:
                c2 = await xy_state(xy)
                PR.check("Clear: the new picture counts afresh (frames counted fall)",
                         c2["picture"]["records"] < c1["picture"]["records"],
                         f"{c1['picture']['records']:.0f} then {c2['picture']['records']:.0f}")
                eq = await xy.js("scaleEq")
                PR.check("Clear: the axes fitted afresh and held again (the shared scale has a value)", eq != "auto",
                         f"scaleEq {eq}; X {c2['drawn']['x']}")
                await asyncio.sleep(1.5)
                await xy.shot(out / "5_xy_persist_cleared.png")
        finally:
            limit.cancel()
            await tone_off()
            print(f"  the tone played {time.monotonic() - tone_at:.1f} s")

        # Silent again: off, a reload of the main page, then the main page closed.
        await xy.js("document.getElementById('xy-persist-off').click(), true")
        ok = await until(main, "state && state.xy_persist && state.xy_persist.on === false", 5,
                         "persistence off reaches the gateway (state.xy_persist.on false)")
        if ok:
            PR.check("persistence off reaches the gateway (state.xy_persist.on false)", True)
        before = (await xy_state(xy))["lastTraceAt"]
        await main.call("Page.reload")
        ok = await until(xy, f"lastTraceAt > {before} + 1000", 15, "after a reload of the main page the window's traces come again")
        if ok:
            PR.check("after a reload of the main page the window's traces come again", True)
        s = await xy_state(xy)
        PR.check("the window stayed open across the reload, its message line empty", s["note"] == "", repr(s["note"]))
        PR.check("no page errors in the X-Y window", not xy.errors, "; ".join(xy.errors[:3]))
        PR.check("no page errors in the main page", not main.errors, "; ".join(main.errors[:3]))
        main_task.cancel()
        await main_ws.close()
        await http.get(f"http://127.0.0.1:{args.cdp_port}/json/close/{page['id']}")
        t0 = time.monotonic()
        gone = False
        while time.monotonic() - t0 < 5:
            if not any(t.get("url", "").endswith("/static/xy.html") for t in await targets(http, args.cdp_port)):
                gone = True
                break
            await asyncio.sleep(0.3)
        if not gone:  # what the window saw of its opener
            print("  the window still open: " + await xy.js(
                "JSON.stringify({opener: window.opener === null ? 'null' : typeof window.opener, "
                "closed: window.opener ? window.opener.closed : null, hadOpener, "
                "note: document.getElementById('xy-message').textContent})"))
        PR.check("the main page closed: the X-Y window closed itself", gone,
                 "within 5 s" if gone else "still open after 5 s")
        xy_task.cancel()
        await xy_ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="folder for the screenshots (default: a new temporary folder)")
    ap.add_argument("--port", type=int, default=8769)
    ap.add_argument("--cdp-port", type=int, default=9335)
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-xy-"))
    out.mkdir(parents=True, exist_ok=True)
    bindir = PR.engine_bin()
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    logs = Path(tempfile.mkdtemp(prefix="scm-xy-logs-"))
    print(f"engine {bindir / programs.ENGINE}; screenshots in {out}")
    elog, glog = open(logs / "engine.txt", "w"), open(logs / "gateway.txt", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared", "--processing", "raw"],
                           stdout=elog, stderr=subprocess.STDOUT)
    gw = edge = None
    try:
        t0 = time.monotonic()
        while True:
            try:
                Engine("xy-check-probe").connect().close()
                break
            except EngineGone:
                if eng.poll() is not None or time.monotonic() - t0 > 10:
                    raise RuntimeError("the engine did not start")
                time.sleep(0.2)
        args.port = PR.free_port(args.port)  # a port Windows holds (HTTP.sys) or another program uses: another one
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        args.cdp_port = PR.free_port(args.cdp_port)
        edge = subprocess.Popen([str(PR.EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
                                 "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                                 "--disable-popup-blocking", f"--remote-debugging-port={args.cdp_port}",
                                 f"--user-data-dir={profile}", "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        asyncio.run(run(args, out))
    finally:
        if edge is not None:
            edge.terminate()
            try:
                edge.wait(10)
            except subprocess.TimeoutExpired:
                edge.kill()
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("xy-check-stop").connect()
            e.command(L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except Exception:
            eng.terminate()
        elog.close()
        glog.close()
        time.sleep(0.5)
        PR.stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
        if not PR.FAILED:
            shutil.rmtree(logs, ignore_errors=True)
    print("all checks passed" if not PR.FAILED else f"{len(PR.FAILED)} checks failed: {PR.FAILED}; logs in {logs}")
    return 1 if PR.FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
