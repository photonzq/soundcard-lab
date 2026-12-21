"""Checks in a headless Microsoft Edge that the level fields in dBFS that take only values at or under 0 turn a positive
entry into its negative (units.js; interfaces.md, Section 9.11; framework_plan.md, Section 124, Table 310), against a
stand-in gateway. No engine is started and nothing is played.

The stand-in serves the real page files (frontend/web) at the gateway's routes and accepts each page's WebSocket at
/ws with a state of two inputs and two outputs, so that the Calibration page makes its output rows; it keeps what the
pages send. Edge runs with a fresh temporary profile on ports of the check's own. For each of the ten fields of Table
310, on its page, it checks:
  - the field carries data-negative-level;
  - a committed entry of 20 (the value set, then a change event, as the browser sends when the entry is committed)
    reads -20 afterwards, and the page's input listeners heard one input event;
  - where the field can take focus as the page is loaded (not in a closed dialog, a folded or a hidden panel), typed:
    20 typed into the emptied field and Tab pressed reads -20, and 15 typed and Enter pressed reads -15 at once (some
    panels take Enter as their Set before change fires).
Then, on the Generator page: the tone dialog's level committed as 20 sends a tone message with dbfs -20. And the cases
that keep the entry: 0 stays 0, -20 stays -20, a field whose largest allowed value lies above 0 (as in dBV or dBu
units) keeps 5, and a field with a top of 0 but without the attribute keeps 5.

    python frontend/checks/negative_levels_render_check.py"""
import asyncio
import json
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

# Table 310: the page's route, its file, and its fields
PAGES = [("/", "index.html", ["level", "src-level"]),
         ("/generator", "generator.html", ["t-level", "d-level"]),
         ("/fra", "fra.html", ["fra-level"]),
         ("/impedance", "impedance.html", ["imp-level"]),
         ("/sweeps", "sweeps.html", ["sw-lstart", "sw-lstop"]),
         ("/lockin", "lockin.html", ["li-d-level"]),
         ("/calibration", "calibration.html", ["cal-out-lvl-0"])]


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


def make_app(received):
    async def ws_handler(request):
        ws = web.WebSocketResponse(max_msg_size=64 * 1024 * 1024)
        await ws.prepare(request)
        await ws.send_str(json.dumps(STATE))
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                try:
                    received.append(json.loads(msg.data))
                except ValueError:
                    pass
        return ws

    app = web.Application()
    for route, name, _ in PAGES:
        app.router.add_get(route, lambda r, n=name: web.FileResponse(WEB / n))
    app.router.add_get("/theme.css", lambda r: web.Response(text="", content_type="text/css"))
    app.router.add_get("/favicon.ico", lambda r: web.Response(status=204))
    app.router.add_get("/ws", ws_handler)
    app.router.add_static("/static/", WEB)
    return app


COMMIT_JS = """((id, text) => {
    const e = document.getElementById(id);
    if (!e) return JSON.stringify({missing: true});
    let inputs = 0;
    const count = () => { inputs++; };
    e.addEventListener("input", count);
    e.value = text;
    e.dispatchEvent(new Event("change", {bubbles: true}));
    e.removeEventListener("input", count);
    // shown: the field can take focus as the page is loaded (not in a closed dialog, a folded or hidden panel)
    const before = document.activeElement;
    e.focus();
    const shown = document.activeElement === e;
    e.blur();
    if (before && before.focus) before.focus();
    return JSON.stringify({value: e.value, inputs, marked: e.hasAttribute("data-negative-level"), max: e.max, shown});
})"""


async def key(cdp, name, code, vk, text=""):
    await cdp.call("Input.dispatchKeyEvent", type="keyDown", key=name, code=code, windowsVirtualKeyCode=vk, text=text)
    await cdp.call("Input.dispatchKeyEvent", type="keyUp", key=name, code=code, windowsVirtualKeyCode=vk)


async def typed(cdp, fid, text):
    await cdp.js(f"(() => {{ const e = document.getElementById({json.dumps(fid)}); e.value = ''; e.focus(); "
                 "return true; })()")
    await cdp.call("Input.insertText", text=text)


async def run(args, received):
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
        typed_fields = []
        for route, name, fields in PAGES:
            print(f"{route} ({name})")
            errors_before = len(cdp.errors)
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{args.port}{route}")
            await asyncio.sleep(2.5)
            await cdp.call("Page.bringToFront")
            for fid in fields:
                r = json.loads(await cdp.js(f"{COMMIT_JS}({json.dumps(fid)}, '20')"))
                if r.get("missing"):
                    check(f"{fid}: on the page", False, "not found")
                    continue
                check(f"{fid}: carries data-negative-level (top {r['max']})", r["marked"] is True)
                check(f"{fid}: 20 committed reads -20, one input event", r["value"] == "-20" and r["inputs"] == 1,
                      json.dumps(r))
                if r["shown"]:
                    await typed(cdp, fid, "20")
                    await key(cdp, "Tab", "Tab", 9)
                    v = await cdp.js(f"document.getElementById({json.dumps(fid)}).value")
                    check(f"{fid}: 20 typed, Tab pressed, reads -20", v == "-20", repr(v))
                    await typed(cdp, fid, "15")
                    await key(cdp, "Enter", "Enter", 13, "\r")
                    v = await cdp.js(f"document.getElementById({json.dumps(fid)}).value")
                    check(f"{fid}: 15 typed, Enter pressed, reads -15 at once", v == "-15", repr(v))
                    typed_fields.append(fid)
                else:
                    print(f"  ..   {fid}: takes no focus on the page as loaded (in a closed dialog, a folded or a "
                          "hidden panel); the committed entry above stands for it")
            if route == "/generator":
                del received[:]
                await cdp.js(f"{COMMIT_JS}('t-level', '20')")
                await asyncio.sleep(0.5)
                tones = [m for m in received if m.get("type") == "tone"]
                check("the Generator's tone level committed as 20 sends a tone message with dbfs -20",
                      bool(tones) and tones[-1].get("dbfs") == -20, json.dumps(tones[-1:]))
            if route == "/sweeps":
                for text, want in (("0", "0"), ("-20", "-20")):
                    r = json.loads(await cdp.js(f"{COMMIT_JS}('sw-lstop', {json.dumps(text)})"))
                    check(f"sw-lstop: {text} committed stays {want}", r["value"] == want, r["value"])
                r = json.loads(await cdp.js(
                    "(() => { const e = document.getElementById('sw-lstart'); const top = e.max; e.max = '10'; "
                    f"const r = {COMMIT_JS}('sw-lstart', '5'); e.max = top; return r; }})()"))
                check("a field whose top lies above 0 (as in dBV or dBu) keeps 5", r["value"] == "5", r["value"])
                r = json.loads(await cdp.js(
                    "(() => { const e = document.createElement('input'); e.type = 'number'; e.max = '0'; "
                    "e.id = 'scm-check-plain'; document.body.appendChild(e); "
                    f"const r = {COMMIT_JS}('scm-check-plain', '5'); e.remove(); return r; }})()"))
                check("a field with a top of 0 but without data-negative-level keeps 5", r["value"] == "5", r["value"])
            mine = [e for e in cdp.errors[errors_before:] if "units.js" in e or "negative" in e]
            other = len(cdp.errors) - errors_before - len(mine)
            check("no script error from units.js", not mine, "; ".join(mine[:2]))
            if other:
                print(f"  ..   {other} other console error(s) on this page against the stand-in, not this check's")
        check("fields checked by typing as well (at least 3)", len(typed_fields) >= 3, ", ".join(typed_fields))
        task.cancel()
        await ws.close()


async def serve_and_run(args):
    # a page's WebSocket reset as Edge leaves the page is no fault of the check: not printed as one
    loop = asyncio.get_running_loop()
    loop.set_exception_handler(lambda lp, ctx: None if isinstance(ctx.get("exception"), ConnectionResetError)
                               else lp.default_exception_handler(ctx))
    received = []
    runner = web.AppRunner(make_app(received))
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", args.port).start()
    try:
        await run(args, received)
    finally:
        await runner.cleanup()


def main():
    class Args:
        pass
    args = Args()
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
