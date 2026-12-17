"""Point the three slip figures' scripts at the frame-drops note (e2x2_frame_drops.md) instead of the plan: the text drawn
in the figures (a section, an equation and a figure number) and the scripts' docstrings and comments take the note's
numbers. Each replacement must match exactly once, or the script stops without writing.

    python patch_fig_scripts.py            # writes the three scripts in scripts_archive/e2x2_rate/
    python patch_fig_scripts.py --dry-run  # only checks that every replacement matches once"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RATE = HERE.parent / "e2x2_rate"

EDITS = {
    "fig_slip_windows.py": [
        ('"""Figure 174 of the plan (framework_plan.md, Section 72): the slip test\'s openings',
         '"""Figure 6 of the frame-drops note (e2x2_frame_drops.md, Section 6; plan Section 72 and Figure 174 before the\n'
         'move): the slip test\'s openings'),
        ("against those under Linux (exclusive mode, Section 70.4).",
         "against those under Linux (exclusive mode, the note's Section 5.4)."),
        ('"1 to 3 (Figure 172)."', '"1 to 3 (Figure 5)."'),
    ],
    "fig_slip_decay.py": [
        ('"""Figure 177 of the plan (framework_plan.md, Section 74.7): the slip test\'s slips per second',
         '"""Figure 8 of the frame-drops note (e2x2_frame_drops.md, Section 7.7; plan Section 74.7 and Figure 177 before\n'
         'the move): the slip test\'s slips per second'),
        ("draws the control run's openings of Section 74.8 (linux_control",
         "draws the control run's openings of the note's Section 7.8 (linux_control"),
        ('f"Control, 500 s ({len(control)}; Section 74.8)"', 'f"Control, 500 s ({len(control)}; Section 7.8)"'),
    ],
    "fig_slip_playback_first.py": [
        ('"""Figure 185 of the plan (framework_plan.md, Section 75.11): the share of the slip test\'s openings',
         '"""Figure 9 of the frame-drops note (e2x2_frame_drops.md, Section 8.11; plan Section 75.11 and Figure 185\n'
         'before the move): the share of the slip test\'s openings'),
        ("also the control run of Section 75.12 (the same evening", "also the control run of the note's Section 8.12 (the same evening"),
        ("the sequenced start's run of Section 75.13 (the night after", "the sequenced start's run of the note's Section 8.13 (the night after"),
        ("are one event (Section 70.1)", "are one event (the note's Section 5.1)"),
        ("# the control of Section 75.12: the same evening", "# the control of the note's Section 8.12: the same evening"),
        ("# Section 75.13: the night after", "# the note's Section 8.13: the night after"),
        ('" (Eq. 285)"', '" (Eq. 17)"'),
    ],
}


def main():
    dry = "--dry-run" in sys.argv
    out, eol = {}, {}
    for name, edits in EDITS.items():
        raw = (RATE / name).read_bytes()
        eol[name] = "\r\n" if b"\r\n" in raw else "\n"  # keep each file's own line endings
        text = raw.decode("utf-8").replace("\r\n", "\n")
        for old, new in edits:
            n = text.count(old)
            if n != 1:
                sys.exit(f"{name}: {old!r} matches {n} times, nothing written")
            text = text.replace(old, new)
        out[name] = text
    for name, text in out.items():
        print(f"{name}: {len(EDITS[name])} replacements" + (" (dry run)" if dry else ""))
        if not dry:
            (RATE / name).write_bytes(text.replace("\n", eol[name]).encode("utf-8"))


if __name__ == "__main__":
    main()
