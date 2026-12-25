"""Inserts the rows of the half-band drawing comparison's scripts into the scripts archive's index
(scripts_archive/README.md), after the row of scope_interp/readme_39_1_note.py. Argument: the path of README.md.
"""
import sys

AFTER = "| `scope_interp/readme_39_1_note.py` | These rows. Argument: this index's path. | Historical |"
ROWS = [
    "| `scope_interp/halfband_drawing_numbers.py` | The drawn trace at short spans (plan Section 155.3, case B): the "
    "sinc at the pixels against half-band steps to 4, 8 or 16 points a frame and straight lines or a Catmull-Rom "
    "cubic between them; each step's error for the band of the stream it reads, the multiplies a frame (36 for "
    "eight points), and the cost per trace by span (cheaper below 1.56 frames per pixel). Prints only, a few "
    "seconds; its output kept in the git-ignored `../research_records/scope_interp/local/`. | Historical |",
    "| `scope_interp/edit_halfband_drawing_155.py` | Writes that comparison into plan Section 155 after the user asked "
    "why the drawn trace was not made by half-band steps: a paragraph in 155.3, case B's paragraph and Table 370's "
    "row B, the recommendation of 155.9 and a tenth question, the edited paragraphs rewrapped. Argument: the plan's "
    "path. | Historical |",
    "| `scope_interp/commit_halfband_drawing_155.py` | Commits it as `scope_interp/commit_case_e_155.py` does. "
    "Arguments: the repository root and the private index's path. | Historical |",
    "| `scope_interp/readme_halfband_drawing_155.py` | These rows. Argument: this index's path. | Historical |",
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
