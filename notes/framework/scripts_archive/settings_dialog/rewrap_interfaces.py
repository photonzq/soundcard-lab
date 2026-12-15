"""Rewrap two interfaces.md paragraphs that notes_settings.py's replacements joined onto their old line ends."""
import sys
import textwrap
from pathlib import Path


def rewrap(s, first, last_line_start, width=120, indent=""):
    i = s.index(first)
    j = s.index(last_line_start, i)
    j = s.index("\n", j) + 1
    block = s[i:j]
    lines = block.rstrip("\n").split("\n")
    lead = indent
    text = " ".join(l.strip() for l in lines)
    if text.startswith("- "):
        wrapped = textwrap.wrap(text[2:], width=width, initial_indent="- ", subsequent_indent="  ",
                                break_long_words=False, break_on_hyphens=False)
    else:
        wrapped = textwrap.wrap(text, width=width, break_long_words=False, break_on_hyphens=False)
    return s[:i] + "\n".join(wrapped) + "\n" + s[j:]


def fix(s):
    s = rewrap(s, "- Shut down, in the Engine section of the header's Settings dialog", "  (`packaging/package_check_*.py`, the route end to end).")
    s = rewrap(s, "the input's other conditions. The header's Settings dialog (Section 9.7) has", "`{type: \"output\", mode, device}`; after a loss the input's asks first")
    return s


if __name__ == "__main__":
    p = Path(sys.argv[1])
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = fix(raw.replace("\r\n", "\n"))
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("rewrapped")
