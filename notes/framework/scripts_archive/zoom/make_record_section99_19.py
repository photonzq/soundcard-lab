# One-off, first run inline: writes zoom/record_section99_19.py from panel_screenshot/record_section170_11.py with the
# section's names changed (its docstring's third line was then rewrapped by hand, and one sentence of its row dropped).
# Run from the repository's root.
from pathlib import Path
src = Path("notes/framework/scripts_archive/panel_screenshot/record_section170_11.py").read_text(encoding="utf-8")
pairs = [
    ('"""170.11, a picture being saved shows nothing until it is done (the user\'s suggestion of an indicator, and the cases\nfor it), into the plan at the end of Section 170, before "## 171.", and the scripts\' index\'s rows for its text and this\nscript,',
     '"""99.19, the zoom window\'s Centre that does not follow the chosen demodulator (the user\'s report, and the cases for\nwhat "already there" means and for a tone or a PLL as the reference), into the plan at the end of Section 99, before\n"## 100.", and the scripts\' index\'s rows for its text and this script,'),
    ('python record_section170_11.py', 'python record_section99_19.py'),
    ('DRAFT = "notes/framework/scripts_archive/panel_screenshot/section170_11.md"', 'DRAFT = "notes/framework/scripts_archive/zoom/section99_19.md"'),
    ('SELF = "notes/framework/scripts_archive/panel_screenshot/record_section170_11.py"', 'SELF = "notes/framework/scripts_archive/zoom/record_section99_19.py"'),
    ('NEXT = "\\n## 171. "', 'NEXT = "\\n## 100. "'),
    ('ANCHOR = "| `panel_screenshot/png_text_check_doc.py` |"', 'ANCHOR = "| `zoom/zoom_route_as_built.py` |"'),
    ('"""HEAD\'s plan with 170.11 inserted', '"""HEAD\'s plan with 99.19 inserted'),
    ('raise SystemExit(f"lines of 170.11 over 120 characters: {long}")', 'raise SystemExit(f"lines of 99.19 over 120 characters: {long}")'),
    ('if "### 170.11 " in plan:\n        raise SystemExit("the plan holds a 170.11 already")', 'if "### 99.19 " in plan:\n        raise SystemExit("the plan holds a 99.19 already")'),
    ('raise SystemExit("the plan\'s \'## 171.\' heading is not found once")', 'raise SystemExit("the plan\'s \'## 100.\' heading is not found once")'),
    ('raise SystemExit("no blank line before \'## 171.\'")', 'raise SystemExit("no blank line before \'## 100.\'")'),
    ('raise SystemExit(f"{path}: the working file is not HEAD\'s text with 170.11; nothing committed")', 'raise SystemExit(f"{path}: the working file is not HEAD\'s text with 99.19; nothing committed")'),
]
for a, b in pairs:
    if src.count(a) != 1:
        raise SystemExit(f"not found once: {a[:60]!r}")
    src = src.replace(a, b)
start = src.index('ROWS = r"""')
end = src.index('"""', start + 11) + 3
rows = ('ROWS = r"""| `zoom/section99_19.md` | The text of 99.19: the user\'s report that the Centre does not follow the chosen '
        'demodulator, the behaviour as built (a change of the Demodulator while the zoom runs retunes the new one to the box\'s '
        'centre), what marks a demodulator as set up in the state, the cases A to C for "already there" and i to iii for a '
        'tone or a PLL as the reference; inserted by `record_section99_19.py`. | Historical |\n'
        '| `zoom/record_section99_19.py` | 99.19 into the plan at the end of Section 99, before "## 100.", and these rows, from '
        'HEAD\'s plan and index; with `--commit` and a message file, the commit through a temporary index, main moved only if '
        'still at the HEAD read, the shared index\'s entries set to the new blobs and the committed blobs read back. Written '
        'from `panel_screenshot/record_section170_11.py` with the names changed. Arguments: the repository\'s root, '
        '`--commit` and the message file. | Historical |\n"""')
src = src[:start] + rows + src[end:]
assert "170.11" not in src.replace("record_section170_11.py", ""), [l for l in src.splitlines() if "170.11" in l]
Path("notes/framework/scripts_archive/zoom/record_section99_19.py").write_text(src, encoding="utf-8", newline="\n")
print("written")

# Second inline run, after the user's answers on the Centre and the report of the demodulators the zoom leaves on: the
# row of section99_19.md in record_section99_19.py replaced by one naming the two reports and the cases F1 to F3.
p = Path("notes/framework/scripts_archive/zoom/record_section99_19.py")
s = p.read_text(encoding="utf-8")
old_start = s.index("| `zoom/section99_19.md` |")
old_end = s.index("| Historical |", old_start) + len("| Historical |")
new = ("| `zoom/section99_19.md` | The text of 99.19, the user's two reports on the zoom window: the Centre that does not "
       "follow the chosen demodulator (as built, the user's answers: only a demodulator that is on is there, a tone or a "
       "PLL named in the box with the box disabled) and the demodulators the zoom switches on and never off (the cause "
       "read from the code, the cases F1 to F3); inserted by `record_section99_19.py`. | Historical |")
s = s[:old_start] + new + s[old_end:]
p.write_text(s, encoding="utf-8", newline="\n")
print("row updated")
