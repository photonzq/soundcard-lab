"""Adds plan Section 72.5 to framework_plan.md (what the E2x2's firmware does when its playback runs dry, and how the
Linux and Windows drivers feed it; Eq. (261)) and the references [U5] to [U12]. Section 72.5 goes in front of
"## References", which must follow Section 72.4; the references are appended after [U4], the last entry.

    python notes_slip_driver.py <framework_plan.md>"""
import sys
from pathlib import Path

SECTION = r"""
### 72.5 What the device does when its playback runs dry, and how the two drivers feed it

The slips of Section 70.4 have one size, about two packets, and leave every frame of the host's signal in place; the
three steps under Windows do not look like them. The USB controller of the E2x2 and the two hosts' drivers explain a
part of that.

Topping names the E2x2's USB controller only as an XMOS chip [U5]; no part number or photo of the board is published.
The device reports `bcdDevice` 1.13, the firmware version V1.13 that toppingctl's notes give for the E2x2 [U1], and
its vendor ID 152a is Thesycon's [U9]. In an XMOS chip the USB audio buffering is firmware: the chip's USB PHY hands
its data to software through ports [U6]. XMOS's reference firmware for USB audio, lib_xua [U7], keeps the host's
playback in a FIFO of four packets of the largest size. When its read pointer reaches its write pointer it declares an
underflow and sends silent samples to the converters, and it leaves the underflow only when the FIFO again holds one
packet of the largest size; it keeps taking in the host's packets throughout, so the silence is inserted and nothing
of the host's signal is lost. The largest packet the FIFO stores, with its 4-byte length word, is

$$
B_\mathrm{max} = \left( \frac{f_s}{8000\ \mathrm{s^{-1}}} + 1 \right) N_\mathrm{ch} \, b + 4 , \tag{261}
$$

with $f_s$ the sampling rate, $N_\mathrm{ch}$ the channels and $b$ the bytes per sample. For the E2x2 at 192 kHz,
$N_\mathrm{ch} = 6$ and $b = 4$ (Section 65.1), so $B_\mathrm{max} = (24 + 1) \times 6 \times 4 + 4 = 604$ bytes,
while a packet of 24 frames stores $24 \times 6 \times 4 + 4 = 580$ bytes. Two packets must therefore arrive before
playback resumes, and the inserted silence lasts about two packets, 48 frames: the 45 to 49 frames of every Linux
slip, each with a run of exact zeros on the digital loop as long as its step (Section 70.4), while the host's packets
ran on unbroken (Section 69.5). The same rule leaves between about one and two packets in the FIFO once playback
runs, a margin of about one packet, 125 µs. Whether Topping's closed firmware keeps this code is not documented; its
implicit feedback is not lib_xua's default since version 3.2.0 [U7], so the firmware departs from the reference at
least there.

The Linux computer runs Ubuntu's kernel 7.0.0-44, and the mainline 7.0 source of its USB audio driver [U8] shows
how that driver feeds the E2x2. In implicit-feedback mode it sends each
OUT packet with as many frames as the IN packet it answers (`snd_usb_handle_sync_urb`), so the host never sends more
than the device's clock asks for; when the playback endpoint starts it submits no OUT transfer
(`snd_usb_endpoint_start`, "No URB submission due to implicit fb sync") and submits one each time a capture transfer
comes back; and it keeps 12 transfers of at most 8 packets, 1 ms, each (`data_ep_set_params`, `MAX_URBS` in
`card.h`). Its low-latency mode, which the module's parameter leaves on, does not apply to an implicit-feedback
playback (`lowlatency_playback_available` in `pcm.c`). The engine's own buffers lie above the driver: by default
exclusive and timer-driven (`engine/apps/engine_main.cpp`), it opens an ALSA buffer of 200 ms with periods of 10 ms,
38 400 and 1 920 frames at 192 kHz (`engine/src/alsa_stream.cpp`; granted so in
`research_records/e2x2_link/run_fixed/report.json`), and keeps 100 ms of playback queued in it. The device's FIFO sees
none of that depth, only the packets as the driver sends them. On the wire (Section 69.5) every OUT packet had the
size of its IN packet, 62 packets of 23 frames in each direction and the rest of 24, so the packets' sizes did not
empty the FIFO. A packet that reached the device later than its converter needed it would have, and joining the
packets' contents into one signal, as Section 69.5 did, does not show when each packet crossed the bus.

Topping's driver under Windows, version 5.74.0, is Thesycon's TUSBAudio of 20 December 2024 [U9]. Thesycon states
that the driver takes the incoming sample stream as the clock reference for the outgoing one when there is an IN
path, which is implicit feedback as well, and that the buffer depths can be set by the user; its history records that
since version 4.30 the control panel's buffer is the ASIO buffer, mapped to a number of USB buffers, and that an
additional USB OUT buffer can be added [U9]. Topping's guide lists the buffer size, in samples, and the safe mode as
settings for Windows only, and the automatic standby as a function of the device, which goes to standby after a
minute without a USB, OTG or analog input signal [U10]. The openings of this section ran with a buffer of 2048
samples, 10.7 ms at 192 kHz. How many packets the driver keeps ahead of the device, how it starts the two streams and
whether the buffer setting reaches the shared-mode path is not published.

With a margin of about one packet in the device's FIFO, an OUT packet that arrives late by more than about 125 µs
would start a re-prime and its two packets of silence; this is an inference from the reference firmware, not a
measurement. Under Linux the OUT stream advances only as capture transfers come back, so its lead over the device is
what was queued when the stream started plus the latency of handling each completed transfer, and a lead that is
small at the start would put most slips into the first seconds, as Section 70.4 found. The following observations
would test it, and which to make is the user's choice:

- On Linux, a USB recording that keeps the start frame and the status of each OUT packet from the completion events
  [U11] around a slip, with the xHCI driver's debug messages on, shows whether an OUT packet came late or missed its
  microframe before the zero run.
- On Linux, ALSA periods of 200 frames or fewer shorten the driver's transfers below 1 ms (`data_ep_set_params`
  halves the packets per transfer while a transfer would hold a period); a rate of slips that changes with the period
  points at the host's scheduling, one that does not at the device or the bus.
- On Linux, the driver's `playback_first` quirk flag (`quirk_flags=152a:8752:playback_first` [U12]) submits OUT
  transfers before the capture returns, which changes the lead at the start.
- On Windows, a USB recording of an opening shows whether the isochronous streams start with the program's stream or
  run already, and openings with other buffer sizes and with the safe mode off show whether the driver's depth
  matters there.
"""

REFS = r"""- [U5] Topping, E2x2 product page, the image "High-resolution production experience" ("E2x2 adopts the excellent XMOS
  chip"). https://topping.pro/e2x2/ (image
  https://upload.topping.pro/contents/2024/31/d7/4iew7yUK4ZlFZQvrEyWDiEXnBDJjyFpHRT7h06Xs.jpg)
- [U6] XMOS, XU208-128-QF48 Datasheet (X010462, 2018), Section 10, USB PHY (the PHY's data reach the digital node
  through ports; the USB device functions are a software library). Copy at
  https://atta.szlcsc.com/upload/public/pdf/source/20260721/C1808D94D680285AC3FFD29DF56529DB.pdf
- [U7] XMOS, lib_xua v3.5.1, `lib_xua/src/core/buffer/decouple/decouple.xc`: `BUFFER_PACKET_COUNT` (4) at line 46,
  `OUT_BUFFER_PREFILL` (one packet of the largest size) at line 57, the underflow's silent samples and its end at
  lines 236 to 256, the underflow condition at line 639.
  https://github.com/xmos/lib_xua/blob/v3.5.1/lib_xua/src/core/buffer/decouple/decouple.xc ; the change of the default
  to explicit feedback in version 3.2.0: https://github.com/xmos/lib_xua/blob/v5.5.0/CHANGELOG.rst
- [U8] Linux v7.0, `sound/usb/endpoint.c`: `data_ep_set_params` (line 1097; the implicit-feedback branch at lines 1196
  to 1202), `snd_usb_endpoint_start` (line 1556; no OUT submission at lines 1596 to 1600), `snd_usb_handle_sync_urb`
  (line 1749; the OUT packet sizes from the IN packets at line 1814); `sound/usb/pcm.c`,
  `lowlatency_playback_available` (line 647); `sound/usb/card.h`, `MAX_PACKS`, `MAX_URBS`, `MAX_QUEUE` (lines 6 to
  10). https://github.com/torvalds/linux/tree/v7.0/sound/usb
- [U9] Thesycon, USB Audio 2.0 Driver for Windows, product page (introduction and "Device and Firmware Requirements")
  https://www.thesycon.de/eng/usb_audiodriver.shtml ; TUSBAudio revision history (V5.74.0 of 20 December 2024; V4.30.0
  of 29 September 2017: "ASIO buffer setting redesigned, USB buffer setting removed", ASIO to USB buffer mappings in
  the registry, an optional additional USB OUT buffer) https://www.thesycon.de/usbaudio/TUSBAudio_history.txt ; the
  vendor ID 152a as Thesycon's: https://lists.openwall.net/linux-kernel/2018/07/23/217
- [U10] Topping, Guide for TOPPING Professional Control Center V1.6, printed pages 9 (sample rate; "Buffer size
  (Windows OS only)") and 10 (automatic standby function; "Buffer settings (Windows OS only)", safe mode).
  https://www.topping.pro/downloads/ToppingPro%20V1.6.pdf
- [U11] Linux v7.0, `Documentation/usb/usbmon.rst` (the text format's status word with the start frame);
  `drivers/usb/host/xhci-ring.c` (missed-service and underrun messages at debug level).
  https://github.com/torvalds/linux/blob/v7.0/Documentation/usb/usbmon.rst
- [U12] Linux v7.0, `sound/usb/quirks.c` (`QUIRK_FLAG_PLAYBACK_FIRST`, the vendor entry for 152a with
  `QUIRK_FLAG_DSD_RAW` only) and `Documentation/sound/alsa-configuration.rst` (the `quirk_flags` parameter).
  https://github.com/torvalds/linux/blob/v7.0/sound/usb/quirks.c
"""

ANCHOR = "\n## References\n"
U4_END = "  125 µs). https://www.usb.org/document-library/usb-20-specification\n"


def main():
    path = Path(sys.argv[1])
    text = path.read_text(encoding="utf-8")
    for old in (ANCHOR, U4_END, "### 72.4 What the comparison cannot separate"):
        n = text.count(old)
        if n != 1:
            sys.exit(f"anchor found {n} times: {old[:60]!r}")
    if "### 72.5" in text or "- [U5]" in text:
        sys.exit("Section 72.5 or [U5] is already there")
    if text.index("### 72.4") > text.index(ANCHOR):
        sys.exit("Section 72.4 does not come before the references")
    text = text.replace(ANCHOR, SECTION + ANCHOR)
    text = text.replace(U4_END, U4_END + REFS)
    path.write_text(text, encoding="utf-8", newline="\n")
    print("Section 72.5 and references [U5] to [U12] added")


if __name__ == "__main__":
    main()
