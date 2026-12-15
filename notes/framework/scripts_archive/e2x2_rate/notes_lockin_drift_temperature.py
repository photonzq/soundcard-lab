"""Says plainly in plan Section 67.4 that the level's slow drift of the playback-first record is most likely a change
of temperature (it said that what drove the late rise was not recorded), and adds the archive row of this script.

    python notes_lockin_drift_temperature.py REPO_ROOT

The anchor must occur exactly once; the script stops without writing anything otherwise. The plan and the archive index
keep their own line endings (CRLF in a Windows checkout with autocrlf, LF otherwise)."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

OLD = """- Beyond 10 s the deviation rises to 14 ppm at 234 s with the level's slow change: $-207$ ppm/h over the first 100 s,
  $+1330$ ppm/h over the last, 152 ppm peak to peak, $+170$ ppm/h as a straight line over the record (Figure 187).
  What drove the late rise is not recorded.
"""
NEW = """- Beyond 10 s the deviation rises to 14 ppm at 234 s with the level's slow drift, most likely a change of temperature:
  $-207$ ppm/h over the first 100 s, $+1330$ ppm/h over the last, 152 ppm peak to peak, $+170$ ppm/h as a straight line
  over the record (Figure 187).
"""
ROW = ("| `e2x2_rate/notes_lockin_drift_temperature.py` | Says plainly in plan Section 67.4 that the level's slow drift "
       "is most likely a change of temperature, and adds this row. Argument: the repository's root. | Historical |\n")


def eol(path):
    """The file's own line ending, kept on writing."""
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    p_eol, a_eol = eol(plan), eol(archive)
    if p.count(OLD) != 1:
        sys.exit(f"anchor found {p.count(OLD)} times")
    anchor = "| `e2x2_rate/notes_lockin_playback_first.py` |"
    if a.count(anchor) != 1:
        sys.exit("archive anchor not found once")
    p = p.replace(OLD, NEW)
    j = a.index("\n", a.index(anchor)) + 1
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a[:j] + ROW + a[j:], encoding="utf-8", newline=a_eol)
    print("Section 67.4: the drift named as temperature; archive row added")


if __name__ == "__main__":
    main()
