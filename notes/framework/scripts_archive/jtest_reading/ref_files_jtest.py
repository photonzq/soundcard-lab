"""Gateway reference data after the J-test reading's settings joined the measure state (interfaces.md, Section 18.1):
the Measurements CSV's settings line ("# info: {"band": ...}") now carries "jtest": 0 and "jtest_margin_db": 10.0
after the harmonics, as settings_copy writes every key of the settings. In gateway/checks/data/files_snapshots.json
and files_traces.json each such band gains the two keys, and in the snapshots' listing each measurements.csv grows by
the 37 characters added. The script refuses to run twice. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
data = root / "gateway" / "checks" / "data"
old = '\\"harmonics\\": 9}, \\"calibration\\"'
new = '\\"harmonics\\": 9, \\"jtest\\": 0, \\"jtest_margin_db\\": 10.0}, \\"calibration\\"'
added = len(', "jtest": 0, "jtest_margin_db": 10.0')
for name in ("files_snapshots.json", "files_traces.json"):
    path = data / name
    s = path.read_bytes().decode("utf-8")
    if "jtest" in s:
        sys.exit(f"{name} already holds the J-test settings")
    n = s.count(old)
    s = s.replace(old, new)
    m = 0
    for eol in ("\r\n", "\n"):  # a checkout may hold either line end
        listing_old = f'"file": "measurements.csv",{eol}     "bytes": 1128{eol}'
        m += s.count(listing_old)
        s = s.replace(listing_old, f'"file": "measurements.csv",{eol}     "bytes": {1128 + added}{eol}')
    print(f"{name}: bands changed {n}, listing sizes changed {m} (+{added})")
    path.write_bytes(s.encode("utf-8"))
