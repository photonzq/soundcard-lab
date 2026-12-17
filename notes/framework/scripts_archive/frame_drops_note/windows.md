## 10. Under Windows the device's rule is the same, and what sets it off under Linux most likely is not

The E2x2 drops sound under Windows as well, less often than under Linux: the slip test found a step in 3 of 33
openings against 20 of 23 (Section 6), and in use drops do happen there, more rarely. This section asks which of the
findings of Sections 2 to 9 hold for any host by their working principle and which belong to Linux's driver, so that
a drop under Windows can be placed. It follows the path of a playback sample backwards from the converters: the
device's firmware (Section 10.1), the host's USB controller and the transfers its driver queues for it (Section 10.2),
and the way the driver starts the two streams (Section 10.3). Section 10.4 places the drops that Windows does show,
Section 10.5 lists the observations that would decide what remains open, and Section 10.6 answers whether the playback-first start can be had from the program or under Windows.

### 10.1 The device inserts the same silence under any host, and its length depends on the rate

The playback FIFO and the rule by which it starts and restarts are the device's firmware (Sections 6.5 and 8.4). A
host cannot change them; it can only deliver its packets earlier or later. Whatever the host and its system, a
playback packet that reaches the E2x2 later than the FIFO's margin allows makes the device play silence until the FIFO
holds its prefill again, and the host's samples are then played later by the length of that silence, none of them
lost. This part of the findings carries over to Windows unchanged.

The prefill does not follow the rate in use. XMOS's reference firmware sizes it at compile time from the highest rate
it is built for, $f_\mathrm{max}$, with 4 bytes per sample whatever the format (`decouple.xc` v3.5.1, lines 28, 39
and 57 [U26]):

$$
B_\mathrm{pre} = \left( \left\lfloor \frac{f_\mathrm{max}}{8000\ \mathrm{s^{-1}}} \right\rfloor + 1 \right) \times 4 \times N_\mathrm{ch} + 4 , \tag{24}
$$

in bytes, with $N_\mathrm{ch}$ the playback channels and the last 4 bytes the length word stored with each packet. For
the E2x2, $f_\mathrm{max} = 192$ kHz and $N_\mathrm{ch} = 6$ (`framework_plan.md`, Section 65.1), so
$B_\mathrm{pre} = (24 + 1) \times 4 \times 6 + 4 = 604$ bytes at every rate, the value Eq. (7) gives at 192 kHz. A
packet of $N_k$ frames is stored as $4 N_\mathrm{ch} N_k + 4$ bytes, with $N_k$ the floor or the ceiling of
$f_s \times 125\ \mu\mathrm{s}$ (Eq. 2). The FIFO plays again once the $n$ packets that have arrived since it ran dry
reach the prefill, $n$ being the smallest number with

$$
\sum_{k=1}^{n} \left( 4 N_\mathrm{ch} N_k + 4 \right) \ge B_\mathrm{pre} . \tag{25}
$$

One packet arrives every microframe, so the silence an underflow inserts lasts

$$
t_\mathrm{sil} = n \times 125\ \mu\mathrm{s} , \tag{26}
$$

or $n N_\mathrm{packet}$ frames. Once the FIFO plays, it holds between $n - 1$ and $n$ packets, each arriving packet
replacing the one played, so a packet may come late by up to

$$
t_\mathrm{late} = (n - 1) \times 125\ \mu\mathrm{s} \tag{27}
$$

before the read pointer reaches the write pointer at the end of a packet and the FIFO underflows (`decouple.xc`,
line 639 [U26]); at 192 kHz this is the margin of about one packet of Section 8.4.

At 48 kHz a packet holds 6 frames and is stored as $4 \times 6 \times 6 + 4 = 148$ bytes. Four packets make
$4 \times 148 = 592 < 604$ bytes and five make $740 \ge 604$, so $n = 5$ by Eq. (25):
$t_\mathrm{sil} = 5 \times 125 = 625$ µs, 30 frames, by Eq. (26), and $t_\mathrm{late} = 4 \times 125 = 500$ µs by
Eq. (27). At 96 kHz a packet is stored as 292 bytes, $2 \times 292 = 584 < 604$ and $3 \times 292 = 876 \ge 604$, so
$n = 3$, 375 µs or 36 frames of silence and 250 µs of margin. At 192 kHz, $2 \times 580 = 1160 \ge 604$ while one
packet is not enough, so $n = 2$, 250 µs or 48 frames and 125 µs. Table 23 and Figure 13 give every rate the E2x2
offers; at 44.1, 88.2 and 176.4 kHz the packets alternate between two sizes, and the number of packets is the same for
either order.

*Table 23. The E2x2's playback FIFO by XMOS's reference firmware at each rate the device offers: the packets that
must arrive before it plays (Eq. 25, with the prefill of 604 bytes of Eq. 24), the silence an underflow inserts
(Eq. 26) and the lateness a packet may have once it plays (Eq. 27). Inferred from lib_xua v3.5.1 [U26], not measured;
`scripts_archive/frame_drops_note/prefill_by_rate.py` computes it.*

| Rate (kHz) | Frames per packet | Bytes per packet stored | Packets to the prefill, $n$ | Silence of an underflow | Lateness a packet may have |
|---|---|---|---|---|---|
| 44.1 | 5 or 6 | 124 or 148 | 5 | 625 µs, 27 or 28 frames | 500 µs |
| 48 | 6 | 148 | 5 | 625 µs, 30 frames | 500 µs |
| 88.2 | 11 or 12 | 268 or 292 | 3 | 375 µs, 33 frames | 250 µs |
| 96 | 12 | 292 | 3 | 375 µs, 36 frames | 250 µs |
| 176.4 | 22 or 23 | 532 or 556 | 2 | 250 µs, 44 frames | 125 µs |
| 192 | 24 | 580 | 2 | 250 µs, 48 frames | 125 µs |

![Figure 13](figures/framework_e2x2_prefill_by_rate.png)

*Figure 13. The lateness a playback packet may have before the E2x2's FIFO runs dry (blue) and the silence an
underflow then inserts (red), at each rate the device offers, by XMOS's reference firmware with its prefill sized
from 192 kHz (Table 23); the number over each red bar is the packets the FIFO must hold before it plays again.
Inferred, not measured. Script: `scripts_archive/frame_drops_note/fig_prefill_by_rate.py`.*

Three consequences follow, each holding only as far as the E2x2's firmware keeps the reference's FIFO, which it does
not in every respect (Sections 6.5 and 8.14):

- The tests of Sections 2 to 9 ran at 192 kHz, the rate at which the device's margin is smallest. At 48 kHz a packet
  may come four times as late, 500 µs against 125 µs, before the device inserts
  anything, and at 44.1 kHz as well. A timing fault that slips the E2x2 at 192 kHz may therefore leave it untouched
  at 48 kHz, under either system, and a drop that the device inserts at 44.1 or 48 kHz needs a packet four times as
  late. A single packet lost on the way would no longer empty the FIFO either: it removes one of four to five packets.
- A slip at 48 kHz would last 30 frames, five packets, and not the 12 frames that Section 2.1 expected for two packets
  of 6 frames. The zero-run rule of Section 9.1, more than 10 exact zeros, catches it all the same.
- Openings at 48 kHz under Linux without the playback-first flag test both points at once: few or no slips, and any
  slip a step of 30 frames with a run of 30 zeros on a digital loop, if the firmware follows the reference; steps of
  12 frames would show that it sizes its prefill from the rate in use.

### 10.2 Between the host's software and the device, the host controller keeps the packets on time

Once an isochronous stream runs, the host's USB controller sends the packets that its driver has queued, one in each
microframe for the E2x2 (`framework_plan.md`, Section 65.1), on the bus's clock and without the processor. The host's
software only refills that queue ahead of time. A delay in the software, an interrupt or a deferred procedure call
(DPC) that runs long, a thread scheduled late, a page fault, therefore reaches the device only when it exceeds the
lead of the queued transfers, and then it removes whole transfers rather than delaying a packet by a fraction of one.
Under Linux a transfer submitted to an empty ring starts at least 10 microframes later (Section 8.3 [U18]). Under
Windows the USB stack discards every packet of a transfer whose frame has already passed, with a status such as
`USBD_STATUS_ISO_NOT_ACCESSED_LATE`, and since a high-speed transfer's start frame is counted in frames of 1 ms, a
transfer one frame late can lose up to eight packets [FD5, "Specify the starting USB frame number for the transfer"].
Under either system the device then goes without playback for whole frames of packets, ten or more under Linux and
up to eight for each frame of 1 ms under Windows, not for two packets. The two-packet slips of the
E2x2, with every sample kept, cannot come from the host's software falling behind (Section 8.3), and that conclusion
does not depend on the system.

What differs between the systems is the lead. Linux's driver keeps two to four transfers of 1 ms queued without the
playback-first flag and about twelve with it (Section 8.14). Thesycon's driver keeps two layers of buffers, the
USB streaming buffers, sized in whole frames of 1 ms because the isochronous transfer is driven by the USB clock, and
the ASIO buffers, set by the user; the driver computes the USB buffer from the ASIO buffer setting and the sample rate
[FD1, Section 3.1, page 24]. Its earliest releases already raised the default streaming buffer "to tolerate DPC
latencies" [FD2, V0.22]. How many USB buffers it queues for a given setting is not published; since version 4.30 the
mapping lies in the registry [U9], and the openings of Section 6 ran with a buffer of 2048 samples, 10.7 ms at
192 kHz (Section 6.5). Microsoft's guidance for media is that DPCs run no longer than 100 µs and interrupt routines no
longer than 25 µs, and that one running longer than 1 to 3 ms can affect media; some third-party drivers run at
dispatch level for 10 ms or more [FD6, "Analyzing audio and video glitches" and "Impact of third-party drivers and
apps"]. A delay of that size is absorbed by a lead of several milliseconds and is not by a lead of one or two, so a
deep queue protects a Windows host from the usual software delays; a delay longer than the lead still produces a gap
of whole transfers.

The one documented failure of this kind with an XMOS device and Thesycon's driver lies one layer lower, in the host
controller itself [FD3]. On particular laptops the data from the host showed runs of zeros and the driver's count of
empty packets rose; Thesycon found sections of the USB traces in which the host did not request data from the device
at all (comment of 22 February 2023). A build of the driver with a larger USB buffer by default, version 5.57.0, cured
it at 44.1 and 48 kHz, while at 192 kHz it still glitched now and then (2 March 2023). The cause was the PCIe link
state power management of the power plan, which raises the DMA latency of the xHCI controller: switching it between
maximum power savings and off made the glitches come and go (3 April 2023). The setting chooses which low-power state
a PCIe link may enter when it is idle [FD7]. Two things carry over from that case. A controller that misses its
service intervals is a fault below every software buffer, which a deeper queue eases but does not remove; and with
implicit feedback the playback depends on the capture stream, so a capture stream that the host stops serving
disturbs the playback as well, under Windows as under Linux, where a capture packet without frames or with an error
leaves its mark in the copied sizes (Section 8.14). That 192 kHz remained the hard rate fits Table 23, where the
device's margin is smallest at 192 kHz, though in that case the zeros came from the host and the device's share is
not separated.

### 10.3 What sets the slips off under Linux is the start of the playback, and Windows shows no sign of it

Under Linux the slips depend on how the playback begins: with the playback-first flag, which changes only the start
(Section 8.14), none came in 8 openings of 500 s and 14 of 1200 s, and without it 8 of 8 openings slipped on the
same evening (Sections 8.11, 8.12 and 8.16). The early slips, within 2 s, came in 9 of 23 openings of 100 s (Section 5.4). Under Windows none of
33 openings slipped within 15 s, 22 of them after a fresh plug-in, where Linux's rates predict about 23 steps before 20 s
(Section 6.2), and none of the three steps had the size of the device's refill, two packets (Section 6.3). In 3300 s of
openings the device's own mechanism therefore did not show under Windows at all.

Thesycon documents little of how its driver starts the streams. With a recording path it takes the incoming sample
stream as the clock reference for the outgoing one [FD1, Section 2.2, page 15], implicit feedback since its version
0.21 of December 2009, in which the device's feedback endpoint receives no IN tokens [FD2, V0.21]. In 2011 its record
path carried null samples for a hold-off of 3 s after the last client had gone, and an interface was added to set a
device's streaming mode to "power saving" or "always on"; in 2012 the hold-on interval became a registry setting that
can be turned off [FD2, V1.28.0 and V1.58.0]. Today's defaults are not published, nor whether the playback is
started with the capture, before it, or after its first transfers. Microsoft's own class driver for USB Audio 2.0,
which Thesycon developed, supports only explicit feedback for an asynchronous OUT endpoint [FD4, "Audio streaming" and
"Driver development"], while the E2x2 declares no feedback endpoint, only its capture endpoint as the playback's
implicit feedback (`framework_plan.md`, Section 65.1, and Section 8.8). Under Windows the E2x2 therefore plays
through Topping's build of Thesycon's driver, and the comparison of Section 6 sets two drivers with implicit feedback
side by side.

Three cases would explain why the device's refill did not show under Windows, and the records do not tell them
apart:

- The driver submits the playback's first transfers with or before the capture's, as Linux's driver does with the
  flag. Section 8.14 found the start to be the one thing the flag changes that the device can feel.
- The streams were already running when an opening began. The openings followed each other about 108 s apart, with a
  few seconds between the end of one record and the start of the next; a hold-on interval longer than that, or an
  "always on" mode, would have kept the device streaming between openings, and the fresh plug-ins would have started
  the streams when the device was enumerated rather than with the opening. Section 6.4 took the streams to start with
  each opening after a plug-in, which holds only if the driver stops them between openings.
- The driver queues several milliseconds of playback from the first packet on. That is the other part of what the
  flag changes under Linux, and Section 8.14 found it to matter only to a host that falls behind; it is listed for
  completeness.

The lattice of Section 7.2 carries over in principle and not in its numbers. By Eq. (10) its period is the packet's
length over the fractional difference of the device's sample clock and the host controller's microframes. Every host
has such a clock, but another computer's controller differs by another fraction, so a Windows computer that let the
device slip on a lattice would show another period, as the dropouts of Table 14 changed period with the computer.

### 10.4 The drops that Windows does show most likely come from the host's side

The three steps under Windows were one of $+24$ frames, a single packet, and two of $-2$ frames, each with two
disturbances of the tone 8 to 14 ms apart (Section 6.3). None has the device's two-packet size. A step of $-2$ frames
removes frames from the path, which neither the device's refill nor a gap of whole packets does: a lost or inserted
run of packets moves the loop by a multiple of 24 frames, and $-2$ frames, or $+190$ read modulo the tone's period of
192 frames, is none. Which stage of the shared-mode chain, Windows' audio engine or the driver, removed them is not
established. The step of $+24$ frames has the size of one packet, which the device's refill at 192 kHz, two packets,
does not give either. Table 24 sets out the mechanisms
that the layers of Sections 10.1 and 10.2 allow, what each delivers to the device, and the mark each leaves in the slip
test; Figure 14 places them along the playback's path.

*Table 24. Ways the E2x2's playback can drop under any host, by the layer where they act. The sizes are the device's
at 192 kHz (Table 23 for other rates) and Windows' discard of late packets [FD5]; the last column says where each was
seen.*

| Mechanism | Layer | What reaches the device | Mark in the slip test | Seen |
|---|---|---|---|---|
| The device's FIFO runs dry while the host's packets arrive on time, and refills | Device firmware (Section 10.1) | Every packet, on time | A lasting step of $+n$ packets ($+48$ frames at 192 kHz), every sample kept; on a digital loop a run of exactly as many zeros | Linux, 26 slips in 23 openings of 100 s (Section 5.4) and many more in the longer runs (Section 7) |
| The host's software falls behind the queued lead (long DPC or interrupt, dispatch-level work, page faults) | Host driver and audio stack | No packets, or empty ones, for one transfer or more; late packets are discarded | A gap of 1 ms or more; samples lost or delayed by the host's choice, and the device's refill on top if its FIFO runs dry | Not seen in these tests; Microsoft's and LatencyMon's guidance address it [FD6, FD8] |
| The host controller misses its service intervals (PCIe link power states, DMA latency) | Host controller | Missing or zero-filled packets, in both directions | Runs of zeros from the host, gaps; with implicit feedback the playback follows the capture's faults | An XMOS reference design under Thesycon's driver [FD3] |
| Frames dropped or added in the host's chain (rate matching, mixing) | Host audio stack | Every packet, on time | A step of a few frames, sign either way, no run of zeros | Windows, the two steps of $-2$ frames (Section 6.3); stage not established |

![Figure 14](figures/framework_e2x2_drop_layers.png)

*Figure 14. The playback's path from the program to the E2x2's converters under either system, with the layer at
which each mechanism of Table 24 acts and the mark it leaves. Only the device's own refill keeps every sample and
inserts a fixed number of packets of silence; the host-side mechanisms lose whole transfers or move frames. Script:
`scripts_archive/frame_drops_note/fig_drop_layers.py`.*

For the drops that happen under Windows in use, Table 24 gives the reading. A drop of a millisecond or more points at the
host: its software falling behind the driver's lead, or its controller missing service intervals, both of which the
deeper queue under Windows makes rarer than a thin one would, and neither of which is specific to the E2x2. A drop of
exactly $n$ packets with every sample kept points at the device's refill, which under Windows did not show in these
tests and at 44.1 or 48 kHz needs a packet four times as late as at 192 kHz (Section 10.1). The working principle of
Sections 2 to 9 thus carries over in its device part, the FIFO's refill and its sizes, and in its USB part, the host
controller's timing and the lattice it could produce; the trigger found under Linux, the order in which the driver
starts the two streams, does not, as far as the 33 openings show.

### 10.5 Observations that would place a Windows drop

Which to make, and in what order, is the user's choice:

- Openings in exclusive mode under Windows at 192 kHz (Section 5.5 gives the command), which remove Windows' audio
  engine from the chain; steps of a few frames that vanish there would point at the shared-mode chain.
- Openings at 48 kHz, without the playback-first flag under Linux and in either mode under Windows: under Linux they
  test Table 23 (steps of 30 frames, and fewer of them), and under Windows they show whether the steps change with
  the rate.
- A digital loop under Windows, rendering 'Playback 3/4' and recording 'Loopback 1/2', if those carry the device's
  USB channels 3 and 4, which is not established (Section 5.5). A run of exact zeros as long as the step marks the
  device's refill, and the loop's sequence shows whether samples were lost.
- A USB recording of the start under Windows (USBPcap with Wireshark, Section 8.6): which stream the driver starts
  first, whether the streams run already before an opening, and, in a long recording, empty packets or capture
  requests that stop, as in [FD3].
- LatencyMon [FD8] running through a long series of openings under Windows, with each step's time compared with the
  longest DPC and interrupt times and the hard page faults it logs, and the series repeated with PCIe link state power
  management off and at maximum power savings [FD3, FD7].
- Openings of 500 or 1200 s under Windows, as under Linux in Section 7, which would show whether later steps come on a
  lattice, and with what period, on that computer.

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
