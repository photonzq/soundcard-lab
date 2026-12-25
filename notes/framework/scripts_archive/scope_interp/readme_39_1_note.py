"""Inserts the rows of the Section 39.1 paragraph's scripts into the scripts archive's index
(scripts_archive/README.md), after the row of scope_interp/readme_case_e_155.py. Argument: the path of README.md.
"""
import sys

AFTER = "| `scope_interp/readme_case_e_155.py` | These rows. Argument: this index's path. | Historical |"
ROWS = [
    "| `scope_interp/plan_39_1_converter_filter.py` | Inserts a paragraph into plan Section 39.1, written when the "
    "user asked whether the converter could be overclocked: the CS5381 changes its decimation filter with the rate "
    "(its modulator at 6.144 MHz in every mode; flat to 0.47, 0.45 and 0.24 f_s; at 192 kHz about 3 dB down near "
    "0.40 f_s and 10 dB at 0.5 f_s) [S4, pp. 7, 9, 10 and 16]; a faster clock is no way out in the interface; the "
    "roll-off could be corrected in the program, at the price of noise and of folding from above 96 kHz. Argument: "
    "the plan's path. | Historical |",
    "| `scope_interp/commit_39_1_note.py` | Commits that paragraph as `scope_interp/commit_case_e_155.py` does. "
    "Arguments: the repository root and the private index's path. | Historical |",
    "| `scope_interp/readme_39_1_note.py` | These rows. Argument: this index's path. | Historical |",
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
