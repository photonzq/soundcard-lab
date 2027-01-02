"""End-to-end check of the calibration (interfaces.md, Section 22) with the engine (shared input and output), the
gateway on its own port, and with --page the Calibration page in a headless Microsoft Edge with a fresh profile. It
plays a tone from the default output for a few seconds. It makes a calibration in the gateway's memory and never saves
one, so the calibration files in the data folder stay as they are; it does not change Windows' volume settings. Plain
checks, each printed with its value. Run it with the engine built from this tree (SCM_ENGINE_BIN, layout version 6).

  python frontend/checks/calibration_end_to_end_check.py [--port 8772] [--cdp-port 9232] [--page] [--out DIR]

What is checked:
  1. The state carries the calibration and each stream's Windows volume settings.
  2. The chain of Eq. (77) with stand-in DMM readings: a tone of known peak on output 1, read back on input 1 as the
     level sweep reads a tone; K_out = sqrt 2 V/a and K_in = V/x_rms as the state reports them; the volume warning off.
  3. The exports: the spectrum's CSV gains dBV and dBu columns, offset from its dBFS by 20 log10(K_in/sqrt 2), and
     names the calibration.
  4. The compensation in the engine: a curve (a 6 dB shelf above 3 kHz) given to input 1, the equaliser designed and
     loaded, the engine's filter slot set on input 1 alone, and the filtered ring against SciPy on the raw ring with
     the same equaliser designed here (information only: the gateway designs its own equaliser, which differs from
     this one at the rounding level, framework_plan.md, Section 36.7). The engine's
     equaliser measured from the rings in the third-octave bands inside the curve's range lies within twice the
     equaliser's tolerance of the one designed here, since each is within the tolerance of the same target.
  5. Off: the compensation off clears the slot.
  6. With --page: the Calibration page loads without script errors, shows a row per channel and the factors, and
     draws the target; a screenshot is kept.
"""
import argparse
import asyncio
import json
import math
import os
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
from scm_client import calibration as C  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone, StreamMapping, _text  # noqa: E402
import page_render_check as prc  # noqa: E402
from input_filter_end_to_end_check import copy, raw_breaks  # noqa: E402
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

    async def cal(self, **m):
        """A calibration request and its reply. The gateway handles one socket's messages in order and keeps only the
        last reply, so a request of a unique unknown action goes first: once its refusal shows, the next reply that
        differs from it is this request's."""
        self.nonce = getattr(self, "nonce", 0) + 1
        mark = f"sync-{self.nonce}"
        await self.send(type="calibration", action=mark)
        await self.wait(lambda: mark in (self.state["calibration"]["message"] or ""), 10, mark)
        await self.send(type="calibration", **m)
        ok = await self.wait(lambda: mark not in (self.state["calibration"]["message"] or mark), 30, m["action"])
        return ok, self.state["calibration"]["message"]

    async def pump(self):
        async for msg in self.ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m.get("type") == "state":
                    self.state = m
                elif m.get("type") == "calibration_view":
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


def entry(cal, kind, ch):
    return next((e for e in cal["outputs" if kind == "output" else "inputs"] if e["channel"] == ch), None)


async def run(args, out):
    url = f"http://127.0.0.1:{args.port}"
    async with ClientSession() as http:
        await prc.wait_for_page(http, url + "/calibration")
        ws = await http.ws_connect(url + "/ws")
        page = Page(ws)
        task = asyncio.create_task(page.pump())
        await page.send(type="views", scope=False, spectrum=True, spectrogram=False, calibration=True)
        ok = await page.wait(lambda: page.state["input"] is not None and page.state["output"] is not None and
                             "calibration" in page.state, 20, "input, output and calibration")
        check("1. the state carries the input, the output and the calibration", ok)
        if not ok:
            return
        fs = float(page.state["input"]["rate"])
        vin, vout = page.state["input"].get("volume") or {}, page.state["output"].get("volume") or {}
        check("1. each stream reports its Windows volume", bool(vin.get("known")) and bool(vout.get("known")),
              f"input {vin.get('db')} dB mute {vin.get('mute')}, output {vout.get('db')} dB mute {vout.get('mute')}")
        ok, msg = await page.cal(action="file", op="new", f_cal_hz=1000.0)
        check("a new calibration in memory", ok and msg == "a new calibration", msg)

        # ---- 2. the chain of Eq. (77) ----
        a = 10 ** (-20 / 20)
        ok, msg = await page.cal(action="tone", output=0, on=True, freq_hz=1000.0, dbfs=args.dbfs)
        check("2. the tone plays on output 1 at -20 dBFS", ok, msg)
        await asyncio.sleep(1.5)
        ok, msg = await page.cal(action="read", input=0, freq_hz=1000.0, seconds=1.0)
        r = page.state["calibration"]["reading"]
        got = ok and r is not None and r["input"] == 0 and abs(r["f1_hz"] - 1000.0) < 2.0
        check("2. the reading finds the tone on input 1", got, msg)
        if got:
            v_out, v_in = 0.1, 0.05  # stand-ins for the DMM's readings at the output and at the input
            ok, msg = await page.cal(action="set_output", output=0, v_dmm=v_out, a_fs=a)
            k_out = (entry(page.state["calibration"], "output", 0) or {}).get("k_v_per_fs")
            check("2. K_out = sqrt 2 V / a", ok and k_out is not None and abs(k_out - math.sqrt(2) * v_out / a) < 1e-12,
                  f"{k_out} V/FS, expected {math.sqrt(2) * v_out / a}")
            ok, msg = await page.cal(action="set_input", input=0, v_dmm=v_in)
            k_in = (entry(page.state["calibration"], "input", 0) or {}).get("k_v_per_fs")
            check("2. K_in = V / x_rms of the reading", ok and k_in is not None and
                  abs(k_in - v_in / r["x_rms_fs"]) < 1e-9 * k_in, f"{k_in} V/FS, x_rms {r['x_rms_fs']:.6g} FS")
            check("2. no volume warning right after the calibration", page.state["calibration"]["volume_ok"] is True,
                  page.state["calibration"]["volume_message"])
            # ---- 3. the exports ----
            await asyncio.sleep(0.5)
            text = await (await http.get(url + "/api/trace/spectrum.csv")).text()
            lines = text.splitlines()
            head = next((ln for ln in lines if ln.startswith("frequency_hz")), "")
            cols = head.split(",")
            ok = "ch1" in cols and "ch1_dBV" in cols and "ch1_dBu" in cols
            check("3. the spectrum's CSV has dBV and dBu columns for input 1", ok, head[:120])
            if ok and k_in:
                body = [ln.split(",") for ln in lines[lines.index(head) + 1:]]
                row = next(b for b in body if b[cols.index("ch1")] not in ("", "-300.0") and
                           float(b[cols.index("ch1")]) > -299)
                off = float(row[cols.index("ch1_dBV")]) - float(row[cols.index("ch1")])
                check("3. dBV = dBFS + 20 log10(K_in / sqrt 2)", abs(off - 20 * math.log10(k_in / math.sqrt(2))) < 1e-9,
                      f"offset {off:.6f} dB")
                check("3. the CSV names the calibration", "calibration (unsaved)" in lines[0] or
                      '"calibration"' in lines[2], lines[0][-80:])
        await page.cal(action="tone", output=0, on=False)

        # ---- 4. the compensation in the engine ----
        curve = "\n".join(f"{f:g} {6.0 / (1 + (3000.0 / f) ** 4):.6f}" for f in np.geomspace(20, 20000, 40))
        ok, msg = await page.cal(action="curve_csv", input=0, source="csv", file="shelf.csv", text=curve)
        check("4. a curve given to input 1", ok and "curve of 40 points" in msg, msg)
        ok, msg = await page.cal(action="compensation", on=True)
        check("4. the compensation on", ok and msg.startswith("compensation on"), msg)
        ok = await page.wait(lambda: page.state["filter"]["compensation"]["0"]["on"] and
                             page.state["filter"]["engine"]["0"]["set"], 10, "the equaliser in the engine's slot")
        comp = page.state["filter"]["compensation"].get("0", {})
        check("4. the state's filter.compensation and the engine's slot on input 1", ok,
              f"{comp.get('biquads')} biquads, within {comp.get('max_error_db')} dB")
        C_in = int(page.state["input"]["channels"])
        if C_in > 1:
            check("4. the other inputs' slots stay off", not any(page.state["filter"]["engine"][str(c)]["set"]
                                                                 for c in range(1, C_in)))
        await page.wait(lambda: page.state["filter"]["engine"]["0"]["settled"], 10, "settled")
        eng0 = page.state["filter"]["engine"]["0"]
        mapping = page.state["filter"]["mapping"]
        e = Engine("calibration-e2e").connect()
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
        pts = C.read_curve(curve)["points"]
        d = C.design_equaliser(pts, fs, 1000.0, "taper", None, 0.1, C.MAX_SECTIONS)
        # Information only, as item 4 of the description says: the two solvers part at the rounding level, so their
        # section counts may differ while both meet the tolerance (6 here and 5 in the gateway at 192 kHz,
        # framework_plan.md, Section 36.10); the bands below judge the engine's equaliser.
        print(f"INFO  4. the same equaliser designed here: {len(d['sos'])} biquads here, {comp.get('biquads')} in the "
              "gateway")
        if xr is None or yf is None:
            check("4. the rings still hold the frames from the start", False)
        else:
            # The engine keeps one start index for the whole filter, where its last change began; the gateway switches
            # the other inputs off after loading input 1, so input 1's filter was already running there and its state
            # at that index is not the steady state SciPy starts from. Two runs of one stable filter from different
            # states differ by a sum of the poles' powers, so the comparison starts once the largest pole radius r
            # has brought that below 1e-9 of it: r^k <= 1e-9.
            sos = d["sos"]
            r_max = max(float(np.max(np.abs(np.roots([1.0, s[4], s[5]])))) for s in sos)
            skip = min(int(math.ceil(math.log(1e-9) / math.log(r_max))) + 1, n // 2)
            ref, _ = signal.sosfilt(sos, xr[:, 0], zi=signal.sosfilt_zi(sos) * xr[0, 0])
            dev = np.abs(yf[:, 0] - ref)
            err = float(np.max(dev[skip:]))
            peak = float(np.max(np.abs(xr[:, 0])))
            tol = 1e-6 + 2e-7 * peak * max(1.0, float(np.max(np.abs(C.response(sos, np.geomspace(10, 0.45 * fs, 200),
                                                                               fs)))))
            detail = (f"{n - skip} frames from index {first + skip} ({skip} frames skipped for the starting state, "
                      f"largest pole radius {r_max:.4f}; difference before them {float(np.max(dev[:skip])):.3g}), "
                      f"largest error {err:.3g} (input peak {peak:.3g}), tolerance {tol:.3g}")
            # The gateway designs its own equaliser (a port of scipy's solver whose path parts from Python's at the
            # rounding level): the designs differ, mainly below the curve's range, where the curve has no points and
            # their error is not counted. The bands below judge it instead (framework_plan.md, Section 36.8).
            print(f"INFO  4. the filtered ring against SciPy with the equaliser designed here (the gateway designs its "
                  f"own): {detail}")
            # The engine's equaliser measured from the rings: in each third-octave band wholly inside the curve's
            # range, the filtered ring's power over the raw ring's, against the same band of the design made here.
            # Each design is within tol_db of one target at every point of its grid inside the range (interfaces.md,
            # Section 22.2), so their magnitudes differ there by at most 2 tol_db, and a band's power ratio, a mean of
            # |H|^2 weighted by the input's spectrum, keeps that bound; 0.01 dB is allowed for the measurement.
            tol_db = 0.1
            seg = min(16384, n - skip)  # the frames after the skip may be fewer than one segment
            fw, sxx = signal.welch(xr[skip:, 0], fs, nperseg=seg)
            _, syy = signal.welch(yf[skip:, 0], fs, nperseg=seg)
            hw2 = np.abs(C.response(sos, fw, fs)) ** 2
            worst_band, at_band, bands = 0.0, 0.0, 0
            for k in range(-20, 15):
                fc = 1000.0 * 2.0 ** (k / 3.0)
                lo_b, hi_b = fc * 2.0 ** (-1.0 / 6.0), fc * 2.0 ** (1.0 / 6.0)
                b = (fw >= lo_b) & (fw < hi_b)
                if lo_b < pts[0][0] or hi_b > pts[-1][0] or not b.any() or float(np.sum(sxx[b])) <= 0.0:
                    continue
                d_band = abs(10.0 * math.log10(float(np.sum(syy[b])) / float(np.sum(sxx[b]))) -
                             10.0 * math.log10(float(np.sum(hw2[b] * sxx[b])) / float(np.sum(sxx[b]))))
                bands += 1
                if d_band > worst_band:
                    worst_band, at_band = d_band, fc
            band_tol = 2.0 * tol_db + 0.01
            check("4. the engine's equaliser, measured from the rings in third-octave bands inside the curve's range, "
                  "against the one designed here", bands > 0 and worst_band <= band_tol,
                  f"{bands} bands, largest difference {worst_band:.4f} dB (band at {at_band:.0f} Hz), tolerance "
                  f"{band_tol:.2f} dB = twice the equaliser's tolerance + 0.01 dB for the measurement")
            h5k = abs(C.response(sos, [5000.0], fs)[0])
            check("4. the equaliser cuts the shelf: |H_eq(5 kHz)| near -6 dB + its value at 1 kHz",
                  abs(20 * math.log10(h5k) - (-(6.0 / (1 + (3000 / 5000) ** 4)) + 6.0 / (1 + 3 ** 4))) < 0.15,
                  f"{20 * math.log10(h5k):.3f} dB")
        raw.close()
        flt.close()
        e.close()

        # ---- 5. off ----
        ok, msg = await page.cal(action="compensation", on=False)
        ok = ok and await page.wait(lambda: not page.state["filter"]["engine"]["0"]["set"], 10, "off in the slot")
        check("5. the compensation off clears the engine's slot", ok, msg)

        # ---- 6. the page ----
        if args.page:
            await page.cal(action="compensation", on=True)
            targets = await (await http.get(f"http://127.0.0.1:{args.cdp_port}/json/list")).json()
            tgt = next(t for t in targets if t.get("type") == "page")
            cws = await http.ws_connect(tgt["webSocketDebuggerUrl"], max_msg_size=0)
            cdp = prc.Cdp(cws)
            ctask = asyncio.create_task(cdp.pump())
            for dom in ("Runtime", "Log", "Page"):
                await cdp.call(f"{dom}.enable")
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1500, height=1000, deviceScaleFactor=1,
                           mobile=False)
            await cdp.call("Page.navigate", url=url + "/calibration")
            await asyncio.sleep(3.0)
            rows = await cdp.js("document.getElementById('cal-inputs').rows.length")
            check("6. the page shows a row per input", rows == C_in, f"{rows} rows")
            k_text = await cdp.js("document.getElementById('cal-in-k-0').textContent")
            check("6. the page shows input 1's factor", "V/FS" in (k_text or ""), k_text)
            info = await cdp.js("document.getElementById('cal-plot-info').textContent")
            check("6. the page draws the target and the equaliser", "input 1" in (info or ""), info)
            links = await cdp.js("document.querySelectorAll('nav.page-links a').length")
            check("6. nine links in the header", links == 9, f"{links}")
            await cdp.shot(out / "calibration_page.png")
            check("6. no script errors on the page", not cdp.errors, "; ".join(cdp.errors[:3]))
            await page.cal(action="compensation", on=False)
            ctask.cancel()
            await cws.close()
        task.cancel()
        await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8772)
    ap.add_argument("--cdp-port", type=int, default=9232)
    ap.add_argument("--page", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--dbfs", type=float, default=-20.0, help="the reading tone's level (dBFS peak), step 2")
    args = ap.parse_args()
    bindir = prc.engine_bin()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-calibration-"))
    out.mkdir(parents=True, exist_ok=True)
    print(f"engine {bindir / programs.ENGINE}; logs and screenshots in {out}")
    elog, glog = open(out / "engine.txt", "w"), open(out / "gateway.txt", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT)
    gw = edge = None
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-"))
    try:
        t0 = time.monotonic()
        while True:
            try:
                probe = Engine("calibration-e2e-probe").connect()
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
                              stderr=subprocess.STDOUT, env=dict(os.environ))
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
            e = Engine("calibration-e2e-stop").connect()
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
