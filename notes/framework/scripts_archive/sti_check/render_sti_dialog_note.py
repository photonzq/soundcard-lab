"""A picture of the FRA page's STI Levels dialog with its information note open, for a look by eye after the note's
rewrite as a procedure (sti_dialog_procedure.py; plan Section 106.10). As settings_dialog/render_settings_notes.py
does it, with render_settings.py's helpers: no engine and no gateway, the pages served as plain files, a headless Edge
with a temporary profile, free ports. Prints whether the note scrolls and its size.

    python render_sti_dialog_note.py <repository root> <output folder>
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
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/fra")
            await asyncio.sleep(2.0)
            await cdp.js("(() => { const p = document.getElementById('fra-sti-panel'); p.hidden = false;"
                         " const d = document.getElementById('fra-sti-dialog'); d.show();"
                         " d.style.left = '40px'; d.style.top = '60px'; return 1; })()")
            await asyncio.sleep(0.4)
            await cdp.js("document.getElementById('fra-sti-d-help-i').click()")
            await asyncio.sleep(0.5)
            box = await cdp.js("(() => { const p = document.getElementById('fra-sti-d-help');"
                               " const r = p.getBoundingClientRect();"
                               " return {open: p.matches(':popover-open'), x: r.left, y: r.top, width: r.width,"
                               " height: r.height, scroll: p.scrollHeight > p.clientHeight + 1}; })()")
            print("  fra-sti-d-help:", json.dumps(box))
            d = await cdp.js("(() => { const r = document.getElementById('fra-sti-dialog').getBoundingClientRect();"
                             " return {x: r.left, y: r.top, width: r.width, height: r.height}; })()")
            x0 = max(0, min(box["x"], d["x"]) - 8)
            y0 = max(0, min(box["y"], d["y"]) - 8)
            x1 = max(box["x"] + box["width"], d["x"] + d["width"]) + 8
            y1 = max(box["y"] + box["height"], d["y"] + d["height"]) + 8
            await cdp.shot(out / "fra-sti-d-help.png", {"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0})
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
    profile = Path(tempfile.mkdtemp(prefix="scm-sti-note-"))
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
