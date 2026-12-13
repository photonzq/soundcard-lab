"""Re-wraps the prose that windows_docs.py wrote so that no inline $...$ crosses a line break (the previewers' rule,
notes/scripts_archive/check_previewer_rules.py): framework_plan.md Section 63, Section 60.1's paragraph on the
default window and interfaces.md's paragraph on the FFT dialog's ENBW example. Lines are filled to 120 characters and
broken only at spaces outside math. Also drops Section 63.1's early mention of Table 122, so that Table 121 is cited
first. Run from the repository root."""
import sys
from pathlib import Path

ROOT = Path.cwd()
WIDTH = 120


GLUE = ("Table", "Tables", "Figure", "Figures", "Section", "Sections", "Eq.", "Eqs.", "p.", "pp.", "(Eq.", "(Eqs.",
        "(Section", "(Table", "(Figure")


def tokens(text):
    """Words, with every inline math span kept as one token, and "Table", "Figure", "Section", "Eq." and "p." kept
    with the number that follows (so that a checker finds the citation on one line)."""
    out, cur, in_math = [], "", False
    for w in text.split(" "):
        cur = f"{cur} {w}" if cur else w
        if (w.count("$") - 2 * w.count("$$")) % 2 == 1:
            in_math = not in_math
        if not in_math:
            out.append(cur)
            cur = ""
    if cur:
        out.append(cur)
    glued = []
    for t in out:
        if glued and glued[-1].split(" ")[-1] in GLUE:
            glued[-1] = f"{glued[-1]} {t}"
        else:
            glued.append(t)
    return glued


def fill(text):
    lines, line = [], ""
    for t in tokens(text):
        if line and len(line) + 1 + len(t) > WIDTH:
            lines.append(line)
            line = t
        else:
            line = f"{line} {t}" if line else t
    if line:
        lines.append(line)
    return lines


def prose(block):
    first = block[0]
    return not first.startswith(("|", "$$", "#", "![", "- ", "  ", "<"))


def reflow(lines, start, end):
    """Re-wraps the prose paragraphs among lines[start:end]; returns the new lines and how many paragraphs changed."""
    out, block, changed, in_display = [], [], 0, False

    def flush():
        nonlocal changed
        if block:
            if prose(block):
                new = fill(" ".join(l.strip() for l in block))
                changed += new != block
                out.extend(new)
            else:
                out.extend(block)
            block.clear()

    for line in lines[start:end]:
        if line.strip() == "$$":
            flush()
            in_display = not in_display
            out.append(line)
        elif in_display:
            out.append(line)
        elif line.strip() == "":
            flush()
            out.append(line)
        else:
            block.append(line)
    flush()
    return lines[:start] + out + lines[end:], changed


def paragraph_of(lines, marker):
    i = next(k for k, l in enumerate(lines) if marker in l)
    a = i
    while a > 0 and lines[a - 1].strip():
        a -= 1
    b = i
    while b + 1 < len(lines) and lines[b + 1].strip():
        b += 1
    return a, b + 1


def edit(path, fn):
    p = ROOT / path
    raw = p.read_bytes().decode("utf-8")
    lines = raw.split("\r\n")
    lines = fn(lines)
    p.write_bytes("\r\n".join(lines).encode("utf-8"))


def plan(lines):
    old = "For SciPy's flat top ($K = 5$, Table 122), $w(0)"
    hits = [k for k, l in enumerate(lines) if old in l]
    if len(hits) > 1:
        sys.exit(f"Section 63.1's mention of Table 122 found {len(hits)} times")
    if hits:  # a second run finds it gone
        lines[hits[0]] = lines[hits[0]].replace(old, "For SciPy's flat top ($K = 5$), $w(0)")
    start = next(k for k, l in enumerate(lines) if l.startswith("## 63. "))
    end = next(k for k, l in enumerate(lines) if l == "## References")
    lines, n = reflow(lines, start, end)
    a, b = paragraph_of(lines, "For the default spectrum, HFT144D")
    lines, m = reflow(lines, a, b)
    print(f"framework_plan.md: {n} paragraphs of Section 63 and {m} of Section 60.1 re-wrapped")
    return lines


def interfaces(lines):
    a, b = paragraph_of(lines, "The example's ENBW is $4.5386")
    lines, n = reflow(lines, a, b)
    print(f"interfaces.md: {n} paragraph re-wrapped")
    return lines


if __name__ == "__main__":
    edit("notes/framework/framework_plan.md", plan)
    edit("notes/framework/interfaces.md", interfaces)
