"""Adds plan Section 75 (how the E2x2's samples cross USB, from the reference code of Linux's USB audio driver and of
XMOS's lib_xua, and where the playback slip can come from) at the end of the plan, references U17 to U19 after U16, and
the archive row of this script.

    python notes_usb_path.py REPO_ROOT

Each anchor must occur exactly once; the script stops without writing anything otherwise."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

END = r"""3.40 \times 10^{-3} \times e^{-900/415} \times 3600 = 1.4$ slips in the following hour, and fewer later if the decay
continues.
"""

SECTION = r"""
## 75. How the E2x2's samples cross USB, and where its playback slip can come from

The slips of Sections 69 to 74 are silence that the E2x2 inserts into its playback, at fixed times after the streams
start and far more often under Linux than under Windows. Explaining them, and finding a way to avoid them, needs a
picture of how a USB audio interface moves samples between the program and its converters. This section builds that
picture from the reference code of the two ends, Linux's USB audio driver and XMOS's reference firmware for its USB
audio chips, and marks where the E2x2's own firmware, which is not public, may differ. It is a first step; the
observations of Section 75.6 test it.

### 75.1 One packet each way every 125 µs, on two clocks that are not the same

A high-speed USB host controller divides time into microframes of 125 µs and serves every isochronous endpoint once in
each, without retries [U4]. The E2x2 has two such endpoints: 0x01 carries the playback from the host, 0x81 the capture
to it. At 192 kHz a packet holds 24 frames (Eq. 253) of 6 channels in 4-byte containers, $24 \times 6 \times 4 = 576$
bytes, and now and then 23 frames, 552 bytes (Section 69.5).

The two ends do not share a clock. The host controller's crystal sets the microframes and the E2x2's own crystal its
converters' sample rate, and the two differ by some parts per million. The capture of Section 69.5 held
$n_{23} = 62$ packets of 23 frames among $n_\mathrm{packets} = 281\,056$, so the converters made on average
$24 - n_{23}/n_\mathrm{packets} = 24 - 62/281\,056 = 23.99978$ frames per microframe, 9.2 ppm fewer than 24 (Eq. 266).
How many frames each playback packet carries must follow the converters' rate, or the device runs out of samples or
overflows, and USB audio leaves that to the endpoints' synchronization type. The E2x2 declares its playback endpoint
asynchronous, so its own clock rules, and its capture endpoint an "implicit feedback data endpoint": the host is to
read the converters' rate from the capture packets. Linux recognises that declaration (`sound/usb/implicit.c`,
`add_generic_uac2_implicit_fb`, lines 111 to 131, the test at line 130 [U19]) and drives the playback from the
capture endpoint, which `/proc/asound/E2x2/stream0` reports as "Implicit Feedback Mode: Yes".

### 75.2 The device sizes its capture packets from a measured rate, and Linux copies the sizes into its playback

XMOS's reference firmware, lib_xua, measures the converters' rate against the microframes. At every start of a
microframe it reads how many master-clock cycles have passed (`ep_buffer.xc`, line 557 [U17]), and every 128
microframes, 16 ms, it turns their sum into `g_speed`, frames per microframe as a fixed-point number with 16
fractional bits, carrying the remainder of the division into the next 16 ms (lines 673 to 695). Each capture packet's
size then comes from that rate rather than from a count of the samples captured in the microframe: a fractional
accumulator adds `g_speed` once per packet and its integer part is the packet's frame count (`decouple.xc`, lines 553
to 558 [U7]), and the packet is filled with that many samples from the ADC. A capture FIFO of four packets takes up the
difference between the packets' rhythm and the ADC's, and since the remainder is carried, the sizes add up over many
windows to the frames the converters really produced.

For each capture transfer that completes, Linux prepares a playback transfer whose packets carry as many frames as the
capture packets did (`sound/usb/endpoint.c`, `snd_usb_handle_sync_urb`, line 1813 [U8]; a capture packet with an
error status gives a playback packet of no frames, line 1816). The transfers hold 8 packets, 1 ms, and there are 12 of
them (lines 1196 to 1202). At the start no playback transfer goes out until the first capture transfer has come back
(lines 1596 to 1600), and afterwards each playback transfer goes out when a capture transfer completes, so the host
keeps about one transfer of playback queued ahead of the bus. The flag `QUIRK_FLAG_PLAYBACK_FIRST` changes both: with
it all 12 playback transfers go out at the start with the nominal sizes (the loop from line 1603), before any capture
packet has returned, and about 12 ms of playback stays queued. Linux sets the flag itself for Roland, BOSS and Pioneer
interfaces (`implicit.c`, lines 171, 320 and 344) and for Behringer's UMC202HD, UMC204HD and UMC404HD (`quirks.c`,
lines 2300 to 2305), whose change describes the workaround as one that "seems fixing the stuttering" [U19]; it does not
set it for the E2x2.

### 75.3 A host that falls behind would leave ten packets out, so the two-packet slip is the device's own

If the host submitted a playback transfer too late, the host controller's ring for that endpoint would run empty. The
next transfer is then not placed right after the last one but at the current microframe plus the controller's
scheduling threshold plus `XHCI_CFC_DELAY`, 10 microframes, rounded up to the next 1 ms frame
(`drivers/usb/host/xhci-ring.c`, lines 4307 to 4322; `xhci.h`, line 1695 [U18]). The device would then go without
playback for at least 10 microframes, $10 \times 24 = 240$ frames at 192 kHz, and the slip would be ten packets or
more. The slips are two packets, sometimes three or four (Section 74.7), and every sample the host sent reached the
converters (Section 69.5). The slip therefore happens inside the device while the host's packets arrive on time.

### 75.4 The device's playback FIFO keeps about one packet of margin, and an underflow costs two packets

The reference firmware keeps the playback in a FIFO of four packets of the largest size, 604 bytes with its length
word at 192 kHz (Eq. 261; `decouple.xc`, line 46). It starts playing, and resumes after an underflow, only when the
FIFO holds at least one packet of the largest size, `OUT_BUFFER_PREFILL` (line 57; lines 236 to 256). A packet of 24
frames takes 580 bytes, so the FIFO must hold two packets before the converters get anything but silence. It declares
an underflow when, at the end of a packet, the read pointer has reached the write pointer (line 639).

After a start the FIFO therefore holds between one and two packets: one arrives every microframe and one is played
every microframe, and each packet is in the FIFO about one packet, 125 µs, before the converters need it. When that
margin is gone, the device plays silence until two packets have arrived, $2 \times 24 = 48$ frames or
$48 / 192\,000 = 250$ µs: the slips of Section 70.4, with every sample of the host kept and played later. When the FIFO
fills up instead, to less than one largest packet of free space, the device stops taking packets until half the FIFO
is free (lines 983 to 1024) and loses what the host sends meanwhile; no opening has shown such a step backwards.

An underflow returns the FIFO to the state of a start, two packets in hand, rather than adding two packets to what it
held, because the FIFO was empty when the silence began. That fits Section 74.6, where openings that slipped in their
first seconds slipped later as often as those that did not.

### 75.5 What the reference code leaves unexplained

- Copying the sizes packet by packet keeps the FIFO's level constant: the host sends what the device measured its
  converters to use, and the level moves only by about one frame as the packets of 23 frames come. The two-hour
  record of Section 67 confirms it for the E2x2: its phases moved by at most 6.95 µrad over 2.15 h, which Eq. (255)
  turns into $6.95 \times 10^{-6} \times 192\,000 / (2\pi \times 1000) = 2.1 \times 10^{-4}$ frames, so the delay
  through the FIFO did not drift. A rate measured against another clock than the converters', which lib_xua offers
  as `FB_USE_REF_CLOCK` (the chip's 100 MHz reference instead of the master clock, `ep_buffer.xc` lines 553 to 557),
  would make the level drift and is therefore not at work in that record.
- With a constant level, nothing in the reference code has the period of the lattice,
  $T = 125\ \mu\mathrm{s} / \delta$ (Eq. 265), the time in which the converters' clock falls one whole packet behind
  the microframes. A step of the E2x2's firmware that runs on a fixed grid of its own clock, such as a block of 24
  frames taken at once from the FIFO, would see its margin go through one packet once per $T$ and come closest to
  zero at one phase of that cycle. Whether the E2x2's firmware has such a step is not public; this is an inference.
- Why the slips thin out over the first minutes of an opening (Section 74.7) does not follow from the reference code
  either: with the level constant, the margin at the closest phase is the same in every cycle.
- Why Windows rarely slips: Topping's Windows driver is Thesycon's and closed. It takes the capture stream as the
  clock reference (Section 72.5), but whether it copies the sizes packet by packet, how much playback it queues ahead
  and which stream it starts first is not published.

lib_xua's own history records start-up problems of this family: "Output sample counter reset on stream start. Caused
playback issues on some Linux based hosts" (version 0.1.2), "Intermittent underflow at MAX_FREQ on input stream start
due to insufficient packet buffering" (3.3.0) and "Input stream sending an erroneous zero-length packet when exiting
underflow state" (4.0.0) [U17]. Which lib_xua version, if any, the E2x2's firmware V1.13 is built on is not public.

### 75.6 Observations that would tell, and a first lever on Linux

Which of these to make, and in what order, is the user's choice:

- Linux with the playback started first: the option `quirk_flags=152a:8752:playback_first` of the module
  `snd-usb-audio` (Section 72.5, [U12]), loaded again with it while the E2x2 is unplugged, then the slip test as in
  Section 74. It changes the start (playback before capture) and the host's queue (about 12 ms instead of about one
  transfer), as the Behringer workaround does; a lower rate of slips, or a moved lattice, would point at the start.
- A USB recording under Linux (usbmon [U11]) of one opening of 1200 s, keeping each playback transfer's start frame
  and each packet's status from the completion events: it shows whether any playback packet missed its microframe at
  a slip, measures the packets of 23 frames per second on the same day ($\delta$ and $T$ by Eqs. 265 and 266), and
  gives the phase of the 23-frame pattern at each slip.
- A USB recording under Windows with USBPcap, a capture driver for Windows that the user would install, read with
  Wireshark: how Thesycon's driver sizes its playback packets against the capture packets, which stream it starts
  first, and how much playback reaches the device before the capture starts.
- Openings at 48 kHz under Linux: by Eq. (265) the lattice keeps a period near 11.5 s if it comes from the clock
  offset, while a cause tied to frames would change it.
"""

REF_ANCHOR = """  2023-10-01: https://web.archive.org/web/20231001143657/https://support.allen-heath.com/hc/en-gb/articles/4403658837009-General-Windows-USB-Audio-Drivers-understanding-and-troubleshooting-
"""
REFS = """- [U17] XMOS, lib_xua v3.5.1, `lib_xua/src/core/buffer/ep/ep_buffer.xc`: the start-of-frame handler, the
  master-clock count at line 557, `g_speed` every 128 start-of-frame tokens with the remainder carried at lines 673 to
  695, `FB_USE_REF_CLOCK` at lines 553 to 557 and 574 to 633.
  https://github.com/xmos/lib_xua/blob/v3.5.1/lib_xua/src/core/buffer/ep/ep_buffer.xc ; lib_xua change log, entries
  of versions 0.1.2, 3.3.0 and 4.0.0: https://github.com/xmos/lib_xua/blob/v5.5.0/CHANGELOG.rst
- [U18] Linux v7.0, `drivers/usb/host/xhci-ring.c`, `xhci_queue_isoc_tx_prepare`: a transfer continues a running ring
  at the next frame ID (lines 4307 to 4309), otherwise it starts at the current microframe plus the scheduling
  threshold plus `XHCI_CFC_DELAY`, rounded up to a frame (lines 4319 to 4322); `drivers/usb/host/xhci.h`, line 1695,
  `XHCI_CFC_DELAY` 10. https://github.com/torvalds/linux/blob/v7.0/drivers/usb/host/xhci-ring.c
- [U19] Linux v7.0, `sound/usb/implicit.c`: `add_generic_uac2_implicit_fb` (lines 111 to 131) and the cases that set
  `QUIRK_FLAG_PLAYBACK_FIRST` (lines 171, 320 and 344); `sound/usb/quirks.c`, lines 2300 to 2305 (Behringer UMC202HD,
  UMC204HD, UMC404HD). T. Iwai, "ALSA: usb-audio: Workarounds for Behringer UMC 204/404 HD", commit ae8b1631 (Linux
  5.19-rc6, 2022): https://lore.kernel.org/all/20220624101132.14528-1-tiwai@suse.de/T/
"""

ROW = ("| `e2x2_rate/notes_usb_path.py` | Adds plan Section 75 (how the E2x2's samples cross USB, read from Linux's "
       "USB audio driver, the xHCI driver and XMOS's lib_xua: the capture packets' sizes from a measured rate, the "
       "playback packets' sizes copied from them, the host's queue, the device's playback FIFO and the size of a slip, "
       "what the code leaves unexplained and the observations that would tell), references U17 to U19, and this row. "
       "Argument: the repository's root. | Historical |\n")


def eol(path):
    """The file's own line ending, kept on writing: CRLF in a Windows checkout with autocrlf, LF otherwise."""
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    p_eol, a_eol = eol(plan), eol(archive)
    if "\n## 75. " in p:
        sys.exit("Section 75 is already there")
    for what, old in (("the plan's end", END), ("reference U16", REF_ANCHOR)):
        if p.count(old) != 1:
            sys.exit(f"{what}: anchor found {p.count(old)} times")
    if not p.endswith(END):
        sys.exit("Section 74.7 no longer ends the plan")
    row_anchor = "| `e2x2_rate/notes_slip_decay.py` |"
    if a.count(row_anchor) != 1:
        sys.exit("archive anchor not found once")
    p = p.replace(REF_ANCHOR, REF_ANCHOR + REFS)
    p = p + SECTION
    j = a.index("\n", a.index(row_anchor)) + 1
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a[:j] + ROW + a[j:], encoding="utf-8", newline=a_eol)
    print("Section 75 added; references U17 to U19 added; archive row added")


if __name__ == "__main__":
    main()
