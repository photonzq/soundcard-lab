"""End-to-end check of the input filter (interfaces.md, Section 20): the engine with a shared input and no output, so
that nothing plays, the gateway on its own port, and with --page the Filters page in a headless Microsoft Edge with a
fresh profile. Plain checks, each printed with its value.

  python frontend/checks/input_filter_end_to_end_check.py [--port 8771] [--cdp-port 9231] [--page] [--out DIR]
                                                           [--capture-device N]

What is checked:
  1. A page's apply of the audio band (fourth-order Butterworth high-pass at 20 Hz, eighth-order low-pass at
     min(20 kHz, 0.45 f_s)) reaches the engine: the gateway reports it applied and the engine's filter slot reports it
     set, then settled, with the filtered stream's name.
  2. The filtered ring against SciPy on the raw ring: from the filter's start (or the first break of the raw input
     after it), sosfilt from the steady state of the first frame, per channel, within the rounding of 32-bit floats.
  3. The scope's result says it was computed from the filtered input (RESF_FILTERED).
  4. Off: the filtered ring equals the raw ring frame for frame after the off's break.
  5. With --page: the Filters page loads without script errors, shows the impulse response from the start, draws
     the applied filter and its readouts, follows a drag of the high-pass cursor with new plots during the drag, and a
     preset applied from the page reaches the engine; a screenshot is kept.
"""
import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from aiohttp import ClientSession, WSMsgType
from scipy import signal

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scm_client import programs  # noqa: E402
from scm_client import input_filter as IF  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone, StreamMapping, _text  # noqa: E402
from scm_client.results import ResultsMapping  # noqa: E402
import page_render_check as prc  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402

FAILED = []


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f": {detail}" if detail else ""))
    if not ok:
        FAILED.append(name)


class Page:
    def __init__(self, ws):
        self.ws = ws
        self.state = None
        self.views = []

    async def send(self, **m):
        await self.ws.send_str(json.dumps(m))

    async def pump(self):
        async for msg in self.ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m.get("type") == "state":
                    self.state = m
                elif m.get("type") == "filter_view":
                    self.views.append(m)

    async def wait(self, cond, timeout, what):
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            try:
                if cond():
                    return True
            except (KeyError, TypeError, AttributeError):
                pass
            await asyncio.sleep(0.05)
        print(f"  (timed out after {timeout} s waiting for {what})")
        return False


def copy(stream, first, end):
    """Frames [first, end) of a stream mapping, if the ring still holds them."""
    n = end - first
    w = stream.write_count()
    if first < w - stream.capacity + stream.largest_write or end > w:
        return None
    idx = np.arange(first, end) % stream.capacity
    return np.array(stream.samples[idx], dtype=np.float64)


def raw_breaks(stream, first, end):
    """Indices in (first, end) where the raw input breaks (gap, new session, discontinuity, silence)."""
    recs = np.array(stream.blocks)
    out = []
    for r in recs:
        a = int(r["first_index"])
        if first < a < end and int(r["flags"]) & L.BREAK_FLAGS:
            out.append(a)
    return sorted(out)


async def run(args, out):
    url = f"http://127.0.0.1:{args.port}"
    async with ClientSession() as http:
        await prc.wait_for_page(http, url + "/filters")
        ws = await http.ws_connect(url + "/ws")
        page = Page(ws)
        task = asyncio.create_task(page.pump())
        await page.send(type="views", scope=True, spectrum=True, spectrogram=False, filter=True)
        ok = await page.wait(lambda: page.state["input"] is not None and page.state["filter"] is not None, 20, "input")
        check("the gateway reports an input and the filter's state", ok)
        if not ok:
            return
        fs = float(page.state["input"]["rate"])
        C = int(page.state["input"]["channels"])
        cfg = {"highpass": {"on": True, "type": "butterworth", "order": 4, "corner_hz": 20.0},
               "lowpass": {"on": True, "type": "butterworth", "order": 8, "corner_hz": min(20000.0, 0.45 * fs)}}
        print(f"input: {fs:g} Hz, {C} channels")
        # ---- 1. apply ----
        await page.send(type="filter", action="apply", **cfg)
        ok = await page.wait(lambda: page.state["filter"]["active"] and "applied" in page.state["filter"]["message"],
                             10, "the filter applied")
        check("the gateway reports the filter applied", ok, page.state["filter"]["message"])
        ok = await page.wait(lambda: all(page.state["filter"]["engine"][str(c)]["set"] for c in range(C)), 5,
                             "the engine's slot")
        check("the engine's filter slot reports the filter set on every channel", ok)
        ok = await page.wait(lambda: page.state["filter"]["engine"]["0"]["settled"], 10, "settled")
        eng0 = page.state["filter"]["engine"]["0"]
        check("the engine's filter slot reports it settled", ok,
              f"start {eng0['start']}, settled at {eng0['settled_index']}, settle {eng0['settle_s']:.3f} s")
        mapping = page.state["filter"]["mapping"]
        check("the filtered stream's name", "-flt-" in mapping, mapping)
        # ---- 2. the filtered ring against SciPy ----
        e = Engine("filter-e2e").connect()
        st = e.state()
        slot = next(i for i in range(int(st["stream_count"])) if int(st["streams"][i]["in_use"]) and
                    int(st["streams"][i]["direction"]) == 0)
        raw = StreamMapping(_text(bytes(st["streams"][slot]["stream_mapping"])))
        flt = StreamMapping(mapping)
        start = int(eng0["start"])
        await asyncio.sleep(0.6)
        end = min(raw.write_count(), flt.write_count())
        brks = raw_breaks(raw, start, end)
        first = brks[-1] if brks and end - brks[-1] > int(0.2 * fs) else start
        n = min(end - first, int(2.0 * fs))
        xr, yf = copy(raw, first, first + n), copy(flt, first, first + n)
        if xr is None or yf is None:
            check("the rings still hold the frames from the filter's start", False)
        else:
            d = IF.design(cfg, fs)
            err = 0.0
            for c in range(C):
                ref, _ = signal.sosfilt(d["sos"], xr[:, c], zi=signal.sosfilt_zi(d["sos"]) * xr[0, c])
                err = max(err, float(np.max(np.abs(yf[:, c] - ref))))
            peak = float(np.max(np.abs(xr)))
            check("filtered ring against SciPy on the raw ring", err <= 1e-6 + 2e-7 * peak,
                  f"{n} frames from index {first} ({'after a break of the input' if first != start else 'from the start'}), "
                  f"largest error {err:.3g} (input peak {peak:.3g}), tolerance {1e-6 + 2e-7 * peak:.3g}")
        # ---- 3. the scope's result ----
        res = ResultsMapping(_text(bytes(st["results_mapping"])))
        r = None
        t0 = time.monotonic()
        while r is None and time.monotonic() - t0 < 5:
            r = res.read("scope")
            await asyncio.sleep(0.1)
        check("the scope's result is flagged as computed from the filtered input",
              r is not None and bool(r.flag_set & L.RESF_FILTERED), f"flags {r.flag_set if r is not None else None}")
        # ---- 4. off ----
        await page.send(type="filter", action="off")
        ok = await page.wait(lambda: not page.state["filter"]["active"], 10, "off")
        check("the gateway reports no filter", ok, page.state["filter"]["message"])
        ok = await page.wait(lambda: not page.state["filter"]["engine"]["0"]["set"], 5, "off in the slot")
        off_start = int(page.state["filter"]["engine"]["0"]["start"])
        await asyncio.sleep(0.5)
        end = min(raw.write_count(), flt.write_count())
        a, b = copy(raw, off_start, end), copy(flt, off_start, end)
        same = a is not None and b is not None and np.array_equal(a, b)
        check("after the off, the filtered ring equals the raw ring", ok and same,
              f"{end - off_start} frames from index {off_start}")
        res.close()
        raw.close()
        flt.close()
        e.close()
        # ---- 5. the page ----
        if args.page:
            targets = await (await http.get(f"http://127.0.0.1:{args.cdp_port}/json/list")).json()
            tgt = next(t for t in targets if t.get("type") == "page")
            cws = await http.ws_connect(tgt["webSocketDebuggerUrl"], max_msg_size=0)
            cdp = prc.Cdp(cws)
            ctask = asyncio.create_task(cdp.pump())
            for dom in ("Runtime", "Log", "Page"):
                await cdp.call(f"{dom}.enable")
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1500, height=1100, deviceScaleFactor=1,
                           mobile=False)
            await cdp.call("Page.navigate", url=url + "/filters")
            await asyncio.sleep(3.0)
            shown = await cdp.js("!document.getElementById('f-imp-panel').hidden && "
                                 "!document.getElementById('f-step-panel').hidden")
            check("the impulse and step responses are shown from the start", shown is True)
            await cdp.js("(function(){const p=document.getElementById('f-preset'); p.value='audio';"
                         " p.dispatchEvent(new Event('change')); return p.value;})()")
            await asyncio.sleep(2.0)
            text = await cdp.js("document.getElementById('f-readouts').textContent")
            check("the page shows readouts of the filter being edited", "Noise bandwidth" in (text or ""), text[:120] if text else "")
            # drag the high-pass cursor from its corner towards 80 Hz over about a second
            x0, y0, x1 = await cdp.js("(function(){const ax = freqAxis(), r = P.mag.canvas.getBoundingClientRect();"
                                      " const at = f => r.left + P.mag.m.l + ax.frac(f) * P.mag.pw;"
                                      " return [at(20), r.top + r.height / 2, at(80)];})()")
            n0 = await cdp.js("viewsReceived")
            await cdp.call("Input.dispatchMouseEvent", type="mousePressed", x=x0, y=y0, button="left", clickCount=1)
            steps = 12
            for k in range(1, steps + 1):
                await cdp.call("Input.dispatchMouseEvent", type="mouseMoved", x=x0 + (x1 - x0) * k / steps, y=y0,
                               button="left")
                await asyncio.sleep(0.09)
            n_during = await cdp.js("viewsReceived") - n0
            await cdp.call("Input.dispatchMouseEvent", type="mouseReleased", x=x1, y=y0, button="left", clickCount=1)
            await asyncio.sleep(0.8)
            corner = await cdp.js("parseFloat(document.getElementById('f-highpass-corner').value)")
            check("a drag of the high-pass cursor moves its corner", 60 <= corner <= 100, f"corner {corner} Hz")
            check("the plots follow the drag while it lasts", n_during >= 4,
                  f"{n_during} plot updates during a drag of about {steps * 0.09:.1f} s")
            last = await cdp.js("view && view.preview ? view.preview.cfg.highpass.corner_hz : null")
            check("the last plot is that of the final corner", last is not None and abs(last - corner) < 1e-6,
                  f"plotted {last} Hz, set {corner} Hz")
            await cdp.js("(function(){const p=document.getElementById('f-preset'); p.value='audio';"
                         " p.dispatchEvent(new Event('change')); return p.value;})()")
            await asyncio.sleep(1.0)
            await cdp.js("document.getElementById('f-apply').click(); true")
            ok = await page.wait(lambda: page.state["filter"]["active"], 10, "the page's apply")
            check("the page's Apply reaches the engine", ok, page.state["filter"]["message"])
            await asyncio.sleep(2.0)
            await cdp.shot(out / "filters_page.png")
            check("no script errors on the page", not cdp.errors, "; ".join(cdp.errors[:3]))
            await page.send(type="filter", action="off")
            await asyncio.sleep(1.0)
            ctask.cancel()
            await cws.close()
        task.cancel()
        await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8771)
    ap.add_argument("--cdp-port", type=int, default=9231)
    ap.add_argument("--page", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--capture-device", type=int, default=None)
    args = ap.parse_args()
    bindir = prc.engine_bin()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-filter-"))
    out.mkdir(parents=True, exist_ok=True)
    print(f"engine {bindir / programs.ENGINE}; logs and screenshots in {out}")
    elog, glog = open(out / "engine.txt", "w"), open(out / "gateway.txt", "w")
    eargs = ["--capture-shared", "--no-render"]
    if args.capture_device is not None:
        eargs += ["--capture-device", str(args.capture_device)]
    eng = subprocess.Popen([str(bindir / programs.ENGINE)] + eargs, stdout=elog, stderr=subprocess.STDOUT)
    gw = edge = None
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-"))
    try:
        t0 = time.monotonic()
        while True:
            try:
                probe = Engine("filter-e2e-probe").connect()
                pid = probe.pid
                probe.close()
                if pid == eng.pid:
                    break
            except EngineGone:
                pass
            if eng.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError("the engine did not start (or another engine is running)")
            time.sleep(0.2)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog,
                              stderr=subprocess.STDOUT)
        if args.page:
            args.cdp_port = prc.free_port(args.cdp_port)
            edge = subprocess.Popen([str(prc.EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
                                     "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                                     f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                                     "--window-size=1500,1000", "about:blank"],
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
            e = Engine("filter-e2e-stop").connect()
            print(f"engine: {e.command(L.CMD_SHUTDOWN)['reply']}")
            e.close()
            eng.wait(10)
        except Exception as ex:
            print(f"engine did not stop by command ({ex}); terminating it")
            eng.terminate()
        elog.close()
        glog.close()
        prc.stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
    print(f"{'all checks passed' if not FAILED else 'FAILED: ' + ', '.join(FAILED)}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
