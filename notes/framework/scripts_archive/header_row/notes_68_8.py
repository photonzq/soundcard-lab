"""Writes the user's R1 with 8ch of framework_plan.md Section 68.7 as built: Section 68.8 (the messages' room, why it is
set by header.js within the row's room, the empty computed `font` found on the way, and the checks); interfaces.md
Section 8.3's sentence on a short row; and the scripts index's rows. Argument: the repository's root. Each anchor must
occur once; a file holding a NUL byte (a stale read) is refused.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def read(path):
    raw = (root / path).read_bytes()
    if b"\0" in raw:
        raise SystemExit(f"{path}: a NUL byte (a stale read); read again later")
    return raw.decode("utf-8").replace("\r\n", "\n")


def edit(path, pairs):
    text = read(path)
    for old, new in pairs:
        if text.count(old) != 1:
            raise SystemExit(f"{path}: the anchor occurs {text.count(old)} times: {old[:70]!r}")
        text = text.replace(old, new)
    (root / path).write_bytes(text.encode("utf-8"))


PLAN = """### 68.8 The messages keep 8 characters' room, as far as the row has it

The user chose R1 with 8 characters (Section 68.7). While any message shows (a child of `.header-msgs` laid out and
not empty), `header.js` gives the messages a minimum width, `--hdr-msgs-min`: 8 times the width of "0" in their font,
which is CSS's `ch` (CSS Values and Units Module Level 4, W3C Working Draft of 12 March 2024, Section 6.1.1: "the used
advance measure of the '0' (ZERO, U+0030) glyph in the font used to render it"), measured with a canvas's
`measureText`. Both minimums, the messages' and the summary's, stay within the room the row's right end leaves beside
its fixed parts and gaps, the messages' first: the summary's minimum is its text's width or what is left after the
messages', whichever is less.

**Why not a class in style.css.** The first build gave the messages `min-width: 8ch` through a class. At 1024 px the
status line then kept 60 px, as wanted; but at 800 px, where the row's fixed parts alone do not fit, the 60 px added to
the row's overlap of the links: 212.7 px with every message, against 152.3 px before. Setting the minimum in
`header.js`, capped at the row's room, keeps the 60 px at 1024 px and leaves 800 px as it was before Section 68.7.

**The font.** The first measure read the font from the computed shorthand `font`, which headless Edge 159 gave as an
empty string, so the canvas measured nothing and the messages kept no room. The font is now built from its parts
(`font-style`, `font-weight`, `font-size` and `font-family`).

**Its checks.** `header_row_render_check.py` passed on all 13 pages at 1600, 1440 and 1280 px (430 checks), the room
the status line has unchanged from Section 68.7 (232, 232 and 97 px on the main page), since the row holds the
summary's text and 8 characters besides at those widths. `make_header_narrow.py` on the main page: at 1024 px a status
message alone has 60 px next to the cut summary (before Section 68.7, 26 px; with H2 alone, 1 px); at 800 px the same
four failures as before Section 68.7, the overlap 152.3 px. `header_check.js` checks the messages' rule with its new
minimum, `min-width: var(--hdr-msgs-min, 0px)`, a deliberate change of its reference. All the Node checks passed.

"""

edit("notes/framework/framework_plan.md", [(
    "\n## 69. Packets lost or inserted below ALSA", "\n" + PLAN.rstrip("\n") + "\n\n## 69. Packets lost or inserted below ALSA")])

edit("notes/framework/interfaces.md", [(
    "then the messages give theirs (framework_plan.md, Sections 68.6 and 68.7): with the side panel and a status message\n",
    "then the messages give theirs, keeping 8 characters' room while one shows as far as the row has it\n"
    "(`--hdr-msgs-min`; framework_plan.md, Sections 68.6 to 68.8): with the side panel and a status message\n")])

ROWS = [
    "| `header_row/header_r1_cap.py` | Section 68.8: header.js's summary block rewritten for the messages' room of 8 "
    "characters within the row's room (the font from its parts), and style.css's messages' rule with "
    "--hdr-msgs-min; run again it rewrites the block alone. Argument: the repository's root. | Historical |",
    "| `header_row/narrow_debug_patch.py` | Section 68.8: the probe added to header_narrow.py that found the computed "
    "`font` empty in headless Edge. Argument: the header_narrow.py to patch. | Historical |",
    "| `header_row/notes_68_8.py` | Section 68.8, the messages' room as built; interfaces.md Section 8.3's sentence; "
    "these rows. Argument: the repository's root. | Historical |",
]
idx = "notes/framework/scripts_archive/README.md"
lines = read(idx).split("\n")
last = max(i for i, l in enumerate(lines) if l.startswith("| `header_row/"))
for k, row in enumerate(ROWS):
    lines.insert(last + 1 + k, row)
(root / idx).write_bytes("\n".join(lines).encode("utf-8"))
print("written")
