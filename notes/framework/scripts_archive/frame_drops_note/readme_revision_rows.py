"""Adds the archive README's rows for the revision of the frame-drops note's earlier sections after Section 11, before
the row of `readme_frame_drops.py`. Refuses if that row does not occur once or the rows exist already. Keeps the
README's line endings.

    python readme_revision_rows.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parent.parent / "README.md"
ANCHOR = "| `frame_drops_note/readme_frame_drops.py` |"

ROWS = [
    ("revise_earlier_sections.py", "The note's earlier sections brought into line with Section 11 at the user's "
     "request (56 replacements): Section 1's points, Section 4.5's heading and closing sentence, the refill of "
     "Sections 6.5 and 8.4, the counts of Sections 7.1, 8.12 and 8.16 and Table 19 (175 events), the decay's reading "
     "in Sections 7.5 and 7.7, the xHCI bound of Section 8.3, Section 8.5's third point, the firmware claim of Section "
     "8.11, the conclusions of Section 8.14, Sections 10.1 to 10.4 and 10.6 with a new row of Table 24, and Section "
     "11's statements of what was revised. The archived section texts stay as inserted. `--dry-run` only checks.",
     "Historical"),
    ("readme_step7_revise.py", "Step 7 of `engine/README.md` brought into line with Section 11: the cause left open "
     "between the firmware and the USB controller's timing, the queue the flag keeps named, about one transfer queued "
     "without it.", "Historical"),
    ("stage_readme_rows.py", "Stages only these rows of the archive README when another session has uncommitted "
     "rows in it: the committed README with these rows becomes the staged blob, the working file is left as it is.",
     "Historical"),
    ("readme_revision_rows.py", "These rows.", "Historical"),
]


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if "`frame_drops_note/revise_earlier_sections.py`" in text:
        sys.exit("the rows exist already: nothing written")
    if text.count(ANCHOR) != 1:
        sys.exit(f"the anchor occurs {text.count(ANCHOR)} times: nothing written")
    new = "".join(f"| `frame_drops_note/{p}` | {what} | {status} |\n" for p, what, status in ROWS)
    README.write_bytes(text.replace(ANCHOR, new + ANCHOR).replace("\n", nl).encode("utf-8"))
    print(f"{len(ROWS)} rows written")


if __name__ == "__main__":
    main()
