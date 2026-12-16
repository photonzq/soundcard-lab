"""Screenshot of the main page's spectrum side column (#spec-side: Save CSV and the spectrum's settings) in a headless
Microsoft Edge with a fresh profile, the pages served from disk by the file server of splitter_check.py (no gateway, no
engine), magnified 4 times so that the link's underline can be seen; and the link's box and its underline's place.
Usage: python spec_side_shot.py <repository root> <output png>"""
import asyncio
import sys
from pathlib import Path

REPO, OUT = Path(sys.argv[1]), Path(sys.argv[2])
sys.argv = [sys.argv[0], str(REPO), str(OUT.parent)]
sys.path.insert(0, str(REPO / "notes" / "framework" / "scripts_archive" / "splitter"))
sys.path.insert(0, str(REPO / "notes" / "framework" / "scripts_archive" / "knob"))
import knob_shots as ks  # noqa: E402
import splitter_check as sc  # noqa: E402


async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/")
        cdp, ws, task = await ks.page(http, "/")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1100, deviceScaleFactor=4, mobile=False)
        await asyncio.sleep(1.0)
        box = await sc.js(cdp, "const a = document.getElementById('spec-csv'); const r = a.getBoundingClientRect(); "
                               "const cs = getComputedStyle(a); return {w: r.width, h: r.height, overflow: cs.overflowY, "
                               "padding: cs.paddingBottom, decoration: cs.textDecorationLine, offset: cs.textUnderlineOffset};")
        print("Save CSV link:", box)
        await ks.shot(cdp, OUT, "spec-side", 4)
        task.cancel()
        await ws.close()


if __name__ == "__main__":
    ks.static_server = sc.static_server
    ks.run = run
    ks.main()
