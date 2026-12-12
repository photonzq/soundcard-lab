"""Add the impulse result's new fields (rms_dbfs, periods, level; framework_plan.md, Section 40.5) to the gateway's
reference data for files_check (gateway/checks/data/files_snapshots.json and files_traces.json).

The saved fra_impulse.csv carries the fra_impulse record as its metadata line, which now holds three more fields after
`excitation`. The synthetic impulse of files_check has none set, so they read 0.0, 0 and "peak". Each text that holds
`"excitation": N, "calibration"` gets them inserted, and the listing's size of each such file grows by the bytes
inserted. The files keep their formatting (JSON with an indent of 1, as they round-trip).
Run from the repository's root:  python notes/framework/scripts_archive/fra_periodic/update_files_references.py
"""
import json
import re
from pathlib import Path

DATA = Path("gateway/checks/data")
PATTERN = re.compile(r'("excitation": -?\d+), ("calibration")')
INSERT = r'\1, "rms_dbfs": 0.0, "periods": 0, "level": "peak", \2'


def fix_strings(node, deltas, path=()):
    """Replace inside every string; record the byte growth of each string by its path."""
    if isinstance(node, dict):
        return {k: fix_strings(v, deltas, path + (k,)) for k, v in node.items()}
    if isinstance(node, list):
        return [fix_strings(v, deltas, path + (i,)) for i, v in enumerate(node)]
    if isinstance(node, str):
        new, n = PATTERN.subn(INSERT, node)
        if n:
            deltas[path] = len(new.encode("utf-8")) - len(node.encode("utf-8"))
        return new
    return node


for name in ("files_snapshots.json", "files_traces.json"):
    p = DATA / name
    raw = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    d = json.loads(raw)
    deltas = {}
    d = fix_strings(d, deltas)
    # the listing's sizes: files[snapshot][file] is a text whose size listing[i].files[j].bytes records
    grown = 0
    for snap in d.get("listing", []) if isinstance(d, dict) else []:
        for f in snap.get("files", []):
            delta = deltas.get(("files", snap.get("name"), f.get("file")))
            if delta and isinstance(f.get("bytes"), int):
                f["bytes"] += delta
                grown += 1
    out = json.dumps(d, indent=1, ensure_ascii=True).replace("\n", nl)
    p.write_bytes(out.encode("utf-8"))
    print(f"{name}: {len(deltas)} texts changed, {grown} listed sizes grown")
