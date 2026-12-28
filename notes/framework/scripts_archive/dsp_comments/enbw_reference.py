"""Brings the noise bandwidth (enbw_hz) in the input filter's reference data up to date from the Python twin,
frontend/scm_client/input_filter.py, after the integral was changed to keep the point at 0 Hz:
  gateway/checks/data/filter_analysis.json  every case's plots.enbw_hz (the case gives cfg and fs);
  gateway/checks/data/filter_messages.json  every plots.enbw_hz in the pages' filter views (applied and preview, each
                                            with its cfg, and the view's fs).
Only enbw_hz is replaced; every other value stays as it was. Each file is first checked to be reproduced byte for byte
by the JSON writer, so that the only differences are these values. Before a value is replaced, the old integral
(the 0 Hz point dropped) is evaluated for the same design and must reproduce the stored value within 1e-9 relative,
which shows that the design was rebuilt from the right settings; a value already up to date is reproduced by the new one
instead. Prints each value's old and new number and their ratio. Running it again changes nothing.
Usage: python -I enbw_reference.py <repository root>
"""
import json
import sys
from pathlib import Path

import numpy as np

root = Path(sys.argv[1])
sys.path.insert(0, str(root / "frontend"))
from scm_client import input_filter as IF  # noqa: E402


def enbw(d, fs, drop_dc):
    f_ref = IF.analysis(d, fs, time_responses=False)["f_ref"]
    fl = np.linspace(0.0, 0.5 * fs, 1 << 13)
    if drop_dc:
        fl = fl[1:]
    g_ref = abs(IF.response(d, [f_ref], fs)[0]) ** 2
    return float(np.trapezoid(np.abs(IF.response(d, fl, fs)) ** 2, fl) / g_ref) if g_ref > 0 else None


def replace(where, plots, cfg, fs):
    d = IF.design(cfg, fs)
    old = plots.get("enbw_hz")
    new = IF.analysis(d, fs, time_responses=False)["enbw_hz"]
    if old is not None and new is not None:
        before = enbw(d, fs, True)
        if abs(before - old) > 1e-9 * abs(old) and abs(new - old) > 1e-9 * abs(old):
            sys.exit(f"{where}: the stored {old!r} is neither the old integral's {before!r} nor the new {new!r}")
    plots["enbw_hz"] = new
    ratio = (new / old) if (old and new is not None) else float("nan")
    print(f"{where} at {fs:g} Hz: enbw_hz {old!r} -> {new!r} (new / old {ratio:.6f})")


def load(name, separators):
    path = root / "gateway" / "checks" / "data" / name
    raw = path.read_bytes()
    data = json.loads(raw.decode("utf-8"))
    dump = lambda obj: json.dumps(obj, ensure_ascii=False, separators=separators).encode("utf-8")  # noqa: E731
    if dump(data) != raw:
        sys.exit(f"{name}: the JSON writer does not reproduce the file byte for byte; nothing written")
    return path, data, dump


path, data, dump = load("filter_analysis.json", (",", ":"))
for i, case in enumerate(data):
    replace(f"filter_analysis case {i}", case["plots"], case["cfg"], case["fs"])
path.write_bytes(dump(data))

path, data, dump = load("filter_messages.json", (",", ":"))
for s, step in enumerate(data["steps"]):
    for g, page in enumerate(step.get("pages", [])):
        view = page.get("data")
        if not isinstance(view, dict) or "fs" not in view:
            continue
        for part in ("applied", "preview"):
            block = view.get(part)
            if isinstance(block, dict) and isinstance(block.get("plots"), dict) and "enbw_hz" in block["plots"]:
                replace(f"filter_messages step {s} page {g} {part}", block["plots"], block["cfg"], view["fs"])
path.write_bytes(dump(data))
