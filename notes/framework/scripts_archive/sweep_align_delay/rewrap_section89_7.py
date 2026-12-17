"""section89_7.md: the full check run's line added before "Not tried live", and every paragraph and list item rewrapped
at 120 columns, inline mathematics kept on one line (display blocks, the figure and its caption's first line as they
are). Run from the repository's root."""
import pathlib
import re
import textwrap

p = pathlib.Path("notes/framework/scripts_archive/sweep_align_delay/section89_7.md")
s = p.read_text(encoding="utf-8").replace("\r\n", "\n")
run = ("- `build.ps1 -RunChecks`: the 8 engine diagnostics, the 32 gateway check programs (`sweep_check` 210 checks,\n"
       "  `fra_check` 171) and the 27 page checks pass, with no compiler warning.\n")
if "build.ps1 -RunChecks" not in s:
    s = s.replace("- Not tried live: a sweep", run + "- Not tried live: a sweep")


def wrap(block, first, rest):
    text = " ".join(line.strip() for line in block)
    text = re.sub(r"\$[^$]+\$", lambda m: m.group(0).replace(" ", "\x00"), text)
    lines = textwrap.wrap(text, width=120, initial_indent=first, subsequent_indent=rest, break_long_words=False,
                          break_on_hyphens=False)
    return [line.replace("\x00", " ") for line in lines]


out, block, kind = [], [], None
def flush():
    global block, kind
    if block:
        out.extend(wrap([block[0][2:]] + block[1:], "- ", "  ") if kind == "item" else wrap(block, "", ""))
    block, kind = [], None

in_math = False
for line in s.split("\n"):
    if line.strip() == "$$":
        flush()
        in_math = not in_math
        out.append(line)
        continue
    if in_math or line.startswith("#") or line.startswith("![") or line == "":
        flush()
        out.append(line)
        continue
    if line.startswith("- "):
        flush()
        block, kind = [line], "item"
        continue
    if line.startswith("  ") and kind == "item":
        block.append(line)
        continue
    if kind is None:
        kind = "para"
    block.append(line)
flush()
p.write_text("\n".join(out), encoding="utf-8")
long = [i + 1 for i, l in enumerate(out) if len(l) > 120]
print("rewrapped; lines over 120:", long)
