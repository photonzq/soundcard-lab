"""The FRA reply checks in dsp_checks.cpp after the arbitrary ranges were removed (plan Section 57): each case now uses a
value the new rules still refuse (a case the rules accept would start a run inside the check). Run once from the
repository's root."""
from pathlib import Path

p = Path("notes/framework/scripts_archive/engine_diagnostics/dsp_checks.cpp")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
pairs = [
    ('c = stepped; c.low_hz = 5.0; add("start at 5 Hz", c, "Start: 10 Hz or more.");',
     'c = stepped; c.low_hz = 0.0; add("start at 0 Hz", c, "Start: above 0 Hz.");'),
    ('c = stepped; c.level_dbfs = -80.0; add("stimulus peak -80 dBFS", c, "Stimulus: -75 dBFS or more.");',
     'c = stepped; c.level_dbfs = -std::numeric_limits<double>::infinity();\n'
     '    add("stimulus peak of minus infinity dBFS", c, "Stimulus level must be finite.");'),
    ('c = stepped; c.settle_s = 0.005; add("settle 5 ms", c, "Settle: 10 to 2000 ms.");',
     'c = stepped; c.settle_s = 0.004; add("settle 4 ms, under the 5 ms ramp", c, "Settle: at least 5 ms.");'),
    ('c = stepped; c.dwell_s = 3.0; add("dwell 3 s", c, "Minimum dwell: 50 to 2000 ms.");',
     'c = stepped; c.dwell_s = 0.0; add("dwell 0 s", c, "Minimum dwell: above 0 ms.");'),
    ('c = swept; c.tail_s = 6.0; add("sweep: tail 6 s", c, "Decay tail: 0.05 to 5 s.");',
     'c = swept; c.tail_s = 0.0; add("sweep: tail 0 s", c, "Decay tail: above 0 s.");'),
    ('c = swept; c.high_hz = 105.0; add("sweep: 100 to 105 Hz", c, "Stop must be 10 Hz above start.");',
     'c = swept; c.high_hz = 100.0; add("sweep: 100 to 100 Hz", c, "Stop must be above start.");'),
    ('c = swept; c.excitation = 4; c.order = 9; add("MLS of order 9", c, "Sequence order: 10 to 17.");',
     'c = swept; c.excitation = 4; c.order = 3; add("MLS of order 3", c, "Sequence order: 4 to 20.");'),
    ('c = swept; c.sweep_s = 0.1; add("sweep of 0.1 s", c, "Sweep: 0.25 to 8 s.");',
     'c = swept; c.sweep_s = 0.0; add("sweep of 0 s", c, "Sweep: above 0 s.");'),
    ('c = ext; c.sweep_s = 0.1; check_fra_text("external: timeout 0.1 s", external(c, in.v), "Trigger timeout: 0.25 to 60 s.");',
     'c = ext; c.sweep_s = 0.0; check_fra_text("external: timeout 0 s", external(c, in.v), "Trigger timeout: above 0 s.");'),
    ('c = ext; c.tail_s = 0.01; check_fra_text("external: tail 10 ms", external(c, in.v), "Decay tail: 0.05 to 5 s.");',
     'c = ext; c.tail_s = 0.0; check_fra_text("external: tail 0 s", external(c, in.v), "Decay tail: above 0 s.");'),
    ('c = ext; c.low_hz = 5.0; check_fra_text("external: start at 5 Hz", external(c, in.v), "Start: 10 Hz or more.");',
     'c = ext; c.low_hz = 0.0; check_fra_text("external: start at 0 Hz", external(c, in.v), "Start: above 0 Hz.");'),
]
for a, b in pairs:
    assert s.count(a) == 1, (s.count(a), a[:60])
    s = s.replace(a, b)
# the external 100 to 105 Hz case spans two lines
a = 'c = ext; c.high_hz = 105.0; check_fra_text("external: 100 to 105 Hz", external(c, in.v),'
i = s.index(a)
j = s.index(";", s.index("Stop must be 10 Hz above start.", i)) + 1
s = s[:i] + 'c = ext; c.high_hz = 100.0; check_fra_text("external: 100 to 100 Hz", external(c, in.v),\n' \
    '                                                "Stop must be above start.");' + s[j:]
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("patched", p)
