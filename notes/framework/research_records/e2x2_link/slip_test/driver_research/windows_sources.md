# Sources on how Windows feeds a USB audio device, for Section 10 of `e2x2_frame_drops.md`

The sources behind Section 10 of the frame-drops note, with what each says and how it was read. Statements under
"Inferences" are reasoning from these sources, not measurements. Every entry below was read in the source itself; the
note's references [FD1] to [FD8] cite them, and [U9], [U18] and [U26] of the note are the plan's older entries.

## Thesycon's driver (Topping's build is TUSBAudio 5.74.0)

- User manual, version 5.0.0 of 4 December 2020 [FD1]. Thesycon does not publish it; a copy uploaded by a third party
  was read (https://www.scribd.com/document/1065826718/TUSBAudio-UserManual), its text extracted with uneven letter
  spacing and searched with `scripts_archive/frame_drops_note/search_text_pages.py`.
  - Section 2.2, page 15: with a recording path (IN endpoint) the driver uses the incoming sample stream as the clock
    reference for the playback path; a playback-only device with an asynchronous OUT endpoint must have a feedback
    endpoint.
  - Section 3.1, page 24: two layers of buffering. The USB streaming buffers exchange isochronous packets with the
    device; USB streaming is driven by the USB clock, not the sample clock, so their size is a multiple of USB frames
    of 1 ms, calculated by the driver from the ASIO buffer setting and the current sample rate. The ASIO buffers carry
    samples between the driver and an application; their size is the user's setting.
  - Section 3.1.2, page 25: Safe Mode. The ASIO callbacks jitter because isochronous transfer follows the USB clock; a
    DAW whose processing overruns into the next interval can cause a drop-out in the playback path; with Safe Mode on
    the driver tolerates the overlap. The section speaks of ASIO processing only; its effect on WDM streams (shared or
    exclusive WASAPI, as in the slip test) is not stated.
- Revision history, early entries, from a third party's copy of the vendor's file (https://pastebin.com/dYYMu2GP) [FD2]:
  V0.21 (15 December 2009), implicit feedback when an IN stream is available, the device's feedback endpoint then
  receiving no IN tokens; V0.22 (22 December 2009), default streaming buffer increased to tolerate DPC latencies;
  V1.28.0 (16 March 2011), the record path carries null samples during a 3 s hold-off after the client application has
  gone, and functions `TUSBAUDIO_GetDeviceStreamingMode` and `TUSBAUDIO_SetDeviceStreamingMode` for the modes power
  saving and always on; V1.58.0 (18 June 2012), the streaming hold-on interval configurable in the registry, and the
  hold-on behaviour can be turned off.
- The vendor's current history file (https://www.thesycon.de/usbaudio/TUSBAudio_history.txt) starts at V4.0.0 and
  runs to V6.20.0 of 8 October 2026; V5.0.0 (4 December 2020) reduced the default `StreamingBufferMaxDuration` from
  4 ms to 1 ms, a parameter no public text defines; V5.57.0 (20 February 2023) fixed the USB buffer size not being
  set correctly after a start and a change of ASIO instance. No entry mentions clicks, underruns, the xHCI controller
  or implicit feedback.
- Not found anywhere: how many USB buffers the driver queues for a given setting, whether it sizes each playback
  packet from the capture packet it answers or from an average, in which order it starts the two streams, and the
  current defaults of the hold-on interval and the streaming mode.

## A documented Windows failure with an XMOS device and Thesycon's driver

- XMOS, sw_usb_audio issue 132, "Zero data in output stream from Thesycon driver." [FD3]
  (https://github.com/xmos/sw_usb_audio/issues/132), opened 20 February 2023, closed as completed 21 June 2023.
  Opening post: glitches in the output stream on a particular laptop; a USB trace shows runs of zeros in the data from
  the host; Thesycon's SpyTool shows its EmptyPackets counter rising. 22 February 2023: Thesycon's reading of the
  traces found sections where the host does not request data from the device; disabling an antivirus filter and the
  processor's C-states did not help, and Microsoft's built-in UAC2 driver worked. 2 March 2023: driver v5.57.0, with a
  larger USB buffer by default, resolved it at 44.1 and 48 kHz, with occasional glitches left at 192 kHz. 3 April
  2023: the cause was PCIe link state power management in the Balanced power plan, which raises the xHCI controller's
  DMA latency; switching it between maximum power savings and off made the glitches appear and disappear.

## Microsoft

- "USB Audio 2.0 drivers" (updated 29 October 2025) [FD4]: section "Audio streaming", for the asynchronous OUT case
  the driver supports explicit feedback only and not implicit feedback; packet sizes may not deviate from nominal by
  more than one audio slot. Section "Driver development": Thesycon developed the class driver and Microsoft supports
  it. https://learn.microsoft.com/windows-hardware/drivers/audio/usb-2-0-audio-drivers
- "How to transfer data to USB isochronous endpoints" (updated 25 March 2025) [FD5]: section "Specify the starting USB
  frame number for the transfer", the stack discards every packet of a transfer whose frame number is lower than the
  current frame (status `USBD_STATUS_ISO_NA_LATE_USBPORT`, `USBD_STATUS_ISO_NOT_ACCESSED_BY_HW` or
  `USBD_STATUS_ISO_NOT_ACCESSED_LATE`); for high-speed devices `StartFrame` counts 1 ms frames, not microframes, and a
  start frame one less than the current frame can discard up to eight packets. Step 4: a late ASAP transfer has some
  or all of its packets treated as late and not sent; the ASAP tracking resets after 1024 frames without a transfer.
  https://learn.microsoft.com/windows-hardware/drivers/usbcon/transfer-data-to-isochronous-endpoints
- "Delivering a great media experience" (updated 15 January 2026) [FD6]: section "Analyzing audio and video
  glitches", DPCs no longer than 100 µs and ISRs no longer than 25 µs, an ISR or DPC longer than 1 to 3 ms can affect
  media; section "Considerations", some third-party drivers run at dispatch level for 10 ms or more.
  https://learn.microsoft.com/windows-hardware/test/weg/delivering-a-great-media-experience
- "Link state power management" (PCI Express power setting, updated 10 April 2020) [FD7]: a hidden setting, alias
  ASPM, with values for moderate and maximum power savings, the latter letting an idle link use the L1 state; no
  default is stated.
  https://learn.microsoft.com/windows-hardware/customize/power-settings/pci-express-settings-link-state-power-management

## LatencyMon

- Resplendence, LatencyMon 7.40 (page updated 23 October 2026) and "How to use LatencyMon" [FD8]: measures kernel
  timer latencies, DPC and ISR execution times and hard page faults as causes of audio buffer underruns, with a
  guideline of about 100 µs; its report rates a system suitable for real-time audio below 2000 µs, doubtful from 2000
  to 4000 µs and unsuitable above, thresholds the page calls arbitrary.
  https://www.resplendence.com/latencymon ; https://www.resplendence.com/latencymon_using

## XMOS's reference firmware, the prefill

- lib_xua v3.5.1, `lib_xua/src/core/buffer/decouple/decouple.xc`, lines 28 to 57: the largest packet in bytes is
  `(MAX_FREQ/8000+1)*4` per channel plus a 4-byte length word, and `OUT_BUFFER_PREFILL` is the largest of these, sized
  from `MAX_FREQ` at compile time, not from the rate in use
  (https://github.com/xmos/lib_xua/blob/v3.5.1/lib_xua/src/core/buffer/decouple/decouple.xc; the note's [U26]).

## Looked for and not found

- Thesycon: the items listed above under its driver.
- Microsoft's class driver: how many packets it queues and how it sizes playback packets.
- A Microsoft statement on whether USB 2.0 link power management is held off while isochronous endpoints run.
- Kernel bug reports and mailing-list threads behind an anti-bot challenge were not read.

## Inferences

- A delay of the host's software reaches the device only when it exceeds the lead of the queued transfers, and then
  as a gap of whole frames (Linux, note Section 8.3; Windows, [FD5]); a deep queue therefore protects against the
  usual delays under either system, and the driver's lead under Windows, sized in whole milliseconds from the ASIO
  buffer, is likely deeper than Linux's two to four transfers without the playback-first flag.
- With implicit feedback, under either system, a capture stream that the host stops serving disturbs the playback.
