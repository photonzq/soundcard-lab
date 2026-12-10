"""framework_plan.md Section 36: scm_client/processing.py is written again by a compiled gateway (its scope and spectrum
serve the Generator page's output preview, its spectrogram the main page), so only the engine access is dropped: Table
71, the text of Section 36.1, the estimate of Section 36.5 and the figure script's parts (fig_gateway_port.py) follow.
Run from the repository root:  python notes/framework/scripts_archive/gateway_port/edit_plan_36_processing.py .
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
PLAN = ROOT / "notes" / "framework" / "framework_plan.md"
FIG = ROOT / "notes" / "framework" / "scripts_archive" / "fig_gateway_port.py"


def edit(path, pairs):
    s = path.read_text(encoding="utf-8")
    for old, new in pairs:
        if s.count(old) != 1:
            sys.exit(f"{path.name}: not found once: {old[:80]!r}")
        s = s.replace(old, new)
    path.write_text(s, encoding="utf-8", newline="\n")
    print(f"edited {path.name}")


edit(PLAN, [
    ("written again. The engine access (layout, shared memory, readers, results, 889 lines) re-declares in Python what the\n"
     "engine's headers `shm_layout.h` and `results_layout.h` already define, so a compiled gateway includes those headers.\n"
     "`scm_client/processing.py` (641 lines) computes the scope and the spectrum only when the engine publishes no results\n"
     "mapping, which the engine has published for a long time (interfaces.md, Sections 10 and 11). That leaves 9 358 lines to write again.",
     "written again. The engine access (layout, shared memory, readers, results, 889 lines) re-declares in Python what the\n"
     "engine's headers `shm_layout.h` and `results_layout.h` already define, so a compiled gateway includes those headers.\n"
     "`scm_client/processing.py` (641 lines) must be written again although the engine computes the main page's scope and\n"
     "spectrum (interfaces.md, Sections 10 and 11): its scope and spectrum compute the Generator page's preview of the\n"
     "output, and its spectrogram the main page's. That leaves 9 999 lines to write again."),
    ("| Measurements and decoding | `measure`, `monitor`, `fra`, `lockin`, `delta`, `levelsweep`, `meters`, `impedance`, "
     "`calexport`, `processing` | 2 498 | `processing` (641): the engine's scope and spectrum |",
     "| Measurements and decoding | `measure`, `monitor`, `fra`, `lockin`, `delta`, `levelsweep`, `meters`, `impedance`, "
     "`calexport`, `processing` | 2 498 | None: `processing` serves the preview and the spectrogram |"),
    ("| Total | | 10 888 | 1 530 |", "| Total | | 10 888 | 889 |"),
    ("*Figure 87. The gateway's Python by part (Table 71): the lines a compiled gateway writes again, and those it drops\n"
     "because the engine's headers or results already do the work.",
     "*Figure 87. The gateway's Python by part (Table 71): the lines a compiled gateway writes again, and those it drops\n"
     "because the engine's headers already define them."),
    ("The port writes again 9 358 lines of Python", "The port writes again 9 999 lines of Python"),
    ("$1.2 \\times 9\\,358 + 900 \\approx 12\\,000$ and $1.8 \\times 9\\,358 + 900 \\approx 17\\,700$ lines",
     "$1.2 \\times 9\\,999 + 900 \\approx 12\\,900$ and $1.8 \\times 9\\,999 + 900 \\approx 18\\,900$ lines"),
])

edit(FIG, [
    ("  framework_port_lines: the gateway's Python today, in lines per part, measured with wc -l on main; the part that a\n"
     "      port drops (the fallback scope and spectrum of scm_client.processing, and the layout readers that the engine's\n"
     "      headers replace) is shown apart.",
     "  framework_port_lines: the gateway's Python today, in lines per part, measured with wc -l on main; the part that a\n"
     "      port drops (the layout readers that the engine's headers replace) is shown apart."),
    ("     430 + 96 + 127 + 144 + 146 + 88 + 35 + 494 + 297, 641),",
     "     430 + 96 + 127 + 144 + 146 + 88 + 35 + 494 + 297 + 641, 0),"),
    ('label="Dropped: the engine\'s headers or results do it")', 'label="Dropped: the engine\'s headers do it")'),
])
