"""Adds plan Section 75.14 (what the playback-first flag was made for, from the kernel's history; everything it changes,
from the code; what the E2x2 can feel of it; the hints in XMOS's reference firmware; where the fault lies, the USB
signal included; Figure 191), corrects three statements of Section 75.2 (a zero in the copied sizes gives the nominal
size, not none; the host keeps two to four transfers queued without the flag; the Behringer change credits implicit
feedback, not the flag, with ending the stutter) and one of Section 75.6, adds references [U25] and [U26] after
[U24], and adds the archive rows of fig_playback_first_start.py and of this script.

    python notes_playback_first_mechanism.py REPO_ROOT

Every anchor must occur exactly once; the script stops without writing anything otherwise. The plan and the archive
index keep their own line endings (CRLF in a Windows checkout with autocrlf, LF otherwise)."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

END_7513 = """were submitted at once did not slip at all: the runs point to the flag's immediate submission, not to the order in
which the two streams start, as what stops the later slips.
"""

SECTION = r"""
### 75.14 The playback-first flag was made for streams that would not start, and changes only how the playback begins

The flag removed the later slips (Sections 75.11 and 75.12) and the engine's capture-first start did not (Section
75.13). This section reads the kernel's history and code to see what the flag was made for and everything it changes,
and XMOS's reference firmware for what in the device could depend on that. The kernel's changes and code are listed as
[U25], the firmware's files as [U26].

**What the flag was made for.** Four changes of the kernel built it, and none credits it with ending slips or stutter:

- T. Iwai's change ebe8dc5afb39 of 14 April 2021 added it, as `playback_first`, for BOSS interfaces. Their capture
  stream would not start until the playback ran, while the implicit-feedback playback waited for the capture's first
  transfers, so neither started; M. Oliphant had found that these interfaces work when the playback starts without that
  wait and takes its sizes from the capture afterwards.
- Change fd9db1058c6c of 19 April 2021 set it for Pioneer DJ interfaces, where a test playback stalled the same way.
- Change 019c7f912ca9 of 29 July 2021 moved it into `quirk_flags`, the set of flags that the module option of the same
  name (Section 75.7) can write.
- Change ae8b1631 of 24 June 2022 set it, with `QUIRK_FLAG_GENERIC_IMPLICIT_FB`, for Behringer's UMC204HD and UMC404HD
  (the UMC202HD has the same entry in v7.0). Its message credits the implicit feedback with ending their stutter and the
  playback-first flag with letting a playback start without a capture. Section 75.2 had read it as crediting the flag;
  the E2x2 already runs with implicit feedback, so for it only the flag's half is new (Section 75.8).

**What it changes in the kernel.** The flag is read in one place, `snd_usb_endpoint_start` (`sound/usb/endpoint.c`,
lines 1596 to 1600 [U25]): whether the playback's transfers are submitted when its endpoint starts. Everything else
follows from that branch (Figure 191):

- The start. The playback's endpoints start when the playback is prepared, its data endpoint first and then the capture
  endpoint as the source of its sizes (`pcm.c`, lines 711 to 714, 291 and 300). With the flag, all 12 transfers of 8
  packets are filled and submitted then, just before the capture's, and the host controller starts both streams on the
  same 1 ms frame, or the capture one later, since it starts a transfer on an empty ring at the next frame at least its
  scheduling threshold plus 10 microframes ahead (Section 75.3 [U18]). Without the flag the transfers wait in a list;
  the first is queued when the first capture transfer completes, after 8 microframes, and starts on the frame that rule
  gives, 3 ms after the capture's first packet for a threshold of up to six microframes and 4 ms for a larger one.
- The sizes. With the flag, the first 96 packets carry the nominal 24 frames, from the nominal rate
  (`synced_next_packet_size`); afterwards each playback transfer that completes is refilled with the sizes of the
  oldest capture transfer waiting, about 12 transfers back. Without it, the sizes are copied from the first packet on,
  3 or 4 transfers back. A capture packet of no frames, or with an error status, leaves a zero in the copy, and a zero
  makes the playback packet fall back to the nominal size (lines 222 to 233), not to no frames as Section 75.2 had it.
- The queue. With the flag, about 12 transfers, 12 ms, stay queued ahead of the bus, since each one that completes is
  replaced; without it, two to four, 2 to 4 ms.

![Figure 191](figures/framework_e2x2_playback_first_start.png)

*Figure 191. The first 5.5 ms of the E2x2's two streams at 192 kHz under Linux with the playback-first flag cleared
and set, drawn from the kernel's and the host controller's rules (Section 75.14), not recorded: each box is one packet,
one microframe of 125 µs, and the shading changes every transfer of 8 packets. With the flag cleared, the first
playback transfer is queued when the first capture transfer completes (arrow) and starts 3 ms after the capture's first
packet for a controller threshold of up to six microframes, 4 ms for a larger one; with the flag set, 12 transfers of
24-frame packets start with the capture. Script: `scripts_archive/e2x2_rate/fig_playback_first_start.py`.*

The E2x2 receives the same requests in the same order in both cases: the rate, the capture's interface 2:1, the
playback's interface 1:1 and then the starts, as the kernel's lines of the flag's run and of the control show line for
line; the only difference is "12 URBs submitted for EP 0x1" against "No URB submission due to implicit fb sync". The
capture-first start of Section 75.13 moved the capture's start earlier, but the playback's first packet still came 2
or 3 ms after a capture transfer had completed, and those openings slipped as before.

**What the E2x2 can feel of it.** The queue matters only to a host that falls behind, and a late host would leave at
least ten packets out, while every sample the host sent reached the converters (Section 75.3). The lag of the copies
moves the playback FIFO's level by about one frame (Section 75.5). What remains is the start: when the first playback
packets reach the device relative to its capture stream, and their sizes.

**What XMOS's reference firmware suggests.** lib_xua's playback FIFO does not depend on the capture stream once it
runs, but three things in it point at the start [U26]:

- The start sets the margin for the whole stream. The FIFO plays silence until it holds one packet of the largest size,
  `OUT_BUFFER_PREFILL` (`decouple.xc` v3.5.1, line 253), then reads a frame at each sample and moves on at each
  packet's end, declaring an underflow if no packet has arrived (line 639). The copied sizes keep its level, and an
  underflow returns it to the prefill (Sections 75.4 and 75.5). A start that leaves more margin therefore protects a
  whole opening, as the flag's start did, and a slip does not protect what follows, as Section 74.6 found.
- The prefill counts bytes. The largest packet is 604 bytes with its length word, 25 frames of 6 channels of 4 bytes
  and 4 (lines 28 and 39); two packets of 24 frames, 580 bytes each, pass it, and so does one of 25. XMOS's own test of
  this FIFO feeds packets of the nominal size plus or minus one frame (lib_xua v5.5.0, `test_decouple_out_underflow`,
  line 104). After a prefill with two packets the converters have about one packet of margin, after one of 25 frames
  almost none. With the flag, Linux's first 96 packets have exactly 24 frames. Without it, they copy the device's
  first capture packets, which lib_xua sends as zeros of the nominal 24 frames (`SetupZerosSendBuffer`, lines 654 to
  683, with `GetADCCounts` giving 23, 24 and 25 at 192 kHz) and then at a rate it has measured over 16 ms before the
  host may stream (`ep_buffer.xc`, lines 427 to 442). In the reference firmware the two starts are therefore alike.
- The start is where lib_xua kept changing. Its change log fixes an output sample counter reset at stream start that
  "caused playback issues on some Linux based hosts" (0.1.2), an intermittent underflow at the highest rate on input
  stream start (3.3.0) and a zero-length capture packet sent on leaving underflow (4.0.0; in v3.5.1
  `SetupZerosSendBuffer` sets the first packet's size to 0, lines 662 and 663); it changed the capture buffer and the
  condition for leaving underflow (4.1.0), and v5.5.0 has buffers of five packets instead of four with the same
  prefill (`xua_buffer.h`, lines 147 and 158). The E2x2 runs at the reference's highest rate, 192 kHz, and its
  firmware predates 3.2.0 or departs from the reference there (Section 75.11), so it may lack all of these. A
  zero-length capture packet would not upset Linux's playback, which replaces a zero by the nominal size.

**What follows.** Whatever the flag does acts at the start: its openings never had an underflow, so the state they
began in lasted 500 s. Without the flag the openings slip again after a refill, so neither their start nor a refill
leaves enough margin at the lattice's worst phase. In lib_xua v3.5.1 the flag's start would fill the FIFO with two
packets of 24 frames, as a refill does, and could not differ from it. The E2x2's firmware must therefore start its
playback differently from the reference, in a way that favours playback packets arriving with the capture's over
packets that follow them by 2 or 3 ms. That is an inference; the firmware is not public. A USB recording of the first
50 ms of openings with and without the flag (usbmon, Section 75.6) would show what the device receives at the start in
each case.

**Where the fault lies.** Not in the USB signal. A packet damaged on the cable is dropped where it arrives, so its 24
frames would be missing, while the slips keep every sample and add two packets of silence (Section 75.3). The driver
logs capture packets that arrive with an error status ("frame %d active", `pcm.c`, lines 1335 to 1338 [U25]), and with
its debug messages on, the 24 openings of the flag's run, the control and the sequenced start, about 96 million capture
packets, logged none. The slips fall on a lattice set by the device's clock against the bus and counted from the
stream's start (Section 74.2), where damage on a cable would come at random times; and the flag's run and the control,
on the same evening with the same cable, ports and device, differed only in how the playback started and slipped in 0
and 8 of their 8 openings. Not in the silicon either: the same chip plays 500 s without a slip when the playback
starts first, and rarely slips under Windows (Section 72). Most likely in the firmware: the device inserts the silence
while every packet of the host arrives on time, and whether it does depends on how the host's first playback packets
arrive, which a robust playback buffer should not care about; lib_xua's history shows weaknesses of this kind fixed
after the version the E2x2's firmware is likely built on. Linux works as designed: copying the capture's sizes, and
waiting for the capture's first packets to have sizes to copy, is a legitimate reading of implicit feedback that most
devices run with. Linux is, however, where a remedy is at hand, as it was for the Behringer interfaces (Section 75.8):
the flag set now, and an entry for 152a:8752 in the kernel's quirk table for good. A firmware from Topping built on a
newer lib_xua would remove the cause.
"""

OLD_752 = """For each capture transfer that completes, Linux prepares a playback transfer whose packets carry as many frames as the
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
"""

NEW_752 = """For each capture transfer that completes, Linux prepares a playback transfer whose packets carry as many frames as the
capture packets did (`sound/usb/endpoint.c`, `snd_usb_handle_sync_urb`, line 1813 [U8]; a capture packet with an
error status, or of no frames, leaves a zero there, line 1816, and a zero gives the playback packet the nominal size,
lines 222 to 233 [U25]). The transfers hold 8 packets, 1 ms, and there are 12 of them (lines 1196 to 1202). At the
start no playback transfer goes out until the first capture transfer has come back (lines 1596 to 1600), and afterwards
each playback transfer is queued when a capture transfer completes, so the host keeps two to four transfers of
playback, 2 to 4 ms, queued ahead of the bus (Section 75.14). The flag `QUIRK_FLAG_PLAYBACK_FIRST` changes both: with
it all 12 playback transfers go out at the start with the nominal sizes (the loop from line 1603), before any capture
packet has returned, and about 12 ms of playback stays queued. Linux sets the flag itself for Roland, BOSS and Pioneer
interfaces (`implicit.c`, lines 171, 320 and 344) and for Behringer's UMC202HD, UMC204HD and UMC404HD (`quirks.c`,
lines 2300 to 2305), whose change credits the implicit feedback it turns on, not this flag, with ending their stutter
[U19, U25]; it does not set it for the E2x2.
"""

OLD_756 = "(about 12 ms instead of about one\n  transfer), as the Behringer workaround does;"
NEW_756 = "(about 12 ms instead of two to four\n  transfers), as the Behringer workaround does;"

END_U24 = """  generated channel names ("Analogue 1" at line 11): https://github.com/snawrocki/sc_usb_audio
"""
REFS = r"""- [U25] The kernel's changes that built the playback-first flag, all by T. Iwai: "ALSA: usb-audio: Apply implicit
  feedback mode for BOSS devices", commit ebe8dc5afb39, 14 April 2021, reported and tested by M. Oliphant,
  https://github.com/torvalds/linux/commit/ebe8dc5afb3912e2d4f5c62cf7c492a13143a77a ; "ALSA: usb-audio: Re-apply
  implicit feedback mode to Pioneer devices", commit fd9db1058c6c, 19 April 2021,
  https://github.com/torvalds/linux/commit/fd9db1058c6c2a8c02f00707b26c4647d95e6acc ; "ALSA: usb-audio: Move
  playback_first flag into quirk_flags", commit 019c7f912ca9, 29 July 2021,
  https://github.com/torvalds/linux/commit/019c7f912ca947c80b9b6f090fee90f90e1be9c8 ; "ALSA: usb-audio: Workarounds
  for Behringer UMC 204/404 HD", commit ae8b1631, 24 June 2022, its message,
  https://github.com/torvalds/linux/commit/ae8b1631561a3634cc09d0c62bbdd938eade05ec . Linux v7.0,
  `sound/usb/endpoint.c`: `synced_next_packet_size` (lines 163 to 180), `snd_usb_endpoint_next_packet_size` with the
  fall-back from a zero (lines 216 to 234), `snd_usb_queue_pending_output_urbs` (from line 466), the refill when a
  playback transfer completes (line 569), `snd_usb_endpoint_start` (from line 1556; the flag at lines 1596 to 1600,
  the transfers submitted from line 1603, the rest to the ready list at lines 1647 to 1651), `snd_usb_handle_sync_urb`
  (from line 1749); `sound/usb/pcm.c`: `start_endpoints` (from line 283; the data endpoint at line 291, the source of
  sizes at line 300), the playback's endpoints started at prepare (lines 711 to 714), the debug message for a capture
  packet with an error status (lines 1335 to 1338); `sound/usb/card.h`, `MAX_URBS` 12 (line 8).
  https://github.com/torvalds/linux/blob/v7.0/sound/usb/endpoint.c ;
  https://github.com/torvalds/linux/blob/v7.0/sound/usb/pcm.c
- [U26] XMOS, lib_xua v3.5.1: `lib_xua/src/core/buffer/decouple/decouple.xc`, the packet and buffer sizes (lines 28
  to 58), the playback's prefill (lines 236 to 256), the end of a playback packet and the underflow (lines 618 to
  647), `SetupZerosSendBuffer` (lines 654 to 683), the playback packets taken in and short ones ignored (from line
  966), the capture's exit from underflow (lines 1044 to 1057); `lib_xua/src/core/buffer/decouple/get_adc_counts.c`,
  `GetADCCounts`; `lib_xua/src/core/buffer/ep/ep_buffer.xc`, the rate reset at a change of rate (lines 427 to 442):
  https://github.com/xmos/lib_xua/tree/v3.5.1/lib_xua/src/core/buffer . lib_xua v5.5.0: `lib_xua/api/xua_buffer.h`
  (lines 135 to 158), `lib_xua/src/core/buffer/decouple/decouple.xc` (`SetupZerosSendBuffer`, lines 643 and 644),
  `tests/xua_sim_tests/test_decouple_out_underflow/src/main.xc` (line 104): https://github.com/xmos/lib_xua/tree/v5.5.0 ;
  lib_xua change log, entries of versions 0.1.2, 3.3.0, 4.0.0 and 4.1.0:
  https://github.com/xmos/lib_xua/blob/v5.5.0/CHANGELOG.rst
"""

ANCHOR_ROW = "| `e2x2_rate/notes_sequenced_full_run.py` |"
ROWS = (
    "| `e2x2_rate/fig_playback_first_start.py` | Figure 191 of plan Section 75.14: the first 5.5 ms of the E2x2's two "
    "streams at 192 kHz under Linux with the playback-first flag cleared and set, drawn from the kernel's and the host "
    "controller's rules (each box a packet, shading by transfer of 8 packets). No arguments. | "
    "`framework_e2x2_playback_first_start` |\n"
    "| `e2x2_rate/notes_playback_first_mechanism.py` | Adds plan Section 75.14 (what the playback-first flag was made "
    "for, from the kernel's changes; everything it changes, from the code; what the E2x2 can feel of it; the hints in "
    "XMOS's reference firmware; where the fault lies, the USB signal included; Figure 191), corrects three statements "
    "of Section 75.2 and one of Section 75.6, adds references [U25] and [U26], and adds this row and that of "
    "`fig_playback_first_start.py`. Argument: the repository's root. | Historical |\n")


def eol(path):
    """The file's own line ending, kept on writing."""
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def once(text, old, what):
    if text.count(old) != 1:
        sys.exit(f"{what}: found {text.count(old)} times")


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    p_eol, a_eol = eol(plan), eol(archive)
    if "### 75.14 " in p or "[U25]" in p:
        sys.exit("Section 75.14 or reference [U25] is already there")
    for old, what in ((END_7513, "the end of Section 75.13"), (OLD_752, "Section 75.2's paragraph"),
                      (OLD_756, "Section 75.6's queue"), (END_U24, "the end of reference [U24]")):
        once(p, old, what)
    if not p[p.index(END_7513) + len(END_7513):].lstrip("\n").startswith("## 76."):
        sys.exit("Section 75.13 is followed by something other than Section 76")
    if not p[p.index(END_U24) + len(END_U24):].lstrip("\n").startswith("## 73."):
        sys.exit("reference [U24] is followed by something other than Section 73")
    once(a, ANCHOR_ROW, "the archive row of notes_sequenced_full_run.py")
    longest = max(len(line) for t in (SECTION, NEW_752, REFS) for line in t.splitlines()
                  if not line.startswith(("|", "![", "  https://")) and "https://" not in line)
    if longest > 120:
        sys.exit(f"a line of the new text has {longest} characters")
    p = p.replace(END_7513, END_7513 + SECTION).replace(OLD_752, NEW_752).replace(OLD_756, NEW_756)
    p = p.replace(END_U24, END_U24 + REFS)
    j = a.index("\n", a.index(ANCHOR_ROW)) + 1
    a = a[:j] + ROWS + a[j:]
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a, encoding="utf-8", newline=a_eol)
    print(f"Section 75.14 added, Sections 75.2 and 75.6 corrected, references [U25] and [U26] added (longest prose "
          f"line {longest}); two archive rows added")


if __name__ == "__main__":
    main()
