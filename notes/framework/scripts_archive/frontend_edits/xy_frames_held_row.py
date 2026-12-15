"""interfaces.md, Section 24.4: the row of PersistResultInfo's frames_held at byte 224, after end_row's, which
xy_frames_held.py left out; and this script's scripts_archive row. Run from the repository root."""
import sys
from pathlib import Path

ROOT = Path.cwd()
IF = ROOT / "notes" / "framework" / "interfaces.md"
README = ROOT / "notes" / "framework" / "scripts_archive" / "README.md"
AFTER = "| 220 | `end_row` | 32-bit unsigned |"
ROW = ("| 224 | `frames_held` | 64-bit unsigned | The X-Y picture's frames held (Section 33.5): those of the last $L$ seconds "
       "by frame number, the frames lost at a break left out, or every frame since the last clear with an infinite "
       "length; 0 in the scope's pictures |")
README_AFTER = "| `frontend_edits/xy_frames_held.py` |"
README_ROW = ("| `frontend_edits/xy_frames_held_row.py` | `interfaces.md`, Section 24.4: the table's row of `frames_held` at "
              "byte 224, which `xy_frames_held.py` left out. Run from the repository root. | Historical |")


def insert_after(path, start, row):
    raw = path.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.split(eol)
    at = [k for k, l in enumerate(lines) if l.startswith(start)]
    if len(at) != 1 or row in lines:
        sys.exit(f"{path.name}: the line to follow found {len(at)} times, or the row is there already; nothing written")
    lines.insert(at[0] + 1, row)
    return eol.join(lines)


def main():
    a = insert_after(IF, AFTER, ROW)
    b = insert_after(README, README_AFTER, README_ROW)
    IF.write_bytes(a.encode("utf-8"))
    README.write_bytes(b.encode("utf-8"))
    print("interfaces.md and README.md: written")


if __name__ == "__main__":
    main()
