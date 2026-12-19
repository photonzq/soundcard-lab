## 11. A second reading: the host's USB timing is not excluded, and a later slip changes what follows

A review of this note, which the user asked to have read critically, questioned three of its conclusions: that the
host's USB scheduling cannot cause the slips (Section 8.3), that the device inserts the silence while every packet
of the host arrives on time (Sections 8.4 and 8.14), and that the slips thin out with a time constant of their own
(Sections 7.7 to 7.9). This section records what was checked against the records and the source code, which of the
review's points hold, which needed correction, and what remains open. The practical result stands: the playback-first
flag stopped every playback slip (Sections 8.11, 8.12 and 8.16), and the Linux set-up keeps it (`engine/README.md`,
"Setting up a Linux machine", step 7). The scripts of the checks are in
`scripts_archive/frame_drops_note/review_check/`.

### 11.1 The records' counts hold, with three corrections to this note

Recounted from the results files with the merging rule of Section 7.1, steps on different inputs within 0.1 s whose
sizes agree modulo the tone's period of 192 frames being one event, the Linux runs without the flag hold 175 playback
events in 123 openings, of which 116 slipped, and the runs with the flag none in 22 openings: 17 events in 17 openings
(14 slipped) with the external power and 9 in 6 (6) without it, of 100 s; 94 in 64 (60) of 500 s; 29 in 20 (20) of
1200 s; 11 in 8 (8) of the control; 15 in 8 (8) of the capture-first start (`stats_counts.py`). The recount corrects
three statements of this note:

- Table 19 and Section 8.16 count 177 events. Two of them are each one event listed twice: in the 500-s run's
  openings 28 and 52, at 140.904 s and 394.833 s, input 3 stepped by $-97$ frames and inputs 1 and 2 by $+95$, which
  agree modulo 192 frames, and each has one run of 95 exact zeros, on input 3 only. Merged, the count is 175. The two
  events are 95 frames by their zero runs, not 96 as Section 7.1 has it.
- The control's event at 16.062 s of its opening 8, which Section 8.12 calls a step of minus three packets ($-71$
  frames), has one run of 121 exact zeros, 5.04 packets, and $-71 \equiv 121$ modulo 192: it is an insertion of about
  five packets read across the tone's period. It is the only event of all the runs whose step and zero run differ by
  more than 2 frames, so the digital loop's zero run already resolves the 192-frame ambiguity of an inserted silence.
- The flag's single event, at 1058.214 s of the 1200-s run's opening 10, stepped by $-24$ frames with one run of 24
  exact zeros at 1058.2144 s on all three inputs, a capture-path event as Section 8.16 says.

### 11.2 Section 8.3's bound holds only where the host controller schedules by frame number

Section 8.3 excluded a host that falls behind because a transfer queued on an empty ring starts at least ten
microframes later, which would leave the device without playback for ten packets or more. That rule computes the
frame number the driver writes into the transfer (`xhci_queue_isoc_tx_prepare`, lines 4307 to 4322 [U18]), and the
controller is held to a frame number only on one condition. Linux's USB audio driver submits its transfers without
the flag `URB_ISO_ASAP` (`endpoint.c`, lines 1258 and 1301 [FD9]), and the xHCI driver then writes a frame number
into a transfer only if the controller reports the Contiguous Frame ID capability, bit 11 of its HCCPARAMS1 register;
otherwise it sets SIA, "start isochronous as soon as possible", on every transfer and the controller picks the
microframe itself (`xhci-ring.c`, lines 4141 to 4147; `xhci-caps.h`, `HCC_CFC` [FD10]). Two cases follow:

- With the capability, a transfer that comes too late is placed a whole frame or more later: on an empty ring at the
  current microframe plus the scheduling threshold plus 10, rounded up to a frame (line 4321), and on a running ring
  whose next frame has come too close, at the first valid frame plus one (`xhci_get_isoc_frame_id`, line 4036 [FD10]).
  A gap of eight packets or more follows, and Section 8.3's conclusion holds.
- Without it, the controller starts a transfer that reaches an empty ring as soon as its scheduling threshold allows.
  The playback then resumes a few microframes late and continues from there with every sample kept, the slips'
  signature (Section 11.3).

Whether the Linux computer's controller has the capability is not recorded. Intel's controllers of that generation
commonly print `hcc params 0x200077c1` when they start, a value whose bit 11 is clear: a 200-series chipset's
controller does, and in a laptop of 2017 both its controller at PCI address 00:14.0 and a second one of xHCI version
1.1 do [FD11]. The computer's own boot log names the value for its USB-C port's controller, bus 3, where the E2x2 was
recorded (Section 4.5). An underrun of the playback's ring is reported only as a debug message ("Underrun event on
slot %u ep %u", `xhci-ring.c`, line 2756 [FD10]), which the kernel lines kept by the slip test (Section 8.9) would not
contain, and Linux's USB audio driver reports no xrun when the submitted transfers of an implicit-feedback playback
drain to none (`snd_complete_urb`, `endpoint.c`, lines 573 to 575 [FD9]), so the engine would see nothing either.
Section 4.5's recording does not settle it: usbmon records the transfers that the driver submits and their
completions, not the microframes in which the controller put them on the bus [U11], and the data the host submitted
were continuous whichever way they then went out.

### 11.3 With every sample kept, the delay of each slip must sit upstream of the device's FIFO

Let $A(t)$ be the frames of playback that have reached the device's FIFO, $D(t)$ the converters' sample periods,
$Z(t)$ the frames of silence the device inserted and $L(t)$ the frames it discarded, all counted from the stream's
start. The converters take $D - Z$ genuine frames, so the FIFO holds

$$
Q(t) = Q(0) + A(t) - \left[ D(t) - Z(t) \right] - L(t) \tag{28}
$$

frames. The digital loop keeps every sample through a slip (Section 4.5; the zero runs of Section 5.4 equal the
steps), so $L = 0$. If the host's packets came on time with the sizes copied from the capture (Section 8.2), $A - D$
would stay constant, and across a slip

$$
\Delta Q = \Delta Z , \tag{29}
$$

so every silence of 48 frames would leave the FIFO 48 frames fuller. lib_xua keeps its read position and every
stored sample while it plays silence, and resumes once 604 bytes are stored (`decouple.xc` v3.5.1, lines 236 to 256
and 639 [U26]); its FIFO holds four packets of the largest size, $4 \times 604 = 2416$ bytes (lines 46 and 49 to 58),
room for about four packets of 24 frames, of which it keeps one or two in use. Openings with repeated slips exceed
that: the 500-s run's opening 5 slipped by $+49$ frames at 0.807 s, $+47$ at 176.464 s and $+72$ at 232.881 s, each
with a run of exact zeros of the same length on input 3, 168 frames or seven packets in all. Unless the E2x2's
firmware buffers far more than the reference does, $A - D$ must therefore have fallen by about the silence at each
slip: the host's packets reached the device later after each slip than before, and the stream went on from there.

A host stream that falls $k$ microframes behind gives exactly that signature. At 192 kHz the FIFO plays one packet
while it holds the next (Section 8.4). If packet $j$ and every packet after it arrive $k \ge 1$ microframes late, the
FIFO runs dry at the end of packet $j - 1$, plays silence until it holds two packets again, $j$ and $j + 1$, which
arrive $k$ and $k + 1$ microframes after $j$ was due, and so resumes $k$ microframes after it ran dry:

$$
t_\mathrm{sil} = k \times 125\ \mu\mathrm{s} , \tag{30}
$$

$24k$ frames with every sample kept, and the FIFO back in the state of a start, one packet ahead. A stream two
microframes behind gives the 48 frames of most slips, three or four give the larger ones (Section 7.7). Eq. (30) also
qualifies Section 10.1: the $n$ packets of Table 23 are the silence when the FIFO runs dry while the packets come on
time. When the host falls behind, the silence is the delay, and the prefill only sets how much delay the FIFO absorbs
without any silence, $n - 1$ packets. At 48 kHz, with four packets of margin, a stream two microframes behind would
pass without a slip, and at 96 kHz, with two, it would be on the edge.

Section 8.14's conclusion that the device inserts the silence "while every packet of the host arrives on time" is
therefore not supported by the records. Either the host's delivery fell behind at each slip, as Eq. (29) requires
with the reference firmware, or the E2x2's firmware differs from the reference in more than its names (Section 8.11).

### 11.4 The slips' decay is better described as a change of state after the first later slip

The later slips, from 20 s on, are spread over the openings far more evenly than a rate common to all openings
allows, whatever its course in time. Of the 64 openings of 500 s, 7 had no later slip, 52 one and 5 two, none more:
62 events, which a common rate would leave in $64\, e^{-62/64} = 24.3$ openings without one. Placed independently, 62
events occupy 39.9 openings on average, and 57 or more with a chance of $3.4 \times 10^{-13}$, computed exactly; when
the events of each lattice point are kept together and spread over distinct openings, the chance is
$8.5 \times 10^{-13}$ (`stats_occupancy.py`). The 1200-s run shows the same, 22 later slips in 19 of its 20 openings
against 13.5 expected ($P = 8 \times 10^{-5}$). In every run the variance of the counts per opening is 0.18 to 0.40
times their mean, where a common rate gives 1 and openings that differ in rate give more than 1; only slips that
inhibit each other within an opening give less.

The inhibition follows the first later slip. In the 100 openings of 500 and 1200 s without the flag, Table 13's last
row, 90 slips came in 23 224.8 s before each opening's first later slip, $3.875 \times 10^{-3}$ per s, and 13 in
38 831.6 s after it, $0.335 \times 10^{-3}$ per s, 11.6 times fewer (the inverse ratio 0.086, 95 % interval 0.044 to
0.155), and every run on its own shows the same (Table 25). Counted in lattice points instead of seconds the ratio is
11.3, and an analysis that conditions on each lattice point, and so absorbs any course in time that the openings
share, gives a hazard ratio of 0.096 (0.047 to 0.184; `stats_lattice_state.py`). With one split for every opening the
contrast is as clear: of the 51 openings that slipped between 20 and 200 s, 6 slipped again between 200 and 500 s,
against 36 of the 49 that had not (Fisher's $p = 2.7 \times 10^{-10}$), and splits at 100 and 300 s give $p$ of
$2.4 \times 10^{-9}$ and $3.7 \times 10^{-9}$ (`stats_state_split.py`). It is not a refractory period: the
suppression is weakest in the first minute after the first later slip, a hazard ratio of 0.28, and stays near 0.05 to
0.08 to the end of the 1200-s openings. An early slip, before 10 s, does not start that state: of 42 openings with
one, 37 had a later slip, against 53 of 58 without, and their rates before and after the first later slip are the
same.

*Table 25. The later playback slips (from 20 s on) of the Linux openings of 500 s and 1200 s without the flag, before
and after each opening's first later slip (`stats_state_split.py`).*

| Openings | Before the first later slip | After it | Ratio |
|---|---|---|---|
| 500 s, the night's 64 | 57 in 14 591.0 s, $3.91 \times 10^{-3}$ per s | 5 in 16 165.0 s, $0.31 \times 10^{-3}$ per s | 12.6 |
| 1200 s, 20 | 19 in 6176.9 s, $3.08 \times 10^{-3}$ per s | 3 in 17 434.6 s, $0.17 \times 10^{-3}$ per s | 17.9 |
| The control, 8 of 500 s | 7 in 790.8 s, $8.85 \times 10^{-3}$ per s | 3 in 3053.4 s, $0.98 \times 10^{-3}$ per s | 9.0 |
| The capture-first start, 8 of 500 s | 7 in 1666.0 s, $4.20 \times 10^{-3}$ per s | 2 in 2178.7 s, $0.92 \times 10^{-3}$ per s | 4.6 |
| All 100 | 90 in 23 224.8 s, $3.875 \times 10^{-3}$ per s | 13 in 38 831.6 s, $0.335 \times 10^{-3}$ per s | 11.6 |

The likelihood of slips at the times $t_i$ under a rate $\lambda(t)$, over the spans recorded from 20 s on, is

$$
\ln \mathcal{L} = \sum_i \ln \lambda(t_i) - \sum_\mathrm{spans} \int \lambda(t)\, \mathrm{d}t , \tag{31}
$$

and it compares the descriptions (Table 26, `stats_models.py`). Section 7.7's rate decaying in time,
$\lambda_0 e^{-t/\tau}$ (Eq. 13), gives $\ln \mathcal{L} = -744.65$; a rate $\lambda_1$ until an opening's first
later slip and $\lambda_2$ after it, both constant, gives $-706.81$ with as many parameters, 37.84 higher, or 75.7 in
Akaike's criterion. Letting both rates decay with one $\tau$ adds 0.145 ($p = 0.59$), and the rate of first later
slips alone does not decay ($1/\tau = 3.5 \times 10^{-5}$ per s, 95 % interval $-1.0 \times 10^{-3}$ to
$1.2 \times 10^{-3}$). The decay of Table 9 and Figure 8 follows from the two rates. An opening is still in the first
state at time $t$ with probability $e^{-\lambda_1 (t - 20\ \mathrm{s})}$, so the rate averaged over the openings is

$$
\bar{\lambda}(t) = \lambda_2 + (\lambda_1 - \lambda_2)\, e^{-\lambda_1 (t - 20\ \mathrm{s})} , \tag{32}
$$

which falls toward $\lambda_2 = 0.335 \times 10^{-3}$ per s with the time constant
$1/\lambda_1 = 1/(3.875 \times 10^{-3}\ \mathrm{s^{-1}}) = 258$ s, and Eq. (13)'s fit and Eq. (32) agree within about
10 % from 50 to 800 s, so the binned rates cannot tell them apart. Section 7.7's time constant is therefore, on these
data, the time the openings take to reach their first lattice slip, not a property of the slips. Figure 15 shows the
counts per opening that set the two apart.

*Table 26. Descriptions of the 103 later playback slips of the 100 openings of Table 25, fitted by maximum likelihood
with Eq. (31); AIC is Akaike's criterion, $2 \times$ (parameters) $- 2 \ln \mathcal{L}$.*

| Description | Fitted parameters | $\ln \mathcal{L}$ | AIC |
|---|---|---|---|
| One constant rate | $1.66 \times 10^{-3}$ per s | $-762.31$ | 1526.6 |
| One rate decaying in time, Eq. (13) | $\lambda_0 = 3.77 \times 10^{-3}$ per s, $\tau = 374$ s (267 to 590 s) | $-744.65$ | 1493.3 |
| A rate before the first later slip and one after it | $\lambda_1 = 3.875 \times 10^{-3}$, $\lambda_2 = 0.335 \times 10^{-3}$ per s | $-706.81$ | 1417.6 |
| The same, both decaying with one $\tau$ | $\tau = 3695$ s; $1/\tau$ from $-6.8 \times 10^{-4}$ to $1.33 \times 10^{-3}$ per s | $-706.67$ | 1419.3 |

![Figure 15](figures/framework_e2x2_slip_state.png)

*Figure 15. The 80 Linux openings of 500 s without the playback-first flag (the night's 64, the control's 8 and the
capture-first start's 8) by the number of later playback slips each had from 20 s on, against the numbers that the
two descriptions of Table 26 predict, both fitted to the 100 openings of 500 and 1200 s: a rate decaying in time
(Eq. 13) and a rate before the first later slip and another after it. The notes give the same for the 20 openings of
1200 s. Script: `scripts_archive/frame_drops_note/fig_slip_state.py`; data:
`research_records/e2x2_link/slip_test/`.*

Two more observations bear on the mechanism. The slips that follow a first later slip are larger: 7 of the 13 were
three packets or more, against 3 of the 90 first later slips (Fisher's $p = 8.8 \times 10^{-6}$) and none of the 42
early ones, and all five that came within 58 s of the first one were 71 to 95 frames. Both kinds keep to the lattice:
Rayleigh's $R$ is 0.891 for the 93 first slips after 10 s and 0.842 for the 14 that followed.

The two-hour record of Section 3, which held no slip from 237.6 to 7972.1 s of its stream, does not separate the
descriptions. Eq. (13)'s fits give it a chance of 0.45 to 0.49 (0.32 to 0.59 over $\tau$'s interval); the two rates
give 0.043 (0.007 to 0.14 over $\lambda_2$'s interval), since the stream was in the second state at the record's
start with probability $1 - e^{-\lambda_1 \times 217.6\ \mathrm{s}} = 0.57$. Started from the pages, the record is an
extrapolation either way.

### 11.5 The two saved USB windows: a delayed completion near each slip, and a silence that starts at a transfer boundary

The recordings of Section 4.5 were not kept; their two windows of $\pm 10$ ms around the slips were
(`research_records/e2x2_link/usbmon/usb_2.pcap.window.npz` and `usb_4.pcap.window.npz`). `pcap_slip2.py` kept from
them the submission time of each playback transfer and the completion time of each capture transfer, and gave every
frame of a transfer that one time; the playback transfers' completions, their start frames and the packets' states
were not kept. Every transfer in both windows has 192 frames, eight packets of 24, and playback transfer $j$ carries
the frame numbers of capture transfer $j$ and was submitted 4 to 46 µs after that capture transfer completed: each
playback transfer is queued by the completion of the capture transfer whose sizes it copies (Section 6.5). The checks
are `review_check/usb_*.py`.

The review's numbers reproduce. The submissions of playback transfers are 0.999 ms apart at the median, and in each
window one interval is long, 1.429 and 1.351 ms, and is followed by a short one, 0.599 and 0.541 ms. The cause is one
capture completion that came 0.41 and 0.47 ms late, the only one in each window beyond 0.17 ms, with the playback
submission following it; the completions then return to their 1-ms grid. Had the long interval lain anywhere in its
window, it would have lain as close to the slip with a chance of 0.21 and 0.10, or 0.03 together if only the side
before the slip is counted, a choice made after seeing the data: suggestive, not compelling. How often such delays
occur away from slips the windows cannot show.

On the digital loop the device returned the played samples as a pure delay, each word with its lowest 7 bits
cleared: 182 frames modulo 192 before the slip and 38 after, with a run of 48 zeros between. In both windows the
silence begins at the first frame of a playback transfer and resumes with that same frame, modulo the tone's period;
were the first silent packet any of the eight of its transfer at random, that would happen in both slips with a chance
of 1/64. The transfer that lacked its first packet is the $(10 - k)$-th of the window, where the digital loop's delay
is $182 + 192k$ frames, and the analog loop's delay, 107.714 frames modulo 192 in both openings, makes $k$ the same
in both. The late submission was the 8th transfer in opening 2 and the 9th in opening 4, so for any $k$ the late
transfer and the transfer that lacked its packet coincide in at most one of the two openings: in at least one of them,
the late submission did not itself starve the device. The silence nevertheless lies on the host's 1-ms transfer grid
in both.

The loop's delay also bounds how far ahead of the bus the playback was queued. With the analog loop's delay of about
491.7 frames, a playback transfer reached the bus at most about 1.56 ms after its capture transfer completed, less the
latency of the device's own path, at least about two packets; the playback was queued at most about 1.3 ms, one
transfer, ahead, not the two to four transfers of Section 8.14, which follow from frame-number scheduling (Section
11.2). The bound assumes that no playback packet was discarded before the tone began at 1.59 s. The tone being
periodic in 192 frames, the windows prove the samples kept only modulo one transfer; a lost or repeated transfer of
1 ms would have left far more than two packets of silence.

The windows thus show a delayed completion near each slip, a silence tied to the host's transfers, and a playback
queued about one transfer ahead, but not when any playback packet crossed the bus. The playback transfers'
completions, which usbmon recorded and the windows dropped, would have shown it.

### 11.6 What this changes in the earlier sections, and what would decide

These findings change the reading of several earlier statements, which this note leaves as they were written:
Section 1's first, second, third and last points; Section 4.5's heading, in that the device inserts the silence but the host's
timing may cause it; Section 8.3 (Section 11.2); the last paragraph of Section 8.4, which holds only if the host fell
behind (Eq. 29); the third point of Section 8.5; the time constant of Sections 7.7 to 7.9 and the chance of Section
7.5 (Section 11.4); in Section 8.14, "a slip does not protect what follows", which holds for early slips only,
"Without the flag the openings slip again after a refill", where a later slip lowers the rate about tenfold, and
"Where the fault lies"; the silences of Section 10.1 (Eq. 30); Section 10.2's sentence that the two-packet slips
cannot come from the host's software falling behind, which holds only with frame-number scheduling; and the first row
of Table 24, whose Linux slips may belong to the host's rows.

Two pictures fit the counts, and neither is established:

- **The host.** Under implicit feedback a capture transfer's completion queues the next playback transfer (Section
  6.5). When a completion comes later than the playback ring's lead, the ring runs empty; on a controller without
  frame-number scheduling the next transfer starts as soon as the controller allows, a few microframes late, and the
  stream stays that late (Eq. 30). After such a restart the lead equals the delay that caused it plus the controller's
  threshold, so only a longer delay causes the next slip, a change of state of the kind Section 11.4 found. The flag
  queues about twelve transfers ahead (Section 8.14), more than any such delay; the engine's capture-first start left
  the lead as it was (Section 8.13); and Thesycon's driver queues USB buffers of whole milliseconds (Section 10.2).
  In its simplest form, the late-submitted transfer being the one that goes out late, the two saved windows
  contradict it for at least one slip (Section 11.5); a stall at a transfer boundary that holds back a transfer
  already queued, with the playback only about one transfer ahead, fits both, and fits the silence's start at a
  transfer boundary. Why the delays would fall on the lattice, a beat of the device's clock against the bus (Section
  7.3), this picture does not explain.
- **The device.** A firmware that runs its FIFO dry while the packets arrive on time must keep each silence in the
  FIFO (Eq. 29), which a buffer the size of the reference's can do once at most. A larger buffer would raise the margin
  by each silence and so explain the change of state, and a step on the firmware's own clock grid would explain the
  lattice (Section 8.5); the silence's start at the first packet of a host transfer in both recorded slips it would
  explain only if that step were tied to the bus's 1-ms frames and the transfers to those frames.

Neither picture as it stands explains why the slips after a first later slip are larger.

The observations that would decide, in order of cost, are the user's choice:

1. The controller's capability: the line "hcc params" of the Linux computer's boot log for the controller of bus 3
   (`journalctl -k -b | grep -i 'hcc params'`, and `lsusb -t` or `readlink /sys/bus/usb/devices/usb3` for the
   controller's PCI address). Bit 11 clear allows the host picture; set, it excludes it as Section 8.3 argued.
2. The xHCI driver's own report, switched on alone during an opening without the flag:
   `echo 'module xhci_hcd format "Underrun event" +p' | sudo tee /sys/kernel/debug/dynamic_debug/control`, and the
   same with `format "Miss service interval"`. An underrun of the E2x2's playback endpoint at each slip would show
   that the host's ring ran empty.
3. The recordings of Section 4.5, if they are still on the Linux computer: the completion times of the playback
   transfers against those of the capture, before and after each slip; the host picture predicts a step of
   $2 \times 125 = 250$ µs at a two-packet slip, the device picture none.
4. Openings at 96 and 48 kHz without the flag: the device picture predicts silences of three and five packets, 36 and
   30 frames (Table 23); the host picture, with two and four packets of margin, fewer slips at 96 kHz and few or none
   at 48 kHz from delays of two microframes, any slip being as long as the delay beyond the margin.
5. The review's own proposals: a rolling record of the transfers' times and states around each slip; a kernel module
   that starts the playback first with a selectable number of queued transfers, which separates the start from the
   queue's depth; and a non-periodic sequence on the digital loop, which would also show any lost or repeated samples.
