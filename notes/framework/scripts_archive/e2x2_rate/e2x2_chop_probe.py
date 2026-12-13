"""Probe of a chopped output through the E2x2 on Linux: starts the engine on the interface in exclusive mode (as
run-e2x2.sh did), plays one sine on output 1 (the cabled analog loop) and output 3 (the device's digital loop), and
records for --seconds what the engine wrote to its output ring and what came back on inputs 1 to 3, with the streams'
counters, the block records that carry a flag, the engine's events and ALSA's own status of both PCMs every 20 ms.
Then it demodulates every cycle (exactly 192 frames at 192 kHz and 1 kHz) of each channel and reports where the
amplitude drops or the phase jumps, so that a chop can be placed in the layer where it first appears: the engine's
output ring, the digital loop (USB and the device's digital part) or only the analog loop.

    python e2x2_chop_probe.py --frontend DIR --engine PATH --out DIR [--seconds 60] [--rate 192000] [--freq 1000]
        [--dbfs -10] [--engine-args "--capture-device E2x2 --render-device E2x2 --rate 192000"]"""
import argparse
import json
import math
import shlex
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np


def proc_status(path):
    """ALSA's status file of a PCM substream as a dictionary (state, hw_ptr, appl_ptr, avail, delay)."""
    out = {}
    try:
        for line in Path(path).read_text().splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                out[k.strip()] = v.strip()
    except OSError as e:
        out["error"] = str(e)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frontend", required=True, help="the folder that holds scm_client")
    ap.add_argument("--engine", required=True, help="the engine program")
    ap.add_argument("--out", required=True, help="folder for the log and the recorded rings")
    ap.add_argument("--seconds", type=float, default=60.0)
    ap.add_argument("--rate", type=int, default=192000)
    ap.add_argument("--freq", type=float, default=1000.0)
    ap.add_argument("--dbfs", type=float, default=-10.0)
    ap.add_argument("--engine-args", default="--capture-device E2x2 --render-device E2x2 --rate 192000")
    ap.add_argument("--card", default="E2x2", help="ALSA card id for /proc/asound")
    args = ap.parse_args()
    sys.path.insert(0, args.frontend)
    from scm_client import layout as L
    from scm_client.engine import Engine, EngineGone
    from scm_client.reader import copy_range

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    try:
        e = Engine("chop-probe-check").connect()
        print(f"an engine already runs (process {e.pid}); not started")
        e.close()
        return 2
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass

    elog = open(out / "engine.txt", "w")
    eng = subprocess.Popen([args.engine] + shlex.split(args.engine_args), stdout=elog, stderr=subprocess.STDOUT)
    t0 = time.monotonic()
    e = None
    while time.monotonic() - t0 < 15:
        try:
            e = Engine("chop-probe").connect()
            if e.pid == eng.pid:
                break
            e.close()
            e = None
        except (EngineGone, FileNotFoundError, ValueError, OSError):
            pass
        time.sleep(0.2)
    if e is None:
        print("the engine did not start; see engine.txt")
        eng.terminate()
        return 1
    report = {"engine_args": args.engine_args}
    try:
        slots = {}
        t0 = time.monotonic()
        while time.monotonic() - t0 < 10 and len(slots) < 2:
            st = e.state()
            slots = {}
            for k, s in enumerate(st["streams"]):
                if int(s["in_use"]) and int(s["write_count"]) > 0:
                    slots["render" if int(s["direction"]) == 1 else "capture"] = k
            time.sleep(0.2)
        st = e.state()
        for name, k in slots.items():
            s = st["streams"][k]
            report[name] = {f: (s[f].decode(errors="replace").rstrip("\x00") if s[f].dtype.kind == "S" else s[f].item())
                            for f in ("device_name", "sample_rate", "channels", "buffer_frames", "period_100ns",
                                      "share_mode", "wait_mode", "stream_state")}
        print(json.dumps(report, indent=1))
        cap, ren = e.stream(slots["capture"]), e.stream(slots["render"])
        rate = cap.rate
        mask = (1 << 0) | (1 << 2)  # outputs 1 and 3
        amp = 10 ** (args.dbfs / 20.0)
        time.sleep(1.0)
        counters0 = {n: {f: int(e.state()["streams"][k][f]) for f in
                         ("packets", "gap_events", "gap_frames", "refused_packets", "discontinuities",
                          "timestamp_errors", "silent_packets", "repeated_packets", "position_corrections",
                          "time_mismatches")} for n, k in slots.items()}
        ev0 = e.event_count()
        r = e.command(L.CMD_TONE_SET, target=0, args=(args.freq, amp), iargs=(mask,))
        print(f"tone: {r['reply']} (start at output index {r['results'][0]:.0f})")
        start_out = int(r["results"][0])
        time.sleep(0.5)

        # ALSA's view of both PCMs every 20 ms, in a thread
        stop = threading.Event()
        alsa = []
        cardp = Path(f"/proc/asound/{args.card}")

        def poll():
            while not stop.is_set():
                alsa.append((time.monotonic(), proc_status(cardp / "pcm0p/sub0/status"),
                             proc_status(cardp / "pcm0c/sub0/status")))
                time.sleep(0.02)
        th = threading.Thread(target=poll, daemon=True)
        th.start()

        # both rings, from now on, chunk by chunk
        n_total = int(args.seconds * rate)
        ci0, ri0 = cap.write_count(), max(ren.write_count(), start_out + int(0.5 * rate))
        cin = np.zeros((n_total, 3), dtype=np.float32)
        rout = np.zeros((n_total, 2), dtype=np.float32)
        got_c = got_r = 0
        lost = {"capture": 0, "render": 0}
        flagged = {"capture": [], "render": []}
        seen_blocks = {"capture": cap.block_count(), "render": ren.block_count()}
        t_start = time.monotonic()
        while (got_c < n_total or got_r < n_total) and time.monotonic() - t_start < args.seconds + 10:
            for name, s, idx0, buf, chans in (("capture", cap, ci0, cin, [0, 1, 2]), ("render", ren, ri0, rout, [0, 2])):
                got = got_c if name == "capture" else got_r
                if got >= n_total:
                    continue
                w = s.write_count()
                end = min(idx0 + n_total, w)
                first = idx0 + got
                if end - first <= 0:
                    continue
                d = copy_range(s, first, end)
                if d is None:  # overwritten before we read it
                    lost[name] += end - first
                    d = np.zeros((end - first, s.channels), dtype=np.float32)
                buf[got:got + (end - first)] = d[:, chans]
                if name == "capture":
                    got_c += end - first
                else:
                    got_r += end - first
                bc = s.block_count()
                for b in range(max(seen_blocks[name], bc - s.block_capacity), bc):
                    rec = s.blocks[b % s.block_capacity]
                    if int(rec["flags"]):
                        flagged[name].append({"first_index": int(rec["first_index"]), "frames": int(rec["frames"]),
                                              "flags": int(rec["flags"]), "qpc_100ns": int(rec["qpc_100ns"])})
                seen_blocks[name] = bc
            time.sleep(0.02)
        stop.set()
        th.join()
        counters1 = {n: {f: int(e.state()["streams"][k][f]) for f in counters0[n]} for n, k in slots.items()}
        events, _ = e.events(ev0)
        e.command(L.CMD_TONE_OFF, target=0)
        np.save(out / "capture_in123.npy", cin[:got_c])
        np.save(out / "render_out13.npy", rout[:got_r])
        report.update({"rate": rate, "seconds": args.seconds, "capture_first_index": ci0, "render_first_index": ri0,
                       "frames": [got_c, got_r], "lost_reading": lost, "counters_before": counters0,
                       "counters_after": counters1, "events": events, "flagged_blocks": flagged,
                       "alsa_states": sorted({(a[1].get("state", "?"), a[2].get("state", "?")) for a in alsa})})
        # ALSA: how full the playback buffer ran (avail is free room; delay is what is queued)
        dl = [int(a[1]["delay"]) for a in alsa if a[1].get("delay", "").lstrip("-").isdigit()]
        av = [int(a[1]["avail"]) for a in alsa if a[1].get("avail", "").lstrip("-").isdigit()]
        report["alsa_playback_delay_frames"] = [min(dl), int(np.median(dl)), max(dl)] if dl else None
        report["alsa_playback_avail_frames"] = [min(av), int(np.median(av)), max(av)] if av else None
        (out / "report.json").write_text(json.dumps(report, indent=1, default=str))
        print(json.dumps({k: report[k] for k in ("frames", "lost_reading", "counters_before", "counters_after",
                                                  "alsa_states", "alsa_playback_delay_frames",
                                                  "alsa_playback_avail_frames")}, indent=1))
        print(f"engine events during the run: {len(events)}; flagged blocks: capture {len(flagged['capture'])}, "
              f"render {len(flagged['render'])}")
        for ev in events[:20]:
            print("  event", ev)
    finally:
        try:
            r = e.command(L.CMD_SHUTDOWN)
            print(f"engine: {r['reply']}")
            e.close()
            eng.wait(10)
        except Exception as ex:
            print(f"engine did not stop by command ({ex}); terminating it")
            eng.terminate()
        elog.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
