"""Renders the FRA page's Time response panel (step & impulse from stepped-sine direct IFFT overlaid with pole-zero
curve fit) in a headless browser against a synthetic 2nd-order RLC low-pass response, using the compiled C++ gateway
math via `fra_check --time-reply`. Nothing plays sound.

    python frontend/checks/fra_time_render_check.py [--out DIR] [--fra-check PATH]"""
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


# Synthetic 2nd-order underdamped RLC low-pass: f0 = 500 Hz, Q = 2.0 (zeta = 0.25 => ~44.4% step overshoot).
F0 = 500.0
Q = 2.0
ZETA = 1.0 / (2.0 * Q)
P_RE = -ZETA * F0
P_IM = F0 * float(np.sqrt(1.0 - ZETA * ZETA))


def synthetic_rlc():
    f = 10.0 * (2000.0 ** (np.arange(120) / 119.0))
    s = 1j * f
    h = (F0 ** 2) / (s ** 2 + s * (F0 / Q) + F0 ** 2)
    return f, h


F, H = synthetic_rlc()
NONE = [None] * len(F)
RESULT = {
    "type": "fra_result", "run": 1, "method": "stepped", "output": 0, "response": 0, "reference": -1,
    "normalized": False, "level_dbfs": -20, "settle_ms": 50, "dwell_ms": 100, "sample_rate": RATE,
    "rows": [
        [round(float(x), 6) for x in F],
        [round(float(x), 6) for x in 20.0 * np.log10(np.abs(H))],
        [round(float(x), 6) for x in np.degrees(np.angle(H))],
        NONE, NONE, NONE, NONE, NONE, NONE, NONE,
        [60.0] * len(F), [-20.0] * len(F), NONE,
    ],
}

FIT_REPLY = {
    "type": "fra_fit", "ok": True, "why": "good",
    "gain": F0 ** 2, "delay": 0.0,
    "poles": [[P_RE, P_IM]], "pole_fixed": [False],
    "zeros": [], "zero_fixed": [],
    "cancelled": 0, "free_poles": 2, "free_zeros": 0,
    "has_noise": True, "chi2_nu": 0.01, "score": 0.01,
    "es_db": -120.0, "ns_db": -60.0, "points": len(F),
    "f_lo": float(F[0]), "f_hi": float(F[-1]),
    "steps": [[2, 0, 0.01]],
}


def stream(direction):
    return {
        "direction": direction,
        "device": "Speakers (stand-in)" if direction == "output" else "Microphone (stand-in)",
        "state": "running", "share_mode": "shared", "wait_mode": "event", "rate": RATE, "channels": 2,
        "format": "float32", "buffer_frames": 480, "measured_rate_hz": RATE, "session": 1, "counters": {},
        "processing": {"mode": "shared", "raw_active": False},
    }


STATE = {
    "type": "state", "status": "running", "level": "ok", "engine": {"pid": 100}, "fra_available": True,
    "fra_phase": "idle", "input": stream("input"), "output": stream("output"), "filter": {"active": False},
    "fra_out": {"outputs": 1, "playing": False, "shared": {}},
}


def run_cpp_time_reply(fra_check_bin, msg):
    with tempfile.TemporaryDirectory() as td:
        req = Path(td) / "req.json"
        out = Path(td) / "out.json"
        req.write_text(json.dumps(msg), encoding="utf-8")
        subprocess.run([str(fra_check_bin), "--time-reply", str(req), str(out)], check=True)
        return out.read_text(encoding="utf-8")


def make_app(fra_check_bin, received):
    async def ws_handler(request):
        ws = web.WebSocketResponse(max_msg_size=64 * 1024 * 1024)
        await ws.prepare(request)
        for m in (STATE, RESULT):
            await ws.send_str(json.dumps(m))
            await asyncio.sleep(0.2)
        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
            m = json.loads(msg.data)
            received.append(m)
            if m.get("type") == "fra" and m.get("action") == "time_response":
                reply_text = await asyncio.to_thread(run_cpp_time_reply, fra_check_bin, m)
                await ws.send_str(reply_text)
            elif m.get("type") == "fra" and m.get("action") == "fit":
                await ws.send_str(json.dumps(dict(FIT_REPLY, id=m.get("id"), settings=m.get("settings"))))
        return ws

    app = web.Application()
    app.router.add_get("/fra", lambda r: web.FileResponse(WEB / "fra.html"))
    app.router.add_get("/theme.css", lambda r: web.Response(text="", content_type="text/css"))
    app.router.add_get("/favicon.ico", lambda r: web.Response(status=204))
    app.router.add_get("/ws", ws_handler)
    app.router.add_static("/static/", WEB)
    return app


async def shot(cdp, path, selector):
    box = await cdp.js(
        f"(() => {{ const e = document.querySelector('{selector}'); e.scrollIntoView({{block: 'center'}});"
        " const r = e.getBoundingClientRect();"
        " return {x: Math.max(0, r.left), y: Math.max(0, r.top), w: r.width, h: r.height}; })()"
    )
    await cdp.frames(2)
    r = await cdp.call(
        "Page.captureScreenshot", format="png",
        clip={"x": box["x"], "y": box["y"], "width": box["w"], "height": box["h"], "scale": 1},
    )
    Path(path).write_bytes(base64.b64decode(r["data"]))
    print(f"  screenshot {path}")


async def wait_series(cdp, want_count, timeout=8.0):
    deadline = asyncio.get_event_loop().time() + timeout
    while asyncio.get_event_loop().time() < deadline:
        n = await cdp.js("typeof timeDrawnSeries !== 'undefined' ? timeDrawnSeries.length : 0")
        if n >= want_count:
            await cdp.frames(3)
            return n
        await asyncio.sleep(0.1)
    return await cdp.js("typeof timeDrawnSeries !== 'undefined' ? timeDrawnSeries.length : 0")


async def run_check(fra_check_bin, out_dir):
    received = []
    app = make_app(fra_check_bin, received)
    runner = web.AppRunner(app)
    await runner.setup()
    port = free_port(random.randint(20000, 29999))
    cdp_port = free_port(random.randint(30000, 39999))
    await web.TCPSite(runner, "127.0.0.1", port).start()

    profile = Path(tempfile.mkdtemp(prefix="scm-fra-time-"))
    edge = subprocess.Popen(
        [str(EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
         "--no-default-browser-check", "--disable-extensions", "--mute-audio",
         f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
         "--window-size=1440,960", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        async with ClientSession() as http:
            t0 = time.monotonic()
            while True:
                try:
                    targets = await (await http.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()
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
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1440, height=960, deviceScaleFactor=1, mobile=False)
            await cdp.call("Page.bringToFront")
            await open_page(cdp, f"http://127.0.0.1:{port}", "/fra",
                            "document.readyState === 'complete' && typeof fitUi === 'object' && !!result")
            await cdp.frames()
            check("no JavaScript errors on load", not cdp.exceptions, "; ".join(cdp.exceptions[:3]))

            # 1. Wait for stepped-sine IFFT step response to render on #fra-time-panel.
            await cdp.js("document.getElementById('fra-time-span').value = '5'; "
                         "document.getElementById('fra-time-span').dispatchEvent(new Event('change'));")
            n = await wait_series(cdp, 1)
            check("stepped-sine IFFT series rendered", n == 1, f"count={n}")
            info1 = await cdp.js("document.getElementById('fra-time-info').textContent")
            check("step metrics shown (steady & overshoot)", "steady" in info1 and "overshoot" in info1, info1)
            await shot(cdp, out_dir / "step_ifft.png", "#fra-time-panel")

            # 2. Run Fit... and overlay the exact 2-pole RLC model on top of the IFFT step response.
            await cdp.js("document.getElementById('fra-hist-fit').click();")
            await cdp.frames(2)
            await cdp.js("Array.from(document.querySelectorAll('#fra-fit-dialog button')).find(b => b.textContent.trim() === 'Fit')?.click();")
            n2 = await wait_series(cdp, 2)
            check("step response shows IFFT + pole-zero overlay", n2 == 2, f"count={n2}")
            info2 = await cdp.js("document.getElementById('fra-time-info').textContent")
            check("info line shows both Measured and Fit metrics", "Measured:" in info2 and "fit #1:" in info2, info2)
            await cdp.js("document.getElementById('fra-fit-dialog').close();")
            await cdp.frames(2)
            await shot(cdp, out_dir / "step_with_pz_overlay.png", "#fra-time-panel")

            # 2b. Move pointer over t ~ 1.0 ms (peak overshoot) and verify cursor/marker readout.
            pt = await cdp.js(
                "(() => { const r = timePlot.canvas.getBoundingClientRect();"
                " const frac = (1.0 - timeViewRange.t0) / (timeViewRange.t1 - timeViewRange.t0);"
                " return {x: r.left + timePlot.m.l + frac * timePlot.pw, y: r.top + timePlot.m.t + timePlot.ph * 0.5}; })()"
            )
            await cdp.mouse("mouseMoved", pt["x"], pt["y"])
            await cdp.frames(3)
            cur = await cdp.js("document.getElementById('fra-time-cursor').textContent")
            check("pointer hover updates marker readout near peak", "1.00" in cur and "1.44" in cur and "fit #1" in cur, cur)
            await shot(cdp, out_dir / "step_cursor.png", "#fra-time-panel")
            await cdp.mouse("mouseMoved", 2, 2)
            await cdp.frames(2)

            # 3. Switch View to Impulse response (both solid IFFT and dashed pz_fit in 1/s).
            await cdp.js("document.getElementById('fra-time-kind').value = 'impulse'; "
                         "document.getElementById('fra-time-kind').dispatchEvent(new Event('change'));")
            await cdp.frames(4)
            info3 = await cdp.js("document.getElementById('fra-time-info').textContent")
            check("impulse response view shows peak in 1/s", "1/s" in info3, info3)
            await shot(cdp, out_dir / "impulse_with_pz_overlay.png", "#fra-time-panel")

            # 4. Switch back to Step response and toggle DC = Taper (AC).
            await cdp.js("document.getElementById('fra-time-kind').value = 'step'; "
                         "document.getElementById('fra-time-kind').dispatchEvent(new Event('change')); "
                         "document.getElementById('fra-time-dc').value = 'taper'; "
                         "document.getElementById('fra-time-dc').dispatchEvent(new Event('change'));")
            await cdp.frames(2)
            await wait_series(cdp, 2)
            info4 = await cdp.js("document.getElementById('fra-time-info').textContent")
            check("DC taper mode updates steady state to 0", "Measured: steady" in info4 and "0.000" in info4, info4)
            check("info line has no raw HTML tags", "<span" not in info2 and "<span" not in info3 and "<span" not in info4)

            # 5. Minimize & Restore.
            await cdp.js("document.getElementById('fra-time-min').click();")
            await cdp.frames(2)
            folded = await cdp.js("document.getElementById('fra-time-panel').classList.contains('minimized')")
            check("time panel minimizes", bool(folded))
            await cdp.js("document.getElementById('fra-time-min').click();")
            await cdp.frames(2)
            restored = not await cdp.js("document.getElementById('fra-time-panel').classList.contains('minimized')")
            check("time panel restores", bool(restored))
            check("no JavaScript errors at end", not cdp.exceptions, "; ".join(cdp.exceptions[:3]))
            task.cancel()
            await ws.close()
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
        await runner.cleanup()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path(tempfile.gettempdir()) / "fra-time-render"))
    ap.add_argument("--fra-check", default=None,
                    help="the gateway's fra_check program (default: from the gateway's preset builds or SCM_GATEWAY_BIN)")
    args = ap.parse_args()
    try:
        fra_check_bin = Path(args.fra_check) if args.fra_check else programs.gateway_tool("fra_check")
    except FileNotFoundError as e:
        sys.exit(f"{e}; or pass --fra-check PATH")
    if not fra_check_bin.is_file():
        sys.exit(f"fra_check not found at {fra_check_bin}; pass --fra-check PATH")
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    asyncio.run(run_check(fra_check_bin, out_dir))
    if FAILED:
        print(f"FAILED ({len(FAILED)}): {', '.join(FAILED)}")
        sys.exit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
