"""Plan Section 86: each figure of Section 86.5 cited in its way's verdict cell (the range "Figures 218 to 224" did not
cite the figures between its ends), and a sentence that names Table 199 before its caption. Edits framework_plan.md and
section86.md alike; each replacement must occur exactly once in each file. Keeps CRLF in the plan.

Run:  python fix_citations_s86.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

EDITS = [
    ("kept in two places (Table 198); Figures 218 to 224 draw them in that order.",
     "kept in two places (Table 198); each verdict names the figure that draws the way."),
    ("as for a click; the replies are gathered per tool into a report for the page that asked | A converter per tool, most of them a copy of the stored record with the status left out (the lock-in's, Section 86.2), the Generator's the most work | Good |",
     "as for a click; the replies are gathered per tool into a report for the page that asked | A converter per tool, most of them a copy of the stored record with the status left out (the lock-in's, Section 86.2), the Generator's the most work | Good (Figure 218) |"),
    ("and two open pages of one tool would both send | Limited |",
     "and two open pages of one tool would both send | Limited (Figure 219) |"),
    ("and the Generator's rows are made only by page messages | Bad |",
     "and the Generator's rows are made only by page messages | Bad (Figure 220) |"),
    ("keeps its own storage until the preset is loaded there too | Good |",
     "keeps its own storage until the preset is loaded there too | Good (Figure 221) |"),
    ("every browser gets the same layout | Limited |",
     "every browser gets the same layout | Limited (Figure 222) |"),
    ("must be reachable from the browser's computer | Good |",
     "must be reachable from the browser's computer | Good (Figure 223) |"),
    ("the list is a panel to build | Good |",
     "the list is a panel to build | Good (Figure 224) |"),
    ("### 86.7 Choices left to the user\n\n*Table 199.",
     "### 86.7 Choices left to the user\n\nTable 199 lists the choices the inventory leaves open, each with its cases and what follows from them; none is\nmade here.\n\n*Table 199."),
]


def apply(path, crlf):
    raw = path.read_bytes().decode("utf-8")
    text = raw.replace("\r\n", "\n") if crlf else raw
    for old, new in EDITS:
        n = text.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: {n} matches for {old[:60]!r}")
        text = text.replace(old, new)
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("edited", path.name)


def main():
    root = Path(sys.argv[1])
    apply(root / "notes" / "framework" / "framework_plan.md", True)
    apply(Path(__file__).resolve().parent / "section86.md", False)


if __name__ == "__main__":
    main()
