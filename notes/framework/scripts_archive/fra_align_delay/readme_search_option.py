"""The scripts archive's index: the rows of the engine's start option --pilot-search-s (framework_plan.md, Section 89.9),
after the rows of the Linux loop's probe. insert_rows(text) works on the index's text; run as a script it edits the
index in place. Run from the repository's root."""
import pathlib

ROWS = [
    ("edit_pilot_search_option.py", "The pilot's search beyond the buffering made the engine's start option `--pilot-search-s` (default 0.5 s): `FraRun::pilot_search_extra_s` replaces `kFraPilotSearchExtraSeconds`, `fra_pilot_search` and `prepare_steps` take it, the engine sets it at start, prints the search when above 0.5 s, and lists the option in its help. Run from the repository root.", "Historical"),
    ("edit_dsp_check_search_option.py", "`dsp_checks.cpp`, the alignment check's part 7: the clamp with its extra given (0 and 1.5 s); a 0.75 s path missed by default and found with `--pilot-search-s 2`, a 2.1 s path missed with it. Run from the repository root.", "Historical"),
    ("edit_options_check_search.py", "`frontend/checks/options_check.py`: `--pilot-search-s` of $-1$, nan and $2 \\times 10^6$ refused, 2 and 0.2 taken. Run from the repository root.", "Historical"),
    ("tips_pilot_search_option.py", "`fra-align-help`: the search the buffering plus 0.5 s, widened by the engine's start option; then `info_tips_apply.py --only fra-align-help`. Run from the repository root.", "Historical"),
    ("readme_engine_search_option.py", "`engine/README.md`, \"Running\": `--pilot-search-s` among the options whose crash cases are refused, and what it sets. Run from the repository root.", "Historical"),
    ("section89_9.md", "The text of plan Section 89.9, as inserted.", "Plan"),
    ("notes_pilot_search_option.py", "Inserts `section89_9.md` after Section 89.8; Sections 89.2 and 89.3 give the search as the buffering plus 0.5 s with the option, Section 89.8 says the constant became it. Run from the repository root.", "Historical"),
    ("rewrap_section89_9.py", "Rewraps `section89_9.md` with every inline formula on one line (one had broken across lines) and replaces plan Section 89.9 with it. Run from the repository root.", "Historical"),
    ("commit_search_option.py", "Commits these files with each blob written from an ordinary read of the file, the index as HEAD's plus these rows, through a temporary index. Run from the repository root.", "Historical"),
    ("readme_search_option.py", "These rows. Run from the repository root.", "Historical"),
]
ANCHOR = "| `fra_align_delay/readme_linux_probe.py` | These rows. Run from the repository root. | Historical |\n"


def insert_rows(text):
    if "fra_align_delay/readme_search_option.py" in text:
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
