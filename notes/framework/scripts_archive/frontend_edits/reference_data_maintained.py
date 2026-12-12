"""The checks' reference data is maintained, not frozen (the user's decision): gateway/README.md, the three gateway check
messages for missing reference files, plan Section 36.9's paragraph and the impedance plan say so; and contract
Section 8.9 gains the saved phase-trigger settings and the slow tones' held trace with next_trace_s. Argument: the
work tree. Stops if a passage is not found exactly once.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    b = p.read_bytes()
    crlf = b"\r\n" in b
    s = b.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            sys.exit(f"{rel}: passage not found once: {old[:80]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


edit("gateway/README.md", [(
    """- Numerical code and message handling are checked against reference values in `checks/data/`. These were written once
  from the earlier Python implementation and are frozen; the scripts that wrote them are archived in
  `notes/framework/scripts_archive/gateway_port/reference_tools/`. A deliberate change of the gateway's behaviour
  changes the reference data with it, by hand or through a check of its own, and says why in the commit.""",
    """- Numerical code and message handling are checked against reference values in `checks/data/`. They were first written
  from the earlier Python implementation (the scripts that wrote them are archived in
  `notes/framework/scripts_archive/gateway_port/reference_tools/`) and are maintained with the gateway: a deliberate
  change of its behaviour updates the reference data in the same change, by hand or with a script archived with it,
  and the commit says why. The data is never kept unchanged at the cost of a wanted change.""")])

edit("gateway/checks/filter_check.cpp", [(
    "failed: the reference files are missing; they are frozen in gateway/checks/data (restore them from the repository; "
    "gateway/README.md, Checks)",
    "failed: the reference files in gateway/checks/data are missing (restore them from the repository; "
    "gateway/README.md, Checks)")])
edit("gateway/checks/gen_check.cpp", [(
    "gen_messages.json are missing; they are frozen (restore them from ",
    "gen_messages.json are missing (restore them from ")])
edit("gateway/checks/impedance_check.cpp", [(
    "FAIL cannot read %s (frozen reference data: restore it from the repository; gateway/README.md, Checks)",
    "FAIL cannot read %s (reference data: restore it from the repository; gateway/README.md, Checks)")])

edit("notes/framework/framework_plan.md", [(
    """**The reference data frozen.** The scripts that wrote the compiled gateway's reference data by running the Python
gateway (ten in `gateway/tools`) moved to `scripts_archive/gateway_port/reference_tools/`, and the data they wrote
stays in `gateway/checks/data` as it is. A deliberate change of the gateway's behaviour now changes its reference data
with it, by hand or through a check of its own, and says why.""",
    """**The reference data maintained.** The scripts that wrote the compiled gateway's reference data by running the
Python gateway (ten in `gateway/tools`) moved to `scripts_archive/gateway_port/reference_tools/`, and the data they
wrote stays in `gateway/checks/data`, maintained with the gateway: a deliberate change of its behaviour updates its
reference data in the same change, by hand or with a script archived with it, and says why. The data is never kept
unchanged at the cost of a wanted change (the user's decision).""")])

edit("notes/framework/impedance_plan.md", [(
    "checks the compiled gateway against the reference data the Python code wrote, now frozen\n",
    "checks the compiled gateway against the reference data the Python code first wrote, maintained since with the gateway\n")])

edit("notes/framework/interfaces.md", [(
    """**Checks.** `preview_check` (gateway): the trigger times from a stand-in reference, the trace's first frame and $x_0$
against the formula, the fallback when code 77 refuses, and the settings' validation.""",
    """**Slow tones.** For a tone whose period exceeds the preview's history less its span (about 2.2 s), no trigger time
fits most of the time. Once a phase-triggered trace has been taken for the present reference, the preview keeps it until
the next trigger time yields a full trace, instead of running free; the state's `preview` record gives `next_trace_s`,
the seconds until then, and `null` otherwise, and the status line shows "next phase crossing in N s". A new reference
(the tone or source changed, its frequency or phase changed, or the chosen phase changed) releases the held trace; the
once-a-second reading of the same reference does not.

**Saved with the traces.** The Files page saves `gen_ref`, `gen_number` and `gen_phase_deg` with the preview's other
settings, and they are in the gateway's default state (`tone`, 0, 0).

**Checks.** `preview_check` (gateway): the trigger times from a stand-in reference, the trace's first frame and $x_0$
against the formula, the fallback when code 77 refuses, the held trace and `next_trace_s` of a slow tone, and the
settings' validation; `files_check`: the saved settings.""")])
