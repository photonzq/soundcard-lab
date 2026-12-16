"""Screenshots of the FRA page's Magnitude plot on its two scales (interfaces.md, Section 30.5, the magnitude's scale), in a
headless Microsoft Edge with a fresh profile, the pages served from disk by the file server of splitter_check.py (no
gateway, no engine). The page is given a stepped result through its own showResult: a second-order low-pass at 1 kHz
with Q = 5, |H| = 1 / sqrt((1 - x^2)^2 + (x / Q)^2) with x = f / 1 kHz, at 61 frequencies from 20 Hz to 20 kHz, and
limits from a CSV text through applyLimits. Writes, into the folder given:
  fra_scale_db.png       the Magnitude panel on dB
  fra_scale_linear.png   the same on Linear, the limit lines curved between their points
Usage: python fra_scale_shots.py <repository root> <output folder>"""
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

Q = 5.0
FREQS = [20.0 * 1000.0 ** (k / 60) for k in range(61)]


def result():
    mag, deg = [], []
    for f in FREQS:
        x = f / 1000.0
        re, im = 1.0 - x * x, x / Q
        mag.append(-10.0 * math.log10(re * re + im * im))
        deg.append(-math.degrees(math.atan2(im, re)))
    none = [None] * len(FREQS)
    return {"type": "fra_result", "run": 1, "method": "stepped", "output": 0, "response": 0, "reference": -1,
            "normalized": False, "level_dbfs": -20, "settle_ms": 70, "dwell_ms": 240, "sample_rate": 48000,
            "rows": [FREQS, mag, deg, none, none, [1.0] * len(FREQS), none, none, none, none, none]}


LIMITS = "frequency,upper,lower\n20,1,-1\n500,4,-1\n1000,16,12\n2000,-6,-16\n20000,-46,\n"


async def run():
    OUT.mkdir(parents=True, exist_ok=True)
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/fra")
        cdp, ws, task = await ks.page(http, "/fra")
        await sc.js(cdp, f"showResult({json.dumps(result())}); "
                         f"applyLimits(parseLimits({json.dumps(LIMITS)}), 'mask.csv'); return 0;")
        await asyncio.sleep(0.8)
        await ks.shot(cdp, OUT / "fra_scale_db.png", "fra-magnitude-panel", 4)
        await sc.js(cdp, "const s = document.getElementById('fra-mag-scale'); s.value = 'lin'; "
                         "s.dispatchEvent(new Event('change')); return 0;")
        await asyncio.sleep(0.8)
        await ks.shot(cdp, OUT / "fra_scale_linear.png", "fra-magnitude-panel", 4)
        errors = await sc.js(cdp, "return (window.__errors || []).length;")
        print("page errors recorded:", errors)
        task.cancel()
        await ws.close()


if __name__ == "__main__":
    ks.static_server = sc.static_server
    ks.run = run
    ks.main()
