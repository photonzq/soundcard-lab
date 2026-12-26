- [FD13] Microsoft, "WinUsb_WriteIsochPipe function (winusb.h)" (Win32 API documentation, dated 5 December 2018),
  "Remarks" (the call packetizes the transfer buffer so that in each 1 ms interval the host can send the maximum bytes
  allowed per interval; a streaming write should be a multiple of the maximum bytes per interval times 8 over the
  interval; notifications come at 1 ms at best; minimum client Windows 8.1); no size per packet among its parameters.
  https://learn.microsoft.com/windows/win32/api/winusb/nf-winusb-winusb_writeisochpipe ; "Send USB isochronous
  transfers from a WinUSB desktop app" (Windows driver documentation, dated 12 January 2024: isochronous calls since
  Windows 8.1 with Winusb.sys as the device's driver; a read returns each packet's length in its
  `USBD_ISO_PACKET_DESCRIPTOR`). https://learn.microsoft.com/windows-hardware/drivers/usbcon/getting-set-up-to-use-windows-devices-usb
- [FD14] libusb, commit 3ba7178e19a6 of 23 December 2026, LGPL 2.1: `libusb/os/windows_winusb.c`,
  `winusbx_submit_iso_transfer` (line 4693), where with the libusbK or libusb0 driver the packet lengths become
  per-packet offsets (lines 4739 to 4744), and with WinUSB an IN transfer must span whole frames (lines 4816 to 4827)
  and an OUT transfer's packets must all have the endpoint's maximum size except the last (lines 4829 to 4842);
  `libusb/os/windows_usbdk.c`, `usbdk_do_iso_transfer` (line 619), each packet's length passed to UsbDk (lines 647
  and 648). https://github.com/libusb/libusb/blob/3ba7178e19a658dd6c6591edbf7535f3a35659f3/libusb/os/windows_winusb.c ;
  https://github.com/libusb/libusb/blob/3ba7178e19a658dd6c6591edbf7535f3a35659f3/libusb/os/windows_usbdk.c
- [FD15] libusbK, release V3.1.0.0 of 19 July 2021, and its README, "Licensing" (a dual licence, New BSD or GPL).
  https://github.com/mcuee/libusbk ; Daynix, UsbDk, README (an open-source library that gives user-mode programs
  direct and exclusive access to USB devices by detaching them from Windows' PnP manager and device drivers, for bulk
  and isochronous transfers and composite devices), release v1.00-22 of 17 March 2020, the repository last changed
  on 30 July 2024, Apache-2.0. https://github.com/daynix/UsbDk
- [FD16] nikkov, Win-Widget, "Audio-Widget driver for Windows" (BSD-3-Clause; created 10 February 2012, last changed
  13 November 2014): an ASIO driver (`Driver/asiouac2.cpp`) on a small USB Audio Class 2 library that streams through
  libusbK's driver; `uaclib/USBAudioDevice.cpp`, the device's feedback endpoint opened (lines 226 to 232);
  `uaclib/audiotask.cpp`, each playback packet's offset set from the feedback value (lines 268 to 300).
  https://github.com/nikkov/Win-Widget
- [FD17] ASIO4ALL, "Overview" (a hardware-independent low-latency ASIO driver for WDM audio devices, which uses WDM
  kernel streaming and needs a WDM driver for the hardware). https://asio4all.org/about/ ; E. Dechamps, FlexASIO,
  `README.md`, "Description" (a universal ASIO driver over the operating system's hardware-agnostic audio interfaces,
  through the PortAudio library). https://github.com/dechamps/FlexASIO
- [FD18] Microsoft, low-latency-audio, commit bd3e2315543b of 25 December 2026, MIT: `README.md` (a new USB Audio
  Class 2 driver optimized for low-latency musician scenarios, with an ASIO interface, developed with Yamaha and
  Qualcomm and to be shipped in Windows; no public release yet); `src/uac2-driver/AudioIsochronousEngine.cpp`, the
  settings by ASIO buffer size (lines 52 to 74), the registry names of the internal parameters (lines 79 to 93), the
  start (lines 1112 to 1135) and the frames per transfer for a high-speed device (lines 5202 to 5215);
  `src/uac2-driver/StreamObject.cpp`, `SetStartIsoFrame` (from line 259), `GetStartFrame` (from line 390) and
  `CalculateTransferSizeAndSetURB` (from line 583; the previous capture transfer's sample count at lines 599 to 620,
  at most one frame above nominal per packet at line 710); `src/shared/UAC_User.h`, the defaults (lines 36 to 56);
  `src/uac2-driver/USBAudio2-ACX.inf` (a kernel-mode KMDF service, version 0.1.0.0 of 19 November 2026);
  `src/driver-selector/README.md` (the driver chosen per device; a device that its maker's driver holds whole is
  first handed back to Windows' composite driver).
  https://github.com/microsoft/low-latency-audio/tree/bd3e2315543b6db980e1c13a09ce0910ba2b0470
- [FD19] Microsoft, "Enable loading of test-signed drivers" (Windows driver documentation, "The TESTSIGNING boot
  configuration option", dated 16 April 2025): Windows loads no test-signed kernel-mode driver by default;
  `Bcdedit.exe -set TESTSIGNING ON`, with administrator rights and a restart, enables it; where Secure Boot policy
  protects the value, Secure Boot must be turned off in the firmware's settings, and BitLocker may affect the setting.
  https://learn.microsoft.com/windows-hardware/drivers/install/the-testsigning-boot-configuration-option
