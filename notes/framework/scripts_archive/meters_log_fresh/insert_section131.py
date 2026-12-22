"""Plan Section 131 (section131.md beside this script) appended to framework_plan.md, with the notes that called the
Meters log's stale readout open brought up to date: plan Section 56.4's last sentence, interfaces.md Section 19.5,
performance_review.md's two mentions, and rows 7, 9 and 12 of meters_csv_and_dsp_review.md's triage; this work's rows
in scripts_archive/README.md and the git-ignore line of research_records/meters_log_fresh/local/. Other sessions edit
these files too, so each edit is a function of a file's text (EDITS): commit_log_fresh.py applies them to HEAD's text,
and this script, run from the repository's root, to the working files. Each edit replaces a text found exactly once.
"""
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
PLAN = "notes/framework/framework_plan.md"
IFACE = "notes/framework/interfaces.md"
PERF = "notes/framework/performance_review.md"
REVIEW = "notes/framework/meters_csv_and_dsp_review.md"
README = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
IGNORE_LINE = "notes/framework/research_records/meters_log_fresh/local/"

ROWS = """
## The Meters log's readings from the engine's newest results (`meters_log_fresh/`, plan Section 131)

| Script | Purpose | Output |
|---|---|---|
| `meters_log_fresh/edit_log_readout.py` | `main_page.cpp`: the log's own copies, the readout of either set of copies, `main_log_readout` and `main_readout_due`; `modules.h` declares them; `gw_core.cpp`'s loop calls the readout due with whether the pages' copies were taken. Run from the repository's root. | Historical |
| `meters_log_fresh/edit_main_check.py` | `main_check`'s `check_log_readout`: the cases of Table 329 through `main_readout_due` and the real log in a data folder of the check's own. Run from the repository's root. | Historical |
| `meters_log_fresh/fig_log_readout_flow.py` | Figure 395, the log's readout as built, with `flow_style.py`. | `figures/framework_log_readout_flow.png` |
| `meters_log_fresh/section131.md` | The text of plan Section 131 as inserted. | Historical |
| `meters_log_fresh/insert_section131.py` | Section 131 appended to the plan; plan Section 56.4, interfaces.md Section 19.5, performance_review.md and meters_csv_and_dsp_review.md's triage brought up to date; these rows and the git-ignore line, as edits of a file's text. Run from the repository's root. | Historical |
| `meters_log_fresh/commit_log_fresh.py` | The two commits, code and notes, through a private index from HEAD's text, every committed blob checked. Run from the repository's root. | Historical |
"""


def swap(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"not found once: {old[:80]!r}")
    return text.replace(old, new)


def edit_plan(text):
    if "\n## 131. " in text:
        raise SystemExit("the plan already has a Section 131")
    text = swap(text, """checks; the gateway with a live engine and every page closed is not checked yet (the user tests it later).
""", """checks; the gateway with a live engine and every page closed is not checked yet (the user tests it later).
Section 131 found that the readout then logged the results a page had last taken, has the log read the engine's newest
results, and checks the log's readout with every page closed through `main_readout_due` in `main_check`.
""")
    section = (HERE / "section131.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    if "LINUX_RUN" in section:
        raise SystemExit("section131.md still holds the place of the Linux run")
    return text.rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n"


def edit_iface(text):
    return swap(text, """(framework_plan.md, Section 56.4). The values go to segment
""", """(framework_plan.md, Section 56.4). The readout the log takes is made of the engine's newest scope and spectrum: the
pages' readout while a page is open and plots run, and otherwise, with no page or under Hold plots, which the log
ignores, a readout of copies the gateway reads from the engine for the log alone (framework_plan.md, Section 131). The
values go to segment
""")


def edit_perf(text):
    text = swap(text, """results taken, again and again, as if they were new.
""", """results taken, again and again, as if they were new. Plan Section 131 fixed it: the log reads the engine's newest
results into copies of its own whenever the pages' copies are not taken, with no page and under Hold plots.
""")
    return swap(text, """the Meters log's readout without an open page (found with C7). The half-band's wording (C26) is corrected in plan
""", """the Meters log's readout without an open page (found with C7), since fixed in plan Section 131. The half-band's
wording (C26) is corrected in plan
""")


def edit_review(text):
    text = swap(text, "| Confirmed by reading; the note's reproduction is its first test. The fix waits for the user (row 12). |",
                "| Confirmed by reading; the note's reproduction is its first test. Fixed in plan Section 131: the log reads the "
                "engine's newest results into copies of its own whenever the pages' copies are not taken. |")
    text = swap(text, "| Whether the log follows Hold plots is the user's decision. |",
                "| The user chose that the log ignore Hold plots; built in plan Section 131. |")
    return swap(text, "| Not built; the Hold question decides its shape. |",
                "| Built in plan Section 131 with the log's own copies, which keeps the pages' Hold and their kept frames "
                "as they were and leaves the take's effects with the pages. |")


def edit_readme(text):
    if "(`meters_log_fresh/`, plan Section 131)" in text:
        raise SystemExit("the README already has these rows")
    return text.rstrip("\n") + "\n" + ROWS


def edit_ignore(text):
    if IGNORE_LINE in text.splitlines():
        raise SystemExit(".gitignore already has the line")
    return text.rstrip("\n") + "\n" + IGNORE_LINE + "\n"


EDITS = {PLAN: edit_plan, IFACE: edit_iface, PERF: edit_perf, REVIEW: edit_review, README: edit_readme,
         IGNORE: edit_ignore}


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
