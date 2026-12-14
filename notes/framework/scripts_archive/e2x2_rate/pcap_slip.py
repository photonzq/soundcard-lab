"""Reads a usbmon capture (pcap, link type 220: Linux USB, memory-mapped header) of the E2x2's isochronous streams and
answers where a slip's silence came from: in the playback (OUT, endpoint 0x01) packets the host submitted, or only in
the capture (IN, endpoint 0x81) packets the device returned. Each packet is decoded as 6 channels of 32-bit samples (24
bytes a frame); a packet counts as silent when channels 1 and 3 hold only zeros. Silent packets after the tone has
begun are listed for both directions with their capture time, and the OUT packets within 30 ms of each IN silent run
are listed with their sizes and whether they were silent. The host-side packet sizes and the IN packets' statuses are
summed up as well. Writes <pcap>.slip.json beside the capture.

    python pcap_slip.py <capture.pcap> [--bus 3]"""
import argparse
import json
import struct
import sys
from pathlib import Path

import numpy as np

BYTES_PER_FRAME = 24  # 6 channels of 4 bytes (playback alt 1, S32_LE; capture 24 bits in 4-byte subslots)


def records(path):
    with open(path, "rb") as f:
        gh = f.read(24)
        magic, = struct.unpack("<I", gh[:4])
        if magic not in (0xA1B2C3D4, 0xA1B23C4D):
            raise SystemExit("not a little-endian pcap file")
        nano = magic == 0xA1B23C4D
        linktype, = struct.unpack("<I", gh[20:24])
        if linktype != 220:
            raise SystemExit(f"link type {linktype}, not 220 (USB Linux memory-mapped)")
        while True:
            rh = f.read(16)
            if len(rh) < 16:
                return
            ts_s, ts_f, incl, orig = struct.unpack("<IIII", rh)
            data = f.read(incl)
            if len(data) < 64:
                continue
            yield ts_s + ts_f * (1e-9 if nano else 1e-6), data


def parse(data):
    (urb_id, typ, xfer, ep, dev, bus, fsetup, fdata, tsec, tusec, status, urb_len, data_len) = struct.unpack(
        "<QBBBBHbbqiiII", data[:40])
    ndesc, = struct.unpack("<I", data[60:64])
    descs = []
    for k in range(ndesc):
        st, off, ln, _ = struct.unpack("<iIII", data[64 + 16 * k:80 + 16 * k])
        descs.append((st, off, ln))
    payload = data[64 + 16 * ndesc:64 + 16 * ndesc + data_len]
    return chr(typ), xfer, ep, bus, status, descs, payload


def packets(payload, descs):
    """The packets' bytes: at their offsets when the payload holds the whole buffer, else packed one after another."""
    whole = all(off + ln <= len(payload) for _, off, ln in descs)
    out, pos = [], 0
    for st, off, ln in descs:
        if whole:
            out.append((st, payload[off:off + ln]))
        else:
            out.append((st, payload[pos:pos + ln]))
            pos += ln
    return out


def silent(pkt):
    if len(pkt) < BYTES_PER_FRAME:
        return None
    n = len(pkt) // BYTES_PER_FRAME
    a = np.frombuffer(pkt[:n * BYTES_PER_FRAME], dtype="<i4").reshape(n, 6)
    return bool(not a[:, 0].any() and not a[:, 2].any())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pcap")
    ap.add_argument("--bus", type=int, default=3)
    args = ap.parse_args()
    seq = {"out": [], "in": []}  # (time, bytes, silent, status)
    in_status = {}
    for t, data in records(args.pcap):
        typ, xfer, ep, bus, status, descs, payload = parse(data)
        if bus != args.bus or xfer != 0:
            continue
        if ep == 0x01 and typ == "S":
            for st, pkt in packets(payload, descs):
                seq["out"].append((t, len(pkt), silent(pkt), st))
        elif ep == 0x81 and typ == "C":
            for st, pkt in packets(payload, descs):
                in_status[st] = in_status.get(st, 0) + 1
                seq["in"].append((t, len(pkt), silent(pkt), st))
    rep = {"pcap": Path(args.pcap).name}
    for d in ("out", "in"):
        s = seq[d]
        sizes = {}
        for _, ln, _, _ in s:
            sizes[ln] = sizes.get(ln, 0) + 1
        first_sound = next((i for i, x in enumerate(s) if x[2] is False), None)
        runs = []
        if first_sound is not None:
            i = first_sound
            while i < len(s):
                if s[i][2]:
                    j = i
                    while j < len(s) and s[j][2]:
                        j += 1
                    runs.append({"t": s[i][0], "packets": j - i,
                                 "frames": sum(x[1] for x in s[i:j]) // BYTES_PER_FRAME})
                    i = j
                else:
                    i += 1
        rep[d] = {"packets": len(s), "sizes_bytes": {str(k): v for k, v in sorted(sizes.items())},
                  "first_sound_t": s[first_sound][0] if first_sound is not None else None,
                  "silent_runs_after_sound": runs[:50], "silent_runs_count": len(runs)}
        print(f"{d.upper()}: {len(s)} packets; sizes (bytes: count) {rep[d]['sizes_bytes']}; silent runs after the tone "
              f"began: {len(runs)}")
        for r in runs[:10]:
            print(f"    at {r['t'] - s[0][0]:9.4f} s of the capture: {r['packets']} packets, {r['frames']} frames")
    rep["in_status_counts"] = {str(k): v for k, v in in_status.items()}
    print(f"IN packet statuses (status: count): {rep['in_status_counts']}")
    # the IN packets with an error status (an empty packet the playback would take its size from), grouped in runs
    t_cap = min(seq["in"][0][0], seq["out"][0][0]) if seq["in"] and seq["out"] else 0.0
    bad = [i for i, x in enumerate(seq["in"]) if x[3] != 0]
    groups = []
    for i in bad:
        if groups and i - groups[-1][-1] <= 1:
            groups[-1].append(i)
        else:
            groups.append([i])
    rep["in_error_runs"] = [{"t": seq["in"][g[0]][0] - t_cap, "packets": len(g), "status": seq["in"][g[0]][3]}
                            for g in groups]
    print(f"IN error runs: {len(groups)}" + "".join(
        f"\n    at {e['t']:9.4f} s of the capture: {e['packets']} packets, status {e['status']}"
        for e in rep["in_error_runs"][:12]))
    out_t0 = seq["out"][0][0] - t_cap if seq["out"] else None
    print(f"first OUT packet at {out_t0:.4f} s, first IN packet at {seq['in'][0][0] - t_cap:.4f} s of the capture")
    # the OUT packets around each IN silent run
    near = []
    t0 = seq["in"][0][0] if seq["in"] else 0.0
    for r in rep["in"]["silent_runs_after_sound"][:5]:
        win = [x for x in seq["out"] if abs(x[0] - r["t"]) <= 0.030]
        nsil = sum(1 for x in win if x[2])
        near.append({"in_run_t": r["t"], "out_packets_within_30ms": len(win), "out_silent_within_30ms": nsil,
                     "out_sizes_within_30ms": sorted({x[1] for x in win})})
        print(f"  IN silent run at {r['t'] - t0:.4f} s: OUT packets within 30 ms {len(win)}, of them silent {nsil}, "
              f"sizes {sorted({x[1] for x in win})}")
    rep["out_near_in_runs"] = near
    Path(args.pcap + ".slip.json").write_text(json.dumps(rep, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
