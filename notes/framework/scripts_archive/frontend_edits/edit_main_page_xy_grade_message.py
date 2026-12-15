r"""Main page (frontend/web/app.js): the X-Y window's trace messages carry the gateway's reply about its persistence
(state.xy_persist.message, while it is on), which the window shows in its Persistence panel (interfaces.md, Section
33.5). The anchor must occur exactly once. Run from the repository root.

    python edit_main_page_xy_grade_message.py"""
from pathlib import Path

p = Path("frontend/web/app.js")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
old = """                           held: !!(state && state.running === false)}, location.origin);"""
new = """                           held: !!(state && state.running === false),
                           gradeMessage: state && state.xy_persist && state.xy_persist.on ? state.xy_persist.message || "" : ""},
                       location.origin);"""
assert s.count(old) == 1, old
s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print(f"patched {p}")
