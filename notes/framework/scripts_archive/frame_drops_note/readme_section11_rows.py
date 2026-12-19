"""Adds the archive README's rows for Section 11 of the frame-drops note (the critical second reading): the check
scripts in review_check/, the figure script, the section's text, its references and the insert script, before the
row of `readme_frame_drops.py`. Refuses if that row does not occur once or the rows exist already. Keeps the README's
line endings.

    python readme_section11_rows.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parent.parent / "README.md"
ANCHOR = "| `frame_drops_note/readme_frame_drops.py` |"

ROWS = [
    ("review_check/stats_common.py", "Shared loader of the slip-test results for the checks of Section 11: the openings "
     "of each run, events merged as Section 7.1 does (steps within 0.1 s agreeing modulo the tone's period), the path "
     "(playback unless an analog input holds exact zeros), the lattice (T = 11.5074 s, origin 3.16 s) and Rayleigh's "
     "test. Imported by the other `stats_*.py` and by `fig_slip_state.py`.", "Current"),
    ("review_check/stats_explore.py", "Prints the structure of results files and every opening's steps and zero runs. "
     "Arguments: the files, `--brief` for the summary only.", "Historical"),
    ("review_check/stats_counts.py", "Section 11.1: openings, slipped openings and playback events per run, raw "
     "entries against merged events (the two events Table 19 counts twice), and the flag run's capture-path event. "
     "Argument: `--root` the slip_test folder.", "Historical"),
    ("review_check/stats_occupancy.py", "Section 11.4: how the later slips spread over the openings, against a common "
     "rate, by exact recursion, with each lattice point's events kept together, and pooled. Argument: `--root`.",
     "Historical"),
    ("review_check/stats_state_split.py", "Section 11.4 and Table 25: rates before and after each opening's first "
     "later slip, the fixed splits at 100, 200 and 300 s with Fisher's and stratified tests, and the early slips. "
     "Argument: `--root`.", "Historical"),
    ("review_check/stats_models.py", "Section 11.4 and Table 26: the descriptions fitted by Eq. (31) (constant, "
     "decaying, two states, two states decaying), Table 13 reproduced, counts per opening against each, and the "
     "two-hour record's chance under each. Argument: `--root`; `--runs` to choose runs.", "Current"),
    ("review_check/stats_lattice_state.py", "Section 11.4: the state contrast counted in lattice points and "
     "conditional on each lattice point, its course after the first later slip, the slips' sizes by order, and "
     "Rayleigh's R of first and later slips. Argument: `--root`.", "Historical"),
    ("review_check/usb_window_inventory.py", "Section 11.5: the arrays of the two saved USB windows, the transfers "
     "rebuilt from the per-frame times, the time resolution and how the windows were cut. Arguments: the window "
     "files.", "Historical"),
    ("review_check/usb_intervals.py", "Section 11.5: intervals of the playback submissions and capture completions, "
     "their thresholds, the submission lag after each completion, and the chance of the long interval's position. "
     "Arguments: the window files.", "Historical"),
    ("review_check/usb_digital_loop.py", "Section 11.5: the digital loop's zero run, its delay before and after the "
     "slip found over all shifts, residuals, the tone's periodicity and the samples kept modulo 192. Arguments: the "
     "window files.", "Historical"),
    ("review_check/usb_slip_vs_urbs.py", "Section 11.5: completion latency against a 1-ms grid, the transfer that "
     "lacked its first packet for each multiple k of the loop's delay against the late-submitted one, and the analog "
     "loop's delay. Arguments: the window files.", "Historical"),
    ("review_check/usb_loop_detail.py", "Section 11.5: the returned words' lowest bits, block-wise demodulation of "
     "both loops, and output channels 1 and 3 equal. Arguments: the window files.", "Historical"),
    ("review_check/usb_frame_bookkeeping.py", "Section 11.5: the windows' first frames against the counts of 23-frame "
     "packets, and the tone's phase in absolute frames. Arguments: the window files and their slip.json files.",
     "Historical"),
    ("fig_slip_state.py", "Figure 15 of the note: the 80 openings of 500 s by their number of later slips against "
     "the two descriptions of Table 26; the PDF goes to `../research_records/e2x2_link/slip_test/local/figures/`. "
     "Argument: the slip_test folder.", "Current"),
    ("section11.md", "The text of the note's Section 11, as inserted.", "Note"),
    ("references_section11.md", "The note's reference entries [FD9] to [FD11], as inserted.", "Note"),
    ("insert_section11.py", "Inserts Section 11 before the note's references, appends [FD9] to [FD11], and points "
     "to Section 11 from Section 1.", "Historical"),
    ("readme_section11_rows.py", "These rows.", "Historical"),
]


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if "`frame_drops_note/section11.md`" in text:
        sys.exit("the rows exist already: nothing written")
    if text.count(ANCHOR) != 1:
        sys.exit(f"the anchor occurs {text.count(ANCHOR)} times: nothing written")
    new = "".join(f"| `frame_drops_note/{p}` | {what} | {status} |\n" for p, what, status in ROWS)
    text = text.replace(ANCHOR, new + ANCHOR)
    README.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print(f"{len(ROWS)} rows written")


if __name__ == "__main__":
    main()
