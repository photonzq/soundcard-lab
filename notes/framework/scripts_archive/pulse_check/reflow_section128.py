# After insert_section128.py: the paragraph of Section 128.1 that begins "The correction extends to every order" split
# the formula of G''(0) across two lines; the paragraph reflowed at 120 characters, an inline formula ($...$) or code
# span (`...`) never split, in section128.md and in the plan alike. Run from the repository root.
import pathlib
import re

START = "The correction extends to every order."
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


for name in ["notes/framework/scripts_archive/pulse_check/section128.md", "notes/framework/framework_plan.md"]:
    p = pathlib.Path(name)
    s = p.read_text(encoding="utf-8")
    a = s.index("\n" + START) + 1
    b = s.index("\n\n", a)
    s = s[:a] + reflow(s[a:b]) + s[b:]
    p.write_text(s, encoding="utf-8", newline="")
    print(name, "reflowed")
