"""Screenshots of every MathML formula on the pages, to judge the math font (ui_audit.md, LCK-19, GEN-24, IMP-23, SHR-11,
MAIN-17e): in a headless browser against the engine and the gateway (page_render_check.py's start-up, with its run()
replaced), each page is loaded, each information bubble that holds MathML (span.info-pop.info-math) is opened in turn
and cut out of a screenshot, and the Impedance page's equation and definitions are cut out too. It also prints which
font each page's first <math> element resolves to (its computed font-family) and, on the Impedance page, the fonts
the browser drew a bracket and a letter of the equation with (CSS.getPlatformFontsForNode). Prints and writes PNG
files only; run
with --silent so that nothing is played:

    python notes/framework/scripts_archive/ui_fixes/math_render.py --silent [--out DIR]
"""
import asyncio
import base64
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "frontend" / "checks"))
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession  # noqa: E402

PAGES = ["/", "/generator", "/lockin", "/fra", "/sweeps", "/impedance", "/meters", "/files", "/filters", "/calibration"]

BUBBLES = """JSON.stringify([...document.querySelectorAll('span.info-pop.info-math, div.info-pop.info-math')]
  .filter(p => p.querySelector('math')).map(p => p.id))"""
FONT = """(() => { const m = document.querySelector('math'); return m ? getComputedStyle(m).fontFamily : ''; })()"""
RECT = """((sel) => { const e = document.querySelector(sel); if (!e) return 'null';
  const r = e.getBoundingClientRect(); return JSON.stringify([r.x, r.y, r.width, r.height]); })"""


async def clip(cdp, rect, path):
    x, y, w, h = rect
    if w < 2 or h < 2:
        print(f"  {path.name}: nothing to cut ({w:.0f} x {h:.0f})")
        return
    r = await cdp.call("Page.captureScreenshot", format="png",
                       clip={"x": max(0, x - 6), "y": max(0, y - 6), "width": w + 12, "height": h + 12, "scale": 1})
    path.write_bytes(base64.b64decode(r["data"]))
    print(f"  {path}")


async def run(args, out):
    out = Path(out)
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
        await prc.wait_for_page(http, f"http://127.0.0.1:{args.port}/")
        for path in PAGES:
            name = path.strip("/") or "scope"
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{args.port}{path}")
            await asyncio.sleep(3.0)
            ids = json.loads(await cdp.js(BUBBLES))
            print(f"{path}: math font {await cdp.js(FONT)!r}; {len(ids)} bubbles with MathML")
            if path == "/impedance":
                await cdp.call("DOM.enable")
                await cdp.call("CSS.enable")
                root = (await cdp.call("DOM.getDocument", depth=-1))["root"]["nodeId"]
                for sel in ("#imp-equation mo[fence]", "#imp-equation mi", "#imp-equation mn"):
                    node = (await cdp.call("DOM.querySelector", nodeId=root, selector=sel)).get("nodeId")
                    if node:
                        fonts = (await cdp.call("CSS.getPlatformFontsForNode", nodeId=node)).get("fonts", [])
                        print(f"  {sel}: drawn with {[f['familyName'] for f in fonts]}")
                for sel, tag in (("#imp-equation", "equation"), (".imp-eq", "equation_box"), ("#imp-defs", "defs")):
                    rect = json.loads(await cdp.js(f"{RECT}({json.dumps(sel)})"))
                    if rect:
                        await clip(cdp, rect, out / f"{name}_{tag}.png")
            for pid in ids:
                await cdp.js(f"(() => {{ const p = document.getElementById({json.dumps(pid)}); "
                             f"document.querySelectorAll('.info-pop').forEach(q => {{ try {{ q.hidePopover(); }} catch (e) {{}} }}); "
                             f"const b = document.querySelector('[data-info=\"' + p.id + '\"]'); if (b) b.click(); "
                             f"else p.showPopover(); return 1; }})()")
                await asyncio.sleep(0.4)
                rect = json.loads(await cdp.js(f"{RECT}({json.dumps('#' + pid)})"))
                if rect:
                    await clip(cdp, rect, out / f"{name}_{pid}.png")
        task.cancel()


prc.run = run
if __name__ == "__main__":
    sys.exit(prc.main())
