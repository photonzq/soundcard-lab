"""Writes the 3D waterfall's background subtraction as built: framework_plan.md Section 172.8 (the user's choices S1,
R2 and WB2 of Section 172.7, what was built, why the rows are subtracted on their codes, with the residues
residue_float32.js measured, and the checks); interfaces.md Section 35.2 (the context's bg and bgBottom, the rows
subtracted) and Section 9.16 (what follows the subtraction); the frontend README's paragraphs of
waterfall_page_check.js and bg_subtract_check.py; and the scripts index's rows after the bg_subtract rows.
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


PLAN = """
### 172.8 The 3D waterfall's subtraction as built, on the rows' codes

The user chose S1, R2 and WB2 of Section 172.7: the window follows the main page's spectrogram switch, the slices
already in its stack stay as they came when the subtraction starts or stops, and its Bottom takes the main page's level
at the background's 5th percentile while it subtracts.

**The main page** (`app.js`). `wfBg` says whether the rows handed to the window are to be less the background: while
the spectrogram's subtraction is on and its background belongs to the rows' FFT length, bin width, channel and window
(the spectrogram's own test, `bgSgKey`), it gives the text that names the background, as the spectrogram's picture
names it, and "" otherwise. `forwardWaterfall` (each frame of rows as it comes) and `postWaterfallSlices` (the slices
the window asks for from the kept rows) then hand over the rows' 16-bit codes less the background, turned into dB:
the live rows by `BgSub.subtractCodes`, rows sent as floats being coded first as `sgAddRows` codes them (`sgCode`), and
the kept rows through `sgRowCodes`, which the 2D drawing calls. Each message carries `bg`, and the context `bgBottom`,
the value of the main page's Bottom entry at the background's 5th percentile (Section 172.6), `null` while nothing is
subtracted.

**Why on the codes.** The design of Section 172.7 subtracted on the rows' dB levels (`BgSub.subtractLevels`). Those
levels reach the window as 32-bit floats, while the background holds each bin's power in 64-bit floats from the codes
it was measured from. Where a bin equals the background the two then differ by the floats' rounding, and the
subtraction leaves a residue instead of the floor. `residue_float32.js` (scripts archive, `bg_subtract/`) measured it:
for coded rows, 7 682 of the 16 001 codes from −160 to 0 dB leave a positive residue, at most 57.7 dB below the
background; for rows sent as floats, about half of 200 000 random levels leave one, at most 29.4 dB below it and
33.7 dB on average. Subtracted on the codes, as the 2D spectrogram is, a bin equal to the background gives the code
−32768 (−327.68 dB, a kept row's floor), and the 3D stack holds what the 2D plot shows, code for code. The floor is
therefore −327.68 dB, not the −300 dBFS that Section 172.7 named.

**The window** (`waterfall.js`, `waterfall.html`). Each slice keeps whether it came subtracted (`sub`). `bgText` gives
the last background's text where every slice held came so, and adds "in k of n slices" where the stack holds both
(the user's R2), "" where none did. A mark "background subtracted" in the plot's heading shows while any slice held
came so, its whole text as its title, its room kept while hidden; the line under Clear ends with the text, and a
picture of the plot gives it on its Shown line (`captureInfo`); the mark itself is left out of the picture's heading
line (`data-capture="off"`), which would repeat it. While `bgBottom` is a number, Bottom takes an entry of its own at
it, marked `data-transient` so that `header.js` keeps the entry chosen before across reloads, and chosen whenever the
value changes; once it is `null` the entry goes, and the one chosen before comes back if the background's was still
chosen (a typed value among them, put back in the list). The plot's information bubble says so.

**Its checks.** `waterfall_page_check.js` gained 12 checks: two rows that came subtracted marked and the older slices
not, the text with "in 2 of 4 slices", the mark and its title, the line under Clear, the picture's Shown line, Bottom's
transient entry at −127; the stack filled with 20 subtracted slices giving the text alone; the subtraction stopped,
the new slice raw, "in 19 of 20 slices" and Bottom's earlier entry back; and once every subtracted slice has left, no
text and the mark hidden. `bg_subtract_check.py` gained 9 in a headless Edge, against a stand-in window: raw rows while
the switch is off; with it pressed, the tone 10 dB above the background at −61.920 dBFS against −61.921 by Eq. (568), a
bin equal to the background at −327.68 dB, every bin the code the 2D spectrogram draws for the same row (largest
difference 0), the background named and Bottom's entry −124 sent; the slices asked for subtracted the same way; and raw
rows again once the switch is released. Both passed, as did the other Node checks, `waterfall_render_check.py` and
`wf_gl_render_check.py`. `header_row_render_check.py` fails on every page at a width of 1280 ("with a status message the
summary's text is not cut"), and fails the same way on the frontend as committed at 7aa2edbf, before this work and the
picture's text of Section 170.9; it is not caused by them. Not tried with an engine and a sound card.
"""

edit("notes/framework/framework_plan.md", [(
    "  subtraction stops. WB2 is proposed, for the same reason as B2: the levels the subtraction uncovers are shown.\n",
    "  subtraction stops. WB2 is proposed, for the same reason as B2: the levels the subtraction uncovers are shown.\n"
    + PLAN)])

edit("notes/framework/interfaces.md", [
    ("| The context | `rate` (the input's rate, Hz); `off` and `shift` (the offset from dBFS to the unit shown and the "
     "shift of the level scale's ends, as the spectrogram's, `sgScale`, Section 22.6); `unit`; `fLo` and `fHi` (the "
     "Display panel's lowest and highest frequency, 0 for the defaults; Section 8; the window chooses its axis's kind); "
     "`fftWindow` (the spectrogram's window as its list names it); `held` (the main page's display held); `laxis` (the "
     "spectrogram's Level axis, `db` or `lin`, which the window takes when it opens) |",
     "| The context | `rate` (the input's rate, Hz); `off` and `shift` (the offset from dBFS to the unit shown and the "
     "shift of the level scale's ends, as the spectrogram's, `sgScale`, Section 22.6); `unit`; `fLo` and `fHi` (the "
     "Display panel's lowest and highest frequency, 0 for the defaults; Section 8; the window chooses its axis's kind); "
     "`fftWindow` (the spectrogram's window as its list names it); `held` (the main page's display held); `laxis` (the "
     "spectrogram's Level axis, `db` or `lin`, which the window takes when it opens); `bg` (the text naming the "
     "background subtracted from the rows, as the spectrogram's picture names it, \"\" for raw rows; Section 9.16); "
     "`bgBottom` (while it is subtracted, the value of the main page's Bottom entry at the background's 5th "
     "percentile, in the window's list units, which are the spectrogram's; `null` otherwise) |"),
    ("slices that come and reduces or draws them at its first draw after it shows again.\n",
     "slices that come and reduces or draws them at its first draw after it shows again.\n"
     "\n"
     "While the main page's spectrogram subtracts its background and the background belongs to the rows (Section 9.16;\n"
     "framework_plan.md, Sections 172.7 and 172.8), every `scm-wf-rows`, live or an answer, carries the rows less it: the\n"
     "rows' 0.01 dB codes less the background as the spectrogram draws them (`BgSub.subtractCodes`), turned into dB, the\n"
     "code −32768 (−327.68 dB) where nothing positive is left, with `bg` naming it. The window keeps with each slice\n"
     "whether it came so, keeps the slices already held as they came when the subtraction starts or stops, shows a mark\n"
     "\"background subtracted\" in its heading while any slice held came so, ends the line under Clear and a picture's\n"
     "Shown line with `bg`'s text (and \"in k of n slices\" where the stack holds both), and while `bgBottom` is a number\n"
     "chooses a Bottom entry of its own at it, not kept across reloads.\n"),
])
edit("notes/framework/interfaces.md", [(
    "  22:14:03)\"). Save CSV, the Measurements panel, the 3D waterfall window and the zoom window keep the raw levels.\n",
    "  22:14:03)\"). The rows handed to the 3D waterfall window are subtracted too (Section 35.2). Save CSV, the\n"
    "  Measurements panel and the zoom window keep the raw levels.\n")])

edit("frontend/README.md", [
    ("fill, and every slice drawn again after a change, after N slices and when the slices stop. No browser is used.\n",
     "fill, and every slice drawn again after a change, after N slices and when the slices stop; and the background "
     "subtracted\non the main page (framework plan, Section 172.8): each slice's mark, the text with the slices it holds, "
     "the heading's\nmark, the line under Clear, the picture's line and Bottom's entry. No browser is used.\n"),
    ("spectrum, each with a background measured from stand-in rows or frames, the switch, the levels drawn, Bottom's entry,\n"
     "the dialog and the picture's line.\n",
     "spectrum, each with a background measured from stand-in rows or frames, the switch, the levels drawn, Bottom's entry,\n"
     "the dialog and the picture's line; and the rows handed to a stand-in 3D waterfall window, subtracted code for code as\n"
     "the 2D spectrogram draws them while the switch is pressed, raw otherwise.\n"),
])

ROWS = [
    "| `bg_subtract/notes_172_8.py` | Section 172.8, the 3D waterfall's subtraction as built; interfaces.md Sections 35.2 "
    "and 9.16; the frontend README's paragraphs of the two checks; these rows. Argument: the repository's root. | "
    "Historical |",
    "| `bg_subtract/residue_float32.js` | Section 172.8: the residue a bin equal to the background leaves when rows of "
    "32-bit float dB levels are subtracted against the background's 64-bit powers, for coded rows (every code from "
    "-160 to 0 dB) and rows sent as floats (200 000 random levels). Run with node, no argument. | Historical |",
    "| `bg_subtract/waterfall_html_172_7.py` | The waterfall window's heading mark \"background subtracted\" and its "
    "information bubble's item (Section 172.8). Argument: the repository's root. | Historical |",
    "| `bg_subtract/edits_172_8.py` | The three small edits made by hand-run scripts for Section 172.8: app.js using "
    "sgCode and wfBg throughout, waterfall_page_check.js filling the stack to N slices, bg_subtract_check.py calling "
    "its waterfall test; kept as they ran. | Historical |",
]
idx = "notes/framework/scripts_archive/README.md"
lines = read(idx).split("\n")
last = max(i for i, l in enumerate(lines) if l.startswith("| `bg_subtract/"))
for k, row in enumerate(ROWS):
    assert row.split(" | ")[0] not in "\n".join(lines)
    lines.insert(last + 1 + k, row)
(root / idx).write_bytes("\n".join(lines).encode("utf-8"))
print("written")
