"""Bring the gateway's reference data up to the low-hanging additions (framework_plan.md, Section 51).

The gateway now adds, on purpose:

- the pulse measurements to every channel of a waveform measurement (low, high, rise_s, fall_s, overshoot_pct,
  width_s, duty_pct), which reach the main page's readout, the output preview's out_readout and the measurements
  CSV (seven more rows after "frequency (Hz)");
- "reject_overload" (false by default) in the state's spectrum record and in the spectrum CSV's settings;
- "rejected" (the engine's count of left-out segments, 0 here) in the main page's readout.

The reference files are maintained, not frozen, so this script adds the new keys:

1. main_measure.json, waveform cases: the pulse values are computed here, independently of the gateway, from the
   cases' own signal, following the definitions of Section 51: the state levels are the modes of the lower and upper
   halves of a 100-bin histogram between the minimum and the maximum (IEEE 181), the edges are the first 10 %-then-90 %
   rising and 90 %-then-10 % falling crossings, interpolated between frames, the width runs from the first rising 50 %
   crossing to the next falling one, and the duty cycle is the width times the reference's own frequency estimate
   (none beyond 100 %, where the two do not belong to one pulse train). A trace with fewer than half of its samples
   within a tenth of the step from one of the two levels is no pulse train: every value is none.
2. main_gateway.json: "reject_overload": false in every state's spectrum record, "rejected": 0 in the readout.
3. preview_monitor.json: the preview's out_readout carries the same pulse keys. Its samples are made inside the check
   program, so the values are taken from that program's output (a file given as the second argument: the output of
   preview_check.exe before this update). The pulse arithmetic itself is checked independently by item 1.
4. files_traces.json and files_snapshots.json: the measurements CSV gains the seven rows (empty: those references'
   readouts carry no pulse values), the spectrum CSV's settings gain "reject_overload": false, the snapshots' trace
   records count 7 more points for measurements, and the listing's file sizes grow by the bytes added.

Each file is checked to round-trip unchanged through json before it is edited, and is written back in its own format.
A second run changes nothing.

Usage: python reference_pulse_reject.py <gateway/checks/data> <preview_check output.txt>
"""
import base64
import json
import math
import os
import re
import sys

import numpy as np

PULSE_KEYS = ["low", "high", "rise_s", "fall_s", "overshoot_pct", "width_s", "duty_pct"]
PULSE_ROWS = ["low level (FS)", "high level (FS)", '"rise time, 10 to 90 % (s)"', '"fall time, 90 to 10 % (s)"',
              "overshoot (%)", "pulse width at 50 % (s)", "duty cycle (%)"]
B64_STD = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
B64_REF = "ABCDEFGHIJKLM!OPQR#T$VWXYZabcdefghijklm%opqr&t*vwxyz0123456789+/"  # main_check.cpp, b64()


# ---- reading and writing in each file's own format ------------------------------------------------------------------

def load(path):
    raw = open(path, encoding="utf-8", newline="").read()
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    indent = 1 if text.startswith("{\n") else None
    data = json.loads(text)
    fmt = {"crlf": crlf, "indent": indent, "ascii": "\\u" in text, "final": text.endswith("\n")}
    again = dump_text(data, fmt)
    if again != raw:
        sys.exit(f"{path}: does not round-trip through json unchanged; not edited")
    return data, fmt


def dump_text(data, fmt):
    s = json.dumps(data, indent=fmt["indent"], ensure_ascii=fmt["ascii"])
    if fmt["final"]:
        s += "\n"
    return s.replace("\n", "\r\n") if fmt["crlf"] else s


def save(path, data, fmt):
    open(path, "w", encoding="utf-8", newline="").write(dump_text(data, fmt))


# ---- the pulse measurements, independently of the gateway -----------------------------------------------------------

def decode_f32(s):
    t = s.translate(str.maketrans(B64_REF, B64_STD))
    t += "=" * (-len(t) % 4)
    return np.frombuffer(base64.b64decode(t), dtype="<f4").astype(np.float64)


def first_crossing(y, v, up, start):
    """The fractional frame of the first crossing of v (upwards or downwards) at or after frame int(start)."""
    i = np.arange(int(max(start, 0.0)), len(y) - 1)
    a, b = y[i], y[i + 1]
    hit = (a < v) & (b >= v) if up else (a > v) & (b <= v)
    k = np.flatnonzero(hit)
    if k.size == 0:
        return None
    j = i[k[0]]
    return j + (v - y[j]) / (y[j + 1] - y[j])


def pulse(y, fs, freq_hz):
    out = dict.fromkeys(PULSE_KEYS)
    mx, mn = float(y.max()), float(y.min())
    pp = mx - mn
    if len(y) < 8 or not pp > 0:
        return out
    b = np.clip(np.floor((y - mn) / pp * 100).astype(int), 0, 99)
    hist = np.bincount(b, minlength=100)
    lo = int(np.argmax(hist[:50]))           # argmax keeps the first of equal counts, as the gateway's strict >
    hi = 50 + int(np.argmax(hist[50:]))
    low, high = mn + (lo + 0.5) * pp / 100, mn + (hi + 0.5) * pp / 100
    step = high - low
    if not step > 0.1 * pp:
        return out
    settled = np.count_nonzero((np.abs(y - low) <= 0.1 * step) | (np.abs(y - high) <= 0.1 * step))
    if 2 * settled < len(y):  # mostly between the levels: not a pulse train
        return out
    out["low"], out["high"] = low, high
    lev = lambda f: low + f * step
    r10 = first_crossing(y, lev(0.1), True, 0.0)
    r90 = first_crossing(y, lev(0.9), True, r10) if r10 is not None else None
    if r90 is not None:
        out["rise_s"] = (r90 - r10) / fs
    f90 = first_crossing(y, lev(0.9), False, 0.0)
    f10 = first_crossing(y, lev(0.1), False, f90) if f90 is not None else None
    if f10 is not None:
        out["fall_s"] = (f10 - f90) / fs
    out["overshoot_pct"] = max(0.0, (mx - high) / step * 100.0)
    u = first_crossing(y, lev(0.5), True, 0.0)
    d = first_crossing(y, lev(0.5), False, u) if u is not None else None
    if d is not None:
        out["width_s"] = (d - u) / fs
        duty = out["width_s"] * freq_hz * 100.0 if freq_hz is not None and freq_hz > 0 else None
        if duty is not None and 0.0 < duty <= 100.0:  # beyond 100 %: width and frequency are not of one pulse train
            out["duty_pct"] = duty
    return {k: (None if v is None or (isinstance(v, float) and math.isnan(v)) else float(v)) for k, v in out.items()}


def add_after(rec, after, extra):
    """rec with the keys of extra (those not there yet) placed right after key `after`."""
    if all(k in rec for k in extra):
        return rec
    out = {}
    for k, v in rec.items():
        out[k] = v
        if k == after:
            out.update({kk: vv for kk, vv in extra.items() if kk not in rec})
    for k, v in extra.items():
        out.setdefault(k, v)
    return out


def update_main_measure(path):
    data, fmt = load(path)
    w = data["waveform"]
    sig = decode_f32(w["signal"]["f32"])
    for case in w["cases"]:
        C, n = case["channels"], case["frames"]
        frames = sig[: n * C].reshape(n, C)
        for c, rec in enumerate(case["result"]):
            p = pulse(frames[:, c], 48000.0, rec.get("freq_hz"))
            case["result"][c] = add_after(rec, "freq_hz", p)
            print(f"main_measure {case['name']} ch{c + 1}: " + ", ".join(
                f"{k} {'-' if p[k] is None else format(p[k], '.6g')}" for k in PULSE_KEYS))
    save(path, data, fmt)


# ---- the other references -------------------------------------------------------------------------------------------

def update_main_gateway(path):
    data, fmt = load(path)
    count = [0]

    def walk(v):
        if isinstance(v, dict):
            for k, x in v.items():
                if k in ("state", "fields") and isinstance(x, dict) and isinstance(x.get("spectrum"), dict):
                    sp = x["spectrum"]
                    if "reject_overload" not in sp:
                        sp["reject_overload"] = False
                        count[0] += 1
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    walk(data["scenarios"])
    ro = data["readout"]["readout"]
    if "rejected" not in ro:
        data["readout"]["readout"] = add_after(ro, "segments", {"rejected": 0})
    print(f"main_gateway: reject_overload added to {count[0]} state records; readout.rejected 0")
    save(path, data, fmt)


LINE = re.compile(r'case "(?P<case>[^"]+)" step (?P<step>\d+) \((?:tick|check)\): out_readout\.channels\[(?P<c>\d+)\]'
                  r'\.(?P<key>\w+) \(not in the reference\)\s+value=(?P<v>\S+)')


def update_preview(path, check_output):
    data, fmt = load(path)
    found = {}
    for line in open(check_output, encoding="utf-8", errors="replace"):
        m = LINE.search(line)
        if m and m["key"] in PULSE_KEYS:
            v = m["v"]
            val = None if v in ("null", "nan", "NaN") else float(v)
            found.setdefault((m["case"], int(m["step"]), int(m["c"])), {})[m["key"]] = val
    by_name = {c["name"]: c for c in data["cases"]}
    added = 0
    for (name, step, c), vals in sorted(found.items()):
        rec = by_name[name]["results"][step]["readout"]["channels"][c]
        full = {k: vals.get(k) for k in PULSE_KEYS}
        by_name[name]["results"][step]["readout"]["channels"][c] = add_after(rec, "freq_hz", full)
        added += 1
    # every out_readout channel record must now hold the keys
    missing = 0
    for case in data["cases"]:
        for r in case["results"]:
            ro = (r or {}).get("readout") or {}
            for ch in ro.get("channels") or []:  # a channel with no samples yet has no waveform keys at all
                missing += "freq_hz" in ch and any(k not in ch for k in PULSE_KEYS)
    print(f"preview_monitor: pulse keys added to {added} channel records; records still without them: {missing}")
    if missing:
        sys.exit("preview_monitor: the check output did not cover every record; not written")
    save(path, data, fmt)


def measurements_csv(text):
    if "low level (FS)" in text:
        return text
    eol = "\r\n" if "\r\n" in text else "\n"  # a snapshot's files are written with the system's line ends
    lines = text.split(eol)
    for i, ln in enumerate(lines):
        if ln.startswith("frequency (Hz),"):
            empty = "," * ln.count(",") if '"' not in ln else None
            assert empty is not None
            lines[i + 1:i + 1] = [r + empty for r in PULSE_ROWS]
            return eol.join(lines)
    raise SystemExit("measurements CSV without a frequency row")


SPEC_SETTINGS = re.compile(r'("hold": (?:true|false), "triggered": (?:true|false))\}')


def spectrum_csv(text):
    if '"reject_overload"' in text:
        return text
    new, n = SPEC_SETTINGS.subn(r'\1, "reject_overload": false}', text)
    assert n == 1, n
    return new


def update_files_traces(path):
    data, fmt = load(path)
    for key in ("csv", "csv_calibrated"):
        data[key]["measurements"] = measurements_csv(data[key]["measurements"])
        data[key]["spectrum"] = spectrum_csv(data[key]["spectrum"])
    print("files_traces: measurements and spectrum CSVs of csv and csv_calibrated updated")
    save(path, data, fmt)


def update_files_snapshots(path):
    data, fmt = load(path)
    grow = {}
    for snap, files in data["files"].items():
        for name, fn in (("measurements.csv", measurements_csv), ("spectrum.csv", spectrum_csv)):
            if name in files:
                old = files[name]
                files[name] = fn(old)
                grow[(snap, name)] = len(files[name].encode()) - len(old.encode())
    for item in data["listing"]:
        for f in item["files"]:
            f["bytes"] += grow.get((item["name"], f["file"]), 0)
    points = [0]

    def walk(v):
        if isinstance(v, dict):
            if v.get("key") == "measurements" and v.get("points") == 29:
                v["points"] = 36
                points[0] += 1
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    walk(data["steps"])
    print(f"files_snapshots: bytes added {sorted(set(grow.values()))}; measurement records to 36 points: {points[0]}")
    save(path, data, fmt)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    d, out = sys.argv[1], sys.argv[2]
    update_main_measure(os.path.join(d, "main_measure.json"))
    update_main_gateway(os.path.join(d, "main_gateway.json"))
    update_preview(os.path.join(d, "preview_monitor.json"), out)
    update_files_traces(os.path.join(d, "files_traces.json"))
    update_files_snapshots(os.path.join(d, "files_snapshots.json"))


if __name__ == "__main__":
    main()
