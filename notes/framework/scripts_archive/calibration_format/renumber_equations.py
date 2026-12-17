"""Renumber the equations of calibration_file_format.md into reading order: the example's Eq. (11) in Section 3.6
becomes Eq. (3) and the Calibration page's Eqs. (3) to (10) become (4) to (11). References that name another note
("`framework_plan.md`, Eq. 75") are left alone. Run once from any folder; prints each change."""
import re
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "calibration_file_format.md"


def new(n):
    n = int(n)
    return 3 if n == 11 else n + 1 if 3 <= n <= 10 else n


text = DOC.read_text(encoding="utf-8")
changes = []


def sub(pattern, repl):
    global text

    def f(m):
        out = repl(m)
        if out != m.group(0):
            changes.append(f"{m.group(0)!r} -> {out!r}")
        return out
    text = re.sub(pattern, f, text)


NOT_OTHER = r"(?<!md`, )"
sub(r"\\tag\{(\d+)\}", lambda m: f"\\tag{{{new(m.group(1))}}}")
# one pass for "Eq. (n)" and "Eqs. (n) to (m)" together: the run that wrote the note used two passes, which moved the
# first number of each range twice; the two ranges were then set right by hand
sub(NOT_OTHER + r"(Eqs?\. )\((\d+)\)(?: to \((\d+)\))?",
    lambda m: f"{m.group(1)}({new(m.group(2))})" + (f" to ({new(m.group(3))})" if m.group(3) else ""))
sub(NOT_OTHER + r"(Eqs?\. )(\d+)(?=[),;: ])", lambda m: f"{m.group(1)}{new(m.group(2))}")
DOC.write_text(text, encoding="utf-8")
print("\n".join(changes))
print(f"{len(changes)} changes")
