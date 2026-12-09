r"""Repair LaTeX macros that a non-raw Python string turned into control bytes in the notes, and list the Python
strings that would do it again.

A "\t" in a non-raw string becomes a tab, so "\times" was written as a tab followed by "imes" and "\tau" as a tab
followed by "au": four times in framework_plan.md (the lock-in checks of Section 22) and twice in interfaces.md
(Sections 16 and the snapshot's overload row). The script puts the macros back, then scans the notes and the pages for
any control byte left inside a line (tab, carriage return, backspace, form feed, vertical tab, bell), and the Python
files of the gateway and the archive for non-raw string literals, f-strings included, whose value holds a control byte
followed by the rest of a LaTeX macro name.
Run from the repository root:  python notes/framework/scripts_archive/frontend_edits/fix_tab_escapes.py .
"""
import glob
import io
import re
import sys
import tokenize
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
MACROS = {"imes": r"\times", "au": r"\tau", "heta": r"\theta", "ext": r"\text", "ilde": r"\tilde"}
FIXED = [ROOT / "notes" / "framework" / "framework_plan.md", ROOT / "notes" / "framework" / "interfaces.md"]

for path in FIXED:
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    n = 0
    for tail, macro in MACROS.items():
        bad = "\t" + tail
        n += text.count(bad)
        text = text.replace(bad, macro)
    if n:
        path.write_bytes(text.encode("utf-8"))
    print(f"{path.name}: {n} macros repaired")

# Control bytes left inside a line (a CR right before LF is a line ending, not damage).
CONTROL = re.compile(rb"[\t\r\x07\x08\x0b\x0c]")
CONTROL_CODE = re.compile(rb"[\r\x07\x08\x0b\x0c]")  # tabs are ordinary indentation in scripts and style sheets
pages = glob.glob(str(ROOT / "frontend" / "web" / "*.*")) + [str(p) for p in FIXED] + \
    glob.glob(str(ROOT / "notes" / "framework" / "*.md"))
left = 0
for f in sorted(set(pages)):
    rule = CONTROL if f.endswith((".html", ".md")) else CONTROL_CODE
    for i, line in enumerate(Path(f).read_bytes().split(b"\n"), 1):
        if line.endswith(b"\r"):
            line = line[:-1]
        if rule.search(line):
            left += 1
            print(f"control byte: {Path(f).name}:{i}")
print("control bytes left in notes and pages:", left)

# Non-raw literals whose value would hold a control byte starting a macro.
MACRO_TAIL = re.compile(r"[\t\r\x07\x08\x0b\x0c](imes|au|heta|ext|ilde|vert|ight|angle|eta|ar|rac|arphi|ec|lpha|pprox)"
                        r"|\n(u|eq|abla|ot|orm)\b")
ESCAPED = re.compile(r"(?<!\\)\\(times|tau|theta|text|tilde|rvert|right|rangle|beta|bar|frac|varphi|vec|alpha|approx|"
                     r"nu|neq|nabla|not|norm)\b")
code = glob.glob(str(ROOT / "frontend" / "**" / "*.py"), recursive=True) + \
    glob.glob(str(ROOT / "notes" / "framework" / "scripts_archive" / "**" / "*.py"), recursive=True)
found = 0
for f in code:
    if Path(f).name == "fix_tab_escapes.py":
        continue
    src = Path(f).read_text(encoding="utf-8", errors="replace")
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(src).readline))
    except (tokenize.TokenError, SyntaxError):
        continue
    for t in tokens:
        kind = tokenize.tok_name[t.type]
        if kind not in ("STRING", "FSTRING_START", "FSTRING_MIDDLE"):
            continue
        s = t.string
        prefix = re.match(r"[A-Za-z]*", s).group().lower() if kind != "FSTRING_MIDDLE" else ""
        if "r" in prefix:
            continue
        if ESCAPED.search(s) or MACRO_TAIL.search(s):
            found += 1
            print(f"non-raw LaTeX: {Path(f).relative_to(ROOT)}:{t.start[0]}: {s[:70]!r}")
print("non-raw strings with a LaTeX escape:", found)
