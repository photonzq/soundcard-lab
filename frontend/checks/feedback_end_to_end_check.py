"""End-to-end check of the feedback path on real hardware (framework_plan.md, Section 24; interfaces.md, Section 16.6):
starts the engine (both streams in shared mode) and the gateway, acts as the page over the WebSocket, measures the
offset Delta from a noise burst, plays a tone, and checks a fast demodulator referenced to that tone and the
controller holding R by the tone's amplitude through the acoustic or cable path.

The loop: the controller sets the tone's peak amplitude u, the path from the output to the input scales it by a gain
G (FS rms received per FS peak played) and delays it by the loop time T, and the fast demodulator measures R = G u.
With a pure integral law u = u0 + k_i * integral(e dt), e = R_set - R, the loop gain is G k_i / s and crosses unity at

    f_c = G k_i / (2 pi)                                                                 (1)

The check measures G with the controller off, picks k_i for the crossover asked for (default 0.3 Hz, well below the
45-degree limit 45 / (360 T) of the plan's Eq. 42, about 0.9 Hz for T = 130 ms), steps the setpoint up by 6 dB and back,
and checks that R reaches each setpoint and that the amplitude follows u = R_set / G. A first-order loop settles to
within 10 % of a step in

    t_10 = ln(10) / (2 pi f_c)                                                           (2)

(1.2 s at 0.3 Hz) plus the loop time; the check allows four times that. It then checks the controller's hold (the
fast demodulator switched off: held, the amplitude kept) and that switching the controller off keeps the last amplitude.

Without an accepted offset the fast demodulator takes a fixed oscillator at the tone's frequency instead of the tone's
reference (R does not depend on the phase), and the loop time of earlier room measurements, 130 ms, is assumed.

Plays a noise burst (0.5 s at -20 dBFS unless set) and a tone of about 25 s at -30 dBFS (at most -14 dBFS while the controller
acts, its upper limit) through the default output. Refuses to start while another engine runs, and stops only the
engine it started. Each check prints its value, the reference, the error and the tolerance.

    python frontend/checks/feedback_end_to_end_check.py [--port 8775] [--freq 1500] [--dbfs -30] [--fc 0.3]"""
import argparse
import asyncio
import json
import math
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, WSMsgType

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from end_to_end_check import FAILED, check, check_at_least, engine_bin  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402

OUT_MAX = 10 ** (-14 / 20)  # the controller's upper limit on the tone's peak amplitude: -14 dBFS


def check_at_most(name, value, limit):
    ok = value <= limit
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.4g}, at most {limit:.4g}")


class Page:
    def __init__(self, ws):
        self.ws, self.state, self.states, self.snap, self.snaps = ws, None, 0, None, 0

    async def pump(self):
        async for msg in self.ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m["type"] == "state":
                    self.state = m
                    self.states += 1
                elif m["type"] == "lockin":
                    self.snap = m
                    self.snaps += 1

    async def send(self, **m):
        await self.ws.send_str(json.dumps(m))

    async def until(self, cond, timeout, what):
        t0 = time.monotonic()
        while not cond():
            if time.monotonic() - t0 > timeout:
                raise TimeoutError(what)
            await asyncio.sleep(0.02)

    async def lockin_after(self, **m):
        """Send a lock-in action and return the gateway's message about it: the message of the first state after the
        action (two settings in a row can give the same message, so a change of the text is not waited for)."""
        old, n0, t0 = self.state["lockin"]["message"], self.states, time.monotonic()
        await self.send(type="lockin", **m)
        await self.until(lambda: self.state["lockin"]["message"] != old or
                         (self.states > n0 and time.monotonic() - t0 > 0.5), 5, "lock-in reply")
        return self.state["lockin"]["message"]

    async def record(self, seconds):
        """The fast demodulator 1 and controller records of every snapshot for `seconds` (about ten a second)."""
        out, n0, t0 = [], self.snaps, time.monotonic()
        while time.monotonic() - t0 < seconds:
            await self.until(lambda: self.snaps > n0, 2, "snapshot")
            n0 = self.snaps
            out.append((time.monotonic() - t0, self.snap["fast"][0], self.snap["ctl"]))
        return out


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


async def step(page, setpoint, ki, args, label):
    """Set the controller to `setpoint` and follow it; returns (time to within 10 %, mean R and amplitude over the
    last second)."""
    msg = await page.lockin_after(action="ctl_set", settings={
        "demod": 0, "quantity": "r", "actuator": "amplitude", "tone": 0, "setpoint": setpoint, "kp": 0.0, "ki": ki,
        "out_min": 0.0, "out_max": OUT_MAX, "slew": 0.0})
    print(f"  {label}: setpoint {setpoint:.4e} FS rms; gateway: {msg}")
    rec = await page.record(args.follow)
    t10 = next((t for t, f, c in rec if f["valid"] and abs(f["r"] - setpoint) <= 0.1 * setpoint
                and all(abs(f2["r"] - setpoint) <= 0.1 * setpoint for t2, f2, c2 in rec if t2 >= t and t2 <= t + 0.5)),
               float("inf"))
    last = [(f, c) for t, f, c in rec if t >= args.follow - 1.0]
    r_end = mean([f["r"] for f, c in last])
    u_end = mean([c["output"] for f, c in last])
    acting = all(c["acting"] for f, c in last)
    limited = any(c["limited"] for f, c in last)
    print(f"  {label}: within 10 % after {t10:.2f} s; last second: R {r_end:.4e}, amplitude {u_end:.4e} FS peak, "
          f"acting {acting}, at a limit {limited}")
    return t10, r_end, u_end, acting, limited, rec


async def run(args):
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                ws = await http.ws_connect(f"http://127.0.0.1:{args.port}/ws")
                break
            except OSError:
                if time.monotonic() - t0 > 15:
                    raise
                await asyncio.sleep(0.2)
        page = Page(ws)
        task = asyncio.create_task(page.pump())
        await page.send(type="views", scope=False, spectrum=False, spectrogram=False, lockin=True)
        await page.until(lambda: page.state is not None and page.state["engine_live"] and page.state["input"]
                         and page.state["output"], 20, "engine live with both streams")

        print("offset Delta from a noise burst")
        n0 = page.states
        await page.send(type="delta", action="measure", level_db=args.delta_dbfs, seconds=args.delta_seconds,
                        outputs=0, input=0)
        await page.until(lambda: page.states > n0 and page.state["delta"]["measuring"], 5, "measuring")
        await page.until(lambda: not page.state["delta"]["measuring"], 30, "measurement done")
        d = page.state["delta"]
        print(f"  {d['message']}")
        # Without an accepted offset the fast demodulator takes a fixed oscillator at the tone's frequency: R does not
        # depend on the phase, and output and input share one clock here, so R is the same; only the generator
        # reference needs Delta.
        ref = "generator" if d["source"] == "measured" else "oscillator"
        print(f"  offset {'accepted' if ref == 'generator' else 'not accepted'}: the fast demodulator uses the {ref} "
              "reference")
        if d.get("loop_ms") is None:
            print("  no loop estimate without a measurement: 130 ms assumed (earlier room measurements, 128 to 134 ms)")
            d = dict(d, loop_ms=130.0, crossover_hz=45.0 / (360.0 * 0.130))
        loop_s = d["loop_ms"] * 1e-3
        print(f"  loop {d['loop_ms']:.1f} ms; Eq. 42 crossover limit {d['crossover_hz']:.3f} Hz; asked for {args.fc} Hz")
        check_at_most("crossover asked for against the 45-degree limit (Hz)", args.fc, d["crossover_hz"])

        a0 = 10 ** (args.dbfs / 20)
        print(f"tone {args.freq} Hz at {args.dbfs} dBFS ({a0:.4e} FS peak) on output 1")
        await page.send(type="tone", on=True, freq_hz=args.freq, dbfs=args.dbfs, channels=0xFFFFFFFF)
        await page.until(lambda: page.state["tone"]["on"], 5, "tone on")

        print(f"fast demodulator 1 on input 1, {ref} reference at {args.freq} Hz, a one-period mean and one section of 20 ms (poles 2)")
        msg = await page.lockin_after(action="fast_set", index=0, settings={
            "input": 0, "ref": ref, "tone": 0, "freq_hz": args.freq, "harmonic": 1, "phase_deg": 0.0, "poles": 2,
            "tau": 0.02})
        print(f"  gateway: {msg}")
        await page.until(lambda: page.snap is not None and page.snap["fast"][0]["valid"], 5, "fast output valid")
        await asyncio.sleep(1.0)  # past the room's settling and the filter's
        rec = await page.record(2.0)
        r0 = mean([f["r"] for t, f, c in rec])
        sd = math.sqrt(mean([(f["r"] - r0) ** 2 for t, f, c in rec]))
        check("fast demodulator 1 valid throughout (1 = yes)", float(all(f["valid"] for t, f, c in rec)), 1.0, 0)
        # the snapshot's reference frequency: 0 for a tone reference, the oscillator's frequency otherwise
        check("fast demodulator 1 reference frequency in the snapshot (Hz)", rec[-1][1]["ref_hz"],
              0.0 if ref == "generator" else args.freq, 1e-6)
        g = r0 / a0
        print(f"  R {r0:.4e} FS rms (standard deviation {sd:.2e}, {100 * sd / r0:.1f} %); path gain G {g:.4e} "
              f"FS rms per FS peak ({20 * math.log10(g):.1f} dB)")
        check_at_least("signal over its own spread (R / standard deviation)", r0 / sd if sd > 0 else 1e9, 5.0)

        ki = 2 * math.pi * args.fc / g  # Eq. (1)
        t10 = math.log(10) / (2 * math.pi * args.fc)  # Eq. (2)
        print(f"controller: R by the tone's amplitude, k_i = 2 pi f_c / G = {ki:.4g} per s, expected t_10 "
              f"{t10:.2f} s + loop {loop_s:.2f} s")
        up = 2.0 * r0  # +6 dB
        if up / g > OUT_MAX:
            print(f"  the step would need {up / g:.3f} FS peak, above the limit {OUT_MAX:.3f}: check skipped")
            check("step within the amplitude limit (1 = yes)", 0.0, 1.0, 0)
        else:
            t_up, r_up, u_up, acting, limited, _ = await step(page, up, ki, args, "step up 6 dB")
            check("step up: acting at the end (1 = yes)", float(acting), 1.0, 0)
            check("step up: R holds the setpoint, last second (FS rms)", r_up, up, args.rtol * up)
            check("step up: amplitude = setpoint / G (FS peak)", u_up, up / g, args.utol * up / g)
            check_at_most("step up: time to within 10 % (s)", t_up, 4 * (t10 + loop_s))
            t_dn, r_dn, u_dn, acting, limited, _ = await step(page, r0, ki, args, "step back down")
            check("step down: R holds the setpoint, last second (FS rms)", r_dn, r0, args.rtol * r0)
            check("step down: amplitude back near the tone's level (FS peak)", u_dn, a0, args.utol * a0)
            check_at_most("step down: time to within 10 % (s)", t_dn, 4 * (t10 + loop_s))

            print("hold: fast demodulator 1 off while the controller is on")
            u_before = page.snap["ctl"]["output"]
            await page.lockin_after(action="fast_off", index=0)
            rec = await page.record(1.5)
            held = [c for t, f, c in rec if t >= 0.5]
            check("held while the fast output is not valid (1 = yes)", float(all(c["held"] for c in held)), 1.0, 0)
            check("amplitude kept while held (FS peak)", mean([c["output"] for c in held]), u_before, 0.02 * u_before)

            print("controller off: the tone keeps the last amplitude")
            await page.lockin_after(action="fast_set", index=0, settings={"tau": 0.02, "poles": 2})
            await page.until(lambda: page.snap["fast"][0]["valid"], 5, "fast output valid again")
            await asyncio.sleep(1.0)
            u_last = page.snap["ctl"]["output"]
            await page.lockin_after(action="ctl_off")
            rec = await page.record(1.0)
            check("controller off (1 = off)", float(not rec[-1][2]["on"]), 1.0, 0)
            applied = page.state["tone"]["applied_dbfs"]
            print(f"  last amplitude {u_last:.4e} FS peak ({20 * math.log10(u_last):.2f} dBFS); the tone's state "
                  f"says {applied}")
            r_off = mean([f["r"] for t, f, c in rec])
            check("R stays at the last setpoint with the controller off (FS rms)", r_off, r0, args.rtol * r0)

        await page.lockin_after(action="ctl_off")
        await page.lockin_after(action="fast_off", index=0)
        await page.send(type="tone", on=False)
        await asyncio.sleep(0.3)
        task.cancel()
        await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8775)
    ap.add_argument("--freq", type=float, default=1500.0)
    ap.add_argument("--dbfs", type=float, default=-30.0)
    ap.add_argument("--fc", type=float, default=0.3, help="crossover of the loop (Hz), Eq. (1)")
    ap.add_argument("--delta-dbfs", type=float, default=-20.0, help="level of the noise burst for Delta (dBFS)")
    ap.add_argument("--delta-seconds", type=float, default=0.5, help="length of the noise burst for Delta (s)")
    ap.add_argument("--follow", type=float, default=6.0, help="seconds followed after each setpoint step")
    ap.add_argument("--rtol", type=float, default=0.10, help="tolerance on R against the setpoint, relative")
    ap.add_argument("--utol", type=float, default=0.25, help="tolerance on the amplitude, relative")
    args = ap.parse_args()
    bindir = engine_bin()
    try:  # only one engine can run on a computer: never start a second one or stop another program's
        probe = Engine("feedback-check-probe")
        probe.connect()
        pid = probe.pid
        probe.close()
        print(f"an engine is already running (process {pid}); not started. Run this check when no engine runs.")
        sys.exit(2)
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    logs = Path(tempfile.mkdtemp(prefix="scm-feedback-check-"))
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared"],
                           stdout=open(logs / "engine.log", "w"), stderr=subprocess.STDOUT)
    gw = None
    try:
        time.sleep(1.5)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)],
                              stdout=open(logs / "gateway.log", "w"), stderr=subprocess.STDOUT)
        asyncio.run(run(args))
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("feedback-check-stop")
            e.connect()
            if e.pid == eng.pid:  # SHUTDOWN only to the engine this check started
                e.command(L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except (EngineGone, FileNotFoundError, ValueError, OSError, subprocess.TimeoutExpired):
            if eng.poll() is None:
                eng.kill()
        print("logs in", logs)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
