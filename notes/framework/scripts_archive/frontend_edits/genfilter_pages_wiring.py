"""Wires the generator filter's editor (web/genfilter.js) into the Generator page's and the FRA page's scripts:
state and genfilter_view messages, the filter lines and their Edit buttons (interfaces.md, Section 24.5). Keeps each
file's line endings. Usage: python edit_pages_js.py <repository root>"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        assert t.count(old) == 1, (rel, old[:70])
        t = t.replace(old, new)
    p.write_bytes(t.replace("\n", nl).encode("utf-8"))
    print("edited", rel)


edit("frontend/web/generator.js", [
    # the filter lines follow the gateway with the rest of the dialogs
    ('''        $("d-bursts-sum").textContent = s.burst_period > 0 ? `Bursts: ${s.burst_on} s on every ${s.burst_period} s` :
            "Bursts: off";
    }
''', '''        $("d-bursts-sum").textContent = s.burst_period > 0 ? `Bursts: ${s.burst_on} s on every ${s.burst_period} s` :
            "Bursts: off";
        GenFilter.line($("d-filter"), `source${editing}`);
    }
    GenFilter.line($("t-filter"), `tone${toneIndex}`);
'''),
    ('''    showDiagram(m);
    setTriggerOptions(m.output ? m.output.channels : 0);
''', '''    showDiagram(m);
    GenFilter.update(m);  // the generator filters applied (interfaces.md, Section 24.5)
    setTriggerOptions(m.output ? m.output.channels : 0);
'''),
    ('''            else if (m.type === "out_readout") showOutReadout(m);
''', '''            else if (m.type === "out_readout") showOutReadout(m);
            else if (m.type === "genfilter_view") GenFilter.view(m);
'''),
    ('''$("t-close").addEventListener("click", () => $("tone-dialog").close());
''', '''$("t-close").addEventListener("click", () => $("tone-dialog").close());
// The filter on the tone's or the source's generator slot (Section 24.5): its editor, a dialog of its own (genfilter.js).
GenFilter.init({send});
$("t-filter-edit").addEventListener("click", () =>
    GenFilter.open(`tone${toneIndex}`, rowName(toneIndex === 0 ? 0 : SOURCES + toneIndex), $("tone-dialog")));
$("d-filter-edit").addEventListener("click", () => {
    if (editing !== null) GenFilter.open(`source${editing}`, rowName(editing + 1), $("src-dialog"));
});
'''),
])

edit("frontend/web/fra.js", [
    ('''            deviceState = m;
            // the calibration in force (Section 22.4); when it or the units it allows change, the page redraws at once
            CalUnits.update(m);
            showState();
''', '''            deviceState = m;
            // the calibration in force (Section 22.4); when it or the units it allows change, the page redraws at once
            CalUnits.update(m);
            GenFilter.update(m);  // the excitation's filter (interfaces.md, Section 24.5)
            GenFilter.line(el("gf-sum"), "fra");
            showState();
'''),
    ('''        else if (m.type === "fra_result") showResult(m);
''', '''        else if (m.type === "fra_result") showResult(m);
        else if (m.type === "genfilter_view") GenFilter.view(m);
'''),
])
