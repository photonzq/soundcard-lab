"""Adds plan Section 75.10 (the GoXLR, THR5, UR22 and SSL 2+ reports read: dropouts whose period changed with the
computer, a FIFO that drifts (Eq. 276), the bound that the Windows steps of Section 74.2 put on two hosts' clocks
(Eq. 277); the USB chips and unit IDs of the interfaces against lib_xua's defaults, Tables 159 and 160) at the end of
the plan's Section 75.9 (before Section 76, where that follows), reference U23 after U22, pointers in Sections 75.8
and 75.9, and the archive row of this script.

    python notes_reports_hosts_xmos.py REPO_ROOT

Each anchor must occur exactly once; the script stops without writing anything otherwise. The plan and the archive
index keep their own line endings (CRLF in a Windows checkout with autocrlf, LF otherwise)."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

# Section 75.8: the Behringer's chip is now identified from a photograph.
OLD_758A = """Which USB controller the Behringer interfaces use is stated neither in the report nor in Behringer's product pages
nor in the other sources found. Their Windows driver is Thesycon's, as the E2x2's is: driver databases list it as
"""
NEW_758A = """Which USB controller the Behringer interfaces use is stated neither in the report nor in Behringer's product pages
nor in the other sources first found; a photograph of a UMC404HD's board (Section 75.10) shows an XMOS chip of another
series than the E2x2's. Their Windows driver is Thesycon's, as the E2x2's is: driver databases list it as
"""
OLD_758B = """line 1487 [U17]). The Behringer's numbers 4 and 8 do not follow that scheme, so the two run different firmware;
whether on the same kind of chip is not known.
"""
NEW_758B = """line 1487 [U17]). The Behringer's numbers 4 and 8 do not follow that scheme, so the two run different firmware,
on XMOS chips of two series (Section 75.10).
"""

# Section 75.9: its last sentence said the four reports were not read; it now ends the plan before 75.10.
OLD_759 = """215079), Yamaha's THR5 (kernel bug 219567) and Steinberg's UR22 also involve implicit feedback; they were found but not
read.
"""
NEW_759 = """215079), Yamaha's THR5 (kernel bug 219567) and Steinberg's UR22 also involve implicit feedback; Section 75.10
reads them.
"""

SECTION = r"""
### 75.10 Earlier dropouts whose period changed with the computer, and which of these interfaces carry XMOS chips

Section 75.9 found the reports on TC-Helicon's GoXLR, Yamaha's THR5 and Steinberg's UR22 but did not read them. They
are read here from copies of the pages [U23], together with a thread on Solid State Logic's SSL 2+, whose USB
descriptors are laid out like the E2x2's. They bear on the E2x2's slip in two ways: in each, the dropouts came at a
regular period that changed from one computer to another, and several of the interfaces are built, like the E2x2, on
XMOS's chips and reference code, which says how far their fixes carry. Table 159 lists the reports, with the Behringer
report of Section 75.8 for comparison.

*Table 159. Reports of playback dropouts under Linux on USB audio interfaces, each ended by pacing the playback by the
capture stream or by the order in which the two start; comments and messages are those of the reports [U21, U23], and
the last column gives where Linux 7.0 holds the fix.*

| Interface (USB ID) | Report | Dropouts | Computers compared | What ended them | In Linux 7.0 |
|---|---|---|---|---|---|
| TC-Helicon GoXLR and GoXLR Mini (1220:8fe0, 1220:8fe4) | Kernel bug 211211, 2021, Linux 5.10 | The playback stuttered every 3 to 4 s on a USB 3.0 port of the motherboard and about every 30 s on a PCIe USB 3.0 card; the capture never did (description, comment 6) | Two host controllers of one computer | Linux 5.11's implicit feedback (comments 10, 11, 14 and 15), which left the playback silent outside JACK until bug 215079 was fixed | Detected from the descriptors (`implicit.c` lines 325 to 334); no entry for 1220:8fe0 in `implicit.c` or `quirks.c` |
| TC-Helicon GoXLR (1220:8fe0) | Kernel bug 215079, 2021 and 2022, Linux 5.11 to 5.18 | No sound unless a capture ran first (comments 40 and 41); with implicit feedback switched off by a patch, a drop of about 100 ms every 2 s (comment 60); before Linux 5.11, cutouts about every second on another user's computer (comment 24) | None | Preparing the capture endpoint, which paces the playback, before the playback endpoint (comments 106 to 115), merged for Linux 5.19 (comment 112) | `pcm.c` lines 689 to 695, for every device |
| Yamaha THR5 (0499:1506) | Kernel bug 219567, 2024, Linux 6.8 | A pop every few seconds at 44.1 kHz (description) | Pops with an ASRock B650i Lightning WiFi board and an AMD Ryzen 7950X3D under Ubuntu 24.04.1 and 20.04.6; none with a ThinkPad X1 Carbon Gen 7, an ASUS VivoPC X with a Core i5-7300HQ, the ASRock board under Windows 11, or the ASRock board with a Boss Katana Air | `implicit_fb=1`, then a quirk for Linux 6.13-rc3 (comment 5); the option did not help a THR30II and a THR10 (comment 6) | `quirks.c` lines 2196 and 2197, `QUIRK_FLAG_GENERIC_IMPLICIT_FB` |
| Steinberg UR22 (0499:1509) | Thread on alsa-devel, December 2020, Linux 5.4 and 5.8 | Crackling every 5 to 10 s, at times in one channel only | Crackling with a workstation with a Xeon X5687; none with a ThinkPad X220 with a Core i5-2540M under the same Ubuntu 20.04 and kernel, nor under Windows on the workstation | `implicit_fb=1`, then a quirk for Linux 5.11 (messages of 9 December) | `quirks.c` lines 2198 and 2199, `QUIRK_FLAG_GENERIC_IMPLICIT_FB` |
| Solid State Logic SSL 2+ (31e9:0002) | Thread on alsa-devel, "Clock sync problem?", June 2020 | No dropout reported; a recorded click track drifted from the played one by about 5 ms in 30 s | Linux against OpenBSD, under which the tracks lined up | Implicit feedback from endpoint 0x81 of interface 2, as a quirk (message of 10 June) | `implicit.c` lines 56 and 57, `IMPLICIT_FB_FIXED_DEV` for the SSL2 and the SSL2+ |
| Behringer UMC202HD, UMC204HD and UMC404HD (1397:0507 to 0509), bcdDevice 1.35 | Kernel bug 215934, 2022 (Section 75.8) | A stutter every 8 to 9 s at 48 kHz on a computer with an Intel i7, almost every second on a Raspberry Pi 4 (comments 33 and 36) | The two computers | Generic implicit feedback with the playback started first (comments 61 to 71) | `quirks.c` lines 2300 to 2305 |

In the four reports on the GoXLR's stutter, the THR5, the UR22 and the SSL 2+, Linux fed the playback at its own pace.
None of these interfaces has a feedback endpoint, as the reporter of the THR5 notes ("the device lacks a feedback
source"), and Linux did not yet follow their capture streams, so the host sent the nominal number of frames per second
of its own clock while the device played them at the rate of its own. The difference collects in the device's playback
FIFO. With $f_\mathrm{h}$ the frames per second the host sends and $f_\mathrm{d}$ the frames per second the device
plays, both near the nominal rate $f_s$, the FIFO's level moves by $f_\mathrm{h} - f_\mathrm{d} = \delta f_s$ frames per
second, and a margin of $M$ frames lasts

$$
T_\mathrm{FIFO} = \frac{M}{|\delta|\, f_s} , \qquad \delta = \frac{f_\mathrm{h} - f_\mathrm{d}}{f_s} . \tag{276}
$$

When the margin is used up, the FIFO underflows or overflows and the firmware starts it again, as lib_xua's does
(Section 75.4), and the cycle repeats, so the dropouts come every $T_\mathrm{FIFO}$ for as long as the stream runs. The
host counts its frames by the microframes its controller times, so $\delta$ is the difference between two oscillators,
the host controller's and the device's, and another controller gives another period. The GoXLR shows it: on one
computer its dropouts came every 3 to 4 s on the motherboard's controller and about every 30 s on a PCIe card's. At
48 kHz, the only rate its descriptors offer (bug 215079, comment 103), a packet holds
$N_\mathrm{packet} = 48\,000\ \mathrm{s^{-1}} \times 125\ \mu\mathrm{s} = 6$ frames (Eq. 253). With a margin of $m$
such packets, $M = 6m$, and 3.5 s taken for "3 to 4 s", Eq. (276) gives
$|\delta| = 6m / (48\,000\ \mathrm{s^{-1}} \times 3.5\ \mathrm{s}) = 3.6 \times 10^{-5}\, m$ on the motherboard's
controller and $|\delta| = 6m / (48\,000\ \mathrm{s^{-1}} \times 30\ \mathrm{s}) = 4.2 \times 10^{-6}\, m$ on the
card's, 36 and 4.2 ppm for one packet. The E2x2's own offset from the Linux computer's bus, 9.2 to 10.9 ppm (Eqs. 265
and 266), is of the same order. With a margin of exactly one packet,
$M = N_\mathrm{packet} = f_s \times 125\ \mu\mathrm{s}$, Eq. (276) becomes Eq. (265): a FIFO that drifts and the
E2x2's lattice share the period $125\ \mu\mathrm{s} / \delta$, though not the mechanism.

All of these reports ended with Linux pacing the playback by the capture stream, which it already does for the E2x2
(Section 75.1), and the GoXLR's fix of the start order is in Linux 7.0 for every device. Their dropout is also not the
E2x2's: a FIFO that drifts fails once in every period of every opening for as long as the stream runs, while the E2x2
slips at only some lattice points, at most twice after the first 10 s of an opening of 500 s (Section 74.2), less
often as an opening goes on (Section 74.7), and its two-hour record kept the delay through the FIFO to
$2.1 \times 10^{-4}$ frames (Section 75.5).

What the reports add is a way to test whether the host's clock takes part in the E2x2's lattice. Eq. (265) takes
$\delta$ against the bus's microframes, which the host controller times, so another controller would move the
lattice's period as it moved the GoXLR's. Section 74.2's steps under Windows, on another computer, point the other
way: three of the four after 10 s lay within 0.75 s, the fit's rms residual, of the lattice fitted under Linux, one of
them at $k = 6$ within 0.20 s. A host whose microframes run faster or slower than the Linux computer's by the fraction
$\Delta$ turns $\delta$ into $\delta + \Delta$ and moves the $k$-th lattice point by

$$
\Delta t_k = k \left( \frac{125\ \mu\mathrm{s}}{\delta + \Delta} - \frac{125\ \mu\mathrm{s}}{\delta} \right)
\approx -k\, T\, \frac{\Delta}{\delta} . \tag{277}
$$

With $|\Delta t_6|$ at most 0.95 s, the step's 0.20 s from the point plus the rms residual of 0.75 s, $T = 11.5074$ s
and $\delta = 1.09 \times 10^{-5}$ (Eq. 265), Eq. (277) bounds
$|\Delta| \le 0.95 \times 1.09 \times 10^{-5} / (6 \times 11.5074) = 1.5 \times 10^{-7}$: the two computers'
microframes would have had to agree within 0.15 ppm, a seventieth of the E2x2's offset from the Linux computer's bus.
Three readings remain, and the records do not choose among them.

- The three Windows steps lay near lattice points by chance, which Table 153 puts at 0.008.
- The two host controllers' clocks agree within 0.15 ppm.
- The period does not involve the host's clock. Two clocks inside the E2x2, such as its converters' master clock and
  the clock that times its firmware, would, if they come from different oscillators, beat with a period of their own,
  the same on any host, and the start of the streams would set its phase. The 18 % gap between $\delta$ from the
  packets of 23 frames and $\delta$ from the lattice (Section 74.3) would then need no change of temperature to
  explain. This reading needs the same E2x2 on both computers, which the records do not state.

Openings with the E2x2 on another host controller under Linux would tell them apart: a PCIe USB card with its own
crystal, as in the GoXLR's report, or another computer. A USB recording on that controller gives its $\delta$ from the
packets of 23 frames (Eq. 266) and with it the period that the host-clock reading predicts (Eq. 265); a lattice that
stays at 11.5 s rules the host's clock out. A second controller built into the same computer may run from the same
reference and need not move $\delta$. For a mitigation the answer matters: a beat with the host's clock gives fewer
lattice points per hour on a controller whose clock lies closer to the E2x2's ($T$ grows as $\delta$ shrinks,
Eq. 265), while a beat inside the device leaves the host only the start of the streams, the lever that Section 75.7
tests.

The second question these reports raise is which of the interfaces share the E2x2's chip and firmware, since a fix
for a sibling carries further than one for a stranger. Table 160 sets what was found on each against the defaults of
XMOS's reference code.

*Table 160. The USB chip and the USB audio descriptors of the interfaces of Table 159 and of the E2x2, against the
defaults of XMOS's lib_xua 3.5.1 [U17]; the unit IDs as the descriptors or Linux's debug log give them [U21, U23].*

| Interface (USB ID, bcdDevice) | USB chip, and the evidence | Unit IDs | Endpoints: playback; capture; explicit feedback |
|---|---|---|---|
| lib_xua 3.5.1, defaults | XMOS's reference code | Clock source 41, clock selector 40; input terminal 2 (USB streaming), feature unit 10, output terminal 20 (analog); input terminal 1 (analog), feature unit 11, output terminal 22 (USB streaming); extension units 50, 51 and 52, mixer unit 60 (`xua_conf_default.h` lines 1276 to 1294) | Endpoint 0 for control, then each direction's audio endpoint, 0x01 and 0x81 when built without a feedback endpoint (lines 1186 to 1219) |
| Topping E2x2 (152a:8752, 1.13) | XMOS XU208-128, marked U30870C10 (Section 72.5) | Clock source 41, clock selector 40; input terminal 2 to output terminal 20 through feature unit 10; input terminal 1 to output terminal 22 through feature unit 11 (its descriptors, read on the Linux computer) | 0x01; 0x81, marked as implicit feedback data; none |
| Solid State Logic SSL 2+ (31e9:0002, 0.61) | XMOS XU212-256-FB236, marked U11280C20, on the board of the SSL 2, which the SSL 2+ shares (iFixit's teardown, steps 4 and 8) | Clock source 41, clock selector 40; input terminal 2 to output terminal 20, with extension unit 51 on terminal 2; input terminal 1 to output terminal 22 through extension unit 52 and feature unit 11; extension unit 50 and mixer unit 60 (lsusb in the thread, message of 10 June 2020) | 0x01; 0x81, marked as implicit feedback data; none |
| Behringer UMC404HD (1397:0509, 1.35) | Most likely XMOS XS1-U8A-64-FB96-C5, from a photograph of a board (below) | Clock 40 named by its terminals and clock source 41 behind it, feature unit 10 (bug 215934, title and comment 31) | 0x08; 0x88; 0x84 (comment 31) |
| TC-Helicon GoXLR (1220:8fe0, 1.00) | Not found | Clock 40 named by its terminals (bug 215079, comments 64 and 70) | 0x08; 0x88, which Linux uses as implicit feedback (comment 103); none |
| Steinberg UR22 (0499:1509, 1.00) | Not found | None: its interfaces are of the vendor-specific class 255 | 0x07; 0x86; none |
| Yamaha THR5 (0499:1506) | Not found | Not in the report | Not in the report; "the device lacks a feedback source" |

The Behringer's chip comes from a thread on DigiKey's forum of 5 October 2022, in which the owner of a UMC404HD whose
controller had burned asked how to replace it [U23]. The photograph of the board (post 3) shows the chip at IC6 with
the XMOS logo; of its marking, the second and third lines read, as far as the photograph allows, SK1748SU1 and
PGGF13.00, as on the part the owner found for sale (post 1), whose first line, 8U6C5, is not legible on the board.
XMOS's datasheet of the XS1-U8A-64-FB96 lists 8U6C5 as the marking of its commercial grade, XS1-U8A-64-FB96-C5, and
its marking scheme reads the line as 8 logical cores, the family U, $2^6 = 64$ KB of RAM, the commercial temperature
grade and 500 MIPS [U23]. A reply in the thread found no part number on XMOS's web site that matched the marking
(post 4). The XS1-U8A-64 belongs to XMOS's XS1 series, its datasheet dated 2013; the E2x2's XU208 and the SSL 2's
XU212 are xCORE-200 parts.

Where the chip is known, the unit IDs of XMOS's reference code came with it. The E2x2 and the SSL 2+ have lib_xua's IDs
and its endpoint numbers; the Behringer has its clock and feature-unit IDs with endpoint numbers and an explicit
feedback endpoint of its own. The IDs alone do not prove an XMOS chip, since any firmware may number its units so. The
GoXLR, whose chip was not found, shows the clock 40 and the Behringer's endpoint numbers 0x08 and 0x88 on the same
interfaces 1 and 2, and TC-Helicon has belonged to Behringer's owner since 2015 [U23]; that makes it likely,
though not shown, that it runs the Behringer's firmware family and with it an XMOS chip. The UR22 and the THR5 show
nothing of the kind: the UR22's interfaces are vendor-specific, and no chip was found for either.

For the E2x2 this sorts the fixes. The SSL 2+ is its nearest relative, with lib_xua's layout down to the endpoints and
no feedback endpoint, and its one fix under Linux, pacing the playback by endpoint 0x81, is what Linux 7.0 does for the
E2x2 from its descriptors. The Behringer runs other firmware on a chip of another series and paced its playback by an
explicit feedback endpoint that the E2x2 lacks, so of its fix only the playback-first half applies (Section 75.8). The
GoXLR's start order holds for every device in Linux 7.0. None of these reports therefore names a change that Linux 7.0
lacks for the E2x2 beyond the playback-first flag under test (Section 75.7).
"""

REF_ANCHOR = """  dropouts or crackling sound": https://bugs.launchpad.net/ubuntu/+source/alsa-driver/+bug/1908634
"""
REFS = """- [U23] Read for Section 75.10; the kernel's Bugzilla and lore.kernel.org refuse automated reads, so the first five were
  read from copies of the pages. Linux kernel Bugzilla, bug 211211, "Sound stutters with TC-Helicon GoXLR", reported
  2021-01-15, resolved as obsolete, last modified 2022-04-26: description, comments 6, 10, 11, 14 and 15,
  https://bugzilla.kernel.org/show_bug.cgi?id=211211 ; bug 215079, "No more sound after kernel update", reported
  2021-11-19, status new, last modified 2022-05-24: comments 8, 24, 32 to 41, 60, 64, 70, 86, 89, 94, 103 and 105 to
  115, https://bugzilla.kernel.org/show_bug.cgi?id=215079 ; bug 219567, "Yamaha THR5 popping sounds during playback",
  reported 2024-12-06, resolved with a code fix, last modified 2025-02-22: description, comments 5 and 6,
  https://bugzilla.kernel.org/show_bug.cgi?id=219567 . alsa-devel, "Steinberg UR22 Crackling and Clicks", 8 and
  9 December 2020, 17 messages (the device's descriptors in the message of 8 December, 14:50; `implicit_fb=1` and the
  quirk in those of 9 December, 12:00 to 16:09): https://lore.kernel.org/all/s5hczzjtbww.wl-tiwai@suse.de/T/ ;
  alsa-devel, "Clock sync problem?", 7 to 11 June 2020, 9 messages (the SSL 2+'s descriptors in the message of
  10 June, 07:44; the fix in that of 10 June, 16:29):
  https://lore.kernel.org/all/14f91307-c121-a9f8-4045-1319ee0ca49e@bollie.de/T/ . iFixit, "Solid State Logic SSL 2
  Teardown", guide 135354, step 4 (one board for the SSL 2 and the SSL 2+) and step 8 (XMOS XU212-256-FB236, marked
  XMOS U11280C20): https://www.ifixit.com/Teardown/Solid+State+Logic+SSL+2+Teardown/135354 . DigiKey TechForum,
  "Hello everyone, Please i need a help, Can someone Say Me how to find microcontroller , in photo,", 5 October 2022,
  post 1 (the part for sale, marked XMOS, 8U6C5, SK1748SU1, PGGF13.00), post 3 (the UMC404HD's board, IC6) and post 4:
  https://forum.digikey.com/t/hello-everyone-please-i-need-a-help-can-someone-say-me-how-to-find-microcontroller-in-photo/25788 .
  XMOS, XS1-U8A-64-FB96 Datasheet (X6319, 2013-07-19), page 36: Section 19.1, Figure 36 (the part marking scheme:
  logical cores, family, RAM in log 2, temperature grade, MIPS grade) and Section 20, Figure 37 (XS1-U8A-64-FB96-C5
  marked 8U6C5, commercial, 500 MIPS); copy at https://www.farnell.com/datasheets/1738847.pdf . B. Rogerson,
  "TC Electronic and TC Helicon acquired by Behringer owner", MusicRadar, 30 April 2015 (Music Group, Behringer's
  owner, takes over TC Group):
  https://www.musicradar.com/news/guitars/tc-electronic-and-tc-helicon-acquired-by-behringer-owner-620555
"""

ROW = ("| `e2x2_rate/notes_reports_hosts_xmos.py` | Adds plan Section 75.10 (the GoXLR, THR5, UR22 and SSL 2+ reports "
       "read: dropouts whose period changed with the computer, Eq. 276 for a FIFO that drifts, Eq. 277 for the bound "
       "that the Windows steps put on two hosts' clocks; the USB chips and unit IDs of these interfaces against "
       "lib_xua's defaults, Tables 159 and 160), reference U23, pointers in Sections 75.8 and 75.9, and this row. "
       "Argument: the repository's root. | Historical |\n")


def eol(path):
    """The file's own line ending, kept on writing."""
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    p_eol, a_eol = eol(plan), eol(archive)
    if "### 75.10 " in p:
        sys.exit("Section 75.10 is already there")
    for what, old in (("Section 75.8, first", OLD_758A), ("Section 75.8, second", OLD_758B),
                      ("Section 75.9's end", OLD_759), ("reference U22", REF_ANCHOR)):
        if p.count(old) != 1:
            sys.exit(f"{what}: anchor found {p.count(old)} times")
    # Section 75.10 goes between the end of Section 75.9 and whatever follows it (Section 76 or the end of the plan).
    rest = p[p.index(OLD_759) + len(OLD_759):]
    if rest and not rest.lstrip("\n").startswith("## 76."):
        sys.exit("Section 75.9 is followed by something other than Section 76")
    for tag in (r"\tag{276}", r"\tag{277}", "*Table 159.", "*Table 160.", "[U23]"):
        if tag in p:
            sys.exit(f"{tag} is already in the plan")
    row_anchor = "| `e2x2_rate/notes_other_reports.py` |"
    if a.count(row_anchor) != 1:
        sys.exit("archive anchor not found once")
    p = p.replace(OLD_758A, NEW_758A).replace(OLD_758B, NEW_758B)
    p = p.replace(REF_ANCHOR, REF_ANCHOR + REFS)
    p = p.replace(OLD_759, NEW_759 + SECTION)
    j = a.index("\n", a.index(row_anchor)) + 1
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a[:j] + ROW + a[j:], encoding="utf-8", newline=a_eol)
    print("Section 75.10 added; Sections 75.8 and 75.9 pointed to it; reference U23 added; archive row added")


if __name__ == "__main__":
    main()
