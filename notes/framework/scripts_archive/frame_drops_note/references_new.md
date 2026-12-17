- [FD1] Thesycon, TUSBAudio Driver for Windows, User Manual, version 5.0.0 of 4 December 2020: Section 2.2, page 15
  (with a recording path the driver uses the incoming sample stream as the clock reference for the playback path; a
  playback-only device with an asynchronous OUT endpoint must have a feedback endpoint); Section 3.1, page 24 (two
  layers of buffering, USB streaming buffers in multiples of USB frames of 1 ms, calculated by the driver from the
  ASIO buffer setting and the sample rate, and ASIO buffers); Section 3.1.2, page 25 (Safe Mode: the driver tolerates
  a processing interval that extends into the next). Thesycon does not publish the manual; read from a copy uploaded
  by a third party: https://www.scribd.com/document/1065826718/TUSBAudio-UserManual
- [FD2] Thesycon, TUSBAudio revision history, early entries, from a third party's copy of the vendor's file: V0.21 of
  15 December 2009 (implicit feedback when an IN stream is available; the device's feedback endpoint then receives no
  IN tokens), V0.22 of 22 December 2009 (default streaming buffer size increased to tolerate DPC latencies), V1.28.0
  of 16 March 2011 (the record path carries null samples during a 3 s hold-off after the client application has
  gone; functions to set a device's streaming mode, power saving or always on), V1.58.0 of 18 June 2012 (the
  streaming hold-on interval configurable in the registry, and the hold-on behaviour can be turned off).
  https://pastebin.com/dYYMu2GP ; the vendor's current file, from V4.0.0 on: https://www.thesycon.de/usbaudio/TUSBAudio_history.txt
- [FD3] XMOS, sw_usb_audio issue 132, "Zero data in output stream from Thesycon driver.", opened 20 February 2023,
  closed as completed 21 June 2023: the opening post (runs of zeros in the data from the host, the driver's count of
  empty packets rising), the comments of 22 February 2023 (Thesycon found sections of the USB traces where the host
  did not request data from the device), 2 March 2023 (driver v5.57.0 with a larger USB buffer by default cured
  44.1 and 48 kHz, with occasional glitches left at 192 kHz) and 3 April 2023 (PCIe link state power management
  raising the xHCI controller's DMA latency; toggling it between maximum power savings and off made the glitches
  come and go). https://github.com/xmos/sw_usb_audio/issues/132
- [FD4] Microsoft, "USB Audio 2.0 drivers" (Windows driver documentation, updated 29 October 2025), sections "Audio
  streaming" (for an asynchronous OUT endpoint the driver supports explicit feedback only, not implicit feedback;
  packet sizes within one audio slot of nominal) and "Driver development" (Thesycon developed the class driver).
  https://learn.microsoft.com/windows-hardware/drivers/audio/usb-2-0-audio-drivers
- [FD5] Microsoft, "How to transfer data to USB isochronous endpoints" (Windows driver documentation, updated
  25 March 2025), section "Specify the starting USB frame number for the transfer" (packets whose frame number is
  lower than the current frame are discarded with a status such as `USBD_STATUS_ISO_NOT_ACCESSED_LATE`; for
  high-speed devices the start frame counts 1 ms frames, so a transfer one frame late can lose up to eight packets)
  and Step 4 (a late ASAP transfer's packets are not transferred).
  https://learn.microsoft.com/windows-hardware/drivers/usbcon/transfer-data-to-isochronous-endpoints
- [FD6] Microsoft, "Delivering a great media experience" (Windows hardware documentation, updated 15 January 2026),
  section "Analyzing audio and video glitches", "Long-running Interrupt Service Routines (ISR) and Deferred Procedure
  Calls (DPC)" (DPCs no longer than 100 µs, ISRs no longer than 25 µs; an ISR or DPC longer than 1 to 3 ms can affect
  media), and section "Considerations", "Impact of third-party drivers and apps" (some third-party drivers run at
  dispatch level for 10 ms or more). https://learn.microsoft.com/windows-hardware/test/weg/delivering-a-great-media-experience
- [FD7] Microsoft, "Link state power management" (PCI Express power setting, updated 10 April 2020), section "Values"
  (with moderate or maximum power savings the system lets an idle link enter a low-power state, the L1 state at
  maximum power savings; a hidden setting, alias ASPM).
  https://learn.microsoft.com/windows-hardware/customize/power-settings/pci-express-settings-link-state-power-management
- [FD8] Resplendence, LatencyMon (version 7.40; page last updated 23 October 2026): measures kernel timer latencies,
  DPC and ISR execution times and hard page faults as causes of audio buffer underruns, with a guideline of about
  100 µs; "How to use LatencyMon", section "Report view" (below 2000 µs rated suitable for real-time audio, 2000 to
  4000 µs doubtful, above 4000 µs unsuitable, thresholds the page calls arbitrary).
  https://www.resplendence.com/latencymon ; https://www.resplendence.com/latencymon_using
