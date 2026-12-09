"""Renders the impedance page (frontend/web/impedance.html) in a headless Microsoft Edge with a fresh temporary profile,
operates its controls and saves screenshots, so that the drawing can be looked at and JavaScript errors are caught.

No engine and no sound: a small web server serves the page and the gateway's impedance service
(scm_client/impedanceweb.py), whose commands are answered by a stand-in, and the stepped sines' results come from a
simulated fixture in the series mode (checks/impedance_check.py). The page's messages go to the service as they would
in the gateway, and the server sends back the state and the result.

  1. The page loads without script errors; the plots, the steps and the equation are there.
  2. Each of four combinations of skipped steps shows its equation with as many greyed terms as steps not used, the
     same number of greyed definition rows, and one warning per step not used; input U2's type is marked unused
     while the open is used (series mode).
  3. The cursor over the |Z| plot fills the readout table and the definitions' values.
  4. The shunt mode shows its own equation.
  5. The spot mode's readout and strip chart fill with a reading.
  6. A narrow window stacks the panels.

Each check prints its result; the screenshots go to --out (default: a new temporary folder).

    python frontend/checks/impedance_page_render_check.py [--out DIR]"""
import argparse
import asyncio
import json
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
sys.path.insert(0, str(FRONTEND / "checks"))
import gateway  # noqa: E402
from scm_client import impedance as IM  # noqa: E402
from scm_client import layout as L  # noqa: E402
import impedance_check as IC  # noqa: E402
from page_render_check import EDGE, Cdp  # noqa: E402

WEB = FRONTEND / "web"
FAILED = []


def check(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}{': ' + str(detail) if detail != '' else ''}")


class FakeEngine:
    pid, heartbeat_ms = 1, 0


def rows_of(f, h):
    db, deg = 20 * np.log10(np.abs(h)), np.degrees(np.angle(h))
    return [list(map(float, f)), list(map(float, db)), list(map(float, deg)), list(map(float, db)),
            list(map(float, deg)), [0.999] * len(f)]


async def simulated_service(data_dir):
    """A gateway object, not started, with every step and the device measured on a simulated series fixture."""
    gw = gateway.Gateway(30.0)
    n = [0]

    async def fake_cmd(code, target=0, args=(), iargs=(), text=""):
        n[0] += 1
        return {"status": L.CS_DONE, "result_code": 0, "results": [float(n[0]), 31.0, 10.0, 1.0], "reply": "ok"}
    gw._cmd = fake_cmd
    gw.engine = FakeEngine()
    gw.recordings.cfg["dir"] = str(data_dir)
    gw.input_info = lambda: {"rate": 48000, "device": "Simulated input", "output_device": "Simulated output"}
    svc = gw.impedance
    IC.random.seed(5)
    f = np.geomspace(20, 20e3, 31)
    fx = IC.Fixture(f, "series")
    w = 2 * np.pi * f
    # a plausible fixture: 100 Ohm entered (the true one 0.3 % high), the line input's 60 kOhm with 200 pF of cable,
    # 0.5 pF across the clips, 0.12 Ohm and 0.6 uH of return lead, the channels 0.1 dB apart
    fx.r_spec = {"ohm": 100.0, "extra": "none", "c_pf": 0.0, "l_nh": 0.0}
    fx.r = np.full(f.shape, 100.3 + 0j)
    fx.z_in2 = 1 / (1 / 60e3 + 1j * w * 200e-12)
    fx.y_p = 1j * w * 0.5e-12
    fx.z_l = 0.12 + 1j * w * 0.6e-6
    fx.g, fx.k = 10 ** (0.1 / 20) * np.exp(1j * 0.002), 1e-5
    std = {"ohm": 100.0, "extra": "l", "c_pf": 0.0, "l_nh": 12.0}
    z_dev = 6.2 + 1j * w * 0.35e-3 + 1 / (1j * w * 470e-6)  # a loudspeaker-like series R, L, C
    await svc.handle({"action": "settings", "mode": "series", "u1": 0, "u2": 1, "r": fx.r_spec, "std": std,
                      "input_type": "line", "points": 31})
    readings = {"thru": fx.g * (1 + fx.k) * np.ones(f.shape), "open": fx.measured(None),
                "short": fx.measured(np.zeros(f.shape)), "load": fx.measured(IM.element_z(std, f)),
                "device": fx.measured(z_dev)}
    for role in ("thru", "open", "short", "load", "device"):
        await svc.handle({"action": "measure", "role": role})
        await svc.on_fra_result(svc.pending["run"], rows_of(f, readings[role]), {"reference": 0, "response": 1})
    await svc.handle({"action": "set_save", "name": "speaker jig", "comment": "simulated"})
    return gw, svc, readings


def state_message(gw, svc):
    return json.dumps({"type": "state", "status": "simulated fixture, no engine", "level": "ok",
                       "engine": {"pid": 1, "heartbeat_ms": 0},
                       "input": {"state": "running", "rate": 48000, "channels": 2, "device": "Simulated input",
                                 "counters": {"clipped_samples": 0}},
                       "output": {"state": "running", "rate": 48000, "channels": 2, "device": "Simulated output",
                                  "counters": {"clipped_samples": 0}},
                       "fra_available": True, "fra_phase": "complete", "impedance": svc.state()}, allow_nan=False)


async def serve(gw, svc, readings, port):
    sockets = set()

    async def push():
        for ws in list(sockets):
            await ws.send_str(state_message(gw, svc))
            if svc.result is not None:
                await ws.send_str(json.dumps(svc.result, allow_nan=False))

    async def ws_handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        sockets.add(ws)
        await ws.send_str(state_message(gw, svc))
        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
            m = json.loads(msg.data)
            if m.get("type") == "views" and m.get("impedance"):
                await push()
            elif m.get("type") == "impedance":
                await svc.handle(m)
                if m.get("action") == "spot_start" and svc.spot["on"]:
                    sent = []
                    orig = gw._broadcast

                    async def capture(data, view=None, sockets_=None):
                        if view == "impedance":
                            sent.append(data)
                    gw._broadcast = capture
                    f = np.geomspace(20, 20e3, 31)
                    h = readings["device"]
                    for t in range(30):  # thirty readings with a little noise
                        hi = complex(np.interp(np.log(1000.0), np.log(f), h.real) * (1 + 2e-4 * np.sin(t)),
                                     np.interp(np.log(1000.0), np.log(f), h.imag))
                        demods = [{"enabled": False} for _ in range(8)]
                        demods[6] = {"enabled": True, "settled": t > 5, "overload": False, "ref_missing": False,
                                     "x": hi.real, "y": hi.imag, "mean_x": hi.real, "mean_y": hi.imag,
                                     "std_x": 2e-6, "std_y": 2e-6, "ref_hz": 1000.0}
                        await svc.on_lockin({"demods": demods})
                    gw._broadcast = orig
                    for k, data in enumerate(sent):  # spread over the last 30 s, as the lock-in would send them
                        d = json.loads(data)
                        d["time"] = time.time() - (len(sent) - k)
                        await ws.send_str(json.dumps(d))
                await push()
        sockets.discard(ws)
        return ws

    async def theme(request):
        return web.Response(text=":root { --accent: #0F6CBD; --accent-dark1: #0F6CBD; --accent-dark2: #0F548C; }",
                            content_type="text/css")

    app = web.Application()
    svc.add_routes(app, WEB)
    app.router.add_get("/theme.css", theme)
    app.router.add_get("/favicon.ico", lambda request: web.Response(status=204))  # as the gateway answers it
    app.router.add_get("/ws", ws_handler)
    app.router.add_static("/static/", WEB)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", port)
    await site.start()
    return runner


async def run(args, out):
    data_dir = Path(tempfile.mkdtemp(prefix="impedance-render-data-"))
    gw, svc, readings = await simulated_service(data_dir)
    runner = await serve(gw, svc, readings, args.port)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(EDGE), "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                             "--disable-extensions", "--mute-audio", f"--remote-debugging-port={args.cdp_port}",
                             f"--user-data-dir={profile}", "--window-size=1600,1000", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        async with ClientSession() as http:
            t0 = time.monotonic()
            while True:
                try:
                    targets = await (await http.get(f"http://127.0.0.1:{args.cdp_port}/json/list")).json()
                    page = next(t for t in targets if t.get("type") == "page")
                    break
                except (OSError, StopIteration, ValueError):
                    if time.monotonic() - t0 > 20:
                        raise
                    await asyncio.sleep(0.3)
            ws = await http.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
            cdp = Cdp(ws)
            pump = asyncio.create_task(cdp.pump())
            for m in ("Runtime.enable", "Log.enable", "Page.enable"):
                await cdp.call(m)
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1,
                           mobile=False)
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{args.port}/impedance")
            await asyncio.sleep(2.5)

            print("1. The page")
            check("no script errors on loading", not cdp.errors, cdp.errors)
            check("the result arrived", await cdp.js("Boolean(result && result.f.length === 31)"))
            check("four calibration steps", await cdp.js("document.querySelectorAll('#imp-steps tr').length") == 4)
            check("the equation is MathML", await cdp.js("document.querySelectorAll('#imp-equation math').length") == 1)
            await cdp.shot(out / "impedance_page_all_steps.png")

            print("2. Skipped steps")
            for combo in ([], ["short"], ["thru"], ["open", "load"]):
                for s in IM.STEPS:
                    want = s not in combo
                    await cdp.js(f"(() => {{ const b = document.getElementById('imp-use-{s}'); if (b.checked !== {str(want).lower()}) "
                                 f"{{ b.checked = {str(want).lower()}; b.dispatchEvent(new Event('change')); }} }})()")
                await asyncio.sleep(0.8)
                grey = await cdp.js("document.querySelectorAll('#imp-equation [mathcolor]').length")
                rows = await cdp.js("document.querySelectorAll('#imp-defs tr.imp-skipped').length")
                warns = await cdp.js("document.querySelectorAll('#imp-warnings li').length")
                name = ", ".join(combo) or "none"
                check(f"skipped {name}: greyed terms", grey == len(combo), grey)
                check(f"skipped {name}: greyed definitions", rows == len(combo), rows)
                check(f"skipped {name}: warnings", warns == len(combo), warns)
                label = await cdp.js("document.getElementById('imp-input-type-label').textContent")
                check(f"skipped {name}: input U2's type marked unused only while the open is used (series mode)",
                      label.endswith("(unused)") == ("open" not in combo), label)
                await cdp.shot(out / f"impedance_page_skip_{'_'.join(combo) or 'none'}.png")
            for s in IM.STEPS:
                await cdp.js(f"(() => {{ const b = document.getElementById('imp-use-{s}'); if (!b.checked) "
                             f"{{ b.checked = true; b.dispatchEvent(new Event('change')); }} }})()")
            await asyncio.sleep(0.8)

            print("3. The cursor")
            box = await cdp.js("(() => { const r = document.getElementById('imp-abs').getBoundingClientRect(); "
                               "return [r.left + r.width * 0.55, r.top + r.height / 2]; })()")
            await cdp.call("Input.dispatchMouseEvent", type="mouseMoved", x=box[0], y=box[1])
            await asyncio.sleep(0.5)
            cells = await cdp.js("document.querySelectorAll('#imp-cursor-table td').length")
            check("the readout table filled", cells >= 30, cells)
            vals = await cdp.js("Array.from(document.querySelectorAll('#imp-defs td.imp-val')).map(t => t.textContent)")
            check("the definitions carry the values at the cursor", all(v not in ("", "-") for v in vals), vals)
            await cdp.shot(out / "impedance_page_cursor.png")

            print("4. The shunt mode")
            await cdp.js("(() => { const m = document.getElementById('imp-mode'); m.value = 'shunt'; "
                         "m.dispatchEvent(new Event('change')); })()")
            await asyncio.sleep(0.8)
            key = await cdp.js("document.getElementById('imp-equation').dataset.key")
            check("the shunt mode's equation", key == "shunt0", key)
            await cdp.shot(out / "impedance_page_shunt.png")
            await cdp.js("(() => { const m = document.getElementById('imp-mode'); m.value = 'series'; "
                         "m.dispatchEvent(new Event('change')); })()")
            await asyncio.sleep(0.5)

            print("5. The spot mode")
            await cdp.js("document.getElementById('imp-spot-start').click()")
            await asyncio.sleep(1.5)
            check("the spot panel shows", await cdp.js("!document.getElementById('imp-spot-panel').hidden"))
            rows = await cdp.js("document.querySelectorAll('#imp-spot-table tr').length")
            check("the spot readout has its rows", rows == 12, rows)
            await cdp.shot(out / "impedance_page_spot.png")
            await cdp.js("(() => { const s = document.getElementById('imp-strip-span'); s.value = '30'; "
                         "s.dispatchEvent(new Event('change')); })()")
            n30 = await cdp.js("strip.filter(([t]) => t >= strip.at(-1)[0] - 30).length")
            check("a span of 30 s draws the readings of its last 30 s (of 30 kept)", 0 < n30 < 31, n30)
            csv = await cdp.js("(() => { let text = null; const B = window.Blob; window.Blob = function (parts) { "
                               "text = parts.join(''); return new B(parts); }; "
                               "document.getElementById('imp-spot-csv').click(); window.Blob = B; return text; })()")
            lines = (csv or "").strip().splitlines()
            check("the spot CSV: a comment, a header and one line per reading", len(lines) == 32, len(lines))
            check("the spot CSV's header names every quantity", lines and "cs_mean" in lines[1] and "abs_spread_ohm" in lines[1],
                  lines[1] if len(lines) > 1 else "")
            await cdp.js("document.getElementById('imp-spot-stop').click()")
            await asyncio.sleep(0.5)

            print("6. A narrow window")
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1000, height=900, deviceScaleFactor=1, mobile=False)
            await asyncio.sleep(0.8)
            await cdp.shot(out / "impedance_page_narrow.png")
            check("no script errors at the end", not cdp.errors, cdp.errors)
            pump.cancel()
            await ws.close()
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        await runner.cleanup()
        shutil.rmtree(profile, ignore_errors=True)
        shutil.rmtree(data_dir, ignore_errors=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # the values carry Ω, µ and °
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    ap.add_argument("--port", type=int, default=8771)
    ap.add_argument("--cdp-port", type=int, default=9341)
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="impedance-page-"))
    out.mkdir(parents=True, exist_ok=True)
    print(f"screenshots in {out}")
    asyncio.run(run(args, out))
    print()
    print("FAILED: " + ", ".join(FAILED) if FAILED else "All impedance page checks passed.")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
