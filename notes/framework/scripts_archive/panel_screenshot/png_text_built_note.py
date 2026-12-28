"""Writes the PNG text of a plot's picture as built (framework_plan.md, Section 170.9): the user's choices, what was
built, the references in the code, the checks and the finding that Copy picture loses the text in headless Edge; the
PNG's text in interfaces.md, Section 9.15, and ScmHeader.input in Section 8.3; the new Node check and the capture
check's new parts in frontend/README.md; and this script's row in the scripts index.
Argument: the repository's root. Each anchor must occur once; a file holding a NUL byte (a stale read) is refused.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def edit(path, pairs):
    raw = (root / path).read_bytes()
    if b"\0" in raw:
        raise SystemExit(f"{path}: a NUL byte (a stale read); read again later")
    text = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if text.count(old) != 1:
            raise SystemExit(f"{path}: the anchor occurs {text.count(old)} times: {old[:70]!r}")
        text = text.replace(old, new)
    (root / path).write_bytes(text.encode("utf-8"))


PLAN_ADD = """
**The user's choices and what was built.** The user chose Title, Creation Time, Description and Source, with a tIME,
and asked that Copy picture carry the same bytes, whether the text survives there to be checked in each browser later.
`capture.js` writes them as follows. Title is the page's name and the panel's title, "Scope and spectrum · Scope".
Creation Time is the picture's moment in RFC 3339 with the local offset, "2026-12-28T01:02:48-05:00", the moment the
bar and the file's name show. Description holds the bar's other lines (the heading's values, Settings, Shown, Cursor),
one a line, separated by a line feed. Source is the input device and its rate, "Line In (USB) (input, 96000 Hz)",
from the last state the header received (`ScmHeader.input`, new in `header.js`); it is left out while the page has no
state. Each is an uncompressed iTXt chunk in UTF-8 with an empty language tag and translated keyword, and a tIME of the
same moment in UTC follows them; all are inserted right after IHDR, and the browser's own chunks follow unchanged. A
tIME that the browser wrote would be kept and none added, and bytes that are not a PNG beginning with IHDR are saved as
they are. Save picture, Save to the data folder and Copy picture all use these bytes. Software was not chosen, so the
gateway sends no version.

**The references in the code.** Each step cites its source at the code: the PNG specification's third edition (W3C
Recommendation of 24 June 2025), Sections 5.2, 5.3, 5.5, 5.6, 11.3.3.1, 11.3.3.4, 11.3.5.1 and 12.9, and RFC 3339,
Section 5.6. The CRC is a line-by-line port of the specification's Annex D, "Sample CRC implementation" (its
`make_crc_table`, `update_crc` and `crc`), with its definition from Section 5.5. It is the CRC-32/ISO-HDLC of G. Cook's
"Catalogue of parametrised CRC algorithms with 17 bits or more" (polynomial 0x04c11db7, register and final XOR
0xffffffff, bits reflected, check value 0xcbf43926 for the ASCII "123456789"). One departure is named there: Section
12.9 asks encoders to discourage lines longer than 79 code points, and the Description keeps the bar's lines whole.

**Its checks.** `frontend/checks/capture_png_text_check.js` runs `capture.js` in Node (27 checks). It tests the CRC
against the catalogue's check value and against Node's `zlib.crc32` on 120 seeded random buffers of 0 to 65 537 bytes,
and the table's constant 0xedb88320 as the catalogue's polynomial with its 32 bits reversed. On a PNG built in the check
it tests the chunks' order, every CRC, the iTXt layout, the control characters turned into spaces, an empty text left
out and tIME's seven bytes; then a PNG with a tIME of its own (no second one), bytes that are not a PNG (returned as
they are), and the Creation Time in five time zones, among them the half-hour and quarter-hour offsets of Kolkata,
St. John's and Kathmandu, each read back by `Date.parse`. `capture_check.py` reads the text from the browser's own PNGs
in a headless Edge: the chunks' order and every CRC by Python's `zlib.crc32`, the texts as the check parses them and as
Pillow reads them, Creation Time against the bar's time, tIME against Creation Time in UTC, the Source with a state
given to the header on a socket of the check's own (a device named with "ü", "·" and Chinese characters), and the
downloaded file's text against the time in its name. All passed, as did the other 35 Node checks.

**Copy picture loses the text in headless Edge.** Read back through the browser's clipboard (`navigator.clipboard.read`
in headless Edge 159), the PNG that Copy picture wrote held no text chunks and no tIME. It was 23 336 bytes against the
saved file's 23 649, a difference of 313 bytes, which is exactly the size of the three text chunks and the tIME of that
picture. What another program receives when it pastes was not checked, nor were Firefox and Safari. The check reports
this as a note, not a failure, since it is the browser's behaviour; Save picture and Save to the data folder keep the
text.
"""

edit("notes/framework/framework_plan.md", [(
    "  decode and encode it again; whether the chunks survive there is to be checked in each browser.\n",
    "  decode and encode it again; whether the chunks survive there is to be checked in each browser.\n" + PLAN_ADD)])

# the paragraph's lines as written, so that no code span or quotation is broken across lines
PNG_TEXT = "\n".join([
    '**The PNG\'s text.** The page writes text into the browser\'s PNG before any of the menu\'s items uses it',
    '(framework_plan.md, Section 170.9): right after IHDR, one uncompressed iTXt chunk (UTF-8, empty language tag and',
    'translated keyword) for each of the PNG standard\'s keywords: Title (the page\'s name and the panel\'s title, joined',
    'by " · "), Creation Time (the picture\'s moment in RFC 3339 with the local offset, as `2026-12-28T01:02:48-05:00`),',
    'Description (the bar\'s other lines, separated by a line feed) and Source (the input device and its rate, as',
    '`DEVICE (input, 96000 Hz)`, left out while the page has no state), then a tIME of the same moment in UTC; the',
    'browser\'s own chunks follow unchanged. Save picture and Save to the data folder keep it. Copy picture writes the',
    'same bytes, but the clipboard may drop the text: in headless Edge the PNG read back from it had none.',
]) + "\n"

edit("notes/framework/interfaces.md", [
    ("Escape, a click elsewhere or leaving the window closes it. On a touch screen a long press gives the same event.\n",
     "Escape, a click elsewhere or leaving the window closes it. On a touch screen a long press gives the same event.\n"
     "\n" + PNG_TEXT),
    ("bar's two lines; a plot without it, or one that throws, gives no such lines. `globalThis.ScmCapture.take(canvas, "
     "x, y)` gives the picture a right-click at `(x, y)` in the\ncanvas's CSS pixels would take, with its PNG as a data "
     "URL, its bar's lines and its file's name.\n",
     "bar's two lines; a plot without it, or one that throws, gives no such lines. `globalThis.ScmCapture.take(canvas, "
     "x, y)` gives the picture a right-click at `(x, y)` in the\ncanvas's CSS pixels would take, with its PNG (its text "
     "included) as a data URL, its bar's lines and its file's name;\n`ScmCapture.withText(png, fields, when)` is the "
     "PNG's text writer, for the checks. The Source comes from\n`ScmHeader.input` (Section 8.3).\n"),
    ("   checks. The page scripts call it as `globalThis.ScmHeader?.…`, since they load before header.js. Every page "
     "with\n",
     "   checks. `ScmHeader.input` is the input stream of the last state message received (its `device`, `rate`, "
     "`channels`,\n   `format`), null without a connection or an input; a plot's picture takes its Source from it "
     "(Section 9.15). The\n   page scripts call it as `globalThis.ScmHeader?.…`, since they load before header.js. "
     "Every page with\n"),
])

edit("frontend/README.md", [
    ("the bar after a right-click in the plot area and not after one in a margin, also on the FRA page, the menu must "
     "save,\nsend to the upload and close, Shift with the right-click must leave it shut, and the lock-in page's own "
     "plots must give\npictures too. Pictures and screenshots go to `--out DIR`.\n",
     "the bar after a right-click in the plot area and not after one in a margin, also on the FRA page, the menu must "
     "save,\nsend to the upload and close, Shift with the right-click must leave it shut, and the lock-in page's own "
     "plots must give\npictures too. The text in each picture's PNG (framework plan, Section 170.9) must follow IHDR "
     "with every CRC as zlib\ncomputes it, its Title, Creation Time, Description and, with a state given to the "
     "header, Source as the bar and the\nstate give them, read by the check and by Pillow, and its tIME the same "
     "moment in UTC, in the downloaded file too;\nwhether the clipboard's PNG keeps the text is printed as a note. "
     "Pictures and screenshots go to `--out DIR`.\n\n"
     "```powershell\nnode frontend\\checks\\capture_png_text_check.js\n```\n\n"
     "runs `web/capture.js` in Node and checks the PNG's text writer (framework plan, Section 170.9): the CRC against "
     "the\ncheck value of CRC-32/ISO-HDLC and against Node's `zlib.crc32`, the chunks written into a PNG (order, CRCs, "
     "the iTXt\nlayout, control characters, tIME's bytes), a PNG with its own tIME, bytes that are not a PNG, and the "
     "Creation Time\nin RFC 3339 in five time zones.\n"),
])

edit("notes/framework/scripts_archive/README.md", [(
    "the standard's keywords and the cases, and this row. Argument: the repository's root. | Historical |\n",
    "the standard's keywords and the cases, and this row. Argument: the repository's root. | Historical |\n"
    "| `panel_screenshot/png_text_built_note.py` | Section 170.9 as built: the user's choices, the references in the "
    "code, the checks and the clipboard's loss of the text in headless Edge; interfaces.md Sections 9.15 and 8.3; "
    "frontend/README.md; this row. Argument: the repository's root. | Historical |\n"
    "| `panel_screenshot/png_spec_sections.py` | Prints chosen sections of the PNG third edition's HTML (as saved "
    "from w3.org) by their ids, the source read for Section 170.9's code. Arguments: the HTML file, then the "
    "section ids. | Tool |\n"
    "| `panel_screenshot/png_text_check_doc.py` | Calls capture_check.py's new PNG-text test from its run and "
    "describes it in its docstring (Section 170.9). Run in frontend/checks. | Historical |\n")])
print("written")
