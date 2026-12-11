"""Which closed lists cut their options: in a headless Edge against the engine and the gateway (page_render_check.py's
start-up, with its run() replaced), every visible <select> of the ten pages, their <details> opened, is measured, and each option whose text is
wider than the list's room for text (its inner width less its padding and about 20 px for the arrow) is printed with
both widths, measured on a canvas in the list's own font (ui_audit.md, SWP-14, SHR-4, MAIN-17b). Prints only; run
with --silent so that nothing is played:

    python notes/framework/scripts_archive/ui_fixes/select_fit.py --silent [--port 8767] [--cdp-port 9333]
"""
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "frontend" / "checks"))
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession  # noqa: E402

PAGES = ["/", "/generator", "/lockin", "/fra", "/sweeps", "/impedance", "/meters", "/files", "/filters", "/calibration"]
ARROW_PX = 20
# options a list may be offered later, measured with the present ones: the Units lists' sound pressure, which a
# calibration adds (units.js), and the candidates for shorter names given on the command line after --try
EXTRA = {"units": ["Sound pressure (dB SPL, Pa)"]}
TRY = sys.argv[sys.argv.index("--try") + 1:] if "--try" in sys.argv else []
if "--try" in sys.argv:
    del sys.argv[sys.argv.index("--try"):]

MEASURE = """
(() => {
  const ctx = document.createElement('canvas').getContext('2d');
  const out = [];
  for (const s of document.querySelectorAll('select')) {
    if (!s.offsetParent || s.clientWidth === 0) continue;
    const cs = getComputedStyle(s);
    ctx.font = cs.font;
    const room = s.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) - %d;
    const lab = s.id ? (document.querySelector(`label[for="${s.id}"]`)?.textContent || '').trim() : '';
    const extra = Object.entries(%%s).filter(([k]) => (s.id + ' ' + s.className).includes(k)).flatMap(([, v]) => v);
    const texts = [...[...s.options].map(o => o.text), ...extra];
    const cut = texts.map(x => [x, Math.round(ctx.measureText(x).width)]).filter(x => x[1] > room);
    if (TRY.length) out.push({id: s.id || '(none)', label: 'tried', width: s.offsetWidth, room: Math.round(room),
                              cut: TRY.map(x => [x, Math.round(ctx.measureText(x).width)])});
    if (cut.length) out.push({id: s.id || s.className || '(none)', label: lab, width: s.offsetWidth, room: Math.round(room), cut});
  }
  return JSON.stringify(out);
})()
""" % ARROW_PX
MEASURE = MEASURE.replace("%s", json.dumps(EXTRA)).replace("TRY.length", str(len(TRY))).replace("TRY.map", json.dumps(TRY) + ".map")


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
        await prc.wait_for_page(http, f"http://127.0.0.1:{args.port}/")
        for path in PAGES:
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{args.port}{path}")
            await asyncio.sleep(3.0)
            await cdp.js("document.querySelectorAll('details').forEach(d => { d.open = true; }); 1")
            await asyncio.sleep(0.5)
            rows = json.loads(await cdp.js(MEASURE))
            print(f"{path}: {len(rows)} lists cut")
            for r in rows:
                print(f"  {r['id']} ({r['label']}): {r['width']} px wide, {r['room']} px for text")
                for text, w in r["cut"]:
                    print(f"      {w:4d} px  {text}")
        task.cancel()


prc.run = run
if __name__ == "__main__":
    sys.exit(prc.main())
