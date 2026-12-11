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

# The fonts the browser draws (interfaces.md, Section 9; ui_audit.md, "A fallback for the Windows fonts"): on Windows
# a Segoe font, installed, for the text and the icons; elsewhere Selawik, served from fonts/ as "SCM Text" (the
# protocol names a downloaded font by its own family name, so "Selawik"), and "SCM Icons", also from fonts/. Read with
# the DevTools protocol's CSS.getPlatformFontsForNode, which lists the fonts that drew a node's own text.
FONT_PROBES = (("header h1", "text"), (".form label", "text"), ("#hdr-output", "icons"), ("button.info", "icons"))


async def platform_fonts_check(cdp, path):
    """For each selector of FONT_PROBES, the first element on the page that the browser draws: the fonts of its text,
    printed with where each came from and its glyph count, against the font this system should use."""
    await cdp.call("DOM.enable")
    await cdp.call("CSS.enable")
    root = (await cdp.call("DOM.getDocument", depth=0))["root"]["nodeId"]
    for selector, kind in FONT_PROBES:
        fonts = []
        for node in (await cdp.call("DOM.querySelectorAll", nodeId=root, selector=selector)).get("nodeIds", [])[:50]:
            fonts = (await cdp.call("CSS.getPlatformFontsForNode", nodeId=node)).get("fonts", [])
            if fonts:  # an element in a hidden panel draws nothing and reports no font
                break
        drawn = "; ".join(f"{f['familyName']} ({'downloaded' if f.get('isCustomFont') else 'installed'}, "
                          f"{f.get('glyphCount', 0):g} glyphs)" for f in fonts) or "no element drawn"
        if sys.platform == "win32":
            want = "a Segoe font, installed"
            ok = bool(fonts) and all(f["familyName"].startswith("Segoe") and not f.get("isCustomFont") for f in fonts)
        else:
            family = "Selawik" if kind == "text" else "SCM Icons"
            want = f"{family}, downloaded"
            most = max(fonts, key=lambda f: f.get("glyphCount", 0), default={})  # Greek letters come from system-ui
            ok = most.get("familyName") == family and bool(most.get("isCustomFont"))
        prc.check(f"{path}: {selector} drawn in {want}", ok, drawn)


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
            await platform_fonts_check(cdp, path)
            await cdp.shot(out / f"header{path.replace('/', '_') if path != '/' else '_main'}.png")
        task.cancel()


prc.run = run
if __name__ == "__main__":
    sys.exit(prc.main())
