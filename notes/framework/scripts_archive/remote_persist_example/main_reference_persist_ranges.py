"""The main page's reference data (gateway/checks/data/main_gateway.json) with the state's persist.ranges, which the
gateway now writes (framework_plan.md, Section 50.13, the user's first way for a program that only reads a page's
persistence; interfaces.md, Section 24.5): every scenario starts with an empty list (main_init resets the record to
state_defaults.inc's), and a persist message whose "ranges" is an array replaces the list with its first 8 entries
that are pairs of finite numbers with the lower below the upper, as reals (persist_message and persist_ranges_state in
gateway/src/main_page.cpp). Every step's persist fields get the list in force after the step's message. The file is
written back in its own layout (json.dumps without indentation reproduces it byte for byte). Run once from the
repository's root."""
import json
import math
from pathlib import Path

p = Path("gateway/checks/data/main_gateway.json")
raw = p.read_bytes().decode("utf-8")
d = json.loads(raw)
assert json.dumps(d) == raw.rstrip("\n"), "the file's layout is not json.dumps's; stop"


def valid_ranges(rv):
    out = []
    for pair in rv[:8]:  # kPersistMaxChannels entries looked at
        if not isinstance(pair, list) or len(pair) < 2:
            continue
        lo, hi = pair[0], pair[1]
        if not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (lo, hi)):
            continue
        lo, hi = float(lo), float(hi)
        if math.isfinite(lo) and math.isfinite(hi) and lo < hi:
            out.append([lo, hi])
    return out


n = 0
for name, sc in d["scenarios"].items():
    ranges = []
    for k, st in enumerate(sc["steps"]):
        msg = st.get("message")
        if k > 0 and isinstance(msg, dict) and msg.get("type") == "persist" and isinstance(msg.get("ranges"), list):
            ranges = valid_ranges(msg["ranges"])
        f = st.get("fields") or {}
        if isinstance(f.get("persist"), dict):
            f["persist"]["ranges"] = [list(r) for r in ranges]
            n += 1
            if ranges:
                print(f"{name} step {k}: ranges {ranges}")
text = json.dumps(d)
p.write_bytes((text + ("\n" if raw.endswith("\n") else "")).encode("utf-8"))
print("updated", p, n, "persist records")
