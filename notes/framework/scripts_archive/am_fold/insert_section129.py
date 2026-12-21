# Plan Section 129 (section129.md), amplitude modulation of a wave folding back and the cases for a fix, at the plan's
# end; the git-ignore line of research_records/am_fold/local/; and this folder's heading and rows in the scripts index,
# after the pulse_check rows. Each edit is a function of the text. Run from the repository root (the worktree's).
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
IGNORE_LINE = "notes/framework/research_records/am_fold/local/\n"
BLOCK = (
    "\n## Amplitude modulation of a wave folding back (`am_fold/`, plan Section 129)\n\n"
    "| Script | What it did | Status |\n"
    "|---|---|---|\n"
    "| `am_fold/am_fold_probe.cpp` | The real `gen_add_wave`, `gen_mod_set` and `gen_render`: a 997 Hz square at "
    "48 kHz modulated 100 % by a sine of 1 to 10 kHz, one second of each written as float32. Argument: the output "
    "folder. | Current |\n"
    "| `am_fold/probe_am_windows.cmd` | Builds `engine_core` into a folder of its own and a probe against it with "
    "Visual Studio's tools, then runs it. Arguments: the repository root, the build folder, the probe's name, the "
    "output folder. | Current |\n"
    "| `am_fold/am_fold_lines.py` | Table 321: the largest folded line of each probe file, overall and below 20 kHz, "
    "beside the prediction. Argument: the probe's output folder. | Current |\n"
    "| `am_fold/fig_am_fold.py` | Figures 387 (the lines at 5003 Hz) and 388 (the proposed fix, a flow diagram with "
    "its layout check). Argument: the probe's output folder. | Current |\n"
    "| `am_fold/section129.md` | The text of plan Section 129 as inserted. | Historical |\n"
    "| `am_fold/insert_section129.py` | Section 129 at the plan's end, the git-ignore line and these rows. Run from "
    "the repository root. | Historical |\n")


def plan(s):
    if "\n## 129. " in s:
        return s
    if "\n## 128. " not in s:
        raise SystemExit("Section 128 is not there")
    return s.rstrip("\n") + "\n\n" + (HERE / "section129.md").read_text(encoding="utf-8")


def ignore(s):
    if IGNORE_LINE in s:
        return s
    anchor = "notes/framework/research_records/pulse_check/local/\n"
    if s.count(anchor) != 1:
        raise SystemExit("the git-ignore anchor is not there once")
    return s.replace(anchor, anchor + IGNORE_LINE)


def readme(s):
    if "am_fold/am_fold_probe.cpp" in s:
        return s
    rows = [l for l in s.splitlines(keepends=True) if l.startswith("| `pulse_check/reflow_section128.py`")]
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
