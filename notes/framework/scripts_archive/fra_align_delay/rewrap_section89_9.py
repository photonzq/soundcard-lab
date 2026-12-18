"""section89_9.md rewrapped at 120 columns with every inline formula kept on one line (one had broken across lines, which
the previewer rules flag), display formulas left as they are; then plan Section 89.9 replaced by it. Run from the
repository's root."""
import pathlib
import re
import textwrap

HERE = pathlib.Path(__file__).resolve().parent


def rewrap_text(text):
    out, block, in_display = [], [], False

    def flush():
        if block:
            t = " ".join(l.strip() for l in block)
            t = re.sub(r"\$[^$]+\$", lambda m: m.group(0).replace(" ", "\x00"), t)
            out.extend(l.replace("\x00", " ") for l in textwrap.wrap(t, 120, break_long_words=False,
                                                                       break_on_hyphens=False))
            block.clear()
    for line in text.split("\n"):
        if line.strip() == "$$":
            flush()
            in_display = not in_display
            out.append(line)
        elif in_display or line.startswith("#") or line == "":
            flush()
            out.append(line)
        else:
            block.append(line)
    flush()
    return "\n".join(out)


src = HERE / "section89_9.md"
section = rewrap_text(src.read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n"))
src.write_text(section + "\n", encoding="utf-8")

p = pathlib.Path("notes/framework/framework_plan.md")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
a = s.index("### 89.9 The pilot's search beyond the buffering is an engine start option")
b = s.index("\n## 90. The dwell worked out for each point", a)
s = s[:a] + section + "\n" + s[b:]
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("section89_9.md rewrapped; plan Section 89.9 replaced")
