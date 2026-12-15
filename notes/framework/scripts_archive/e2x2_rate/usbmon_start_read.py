"""Reads usbmon recordings of a stream's start on the E2x2 (framework_plan.md, Section 75.15): pcap files written by
`tcpdump -i usbmonN -w FILE`, link type 220 (LINKTYPE_USB_LINUX_MMAPPED). For each file it prints the first transfers
of the capture endpoint 0x81 and of the playback endpoint 0x01: when each was submitted and completed, the microframe it
started in counted from the capture's first, its packets' sizes in frames and their statuses, and whether the
capture's first packet carried only zeros as far as recorded; then the offset between the two streams' first packets,
the playback transfers outstanding over the first 50 ms and after 1 s, the packet sizes over the first 50 ms and over
the whole recording, and every packet or transfer with a non-zero status.

    python usbmon_start_read.py FILE.pcap [FILE.pcap ...] [--transfers 6]
    python usbmon_start_read.py --self-check

The file holds a 24-byte header and a 16-byte header per record (pcap-savefile(5), tcpdump's default output). Each
record holds the 64-byte usbmon header (struct mon_bin_hdr of Linux's binary usbmon interface,
Documentation/usb/usbmon.rst and drivers/usb/mon/mon_bin.c), the isochronous descriptors that follow it (16 bytes
each: status, offset, length, padding) and the first bytes of the data, as many as tcpdump's snapshot length kept. The
usbmon header is in the recording computer's byte order, little-endian on the x86 computer used here. The microframe
of a transfer is the start frame that the host controller set, read from the completion event (the submission event
precedes the controller's scheduling)."""
import struct
import sys
from pathlib import Path

EP_CAPTURE, EP_PLAYBACK = 0x81, 0x01  # the E2x2's audio endpoints (lsusb -v, plan Section 75.11)
XFER_ISO = 0  # usbmon's transfer type for isochronous transfers (Documentation/usb/usbmon.rst)
BYTES_PER_FRAME = 6 * 4  # 6 channels of S32_LE at 192 kHz, as the kernel's lines give ("channels=6, format=S32_LE")
MICROFRAME_WRAP = 1 << 14  # the controller's microframe index has 14 bits (xhci-ring.c, start_frame &= 0x3fff)
FIRST_SPAN = 400  # 50 ms at 8000 microframes per second
LINKTYPE_USB_LINUX_MMAPPED = 220  # pcap link type of usbmon recordings with the 64-byte header
HDR = struct.Struct("<QBBBBHbbqiiII8siiII")  # struct mon_bin_hdr, 64 bytes
DESC = struct.Struct("<iIII")  # struct mon_bin_isodesc, 16 bytes


def records(data):
    """The records of a pcap file given as bytes."""
    magic = data[:4]
    order = {b"\xd4\xc3\xb2\xa1": "<", b"\xa1\xb2\xc3\xd4": ">", b"\x4d\x3c\xb2\xa1": "<",
             b"\xa1\xb2\x3c\x4d": ">"}.get(magic)
    if order is None:
        raise ValueError("not a pcap file (a pcapng file is not read; tcpdump -w writes pcap)")
    linktype = struct.unpack(order + "I", data[20:24])[0]
    if linktype != LINKTYPE_USB_LINUX_MMAPPED:
        raise ValueError(f"link type {linktype}, not 220 (LINKTYPE_USB_LINUX_MMAPPED): record with tcpdump -i usbmonN")
    off = 24
    while off + 16 <= len(data):
        incl = struct.unpack(order + "I", data[off + 8:off + 12])[0]
        yield data[off + 16:off + 16 + incl]
        off += 16 + incl


def event(rec):
    """One usbmon event: its header fields, its isochronous descriptors and the data bytes recorded."""
    (urb_id, typ, xfer, ep, dev, bus, _setup, _data, tsec, tusec, status, len_urb, len_cap, _s, _interval,
     start_frame, _flags, ndesc) = HDR.unpack_from(rec, 0)
    descs, p = [], HDR.size
    for _ in range(ndesc):
        if p + DESC.size > len(rec):
            break
        st, _offs, length, _pad = DESC.unpack_from(rec, p)
        descs.append((st, length))
        p += DESC.size
    return {"id": urb_id, "type": chr(typ), "xfer": xfer, "ep": ep, "dev": dev, "bus": bus, "t": tsec + tusec * 1e-6,
            "status": status, "len": len_urb, "start_frame": start_frame, "descs": descs, "data": rec[p:]}


def transfers(events, ep):
    """The completed transfers of one endpoint in order, each with its submission time (the last submission event of
    the same URB before its completion), completion time, start frame unwrapped, sizes, statuses and data recorded."""
    pending, out, last_sf, wraps = {}, [], None, 0
    for e in events:
        if e["xfer"] != XFER_ISO or e["ep"] != ep:
            continue
        if e["type"] == "S":
            pending[e["id"]] = e["t"]
        elif e["type"] == "C":
            sf = e["start_frame"] & (MICROFRAME_WRAP - 1)
            if last_sf is not None and sf < last_sf - MICROFRAME_WRAP // 2:
                wraps += 1
            last_sf = sf
            out.append({"submitted": pending.pop(e["id"], None), "completed": e["t"], "sf": sf + wraps * MICROFRAME_WRAP,
                        "sizes": [d[1] for d in e["descs"]], "statuses": [d[0] for d in e["descs"]],
                        "status": e["status"], "data": e["data"]})
    return out


def frames(size):
    return size // BYTES_PER_FRAME if size % BYTES_PER_FRAME == 0 else f"{size} B"


def outstanding(events, ep):
    """(time, transfers submitted and not yet completed) at each submission event of the endpoint."""
    live, out = set(), []
    for e in events:
        if e["xfer"] != XFER_ISO or e["ep"] != ep:
            continue
        if e["type"] == "S":
            live.add(e["id"])
            out.append((e["t"], len(live)))
        elif e["type"] in "CE":
            live.discard(e["id"])
    return out


def size_counts(trs, span):
    """Packets per size in frames, of the packets less than `span` microframes after the capture's first (all if
    None)."""
    counts = {}
    for tr in trs:
        for k, size in enumerate(tr["sizes"]):
            if span is None or tr["rel"] + k < span:
                counts[frames(size)] = counts.get(frames(size), 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: str(kv[0])))


def modular(diff):
    """A difference of microframe indices brought into -8192 to 8191."""
    return (diff + MICROFRAME_WRAP // 2) % MICROFRAME_WRAP - MICROFRAME_WRAP // 2


def report(data, name, n_show=6, out=print):
    evs = [event(r) for r in records(data) if len(r) >= HDR.size]
    cap, play = transfers(evs, EP_CAPTURE), transfers(evs, EP_PLAYBACK)
    out(f"=== {name}: {len(evs)} usbmon events; capture transfers {len(cap)}, playback transfers {len(play)}")
    if not cap:
        out("  no completed capture transfer of endpoint 0x81: was the E2x2 streaming on this bus?")
        return {}
    sf0, t0 = cap[0]["sf"], cap[0]["completed"]
    res = {"capture_first_sf": sf0}
    for tr in cap:  # microframes from the capture's first packet
        tr["rel"] = tr["sf"] - sf0
    if play:  # the playback's own unwrapped sequence, anchored to the capture by its first packet's offset
        off = modular(play[0]["sf"] - sf0)
        for tr in play:
            tr["rel"] = off + tr["sf"] - play[0]["sf"]
    for label, trs in (("capture 0x81", cap), ("playback 0x01", play)):
        out(f"  {label}: the first {min(n_show, len(trs))} transfers (times in ms from the first capture completion, "
            f"microframes from the capture's first packet)")
        for tr in trs[:n_show]:
            sub = "?" if tr["submitted"] is None else f"{1e3 * (tr['submitted'] - t0):8.3f}"
            bad = [s for s in tr["statuses"] if s] + ([tr["status"]] if tr["status"] else [])
            out(f"    submitted {sub}  completed {1e3 * (tr['completed'] - t0):8.3f}  microframe {tr['rel']:+5d}  "
                f"frames {[frames(s) for s in tr['sizes']]}" + (f"  statuses {bad}" if bad else ""))
    if cap[0]["data"]:
        res["capture_first_zero"] = not any(cap[0]["data"])
        out(f"  the capture's first transfer, first {len(cap[0]['data'])} data bytes recorded: "
            f"{'all zero' if res['capture_first_zero'] else 'not all zero'}")
    if play:
        res["playback_offset"] = off
        out(f"  the playback's first packet: {off:+d} microframes ({off / 8:+.3f} ms) from the capture's first")
        q = outstanding(evs, EP_PLAYBACK)
        early = [n for t, n in q if t - t0 <= 0.050]
        late = [n for t, n in q if t - t0 >= 1.0]
        res["queued_first_50ms_max"] = max(early) if early else None
        res["queued_after_1s"] = (min(late), max(late)) if late else None
        out(f"  playback transfers outstanding at each submission: up to {res['queued_first_50ms_max']} in the first "
            f"50 ms, {res['queued_after_1s']} (least, most) after 1 s")
    for label, trs in (("capture", cap), ("playback", play)):
        if trs:
            res[f"{label}_sizes_first_50ms"] = size_counts(trs, FIRST_SPAN)
            out(f"  {label} packet sizes in frames, first 50 ms: {res[label + '_sizes_first_50ms']}; whole recording: "
                f"{size_counts(trs, None)}")
    bad = [(lab, tr["rel"] + k, s) for lab, trs in (("capture", cap), ("playback", play)) for tr in trs
           for k, s in enumerate(tr["statuses"]) if s]
    bad += [(lab, tr["rel"], f"transfer {tr['status']}") for lab, trs in (("capture", cap), ("playback", play))
            for tr in trs if tr["status"]]
    errors = [e for e in evs if e["type"] == "E" and e["ep"] in (EP_CAPTURE, EP_PLAYBACK)]
    res["bad"] = len(bad) + len(errors)
    out(f"  packets or transfers with a non-zero status: {len(bad)}" + (f", the first {bad[:8]}" if bad else "")
        + f"; error events: {len(errors)}")
    return res


def synthetic():
    """A recording with two capture and two playback transfers of known contents, for the self-check."""
    def rec(urb_id, typ, ep, t, sf, sizes, statuses=None, payload=b""):
        statuses = statuses or [0] * len(sizes)
        hdr = HDR.pack(urb_id, ord(typ), XFER_ISO, ep, 5, 3, 0, 0, int(t), int(round((t - int(t)) * 1e6)), 0,
                       sum(sizes), len(payload), struct.pack("<ii", 0, len(sizes)), 1, sf, 0, len(sizes))
        descs = b"".join(DESC.pack(st, 0, sz, 0) for st, sz in zip(statuses, sizes))
        body = hdr + descs + payload
        return struct.pack("<IIII", int(t), 0, len(body), len(body)) + body
    pkt = BYTES_PER_FRAME * 24
    parts = [struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 256, LINKTYPE_USB_LINUX_MMAPPED),
             rec(1, "S", EP_CAPTURE, 100.0000, 0, [pkt] * 8),
             rec(2, "S", EP_CAPTURE, 100.0001, 0, [pkt] * 8),
             rec(1, "C", EP_CAPTURE, 100.0011, 16383, [pkt] * 8, payload=bytes(64)),
             rec(3, "S", EP_PLAYBACK, 100.00115, 0, [pkt] * 8),
             rec(2, "C", EP_CAPTURE, 100.0021, 7, [pkt] * 8, payload=bytes([1]) + bytes(63)),
             rec(4, "S", EP_PLAYBACK, 100.0022, 0, [pkt] * 7 + [pkt + BYTES_PER_FRAME]),
             rec(3, "C", EP_PLAYBACK, 100.0042, 23, [pkt] * 8),
             rec(4, "C", EP_PLAYBACK, 100.0052, 31, [pkt] * 7 + [pkt + BYTES_PER_FRAME], statuses=[0, 0, 0, -18] + [0] * 4)]
    return b"".join(parts)


def self_check():
    """Plain checks of the reader on the synthetic recording: each value, its expected value and the verdict."""
    res = report(synthetic(), "synthetic recording", out=lambda s: None)
    checks = [("playback's first packet, microframes from the capture's (start frames 16383 and 23, wrapped)",
               res.get("playback_offset"), 24),
              ("the capture's first data recorded all zero", res.get("capture_first_zero"), True),
              ("playback transfers outstanding at most in the first 50 ms", res.get("queued_first_50ms_max"), 2),
              ("playback sizes in the first 50 ms, frames: count", res.get("playback_sizes_first_50ms"), {24: 15, 25: 1}),
              ("packets with a non-zero status", res.get("bad"), 1)]
    failed = 0
    for what, value, expected in checks:
        ok = value == expected
        failed += not ok
        print(f"{'pass' if ok else 'FAIL'}  {what}: {value!r}, expected {expected!r}")
    print(f"{len(checks) - failed} of {len(checks)} checks passed")
    return failed


def main():
    if "--self-check" in sys.argv:
        sys.exit(1 if self_check() else 0)
    n_show = int(sys.argv[sys.argv.index("--transfers") + 1]) if "--transfers" in sys.argv else 6
    files = [a for a in sys.argv[1:] if a.endswith(".pcap")]
    if not files:
        sys.exit(__doc__)
    for f in files:
        try:
            report(Path(f).read_bytes(), f, n_show)
        except ValueError as err:
            print(f"=== {f}: {err}")


if __name__ == "__main__":
    main()
