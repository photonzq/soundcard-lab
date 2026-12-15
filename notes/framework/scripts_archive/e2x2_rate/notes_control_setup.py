"""Adds plan Section 75.12 (the control run of 14 December: the playback-first flag cleared, the E2x2 detected afresh as
before the flag's run, the kernel's lines that show the flag gone and the playback held back, the slip test's command,
and what the run decides) after Section 75.11, and the archive row of this script.

    python notes_control_setup.py REPO_ROOT

Each anchor must occur exactly once; the script stops without writing anything otherwise. The plan and the archive
index keep their own line endings (CRLF in a Windows checkout with autocrlf, LF otherwise)."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

END_7511 = """- A quirk entry for 152a:8752 proposed for Linux, like the Behringer's (Section 75.8), once the control confirms the
  flag.
"""

SECTION = r"""
### 75.12 The control: the same openings with the flag removed and the E2x2 detected afresh

Section 75.11 left one difference besides the flag: the E2x2 had been detected afresh just before the flag's run. The
control repeats that run with the flag removed and the device detected afresh the same way, on the same evening. It was
set up on 14 December by Section 75.7's steps, with the flag's entry replaced:

- The flag was cleared by writing an entry that names no device,
  `printf ';' | sudo tee /sys/module/snd_usb_audio/parameters/quirk_flags`; the option reads back `;` as its first
  entry.
- The driver's debug messages stayed on, as they were during the flag's run. They print when a stream starts or stops,
  not for each packet. The runs of Sections 74.1 and 74.7 had them off.
- The E2x2 was detected afresh at 22:07:44 by withdrawing and restoring its USB authorization, as before the flag's
  run. The kernel's log then shows the flag of the built-in table alone, "From builtin table apply quirk flag
  DSD_RAW for device 152a:8752", and none from the option (`quirks.c`, `snd_usb_apply_flag_dbg`, lines 2551 to
  2571 [U20]).
- The slip test ran as many openings as the flag's run had, from 22:08:30:
  `loopback_slip_test.py --openings 8 --seconds 500 --label control_no_flag --results slip_results_control.jsonl`.

At the first opening the kernel's log shows "Starting data EP 0x1 (running 0)" followed by "No URB submission due to
implicit fb sync": the playback waits for the capture's first packets, as it does without the flag (`endpoint.c`,
line 1598 [U20]). Five more such starts came at 22:07:44, within the second in which the E2x2 was detected.

If the slips come back at the share of the run of 500 s, 60 of 64 openings, the 8 openings hold on average
$8 \times 60 / 64 = 7.5$ that slip, and the flag is what removed them. If they stay away, the fresh detection or another
change of the evening explains Section 75.11's run, and the flag does not. The results go to
`research_records/e2x2_link/slip_test/linux_control/` when they are copied from the computer.
"""

ROW = ("| `e2x2_rate/notes_control_setup.py` | Adds plan Section 75.12 (the control run: the playback-first flag cleared, "
       "the E2x2 detected afresh as before the flag's run, the kernel's lines that show the flag gone and the playback "
       "held back, the slip test's command, what the run decides) and this row. Argument: the repository's root. "
       "| Historical |\n")


def eol(path):
    """The file's own line ending, kept on writing."""
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    p_eol, a_eol = eol(plan), eol(archive)
    if "### 75.12 " in p:
        sys.exit("Section 75.12 is already there")
    if p.count(END_7511) != 1:
        sys.exit(f"Section 75.11's end: anchor found {p.count(END_7511)} times")
    rest = p[p.index(END_7511) + len(END_7511):]
    if rest and not rest.lstrip("\n").startswith("## 76."):
        sys.exit("Section 75.11 is followed by something other than Section 76")
    row_anchor = "| `e2x2_rate/notes_playback_first_result.py` |"
    if a.count(row_anchor) != 1:
        sys.exit("archive anchor not found once")
    p = p.replace(END_7511, END_7511 + SECTION)
    j = a.index("\n", a.index(row_anchor)) + 1
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a[:j] + ROW + a[j:], encoding="utf-8", newline=a_eol)
    print("Section 75.12 added; archive row added")


if __name__ == "__main__":
    main()
