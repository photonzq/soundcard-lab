"""Diagnostic of the harmonics from a synchronised sweep through the built-in speaker and microphone (framework_plan.md,
Section 43): whether the levels read are the device's harmonics or the measurement's noise floor. It starts the engine
(both streams shared; --raw asks Windows for the unprocessed input) and the gateway, plays a synchronised sweep through
the FRA page's message, fetches the impulse, and reads at each frequency, as the gateway does, the linear response's
band power P1(f), each harmonic's Pk(k f) from its window, and the band power of a window of the same length placed at
the end of the decay tail, where neither the response nor a harmonic lies: the noise floor in dBc of the same reading,
sqrt(Pn(k f) / P1(f)). It also runs the stepped sine at the same level for the stepped harmonics. It prints a table per
case.

    python sweepharm_live_diagnostic.py [--port 8782] [--dbfs -16] [--seconds 2] [--raw] [--tail 1] [--gateway]

Run from the repository root; the engine and gateway as the live checks find them (SCM_ENGINE_BIN, SCM_GATEWAY_BIN)."""
import argparse
import asyncio
import json
import math
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from aiohttp import ClientSession, WSMsgType

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / "frontend" / "checks"))
sys.path.insert(0, str(ROOT / "frontend"))
from gateway_cmd import gateway_command  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import layout as L_  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

LOW, HIGH = 100.0, 10000.0


def band_power(power, df, nu):
    lo, hi = nu * 2 ** (-1 / 48), nu * 2 ** (1 / 48)
    b0, b1 = int(math.ceil(lo / df)), int(math.floor(hi / df))
    if b1 - b0 + 1 >= 2:
        return float(np.mean(power[b0:b1 + 1]))
    return float(np.interp(nu / df, np.arange(len(power)), power))


def window_power(x, first, start, n, np_, nfft):
    seg = x[start - first:start - first + n].astype(float).copy()
    r = np.arange(np_)
    ramp = 0.5 - 0.5 * np.cos(np.pi * (r + 0.5) / np_)
    seg[:np_] *= ramp
    seg[n - np_:] *= ramp[::-1]
    return np.abs(np.fft.rfft(seg, nfft)) ** 2


async def run(args, port):
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                ws = await http.ws_connect(f"http://127.0.0.1:{port}/ws", max_msg_size=64 << 20)
                break
            except OSError:
                if time.monotonic() - t0 > 15:
                    raise
                await asyncio.sleep(0.3)
        msgs = []

        async def pump():
            async for m in ws:
                if m.type == WSMsgType.TEXT:
                    msgs.append(json.loads(m.data))
        task = asyncio.create_task(pump())
        await ws.send_str(json.dumps({"type": "views", "scope": False, "spectrum": False, "spectrogram": False, "fra": True}))
        await asyncio.sleep(2.0)

        async def start(method):
            n0 = len(msgs)
            await ws.send_str(json.dumps(dict(type="fra", action="start", method=method, output=0, outputs=1,
                                              response=0, reference=-1, normalize=False, low_hz=LOW, high_hz=HIGH,
                                              points=16, dbfs=args.dbfs, settle_ms=70, dwell_ms=240, sweep_s=args.seconds,
                                              tail_s=args.tail, excitation=0, order=15, repeats=4, trigger_level=0.05,
                                              filtered=False)))
            t = time.monotonic()
            run_id = None
            while time.monotonic() - t < 90:
                for m in msgs[n0:]:
                    if m.get("type") == "fra_reply" and m.get("action") == "start" and run_id is None:
                        if not m.get("ok"):
                            raise RuntimeError(f"{method} start refused: {m.get('message')}")
                        run_id = m.get("run")
                want = "fra_result" if method == "stepped" else "fra_harmonics"
                got = [m for m in msgs[n0:] if m.get("type") == want and m.get("run") == run_id and run_id is not None]
                done = any(m.get("type") == "fra_status" and m.get("run") == run_id and m.get("phase") == "complete"
                           for m in msgs[n0:])
                if got and done:  # the next run starts only once this one's status says complete
                    return got[-1], [m for m in msgs[n0:] if m.get("type") == "fra_impulse" and m.get("run") == run_id]
                await asyncio.sleep(0.2)
            raise TimeoutError(f"no {method} result")

        stepped, _ = await start("stepped")
        await asyncio.sleep(1.0)
        harm, imps = await start("impulse")
        imp = imps[-1]
        async with http.get(f"http://127.0.0.1:{port}/fra/impulse/{imp['run']}") as r:
            x = np.frombuffer(await r.read(), dtype="<f4")
        task.cancel()
        await ws.close()
    fs = imp["sample_rate"]
    first, end, peak = imp["first_frame"], imp["end_frame"], imp["peak_frame"]
    L = harm["rate_constant_s"]
    w, p = harm["window_ms"] / 1000, harm["pre_ms"] / 1000
    nw, np_ = round(w * fs), round(p * fs)
    n = nw + np_
    nfft = 1
    while nfft < max(2 * n, fs // 2):
        nfft *= 2
    df = fs / nfft
    p1 = window_power(x, first, peak - np_, n, np_, nfft)
    noise = window_power(x, first, end - n - 1, n, np_, nfft)  # the end of the decay tail
    pk = {k: window_power(x, first, peak - round(L * math.log(k) * fs) - np_, n, np_, nfft) for k in (2, 3)}
    rows = stepped["rows"]
    print(f"case: {args.seconds:g} s sweep, tail {args.tail:g} s, {args.dbfs:g} dBFS, "
          f"{'raw input' if args.raw else 'Windows input processing'}; L {L} s, window {1000 * (w + p):.1f} ms, "
          f"noise window from {1000 * (end - n - 1) / fs:.0f} ms")
    # --gateway: the gateway's own levels and floors from fra_harmonics (its noise window ends where the tail does)
    if args.gateway:
        f = np.array(harm["freq_hz"], dtype=float)
        lv = {hk["k"]: hk for hk in harm["harmonics"]}
        print(f"  the gateway's levels and floors (noise window from {harm.get('noise_from_ms')} ms)")
        print("     f (Hz)   HD2 step  HD2 sweep  floor@2f   HD3 step  HD3 sweep  floor@3f   (dBc)")
        for fi, h2s, h3s in zip(rows[0], rows[7], rows[8]):
            j = int(np.argmin(np.abs(np.log(f / fi))))
            out = [fi]
            for k, hs in ((2, h2s), (3, h3s)):
                d, n_ = lv[k]["dbc"][j], lv[k]["noise_dbc"][j]
                out += [hs if hs is not None else math.nan, d if d is not None else math.nan,
                        n_ if n_ is not None else math.nan]
            if all(math.isnan(v) for v in out[2::3]):
                continue
            print("   " + " ".join(f"{v:9.2f}" for v in out))
        return
    print("     f (Hz)   HD2 step  HD2 sweep  floor@2f   HD3 step  HD3 sweep  floor@3f   (dBc)")
    for fi, h2s, h3s in zip(rows[0], rows[7], rows[8]):
        if fi < 154 or fi > 3000:
            continue
        P1 = band_power(p1, df, fi)
        out = [fi]
        for k, hs in ((2, h2s), (3, h3s)):
            sweep = 10 * math.log10(band_power(pk[k], df, k * fi) / P1) if k * fi < HIGH else math.nan
            floor = 10 * math.log10(band_power(noise, df, k * fi) / P1) if k * fi < HIGH else math.nan
            out += [hs if hs is not None else math.nan, sweep, floor]
        print("   " + " ".join(f"{v:9.2f}" for v in out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8782)
    ap.add_argument("--dbfs", type=float, default=-16.0)
    ap.add_argument("--seconds", type=float, default=2.0)
    ap.add_argument("--tail", type=float, default=1.0)
    ap.add_argument("--raw", action="store_true")
    ap.add_argument("--gateway", action="store_true", help="print the gateway's own levels and floors")
    args = ap.parse_args()
    try:
        Engine("sweepharm-diag-probe").connect().close()
        print("an engine is already running; not started")
        return 2
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    logs = Path(tempfile.mkdtemp(prefix="scm-sweepharm-diag-"))
    elog, glog = open(logs / "engine.txt", "w"), open(logs / "gateway.txt", "w")
    cmd = [str(programs.engine_dir() / programs.ENGINE), "--capture-shared", "--render-shared"]
    if args.raw:
        cmd += ["--processing", "raw"]
    eng = subprocess.Popen(cmd, stdout=elog, stderr=subprocess.STDOUT)
    gw = None
    try:
        time.sleep(1.5)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        asyncio.run(run(args, args.port))
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("sweepharm-diag-stop").connect()
            if e.pid == eng.pid:
                e.command(L_.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except Exception:  # noqa: BLE001
            eng.terminate()
        elog.close()
        glog.close()
        print(f"logs in {logs}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
