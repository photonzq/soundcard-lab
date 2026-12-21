# Plan Section 126.7 gains a paragraph (section126_7_why.md), after its first one, on why the folded harmonics have to
# be kept out rather than left to the output's filter, and what they do at a period of whole frames and of none, as the
# user asked; and the scripts index's rows of this work after reflow_section126_7.py's row. Each edit is a function of
# the text. Run from the repository root to edit the working files.
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ANCHOR = "kept out when the samples are computed.\n\n"  # the end of 126.7's first paragraph, as reflowed
ROWS = (
    "| `pulse_check/naive_commensurate.py` | Plan Section 126.7: the naive 50 % square at $f_s/48$, its odd harmonics "
    "against $4A/(\\pi k)$ by the DFT formula and by an FFT, and the naive edge's timing error. No arguments. | Current |\n"
    "| `pulse_check/section126_7_why.md` | The paragraph of Section 126.7 on why the folding is kept out, as inserted. "
    "| Historical |\n"
    "| `pulse_check/insert_section126_7_why.py` | That paragraph after 126.7's first one, and these rows. Run from the "
    "repository root. | Historical |\n")


def plan(s):
    text = (HERE / "section126_7_why.md").read_text(encoding="utf-8")
    if text.split("\n", 1)[0] in s:
        return s
    if s.count(ANCHOR) != 1:
        raise SystemExit("126.7's first paragraph end is not there once")
    return s.replace(ANCHOR, ANCHOR + text + "\n")


def readme(s):
    if "pulse_check/naive_commensurate.py" in s:
        return s
    rows = [l for l in s.splitlines(keepends=True) if l.startswith("| `pulse_check/reflow_section126_7.py`")]
    if len(rows) != 1:
        raise SystemExit("the README anchor row is not there once")
    return s.replace(rows[0], rows[0] + ROWS)


EDITS = {"notes/framework/framework_plan.md": plan, "notes/framework/scripts_archive/README.md": readme}

if __name__ == "__main__":
    for name, fn in EDITS.items():
        p = pathlib.Path(name)
        p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8", newline="")
        print(name, "written")
