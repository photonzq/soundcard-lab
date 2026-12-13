"""Adds finding LCK-36 (the strip chart's heading past its panel, fixed in d530cd88) to ui_audit.md after LCK-35, and this
folder's rows to the archive's README. Each anchor must occur exactly once; the files' line endings are kept. Argument:
the repository root.

    python notes_lockin_bar.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()

AUDIT_OLD = """- **LCK-35 (header).** A long status or the clipping badges wrap the header at 1280 px, moving the page down.
  **Fixed** in 8ee957d.
"""
AUDIT_NEW = AUDIT_OLD + """- **LCK-36.** The strip chart's heading ran past its panel's right edge in a window narrower than about 1500 px, into
  the X-Y plot (23 px at 1440 px, 78 px at 1366 px, 278 px at 1100 px), and its information icon was squeezed to 2 px.
  **Fixed** in d530cd88. Gaps of 4 px, Start saving as wide as its longer label (6.4em, from 8em), the time span field
  4em (from 5em): one line from a window of about 1430 px. Narrower, the scale controls and Clear take a second line
  together at the right. An information icon in any plot heading keeps its width. Measured with the page served
  statically (`scripts_archive/lockin_bar/lockin_bar_measure.py`): nothing past the panel at 1920 to 1100 px.
"""

ROWS = """

## The Lock-in strip chart's heading (`lockin_bar/`)

| Script | What it did | Status |
|---|---|---|
| `lockin_bar/lockin_bar_measure.py` | The Lock-in page served statically (no gateway) in a headless browser at several window widths: how far the strip chart heading's items reach past its right edge, its height, each item's width and the saving button's width with either label; screenshots. `BAR_WIDTHS` picks the widths and `BAR_CSS` injects rules to try. Arguments: the pages' folder, `frontend/checks` and an output folder. | `ui_audit.md`, LCK-36 |
| `lockin_bar/edit_lockin_bar.py` | The heading tightened (`lockin.css`, `lockin.html`) and the information icons of plot headings kept at their width (`style.css`). Argument: the repository root. | Historical |
| `lockin_bar/notes_lockin_bar.py` | Added LCK-36 to `ui_audit.md` and these rows. Argument: the repository root. | Historical |
"""


def edit(rel, old, new):
    path = ROOT / rel
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    if old is None:
        t = t.rstrip("\n") + new
    else:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: anchor found {n} times")
        t = t.replace(old, new)
    path.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(f"{rel}: edited")


def main():
    edit("notes/framework/ui_audit.md", AUDIT_OLD, AUDIT_NEW)
    edit("notes/framework/scripts_archive/README.md", None, ROWS)


if __name__ == "__main__":
    main()
