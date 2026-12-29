"""Rewraps, in the manual's chapters, each paragraph of prose that holds a line over 120 characters, filling its lines
greedily up to 120 characters. Only the line breaks change: the script joins the paragraph's lines, breaks it again at
spaces that lie outside inline mathematics ($...$), code (`...`), bracketed text ([...], which holds citations,
references and figure captions' links) with the link target that follows it, and attribute blocks ({...}), and checks
that the paragraph's characters other than white space are the same before and after. It leaves tables (lines that
start with "|"), table captions (":"), headings ("#"), display mathematics (between lines that start with "$$") and
blank lines alone, and keeps a list item's marker and the indentation of its continuation lines.

Usage: python reflow_long_paragraphs.py <chapter.md> [...]
Prints each paragraph rewrapped (its first line number and its line count before and after) and the lines still over
120 characters, which hold a single unbreakable piece longer than that.
"""
import re
import sys

WIDTH = 120
ITEM = re.compile(r"^(\s*)([-*]|\d+\.)\s+")


def pieces(text):
    """The paragraph's text split at the spaces where a line may break. A figure's caption, the brackets that follow
    "!", may break; other brackets (citations, references, links) and what they enclose may not."""
    out, cur, i, n = [], [], 0, len(text)
    stack = []        # "img" for a figure's caption, "br" for other brackets
    in_math = in_code = False
    in_target = in_attr = False
    while i < n:
        c = text[i]
        if in_code:
            cur.append(c)
            in_code = c != "`"
        elif in_math:
            cur.append(c)
            if c == "\\" and i + 1 < n:
                cur.append(text[i + 1])
                i += 1
            elif c == "$":
                in_math = False
        elif in_target:
            cur.append(c)
            in_target = c != ")"
        elif in_attr:
            cur.append(c)
            in_attr = c != "}"
        elif c == "`":
            cur.append(c)
            in_code = True
        elif c == "$":
            cur.append(c)
            in_math = True
        elif c == "[":
            cur.append(c)
            stack.append("img" if i > 0 and text[i - 1] == "!" else "br")
        elif c == "]":
            cur.append(c)
            if stack:
                stack.pop()
            if "br" not in stack and i + 1 < n and text[i + 1] == "(":
                cur.append("(")
                i += 1
                in_target = True
        elif c == "{" and "br" not in stack:
            cur.append(c)
            in_attr = True
        elif c == " " and "br" not in stack:
            if cur:
                out.append("".join(cur))
                cur = []
        else:
            cur.append(c)
        i += 1
    if cur:
        out.append("".join(cur))
    return out


def fill(words, first_prefix, rest_prefix):
    lines, line = [], first_prefix
    empty = True
    for w in words:
        if empty:
            line += w
            empty = False
        elif len(line) + 1 + len(w) <= WIDTH:
            line += " " + w
        else:
            lines.append(line)
            line = rest_prefix + w
    lines.append(line)
    return lines


def reflow(path):
    raw = open(path, "rb").read()
    text = raw.decode("utf-8")
    crlf = "\r\n" in text
    lines = text.replace("\r\n", "\n").split("\n")
    out, i, in_display = [], 0, False
    while i < len(lines):
        line = lines[i]
        if line.startswith("$$"):
            # "$$" opens a block and "$$" or "$$ {#eq:...}" closes it
            in_display = not in_display
            out.append(line)
            i += 1
            continue
        if in_display or not line.strip() or line.lstrip().startswith(("|", "#", ":")):
            out.append(line)
            i += 1
            continue
        # a paragraph: lines up to a blank line, a display block, a table or a heading, or the next list item
        j = i + 1
        while j < len(lines) and lines[j].strip() and not lines[j].startswith("$$") and \
                not lines[j].lstrip().startswith(("|", "#")) and not ITEM.match(lines[j]):
            j += 1
        para = lines[i:j]
        if max(len(p) for p in para) <= WIDTH:
            out.extend(para)
            i = j
            continue
        m = ITEM.match(para[0])
        first_prefix = m.group(0) if m else re.match(r"^\s*", para[0]).group(0)
        rest_prefix = " " * len(first_prefix) if m else first_prefix
        body = " ".join([para[0][len(first_prefix):]] + [p.strip() for p in para[1:]])
        new = fill(pieces(body), first_prefix, rest_prefix)
        before = re.sub(r"\s+", "", "".join(para))
        after = re.sub(r"\s+", "", "".join(new))
        assert before == after, f"{path}: line {i + 1}: the text changed"
        print(f"{path}: line {i + 1}: {len(para)} lines -> {len(new)}")
        out.extend(new)
        i = j
    new_text = "\n".join(out)
    open(path, "wb").write((new_text.replace("\n", "\r\n") if crlf else new_text).encode("utf-8"))
    for k, line in enumerate(out, 1):
        if len(line) > WIDTH and not line.lstrip().startswith(("|", "$$")):
            print(f"{path}: line {k} still has {len(line)} characters")


for p in sys.argv[1:]:
    reflow(p)
