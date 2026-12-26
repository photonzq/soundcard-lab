## 13. A driver of one's own under Windows could start the E2x2's streams as Linux's flag does, through libusbK or UsbDk but not WinUSB, and Microsoft's coming class driver already does

The user asked whether a driver in user space under Windows could emulate what Linux does with the playback-first
flag and so end the frame drops there, and whether existing projects such as ASIO4ALL already do it. This section
reads what the flag changes at the USB level (Section 13.1), how a Windows program can reach the E2x2's isochronous
endpoints at all (Section 13.2), what a backend of the engine that drives them would have to do (Section 13.3), the
drivers that exist (Section 13.4), and whether any of them would end the drops that Windows shows (Section 13.5).
Nothing was built or run for it. The sources were read in their code and documentation, and the record is
`research_records/e2x2_link/slip_test/driver_research/windows_user_driver.md`.

### 13.1 Linux's flag changes two things that reach the device: how the playback starts and how far ahead it stays queued

Under Linux an implicit-feedback playback differs with and without the flag in three respects (Section 8.14 [U25]):

- **The start.** With the flag the driver submits the playback's 12 transfers of 8 packets when the playback is
  prepared, just before the capture's, and the host controller starts both streams on the same 1 ms frame. Without it
  the first playback transfer waits for the first capture transfer to complete and starts some milliseconds after the
  capture.
- **The queue.** With the flag about 12 transfers of 1 ms stay queued ahead of the bus for the whole stream, since
  each one that completes is replaced. Without it about one stays queued, by the loop delay of the recorded slips
  (Section 11.5).
- **The packet sizes.** Either way each playback packet copies the frame count of a capture packet, so that the
  playback follows the device's clock (implicit feedback). With the flag the first 96 packets carry the nominal 24
  frames until the capture's sizes arrive.

Topping's driver under Windows already does the third. It takes the incoming sample stream as the clock reference for
the outgoing one [FD1, Section 2.2], which it has done since its version 0.21 [FD2]. It sizes its queue from the
buffer setting [FD1, Section 3.1], and how it starts the streams is not published (Section 10.3). Emulating Linux
therefore means two things: starting both streams in one frame with several milliseconds of playback queued, and
keeping that much queued for the whole stream, while the sizes stay copied from the capture. Which of the two stopped
the Linux slips, the start or the queue, Section 11.6 left open.

### 13.2 A program reaches the E2x2's endpoints only through a generic USB driver, and WinUSB cannot give each playback packet its own size

Windows' audio drivers run in the kernel, and a program reaches a USB device's isochronous endpoints only through a
generic kernel-mode USB driver bound to the device or to one of its functions, with a library in user mode. A driver
that holds the endpoints keeps every other program from them, so such a program needs the E2x2's audio function,
interfaces 0 to 2 under one interface association (`research_records/e2x2_link/usb_descriptors/e2x2_lsusb_v.txt`),
bound to that generic driver instead of Topping's. Three generic drivers carry isochronous transfers.

**WinUSB**, Windows' own generic driver, has carried isochronous transfers since Windows 8.1 [FD13]. Its read call
returns a descriptor for each packet with the length the device sent, so a program learns each capture packet's size.
Its write call takes a buffer, an offset, a length and a start frame, but no size per packet: WinUSB "packetizes the
transfer buffer so that in each 1ms interval, the host can send the maximum bytes allowed per interval" [FD13], and
libusb, which wraps it, refuses an OUT transfer whose packets do not all have the endpoint's maximum size, except the
last [FD14]. The E2x2's playback endpoint takes at most $B_\mathrm{max} = 600$ bytes per microframe (`wMaxPacketSize`
in `e2x2_lsusb_v.txt`), and one frame of its $N_\mathrm{ch} = 6$ channels in 4-byte subslots holds $4 N_\mathrm{ch}$
bytes, so WinUSB fills every playback packet with

$$
N_\mathrm{full} = \frac{B_\mathrm{max}}{4 N_\mathrm{ch}} = \frac{600}{4 \times 6} = 25 \ \text{frames} ,
\tag{35}
$$

the nominal 24 frames of 192 kHz plus one. The 192 frames of 1 ms at 192 kHz, 4608 bytes, would leave as seven
packets of 25 frames and one of 17. The class's format specification allows a packet to differ from its nominal
size by one audio slot, one frame of all channels, at most (FMT-2.0, Section 2.3.1.1, as Microsoft's class driver
page states it for a device's packets [FD4, "Audio streaming"]); Linux's driver and Topping's send the sizes of the
device's own capture packets, 24 or 25 frames. XMOS's reference firmware takes any playback packet of at least one
frame (`decouple.xc`, lines 966 and 967 [U26]), so the E2x2 might play such a stream, but nothing has tested that, and
the stream would not copy the capture's sizes, the one part of Linux's behaviour that both drivers share and that
keeps the device's FIFO at its margin of about one packet (Section 10.1). A backend on WinUSB could start both streams
in one frame and queue ahead, but it could not emulate Linux; Figure 17 shows the route.

![Figure 17](figures/framework_e2x2_route_winusb.png)

*Figure 17. The engine on WinUSB, rejected: the backend could choose the start and the queue, but WinUSB's write
call fills every playback packet to the endpoint's limit, 25 frames on the E2x2 at 192 kHz (Eq. 35), so the sizes
cannot be copied from the capture [FD13, FD14]. Script: `scripts_archive/frame_drops_note/fig_windows_driver_routes.py`,
which draws Figures 17 to 24.*

**libusbK**, an open-source generic driver under a dual BSD and GPL licence [FD15], takes an offset for each packet of
an isochronous transfer, so each packet's size is the caller's; libusb, used with it, turns the packet lengths it is
given into those offsets [FD14]. The Audio-Widget project's ASIO driver streamed a USB Audio Class 2 interface's
playback this way from user mode between 2012 and 2014, sizing each packet from the device's explicit feedback
endpoint [FD16]. Binding libusbK to the E2x2 takes two steps, since Topping's driver holds the whole device
(`framework_plan.md`, Section 66.5): the device goes back to Windows' composite driver, and libusbK is put on its audio
function with Zadig, libusbK's own installer or Device Manager. The HID interface stays with Windows' HID driver, so
the front panel's channel of `framework_plan.md`, Section 66, keeps working. While libusbK is bound, the E2x2 is not a
Windows audio device and Topping's driver and control panel do not see it; Device Manager puts Topping's driver back.
Whether the libusbK driver's signature satisfies the computer's Secure Boot policy was not established from public
sources and would show at the installation (Figure 18).

![Figure 18](figures/framework_e2x2_route_libusbk.png)

*Figure 18. The engine on libusbK through libusb, limited: the backend can start both streams in one frame, keep the
playback queued ahead and give each playback packet the size of a capture packet [FD14, FD15], but while libusbK is
bound the E2x2 is no Windows audio device and Topping's driver does not see it (Sections 13.2 and 13.3).*

**UsbDk**, from Daynix under the Apache-2.0 licence, is a filter driver rather than a replacement. It gives a program
"direct and exclusive access to USB devices by detaching those from Windows PNP manager and device drivers" while the
program holds them [FD15], and its isochronous transfers take a length for each packet, which libusb fills from the
lengths it is given [FD14]. Topping's driver would stay installed and get the E2x2 back whenever the engine let go of
it. UsbDk's last release, version 1.0.22, dates from March 2020, and its repository was last changed in July 2024
[FD15], so its behaviour on current Windows 11 builds is untested (Figure 19).

![Figure 19](figures/framework_e2x2_route_usbdk.png)

*Figure 19. The engine on UsbDk through libusb, limited: no driver is swapped, since UsbDk takes the E2x2 from
Topping's driver only while the engine holds it and hands it back afterwards, but UsbDk has had no release since March
2020 [FD15].*

### 13.3 A backend of the engine on libusbK or UsbDk would do in user mode what Linux's driver does in the kernel, and would record every packet

On either driver, a backend of the engine beside WASAPI, ALSA and ASIO would take over what Topping's driver does for
the E2x2 today and what Linux's driver does with the flag:

1. **The device's set-up**, with the class's own requests: the sampling frequency on clock source 41, its validity
   read back, and the alternate settings of interfaces 1 and 2 for six channels in 4-byte subslots (`framework_plan.md`,
   Section 66.1, Table 130).
2. **The start**: capture transfers of 8 packets, 1 ms each, and playback transfers of 8 packets with the nominal 24
   frames, all given one start frame a few frames ahead of the current one, as Linux's flag does, with as many
   playback transfers queued as the user chooses.
3. **The sizes and the queue**: each completed capture transfer gives its packets' frame counts, which size a later
   playback transfer, and its samples go to the capture ring. Each completed playback transfer is refilled from the
   playback ring and submitted again, so the queue stays as deep as it started.
4. **The record**: the backend knows each packet's status, frame number and length, so a late playback packet or a
   missing or short capture packet is seen where it happens. Neither Topping's driver nor the slip test shows that today
   (Section 12.4, items 3 and 5).

Two things differ from Linux and need the user's decision. The backend runs in user mode, so the queue must cover the
delays of a thread, which Windows' scheduling and other drivers' DPCs set (Section 10.2 [FD6]); a thread of high
priority with a queue of several milliseconds is the usual answer, and the depth would be a setting. And Windows
discards the packets of a transfer whose frame has passed [FD5], so a refill that comes too late loses those
packets. The backend can then send their samples later, keeping every sample and lengthening the loop by the delay as
Linux's slips do, or leave them out, keeping the loop's length and losing the samples.

What it costs:

- The work is of the order of two existing backends together. The ALSA backend's `alsa_stream.cpp` holds 808 lines,
  and the ASIO backend's `asio_core.cpp`, `asio_host.cpp` and `asio_stream.cpp` hold 935. A USB backend adds the
  class requests and the bookkeeping of transfers that the drivers do today, and needs a simulated device for its
  checks, as the ASIO stream has (`framework_plan.md`, Section 110.17).
- The E2x2 belongs to the engine alone while the backend holds it: no other program can play or record through it,
  and with libusbK bound not even while the engine is closed.
- libusb is under the LGPL 2.1 and would ship as a library of its own. libusbK and UsbDk are installed once with
  administrator rights, a change to the computer that its administrators may have to allow.

A variant puts the same core into an ASIO driver of our own, a library that any ASIO program loads, as the
Audio-Widget project did [FD16]; the engine would reach it through its ASIO backend unchanged (Figure 20). It serves
other programs as well, at the cost of the driver's side of Steinberg's interface, a control panel, and the licence
terms for distributing an ASIO driver.

![Figure 20](figures/framework_e2x2_route_own_asio.png)

*Figure 20. An ASIO driver of our own on libusbK, limited: the core of the backend of Section 13.3 inside a driver
that any ASIO program loads, as the Audio-Widget project's driver did with an explicit feedback endpoint [FD16].*

### 13.4 The existing drivers: ASIO4ALL wraps Topping's driver, Windows' own class driver lacks implicit feedback, and Microsoft's coming driver starts the streams as the flag does

**ASIO4ALL and FlexASIO.** ASIO4ALL is "a hardware independent low latency ASIO driver for WDM audio devices", which
uses WDM kernel streaming [FD17], and FlexASIO is an open-source universal ASIO driver over the system's audio
interfaces through PortAudio [FD17]. Both sit above the device's own driver: with the E2x2 they would open the WDM
devices of Topping's driver, which would start and queue the USB streams exactly as it does for WASAPI (Figure 21).
They change nothing at the USB layer, and the E2x2 has an ASIO driver of its own already (Section 12).

![Figure 21](figures/framework_e2x2_route_wrapper.png)

*Figure 21. A universal ASIO driver, ASIO4ALL or FlexASIO, rejected: it reaches the E2x2 through Windows' audio
interfaces and Topping's driver, which starts and queues the USB streams as before [FD17].*

**Windows' own USB Audio 2.0 class driver** supports only explicit feedback for an asynchronous playback endpoint, not
implicit feedback [FD4]. The E2x2 declares no feedback endpoint, only its capture endpoint as the playback's implicit
feedback (`e2x2_lsusb_v.txt`, endpoint 0x81, "Implicit feedback Data"; Section 10.3), so this driver cannot run the
E2x2's playback (Figure 22).

![Figure 22](figures/framework_e2x2_route_inbox.png)

*Figure 22. Windows' own USB Audio 2.0 class driver, rejected: it needs a feedback endpoint for an asynchronous
playback, and the E2x2 has none [FD4].*

**Microsoft's low-latency class driver.** Microsoft develops a new USB Audio Class 2 driver "optimized for
low-latency musician scenarios", with an ASIO interface, together with Yamaha and Qualcomm. It is open source under
the MIT licence and is to ship in Windows; no public release exists yet [FD18]. Its code, read at the commit of
25 December 2026, does in the kernel what Linux's flag does:

- It starts both streams in one frame. It sets the next frame of the capture, the playback and any feedback endpoint
  to the current frame, shifts the playback by `OutputFrameDelay`, 0 by default, delays the first transfers by
  `FirstPacketLatency`, 20 frames, and then submits all its transfers for both directions at once
  (`StreamObject.cpp`, from line 259; `AudioIsochronousEngine.cpp`, lines 1112 to 1135 [FD18]).
- It keeps several transfers queued: `MaxIrpNumber` transfers per direction, 4 by default on x64 and 8 on ARM64, each
  of `ClassicFramesPerIrp` frames of 1 ms. For a high-speed device a table sets that number from the ASIO buffer size,
  3 at 256 frames and 4 at 512 frames and more (`AudioIsochronousEngine.cpp`, lines 52 to 74; `UAC_User.h`, lines 36
  to 56 [FD18]). As each transfer completes and is replaced, the queue holds between one transfer fewer than all and
  all of them, so the playback is queued ahead by

$$
t_\mathrm{lead} \in \left[ \left( N_\mathrm{IRP} - 1 \right) n_\mathrm{ms} , \; N_\mathrm{IRP} \, n_\mathrm{ms} \right]
\times 1\ \mathrm{ms} ,
\tag{36}
$$

  with $N_\mathrm{IRP}$ the transfers per direction and $n_\mathrm{ms}$ the frames per transfer. For
  $N_\mathrm{IRP} = 4$ and $n_\mathrm{ms} = 3$, at ASIO buffers of 256 frames, $t_\mathrm{lead}$ runs from
  $3 \times 3 = 9$ to $4 \times 3 = 12$ ms; for $n_\mathrm{ms} = 4$, at 512 frames or more, from $3 \times 4 = 12$ to
  $4 \times 4 = 16$ ms. Under Linux with the flag about 12 ms stay queued (Section 13.1). All four parameters are
  registry settings of the driver (`AudioIsochronousEngine.cpp`, lines 79 to 93).
- It sizes the playback from the capture when the device has no feedback endpoint. Each playback transfer takes the
  sample count of the previous capture transfer and spreads it over its packets, at most one frame above nominal in
  each; until the streams are stable it computes the sizes from the nominal or the measured input rate
  (`StreamObject.cpp`,
  `CalculateTransferSizeAndSetURB`, from line 583, the capture's count at lines 599 to 620 [FD18]).

The project's driver selector puts the driver on one device. A device that the maker's driver holds whole, as
Topping's holds the E2x2, it first hands back to Windows' composite driver [FD18]. The E2x2 would then be a Windows
audio device and an ASIO device of this driver, and no longer Topping's (Figure 23). Until a release, the driver can
be built from its source with Windows' driver kit and Steinberg's SDK, but a kernel driver signed only by its builder
loads only in Windows' test-signing mode, which on a computer with Secure Boot needs Secure Boot turned off [FD19].
Whether it streams the E2x2 cleanly is untested; it is the one existing driver whose code shows the start and the
queue of Linux's flag.

![Figure 23](figures/framework_e2x2_route_lowlatency.png)

*Figure 23. Microsoft's coming low-latency class driver, open: it starts both streams in one frame, keeps 9 to 16 ms
of playback queued (Eq. 36) and sizes the playback from the capture [FD18]; its driver selector puts it on one
device. It has no public release yet.*

### 13.5 The Windows records point at the depth of the queue rather than the start, and Topping's driver already sets the depth

The Linux flag ended slips of two packets that came early in an opening and later on a lattice of 11.5 s (Sections 7
and 8.11). The Windows records show neither. Through WASAPI's shared mode none of 33 openings slipped early, and the
three steps were of $+24$ frames and twice $-2$ frames (Section 6). Through ASIO none of ten openings had an event in
its first 59 s, and the events were capture packets of zeros and playback silences of 26 to 41 packets (Section 12).
A start like Linux's addresses a mechanism that the Windows records do not show.

The queue may matter for the playback silences through ASIO. For 3.3 to 5.1 ms the device played nothing while the
capture ran on and the ASIO position never jumped, and in two of the three openings the loop then kept the silence's
whole length, every sample most likely kept (Section 12.2). That fits a playback stream that the host stopped feeding
for that long and then resumed where it had stopped, and a queue deeper than the gap would have absorbed such a gap if
it came from the host's software (Section 10.2). Topping's driver computes its USB buffers from the ASIO buffer
setting [FD1, Section 3.1], and the slip test through ASIO ran with 256 frames, 1.33 ms (Figure 24). The driver's
settings in the registry, read on 25 December 2026, hold safe mode on and a preferred ASIO buffer of 512 frames at
48 kHz in the mode that scales the buffer with the rate, 2048 frames at 192 kHz. The driver's INF file, version
5.74.0.18179, sets none of the mappings of ASIO buffers to USB buffers or the additional USB OUT buffer that Thesycon
made configurable in version 4.30.0 [U9], so the driver most likely runs with its built-in mapping. The capture-path
events are of another kind: neither the start nor the queue of the playback touches them, and Linux showed one with
the flag set (Section 8.16).

![Figure 24](figures/framework_e2x2_route_buffer.png)

*Figure 24. Topping's driver with a larger buffer, open: the driver sizes its USB queue from the buffer setting of its
control panel or of the ASIO program [FD1, Section 3.1]; its start is not published (Section 10.3). A slip test with a
larger buffer decides whether its queue was the limit (Section 13.5).*

Table 28 sets out the eight routes.

*Table 28. Routes by which a Windows program could have the E2x2's streams started and queued as under Linux with the
playback-first flag. "As Linux" means both streams started in one frame with several milliseconds of playback
queued; "copied" means that each playback packet takes a capture packet's frame count. Sources in Sections 13.2 to
13.4.*

| Route | Figure | Layer | Start of both streams | Playback queued ahead | Playback packet sizes | What it costs | State | Verdict |
|---|---|---|---|---|---|---|---|---|
| The engine on WinUSB | 17 | Engine, Windows' generic driver | Chosen by the engine | Chosen by the engine | 25 frames in every packet but the last (Eq. 35) | A driver swap, a new backend | In Windows since 8.1 | Rejected |
| The engine on libusbK | 18 | Engine, open-source generic driver | As Linux | Chosen by the engine | Copied | A driver swap, the E2x2 out of Windows audio, a new backend | libusbK 3.1.0.0 of July 2021 | Limited |
| The engine on UsbDk | 19 | Engine, filter driver | As Linux | Chosen by the engine | Copied | A filter driver installed, the E2x2 held while the engine runs, a new backend | Last release March 2020 | Limited |
| An ASIO driver of our own on libusbK | 20 | User-mode driver, open-source generic driver | As Linux | Chosen by the driver | Copied | A driver swap, a driver to write and keep | Precedent from 2012 to 2014 | Limited |
| ASIO4ALL or FlexASIO | 21 | Above Topping's driver | Topping's | Topping's | Copied by Topping's driver | Nothing gained at the USB layer | Released | Rejected |
| Windows' class driver | 22 | Windows' kernel driver | Not documented | Not documented | Explicit feedback only | Cannot run the playback | In Windows | Rejected |
| Microsoft's low-latency class driver | 23 | Microsoft's kernel driver | As Linux | 9 to 12 ms at 256 frames, 12 to 16 ms from 512 frames (Eq. 36) | Copied, per transfer | A driver switch for the device; test signing until released | Not released | Open |
| Topping's driver with a larger buffer | 24 | Topping's kernel driver | Not published | From the buffer setting | Copied | Latency | Installed | Open |

Which way to go is the user's decision; the cases are these, and none is chosen:

1. **A slip test with a larger buffer.** The slip test through ASIO with buffers of 2048 frames (Section 12.4, item
   4): ten openings of 500 s, about an hour and a half on the E2x2 as in Section 12.1, with nothing new to build. If
   the playback silences vanish, the deeper queue that Linux's flag also gives is already Topping's to give, at an
   output latency of 14.5 ms instead of 3.5 ms (`framework_plan.md`, Section 110.16). If they remain, the queue of
   Topping's driver is not their cause, or is not deep enough at that setting.
2. **Microsoft's driver, once its preview ships.** Its selector puts it on the E2x2, and the slip test runs through its
   ASIO interface or WASAPI unchanged. Its start and queue are those of Linux's flag, so it tests the whole of Linux's
   behaviour under Windows without code of ours. Before the preview, only a build of our own in test-signing mode,
   with Secure Boot off, can run it.
3. **A USB backend of the engine on libusbK or UsbDk.** The engine starts and sizes the streams itself, with the depth
   of the queue as a setting, and records every packet's status and frame number. It is the most work, it takes the
   E2x2 from every other program while in use, and it is the best instrument for placing the drops under Windows;
   whether a late transfer's samples are sent later or left out is a decision of its own (Section 13.3).
4. **An ASIO driver of our own on libusbK.** As case 3, for every ASIO program, with a driver to write and keep.

Case 1 is the cheapest way to learn whether any driver is needed: if Topping's driver with a deeper queue ends the
playback silences, cases 2 to 4 are left with the capture-path events alone, which none of them addresses by its
start or its queue.
