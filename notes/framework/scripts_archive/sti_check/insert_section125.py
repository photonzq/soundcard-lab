# Plan Section 125 (section125.md) at the plan's end, after Section 124; the git-ignore line of
# research_records/sti_averaging/local/ (the figures' PDFs and the numbers' JSON); and the scripts index's rows of this
# work after readme_fra_running.py's row. Each edit is a function of the text, so that a commit can apply it to the
# committed versions. Run from the repository root.
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
IGNORE_LINE = "notes/framework/research_records/sti_averaging/local/\n"
ROWS = (
    "| `sti_check/sti_dialog_procedure.py` | The STI levels dialog's information note (`fra.html`, `fra-sti-d-help`) "
    "rewritten as the user asked: the measurement in four numbered steps, then how the levels are taken, the other "
    "sources and the calibration, in the Settings notes' headed layout (`info-wide`). Run from the repository root. |\n"
    "| `sti_check/render_sti_dialog_note.py` | The dialog with that note open in a headless Edge on free ports, pages "
    "served as files (`settings_dialog/render_settings.py`'s helpers): whether the note scrolls, its size and a "
    "picture. Arguments: the repository root, an output folder. |\n"
    "| `sti_check/sti_averaging_time.py` | Plan Section 125's numbers: the octave filters' statistical bandwidth, each "
    "level's scatter against the averaging time (Eq. 489) with a Monte Carlo of the meter, the periodic test noise's "
    "scatter, and the speech-to-noise ratio's and the STI's (Eqs. 490 and 491; Tables 311 and 312). `--json <path>` "
    "writes them for the figures. |\n"
    "| `sti_check/fig_sti_averaging.py` | Figures 379 and 380 from those numbers; the PNGs to `figures/`, the PDFs "
    "to the git-ignored `research_records/sti_averaging/local/`. Argument: the numbers' JSON. |\n"
    "| `sti_check/section125.md` | The text of plan Section 125 as inserted. |\n"
    "| `sti_check/insert_section125.py` | Section 125 at the plan's end, the git-ignore line and these rows. Run from "
    "the repository root. |\n")


def plan(s):
    if "\n## 125. " in s:
        return s
    if "\n## 124. " not in s:
        raise SystemExit("Section 124 is not there")
    return s.rstrip("\n") + "\n\n" + (HERE / "section125.md").read_text(encoding="utf-8")


def ignore(s):
    if IGNORE_LINE in s:
        return s
    anchor = "notes/framework/research_records/corr_lag_limit/local/\n"
    if s.count(anchor) != 1:
        raise SystemExit("the git-ignore anchor is not there once")
    return s.replace(anchor, anchor + IGNORE_LINE)


def readme(s):
    if "sti_check/sti_averaging_time.py" in s:
        return s
    lines = [l for l in s.splitlines(keepends=True) if l.startswith("| `sti_check/readme_fra_running.py`")]
    if len(lines) != 1:
        raise SystemExit("the README anchor row is not there once")
    return s.replace(lines[0], lines[0] + ROWS)


EDITS = {"notes/framework/framework_plan.md": plan, ".gitignore": ignore,
         "notes/framework/scripts_archive/README.md": readme}

if __name__ == "__main__":
    for name, fn in EDITS.items():
        p = pathlib.Path(name)
        p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8", newline="")
        print(name, "written")
