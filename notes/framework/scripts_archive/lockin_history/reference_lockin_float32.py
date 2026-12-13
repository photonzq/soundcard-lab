"""Maintain files_check's reference data for the lock-in history's CSV written in the shortest digits of each 32-bit
value (framework_plan.md, Section 54.7; the gateway's repr_float32).

In gateway/checks/data/files_traces.json (csv.lockin_stream, csv_calibrated.lockin_stream), files_snapshots.json
(each snapshot's lockin_stream.csv, and its size in the listing) and files_calexport.json (the cases of key
lockin_stream that stay 32-bit: a case whose calibration adds the _V columns is written in full digits, as
calexport.cpp marks such a trace 64-bit), every value cell of the rows (not the time, not the
comment lines or the header) is rewritten from the repr of the double to the shortest digits that read back to the
32-bit value, laid out as Python's repr lays out a float. Run once; a second run changes nothing.

Run from the repository's root:  python notes/framework/scripts_archive/lockin_history/reference_lockin_float32.py
"""
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "gateway" / "checks" / "data"


def repr32(x):
    """The shortest digits of float32(x), in Python's layout of a float (fixed from 1e-4 to 1e16, else d.ddde+XX)."""
    f = np.float32(x)
    if f == 0:
        return "-0.0" if np.signbit(f) else "0.0"
    sci = np.format_float_scientific(f, unique=True, trim="-", exp_digits=1)  # e.g. -4.8e+0
    neg = sci.startswith("-")
    mant, ex = sci.lstrip("-").split("e")
    digits = mant.replace(".", "").rstrip("0") or "0"
    e = int(ex)
    if -4 <= e < 16:
        if e >= 0:
            ip = e + 1
            whole = (digits + "0" * ip)[:ip]
            frac = digits[ip:] or "0"
            out = whole + "." + frac
        else:
            out = "0." + "0" * (-e - 1) + digits
    else:
        out = digits[0] + ("." + digits[1:] if len(digits) > 1 else "") + "e%s%02d" % ("-" if e < 0 else "+", abs(e))
    return ("-" if neg else "") + out


def rewrite_csv(text):
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(eol)
    out = []
    header_seen = False
    for line in lines:
        if not line or line.startswith("#"):
            out.append(line)
            continue
        if not header_seen:  # the column header
            header_seen = True
            out.append(line)
            continue
        cells = line.split(",")
        out.append(",".join([cells[0]] + [repr32(float(c)) if c else "" for c in cells[1:]]))
    return eol.join(out)


def save(p, d, original):
    """Write as the file was written (json.dumps with indent 1, ASCII escapes, its own ending)."""
    end = original[len(original.rstrip()):]
    p.write_text(json.dumps(d, indent=1) + end, encoding="utf-8")


def main():
    p = DATA / "files_traces.json"
    original = p.read_text(encoding="utf-8")
    d = json.loads(original)
    n = 0
    for group in ("csv", "csv_calibrated"):
        if "lockin_stream" in d.get(group, {}):
            d[group]["lockin_stream"] = rewrite_csv(d[group]["lockin_stream"])
            n += 1
    save(p, d, original)
    print("files_traces.json:", n, "texts")

    p = DATA / "files_snapshots.json"
    original = p.read_text(encoding="utf-8")
    d = json.loads(original)
    sizes = {}
    for name, files in d["files"].items():
        if "lockin_stream.csv" in files:
            files["lockin_stream.csv"] = rewrite_csv(files["lockin_stream.csv"])
            sizes[name] = len(files["lockin_stream.csv"].encode("utf-8"))
    for item in d["listing"]:
        for f in item["files"]:
            if f["file"] == "lockin_stream.csv" and item["name"] in sizes:
                f["bytes"] = sizes[item["name"]]
    save(p, d, original)
    print("files_snapshots.json:", len(sizes), "snapshots", sizes)

    p = DATA / "files_calexport.json"
    original = p.read_text(encoding="utf-8")
    d = json.loads(original)
    n = 0
    for case in d["cases"]:
        header = [l for l in case.get("csv", "").split("\n") if l and not l.startswith("#")][:1]
        if case.get("key") == "lockin_stream" and header and "_V" not in header[0]:
            case["csv"] = rewrite_csv(case["csv"])
            n += 1
    save(p, d, original)
    print("files_calexport.json:", n, "cases")


if __name__ == "__main__":
    main()
