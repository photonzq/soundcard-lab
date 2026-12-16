"""The FRA page's history: a new measurement hides the others (the user's choice; interfaces.md, Section 30.6). The
note's sentence and fra_page_check.js follow: a new measurement shown alone, the one before hidden; a click showing a
hidden measurement and picking it last before the two colours are compared; one click to pick the hidden reference
before Delete; the sweep section's step back to run 21's sweep. Each anchor must occur exactly once; the files keep
their line ends.
Usage: python fra_history_hide_others.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])

NOTE = [
    ("measurement is shown and picked last; the others keep their state.",
     "measurement is shown and picked last, and the others are hidden (the user's choice); a click shows them again."),
]

CHECK = [
    ("        check(\"history: and shown with the one before (count shown)\", run(\"FraHistory.shown().length\"), 2, 0);\n",
     "        check(\"history: and shown alone, the one before hidden (count shown)\", run(\"FraHistory.shown().length\"), 1, 0);\n"),
    ("        check(\"history: the two shown have two colours (1 = differ)\",\n"
     "              run(`FraHistory.colour(${idOf(21)}) !== FraHistory.colour(${idOf(22)})`) ? 1 : 0, 1, 0);\n",
     ""),
    ("        const click21 = () => rowsNow().find(b => b.dataset.id === String(idOf(21))).dispatch(\"click\");\n"
     "        click21();\n",
     "        const click21 = () => rowsNow().find(b => b.dataset.id === String(idOf(21))).dispatch(\"click\");\n"
     "        click21();\n"
     "        check(\"history: a click shows a hidden measurement and picks it last (run 21)\", lastRun(), 21, 0);\n"
     "        check(\"history: the two shown have two colours (1 = differ)\",\n"
     "              run(`FraHistory.colour(${idOf(21)}) !== FraHistory.colour(${idOf(22)})`) ? 1 : 0, 1, 0);\n"
     "        click21();\n"),
    # run 24 hid run 21: one click shows it and picks it last before Delete
    ("        rowsNow().find(b => b.dataset.id === String(idOf(21))).dispatch(\"click\");\n"
     "        rowsNow().find(b => b.dataset.id === String(idOf(21))).dispatch(\"click\");\n"
     "        $(\"hist-del\").dispatch(\"click\");\n",
     "        rowsNow().find(b => b.dataset.id === String(idOf(21))).dispatch(\"click\");  // hidden by run 24: shown, picked\n"
     "        $(\"hist-del\").dispatch(\"click\");\n"),
    ("        vm.runInContext(\"FraHistory.toggle(FraHistory.last().id)\", sandbox);  // hidden again: run 21's sweep picked last\n",
     "        // run 23 hidden again and run 21's sweep, which run 23 hid, shown and picked last\n"
     "        vm.runInContext(\"FraHistory.toggle(FraHistory.last().id); FraHistory.toggle(FraHistory.list().find(e => \" +\n"
     "                        \"e.result.method === 'impulse' && e.result.run === 21).id)\", sandbox);\n"),
]


def edit(path, reps):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in reps:
        assert t.count(old) == 1, old[:70]
        t = t.replace(old, new)
    path.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


edit(ROOT / "notes/framework/interfaces.md", NOTE)
edit(ROOT / "frontend/checks/fra_page_check.js", CHECK)
print("done: the note and the check")
