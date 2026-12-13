"""Probe: which FRA results the FRA page receives during one stepped run at 192 kHz on the E2x2, and the phase it
plots. Reuses loopback_page_check's start and stop of the engine, gateway and browser; replaces its run()."""
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / "frontend" / "checks"))
sys.argv = [sys.argv[0]] + sys.argv[2:]
import loopback_page_check as lpc  # noqa: E402
from aiohttp import ClientSession  # noqa: E402

HOOK = """(function () {
  window.__res = [];
  const orig = showResult;
  showResult = function (d) {
    window.__res.push({t: performance.now(), run: d.run, partial: !!d.partial, method: d.method,
                       n: d.rows && d.rows[0] ? d.rows[0].length : -1, keys: Object.keys(d),
                       f: d.rows ? d.rows[0] : null, ph: d.rows ? d.rows[2] : null, g: d.rows ? d.rows[1] : null});
    return orig(d);
  };
  return true;
})()"""


async def probe(args, out):
    async with ClientSession() as http:
        await lpc.prc.wait_for_page(http, f"http://127.0.0.1:{args.port}/")
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await http.get(f"http://127.0.0.1:{args.cdp}/json/list")).json()
                tgt = next(t for t in targets if t.get("type") == "page")
                break
            except Exception:
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        ws = await http.ws_connect(tgt["webSocketDebuggerUrl"], max_msg_size=0)
        cdp = lpc.prc.Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        for domain in ("Page", "Runtime", "Log", "Network"):
            await cdp.call(f"{domain}.enable")
        await cdp.call("Network.setCacheDisabled", cacheDisabled=True)
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1100, deviceScaleFactor=1, mobile=False)
        page = lpc.Page(cdp, args.port)
        word = args.device.lower()
        await page.open("/")
        await page.until("state && state.devices && state.devices.inputs.length && state.devices.outputs.length", 20,
                         "the device lists")
        for sel, side in (("in-device", "input"), ("out-device", "output")):
            opt = await page.js(f"(function () {{ const o = [...document.getElementById('{sel}').options].find(x => "
                                f"x.text.toLowerCase().includes({json.dumps(word)})); return o ? o.value : ''; }})()")
            await page.choose(sel, opt)
            await page.until(f"state && state.{side} && state.{side}.device.toLowerCase().includes({json.dumps(word)})",
                             30, f"the {side}")
        for sel, side in (("in-rate", "input"), ("out-rate", "output")):
            await page.until(f"document.getElementById('{sel}').options.length > 1", 10, "rates")
            await page.choose(sel, args.rate)
            await page.until(f"state && state.{side} && state.{side}.rate === {args.rate}", 30, "rate")
        print("on", await page.js("state.input.device"), await page.js("state.input.rate"))
        await page.open("/fra")
        await page.until("deviceState && deviceState.input && deviceState.input.rate === " + str(args.rate) +
                         " && !document.getElementById('fra-start').disabled", 30, "the FRA page ready")
        await page.js(HOOK)
        await page.choose("fra-method", "stepped")
        await page.choose("fra-mode", "single")
        await page.choose("fra-response", "0")
        await page.js("(function () { const n = document.getElementById('fra-normalize'); if (n.checked) { "
                      "n.checked = false; n.dispatchEvent(new Event('change')); } return true; })()")
        for fid, v in (("fra-low", args.low), ("fra-high", args.high), ("fra-points", args.points),
                       ("fra-level", args.fra_dbfs)):
            await page.js(f"(function () {{ const e = document.getElementById('{fid}'); e.value = '{v}'; "
                          f"e.dispatchEvent(new Event('input')); e.dispatchEvent(new Event('change')); return true; }})()")
        run0 = await page.js("status.run")
        await page.js("document.getElementById('fra-start').click(); true")
        await page.until(f"status.run !== {run0} && (status.phase === 'complete' || status.phase === 'failed')", 240,
                         "the end")
        at_end = json.loads(await page.js("JSON.stringify(steppedResult && steppedResult.rows[2])"))
        await asyncio.sleep(4.0)
        res = json.loads(await page.js("JSON.stringify(window.__res)"))
        plotted = json.loads(await page.js("JSON.stringify(unwrapPhase(result.rows[2], -1))"))
        same = await page.js("result === steppedResult")
        later = json.loads(await page.js("JSON.stringify(steppedResult.rows[2])"))
        print(f"results received: {len(res)}; result === steppedResult: {same}")
        for i, r in enumerate(res):
            print(f"  [{i}] t {r['t']:.0f} ms run {r['run']} partial {r.get('partial')} method {r.get('method')} n {r['n']} "
                  f"keys {r['keys']}")
        f = res[-1]["f"] if res else []
        for k in range(len(at_end)):
            row = [f[k] if k < len(f) else float('nan'), at_end[k], later[k], plotted[k]]
            row += [r["ph"][k] if r["ph"] and k < len(r["ph"]) else None for r in res]
            print("  " + "  ".join("-" if v is None else f"{v:9.2f}" for v in row))
        task.cancel()
        await ws.close()


lpc.run = probe
lpc.main()
