"""Plan Section 130 (section130.md beside this script) appended to framework_plan.md, this work's rows appended to
scripts_archive/README.md, and research_records/calibration_fixes/local/ added to .gitignore. Other sessions edit
these files too, so each edit is a function of a file's text (EDITS): commit_calibration_fixes.py applies them to
HEAD's text, and this script, run from the repository's root, to the working files. Each edit refuses text that
already holds it.
"""
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
IGNORE_LINE = "notes/framework/research_records/calibration_fixes/local/"

ROWS = """
## The calibration's three defects found in a review (`calibration_fixes/`, plan Section 130)

| Script | Purpose | Output |
|---|---|---|
| `calibration_fixes/build_one_check.ps1` | One gateway check program built in an existing gateway build folder and run at BelowNormal priority, its output to a log. Arguments: `-Build`, `-Target` (`calibration_check` when left out), `-Log`. | Check |
| `calibration_fixes/old_code_check.ps1` | The working `calibration_check.cpp` built on a commit's gateway and engine in a scratch folder (git archive, the options of a build.ps1 build) and run, so that the new checks can be seen failing on the code before the fix (Table 326). Arguments: `-Repo`, `-Work`, `-Log`, `-Commit` (`HEAD` when left out). | Check |
| `calibration_fixes/phase_probe_patch.py` | A print of the gain sections' magnitude and phase on 1 kHz to 5 kHz added to a scratch copy of `calibration_check.cpp`, for Table 325 and Figure 394. Argument: the scratch copy. | Historical |
| `calibration_fixes/linux_run_checks.sh` | The exported tree with the changed files built and checked with `build.sh --run-checks` on the Linux test computer under a scratch HOME; the export and the detached start are in its head. Argument: the work folder. | Check |
| `calibration_fixes/fig_calibration_fix_flows.py` | Figures 391 to 393, the three fixes' flow diagrams, with `flow_style.py`. | `figures/framework_calfix_no_stream_flow.png`, `framework_calfix_unity_flow.png`, `framework_calfix_lone_ref_flow.png` |
| `calibration_fixes/fig_lone_reference_target.py` | Figure 394, the old all-pass target of a lone reference for the two tilts, from the probe's lines in `research_records/calibration_fixes/local/phase_probe.txt`. | `figures/framework_calfix_lone_ref_target.png` |
| `calibration_fixes/section130.md` | The text of plan Section 130 as inserted. | Historical |
| `calibration_fixes/insert_section130.py` | Section 130 appended to the plan, these rows, and the git-ignore line of `research_records/calibration_fixes/local/`, as edits of a file's text. Run from the repository's root. | Historical |
| `calibration_fixes/commit_calibration_fixes.py` | The four commits, one per fix and the notes, through a private index: each fix's files rebuilt from the final working files with the later fixes' hunks taken out, each stage checked against HEAD's text; the plan, this README and `.gitignore` built from HEAD's text by `insert_section130.py`; every committed blob checked against its text. Run from the repository's root. | Historical |
"""


def edit_plan(text):
    if "\n## 130. " in text:
        raise SystemExit("the plan already has a Section 130")
    section = (HERE / "section130.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    return text.rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n"


def edit_readme(text):
    if "(`calibration_fixes/`, plan Section 130)" in text:
        raise SystemExit("the README already has these rows")
    return text.rstrip("\n") + "\n" + ROWS


def edit_ignore(text):
    if IGNORE_LINE in text.splitlines():
        raise SystemExit(".gitignore already has the line")
    return text.rstrip("\n") + "\n" + IGNORE_LINE + "\n"


EDITS = {PLAN: edit_plan, README: edit_readme, IGNORE: edit_ignore}


def main():
    for path, edit in EDITS.items():
        p = pathlib.Path(path)
        raw = p.read_bytes()
        if b"\0" in raw:
            raise SystemExit(f"{path}: a NUL byte, the file was read stale")
        crlf = b"\r\n" in raw
        text = edit(raw.decode("utf-8").replace("\r\n", "\n"))
        if crlf:
            text = text.replace("\n", "\r\n")
        p.write_bytes(text.encode("utf-8"))
        print("edited", path)


if __name__ == "__main__":
    main()
