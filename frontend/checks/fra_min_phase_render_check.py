"""Renders the FRA page's Phase and Group delay panels in Measured + min, Minimum phase, and Excess phase views
in a headless browser against a synthetic 2nd-order RLC low-pass + 0.5 ms pure delay response, using the compiled
C++ gateway math via `fra_check --time-reply`. Nothing plays sound.

    python frontend/checks/fra_min_phase_render_check.py [--out DIR] [--fra-check PATH]"""
import argparse
import asyncio
import base64
import json
import os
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


# Synthetic 2nd-order underdamped RLC low-pass (f0 = 500 Hz, Q = 2.0) + 0.5 ms pure delay.
F0 = 500.0
Q = 2.0
TAU_S = 0.0005  # 0.5 ms


def synthetic_rlc_delayed():
    f = 10.0 * (2000.0 ** (np.arange(150) / 149.0))
    s = 1j * f
    h_min = (F0 ** 2) / (s ** 2 + s * (F0 / Q) + F0 ** 2)
    phi_min_deg = np.degrees(np.arctan2(-f * F0 / Q, F0 ** 2 - f ** 2))
    phi_tot_unwrapped = phi_min_deg - 360.0 * f * TAU_S
    phi_wrapped = ((phi_tot_unwrapped + 180.0) % 360.0) - 180.0
    return f, 20.0 * np.log10(np.abs(h_min)), phi_wrapped, phi_tot_unwrapped


F, MAG_DB, PHI_WRAPPED, PHI_UNWRAPPED = synthetic_rlc_delayed()
NONE = [None] * len(F)
RESULT = {
    "type": "fra_result", "run": 1, "method": "stepped", "output": 0, "response": 0, "reference": -1,
    "normalized": False, "level_dbfs": -20, "settle_ms": 50, "dwell_ms": 100, "sample_rate": RATE,
    "unwrapped_phase_deg": [round(float(x), 6) for x in PHI_UNWRAPPED],
    "rows": [
        [round(float(x), 6) for x in F],
        [round(float(x), 6) for x in MAG_DB],
        [round(float(x), 6) for x in PHI_WRAPPED],
        NONE, NONE, NONE, NONE, NONE, NONE, NONE,
        [60.0] * len(F), [-20.0] * len(F), NONE,
    ],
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


def run_cpp_reply(fra_check_bin, msg):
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
            await asyncio.sleep(0.15)
        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
            m = json.loads(msg.data)
            received.append(m)
            if m.get("type") == "fra" and m.get("action") in ("min_phase", "time_response"):
                reply_text = await asyncio.to_thread(run_cpp_reply, fra_check_bin, m)
                await ws.send_str(reply_text)
        return ws

    app = web.Application()
    app.router.add_get("/fra", lambda r: web.FileResponse(WEB / "fra.html"))
    app.router.add_get("/theme.css", lambda r: web.Response(text="", content_type="text/css"))
    app.router.add_get("/favicon.ico", lambda r: web.Response(status=204))
    app.router.add_get("/ws", ws_handler)
    app.router.add_static("/static/", WEB)
    return app


async def shot_pair(cdp, path):
    box = await cdp.js("""(() => {
        const p1 = document.getElementById('fra-phase-panel');
        const p2 = document.getElementById('fra-delay-panel');
        p1.scrollIntoView({block: 'start'});
        const r1 = p1.getBoundingClientRect();
        const r2 = p2.getBoundingClientRect();
        const x = Math.max(0, Math.min(r1.left, r2.left));
        const y = Math.max(0, Math.min(r1.top, r2.top));
        const right = Math.max(r1.right, r2.right);
        const bottom = Math.max(r1.bottom, r2.bottom);
        return {x, y, w: right - x, h: bottom - y};
    })()""")
    await cdp.frames(2)
    r = await cdp.call(
        "Page.captureScreenshot", format="png",
        clip={"x": box["x"], "y": box["y"], "width": box["w"], "height": box["h"], "scale": 1},
    )
    Path(path).write_bytes(base64.b64decode(r["data"]))
    print(f"  screenshot {path}")


async def wait_min_phase(cdp, timeout=8.0):
    deadline = asyncio.get_event_loop().time() + timeout
    while asyncio.get_event_loop().time() < deadline:
        n = await cdp.js("typeof minPhaseCache !== 'undefined' ? minPhaseCache.size : 0")
        if n > 0:
            await cdp.frames(3)
            return n
        await asyncio.sleep(0.1)
    return 0


async def hover_phase_at_freq(cdp, freq_hz):
    box = await cdp.js(f"""(() => {{
        const c = document.getElementById('fra-phase');
        const r = c.getBoundingClientRect();
        const fLo = Math.log10({float(F[0])}), fHi = Math.log10({float(F[-1])});
        const frac = (Math.log10({freq_hz}) - fLo) / (fHi - fLo);
        return {{x: r.left + 64 + frac * (r.width - 80), y: r.top + r.height * 0.5}};
    }})()""")
    await cdp.mouse("mouseMoved", box["x"], box["y"])
    await cdp.frames(2)


async def run(out_dir, fra_check_bin):
    received = []
    app = make_app(fra_check_bin, received)
    runner = web.AppRunner(app)
    await runner.setup()
    port = free_port(random.randint(20000, 29999))
    cdp_port = free_port(random.randint(30000, 39999))
    await web.TCPSite(runner, "127.0.0.1", port).start()

    profile = Path(tempfile.mkdtemp(prefix="scm-fra-mp-"))
    edge = subprocess.Popen(
        [str(EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
         "--no-default-browser-check", "--disable-extensions", "--mute-audio",
         f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
         "--window-size=1440,1100", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    task = None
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
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1440, height=1100,
                           deviceScaleFactor=1, mobile=False)
            await cdp.call("Page.bringToFront")
            await open_page(cdp, f"http://127.0.0.1:{port}", "/fra",
                            "document.readyState === 'complete' && document.getElementById('fra-phase-kind') !== null && !!result")
            await cdp.frames(3)
            check("no JavaScript errors on load", not cdp.exceptions, "; ".join(cdp.exceptions[:3]))

            # Show Group delay panel and switch to Measured + min.
            await cdp.js("""(() => {
                const cb = document.getElementById('fra-show-delay');
                if (!cb.checked) { cb.checked = true; cb.dispatchEvent(new Event('change')); }
                const sel = document.getElementById('fra-phase-kind');
                sel.value = 'both';
                sel.dispatchEvent(new Event('change'));
            })()""")
            n_cached = await wait_min_phase(cdp)
            check("min_phase gateway reply cached", n_cached >= 1, f"cache size={n_cached}")

            await hover_phase_at_freq(cdp, 500.0)
            both_phase_txt = await cdp.js("document.getElementById('fra-phase-cursor').textContent")
            both_delay_txt = await cdp.js("document.getElementById('fra-delay-cursor').textContent")
            both_title = await cdp.js("document.getElementById('fra-delay-title').textContent")
            check("both view: delay title", both_title == "Group delay (with min)", both_title)
            check("both view: phase cursor shows measured and min", "min " in both_phase_txt, both_phase_txt)
            check("both view: delay cursor shows measured and min", "min " in both_delay_txt, both_delay_txt)
            if out_dir:
                await shot_pair(cdp, out_dir / "fra-phase-both.png")

            # Minimum phase alone.
            await cdp.js("""(() => {
                const sel = document.getElementById('fra-phase-kind');
                sel.value = 'min';
                sel.dispatchEvent(new Event('change'));
            })()""")
            await cdp.frames(3)
            await hover_phase_at_freq(cdp, 500.0)
            min_phase_txt = await cdp.js("document.getElementById('fra-phase-cursor').textContent")
            min_delay_txt = await cdp.js("document.getElementById('fra-delay-cursor').textContent")
            min_title = await cdp.js("document.getElementById('fra-delay-title').textContent")
            check("min view: delay title", min_title == "Minimum group delay", min_title)
            check("min view: phase matches RLC near 500 Hz (~-93.6 deg at 508 Hz)", "min " in min_phase_txt and "-93." in min_phase_txt, min_phase_txt)
            check("min view: delay cursor shows min only (~1.22 ms)", "min " in min_delay_txt and "1.73" not in min_delay_txt and "1.22" in min_delay_txt, min_delay_txt)
            if out_dir:
                await shot_pair(cdp, out_dir / "fra-phase-min.png")

            # Excess phase alone (pure 0.5 ms delay => -180 deg at 1 kHz, flat 0.50 ms group delay).
            await cdp.js("""(() => {
                const sel = document.getElementById('fra-phase-kind');
                sel.value = 'excess';
                sel.dispatchEvent(new Event('change'));
            })()""")
            await cdp.frames(3)
            await hover_phase_at_freq(cdp, 1000.0)
            exc_phase_txt = await cdp.js("document.getElementById('fra-phase-cursor').textContent")
            exc_delay_txt = await cdp.js("document.getElementById('fra-delay-cursor').textContent")
            exc_title = await cdp.js("document.getElementById('fra-delay-title').textContent")
            check("excess view: delay title", exc_title == "Excess group delay", exc_title)
            check("excess view: phase cursor shows exc", "exc " in exc_phase_txt, exc_phase_txt)
            check("excess view: delay cursor near 0.50 ms (500 us)", "500." in exc_delay_txt or "0.50" in exc_delay_txt or "499." in exc_delay_txt, exc_delay_txt)
            if out_dir:
                await shot_pair(cdp, out_dir / "fra-phase-excess.png")

            check("no JavaScript errors during views", not cdp.exceptions, "; ".join(cdp.exceptions[:3]))
            if task is not None:
                task.cancel()
            await ws.close()
    finally:
        stop_edge(edge)
        shutil.rmtree(profile, ignore_errors=True)
        await runner.cleanup()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=None, help="Directory for PNG screenshots")
    p.add_argument("--fra-check", type=Path, default=None,
                   help="the gateway's fra_check program (default: from the gateway's preset builds or SCM_GATEWAY_BIN)")
    args = p.parse_args()
    try:
        fra_check_bin = args.fra_check or programs.gateway_tool("fra_check")
    except FileNotFoundError as e:
        sys.exit(f"{e}; or pass --fra-check PATH")
    if not fra_check_bin.exists():
        sys.exit(f"fra_check not found at {fra_check_bin}; pass --fra-check PATH")
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
    asyncio.run(run(args.out, fra_check_bin))
    if FAILED:
        sys.exit(f"{len(FAILED)} check(s) failed: {', '.join(FAILED)}")
    print("all fra_min_phase_render_check checks passed")


if __name__ == "__main__":
    main()
