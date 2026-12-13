"""Decode the raw USB descriptors of the E2x2 (sysfs 'descriptors' file, base64) into a readable list: device,
configurations, interfaces, endpoints, UAC2 class-specific Audio Control units and HID descriptors."""
import base64
import struct
import sys

raw = base64.b64decode(open(sys.argv[1]).read())
print(f"{len(raw)} bytes")

AC_SUB = {1: "HEADER", 2: "INPUT_TERMINAL", 3: "OUTPUT_TERMINAL", 4: "MIXER_UNIT", 5: "SELECTOR_UNIT",
          6: "FEATURE_UNIT", 7: "EFFECT_UNIT", 8: "PROCESSING_UNIT", 9: "EXTENSION_UNIT", 10: "CLOCK_SOURCE",
          11: "CLOCK_SELECTOR", 12: "CLOCK_MULTIPLIER", 13: "SAMPLE_RATE_CONVERTER"}
TT = {0x0101: "USB streaming", 0x0201: "Microphone", 0x0301: "Speaker", 0x0302: "Headphones", 0x0603: "Line connector",
      0x0605: "SPDIF", 0x0100: "USB undefined", 0x0200: "Input undefined", 0x0300: "Output undefined",
      0x0400: "Bidirectional undefined", 0x0600: "External undefined", 0x0601: "Analog connector"}

i = 0
cur_class = None
cur_sub = None
while i < len(raw):
    ln, typ = raw[i], raw[i + 1]
    d = raw[i:i + ln]
    if ln == 0:
        break
    if typ == 1:
        (bcdUSB, cls, sub, proto, mps, vid, pid, bcdDev, iM, iP, iS, ncfg) = struct.unpack("<HBBBBHHHBBBB", d[2:18])
        print(f"DEVICE usb {bcdUSB:04x} class {cls:02x}/{sub:02x}/{proto:02x} {vid:04x}:{pid:04x} bcdDevice {bcdDev:04x} configs {ncfg}")
    elif typ == 2:
        tot, nif, val, istr, attr, power = struct.unpack("<HBBBBB", d[2:9])
        print(f"CONFIG value {val} total {tot} interfaces {nif} attr {attr:02x} power {2 * power} mA")
    elif typ == 11:
        print(f"  IAD first {d[2]} count {d[3]} class {d[4]:02x}/{d[5]:02x}/{d[6]:02x}")
    elif typ == 4:
        num, alt, neps, cls, sub, proto, istr = struct.unpack("<BBBBBBB", d[2:9])
        cur_class, cur_sub = cls, sub
        print(f"  INTERFACE {num} alt {alt} eps {neps} class {cls:02x}/{sub:02x}/{proto:02x}")
    elif typ == 5:
        addr, attr, mps, interval = struct.unpack("<BBHB", d[2:7])
        kinds = ["control", "isochronous", "bulk", "interrupt"]
        sync = ["none", "async", "adaptive", "sync"][(attr >> 2) & 3]
        usage = ["data", "feedback", "implicit feedback data", "reserved"][(attr >> 4) & 3]
        print(f"    ENDPOINT {addr:02x} {kinds[attr & 3]} sync {sync} usage {usage} maxpacket {mps & 0x7ff}"
              f"x{1 + ((mps >> 11) & 3)} interval {interval}")
    elif typ == 0x21 and cur_class == 3:
        bcd, country, ndesc, rtype, rlen = struct.unpack("<HBBBH", d[2:9])
        print(f"    HID {bcd:04x} country {country} report descriptor {rlen} bytes")
    elif typ == 0x24 and cur_class == 1 and cur_sub == 1:
        st = d[2]
        name = AC_SUB.get(st, f"sub{st}")
        if st == 1:
            bcdADC, cat, tot, ctl = struct.unpack("<HBHB", d[3:9])
            print(f"    AC {name} ADC {bcdADC:04x} total {tot} controls {ctl:02x}")
        elif st == 2:
            tid, ttype, assoc, csrc, nch, chcfg, ichn, ctls, it = struct.unpack("<BHBBBIBHB", d[3:17])
            print(f"    AC {name} id {tid} type {TT.get(ttype, hex(ttype))} clock {csrc} channels {nch} config {chcfg:08x} controls {ctls:04x}")
        elif st == 3:
            tid, ttype, assoc, src, csrc, ctls, it = struct.unpack("<BHBBBHB", d[3:12])
            print(f"    AC {name} id {tid} type {TT.get(ttype, hex(ttype))} source {src} clock {csrc} controls {ctls:04x}")
        elif st == 6:
            uid, src = d[3], d[4]
            n = (ln - 6) // 4
            ctl = [struct.unpack("<I", d[5 + 4 * k:9 + 4 * k])[0] for k in range(n)]
            print(f"    AC {name} id {uid} source {src} controls per channel (master first) " + " ".join(f"{c:08x}" for c in ctl))
        elif st == 10:
            cid, attr, ctls, assoc, istr = struct.unpack("<BBBBB", d[3:8])
            print(f"    AC {name} id {cid} attributes {attr:02x} controls {ctls:02x}")
        elif st == 11:
            cid, npins = d[3], d[4]
            pins = list(d[5:5 + npins])
            print(f"    AC {name} id {cid} pins {pins} controls {d[5 + npins]:02x}")
        elif st in (4, 5, 7, 8, 9):
            print(f"    AC {name} id {d[3]} raw {d.hex()}")
        else:
            print(f"    AC {name} raw {d.hex()}")
    elif typ == 0x24 and cur_class == 1 and cur_sub == 2:
        st = d[2]
        if st == 1:
            link, ctls, fmt_type, fmts, nch, chcfg = struct.unpack("<BBBIBI", d[3:15])
            print(f"    AS GENERAL terminal {link} format type {fmt_type} formats {fmts:08x} channels {nch}")
        elif st == 2:
            print(f"    AS FORMAT type {d[3]} subslot {d[4]} bytes, {d[5]} bits")
    elif typ == 0x25:
        print(f"    AS ENDPOINT attr {d[3]:02x} controls {d[4]:02x} lock {d[5]} delay {struct.unpack('<H', d[6:8])[0]}")
    elif typ == 0x21 and cur_class == 0xfe:
        attr, timeout, xfer, bcd = struct.unpack("<BHHH", d[2:9])
        print(f"    DFU FUNCTIONAL attributes {attr:02x} detach timeout {timeout} ms transfer {xfer} DFU {bcd:04x}")
    else:
        print(f"    type {typ:02x} raw {d.hex()}")
    i += ln
