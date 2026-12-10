"""The contract's description of the Generator page's diagram after input_lines.py and io_symbols_top_sum.py
(notes/framework/interfaces.md, Sections 8.1 and 25.x on the inputs' rows), and the archive index's rows for the four
scripts of that change (notes/framework/scripts_archive/README.md).
Each old text must occur once; files keep their line ends; a part already applied is skipped.
Run from the repository root:  python io_symbols_contract.py
"""
from pathlib import Path

CRLF, LF = "\r\n", "\n"
NOTES = Path("notes/framework")

CONTRACT = [
    ("- **Routing.** One bus per output channel runs down to the right of the blocks, with a check box where each block's\n"
     "  wire crosses it:",
     "- **Routing.** One bus per output channel runs up to the right of the blocks to its output's symbol at the top (a\n"
     "  speaker and the output's number), with a check box where each block's wire crosses it:"),
    ("- **Sum and output.** The buses pass through a block for the sum and the level limit, which shows the output stream's\n"
     "  `clipped_samples`, to the output device with its name and format. The wires of every block that plays, and of the\n"
     "  buses it reaches, are drawn in the accent colour.",
     "- **Sum and output.** Above the first row the buses pass through a slim block for the sum and the level limit, one\n"
     "  line that shows the output stream's `clipped_samples`, to their outputs' symbols; the output device's name and\n"
     "  format stand at the diagram's top left. The wires of every block that plays, and of the buses it reaches from\n"
     "  its row up to the output, are drawn in the accent colour."),
    ("The engine does not report its level limit yet (Section 15.4), so the sum block says only that it is set when the\n"
     "engine starts.",
     "The engine does not report its level limit yet (Section 15.4), so the sum block's tooltip says only that it is set\n"
     "when the engine starts."),
    ("Each input has a bus at the diagram's left,\n"
     "labelled In 1 or In 2 at the top like the outputs' buses, which runs down to its row and turns into the row's block;\n"
     "the blocks, filter boxes and output buses move right by the buses' width. The bus is drawn in the accent colour\n"
     "while the row plays.",
     "Each input's row is fed by a straight line from\n"
     "the diagram's left edge, which starts at the input's symbol (a microphone and the input's number) level with the\n"
     "row; the blocks, filter boxes and output buses move right by the line's length. The line is drawn in the accent\n"
     "colour while the row plays."),
]

INDEX = [
    ("| `frontend_edits/layout_polish.py` |",
     "| `frontend_edits/input_lines.py` | The Generator page's inputs fed by straight lines from the diagram's left edge, labelled at their left end, in place of buses folded down from the top. Run from the repository root. | Historical |\n"
     "| `frontend_edits/input_lines_checks.py` | The page check (`generator_page_check.js`) and the render check's selector for those straight input lines. Run from the repository root. | Historical |\n"
     "| `frontend_edits/io_symbols_top_sum.py` | The Generator diagram's top: the outputs as speaker symbols with their numbers, a slim sum-and-limit block centred over the buses above the first row, the buses running up through it, the inputs as microphone symbols, and the output device's name and format at the top left instead of a block at the bottom. Apply after `input_lines.py`; run from the repository root. | Historical |\n"
     "| `frontend_edits/io_symbols_checks.py` | The page check and the render check for that top: the symbols and their numbers, the sum block between the symbols and the first row, the device's lines left of it, the first row at 66 px. Run from the repository root. | Historical |\n"
     "| `frontend_edits/io_symbols_contract.py` | The contract's description of that diagram (interfaces Sections 8.1 and the inputs' rows) and these index rows. Run from the repository root. | Historical |\n"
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
    apply(NOTES / "interfaces.md", CONTRACT)
    apply(NOTES / "scripts_archive" / "README.md", INDEX)


if __name__ == "__main__":
    main()
