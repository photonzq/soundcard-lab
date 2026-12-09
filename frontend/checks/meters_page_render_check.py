"""The Meters page (notes/framework/interfaces.md, Section 19) in a headless Microsoft Edge against the engine and the
gateway (page_render_check.py's start-up, with its run() replaced). It checks that the engine's meters reach the page
at the interval set, that each channel's values agree with one another (ac rms, peak to peak, crest factor, holds),
that a panel shows the newest value as the page formats it, that a new interval and a reset reach the engine, that
the trend plot fills its traces, takes a panel's reading and draws it, and that no JavaScript error occurs; it saves
screenshots. Whatever the input hears is measured: the checks hold for any
signal, so that nothing has to be played (--silent opens no output).

    python frontend/checks/meters_page_render_check.py --silent [--port 8767] [--cdp-port 9333] [--out DIR]"""
import asyncio
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import page_render_check as prc  # noqa: E402
from aiohttp import ClientError, ClientSession  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")  # the page writes negative numbers with the minus sign U+2212


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    prc.check(name, err <= tolerance, f"value {value:.6g}, reference {reference:.6g}, error {err:.3g}, tolerance {tolerance:.3g}")


# The newest meters message and, read in the same turn of the page's event loop, what the first panel shows.
SNAP = """JSON.stringify({m: lastMeters, first: document.querySelector('#mt-grid .meter .num').textContent,
  firstTitle: document.querySelector('#mt-grid .meter .meter-title').textContent,
  panels: document.querySelectorAll('#mt-grid .meter').length, info: document.getElementById('mt-info').textContent})"""


# Pixels of the trend plot in the colour of its first trace, --ch1 (#637CEF), within a small distance for smoothing.
PIXELS = """(() => { const c = document.getElementById('mt-tr-plot'), d = c.getContext('2d').getImageData(0, 0, c.width,
  c.height).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (Math.abs(d[i] - 99) + Math.abs(d[i + 1] - 124) +
  Math.abs(d[i + 2] - 239) < 40) n++; return n; })()"""


async def snap(cdp):
    return json.loads(await cdp.js(SNAP))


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
        # The gateway prints its address before its web server listens; Edge would keep its error page after a
        # navigation that finds nothing, so the page is asked for only once the server answers.
        t0 = time.monotonic()
        while True:
            try:
                async with http.get(f"http://127.0.0.1:{args.port}/meters") as resp:
                    if resp.status == 200:
                        break
            except (OSError, ClientError):
                pass
            if time.monotonic() - t0 > 30:
                prc.check("the gateway serves /meters within 30 s", False, "no answer")
                task.cancel()
                return
            await asyncio.sleep(0.3)
        print(f"  the gateway answered /meters after {time.monotonic() - t0:.1f} s")
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{args.port}/meters")
        await asyncio.sleep(4.0)
        # The page must be the Meters page: on Edge's error page (a gateway that did not start, or another one on the
        # port) reading localStorage throws, and no element of this page exists.
        where = await cdp.js("location.href + ' | ' + document.title + ' | default button: ' + "
                             "!!document.getElementById('mt-default')")
        here = where.startswith(f"http://127.0.0.1:{args.port}/meters |") and where.endswith("true")
        prc.check("the browser shows the Meters page", here, where)
        if not here:
            prc.check("no JavaScript errors", not cdp.errors, "; ".join(cdp.errors[:3]))
            task.cancel()
            return
        n_err = len(cdp.errors)
        # Default panels, Reset and Clear ask first (usability review 5.1): the check answers yes without a dialog
        await cdp.js("window.confirm = () => true")
        err = await cdp.js("(() => { try { localStorage.removeItem('scm.meters.v1'); "
                           "document.getElementById('mt-default').click(); return ''; } "
                           "catch (e) { return String((e && e.stack) || e); } })()")
        await asyncio.sleep(1.0)
        # an exception in the button's handler does not reach the caller; the browser reports it as an error event
        prc.check("Default panels runs without an error", err == "" and len(cdp.errors) == n_err,
                  err or "; ".join(cdp.errors[n_err:n_err + 3]))

        print("meters arrive")
        s = await snap(cdp)
        m = s["m"]
        prc.check("the page has received meters", m is not None and len(m["channels"]) >= 1,
                  f"{len(m['channels'])} channels" if m else "none")
        if m is None:
            task.cancel()
            return
        fs = m["sample_rate"]
        check("interval of the newest result (s)", m["interval_s"], 0.1, 1e-9)
        check("its frames span the interval (s)", (m["end_index"] - m["first_index"]) / fs, 0.1, 1.0 / fs)
        t_a, e_a, leq_a = time.monotonic(), m["end_index"], m["channels"][0]["leq_seconds"]
        await asyncio.sleep(3.0)
        s = await snap(cdp)
        m = s["m"]
        dt = time.monotonic() - t_a
        check("capture time advanced by the meters over 3 s of wall time (s)", (m["end_index"] - e_a) / fs, dt, 0.4)
        check("Leq's integration time advanced by the same (s)", m["channels"][0]["leq_seconds"] - leq_a, dt, 0.4)

        print("each channel's values agree with one another")
        for c, ch in enumerate(m["channels"]):
            n = f"channel {c + 1}"
            prc.check(f"{n}: valid, no break", ch["valid"] and not ch["break"], json.dumps({k: ch[k] for k in ("valid", "break", "clipped")}))
            rms, mean = ch["rms"], ch["mean"]
            tol = 1e-6 + 1e-5 * rms  # float32 values
            check(f"{n}: ac rms from rms and mean (FS)", ch["ac_rms"], math.sqrt(max(rms * rms - mean * mean, 0.0)), 1e-3 * rms + 1e-6)
            check(f"{n}: peak to peak is maximum minus minimum (FS)", ch["pkpk"], ch["max"] - ch["min"], tol)
            check(f"{n}: peak is the larger magnitude of maximum and minimum (FS)", ch["peak"], max(abs(ch["max"]), abs(ch["min"])), tol)
            if rms > 0:
                check(f"{n}: crest factor is peak over rms", ch["crest"], ch["peak"] / rms, 1e-4 * ch["crest"])
            prc.check(f"{n}: holds enclose the interval's values",
                      ch["peak_hold"] >= ch["peak"] and ch["max_hold"] >= ch["max"] and ch["min_hold"] <= ch["min"],
                      f"peak {ch['peak']:.4g} <= {ch['peak_hold']:.4g}, max {ch['max']:.4g} <= {ch['max_hold']:.4g}, "
                      f"min {ch['min']:.4g} >= {ch['min_hold']:.4g}")
            lv = ch["levels"]
            prc.check(f"{n}: Leq and Fast max are levels or none for silence",
                      all(lv[k] is None or (-400 < lv[k] < 10) for k in lv), json.dumps(lv))
            if lv["zfmax"] is not None and lv["zf"] is not None:
                prc.check(f"{n}: the largest Z Fast level is at least the present one", lv["zfmax"] >= lv["zf"] - 1e-4,
                          f"max {lv['zfmax']:.3f}, now {lv['zf']:.3f} dB")
        rms0 = m["channels"][0]["rms"]
        want = "-" if rms0 <= 0 else f"{20 * math.log10(rms0 * math.sqrt(2)):.2f}"  # ASCII hyphen-minus
        prc.check("the first panel shows channel 1's newest rms in dBFS as the page formats it",
                  s["firstTitle"] == "Ch 1 · RMS" and s["first"] == want, f"'{s['first']}' against '{want}'")
        prc.check("the four default panels", s["panels"] == 4, str(s["panels"]))
        await cdp.shot(out / "meters_default.png")

        print("interval and reset")
        await cdp.js(f"{prc.SET}('mt-interval', '0.5')")
        await asyncio.sleep(1.5)
        m = (await snap(cdp))["m"]
        check("after choosing 500 ms, the interval of the newest result (s)", m["interval_s"], 0.5, 1e-9)
        check("and its frames span 500 ms (s)", (m["end_index"] - m["first_index"]) / fs, 0.5, 1.0 / fs)
        await cdp.js("document.getElementById('mt-reset').click()")
        await asyncio.sleep(1.2)
        m = (await snap(cdp))["m"]
        prc.check("after Reset, Leq integrates from the reset (under 1.5 s)", m["channels"][0]["leq_seconds"] < 1.5,
                  f"{m['channels'][0]['leq_seconds']:.2f} s")

        print("panels")
        await cdp.js("document.getElementById('mt-add-reading').value = 'level'; document.getElementById('mt-add').click();"
                     "document.querySelector('#mt-grid .meter:last-child .meter-set').click()")
        await asyncio.sleep(1.2)
        s = await snap(cdp)
        prc.check("Add meter: a fifth panel", s["panels"] == 5, str(s["panels"]))
        await cdp.shot(out / "meters_added.png")

        print("trend plot")
        tr = json.loads(await cdp.js("JSON.stringify(trend.traces.map(t => ({r: t.reading, w: t.weighting, n: t.ts.length})))"))
        prc.check("the default traces, RMS and LAF of channel 1, have filled with values",
                  [x["r"] for x in tr] == ["rms", "level"] and all(x["n"] >= 5 for x in tr), json.dumps(tr))
        v = json.loads(await cdp.js("JSON.stringify({v: trend.traces[0].vs[trend.traces[0].vs.length - 1], "
                                    "rms: lastMeters.channels[0].rms})"))
        if v["rms"] > 0 and v["v"] is not None:
            check("the RMS trace's newest value is the newest rms in dBFS (dB)", v["v"],
                  20 * math.log10(v["rms"] * math.sqrt(2)), 1e-9)
        await cdp.js("[...document.querySelectorAll('#mt-grid .meter')].find(p => p.querySelector('.meter-title')"
                     ".textContent === 'Ch 1 · Peak frequency').querySelector('[data-act=\"trend\"]').click()")
        await asyncio.sleep(2.5)
        n = await cdp.js("trend.traces.length")
        prc.check("a panel's Add to trend adds its reading as a third trace", n == 3, str(n))
        px = await cdp.js(PIXELS)
        prc.check("the trend plot shows the RMS trace (pixels of its colour)", px > 50, f"{px} pixels")
        await cdp.shot(out / "meters_trend.png")
        print("save")
        # The Save CSV link only; Snapshot is not pressed, because a snapshot is saved to the data folder by default.
        text = await cdp.js("fetch('/api/trace/meters.csv').then(r => r.text())")
        lines = [x for x in text.splitlines() if x.strip()]
        head = next((x for x in lines if x.startswith("quantity,")), "")
        nch = len((await snap(cdp))["m"]["channels"])
        prc.check("Save CSV: the newest interval with a column per input channel and the rms row",
                  head.count(",") == nch and any(x.startswith("rms") for x in lines) and "# info:" in text,
                  " | ".join(lines[:3])[:160])
        prc.check("the Snapshot button and its message line are on the page",
                  await cdp.js("!!document.querySelector('[data-snapshot]') && !!document.querySelector('[data-snapshot-msg]')"), "")
        prc.check("no JavaScript errors", not cdp.errors, "; ".join(cdp.errors[:3]))
        await cdp.js("localStorage.removeItem('scm.meters.v1')")
        task.cancel()


prc.run = run
if __name__ == "__main__":
    sys.exit(prc.main())
