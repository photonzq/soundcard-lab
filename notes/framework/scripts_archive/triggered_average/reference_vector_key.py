"""Bring the gateway's reference data up to the spectrum's new `vector` key (framework_plan.md, Section 52).

The state's spectrum record and the spectrum CSV's settings gain "vector": false, the default; the reference data are
maintained, not frozen. main_gateway.json: every state's spectrum record (under "fields"). files_traces.json and
files_snapshots.json: the spectrum CSVs' settings, and the snapshots' listing grows by the bytes added. Each file is
checked to round-trip through json before it is edited and is written back in its own format; a second run changes
nothing.

Usage: python reference_vector_key.py <gateway/checks/data>
"""
import json
import os
import sys

KEY = ', "vector": false'


def load(path):
    raw = open(path, encoding="utf-8", newline="").read()
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    fmt = {"crlf": crlf, "indent": 1 if text.startswith("{\n") else None, "ascii": "\\u" in text,
           "final": text.endswith("\n")}
    data = json.loads(text)
    if dump_text(data, fmt) != raw:
        sys.exit(f"{path}: does not round-trip through json unchanged; not edited")
    return data, fmt


def dump_text(data, fmt):
    s = json.dumps(data, indent=fmt["indent"], ensure_ascii=fmt["ascii"])
    if fmt["final"]:
        s += "\n"
    return s.replace("\n", "\r\n") if fmt["crlf"] else s


def save(path, data, fmt):
    open(path, "w", encoding="utf-8", newline="").write(dump_text(data, fmt))


def spectrum_csv(text):
    if '"vector"' in text:
        return text
    old = '"reject_overload": false}'
    assert text.count(old) == 1, text[:200]
    return text.replace(old, '"reject_overload": false' + KEY + "}")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    d = sys.argv[1]
    p = os.path.join(d, "main_gateway.json")
    data, fmt = load(p)
    n = 0

    def walk(v):
        nonlocal n
        if isinstance(v, dict):
            for k, x in v.items():
                if k in ("state", "fields") and isinstance(x, dict) and isinstance(x.get("spectrum"), dict):
                    if "vector" not in x["spectrum"]:
                        x["spectrum"]["vector"] = False
                        n += 1
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    walk(data)
    save(p, data, fmt)
    print(f"main_gateway: vector added to {n} spectrum records")
    p = os.path.join(d, "files_traces.json")
    data, fmt = load(p)
    for key in ("csv", "csv_calibrated"):
        data[key]["spectrum"] = spectrum_csv(data[key]["spectrum"])
    save(p, data, fmt)
    print("files_traces: the spectrum CSVs updated")
    p = os.path.join(d, "files_snapshots.json")
    data, fmt = load(p)
    grow = {}
    for snap, files in data["files"].items():
        if "spectrum.csv" in files:
            old = files["spectrum.csv"]
            files["spectrum.csv"] = spectrum_csv(old)
            grow[snap] = len(files["spectrum.csv"].encode()) - len(old.encode())
    for item in data["listing"]:
        for f in item["files"]:
            if f["file"] == "spectrum.csv":
                f["bytes"] += grow.get(item["name"], 0)
    save(p, data, fmt)
    print(f"files_snapshots: bytes added {sorted(set(grow.values()))}")


if __name__ == "__main__":
    main()
