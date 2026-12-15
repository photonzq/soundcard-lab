"""Adds plan Section 75.11 (the playback-first run: no slip in 8 openings of 500 s, Table 163, Eq. 285, Figure 185,
the control that separates the flag from the device's fresh detection; the E2x2's strings against XMOS's reference
code, Table 164; the start of the streams as what the XMOS-based interfaces share; the levers as cases) after Section
75.10, reference U24 after U23, and the archive rows of this script, slip_playback_first.py, fig_slip_playback_first.py
and the two record folders. Run notes_xmos_marking_read.py first; its archive row is this script's anchor.

    python notes_playback_first_result.py REPO_ROOT

Each anchor must occur exactly once; the script stops without writing anything otherwise. The plan and the archive
index keep their own line endings (CRLF in a Windows checkout with autocrlf, LF otherwise)."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

END_7510 = """explicit feedback endpoint that the E2x2 lacks, so of its fix only the playback-first half applies (Section 75.8). The
GoXLR's start order holds for every device in Linux 7.0. None of these reports therefore names a change that Linux 7.0
lacks for the E2x2 beyond the playback-first flag under test (Section 75.7).
"""

SECTION = r"""
### 75.11 Starting the playback first removed the slips, and the E2x2 runs XMOS's reference code with its names changed

The playback-first test that Section 75.7 set up has run, and Section 75.10 left open how closely these interfaces
follow XMOS's reference code. Both now have answers, and together they point at the start of the streams.

The run with `quirk_flags=152a:8752:playback_first` on the Linux computer, on 14 December from 20:17, ended after 8
openings of 500 s; the E2x2 had been detected afresh at 20:16 to take the flag. In every opening the kernel's debug
lines show the playback endpoint started before the capture endpoint, with "12 URBs submitted for EP 0x1", and never
the line "No URB submission due to implicit fb sync" that marks a playback held back for the capture's first packets
(`endpoint.c`, lines 1598 and 1644 [U20]). No opening slipped: no event, zero run, other event, counter increment or
lost frame on any input. Table 163 sets the run against the two runs without the flag, and Figure 185 shows when their
openings slipped. `scripts_archive/e2x2_rate/slip_playback_first.py` reads the three results files (output and data in
`research_records/e2x2_link/slip_test/linux_playback_first/`).

*Table 163. The slip test on the E2x2 at 192 kHz under Linux with and without the playback-first flag, 14 December;
events merged across inputs as in Section 74.1; shares with Clopper and Pearson's 95 % intervals; times are those at
which the first and the last opening started.*

| Run | Openings | Openings that slipped | Events | Recorded opening-seconds | First event before 2 s | First event before 10 s |
|---|---|---|---|---|---|---|
| Without the flag, openings of 500 s, 01:41 to 10:53 | 64 | 60, 94 % (85 to 98 %) | 94 | 32 000 | 19 | 31 |
| Without the flag, openings of 1200 s, 11:43 to 18:31 | 20 | 20, 100 % (83 to 100 %) | 29 | 24 000 | 2 | 6 |
| Playback first, openings of 500 s, 20:17 to 21:18 | 8 | 0, 0 % (0 to 37 %) | 0 | 4000 | 0 | 0 |

Fisher's exact test puts the chance of 0 of 8 against 60 of 64 at $p = 4.1 \times 10^{-8}$, against 20 of 20 at
$p = 3.2 \times 10^{-7}$ and against both, 80 of 84, at $p = 5.3 \times 10^{-9}$, one-sided. The events tell the same.
If the openings with the flag had slipped at the rate of the run of 500 s, the chance that none of that run's $n$ events
would fall in their time is

$$
P_0 = \left( \frac{T_\mathrm{b}}{T_\mathrm{b} + T_\mathrm{p}} \right)^{n} , \tag{285}
$$

with $T_\mathrm{b}$ and $T_\mathrm{p}$ the opening-seconds recorded without and with the flag. With $n = 94$,
$T_\mathrm{b} = 32\,000$ s and $T_\mathrm{p} = 4000$ s, $P_0 = (32\,000 / 36\,000)^{94} = 1.6 \times 10^{-5}$, where
that rate would have given $94 \times 4000 / 32\,000 = 11.75$ events. The early slips are gone as well: 31 of the 64
openings without the flag slipped within 10 s and none of the 8 with it ($p = 0.008$); within 2 s, 19 of 64 against
none ($p = 0.074$).

![Figure 185](figures/framework_e2x2_playback_first.png)

*Figure 185. The share of the slip test's openings on the E2x2 at 192 kHz under Linux that had slipped by each time
after the streams started, from each opening's first event, for the openings of 500 s and of 1200 s without the
playback-first flag (the latter over their first 500 s) and for the 8 openings with it (Table 163). Script:
`scripts_archive/e2x2_rate/fig_slip_playback_first.py`; data: `research_records/e2x2_link/slip_test/`.*

The flag was not the only change. The E2x2 was detected afresh just before the run, and the records of the runs
without the flag do not say when it had last been detected. The time of day is an unlikely cause: the run came in the
evening, after the run of 1200 s had slipped in every opening up to 18:31, and Section 70.4's openings of 100 s slipped
on the evening of 13 December. A control separates the flag from the fresh detection: the flag removed as Section 75.7
describes, the E2x2 detected afresh the same way, and the same openings; if the slips come back, the flag is the
cause.

With the flag, Linux submits its 12 playback transfers, with nominal packet sizes, when the playback starts, before the
capture has returned a packet. Without it, the playback waits for the capture's first packets and then copies their
sizes (Section 75.2). One explanation would have been that the first capture packets after a start are unusual, so
that the copied playback starts the device's FIFO short. The USB recordings of Section 69.5 rule that out: there the
capture's packets carried 576 or 552 bytes from the first one, and its zero-length packets, 89 and 91 in the two
recordings, all came at the stop with status $-18$, the transfers cancelled
(`research_records/e2x2_link/usbmon/usbmon_series.txt`). What the flag changes in the device is therefore when the
first playback packets arrive, and in what phase to the device's own cycle; how that phase then keeps the FIFO's
margin small for minutes, with the lattice of Section 74.2 and the decay of Section 74.7, the reference code does not
show. The two-hour record of Section 67, opened from the pages with the capture first and the playback seconds later
(Section 74.5), also avoided the start in which the playback waits for the capture's first packets, and it did not
slip either, though by Section 74.7 it had a chance of 0.45 of none at the openings' rate.

The E2x2's complete descriptors, read as root on the Linux computer on 14 December
(`research_records/e2x2_link/usb_descriptors/e2x2_lsusb_v.txt`), add its strings, and these follow XMOS's reference
code entry by entry (Table 164). lib_xua numbers its strings in the order of its string table (`xua_ep0_descriptors.h`,
lines 67 to 341 [U24]): the vendor (1), the serial number (2), the product (3), the names of the two streaming
interfaces and of the two USB terminals (4 to 7), the clock selector (8), the internal clock (9), the DFU interface
(10), the MIDI jacks if it is built with MIDI, then one name per output channel, one per input channel and the mixer's
outputs. When the device starts it writes the vendor's name followed by " Clock Selector", " Internal Clock" and
" DFU" into 8 to 10, and the product's name into 3 to 7 (`xua_endpoint0.c`, lines 307 to 359 [U24]).

*Table 164. The string descriptors of the E2x2 and of the SSL 2+ against the order and the contents of lib_xua 3.5.1's
string table [U24]; the E2x2's as `lsusb -v` read them as root, the SSL 2+'s from the listing in the thread of June
2020 [U23].*

| Index | lib_xua's entry | E2x2 | SSL 2+ |
|---|---|---|---|
| 1 | Vendor | Topping | Solid State Logic |
| 2 | Serial number | None (`iSerial` 0) | None (`iSerial` 0) |
| 3 | Product, also the audio control interface's name | E2x2 | SSL 2+ |
| 4 and 5 | Playback and capture streaming interfaces, the product's name | E2x2 | SSL 2+ |
| 6 and 7 | USB input and output terminals, the product's name | E2x2 | SSL 2+ |
| 8 | Vendor's name and " Clock Selector" | Topping Clock Selector | SSL 2+ Clock Selector |
| 9 | Vendor's name and " Internal Clock" | Topping Internal Clock | SSL 2+ Internal Clock |
| 10 | Vendor's name and " DFU" | Topping DFU | Not in the listing |
| Next, if built with MIDI | MIDI out and MIDI in | None, no MIDI | 11 and 12, not in the listing |
| First output channel | "Analogue 1" in XMOS's generated names | 11, Playback 1 | 13, Output 1 |
| First input channel | "Analogue 1" | 17, Analogue 1 | 17, Input 1 |
| First mixer output | "Mix 1" | None, no mixer | 19, Mix 1 |

The positions follow from the table's order: the E2x2's 6 output channels, 11 to 16, put its first input channel at 17;
the SSL 2+'s MIDI jacks at 11 and 12 put its first output channel at 13, its 4 outputs put its first input channel at 17
and its 2 inputs its first mixer output at 19. Topping changed only the names, its own and the output channels' (from
"Playback 1"); Solid State Logic used the product's name in the clock strings and named its channels "Output" and
"Input". Both keep XMOS's unit numbers and endpoint numbers (Table 161). The unit numbers are the same in XMOS's older
module, sc_usb_audio 6.15.2, as in lib_xua 3.5.1 (`devicedefines.h`, lines 1184 to 1200 [U24]), so they do not date
the firmware. The missing feedback endpoint does, a little: XMOS made implicit feedback the default whenever an input
stream exists in sc_usb_audio 6.13.0 and made the explicit feedback endpoint the default again in lib_xua 3.2.0 [U24],
so the E2x2's and the SSL 2+'s firmware either predate 3.2.0 or turn that endpoint off. lsusb names the E2x2's vendor
ID, 152a, as Thesycon Systemsoftware & Consulting, the maker of its Windows driver (Section 72.5), from the USB ID list.
The Behringer's firmware 1.35 keeps XMOS's unit numbers (clock 40 and 41, feature unit 10; Table 161) but numbers its
product string 2 instead of 3 (bug 215934, comment 62 [U21]) and its endpoints 0x08, 0x88 and 0x84: XMOS's code with a
string table and an endpoint map of its own, on the older XS1 chip (Section 75.10).

What the interfaces built on XMOS's code share in these records is a sensitivity to how the streams start, more than
any problem of the clocks. The E2x2 stops slipping when the playback starts first; the Behringer's periodic stutter
needed the playback started first on top of following the capture (Section 75.8); the GoXLR stayed silent until Linux
prepared its two endpoints in the other order (Section 75.10). XMOS's own change log records fixes at the start of a
stream and at the edges of an underflow, one of them for Linux hosts in particular [U24]: feedback that was wrong until
two start-of-frame tokens had arrived (lib_xua 0.1.0); an output sample counter not reset when a stream started, which
caused playback problems with some Linux hosts, and wrong feedback brought in by sc_usb_audio 6.13 (both 0.1.2);
underflows of the input stream at its start at the highest rate (3.3.0); a zero-length input packet sent on leaving an
underflow (4.0.0); and the input buffer's size and its exit from underflow (4.1.0). Which of these fixes the E2x2's
firmware V1.13 carries is not public.

For the E2x2 this is the first lever that works, pending the control. Which to use is the user's choice:

- The flag kept on the Linux computer, as an option of `snd-usb-audio` in a file under `/etc/modprobe.d`; it acts on
  152a:8752 only, and stays set there until it is removed.
- The program's own start in the order of the pages, the capture first and the playback later. It needs no change to
  the system, but a test of its own: the two-hour record suggests it without showing it.
- A quirk entry for 152a:8752 proposed for Linux, like the Behringer's (Section 75.8), once the control confirms the
  flag.
"""

REF_ANCHOR_LINE_END ="""https://www.musicradar.com/news/guitars/tc-electronic-and-tc-helicon-acquired-by-behringer-owner-620555
"""
REFS = """- [U24] XMOS, lib_xua v3.5.1: `lib_xua/src/core/endpoint0/xua_ep0_descriptors.h`, the string table (lines 67 to
  341: `langID` at line 69, the MIDI jacks from line 106, the first input channel at line 211, the first mixer output at
  line 312) and its contents (`.mixOutStr_1 = "Mix 1"` at line 395);
  https://github.com/xmos/lib_xua/blob/v3.5.1/lib_xua/src/core/endpoint0/xua_ep0_descriptors.h ;
  `lib_xua/src/core/endpoint0/xua_endpoint0.c`, `concatenateAndCopyStrings` and the strings it writes at start
  (lines 307 to 359): https://github.com/xmos/lib_xua/blob/v3.5.1/lib_xua/src/core/endpoint0/xua_endpoint0.c ;
  lib_xua change log, entries of versions 0.1.0, 0.1.2, 3.2.0, 3.3.0, 4.0.0 and 4.1.0 and of sc_usb_audio 6.13.0:
  https://github.com/xmos/lib_xua/blob/v5.5.0/CHANGELOG.rst . XMOS, sc_usb_audio 6.15.2, from a copy published in
  2020 (XMOS's own repository was not found): `module_usb_audio/devicedefines.h`, the endpoint numbers (lines 1110 to
  1146) and the unit numbers (lines 1184 to 1200); `module_usb_audio/endpoint0/descriptors.h`, the clock and DFU
  strings built from the vendor's name (lines 318, 319 and 327); `module_usb_audio/endpoint0/chanstrings.h`, the
  generated channel names ("Analogue 1" at line 11): https://github.com/snawrocki/sc_usb_audio
"""

ROWS = (
    "| `e2x2_rate/slip_playback_first.py` | The slip test's openings with the playback-first flag against the openings "
    "of 500 s and 1200 s without it, read statically (plan Section 75.11): per opening its events, zero runs, other "
    "events, counters, lost frames and the kernel's lines on how the endpoints started; per run the openings that "
    "slipped (Clopper-Pearson) with Fisher's exact test against each run without the flag and both; the first events "
    "before 2 and 10 s; the conditional binomial test of Eq. 285. Arguments: `FLAG=FILE BASE500=FILE BASE1200=FILE`, "
    "`--json OUT`. | `../research_records/e2x2_link/slip_test/linux_playback_first/analysis.txt` and `analysis.json` "
    "(plan Table 163) |\n"
    "| `e2x2_rate/fig_slip_playback_first.py` | Figure 185 of plan Section 75.11: the share of openings that had slipped "
    "by each time after the streams started, for the openings of 500 s and 1200 s without the flag and the 8 with it. "
    "Arguments: the three results files and `analysis.json`. | `framework_e2x2_playback_first` |\n"
    "| `e2x2_rate/notes_playback_first_result.py` | Adds plan Section 75.11 (the playback-first run without a slip, "
    "Table 163, Eq. 285, Figure 185, the control; the E2x2's strings against XMOS's reference code, Table 164; the start "
    "of the streams as what the XMOS-based interfaces share; the levers as cases), reference U24, and these rows. "
    "Argument: the repository's root. | Historical |\n"
    "| `../research_records/e2x2_link/slip_test/linux_playback_first/` | The playback-first run as recorded, 8 openings "
    "of 500 s with the kernel's debug lines, and the output of `slip_playback_first.py`. | Plan Section 75.11 |\n"
    "| `../research_records/e2x2_link/usb_descriptors/` | The E2x2's descriptors as `lsusb -v -d 152a:8752` prints them "
    "when run as root, strings included; the E2x2 reports no serial number. | Plan Section 75.11 |\n"
)


def eol(path):
    """The file's own line ending, kept on writing."""
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    p_eol, a_eol = eol(plan), eol(archive)
    if "### 75.11 " in p:
        sys.exit("Section 75.11 is already there")
    for what, old in (("Section 75.10's end", END_7510), ("reference U23's end", REF_ANCHOR_LINE_END)):
        if p.count(old) != 1:
            sys.exit(f"{what}: anchor found {p.count(old)} times")
    for tag in (r"\tag{285}", "*Table 163.", "*Table 164.", "*Figure 185.", "[U24]"):
        if tag in p:
            sys.exit(f"{tag} is already in the plan")
    rest = p[p.index(END_7510) + len(END_7510):]
    if rest and not rest.lstrip("\n").startswith("## 76."):
        sys.exit("Section 75.10 is followed by something other than Section 76")
    row_anchor = "| `e2x2_rate/notes_xmos_marking_read.py` |"
    if a.count(row_anchor) != 1:
        sys.exit("archive anchor (the marking script's row) not found once; run notes_xmos_marking_read.py first")
    p = p.replace(END_7510, END_7510 + SECTION)
    p = p.replace(REF_ANCHOR_LINE_END, REF_ANCHOR_LINE_END + REFS)
    j = a.index("\n", a.index(row_anchor)) + 1
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a[:j] + ROWS + a[j:], encoding="utf-8", newline=a_eol)
    print("Section 75.11 added; reference U24 added; archive rows added")


if __name__ == "__main__":
    main()
