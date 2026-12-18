"""The scripts archive's index: the rows of the pilot's widened search (framework_plan.md, Section 89.8), after the
fra_align_delay/ rows. insert_rows(text) works on the index's text; run as a script it edits the index in place. Run
from the repository's root."""
import pathlib

ROWS = [
    ("edit_pilot_search.py", "The pilot's search widened: `prepare_steps` and `fra_align_start` take the run's search through the clamp (1.5 s more, as far as the input ring holds it after the pilot, never less than the search); the worker gets the widened search. Run from the repository root.", "Historical"),
    ("edit_pilot_search_public.py", "The clamp moved out of the anonymous namespace as `fra_pilot_search`, its callers renamed. Run after `edit_pilot_search.py`, from the repository root.", "Historical"),
    ("edit_pilot_search_header.py", "`fra_run.h` declares `fra_pilot_search`; `prepare_steps`' comment names it. Run from the repository root.", "Historical"),
    ("edit_dsp_check_long_path.py", "`dsp_checks.cpp`: the loop's delay a member; `fra_pilot_search`'s values for rings of $2^{19}$ and $2^{16}$ frames; a 0.75 s path found by a stepped run, a 2.1 s one refused. Run from the repository root.", "Historical"),
    ("edit_dsp_loop_bound.py", "`dsp_checks.cpp`: the alignment check's writer stops 400000 frames past a run's start, less than its rings hold, so that a late worker on a busy computer never finds its frames overwritten (one full check run had failed there). Run from the repository root.", "Historical"),
    ("tips_pilot_search.py", "`fra-align-help`: the pilot searched over the streams' buffering plus 2 s; then `info_tips_apply.py --only fra-align-help`. Run from the repository root.", "Historical"),
    ("section89_8.md", "The text of plan Section 89.8, as inserted.", "Plan"),
    ("notes_pilot_search.py", "Rewraps `section89_8.md` and inserts it after Section 89.7; Sections 89.2 and 89.3 give the search as the buffering plus 2 s. Run from the repository root.", "Historical"),
    ("readme_pilot_search.py", "These rows. Run from the repository root.", "Historical"),
]
ANCHOR = "| `fra_align_delay/readme_fra_align_delay.py` | These rows. Run from the repository root. | Historical |\n"


def insert_rows(text):
    if "fra_align_delay/readme_pilot_search.py" in text:
        raise SystemExit("the rows are there already")
    if text.count(ANCHOR) != 1:
        raise SystemExit("the anchor row not found once")
    rows = "".join(f"| `fra_align_delay/{n}` | {w} | {st} |\n" for n, w, st in ROWS)
    return text.replace(ANCHOR, ANCHOR + rows)


if __name__ == "__main__":
    p = pathlib.Path("notes/framework/scripts_archive/README.md")
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    t = insert_rows(raw.decode("utf-8").replace("\r\n", "\n"))
    p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(len(ROWS), "rows")
