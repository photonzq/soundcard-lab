"""Two more rows of notes/framework/scripts_archive/README.md in the section on the live checks brought up to date, after
its last row. Usage: python readme_live_suite_refresh_2.py <path to scripts_archive/README.md>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")
ANCHOR = ("| `live_suite_refresh/readme_live_suite_refresh.py` | These rows. Argument: the path of this README. | "
          "Historical |\n")
ROWS = [
    ("live_suite_refresh/edit_histogram_clear_margin.py",
     "`histogram_live_check.py`: the count before Clear covers about 1 s before Hold and 1 s after it, each short by up "
     "to a message interval; at least 1.5 s instead of 2 s (1.80 to 1.96 s seen on Windows and Linux). Argument: the "
     "repository root.", "Historical"),
    ("live_suite_refresh/edit_zoom_render_fra_history.py",
     "`zoom_render_check.py`, the FRA page: its stepped and impulse results go through `showResult` into the "
     "measurement history (79ec8cc8), which the page draws from; `displayResult` alone drew nothing. Argument: the "
     "repository root.", "Historical"),
    ("live_suite_refresh/readme_live_suite_refresh_2.py", "These two rows and this one. Argument: the path of this "
     "README.", "Historical"),
]
if "live_suite_refresh/readme_live_suite_refresh_2.py" in s:
    raise SystemExit("the rows are there already")
if s.count(ANCHOR) != 1:
    raise SystemExit("the section's last row not found once")
s = s.replace(ANCHOR, ANCHOR + "".join(f"| `{n}` | {w} | {st} |\n" for n, w, st in ROWS))
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("README.md:", len(ROWS), "rows;", "CRLF" if crlf else "LF")
