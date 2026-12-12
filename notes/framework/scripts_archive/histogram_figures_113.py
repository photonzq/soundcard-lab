"""The histogram's figures after the recording's Section 41.5 took Figures 110 to 112 and the histogram's became 113 to
115 (d6ba362): the pointers that commit left, Table 82's first row in framework_plan.md and the rows of
scripts_archive/README.md (the figure script's output as it is now; the historical rows with the new numbers added).
Argument: the repository root.

    python histogram_figures_113.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: {n} occurrences of {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


edit("notes/framework/framework_plan.md", [
    ("the engine, with a command and a results slot | The gateway (Figures 110 and 111) |",
     "the engine, with a command and a results slot | The gateway (Figures 113 and 114) |"),
])
edit("notes/framework/scripts_archive/README.md", [
    ("(limited). | Figures 110 and 111, `framework_histogram_gateway`, `framework_histogram_traces` |",
     "(limited). | Figures 113 and 114, `framework_histogram_gateway`, `framework_histogram_traces` |"),
    ("Meters page (Figures 110 and 111, Table 81, Eqs. 130 to 135, now Table 82 and Eqs. 135 to 140)",
     "Meters page (Figures 110 and 111, Table 81, Eqs. 130 to 135, now Figures 113 and 114, Table 82 and Eqs. 135 to "
     "140)"),
    ("Section 41 (now 42): Figures 110 and 111 first cited by their own names,",
     "Section 41 (now 42): Figures 110 and 111 (now 113 and 114) first cited by their own names,"),
    ("Figures 110 to 112 kept) with every pointer in the plan",
     "Figures 110 to 112 kept, which became 113 to 115 in d6ba362) with every pointer in the plan"),
    ("before the histogram's Table 82. Argument: the repository root. | Historical |\n",
     "before the histogram's Table 82. Argument: the repository root. | Historical |\n"
     "| `histogram_figures_113.py` | After the recording's Section 41.5 took Figures 110 to 112 (d6ba362): Table 82's "
     "first row of the plan and these rows brought to the histogram's Figures 113 to 115. Argument: the repository "
     "root. | Historical |\n"),
])
