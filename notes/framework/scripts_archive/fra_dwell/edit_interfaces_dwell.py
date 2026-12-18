"""Write the per-point dwell of plan Section 90 into interfaces.md.

Each edit replaces text that must occur exactly once; the file keeps its CRLF line endings.
Run from the repository root:  python notes/framework/scripts_archive/fra_dwell/edit_interfaces_dwell.py
"""
import pathlib

path = pathlib.Path("notes/framework/interfaces.md")
text = path.read_bytes().decode("utf-8").replace("\r\n", "\n")

edits = [
    # The fra_result message's fields (Section 8's table).
    ("`run`, `level_dbfs`, `settle_ms`, `dwell_ms`, `offset_frames`, `sample_rate`, `output`, `response`,",
     "`run`, `level_dbfs`, `settle_ms`, `dwell_ms` (the shortest point's dwell), `dwell_max_ms` (the longest, equal to "
     "`dwell_ms` where every point dwelt the same; framework_plan.md, Section 90), `offset_frames`, `sample_rate`, "
     "`output`, `response`,"),
    # The results header's layout version.
    ("version 9 fills it in the scope's pictures too, the traces the picture holds, Section 24.4 and plan Section 81). "
     "The current version is 9 |",
     "version 9 fills it in the scope's pictures too, the traces the picture holds, Section 24.4 and plan Section 81; "
     "version 10 gives each step of the stepped sine its own dwell and adds `FraResultInfo`'s `dwell_max_s`, Section 13 "
     "and plan Section 90). The current version is 10 |"),
    # The generator's stepped sine (Section 12).
    ("| Stepped sine | A schedule of tones, each with settling time, measuring window, ramps and a gap, each starting at "
     "phase 0 | frequencies, amplitude, settle, dwell, ramp, gap |",
     "| Stepped sine | A schedule of tones, each with settling time, measuring window, ramps and a gap, each starting at "
     "phase 0; each step's window has a length of its own, and step $k$ starts at the sum of the steps before it "
     "(`StepSchedule::begin`) | frequencies, amplitude, settle, a dwell per step (`gen_add_stepped_sine_dwells`; "
     "`gen_add_stepped_sine` gives every step the same), ramp, gap |"),
    # The stepped sine's dwell (Section 13).
    (" The dwell is extended when\n"
     "  necessary to cover at least sixteen cycles at the lowest measured frequency.\n",
     "\n"
     "- **Dwell per point** (framework_plan.md, Section 90). In both modes each point dwells the minimum dwell asked or\n"
     "  sixteen cycles of its own frequency, whichever is longer, $T_k = \\max(T_\\mathrm{min}, 16/f_k)$; the 1 kHz\n"
     "  anchor of a normalized run likewise. The input ring must hold the longest. Before results layout version 10 one\n"
     "  dwell served every point, sixteen cycles of the lowest frequency measured when that was the longer.\n"),
    # FraResultInfo.
    ("`FraResultInfo` at buffer byte 152 holds the run ID, level, settle, actual dwell, pilot\n"
     "offset, channel selections and normalization flag, and since results layout version 6 the window's first column, "
     "the\n"
     "table's columns so far and the 1 kHz value (`norm_db`, `norm_deg`) that $H_1$ is to be divided by (Section 13.2).",
     "`FraResultInfo` at buffer byte 152 holds the run ID, level, settle, the shortest point's dwell\n"
     "(`dwell_s`), pilot offset, channel selections and normalization flag, since results layout version 6 the window's "
     "first column, the\n"
     "table's columns so far and the 1 kHz value (`norm_db`, `norm_deg`) that $H_1$ is to be divided by (Section 13.2), "
     "and since version 10 the longest point's dwell (`dwell_max_s`, at its byte 80; 88 bytes in all)."),
    # The sweeper's refusals and its dwell (Section on the Sweeps page, as built in the gateway).
    ("measurement band or a twin tone outside $f_\\mathrm{lo}$ to $0.49 f_s$, for a dwell of fewer than 4 periods of the\n"
     "lowest tone, a settling time below 0 s, a dwell of 0 s,",
     "measurement band or a twin tone outside $f_\\mathrm{lo}$ to $0.49 f_s$, a settling time below 0 s, a dwell of 0 s,"),
    ("calibration, or a power limit without a load.\n",
     "calibration, or a power limit without a load. The Dwell is a minimum: each step dwells it or 16 periods of the step's\n"
     "lowest tone, whichever is longer (plan Eq. 338): the tone itself, 60 Hz for SMPTE, 250 Hz for DIN and 41 Hz for\n"
     "AES17, and the frequency swept for CCIF, whose pair is $f$ and $f + 1$ kHz. The input ring must hold the longest\n"
     "step. Until plan Section 90 the Dwell held at every step and a dwell of fewer than 4 periods of the lowest tone was\n"
     "refused.\n"),
    # The Sweeps page's line of the steps' count and time.
    ("a line gives the count of steps and their time at\n"
     "settle and dwell plus 40 ms each (plan, Eq. 106);",
     "a line gives the count of steps and their time at\n"
     "settle and each step's dwell (plan Eq. 338) plus 40 ms each (plan Eqs. 106 and 339), the frequencies spaced as the\n"
     "gateway spaces them;"),
]

for old, new in edits:
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{n} occurrences of: {old[:80]!r}")
    text = text.replace(old, new)

path.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
print(f"{len(edits)} edits written")
