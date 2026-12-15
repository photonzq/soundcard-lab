"""Move the gain-stability results out of framework_plan.md (gain_stability.md takes over the method).

Section 53 becomes a pointer that maps its Eqs. 217 to 227 to the note's Eqs. 1 to 11; Section 67.3 becomes a pointer;
Section 67.4 keeps its search for a break and loses its stability bullets and Figures 187 to 189; Section 67's intro,
67.1 and 67.2 name the note instead of Section 53; three citations of Section 53 elsewhere in the plan are repointed.
Every anchor must occur exactly once, or nothing is written.

    python edit_plan_gain_stability.py   (run from this folder; edits ../../framework_plan.md)
"""
from pathlib import Path

PLAN = Path(__file__).resolve().parent.parent.parent / "framework_plan.md"
text = PLAN.read_text(encoding="utf-8")
failed = []


def cut_between(src, start, end, replacement):
    """Replace from `start` (included) to `end` (excluded) by `replacement`; both anchors exactly once."""
    i, j = src.count(start), src.count(end)
    print(f"  anchors: start found {i} time(s), end found {j} time(s) (each must be 1): {start[:60]!r}")
    if i != 1 or j != 1:
        failed.append(start[:60])
        return src
    a = src.index(start)
    b = src.index(end)
    if b <= a:
        failed.append(start[:60])
        return src
    return src[:a] + replacement + src[b:]


def swap(src, old, new):
    n = src.count(old)
    print(f"  swap: found {n} time(s) (must be 1): {old[:70]!r}")
    if n != 1:
        failed.append(old[:60])
        return src
    return src.replace(old, new)


STUB_53 = """## 53. The gain stability of a loopback, measured with the lock-in

The method of this section moved to `gain_stability.md`, which applies it to a newer record; the section's records and
results were removed. Its Eqs. (217) to (227) are that note's Eqs. (1) to (11); its Table 106 and Figures 148 to 150c
have no successor.

"""
text = cut_between(text, "## 53. The gain stability of a loopback through a Topping E2x2, measured with the lock-in\n",
                   "## 54. The lock-in history behind Save CSV, kept on disk\n", STUB_53)

text = swap(text, """lock-in record of 2.15 h taken with the program running on the E2x2 at 192 kHz. It uses the protocol of Section 53
(`scripts_archive/lockin_gain_stability.py`), extended by a search for steps in the phase and a figure of the phase
over the whole record.""", """lock-in record of 2.15 h taken with the program running on the E2x2 at 192 kHz. It uses the search for steps in the
phase and the figure of the phase over the whole record of `gain_stability.md`
(`scripts_archive/lockin_gain_stability.py`); the record's gain stability is not kept here.""")

text = swap(text, """7735 s with no frame missing. The file does not record which outputs played the tone. The record, the protocol's
printed output and the fit of Section 67.3 are in `research_records/lockin_stability/`.""",
            """7735 s with no frame missing. The file does not record which outputs played the tone. The record is in
`research_records/lockin_stability/` and the protocol's printed output is
`research_records/lockin_gain_stability_output_e2x2_192k.txt`.""")

text = swap(text, "Figure 165 shows both phases over the record. The step search of Section 53, applied to the phase, takes at each frame",
            "Figure 165 shows both phases over the record. The step search of `gain_stability.md`, Section 5, takes at each frame")

STUB_673 = """### 67.3 The gain stability of this record is no longer kept here

The level's and the phase's stability of this record, with Table 133 and Figures 166 to 168, were removed with the
plan's other gain-stability results; `gain_stability.md` holds the method and a newer record.

"""
text = cut_between(text, "### 67.3 The level's floor is a gain fluctuation; the phase carries a line with a period of 114 s\n",
                   "### 67.4 A record of 29 minutes with the playback started first: no break, and the same floor\n",
                   STUB_673)

text = swap(text, "### 67.4 A record of 29 minutes with the playback started first: no break, and the same floor\n",
            "### 67.4 A record of 29 minutes with the playback started first: no break\n")

text = swap(text, """record with the flag set, on the same evening and from the pages; it is analysed here with the protocol of Section 53 as
another trace of the interface's stability (Table 133, third column).""",
            """record with the flag set, on the same evening and from the pages; its phase is searched here for a break with the
protocol of `gain_stability.md`.""")

text = swap(text, """bandwidth of 0.757 Hz of Section 53.1; the file does not say which input it read, and the figures call it input 1. The""",
            """bandwidth of 0.757 Hz; the file does not say which input it read, and the figure calls it input 1. The""")

text = swap(text, """`research_records/lockin_gain_stability_output_e2x2_192k_pf.txt`. Both the output and the figures come from""",
            """`research_records/lockin_gain_stability_output_e2x2_192k_pf.txt`. Both the output and Figure 186 come from""")

STUB_674 = """The record's level and phase stability, with Figures 187 to 189, was removed with the plan's other gain-stability
results (`gain_stability.md`).

"""  # the first run kept "![Figure 186]" here as well, which doubled the tag; that was corrected by hand
text = cut_between(text, "**The stability** (Table 133, Figures 187 to 189):\n", "![Figure 186]", STUB_674)
# the record's stability figures after Figure 186's caption, up to Section 68
text = cut_between(text, "![Figure 187](figures/framework_lockin_stab_record_e2x2_192k_pf.png)\n",
                   "## 68. Channels 1 and 2 by default", "")

text = swap(text, "holds still (Section 53.5).", "holds still (`gain_stability.md`, Section 5).")
text = swap(text, "more. Section 53.5 measured such a loopback through a Topping E2x2: its phase held to 24 nrad, 3.8 ps, at 1 s. The skirt",
            "more. `gain_stability.md`, Section 5, measured such a loopback through a Topping E2x2: the phase of its microphone\n"
            "input held to 73 nrad, 11.6 ps, at 0.9 s. The skirt")
text = swap(text, "10 frames a second in the user's run of Section 53.",
            "10 frames a second in the user's records (`gain_stability.md`, Section 1).")

if failed:
    print("NOT WRITTEN; anchors that failed: " + "; ".join(failed))
else:
    PLAN.write_text(text, encoding="utf-8")
    print("written")
