"""Renders the generator page's pass-through and control-output dialog in a headless Microsoft Edge against the
stand-in gateway of generator_render_check.py (nothing is played): source 2 is a pass-through of input 1 that plays,
with the input a microphone and the output a loudspeaker, so the howling warning shows; source 3 a control output. The
check opens both dialogs, shows the pass-through's settings and status, presses "Set the pass-through", and saves a
screenshot after each step. Edge runs with a fresh temporary profile.

    python frontend/checks/passthrough_render_check.py [--out DIR] [--port 8791] [--cdp-port 9391]"""
import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generator_render_check as G  # noqa: E402
from page_render_check import EDGE, Cdp, free_port, stop_edge  # noqa: E402
from scm_client import programs  # noqa: E402

FAILED = []
BASE_STATE = G.state_message  # the stand-in's own state, before it is replaced


def check(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + (f" ({detail})" if detail else ""))


def state_message():
    m = json.loads(BASE_STATE())
    base = dict(m["sources"][0])
    extra = {"gain_db": 0.0, "input": 0, "demod": 0, "scale": 1.0, "offset": 0.0}
    for s in m["sources"]:
        s.update(extra)
    m["sources"][1] = dict(base, **dict(extra, input=0, gain_db=-6.0), kind="pass", sub=0, channels=1, on=True,
                           playing=True, applied_db=-6.0, message="source set")
    m["sources"][2] = dict(base, **dict(extra, demod=1, scale=2.0, offset=0.0), kind="control", sub=2, channels=2)
    m["passthrough"] = {"margin_ms": 2.0, "latency_ms": 0.0, "gain_limit_db": 0.0, "message": "", "state": "playing",
                        "L": 7272, "D": 7368.0, "latency_now_ms": 153.5, "missing": 0, "least": 7176,
                        "headroom_ms": 2.4, "headroom_min_ms": 2.0, "drift": 0, "delta_measured": True,
                        "acoustic": True}
    return json.dumps(m)


async def run(args, out, received):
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
        await cdp.call("Runtime.enable")
        await cdp.call("Log.enable")
        await cdp.call("Page.enable")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=args.width, height=args.height,
                       deviceScaleFactor=1, mobile=False)
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{args.port}/generator")
        await asyncio.sleep(2.0)
        blocks = await cdp.js("[...document.querySelectorAll('#diagram .block')].map(b => b.textContent)")
        check("the diagram names the pass-through", any("Pass-through of input 1" in b for b in blocks),
              " | ".join(blocks[:4]))
        await cdp.js("document.querySelector('#diagram button[aria-label=\"Source 2 settings\"]').click()")
        await asyncio.sleep(0.6)
        vis = await cdp.js("['d-input','d-ring','d-gain','d-ramp','d-pass','d-level','d-freq','d-cq']"
                           ".map(id => !document.getElementById(id).hidden)")
        check("pass-through: its fields show (input, signal, gain, ramp, settings box)", all(vis[:5]), str(vis))
        check("pass-through: the level and frequency fields are hidden", not vis[5] and not vis[6] and not vis[7],
              str(vis))
        check("the howling warning shows (microphone in, loudspeaker out)",
              await cdp.js("!document.getElementById('d-pass-warn').hidden"))
        await cdp.js("document.getElementById('d-pass').open = true")
        await asyncio.sleep(0.3)
        txt = await cdp.js("document.getElementById('d-pstate').textContent")
        check("the status line gives the latency", "153.5 ms" in txt, txt)
        await cdp.shot(out / "passthrough_1_dialog.png")
        received.clear()
        await cdp.js("document.getElementById('d-pmargin').value = '1';"
                     "document.getElementById('d-platency').value = '20';"
                     "document.getElementById('d-pset').click()")
        await asyncio.sleep(0.4)
        sent = [m for m in received if m.get("type") == "passthrough"]
        check("Set the pass-through sends the settings",
              bool(sent) and sent[-1]["margin_ms"] == 1.0 and sent[-1]["latency_ms"] == 20.0, str(sent[-1:]))
        await cdp.js("document.querySelector('#diagram button[aria-label=\"Source 3 settings\"]').click()")
        await asyncio.sleep(0.6)
        vis = await cdp.js("['d-cq','d-demod','d-scale','d-offset','d-pass','d-input']"
                           ".map(id => !document.getElementById(id).hidden)")
        check("control output: its fields show, the pass-through's do not", all(vis[:4]) and not any(vis[4:]),
              str(vis))
        await cdp.shot(out / "passthrough_2_control.png")
        check("no JavaScript errors", not cdp.errors, "; ".join(cdp.errors))
        await cdp.call("Page.navigate", url="about:blank")  # closes the page's WebSocket, so the server can stop
        await asyncio.sleep(0.5)
        task.cancel()
        try:  # a close or a clean-up that hangs must not hold the check up
            await asyncio.wait_for(ws.close(), 3.0)
        except (asyncio.TimeoutError, OSError):
            pass


async def serve_and_run(args, out):
    received = []
    G.state_message = state_message
    runner = web.AppRunner(G.make_app(received))
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", args.port)
    await site.start()
    try:
        await run(args, out, received)
    finally:
        try:
            await asyncio.wait_for(runner.cleanup(), 5.0)
        except asyncio.TimeoutError:
            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    ap.add_argument("--port", type=int, default=8791)
    ap.add_argument("--cdp-port", type=int, default=9391)
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--height", type=int, default=1000)
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-passthrough-"))
    out.mkdir(parents=True, exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    print(f"screenshots in {out}")
    args.cdp_port = free_port(args.cdp_port)
    edge = subprocess.Popen([str(EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                             f"--window-size={args.width},{args.height}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(serve_and_run(args, out))
    finally:
        edge.terminate()
        try:
            edge.wait(timeout=10)
        except subprocess.TimeoutExpired:
            edge.kill()
        stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks FAILED")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
