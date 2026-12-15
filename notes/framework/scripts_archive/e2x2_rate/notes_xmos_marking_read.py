"""Updates plan Section 75.10 with the first two marking lines read on the photographed UMC404HD board (8U6C5 and
SK1748SU1): the Behringer row of the chip table and the paragraph on the photograph, and adds the archive row of this
script. The anchors hold no equation, table or figure numbers, so the script applies before or after a renumbering.

    python notes_xmos_marking_read.py REPO_ROOT

Each anchor must occur exactly once; the script stops without writing anything otherwise. The plan and the archive
index keep their own line endings (CRLF in a Windows checkout with autocrlf, LF otherwise)."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

EDITS = [
    ("| Most likely XMOS XS1-U8A-64-FB96-C5, from a photograph of a board (below) |",
     "| XMOS XS1-U8A-64-FB96-C5, by the marking 8U6C5 on a photographed board (below) |"),
    ("""controller had burned asked how to replace it [U23]. The photograph of the board (post 3) shows the chip at IC6 with
the XMOS logo; of its marking, the second and third lines read, as far as the photograph allows, SK1748SU1 and
PGGF13.00, as on the part the owner found for sale (post 1), whose first line, 8U6C5, is not legible on the board.
""",
     """controller had burned asked how to replace it [U23]. The photograph of the board (post 3) shows the chip at IC6 with
the XMOS logo and, under it, the lines 8U6C5 and SK1748SU1 and a third that reads, as far as the photograph allows,
PGGF13.00, the marking of the part the owner found for sale (post 1).
"""),
]

ROW = ("| `e2x2_rate/notes_xmos_marking_read.py` | Updates plan Section 75.10 with the first two marking lines read on "
       "the photographed UMC404HD board, 8U6C5 and SK1748SU1 (the Behringer row of the chip table and the paragraph on "
       "the photograph), and adds this row. Argument: the repository's root. | Historical |\n")


def eol(path):
    """The file's own line ending, kept on writing."""
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    p_eol, a_eol = eol(plan), eol(archive)
    for old, new in EDITS:
        if p.count(old) != 1:
            sys.exit(f"anchor found {p.count(old)} times: {old[:70]}")
    row_anchor = "| `e2x2_rate/notes_reports_hosts_xmos.py` |"
    if a.count(row_anchor) != 1:
        sys.exit("archive anchor not found once")
    if "notes_xmos_marking_read.py" in a:
        sys.exit("archive row already there")
    for old, new in EDITS:
        p = p.replace(old, new)
    j = a.index("\n", a.index(row_anchor)) + 1
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a[:j] + ROW + a[j:], encoding="utf-8", newline=a_eol)
    print("Section 75.10 updated with the marking read on the board; archive row added")


if __name__ == "__main__":
    main()
