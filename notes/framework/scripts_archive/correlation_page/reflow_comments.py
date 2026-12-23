r"""Wrap again, to at most 120 characters, every // comment paragraph of a C++ or JavaScript file that holds a line
longer than that. A paragraph is a run of comment lines with the same indentation, ended by an empty comment line, a
code line, or a list item ("//   - " starts an item, whose later lines hang under its text). Other paragraphs, and the
file's line endings, are left as they are. Prints the paragraphs it wrapped.

Usage: python reflow_comments.py <file> [<file> ...]"""
import re
import sys
import textwrap
from pathlib import Path

WIDTH = 120
COMMENT = re.compile(r"^(\s*)//( ?)(.*)$")
ITEM = re.compile(r"^(\s*)(- |\d+\. )")


def reflow(path):
    raw = Path(path).read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    lines = raw.replace("\r\n", "\n").split("\n")
    out, i, changed = [], 0, 0
    while i < len(lines):
        m = COMMENT.match(lines[i])
        if not m or not m.group(3).strip():
            out.append(lines[i])
            i += 1
            continue
        indent = m.group(1)
        body = m.group(3)
        item = ITEM.match(body)
        lead = body[:len(body) - len(body.lstrip())]
        hang = lead + (" " * len(item.group(2)) if item else "")
        para = [lines[i]]
        j = i + 1
        while j < len(lines):
            mj = COMMENT.match(lines[j])
            if not mj or mj.group(1) != indent or not mj.group(3).strip():
                break
            bj = mj.group(3)
            if ITEM.match(bj) or (bj[:len(bj) - len(bj.lstrip())] != hang):
                break
            para.append(lines[j])
            j += 1
        if any(len(line) > WIDTH for line in para):
            words = " ".join(COMMENT.match(line).group(3).strip() for line in para)
            first = indent + "// " + lead
            rest = indent + "// " + hang
            wrapped = textwrap.wrap(words, width=WIDTH, initial_indent=first, subsequent_indent=rest,
                                    break_long_words=False, break_on_hyphens=False)
            out.extend(wrapped)
            changed += 1
            print(f"{path}: wrapped the paragraph at line {i + 1}")
        else:
            out.extend(para)
        i = j
    text = "\n".join(out)
    Path(path).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    return changed


for f in sys.argv[1:]:
    reflow(f)
