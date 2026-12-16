"""Screenshot of the Lock-in page's Filter information text, opened by its information button, in a headless Microsoft
Edge with a fresh profile, the pages served from disk by the file server of splitter_check.py (no gateway, no engine):
to read the text as lockin_filter_tip.py wrote it, with its math, as the page sets it. Prints whether the popover is
open, its size and place, and whether its text names the controls (Time constant, Periods averaged, Harmonic, Means
before each output) and holds the sentence on harmonics.
Usage: python lockin_filter_tip_shot.py <repository root> <output folder>"""
import asyncio
import base64
import sys
from pathlib import Path

REPO, OUT = Path(sys.argv[1]), Path(sys.argv[2])
sys.argv = [sys.argv[0], str(REPO), str(OUT)]
sys.path.insert(0, str(REPO / "notes" / "framework" / "scripts_archive" / "splitter"))
sys.path.insert(0, str(REPO / "notes" / "framework" / "scripts_archive" / "knob"))
import knob_shots as ks  # noqa: E402
import splitter_check as sc  # noqa: E402

NAMES = ["Time constant", "Periods averaged", "Harmonic", "Means before each output",
         "Periods averaged is a multiple"]


async def run():
    OUT.mkdir(parents=True, exist_ok=True)
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/lockin")
        cdp, ws, task = await ks.page(http, "/lockin")
        await sc.js(cdp, "document.getElementById('li-filter-help-i').click(); return 0;")
        await asyncio.sleep(0.6)
        info = await sc.js(cdp, "const p = document.getElementById('li-filter-help'); const r = p.getBoundingClientRect(); "
                                f"const names = {NAMES!r}; "
                                "return [p.matches(':popover-open'), r.left, r.top, r.width, r.height, "
                                "names.filter(s => !p.textContent.includes(s)), innerWidth, innerHeight];")
        print(f"  popover open: {info[0]}; box {info[3]:.0f} x {info[4]:.0f} px at ({info[1]:.0f}, {info[2]:.0f}) "
              f"in a {info[6]} x {info[7]} window; names missing: {info[5] or 'none'}")
        x, y = max(0, info[1] - 8), max(0, info[2] - 8)
        r = await cdp.call("Page.captureScreenshot", format="png",
                           clip={"x": x, "y": y, "width": info[3] + 16, "height": info[4] + 16, "scale": 1})
        path = OUT / "lockin_filter_tip.png"
        path.write_bytes(base64.b64decode(r["data"]))
        print(f"  screenshot {path}")
        task.cancel()
        await ws.close()


if __name__ == "__main__":
    ks.static_server = sc.static_server
    ks.run = run
    ks.main()
