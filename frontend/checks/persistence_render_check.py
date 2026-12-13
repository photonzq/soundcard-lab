"""Renders the scope's persistence picture (notes/framework/interfaces.md, Section 24) in a headless Microsoft Edge
against a running engine and gateway, and checks what the page receives.

It starts the engine (both streams in shared mode, so that the tone plays through the default output), the gateway
and Edge with a fresh temporary profile, plays a 1 kHz tone at -20 dBFS, sets the scope to the generator trigger with
a span of 2 ms, and then switches the persistence through its settings: 32 traces counted once per trace in the
channels' colours, then per sample with the colour map, then 0.5 s with the scope stopped, so that the picture fades,
and off. With the generator trigger every trigger lies one period (1 ms) after the one before, and since traces do not
overlap, a span of two periods takes every other one: 500 traces per second of capture. Each step prints what the
page holds and saves a screenshot; at the end it stops Edge, the gateway, and the engine with the SHUTDOWN command.

    python frontend/checks/persistence_render_check.py [--out DIR]"""
import argparse
import asyncio
import json
import math
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession

CHECKS = Path(__file__).resolve().parent
sys.path.insert(0, str(CHECKS))
import page_render_check as PR  # noqa: E402  (its DevTools client, Edge's path and the engine's folder)

FRONTEND = CHECKS.parent
sys.path.insert(0, str(FRONTEND))
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402

SET = PR.SET
# What the page holds of the newest picture: its size, the settings' number against the page's own, the traces
# counted, its flags, how many bytes are lit and the brightest byte, and the brightest as the page shows it now: the
# bytes come without the fade, which the page applies itself (interfaces.md, Section 24.5), round(b sqrt(F)).
PICTURE = """(() => { const f = persistFrame; if (!f) return null; let lit = 0, top = 0;
  for (let i = 0; i < f.bytes.length; i++) { const v = f.bytes[i]; if (v) { lit++; if (v > top) top = v; } }
  return {w: f.w, h: f.h, channels: f.channels, seq: f.seq, page_seq: persistSeq, records: f.records,
          flags: f.pflags, lit, top, shown: persistShown() !== null,
          faded: Math.round(top * Math.sqrt(persistFade(f, persistNow()))),
          pw: Math.floor(scopePlot.pw / 4) * 4, ph: Math.round(scopePlot.ph)}; })()"""


async def picture(cdp):
    return await cdp.js(PICTURE)


async def rate(cdp, seconds=2.0):
    """Traces counted per second of the newest pictures over `seconds`."""
    a = await picture(cdp)
    t0 = time.monotonic()
    await asyncio.sleep(seconds)
    b = await picture(cdp)
    return (b["records"] - a["records"]) / (time.monotonic() - t0), b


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
        cdp = PR.Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        await cdp.call("Runtime.enable")
        await cdp.call("Log.enable")
        await cdp.call("Page.enable")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=args.width, height=args.height,
                       deviceScaleFactor=1, mobile=False)
        url = f"http://127.0.0.1:{args.port}/"
        await PR.wait_for_page(http, url)
        await cdp.call("Page.navigate", url=url)
        t0 = time.monotonic()
        while not await cdp.js("typeof state !== 'undefined' && state !== null && state.input !== null"):
            if time.monotonic() - t0 > 20:
                raise TimeoutError("no state with an input stream reached the page")
            await asyncio.sleep(0.2)
        await asyncio.sleep(2.0)
        fs = await cdp.js("state.input.rate")
        print(f"  input at {fs} Hz")
        # The tone and the generator trigger: one trigger per millisecond, whatever the microphone picks up.
        await cdp.js(f"{SET}('freq', '1000')")
        await cdp.js(f"{SET}('level', '-20')")
        await cdp.js("document.getElementById('tone-toggle').click()")
        await asyncio.sleep(0.5)
        tone = await cdp.js("document.getElementById('tone-state').textContent")
        PR.check("tone playing", tone.startswith("Playing"), tone)
        await cdp.js(f"{SET}('tmode', 'normal')")
        await cdp.js(f"{SET}('ttype', 'generator')")
        await cdp.js(f"{SET}('span', '0.002')")
        await cdp.js(f"{SET}('vrange', '0.2')")
        await asyncio.sleep(1.0)

        # 32 traces, once per trace, in the channels' colours.
        await cdp.js(f"{SET}('persist-count', 'record')")
        await cdp.js(f"{SET}('persist-colour', 'channel')")
        await cdp.js(f"{SET}('persist', 'records:32')")
        await asyncio.sleep(2.5)
        p = await picture(cdp)
        print(f"  picture: {json.dumps(p)}")
        PR.check("a picture of the settings in force reached the page", bool(p and p["shown"]), json.dumps(p))
        PR.check("its size is the plot's (width in steps of 4)", p["w"] == p["pw"] and p["h"] == p["ph"],
                 f"{p['w']} x {p['h']} against {p['pw']} x {p['ph']}")
        PR.check("counted once per trace, in records", p["flags"] == L.PERSIST_ON, f"flags {p['flags']}")
        r, p = await rate(cdp)
        PR.check("traces counted per second: every other trigger, 500 a second (within 10 %)",
                 abs(r - 500.0) <= 50.0, f"{r:.1f} per second")
        PR.check("the picture is lit, its brightest pixel at 255", p["lit"] > 0 and p["top"] == 255,
                 f"{p['lit']} lit bytes, brightest {p['top']}")
        info = await cdp.js("document.getElementById('scope-persist').textContent")
        PR.check("the heading's persistence box counts the traces (#scope-persist, MAIN-3)", "persistence of" in info, info)
        await cdp.shot(out / "1_persist_32_traces.png")

        # Per sample, with the colour map: the settings change starts the picture again.
        seq0 = p["seq"]
        await cdp.js(f"{SET}('persist-count', 'sample')")
        await cdp.js(f"{SET}('persist-colour', 'map')")
        await asyncio.sleep(2.0)
        p = await picture(cdp)
        PR.check("per sample: new settings, a new picture", p["shown"] and p["seq"] > seq0, json.dumps(p))
        PR.check("per sample: flagged", p["flags"] == L.PERSIST_ON | L.PERSIST_PER_SAMPLE, f"flags {p['flags']}")
        await cdp.shot(out / "2_persist_per_sample_map.png")

        # 0.5 s, then the scope stopped: no more traces, the picture fades by exp(-ln(255) t / 0.5 s); after 2 s its
        # brightest pixel reads 255 exp(-ln(255) 2 / 0.5 / 2) = 255 / 255^2, below one step.
        await cdp.js(f"{SET}('persist-count', 'record')")
        await cdp.js(f"{SET}('persist-colour', 'channel')")
        await cdp.js(f"{SET}('persist', 'seconds:0.5')")
        await asyncio.sleep(2.0)
        p = await picture(cdp)
        # In seconds the picture fades from the latest trace to the newest frame, a few milliseconds: within 20 ms the
        # brightest pixel reads at least 255 sqrt(exp(-ln(255) 0.02 s / 0.5 s)) = 228.
        top_min = 255.0 * math.sqrt(math.exp(-math.log(255.0) * 0.02 / 0.5))
        PR.check("seconds: flagged, lit, faded only by the time since the latest trace",
                 p["flags"] == L.PERSIST_ON | L.PERSIST_SECONDS and top_min <= p["top"] <= 255,
                 f"flags {p['flags']}, brightest {p['top']} (at least {top_min:.0f})")
        await cdp.shot(out / "3_persist_half_second.png")
        await cdp.js("document.getElementById('scope-run').click()")  # Stop scope
        await asyncio.sleep(0.3)
        p1 = await picture(cdp)
        await asyncio.sleep(2.0)
        p2 = await picture(cdp)
        PR.check("seconds, scope stopped: no new traces", p2["records"] == p1["records"],
                 f"{p1['records']:.0f} then {p2['records']:.0f}")
        expected = 255.0 * math.exp(-math.log(255.0) * 2.0 / 0.5 / 2.0)
        PR.check("seconds, scope stopped: the picture faded below one step after 2 s", p2["faded"] <= 1,
                 f"brightest as shown {p2['faded']}, {p1['faded']} 2 s before (bytes {p2['top']}); the fade law "
                 f"gives {expected:.3f}")
        await cdp.shot(out / "4_persist_faded.png")
        await cdp.js("document.getElementById('scope-run').click()")  # Run again
        await cdp.js(f"{SET}('persist', 'off')")
        await asyncio.sleep(1.0)
        st = await cdp.js("({shown: persistShown() !== null, scope: !!scopeFrame, "
                          "count: document.getElementById('persist-count').offsetParent !== null})")
        PR.check("off: the newest trace drawn again, the persistence's fields hidden",
                 not st["shown"] and st["scope"] and not st["count"], json.dumps(st))
        await cdp.shot(out / "5_persist_off.png")
        await cdp.js("document.getElementById('tone-toggle').click()")
        await asyncio.sleep(0.5)
        PR.check("no JavaScript errors", not cdp.errors, "; ".join(cdp.errors[:5]))
        task.cancel()
        await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="folder for the screenshots (default: a new temporary folder)")
    ap.add_argument("--port", type=int, default=8768)
    ap.add_argument("--cdp-port", type=int, default=9334)
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--height", type=int, default=1000)
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-persist-"))
    out.mkdir(parents=True, exist_ok=True)
    bindir = PR.engine_bin()
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    logs = Path(tempfile.mkdtemp(prefix="scm-persist-logs-"))
    print(f"engine {bindir / programs.ENGINE}; screenshots in {out}")
    elog, glog = open(logs / "engine.txt", "w"), open(logs / "gateway.txt", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared", "--processing", "raw"],
                           stdout=elog, stderr=subprocess.STDOUT)
    gw = edge = None
    try:
        t0 = time.monotonic()
        while True:
            try:
                Engine("persist-check-probe").connect().close()
                break
            except EngineGone:
                if eng.poll() is not None or time.monotonic() - t0 > 10:
                    raise RuntimeError("the engine did not start")
                time.sleep(0.2)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog,
                              stderr=subprocess.STDOUT)
        args.cdp_port = PR.free_port(args.cdp_port)
        edge = subprocess.Popen([str(PR.EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
                                 "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                                 f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                                 f"--window-size={args.width},{args.height}", "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        asyncio.run(run(args, out))
    finally:
        if edge is not None:
            edge.terminate()
            try:
                edge.wait(10)
            except subprocess.TimeoutExpired:
                edge.kill()
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("persist-check-stop").connect()
            e.command(L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except Exception:
            eng.terminate()
        elog.close()
        glog.close()
        time.sleep(0.5)
        PR.stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
        if not PR.FAILED:
            shutil.rmtree(logs, ignore_errors=True)
    print("all checks passed" if not PR.FAILED else f"{len(PR.FAILED)} checks failed: {PR.FAILED}; logs in {logs}")
    return 1 if PR.FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
