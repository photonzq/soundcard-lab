"""Plan Section 170.8: a bullet on the picture's metadata (the user's question whether the PNGs carry any, EXIF for
instance), after the bullet on Pillow's sizes, read from the chunks of the PNGs that png_compression_probe.py kept;
and this script's row after png_compression_notes.py's in the archive index. Both files must equal HEAD's (LF line
ends, no NUL byte) first.

usage: python -I png_metadata_note.py REPO_ROOT
"""
import subprocess
import sys
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
ANCHOR = "  smaller: 13 634, 20 012, 34 537 and 42 494 bytes.\n"
BULLET = """- The file holds no metadata: its chunks are IHDR, IDAT and IEND alone, with no text, time, EXIF, physical size or
  colour profile, so a picture says nothing beyond what its bar shows. Read from the same four PNGs' chunks. The
  figures of these notes, made with Matplotlib, carry one text chunk, "Software: Matplotlib version 3.10.6", and
  their resolution in dots per inch (pHYs); the only PNGs of the repository with EXIF are the two copies of Steinberg's
  ASIO logo, which hold Steinberg's own (Paint.NET 5.1.9, 2017-08-31, 300 dpi) as the SDK ships them.
"""
ROW = ("| `panel_screenshot/png_metadata_note.py` | Section 170.8's bullet on the picture's metadata, read from the "
       "PNGs' chunks, and this row. Argument: the repository's root. | Historical |")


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
    if plan.count(ANCHOR) != 1:
        raise SystemExit(f"{plan.count(ANCHOR)} matches for the anchor")
    plan = plan.replace(ANCHOR, ANCHOR + BULLET, 1)
    lines = index.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith("| `panel_screenshot/png_compression_notes.py` |")]
    if len(at) != 1:
        raise SystemExit("not one row of png_compression_notes.py in the index")
    lines[at[0] + 1:at[0] + 1] = [ROW]
    (root / PLAN).write_bytes(plan.encode("utf-8"))
    (root / INDEX).write_bytes("\n".join(lines).encode("utf-8"))
    print("written", PLAN, INDEX)


main()
