"""The scope's two rules for taking triggers in the documentation: ../interfaces.md Sections 24.1 and 24.6, and
../../tonebench_analysis.md Section 3.3.

    python overlap_rule_docs.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        assert s.count(old) == 1, (rel, old[:70])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


edit("notes/framework/interfaces.md", [
    ("""### 24.1 Every trace, and no frame in two traces

A picture of every trace needs every trigger. The scope keeps each accepted trigger in a queue of 1024 until its
post-trigger frames have arrived, and the trigger detector's scan, which stores at most 64 triggers per call, says how
far it got when its output is full, so that the next scan goes on from that frame; `ScopeState.dropped` counts accepted
triggers lost to a full queue.

A trigger at the fractional input index $t$ is accepted when it lies at least the holdoff after the trigger accepted
before it, when at least $p$ frames precede it ($p$ the pre-trigger frames), and when its trace, which starts at
$s = \\lfloor t \\rfloor + 1 - p$ and spans $S$ frames, starts at or after the end of the trace accepted before it. The
last rule means that traces do not overlap: every frame belongs to at most one trace, and the picture counts every
moment of the signal once. For a trigger that repeats exactly every $P$ frames, as the generator trigger does, the
scope takes every $\\lceil S/P \\rceil$-th trigger, so it takes
""", """### 24.1 Every trace while the persistence is on, one trigger at a time while it is off

A picture of every trace needs every trigger, while a scope that shows only the newest trace needs one trigger at a
time. The scope therefore has two rules, and the persistence chooses between them (`scope_every_trace`; the user's
decision). In both, a trigger at the fractional input index $t$ is taken only when it lies at least the holdoff after
the trigger taken before it and at least $p$ frames precede it ($p$ the pre-trigger frames); its trace starts at
$s = \\lfloor t \\rfloor + 1 - p$ and spans $S$ frames.

**Persistence off: one trigger at a time.** A taken trigger waits for its post-trigger frames; the triggers that come
while it waits are passed over, and the frames after its trace has been taken decide the next one. A trace may then
start inside the one before it, and the page sees about one trace per poll of the processing thread (a few
milliseconds of capture). This is the scope's rule from before the persistence was built.

**Persistence on: every trace, no frame in two traces.** Every trigger whose trace starts at or after the end of the
trace taken before it waits in a queue of 1024 until its post-trigger frames have arrived, and the trigger detector's
scan, which stores at most 64 triggers per call, says how far it got when its output is full, so that the next scan
goes on from that frame (the scan does this under both rules); `ScopeState.dropped` counts accepted triggers lost to a
full queue. Traces do not overlap: every frame belongs to at most one trace, and the picture counts every moment of the
signal once. For a trigger that repeats exactly every $P$ frames, as the generator trigger does, the scope takes every
$\\lceil S/P \\rceil$-th trigger, so it takes
"""),
    ("""`scope_feed` gives one ready trace per call. The live processor calls it until it has none, counts every trace into
the picture, and publishes only the newest trace of each poll in the scope slot, since a page draws only the newest.
""", """`scope_feed` gives one ready trace per call. The live processor calls it until it has none, counts every trace into
the picture while the persistence is on, and publishes only the newest trace of each poll in the scope slot, since a
page draws only the newest.
"""),
    ("""`dsp_checks` (`check_persistence`, and the scope modes of `check_trigger`): every trigger of a piece becomes a trace
(999 rising edges and 999 generator triggers in one piece of 1 s, read 64 per scan); normal mode on a clean 1 kHz sine
with a span of two periods takes a trace at every trigger whose trace does not overlap the one before, 499 in 1 s, as
the rule applied to the detector's own times gives (before the rule, the check expected one trace per block of 480
frames, 100); refused sizes and ranges;""", """`dsp_checks` (`check_persistence`, and the scope modes of `check_trigger`): with every trace, every trigger of a
piece becomes a trace (999 rising edges and 999 generator triggers in one piece of 1 s, read 64 per scan), and with one
trigger at a time such a piece gives one; normal mode on a clean 1 kHz sine fed in blocks of 480 frames with a span of
two periods gives one trace per block, 100 in 1 s, with one trigger at a time, and with every trace a trace at every
trigger whose trace does not overlap the one before, 499, as the rule applied to the detector's own times gives;
refused sizes and ranges;"""),
])

edit("notes/tonebench_analysis.md", [
    ("""there (`framework/interfaces.md`, Section 24): the scope keeps every accepted trigger in a queue until its
post-trigger frames have arrived, takes records that do not overlap (each must start at or after the end of the one
before, the rule assumed in Eq. 4's example), adds each record to a hit buffer per channel,""",
     """there (`framework/interfaces.md`, Section 24): while the persistence is on, the scope keeps every accepted trigger
in a queue until its post-trigger frames have arrived, takes records that do not overlap (each must start at or after
the end of the one before, the rule assumed in Eq. 4's example; with the persistence off it takes one trigger at a
time, as before), adds each record to a hit buffer per channel,"""),
])
print("ok")
