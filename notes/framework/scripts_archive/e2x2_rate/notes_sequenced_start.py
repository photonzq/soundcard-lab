"""Adds plan Section 75.13 (the engine's sequenced start, on by default on every platform: the capture first, the
output opened once the capture delivers frames; what changed in engine_main.cpp and the slip test, how it differs from
the kernel's playback-first flag, the checks on Windows and on the Linux computer, and the test that tells) after
Section 75.12, and the archive row of this script.

    python notes_sequenced_start.py REPO_ROOT

The anchor must occur exactly once; the script stops without writing anything otherwise. The plan and the archive index
keep their own line endings (CRLF in a Windows checkout with autocrlf, LF otherwise)."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

END_7512 = """first seconds had already thinned in the afternoon's run (Table 156), so their absence in the flag's run is not the
flag's doing (Section 75.11). The control's first slips came instead between 16 and 118 s, 6 of its events from 20 to
100 s where the rate of Section 74.7 gives 1.88 (Section 74.8).
"""

SECTION = r"""
### 75.13 The engine starts the capture first and opens the output once the capture delivers frames, by default

The playback-first flag of Section 75.11 removes the later slips, as the control of Section 75.12 confirms, but it is a
kernel option to set on every computer. The pages' path starts the capture before it opens the playback (Section 74.5),
and its two-hour record did not slip, though at the openings' rate it had a chance of 0.49 of none (Table 166). At the
user's request the engine now starts in that order itself, by default and on every platform, and opens the output once
the capture's data flow, as the user chose.

What changed, in `engine/apps/engine_main.cpp` and the slip test:

- With both streams, the engine opens and configures the capture, starts it, waits until the capture thread has written
  its first frames (the capture's frame counter, at most 1 s, `kCaptureFlowTimeoutS`, the user's choice), and only then
  opens, configures and starts the output (`input_wait_flowing`). It prints how long it waited. Before, it opened and
  configured both streams, which sets up both of the E2x2's USB interfaces, and then started the capture's thread and
  the output's right after it (Section 74.5).
- A page's rate change (`reopen_pair`), which already reopened the capture before the output, waits the same way
  between the two.
- `--start-together` gives the old start and `--start-sequenced` names the default (`engine/README.md`). The slip test
  passes `--start-together` with its own option of that name and records the start in every opening, `engine_start`
  being `sequenced` or `together`.

This is not the kernel's flag. Under implicit feedback Linux still holds the playback's first transfers until the
capture's packets come back ("No URB submission due to implicit fb sync", `endpoint.c`, line 1598 [U20]); the sequenced
start only makes sure that the capture already streams when the playback's interface is set up and its stream starts,
as on the pages. Whether that is enough is what the slip test will show.

The engine and the gateway built without a warning on Windows (preset msvc-release) and on the Linux computer (preset
linux-release), and both start. On the Linux computer three sequenced starts on the E2x2 at 192 kHz in exclusive mode
each printed "the capture delivered its first frames after 3 ms; the output opens now" between the input's line and the
output's, and a start with `--start-together` printed both streams' lines and then "both streams opened; they start
together". Each ran for 5 s and stopped cleanly, leaving no engine and no shared memory behind.

The test that tells is the user's to run: the slip test with the default start and the kernel's flag cleared, 8 or more
openings of 500 s, against the control of Section 75.12, with a run with `--start-together` on the same evening as its
own control. Its results go to `research_records/e2x2_link/slip_test/linux_sequenced/`.
"""

ROW = ("| `e2x2_rate/notes_sequenced_start.py` | Adds plan Section 75.13 (the engine's sequenced start, on by default on "
       "every platform: the capture first, the output opened once the capture delivers frames; the changes to "
       "`engine_main.cpp` and the slip test, how it differs from the kernel's playback-first flag, the checks on Windows "
       "and on the Linux computer, the test that tells) and this row. Argument: the repository's root. | Historical |\n")


def eol(path):
    """The file's own line ending, kept on writing."""
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    p_eol, a_eol = eol(plan), eol(archive)
    if "### 75.13 " in p:
        sys.exit("Section 75.13 is already there")
    if p.count(END_7512) != 1:
        sys.exit(f"Section 75.12's end: anchor found {p.count(END_7512)} times")
    rest = p[p.index(END_7512) + len(END_7512):]
    if not rest.lstrip("\n").startswith("## 76."):
        sys.exit("Section 75.12 is followed by something other than Section 76")
    anchor = "| `e2x2_rate/notes_control_result.py` |"
    if a.count(anchor) != 1:
        sys.exit("archive anchor not found once")
    p = p.replace(END_7512, END_7512 + SECTION)
    j = a.index("\n", a.index(anchor)) + 1
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a[:j] + ROW + a[j:], encoding="utf-8", newline=a_eol)
    print("Section 75.13 added; archive row added")


if __name__ == "__main__":
    main()
