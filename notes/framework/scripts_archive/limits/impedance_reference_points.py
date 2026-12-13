"""The Impedance service's reference data after the 127-point cap was removed (plan Section 57): its settings message
asks for 500 points, which the gateway used to cut to 127; the state and the FRA start now carry 500. Run once from the
repository's root."""
from pathlib import Path

p = Path("gateway/checks/data/impedance_service.json")
s = p.read_bytes().decode("utf-8")
a, b = '"points": 127', '"iargs": [127, '
assert s.count(a) == 6 and s.count(b) == 2, (s.count(a), s.count(b))
s = s.replace(a, '"points": 500').replace(b, '"iargs": [500, ')
p.write_bytes(s.encode("utf-8"))
print("updated", p)
