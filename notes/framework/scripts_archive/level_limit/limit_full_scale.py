"""The output level limit at full scale by default (the user's decision: "don't limit it"): the engine's --limit-dbfs
default from -6 to 0 dBFS, with its help text; the decision in the plan's Table 18 and the contract's Section 15.4;
the frontend README; and fra_parallel_check.py, which must hold output 2 at a limit below its 0.9 FS tone, starting
its engine with --limit-dbfs -6 itself.

Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def patch(rel, pairs):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        if s.count(old) != 1:
            sys.exit(f"{rel}: not found once: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print("patched", rel)


patch("engine/apps/engine_main.cpp", [
    ('''        "  --limit-dbfs L       output level limit (default -6 dBFS)\\n"''',
     '''        "  --limit-dbfs L       output level limit (default 0 dBFS, full scale; lower it to protect a load)\\n"'''),
    ("""    o->limit_dbfs = -6;""",
     """    o->limit_dbfs = 0;  // full scale: no limit below it unless the user asks for one (framework_plan.md, Table 18)"""),
])
patch("notes/framework/framework_plan.md", [
    ("""| Output level limit | $-20$, $-6$ or 0 dBFS | Protection of loudspeakers, amplifiers and the device under test, against the largest stimulus available |""",
     """| Output level limit | $-20$, $-6$ or 0 dBFS; 0 dBFS by default, the user's decision ("don't limit it") | Protection of loudspeakers, amplifiers and the device under test, against the largest stimulus available. At 0 dBFS nothing is held below full scale, and full scale itself is still held (a 32-bit float sample above 1 would wrap in an exclusive-mode integer format); a lower limit is chosen per run with the engine's `--limit-dbfs` (until the code was changed the default was −6 dBFS) |"""),
])
patch("notes/framework/interfaces.md", [
    ("""The engine holds every output sample within a level limit that is set when it starts (`--limit-dbfs`, −6 dBFS by
default; `engine/apps/engine_main.cpp`)""",
     """The engine holds every output sample within a level limit that is set when it starts (`--limit-dbfs`, 0 dBFS, full
scale, by default, the user's decision; −6 dBFS before; `engine/apps/engine_main.cpp`; plan, Table 18)"""),
])
patch("frontend/README.md", [
    ("""  (−6 dBFS by default) and reports the level it applied.""",
     """  (0 dBFS, full scale, by default; lower with the engine's `--limit-dbfs`) and reports the level it applied."""),
])
patch("frontend/checks/fra_parallel_check.py", [
    ("""(no gateway, no browser). It starts its own engine (both streams in shared mode) and refuses to start while another
engine runs. On output 2 alone it plays a 20 Hz tone above the level limit, so that output 2 is held at the limit
throughout; then it starts a stepped frequency response on output 1 (eight points, 300 Hz to 5 kHz, -24 dBFS, from the
speakers to input 1), which the engine used to refuse while anything played; while the response is measured it starts a
second tone on output 2, which used to be refused too. It checks that both are accepted and that the measurement does""",
     """(no gateway, no browser). It starts its own engine (both streams in shared mode, with --limit-dbfs -6, since the
default limit is full scale) and refuses to start while another engine runs. On output 2 alone it plays a 20 Hz tone
above that limit, so that output 2 is held at the limit throughout; then it starts a stepped frequency response on
output 1 (eight points, 300 Hz to 5 kHz, -24 dBFS, from the speakers to input 1), which the engine used to refuse
while anything played; while the response is measured it starts a second tone on output 2, which used to be
refused too. It checks that both are accepted and that the measurement does"""),
    ("""    proc = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared"], stdout=elog,""",
     """    proc = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared",
                             "--limit-dbfs", "-6"], stdout=elog,"""),
])
