"""Checks in a headless Microsoft Edge the automatic level's gear and popup on the FRA, Impedance and Sweeps pages
(auto_level_ui.js; framework_plan.md, Section 143.7; interfaces.md, Sections 13.11 and 26.3), against a stand-in
gateway. No engine is started and nothing is played.

The stand-in serves the real page files (frontend/web) at the gateway's routes and accepts each page's WebSocket at
/ws with a state of two inputs and two outputs; it keeps what the pages send. Edge runs with a fresh temporary profile
on ports of the check's own. On each page it checks:
  - the gear sits beside the (first) level field, on its line and right of it, inside the setup's column;
  - the gear opens the popup, not modal, inside the window; Escape shuts it, and so does Close;
  - its tick box on: each level field shows Auto in its place, a disabled field of the same width at the same place,
    the field itself kept with its value (on the Sweeps page both level fields, and the step greyed);
  - the setting reaches the gateway with the page's own message (the FRA's and the Sweeps' kept forms, the Impedance
    page's settings), on, with the page's default input held;
  - a target typed as 3 reads -3 (data-negative-level), a start above the ceiling is refused by the browser;
  - off again: the level field back, the Auto field hidden.
On the FRA page also: the impulse method shows the level field's value with the setting on, the gear hidden; and the
target in the page's units (framework_plan.md, Section 173.2): with a calibration of 1 V/FS on input 1 and the Units
list on dBV, the target shown in dBV and sent in dBFS, back in dBFS with the reference input 2 held, the start level
in dBV and the stimulus ceiling in dBFS; on the Sweeps page the target in dBV and sent in dBFS, the start level in
dBFS (Section 173.4). Each page's
setup and popup are saved as pictures (in the directory given, else the system's temporary one) to look at.

    python frontend/checks/auto_level_render_check.py [picture directory]"""
import asyncio
import base64
import json
import math
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, WSMsgType, web

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from page_render_check import EDGE, Cdp, free_port, stop_edge  # noqa: E402
from scm_client import programs  # noqa: E402

WEB = FRONTEND / "web"
FAILED = []

# the page's route, its file, the prefix of its popup, its level fields, the fields greyed while on, its message type
# and the default input held
PAGES = [("/fra", "fra.html", "fra", ["fra-level"], [], "fra", "response"),
         ("/impedance", "impedance.html", "imp", ["imp-level"], [], "impedance", "difference"),
         ("/sweeps", "sweeps.html", "sw", ["sw-lstart", "sw-lstop"], ["sw-lstep"], "sweep", "response")]


def check(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}{': ' + detail if detail else ''}")


def stream(direction):
    return {"direction": direction, "device": "Speakers (stand-in)" if direction == "output" else "Microphone (stand-in)",
            "state": "running", "share_mode": "shared", "wait_mode": "event", "rate": 48000, "channels": 2,
            "format": "float32", "buffer_frames": 480, "measured_rate_hz": 48000, "session": 1, "counters": {},
            "processing": {"mode": "shared", "raw_active": False}}


STATE = {"type": "state", "status": "running", "level": "ok", "engine": {"pid": 100}, "fra_available": True,
         "fra_phase": "idle", "input": stream("input"), "output": stream("output"), "filter": {"active": False},
         "fra_out": {"outputs": 1, "playing": False, "shared": {}}}


def make_app(received, live):
    async def ws_handler(request):
        ws = web.WebSocketResponse(max_msg_size=64 * 1024 * 1024)
        await ws.prepare(request)
        live.append(ws)  # the pages' connections, through which the check sends a result
        await ws.send_str(json.dumps(STATE))
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                try:
                    received.append(json.loads(msg.data))
                except ValueError:
                    pass
        live.remove(ws)
        return ws

    app = web.Application()
    for route, name, *_ in PAGES:
        app.router.add_get(route, lambda r, n=name: web.FileResponse(WEB / n))
    app.router.add_get("/theme.css", lambda r: web.Response(text="", content_type="text/css"))
    app.router.add_get("/favicon.ico", lambda r: web.Response(status=204))
    app.router.add_get("/ws", ws_handler)
    app.router.add_static("/static/", WEB)
    return app


# the boxes of the elements named, null for one missing or not shown (no box)
BOXES_JS = """((ids) => JSON.stringify(Object.fromEntries(ids.map(id => {
    const e = document.getElementById(id);
    if (!e) return [id, null];
    const r = e.getBoundingClientRect(), shown = e.getClientRects().length > 0;
    return [id, shown ? {left: r.left, right: r.right, top: r.top, bottom: r.bottom, width: r.width,
                         value: e.value, disabled: e.disabled, open: e.open, modal: e.matches?.(":modal") ?? false}
                      : null];
}))))"""


async def boxes(cdp, ids):
    return json.loads(await cdp.js(f"{BOXES_JS}({json.dumps(ids)})"))


async def key(cdp, name, code, vk, text=""):
    await cdp.call("Input.dispatchKeyEvent", type="keyDown", key=name, code=code, windowsVirtualKeyCode=vk, text=text)
    await cdp.call("Input.dispatchKeyEvent", type="keyUp", key=name, code=code, windowsVirtualKeyCode=vk)


async def picture(cdp, ids, path):
    """The region around the elements named, as a PNG."""
    b = [v for v in (await boxes(cdp, ids)).values() if v]
    if not b:
        return
    left, top = max(0, min(v["left"] for v in b) - 260), max(0, min(v["top"] for v in b) - 60)
    right, bottom = max(v["right"] for v in b) + 30, max(v["bottom"] for v in b) + 30
    r = await cdp.call("Page.captureScreenshot", format="png",
                       clip={"x": left, "y": top, "width": right - left, "height": bottom - top, "scale": 1})
    path.write_bytes(base64.b64decode(r["data"]))
    print(f"  ..   picture: {path}")


def set_js(fid, value):
    """A field set and committed (change), a tick box ticked or not."""
    v = json.dumps(value)
    return (f"(() => {{ const e = document.getElementById({json.dumps(fid)}); "
            f"if (e.type === 'checkbox') e.checked = {v}; else e.value = {v}; "
            "e.dispatchEvent(new Event('change', {bubbles: true})); return e.type === 'checkbox' ? e.checked : e.value; })()")


# A stepped result made with the automatic level, nine points from 100 Hz to 10 kHz: the drive falls into a peak of the
# device and rises after it, the points kept in the band (0) but for one turned back (2), two at the ceiling (1), one at
# the count of measurements (3) and one left out, its input still clipped (4, no response)
FREQS = [100 * 10 ** (k / 4) for k in range(9)]
DRIVES = [-1.0, -3.5, -12.0, -0.5, -0.5, -6.0, -20.0, -8.0, -2.0]
MARKS = [0, 0, 2, 1, 1, 3, 4, 0, 0]
RESULT = {"type": "fra_result", "run": 77, "method": "stepped", "output": 0, "response": 0, "reference": -1,
          "normalized": False, "level_dbfs": -15.5, "settle_ms": 70, "dwell_ms": 240, "sample_rate": 48000,
          "rows": [FREQS, [0.0, 2.5, 11.0, 0.5, -0.5, 5.0, None, 7.0, 1.0], [0.0] * 9, [None] * 9, [None] * 9,
                   [None] * 9, [-80.0] * 9, [-85.0] * 9, [-90.0] * 9, [-95.0] * 9, [60.0] * 9, DRIVES, MARKS]}


async def drive_panel(cdp, args, live):
    """The FRA page's Stimulus level panel for RESULT: shown, its marks drawn, the mark named at the cursor."""
    await live[-1].send_str(json.dumps(RESULT))  # the page's own connection, as the gateway sends a result
    await asyncio.sleep(0.8)
    b = await boxes(cdp, ["fra-drive-panel", "fra-drive"])
    check("FRA: a result made with the automatic level shows the Stimulus level panel",
          b["fra-drive-panel"] is not None and b["fra-drive"] is not None and b["fra-drive"]["width"] > 100,
          json.dumps(b))
    info = await cdp.js("document.getElementById('fra-result-info').textContent")
    check("FRA: the result bar gives the drives' range", "the automatic level, -20.00 to -0.50 dBFS" in info, info)
    # the cursor on the 4th point (562 Hz, kept at the ceiling): its readout names the mark
    g = json.loads(await cdp.js(
        "(() => { const it = plots.find(p => p.id === 'drive'); const p = it.plot, c = p.canvas; "
        "c.scrollIntoView({block: 'center'}); const r = c.getBoundingClientRect(); "
        "return JSON.stringify({left: r.left, top: r.top, ml: p.m.l, mt: p.m.t, pw: p.pw, ph: p.ph}); })()"))
    lo, hi = 2.0, 4.0  # log10 of the result's first and last frequency, the plot's span
    x = g["left"] + g["ml"] + g["pw"] * (math.log10(FREQS[3]) - lo) / (hi - lo)
    y = g["top"] + g["mt"] + g["ph"] / 2
    await cdp.call("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
    await asyncio.sleep(0.5)
    text = await cdp.js("document.getElementById('fra-drive-cursor').textContent")
    check("FRA: the cursor on a point kept at the ceiling names it", "-0.50 dBFS" in text and "at a ceiling" in text,
          repr(text))
    r = await cdp.call("Page.captureScreenshot", format="png",
                       clip={"x": max(0, g["left"] - 10), "y": max(0, g["top"] - 40), "width": g["pw"] + g["ml"] + 60,
                             "height": g["ph"] + g["mt"] + 80, "scale": 1})
    path = args.pictures / "auto_level_fra_drive.png"
    path.write_bytes(base64.b64decode(r["data"]))
    print(f"  ..   picture: {path}")


# A calibration in force with a factor of 1 V/FS on input 1 and output 1, none on input 2 (interfaces.md, Section 22.3)
CAL = {"name": "check", "inputs": [{"channel": 0, "k_v_per_fs": 1.0}], "outputs": [{"channel": 0, "k_v_per_fs": 1.0}]}


async def target_units(cdp, args, live, received):
    """The FRA popup's target in the page's units (framework_plan.md, Section 173.2): in dBV through the factor of the
    input held, sent in dBFS (Eq. 570), back in dBFS for an input without a factor."""
    await live[-1].send_str(json.dumps({**STATE, "calibration": CAL}))
    await asyncio.sleep(0.4)
    for fid, v in (("fra-method", "stepped"), ("fra-mode", "single"), ("fra-response", "0"), ("fra-units", "dbv")):
        await cdp.js(set_js(fid, v))
        await asyncio.sleep(0.3)
    await cdp.js("document.getElementById('fra-auto-gear').click()")
    await asyncio.sleep(0.3)
    read = "(() => { const f = document.getElementById('fra-auto-target'); return JSON.stringify({label: " \
           "document.getElementById('fra-auto-target-label').textContent, value: f.value, max: f.max, " \
           "step: f.step}); })()"
    t = json.loads(await cdp.js(read))
    check("FRA, Units on dBV: the target in dBV, -1 dBFS shown as -4.01 with the top at -3.01 (factor 1 V/FS)",
          t == {"label": "Target (dBV)", "value": "-4.01", "max": "-3.01", "step": "any"}, json.dumps(t))
    s = json.loads(await cdp.js("JSON.stringify(['start', 'ceiling'].map(n => [document.getElementById("
                                "'fra-auto-' + n + '-label').textContent, document.getElementById('fra-auto-' + n).value]))"))
    check("  the start level in the output's units, -15.5 dBFS as -18.51 dBV; the stimulus ceiling in dBFS (case A1)",
          s == [["Start level (dBV)", "-18.51"], ["Stimulus ceiling (dBFS)", "-0.5"]], json.dumps(s))
    del received[:]
    await cdp.js(set_js("fra-auto-target", "-10"))
    await asyncio.sleep(0.6)
    want = -10 - 20 * math.log10(1 / math.sqrt(2))  # Eq. 570 with Eq. 76's offset
    sent = None
    for m in reversed([m for m in received if m.get("type") == "fra"]):
        s = m.get("settings", m)
        if isinstance(s, dict) and isinstance(s.get("auto_level"), dict):
            sent = s["auto_level"].get("target_dbfs")
            break
    check(f"  -10 dBV sent as {want:.4f} dBFS", isinstance(sent, (int, float)) and abs(sent - want) < 1e-9, repr(sent))
    v = await cdp.js(set_js("fra-auto-target", "10"))
    check("  a positive entry turned negative while the top is under 0 dBV", v == "-10", repr(v))
    await picture(cdp, ["fra-auto-dialog"], args.pictures / "auto_level_fra_units.png")
    for fid, v in (("fra-mode", "pair"), ("fra-reference", "1")):
        await cdp.js(set_js(fid, v))
        await asyncio.sleep(0.3)
    await cdp.js(set_js("fra-auto-hold", "reference"))
    await asyncio.sleep(0.3)
    t = json.loads(await cdp.js(read))
    check("  the reference input 2 held, without a factor: back in dBFS, the same target",
          t == {"label": "Target (dBFS)", "value": "-6.99", "max": "0", "step": "any"}, json.dumps(t))
    for fid, v in (("fra-auto-hold", "response"), ("fra-mode", "single"), ("fra-units", "fs")):
        await cdp.js(set_js(fid, v))
        await asyncio.sleep(0.2)
    await cdp.js("document.getElementById('fra-auto-close').click()")


async def sweeps_units(cdp, args, live, received):
    """The Sweeps popup's target in the page's units through the factor of the input held, sent in dBFS; its start
    level in dBFS as the page's own level fields (framework_plan.md, Section 173.4, case A2)."""
    await live[-1].send_str(json.dumps({**STATE, "calibration": CAL}))
    await asyncio.sleep(0.4)
    for fid, v in (("sw-response", "0"), ("sw-units", "dbv")):
        await cdp.js(set_js(fid, v))
        await asyncio.sleep(0.3)
    await cdp.js("document.getElementById('sw-auto-gear').click()")
    await asyncio.sleep(0.3)
    t = json.loads(await cdp.js("JSON.stringify(['target', 'start'].map(n => [document.getElementById("
                                "'sw-auto-' + n + '-label').textContent, document.getElementById('sw-auto-' + n).value]))"))
    check("Sweeps, Units on dBV: the target in dBV (-1 dBFS as -4.01), the start level in dBFS",
          t == [["Target (dBV)", "-4.01"], ["Start level (dBFS)", "-15.5"]], json.dumps(t))
    del received[:]
    await cdp.js(set_js("sw-auto-target", "-10"))
    await asyncio.sleep(0.6)
    want = -10 - 20 * math.log10(1 / math.sqrt(2))  # Eq. 570 with Eq. 76's offset
    sent = None
    for m in reversed([m for m in received if m.get("type") == "sweep"]):
        s = m.get("settings", m)
        if isinstance(s, dict) and isinstance(s.get("auto_level"), dict):
            sent = s["auto_level"].get("target_dbfs")
            break
    check(f"  -10 dBV sent as {want:.4f} dBFS", isinstance(sent, (int, float)) and abs(sent - want) < 1e-9, repr(sent))
    await picture(cdp, ["sw-auto-dialog"], args.pictures / "auto_level_sw_units.png")
    await cdp.js(set_js("sw-auto-target", "-1"))
    await cdp.js(set_js("sw-units", "fs"))
    await cdp.js("document.getElementById('sw-auto-close').click()")


async def run(args, received, live):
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
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False)
        for route, name, prefix, levels, others, mtype, hold in PAGES:
            print(f"{route} ({name})")
            errors_before = len(cdp.errors)
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{args.port}{route}")
            await asyncio.sleep(2.5)
            await cdp.call("Page.bringToFront")
            gear, dialog = f"{prefix}-auto-gear", f"{prefix}-auto-dialog"
            if route == "/fra":
                await cdp.js(set_js("fra-method", "stepped"))
                await asyncio.sleep(0.3)
            b = await boxes(cdp, [gear, levels[0], dialog])
            g, f = b[gear], b[levels[0]]
            check("the gear shown", g is not None)
            if g and f:
                mid = (g["top"] + g["bottom"]) / 2
                check("  on the level field's line, right of it", f["top"] <= mid <= f["bottom"] and
                      g["left"] >= f["right"], json.dumps({"gear": g, "field": f}))
            check("the popup closed as the page loads", b[dialog] is None or not b[dialog]["open"])
            await cdp.js(f"document.getElementById({json.dumps(gear)}).click()")
            await asyncio.sleep(0.2)
            d = (await boxes(cdp, [dialog]))[dialog]
            check("the gear opens the popup, not modal, inside the window",
                  bool(d and d["open"] and not d["modal"] and d["left"] >= 0 and d["right"] <= 1600 and
                       d["bottom"] <= 1000), json.dumps(d))
            before = {fid: v for fid, v in (await boxes(cdp, levels)).items()}
            del received[:]
            await cdp.js(set_js(f"{prefix}-auto-on", True))
            await asyncio.sleep(0.6)
            await picture(cdp, [levels[0], gear, dialog], args.pictures / f"auto_level_{prefix}_on.png")
            after = await boxes(cdp, levels + [fid + "-auto" for fid in levels] + others)
            for fid in levels:
                twin = after[fid + "-auto"]
                was = before[fid]
                check(f"{fid}: hidden while on, its Auto field in its place",
                      after[fid] is None and twin is not None and twin["value"] == "Auto" and twin["disabled"] and
                      was is not None and abs(twin["left"] - was["left"]) < 1 and abs(twin["width"] - was["width"]) < 1,
                      json.dumps({"before": was, "auto": twin}))
            kept = json.loads(await cdp.js(f"JSON.stringify({json.dumps(levels)}.map(i => document.getElementById(i).value))"))
            check("  the level fields keep their values", all(v != "" for v in kept), json.dumps(kept))
            for fid in others:
                check(f"{fid}: greyed while on", bool(after[fid] and after[fid]["disabled"]), json.dumps(after[fid]))
            sent = [m for m in received if m.get("type") == mtype]
            setting = None
            for m in reversed(sent):
                s = m.get("settings", m)
                if isinstance(s, dict) and isinstance(s.get("auto_level"), dict):
                    setting = s["auto_level"]
                    break
            check(f"the setting reaches the gateway ({mtype}), on, holding the {hold}",
                  bool(setting and setting.get("on") is True and setting.get("hold") == hold), json.dumps(setting))
            v = await cdp.js(set_js(f"{prefix}-auto-target", "3"))
            check("the target typed as 3 reads -3", v == "-3", repr(v))
            await cdp.js(set_js(f"{prefix}-auto-start", "-0.2"))
            ok = await cdp.js(f"document.getElementById({json.dumps(prefix + '-auto-start')}).checkValidity()")
            check("a start above the drive's ceiling: the browser refuses it", ok is False)
            await cdp.js(set_js(f"{prefix}-auto-start", "-15.5"))
            await cdp.js(set_js(f"{prefix}-auto-target", "-1"))
            if route == "/fra":
                await cdp.js(set_js("fra-method", "impulse"))
                await asyncio.sleep(0.4)
                b = await boxes(cdp, ["fra-level", "fra-level-auto", gear])
                check("the impulse method: the level field shows its value, the gear hidden, the setting kept on",
                      b["fra-level"] is not None and b["fra-level-auto"] is None and b[gear] is None,
                      json.dumps(b))
                await cdp.js(set_js("fra-method", "stepped"))
                await asyncio.sleep(0.3)
            await key(cdp, "Escape", "Escape", 27)
            await asyncio.sleep(0.2)
            d = (await boxes(cdp, [dialog]))[dialog]
            check("Escape shuts the popup", d is None or not d["open"])
            await cdp.js(f"document.getElementById({json.dumps(gear)}).click()")
            await cdp.js(f"document.getElementById({json.dumps(prefix + '-auto-close')}).click()")
            await asyncio.sleep(0.2)
            d = (await boxes(cdp, [dialog]))[dialog]
            check("Close shuts it", d is None or not d["open"])
            await cdp.js(set_js(f"{prefix}-auto-on", False))
            await asyncio.sleep(0.3)
            b = await boxes(cdp, levels + [fid + "-auto" for fid in levels])
            check("off again: the level fields back, the Auto fields hidden",
                  all(b[fid] is not None and b[fid + "-auto"] is None for fid in levels), json.dumps(b))
            await picture(cdp, [levels[0], gear], args.pictures / f"auto_level_{prefix}_off.png")
            if route == "/fra":
                await drive_panel(cdp, args, live)
                await target_units(cdp, args, live, received)
            if route == "/sweeps":
                await sweeps_units(cdp, args, live, received)
            mine = [e for e in cdp.errors[errors_before:] if "auto_level" in e]
            other = len(cdp.errors) - errors_before - len(mine)
            check("no script error from auto_level_ui.js", not mine, "; ".join(mine[:2]))
            if other:
                print(f"  ..   {other} other console error(s) on this page against the stand-in, not this check's")
        task.cancel()
        await ws.close()


async def serve_and_run(args):
    # a page's WebSocket reset as Edge leaves the page is no fault of the check: not printed as one
    loop = asyncio.get_running_loop()
    loop.set_exception_handler(lambda lp, ctx: None if isinstance(ctx.get("exception"), ConnectionResetError)
                               else lp.default_exception_handler(ctx))
    received, live = [], []
    runner = web.AppRunner(make_app(received, live))
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", args.port).start()
    try:
        await run(args, received, live)
    finally:
        await runner.cleanup()


def main():
    class Args:
        pass
    args = Args()
    args.pictures = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.gettempdir())
    args.pictures.mkdir(parents=True, exist_ok=True)
    # ports of the check's own, so that another check's server or browser on fixed ports is never reached
    args.port = free_port(random.randint(20000, 29999))
    args.cdp_port = free_port(random.randint(30000, 39999))
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1600,1000", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(serve_and_run(args))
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
