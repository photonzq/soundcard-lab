"""Pictures of the Generator page's source dialog for plan Section 126.8, for a look by eye: a square with the Pulse
width row, and the level's information note open. As render_sti_dialog_note.py does it: the pages served as plain
files, no gateway, a headless Edge on free ports with a temporary profile. Prints whether the note scrolls.

    python render_pulse_dialog.py <repository root> <output folder>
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
sys.path.insert(0, str(HERE.parent / "settings_dialog"))
import render_settings as rs  # noqa: E402  (serve, Cdp)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def shot_of(cdp, ids, path):
    box = await cdp.js("(() => { let x0 = 1e9, y0 = 1e9, x1 = 0, y1 = 0; for (const id of " + json.dumps(ids) + ") {"
                       " const e = document.getElementById(id); if (!e) continue; const r = e.getBoundingClientRect();"
                       " if (!r.width) continue; x0 = Math.min(x0, r.left); y0 = Math.min(y0, r.top);"
                       " x1 = Math.max(x1, r.right); y1 = Math.max(y1, r.bottom); }"
                       " return {x: Math.max(0, x0 - 8), y: Math.max(0, y0 - 8), width: x1 - x0 + 16,"
                       " height: y1 - y0 + 16}; })()")
    await cdp.shot(path, box)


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
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/generator")
            await asyncio.sleep(2.0)
            await cdp.js("(() => { const d = document.getElementById('src-dialog'); d.show();"
                         " d.style.left = '40px'; d.style.top = '20px';"
                         " const k = document.getElementById('d-kind'); k.value = 'wave';"
                         " k.dispatchEvent(new Event('change')); document.getElementById('d-shape').value = '0';"
                         " document.getElementById('d-shape').dispatchEvent(new Event('change'));"
                         " document.getElementById('d-freq').value = '1000';"
                         " document.getElementById('d-pwidth').value = '10';"
                         " document.getElementById('d-punit').value = 'us';"
                         " document.getElementById('d-pwidth').dispatchEvent(new Event('input')); return 1; })()")
            await asyncio.sleep(0.5)
            await shot_of(cdp, ["src-dialog"], out / "dialog_pulse_width.png")
            await cdp.js("document.getElementById('d-level-help-i').click()")
            await asyncio.sleep(0.5)
            box = await cdp.js("(() => { const p = document.getElementById('d-level-help');"
                               " const r = p.getBoundingClientRect(); return {open: p.matches(':popover-open'),"
                               " width: r.width, height: r.height, scroll: p.scrollHeight > p.clientHeight + 1}; })()")
            print("  d-level-help:", json.dumps(box))
            await shot_of(cdp, ["src-dialog", "d-level-help"], out / "dialog_level_note.png")
            duty = await cdp.js("({value: document.getElementById('d-duty').value,"
                                " disabled: document.getElementById('d-duty').disabled})")
            print("  the duty field:", json.dumps(duty))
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
    profile = Path(tempfile.mkdtemp(prefix="scm-pulse-dialog-"))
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
