"""The Impedance service's reference data after its settle and dwell clamps lost their upper and old lower bounds
(plan Section 57): the settings message of the clamp test asks for a settle of 1 ms and a dwell of 10^9 ms, which the
gateway used to make 10 ms and 2000 ms; now they become 5 ms (the step's ramp) and stay 10^9 ms. Every later state and
stepped start carries the new values (settle 0.005 s, dwell 10^6 s in the start command). Run once from the
repository's root."""
from pathlib import Path

p = Path("gateway/checks/data/impedance_service.json")
s = p.read_bytes().decode("utf-8")
pos = s.index('"settle_ms": 1, "dwell_ms": 1000000000.0')
head, tail = s[:pos], s[pos:]
pairs = [('settle_ms": 10.0', 'settle_ms": 5.0', 115), ('settle_ms\\": 10.0', 'settle_ms\\": 5.0', 11),
         ('dwell_ms": 2000.0', 'dwell_ms": 1000000000.0', 115), ('dwell_ms\\": 2000.0', 'dwell_ms\\": 1000000000.0', 11),
         ('0.01, 2.0, 0.0]', '0.005, 1000000.0, 0.0]', 16)]
for a, b, n in pairs:
    assert tail.count(a) == n, (a, tail.count(a))
    tail = tail.replace(a, b)
p.write_bytes((head + tail).encode("utf-8"))
print("updated", p)
