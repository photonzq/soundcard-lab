"""Plan Section 170.9: the settings and the time written into the picture's PNG as text chunks, the user's idea (what
the PNG standard offers, what the page has at hand, the cases for the user), appended after 170.8; and this script's
row after png_metadata_note.py's in the archive index. Both files must equal HEAD's (LF line ends, no NUL byte) first.

usage: python -I png_text_design.py REPO_ROOT
"""
import subprocess
import sys
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
ANCHOR = "\n## 171. "
TEXT = """### 170.9 The settings and the time in the picture's PNG: text chunks the page writes itself, in any browser

The user proposed writing information such as the settings and the time into the picture's PNG, where the browser
allows it. No browser support is needed. `toBlob` gives the page the PNG's bytes, and the page can insert text chunks
between the image header and the end of the file before it saves them; any browser can do that much with an
`ArrayBuffer`. A chunk is its length, its four-letter type, its data and a CRC-32 of type and data (PNG specification,
third edition, W3C, Section 5.3); the CRC is a 256-entry table and one loop.

What the standard offers (W3C, PNG specification, third edition, Section 11.3.3):

- *Text chunks with predefined keywords* (Section 11.3.3.1, Table 21): Title ("Short (one line) title or caption for
  image"), Description ("possibly long"), Creation Time ("Time of original image creation"), Software ("Software used
  to create the image"), Source ("Device used to create the image"), Comment, and others. For Creation Time the date
  "SHOULD be in the RFC 3339 date-time format or in the date format defined in section 5.2.14 of RFC 1123", RFC 3339
  preferred. A keyword may also be the program's own (1 to 79 Latin-1 bytes).
- *iTXt*, text in UTF-8 (Section 11.3.3.4), which the standard recommends for all text; tEXt holds Latin-1 only, and
  the bar's text has "·", "µ" and "Ω".
- *tIME*, the time of the last modification, in UTC (Section 11.3.5.1).

What the page has at hand: the bar's lines (`compose` in `capture.js`: the page and the panel, the date and time, the
heading's values, Settings, Shown, Cursor), the file's name, and on the main page the input device
(`state.input.device`). The program's version it does not have: the gateway holds it (`SCM_VERSION`, which it already
writes into presets as their "program"; Section 86.14), and would have to send it with its state.

The cases:

- *Fields.* Title, "Scope and spectrum · Spectrum"; Creation Time, the capture's moment in RFC 3339 with the local
  offset, "2026-12-28T00:52:13-05:00", the moment the bar and the file's name already show; Description, the bar's
  other lines, one a line. Each of these the page has already. Software, "soundcardlab" with the program's version,
  once the gateway sends it. Source, the audio device with its rate. tIME, in UTC. And a copy of the settings for a
  program to read, under a keyword of the program's own as JSON, which would need each page to give its settings as
  fields rather than as the bar's sentences.
- *Where they survive.* Save picture writes the file the page made, and Save to the data folder sends the same bytes
  to the gateway's upload, so both keep the chunks. Copy picture hands the PNG to the browser's clipboard, which may
  decode and encode it again; whether the chunks survive there is to be checked in each browser.

"""
ROW = ("| `panel_screenshot/png_text_design.py` | Section 170.9: the settings and the time in the picture's PNG as text "
       "chunks, the standard's keywords and the cases, and this row. Argument: the repository's root. | Historical |")


def text_of(root, path):
    raw = (root / path).read_bytes()
    if b"\0" in raw:
        raise SystemExit(f"{path}: a NUL byte (Drive's stale copy); read again later")
    work = raw.decode("utf-8").replace("\r\n", "\n")
    head = subprocess.run(["git", "--no-optional-locks", "-C", str(root), "show", f"HEAD:{path}"],
                          capture_output=True, check=True).stdout.decode("utf-8").replace("\r\n", "\n")
    if work != head:
        raise SystemExit(f"{path} differs from HEAD's: another session's edit; nothing written")
    return head


def main():
    root = Path(sys.argv[1])
    plan, index = text_of(root, PLAN), text_of(root, INDEX)
    if plan.count(ANCHOR) != 1 or "\n### 170.9 " in plan:
        raise SystemExit("not one Section 171, or 170.9 is there already")
    plan = plan.replace(ANCHOR, "\n" + TEXT.rstrip("\n") + "\n" + ANCHOR, 1)
    lines = index.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith("| `panel_screenshot/png_metadata_note.py` |")]
    if len(at) != 1:
        raise SystemExit("not one row of png_metadata_note.py in the index")
    lines[at[0] + 1:at[0] + 1] = [ROW]
    (root / PLAN).write_bytes(plan.encode("utf-8"))
    (root / INDEX).write_bytes("\n".join(lines).encode("utf-8"))
    print("written", PLAN, INDEX)


main()
