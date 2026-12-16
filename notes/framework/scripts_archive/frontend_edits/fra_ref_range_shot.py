"""Screenshot of the FRA page's side column and plots in a headless Microsoft Edge with a fresh profile, the pages served
from disk by the file server of splitter_check.py (no gateway, no engine): a reference measured from 10 Hz to 20 kHz,
marked Ref, and a measurement from 5 Hz to 20 kHz drawn relative to it (Difference), so that the history's note line
gives the reference's range in the caution colour; the note's text, title, class and whether it overflows its line are
printed.
Usage: python fra_ref_range_shot.py <repository root> <output folder>"""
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


def stepped(run, low, high, n, gain):
    f = [low * (high / low) ** (k / (n - 1)) for k in range(n)]
    return {"type": "fra_result", "run": run, "method": "stepped", "output": 0, "response": 0, "reference": -1,
            "normalized": False, "level_dbfs": -20, "settle_ms": 70, "dwell_ms": 240, "sample_rate": 48000,
            "rows": [f, [gain] * n, [-10.0] * n, [None] * n, [None] * n, [None] * n]}


REFERENCE = stepped(1, 10.0, 20000.0, 12, 0.0)
MEASURED = stepped(2, 5.0, 20000.0, 14, 1.0)


async def run():
    OUT.mkdir(parents=True, exist_ok=True)
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/fra")
        cdp, ws, task = await ks.page(http, "/fra")
        await sc.js(cdp, f"showResult({json.dumps(REFERENCE)}); return 0;")
        await asyncio.sleep(0.4)
        await sc.js(cdp, "document.getElementById('fra-hist-ref').click(); return 0;")
        await sc.js(cdp, f"showResult({json.dumps(MEASURED)}); return 0;")
        await asyncio.sleep(0.4)
        await sc.js(cdp, "const c = document.getElementById('fra-compare'); c.value = 'difference'; "
                         "c.dispatchEvent(new Event('change')); return 0;")
        await asyncio.sleep(0.6)
        note = await sc.js(cdp, "const n = document.getElementById('fra-history-note'); "
                                "return [n.textContent, n.title, n.className, n.scrollWidth > n.clientWidth];")
        print("  note text:", note[0])
        print("  note title:", note[1])
        print("  note class:", note[2])
        print("  note overflows its line:", note[3])
        box = await sc.js(cdp, "return document.getElementById('fra-limits-panel').getBoundingClientRect().bottom;")
        r = await cdp.call("Page.captureScreenshot", format="png",
                           clip={"x": 0, "y": 0, "width": 1100, "height": box + 12, "scale": 1})
        path = OUT / "fra_ref_range.png"
        path.write_bytes(base64.b64decode(r["data"]))
        print(f"  screenshot {path}")
        task.cancel()
        await ws.close()


if __name__ == "__main__":
    ks.static_server = sc.static_server
    ks.run = run
    ks.main()
