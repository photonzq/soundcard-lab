"""The archive README's rows for the frame-drops note: the rows of the three slip figures' scripts in `e2x2_rate/` name
the note's figures and sections instead of the plan's, and a new section lists this folder's files. Each old row must
occur exactly once, and the new section must not exist yet, or nothing is written. Keeps the README's line endings.

    python readme_frame_drops.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parent.parent / "README.md"

ROW_EDITS = [
    ("| `e2x2_rate/fig_slip_decay.py` | Figure 177 of plan Section 74.7: slips per second",
     "| `e2x2_rate/fig_slip_decay.py` | Figure 8 of `../e2x2_frame_drops.md`, Section 7.7 (plan Section 74.7 and "
     "Figure 177 before the move): slips per second"),
    ("rate fitted to all openings without the flag (plan Section 74.8). | `framework_e2x2_slip_decay` |",
     "rate fitted to all openings without the flag (the note's Section 7.8). `frame_drops_note/rerender_slip_figures.py` "
     "holds the arguments of the committed figure. | `framework_e2x2_slip_decay` |"),
    ("| `e2x2_rate/fig_slip_playback_first.py` | Figure 185 of plan Section 75.11: the share",
     "| `e2x2_rate/fig_slip_playback_first.py` | Figure 9 of `../e2x2_frame_drops.md`, Section 8.11 (plan Section "
     "75.11 and Figure 185 before the move): the share"),
    ("also the control run of the same evening (plan Section 75.12), and with `--sequenced FILE --sequenced-json JSON` "
     "the sequenced start's run of the night after (plan Section 75.13). | `framework_e2x2_playback_first` |",
     "also the control run of the same evening (the note's Section 8.12), and with `--sequenced FILE --sequenced-json "
     "JSON` the sequenced start's run of the night after (the note's Section 8.13). "
     "`frame_drops_note/rerender_slip_figures.py` holds the arguments of the committed figure. | "
     "`framework_e2x2_playback_first` |"),
    ("| `e2x2_rate/fig_slip_windows.py` | Figure 174 of plan Section 72: one row",
     "| `e2x2_rate/fig_slip_windows.py` | Figure 6 of `../e2x2_frame_drops.md`, Section 6 (plan Section 72 and Figure "
     "174 before the move): one row"),
    ("Arguments as for `slip_windows_compare.py` (without `--json`). | `framework_e2x2_slip_windows` |",
     "Arguments as for `slip_windows_compare.py` (without `--json`); the group names are the labels drawn beside the "
     "rows, and `frame_drops_note/rerender_slip_figures.py` holds the arguments of the committed figure. | "
     "`framework_e2x2_slip_windows` |"),
]

HEADING = "## The frame-drops note (`frame_drops_note/`, `../e2x2_frame_drops.md`)"
SECTION = HEADING + """

The plan's investigation of the E2x2's frame drops (its Sections 65.4 and 65.5, 67, 69, 70, 72, 74, 75 and 77) moved
into `../e2x2_frame_drops.md`, with a new Section 1 and a new Section 10 on what carries over to Windows; the plan
keeps each moved heading with a line naming the note's section and numbers. The scripts of the investigation itself
stay in `e2x2_rate/`. Run these from this folder unless a row says otherwise.

| Script | What it did | Status |
|---|---|---|
| `frame_drops_note/inventory.py` | Listed the plan's blocks to move with their line ranges, the citation keys they use, and every equation, table, figure and section they cite outside themselves, and checked that nothing outside cites their equations, tables or figures. | Historical |
| `frame_drops_note/move_to_note.py` | The move: the blocks renumbered as the note's Sections 2 to 9 (equations, tables and figures from 1 in reading order, references to them and to the moved sections renumbered, references to what stays pointed at `framework_plan.md`, nothing changed inside citation brackets or after another note's name), between `intro.md` and `windows.md`, with the cited reference entries copied and `references_new.md` added; stubs left in the plan. One correction made with the move: Eq. 7's $f_s$ is the highest rate the firmware is built for. Writes only if the plan is unchanged since it was read; `--dry-run OUTDIR [--changes]` writes to OUTDIR, `--plan FILE` reads another copy of the plan in a dry run. | Historical |
| `frame_drops_note/intro.md` | The text of the note's Section 1 and title, as inserted. | Note |
| `frame_drops_note/windows.md` | The text of the note's Section 10, as inserted. | Note |
| `frame_drops_note/references_new.md` | The note's new reference entries [FD1] to [FD8], as inserted. | Note |
| `frame_drops_note/patch_fig_scripts.py` | The three slip figures' scripts in `e2x2_rate/` pointed at the note: the text they draw (Section 7.8, Eq. 17, Figure 5) and their docstrings and comments. Keeps each file's line endings. | Historical |
| `frame_drops_note/render_figure_to.py` | Runs a figure script with its module-level `FIG` set to another folder, to compare a re-render with the committed figure first. Arguments: the folder, the script and the script's own arguments. | Current |
| `frame_drops_note/rerender_slip_figures.py` | Re-renders Figures 6, 8 and 9 of the note from the records in `../research_records/e2x2_link/slip_test/`, with the arguments that reproduce the committed figures apart from the changed text (found by comparing re-renders pixel by pixel). Argument: an output folder, or none for `../figures/`. | Current |
| `frame_drops_note/prefill_by_rate.py` | Table 23 of the note: by lib_xua v3.5.1's prefill, sized from 192 kHz, the packets the E2x2's playback FIFO must hold before it plays, the silence an underflow inserts and the lateness a packet may have, at each rate the device offers. | Current |
| `frame_drops_note/fig_prefill_by_rate.py` | Figure 13 of the note from `prefill_by_rate.py`; the PDF goes to `../research_records/e2x2_link/slip_test/local/figures/`. | Current |
| `frame_drops_note/patch_micro_sign.py` | One-off: an upright micro sign in `fig_prefill_by_rate.py` instead of mathtext's italic mu. | Historical |
| `frame_drops_note/fig_drop_layers.py` | Figure 14 of the note: the playback's path in four layers with the mechanisms of Table 24 and the mark each leaves; the PDF goes to the same local folder. | Current |
| `frame_drops_note/search_text_pages.py` | Searches a text dump of a PDF, page by page, for keywords with white space removed; used to check the TUSBAudio manual's statements for Section 10. Arguments: the dump and the keywords. | Historical |
| `frame_drops_note/renumber_fd_keys.py` | The draft's citation keys of Section 10 renumbered: FD6 to FD5, FD7 to FD6, FD7a to FD7. | Historical |
| `frame_drops_note/check_note.py` | Checks of the note: equation tags, tables and figures numbered in reading order, images present, references by number that resolve, citation keys with entries; prints each value and its reference. Its list matching also flags numbers in comma lists that are not references, which are read by eye. Arguments: the note and optionally the figures folder. | Current |
| `frame_drops_note/readme_frame_drops.py` | These rows and the three figure rows' new wording. | Historical |

The sources of Section 10 and what each says are listed in
`../research_records/e2x2_link/slip_test/driver_research/windows_sources.md`.
"""


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if HEADING in text:
        sys.exit("the section exists already: nothing written")
    for old, new in ROW_EDITS:
        n = text.count(old)
        if n != 1:
            sys.exit(f"{old[:70]!r} occurs {n} times: nothing written")
        text = text.replace(old, new)
    text = text.rstrip("\n") + "\n\n" + SECTION
    README.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print(f"{len(ROW_EDITS)} row edits and the new section written")


if __name__ == "__main__":
    main()
