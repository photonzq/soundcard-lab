# Plan Section 126 (section126.md) at the plan's end, after Section 125; the git-ignore line of
# research_records/pulse_check/local/ (the figure's PDF); and this folder's heading and rows in the scripts index,
# after the sti_check rows of Section 125. Each edit is a function of the text. Run from the repository root.
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
IGNORE_LINE = "notes/framework/research_records/pulse_check/local/\n"
BLOCK = (
    "\n## The square wave and the pulse checked (`pulse_check/`, plan Section 126)\n\n"
    "| Script | What it did | Status |\n"
    "|---|---|---|\n"
    "| `pulse_check/pulse_edges.py` | The engine's band-limited edge (`generator.cpp`'s kernel): its overshoot, the "
    "peak and area of a pulse of each width (Table 315), and a one-frame pulse as the output samples it. No arguments. "
    "| Current |\n"
    "| `pulse_check/fig_pulse_shapes.py` | Figure 381, the pulse of 0.5, 1, 2 and 10 frames; the PNG to `figures/`, "
    "the PDF to the git-ignored `research_records/pulse_check/local/`. No arguments. | Current |\n"
    "| `pulse_check/section126.md` | The text of plan Section 126 as inserted. | Historical |\n"
    "| `pulse_check/insert_section126.py` | Section 126 at the plan's end, the git-ignore line and these rows. Run from "
    "the repository root. | Historical |\n"
    "| `pulse_check/rewrap_section126.py` | After the insert: a formula split across two lines and a line of 121 "
    "characters, mended in `section126.md` and the plan. Run from the repository root. | Historical |\n"
    "| `pulse_check/reflow_section126.py` | After the mend: the two paragraphs it touched reflowed at 120 "
    "characters, formulas and code spans never split. Run from the repository root. | Historical |\n")


def plan(s):
    if "\n## 126. " in s:
        return s
    if "\n## 125. " not in s:
        raise SystemExit("Section 125 is not there")
    return s.rstrip("\n") + "\n\n" + (HERE / "section126.md").read_text(encoding="utf-8")


def ignore(s):
    if IGNORE_LINE in s:
        return s
    anchor = "notes/framework/research_records/sti_averaging/local/\n"
    if s.count(anchor) != 1:
        raise SystemExit("the git-ignore anchor is not there once")
    return s.replace(anchor, anchor + IGNORE_LINE)


def readme(s):
    if "pulse_check/pulse_edges.py" in s:
        return s
    rows = [l for l in s.splitlines(keepends=True) if l.startswith("| `sti_check/insert_section125.py`")]
    if len(rows) != 1:
        raise SystemExit("the README anchor row is not there once")
    i = s.index(rows[0]) + len(rows[0])
    return s[:i] + BLOCK + s[i:]


EDITS = {"notes/framework/framework_plan.md": plan, ".gitignore": ignore,
         "notes/framework/scripts_archive/README.md": readme}

if __name__ == "__main__":
    for name, fn in EDITS.items():
        p = pathlib.Path(name)
        p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8", newline="")
        print(name, "written")
