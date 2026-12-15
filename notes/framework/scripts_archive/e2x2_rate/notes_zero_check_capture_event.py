"""Adds a paragraph to plan Section 75.16: the check for runs of exact zeros that was built and taken out again
(engine event 25, commits 20de1672 and be98866f) would have reported the capture packet of zeros on every input, while
the engine as it is did not count it; and the archive row of this script.

    python notes_zero_check_capture_event.py REPO_ROOT

The anchor must occur exactly once; the script stops without writing anything otherwise. The plan and the archive
index keep their own line endings (CRLF in a Windows checkout with autocrlf, LF otherwise)."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

ANCHOR = "With the flag, then, the E2x2 played 5.8 hours of openings without a playback slip, early or late; what remains is a"

PARAGRAPH = r"""**A running check for exact zeros would have reported it.** Section 69.5 found that runs of exact zeros do not
reveal the playback slips through the converters, and the check built for them, which reported a run of more than 10
exact zeros on an input after a non-zero sample as the engine's event 25 (commit 20de1672), was taken out again
(be98866f). This event is the opposite case: its zeros came after the converters, 24 of them on each input right after
the tone, so that check would have reported it on all three inputs, the analog ones included, once each run passed 10
frames and again with its length. The engine as it is did not count it: its count of silent packets takes only the
blocks that Windows' audio interface marks as silent (`engine/src/wasapi_stream.cpp`, line 381), so it never counts
on Linux, and it stayed at 0. The playback slips remain beyond such a check unless a digital loop carries a signal;
the capture-path kind, the only one left with the flag, is within its reach.

"""

ANCHOR_ROW = "| `e2x2_rate/notes_flag_long_run.py` |"
ROW = ("| `e2x2_rate/notes_zero_check_capture_event.py` | Adds a paragraph to plan Section 75.16: the check for runs of "
       "exact zeros that was taken out (engine event 25, commits 20de1672 and be98866f) would have reported the capture "
       "packet of zeros on every input, while the engine's count of silent packets, which only Windows' audio interface "
       "feeds, did not; and this row. Argument: the repository's root. | Historical |\n")


def eol(path):
    """The file's own line ending, kept on writing."""
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    p_eol, a_eol = eol(plan), eol(archive)
    if "A running check for exact zeros would have reported it." in p:
        sys.exit("the paragraph is already there")
    if p.count(ANCHOR) != 1:
        sys.exit(f"the anchor at the end of Section 75.16: found {p.count(ANCHOR)} times")
    if a.count(ANCHOR_ROW) != 1:
        sys.exit("the archive row of notes_flag_long_run.py not found once")
    longest = max(len(line) for line in PARAGRAPH.splitlines())
    if longest > 120:
        sys.exit(f"a line of the new text has {longest} characters")
    p = p.replace(ANCHOR, PARAGRAPH + ANCHOR)
    j = a.index("\n", a.index(ANCHOR_ROW)) + 1
    a = a[:j] + ROW + a[j:]
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a, encoding="utf-8", newline=a_eol)
    print(f"paragraph added to Section 75.16 (longest line {longest}); archive row added")


if __name__ == "__main__":
    main()
