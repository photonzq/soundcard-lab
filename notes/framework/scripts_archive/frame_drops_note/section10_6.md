### 10.6 The playback-first start is the driver's to give, under Linux and under Windows alike

The user asked whether the playback-first start can be had under Windows as well, and noted that starting the streams
in another order from the engine did not help under Linux. Under both systems the order in which the two USB streams
start is decided inside the kernel's driver, below everything a program controls.

Under Linux, with implicit feedback, the driver starts the playback's endpoint together with the capture endpoint that
paces it, and holds the playback's first transfers until capture transfers have come back (Section 8.14; `endpoint.c`,
`snd_usb_endpoint_start` [U8]). A program only opens, configures and starts the two ALSA streams, and in whatever order
it does so, the hold applies when the playback starts. The engine's capture-first start of Section 8.13 shows it: the
capture already streamed when the playback started, yet the playback's first packet still came 2 or 3 ms after a
capture transfer had completed, and all 8 openings slipped (Table 18). Starting the playback before the capture from a
program would not change it either, since preparing the playback starts the capture's endpoint as the source of its
packet sizes (Section 8.14) and the hold then applies in the same way. Only the driver's flag, a module option that
the administrator sets, changes the start; `engine/README.md`, "Setting up a Linux machine", step 7, gives the
procedure for each kernel. A program can at most read the option, which every user may read
(`/sys/module/snd_usb_audio/parameters/quirk_flags`), and warn when an E2x2 is used without it; whether the program
should do that is the user's decision.

Under Windows the order is the driver's as well. Topping's driver, Thesycon's TUSBAudio, runs in the kernel and takes
the capture stream as the clock reference for the playback [FD1, Section 2.2]. When and in which order it starts the
two isochronous streams is not published, and none of its documented settings names it: the buffer size, from which it
computes its USB buffers [FD1, Section 3.1], the safe mode [FD1, Section 3.1.2], the registry's mapping of ASIO
buffers to USB buffers and an additional USB OUT buffer [U9], and the streaming modes and the hold-on interval of its
programming interface and registry [FD2, V1.28.0 and V1.58.0]. A program reaches the driver only through Windows'
audio stack. In shared mode Windows' audio engine stands between them and runs the device's streams for every program
that uses the device, so a program's order of starting its streams reaches the driver at most indirectly; in exclusive
mode a program's start runs the driver's streaming pins, and whether the driver then starts the USB streams in that
order is not documented.

The records give no reason to try. The device's refill did not show in 33 openings under Windows (Sections 6.2 and
6.3), so the driver's own start already leaves the device its margin, whatever that start is, and the steps that did
come under Windows were of other kinds (Section 10.4), which a playback-first start would not touch. Should the refill
show under Windows, as steps of two packets at 192 kHz with every sample kept, a USB recording of the start (Section
10.5) would show how the driver started the streams in that opening, and exclusive-mode openings with the program
starting the render stream before the capture, and the other way round, would show whether a program's order reaches
the device at all. The engine has no option for that order since the change of Section 8.13 was reverted, so those
openings need a change to the engine, which is the user's to decide.
