"""The main page's reference data after its overlap, average-time and harmonics caps were removed (plan Section 57):
the no-stream scenario's spectrum message asks for an overlap of 0.9 and 10^9 s, which the gateway used to make 0.875
and 86400 s, and its measure message for 70.6 harmonics, which became 50; now the state keeps 0.9, 10^9 s and 70.
Every later state of the scenario carries them. Run once from the repository's root."""
import json
from pathlib import Path

p = Path("gateway/checks/data/main_gateway.json")
raw = p.read_bytes().decode("utf-8")
d = json.loads(raw)
steps = d["scenarios"]["nostream"]["steps"]
n = 0
for i, st in enumerate(steps):
    f = st.get("fields") or {}
    sp = f.get("spectrum")
    if i >= 3 and isinstance(sp, dict):
        if sp.get("overlap") == 0.875:
            sp["overlap"] = 0.9
            n += 1
        if sp.get("seconds") == 86400.0:
            sp["seconds"] = 1e9
            n += 1
    me = f.get("measure")
    if i == 6 and isinstance(me, dict) and me.get("harmonics") == 50:
        me["harmonics"] = 70
        n += 1
indent = 1 if raw.startswith("{\n ") and not raw.startswith("{\n  ") else (2 if raw.startswith("{\n  ") else None)
text = json.dumps(d, indent=indent, ensure_ascii=False)
p.write_bytes((text + ("\n" if raw.endswith("\n") else "")).encode("utf-8"))
print("updated", p, n, "values")
