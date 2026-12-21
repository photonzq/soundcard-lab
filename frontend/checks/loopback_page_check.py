"""Loopback check through the program's pages in a headless browser, for an interface whose output 1 is cabled to
its inputs (interfaces.md, Section 17.6; framework_plan.md, the section on the loopback test setup). It starts the
engine as start.sh does (the first card in exclusive mode, or with --shared both streams through PipeWire) and the
gateway, opens the main page in a headless Chrome or Edge with a fresh profile, and there, as a user would:

  1. picks the interface in the Input and Output panels' Device lists, then the rate in their Rate lists;
  2. reads the panels' stream lines and the clipped samples' line;
  3. plays the Tone generator's tone (1 kHz, then each --high-freq) and reads the page's input levels and largest
     tones: the loop's gain on the inputs that output 1 reaches, the tone's frequency, the clipped samples; at 1 kHz
     also the measurements with the 7-term Blackman-Harris window, chosen in the FFT dialog, where an input that loops
     back digitally must show the THD+N of an ideal 24-bit tone;
  4. measures the offset with a half-second noise burst on output 1, checks it against both rings,
     opens the FRA page and runs a stepped-sine response from output 1 to input 1, unnormalised, and reads its gain,
     phase and signal-to-noise ratio from the page's result;
  5. saves a screenshot of the main page, the FRA page and the Generator page;
  6. picks the devices the engine started on again in the main page's Device lists (the computer's own sound card,
     or PipeWire's default with --shared), so that both choices are made from the page.

The browser's own dialogs ("Reopen it?") are answered yes. The engine, the gateway and the browser are stopped at the
end; the check refuses to start while another engine runs. Each check prints its value, the reference, the error and
the tolerance. Plays sound on the interface's outputs only.

    python frontend/checks/loopback_page_check.py [--device E2x2] [--rate 192000] [--port 8792] [--out DIR]
        [--tone-dbfs -10] [--high-freq 40000 80000] [--fra-dbfs -10] [--low 20] [--high 80000] [--points 31]
        [--min-loop-gain -40] [--shared]
    (SCM_ENGINE_BIN: the engine's folder; SCM_GATEWAY_BIN: the gateway program; SCM_BROWSER: the browser)"""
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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import page_render_check as prc  # noqa: E402
from end_to_end_check import FAILED, check, check_at_least, engine_bin  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client.engine import Engine, EngineGone, StreamMapping  # noqa: E402
from scm_client.reader import copy_range  # noqa: E402


def burst_offset(d, rate):
    """Independent whole-frame check using the full burst and no timestamp-based search window."""
    def recent(key):
        s = StreamMapping(d[key][0])
        try:
            end = s.write_count()
            data = copy_range(s, end - 2 * rate, end)
            if data is None:
                raise RuntimeError("could not read the burst from the stream")
            return end, data[:, 0].astype(float)
        finally:
            s.close()

    a, x = recent("out_key")
    b, y = recent("in_key")
    # Convolution with the time-reversed output. At zero lag the index is len(x)-1.
    n = 1 << (len(x) + len(y) - 2).bit_length()
    r = np.fft.irfft(np.fft.rfft(x[::-1], n) * np.fft.rfft(y, n), n)
    return b - a + int(np.argmax(np.abs(r))) - (len(x) - 1)


def sine_dbfs(rms):
    return 20 * math.log10(max(math.sqrt(2) * rms, 1e-12))


class Page:
    """The browser tab: evaluate in the page, wait for a condition there, save a screenshot."""

    def __init__(self, cdp, port):
        self.cdp, self.port = cdp, port

    async def js(self, expr):
        return await self.cdp.js(expr)

    async def until(self, expr, timeout, what):
        t0 = time.monotonic()
        while True:
            try:
                v = await self.cdp.js(expr)
            except Exception:
                v = None
            if v:
                return v
            if time.monotonic() - t0 > timeout:
                raise TimeoutError(f"{what} (waited {timeout} s for {expr})")
            await asyncio.sleep(0.25)

    async def open(self, path):
        await self.cdp.call("Page.navigate", url=f"http://127.0.0.1:{self.port}{path}")
        await asyncio.sleep(2.0)
        # the page's own confirmations ("Reopen it?", "Change it?") answered yes, as the user would
        await self.cdp.js("window.confirm = () => true; true")

    async def choose(self, select_id, value):
        """Set a list as the user does: its value, then the change event the page listens to."""
        return await self.cdp.js(
            f"(function () {{ const s = document.getElementById({json.dumps(select_id)}); "
            f"s.value = {json.dumps(str(value))}; s.dispatchEvent(new Event('change')); return s.value; }})()")

    async def shot(self, path):
        await self.cdp.shot(path)


async def set_band(page, lo, hi):
    """The Measurements panel's band, set in its fields as the user does; the page sends it on the change."""
    await page.js(f"(function () {{ for (const [id, v] of [['m-flo', {lo}], ['m-fhi', {hi}]]) {{ "
                  f"const e = document.getElementById(id); e.value = String(v); e.dispatchEvent(new Event('change')); }}"
                  f" return true; }})()")
    await page.until(f"state && state.measure && state.measure.f_lo === {lo} && state.measure.f_hi === {hi}", 10,
                     f"the band {lo} to {hi} Hz")


async def fresh_average(page, segments=8):
    """Restart averaging (the Spectrum panel's button), then wait for readouts of the new data: with averaging on
    (the Spectrum panel's Average), until the average holds `segments` segments or its target; without (the default,
    "none"), for two readouts after a second."""
    await page.js("document.getElementById('avg-restart').click(); true")
    if await page.js("state.spectrum.average") == "none":
        await asyncio.sleep(1.0)
        t0 = await page.js("lastReadoutAt")
        await page.until(f"lastReadoutAt > {t0}", 10, "a new readout")
        t1 = await page.js("lastReadoutAt")
        await page.until(f"lastReadoutAt > {t1}", 10, "a second new readout")
        return
    await asyncio.sleep(0.5)
    await page.until(f"lastReadout && lastReadout.segments >= Math.min({segments}, lastReadout.target || {segments})",
                     30, f"{segments} new segments")


async def set_window(page, kind):
    """The Spectrum panel's window, chosen in its FFT dialog as the user does (the window button, the dialog's Window
    list, Close); the page sends it on the change."""
    await page.js("document.getElementById('window-pick').click(); true")
    await page.until("document.getElementById('fft-dialog').open", 10, "the FFT dialog")
    await page.js(f"(function () {{ const s = document.getElementById('fft-window'); s.value = {json.dumps(kind)}; "
                  f"s.dispatchEvent(new Event('change')); document.getElementById('fft-close').click(); return true; }})()")
    await page.until(f"state && state.spectrum && state.spectrum.window === {json.dumps(kind)}", 10, f"the window {kind}")


async def levels(page, n=4):
    """The input levels of the next n states the page receives, per channel: rms (sine-referred dBFS), and peak dBFS."""
    rms, peak = None, None
    seen = await page.js("state && state.input ? JSON.stringify(state.input.levels) : ''")
    for _ in range(n):
        await page.until(f"state && state.input && JSON.stringify(state.input.levels) !== {json.dumps(seen)}", 10,
                         "a new state")
        seen = await page.js("JSON.stringify(state.input.levels)")
        lv = json.loads(seen)
        r = [x["rms"] for x in lv]
        p = [x["peak"] for x in lv]
        rms = [a * a for a in r] if rms is None else [s + a * a for s, a in zip(rms, r)]
        peak = p if peak is None else [max(a, b) for a, b in zip(peak, p)]
    return [sine_dbfs(math.sqrt(s / n)) for s in rms], [20 * math.log10(max(v, 1e-12)) for v in peak]


async def run(args, out):
    async with ClientSession() as http:
        await prc.wait_for_page(http, f"http://127.0.0.1:{args.port}/")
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
        cdp = prc.Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        for domain in ("Page", "Runtime", "Log", "Network"):
            await cdp.call(f"{domain}.enable")
        await cdp.call("Network.setCacheDisabled", cacheDisabled=True)
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1100, deviceScaleFactor=1, mobile=False)
        page = Page(cdp, args.port)
        word = args.device.lower()

        # ---- 1. the interface in the Device lists, then the rate in the Rate lists ---------------------------------
        print("main page: device and rate")
        await page.open("/")
        await page.until("state && state.devices && state.devices.inputs.length && state.devices.outputs.length", 20,
                         "the device lists")
        before = json.loads(await page.js("JSON.stringify({i: state.input && state.input.device, "
                                          "o: state.output && state.output.device})"))
        print(f"  started on: input {before['i']}, output {before['o']}")
        for sel, side in (("in-device", "input"), ("out-device", "output")):
            opt = await page.js(f"(function () {{ const o = [...document.getElementById('{sel}').options].find(x => "
                                f"x.text.toLowerCase().includes({json.dumps(word)})); return o ? o.value : ''; }})()")
            check(f"the {side} Device list offers the {args.device} (1 = yes)", float(bool(opt)), 1.0, 0)
            if not opt:
                return
            await page.choose(sel, opt)
            await page.until(f"state && state.{side} && state.{side}.device.toLowerCase().includes({json.dumps(word)}) "
                             f"&& state.{side}.share_mode === 'exclusive'", 30, f"the {side} on the {args.device}")
            print(f"  {side}: {await page.js(f'state.{side}.device')}, {await page.js(f'state.{side}.rate')} Hz")
        for sel, side in (("in-rate", "input"), ("out-rate", "output")):
            offered = await page.until(f"[...document.getElementById('{sel}').options].map(o => o.value).join(',')",
                                       10, f"the {side} Rate list")
            print(f"  {side} Rate list: {offered}")
            check(f"the {side} Rate list offers {args.rate} Hz (1 = yes)",
                  float(str(args.rate) in offered.split(",")), 1.0, 0)
            await page.choose(sel, args.rate)
            await page.until(f"state && state.{side} && state.{side}.rate === {args.rate}", 30,
                             f"the {side} at {args.rate} Hz")
        lines = json.loads(await page.js("JSON.stringify({i: document.getElementById('in-line').textContent, "
                                         "o: document.getElementById('out-line').textContent, "
                                         "c: document.getElementById('input-clips-text').textContent})"))
        print(f"  Input panel: {lines['i']}")
        print(f"  Output panel: {lines['o']}")
        check(f"the Input panel says {args.rate} Hz (1 = yes)", float(lines["i"].startswith(f"{args.rate} Hz")), 1.0, 0)
        check(f"the Output panel says {args.rate} Hz (1 = yes)", float(lines["o"].startswith(f"{args.rate} Hz")), 1.0, 0)
        chans = int(await page.js("state.input.channels"))

        # ---- 2. the tone: 1 kHz, then each high frequency ---------------------------------------------------------
        await page.until("state && state.spectrum && state.spectrum.bin_hz", 10, "the spectrum")
        await page.js("document.getElementById('fold-tone').open = true; true")
        await asyncio.sleep(1.0)
        off_rms, _ = await levels(page)
        tone_gain_1k = None  # input 1's loop gain with the 1 kHz tone, for the FRA's below
        print("  tone off, input rms per channel: " + ", ".join(f"{v:.1f}" for v in off_rms) + " dBFS")
        for k, f in enumerate([1000.0] + list(args.high_freq)):
            await page.js(f"(function () {{ for (const [id, v] of [['freq', {f}], ['level', {args.tone_dbfs}]]) {{ "
                          f"const e = document.getElementById(id); e.value = String(v); "
                          f"e.dispatchEvent(new Event('input')); e.dispatchEvent(new Event('change')); }} return true; }})()")
            if k == 0:
                await page.js("document.getElementById('tone-toggle').click(); true")
            await page.until(f"state.tone.on && Math.abs(state.tone.freq_hz - {f}) < 0.01", 10, f"the tone at {f} Hz")
            # the 1 kHz tone measured in the audio band, the others in the band up to 0.45 fs that holds them
            if k <= 1:
                await set_band(page, 20, 20000 if k == 0 else int(0.45 * args.rate))
            await asyncio.sleep(1.5)  # both buffers and the loop
            on_rms, on_peak = await levels(page)
            await fresh_average(page)  # no segment of the tone's start or of the tone before in the average
            peaks = json.loads(await page.js("JSON.stringify(lastReadout.peaks)"))
            shown = await page.js("document.getElementById('peaks').innerText")
            gains = [v - args.tone_dbfs for v in on_rms]
            heard = [c for c in range(chans) if on_rms[c] - off_rms[c] > 30]
            print(f"  tone {args.tone_dbfs} dBFS at {f:.0f} Hz on every output: input rms " +
                  ", ".join(f"{v:.1f}" for v in on_rms) + " dBFS; gain " + ", ".join(f"{g:+.1f}" for g in gains) + " dB")
            print("    the page's largest tones: " + " | ".join(shown.split("\n")))
            analog = [c for c in heard if c < 2]
            check(f"{f:.0f} Hz: the tone heard on the inputs output 1 reaches (count of inputs 1 and 2)",
                  len(analog), 2, 0)
            for c in analog:
                pk = next((p for p in peaks if p["channel"] == c), None)
                bin_hz = float(await page.js("state.spectrum.bin_hz"))
                check(f"{f:.0f} Hz: input {c + 1}'s largest tone is the tone (Hz, within two bins)",
                      pk["freq_hz"] if pk else -1.0, f, 2 * bin_hz)
                if k == 0:
                    # the interface's gains are set by hand and change between runs: any loop from
                    # --min-loop-gain up will do (the user's limit, -40 dB)
                    check_at_least(f"1 kHz: input {c + 1}'s loop gain (dB)", gains[c], args.min_loop_gain)
                    if c == 0:
                        tone_gain_1k = gains[c]
            check_at_least(f"{f:.0f} Hz: headroom at the input (dB below full scale at the peak)", -max(on_peak), 1.0)
            if k == 0:
                await page.js("document.getElementById('fold-measure') && (document.getElementById('fold-measure').open"
                              " = true); true")
                spec = await page.js("document.getElementById('m-spec').innerText")
                print("    the page's measurements:\n      " + "\n      ".join(spec.split("\n")[:14]))
                await page.shot(out / f"loopback_main_{args.rate}.png")
                # SciPy's flat-top window's sidelobes leave about -81 dB of THD+N on an ideal tone at -10 dBFS,
                # whatever its precision; the 7-term Blackman-Harris window leaves about -142 dB on one rounded to 24
                # bits and about -159 dB on one held in float32 (window_floor.py in the e2x2_rate scripts). With it,
                # an input that loops back digitally (one at the tone's level, beyond the two cabled ones) shows
                # whether the path adds substantial noise or distortion.
                window0 = await page.js("state.spectrum.window")  # the page's window, put back afterwards
                await set_window(page, "blackmanharris7")
                await fresh_average(page)
                ms = json.loads(await page.js("JSON.stringify(lastReadout.measurements.spectrum)"))

                def fmt(v, unit):
                    return f"{v:.1f} {unit}" if isinstance(v, (int, float)) else "-"
                print("    with the 7-term Blackman-Harris window, per channel: " + "; ".join(
                    f"THD+N {fmt(m.get('thdn_db'), 'dB')}, SNR {fmt(m.get('snr_db'), 'dB')}, "
                    f"noise {fmt(m.get('noise_dbfs'), 'dBFS')}" if m else "-" for m in ms))
                for c in range(2, chans):
                    if ms[c] and on_rms[c] > args.tone_dbfs - 1:
                        v = ms[c].get("thdn_db")
                        check_at_least(f"1 kHz, 7-term Blackman-Harris: input {c + 1}'s THD+N below the tone "
                                       f"(dB, a digital loop)", -v if isinstance(v, (int, float)) else 0.0, 120.0)
                await set_window(page, window0)
        await page.js("document.getElementById('tone-toggle').click(); true")
        await page.until("!state.tone.on", 10, "the tone off")
        clips = await page.js("document.getElementById('input-clips-text').textContent")
        print(f"  {clips}")
        check("no clipped samples on the page's input line (1 = 'Clipped samples 0')",
              float(clips == "Clipped samples 0"), 1.0, 0)

        # ---- 3. the frequency response on the FRA page --------------------------------------------------------------
        # Separate the noise burst from the last tone even in the full-ring check.
        await asyncio.sleep(2.0)
        await page.js("send({type:'delta', action:'measure', outputs:1, input:0, level_db:-24, seconds:0.5}); true")
        await page.until("state.delta && state.delta.source === 'measured' && !state.delta.stale", 10,
                         "a measured output-to-input offset")
        d = json.loads(await page.js("JSON.stringify(state.delta)"))
        print(f"  burst offset {d['frames']:.4f} frames, quality {d['quality']:.3f}, "
              f"{d['outside_ms']:.3f} ms beyond the timestamps")
        check("noise offset against full-ring correlation (frames)", d["frames"], burst_offset(d, args.rate), 0.51)
        print("FRA page: stepped sine from output 1 to input 1")
        await page.open("/fra")
        await page.until("deviceState && deviceState.input && deviceState.input.rate === " + str(args.rate) +
                         " && !document.getElementById('fra-start').disabled", 30, "the FRA page ready")
        await page.choose("fra-method", "stepped")
        await page.choose("fra-mode", "single")
        await page.choose("fra-response", "0")
        await page.js("(function () { const n = document.getElementById('fra-normalize'); if (n.checked) { "
                      "n.checked = false; n.dispatchEvent(new Event('change')); } return true; })()")
        for fid, v in (("fra-low", args.low), ("fra-high", args.high), ("fra-points", args.points),
                       ("fra-level", args.fra_dbfs)):
            await page.js(f"(function () {{ const e = document.getElementById('{fid}'); e.value = '{v}'; "
                          f"e.dispatchEvent(new Event('input')); e.dispatchEvent(new Event('change')); return true; }})()")
        mask = await page.js("outputMask()")
        check("the stimulus on output 1 alone (mask)", mask, 1, 0)
        run0 = await page.js("status.run")
        await page.js("document.getElementById('fra-start').click(); true")
        await page.until(f"status.run !== {run0} && (status.phase === 'complete' || status.phase === 'failed' || "
                         f"status.phase === 'cancelled')", 240, "the FRA run's end")
        phase = await page.js("status.phase")
        check("the FRA run completes (1 = yes)", float(phase == "complete"), 1.0, 0)
        await page.until("steppedResult && steppedResult.rows", 20, "the FRA result")
        res = json.loads(await page.js("JSON.stringify({rows: steppedResult.rows, rate: steppedResult.sample_rate, "
                                       "info: document.getElementById('fra-result-info').innerText})"))
        fr, gain, ph, snr = res["rows"][0], res["rows"][1], res["rows"][2], res["rows"][10]
        check("FRA pilot against the noise offset (frames)", await page.js("steppedResult.offset_frames"),
              d["frames"], 0.08)
        print(f"  result at {res['rate']} Hz: {res['info']}")
        for i in range(len(fr)):
            print(f"    {fr[i]:9.1f} Hz  gain {gain[i] if gain[i] is not None else float('nan'):7.2f} dB  phase "
                  f"{ph[i] if ph[i] is not None else float('nan'):8.2f} deg  SNR "
                  f"{snr[i] if snr[i] is not None else float('nan'):6.1f} dB")
        check("the result was measured at the rate chosen (Hz)", res["rate"], args.rate, 0)
        g1k = min(range(len(fr)), key=lambda i: abs(math.log(fr[i] / 1000.0)))
        check_at_least(f"FRA: the loop's gain near 1 kHz ({fr[g1k]:.0f} Hz, dB)", gain[g1k], args.min_loop_gain)
        if tone_gain_1k is not None:
            check(f"FRA: the loop's gain near 1 kHz against the 1 kHz tone's on input 1 (dB)", gain[g1k],
                  tone_gain_1k, 1.0)
        band = [i for i in range(len(fr)) if 100 <= fr[i] <= 20000 and gain[i] is not None]
        spread = max(gain[i] for i in band) - min(gain[i] for i in band)
        check("FRA: flat from 100 Hz to 20 kHz (largest minus smallest gain, dB)", spread, 0.0, 0.5)
        check_at_least("FRA: the smallest signal-to-noise ratio from 100 Hz to 20 kHz (dB)",
                       min(snr[i] for i in band if snr[i] is not None), 40.0)
        await page.shot(out / f"loopback_fra_{args.rate}.png")

        # ---- 4. the Generator page at the rate ---------------------------------------------------------------------
        await page.open("/generator")
        await page.until(f"state && state.output && state.output.rate === {args.rate}", 20, "the Generator page")
        await asyncio.sleep(1.0)
        await page.shot(out / f"loopback_generator_{args.rate}.png")
        c_in = json.loads(await page.js("JSON.stringify(state.input ? state.input.counters : null)")) or {}
        c_out = json.loads(await page.js("JSON.stringify(state.output ? state.output.counters : null)")) or {}
        print(f"  input counters: {c_in}")
        print(f"  output counters: {c_out}")
        check("no input gaps over the run (count)", c_in.get("gap_events", -1), 0, 0)
        check("no input discontinuities over the run (count)", c_in.get("discontinuities", -1), 0, 0)
        check("no output gaps over the run (count)", c_out.get("gap_events", -1), 0, 0)

        # ---- 5. back to the devices the engine started on (the computer's own, or PipeWire's) -----------------------
        print("main page: back to the devices the engine started on")
        await page.open("/")
        await page.until("state && state.devices && state.input && state.output", 20, "the main page")
        for sel, side, name in (("in-device", "input", before["i"]), ("out-device", "output", before["o"])):
            if not name:
                continue
            opt = await page.js(f"(function () {{ const o = [...document.getElementById('{sel}').options].find(x => "
                                f"x.text.toLowerCase().includes({json.dumps(name.lower())})); return o ? o.value : ''; }})()")
            check(f"the {side} Device list offers {name} (1 = yes)", float(bool(opt)), 1.0, 0)
            if not opt:
                continue
            await page.choose(sel, opt)
            await page.until(f"state && state.{side} && state.{side}.device === {json.dumps(name)} && "
                             f"state.{side}.rate > 0", 30, f"the {side} on {name}")
            print(f"  {side}: {await page.js(f'state.{side}.device')}, {await page.js(f'state.{side}.rate')} Hz")
            check(f"the {side} runs on {name} again (1 = yes)", 1.0, 1.0, 0)
        await asyncio.sleep(1.0)
        back_rms, _ = await levels(page, 2)
        print("  input rms per channel there: " + ", ".join(f"{v:.1f}" for v in back_rms) + " dBFS")
        check("no JavaScript errors in the pages (count)", len(cdp.errors), 0, 0)
        for e in cdp.errors[:5]:
            print("   ", e)
        task.cancel()
        await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="E2x2", help="a word of the interface's name in the Device lists")
    ap.add_argument("--rate", type=int, default=192000)
    ap.add_argument("--port", type=int, default=8792)
    ap.add_argument("--cdp", type=int, default=9392)
    ap.add_argument("--out", default="", help="the folder for the screenshots (default: the logs' folder)")
    ap.add_argument("--tone-dbfs", type=float, default=-10.0)
    ap.add_argument("--high-freq", type=float, nargs="*", default=[40000.0, 80000.0])
    ap.add_argument("--fra-dbfs", type=float, default=-10.0)
    ap.add_argument("--low", type=float, default=20.0)
    ap.add_argument("--high", type=float, default=80000.0)
    ap.add_argument("--points", type=int, default=31)
    ap.add_argument("--min-loop-gain", type=float, default=-40.0,
                    help="the smallest gain at 1 kHz that counts as the cabled loop (dB)")
    ap.add_argument("--shared", action="store_true", help="start the engine on PipeWire, as start.sh --shared")
    args = ap.parse_args()
    try:  # only one engine can run on a computer: never start a second one or stop another program's
        probe = Engine("loopback-page-probe").connect()
        pid = probe.pid
        probe.close()
        print(f"an engine is already running (process {pid}); not started.")
        sys.exit(2)
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    logs = Path(tempfile.mkdtemp(prefix="scm-loopback-page-"))
    out = Path(args.out) if args.out else logs
    out.mkdir(parents=True, exist_ok=True)
    bindir = engine_bin()
    print(f"engine {bindir / programs.ENGINE}; logs in {logs}; screenshots in {out}")
    elog, glog = open(logs / "engine.txt", "w"), open(logs / "gateway.txt", "w")
    eargs = ["--capture-shared", "--render-shared"] if args.shared else []
    eng = subprocess.Popen([str(bindir / programs.ENGINE)] + eargs, stdout=elog, stderr=subprocess.STDOUT)
    gw = browser = None
    profile = Path(tempfile.mkdtemp(prefix="scm-browser-"))
    try:
        t0 = time.monotonic()
        while True:
            pid = None
            try:
                p = Engine("loopback-page-wait").connect()
                pid = p.pid
                p.close()
            except (EngineGone, FileNotFoundError, ValueError, OSError):
                pass
            if pid == eng.pid:
                break
            if eng.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError(f"the engine did not start; see {logs / 'engine.txt'}")
            time.sleep(0.2)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        args.cdp = prc.free_port(args.cdp)
        browser = subprocess.Popen([str(prc.EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                                    "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                                    "--mute-audio", f"--remote-debugging-port={args.cdp}", f"--user-data-dir={profile}",
                                    "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        asyncio.run(run(args, out))
    finally:
        if browser is not None:
            browser.terminate()
            try:
                browser.wait(10)
            except subprocess.TimeoutExpired:
                browser.kill()
            prc.stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("loopback-page-stop").connect()
            if e.pid == eng.pid:
                print(f"engine: {e.command(L.CMD_SHUTDOWN)['reply']}")
            e.close()
            eng.wait(10)
        except Exception as ex:
            print(f"engine did not stop by command ({ex}); terminating it")
            eng.terminate()
        elog.close()
        glog.close()
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
