"""interfaces.md, Section 33.2: the paragraph on when the main page counts the X-Y window as open, wrapped again at 120
characters after plan Section 156.18's sentences were added to it; the words are checked to be unchanged.

    python rewrap_xy_open_paragraph.py      (from the repository's root)
"""
import sys
import textwrap
from pathlib import Path

F = Path("notes/framework/interfaces.md")
START = ("The main page counts the window as open while the window it knows is not closed and its last hello is"
         " less than")

raw = F.read_bytes()
crlf = b"\r\n" in raw
text = raw.decode("utf-8").replace("\r\n", "\n")
if text.count(START) != 1:
    sys.exit(f"the paragraph found {text.count(START)} times, not once")
i = text.index(START)
j = text.index("\n\n", i)
para = " ".join(text[i:j].split("\n"))
new = "\n".join(textwrap.wrap(para, width=120, break_long_words=False, break_on_hyphens=False))
if new.split() != para.split():
    sys.exit("the words changed")
text = text[:i] + new + text[j:]
F.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
print("rewrapped:", max(len(l) for l in new.split("\n")), "characters at most")
