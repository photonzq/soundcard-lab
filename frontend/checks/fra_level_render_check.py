"""The frequency-response page's loop margins, group delay and distortion against level (notes/framework/interfaces.md,
Section 21) in a headless Microsoft Edge against the engine and the gateway (page_render_check.py's start-up, with
its run() replaced). First the page is given a stepped result whose margins are known, an integrator with a pure delay
(fc = 1 kHz, tau = 125 us: phase margin 45 degrees, gain margin 6.02 dB at 2 kHz), as if the gateway had sent it, and
the margins the page writes and the group delay it plots are read back. Then a level sweep plays the test tone from
-50 to -10 dBFS in steps of 4 dB on the default output and measures the default input, whatever the path between
them is; the check asks for points, finite values where the tone was found, and the tone switched off again at the
end. It saves screenshots. Plays sound.

    python frontend/checks/fra_level_render_check.py [--port 8791] [--cdp-port 9351] [--out DIR]"""
import asyncio
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")  # the page writes negative numbers with the minus sign U+2212


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    prc.check(name, err <= tolerance, f"value {value:.6g}, reference {reference:.6g}, error {err:.3g}, tolerance {tolerance:.3g}")


# A stepped, single-channel result of the integrator with a delay, 60 points from 100 Hz to 20 kHz, as fra_result.
def known_loop():
    fc, tau = 1000.0, 125e-6
    f = [100.0 * 200.0 ** (i / 59) for i in range(60)]
    mag = [20 * math.log10(fc / x) for x in f]
    phase = [((-90 - 360 * x * tau) + 180) % 360 - 180 for x in f]
    nan = [None] * 60
    return {"type": "fra_result", "run": 9999, "level_dbfs": -24, "settle_ms": 70, "dwell_ms": 240,
            "offset_frames": 0, "sample_rate": 48000, "output": 0, "response": 0, "reference": -1,
            "normalized": False, "rows": [f, mag, phase, nan, nan, nan, nan, nan, nan, nan], "filtered": False}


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
        await prc.wait_for_page(http, f"http://127.0.0.1:{args.port}/fra")
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{args.port}/fra")
        t0 = time.monotonic()
        while not await cdp.js("typeof deviceState !== 'undefined' && !!deviceState && "
                               "!document.getElementById('fra-start').disabled"):
            if time.monotonic() - t0 > 30:
                prc.check("the page can run a measurement within 30 s", False, "Run stays disabled")
                task.cancel()
                return
            await asyncio.sleep(0.3)

        print("1. A result with known margins, given to the page")
        await cdp.js(f"{prc.SET}('fra-method', 'stepped')")
        await cdp.js(f"showResult({json.dumps(known_loop())})")
        await cdp.js(f"{prc.SET}('fra-margins', '-180')")
        info = await cdp.js("document.getElementById('fra-margins-info').textContent")
        print(f"  the page writes: {info}")
        prc.check("the margins line names a phase margin of 45.0 deg at 1.000 kHz",
                  "Phase margin 45.0° at 1.000 kHz" in info, info)
        prc.check("and the three phase crossings below 20 kHz (2, 10 and 18 kHz)", "1 gain and 3 phase" in info, info)
        m = json.loads(await cdp.js("JSON.stringify(marginsNow())"))
        # 60 points over 100 Hz to 20 kHz: ln r = ln(200)/59; the phase, linear in f and interpolated against log f,
        # errs by at most 360 f tau (ln r)^2 / 8, which moves a crossing at f by f (ln r)^2 / 8
        r2 = (math.log(200.0) / 59) ** 2
        check("phase margin the page computed (deg)", m["phase"]["margin"], 45.0, 360 * 1000 * 125e-6 * r2 / 8)
        check("frequency of the least gain margin (Hz)", m["gain"]["freq"], 2000.0, 2000 * r2 / 8)
        check("gain margin the page computed (dB)", m["gain"]["margin"], 20 * math.log10(2),
              20 * math.log10(1 + r2 / 8))
        await cdp.js("document.getElementById('fra-show-delay').checked = true; "
                     "document.getElementById('fra-show-delay').dispatchEvent(new Event('change'))")
        await asyncio.sleep(0.3)
        delay = json.loads(await cdp.js("JSON.stringify({hidden: document.getElementById('fra-delay-panel').hidden, "
                                        "unit: plots.find(p => p.id === 'delay').unit, "
                                        "tau: groupDelay(result.rows[0], result.rows[2])})"))
        prc.check("the group delay panel is shown, in microseconds", not delay["hidden"] and delay["unit"] == "µs",
                  json.dumps({k: delay[k] for k in ("hidden", "unit")}))
        worst = max(abs(v - 125e-6) for v in delay["tau"] if v is not None)
        check("group delay at every point (largest error, s)", worst, 0.0, 1e-9)
        await cdp.js(f"{prc.SET}('fra-margins', '0')")
        info0 = await cdp.js("document.getElementById('fra-margins-info').textContent")
        prc.check("with the unstable phase at 0 deg the same response has other margins", info0 != info, info0)
        await cdp.js(f"{prc.SET}('fra-margins', '-180')")
        await cdp.shot(out / "fra-margins-delay.png")
        prc.check("no JavaScript errors", not cdp.errors, "; ".join(cdp.errors[:3]))

        print("2. Distortion against level, -50 to -10 dBFS in steps of 4 dB, played and measured")
        await cdp.js(f"{prc.SET}('fra-method', 'level')")
        hidden = json.loads(await cdp.js("JSON.stringify({low: document.getElementById('fra-low').hidden, "
                                         "freq: document.getElementById('fra-level-freq').hidden, "
                                         "mag: document.getElementById('fra-magnitude-panel').hidden, "
                                         "dist: document.getElementById('fra-leveldist-panel').hidden})"))
        prc.check("in level mode: the frequency range hidden, the level fields and panels shown, the response hidden",
                  hidden == {"low": True, "freq": False, "mag": True, "dist": False}, json.dumps(hidden))
        for field, value in (("fra-level-start", "-50"), ("fra-level-stop", "-10"), ("fra-level-step", "4"),
                             ("fra-level-settle", "300"), ("fra-level-dwell", "500")):
            await cdp.js(f"{prc.SET}('{field}', '{value}')")
        await cdp.js("document.getElementById('fra-start').click()")
        t0 = time.monotonic()
        phase = None
        while time.monotonic() - t0 < 60:
            await asyncio.sleep(0.5)
            phase = await cdp.js("levelStatus.phase")
            if phase in ("complete", "failed", "cancelled") and await cdp.js("!!levelResult"):
                break
        r = json.loads(await cdp.js("JSON.stringify(levelResult)"))
        print(f"  the sweep ended {phase}: {r and r['message']} ({time.monotonic() - t0:.1f} s)")
        prc.check("the sweep completes within 60 s", phase == "complete", str(phase))
        pts = r["points"] if r else []
        prc.check("eleven levels measured (or fewer if the input clipped)", 1 <= len(pts) <= 11, str(len(pts)))
        found = [p for p in pts if p["thdn_db"] is not None]
        print("  generator dBFS, input dBFS, THD+N dB, THD dB: " + "; ".join(
            f"{p['generator_dbfs']:.0f}, {p['input_dbfs'] if p['input_dbfs'] is None else round(p['input_dbfs'], 1)}, "
            f"{p['thdn_db'] if p['thdn_db'] is None else round(p['thdn_db'], 1)}, "
            f"{p['thd_db'] if p['thd_db'] is None else round(p['thd_db'], 1)}" for p in pts))
        prc.check("the tone was found at some levels", len(found) >= 1, f"{len(found)} of {len(pts)}")
        await asyncio.sleep(0.5)
        tone_on = await cdp.js("deviceState.tone.on")
        prc.check("the test tone is off again, as it was before the sweep", tone_on is False, str(tone_on))
        await cdp.js("levelCursor = Math.floor(levelResult.points.length / 2); drawLevel()")
        readout = await cdp.js("document.getElementById('fra-leveldist-cursor').textContent")
        print(f"  the cursor reads: {readout}")
        prc.check("the cursor readout names THD+N", "THD+N" in readout, readout)
        await cdp.shot(out / "fra-level.png")
        prc.check("no JavaScript errors", not cdp.errors, "; ".join(cdp.errors[:3]))
        task.cancel()


prc.run = run

if __name__ == "__main__":
    sys.argv += [] if "--port" in sys.argv else ["--port", "8791"]
    sys.argv += [] if "--cdp-port" in sys.argv else ["--cdp-port", "9351"]
    sys.exit(prc.main())
