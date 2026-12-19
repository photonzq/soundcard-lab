"""C18 built: plan Section 103 (the lock-in's statistics kept in blocks; section103.md) appended at the plan's end;
performance_review.md's C18 row, its read and the paragraph on what is left for a decision brought up to date; the
archive index's rows for the scripts of C18. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
here = Path(__file__).resolve().parent


def rewrite(rel, change):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = change(raw.replace("\r\n", "\n"))
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


def replace_once(s, a, b, what):
    if s.count(a) != 1:
        sys.exit(f"{what}: not found once: {a[:70]!r}")
    return s.replace(a, b)


def plan(s):
    if "\n## 103. " in s:
        sys.exit("the plan already has a Section 103")
    if "\n## 102. " not in s:
        sys.exit("the plan has no Section 102 to follow")
    section = (here / "section103.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
    return s.rstrip("\n") + "\n\n" + section + "\n"


def perf(s):
    s = replace_once(s, "| holds | larger, worth doing; read below |",
                     "| holds | taken on the user's word (5ac243fe, plan Section 103), 21.9 ms to 0.076 ms a snapshot |",
                     "C18 row")
    s = replace_once(s, """C20's allocations cost microseconds a second. **Read on C18:** worth doing. Blockwise statistics, each block of outputs
keeping its count, mean and sum of squared deviations (Welford), merged by Chan's formula when a snapshot asks, with the
partial blocks at the window's ends summed directly, make a snapshot cost a few thousand operations instead of two
passes over a million pairs. The results differ from the two-pass ones in their last digits (about $10^{-12}$ relative),
so the checks' tolerances need a look.""",
                     """C20's allocations cost microseconds a second. **C18 is built** on the user's word (plan Section 103, commit 5ac243fe):
the history's ring is cut into blocks of 1024 outputs, each kept by Welford's update on its outputs less its first
one, emptied before it is written again, and merged by Chan's rule at a snapshot, with the oldest outputs of the block
being written again summed directly. On the Linux test machine a snapshot of eight demodulators with windows of
$2^{20}$ outputs went from 21.9 ms to 0.076 ms, from 22 % of a core to 0.08 % at ten a second; the blocks' upkeep costs
2.8 ns an output. The results agree with two passes within $3 \\times 10^{-15}$, and where the mean dwarfs the spread
the blocks are the more accurate of the two (Section 103.4).""", "C18 read")
    s = replace_once(s, """Eight fixes are taken (C3, C9, C10, C13, C14, C21, C22, C23). These reads wait for the user: the latest-frame skip of
unpublishable transforms (C1, C2); the readout's cache of its spectral measurements (C7, C8), which this computer's 23
ms a readout makes worth doing; blockwise lock-in statistics (C18); the FIR previews' time response (C24); a limit on
the analysis load and its cases (C25);""",
                     """Nine fixes are taken (C3, C9, C10, C13, C14, C18, C21, C22, C23), C18 on the user's word after its read. These reads
wait for the user: the latest-frame skip of unpublishable transforms (C1, C2); the readout's cache of its spectral
measurements (C7, C8), which this computer's 23 ms a readout makes worth doing; the FIR previews' time response (C24); a
limit on the analysis load and its cases (C25);""", "decisions paragraph")
    return s


ROWS = """| `opt_triage/fix_c18_blockwise_stats.py` | C18: the lock-in's statistics kept in blocks of 1024 outputs (`lockin.cpp`, `lockin.h`: Welford's update on each block's outputs less its first, Chan's rule in the first block's frame, rebuilt after Auto phase or a new window, emptied by resets); `dsp_checks` gains `check_lockin_stats_blocks` and `check_lockin_stats_precise`. Argument: the repository root. | Historical |
| `opt_triage/opt_bench_lockin.cpp`, `opt_triage/opt_bench_lockin.sh` | C18's before-and-after benchmark: one snapshot's statistics and one second's feed for eight and one demodulators with windows of 2^20 outputs and for the defaults, and the accuracy against a compensated two-pass reference; the script builds it against the before and after trees on the Linux computer's SSD and runs them alternately. | Current |
| `opt_triage/c18_nuc_run.sh` | C18 on the Linux computer: both trees built, the after tree's checks, then the benchmark, with a status file. Argument: the work folder. | Historical |
| `opt_triage/fig_lockin_stats.py` | Figures 288 to 291 of plan Section 103: a flow diagram for each way of keeping the statistics (two passes, running sums, Welford with removal, the blocks built); the PNGs to `figures/`, the PDFs to the git-ignored `research_records/opt_triage/local/`. | Current |
| `opt_triage/fig_lockin_bench.py` | Figure 292 of plan Section 103 from the benchmark's outputs (the PNG to `figures/`, the PDF beside the outputs in `research_records/opt_triage/local/`). Arguments: the outputs' folder, the PNG, the PDF. | Current |
| `opt_triage/section103.md` | The text of plan Section 103 as inserted (first written as Section 102, see `renumber_c18_section.py`). | Historical |
| `opt_triage/renumber_c18_section.py` | Section 102 became Section 103, Eqs. 407 to 409 became 415 to 417 and Figures 287 to 291 became 288 to 292, in the section's text and in the code's comments, after another session committed its own Section 102 first. Argument: the repository root. | Historical |
| `opt_triage/insert_section103.py` | Plan Section 103 at the plan's end, performance_review.md's C18 row, read and decisions paragraph, and these rows. Argument: the repository root. | Historical |
"""


def readme(s):
    anchor = "| `opt_triage/update_c26_zoom.py` |"
    i = s.find(anchor)
    if i < 0 or s.count(anchor) != 1:
        sys.exit("README: the C26 row is not there once")
    j = s.index("\n", i) + 1
    return s[:j] + ROWS + s[j:]


rewrite("notes/framework/framework_plan.md", plan)
rewrite("notes/framework/performance_review.md", perf)
rewrite("notes/framework/scripts_archive/README.md", readme)
