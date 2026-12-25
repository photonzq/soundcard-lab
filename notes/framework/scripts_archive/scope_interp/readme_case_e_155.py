"""Inserts this correction's rows into the scripts archive's index (scripts_archive/README.md), after the row of
scope_interp/readme_scope_interp.py in the section of plan Section 155. Argument: the path of README.md.
"""
import sys

AFTER = "| `scope_interp/readme_scope_interp.py` | This section. Argument: this index's path. | Historical |"
ROWS = [
    "| `scope_interp/edit_case_e_155.py` | Corrects plan Section 155.5's case E, after the user asked "
    "where the converter's filter is and why it leaves equivalent-time sampling nothing to add: the "
    "paragraph, Figure 461's caption and Table 370's row E. The CS5381's modulator at 6.144 MHz and its "
    'decimation filter at the three rate families [S4, pp. 7 and 16]; a fixed sample clock is no '
    "obstacle; only the filter's transition band above half the rate is left; the generator trigger, "
    "timed from the tone's phase, could regain it for a tone whose period is not a whole number of "
    "frames. Argument: the plan's path. | Historical |",
    '| `scope_interp/commit_case_e_155.py` | Commits the correction as '
    "`scope_interp/commit_scope_interp.py` does, the plan's replaced passages checked to stand word for "
    "word in the working file. Arguments: the repository root and the private index's path. | Historical "
    '|',
    "| `scope_interp/readme_case_e_155.py` | These rows. Argument: this index's path. | Historical |",
]


def main():
    path = sys.argv[1]
    t = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in t else "\n"
    lines = t.split(nl)
    if ROWS[0] in lines:
        sys.exit("the rows are there already")
    at = [i for i, s in enumerate(lines) if s == AFTER]
    if len(at) != 1:
        sys.exit("the row to insert after is not there once")
    lines[at[0] + 1:at[0] + 1] = ROWS
    open(path, "w", encoding="utf-8", newline="").write(nl.join(lines))
    print("rows inserted after line", at[0] + 1)


if __name__ == "__main__":
    main()
