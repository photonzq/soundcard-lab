"""main_processing.json and main_gateway.json (gateway/checks/data) for Heinzel's flat tops and HFT144D as the
spectrum's default window (framework_plan.md, Section 61). Run from the repository root on the files before the change.

main_processing.json gains the noise bandwidth, the lobe half width and the 16-point values of hft90d, hft116d and
hft144d from scm_client/processing.py, encoded as gateway_port/reference_tools/main_reference.py encoded the others. In
main_gateway.json the steps that take the spectrum's window from the default state, up to the first message that names
a window, get hft144d: in their state (the window and its noise bandwidth) and in the spectrum command they send
(iargs[1], the window's code)."""
import base64
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / "frontend"))
from scm_client import layout as L  # noqa: E402
from scm_client import processing as P  # noqa: E402

ALPHABET = str.maketrans("NSUnsu", "!#$%&*")  # as main_reference.py
NEW = ("hft90d", "hft116d", "hft144d")
SPECTRUM_SET = 33  # the engine's command code (interfaces.md, Section 9)


def f64(a):
    raw = np.ascontiguousarray(a, dtype="<f8").tobytes()
    return {"f64": base64.b64encode(raw).decode("ascii").translate(ALPHABET)}


def processing():
    path = ROOT / "gateway" / "checks" / "data" / "main_processing.json"
    d = json.loads(path.read_text(encoding="utf-8"))
    for k in NEW:
        if k in d["enbw"]:
            sys.exit(f"main_processing.json already has {k}")
        d["enbw"][k] = P.window_enbw_bins(k)
        d["lobe"][k] = P.LOBE_HALF_WIDTH[k]
        d["windows16"][k] = f64(P.window(k, 16))
    path.write_text(json.dumps(d), encoding="utf-8")
    print("main_processing.json: enbw, lobe and windows16 for", ", ".join(NEW))


def gateway():
    path = ROOT / "gateway" / "checks" / "data" / "main_gateway.json"
    d = json.loads(path.read_text(encoding="utf-8"))
    old_enbw, new_enbw = P.window_enbw_bins("flattop"), P.window_enbw_bins("hft144d")
    counts = {"window": 0, "enbw_bins": 0, "command": 0}
    for name, sc in d["scenarios"].items():
        for i, st in enumerate(sc["steps"]):
            msg = st.get("message") or {}
            if msg.get("type") == "spectrum" and "window" in msg:
                break  # from here on the window is the one a message named
            spec = st.get("fields", {}).get("spectrum")
            if spec is None or spec.get("window") != "flattop":
                sys.exit(f"{name} step {i}: expected the default window flattop, found {spec and spec.get('window')}")
            spec["window"] = "hft144d"
            counts["window"] += 1
            if "enbw_bins" in spec:
                if spec["enbw_bins"] != old_enbw:
                    sys.exit(f"{name} step {i}: enbw_bins {spec['enbw_bins']} is not the flat top's")
                spec["enbw_bins"] = new_enbw
                counts["enbw_bins"] += 1
            for c in st.get("commands", []):
                if c.get("code") == SPECTRUM_SET:
                    if c["iargs"][1] != L.WINDOW_CODES["flattop"]:
                        sys.exit(f"{name} step {i}: the spectrum command's window code is {c['iargs'][1]}")
                    c["iargs"][1] = L.WINDOW_CODES["hft144d"]
                    counts["command"] += 1
    path.write_text(json.dumps(d), encoding="utf-8")
    print("main_gateway.json:", counts)


if __name__ == "__main__":
    processing()
    gateway()
