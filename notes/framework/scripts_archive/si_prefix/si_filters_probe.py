"""Plan Section 174.5: why 3 then k in the Filters page's high-pass corner stayed 3 in si_prefix_render_check.py: the
corner is disabled while its side is off, and typing into it runs that rule, so the field loses the focus before the
key. Runs the page against the check's stand-in gateway. Run from frontend/checks, its path as the argument:

    python si_filters_probe.py <frontend/checks>"""
import asyncio
import json
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web

sys.path.insert(0, sys.argv[1])
import si_prefix_render_check as c  # noqa: E402

PROBE = """(() => {
    window.scmKeys = [];
    const f = document.getElementById('f-highpass-corner');
    window.addEventListener('keydown', e => scmKeys.push({stage: 'window', key: e.key, target: e.target.id || e.target.tagName,
        disabled: f.disabled, active: document.activeElement && (document.activeElement.id || document.activeElement.tagName)}), true);
    document.addEventListener('keydown', e => scmKeys.push({stage: 'doc-after', key: e.key, prevented: e.defaultPrevented}), true);
    f.addEventListener('input', () => scmKeys.push({stage: 'input', v: f.value}));
    return {disabled: f.disabled, on: document.getElementById('f-highpass-on').checked};
})()"""


async def main():
    port = c.free_port(random.randint(20000, 29999))
    cdp_port = c.free_port(random.randint(30000, 39999))
    received = []
    runner = web.AppRunner(c.make_app(received))
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(c.EDGE), *c.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--disable-extensions", f"--remote-debugging-port={cdp_port}",
                             f"--user-data-dir={profile}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        async with ClientSession() as http:
            for _ in range(60):
                try:
                    t = await (await http.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()
                    target = next(x for x in t if x.get("type") == "page")
                    break
                except (OSError, StopIteration, ValueError):
                    await asyncio.sleep(0.3)
            ws = await http.ws_connect(target["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
            cdp = c.Cdp(ws)
            task = asyncio.create_task(cdp.pump())
            for d in ("Runtime", "Page"):
                await cdp.call(f"{d}.enable")
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/filters")
            await asyncio.sleep(2.5)
            print("setup", await cdp.js(PROBE))
            await cdp.js("(() => { window.scmLog = []; return true; })()")
            await c.typed(cdp, "f-highpass-corner", "3")
            print("after typing", await cdp.js("JSON.stringify({v: document.getElementById('f-highpass-corner').value, keys: scmKeys})"))
            await c.key(cdp, "k")
            print("after k", await cdp.js("JSON.stringify({v: document.getElementById('f-highpass-corner').value, keys: scmKeys})"))
            task.cancel()
            await ws.close()
    finally:
        edge.terminate()
        time.sleep(0.5)
        c.stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
        await runner.cleanup()


asyncio.run(main())
