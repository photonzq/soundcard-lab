"""Edit fig_tonebench_designs.py so that its diagram filters_ours shows the filter on each generator source as built
(the engine filters periodic sources exactly and sweeps and noise by a streaming filter), not as a suggestion.

Run once:  python edit_filters_ours_built.py
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = HERE / "fig_tonebench_designs.py"

OLD = '''    d = Diagram(cols=4, rows=3, verdict="Ours as built, with the additions this note suggests drawn dotted",
                verdict_kind="open", **GRID)
    d.block("gen", 0, 0, "Generator", ["in the engine"], role="acq")
    d.block("sf", 1, 0, "Stimulus filter", ["tones in closed", "form, periodic", "tables circularly"],
            role="suggest")
    d.block("dac", 2, 0, "Output", ["converter"], role="hw")
    d.block("dut", 3, 0, "Device under", ["test"], role="hw")
    d.block("raw", 2, 1, "Raw ring", ["lock-in, FRA,", "recorder read", "it raw"], role="acq")
    d.block("disp", 0, 2, "Scope, spectra,", ["meters"], role="page")
    d.block("flt", 1, 2, "Input filter stage", ["high-, low-pass,", "equaliser"], role="acq")
    d.block("add", 2, 2, "Notch, peaking,", ["linear-phase FIR"], role="suggest")
    d.block("adc", 3, 2, "Input", ["converter"], role="hw")
    d.link("gen", "sf", kind="optional")
    d.link("sf", "dac", kind="optional")
    d.link("dac", "dut")
    d.link("dut", "adc", sa="b", sb="t")
    # as built, the generator feeds the output directly: under the top row, through the gap
    g = d.blocks["gen"].side("b", 0.5)
    t = d.blocks["dac"].side("b", 0.3)
    y = g[1] - 0.20
    d.link(g, "dac", sb="b", fb=0.3, via=[(g[0], y), (t[0], y)])
    a = d.blocks["adc"].side("t", 0.2)'''

NEW = '''    d = Diagram(cols=4, rows=3, verdict="Ours as built, with the additions this note suggests drawn dotted",
                verdict_kind="open", **GRID)
    d.block("gen", 0, 0, "Generator", ["in the engine"], role="acq")
    d.block("sf", 1, 0, "Filter per source", ["periodic: exact;", "sweep, noise:", "streaming"], role="acq")
    d.block("dac", 2, 0, "Output", ["converter"], role="hw")
    d.block("dut", 3, 0, "Device under", ["test"], role="hw")
    d.block("raw", 2, 1, "Raw ring", ["lock-in, FRA,", "recorder read", "it raw"], role="acq")
    d.block("disp", 0, 2, "Scope, spectra,", ["meters"], role="page")
    d.block("flt", 1, 2, "Input filter stage", ["high-, low-pass,", "equaliser"], role="acq")
    d.block("add", 2, 2, "Notch, peaking,", ["linear-phase FIR"], role="suggest")
    d.block("adc", 3, 2, "Input", ["converter"], role="hw")
    d.link("gen", "sf")
    d.link("sf", "dac")
    d.link("dac", "dut")
    d.link("dut", "adc", sa="b", sb="t")
    a = d.blocks["adc"].side("t", 0.2)'''

s = P.read_text(encoding="utf-8")
if NEW in s:
    print("already applied")
else:
    assert s.count(OLD) == 1, s.count(OLD)
    s = s.replace(OLD, NEW)
    P.write_text(s, encoding="utf-8")
    print("applied")
