"""Gateway reference data after the J-test reading's settings joined the main page's measure state (interfaces.md,
Section 18.1): every "measure" object of gateway/checks/data/main_gateway.json gains "jtest": 0 and
"jtest_margin_db": 10.0, the defaults, which the scenarios never change. Nothing else in the file changes; the
script refuses to run twice. Argument: the repository root.
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
path = root / "gateway" / "checks" / "data" / "main_gateway.json"
raw = path.read_bytes().decode("utf-8")
if '"jtest"' in raw:
    sys.exit("main_gateway.json already holds the J-test settings")
pattern = re.compile(r'("measure": \{"f_lo": [^,{}]+, "f_hi": [^,{}]+, "harmonics": [^,{}]+)\}')
new, n = pattern.subn(r'\1, "jtest": 0, "jtest_margin_db": 10.0}', raw)
left = len(re.findall(r'"measure": \{', new)) - n
print(f"measure objects changed: {n}; other measure objects left: {left}")
if left:
    sys.exit("a measure object of another shape is in the file: look at it first")
path.write_bytes(new.encode("utf-8"))
