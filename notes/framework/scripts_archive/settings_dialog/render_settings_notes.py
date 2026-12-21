"""Pictures of the Settings dialog's two notes on the audio interface, open, for a look by eye after their rewrite in
short sentences (framework_plan.md, Section 9.7's dialog; the user: the earlier text was "too difficult for the user to
read"): the note behind the information icon of the heading Audio interface, and the note beside the ASIO Compatible
logo. As render_settings.py does it, with its helpers: no engine and no gateway, the pages served as plain files, a
headless Edge, and a stand-in Windows state, here with an ASIO driver among the devices so that the logo and its note
show. Free ports are taken, not fixed ones.

    python render_settings_notes.py <repository root> <output folder>
"""
import asyncio
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import aiohttp

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import render_settings as rs  # noqa: E402  (serve, state, Cdp)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def state_with_asio():
    st = rs.state(False)
    drv = {"id": "asio:{E2x2}", "name": "E2x2 ASIO", "backend": "asio", "default": False, "rate": 48000,
           "exclusive": True, "rates": [44100, 48000, 96000, 192000]}
    st["devices"]["inputs"].append(dict(drv, in_use=False))
    st["devices"]["outputs"].append(dict(drv, in_use=False))
    return st


async def run(port, cdp_port, out):
    async with aiohttp.ClientSession() as http:
        for _ in range(100):
            try:
                async with http.get(f"http://127.0.0.1:{cdp_port}/json") as r:
                    target = next(t for t in await r.json() if t["type"] == "page")
                    break
            except (OSError, aiohttp.ClientError, StopIteration):
                await asyncio.sleep(0.2)
        async with http.ws_connect(target["webSocketDebuggerUrl"], max_msg_size=0) as ws:
            cdp = rs.Cdp(ws)
            pump = asyncio.create_task(cdp.pump())
            await cdp.call("Runtime.enable")
            await cdp.call("Page.enable")
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/")
            await asyncio.sleep(2.0)
            await cdp.js("ScmSettings.lost = () => {}")
            await cdp.js(f"ScmSettings.state({json.dumps(state_with_asio())})")
            await cdp.js("document.getElementById('hdr-settings-open').click()")
            await asyncio.sleep(0.5)
            for note in ("set-audio-about", "set-asio-about"):
                await cdp.js(f"document.getElementById('{note}-i').click()")
                await asyncio.sleep(0.5)
                box = await cdp.js(f"(() => {{ const p = document.getElementById('{note}');"
                                   " const r = p.getBoundingClientRect();"
                                   " return {open: p.matches(':popover-open'), x: r.left, y: r.top, width: r.width,"
                                   " height: r.height, scroll: p.scrollHeight > p.clientHeight + 1}; })()")
                print(f"  {note}: {json.dumps(box)}")
                d = await cdp.js("(() => { const r = document.getElementById('hdr-settings').getBoundingClientRect();"
                                 " return {x: r.left, y: r.top, width: r.width, height: r.height}; })()")
                x0 = max(0, min(box["x"], d["x"]) - 8)
                y0 = max(0, min(box["y"], d["y"]) - 8)
                x1 = max(box["x"] + box["width"], d["x"] + d["width"]) + 8
                y1 = max(box["y"] + box["height"], d["y"] + d["height"]) + 8
                await cdp.shot(out / f"{note}.png", {"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0})
                await cdp.js(f"document.getElementById('{note}-i').click()")
                await asyncio.sleep(0.3)
            pump.cancel()
            print("page errors:" if cdp.errors else "no page errors")
            for e in cdp.errors:
                print("  ", e)


def main():
    root, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
    sys.path.insert(0, str(root / "frontend"))
    from scm_client import programs
    out.mkdir(parents=True, exist_ok=True)
    port, cdp_port = free_port(), free_port()
    srv = rs.serve(root / "frontend" / "web", port)
    profile = Path(tempfile.mkdtemp(prefix="scm-settings-notes-"))
    edge = subprocess.Popen([str(programs.browser()), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1536,864", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run(port, cdp_port, out))
    finally:
        edge.terminate()
        time.sleep(1)
        import psutil
        for p in psutil.process_iter(["name", "cmdline"]):
            try:
                if str(profile).lower() in " ".join(p.info["cmdline"] or []).lower():
                    p.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        srv.shutdown()
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
