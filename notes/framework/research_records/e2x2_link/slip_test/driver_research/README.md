# Sources on the E2x2's USB controller and the two hosts' drivers

The sources behind plan Section 72.5, with what each says. Statements under "Inferences" are reasoning from these
sources, not measurements.

## The device

- Topping's E2x2 page names the USB controller only as "the excellent XMOS chip" (an image on
  https://topping.pro/e2x2/). No part number, board photo or FCC internal photos are public: the rear label shows
  model TPP202 with an FCC logo but no FCC ID, and Topping's grantee code 2BDXM lists no TPP202
  (https://fccid.io/2BDXM). The user manual V1.6 (https://www.topping.pro/downloads/e2x2.pdf) names no chips, says
  that opening the case voids the warranty, and for "sound breaks up" advises a larger buffer size (Windows only) and
  no USB hub.
- A retailer's table gives "XMOS XU308" (https://www.audiophonics.fr/en/digital-interfaces/topping-professional-e2x2-black-p-19136.html),
  a part XMOS does not list (its parts are XU208/XU216 and XU316); another retailer names an AKM 4621 codec. Neither
  is confirmed.
- toppingctl's protocol notes (https://github.com/ktoulgaridis/toppingctl/blob/main/PROTOCOL.md, lines 6, 70 and 71)
  give hardware V1.14 and firmware V1.13 for the E2x2 (USB 152a:8752); the device reports `bcdDevice` 1.13.
- XMOS XU208-128-QF48 datasheet (X010462), Section 10: the USB PHY passes its data to the chip's software through
  ports, and USB device functions are a software library; buffering is firmware.
- XMOS lib_xua v3.5.1, `decouple.xc` (https://github.com/xmos/lib_xua/blob/v3.5.1/lib_xua/src/core/buffer/decouple/decouple.xc):
  - line 46, `BUFFER_PACKET_COUNT` 4 (later versions 5);
  - line 57, `OUT_BUFFER_PREFILL` = one packet of the largest size;
  - lines 236 to 256, during an output underflow silent samples go to the audio hub, and the underflow ends when the
    FIFO holds at least the prefill;
  - line 639, underflow when the read pointer reaches the write pointer;
  - host packets are taken in throughout; when the free space drops below one packet, OUT packets are dropped until
    half the FIFO is free.
- lib_xua CHANGELOG (https://github.com/xmos/lib_xua/blob/v5.5.0/CHANGELOG.rst): implicit feedback became the default
  in the older sc_usb_audio 6.13.0 (line 783); explicit feedback became the default again in lib_xua 3.2.0 (line 409).

## The parts on the board, read from their markings

- The XMOS chip: U30870C10 on line 1 and GT251001 on line 2. XMOS AN02037 (XCORE Part Number List, 2025-02-12),
  Table 2, gives U30870C10 for XU208-128-TQ64-C10, XU208-128-TQ128-C10 and XU208-128-QF48-C10 (commercial,
  500 MHz); the archived copy is
  https://web.archive.org/web/20251011162546/https://www.xmos.com/download/XMOS-Part-Numbers-and-Part-Markings(1).pdf/
  (xmos.com refuses scripted downloads). The XU208-128-QF48 datasheet's Figure 33 decodes line 1 as family U,
  reserved 3, 08 logical cores, RAM $2^7$ KB, flash code 0 (none), grade C, speed 10, and line 2 as manufacturer GT,
  year 25, week 10, reserved 01; Section 8.2 describes the boot from an external SPI flash.
- A part marked UC25H040: by its 25-series name a 4-Mbit SPI flash, the XU208's boot memory; no datasheet found under
  that marking.
- An STM32G030 microcontroller (ST).
- Dual op-amps in SOIC-8 marked OP1678 (Texas Instruments' OPA1678) and 33078 (an MC33078, made by several vendors).
- A small part in a QFN-like package with about 16 pins, its marking read as 3710 or 371D, probably part of the
  analog front end: not identified; searches for either marking on small QFN parts found nothing.

## Linux, the kernel's USB audio driver (mainline v7.0; the computer runs Ubuntu's 7.0.0-44)

- `sound/usb/endpoint.c`: `snd_usb_endpoint_start` submits no OUT transfer for an implicit-feedback playback unless
  `QUIRK_FLAG_PLAYBACK_FIRST` is set (lines 1596 to 1600); `snd_usb_handle_sync_urb` gives each OUT packet the frame
  count of the IN packet it answers (line 1814), an IN packet with an error status gives a packet of 0 frames, and a
  capture transfer with no data gives no OUT transfer (line 1781); `data_ep_set_params` gives capture and
  implicit-feedback playback transfers of at most 8 packets (1 ms at high speed), halved while a transfer would hold a
  period, and 12 transfers (lines 1196 to 1202).
- `sound/usb/pcm.c`, `lowlatency_playback_available` (line 647): the low-latency mode does not apply to an
  implicit-feedback playback.
- `sound/usb/card.h`: `MAX_PACKS` 6, `MAX_PACKS_HS` 48, `MAX_URBS` 12, `MAX_QUEUE` 18 ms.
- `sound/usb/implicit.c`: 152a:8752 is not in the implicit-feedback table; the generic UAC2 detection
  (`add_generic_uac2_implicit_fb`) decides. `/proc/asound/cardN/stream0` reports the mode.
- `sound/usb/quirks.c`: one vendor entry for 152a (Thesycon) with `QUIRK_FLAG_DSD_RAW`; nothing for the E2x2.
  `Documentation/sound/alsa-configuration.rst`: `quirk_flags=VID:PID:flags`, flag names such as `playback_first`.
- `drivers/usb/host/xhci-ring.c`: "Underrun event on slot %u ep %u" (line 2756) and "Miss service interval error"
  (line 2772) at debug level; an isochronous transfer that does not continue a running ring starts at least ten
  microframes ahead.
- `Documentation/usb/usbmon.rst`: the text format's status word carries the start frame for isochronous transfers;
  the start frame is assigned after the submit event, so read it from completion events.
- Module parameters read on the computer: `lowlatency=Y`, `implicit_fb=N`, no `quirk_flags`.
- The engine's settings (repository): timer-driven and exclusive by default (`engine/apps/engine_main.cpp`), an ALSA
  buffer of 200 ms and periods of 10 ms (`engine/src/alsa_stream.cpp`), granted as 38 400 and 1 920 frames at 192 kHz
  (`research_records/e2x2_link/run_fixed/report.json`), 100 ms of playback kept queued.

## Windows, Topping's driver (Thesycon TUSBAudio 5.74.0)

- Thesycon's product page (https://www.thesycon.de/eng/usb_audiodriver.shtml): buffer depths can be set by the user;
  with an IN path the driver takes the incoming sample stream as the clock reference for the outgoing stream; the
  reference manual is not public.
- TUSBAudio history (https://www.thesycon.de/usbaudio/TUSBAudio_history.txt): V5.74.0 of 20 December 2024; V4.30.0
  (29 September 2017): the ASIO buffer setting redesigned and the USB buffer setting removed, ASIO-to-USB buffer
  mappings configurable in the registry, an optional additional USB OUT buffer; V5.0.0: default
  StreamingBufferMaxDuration 4 ms to 1 ms.
- Topping's Control Center guide V1.6 (https://www.topping.pro/downloads/ToppingPro%20V1.6.pdf, printed pages 9 and
  10): buffer size in samples and safe mode are settings for Windows only; the automatic standby is a device function
  (standby after one minute without a USB, OTG or analog input signal).
- Microsoft, "Low Latency Audio" (https://learn.microsoft.com/en-us/windows-hardware/drivers/audio/low-latency-audio):
  shared-mode applications use 10 ms buffers by default.
- On the Windows computer the E2x2 sits on the root hub of an Intel xHCI 8086:a0ed; the openings used a buffer of 2048
  samples.

## Inferences

- With the reference firmware's rule, a 24-frame packet (580 bytes with its length word) is below the prefill of one
  25-frame packet (604 bytes), so playback resumes after two packets: about 48 frames of silence per underflow, as in
  every Linux slip, with no host frame lost.
- The FIFO then holds between about one and two packets, a margin of about 125 µs, so one OUT packet arriving late
  would cause an underflow; a gap on the host's side of ten microframes or more would give a longer silence.
- Under Linux the OUT stream advances only as capture transfers return, so its lead over the device is fixed at the
  start; a small lead at the start fits the early slips.
