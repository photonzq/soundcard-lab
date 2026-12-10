"""The Generator page's input lines shorter, as the user asked: each line starts 4 px right of its microphone symbol
(which ends about 24 to 26 px from the diagram's left edge) and runs 12 px into its row's block, so the blocks, filter
boxes and output buses move 22 px left (frontend/web/generator.js, the page check's expected left edge, and this script's row in the archive index).
Apply after io_symbols_top_sum.py and io_symbols_checks.py. Each old text must occur once; files keep their line
ends; a part already applied is skipped.
Run from the repository root:  python input_lines_shorter.py
"""
from pathlib import Path

CRLF, LF = "\r\n", "\n"

JS = [
    ("           sumW: 250, rowGap: 12, right: 12, inLine: 34, inLeft: 64};",
     "           sumW: 250, rowGap: 12, right: 12, inLine: 30, inLeft: 42};"),
]

PAGE = [
    ("      parseFloat(rowBlocks()[0].style.left), 64, 0);",
     "      parseFloat(rowBlocks()[0].style.left), 42, 0);"),
    ("check(\"with one input the blocks keep the same left edge (px)\", parseFloat(rowBlocks()[0].style.left), 64, 0);",
     "check(\"with one input the blocks keep the same left edge (px)\", parseFloat(rowBlocks()[0].style.left), 42, 0);"),
]


INDEX = [
    ("| `frontend_edits/layout_polish.py` |",
     "| `frontend_edits/input_lines_shorter.py` | The Generator page's input lines shortened to 12 px, from 4 px right of their microphone symbols, so the blocks, filter boxes and buses move 22 px left; the page check's expected left edge with them. Apply after `io_symbols_top_sum.py`; run from the repository root. | Historical |\n"
     "| `frontend_edits/layout_polish.py` |"),
]


def apply(path, reps):
    raw = open(path, encoding="utf-8", newline="").read()
    crlf = CRLF in raw
    t = raw.replace(CRLF, LF)
    for old, new in reps:
        if old not in t and new in t:
            continue
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{path}: found {n} times: {old[:80]!r}")
        t = t.replace(old, new)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(t.replace(LF, CRLF) if crlf else t)
    print("done:", path)


def main():
    apply(Path("frontend/web/generator.js"), JS)
    apply(Path("frontend/checks/generator_page_check.js"), PAGE)
    apply(Path("notes/framework/scripts_archive/README.md"), INDEX)


if __name__ == "__main__":
    main()
