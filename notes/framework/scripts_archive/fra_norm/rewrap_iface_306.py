"""Rewraps, at 120 columns, the paragraphs of interfaces.md Section 30.6 that notes_fra_norm.py lengthened (Where it
is kept, The panel, The 1k Norm switch, and the checks), as the rest of the section is wrapped. Code spans and inline
formulas are kept on one line. Only paragraphs within Section 30.6 that hold a line over 120 characters are touched.
The file keeps its CRLF line ends.

Run:  python rewrap_iface_306.py REPOSITORY_ROOT
"""
import re
import sys
import textwrap
from pathlib import Path


def wrap(par):
    # spaces inside `code` and $math$ become a placeholder, so that no line breaks inside them
    protected = re.sub(r"(`[^`]*`|\$[^$]*\$)", lambda m: m.group(1).replace(" ", "\x00"), " ".join(par.split("\n")))
    lines = textwrap.wrap(protected, width=120, break_long_words=False, break_on_hyphens=False)
    return "\n".join(line.replace("\x00", " ") for line in lines)


def main():
    path = Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
    text = path.read_bytes().decode("utf-8").replace("\r\n", "\n")
    start = text.index("\n### 30.6 FRA page: the measurement history\n")
    end = text.index("\n## 31. ", start)
    section = text[start:end]
    pars = section.split("\n\n")
    changed = 0
    for i, par in enumerate(pars):
        if par.startswith("###") or par.startswith("|") or not any(len(line) > 120 for line in par.split("\n")):
            continue
        pars[i] = wrap(par)
        changed += 1
    text = text[:start] + "\n\n".join(pars) + text[end:]
    path.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    print("rewrapped", changed, "paragraphs")


if __name__ == "__main__":
    main()
