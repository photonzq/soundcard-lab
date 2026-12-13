"""The E2x2's two streams reconstructed from a usbmon capture (pcap, link type 220) and demodulated cycle by cycle, to
place a slip on the wire. The playback packets the host submitted (OUT, endpoint 0x01) and the capture packets the
device returned (IN, endpoint 0x81) are each joined into one signal of 6 channels of 32-bit samples, in the order of
the capture; empty packets add no frames. For OUT channels 1 and 3 and IN channels 1 (analog loop) and 3 (digital
loop), each whole cycle of the 1 kHz tone (192 frames at 192 kHz) is demodulated, and the script lists lasting phase
steps (in frames) and runs of 8 or more exact zeros after the tone began, with the capture time of the packet where each
starts, and saves both directions' samples within 10 ms of the first zero run on the IN digital loop. A continuous OUT stream through a slip that the IN digital loop shows means the silence entered inside the
device; a step or zeros already in the OUT stream means the host sent them.

    python pcap_slip2.py <capture.pcap> [--bus 3] [--rate 192000] [--freq 1000]"""
import argparse
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pcap_slip import packets, parse, records  # noqa: E402

BPF = 24


def demod_steps(x, t_of_frame, rate, freq, start):
    """Lasting phase steps of whole cycles from frame `start` on: (time, step in frames, cycles)."""
    per = int(round(rate / freq))
    n0 = start - start % per + per
    n = ((len(x) - n0) // per) * per
    if n <= 0:
        return [], None
    k = np.arange(n0, n0 + n)
    z = (x[n0:n0 + n].astype(np.float64) * np.exp(-2j * np.pi * freq * k / rate)).reshape(-1, per).mean(axis=1) * 2
    a = np.abs(z)
    med = float(np.median(a))
    ph = np.unwrap(np.angle(z))
    dph = np.diff(ph, prepend=ph[0])
    out = []
    i = 0
    m = len(ph)
    while i < m:
        if abs(dph[i]) > 0.05 or a[i] < 0.5 * med:
            j = i
            while j + 1 < m and (abs(dph[j + 1]) > 0.05 or a[j + 1] < 0.5 * med):
                j += 1
            before = float(np.median(ph[max(0, i - 50):max(1, i - 2)])) if i > 3 else float(ph[0])
            after = float(np.median(ph[j + 3:j + 53])) if j + 53 < m else float(ph[-1])
            step = (after - before) * rate / (2 * math.pi * freq)
            out.append({"t": float(t_of_frame[n0 + i * per]), "frames": round(step, 2), "cycles": j - i + 1,
                        "min_amp_rel": float(a[i:j + 1].min() / med)})
            i = j + 1
        else:
            i += 1
    return out, med


def zero_runs(x, t_of_frame, start, minlen=8):
    z = np.abs(x[start:]) == 0
    runs = []
    i = 0
    idx = np.flatnonzero(np.diff(np.concatenate([[0], z.astype(np.int8), [0]])))
    for a, b in zip(idx[::2], idx[1::2]):
        if b - a >= minlen:
            runs.append({"t": float(t_of_frame[start + a]), "frames": int(b - a)})
    return runs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pcap")
    ap.add_argument("--bus", type=int, default=3)
    ap.add_argument("--rate", type=int, default=192000)
    ap.add_argument("--freq", type=float, default=1000.0)
    args = ap.parse_args()
    chunks = {"out": [], "in": []}
    times = {"out": [], "in": []}
    t_first = None
    for t, data in records(args.pcap):
        typ, xfer, ep, bus, status, descs, payload = parse(data)
        if bus != args.bus or xfer != 0:
            continue
        d = "out" if (ep == 0x01 and typ == "S") else "in" if (ep == 0x81 and typ == "C") else None
        if d is None:
            continue
        if t_first is None:
            t_first = t
        for st, pkt in packets(payload, descs):
            n = len(pkt) // BPF
            if n == 0:
                continue
            chunks[d].append(np.frombuffer(pkt[:n * BPF], dtype="<i4").reshape(n, 6))
            times[d].append(np.full(n, t - t_first))
    rep = {"pcap": Path(args.pcap).name}
    sig = {}
    for d in ("out", "in"):
        s = np.concatenate(chunks[d]).astype(np.float64) / 2 ** 31
        tf = np.concatenate(times[d])
        sig[d] = (s, tf)
        start = int(np.flatnonzero(np.abs(s[:, 0]) > 1e-3)[0]) if np.any(np.abs(s[:, 0]) > 1e-3) else 0
        rep[d] = {"frames": int(len(s)), "tone_from_frame": start, "tone_from_t": float(tf[start])}
        print(f"{d.upper()}: {len(s)} frames, the tone from frame {start} ({tf[start]:.3f} s of the capture)")
        for ch in (0, 2):
            steps, med = demod_steps(s[:, ch], tf, args.rate, args.freq, start)
            zr = zero_runs(s[:, ch], tf, start)
            rep[d][f"ch{ch + 1}"] = {"median_amp": med, "steps": steps, "zero_runs": zr}
            print(f"  channel {ch + 1}: median amplitude {med:.5f} FS; lasting phase steps {len(steps)}; runs of 8 or "
                  f"more exact zeros {len(zr)}")
            for e in steps[:6]:
                print(f"      step at {e['t']:9.4f} s: {e['frames']:+.2f} frames over {e['cycles']} cycles, amplitude "
                      f"down to {e['min_amp_rel']:.3f}")
            for e in zr[:6]:
                print(f"      zeros at {e['t']:9.4f} s: {e['frames']} frames")
    Path(args.pcap + ".wire.json").write_text(json.dumps(rep, indent=1))
    # the samples of both directions within 10 ms of the first run of zeros on the IN digital loop (channel 3),
    # channels 1 and 3, with each frame's packet time, for the record (the capture itself is not kept)
    zr = rep["in"]["ch3"]["zero_runs"]
    if zr:
        t_slip = zr[0]["t"]
        win = {}
        for d in ("out", "in"):
            s, tf = sig[d]
            m = np.abs(tf - t_slip) <= 0.010
            win[f"{d}_samples"] = s[m][:, [0, 2]].astype(np.float32)
            win[f"{d}_t"] = tf[m]
            win[f"{d}_first_frame"] = int(np.flatnonzero(m)[0])
        np.savez(args.pcap + ".window.npz", t_slip=t_slip, **win)
        print(f"saved the samples within 10 ms of {t_slip:.4f} s to {Path(args.pcap).name}.window.npz")
    return 0


if __name__ == "__main__":
    sys.exit(main())
