"""Adds plan Section 75.8 (the Behringer precedent: what the bug report behind Linux's workaround for the UMC202HD,
UMC204HD and UMC404HD shows about their firmware, their stutter and their fix, and what that means for the E2x2's
playback-first test) at the end of the plan, reference U21 after U20, and the archive row of this script.

    python notes_behringer_precedent.py REPO_ROOT

Each anchor must occur exactly once; the script stops without writing anything otherwise. The plan and the archive
index keep their own line endings (CRLF in a Windows checkout with autocrlf, LF otherwise)."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

END = """(Table 155), a run without the flag at a similar time of day gives the fairer comparison. The test's results go to
`research_records/e2x2_link/slip_test/linux_playback_first/` when they are copied from the computer.
"""

SECTION = r"""
### 75.8 The Behringer precedent: other firmware, a periodic stutter, and what its fix means for the E2x2

Sections 75.2, 75.6 and 75.7 cite Linux's workaround for Behringer's UMC202HD, UMC204HD and UMC404HD as a precedent for
starting the playback first. The bug report behind that workaround [U21] shows how far the precedent carries.

Which USB controller the Behringer interfaces use is stated neither in the report nor in Behringer's product pages
nor in the other sources found. Their Windows driver is Thesycon's, as the E2x2's is: driver databases list it as
TUSBAudio for 1397:0509 [U21]. Their USB descriptors, though, are laid out unlike the E2x2's. The UMC404HD with
firmware 1.35 plays to endpoint 0x08, captures from endpoint 0x88 and declares an explicit feedback endpoint, 0x84, for
its playback, which Linux used ("found sync_ep=0x84", with implicit feedback off, comment 31 of the report). The E2x2
plays to 0x01 and captures from 0x81, marked as an implicit feedback data endpoint. That is how lib_xua numbers and
marks its endpoints when it is built without a feedback endpoint: endpoint 0 for control, then the audio endpoint of
each direction, then any further ones in order (`xua_conf_default.h`, lines 1186 to 1219; `xua_ep0_descriptors.h`,
line 1487 [U17]). The Behringer's numbers 4 and 8 do not follow that scheme, so the two run different firmware;
whether on the same kind of chip is not known.

Their fault was of another kind. With firmware 1.35, but not with 1.12 (comments 3 and 19), the playback stuttered at
regular intervals while Linux fed it by the explicit feedback: every 8 to 9 s at 48 kHz on a computer with an Intel i7,
almost every second on a Raspberry Pi 4, and more often at higher rates (comments 33 and 36). It stopped when Linux was
told to ignore the feedback endpoint, follow the capture stream instead and start the playback first, the option
`quirk_flags=0x20010`, `playback_first` and `generic_implicit_fb` together, on kernels 5.18 and 5.19 (comments 61 to
71). Following the capture stream alone (`implicit_fb=1`) fixed the UMC204HD and the UMC202HD but silenced the
UMC404HD (comments 59, 60 and 73), and starting the playback first alone did not help (comment 29). A regular dropout
whose period depends on the computer and on the rate is what a lasting difference between the rate the host sends and
the rate the device plays produces. That belongs to the same family as the E2x2's lattice, a beat of the two clocks
(Eq. 265), but the E2x2 slips only now and then at lattice times instead of dropping out in every period.

For the E2x2 the main part of the Behringer fix, following the capture stream, is what Linux already does, because the
E2x2 declares it (Section 75.1). Only the playback-first half is new, and the report does not show it helping on its
own. The test of Section 75.7 is cheap and worth running, but the precedent does not promise a change.
"""

REF_ANCHOR = """  https://github.com/torvalds/linux/blob/v7.0/sound/usb/card.c ;
  https://github.com/torvalds/linux/blob/v7.0/Documentation/sound/alsa-configuration.rst
"""
REFS = """- [U21] Linux kernel Bugzilla, bug 215934, "Behringer UMC 404 HD : clock source 41 is not valid and audio stuttering
  (confirmed for bcdDevice = 1.35)", reported 2022-05-02, last modified 2023-03-03, comments 1 to 82: the firmware
  versions (comments 3 and 19), the kernel's debug log with the feedback endpoint 0x84 and the endpoints 0x08 and 0x88
  (comment 31), the stutter's period and its dependence on rate and computer (comments 33 and 36), the flags tried
  (comment 29), the fix `quirk_flags=0x20010` and its tests (comments 61 to 71), the UMC202HD (comments 73 to 77).
  https://bugzilla.kernel.org/show_bug.cgi?id=215934 (the tracker refuses automated reads; read from a copy of the
  page). The Windows driver for 1397:0509 as Thesycon's TUSBAudio:
  https://drivermax.com/BEHRINGER-UMC-404HD-192k-BEHRINGER-TUSBAUDIO-ENUM-VID-1397-PID-0509-KS-5_57_0_27269-2023-05-11-4578684-driver.htm
"""

ROW = ("| `e2x2_rate/notes_behringer_precedent.py` | Adds plan Section 75.8 (the Behringer precedent: their Windows "
       "driver is Thesycon's like the E2x2's, but their descriptors, with an explicit feedback endpoint 0x84 and the "
       "endpoints 0x08 and 0x88, do not follow lib_xua's numbering as the E2x2's 0x01 and 0x81 do; their stutter was "
       "periodic and stopped with generic implicit feedback plus playback first; for the E2x2 only the playback-first "
       "half is new), reference U21, and this row. Argument: the repository's root. | Historical |\n")


def eol(path):
    """The file's own line ending, kept on writing."""
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    p_eol, a_eol = eol(plan), eol(archive)
    if "### 75.8 " in p:
        sys.exit("Section 75.8 is already there")
    for what, old in (("Section 75.7's end", END), ("reference U20", REF_ANCHOR)):
        if p.count(old) != 1:
            sys.exit(f"{what}: anchor found {p.count(old)} times")
    if not p.endswith(END):
        sys.exit("Section 75.7 no longer ends the plan")
    row_anchor = "| `e2x2_rate/notes_playback_first.py` |"
    if a.count(row_anchor) != 1:
        sys.exit("archive anchor not found once")
    p = p.replace(REF_ANCHOR, REF_ANCHOR + REFS) + SECTION
    j = a.index("\n", a.index(row_anchor)) + 1
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a[:j] + ROW + a[j:], encoding="utf-8", newline=a_eol)
    print("Section 75.8 added; reference U21 added; archive row added")


if __name__ == "__main__":
    main()
