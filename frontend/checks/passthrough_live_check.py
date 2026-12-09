"""Live check of the pass-through on this computer's interface (framework_plan.md, Section 30; interfaces.md, Section
23): starts the engine, plays input 1 on the outputs through a pass-through source at a low gain, and checks and
measures:

- the state reaches "playing" after the one-second measurement, with the offset L and the least offset;
- the output ring equals the gain times the input ring L frames earlier, frame by frame (exactly, in float32);
- no missing frames and a headroom that does not drift over the run (one clock for the input and the output);
- the offset Delta of Eq. (14) from a noise burst (coarse from the time stamps, fine from the cross-correlation), so
  that the latency from input jack to output jack is D / fs with D = L + Delta (Eq. 84), compared with Eq. (83) with
  the queue T_q and the part beyond the time stamps T_x measured in the same run.

Through the built-in loudspeaker and microphone the pass-through closes a loop through the air; at the default gain of
-20 dB and a coupling of about -23 dB (Section 30.4) the loop gain is about -43 dB, far from howling. Plays a noise
burst of 0.6 s at -20 dBFS rms and the room's sound played back at -20 dB for about 15 s. Refuses to start while
another engine runs, and stops only the engine it started. Each check prints its value, the reference, the error and
the tolerance.

    python frontend/checks/passthrough_live_check.py [--mode shared|exclusive-event|exclusive-timer] [--buffer-ms 10]
        [--gain-db -20] [--seconds 12] [--margin-ms 2]"""
import argparse
import math
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from end_to_end_check import FAILED, check, engine_bin  # noqa: E402
from scm_client import delta as DL  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine  # noqa: E402
from scm_client.reader import copy_range  # noqa: E402


def engine_running():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq engine.exe"], capture_output=True, text=True).stdout
    return "engine.exe" in out


def slots(e):
    st = e.state()
    found = {}
    for i in range(int(st["stream_count"])):
        s = st["streams"][i]
        if int(s["in_use"]):
            found["input" if int(s["direction"]) == 0 else "output"] = (i, s)
    return found


def ok(r):
    return r["status"] == L.CS_DONE and r["result_code"] == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="shared", choices=("shared", "exclusive-event", "exclusive-timer"),
                    help="both streams shared (default), or exclusive and event- or timer-driven")
    ap.add_argument("--buffer-ms", type=float, default=10.0, help="the buffer in exclusive mode")
    ap.add_argument("--gain-db", type=float, default=-20.0)
    ap.add_argument("--seconds", type=float, default=12.0, help="seconds followed after the offset is chosen")
    ap.add_argument("--margin-ms", type=float, default=2.0)
    ap.add_argument("--ring", type=int, default=1, help="0 filtered, 1 raw")
    args = ap.parse_args()
    if engine_running():
        print("another engine runs; not starting")
        return 2
    bindir = engine_bin()
    mode = {"shared": ["--capture-shared", "--render-shared"],
            "exclusive-event": ["--event", "--buffer-ms", str(args.buffer_ms)],
            "exclusive-timer": ["--timer", "--buffer-ms", str(args.buffer_ms)]}[args.mode]
    eng = subprocess.Popen([str(bindir / "engine.exe")] + mode, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    e = None
    try:
        t0 = time.monotonic()
        while True:
            try:
                e = Engine("pass-live-check")
                e.connect()
                break
            except Exception:
                if time.monotonic() - t0 > 15 or eng.poll() is not None:
                    raise
                time.sleep(0.3)
        time.sleep(1.0)
        sl = slots(e)
        (i_in, s_in), (i_out, s_out) = sl["input"], sl["output"]
        rate = float(s_out["sample_rate"])
        ins, outs = e.stream(i_in), e.stream(i_out)
        print(f"input: {bytes(s_in['device_name']).split(b'\\0')[0].decode(errors='replace')}, "
              f"output: {bytes(s_out['device_name']).split(b'\\0')[0].decode(errors='replace')}, {rate:.0f} Hz, "
              f"{args.mode}; buffers {int(s_in['buffer_frames'])} and "
              f"{int(s_out['buffer_frames'])} frames")
        gain = 10.0 ** (args.gain_db / 20.0)
        r = e.command(L.CMD_PASS_SET, args=(args.margin_ms / 1000.0, 0.0, 0.0))
        check("code 44 accepted (1 = yes)", float(ok(r)), 1.0, 0)
        r = e.command(L.CMD_SOURCE_SET, target=0, args=(0.0, gain, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
                      iargs=(L.SOURCE_KINDS["pass"] + 256 * args.ring, 0, 0, 0))
        check("pass-through source started (1 = yes)", float(ok(r)), 1.0, 0)
        print(f"  reply: {r['reply']}")
        # follow the state until it plays
        t0, first_playing = time.monotonic(), None
        while time.monotonic() - t0 < 5.0:
            r = e.command(L.CMD_PASS_STATUS, target=0)
            if int(r["results"][0]) == 2:
                first_playing = time.monotonic() - t0
                break
            time.sleep(0.05)
        check("state playing within 5 s (1 = yes)", float(first_playing is not None), 1.0, 0)
        if first_playing is None:
            return 1
        print(f"  playing {first_playing:.2f} s after the source started (the measurement takes 1 s)")
        # a noise burst for Delta, while the pass-through plays
        burst_s = 0.6
        r = e.command(L.CMD_SOURCE_SET, target=1, args=(0.0, 10.0 ** (-20.0 / 20.0) / math.sqrt(2.0), 0.0, 0.0, 0.0,
                                                        0.0, 0.0, 0.0),
                      iargs=(L.SOURCE_KINDS["white"] + 256 * 1, 0, 7, 0))
        burst_start = int(r["results"][0])
        time.sleep(burst_s)
        e.command(L.CMD_SOURCE_OFF, target=1)
        time.sleep(0.5)
        coarse = DL.coarse_offset(outs, ins, rate)
        if coarse is None:  # no time-stamped record on one side: search +-1 s around 0 instead (no T_x then)
            print("  no coarse offset from the time stamps; the fine search spans +-1 s")
            fine = DL.fine_offset(outs, ins, 0, 0, burst_start, int(burst_s * rate), 0.0, int(rate), 48)
        else:
            fine = DL.fine_offset(outs, ins, 0, 0, burst_start, int(burst_s * rate), coarse, 4800, 48)
        t_q = DL.output_queue(outs, rate)
        check("offset Delta found from the burst (1 = yes)", float(fine is not None), 1.0, 0)
        # follow the pass-through
        t_end = time.monotonic() + args.seconds
        heads, drifts = [], []
        while time.monotonic() < t_end:
            r0 = e.command(L.CMD_PASS_STATUS, target=0)
            r1 = e.command(L.CMD_PASS_STATUS, target=1)
            heads.append(r1["results"][1])
            drifts.append(r1["results"][3])
            time.sleep(0.25)
        Lf, missing = int(r0["results"][1]), int(r0["results"][3])
        least, hmin = int(r1["results"][0]), r1["results"][2]
        m = int(round(args.margin_ms * rate / 1000.0))
        check("L = least offset + margin (frames)", float(Lf), float(least + m), 0)
        check("no missing frames over the run (frames)", float(missing), 0.0, 0)
        check("drift of the headroom within the margin (largest |drift|, frames)", float(max(abs(d) for d in drifts)),
              0.0, float(m))
        print(f"  headroom {min(heads) / rate * 1e3:.2f} to {max(heads) / rate * 1e3:.2f} ms, smallest since L was "
              f"chosen {hmin / rate * 1e3:.2f} ms")
        # the output is the gain times the input L frames earlier, frame by frame
        w_out = outs.write_count()
        a, b = w_out - int(2.0 * rate), w_out - int(0.2 * rate)
        y = copy_range(outs, a, b)
        x = copy_range(ins, a - Lf, b - Lf)
        ref = (gain * x[:, 0].astype(np.float64)).astype(np.float32)
        diff = np.abs(y[:, 0] - ref)
        check("output = gain x input(n - L), frames that differ over 1.8 s", float(np.count_nonzero(diff)), 0.0, 0)
        print(f"  largest |output| {np.max(np.abs(y[:, 0])):.3g} FS, largest difference {np.max(diff):.3g}")
        # the latency
        if fine is not None:
            delta = fine["delta"]
            D = Lf + delta
            print(f"  Delta {delta:.2f} frames (coarse {coarse if coarse is None else round(coarse, 2)}), "
                  f"peak ratio {fine['ratio']:.1f}")
            if coarse is None or t_q is None:
                t_q, t_x = float("nan"), float("nan")
            else:
                t_x = (delta - coarse) / rate
            print(f"  T_q {t_q * 1e3:.1f} ms, T_x {t_x * 1e3:.1f} ms, T_q + T_x {(t_q + t_x) * 1e3:.1f} ms")
            print(f"  L {Lf} frames, D = L + Delta = {D:.1f} frames = {D / rate * 1e3:.1f} ms from input jack to "
                  f"output jack (the acoustic path, ~0.15 ms, included in Delta)")
            rest = D / rate - (t_q + t_x)
            print(f"  D / fs - (T_q + T_x) = {rest * 1e3:.1f} ms: the capture latency L_c, the wait for the render pass "
                  f"T_r and the margin {args.margin_ms:.1f} ms, as their largest values over the measuring second")
            e.command(L.CMD_DELTA_SET, args=(delta,))
            r = e.command(L.CMD_PASS_STATUS, target=0)
            check("D reported by code 45 once Delta is set (frames)", float(r["results"][2]), float(D), 1e-6)
        e.command(L.CMD_SOURCE_OFF, target=0)
    finally:
        if e is not None:
            try:
                e.command(L.CMD_SHUTDOWN)
            except Exception:
                pass
        try:
            eng.wait(timeout=10)
        except subprocess.TimeoutExpired:
            eng.kill()
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks FAILED: {', '.join(FAILED)}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
