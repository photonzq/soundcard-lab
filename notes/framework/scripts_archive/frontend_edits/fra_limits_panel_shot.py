"""Screenshot of the FRA page's side column (the Measurements and Limits panels) beside the top of the plots, in a headless
Microsoft Edge with a fresh profile, the pages served from disk by the file server of splitter_check.py (no gateway, no
engine): one stepped result given through showResult and limits that it fails through applyLimits, so that the Limits
panel's verdict line shows; and the same after Clear.
Usage: python fra_limits_panel_shot.py <repository root> <output folder>"""
import asyncio
import base64
import json
import sys
from pathlib import Path

REPO, OUT = Path(sys.argv[1]), Path(sys.argv[2])
sys.argv = [sys.argv[0], str(REPO), str(OUT)]
sys.path.insert(0, str(REPO / "notes" / "framework" / "scripts_archive" / "splitter"))
sys.path.insert(0, str(REPO / "notes" / "framework" / "scripts_archive" / "knob"))
import knob_shots as ks  # noqa: E402
import splitter_check as sc  # noqa: E402

F = [100, 316.2277660168, 1000, 3162.277660168, 10000]
RESULT = {"type": "fra_result", "run": 1, "method": "stepped", "output": 0, "response": 0, "reference": -1,
          "normalized": False, "level_dbfs": -20, "settle_ms": 70, "dwell_ms": 240, "sample_rate": 48000,
          "rows": [F, [0, 0, 2.5, 0, -4], [-90] * 5, [None] * 5, [None] * 5, [None] * 5]}
LIMITS = "frequency,upper,lower\n100,1,-1\n1000,2,\n10000,3,-3\n"


async def shot(cdp, path):
    box = await sc.js(cdp, "const a = document.querySelector('aside').getBoundingClientRect(); "
                           "const l = document.getElementById('fra-limits-panel').getBoundingClientRect(); "
                           "return [a.left, a.top, l.bottom];")
    r = await cdp.call("Page.captureScreenshot", format="png",
                       clip={"x": 0, "y": 0, "width": 1100, "height": box[2] + 12, "scale": 1})
    path.write_bytes(base64.b64decode(r["data"]))
    print(f"  screenshot {path}")


async def run():
    OUT.mkdir(parents=True, exist_ok=True)
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/fra")
        cdp, ws, task = await ks.page(http, "/fra")
        await sc.js(cdp, f"showResult({json.dumps(RESULT)}); applyLimits(parseLimits({json.dumps(LIMITS)}), 'mask.csv'); "
                         "return 0;")
        await asyncio.sleep(0.6)
        print("  tools bar left:", await sc.js(cdp, "return !!document.querySelector('.fra-tools-bar');"))
        print("  limits panel in the side column:",
              await sc.js(cdp, "return !!document.querySelector('aside #fra-limits-panel');"))
        await shot(cdp, OUT / "fra_limits_panel.png")
        await sc.js(cdp, "document.getElementById('fra-limits-clear').click(); return 0;")
        await asyncio.sleep(0.4)
        await shot(cdp, OUT / "fra_limits_panel_cleared.png")
        task.cancel()
        await ws.close()


if __name__ == "__main__":
    ks.static_server = sc.static_server
    ks.run = run
    ks.main()
