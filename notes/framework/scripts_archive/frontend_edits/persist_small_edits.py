"""Two small edits made inline while building the scope's persistence: the include of <algorithm> in
engine/src/persistence.cpp (std::min and std::swap of the dwell walk), with the header's description of the per-sample
rule, and the single-precision reference of the step's height in the per-sample checks of dsp_checks.cpp.

    python persist_small_edits.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        assert s.count(old) == 1, (rel, old[:60])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


edit("engine/src/persistence.cpp", [("#include <climits>", "#include <algorithm>\n#include <climits>")])
edit("engine/src/persistence.h", [(
    "// spread evenly over the pixels its straight line crosses: the picture shows where the waveform dwells, slow parts\n"
    "// brighter than fast edges, as on an analog scope.",
    "// shared among the pixels its straight line crosses in proportion to the time the line spends in each: the picture\n"
    "// shows where the waveform dwells, slow parts brighter than fast edges, as on an analog scope.")])
edit("notes/framework/scripts_archive/engine_diagnostics/dsp_checks.cpp", [(
    "    check(\"per sample: a row the step crosses whole holds 1/28.8 of its interval\", hits_at(&p, 0, 15, 32), 1.0 / 28.8,\n"
    "          1e-12);\n"
    "    check(\"per sample: rows 2 .. 29 of the step's column hold 28/28.8 of it\", steep, 28.0 / 28.8, 1e-12);\n",
    "    const double rows_crossed = 2.0 * static_cast<double>(0.9f) * 16.0;\n"
    "    check(\"per sample: a row the step crosses whole holds 1/28.8 of its interval\", hits_at(&p, 0, 15, 32),\n"
    "          1.0 / rows_crossed, 1e-12);\n"
    "    check(\"per sample: rows 2 .. 29 of the step's column hold 28/28.8 of it\", steep, 28.0 / rows_crossed, 1e-12);\n")])
print("ok")
