"""The main page's window controls: Minimize on the maximized plot restores the layout first (the user's report: only that
plot was left on the page, folded, the other two hidden). setMinimized in frontend/web/app.js un-maximizes the plot
before minimizing it, and frontend/checks/page_logic_check.js checks that the plot area and the plot lose their
maximized marks, the stored maximized plot is none, and the plot is minimized. Exact replacements found once; the
files keep their line ends.

    python edit_minimize_maximized.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])

APP = [
    ("""function setMinimized(v, on) {
    panelEl(v).classList.toggle("minimized", on);""",
     """function setMinimized(v, on) {
    // the maximized plot minimized: the layout restored first, so that the other plots show again beside it, as Close
    // does (setOpen); Maximize hides every plot but the maximized one (.plots.maximized in index.css), and a minimize
    // alone left that in force, the page then showing this one plot folded (the user's report; ui_audit.md)
    if (on && maxed === v) setMaximized(v);
    panelEl(v).classList.toggle("minimized", on);"""),
]

CHECK = [
    ("""run("setMinimized('scope', true)");
check("minimize marks the scope panel (1 = yes)", elements["scope-panel"].classList.contains("minimized") ? 1 : 0, 1, 0);
run("setMinimized('scope', false)");""",
     """run("setMinimized('scope', true)");
check("minimize marks the scope panel (1 = yes)", elements["scope-panel"].classList.contains("minimized") ? 1 : 0, 1, 0);
run("setMinimized('scope', false)");
// Minimize of the maximized panel restores the layout first (the user's report: only that panel was left, folded)
run("setMaximized('spectrum')");
run("setMinimized('spectrum', true)");
check("minimize of the maximized spectrum: nothing maximized any more, the spectrum minimized (1 = yes)",
      !selected[".plots"].classList.contains("maximized") && !elements["spectrum-panel"].classList.contains("maxed") &&
      elements["spectrum-panel"].classList.contains("minimized") && run("maxed") === null ? 1 : 0, 1, 0);
run("setMinimized('spectrum', false)");
check("  restored again: the spectrum shown, not maximized (1 = yes)",
      !elements["spectrum-panel"].classList.contains("minimized") && run("maxed") === null ? 1 : 0, 1, 0);"""),
]


def apply(path, edits):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{path.name}: found {n} times: {old[:70]!r}")
        s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", path.name)


apply(ROOT / "frontend" / "web" / "app.js", APP)
apply(ROOT / "frontend" / "checks" / "page_logic_check.js", CHECK)
