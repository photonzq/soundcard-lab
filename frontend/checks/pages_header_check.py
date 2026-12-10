"""The shared header on the pages (notes/framework/interfaces.md, Section 8.3): loads /, /generator, /lockin, /fra,
/sweeps, /impedance, /meters, /files, /filters and /calibration in a headless Microsoft Edge against the engine and the
gateway (page_render_check.py's start-up, with its run() replaced), and checks on each page that the ten links are
there with the page's own marked, that Stop output sits to their right, that the header's indicators exist, and that
no JavaScript error occurs; saves a screenshot of each page.
With --silent the engine opens no output and nothing is played (the FRA page then waits for the audio streams).

    python frontend/checks/pages_header_check.py --silent [--port 8767] [--cdp-port 9333] [--out DIR]"""
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession  # noqa: E402

PAGES = [("/", "Scope and spectrum"), ("/generator", "Generator"), ("/lockin", "Lock-in"), ("/fra", "FRA"),
         ("/sweeps", "Sweeps"), ("/impedance", "Impedance"), ("/meters", "Meters"), ("/files", "Files"),
         ("/filters", "Filters"), ("/calibration", "Calibration")]


async def run(args, out):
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
        cdp = prc.Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        for method in ("Runtime.enable", "Log.enable", "Page.enable"):
            await cdp.call(method)
        await cdp.call("Emulation.setDeviceMetricsOverride", width=args.width, height=args.height,
                       deviceScaleFactor=1, mobile=False)
        await prc.wait_for_page(http, f"http://127.0.0.1:{args.port}/")  # the gateway listens before any page is asked for
        for path, name in PAGES:
            n_err = len(cdp.errors)
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{args.port}{path}")
            await asyncio.sleep(3.0)
            h = json.loads(await cdp.js(
                "JSON.stringify({current: (document.querySelector('.page-links a[aria-current=\"page\"]') || {}).textContent,"
                " links: [...document.querySelectorAll('.page-links a')].map(a => a.textContent),"
                " stopRight: document.querySelector('.stop-engine').getBoundingClientRect().left >"
                "  document.querySelector('.page-links').getBoundingClientRect().right,"
                " badges: ['hdr-output', 'hdr-clip-in', 'hdr-clip-out'].every(i => !!document.getElementById(i))})"))
            prc.check(f"{path}: ten links, '{name}' marked, Stop at the right, indicators present",
                      len(h["links"]) == 10 and h["current"] == name and h["stopRight"] and h["badges"], json.dumps(h))
            prc.check(f"{path}: no JavaScript errors", len(cdp.errors) == n_err, "; ".join(cdp.errors[n_err:n_err + 3]))
            await cdp.shot(out / f"header{path.replace('/', '_') if path != '/' else '_main'}.png")
        task.cancel()


prc.run = run
if __name__ == "__main__":
    sys.exit(prc.main())
