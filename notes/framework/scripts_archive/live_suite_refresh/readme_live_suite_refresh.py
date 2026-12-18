"""The rows of notes/framework/scripts_archive/README.md for the live checks brought up to date after the live suite of
2026-12-17, and the GCC warning in the Align delay's result info, appended at its end.
Usage: python readme_live_suite_refresh.py <path to scripts_archive/README.md>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")

ROWS = [
    ("live_suite_refresh/edit_stale_live_checks.py",
     "Three live checks brought up to deliberate changes: `lockin_page_render_check.py` (the history in hours since "
     "805396ac: 2 h, 7200 s), `histogram_live_check.py` (the refusals since 1f1bf938: 0 bins, the bad ranges, -1 s) "
     "and `files_live_check.py` (a snapshot's `preset.json`). Argument: the repository root.", "Historical"),
    ("fra_dwell/fix_align_info_init.py",
     "`engine/src/fra_run.cpp`: the Align delay run's `FraResultInfo` names `dwell_max_s`, which GCC's "
     "-Wmissing-field-initializers flagged on the Linux build. Argument: the repository root.", "Historical"),
    ("live_suite_refresh/readme_live_suite_refresh.py", "These rows. Argument: the path of this README.",
     "Historical"),
]
head = ("\n## The live checks brought up to date after the live suite (`live_suite_refresh/`)\n\n"
        "| Script | What it did | Status |\n|---|---|---|\n")
if "live_suite_refresh/readme_live_suite_refresh.py" in s:
    raise SystemExit("the rows are there already")
if not s.endswith("\n"):
    s += "\n"
s += head + "".join(f"| `{n}` | {w} | {st} |\n" for n, w, st in ROWS)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("README.md:", len(ROWS), "rows;", "CRLF" if crlf else "LF")
