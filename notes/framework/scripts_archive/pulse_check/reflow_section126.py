# After rewrap_section126.py, whose line-start replacements left two long lines: the paragraphs of Section 126 that
# begin "The wave source's square" and "The kernel's window stays close" reflowed at 120 characters, an inline formula
# ($...$) or code span (`...`) never split, in section126.md and in the plan alike. Run from the repository root.
import pathlib
import re

STARTS = ["The wave source's square", "The kernel's window stays close"]
WIDTH = 120


def tokens(text):
    # words, with $...$ and `...` spans kept whole (their spaces included)
    out, i = [], 0
    for m in re.finditer(r"\$[^$]*\$[^\s]*|`[^`]*`[^\s]*|\S+", text):
        out.append(m.group(0))
    return out


def reflow(par):
    lines, cur = [], ""
    for t in tokens(" ".join(par.split("\n"))):
        if cur and len(cur) + 1 + len(t) > WIDTH:
            lines.append(cur)
            cur = t
        else:
            cur = f"{cur} {t}" if cur else t
    lines.append(cur)
    return "\n".join(lines)


for name in ["notes/framework/scripts_archive/pulse_check/section126.md", "notes/framework/framework_plan.md"]:
    p = pathlib.Path(name)
    s = p.read_text(encoding="utf-8")
    for start in STARTS:
        a = s.index("\n" + start) + 1
        b = s.index("\n\n", a)
        s = s[:a] + reflow(s[a:b]) + s[b:]
    p.write_text(s, encoding="utf-8", newline="")
    print(name, "reflowed")
