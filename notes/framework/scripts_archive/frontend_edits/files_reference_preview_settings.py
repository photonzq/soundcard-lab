"""gateway/checks/data/files_traces.json and files_snapshots.json: the preview's saved settings gain the phase
trigger's gen_ref, gen_number and gen_phase_deg after level, as files.cpp now saves them (the reference data is kept in
step with deliberate changes). Argument: the work tree.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1]) / "gateway" / "checks" / "data"
old = '\\"channel\\": 0, \\"level\\": 0.0, \\"nfft\\": 8192,'
new = '\\"channel\\": 0, \\"level\\": 0.0, \\"gen_ref\\": \\"tone\\", \\"gen_number\\": 0, \\"gen_phase_deg\\": 0.0, \\"nfft\\": 8192,'
for name, expected in (("files_traces.json", 4), ("files_snapshots.json", 8)):
    p = root / name
    s = p.read_text(encoding="utf-8")
    n = s.count(old)
    if n != expected:
        sys.exit(f"{name}: {n} places, expected {expected}")
    p.write_text(s.replace(old, new), encoding="utf-8", newline="")
    print(f"{name}: {n} places updated")

# The snapshots' listing gives each file's size: the preview's two CSV files grow by the 58 bytes of the three fields
# ('"gen_ref": "tone", ' 19 + '"gen_number": 0, ' 17 + '"gen_phase_deg": 0.0, ' 22).
import re

p = root / "files_snapshots.json"
s = p.read_text(encoding="utf-8")
s, a = re.subn(r'(out_scope\.csv",\s*"bytes": )1011\b', r"\g<1>1069", s)
s, b = re.subn(r'(out_spectrum\.csv",\s*"bytes": )544\b', r"\g<1>602", s)
if (a, b) != (4, 4):
    sys.exit(f"listing sizes: {a} and {b} places, expected 4 and 4")
p.write_text(s, encoding="utf-8", newline="")
print("files_snapshots.json: the listing's sizes of out_scope.csv and out_spectrum.csv updated (4 + 4)")
