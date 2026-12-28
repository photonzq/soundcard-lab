"""Plan Section 170.8 (the picture's PNG: compressed without loss, at the browser's fastest setting, measured by
png_compression_probe.py) inserted at the end of Section 170, before "## 171.", and the probe's and this script's rows
after this folder's last row of the archive index. Both files must equal HEAD's (LF line ends, no NUL byte) first.

usage: python -I png_compression_notes.py REPO_ROOT
"""
import subprocess
import sys
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"

SECTION = """### 170.8 The picture's PNG is compressed without loss, at the browser's fastest setting

The user asked whether the picture's PNG is compressed. It is: PNG stores its pixels deflated, as zlib does, which
loses nothing, and the browser chooses how hard it compresses. The page cannot choose, since the quality argument of
`toBlob` and `toDataURL` applies only to image types of variable quality, such as JPEG, and never to PNG (HTML
Standard, "Serialising bitmaps to a file"). `scripts_archive/panel_screenshot/png_compression_probe.py` took the main
page's scope and spectrogram at densities 1 and 2 in a headless Edge 159, with `capture_check.py`'s pages and stand-in
data, kept the PNG bytes as the browser made them (`toDataURL`, the same encoder as `toBlob`, behind Save picture,
Copy picture and Save to the data folder), and read them:

- Each picture is 8-bit RGBA (PNG colour type 6), with an alpha channel although the picture is opaque.
- The zlib stream's header gives the fastest compression class, FLEVEL 0 (RFC 1950, Section 2.2), and every row has the
  same filter, Up (PNG specification, Section 9.2, filter type 2), where an encoder that searches harder picks a filter
  for each row.
- The deflated pixels are 43 to 82 times smaller than the raw ones. The scope at density 1, 1044 by 294 pixels and
  1 228 038 bytes raw, makes a file of 21 026 bytes; the spectrogram, 1044 by 310 pixels, one of 29 979 bytes; at
  density 2 they make 60 023 and 71 461 bytes.
- Pillow, given the same pixels at zlib's level 9 with its search over the filters (`optimize`), writes files 33 to 43 %
  smaller: 13 634, 20 012, 34 537 and 42 494 bytes.

So a plot's picture is some tens of kilobytes, and the strongest compression would save about a third of that. It
would need a PNG encoder in the page's script, or a second compression in the gateway's upload for the data folder
alone; nothing is changed. Other versions of Edge and Chrome, and Firefox and Safari, have encoders of their own, not
measured here.
"""

ROWS = (
    "| `panel_screenshot/png_compression_probe.py` | Section 170.8: the picture's PNG as the browser makes it, taken in "
    "a headless Edge with `capture_check.py`'s pages and stand-in data (the scope and the spectrogram at densities 1 "
    "and 2), its colour type, raw and deflated sizes, zlib FLEVEL, row filters, and Pillow's size at level 9 with "
    "`optimize`. Argument: a folder for the PNGs. | PNGs to the folder |\n"
    "| `panel_screenshot/png_compression_notes.py` | Section 170.8 and these two rows. Argument: the repository's root. "
    "| Historical |\n")
ANCHOR = "| `panel_screenshot/commit_info_bar.py` |"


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
    plan, readme = text_of(root, PLAN), text_of(root, README)
    if "\n### 170.8 " in plan or plan.count("\n## 171. ") != 1:
        raise SystemExit("the plan already has a 170.8, or not one Section 171")
    plan = plan.replace("\n## 171. ", "\n" + SECTION + "\n## 171. ", 1)
    lines = readme.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith(ANCHOR)]
    if len(at) != 1:
        raise SystemExit(f"{len(at)} rows start with {ANCHOR}")
    lines[at[0] + 1:at[0] + 1] = ROWS.rstrip("\n").split("\n")
    (root / PLAN).write_bytes(plan.encode("utf-8"))
    (root / README).write_bytes("\n".join(lines).encode("utf-8"))
    print("Section 170.8 and two rows written")


main()
