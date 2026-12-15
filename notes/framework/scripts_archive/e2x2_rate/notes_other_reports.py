"""Adds plan Section 75.9 (other reports of USB audio dropouts read while looking for the Behringer precedent, what
each adds, and the check of the kernel messages the slip test kept) at the end of the plan, reference U22 after U21,
and the archive row of this script.

    python notes_other_reports.py REPO_ROOT

Each anchor must occur exactly once; the script stops without writing anything otherwise. The plan and the archive
index keep their own line endings (CRLF in a Windows checkout with autocrlf, LF otherwise)."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

END = """E2x2 declares it (Section 75.1). Only the playback-first half is new, and the report does not show it helping on its
own. The test of Section 75.7 is cheap and worth running, but the precedent does not promise a change.
"""

SECTION = r"""
### 75.9 Other reports of USB audio dropouts, and what they add

Six further reports were read while looking for the Behringer precedent [U22]. None describes the E2x2's pattern of
two-packet silences on a lattice, but three of them add something.

- A patch of July 2026 for a device sold as "Generic USB Audio" (USB ID 1e0b:d01e) with crackling while a computer
  starts found many warnings of the host controller's driver about frame synchronization in the kernel's log. It makes
  that device's transfers start as soon as possible (`URB_ISO_ASAP`) and skips its first four feedback packets, and
  the maintainer asked for the change as a flag of the quirk table; it was not confirmed upstream in the thread. The
  host controller's driver warns at that level when a transfer's frame lies outside the window it can schedule
  (`xhci_get_isoc_frame_id`, [U18]). The slip test keeps every kernel message about USB, the host controller, power,
  PCIe, Thunderbolt and sound during each opening (`loopback_slip_test.py`, `kernel_messages`). Over the 107 Linux
  openings of Sections 70.4 and 74, 23 of 100 s, 64 of 500 s and 20 of 1200 s, it kept a single line, about the
  computer's Wi-Fi transmit power. The host controller's driver therefore warned about no transfer around any slip,
  consistent with Section 75.3. Its messages about missed microframes are at debug level and would not appear.
- XMOS's own reference design (issue 120 of `sw_usb_audio`, opened in January 2023) had periodic glitches with missing
  samples at 44.1 and 48 kHz under Windows' built-in driver through ASIO4ALL 2.15, not at 88.2 to 192 kHz, and with
  version 2.14 at 176.4 kHz. XMOS told host from device by recording the USB data from host to device and finding the
  same glitches in it, which pointed at the host's driver. That is the method of the USB recordings proposed in
  Section 75.6.
- lib_xua's issue 434 (October 2024) is a capture-side underflow at 16 kHz with two channels that never ends: the
  firmware leaves the underflow only while the FIFO's fill level lies from two up to three of the smallest packets,
  24 to below 36 in that issue's numbers, but its overflow handling drains the FIFO only down to two of the largest
  packets, 40, so the window is never reached. It shows that the thresholds of Section 75.4 have corner cases that
  depend on the rate and the number of channels.

The other three, a request for comments of November 2024 on xruns not being reported in Linux's low-latency playback
mode, the maintainer's reply to the July 2026 patch, and an Ubuntu report of pops of about 15 ms at regular intervals
from an FX-Audio DAC-X6, do not bear on the slip. Reports of stuttering with TC-Helicon's GoXLR (kernel bugs 211211 and
215079), Yamaha's THR5 (kernel bug 219567) and Steinberg's UR22 also involve implicit feedback; they were found but not
read.
"""

REF_ANCHOR = """  https://drivermax.com/BEHRINGER-UMC-404HD-192k-BEHRINGER-TUSBAUDIO-ENUM-VID-1397-PID-0509-KS-5_57_0_27269-2023-05-11-4578684-driver.htm
"""
REFS = """- [U22] Reports read for Section 75.9: Zhang Heng, "usb-audio: Fix boot-time crackling for Generic USB Audio device",
  and the reply by T. Iwai (linux-kernel, 14 July 2026): https://lkml.iu.edu/2607.1/13345.html ,
  https://lkml.iu.edu/2607.1/13480.html ; L. Crestez, "[RFC] ALSA: usb-audio: Fix missing xrun report in lowlatency
  mode" (20 November 2024): https://lkml.iu.edu/2411.2/04726.html ; XMOS, sw_usb_audio issue 120, "Analogue output
  glitches at 44.1, 48kHz with built-in Windows driver": https://github.com/xmos/sw_usb_audio/issues/120 ; XMOS,
  lib_xua issue 434, "UAC2 mode does not come out of input underflow when FS=16k and ch=2":
  https://github.com/xmos/lib_xua/issues/434 ; Ubuntu bug 1908634, "[USB-Audio - DAC-X6, playback] Underruns,
  dropouts or crackling sound": https://bugs.launchpad.net/ubuntu/+source/alsa-driver/+bug/1908634
"""

ROW = ("| `e2x2_rate/notes_other_reports.py` | Adds plan Section 75.9 (six further reports of USB audio dropouts and what "
       "they add: host-controller warnings, checked against the 107 Linux openings' kept kernel messages; XMOS's USB "
       "recording to tell host from device; lib_xua's underflow-window corner case), reference U22, and this row. "
       "Argument: the repository's root. | Historical |\n")


def eol(path):
    """The file's own line ending, kept on writing."""
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    p_eol, a_eol = eol(plan), eol(archive)
    if "### 75.9 " in p:
        sys.exit("Section 75.9 is already there")
    for what, old in (("Section 75.8's end", END), ("reference U21", REF_ANCHOR)):
        if p.count(old) != 1:
            sys.exit(f"{what}: anchor found {p.count(old)} times")
    if not p.endswith(END):
        sys.exit("Section 75.8 no longer ends the plan")
    row_anchor = "| `e2x2_rate/notes_behringer_precedent.py` |"
    if a.count(row_anchor) != 1:
        sys.exit("archive anchor not found once")
    p = p.replace(REF_ANCHOR, REF_ANCHOR + REFS) + SECTION
    j = a.index("\n", a.index(row_anchor)) + 1
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a[:j] + ROW + a[j:], encoding="utf-8", newline=a_eol)
    print("Section 75.9 added; reference U22 added; archive row added")


if __name__ == "__main__":
    main()
