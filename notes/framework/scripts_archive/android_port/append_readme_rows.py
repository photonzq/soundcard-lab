"""Appends the block of plan Section 159's scripts (android_port/) to the end of this archive's README.md, in the
README's own line endings, unless the block's heading is there already. Run from the archive's folder
(notes/framework/scripts_archive). No arguments.
"""
from pathlib import Path

HEADING = "## Android: what of the program carries over (`android_port/`, plan Section 159)"
ROWS = [
    "| Script | Purpose | Output |",
    "|---|---|---|",
    "| `android_port/section159.md` | The text of plan Section 159 as inserted. | Plan |",
    "| `android_port/references159.md` | The references [AD1] to [AD30] of Section 159, as inserted into the plan's "
    "References list between the families AC and C. | Plan |",
    "| `android_port/insert_section159.py` | Appends Section 159 to the plan and inserts its references between the "
    "families AC and C, refusing if Section 159, Tables 379-380, Figure 471 or an [AD] entry exists already, or if the "
    "highest section is not 157 or 158; leaves every other byte of the plan as it was. | Historical |",
    "| `android_port/check_section159.py` | Before the insertion: no reference left open, every [AD] reference cited "
    "and listed, the rows of Tables 379 and 380 with their header's cell count, and the numbered items exactly "
    "Tables 379-380 and Figure 471. | Historical |",
    "| `android_port/fig_android_layout.py` | Figure 471: the program on Android, what builds as it is, what is new, "
    "and the two ways to the USB interface, a block diagram with `flow_style.py` whose layout check passes; the PNG to "
    "`notes/framework/figures`, the PDF to the ignored `research_records/android_port/local/`. | Historical |",
    "| `android_port/preview.py` | A downscaled copy of a figure's PNG for viewing (`flow_style.preview`). | Reusable |",
    "| `android_port/append_gitignore.py` | Adds the folder of the figure's PDF, `research_records/android_port/local/`, "
    "to the repository's `.gitignore`. | Historical |",
    "| `android_port/move_record_item.py` | Moved item 18 of `research_records/android_port/android_facts.md`, the "
    "sourced findings behind Section 159, after item 17. | Historical |",
    "| `android_port/append_readme_rows.py` | These rows. | Historical |",
    "| `asio_plan/commit_own_inserts.py`, extended | Also commits a tracked file that nobody else edits whole "
    "(`whole:<path>`), a binary file such as a PNG byte for byte, and a shared file with several own inserts, their "
    "sizes listed in the file's order; it made Section 159's commit. | Reusable |",
]

p = Path("README.md")
data = p.read_bytes()
nl = b"\r\n" if b"\r\n" in data else b"\n"
if HEADING.encode("utf-8") in data:
    print("already there")
else:
    block = nl.join(s.encode("utf-8") for s in ["", HEADING, ""] + ROWS) + nl
    if not data.endswith(nl):
        data += nl
    p.write_bytes(data + block)
    print(f"appended {len(ROWS) + 3} lines")
