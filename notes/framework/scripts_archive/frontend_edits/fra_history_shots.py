"""Screenshots of the FRA page's measurement history (interfaces.md, Section 30.6) in a headless Microsoft Edge with a
fresh profile, the pages served from disk by the file server of splitter_check.py (no gateway, no engine). The page is
given three stepped results through its own showResult: second-order low-passes at 1 kHz with Q = 0.7, 2 and 5,
|H| = 1 / sqrt((1 - x^2)^2 + (x / Q)^2) with x = f / 1 kHz, 31 frequencies from 20 Hz to 20 kHz. The first is marked
Ref through the list's buttons, the third picked last. Then Relative to Ref on Difference; then the page reloaded, so
that the history comes back from IndexedDB. Writes, into the folder given:
  fra_history_off.png         the Measurements panel and the Magnitude and Phase plots, Relative to Ref off
  fra_history_difference.png  the same on Difference
  fra_history_reloaded.png    the Measurements panel after the reload
and prints the list's rows before and after the reload.
Usage: python fra_history_shots.py <repository root> <output folder>"""
import asyncio
import json
import math
import sys
from pathlib import Path

REPO, OUT = Path(sys.argv[1]), Path(sys.argv[2])
sys.argv = [sys.argv[0], str(REPO), str(OUT)]
sys.path.insert(0, str(REPO / "notes" / "framework" / "scripts_archive" / "splitter"))
sys.path.insert(0, str(REPO / "notes" / "framework" / "scripts_archive" / "knob"))
import knob_shots as ks  # noqa: E402
import splitter_check as sc  # noqa: E402

FREQS = [20.0 * 1000.0 ** (k / 30) for k in range(31)]


def result(run, q):
    mag, deg = [], []
    for f in FREQS:
        x = f / 1000.0
        re, im = 1.0 - x * x, x / q
        mag.append(-10.0 * math.log10(re * re + im * im))
        deg.append(-math.degrees(math.atan2(im, re)))
    none = [None] * len(FREQS)
    return {"type": "fra_result", "run": run, "method": "stepped", "output": 0, "response": 0, "reference": -1,
            "normalized": False, "level_dbfs": -20, "settle_ms": 70, "dwell_ms": 240, "sample_rate": 48000,
            "rows": [FREQS, mag, deg, none, none, [1.0] * len(FREQS), none, none, none, none, none]}


ROWS = "return [...document.getElementById('fra-history-list').children].map(b => b.textContent);"
CLICK = "[...document.getElementById('fra-history-list').children].find(b => b.textContent.includes('#{run} ')).click();"


async def panels(cdp, path):
    """The Measurements panel beside the Magnitude and Phase plots, as one picture."""
    from PIL import Image
    parts = []
    for element in ("fra-history-panel", "fra-magnitude-panel", "fra-phase-panel"):
        part = OUT / f"part_{element}.png"
        await ks.shot(cdp, part, element, 2)
        parts.append(Image.open(part))
    w = parts[0].width + max(p.width for p in parts[1:]) + 8
    h = max(parts[0].height, sum(p.height for p in parts[1:]) + 8)
    sheet = Image.new("RGB", (w, h), "white")
    sheet.paste(parts[0], (0, 0))
    sheet.paste(parts[1], (parts[0].width + 8, 0))
    sheet.paste(parts[2], (parts[0].width + 8, parts[1].height + 8))
    sheet.save(path)
    for element in ("fra-history-panel", "fra-magnitude-panel", "fra-phase-panel"):
        (OUT / f"part_{element}.png").unlink()
    print(f"  wrote {path}")


async def run():
    OUT.mkdir(parents=True, exist_ok=True)
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/fra")
        cdp, ws, task = await ks.page(http, "/fra")
        for n, q in ((1, 0.7), (2, 2.0), (3, 5.0)):
            await sc.js(cdp, f"showResult({json.dumps(result(n, q))}); return 0;")
        await asyncio.sleep(0.5)
        # run 1: hidden and shown again, so that it is picked last; Ref; then run 3 picked last again
        for js in (CLICK.format(run=1), CLICK.format(run=1), "document.getElementById('fra-hist-ref').click();",
                   CLICK.format(run=3), CLICK.format(run=3)):
            await sc.js(cdp, js + " return 0;")
            await asyncio.sleep(0.2)
        print("rows:", await sc.js(cdp, ROWS))
        await panels(cdp, OUT / "fra_history_off.png")
        await sc.js(cdp, "const s = document.getElementById('fra-compare'); s.value = 'difference'; "
                         "s.dispatchEvent(new Event('change')); return 0;")
        await asyncio.sleep(0.6)
        await panels(cdp, OUT / "fra_history_difference.png")
        await cdp.call("Page.reload")
        await asyncio.sleep(2.5)
        print("rows after the reload:", await sc.js(cdp, ROWS))
        print("note after the reload:", await sc.js(cdp, "return document.getElementById('fra-history-note').textContent;"))
        await ks.shot(cdp, OUT / "fra_history_reloaded.png", "fra-history-panel", 2)
        task.cancel()
        await ws.close()


if __name__ == "__main__":
    ks.static_server = sc.static_server
    ks.run = run
    ks.main()
