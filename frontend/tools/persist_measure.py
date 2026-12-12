"""Measures the scope's persistence (notes/framework/interfaces.md, Section 24) end to end on this computer: how many
traces the engine counts against the number the trigger allows, how many it skips or drops, how many pictures it
publishes and how many reach the page, and the pictures' size on the connection.

It starts the engine (both streams in shared mode, so that the tone plays through the default output), the gateway
and a headless Microsoft Edge with a fresh temporary profile, plays a tone, sets the scope to the generator trigger,
and measures each case for --seconds. The generator trigger fires once per period P of the tone; since traces do not
overlap, a span S takes every ceil(S / P)-th trigger, so that the engine should count R = 1 / (P ceil(S / P)) traces
per second. At the end it stops Edge, the gateway and the engine with the SHUTDOWN command.

    python frontend/tools/persist_measure.py [--seconds 10] [--save-pictures DIR] [--json FILE]

--page-timing also times, in the page, the scope's drawing (drawScope, the picture included), the picture's
colouring (persistCanvas, which colours a new picture and returns the kept canvas for an old one) and the
picture's drawing into the plot (drawPersist), as milliseconds of the page's main thread per second.

--hidden then makes the page report itself hidden (document.hidden, and the visibilitychange event a browser fires
when the tab goes to the background; a headless browser cannot hide a tab) and measures what still arrives, then shows
it again and times the first picture after that.

--save-pictures keeps a few of each case's pictures, as the engine published them (one byte per pixel, channel by
channel), in DIR/<case>.npz for measuring how well they compress."""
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

import numpy as np
from aiohttp import ClientSession

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND / "checks"))
sys.path.insert(0, str(FRONTEND))
import page_render_check as PR  # noqa: E402  (its DevTools client, Edge's path and the engine's folder)
from gateway_cmd import gateway_command  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from scm_client.results import ResultsMapping  # noqa: E402

SET = PR.SET

# name, tone frequency (Hz), span (s), persistence setting, what a pixel counts, colouring
CASES = [
    ("records32_2ms", 1000.0, 0.002, "records:32", "record", "channel"),
    ("records32_2ms_sample_map", 1000.0, 0.002, "records:32", "sample", "map"),
    ("records32_1ms", 1000.0, 0.001, "records:32", "record", "channel"),
    ("infinite_2ms", 1000.0, 0.002, "infinite:0", "record", "channel"),
]

# Counts the persistence pictures (kind 7) that reach the page, and their bytes, on the page's own connection.
HOOK = """(() => { if (globalThis.__persistCount) return true;
  globalThis.__persistCount = {n: 0, bytes: 0, all: 0, last: 0};
  const o = ws.onmessage;
  ws.onmessage = ev => {
    __persistCount.all += typeof ev.data === 'string' ? ev.data.length : ev.data.byteLength;
    if (typeof ev.data !== 'string' && ev.data.byteLength >= 4 && new DataView(ev.data).getUint32(0, true) === 7) {
      __persistCount.n++; __persistCount.bytes += ev.data.byteLength; __persistCount.last = performance.now(); }
    o(ev); };
  return true; })()"""
COUNTS = "({n: __persistCount.n, bytes: __persistCount.bytes, all: __persistCount.all, pt: globalThis.__pageTime || null})"
HIDE = """(() => { Object.defineProperty(document, 'hidden', {configurable: true, get: () => globalThis.__hidden});
  globalThis.__hidden = true; document.dispatchEvent(new Event('visibilitychange')); return true; })()"""
SHOW = """(() => { globalThis.__hidden = false; globalThis.__shownAt = performance.now();
  document.dispatchEvent(new Event('visibilitychange')); return true; })()"""
# Wraps the page's drawing functions (top-level functions of app.js, called by name) with timers.
TIMING = """(() => { if (globalThis.__pageTime) return true;
  const T = globalThis.__pageTime = {drawScope: [0, 0], persistCanvas: [0, 0], drawPersist: [0, 0]};
  for (const name of Object.keys(T)) {
    const f = globalThis[name];
    globalThis[name] = function (...a) { const t = performance.now(); try { return f.apply(this, a); }
      finally { T[name][0] += performance.now() - t; T[name][1]++; } };
  }
  return true; })()"""


def info_of(r):
    return np.frombuffer(r.raw[L.PERSIST_INFO_OFFSET:L.PERSIST_INFO_OFFSET + L.PERSIST_INFO.itemsize],
                         dtype=L.PERSIST_INFO)[0]


async def counts(cdp, res):
    c = await cdp.js(COUNTS)
    c["published"] = res.published("persist")
    c["t"] = time.monotonic()
    # The newest picture's own counts, and the capture index after its latest trace (end_index): traces per second of
    # capture time, independent of when the page or this program happened to look.
    r = res.read("persist")
    if r is not None:
        inf = info_of(r)
        c["e"] = {"records": int(inf["records"]), "skipped": int(inf["skipped"]), "dropped": int(inf["dropped"]),
                  "end": int(r.end_index)}
    return c


async def run(args, results):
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
        fs = float(await cdp.js("state.input.rate"))
        e = Engine("persist-measure").connect()
        res = ResultsMapping(bytes(e.state()["results_mapping"]).split(b"\0", 1)[0].decode())
        e.close()
        await cdp.js(HOOK)
        if args.page_timing:
            await cdp.js(TIMING)
        await cdp.js(f"{SET}('level', '-20')")
        await cdp.js(f"{SET}('tmode', 'normal')")
        await cdp.js(f"{SET}('ttype', 'generator')")
        await cdp.js(f"{SET}('vrange', '0.2')")
        playing = False
        for name, f_tone, span, persist, count, colour in CASES:
            await cdp.js(f"{SET}('freq', '{f_tone:g}')")
            if not playing:
                await cdp.js("document.getElementById('tone-toggle').click()")
                playing = True
            await cdp.js(f"{SET}('span', '{span:g}')")
            await cdp.js(f"{SET}('persist-count', '{count}')")
            await cdp.js(f"{SET}('persist-colour', '{colour}')")
            await cdp.js(f"{SET}('persist', '{persist}')")
            await asyncio.sleep(args.warmup)
            a = await counts(cdp, res)
            pictures, last = [], res.published("persist")
            t_end = time.monotonic() + args.seconds
            while time.monotonic() < t_end:
                if args.save_pictures and len(pictures) < 12:
                    r = res.read("persist", newer_than=last)
                    if r is not None:
                        last = r.number
                        inf = info_of(r)
                        pictures.append((int(inf["width"]), int(inf["height"]), np.array(r.values)))
                await asyncio.sleep(0.25)
            b = await counts(cdp, res)
            dt = b["t"] - a["t"]
            frames_span = round(span * fs)
            period = fs / f_tone
            expected = fs / (period * math.ceil(frames_span / period))
            ea, eb = a["e"], b["e"]
            capture_s = (eb["end"] - ea["end"]) / fs
            row = {
                "case": name, "tone_hz": f_tone, "span_s": span, "persist": persist, "count": count,
                "colour": colour, "seconds": dt, "fs": fs, "capture_seconds": capture_s,
                "traces_expected_per_s": expected,
                "traces_counted": eb["records"] - ea["records"],
                "traces_counted_per_s": (eb["records"] - ea["records"]) / capture_s,
                "skipped": eb["skipped"] - ea["skipped"],
                "dropped": eb["dropped"] - ea["dropped"],
                "skipped_total": eb["skipped"], "dropped_total": eb["dropped"],
                "pictures_published_per_s": (b["published"] - a["published"]) / dt,
                "pictures_received_per_s": (b["n"] - a["n"]) / dt,
                "pictures_published": b["published"] - a["published"],
                "pictures_received": b["n"] - a["n"],
                "bytes_per_picture": (b["bytes"] - a["bytes"]) / max(1, b["n"] - a["n"]),
                "received_kB_per_s": (b["bytes"] - a["bytes"]) / dt / 1000.0,
            }
            if args.page_timing and a["pt"] and b["pt"]:
                for k in a["pt"]:
                    row[f"page_{k}_ms_per_s"] = (b["pt"][k][0] - a["pt"][k][0]) / dt
                    row[f"page_{k}_calls_per_s"] = (b["pt"][k][1] - a["pt"][k][1]) / dt
            results.append(row)
            print(f"{name}: {row['traces_counted']} traces in {capture_s:.3f} s of capture, "
                  f"{row['traces_counted_per_s']:.2f}/s counted, {expected:.2f} expected; "
                  f"skipped {row['skipped']}, dropped {row['dropped']}; pictures {row['pictures_published']} "
                  f"published, {row['pictures_received']} received ({row['pictures_received_per_s']:.2f}/s), "
                  f"{row['bytes_per_picture']:.0f} B each, {row['received_kB_per_s']:.0f} kB/s")
            if args.page_timing and a["pt"] and b["pt"]:
                print("    page main thread: " + ", ".join(
                    f"{k} {row[f'page_{k}_ms_per_s']:.1f} ms/s in {row[f'page_{k}_calls_per_s']:.1f} calls/s"
                    for k in a["pt"]))
            if args.save_pictures and pictures:
                out = Path(args.save_pictures)
                out.mkdir(parents=True, exist_ok=True)
                np.savez_compressed(out / f"{name}.npz", w=np.array([p[0] for p in pictures]),
                                    h=np.array([p[1] for p in pictures]),
                                    values=np.stack([p[2] for p in pictures]))
        if args.hidden:  # with the last case's settings
            a = await counts(cdp, res)
            await asyncio.sleep(args.seconds / 2)
            b = await counts(cdp, res)
            shown_rate = (b["all"] - a["all"]) / (b["t"] - a["t"]) / 1000.0
            await cdp.js(HIDE)
            await asyncio.sleep(1.0)
            a = await counts(cdp, res)
            await asyncio.sleep(args.seconds)
            b = await counts(cdp, res)
            dt = b["t"] - a["t"]
            hidden = {"case": "hidden", "shown_kB_per_s": shown_rate, "hidden_kB_per_s": (b["all"] - a["all"]) / dt / 1000.0,
                      "pictures_received_hidden": b["n"] - a["n"], "pictures_published_hidden": b["published"] - a["published"],
                      "traces_counted_hidden": b["e"]["records"] - a["e"]["records"]}
            n0 = b["n"]
            await cdp.js(SHOW)
            t0 = time.monotonic()
            while (await cdp.js("__persistCount.n")) == n0 and time.monotonic() - t0 < 5:
                await asyncio.sleep(0.01)
            hidden["first_picture_after_shown_ms"] = await cdp.js("__persistCount.last - __shownAt")
            results.append(hidden)
            print(f"hidden tab: {hidden['hidden_kB_per_s']:.0f} kB/s received ({shown_rate:.0f} kB/s shown); pictures "
                  f"{hidden['pictures_received_hidden']} received of {hidden['pictures_published_hidden']} published, "
                  f"{hidden['traces_counted_hidden']} traces counted meanwhile; shown again: the first picture after "
                  f"{hidden['first_picture_after_shown_ms']:.0f} ms")
        await cdp.js("document.getElementById('tone-toggle').click()")
        await cdp.js(f"{SET}('persist', 'off')")
        await asyncio.sleep(0.5)
        res.close()
        task.cancel()
        await ws.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--seconds", type=float, default=10.0, help="the measuring window per case")
    ap.add_argument("--warmup", type=float, default=3.0)
    ap.add_argument("--port", type=int, default=8797)
    ap.add_argument("--cdp-port", type=int, default=9374)
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--height", type=int, default=1000)
    ap.add_argument("--save-pictures", default=None, metavar="DIR")
    ap.add_argument("--page-timing", action="store_true", help="time the page's drawing of the scope and the picture")
    ap.add_argument("--hidden", action="store_true", help="then measure the page while it reports itself hidden")
    ap.add_argument("--json", default=None, help="write the results here")
    args = ap.parse_args()
    bindir = PR.engine_bin()
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    logs = Path(tempfile.mkdtemp(prefix="scm-persist-measure-"))
    elog, glog = open(logs / "engine.txt", "w"), open(logs / "gateway.txt", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared", "--processing", "raw"],
                           stdout=elog, stderr=subprocess.STDOUT)
    gw = edge = None
    results = []
    try:
        t0 = time.monotonic()
        while True:
            try:
                Engine("persist-measure-probe").connect().close()
                break
            except EngineGone:
                if eng.poll() is not None or time.monotonic() - t0 > 10:
                    raise RuntimeError("the engine did not start")
                time.sleep(0.2)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        args.cdp_port = PR.free_port(args.cdp_port)
        edge = subprocess.Popen([str(PR.EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
                                 "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                                 f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                                 f"--window-size={args.width},{args.height}", "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        asyncio.run(run(args, results))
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
            e = Engine("persist-measure-stop").connect()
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
        print(f"logs in {logs}")
    if args.json:
        Path(args.json).write_text(json.dumps(results, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
