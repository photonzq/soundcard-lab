# Sources on a driver of one's own for the E2x2 under Windows, for Section 13 of `e2x2_frame_drops.md`

The sources behind Section 13 of the frame-drops note, with what each says and how it was read. Code was read in the
raw files of the commit named, documentation in its source files. Statements under "Inferences" are reasoning from
these sources, not measurements; nothing was built or run. The note's references [FD13] to [FD19] cite them; [FD1],
[FD4], [FD5], [U9] and [U26] are the note's older entries.

## WinUSB, Windows' own generic USB driver [FD13]

- "WinUsb_WriteIsochPipe function (winusb.h)", Win32 API documentation dated 5 December 2018, read in its source
  (MicrosoftDocs/sdk-api, `sdk-api-src/content/winusb/nf-winusb-winusb_writeisochpipe.md`). Parameters: a registered
  buffer, an offset, a length, a start frame and an OVERLAPPED; no size per packet. Remarks: the call "packetizes the
  transfer buffer so that in each 1ms interval, the host can send the maximum bytes allowed per interval", the maximum
  being the endpoint descriptor's for full and high speed; a caller streaming with several writes should make each a
  multiple of the maximum bytes per interval times 8 over the interval; the lowest latency of a notification is 1 ms.
  Minimum client Windows 8.1.
- "Send USB isochronous transfers from a WinUSB desktop app", Windows driver documentation dated 12 January 2024,
  read in its source (MicrosoftDocs/windows-driver-docs, `usbcon/getting-set-up-to-use-windows-devices-usb.md`):
  isochronous calls since Windows 8.1 with Winusb.sys as the device's driver; the transfer buffer must end at a frame
  boundary; for a read, each packet's `USBD_ISO_PACKET_DESCRIPTOR` holds the bytes the device sent in it; the sample
  checks that a transfer's size is a multiple of the bytes per frame.

## libusb's Windows back ends [FD14]

libusb at commit 3ba7178e19a658dd6c6591edbf7535f3a35659f3 (23 December 2026):

- `libusb/os/windows_winusb.c`, `winusbx_submit_iso_transfer` (line 4693):
  - with the libusbK or libusb0 driver, the transfer's packet lengths become the offsets of a `KISO_CONTEXT`
    (lines 4739 to 4744), so each packet has the size given, and the call is `IsoReadPipe` or `IsoWritePipe`;
  - with WinUSB, an IN transfer's length must be a multiple of the maximum bytes per interval times 8 over the
    interval (lines 4816 to 4826), and an OUT transfer's packets must all have the maximum size except the last
    non-empty one (lines 4829 to 4842), the error being "isoch packets for OUT transfer with WinUSB must be contiguous
    in memory".
- `libusb/os/windows_usbdk.c`, `usbdk_do_iso_transfer` (line 619): the length of each packet is passed to UsbDk in
  an array (lines 647 and 648).
- libusb is under the LGPL 2.1.

## libusbK and UsbDk [FD15]

- libusbK (https://github.com/mcuee/libusbk): release V3.1.0.0 of 19 July 2021 (published 20 July 2021; its notes
  add isochronous support for WinUSB to the libusbK library); README, "Licensing": a dual licence, New BSD or GPL.
  libusbK's own driver has long taken an isochronous context with an offset per packet (the libusb code above).
  Whether its kernel binary's signature satisfies a computer's Secure Boot policy was not established from public
  sources: Zadig and libwdi sign the INF and catalog with a local certificate and rely on the driver binary's own
  signature, and one user report found a Zadig-installed driver failing the certificate check on Windows 11.
- UsbDk (https://github.com/daynix/UsbDk), README: an open-source library "to provide user mode applications with
  direct and exclusive access to USB devices by detaching those from Windows PNP manager and device drivers", meant to
  support bulk and isochronous transfers and composite devices. Release v1.00-22 of 17 March 2020 (MSI installers for
  x64 and x86); the repository was last changed on 30 July 2024; Apache-2.0.

## The Audio-Widget project's ASIO driver [FD16]

nikkov, Win-Widget ("Audio-Widget driver for Windows", https://github.com/nikkov/Win-Widget), created 10 February
2012, last changed 13 November 2014, BSD-3-Clause: an ASIO driver (`Driver/asiouac2.cpp`) on a small UAC2 library
(`uaclib/`) that streams through libusbK's driver, which the package ships (`DriverPackages/`).
`uaclib/USBAudioDevice.cpp` finds and opens the device's feedback endpoint (lines 226 to 232);
`uaclib/audiotask.cpp` sizes each playback packet from the feedback value and sets its offset in the isochronous
context (lines 268 to 300). The device it serves has an explicit feedback endpoint; implicit feedback is not handled.

## Microsoft's low-latency USB Audio Class 2 driver [FD18]

microsoft/low-latency-audio (https://github.com/microsoft/low-latency-audio), MIT, at commit
bd3e2315543b6db980e1c13a09ce0910ba2b0470 of 25 December 2026, 07:12:41 UTC, the latest on `main` when read (a merge,
"fix/asio-output-ready"); the files cited were read at that commit and were identical to those read from `main` the
same evening. The repository has no releases.

- `README.md`: a new UAC2 driver "optimized for low-latency musician scenarios", with an ASIO interface, to be shipped
  in Windows; no public release yet (the section is to name the Windows Insider build once the preview ships);
  developed with Yamaha and Qualcomm; Microsoft's ASIO licence with Steinberg does not transfer to those who build the
  source, who need their own agreement for the ASIO SDK (2.3.5 or later).
- `src/uac2-driver/USBAudio2-ACX.inf`: a kernel-mode (KMDF, ACX) service, `DriverVer` 19 November 2026, 0.1.0.0, for
  Windows builds from 22621; the INF names no device (`USBAudio2-ACX\ChosenInDriverSelector`).
- `src/uac2-driver/AudioIsochronousEngine.cpp`:
  - the table of settings by ASIO buffer size (lines 52 to 74), whose second number, `ClassicFramesPerIrp2`, is the
    frames of 1 ms per transfer for a high-speed device (`UAC_DRIVER_PARAMETER`, `Device.h`, lines 128 to 134; the
    choice at lines 5202 to 5215): 4 at 512 frames and more, 3 at 384 to 128, 2 at 96 and 64, 1 at 48 and less;
  - the registry names of its internal parameters, among them `FirstPacketLatency`, `ClassicFramesPerIrp`,
    `MaxIrpNumber` and `OutputFrameDelay` (lines 79 to 93);
  - the start (lines 1112 to 1135): the stream object's start frame set to the current frame with the output delay,
    the first-packet latency set, then for each of `MaxIrpNumber` transfers in turn a feedback, a capture and a
    playback transfer submitted.
- `src/uac2-driver/StreamObject.cpp`:
  - `SetStartIsoFrame` (from line 259): the next frame of the capture, the playback and the feedback all set to the
    current frame, the playback's moved by a positive output delay or the capture's by a negative one;
  - `GetStartFrame` (from line 390): each transfer starts at its direction's next frame plus, for the first, the
    first-packet latency, and moves that next frame on by its length;
  - `CalculateTransferSizeAndSetURB` (from line 583): with a feedback endpoint the samples it reported, otherwise the
    previous capture transfer's sample count (lines 599 to 620), sized the playback transfer, spread over its packets
    at most one frame above nominal (from line 700, the limit at line 710); before the streams are stable, or while
    their lock delay runs, the sizes are computed from the measured input rate or the nominal one.
- `src/shared/UAC_User.h`, lines 36 to 56: defaults `FirstPacketLatency` 20, `OutputFrameDelay` 0, ASIO buffer 512,
  and `ClassicFramesPerIrp` 4 with `MaxIrpNumber` 4 on x64 or 8 on ARM64.
- `src/driver-selector/README.md`: the selector puts this driver, the Windows class driver or the maker's driver on a
  UAC2 device; a device that the maker's driver holds whole is first handed back to Windows' composite driver.

## Universal ASIO drivers [FD17]

- ASIO4ALL, "Overview" (https://asio4all.org/about/): "a hardware independent low latency ASIO driver for WDM audio
  devices. It uses WDM Kernel-Streaming"; it needs a WDM driver for the audio hardware.
- FlexASIO, `README.md` (https://github.com/dechamps/FlexASIO): a universal ASIO driver that uses the operating
  system's hardware-agnostic audio interfaces through PortAudio.

## Windows' own class driver and test signing

- Microsoft, "USB Audio 2.0 drivers" (dated 27 October 2025 in its source, `audio/usb-2-0-audio-drivers.md`): packet
  sizes within one audio slot of nominal, per FMT-2.0 Section 2.3.1.1; for an asynchronous OUT endpoint explicit
  feedback only, not implicit feedback [FD4].
- Microsoft, "The TESTSIGNING boot configuration option" (dated 16 April 2025, `install/the-testsigning-boot-
  configuration-option.md`): `Bcdedit.exe -set TESTSIGNING ON`; if the value is protected by Secure Boot policy,
  Secure Boot must be disabled in the firmware's settings; BitLocker may also affect the setting [FD19].

## The E2x2 and Topping's driver on the Windows computer

- The E2x2's descriptors (`research_records/e2x2_link/usb_descriptors/e2x2_lsusb_v.txt`): one interface association
  of interfaces 0 to 2, class Audio, protocol 0x20; playback endpoint 0x01, isochronous, asynchronous, 600 bytes, every
  microframe; capture endpoint 0x81, isochronous, asynchronous, usage "Implicit feedback Data", 600 bytes, every
  microframe.
- Read on 25 December 2026 from the registry, read-only: the service `ToppingProUsbAudio`, image from the driver store
  package `toppingprousbaudio.inf_amd64_...`; under `ParametersDriver\Settings\AsioInstance0` the values
  `PrefAsioBufferSizeMultiplyMode_48k` = 512 and `AsioSafeMode` = 1. The package's INF, `DriverVer` 06/10/2025,
  5.74.0.18179, holds the device's stream profiles and no buffer settings: none of the ASIO-to-USB buffer mappings or
  the additional USB OUT buffer that Thesycon's version 4.30.0 made configurable [U9].

## Inferences

- WinUSB's write fills each packet of the E2x2's playback with 600 bytes, 25 frames of six 4-byte channels; a
  millisecond of 192 frames leaves as seven such packets and one of 17 frames, outside FMT-2.0's one slot of nominal.
  XMOS's reference firmware takes any packet of at least one frame (`decouple.xc` v3.5.1, lines 966 and 967 [U26]), so
  the device might play it; untested.
- Microsoft's driver keeps between $N_\mathrm{IRP} - 1$ and $N_\mathrm{IRP}$ transfers queued per direction, each
  replaced as it completes: 9 to 12 ms at ASIO buffers of 256 frames and 12 to 16 ms from 512 frames on x64, against
  about 12 ms under Linux with the playback-first flag.
