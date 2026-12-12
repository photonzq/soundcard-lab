"""Brings gateway/checks/data/filter_analysis.json up to date after a deliberate change of the filter analysis (the
reference data is maintained, not frozen): runs the gateway's filter_check with FILTER_CHECK_DUMP set, takes the
analyses it prints ("ANALYSIS_JSON <case> <json>") and replaces the "plots" of the cases named, leaving every other case
as it was. Prints each case replaced and what changed in its arrays' lengths.
Usage: python filter_analysis_reference.py <filter_check program> <gateway source folder> <case> [<case> ...]
"""
import json
import os
import subprocess
import sys
from pathlib import Path

exe, src, cases = sys.argv[1], Path(sys.argv[2]), [int(c) for c in sys.argv[3:]]
env = dict(os.environ, FILTER_CHECK_DUMP="1", GATEWAY_SOURCE_DIR=str(src))
out = subprocess.run([exe], capture_output=True, text=True, env=env).stdout
dumped = {}
for line in out.splitlines():
    if line.startswith("ANALYSIS_JSON "):
        _, i, text = line.split(" ", 2)
        dumped[int(i)] = json.loads(text)
path = src / "checks" / "data" / "filter_analysis.json"
data = json.loads(path.read_text(encoding="utf-8"))
for i in cases:
    old, new = data[i]["plots"], dumped[i]
    lengths = {k: (len(old.get(k, [])), len(v)) for k, v in new.items() if isinstance(v, list)
               and len(old.get(k, [])) != len(v)}
    data[i]["plots"] = new
    print(f"case {i}: plots replaced; array lengths changed (old, new): {lengths or 'none'}")
path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
