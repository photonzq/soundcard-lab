# After rewrap_section126_7.py, whose line-start replacement left a long line: the paragraph of Section 126.7 that
# begins "The user asked why the band-limited step" reflowed at 120 characters, an inline formula ($...$) or code span
# (`...`) never split, in section126_7.md and in the plan alike. Run from the repository root.
import pathlib
import re

START = "The user asked why the band-limited step"
WIDTH = 120


def reflow(par):
    lines, cur = [], ""
    for t in re.findall(r"\$[^$]*\$[^\s]*|`[^`]*`[^\s]*|\S+", " ".join(par.split("\n"))):
        if cur and len(cur) + 1 + len(t) > WIDTH:
            lines.append(cur)
            cur = t
        else:
            cur = f"{cur} {t}" if cur else t
    lines.append(cur)
    return "\n".join(lines)


for name in ["notes/framework/scripts_archive/pulse_check/section126_7.md", "notes/framework/framework_plan.md"]:
    p = pathlib.Path(name)
    s = p.read_text(encoding="utf-8")
    a = s.index("\n" + START) + 1
    b = s.index("\n\n", a)
    s = s[:a] + reflow(s[a:b]) + s[b:]
    p.write_text(s, encoding="utf-8", newline="")
    print(name, "reflowed")
