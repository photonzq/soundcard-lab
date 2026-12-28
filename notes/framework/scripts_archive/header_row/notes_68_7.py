"""Writes the user's choice H2 of framework_plan.md Section 68.6 as built: Section 68.7 (what was built, the check at
1600, 1440 and 1280 px, the narrower windows compared with the frontend before it, and the question it leaves: a room
kept for the messages); interfaces.md Section 8.3's sentence on a short row; and the scripts index's rows.
Argument: the repository's root. Each anchor must occur once; a file holding a NUL byte (a stale read) is refused.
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


PLAN = """### 68.7 The slot's empty room first, as built, and the messages' room in a narrow window

The user chose H2 of Section 68.6. In `style.css` the summary's slot (`#hdr-health`) has a flex shrink factor of 1000
against the messages' 1, so that a shortage of room is taken from the slot first, and a minimum width
`--hdr-health-min`. `header.js` (`fitSummary`) sets that minimum to the summary's text's width, measured with a range
over the text and rounded up to a whole pixel, and keeps it below the room the row's right end leaves beside its other
parts (Clear, Settings, the output indicator and Stop output) and the gaps between them. It measures again when the
text changes, whoever writes it (a `MutationObserver` on the slot), when the row's right end changes size (a
`ResizeObserver`) and once the fonts have loaded, and writes the minimum only when it changes. The slot thus gives up
its empty room, then the messages give theirs, and the text is cut only where the row cannot hold it with the
messages at nothing.

**The check.** `header_row_render_check.py` passed on all 13 pages at 1600, 1440 and 1280 px (430 checks). With a status
message alone the status line has its whole 232 px at 1600 and 1440 px (before: 208 px at 1440 px) and 97 px at
1280 px (on the X-Y and 3D waterfall windows 100 px), the summary whole; with every message the summary stays whole at
all three widths.

**Narrower windows.** The check covers 1280 px and up. `make_header_narrow.py` (scripts archive, `header_row/`) ran it
on the main page at 1024 and 800 px, on the working tree and on the frontend as committed at 696b687d, before H2. Both
fail the same four checks: at either width a status message cuts the summary, and at 800 px, with every message, the
messages lie 152.3 px over the links and the status line has no room; the row of eleven links and the right end's
parts do not fit 800 px with or without H2. One thing differs, at 1024 px: before H2 a status message alone had 26 px
next to the cut summary, an ellipsis and a letter or two; with H2 it has 1 px, since the summary, cut either way,
takes all the room, and a status message can then not be seen at all.

The case left to the user, a room kept for the messages:

- *R0, none*: as built; in a window too narrow for the summary's text the messages, the status line among them, get
  nothing and are not seen.
- *R1, a room of n characters*: `fitSummary` keeps the slot's minimum n characters (of the font's "0", 1ch) below the
  room it computes while any message shows, so that the status line keeps at least that much (its first letters and
  the ellipsis, its whole text in its title) and the summary is cut by as much more. Where the row holds the summary's
  text and n characters besides, as at 1280 px and up, nothing changes. The value of n is the user's: 4 keeps about
  what a status had at 1024 px before H2 (26 px is 4.0 of the 6.47 px of 1ch); 8 or 12 show a word or two.

"""

edit("notes/framework/framework_plan.md", [(
    "\n## 69. Packets lost or inserted below ALSA", "\n" + PLAN.rstrip("\n") + "\n\n## 69. Packets lost or inserted below ALSA")])

edit("notes/framework/interfaces.md", [(
    "they come and go. Where the row is short, the messages and the summary's slot shrink together, the slot first giving up\n"
    "the room its text leaves: with the side panel and a status message alone the status gets 232 px of its 232 at a window\n"
    "1440 px wide and 173 at 1280 px, the summary whole. With every message at once, those that do not fit are cut off "
    "at the",
    "they come and go. Where the row is short, the summary's slot first gives up the room its text leaves (its minimum\n"
    "width is its text's width, `--hdr-health-min`, which header.js measures and keeps below the room the row leaves),\n"
    "then the messages give theirs (framework_plan.md, Sections 68.6 and 68.7): with the side panel and a status message\n"
    "alone the status gets 232 px of its 232 at a window 1440 px wide and 97 at 1280 px, the summary whole. With every\n"
    "message at once, those that do not fit are cut off at the")])

ROWS = [
    "| `header_row/notes_68_7.py` | Section 68.7, the user's H2 as built, the narrower windows and the case R of a room "
    "kept for the messages; interfaces.md Section 8.3's sentence on a short row; these rows. Argument: the "
    "repository's root. | Historical |",
    "| `header_row/make_header_narrow.py` | Writes header_narrow.py, header_row_render_check.py cut down to the main "
    "page at 1024 and 800 px for the tree that HDR_CHECKS names (Section 68.7). Argument: the folder to write into. | "
    "Tool |",
]
idx = "notes/framework/scripts_archive/README.md"
lines = read(idx).split("\n")
last = max(i for i, l in enumerate(lines) if l.startswith("| `header_row/"))
for k, row in enumerate(ROWS):
    lines.insert(last + 1 + k, row)
(root / idx).write_bytes("\n".join(lines).encode("utf-8"))
print("written")
