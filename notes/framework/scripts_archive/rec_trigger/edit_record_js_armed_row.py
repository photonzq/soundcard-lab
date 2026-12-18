"""The Record panel's armed row as the rendered panel showed it (recording.md, Section 7.10): Disarm and Stop kept
together at the row's right (one flex item), and the waiting line shortened to "Armed repeatedly, waiting; 2 events",
which the panel's width holds; record_page_check.js follows. Argument: the repository root."""
import sys
from pathlib import Path
root = Path(sys.argv[1])
def edit(rel, pairs):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:70])
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")
edit("frontend/web/record.js", [
("""            const acts = !r.alive ? `<button data-act="forget" data-pid="${r.pid}">Forget</button>`
                : (t && t.armed ? `<button data-act="disarm" data-pid="${r.pid}">Disarm</button> ` : "") +
                  `<button data-act="stop" data-pid="${r.pid}">Stop</button>`;""",
"""            // Disarm and Stop side by side at the right: one item of the line's flex row
            const acts = !r.alive ? `<button data-act="forget" data-pid="${r.pid}">Forget</button>`
                : t && t.armed ? `<span><button data-act="disarm" data-pid="${r.pid}">Disarm</button> ` +
                                 `<button data-act="stop" data-pid="${r.pid}">Stop</button></span>`
                : `<button data-act="stop" data-pid="${r.pid}">Stop</button>`;"""),
("""        else st = `Armed ${how}, waiting for a trigger; ${box(t.events, 4)} event` + (t.events === 1 ? "" : "s") + " so far";""",
"""        else st = `Armed ${how}, waiting; ${box(t.events, 4)} event` + (t.events === 1 ? "" : "s");"""),
])
edit("frontend/checks/record_page_check.js", [
("""      armText().includes("Armed repeatedly, waiting for a trigger; 0 events so far") &&""",
"""      armText().includes("Armed repeatedly, waiting; 0 events") &&"""),
])
print("ok")
