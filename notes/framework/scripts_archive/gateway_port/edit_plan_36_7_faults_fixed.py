"""Section 36.7 after the Python gateway's faults were fixed (python_gateway_faults.py) and the three the compiled
gateway had ported as is were fixed there too (compiled_gateway_shared_faults.py): the FRA phase is no longer a
deliberate difference, and the faults list says what each was, which gateways had it and how it was fixed.

Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
s = p.read_text(encoding="utf-8")

OLD_DIFF = """5. A result of the engine is accepted only when its sequence number is even (the record complete, Section 10 of the
   interface note).
6. When the FRA results are lost, the compiled gateway also resets the FRA phase to idle and marks the state changed;
   the Python gateway kept the stale phase (item 6 of the list below).
"""
NEW_DIFF = """5. A result of the engine is accepted only when its sequence number is even (the record complete, Section 10 of the
   interface note).
"""

OLD_FAULTS = """**Faults of the Python gateway found during the port.** Porting the code line by line exposed faults of the Python
gateway. They are recorded here and have not been fixed in the Python code; the compiled gateway does what was
intended.

1. The Filters page's plots are cached by `id()` of the design object (`gateway.py`, the key built from `id(d)`), so a
   new design that Python allocates at the address of a freed one shows the old plot.
2. `filt_seen`, the last filter result read, is not reset when the engine restarts, so the first results of the new
   engine are ignored until its sequence number passes the old one.
3. The Gaussian filter is dropped when an equaliser is applied beside it.
4. The preview of an odd-order low-pass filter is refused because an infinite value reaches the response.
5. `_resolve_tone_freq` raises an AttributeError when there is no input stream.
6. The FRA phase stays as it was after the results mapping is lost.
7. The held average of `end_to_end` steps now and then; this happens on both gateways, so it lies in the engine or
   the check, not in either gateway.
"""
NEW_FAULTS = """**Faults of the Python gateway found during the port, now fixed.** Porting the code line by line exposed seven
faults of the Python gateway. Three of them had been ported as is into the compiled gateway. The first six are now
fixed in the Python gateway, and the three shared ones in the compiled gateway too, so both behave alike;
`frontend/checks/gateway_faults_check.py` checks the Python fixes (it fails on the earlier code), and the compiled
gateway's `gen_check` its reference data written again from the fixed Python.

1. The Filters page's plots of the applied design were cached under `id()` of the design object, and Python reuses
   the identity of a freed object, so a new design could be shown with the old design's plots (in one check step an
   order-8 design came with the order-2 plots). Each stored design now carries a serial number, and the cache key uses
   it, as the compiled gateway's did from the start.
2. `filt_seen`, the number of the last filter result read, was not reset when the results mapping closed, so a new
   engine's filter slot was ignored until its count passed the old engine's. Both gateways now reset it there.
3. A channel whose only filter is the Gaussian FIR, applied beside an equaliser on another channel, was switched off:
   the per-channel load switched off any channel without sections, and the Gaussian has none, only a width. Both
   gateways now switch a channel off only when it has neither sections nor a Gaussian width.
4. The generator filter's preview of an odd-order low-pass, and of some odd-order high-passes, was refused. SciPy pairs
   an odd-order filter's roots so that one section has two zeros and one pole and another one zero and two poles, and
   each then carries a root at $z = 0$ that the other cancels; the pole-zero list trimmed such roots only within one
   section, so a pole at $z = 0$ remained, whose natural frequency $|f_s \\ln z| / 2\\pi$ is infinite and which JSON
   refuses. In both gateways a block's roots at the origin now cancel in pairs, and a root left at the origin, which
   has no image in the $s$-plane, is left out of the natural frequencies. All 408 previews of the high-pass and
   low-pass kinds tried (orders 1 to 8, three corners, 44.1, 48 and 96 kHz) are now answered.
5. `_resolve_tone_freq` read the engine's state record by attribute and by fields that do not exist, so the bin lock
   raised an AttributeError when no input stream was attached. It now takes the rate of the engine's input stream,
   or else of its output stream, from `_input_slot` and `_output_slot`, as the compiled gateway did.
6. The FRA phase stayed as it was after the results mapping closed, so a run that was measuring when the engine went
   away kept the pages' FRA row playing. Both gateways now return it to idle and tell the pages.
7. The held average of `end_to_end` steps now and then; this happens on both gateways, so it lies in the engine or
   the check, not in either gateway. It is not yet traced.
"""

for old, new in ((OLD_DIFF, NEW_DIFF), (OLD_FAULTS, NEW_FAULTS)):
    n = s.count(old)
    if n != 1:
        sys.exit(f"expected one match, found {n}: {old[:70]!r}")
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8", newline="")
print("framework_plan.md: 2 edits")
