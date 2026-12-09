"""framework_plan.md, Section 26: reflow the paragraphs to 118 characters without breaking an inline formula ($...$)
across lines. Tables, display equations, headings and figure lines are left as they are. Hash-guarded; keeps CRLF.
Run from the repository root."""
import hashlib
import pathlib

P = pathlib.Path(r"notes\framework\framework_plan.md")
EXPECT = "82488a591efe2e7f"
WIDTH = 118

raw = P.read_bytes()
h = hashlib.sha256(raw).hexdigest()[:16]
assert h == EXPECT, f"framework_plan.md changed since it was read: {h}"
lines = raw.decode("utf-8").replace("\r\n", "\n").split("\n")
start = lines.index("## 26. Aliasing when the program decimates")
end = lines.index("## References")


def tokens(text):
    """Words, with every inline formula kept whole (its spaces do not split it)."""
    out, cur, in_math = [], "", False
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "$" and (i == 0 or text[i - 1] != "\\"):
            in_math = not in_math
            cur += ch
        elif ch == " " and not in_math:
            if cur:
                out.append(cur)
            cur = ""
        else:
            cur += ch
        i += 1
    if cur:
        out.append(cur)
    assert not in_math, text[:80]
    return out


def wrap(words):
    rows, cur = [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > WIDTH:
            rows.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}" if cur else w
    if cur:
        rows.append(cur)
    return rows


new, para, in_display = [], [], False


def flush():
    global para
    if para:
        new.extend(wrap(tokens(" ".join(para))))
        para = []


for ln in lines[start:end]:
    if ln.strip() == "$$":
        flush()
        in_display = not in_display
        new.append(ln)
    elif in_display or not ln.strip() or ln.startswith(("#", "![")) or (
            ln.startswith("|") and ln.rstrip().endswith("|")):  # a table row, not a wrapped |x| at a line start
        flush()
        new.append(ln)
    else:
        para.append(ln.strip())
flush()

lines[start:end] = new
out = "\r\n".join(lines).encode("utf-8")
P.write_bytes(out)
print("written; sha", hashlib.sha256(out).hexdigest()[:16])
