# The E2x2's frame drops: two USB packets of silence in its playback, and what carries over to Windows

## 1. The interface inserts silence into its playback, mostly under Linux, and starting the playback first stops it

Several of the program's measurements rely on a fixed alignment between the output's frames and the input's: a
single-channel frequency response, the lock-in's phase, and the offset that the FRA and the scope's generator trigger
share (`framework_plan.md`, Sections 24.5 and 24.6). On the Topping E2x2 that alignment slips. The interface inserts two
USB packets of silence into its playback, 48 frames or 250 µs at 192 kHz, and every later output frame reaches the
converters that much later. At 1 kHz the lock-in's phase then steps by 90°. This note gathers the investigation of
these frame drops, which the plan held in its Sections 65.4 and 65.5, 67, 69, 70, 72, 74, 75 and 77. Section 10 asks
whether the findings carry over to Windows, where such drops happen more rarely but do happen, and Section 11 records a second, critical reading of the mechanism, which finds the host's USB timing not excluded and the slips' decay better described as a change of state after the first later slip; the earlier sections have
been revised to agree with it. Section 12 records the slip test through ASIO under Windows, and Section 13 asks whether a driver of one's
own could give Windows what the flag gives Linux.

The investigation established the following:

- **The device inserts the silence; what starves it is open.** The playback that the host submitted ran on unbroken
  through a slip (Section 4.5), and in the slip test the device's digital loop of the playback showed a run of exact
  zeros as long as each slip, with every sample kept (Section 5.4). On a host controller that schedules its
  transfers by frame number, a host that fell behind would have left out at least ten packets, not two (Section 8.3);
  on one that does not, a playback stream that resumes a few microframes late gives exactly the observed signature,
  and keeping every sample through repeated slips even requires that the host's packets reached the device later
  after each slip, unless the E2x2's FIFO is far larger than the reference's (Sections 11.2 and 11.3).
- **Two packets fit the firmware's playback buffer.** XMOS's reference firmware, on which the E2x2's is built to
  judge by its descriptors (Section 8.11), keeps about one packet of margin in its playback FIFO and, after an
  underflow, plays silence until it holds one packet of the largest size again: two packets of 24 frames at 192 kHz
  if the FIFO ran dry while the packets came on time (Section 8.4, Eq. 7). A playback stream that falls two
  microframes behind gives the same two packets (Eq. 30).
- **Under Linux the slips follow the stream's start.** In openings of 100 s, 20 of 23 slipped, most of them within 2 s
  of the streams starting (Section 5.4). The later slips come on a lattice of 11.5 s counted from the streams' start
  (Section 7.2), and an opening's first later slip lowers the rate of further ones about tenfold, so that, averaged
  over the openings, the slips thin out over the first minutes (Sections 7.7 to 7.9 and 11.4). A record of two hours,
  most likely started from the pages, held none (Sections 3 and 7.5), and the external power supply made no
  difference (Section 5.4).
- **Under Windows they are rare and look different.** The same test found a step in 3 of 33 openings, none within the
  first 2 s, even when every opening started the device afresh; two of the three steps shortened the loop instead of
  lengthening it (Section 6).
- **Under Linux, starting the playback first stops them.** The Linux driver's `playback_first` quirk flag, which
  submits the playback's transfers without waiting for the capture's first packets, removed every playback slip: none in
  8 openings of 500 s and none in 14 openings of 1200 s, 4.7 h (Sections 8.11 and 8.16), while the control without the
  flag slipped in all 8 of its openings (Section 8.12). The engine starting the capture first did not help (Section
  8.13). The flag changes how the playback begins and, with it, how far ahead the playback stays queued for the
  whole stream, about twelve transfers of 1 ms instead of about one (Sections 8.14 and 11.5); which of the two stops
  the slips is not established (Section 11.6).
- **The program now flags what it cannot prevent.** The engine reports runs of exact zeros on a live input, the trace
  that inserted silence leaves on a digital path (Section 9). The flag's long run had one event of that new kind, a
  capture packet of zeros (Section 8.16).
- **What carries over to Windows is the device's part.** The FIFO's refill is the firmware's and the same under any
  host; by XMOS's reference firmware, whose prefill is sized from 192 kHz, a packet may come four times as late at
  44.1 or 48 kHz as at 192 kHz before the device inserts anything (Section 10.1). Delays in the host's software reach
  the device only when they exceed the transfers queued ahead of the bus (Section 10.2). What the flag changes under
  Linux, the start and the queue's depth, has no counterpart in the Windows records, where none of the three steps
  had the size of the Linux slips and the drops most likely come from the host's side (Sections 10.3 and 10.4).
- **Through ASIO the drops remain, of two kinds.** In ten openings of 500 s through ASIO under Windows, three
  openings had a playback slip, a silence of 26 to 41 packets, and three capture-path events came, a packet of
  zeros in the capture that shortens the loop by one packet, which Linux showed once in all its runs; none came
  in the first minute, and the ASIO position never jumped (Section 12).
- **A driver of one's own is possible under Windows, but the records point first at the queue.** A program can
  start the E2x2's streams in one frame and size its playback from the capture itself through the libusbK or UsbDk
  driver, not through WinUSB, whose writes fill every packet to the endpoint's maximum. ASIO4ALL and other
  universal ASIO drivers sit above Topping's driver and change nothing at the USB layer, and Microsoft's coming
  low-latency class driver, not yet released, starts and queues the streams as Linux's flag does. The Windows
  records show none of the slips that the flag ended, and their playback silences fit a queue that ran empty,
  which Topping's driver sizes from its buffer setting, so a slip test with a larger buffer comes first
  (Section 13).

Sections 2 to 9 are the plan's sections, moved here whole, with their own text, dates and records. Their headings
keep the plan's order, and Section 2 holds the two subsections of the plan's Section 65 that found the first slips.
This note numbers its sections, equations, tables and figures on its own; a reference to `framework_plan.md`,
`interfaces.md` or `gain_stability.md` names that note's own section, equation or table. Each moved section of the plan
keeps its heading there, with a line naming its section here and the numbers that its equations, tables and figures
have in this note, so that references from other notes and from the code still resolve. The scripts stay in
`scripts_archive/e2x2_rate/` and the records in `research_records/e2x2_link/`.

## 2. The first slips: the output-to-input alignment moves by two USB packets

These two subsections were plan Sections 65.4 and 65.5, within the plan's Section 65 on the E2x2 as the test setup (`framework_plan.md`, Section 65).

### 2.1 The output-to-input alignment can slip by two USB packets

In one of four stepped FRA runs at 192 kHz every point's phase carried an extra delay of the same 48 frames, while
the gain was unchanged. A delay of $N$ frames at the sampling rate $f_s$ turns the phase at frequency $f$ by

$$
\Delta\varphi(f) = -360^\circ \, \frac{f N}{f_s} . \tag{1}
$$

With $N = 48$ and $f_s = 192$ kHz, Eq. (1) gives $-86.3^\circ$ at 959.4 Hz, where the run read $94.55^\circ$ against
$-179.11^\circ$ in the other runs, a difference of $273.66^\circ \equiv -86.34^\circ$. At 80 kHz it gives
$-7200^\circ$, twenty whole turns, and the 80 kHz point read $127.14^\circ$ in every run. The gain-stability run of
`framework_plan.md`, Section 24.6 stepped by about $-90^\circ$ at 1 kHz, which Eq. (1) also turns into $N = 48$ at 192 kHz.

Each streaming endpoint sends one packet per 125 µs microframe, so a packet holds

$$
N_\mathrm{packet} = f_s \cdot 125\ \mu\mathrm{s} \tag{2}
$$

frames: $192\,000 \times 125 \times 10^{-6} = 24$ frames at 192 kHz, and 6 at 48 kHz. The 48-frame slip is two
packets, 250 µs. In both runs the engine's counters (gaps, discontinuities, position corrections, timestamp errors)
stayed at 0, so the slip happened where the engine does not see it: in the USB stack or in the device, with the
playback moving two packets against the capture that clocks it. In the FRA run either the slip came after the pilot fixed
the alignment and before the first step, or the pilot's alignment was itself two packets off; in the lock-in run
the step came 26.8 s into the run. The cause is open. Three
observations would narrow it: repeated offset measurements (`framework_plan.md`, Section 24.5) on a digital loop over an hour, where a
step shows without the analog path; the same at 48 kHz, where two packets are 12 frames; and the kernel's log of the
USB audio driver at the time of a step. Section 3 analyses a lock-in record of 2.15 h at 192 kHz in which
the alignment held. Section 4 catches a slip in the act: whole packets of silence
inserted into the playback below the program.

### 2.2 Running the check

`frontend/checks/loopback_page_check.py` refuses to start while another engine runs, plays sound on the interface's
outputs only, and takes the interface's name, the rate and the expected loop gain:

```
python frontend/checks/loopback_page_check.py --device E2x2 --rate 192000 --out DIR
python frontend/checks/loopback_page_check.py --device E2x2 --rate 48000 --high-freq 15000 --high 20000 --out DIR
```

`SCM_ENGINE_BIN` and `SCM_GATEWAY_BIN` name other builds; `--shared` starts the engine on PipeWire's default devices
instead of the computer's own card.

## 3. Two hours at 192 kHz on the E2x2 without a slip of the alignment

Section 2.1 found that the output-to-input alignment of the E2x2 can slip by two USB packets, and `framework_plan.md`, Section 24.6 that
the lock-in's phase can step. Every measurement that relies on a fixed alignment, a single-channel frequency response,
a lock-in phase or the offset of `framework_plan.md`, Section 24.5, is only as good as the time the alignment holds. This section analyses a
lock-in record of 2.15 h taken with the program running on the E2x2 at 192 kHz. It uses the search for steps in the
phase and the figure of the phase over the whole record of `gain_stability.md`
(`scripts_archive/lockin_gain_stability.py`); the record's gain stability is not kept here.

### 3.1 The record is one stream of 7735 s, never reopened

The program ran on the Linux computer of `framework_plan.md`, Section 65 with both streams of the E2x2 in exclusive mode at 192 kHz; it was
started once and the streams were not reopened during the record. Demodulators 1 and 2 read inputs 1 and 2 at 1 kHz
with four filter sections of $\tau = 0.1$ s at 10 Sa/s. The levels were $-20.72$ and $-20.97$ dBFS ($R$ = 0.065102
and 0.063228 FS rms). The Lock-in page's history covers 237.6 to 7972.1 s of the lock-in stream, 77 346 frames over
7735 s with no frame missing. The file does not record which outputs played the tone. The record is in
`research_records/lockin_stability/` and the protocol's printed output is
`research_records/lockin_gain_stability_output_e2x2_192k.txt`.

### 3.2 The phase never stepped, and the alignment held to a fraction of a nanosecond

Figure 1 shows both phases over the record. The step search of `gain_stability.md`, Section 5, takes at each frame
the mean over the 2 s after it (from 0.5 s on) minus the mean over the 2 s before it (to 0.5 s before), less the drift
over that spacing, and calls a step any local extreme beyond five robust standard deviations of that statistic. It found
none in either phase or in their difference. The thresholds were 1.01 µrad (input 1), 1.03 µrad (input 2) and 1.71 µrad
(the difference), and the largest values 0.68, 0.96 and 1.44 µrad.

Eq. (1) inverted gives the change of the alignment, in frames, that a phase step $\Delta\theta$ (rad) at the frequency
$f$ means at the sampling rate $f_s$:

$$
\Delta N = \frac{\Delta\theta \, f_s}{2\pi f} . \tag{3}
$$

With the larger threshold, $\Delta\theta = 1.03$ µrad, $f_s = 192$ kHz and $f = 1$ kHz, Eq. (3) gives
$\Delta N = 1.03 \times 10^{-6} \times 192\,000 / (2\pi \times 1000) = 3.1 \times 10^{-5}$ frames, or 0.16 ns: no lasting
change of the alignment larger than that occurred in 7735 s. A slip of two packets, 48 frames, would have stepped the
phase by $-90^\circ$, 1.5708 rad, $1.5 \times 10^{6}$ times that threshold. Over the record the phases moved smoothly,
by 5.81 µrad on input 1 (from $+6.19$ to $+12.00$ µrad) and 6.95 µrad on input 2, which Eq. (3) turns into
$5.81 \times 10^{-6} / (2\pi \times 1000) = 0.92$ ns and 1.11 ns of delay. The two phases drifted together, by $+38.2$
and $+44.0$ nrad/min with a correlation of 0.96, and their difference by $-5.8$ nrad/min.

Once running, the streams therefore held their alignment for 2.15 h. The record does not cover the stream's first
237.6 s, and both slips seen so far came soon after the streams were opened: the FRA run's within about a minute after
the page had reopened both streams at 192 kHz (Section 2.1), the lock-in run's 26.8 s after its stream started
(`framework_plan.md`, Section 24.6). Whether slips happen only in the first minutes after an opening is open; records that start with the
stream, repeated over several openings, would tell; Section 4.3 has five such records.

![Figure 1](figures/framework_lockin_stab_phase_e2x2_192k.png)

*Figure 1. The phase of demodulators 1 and 2 and their difference over the 7735 s of the record, the E2x2 at
192 kHz, 1 kHz, four filter sections of $\tau = 0.1$ s, 10 Sa/s. No lasting step; a slip of two USB packets would step
the phase by $-90^\circ$. Script: `scripts_archive/lockin_gain_stability.py`.*

### 3.3 The gain stability of this record is no longer kept here

The level's and the phase's stability of this record, with the plan's Table 133 and Figures 166 to 168, were removed with the
plan's other gain-stability results; `gain_stability.md` holds the method and a newer record.

### 3.4 A record of 29 minutes with the playback started first: no break

Section 8.11 found that Linux's playback-first flag removed the slips from the slip test. The user also took a lock-in
record with the flag set, on the same evening and from the pages; its phase is searched here for a break with the
protocol of `gain_stability.md`.

The program ran on the Linux computer with the E2x2 at 192 kHz and the flag set as Section 8.7 describes. The lock-in
stream started at about 21:33 on 14 December: the file's name carries 22:04:24, when the stream stood at 1885.6 s, and
the kernel's log shows a stream started at 21:33:03 with the playback's 12 transfers submitted at once, the flag at
work. One demodulator read the tone at 1 kHz through four filter sections of $\tau = 0.1$ s at 10 Sa/s, with the noise
bandwidth of 0.757 Hz; the file does not say which input it read, and the figure calls it input 1. The
Lock-in page's history covers 141.1 to 1885.6 s of the lock-in stream, 17 446 frames over 1745 s with no frame missing.
The level was 0.317746 FS rms, $-6.95$ dBFS; the phase stood at $+122.34^\circ$, the page's auto-phase not having been
used, so the figure shows it about its mean. The record is
`research_records/lockin_stability/lockin_stream-20261214-220424.csv` and the protocol's output
`research_records/lockin_gain_stability_output_e2x2_192k_pf.txt`. Both the output and Figure 2 come from
`scripts_archive/lockin_gain_stability_one_input.py`, which runs every step of `lockin_gain_stability.py` that one input
allows, with that script's functions and parameters unchanged; the ratio, the phase difference and their correlation
need two inputs.

**No break.** The step search of Section 3.2 found no lasting step in the phase. Its threshold was 0.70 µrad and its
largest value 0.61 µrad, $3.9 \times 10^{-7}$ of the $-90^\circ$, 1.5708 rad, that a slip of two USB packets would make;
by Eq. (3) the threshold is $0.70 \times 10^{-6} \times 192\,000 / (2\pi \times 1000) = 2.1 \times 10^{-5}$ frames,
0.11 ns. The largest change of the phase from one frame to the next was 0.36 µrad. The level did not step either
(threshold 15.0 ppm, largest 11.9 ppm). Over the record the phase rose smoothly, by $+38$ nrad/min, within 2.2 µrad
peak to peak (Figure 2).

The record agrees with Section 8.11 but cannot show the flag's effect by itself. The slips of the slip test without
the flag came at a rate that falls as Eq. (13) with $\lambda_0 = 3.397 \times 10^{-3}$ per s and $\tau = 415$ s
(Section 7.7), so Eq. (14) puts in this record's span, $t_a = 141.1$ s to $t_b = 1885.6$ s,
$\mu = 3.397 \times 10^{-3} \times 415 \times (e^{-141.1/415} - e^{-1885.6/415}) = 0.99$ slips, and none with the
chance $e^{-0.99} = 0.37$. The record was also opened from the pages, which start the capture first (Section 7.5).

The record's level and phase stability, with the plan's Figures 187 to 189, was removed with the plan's other gain-stability
results (`gain_stability.md`).

![Figure 2](figures/framework_lockin_stab_phase_e2x2_192k_pf.png)

*Figure 2. The phase of the demodulator about its mean over the 1745 s of the record with the playback started first,
the E2x2 at 192 kHz, 1 kHz, four filter sections of $\tau = 0.1$ s, 10 Sa/s. No lasting step; a slip of two USB packets
would step the phase by $-90^\circ$. Script: `scripts_archive/lockin_gain_stability_one_input.py`.*

## 4. Packets lost or inserted below ALSA: a chopped output and the two-packet slip

On the Linux computer of `framework_plan.md`, Section 65 the E2x2's loops twice came back wrong while the program's own output ring held a
clean sine and none of its counters, ALSA's state or the kernel's log reported anything. Once, a third of the USB
packets were lost and the signal came back chopped; and in a clean connection, two packets of silence were inserted into
the playback once, which is the 48-frame slip of `framework_plan.md`, Section 24.6, and Section 2.1. Both happen below the program, where it cannot
see them, and both change what it measures. This section records how they were found, so that the same probes can tell
next time.

### 4.1 The probes look at both rings and at ALSA's pointers

`scripts_archive/e2x2_rate/e2x2_chop_probe.py` starts the engine on the interface in exclusive mode (as the user's run
script did: `--capture-device E2x2 --render-device E2x2 --rate 192000`), plays 1 kHz at $-10$ dBFS on output 1 (the
cabled analog loop) and output 3 (the device's digital loop), and records for a set time what the engine wrote to its
output ring and what came back on inputs 1 to 3, with the streams' counters, every block record that carries a flag, the
engine's events and ALSA's status of both PCMs every 20 ms. `e2x2_chop_analyse.py` demodulates every whole cycle of the
tone (192 frames at 192 kHz) and reports the cycles whose amplitude falls below half or whose phase moves by more than
0.05 rad, lasting phase steps in frames, and runs of exact zeros. `e2x2_rate_probe.py` counts over 15 s how fast each
stream's write count and ALSA's hardware pointer of each PCM advance against the monotonic clock. Their records are in
`research_records/e2x2_link/`.

### 4.2 A bad connection lost a third of the packets without a trace

After the interface had been unplugged and plugged back into the computer's USB-C port, the output ring held every one
of its 60 000 cycles at $-10.00$ dBFS, while every input came back chopped: at 192 kHz 21 % of the cycles of input 1
fell below half amplitude and 88 % moved in phase by more than 0.05 rad, input 1 held 6389 runs of exactly 24 zero
frames (one packet at 192 kHz, Eq. 2), and the digital loop of input 3 read $-14.6$ instead of $-10.0$ dBFS. The same
happened at 48 kHz (17 % and 95 %) and at 96 kHz (17 % and 94 %), so it was not a matter of the bus's bandwidth.
Table 1 shows where the frames went.

*Table 1. How fast the E2x2's streams advanced at 192 kHz, over 10 or 15 s, in frames per second and in per cent of
192 000.*

| Connection and streams | ALSA capture pointer | ALSA playback pointer | Engine's measured capture rate |
|---|---|---|---|
| Bad connection, both streams | 130 306 (67.9 %) | 191 955 (99.98 %) | 130 140 Hz |
| Bad connection, capture alone | 137 933 (71.8 %) | none | 139 602 Hz |
| Bad connection, playback alone | none | 191 952 (99.97 %) | none |
| Bad connection after one more replug | 140 485 (73.2 %) | 191 966 (99.98 %) | 138 422 Hz |
| After the cable was changed and the first one plugged in again | 192 004 (100.00 %) | 192 004 (100.00 %) | 191 998 Hz |

The capture's pointer advanced at 68 to 73 % of the nominal rate, with or without the playback, while the playback's
advanced at the full rate. About a third of the device's capture packets therefore never reached ALSA, and the digital
loop's zeros show that playback packets were lost on their way into the device as well. Isochronous transfers carry no
retry: a link that corrupts packets loses them silently, while control and bulk transfers (enumeration, the HID channel
of `framework_plan.md`, Section 66) retry and work, so the device looks healthy. ALSA counts no xrun because the capture simply delivers fewer
frames, and the engine's counters flag only what the stream reports. The engine's time rule compares each packet's
position advance with the time since the previous packet (`engine/src/ingest.cpp`, with the 5 ms tolerance set in
`engine/apps/engine_main.cpp`), so a steady loss of a third of the frames, about 0.7 ms on packets about 2 ms apart,
never reached it. The kernel's log held nothing either; the lines
"xHCI host controller not responding, assume dead" and "HC died" that it held came 0.06 to 12 s after each unplugging,
when the Thunderbolt firmware takes the USB-C port's controller off the PCI bus because nothing is plugged in. Unplugging
and plugging the same cable into the same port did not help; changing to another cable and back to the first one did,
so the fault lay in the connection, the plug's seating or its orientation, not in the program or the controller's state.

Only the engine's measured rate showed it: 130 140 Hz against 192 000 Hz. A warning when a stream's measured rate
departs from its nominal rate would have shown the fault at once; the threshold (a crystal's 100 ppm, 0.1 % or 1 %) is
the user's choice, and nothing of it is built.

### 4.3 In a clean connection, two packets of silence were inserted into the playback

In the first 30 s recording after the connection was clean, both pointers advanced at 100.00 % and the digital loop
read exactly $-10.00$ dBFS, but at 23.33 s after the capture started input 3 returned exactly 48 zero frames, two
packets, and from that instant every input lagged by exactly 48.00 frames: the phase of each cycle stepped by
$-1.5708$ rad on inputs 1, 2 and 3 alike and stayed there (Figure 3). The sine resumed after the zeros at the sample
value where it had stopped, so no data was lost: two packets of silence were inserted into the playback between ALSA's
buffer and the device's converter, and everything after them reached the converter 250 µs later. The output ring held a
whole sine, ALSA's playback pointer did not move differently, and the engine's counters and block records flagged
nothing. This is the slip of Section 2.1 and of the gain-stability run of `framework_plan.md`, Section 24.6, now with its mechanism: the
alignment of output and input changes because silence enters the playback path below the program, not because the
capture loses frames.

![Figure 3](figures/framework_e2x2_slip.png)

*Figure 3. The two-packet slip on the E2x2 at 192 kHz. Top, the samples of input 3, the device's digital loop of
output 3, around the 48 zero frames (shaded); bottom, the phase of each 1 kHz cycle of inputs 1 and 3 from 2 s before
to 2 s after, which steps by $-\pi/2$ rad, a delay of 48 frames (Eq. 1), and stays there. Script:
`scripts_archive/e2x2_rate/fig_slip.py`; data: `research_records/e2x2_link/slip_window_192k.npz`.*

Five openings in a row with the clean connection, each recorded by the same probe from about 1.9 s after the capture
started (Table 2), slipped twice: by 48 frames at 23.33 s and by 72 frames, three packets, at 3.59 s after the capture
started. Each slip was a run of exact zeros of whole packets on the digital loop followed by a lasting phase step of the
same number of frames on every input; no opening slipped more than once, and none later than 23.3 s within its record.

*Table 2. Five openings of the E2x2's streams at 192 kHz in a row with the clean connection, each with the probe of
Section 4.1.*

| Opening | Recorded, seconds after the capture started | Slip |
|---|---|---|
| 1 | 1.86 to 31.86 | 48 frames (two packets) at 23.33 s |
| 2 | 1.89 to 61.89 | None |
| 3 | 1.85 to 61.85 | 72 frames (three packets) at 3.59 s |
| 4 | 1.86 to 61.86 | None |
| 5 | 1.86 to 61.86 | None |

### 4.4 Where the slips came from, and what would tell

Of the runs on the two controllers so far, the two slips before this section came on the chipset's USB-A port (the FRA
run of Section 2.1 and the gain-stability run of `framework_plan.md`, Section 24.6), the 2.15 h record of Section 3 on the USB-C port had
none, and the slip of Section 4.3 came on the USB-C port; every slip seen up to then came within about a minute of the
streams opening (the openings of 100 s in Section 5.4 later found slips at any time). The E2x2's playback takes its
packet sizes from its capture (implicit feedback, `framework_plan.md`, Section 65.1), so the host's USB audio driver and the device's own
buffer both hold the playback's timing. A recording of the USB traffic during two slips tells which of them inserts the
silence: the device (Section 4.5).

### 4.5 The device inserts the silence, and the playback that the host submitted ran on unbroken

A recording of the USB traffic of bus 3, the USB-C port's controller where the E2x2 was the only device, told the two
apart. The kernel's USB monitor was loaded (`sudo modprobe usbmon`), the user was given read access to its node
(`sudo setfacl -m u:a:r /dev/usbmon3`), and `scripts_archive/e2x2_rate/usbmon_openings.sh` ran `tcpdump -i usbmon3`
around each of four further openings with the probe of Section 4.1, 35 s each, keeping the recording of an opening
only when the digital loop slipped. Two did (Table 3). `scripts_archive/e2x2_rate/pcap_slip2.py` joins the playback
packets the host submitted (endpoint 0x01) and the capture packets the device returned (endpoint 0x81) into two signals
and demodulates every cycle of the tone, as the probe does.

*Table 3. Four openings of the E2x2's streams at 192 kHz recorded on the USB wire; times from the first packet of
the streams.*

| Opening | The returned digital loop (capture, channel 3) | The host's playback (channels 1 and 3) | Packets the recording dropped |
|---|---|---|---|
| 1 | No slip | Not kept | 0 |
| 2 | 48 zero frames and a step of $-48.00$ frames at 26.35 s | Unbroken: no step, no run of zeros | 0 |
| 3 | No slip | Not kept | 0 |
| 4 | 48 zero frames and a step of $-48.00$ frames at 26.59 s | Unbroken: no step, no run of zeros | 0 |

In both slips the host's playback ran through the whole recording without a phase step and without a run of zeros,
while the capture the device returned held the 48 zero frames on its digital loop and the same lasting step of
$-48.00$ frames on its analog input (Figure 4). Every packet carried 576 bytes (24 frames) or now and then 552 bytes
(23 frames), and the only capture packets with an error status (`EXDEV`, empty) came in the last 0.1 s, when the engine
stopped the streams. The silence therefore enters inside the E2x2, between its USB playback input and the point where
its digital loop and its converter part: the program and the Linux driver send an unbroken signal, and nothing on the
host can see the slip except in the returned signal.

Of the five slips whose time is known, four came between 23.3 and 26.8 s after the streams started (23.33 s in Section
4.3, 26.35 and 26.59 s here, 26.8 s in `framework_plan.md`, Section 24.6) and one at 3.59 s; the 2.15 h record of Section 3, which began
237.6 s after its stream started, had none. The program can live with this in several ways, none of them built and the
choice the user's: wait about 30 s after opening the streams (Section 5.4 later found slips throughout the first
100 s, so no fixed wait avoids them) before measuring anything that relies on the alignment, or
measure the offset of `framework_plan.md`, Section 24.5 again after that time; keep the streams open rather than reopening them; on an
interface with a digital loop, play a timing pilot on a loop channel, which shows every slip exactly and lets the
program correct its alignment; and report the behaviour, with these recordings, to the interface's maker. Runs of
exact zeros on the inputs do not reveal the slip in a measurement through the converters: in both slips of Table 2
the digital loop returned the inserted frames as exact zeros, but the analog input 1 had no run of even 8 exact zeros,
only a dip of two or three cycles and the same lasting step (`research_records/e2x2_link/run_fixed` and `slip192_2`),
because the silence passes the device's converters and comes back with their noise. The recording shows what the
host submitted, not the microframes in which the controller sent it: usbmon records the transfers at the driver, and
the analysis kept only the playback transfers' submissions and the capture transfers' completions (Sections 11.2 and
11.5).

![Figure 4](figures/framework_e2x2_wire.png)

*Figure 4. A slip on the USB wire, opening 2 of Table 3. Top, channel 3 of the playback packets the host submitted
to the E2x2, from the first frame submitted at the packet time of the returned zeros; bottom, channel 3 of the capture
packets the device returned, its digital loop of output 3, from the first of the 48 zero frames (shaded). Script:
`scripts_archive/e2x2_rate/fig_wire.py`; data: `research_records/e2x2_link/usbmon/usb_2.pcap.window.npz`.*

## 5. A slip test anyone can run: how often an interface's alignment slips, and under which conditions

Section 4 found that the E2x2 inserts whole packets of silence into its playback after its streams open, which
moves the output-to-input alignment by 48 or 72 frames at 192 kHz. How often that happens, and whether it depends on
the conditions, such as the power supply, the port, the cable, the rate or the host's load, needs many openings under
each condition. `frontend/checks/loopback_slip_test.py` repeats the probe of Section 4.1 for any interface, decides in
each opening whether it slipped, and keeps every opening, labelled with its condition, as one line of a results file
that a summary compares.

### 5.1 One opening is recorded and searched for slips, zero runs and dips

The test starts the engine in exclusive mode (in shared mode with `--shared`, Section 5.5) on the interface whose
name contains `--device`, or on the two devices that `--capture-device` and `--render-device` name, at the rate given,
plays one tone (1 kHz at $-10$ dBFS peak by default) on the outputs given (1 and 3 by default: the cabled analog loop
and the E2x2's digital loop) and records the inputs given (1 to 3) and the engine's output ring for `--seconds` (100 by
default), from about 0.5 s after the streams opened. It then searches each channel:

- every whole cycle of the tone (192 frames at 1 kHz and 192 kHz) is demodulated, and a cycle whose amplitude falls
  below half the channel's median or whose phase moves by more than 0.05 rad from the previous one belongs to an
  event; each event carries its lasting phase step, the median phase over 50 cycles after it minus that over 50
  cycles before it, turned into frames by Eq. (3), positive for a longer delay;
- every run of two or more exact zeros with signal on both sides is listed with its length in frames and in USB packets
  of 125 µs [U4];
- a slip is a lasting step of a whole, non-zero number of frames (within 0.05 frame), merged across inputs that step
  within 0.1 s of each other, and it is listed with its time after the streams started, its size in frames and packets,
  the inputs that carry it and the longest zero run at the same time;
- the engine's counters over the opening, the events of its output ring and, on Linux, the kernel's USB and power
  messages during the opening are kept with it.

A first trial of two openings of 10 s on the E2x2 at 192 kHz found one slip, of 48 frames (two packets) at 1.54 s after
the streams started, on inputs 1 to 3 together and with 48 zero frames on the digital loop; the output ring and the
engine's counters held nothing. Slips therefore also come within the first two seconds, which the probe of Section 4
did not record.

### 5.2 Conditions are compared by their share of openings that slipped

Each run appends its openings to a results file (`slip_results.jsonl` by default) under its label, and `--summary`
reports for each label the openings, the share that slipped with its 95 % interval (Clopper and Pearson's, from the
beta distribution), the slips' times and sizes, how many came with a zero run, the zero runs, the events of the output
ring and the increments of the engine's counters, and for each pair of labels the two-sided p of Fisher's exact test of
the share that slipped:

```
python frontend/checks/loopback_slip_test.py --openings 30 --label "supply A"
python frontend/checks/loopback_slip_test.py --openings 30 --label "supply B"
python frontend/checks/loopback_slip_test.py --summary slip_results.jsonl
```

An opening of 100 s takes about 115 s with the engine's start and stop, its analysis and the pause between openings, so
30 openings take close to an hour. The test prints a line when each opening starts and one when it ends, with its result
and the line of the results file it was appended as, and between them a status line with the seconds recorded, the tally
so far and the time left in the series; the results file's full path is printed when the run starts. Thirty openings per
condition tell a share of 40 % from one of 10 % (12 of 30 against 3 of 30 gives $p = 0.015$) but not from one of 20 %
(12 of 30 against 6 of 30 gives $p = 0.16$), and the 95 % interval of 12 of 30 runs from 23 to 59 %.

### 5.3 What the test cannot see

- A slip in the first 0.5 s after the streams open is not recorded.
- One tone gives a step only modulo its period: at 1 kHz and 192 kHz the period is 192 frames, so a slip of 192 frames
  leaves the phase unchanged and one of 144 frames reads as $-48$ frames. A zero run on a digital loop still shows such
  a slip with its true length, and a second run at another frequency (`--freq 750` gives 256 frames a cycle at 192 kHz)
  tells the cases apart.
- A real change of what lies in the loop that equals a whole number of frames would be called a slip; with a cable or a
  digital loop in the loop that does not arise.

### 5.4 Twenty-three openings with and without the external power: no effect of the supply, and slips at any time

The test ran on the E2x2 at 192 kHz on the Linux computer of `framework_plan.md`, Section 65 with its default settings (openings of 100 s,
1 kHz at $-10$ dBFS on outputs 1 and 3, inputs 1 to 3 recorded) and the E2x2 on its Type-C cable: first 17 openings
with the E2x2's external power connected, then 6 openings without it. Every opening was recorded for 100 s from 0.53 to
0.59 s after the streams started. The two results files, the analysis's output and its JSON summary are in
`research_records/e2x2_link/slip_test/`; `scripts_archive/e2x2_rate/slip_records_analysis.py` produces the numbers of
this section from them and `scripts_archive/e2x2_rate/fig_slip_stats.py` draws Figure 5.

Fourteen of the 17 openings with the external power slipped, and all 6 without it (Table 4). The two shares, 82 %
and 100 %, lie inside each other's intervals, and Fisher's exact test gives $p = 0.54$. The slips counted per second
recorded, 17 in 1700 s against 9 in 600 s, compared as Poisson counts by the binomial test of 17 of the 26 slips
against the share 1700/2300 = 0.739 of the recorded time, give $p = 0.37$. Neither shows an effect of the supply, and
the two sets are pooled below. Six openings can only reveal a large effect: against 14 of 17, a share of 2 of 6
(33 %) would have given $p = 0.045$, one of 3 of 6 (50 %) only $p = 0.28$. The 6 openings without the external power
all came after the 17 with it, so a change over that hour would also have added to, or hidden, an effect of the supply.

*Table 4. The slip test on the E2x2 at 192 kHz, openings of 100 s, by the E2x2's external power; the intervals are
Clopper and Pearson's 95 % intervals.*

| External power | Openings | Slipped | Share slipped (95 % interval) | Slips | Slips per opening | Slips per second recorded |
|---|---|---|---|---|---|---|
| Connected | 17 | 14 | 82 % (57 to 96 %) | 17 | 1.00 | 0.0100 |
| Not connected | 6 | 6 | 100 % (54 to 100 %) | 9 | 1.50 | 0.0150 |
| Both | 23 | 20 | 87 % (66 to 97 %) | 26 | 1.13 | 0.0113 |

All 26 slips came on inputs 1 to 3 together, each with a run of exact zeros on the digital loop (input 3) exactly as
long as the lasting step, and none came with an event on the output ring, an increment of the engine's counters or a
kernel message: they are the insertions inside the device of Section 4.5. Sixteen were 48 frames (two packets of 24
frames), and the others 45 frames (once), 46 (twice), 47 (three times) and 49 (four times). Slips of 46 and 47 frames
are two packets of which one or both carry 23 frames, the two sizes seen on the wire in Section 4.5, while slips of 45
and 49 frames are not two whole packets of 23 or 24 frames. No slip of three packets (72 frames, Section 4.3) came.
Three openings had no slip, fourteen had one and six had two.

The slips come at any time, most densely just after the streams open (Figure 5, Table 5). The first slip of an
opening had come in 22 % of the openings by 1 s, 39 % by 2 s, 52 % by 5 s, 61 % by 10 s, 70 % by 30 s and 87 % by the
end of the 100 s. The rate of slips in a span of time after the streams started is

$$
\lambda = \frac{n}{E} , \tag{4}
$$

with $n$ the slips in the span and $E$ (s) the seconds of recording that all openings together had in it. It falls from
0.24 per s before 2 s to between 0.004 and 0.006 per s after 20 s, and stays there to the end of the recording. From
20 s on, $n = 10$ and $E = 1853$ s give $\lambda = 10/1853 = 0.0054$ per s, one slip in about 3.1 min, with Garwood's
95 % interval for a Poisson count (from the chi-squared distribution) of 0.0026 to 0.0099 per s.

*Table 5. Slips per second of recording after the streams started, the 23 openings of Table 4 pooled; the seconds
of recording are those all openings together had in each span.*

| Span after the streams started (s) | Slips | Seconds of recording | Slips per second |
|---|---|---|---|
| 0.5 to 2 | 8 | 33 | 0.24 |
| 2 to 5 | 4 | 69 | 0.058 |
| 5 to 10 | 2 | 115 | 0.017 |
| 10 to 20 | 2 | 230 | 0.0087 |
| 20 to 30 | 1 | 230 | 0.0043 |
| 30 to 50 | 2 | 460 | 0.0043 |
| 50 to the end (100.6) | 7 | 1163 | 0.0060 |

![Figure 5](figures/framework_e2x2_slip_stats.png)

*Figure 5. The slips of the 23 openings of Table 4. Top, one row per opening in the order run (rows 1 to 17 with
the external power connected, rows 18 to 23 without it): the span recorded and a marker at each slip, on a logarithmic
time axis from the start of the streams. Bottom, the share of the openings whose first slip had come by each time, for
each condition and for both. Script: `scripts_archive/e2x2_rate/fig_slip_stats.py`; data:
`research_records/e2x2_link/slip_test/`.*

The earlier openings agree where they overlap. The nine of Sections 4.3 and 4.5 all recorded from 1.9 to 31.9 s
after the streams started and slipped in that window in 4 cases (44 %), against 9 of these 23 openings (39 %; Fisher's
$p = 1.0$). They missed the early slips because they began recording at 1.9 s, and the late ones because they ended at
35 to 62 s. Slips therefore do not come only within about a minute of the streams opening, and no fixed wait after
opening avoids them: after 30 s an opening still slips about once in three minutes.

The late rate does not fit the 2.15 h record of Section 3, which held no step in 7735 s of one stream from 237.6 s
on. At that rate the record would have held, on average,

$$
\bar{n} = \lambda T \tag{5}
$$

slips, with $T = 7735$ s the record's length: $\bar{n} = 0.0054 \times 7735 = 42$, and $0.0026 \times 7735 = 20$ at the
lower end of the interval, where the chance of none, $e^{-\bar{n}}$, is $2 \times 10^{-9}$. A slip of 48 frames at
1 kHz and 192 kHz is a phase step of $\pi/2$ rad by Eq. (3), far above the record's step thresholds of about
1 µrad (Section 3.2), so the record would have shown every one. Either the slips stop some minutes after the streams
open, which openings of 100 s cannot show, or something in that run differed from these openings, such as the engine's
settings when it is started from the program's pages, or the conditions on the USB link that day. Openings much longer
than 100 s tell the two apart: with `--seconds 600`, a constant rate of 0.0054 per s gives about three slips after the
first 20 s of each opening ($0.0054 \times 580 = 3.1$), and ten such openings, about 1.7 h with the pauses, would show
whether the rate falls toward zero after a few minutes.

### 5.5 On Windows the test runs on the E2x2's stereo devices, in exclusive mode only at the rate set in the driver's control panel

The test's defaults fit the E2x2 under Linux, where it is one device with all its inputs and outputs, and they fail
under Windows, where Topping's driver presents it otherwise. Three things had to change before the test ran there.

The driver offers the E2x2 as stereo devices only: 'Analog 1/2', 'Loopback 1/2' and 'Loopback 3/4' for capture, and
'Playback 1/2', 'Playback 3/4' and 'Playback 5/6' for render, each name followed by Windows' instance label, such as
'(2- E2x2)'. The engine opens one capture device and one render device, so `--device E2x2` cannot name the two, the
default channels (outputs 1 and 3, inputs 1 to 3) do not fit a stereo device, and the 'Loopback' devices, which by
their names carry the digital loops, cannot be recorded together with 'Analog 1/2'. `--capture-device` and
`--render-device` now name the two devices by part of their names, and on Windows the test records the cabled analog
loop only, output 1 to inputs 1 and 2.

The driver also refused the engine's exclusive mode for the render device. In exclusive mode the engine found no
sample format that 'Playback 1/2' accepted at 44.1, 48, 96 or 192 kHz, and 'Analog 1/2' accepted one only at 44.1 kHz,
the rate the device ran at then. The registry holds no exclusive-mode setting for either device, so Windows' default,
which allows exclusive mode, applies. The engine asked 'Playback 1/2' for the 8 channels its mix format reported at
that time, while in shared mode a minute later the same device's mix format had 2 channels, and a few seconds after
that both devices ran at 192 kHz; what changed the device's channels and rate within that minute was not established.
In shared mode both devices opened, and `--shared` opens both streams in shared mode, in which the streams run at the
rate the device runs at. A run whose `--rate` differs from it stops at its first opening and names the rate the
streams run at.

The third change concerns the engine build itself. A Windows build older than the engine's `--rate` and device-name
options does not accept the test's command line, which the test reported only as "the engine did not start"; it now
adds the engine's exit code and its last lines, and `.\build.ps1` brings the build up to date. A mismatch of channels
now names both devices and their channel counts.

```
python frontend/checks/loopback_slip_test.py --capture-device "Analog 1/2" --render-device "Playback 1/2" --shared --outputs 1 --inputs 1,2 --openings 30 --label windows
```

A trial opening of 10 s at 192 kHz with these devices, channels and shared mode found no slip, no run of exact zeros
and no event of the output ring.

In shared mode Windows' audio engine sits between the test and the device and mixes the streams of all programs that
play on it. A slip that the device inserts still moves the loop's alignment by whole frames and shows as a lasting
phase step, so the test still finds it, but the engine's counters then report on the buffers that Windows' audio engine
exchanges with it, not on the device's stream. Openings in shared mode under Windows therefore carry a label of their
own and are not pooled with the exclusive-mode openings under Linux of Section 5.4; Section 6 compares the
two.

Later the same evening, with the E2x2 enumerated afresh (Windows' instance label had become '(3- E2x2)') and running at
192 kHz, the engine opened 'Analog 1/2' and 'Playback 1/2' in exclusive mode at 192 kHz, both with 2 channels, while
at 48 kHz it found no format that either device accepted. The driver therefore accepts exclusive mode at the rate the
device runs at, which its control panel sets, and refuses every other rate. The first attempts above met the device
at 44.1 kHz, where the capture device was accepted, and asked the render device for the 8 channels its mix format then
reported, which it refused. Without `--shared`, and with `--rate` equal to the rate set in the control panel, the test
runs in exclusive mode under Windows as well, which removes Windows' audio engine from the comparison that Section
6.4 lists among the differences between the two systems:

```
python frontend/checks/loopback_slip_test.py --capture-device "Analog 1/2" --render-device "Playback 1/2" --rate 192000 --outputs 1 --inputs 1,2 --openings 30 --label "windows exclusive"
```

## 6. The slip test under Windows: no early slips in 33 openings, even with the device plugged in afresh

Under Linux the E2x2 slipped in 20 of 23 openings of 100 s, most of the slips within 2 s of the streams starting
(Section 5.4). The same test under Windows, run as Section 5.5 describes, found a step in 3 of 33 openings. This
section compares the two sets statically, separates the early slips from the later ones, and states what the comparison
cannot tell apart.

### 6.1 Thirty-three openings under three settings of the vendor's control panel

The test ran on the Windows computer at 192 kHz in shared mode on the E2x2's stereo devices 'Analog 1/2' and 'Playback
1/2', playing 1 kHz at $-10$ dBFS on output 1 and recording the cabled analog loop on inputs 1 and 2, for 100 s per
opening from 0.42 to 0.61 s after the streams started. In shared mode Windows' audio engine runs the device at the rate
and with the buffer set in the control panel of Topping's driver (version 5.74.0), which also offers a buffer safe mode
and an automatic standby function. The openings followed each other in this order: both settings off (6 openings in
three runs of the test), both on (2 openings in one run), the buffer safe mode on alone (8 openings in one run), the
buffer safe mode on alone again (11 openings in one run) and both on again (6 openings in one run). The E2x2 was plugged
in afresh before each run, and in the last two runs before every opening, so 22 of the 33 openings began with a freshly
enumerated device. Lines of the results files that record a failed start came from faults of earlier builds of the test
and the engine and are left out. The five results files and the comparison's output are in
`research_records/e2x2_link/slip_test/windows/`; `scripts_archive/e2x2_rate/slip_windows_compare.py` produces the
numbers of this section from them and from the Linux files of Section 5.4, finding each opening's steps again with the
test's rule (a lasting step of a whole, non-zero number of frames, merged across inputs within 0.1 s), and
`scripts_archive/e2x2_rate/fig_slip_windows.py` draws Figure 6.

Three of the 33 openings under Windows had a step, against 20 of 23 under Linux (Table 6, Figure 6). Fisher's exact
test gives $p = 3 \times 10^{-9}$ for any step and $p = 4 \times 10^{-11}$ for a step of at least one packet
(24 frames), which one Windows opening had. None of the Windows openings stepped within the first 2 s, against 9 of
the Linux openings ($p = 1 \times 10^{-4}$), and one within the first 20 s, against 15 ($p = 4 \times 10^{-7}$). The
settings are not told apart from each other: 1 of 6 with both off, 2 of 8 with both on and 0 of 19 with the buffer safe
mode alone, where the last two give Fisher's $p = 0.08$.

*Table 6. The slip test on the E2x2 at 192 kHz, openings of 100 s: under Windows in shared mode on the analog loop,
by the settings of the vendor's control panel and for the openings that followed a fresh plug-in, and under Linux in
exclusive mode (Section 5.4, both power settings); the intervals are Clopper and Pearson's 95 % intervals.*

| System and openings | Openings | With a step | Share with a step (95 % interval) | Steps |
|---|---|---|---|---|
| Windows, buffer safe mode and automatic standby off | 6 | 1 | 17 % (0 to 64 %) | $+24$ frames at 72.40 s |
| Windows, buffer safe mode and automatic standby on | 8 | 2 | 25 % (3 to 65 %) | $-2$ frames at 26.85 s and at 15.33 s |
| Windows, buffer safe mode on | 19 | 0 | 0 % (0 to 18 %) | None |
| Windows, the openings after a fresh plug-in | 22 | 2 | 9 % (1 to 29 %) | The two of $-2$ frames |
| Windows, all | 33 | 3 | 9 % (2 to 24 %) | 3 |
| Linux, exclusive mode | 23 | 20 | 87 % (66 to 97 %) | 26, of $+45$ to $+49$ frames |

![Figure 6](figures/framework_e2x2_slip_windows.png)

*Figure 6. The slip test's 33 openings under Windows against the 23 under Linux. Top, one row per Windows opening in
the order run, grouped by the settings of the vendor's control panel (both off; automatic standby and buffer safe mode
on; buffer safe mode on): the span recorded, a marker at each lasting step of a whole number of frames, and a mark at
each opening that followed a fresh plug-in of the E2x2. Bottom, the share of the openings that had stepped by each time,
Linux (Figure 5, both power settings pooled) against Windows. Script: `scripts_archive/e2x2_rate/fig_slip_windows.py`;
data: `research_records/e2x2_link/slip_test/`.*

### 6.2 The early slips are missing even when every opening starts the device afresh

Linux's rate in each span after the streams started (Eq. (4), Table 5), applied to the seconds that the Windows
openings recorded in the same span, gives the steps the Windows openings would have shown at Linux's rates:

$$
\bar{n}_\mathrm{W} = \sum_i \lambda_{\mathrm{L},i} \, E_{\mathrm{W},i} , \tag{6}
$$

with $\lambda_{\mathrm{L},i}$ (per s) Linux's rate in span $i$ and $E_{\mathrm{W},i}$ (s) the seconds that all Windows
openings together recorded in it (Table 7). Before 20 s,
$\bar{n}_\mathrm{W} = 0.2423 \times 48.70 + 0.05797 \times 99 + 0.01739 \times 165 + 0.008696 \times 330$
$= 11.80 + 5.74 + 2.87 + 2.87 = 23.28$, and one step came; the chance of one or none at that mean,
$e^{-23.28} (1 + 23.28)$, is $2 \times 10^{-9}$. From 20 s on, Eq. (6) gives 14.34 and two came, a chance of
$7 \times 10^{-5}$ for two or fewer.

These chances take Linux's rates as exact, while they are themselves estimates from 26 slips. A test that does not take
them as exact compares the two systems' counts within a span: the Windows openings had 59 % of the seconds recorded in
each span (their spans are nearly the same as Linux's, 33 openings of 56), so if both systems had the same rate, 59 %
of the steps of a span would fall in the Windows openings. Before 20 s, 1 of the two systems' 17 steps did, a
conditional binomial $p = 7 \times 10^{-6}$; from 20 s on, 2 of their 12 did, $p = 0.005$. From 20 s on the Windows
openings had 2 steps in 2657 s, 0.00075 per s (Garwood's 95 % interval 0.00009 to 0.0027), against Linux's 0.0054 per s
(0.0026 to 0.0099), about seven times as many.

The 22 openings that followed a fresh plug-in show the same. None of them stepped within 2 s, against 9 of the 23 Linux
openings (Fisher's $p = 0.0015$), and before 20 s they had one step where Linux's rates give 15.5, a conditional
binomial $p = 0.0003$ against the Linux openings. The early slips are therefore missing under Windows also when each
opening starts the device's streams from a fresh enumeration, and the later steps are rarer as well.

*Table 7. Linux's rate of slips in each span after the streams started (Table 5) and the steps it predicts for the
33 Windows openings by Eq. (6), against the steps they had.*

| Span after the streams started (s) | Linux's rate (per s) | Seconds the Windows openings recorded | Steps expected at Linux's rate | Steps under Windows |
|---|---|---|---|---|
| 0.5 to 2 | 0.2423 | 48.7 | 11.80 | 0 |
| 2 to 5 | 0.0580 | 99 | 5.74 | 0 |
| 5 to 10 | 0.0174 | 165 | 2.87 | 0 |
| 10 to 20 | 0.0087 | 330 | 2.87 | 1 |
| 20 to 30 | 0.0043 | 330 | 1.44 | 1 |
| 30 to 50 | 0.0043 | 660 | 2.87 | 0 |
| 50 to the end (100.6) | 0.0060 | 1667 | 10.03 | 1 |
| Before 20, in all | | 643 | 23.28 | 1 |
| From 20 on, in all | | 2657 | 14.34 | 2 |

### 6.3 The three steps under Windows are unlike Linux's slips

The first step under Windows lengthened the loop by 24 frames (one packet) at 72.40 s, with both settings off and not
after a fresh plug-in, while the tone fell to 0.21 of its median amplitude. The other two shortened it by 2 frames, read
as $-2$ rather than $+190$ frames, both with the automatic standby and the buffer safe mode on and both in an opening
after a fresh plug-in: at 26.85 s the tone fell to 0.41 of its median amplitude, and at 15.33 s it vanished to the
noise floor, $10^{-4}$ of its median amplitude or about $-109$ dBFS on input 1, for about four cycles. In that opening
the same pattern came again 0.62 s later without a lasting step, which a gap of a whole number of tone periods
(192 frames each, Section 5.3) would also give. In all three steps two disturbances of the tone came 8 to 14 ms
apart. All 26 of Linux's slips lengthened the delay, by 45 to 49 frames, and the tone fell to 0.35 to 0.76, mostly
about 0.65, of its median amplitude during them.

Neither input held a run of exact zeros during any of the three steps, so the missing signal passed through the
device's converters: the playback carried the silence, whether the host sent it or the device inserted it, rather
than the capture losing samples that Windows' audio engine filled with zeros. Without a digital loop under Windows
(Section 5.5) the length of a silence is not seen directly. Whether the steps come from the device, from Topping's
driver or from Windows' audio engine is not established, and that both steps of $-2$ frames came with the automatic
standby on (2 of 8 openings against 0 of 19 with the buffer safe mode alone) is too few to blame that function.

### 6.4 What the comparison cannot separate

- The two sets differ in more than the operating system: the driver (Topping's under Windows, Linux's USB audio driver
  under Linux), shared against exclusive mode and with them who sets the device's rate and buffering (the driver's
  control panel under Windows, the program's own period settings through ALSA under Linux), the computer and its USB
  controller, and the port and cable, which the Windows openings do not record. Any of these may hold the cause.
- A fresh start of the device's streams does not bring the early slips back under Windows: 22 openings followed a
  fresh plug-in, in which the device's streams started with the opening, and none stepped within 15 s.
- The analog loop alone does not miss Linux's kind of slip: every one of Linux's 26 slips showed on inputs 1 and 2
  with the same step, so the Windows openings would have shown them.
- Exclusive mode under Windows, which the driver accepts at the rate set in its control panel (Section 5.5), removes
  the audio engine from the comparison; other ALSA periods under Linux test whether the driver's transfers decide the
  slips (Section 6.5); and either system on the other's computer separates the computer and its USB controller from
  the system.

### 6.5 What the device does when its playback runs dry, and how the two drivers feed it

The slips of Section 5.4 have one size, about two packets, and leave every frame of the host's signal in place; the
three steps under Windows do not look like them. The USB controller of the E2x2 and the two hosts' drivers explain a
part of that.

Topping names the E2x2's USB controller only as an XMOS chip [U5] and publishes no part number. On the board the chip is
marked U30870C10 and GT251001. XMOS's part list gives U30870C10 as the XU208-128 [U13], and the datasheet's marking
scheme reads it as an xCORE-200 processor with eight logical cores, 128 KB of RAM, no flash of its own, commercial grade
and 500 MIPS, and the second line as manufacturer GT, year 25 and week 10 [U6, Sections 14.1 and 15]. Without flash of
its own it boots from an external SPI flash [U6, Section 8.2], on this board a part marked UC25H040, a 4-Mbit serial
flash by the 25-series naming whose maker we did not find. The board also carries an STM32G030 microcontroller, two dual
op-amps marked OP1678 (Texas Instruments' OPA1678) and 33078 (an MC33078), both in SOIC-8, and a small part in a
QFN-like package, marked 3710 or 371D, probably part of the analog front end, that we did not identify. The device
reports `bcdDevice` 1.13, the firmware version V1.13 that toppingctl's notes give for the E2x2 [U1], and its vendor ID
152a is Thesycon's [U9]. In an XMOS chip the USB audio buffering is firmware: the chip's USB PHY hands its data to
software through ports, and a library implements the USB device [U6, Section 10]. XMOS's reference firmware for USB
audio, lib_xua [U7], keeps the host's playback in a FIFO of four packets of the largest size. When its read pointer
reaches its write pointer it declares an underflow and sends silent samples to the converters, and it leaves the
underflow only when the FIFO again holds one packet of the largest size; it keeps taking in the host's packets
throughout, so the silence is inserted and nothing of the host's signal is lost. The largest packet the FIFO stores,
with its 4-byte length word, is

$$
B_\mathrm{max} = \left( \frac{f_s}{8000\ \mathrm{s^{-1}}} + 1 \right) N_\mathrm{ch} \, b + 4 , \tag{7}
$$

with $f_s$ the highest sampling rate the firmware is built for, which sizes the FIFO at every rate in use (192 kHz on the E2x2, Section 10.1 [U26]), $N_\mathrm{ch}$ the channels and $b$ the bytes per sample. For the E2x2 at 192 kHz,
$N_\mathrm{ch} = 6$ and $b = 4$ (`framework_plan.md`, Section 65.1), so $B_\mathrm{max} = (24 + 1) \times 6 \times 4 + 4 = 604$ bytes,
while a packet of 24 frames stores $24 \times 6 \times 4 + 4 = 580$ bytes. Two packets must therefore arrive before
playback resumes, and the inserted silence lasts about two packets, 48 frames: the 45 to 49 frames of every Linux
slip, each with a run of exact zeros on the digital loop as long as its step (Section 5.4), while the host's packets
ran on unbroken (Section 4.5). The same rule leaves between about one and two packets in the FIFO once playback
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
none of that depth, only the packets as the driver sends them. On the wire (Section 4.5) every OUT packet had the
size of its IN packet, 62 packets of 23 frames in each direction and the rest of 24, so the packets' sizes did not
empty the FIFO. A packet that reached the device later than its converter needed it would have, and joining the
packets' contents into one signal, as Section 4.5 did, does not show when each packet crossed the bus.

Topping's driver under Windows, version 5.74.0, is Thesycon's TUSBAudio of 20 December 2024 [U9]. Thesycon states that
the driver takes the incoming sample stream as the clock reference for the outgoing one when there is an IN path, which
is implicit feedback as well, and that the buffer depths can be set by the user; its history records that since version
4.30 the control panel's buffer is the ASIO buffer, mapped to a number of USB buffers, and that an additional USB OUT
buffer can be added, which "adds extra latency to the OUT path" [U9]. Mackie's instructions for its build of the same
driver describe the safe mode as letting one processing interval of the driver run into the next [U15]. Read together,
the two suggest that the safe mode adds that OUT buffer: one more buffer of playback queued in the driver ahead of the
USB transfers, at the cost of one buffer of output latency. Neither Topping nor Thesycon says so, and the device's own
FIFO (lib_xua's rule above) cannot see the setting, which stays in the host. Topping's guide lists the buffer size, in
samples, and the safe mode as settings for Windows only, and the automatic standby as a function of the device, which
goes to standby after a minute without a USB, OTG or analog input signal [U10]. The openings of this section ran with a
buffer of 2048 samples, 10.7 ms at 192 kHz. A support article for a driver with the same settings describes two layers
[U16]: a USB streaming layer, whose buffer sets the period at which the driver exchanges data with the USB and under
which both the ASIO buffers and the WDM interface run, the WDM interface being the base of MME, DirectSound and
WASAPI; and the WDM buffers, which "Windows or the application" sets and the driver cannot adjust, so that the latency
through WDM depends on both. Since version 4.30 the control panel no longer has a USB buffer setting of its own and maps
the ASIO buffer to a number of USB buffers [U9]. The buffer size set in Topping's panel therefore most likely sets the
driver's USB layer under shared and exclusive WASAPI alike, while the WASAPI buffer above it is Windows' audio engine's
in shared mode and the program's in exclusive mode; Thesycon does not publish the mapping. How many packets the driver
keeps ahead of the device and how it starts the two streams is not published either.

With a margin of about one packet in the device's FIFO, an OUT packet that arrives late by more than about 125 µs
would start a re-prime, with as many packets of silence as the stream comes late (Eq. 30); this is an inference from
the reference firmware, not a measurement. Under Linux the OUT stream advances only as capture transfers come back, so its lead over the device is
what was queued when the stream started plus the latency of handling each completed transfer, and a lead that is
small at the start would put most slips into the first seconds, as Section 5.4 found. The following observations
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

## 7. Openings of 500 s: the later slips come on a lattice of 11.5 s after the streams start

Section 5.4 left open whether the E2x2's slips stop some minutes after the streams open, since the 2.15 h lock-in
record of Section 3 held none, and proposed openings much longer than 100 s to tell. The user started such a run on
the Linux computer: openings of 500 s, set for 3000 of them. This section reads its first 58 openings, which show that
the slips do not stop within 500 s and that every slip after the first 10 s comes at one of a fixed set of times after
the streams start, spaced 11.5 s apart.

### 7.1 Fifty-eight openings of 500 s: 54 slipped, and the rate does not fall toward zero

The test ran with its defaults (Section 5.1) except `--seconds 500` and `--openings 3000`: the E2x2 in exclusive mode
at 192 kHz, 1 kHz at $-10$ dBFS on outputs 1 and 3, inputs 1 to 3 recorded, each opening recorded from 0.52 to 0.58 s
after the streams started to 500.6 s. The results carry no label, so the power supply, the cable and the port are not
recorded with them. The 58 openings started between 01:41 and 10:01 on 14 December 2026. The results file as copied
while the run went on, the output of Section 5.4's analysis on it and that of the lattice analysis below are in
`research_records/e2x2_link/slip_test/linux_500s/`; `scripts_archive/e2x2_rate/slip_lattice.py` produces the numbers
of this section and `scripts_archive/e2x2_rate/fig_slip_lattice.py` draws Figure 7.

Fifty-four of the 58 openings slipped, 93 % (Clopper and Pearson's 95 % interval 83 to 98 %), with 85 events in all
(Table 8). The test lists 87 steps: at 140.90 s of opening 28 and at 394.83 s of opening 52 it lists a step of
$-97$ frames on one input and one of $+95$ frames on the other two. These are one event each, of about half the
tone's period, 95 frames by their runs of zeros: at 1 kHz and 192 kHz a step of half the tone's period, 96 frames,
turns the phase by $\pi$, which reads with either sign
(Section 5.3), and the test merges steps across inputs only when their sizes are equal. The analysis here merges
steps within 0.1 s whose sizes agree modulo the period of 192 frames. The events had sizes of about two packets (46 to
50 frames, 80 events), three packets (71 or 72 frames, 3 events) and four packets (95 frames, 2 events), and every one
came with a run of exact zeros on the digital loop.

*Table 8. The slip test on the E2x2 at 192 kHz under Linux: the openings of 500 s against Section 5.4's openings of
100 s (both power settings pooled); intervals are Clopper and Pearson's 95 % intervals for shares and Garwood's for
rates.*

| Quantity | Openings of 500 s | Openings of 100 s (Section 5.4) |
|---|---|---|
| Openings | 58 | 23 |
| Openings that slipped | 54, 93 % (83 to 98 %) | 20, 87 % (66 to 97 %) |
| Events | 85 | 26 |
| Openings with 0, 1, 2, 3 events | 4, 27, 23, 4 | 3, 14, 6, 0 |
| Openings that slipped before 2 s | 18 of 58 | 8 of 23 (Fisher's $p = 0.80$) |
| Openings that slipped before 20 s | 29 of 58 | 15 of 23 (Fisher's $p = 0.32$) |
| Events per second from 20 to 100 s | 12 in 4640 s, 0.0026 | 10 in 1840 s, 0.0054 (conditional binomial $p = 0.096$) |
| Events per second from 20 s to the end | 56 in 27 873 s, 0.0020 (0.0015 to 0.0026) | 0.0054 (0.0026 to 0.0099) |

The early slips look as they did in the openings of 100 s: 29 of the 85 events came before 10 s, 18 of them before
2 s (Table 9). Between 10 and 20 s none came in 580 opening-seconds. From 20 s on the events came at
$56 / 27\,873\ \mathrm{s} = 0.0020$ per s, and the rate from 100 s to the end, 44 in 23 233 s, does not differ from
that between 20 and 100 s, 12 in 4640 s (conditional binomial $p = 0.37$). The slips therefore do not stop after a few
minutes. (Openings of 1200 s later showed them thinning out beyond about 500 s, Section 7.7, which changes the
comparison with Section 3's record that follows.) At that rate Section 3's record of 7735 s would have held
$0.0020 \times 7735 = 15.5$ slips (11.7 to 20.2 at
the ends of the interval), and none came; the chance of none at the interval's lower end is
$e^{-11.7} = 8 \times 10^{-6}$. That record differed from these openings in something other than its length, as
Section 5.4 left as the second possibility: it was started from the program's pages, with the engine's settings and
the conditions on the USB link of that day.

*Table 9. The events of the 58 openings of 500 s per second of recording, in spans after the streams started.*

| Span after the streams started (s) | Events | Opening-seconds recorded | Events per second |
|---|---|---|---|
| 0.5 to 2 | 18 | 83.5 | 0.216 |
| 2 to 5 | 8 | 174 | 0.046 |
| 5 to 10 | 3 | 290 | 0.010 |
| 10 to 20 | 0 | 580 | 0 |
| 20 to 50 | 9 | 1740 | 0.0052 |
| 50 to 100 | 3 | 2900 | 0.0010 |
| 100 to 200 | 15 | 5800 | 0.0026 |
| 200 to 300 | 12 | 5800 | 0.0021 |
| 300 to 400 | 10 | 5800 | 0.0017 |
| 400 to 500.6 | 7 | 5832.5 | 0.0012 |

### 7.2 Every slip after the first 10 s lies within 2.2 s of a lattice point 11.5 s apart

The times of the later slips repeat from opening to opening: 49.4 s in openings 1 and 2, 186.5 to 186.8 s in openings
3, 9, 25 and 40, 232.6 to 233.0 s in openings 5, 20, 22 and 35. A test for such a pattern that assumes no period
in advance scans the period $T$ and measures, for the $N$ event times $t_j$ after 10 s, how well they line up:

$$
R(T) = \frac{1}{N} \left| \sum_{j=1}^{N} e^{\,2\pi i\, t_j / T} \right| , \tag{8}
$$

the Rayleigh statistic, which is 1 when every time lies on one lattice of period $T$ and about $1/\sqrt{N}$ for times
at random. Scanned from 5 to 80 s in steps of 5 ms, the 56 later events give their largest $R = 0.920$ at
$T = 11.510$ s, against $1/\sqrt{56} = 0.134$ for times at random; the next peaks, at 5.755 s ($R = 0.717$), 7.670 s
(0.593) and 23.025 s (0.545), are the harmonics and the subharmonic of the same period. Two thousand sets of 56 times
drawn uniformly over the openings' recorded spans after 10 s, each scanned the same way, reached at most
$R = 0.466$ (99th percentile 0.424), so the lattice is not a chance alignment of the scan.

Each event's nearest lattice point $k$ and a least-squares fit of the times then give

$$
t_k = t_0 + k\,T , \qquad t_0 = 3.16 \pm 0.20\ \mathrm{s} , \quad T = 11.5074 \pm 0.0086\ \mathrm{s} , \tag{9}
$$

with one standard error, $k$ from 2 to 42, residuals of 0.75 s rms and at most 2.19 s, and no trend of the residuals
with $k$. Folded on the lattice, all 56 later events lie within $\pm 0.2$ of a period of a lattice point, and 48 within
$\pm 0.1$ (Figure 7). The slip does not come at every lattice point: an opening of 500 s passes 43 of them and had at
most two later slips. The early slips, from 0.59 to 6.92 s, spread around $k = 0$ at 3.16 s rather than lying on it,
and the point $k = 1$, at 14.67 s, had no slip in 58 openings.

![Figure 7](figures/framework_e2x2_slip_lattice.png)

*Figure 7. The 58 openings of 500 s of the slip test on the E2x2 at 192 kHz under Linux (Section 7). Top, one row per
opening in the order run, a marker at each slip against the time after the streams started, with the lattice
$t_0 + k\,T$ of Eq. (9) as thin dashed lines; every opening was recorded from about 0.55 to 500.6 s, and the first
10 s (shaded) are not fitted. Bottom left, the 56 slips after 10 s folded on the lattice: their residual from the
nearest lattice point in fractions of the period, against the count per bin that times at random would give. Bottom
right, the fit. Script: `scripts_archive/e2x2_rate/fig_slip_lattice.py`; data:
`research_records/e2x2_link/slip_test/linux_500s/`.*

The lattice also holds for the openings that did not enter the fit (Table 10). Placed on Eq. (9), 11 of the 12 later
slips of Section 5.4's openings of 100 s, recorded the evening before, lie within 2.19 s of a lattice point, which a
time at random does with the chance $2 \times 2.19 / 11.5074 = 0.38$; 11 or more of 12 so near has the chance
$2 \times 10^{-4}$. The twelfth, at 10.10 s, is one of the early kind. Under Windows (Section 6), four steps came
after 10 s, and three of them lie within 0.75 s, the fit's rms residual, of a lattice point: $+24$ frames at 72.40 s
($k = 6$, $+0.20$ s), $-2$ frames at 15.33 s ($k = 1$, $+0.66$ s) and $-2$ frames at 26.85 s ($k = 2$, $+0.68$ s). A
time at random lies so near with the chance $2 \times 0.75 / 11.5074 = 0.13$, and three or more of four with the
chance 0.008. The fourth, $-47$ frames at 55.77 s, ends an opening whose recording stopped after 55 s, so it may mark
the end of the stream rather than a slip; a further step, $+2$ frames at 9.62 s, lies among the early times.

*Table 10. The slips of other openings placed on the lattice of Eq. (9), fitted to the openings of 500 s only.*

| Openings | Slips after 10 s | Within 0.75 s (rms) | Within 2.19 s (largest residual) | Chance of so many so near at random |
|---|---|---|---|---|
| Linux, openings of 100 s (Section 5.4) | 12 | 6 | 11 | $2 \times 10^{-3}$ (0.75 s); $2 \times 10^{-4}$ (2.19 s) |
| Windows (Section 6), including one step that ends a recording cut short | 4 | 3 | 3 | 0.008 (0.75 s); 0.16 (2.19 s) |
| Linux, the control's 8 openings of 500 s, evening of 14 December (Section 7.8) | 11 | 8 | 11 | $1 \times 10^{-5}$ (0.75 s); $2 \times 10^{-5}$ (2.19 s) |
| Linux, the sequenced start's 8 openings of 500 s, night of 14 to 15 December (Section 7.9) | 10 | 6 | 9 | $6 \times 10^{-4}$ (0.75 s); $1 \times 10^{-3}$ (2.19 s) |

The lattice's origin is therefore the start of the streams, the same within about a second in every opening, in the
runs of the evening of 13 December and of the night after, and under both systems, while the Windows steps are smaller
and of either sign, unlike Linux's slips of two or more packets.

### 7.3 What could set a period of 11.5 s, and how to test it

None of the periods the notes list for the host's side is near 11.5 s: the engine's ALSA periods are 10 ms and its
playback queue 100 ms, the driver's transfers 1 ms (Section 6.5). A period that restarts with the streams and is the
same under both systems points at a relation of two clocks that the stream start sets to the same phase each time.
One candidate, which this section infers and has not measured, is the device's sample clock against the bus's
microframes of 125 µs. If the two differ by the fraction $\delta$, their relative position moves by one whole packet of
$N_\mathrm{packet}$ frames (Eq. 2) in

$$
T = \frac{N_\mathrm{packet}}{\delta\, f_s} = \frac{125\ \mu\mathrm{s}}{\delta} , \tag{10}
$$

since $N_\mathrm{packet} = f_s \times 125\ \mu\mathrm{s}$. With $T = 11.5074$ s from Eq. (9),
$\delta = 125 \times 10^{-6}\ \mathrm{s} / 11.5074\ \mathrm{s} = 1.09 \times 10^{-5}$, 10.9 ppm. If the device's
clock runs slow by $\delta$, it sends one packet of 23 frames instead of 24 each time it has fallen a frame behind,
so the capture of Section 4.5 measures $\delta$ independently:

$$
\delta = \frac{n_{23}}{24\, n_\mathrm{packets}} , \tag{11}
$$

with $n_{23}$ the packets of 23 frames among the $n_\mathrm{packets}$ packets captured. That capture, of 35.13 s on
13 December, held $n_{23} = 62$ among $n_\mathrm{packets} = 281\,056$ OUT packets, so
$\delta = 62 / (24 \times 281\,056) = 9.19 \times 10^{-6}$, 9.2 ppm, which by Eq. (10) gives
$T = 125 \times 10^{-6} / 9.19 \times 10^{-6} = 13.6$ s. The two differ by 18 %, about 1.7 ppm of clock offset,
which a crystal's change with temperature between two days can make but which this comparison does not settle. The
mechanism would be a window of the device's playback FIFO (Section 6.5): once per period the host's packet arrives at
the same place in the device's own packet cycle, where a late arrival can leave the FIFO empty.

The candidate makes predictions that can be checked, and which to check is the user's choice:

- By Eq. (10) the period does not depend on the rate: openings at 48 kHz would slip on a lattice of the same period,
  11.5 s, if the device's clock offset is unchanged, while a cause tied to frames rather than to time would scale it.
- A USB recording during an opening of 500 s (Section 4.5's tools) gives the packets of 23 frames per second, and
  with it $\delta$ and the period by Eqs. (10) and (11), on the same day as the slips; the moments of the slips
  against the phase of the 23-frame packets show whether a slip comes at a fixed point of that cycle.
- The lattice's origin, 3.16 s, and its sameness from opening to opening say that each stream start sets the phase;
  openings with the playback started at a delayed, random moment after the capture would move the lattice if the
  playback's start sets it.
- The test lists a step of half the tone's period as two steps of opposite sign; merging steps whose sizes agree modulo
  the period, as `slip_lattice.py` does, would count it once.

### 7.4 What the 58 openings cannot tell yet

- The run continues; the scripts above read the whole results file again when it is copied from the Linux computer.
- The conditions are not recorded with the results: if the power supply, the cable or the port changed during the
  run, a label per condition (Section 5.2) would keep them apart.
- Whether a slip at a lattice point is more likely early in the opening or late cannot be told from one or two later
  slips per opening; the 43 lattice points an opening passes give a probability of a slip per point of about
  $56 / (58 \times 43) = 0.022$ on average.

### 7.5 The two-hour record most likely opened its streams from the pages, where the capture starts first

At the rate of Section 7.1 the 7735 s of Section 3's record would have held about 15 slips, and it held none, so
that run differed from the slip test's openings in something the device sees. What the record and the Linux computer
still show narrows it down.
(Section 7.7 finds that the slips thin out over the first minutes, at which rate the record would have held about
one slip; the differences below are then not needed to explain the record, though they remain differences between the
two ways of opening the device. Section 11.4 describes the thinning instead as a lower rate after an opening's first
later slip, under which the record had a chance of 0.043 of none, so the differences may be needed after all.)

The record's own header gives the capture index's rate as 192 000 Hz and counts its time from the capture stream's
start, so the first frame, at 237.6 s, came about four minutes after the capture started, and the stream ran at
192 kHz. A shared-mode run of the engine on the same computer on 12 December took 48 kHz from PipeWire, so the record's
streams were most likely exclusive, as Section 3.1 states. Which engine build served the run is not recorded. That
afternoon the computer held two: the build that `start.sh` starts, rebuilt at 19:28 from e9a83136 without a record of
what it was before, and a separate build, made at 14:47 from the source as of 14:44 by the session that ran the
gain-stability check of `framework_plan.md`, Section 24.6, as the build's folder is named. The computer's shell history shows `start.sh`
started without device options shortly before the first slip tests, so the E2x2 and its rate were most likely chosen
on the main page; neither the start time nor the device choices were logged.

The two ways of opening the E2x2 start its streams in different orders (`engine/apps/engine_main.cpp`):

- When the engine starts with both devices named, as the slip test starts it, it opens and configures the capture and
  the playback PCMs first (`input_open`, `render_open`) and then starts both, the capture's thread first and the
  playback's right after (`input_start`, `render_start`).
- When a page chooses a rate on a card that both directions use (codes 60 and 64 with a rate), the engine closes the
  playback, reopens the capture and starts it, and only then opens the playback PCM, which sets up its USB interface,
  and starts it (`reopen_pair`). The capture is already streaming while the playback's interface is set up.

Under implicit feedback the OUT stream advances only as capture transfers come back (Section 6.5), so how far the
playback starts ahead of the device can depend on whether the capture already runs when the playback starts. This is
the one difference in what the device sees that the code shows between the two paths; whether it matters is not
measured. The record also differed in the host's load, since the lock-in and the pages' processing ran in the engine,
and in its analog setup: its inputs 1 and 2 read the tone at $-20.7$ and $-21.0$ dBFS, nearly equal, while the slip
test's 58 openings all read $-15.3$ and $-33.5$ dBFS (their results' `median_dbfs`, both peak levels), so the
cabling, the outputs that played the tone or the input gains were not those of `framework_plan.md`, Section 65.1 and of the slip test.

Two observations would tell whether the opening path decides, and which to make is the user's choice:

- A run like the record, started with `start.sh` and the E2x2 chosen at 192 kHz on the main page, with the lock-in on
  inputs 1 and 2 and its history saved from the start of the stream. At the rate from 20 s on of Section 7.1,
  0.0020 per s, an hour holds $0.0020 \times 3600 = 7.2$ slips on average, and none has the chance
  $e^{-7.2} = 7 \times 10^{-4}$; each would show as a step of $-90^\circ$ in the lock-in's phase (Eq. 1).
- The slip test with an option to open the E2x2 as the pages do, with the engine started on the capture alone and the
  playback opened through command 64, repeated over many openings, would show whether the lattice and the rate change
  with the opening path alone, without the lock-in's load.

### 7.6 An opening stays free of slips from 3 to 60 s in about seven cases of ten, from 7 to 60 s in about eight

A measurement that waits a few seconds after the streams open and then needs a fixed alignment for a minute asks how
probable a minute without a slip is. The Linux openings of 500 s (Section 7.1) and of 100 s (Section 5.4) all
recorded from before 1 s to at least 100 s, so each says whether a slip came in a given window; Table 11 counts the
openings with none, with Clopper and Pearson's 95 % interval, and `scripts_archive/e2x2_rate/slip_window_free.py`
produces it (output in `research_records/e2x2_link/slip_test/linux_500s/slip_free_windows.txt`).

*Table 11. Openings of the slip test on the E2x2 at 192 kHz without a slip in a window after the streams started;
Linux in exclusive mode, Windows in shared mode on the analog loop (Section 6); slips merged across inputs as in
Section 7.1.*

| Openings | Window (s) | Without a slip | Share (95 % interval) | Slips in the window | $e^{-\mu}$ |
|---|---|---|---|---|---|
| Linux, 500 s | 3 to 60 | 43 of 58 | 74 % (61 to 85 %) | 17 | 75 % |
| Linux, 100 s | 3 to 60 | 15 of 23 | 65 % (43 to 84 %) | 9 | 68 % |
| Linux, both | 3 to 60 | 58 of 81 | 72 % (60 to 81 %) | 26 | 73 % |
| Linux, both | 7 to 60 | 67 of 81 | 83 % (73 to 90 %) | 14 | 84 % |
| Windows | 3 to 60 | 43 of 46 | 93 % (82 to 99 %) | 3 | 94 % |

The last column checks the counts against slips that come independently of each other: with $n_\mathrm{s}$ slips in
the window among $n_\mathrm{o}$ openings, the mean per opening is $\mu = n_\mathrm{s} / n_\mathrm{o}$, and the chance
of an opening without one is

$$
P_0 = e^{-\mu} , \tag{12}
$$

for both Linux sets from 3 s, $\mu = 26 / 81 = 0.321$ and $P_0 = e^{-0.321} = 0.73$, against the 72 % counted.

The start-up slip happens at most once. Forty-three of the 81 Linux openings had one slip before 10 s and none had
two, all between 0.59 and 6.92 s. A window from 3 s therefore still holds the later part of that cluster: openings that
had slipped before 3 s were free from 3 to 60 s in 28 of 31 cases (90 %), those that had not in 30 of 50 (60 %), a
difference Fisher's exact test puts at $p = 0.005$, because the second group's start-up slips came between 3 and 7 s.
From 7 s on the two groups do not differ (37 of 43 against 30 of 38, $p = 0.56$), and from 3 s to the end of the
recordings they slipped at the same rate, 0.00254 and 0.00259 per s ($p = 1$): an early slip does not protect the rest
of the opening. Of the 14 slips between 7 and 60 s, 13 lay within 0.95 s of the lattice points of Eq. (9) at 14.7,
26.2, 37.7 and 49.2 s (one, 4, one and 7 of them), and one, at 10.10 s, lay between two points.

Under Windows in shared mode, 43 of 46 openings were free from 3 to 60 s; the three exceptions were steps of $+2$ and
$-2$ frames at 9.62, 15.33 and 26.85 s, none of a packet's size.

### 7.7 Openings of 1200 s: the lattice holds to 1100 s, and the slips thin out over the first minutes

The user stopped the run of 500 s after 64 openings (01:41 to 10:53 on 14 December) and started one of 1200 s with the
same settings, whose first 19 openings (11:43 to 18:10) this section reads; that run continues. The six last openings of
500 s change nothing in Sections 7.1 to 7.6: 60 of the 64 slipped, with 94 events, 0.0020 per s from 20 s on, and the
lattice fitted to all 64 has $T = 11.5022 \pm 0.0085$ s ($R = 0.914$). The results files are in
`research_records/e2x2_link/slip_test/linux_500s/slip_results_all64.jsonl` and
`research_records/e2x2_link/slip_test/linux_1200s/`, with the outputs of `slip_lattice.py`,
`slip_records_analysis.py`, `slip_window_free.py` and `scripts_archive/e2x2_rate/slip_runs_compare.py`, which compares
the two runs and fits the decay below; `scripts_archive/e2x2_rate/fig_slip_decay.py` draws Figure 8.

*Table 12. The slip test on the E2x2 at 192 kHz under Linux, the openings of 500 s against those of 1200 s, both with
the test's defaults; intervals are Clopper and Pearson's for shares and Garwood's for rates.*

| Quantity | Openings of 500 s | Openings of 1200 s |
|---|---|---|
| Openings, times run | 64, 01:41 to 10:53 | 19, 11:43 to 18:10 |
| Openings that slipped | 60 | 19 (82 to 100 %) |
| Events, of two packets and of three or four | 94; 89 and 5 | 27; 26 and 1 |
| Openings that slipped before 2 s | 19 of 64 | 1 of 19 (Fisher's $p = 0.033$) |
| Openings that slipped before 10 s | 31 of 64 | 5 of 19 ($p = 0.12$) |
| Events per second, 20 to 500 s | 0.00202 (62 in 30 756 s) | 0.00175 (16 in 9120 s; $p = 0.69$) |
| Events per second, 500 s to the end | not recorded | 0.00038 (0.00012 to 0.00088; 5 in 13 311 s) |
| Lattice fitted to the run alone | $T = 11.5022 \pm 0.0085$ s, $t_0 = 3.25$ s | $T = 11.4844 \pm 0.0081$ s, $t_0 = 3.67$ s |

The lattice holds over the longer openings. Fitted to the 22 events after 10 s of the openings of 1200 s alone, the
scan of Eq. (8) peaks at $R = 0.879$, where 2000 sets of random times reached at most 0.790 (99th percentile 0.674),
and the least-squares lattice runs to $k = 96$, 1106 s, with residuals of 0.93 s rms. Its period differs from the
500 s run's by $0.018 \pm 0.012$ s, 1.5 standard errors, and all 63 later events of the 500 s run lie within 2.44 s of
its lattice points, which times at random would do with the chance $4 \times 10^{-24}$.

Where both runs recorded, they slipped at the same rate: from 20 to 500 s, 0.00202 and 0.00175 per s (conditional
binomial $p = 0.69$). Beyond 500 s the openings of 1200 s slipped much less often, 5 times in 13 311 s against 16 in
9120 s before ($p = 0.0013$), and the 500 s run already thinned from 0.0026 per s between 100 and 200 s to 0.0012
between 400 and 500 s (Table 9). A rate that decays with the time after the streams started,

$$
\lambda(t) = \lambda_0 \, e^{-t/\tau} , \tag{13}
$$

fitted by maximum likelihood to the 83 events after 20 s of both runs, each opening contributing its recorded span,
gives $\tau = 415$ s (95 % interval from the profile likelihood 283 to 713 s) and
$\lambda_0 = 3.40 \times 10^{-3}$ per s, and describes the events far better than a constant rate (likelihood ratio
26.1, $p = 3 \times 10^{-7}$; Figure 8). It describes the rate averaged over the openings. Within an opening, the
first later slip lowers the rate of further slips about tenfold, and that change of state alone makes the averaged
rate fall in this way, $\tau$ then measuring how fast the openings reach their first lattice slip (Section 11.4,
Eq. 32).

![Figure 8](figures/framework_e2x2_slip_decay.png)

*Figure 8. Slips per second of the slip test on the E2x2 at 192 kHz under Linux, in spans after the streams started,
for the 64 openings of 500 s and the 19 of 1200 s (Section 7.7) and the control's 8 openings of 500 s (Section 7.8),
each with Garwood's 95 % interval; dashed, the decaying rate of Eq. (13) fitted to the first two runs; solid, the same
rate fitted to every opening without the playback-first flag, the control's included (Table 13). A span is drawn for a
run only where its openings recorded nearly all of it; two of the control's bars reach beyond the axis, to the values
the side panel gives. Script: `scripts_archive/e2x2_rate/fig_slip_decay.py`; data:
`research_records/e2x2_link/slip_test/`.*

At this rate Section 3's record, from $t_a = 237.6$ s to $t_b = 7972.1$ s of its stream, would have held

$$
\mu = \int_{t_a}^{t_b} \lambda(t)\, dt = \lambda_0 \tau \left( e^{-t_a/\tau} - e^{-t_b/\tau} \right) , \tag{14}
$$

$\mu = 3.40 \times 10^{-3} \times 415 \times (e^{-237.6/415} - e^{-7972.1/415}) = 1.411 \times (0.564 - 0) = 0.80$
slips, and none with the chance $e^{-0.80} = 0.45$, between 0.27 and 0.58 over $\tau$'s interval. This assumes that
the decay continues past the 1200 s observed; the rate after 500 s alone, carried on unchanged, gives 3.3 slips and a
chance of none of 0.04, or 0.31 at the ends of its interval. Either way the record without a slip is no longer
surprising under the decay: it began about four minutes after the streams opened and ran almost entirely in the quiet
part of an opening. Under the change of state of Section 11.4 its chance is 0.043 (0.007 to 0.14), mildly
surprising, so the record does not decide between the two descriptions. This replaces the conclusion of Section 7.1, drawn from openings of 500 s under a constant rate, that the
record differed from the openings in something other than its length. Section 7.5's differences between the two ways
of opening the device remain, but are not needed to explain the record.

The two runs differ at the start: one opening of 1200 s in 19 slipped before 2 s, against 19 of 64 in the night's run
($p = 0.033$), although they agree later. The results carry no label, so whether the conditions changed between the
runs, the night and the afternoon of the same day, is not recorded. From 7 s to the end of the recording no opening of
1200 s was free of slips (0 of 19, interval 0 to 18 %), and from 7 to 600 s one of 19 was; a measurement that needs a
fixed alignment for longer than a few minutes, soon after the streams open, therefore has to expect a slip, while one
that starts 15 minutes after the streams opened meets about $\lambda(900\ \mathrm{s}) \times 3600\ \mathrm{s} =
3.40 \times 10^{-3} \times e^{-900/415} \times 3600 = 1.4$ slips in the following hour, and fewer later if the decay
continues.

### 7.8 The control's openings added: the decay and the lattice hold, and the first seconds changed

The control run of Section 8.12, 8 openings of 500 s on the evening of 14 December with the playback-first flag
cleared, gives the decay of Section 7.7 and the lattice of Section 7.2 openings they were not fitted to.
`scripts_archive/e2x2_rate/slip_control_compare.py` and `slip_lattice.py` read them (outputs and data in
`research_records/e2x2_link/slip_test/linux_control/`).

**The decay holds.** From 20 s on the control had 10 events in 3844 opening-seconds. Eq. (14), applied to each opening
from 20 s to its end with Section 7.7's $\lambda_0 = 3.40 \times 10^{-3}$ per s and $\tau = 415$ s, gives 7.37 events,
and 10 or more come with the chance 0.21. Fitted again by maximum likelihood as in Section 7.7 (`slip_runs_compare.py`,
`decay`, unchanged), the openings without the flag give Table 13: with the control added, $\tau = 373$ s, and with the
20th opening of 1200 s as well, $\tau = 366$ s (95 % interval 260 to 581 s), inside Section 7.7's interval, while the
case against a constant rate grows from $p = 3.3 \times 10^{-7}$ to $p = 4 \times 10^{-9}$. Figure 8 shows the
control's rates and the new fit beside the old one. The shorter time constant comes from the start of the control's
openings: from 20 to 100 s it had 6 events where Section 7.7's rate gives 1.88 (a chance of 0.013 for 6 or more), and
from 100 s on 4 against 5.49.

*Table 13. The decaying rate $\lambda_0 e^{-t/\tau}$ of Eq. (13) fitted from 20 s on to the openings without the
playback-first flag by maximum likelihood, with $\tau$'s 95 % interval from the profile likelihood; the last column
applies Eq. (14) to Section 3's record, 237.6 to 7972.1 s of its stream.*

| Openings | Events from 20 s | Opening-seconds from 20 s | $\tau$ (s), 95 % interval | $\lambda_0$ (per s) | Against a constant rate | Section 3's record: expected, chance of none |
|---|---|---|---|---|---|---|
| 500 s (64) and the first 19 of 1200 s, Section 7.7 | 83 | 53 187 | 415, 283 to 713 | $3.40 \times 10^{-3}$ | Likelihood ratio 26.1, $p = 3.3 \times 10^{-7}$ | 0.80, 0.45 |
| The same and the control (8) | 93 | 57 031 | 373, 262 to 600 | $3.74 \times 10^{-3}$ | Likelihood ratio 32.7, $p = 1.1 \times 10^{-8}$ | 0.74, 0.48 |
| All without the flag: 500 s (64), 1200 s (20), control (8) | 94 | 58 212 | 366, 260 to 581 | $3.77 \times 10^{-3}$ | Likelihood ratio 34.6, $p = 4 \times 10^{-9}$ | 0.72, 0.49 |
| The same and the sequenced start (8), night of 14 to 15 December (Section 7.9) | 103 | 62 056 | 374, 267 to 589 | $3.77 \times 10^{-3}$ | Likelihood ratio 35.3, $p = 3 \times 10^{-9}$ | 0.75, 0.47 |

**The lattice holds.** Placed on the lattice of Eq. (9), fitted about 20 h earlier, 8 of the control's 11 events lie
within its rms residual of 0.75 s and all 11 within its largest residual of 2.19 s (Table 10), which times at random
would do with the chances $1 \times 10^{-5}$ and $2 \times 10^{-5}$. Fitted alone, the control's events put the
Rayleigh statistic's peak (Eq. 8) at 11.530 s with $R = 0.956$, which none of 2000 sets of random times reached, and
give the least-squares lattice $t_0 = 3.52 \pm 0.27$ s and $T = 11.5298 \pm 0.0191$ s, one standard error, with
residuals of 0.55 s rms. Its period lies 1.3 standard errors from the night's 64 openings, $11.5022 \pm 0.0085$ s, and
2.2 from the afternoon's 19, $11.4844 \pm 0.0081$ s (Table 12), so over the day the period stayed within 0.045 s,
0.4 %. By Eq. (10), $\delta = 125\ \mu\mathrm{s} / T$ then ranged from
$125 \times 10^{-6} / 11.5298 = 1.0841 \times 10^{-5}$ to $125 \times 10^{-6} / 11.4844 = 1.0884 \times 10^{-5}$, within
0.04 ppm.

**The first seconds changed.** No control opening slipped within 10 s, against 31 of the night's 64 (one-sided
$p = 0.008$) and 6 of the afternoon's 20, and the flag's run of the same evening had none either. The slips of the first
seconds therefore thinned over the day: within 2 s, 19 of 64 openings slipped in the night, 2 of 20 in the afternoon
and none of the evening's 16, with the flag or without it. In the control the first slips came later instead, from 16
to 118 s. What changed through the day is not recorded; the evening's runs followed a fresh detection of the device
and ran with the driver's debug messages on (Section 8.12). In the next night, with the engine's sequenced start,
the slips of the first seconds came back (Section 7.9).

### 7.9 The sequenced start's openings added: the decay and the lattice hold, and the first seconds slipped again

The sequenced start's run of Section 8.13, 8 openings of 500 s in the night of 14 to 15 December from 00:38, with the
playback-first flag cleared and the engine starting the capture first, gives the decay of Section 7.7 and the lattice
of Section 7.2 eight more openings they were not fitted to; Section 8.13 shows that they slipped as the control's did.
`scripts_archive/e2x2_rate/slip_sequenced_compare.py` and `slip_lattice.py` read them (outputs and data in
`research_records/e2x2_link/slip_test/linux_sequenced/`).

**The decay holds.** From 20 s on the run had 9 events in 3845 opening-seconds, where Eq. (14) at Table 13's fit
with every opening without the flag gives 7.65, and 9 or more come with the chance 0.36 (Section 8.13). Fitted again by
maximum likelihood with these openings added (`slip_runs_compare.py`, `decay`, unchanged), the rate gives
$\tau = 374$ s (95 % interval 267 to 589 s) and $\lambda_0 = 3.77 \times 10^{-3}$ per s, against 366 s before, and the
case against a constant rate grows slightly, to $p = 3 \times 10^{-9}$ (Table 13, last row). Section 3's record would
then have held 0.75 slips, with the chance 0.47 of none, nearly as before.

**The lattice holds.** Placed on the lattice of Eq. (9), fitted to the openings of 500 s a day earlier, the run's 10
events after 10 s lie, in the order of the openings, $+0.58$, $+0.44$, $+3.09$, $-1.20$, $-1.15$, $+0.41$, $+2.04$,
$+0.09$, $-0.26$ and $+0.27$ s from their nearest lattice points: 6 within the fit's rms residual of 0.75 s and 9
within its largest residual of 2.19 s (Table 10). A time at random lies so near with the chances
$2 \times 0.75 / 11.5074 = 0.130$ and $2 \times 2.19 / 11.5074 = 0.381$, and 6 or more of 10, or 9 or more of 10, come
with the binomial chances $6 \times 10^{-4}$ and $1 \times 10^{-3}$. Three events, at 117.97, 118.50 and 118.81 s in
three openings, fall on the same lattice point $k = 10$, where the control's second opening slipped at 118.29 s. Fitted
alone, the run's events are too few for the scan over periods of Section 7.2: the Rayleigh statistic (Eq. 8) peaks
at 7.670 s with $R = 0.803$ and at 11.490 s with $R = 0.801$, and 287 of 2000 sets of random times reached 0.803, so
the run alone picks out no period ($p = 0.14$). The peak at 7.670 s is two thirds of the lattice's period,
$2 \times 11.5074 / 3 = 7.672$ s: 8 of the 10 events lie at even indices $k$ of Eq. (9), and at even $k$ the times
$t_0 + kT = t_0 + (3k/2)(2T/3)$ lie whole multiples of $2T/3$ from $t_0$.

**The first seconds slipped again.** Five of the run's 8 openings slipped within 10 s and two within 2 s, at 0.96 to
7.91 s, within the range of the start-up slips of Sections 7.2 and 7.6, 0.59 to 6.92 s, but for the last. Through
the two days without the flag, the openings whose first event came within 10 s went from 31 of 64 in the night of 13
to 14 December (01:41 to 10:53) and 6 of 20 in the afternoon (11:43 to 18:31, Table 16) to none of the evening's 16
and then 5 of 8 in the next night, which differs from the evening ($p = 0.0013$, Section 8.13) but not from the first
night ($p = 0.71$) or the afternoon ($p = 0.20$); within 2 s they went from 19 of 64 to 2 of 20, none of 16 and
2 of 8. The slips of the first seconds thus came and went with the hour, or with something that changed with it,
unless the capture-first start brought them back in the one night it ran; a run with both streams started together
in a night would tell the two apart. With the flag, the 14 openings of a later night had no slip within 10 s at
all (Section 8.16).

## 8. How the E2x2's samples cross USB, and where its playback slip can come from

The slips of Sections 4 to 7 are silence that the E2x2 inserts into its playback, at fixed times after the streams
start and far more often under Linux than under Windows. Explaining them, and finding a way to avoid them, needs a
picture of how a USB audio interface moves samples between the program and its converters. This section builds that
picture from the reference code of the two ends, Linux's USB audio driver and XMOS's reference firmware for its USB
audio chips, and marks where the E2x2's own firmware, which is not public, may differ. It is a first step; the
observations of Section 8.6 test it.

### 8.1 One packet each way every 125 µs, on two clocks that are not the same

A high-speed USB host controller divides time into microframes of 125 µs and serves every isochronous endpoint once in
each, without retries [U4]. The E2x2 has two such endpoints: 0x01 carries the playback from the host, 0x81 the capture
to it. At 192 kHz a packet holds 24 frames (Eq. 2) of 6 channels in 4-byte containers, $24 \times 6 \times 4 = 576$
bytes, and now and then 23 frames, 552 bytes (Section 4.5).

The two ends do not share a clock. The host controller's crystal sets the microframes and the E2x2's own crystal its
converters' sample rate, and the two differ by some parts per million. The capture of Section 4.5 held
$n_{23} = 62$ packets of 23 frames among $n_\mathrm{packets} = 281\,056$, so the converters made on average
$24 - n_{23}/n_\mathrm{packets} = 24 - 62/281\,056 = 23.99978$ frames per microframe, 9.2 ppm fewer than 24 (Eq. 11).
How many frames each playback packet carries must follow the converters' rate, or the device runs out of samples or
overflows, and USB audio leaves that to the endpoints' synchronization type. The E2x2 declares its playback endpoint
asynchronous, so its own clock rules, and its capture endpoint an "implicit feedback data endpoint": the host is to
read the converters' rate from the capture packets. Linux recognises that declaration (`sound/usb/implicit.c`,
`add_generic_uac2_implicit_fb`, lines 111 to 131, the test at line 130 [U19]) and drives the playback from the
capture endpoint, which `/proc/asound/E2x2/stream0` reports as "Implicit Feedback Mode: Yes".

### 8.2 The device sizes its capture packets from a measured rate, and Linux copies the sizes into its playback

XMOS's reference firmware, lib_xua, measures the converters' rate against the microframes. At every start of a
microframe it reads how many master-clock cycles have passed (`ep_buffer.xc`, line 557 [U17]), and every 128
microframes, 16 ms, it turns their sum into `g_speed`, frames per microframe as a fixed-point number with 16
fractional bits, carrying the remainder of the division into the next 16 ms (lines 673 to 695). Each capture packet's
size then comes from that rate rather than from a count of the samples captured in the microframe: a fractional
accumulator adds `g_speed` once per packet and its integer part is the packet's frame count (`decouple.xc`, lines 553
to 558 [U7]), and the packet is filled with that many samples from the ADC. A capture FIFO of four packets takes up the
difference between the packets' rhythm and the ADC's, and since the remainder is carried, the sizes add up over many
windows to the frames the converters really produced.

For each capture transfer that completes, Linux prepares a playback transfer whose packets carry as many frames as the
capture packets did (`sound/usb/endpoint.c`, `snd_usb_handle_sync_urb`, line 1813 [U8]; a capture packet with an
error status, or of no frames, leaves a zero there, line 1816, and a zero gives the playback packet the nominal size,
lines 222 to 233 [U25]). The transfers hold 8 packets, 1 ms, and there are 12 of them (lines 1196 to 1202). At the
start no playback transfer goes out until the first capture transfer has come back (lines 1596 to 1600), and afterwards
each playback transfer is queued when a capture transfer completes, so the host keeps two to four transfers of
playback, 2 to 4 ms, queued ahead of the bus (Section 8.14). The flag `QUIRK_FLAG_PLAYBACK_FIRST` changes both: with
it all 12 playback transfers go out at the start with the nominal sizes (the loop from line 1603), before any capture
packet has returned, and about 12 ms of playback stays queued. Linux sets the flag itself for Roland, BOSS and Pioneer
interfaces (`implicit.c`, lines 171, 320 and 344) and for Behringer's UMC202HD, UMC204HD and UMC404HD (`quirks.c`,
lines 2300 to 2305), whose change credits the implicit feedback it turns on, not this flag, with ending their stutter
[U19, U25]; it does not set it for the E2x2.

### 8.3 A host that falls behind leaves ten packets out only where the controller schedules by frame number

If the host submitted a playback transfer too late, the host controller's ring for that endpoint would run empty. The
next transfer is then not placed right after the last one but at the current microframe plus the controller's
scheduling threshold plus `XHCI_CFC_DELAY`, 10 microframes, rounded up to the next 1 ms frame
(`drivers/usb/host/xhci-ring.c`, lines 4307 to 4322; `xhci.h`, line 1695 [U18]). The device would then go without
playback for at least 10 microframes, $10 \times 24 = 240$ frames at 192 kHz, and the slip would be ten packets or
more. The slips are two packets, sometimes three or four (Section 7.7), and every sample the host sent reached the
converters (Section 4.5). Where the controller schedules by frame number, the slip therefore happens inside the
device while the host's packets arrive on time. The controller does so only if it reports the Contiguous Frame ID
capability; otherwise every transfer goes out as soon as the controller can send it, and a transfer that reaches an
empty ring can resume the playback a few microframes late with every sample kept, which gives the slips' signature
(Section 11.2).

### 8.4 The device's playback FIFO keeps about one packet of margin, and an underflow costs two packets

The reference firmware keeps the playback in a FIFO of four packets of the largest size, 604 bytes with its length
word at 192 kHz (Eq. 7; `decouple.xc`, line 46). It starts playing, and resumes after an underflow, only when the
FIFO holds at least one packet of the largest size, `OUT_BUFFER_PREFILL` (line 57; lines 236 to 256). A packet of 24
frames takes 580 bytes, so the FIFO must hold two packets before the converters get anything but silence. It declares
an underflow when, at the end of a packet, the read pointer has reached the write pointer (line 639).

After a start the FIFO therefore holds between one and two packets: one arrives every microframe and one is played
every microframe, and each packet is in the FIFO about one packet, 125 µs, before the converters need it. When that
margin is gone, the device plays silence until two packets have arrived, $2 \times 24 = 48$ frames or
$48 / 192\,000 = 250$ µs: the slips of Section 5.4, with every sample of the host kept and played later. When the FIFO
fills up instead, to less than one largest packet of free space, the device stops taking packets until half the FIFO
is free (lines 983 to 1024) and loses what the host sends meanwhile; no opening has shown such a step backwards.

An underflow returns the FIFO to the state of a start, two packets in hand, rather than adding two packets to what it
held, because the FIFO was empty when the silence began. With every sample kept, that holds only if the host's packets
reached the device correspondingly later after the slip; with the packets on time, the FIFO would keep each silence
(Eqs. 28 to 30, Section 11.3). It fits Section 7.6, where openings that slipped in their first seconds slipped later
as often as those that did not; a later slip, by contrast, lowers the rate of further slips about tenfold (Section
11.4).

### 8.5 What the reference code leaves unexplained

- Copying the sizes packet by packet keeps the FIFO's level constant: the host sends what the device measured its
  converters to use, and the level moves only by about one frame as the packets of 23 frames come. The two-hour
  record of Section 3 confirms it for the E2x2: its phases moved by at most 6.95 µrad over 2.15 h, which Eq. (3)
  turns into $6.95 \times 10^{-6} \times 192\,000 / (2\pi \times 1000) = 2.1 \times 10^{-4}$ frames, so the delay
  through the FIFO did not drift. A rate measured against another clock than the converters', which lib_xua offers
  as `FB_USE_REF_CLOCK` (the chip's 100 MHz reference instead of the master clock, `ep_buffer.xc` lines 553 to 557),
  would make the level drift and is therefore not at work in that record.
- With a constant level, nothing in the reference code has the period of the lattice,
  $T = 125\ \mu\mathrm{s} / \delta$ (Eq. 10), the time in which the converters' clock falls one whole packet behind
  the microframes. A step of the E2x2's firmware that runs on a fixed grid of its own clock, such as a block of 24
  frames taken at once from the FIFO, would see its margin go through one packet once per $T$ and come closest to
  zero at one phase of that cycle. Whether the E2x2's firmware has such a step is not public; this is an inference.
- Why the slips thin out over the first minutes of an opening (Section 7.7) does not follow from the reference code
  either: with the level constant, the margin at the closest phase is the same in every cycle. Section 11.4 finds the
  thinning to be a change of state after an opening's first later slip, which needs a slip to leave more margin than
  there was before: a FIFO that keeps the silence (Eq. 29), or a host stream restarted with a larger lead (Section
  11.6).
- Why Windows rarely slips: Topping's Windows driver is Thesycon's and closed. It takes the capture stream as the
  clock reference (Section 6.5), but whether it copies the sizes packet by packet, how much playback it queues ahead
  and which stream it starts first is not published.

lib_xua's own history records start-up problems of this family: "Output sample counter reset on stream start. Caused
playback issues on some Linux based hosts" (version 0.1.2), "Intermittent underflow at MAX_FREQ on input stream start
due to insufficient packet buffering" (3.3.0) and "Input stream sending an erroneous zero-length packet when exiting
underflow state" (4.0.0) [U17]. Which lib_xua version, if any, the E2x2's firmware V1.13 is built on is not public.

### 8.6 Observations that would tell, and a first lever on Linux

Which of these to make, and in what order, is the user's choice:

- Linux with the playback started first: the option `quirk_flags=152a:8752:playback_first` of the module
  `snd-usb-audio` (Section 6.5, [U12]), loaded again with it while the E2x2 is unplugged, then the slip test as in
  Section 7. It changes the start (playback before capture) and the host's queue (about 12 ms instead of two to four
  transfers), as the Behringer workaround does; a lower rate of slips, or a moved lattice, would point at the start.
- A USB recording under Linux (usbmon [U11]) of one opening of 1200 s, keeping each playback transfer's start frame
  and each packet's status from the completion events: it shows whether any playback packet missed its microframe at
  a slip, measures the packets of 23 frames per second on the same day ($\delta$ and $T$ by Eqs. 10 and 11), and
  gives the phase of the 23-frame pattern at each slip.
- A USB recording under Windows with USBPcap, a capture driver for Windows that the user would install, read with
  Wireshark: how Thesycon's driver sizes its playback packets against the capture packets, which stream it starts
  first, and how much playback reaches the device before the capture starts.
- Openings at 48 kHz under Linux: by Eq. (10) the lattice keeps a period near 11.5 s if it comes from the clock
  offset, while a cause tied to frames would change it.

### 8.7 The playback-first test on the Linux computer: how the flag is set, checked and undone

The first observation of Section 8.6 starts the E2x2's playback before its capture, with about 12 ms of playback
queued. It is recorded here as it was set up on the evening of 14 December 2026, whatever it shows, so that it can be
repeated and traced. The run of 1200 s had stopped after 20 openings, during the 21st at 18:53 by the computer's
clock. Its complete file, the 19 openings of Section 7.7 and a 20th with slips of 49 frames at 0.74 s and of 47
frames at 199.82 s, is `research_records/e2x2_link/slip_test/linux_1200s/slip_results_all20.jsonl`, and the E2x2 was
free.

The option `quirk_flags` of `snd-usb-audio` can be written while the module is loaded (`sound/usb/card.c`, line 129,
mode 0644) and takes entries of the form `VID:PID:FLAGS`, the flags given by name or as a hexadecimal number
(`Documentation/sound/alsa-configuration.rst`, the option `quirk_flags`; `sound/usb/quirks.c`,
`snd_usb_init_quirk_flags_parse_string`, lines 2588 to 2675 [U20]). The driver reads it when a device is probed
(`card.c`, `snd_usb_init_quirk_flags`, lines 714 to 736, called at line 797), so the E2x2 has to be detected again after
the option is written, and the flag adds to the one the built-in table gives every device of the vendor 152a,
`dsd_raw` (`quirks.c`, line 2445). The driver compares flag names whole with `strcasecmp`
(`snd_usb_quirk_flags_from_name`, lines 2536 to 2549), so the string must be written without the newline that `echo`
appends. `playback_first` is bit 4, 0x10.

The flag is set by

```
printf '152a:8752:playback_first' | sudo tee /sys/module/snd_usb_audio/parameters/quirk_flags; echo
```

and the driver's debug messages, which the checks below read, are switched on by

```
echo 'module snd_usb_audio +p' | sudo tee /sys/kernel/debug/dynamic_debug/control
```

The E2x2 is detected again without unplugging it by withdrawing its USB authorization and restoring it. Its USB device
was 3-1, bus 3 and port 1, when the test was set up; after a cable has been plugged in again,
`grep -l 152a /sys/bus/usb/devices/*/idVendor` finds it.

```
echo 0 | sudo tee /sys/bus/usb/devices/3-1/authorized; sleep 2; echo 1 | sudo tee /sys/bus/usb/devices/3-1/authorized
```

The flag has taken effect when the kernel's log shows "From module param apply quirk flag playback_first for device
152a:8752" beside the line for `dsd_raw` (`quirks.c`, `snd_usb_apply_flag_dbg`, lines 2551 to 2571). Were it to show
"unknown flag" instead, the hexadecimal form `152a:8752:0x10` would be written in the first step.

```
sudo dmesg | grep -i "quirk flag" | tail -4
```

The slip test then runs with the settings of the openings of 500 s of Section 7, into a results file of its own:

```
cd ~ && nohup python3 ./scm-linux/frontend/checks/loopback_slip_test.py --openings 20 --seconds 500 --label playback_first --results slip_results_playback_first.jsonl > output_pf.log 2>&1 < /dev/null & tail -f output_pf.log
```

Once the first opening has started, the log shows whether the playback started first: with the flag the driver
reports "12 URBs submitted for EP 0x1" when the playback starts (`endpoint.c`, line 1644), without it "No URB
submission due to implicit fb sync" (line 1598). The debug messages are switched off afterwards.

```
sudo dmesg | grep -E "EP 0x1|implicit fb" | tail -6
echo 'module snd_usb_audio -p' | sudo tee /sys/kernel/debug/dynamic_debug/control
```

The flag does not survive a reboot. It is cleared by writing an entry that names no device, followed by the detection
above. Writing a number instead, such as 0, would take the option's older meaning, flags for a card by its position,
and that bypasses the built-in table, `dsd_raw` included (`card.c`, lines 720 to 725).

```
printf ';' | sudo tee /sys/module/snd_usb_audio/parameters/quirk_flags; echo
```

Without the flag, 60 of the 64 openings of 500 s slipped and all 20 openings of 1200 s, at 0.0020 slips per second from
20 s on (Sections 7.1 and 7.7). Because the early slips differed between the night's run and the afternoon's
(Table 12), a run without the flag at a similar time of day gives the fairer comparison. The test's results go to
`research_records/e2x2_link/slip_test/linux_playback_first/` when they are copied from the computer.

### 8.8 The Behringer precedent: other firmware, a periodic stutter, and what its fix means for the E2x2

Sections 8.2, 8.6 and 8.7 cite Linux's workaround for Behringer's UMC202HD, UMC204HD and UMC404HD as a precedent for
starting the playback first. The bug report behind that workaround [U21] shows how far the precedent carries.

Which USB controller the Behringer interfaces use is stated neither in the report nor in Behringer's product pages
nor in the other sources first found; a photograph of a UMC404HD's board (Section 8.10) shows an XMOS chip of another
series than the E2x2's. Their Windows driver is Thesycon's, as the E2x2's is: driver databases list it as
TUSBAudio for 1397:0509 [U21]. Their USB descriptors, though, are laid out unlike the E2x2's. The UMC404HD with
firmware 1.35 plays to endpoint 0x08, captures from endpoint 0x88 and declares an explicit feedback endpoint, 0x84, for
its playback, which Linux used ("found sync_ep=0x84", with implicit feedback off, comment 31 of the report). The E2x2
plays to 0x01 and captures from 0x81, marked as an implicit feedback data endpoint. That is how lib_xua numbers and
marks its endpoints when it is built without a feedback endpoint: endpoint 0 for control, then the audio endpoint of
each direction, then any further ones in order (`xua_conf_default.h`, lines 1186 to 1219; `xua_ep0_descriptors.h`,
line 1487 [U17]). The Behringer's numbers 4 and 8 do not follow that scheme, so the two run different firmware,
on XMOS chips of two series (Section 8.10).

Their fault was of another kind. With firmware 1.35, but not with 1.12 (comments 3 and 19), the playback stuttered at
regular intervals while Linux fed it by the explicit feedback: every 8 to 9 s at 48 kHz on a computer with an Intel i7,
almost every second on a Raspberry Pi 4, and more often at higher rates (comments 33 and 36). It stopped when Linux was
told to ignore the feedback endpoint, follow the capture stream instead and start the playback first, the option
`quirk_flags=0x20010`, `playback_first` and `generic_implicit_fb` together, on kernels 5.18 and 5.19 (comments 61 to
71). Following the capture stream alone (`implicit_fb=1`) fixed the UMC204HD and the UMC202HD but silenced the
UMC404HD (comments 59, 60 and 73), and starting the playback first alone did not help (comment 29). A regular dropout
whose period depends on the computer and on the rate is what a lasting difference between the rate the host sends and
the rate the device plays produces. That belongs to the same family as the E2x2's lattice, a beat of the two clocks
(Eq. 10), but the E2x2 slips only now and then at lattice times instead of dropping out in every period.

For the E2x2 the main part of the Behringer fix, following the capture stream, is what Linux already does, because the
E2x2 declares it (Section 8.1). Only the playback-first half is new, and the report does not show it helping on its
own. The test of Section 8.7 is cheap and worth running, but the precedent does not promise a change.

### 8.9 Other reports of USB audio dropouts, and what they add

Six further reports were read while looking for the Behringer precedent [U22]. None describes the E2x2's pattern of
two-packet silences on a lattice, but three of them add something.

- A patch of July 2026 for a device sold as "Generic USB Audio" (USB ID 1e0b:d01e) with crackling while a computer
  starts found many warnings of the host controller's driver about frame synchronization in the kernel's log. It makes
  that device's transfers start as soon as possible (`URB_ISO_ASAP`) and skips its first four feedback packets, and
  the maintainer asked for the change as a flag of the quirk table; it was not confirmed upstream in the thread. The
  host controller's driver warns at that level when a transfer's frame lies outside the window it can schedule
  (`xhci_get_isoc_frame_id`, [U18]). The slip test keeps every kernel message about USB, the host controller, power,
  PCIe, Thunderbolt and sound during each opening (`loopback_slip_test.py`, `kernel_messages`). Over the 107 Linux
  openings of Sections 5.4 and 7, 23 of 100 s, 64 of 500 s and 20 of 1200 s, it kept a single line, about the
  computer's Wi-Fi transmit power. The host controller's driver therefore warned about no transfer around any slip,
  consistent with Section 8.3. Its messages about missed microframes are at debug level and would not appear.
- XMOS's own reference design (issue 120 of `sw_usb_audio`, opened in January 2023) had periodic glitches with missing
  samples at 44.1 and 48 kHz under Windows' built-in driver through ASIO4ALL 2.15, not at 88.2 to 192 kHz, and with
  version 2.14 at 176.4 kHz. XMOS told host from device by recording the USB data from host to device and finding the
  same glitches in it, which pointed at the host's driver. That is the method of the USB recordings proposed in
  Section 8.6.
- lib_xua's issue 434 (October 2024) is a capture-side underflow at 16 kHz with two channels that never ends: the
  firmware leaves the underflow only while the FIFO's fill level lies from two up to three of the smallest packets,
  24 to below 36 in that issue's numbers, but its overflow handling drains the FIFO only down to two of the largest
  packets, 40, so the window is never reached. It shows that the thresholds of Section 8.4 have corner cases that
  depend on the rate and the number of channels.

The other three, a request for comments of November 2024 on xruns not being reported in Linux's low-latency playback
mode, the maintainer's reply to the July 2026 patch, and an Ubuntu report of pops of about 15 ms at regular intervals
from an FX-Audio DAC-X6, do not bear on the slip. Reports of stuttering with TC-Helicon's GoXLR (kernel bugs 211211 and
215079), Yamaha's THR5 (kernel bug 219567) and Steinberg's UR22 also involve implicit feedback; Section 8.10
reads them.

### 8.10 Earlier dropouts whose period changed with the computer, and which of these interfaces carry XMOS chips

Section 8.9 found the reports on TC-Helicon's GoXLR, Yamaha's THR5 and Steinberg's UR22 but did not read them. They
are read here from copies of the pages [U23], together with a thread on Solid State Logic's SSL 2+, whose USB
descriptors are laid out like the E2x2's. They bear on the E2x2's slip in two ways: in each, the dropouts came at a
regular period that changed from one computer to another, and several of the interfaces are built, like the E2x2, on
XMOS's chips and reference code, which says how far their fixes carry. Table 14 lists the reports, with the Behringer
report of Section 8.8 for comparison.

*Table 14. Reports of playback dropouts under Linux on USB audio interfaces, each ended by pacing the playback by the
capture stream or by the order in which the two start; comments and messages are those of the reports [U21, U23], and
the last column gives where Linux 7.0 holds the fix.*

| Interface (USB ID) | Report | Dropouts | Computers compared | What ended them | In Linux 7.0 |
|---|---|---|---|---|---|
| TC-Helicon GoXLR and GoXLR Mini (1220:8fe0, 1220:8fe4) | Kernel bug 211211, 2021, Linux 5.10 | The playback stuttered every 3 to 4 s on a USB 3.0 port of the motherboard and about every 30 s on a PCIe USB 3.0 card; the capture never did (description, comment 6) | Two host controllers of one computer | Linux 5.11's implicit feedback (comments 10, 11, 14 and 15), which left the playback silent outside JACK until bug 215079 was fixed | Detected from the descriptors (`implicit.c` lines 325 to 334); no entry for 1220:8fe0 in `implicit.c` or `quirks.c` |
| TC-Helicon GoXLR (1220:8fe0) | Kernel bug 215079, 2021 and 2022, Linux 5.11 to 5.18 | No sound unless a capture ran first (comments 40 and 41); with implicit feedback switched off by a patch, a drop of about 100 ms every 2 s (comment 60); before Linux 5.11, cutouts about every second on another user's computer (comment 24) | None | Preparing the capture endpoint, which paces the playback, before the playback endpoint (comments 106 to 115), merged for Linux 5.19 (comment 112) | `pcm.c` lines 689 to 695, for every device |
| Yamaha THR5 (0499:1506) | Kernel bug 219567, 2024, Linux 6.8 | A pop every few seconds at 44.1 kHz (description) | Pops with an ASRock B650i Lightning WiFi board and an AMD Ryzen 7950X3D under Ubuntu 24.04.1 and 20.04.6; none with a ThinkPad X1 Carbon Gen 7, an ASUS VivoPC X with a Core i5-7300HQ, the ASRock board under Windows 11, or the ASRock board with a Boss Katana Air | `implicit_fb=1`, then a quirk for Linux 6.13-rc3 (comment 5); the option did not help a THR30II and a THR10 (comment 6) | `quirks.c` lines 2196 and 2197, `QUIRK_FLAG_GENERIC_IMPLICIT_FB` |
| Steinberg UR22 (0499:1509) | Thread on alsa-devel, December 2020, Linux 5.4 and 5.8 | Crackling every 5 to 10 s, at times in one channel only | Crackling with a workstation with a Xeon X5687; none with a ThinkPad X220 with a Core i5-2540M under the same Ubuntu 20.04 and kernel, nor under Windows on the workstation | `implicit_fb=1`, then a quirk for Linux 5.11 (messages of 9 December) | `quirks.c` lines 2198 and 2199, `QUIRK_FLAG_GENERIC_IMPLICIT_FB` |
| Solid State Logic SSL 2+ (31e9:0002) | Thread on alsa-devel, "Clock sync problem?", June 2020 | No dropout reported; a recorded click track drifted from the played one by about 5 ms in 30 s | Linux against OpenBSD, under which the tracks lined up | Implicit feedback from endpoint 0x81 of interface 2, as a quirk (message of 10 June) | `implicit.c` lines 56 and 57, `IMPLICIT_FB_FIXED_DEV` for the SSL2 and the SSL2+ |
| Behringer UMC202HD, UMC204HD and UMC404HD (1397:0507 to 0509), bcdDevice 1.35 | Kernel bug 215934, 2022 (Section 8.8) | A stutter every 8 to 9 s at 48 kHz on a computer with an Intel i7, almost every second on a Raspberry Pi 4 (comments 33 and 36) | The two computers | Generic implicit feedback with the playback started first (comments 61 to 71) | `quirks.c` lines 2300 to 2305 |

In the four reports on the GoXLR's stutter, the THR5, the UR22 and the SSL 2+, Linux fed the playback at its own pace.
None of these interfaces has a feedback endpoint, as the reporter of the THR5 notes ("the device lacks a feedback
source"), and Linux did not yet follow their capture streams, so the host sent the nominal number of frames per second
of its own clock while the device played them at the rate of its own. The difference collects in the device's playback
FIFO. With $f_\mathrm{h}$ the frames per second the host sends and $f_\mathrm{d}$ the frames per second the device
plays, both near the nominal rate $f_s$, the FIFO's level moves by $f_\mathrm{h} - f_\mathrm{d} = \delta f_s$ frames per
second, and a margin of $M$ frames lasts

$$
T_\mathrm{FIFO} = \frac{M}{|\delta|\, f_s} , \qquad \delta = \frac{f_\mathrm{h} - f_\mathrm{d}}{f_s} . \tag{15}
$$

When the margin is used up, the FIFO underflows or overflows and the firmware starts it again, as lib_xua's does
(Section 8.4), and the cycle repeats, so the dropouts come every $T_\mathrm{FIFO}$ for as long as the stream runs. The
host counts its frames by the microframes its controller times, so $\delta$ is the difference between two oscillators,
the host controller's and the device's, and another controller gives another period. The GoXLR shows it: on one
computer its dropouts came every 3 to 4 s on the motherboard's controller and about every 30 s on a PCIe card's. At
48 kHz, the only rate its descriptors offer (bug 215079, comment 103), a packet holds
$N_\mathrm{packet} = 48\,000\ \mathrm{s^{-1}} \times 125\ \mu\mathrm{s} = 6$ frames (Eq. 2). With a margin of $m$
such packets, $M = 6m$, and 3.5 s taken for "3 to 4 s", Eq. (15) gives
$|\delta| = 6m / (48\,000\ \mathrm{s^{-1}} \times 3.5\ \mathrm{s}) = 3.6 \times 10^{-5}\, m$ on the motherboard's
controller and $|\delta| = 6m / (48\,000\ \mathrm{s^{-1}} \times 30\ \mathrm{s}) = 4.2 \times 10^{-6}\, m$ on the
card's, 36 and 4.2 ppm for one packet. The E2x2's own offset from the Linux computer's bus, 9.2 to 10.9 ppm (Eqs. 10
and 6), is of the same order. With a margin of exactly one packet,
$M = N_\mathrm{packet} = f_s \times 125\ \mu\mathrm{s}$, Eq. (15) becomes Eq. (10): a FIFO that drifts and the
E2x2's lattice share the period $125\ \mu\mathrm{s} / \delta$, though not the mechanism.

All of these reports ended with Linux pacing the playback by the capture stream, which it already does for the E2x2
(Section 8.1), and the GoXLR's fix of the start order is in Linux 7.0 for every device. Their dropout is also not the
E2x2's: a FIFO that drifts fails once in every period of every opening for as long as the stream runs, while the E2x2
slips at only some lattice points, at most twice after the first 10 s of an opening of 500 s (Section 7.2), less
often as an opening goes on (Section 7.7), and its two-hour record kept the delay through the FIFO to
$2.1 \times 10^{-4}$ frames (Section 8.5).

What the reports add is a way to test whether the host's clock takes part in the E2x2's lattice. Eq. (10) takes
$\delta$ against the bus's microframes, which the host controller times, so another controller would move the
lattice's period as it moved the GoXLR's. Section 7.2's steps under Windows, on another computer, point the other
way: three of the four after 10 s lay within 0.75 s, the fit's rms residual, of the lattice fitted under Linux, one of
them at $k = 6$ within 0.20 s. A host whose microframes run faster or slower than the Linux computer's by the fraction
$\Delta$ turns $\delta$ into $\delta + \Delta$ and moves the $k$-th lattice point by

$$
\Delta t_k = k \left( \frac{125\ \mu\mathrm{s}}{\delta + \Delta} - \frac{125\ \mu\mathrm{s}}{\delta} \right)
\approx -k\, T\, \frac{\Delta}{\delta} . \tag{16}
$$

With $|\Delta t_6|$ at most 0.95 s, the step's 0.20 s from the point plus the rms residual of 0.75 s, $T = 11.5074$ s
and $\delta = 1.09 \times 10^{-5}$ (Eq. 10), Eq. (16) bounds
$|\Delta| \le 0.95 \times 1.09 \times 10^{-5} / (6 \times 11.5074) = 1.5 \times 10^{-7}$: the two computers'
microframes would have had to agree within 0.15 ppm, a seventieth of the E2x2's offset from the Linux computer's bus.
Three readings remain, and the records do not choose among them.

- The three Windows steps lay near lattice points by chance, which Table 10 puts at 0.008.
- The two host controllers' clocks agree within 0.15 ppm.
- The period does not involve the host's clock. Two clocks inside the E2x2, such as its converters' master clock and
  the clock that times its firmware, would, if they come from different oscillators, beat with a period of their own,
  the same on any host, and the start of the streams would set its phase. The 18 % gap between $\delta$ from the
  packets of 23 frames and $\delta$ from the lattice (Section 7.3) would then need no change of temperature to
  explain. This reading needs the same E2x2 on both computers, which the records do not state.

Openings with the E2x2 on another host controller under Linux would tell them apart: a PCIe USB card with its own
crystal, as in the GoXLR's report, or another computer. A USB recording on that controller gives its $\delta$ from the
packets of 23 frames (Eq. 11) and with it the period that the host-clock reading predicts (Eq. 10); a lattice that
stays at 11.5 s rules the host's clock out. A second controller built into the same computer may run from the same
reference and need not move $\delta$. For a mitigation the answer matters: a beat with the host's clock gives fewer
lattice points per hour on a controller whose clock lies closer to the E2x2's ($T$ grows as $\delta$ shrinks,
Eq. 10), while a beat inside the device leaves the host only the start of the streams, the lever that Section 8.7
tests.

The second question these reports raise is which of the interfaces share the E2x2's chip and firmware, since a fix
for a sibling carries further than one for a stranger. Table 15 sets what was found on each against the defaults of
XMOS's reference code.

*Table 15. The USB chip and the USB audio descriptors of the interfaces of Table 14 and of the E2x2, against the
defaults of XMOS's lib_xua 3.5.1 [U17]; the unit IDs as the descriptors or Linux's debug log give them [U21, U23].*

| Interface (USB ID, bcdDevice) | USB chip, and the evidence | Unit IDs | Endpoints: playback; capture; explicit feedback |
|---|---|---|---|
| lib_xua 3.5.1, defaults | XMOS's reference code | Clock source 41, clock selector 40; input terminal 2 (USB streaming), feature unit 10, output terminal 20 (analog); input terminal 1 (analog), feature unit 11, output terminal 22 (USB streaming); extension units 50, 51 and 52, mixer unit 60 (`xua_conf_default.h` lines 1276 to 1294) | Endpoint 0 for control, then each direction's audio endpoint, 0x01 and 0x81 when built without a feedback endpoint (lines 1186 to 1219) |
| Topping E2x2 (152a:8752, 1.13) | XMOS XU208-128, marked U30870C10 (Section 6.5) | Clock source 41, clock selector 40; input terminal 2 to output terminal 20 through feature unit 10; input terminal 1 to output terminal 22 through feature unit 11 (its descriptors, read on the Linux computer) | 0x01; 0x81, marked as implicit feedback data; none |
| Solid State Logic SSL 2+ (31e9:0002, 0.61) | XMOS XU212-256-FB236, marked U11280C20, on the board of the SSL 2, which the SSL 2+ shares (iFixit's teardown, steps 4 and 8) | Clock source 41, clock selector 40; input terminal 2 to output terminal 20, with extension unit 51 on terminal 2; input terminal 1 to output terminal 22 through extension unit 52 and feature unit 11; extension unit 50 and mixer unit 60 (lsusb in the thread, message of 10 June 2020) | 0x01; 0x81, marked as implicit feedback data; none |
| Behringer UMC404HD (1397:0509, 1.35) | XMOS XS1-U8A-64-FB96-C5, by the marking 8U6C5 on a photographed board (below) | Clock 40 named by its terminals and clock source 41 behind it, feature unit 10 (bug 215934, title and comment 31) | 0x08; 0x88; 0x84 (comment 31) |
| TC-Helicon GoXLR (1220:8fe0, 1.00) | Not found | Clock 40 named by its terminals (bug 215079, comments 64 and 70) | 0x08; 0x88, which Linux uses as implicit feedback (comment 103); none |
| Steinberg UR22 (0499:1509, 1.00) | Not found | None: its interfaces are of the vendor-specific class 255 | 0x07; 0x86; none |
| Yamaha THR5 (0499:1506) | Not found | Not in the report | Not in the report; "the device lacks a feedback source" |

The Behringer's chip comes from a thread on DigiKey's forum of 5 October 2022, in which the owner of a UMC404HD whose
controller had burned asked how to replace it [U23]. The photograph of the board (post 3) shows the chip at IC6 with
the XMOS logo and, under it, the lines 8U6C5 and SK1748SU1 and a third that reads, as far as the photograph allows,
PGGF13.00, the marking of the part the owner found for sale (post 1).
XMOS's datasheet of the XS1-U8A-64-FB96 lists 8U6C5 as the marking of its commercial grade, XS1-U8A-64-FB96-C5, and
its marking scheme reads the line as 8 logical cores, the family U, $2^6 = 64$ KB of RAM, the commercial temperature
grade and 500 MIPS [U23]. A reply in the thread found no part number on XMOS's web site that matched the marking
(post 4). The XS1-U8A-64 belongs to XMOS's XS1 series, its datasheet dated 2013; the E2x2's XU208 and the SSL 2's
XU212 are xCORE-200 parts.

Where the chip is known, the unit IDs of XMOS's reference code came with it. The E2x2 and the SSL 2+ have lib_xua's IDs
and its endpoint numbers; the Behringer has its clock and feature-unit IDs with endpoint numbers and an explicit
feedback endpoint of its own. The IDs alone do not prove an XMOS chip, since any firmware may number its units so. The
GoXLR, whose chip was not found, shows the clock 40 and the Behringer's endpoint numbers 0x08 and 0x88 on the same
interfaces 1 and 2, and TC-Helicon has belonged to Behringer's owner since 2015 [U23]; that makes it likely,
though not shown, that it runs the Behringer's firmware family and with it an XMOS chip. The UR22 and the THR5 show
nothing of the kind: the UR22's interfaces are vendor-specific, and no chip was found for either.

For the E2x2 this sorts the fixes. The SSL 2+ is its nearest relative, with lib_xua's layout down to the endpoints and
no feedback endpoint, and its one fix under Linux, pacing the playback by endpoint 0x81, is what Linux 7.0 does for the
E2x2 from its descriptors. The Behringer runs other firmware on a chip of another series and paced its playback by an
explicit feedback endpoint that the E2x2 lacks, so of its fix only the playback-first half applies (Section 8.8). The
GoXLR's start order holds for every device in Linux 7.0. None of these reports therefore names a change that Linux 7.0
lacks for the E2x2 beyond the playback-first flag under test (Section 8.7).

### 8.11 Starting the playback first removed the slips, and the E2x2's descriptors follow XMOS's reference code with its names changed

The playback-first test that Section 8.7 set up has run, and Section 8.10 left open how closely these interfaces
follow XMOS's reference code. Both now have answers, and together they point at the start of the streams.

The run with `quirk_flags=152a:8752:playback_first` on the Linux computer, on 14 December from 20:17, ended after 8
openings of 500 s; the E2x2 had been detected afresh at 20:16 to take the flag. In every opening the kernel's debug
lines show the playback endpoint started before the capture endpoint, with "12 URBs submitted for EP 0x1", and never
the line "No URB submission due to implicit fb sync" that marks a playback held back for the capture's first packets
(`endpoint.c`, lines 1598 and 1644 [U20]). No opening slipped: no event, zero run, other event, counter increment or
lost frame on any input. Table 16 sets the run against the two runs without the flag, and Figure 9 shows when their
openings slipped. `scripts_archive/e2x2_rate/slip_playback_first.py` reads the three results files (output and data in
`research_records/e2x2_link/slip_test/linux_playback_first/`).

*Table 16. The slip test on the E2x2 at 192 kHz under Linux with and without the playback-first flag, 14 December;
events merged across inputs as in Section 7.1; shares with Clopper and Pearson's 95 % intervals; times are those at
which the first and the last opening started.*

| Run | Openings | Openings that slipped | Events | Recorded opening-seconds | First event before 2 s | First event before 10 s |
|---|---|---|---|---|---|---|
| Without the flag, openings of 500 s, 01:41 to 10:53 | 64 | 60, 94 % (85 to 98 %) | 94 | 32 000 | 19 | 31 |
| Without the flag, openings of 1200 s, 11:43 to 18:31 | 20 | 20, 100 % (83 to 100 %) | 29 | 24 000 | 2 | 6 |
| Playback first, openings of 500 s, 20:17 to 21:18 | 8 | 0, 0 % (0 to 37 %) | 0 | 4000 | 0 | 0 |

Fisher's exact test puts the chance of 0 of 8 against 60 of 64 at $p = 4.1 \times 10^{-8}$, against 20 of 20 at
$p = 3.2 \times 10^{-7}$ and against both, 80 of 84, at $p = 5.3 \times 10^{-9}$, one-sided. The events tell the same.
If the openings with the flag had slipped at the rate of the run of 500 s, the chance that none of that run's $n$ events
would fall in their time is

$$
P_0 = \left( \frac{T_\mathrm{b}}{T_\mathrm{b} + T_\mathrm{p}} \right)^{n} , \tag{17}
$$

with $T_\mathrm{b}$ and $T_\mathrm{p}$ the opening-seconds recorded without and with the flag. With $n = 94$,
$T_\mathrm{b} = 32\,000$ s and $T_\mathrm{p} = 4000$ s, $P_0 = (32\,000 / 36\,000)^{94} = 1.6 \times 10^{-5}$, where
that rate would have given $94 \times 4000 / 32\,000 = 11.75$ events. The early slips are gone as well: 31 of the 64
openings without the flag slipped within 10 s and none of the 8 with it ($p = 0.008$); within 2 s, 19 of 64 against
none ($p = 0.074$). The control of Section 8.12, run the same evening without the flag, had no slip within 10 s
either, so the evening's runs could not show whether the flag removes these early slips. Its long run in the night
of Section 8.16 had none in 14 openings, at hours at which half the openings without it had slipped within
10 s a night earlier.

![Figure 9](figures/framework_e2x2_playback_first.png)

*Figure 9. The share of the slip test's openings on the E2x2 at 192 kHz under Linux that had slipped by each time
after the streams started, from each opening's first event, for the openings of 500 s and of 1200 s without the
playback-first flag (the latter over their first 500 s), for the 8 openings with it (Table 16), for the control of
Section 8.12, the same evening without the flag, and for the 8 openings of Section 8.13, the night after without the
flag, with the engine starting the capture first (Table 18). Script:
`scripts_archive/e2x2_rate/fig_slip_playback_first.py`; data: `research_records/e2x2_link/slip_test/`.*

The flag was not the only change. The E2x2 was detected afresh just before the run, and the records of the runs
without the flag do not say when it had last been detected. The time of day is an unlikely cause: the run came in the
evening, after the run of 1200 s had slipped in every opening up to 18:31, and Section 5.4's openings of 100 s slipped
on the evening of 13 December. A control separates the flag from the fresh detection: the flag removed as Section 8.7
describes, the E2x2 detected afresh the same way, and the same openings; if the slips come back, the flag is the
cause.

With the flag, Linux submits its 12 playback transfers, with nominal packet sizes, when the playback starts, before the
capture has returned a packet. Without it, the playback waits for the capture's first packets and then copies their
sizes (Section 8.2). One explanation would have been that the first capture packets after a start are unusual, so
that the copied playback starts the device's FIFO short. The USB recordings of Section 4.5 rule that out: there the
capture's packets carried 576 or 552 bytes from the first one, and its zero-length packets, 89 and 91 in the two
recordings, all came at the stop with status $-18$, the transfers cancelled
(`research_records/e2x2_link/usbmon/usbmon_series.txt`). What the flag changes in the device is therefore when the
first playback packets arrive, and in what phase to the device's own cycle, and, for the whole stream, how far ahead of
the bus the playback stays queued (Section 8.14); which of the two stops the slips, and how either keeps the FIFO's
margin small for minutes, with the lattice of Section 7.2 and the thinning of Section 7.7, the reference code does not
show (Section 11.6). The two-hour record of Section 3, opened from the pages with the capture first and the playback seconds later
(Section 7.5), also avoided the start in which the playback waits for the capture's first packets, and it did not
slip either, though by Section 7.7 it had a chance of 0.45 of none at the openings' rate.

The E2x2's complete descriptors, read as root on the Linux computer on 14 December
(`research_records/e2x2_link/usb_descriptors/e2x2_lsusb_v.txt`), add its strings, and these follow XMOS's reference
code entry by entry (Table 17). lib_xua numbers its strings in the order of its string table (`xua_ep0_descriptors.h`,
lines 67 to 341 [U24]): the vendor (1), the serial number (2), the product (3), the names of the two streaming
interfaces and of the two USB terminals (4 to 7), the clock selector (8), the internal clock (9), the DFU interface
(10), the MIDI jacks if it is built with MIDI, then one name per output channel, one per input channel and the mixer's
outputs. When the device starts it writes the vendor's name followed by " Clock Selector", " Internal Clock" and
" DFU" into 8 to 10, and the product's name into 3 to 7 (`xua_endpoint0.c`, lines 307 to 359 [U24]).

*Table 17. The string descriptors of the E2x2 and of the SSL 2+ against the order and the contents of lib_xua 3.5.1's
string table [U24]; the E2x2's as `lsusb -v` read them as root, the SSL 2+'s from the listing in the thread of June
2020 [U23].*

| Index | lib_xua's entry | E2x2 | SSL 2+ |
|---|---|---|---|
| 1 | Vendor | Topping | Solid State Logic |
| 2 | Serial number | None (`iSerial` 0) | None (`iSerial` 0) |
| 3 | Product, also the audio control interface's name | E2x2 | SSL 2+ |
| 4 and 5 | Playback and capture streaming interfaces, the product's name | E2x2 | SSL 2+ |
| 6 and 7 | USB input and output terminals, the product's name | E2x2 | SSL 2+ |
| 8 | Vendor's name and " Clock Selector" | Topping Clock Selector | SSL 2+ Clock Selector |
| 9 | Vendor's name and " Internal Clock" | Topping Internal Clock | SSL 2+ Internal Clock |
| 10 | Vendor's name and " DFU" | Topping DFU | Not in the listing |
| Next, if built with MIDI | MIDI out and MIDI in | None, no MIDI | 11 and 12, not in the listing |
| First output channel | "Analogue 1" in XMOS's generated names | 11, Playback 1 | 13, Output 1 |
| First input channel | "Analogue 1" | 17, Analogue 1 | 17, Input 1 |
| First mixer output | "Mix 1" | None, no mixer | 19, Mix 1 |

The positions follow from the table's order: the E2x2's 6 output channels, 11 to 16, put its first input channel at 17;
the SSL 2+'s MIDI jacks at 11 and 12 put its first output channel at 13, its 4 outputs put its first input channel at 17
and its 2 inputs its first mixer output at 19. In its strings Topping changed only the names, its own and the output channels' (from
"Playback 1"), and what else it changed in the firmware the descriptors do not show; Solid State Logic used the product's name in the clock strings and named its channels "Output" and
"Input". Both keep XMOS's unit numbers and endpoint numbers (Table 15). The unit numbers are the same in XMOS's older
module, sc_usb_audio 6.15.2, as in lib_xua 3.5.1 (`devicedefines.h`, lines 1184 to 1200 [U24]), so they do not date
the firmware. The missing feedback endpoint does, a little: XMOS made implicit feedback the default whenever an input
stream exists in sc_usb_audio 6.13.0 and made the explicit feedback endpoint the default again in lib_xua 3.2.0 [U24],
so the E2x2's and the SSL 2+'s firmware either predate 3.2.0 or turn that endpoint off. lsusb names the E2x2's vendor
ID, 152a, as Thesycon Systemsoftware & Consulting, the maker of its Windows driver (Section 6.5), from the USB ID list.
The Behringer's firmware 1.35 keeps XMOS's unit numbers (clock 40 and 41, feature unit 10; Table 15) but numbers its
product string 2 instead of 3 (bug 215934, comment 62 [U21]) and its endpoints 0x08, 0x88 and 0x84: XMOS's code with a
string table and an endpoint map of its own, on the older XS1 chip (Section 8.10).

What the interfaces built on XMOS's code share in these records is a sensitivity to how the streams start, more than
any problem of the clocks. The E2x2 stops slipping when the playback starts first; the Behringer's periodic stutter
needed the playback started first on top of following the capture (Section 8.8); the GoXLR stayed silent until Linux
prepared its two endpoints in the other order (Section 8.10). XMOS's own change log records fixes at the start of a
stream and at the edges of an underflow, one of them for Linux hosts in particular [U24]: feedback that was wrong until
two start-of-frame tokens had arrived (lib_xua 0.1.0); an output sample counter not reset when a stream started, which
caused playback problems with some Linux hosts, and wrong feedback brought in by sc_usb_audio 6.13 (both 0.1.2);
underflows of the input stream at its start at the highest rate (3.3.0); a zero-length input packet sent on leaving an
underflow (4.0.0); and the input buffer's size and its exit from underflow (4.1.0). Which of these fixes the E2x2's
firmware V1.13 carries is not public.

For the E2x2 this is the first lever that works, and the control of Section 8.12 confirms it for the slips after the
first seconds. Which to use is the user's choice:

- The flag kept on the Linux computer, as an option of `snd-usb-audio` in a file under `/etc/modprobe.d`; it acts on
  152a:8752 only, and stays set there until it is removed.
- The program's own start in the order of the pages, the capture first and the playback later. It needs no change to
  the system, but a test of its own: the two-hour record suggests it without showing it.
- A quirk entry for 152a:8752 proposed for Linux, like the Behringer's (Section 8.8), now that the control has
  confirmed the flag (Section 8.12).

### 8.12 The control: the same openings with the flag removed and the E2x2 detected afresh

Section 8.11 left one difference besides the flag: the E2x2 had been detected afresh just before the flag's run. The
control repeats that run with the flag removed and the device detected afresh the same way, on the same evening. It was
set up on 14 December by Section 8.7's steps, with the flag's entry replaced:

- The flag was cleared by writing an entry that names no device,
  `printf ';' | sudo tee /sys/module/snd_usb_audio/parameters/quirk_flags`; the option reads back `;` as its first
  entry.
- The driver's debug messages stayed on, as they were during the flag's run. They print when a stream starts or stops,
  not for each packet. The runs of Sections 7.1 and 7.7 had them off.
- The E2x2 was detected afresh at 22:07:44 by withdrawing and restoring its USB authorization, as before the flag's
  run. The kernel's log then shows the flag of the built-in table alone, "From builtin table apply quirk flag
  DSD_RAW for device 152a:8752", and none from the option (`quirks.c`, `snd_usb_apply_flag_dbg`, lines 2551 to
  2571 [U20]).
- The slip test ran as many openings as the flag's run had, from 22:08:30:
  `loopback_slip_test.py --openings 8 --seconds 500 --label control_no_flag --results slip_results_control.jsonl`.

At the first opening the kernel's log shows "Starting data EP 0x1 (running 0)" followed by "No URB submission due to
implicit fb sync": the playback waits for the capture's first packets, as it does without the flag (`endpoint.c`,
line 1598 [U20]). Five more such starts came at 22:07:44, within the second in which the E2x2 was detected.

If the slips come back at the share of the run of 500 s, 60 of 64 openings, the 8 openings hold on average
$8 \times 60 / 64 = 7.5$ that slip, and the flag is what removed them. If they stay away, the fresh detection or another
change of the evening explains Section 8.11's run, and the flag does not. The results are in
`research_records/e2x2_link/slip_test/linux_control/`, with the output of
`scripts_archive/e2x2_rate/slip_control_compare.py`.

The slips came back. All 8 openings slipped, with 11 events from 16.06 s on, where the flag's run, on the same evening
after the same detection, had none: 0 of 8 against 8 of 8 has the chance $p = 7.8 \times 10^{-5}$ (Fisher's exact
test, one-sided), and from 20 s on the two runs recorded the same 3844 opening-seconds, with 0 events against 10, which
equal rates would give with the chance $0.5^{10} = 0.001$. The flag, not the fresh detection, removed these slips. They
are of the kind seen before: 8 of the 11 are steps of about two packets, the others of three, four and five
packets, the last read by the test as minus three packets ($-71 \equiv 121$ frames modulo 192) and 121 frames long by
its run of zeros (Section 11.1), each with a run of zeros on the inputs; they lie on the lattice of Section 7.2, and from 100 s on they come at
the rate of Section 7.7 (Section 7.8). Figure 9 shows the control beside the other runs.

Neither evening run slipped within the first 10 s, however, where 31 of the night's 64 openings had. The slips of the
first seconds had already thinned in the afternoon's run (Table 12), so their absence in the flag's run is not the
flag's doing (Section 8.11). The control's first slips came instead between 16 and 118 s, 6 of its events from 20 to
100 s where the rate of Section 7.7 gives 1.88 (Section 7.8).

### 8.13 Starting the capture first from the engine did not stop the slips, and the change was reverted

The playback-first flag of Section 8.11 removes the later slips, as the control of Section 8.12 confirms, but it is a
kernel option to set on every computer. The pages' path starts the capture before it opens the playback (Section 7.5),
and its two-hour record did not slip, though at the openings' rate it had a chance of 0.49 of none (Table 13). At the
user's request the engine was therefore made to start in that order itself, by default and on every platform, opening
the output once the capture's data flowed, as the user chose (commit 8fb416a7). The slip test showed that this does not
stop the slips (Table 18), and at the user's request the change was reverted (commit 31a03d97): the engine again opens
and configures both streams and then starts them together, as Section 7.5 describes.

What the change did, in `engine/apps/engine_main.cpp` and the slip test:

- With both streams, the engine opened and configured the capture, started it, waited until the capture thread had
  written its first frames (the capture's frame counter, at most 1 s, `kCaptureFlowTimeoutS`, the user's choice), and
  only then opened, configured and started the output (`input_wait_flowing`), printing how long it waited. Before the
  change, and again since the revert, the engine opens and configures both streams, which sets up both of the E2x2's
  USB interfaces, and then starts the capture's thread and the output's right after it (Section 7.5).
- A page's rate change (`reopen_pair`), which already reopened the capture before the output, waited the same way
  between the two.
- `--start-together` gave the old start and `--start-sequenced` named the default. The slip test passed
  `--start-together` with its own option of that name and recorded the start in every opening, `engine_start` being
  `sequenced` or `together`. The revert removed both options, the slip test's option and its field, and the paragraph
  of `engine/README.md` that described them.

This was not the kernel's flag. Under implicit feedback Linux still holds the playback's first transfers until the
capture's packets come back ("No URB submission due to implicit fb sync", `endpoint.c`, line 1598 [U20]); the sequenced
start only made sure that the capture already streamed when the playback's interface was set up and its stream
started, as on the pages.

The engine and the gateway built without a warning on Windows (preset msvc-release) and on the Linux computer (preset
linux-release), and both started. On the Linux computer three sequenced starts on the E2x2 at 192 kHz in exclusive mode
each printed "the capture delivered its first frames after 3 ms; the output opens now" between the input's line and the
output's, and a start with `--start-together` printed both streams' lines and then "both streams opened; they start
together". Each ran for 5 s and stopped cleanly, leaving no engine and no shared memory behind.

The user ran the slip test with the sequenced start and the kernel's flag cleared, 8 openings of 500 s at 192 kHz as in
the control, from 00:38 to 01:48, starting 79 minutes after the control ended. The user decided to revert the change
after the first two openings; the run went on to its end, and Table 18 gives all 8 beside the evening's two runs, as
`scripts_archive/e2x2_rate/slip_sequenced_compare.py` reads them (outputs and data in
`research_records/e2x2_link/slip_test/linux_sequenced/`). Figure 9 shows them beside the other runs, and Section 7.9
adds them to the decay and the lattice.

*Table 18. The slip test on the E2x2 at 192 kHz under Linux, openings of 500 s on the evening of 14 December and in the
night that followed, with the kernel's playback-first flag set or cleared and the engine starting both streams together
or the capture first. Events are merged across inputs; those from 20 s on are counted with the opening-seconds they
came in. The times are those at which the first and the last opening started.*

| Run | Kernel's flag | Engine's start | Openings that slipped | Events | Events from 20 s on, in opening-seconds | First event before 2 s | First event before 10 s |
|---|---|---|---|---|---|---|---|
| The flag's (Section 8.11), 20:17 to 21:18 | Set | Together | 0 of 8 | 0 | 0 in 3844 | 0 | 0 |
| The control (Section 8.12), 22:08 to 23:11 | Cleared | Together | 8 of 8 | 11 | 10 in 3844 | 0 | 0 |
| The sequenced start, 00:38 to 01:40 | Cleared | Capture first | 8 of 8 | 15 | 9 in 3845 | 2 | 5 |

**The sequenced start slipped as the control did.** All 8 openings slipped, with 15 events: 13 steps of about two
packets (46 to 51 frames), one of three and one of four, each with a run of zeros as long as the step on all three
inputs, and none with an event of the engine's own, as in the control. Against the flag's run, 8 of 8 openings against
0 of 8 would come from equal shares with the chance (Fisher's exact test, one-sided as for the control in Section 8.12)

$$
p = \frac{\binom{8}{8}\binom{8}{0}}{\binom{16}{8}} = \frac{1}{12\,870} = 7.8 \times 10^{-5} ,
$$

and from 20 s on the two runs recorded the same opening-seconds, 3845 and 3844, with 9 events against none, which equal
rates would give with the chance $0.5^9 = 0.0020$. Against the control the sequenced start does not differ, 8 of 8
openings against 8 of 8 ($p = 1$). At the decaying rate of Eq. (13) as Table 13's last row fits it,
$\lambda_0 = 3.773 \times 10^{-3}$ per s and $\tau = 366.4$ s, Eq. (14) gives for one opening from $t_a = 20$ s to its
end at $t_b = 500.6$ s

$$
\mu = 3.773 \times 10^{-3} \times 366.4 \times \left( e^{-20/366.4} - e^{-500.6/366.4} \right)
    = 1.3824 \times (0.9469 - 0.2551) = 0.956 ,
$$

and $8 \times 0.956 = 7.65$ for the eight. Nine events or more come with the Poisson chance 0.36; from 20 to 100 s the
run had 1 event against 2.05, and from 100 s on 8 against 5.60. The sequenced start slipped at the rate of the openings
without the flag.

**Its first seconds slipped as in the night before.** Five of the 8 openings slipped within 10 s, at 0.96, 1.85, 2.85,
3.93 and 7.91 s, two of them within 2 s, where none of the evening's 16 openings had, with the flag or without it. That
the 5 openings of the 24 whose first event came so early all lie among the sequenced start's 8 has the chance

$$
p = \frac{\binom{8}{5}\binom{16}{0}}{\binom{24}{5}} = \frac{56}{42\,504} = 0.0013 ,
$$

the two-sided value too, since every other table with these margins is more likely; within 2 s, 2 of 8 against none of
16 give $p = 0.10$. Against the night of 13 to 14 December, when 31 of 64 openings slipped within 10 s and 19 within
2 s (Table 16), the sequenced start does not differ ($p = 0.71$ and $p = 1$). The run came at night like that one, and
no run with both streams started together was made in the same night, so these openings cannot tell whether the
capture-first start or the hour brought the slips of the first seconds back (Section 7.9).

The later events lie on the lattice of Section 7.2: placed on Eq. (9), fitted a day earlier, 6 of the 10 after 10 s
lie within its rms residual of 0.75 s and 9 within its largest residual of 2.19 s, which times at random would do with
the chances $6 \times 10^{-4}$ and $1 \times 10^{-3}$ (Table 10, Section 7.9).

**What the kernel's lines show.** In each of the 8 openings the capture's endpoint 0x81 was opened, its interface 2:1
set, its 12 transfers submitted and its PCM started ("2:1 Start Capture PCM") before the playback's endpoint 0x1 was
opened and its interface 1:1 set, so the start went as designed. The playback's start then submitted no transfer ("No
URB submission due to implicit fb sync"), as in the control, where with the flag "12 URBs submitted for EP 0x1" follows
(Section 8.11). Starting the capture first therefore changed when the playback's interface was set, but not that the
playback's first transfers wait for the capture's packets, which is what the flag changes. Of the three runs, the two
whose playback waited slipped in every opening, whichever stream started first, and the one whose playback transfers
were submitted at once did not slip at all: the runs point to the flag's immediate submission, not to the order in
which the two streams start, as what stops the later slips.

### 8.14 The playback-first flag was made for streams that would not start, and changes how the playback begins and how far ahead it stays queued

The flag removed the later slips (Sections 8.11 and 8.12) and the engine's capture-first start did not (Section
8.13). This section reads the kernel's history and code to see what the flag was made for and everything it changes,
and XMOS's reference firmware for what in the device could depend on that. The kernel's changes and code are listed as
[U25], the firmware's files as [U26].

**What the flag was made for.** Four changes of the kernel built it, and none credits it with ending slips or stutter:

- T. Iwai's change ebe8dc5afb39 of 14 April 2021 added it, as `playback_first`, for BOSS interfaces. Their capture
  stream would not start until the playback ran, while the implicit-feedback playback waited for the capture's first
  transfers, so neither started; M. Oliphant had found that these interfaces work when the playback starts without that
  wait and takes its sizes from the capture afterwards.
- Change fd9db1058c6c of 19 April 2021 set it for Pioneer DJ interfaces, where a test playback stalled the same way.
- Change 019c7f912ca9 of 29 July 2021 moved it into `quirk_flags`, the set of flags that the module option of the same
  name (Section 8.7) can write.
- Change ae8b1631 of 24 June 2022 set it, with `QUIRK_FLAG_GENERIC_IMPLICIT_FB`, for Behringer's UMC204HD and UMC404HD
  (the UMC202HD has the same entry in v7.0). Its message credits the implicit feedback with ending their stutter and the
  playback-first flag with letting a playback start without a capture. Section 8.2 had read it as crediting the flag;
  the E2x2 already runs with implicit feedback, so for it only the flag's half is new (Section 8.8).

**What it changes in the kernel.** The flag is read in one place, `snd_usb_endpoint_start` (`sound/usb/endpoint.c`,
lines 1596 to 1600 [U25]): whether the playback's transfers are submitted when its endpoint starts. Everything else
follows from that branch (Figure 10):

- The start. The playback's endpoints start when the playback is prepared, its data endpoint first and then the capture
  endpoint as the source of its sizes (`pcm.c`, lines 711 to 714, 291 and 300). With the flag, all 12 transfers of 8
  packets are filled and submitted then, just before the capture's, and the host controller starts both streams on the
  same 1 ms frame, or the capture one later, since it starts a transfer on an empty ring at the next frame at least its
  scheduling threshold plus 10 microframes ahead (Section 8.3 [U18]). Without the flag the transfers wait in a list;
  the first is queued when the first capture transfer completes, after 8 microframes, and starts on the frame that rule
  gives, 3 ms after the capture's first packet for a threshold of up to six microframes and 4 ms for a larger one.
- The sizes. With the flag, the first 96 packets carry the nominal 24 frames, from the nominal rate
  (`synced_next_packet_size`); afterwards each playback transfer that completes is refilled with the sizes of the
  oldest capture transfer waiting, about 12 transfers back. Without it, the sizes are copied from the first packet on,
  3 or 4 transfers back. A capture packet of no frames, or with an error status, leaves a zero in the copy, and a zero
  makes the playback packet fall back to the nominal size (lines 222 to 233), not to no frames as Section 8.2 had it.
- The queue. With the flag, about 12 transfers, 12 ms, stay queued ahead of the bus, since each one that completes is
  replaced; without it, two to four, 2 to 4 ms.

![Figure 10](figures/framework_e2x2_playback_first_start.png)

*Figure 10. The first 5.5 ms of the E2x2's two streams at 192 kHz under Linux with the playback-first flag cleared
and set, drawn from the kernel's and the host controller's rules (Section 8.14), not recorded: each box is one packet,
one microframe of 125 µs, and the shading changes every transfer of 8 packets. With the flag cleared, the first
playback transfer is queued when the first capture transfer completes (arrow) and starts 3 ms after the capture's first
packet for a controller threshold of up to six microframes, 4 ms for a larger one; with the flag set, 12 transfers of
24-frame packets start with the capture. Script: `scripts_archive/e2x2_rate/fig_playback_first_start.py`.*

The E2x2 receives the same requests in the same order in both cases: the rate, the capture's interface 2:1, the
playback's interface 1:1 and then the starts, as the kernel's lines of the flag's run and of the control show line for
line; the only difference is "12 URBs submitted for EP 0x1" against "No URB submission due to implicit fb sync". The
capture-first start of Section 8.13 moved the capture's start earlier, but the playback's first packet still came 2
or 3 ms after a capture transfer had completed, and those openings slipped as before.

**What the E2x2 can feel of it.** The queue matters only to a host that falls behind. Where the controller schedules
by frame number, a late host would leave at least ten packets out, while every sample the host sent reached the
converters (Section 8.3); where it does not, a host that falls a few microframes behind gives the slips' signature,
and the queue's depth then matters for the whole stream (Section 11.2). The lag of the copies moves the playback
FIFO's level by about one frame (Section 8.5). What remains is the start, when the first playback packets reach the
device relative to its capture stream and their sizes, and possibly the queue.

**What XMOS's reference firmware suggests.** lib_xua's playback FIFO does not depend on the capture stream once it
runs, but three things in it point at the start [U26]:

- The start sets the margin for the whole stream. The FIFO plays silence until it holds one packet of the largest size,
  `OUT_BUFFER_PREFILL` (`decouple.xc` v3.5.1, line 253), then reads a frame at each sample and moves on at each
  packet's end, declaring an underflow if no packet has arrived (line 639). The copied sizes keep its level, and an
  underflow returns it to the prefill (Sections 8.4 and 8.5). A start that leaves more margin therefore protects a
  whole opening, as the flag's start did, and an early slip does not protect what follows, as Section 7.6 found,
  while a later slip does, about tenfold (Section 11.4).
- The prefill counts bytes. The largest packet is 604 bytes with its length word, 25 frames of 6 channels of 4 bytes
  and 4 (lines 28 and 39); two packets of 24 frames, 580 bytes each, pass it, and so does one of 25. XMOS's own test of
  this FIFO feeds packets of the nominal size plus or minus one frame (lib_xua v5.5.0, `test_decouple_out_underflow`,
  line 104). After a prefill with two packets the converters have about one packet of margin, after one of 25 frames
  almost none. With the flag, Linux's first 96 packets have exactly 24 frames. Without it, they copy the device's
  first capture packets, which lib_xua sends as zeros of the nominal 24 frames (`SetupZerosSendBuffer`, lines 654 to
  683, with `GetADCCounts` giving 23, 24 and 25 at 192 kHz) and then at a rate it has measured over 16 ms before the
  host may stream (`ep_buffer.xc`, lines 427 to 442). In the reference firmware the two starts are therefore alike.
- The start is where lib_xua kept changing. Its change log fixes an output sample counter reset at stream start that
  "caused playback issues on some Linux based hosts" (0.1.2), an intermittent underflow at the highest rate on input
  stream start (3.3.0) and a zero-length capture packet sent on leaving underflow (4.0.0; in v3.5.1
  `SetupZerosSendBuffer` sets the first packet's size to 0, lines 662 and 663); it changed the capture buffer and the
  condition for leaving underflow (4.1.0), and v5.5.0 has buffers of five packets instead of four with the same
  prefill (`xua_buffer.h`, lines 147 and 158). The E2x2 runs at the reference's highest rate, 192 kHz, and its
  firmware predates 3.2.0 or departs from the reference there (Section 8.11), so it may lack all of these. A
  zero-length capture packet would not upset Linux's playback, which replaces a zero by the nominal size.

**What follows.** Whatever the flag does acts from the start: its openings never had an underflow, so the state they
began in lasted 500 s, and 1200 s in each of the 14 openings of Section 8.16. Without the flag an opening slips again
after an early refill as often as before it, so neither the start nor an early refill leaves enough margin at the
lattice's worst phase, while after its first later slip an opening slips about ten times less often (Section 11.4).
In lib_xua v3.5.1 the flag's start would fill the FIFO with two packets of 24 frames, as a refill does, and could not
differ from it. Either the E2x2's firmware starts its playback differently from the reference, in a way that favours
playback packets arriving with the capture's over packets that follow them by 2 or 3 ms, or what protects the flag's
openings is the deeper queue that the flag keeps for the whole stream (Section 11.6). Both are inferences; the
firmware is not public. A USB recording of the first
50 ms of openings with and without the flag (usbmon, Section 8.6) would show what the device receives at the start in
each case.

**Where the fault lies.** Not in the USB signal. A packet damaged on the cable is dropped where it arrives, so its 24
frames would be missing, while the slips keep every sample and add two packets of silence (Section 8.3). The driver
logs capture packets that arrive with an error status ("frame %d active", `pcm.c`, lines 1335 to 1338 [U25]), and with
its debug messages on, the 24 openings of the flag's run, the control and the sequenced start, about 96 million capture
packets, logged none. The slips fall on a lattice set by the device's clock against the bus and counted from the
stream's start (Section 7.2), where damage on a cable would come at random times; and the flag's run and the control,
on the same evening with the same cable, ports and device, differed only in how the playback started and slipped in 0
and 8 of their 8 openings. Not in the silicon either: the same chip plays 500 s without a slip when the playback
starts first, and rarely slips under Windows (Section 6). Between the host's scheduling and the firmware the records
do not decide. The device inserts the silence, but with every sample kept the host's packets must have reached it
later after each slip, unless its FIFO is far larger than the reference's (Section 11.3); on a host controller that
does not schedule by frame number, a playback queued only about one transfer ahead can fall a few microframes behind
when a capture completion comes late (Sections 11.2 and 11.5); and the firmware's small margin, about one packet at
192 kHz (Section 10.1), is what lets such a delay through. lib_xua's history shows weaknesses at the start of a
stream fixed after the version the E2x2's firmware is likely built on. Linux works as designed: copying the capture's
sizes, and waiting for the capture's first packets to have sizes to copy, is a legitimate reading of implicit feedback
that most devices run with. Linux is, however, where a remedy is at hand, as it was for the Behringer interfaces
(Section 8.8): the flag set now, and an entry for 152a:8752 in the kernel's quirk table for good. Whether a newer
firmware from Topping would remove the cause depends on which side the cause lies, which the observations of Section
11.6 would settle.

### 8.15 A USB recording of a stream's start would show what the E2x2 receives with and without the flag

Section 8.14 leaves one question to a measurement: what reaches the E2x2 in the first milliseconds of an opening with
the playback-first flag set and with it cleared. Figure 10 draws it from the kernel's rules; a recording of the bus
with usbmon, the kernel's USB monitor [U11], shows it as it happened. For each transfer of the capture endpoint 0x81
and of the playback endpoint 0x01 it keeps the microframe the transfer started in, its packets' sizes and statuses and
the first bytes of its data. That decides four things:

- the offset between the two streams' first packets, by Figure 10 24 or 32 microframes without the flag and 0 or 8
  with it;
- the sizes of the first packets each way, 24 frames expected in both; a playback packet of 25 frames at the start
  would pass the device's prefill alone and leave the converters almost no margin (Section 8.14);
- whether the capture's first packets carry the zeros that lib_xua sends while its capture FIFO fills (Section 8.14);
- how many playback transfers stay outstanding, two to four without the flag and about 12 with it, and whether any
  packet comes back with a non-zero status at the start.

The recording is made on the Linux computer once the E2x2 is free: three short openings with the flag as it is set
now, three with it cleared, and the flag set again afterwards. usbmon and tcpdump, which writes the recording, need
the administrator's rights, and the slip test runs as the user; `sudo -v` asks for the password once, so that the
recording started in the background does not stop to ask for it. Bus 3 is the E2x2's (USB device 3-1).

```
sudo modprobe usbmon
command -v tcpdump > /dev/null || sudo apt install -y tcpdump
cd ~/scm-linux && mkdir -p ~/usbmon && sudo -v && for i in 1 2 3; do
  sudo tcpdump -i usbmon3 -s 256 -U -w ~/usbmon/flag_$i.pcap & P=$!; sleep 2
  python3 ./frontend/checks/loopback_slip_test.py --openings 1 --seconds 5 --label usbmon_flag --results ~/usbmon/slip_flag.jsonl
  sleep 1; sudo kill -INT $P; wait $P
done
```

The flag is then cleared and the E2x2 detected afresh (Section 8.7), and the same loop records `noflag_1.pcap` to
`noflag_3.pcap` with the label `usbmon_noflag` and the results file `slip_noflag.jsonl`:

```
printf ';' | sudo tee /sys/module/snd_usb_audio/parameters/quirk_flags; echo
echo 0 | sudo tee /sys/bus/usb/devices/3-1/authorized; sleep 2; echo 1 | sudo tee /sys/bus/usb/devices/3-1/authorized; sleep 5
```

Afterwards the flag is set again as Section 8.7 sets it. The option `-s 256` keeps 256 bytes of each event: the
64-byte usbmon header, the 8 descriptors of a transfer (128 bytes) and the first 64 bytes of its data, about 1 MB per
second of recording. `scripts_archive/e2x2_rate/usbmon_start_read.py` reads the files and prints, for each, the first
transfers of both endpoints, the offset between the streams' first packets, the playback transfers outstanding, the
packet sizes over the first 50 ms and over the whole recording, and every packet with a non-zero status; its option
`--self-check` decodes a synthetic recording of known contents, and all 5 of its checks pass. The recordings and the
reader's output go to `research_records/e2x2_link/usbmon_start/`.

### 8.16 A long run with the flag: no playback slip in 4.7 hours, and one capture packet of zeros

The user ran the slip test with the playback-first flag set (Section 8.7) for 14 openings of 1200 s at 192 kHz, from
03:10 to 08:12 on 15 December, to see whether the flag holds over hours. Every opening's kernel lines show the flag at
work ("12 URBs submitted for EP 0x1"). The run had no slip of the kind seen so far and one event of a new kind.
`scripts_archive/e2x2_rate/slip_event_paths.py` sorts every event of every run by the path its zeros came from
(Table 19; output and data in `research_records/e2x2_link/slip_test/linux_playback_first_1200s/`).

**Which path an event comes from.** Inputs 1 and 2 are analog, cabled from output 1, and input 3 is the device's
digital loopback of output 3 (`framework_plan.md`, Section 65). Silence that the playback inserts reaches the analog inputs through the
converters, their filters and the cable, with the inputs' noise on top, so it shows as exact zeros on the digital input
alone. Zeros inserted after the converters, in the capture's path, show as exact zeros on every input at once. All 175
events of the Linux runs without the flag, and the 5 of the Windows runs, had exact zeros on the digital input at most:
they came from the playback.

*Table 19. Every run of the slip test on the E2x2 at 192 kHz, with its events sorted by the path their zeros came
from, steps on different inputs that agree modulo the tone's period counted as one event (Section 11.1); an early
opening is one whose first event came within 10 s.*

| Run | Flag | Openings, length | Recorded (s) | Openings with a playback slip | Playback slips | Early openings | Capture-path events |
|---|---|---|---|---|---|---|---|
| Linux, 13 Dec, power on and off (Section 5.4) | Cleared | 23, 100 s | 2300 | 20 | 26 | 14 | 0 |
| Linux, night of 13 to 14 Dec (Section 7.1) | Cleared | 64, 500 s | 32 000 | 60 | 94 | 31 | 0 |
| Linux, 14 Dec, afternoon (Section 7.7) | Cleared | 20, 1200 s | 24 000 | 20 | 29 | 6 | 0 |
| Linux, 14 Dec, evening (Section 8.11) | Set | 8, 500 s | 4000 | 0 | 0 | 0 | 0 |
| Linux, 14 Dec, evening, the control (Section 8.12) | Cleared | 8, 500 s | 4000 | 8 | 11 | 0 | 0 |
| Linux, night of 14 to 15 Dec, capture first (Section 8.13) | Cleared | 8, 500 s | 4000 | 8 | 15 | 5 | 0 |
| Linux, 15 Dec, 03:10 to 08:12 | Set | 14, 1200 s | 16 800 | 0 | 0 | 0 | 1 |
| Windows, 13 Dec (Section 6) | None | 47, up to 100 s | 4655 | 5 | 5 | 1 | 0 |

**The flag removes the playback slips, early and late.** None of the 14 openings had a playback slip, where all 20
openings of 1200 s without the flag had. Of the 34 openings of the two runs, the 20 that slipped all fall among those
without the flag with the chance (Fisher's exact test, one-sided)

$$
p = \frac{\binom{20}{20}\binom{14}{0}}{\binom{34}{20}} = \frac{1}{1\,391\,975\,640} = 7.2 \times 10^{-10} .
$$

At the decaying rate of Eq. (13) as Table 13's last row fits it, $\lambda_0 = 3.772 \times 10^{-3}$ per s and
$\tau = 374.1$ s, Eq. (14) gives for one opening from $t_a = 20$ s to its end at $t_b = 1200.6$ s

$$
\mu = 3.772 \times 10^{-3} \times 374.1 \times \left( e^{-20/374.1} - e^{-1200.6/374.1} \right)
    = 1.4111 \times (0.9479 - 0.0404) = 1.281 ,
$$

and $14 \times 1.281 = 17.9$ for the fourteen, of which none came, a chance of $e^{-17.9} = 1.6 \times 10^{-8}$. No
opening slipped within 10 s either. A night earlier without the flag, 18 of the 35 openings started between 03:00 and
07:59 had (Section 7.1; `slip_event_paths.py --hours 3 7`), and 0 of 14 against 18 of 35 comes with
$p = 3.9 \times 10^{-4}$ (Fisher's exact test, one-sided). The flag therefore removes the slips of the first seconds as
well; the evening's runs of Sections 8.11 and 8.12 could not show it, since the control had none either.

**One capture packet of zeros.** In opening 10, 1058.214 s after the streams started, at about 06:43, all three inputs
stepped back by 24 frames, one packet, with a run of exactly 24 zero frames on each of them at the same moment. The
exact zeros on the analog inputs place it after the converters: the device sent one packet of zeros where two packets
of captured frames belonged, since 24 zeros in place of 48 frames give the step of $24 - 48 = -24$ frames. The host did
not make it: Linux inserts no zeros of its own and takes a capture packet's received bytes even when its status
reports an error (`pcm.c`, lines 1335 to 1345 [U25]), the driver logged no such packet in that opening with its debug
messages on, and the engine's counters show no gap and no lost frame. The event lies 3.63 s from the nearest point of
the lattice of Eq. (9), beyond its largest residual of 2.19 s. lib_xua's capture FIFO sends packets of zeros while it
refills after an underflow and drops its oldest packets when it overflows (`decouple.xc` v3.5.1, lines 1044 to 1057
and 572 to 610 [U26]); the two in turn would leave this mark, which is an inference. It is the only event of its kind
in every run recorded: one in 20 800 s of openings with the flag against none in 66 300 s of Linux openings without
it, where a common rate would put the single event among the flag's with the chance
$20\,800 / (20\,800 + 66\,300) = 0.24$, so it is not tied to the flag.

**A running check for exact zeros would have reported it.** Section 4.5 found that runs of exact zeros do not
reveal the playback slips through the converters, and the check built for them, which reported a run of more than 10
exact zeros on an input after a non-zero sample as the engine's event 25 (commit 20de1672), was taken out again
(be98866f). This event is the opposite case: its zeros came after the converters, 24 of them on each input right after
the tone, so that check would have reported it on all three inputs, the analog ones included, once each run passed 10
frames and again with its length. The engine as it is did not count it: its count of silent packets takes only the
blocks that Windows' audio interface marks as silent (`engine/src/wasapi_stream.cpp`, line 381), so it never counts
on Linux, and it stayed at 0. The playback slips remain beyond such a check unless a digital loop carries a signal;
the capture-path kind, the only one left with the flag, is within its reach. At the user's request the check
is back as it was (Section 9).

With the flag, then, the E2x2 played 5.8 hours of openings without a playback slip, early or late; what remains is a
rarer fault in its capture path, once in that time. Whether it recurs at a steady rate takes longer runs.

## 9. Runs of exact zeros on a live input are flagged as a suspicion

Section 4 found two ways in which an interface changes the samples where the program cannot see it: a bad connection
that lost packets, and an interface (the E2x2) that inserted silence into its own playback. Where inserted silence
comes back on a path that is digital from end to end (a digital loop, a digital input, or an interface that inserts
silence into its capture), it arrives as exact zeros. A live analog input of 24 bits almost never gives exact zeros,
since its noise fills every sample (Section 9.4), so a run of them in a channel that carried signal is a cheap, general
sign of such a fault on any interface, with no pilot signal and no particular routing. The engine looks for these runs
on every input channel and reports them; it flags them only, and leaves the samples and the measurement as they are.

The check was first built on 13 December and taken out the same evening (commit be98866f), when it proved blind to the
E2x2's playback slips through the converters (Section 4.5): their silence comes back on the analog inputs with the
converters' noise. It is back as it was, with runs of more than 10 frames and every part it had (the user's choices),
since the long run with the playback-first flag found a fault of the other kind, one capture packet of zeros that put
exact zeros on every input at once (Section 8.16). The slip test of Section 5 counts slips over openings made for
that purpose; this check watches every measurement.

### 9.1 The rule is more than 10 exact zeros after a non-zero sample

A channel's samples are counted from its first non-zero sample on; a run of exact zeros (a sample equal to 0.0) that
grows longer than 10 frames is reported (Figure 11). The rule has no level threshold: whether the channel carries
"real signal" is decided by its having given a non-zero sample before the run. Zeros that the engine writes itself
(the zeros of a gap it fills, a packet the driver marks as silent) and a new session send every channel back to
waiting for signal, since those are reported as gaps and silent packets already. The minimum length was the user's
choice among the cases of Table 20; its last column is the case in which the rule can fire without a fault, an idle
input whose noise is small against the converter's step, as on a 16-bit converter, worked out in Section 9.4.

*Table 20. The shortest run of exact zeros reported, its cases and their consequences; more than 10 was chosen. A USB
packet holds 5 or 6 frames at 44.1 kHz, 6 at 48 kHz, 11 or 12 at 88.2 kHz, 12 at 96 kHz and 24 at 192 kHz (Eq. 2).
The last column is Eq. (19) with $L$ the shortest run reported, for analog noise of one and of two steps
ahead of the rounding (Section 9.4).*

| Shortest run reported | What it catches | What it lets pass | Chance runs on an idle 16-bit input at 48 kHz, analog noise of 1 and of 2 steps |
|---|---|---|---|
| 2 frames | Every insertion longer than one sample | Single zeros | 4300 and 1500 a second |
| 4 frames | One packet at every rate | Insertions shorter than one packet | 640 and 59 a second |
| 8 frames | One packet at 88.2 kHz and above, two at every rate | One packet at 44.1 and 48 kHz | 14 a second and 320 an hour |
| More than 10 (chosen) | One packet at 88.2 kHz and above, two at every rate (11 or 12 frames at 44.1 and 48 kHz) | One packet at 44.1 and 48 kHz | 0.77 a second and 2.5 an hour |

A channel that only ever carries digital silence, such as a digital loop whose output plays nothing or a digital input
with nothing connected, never gives a non-zero sample and so is never counted. A channel that stops carrying signal (a
generator switched off on a digital loop, or an input that its interface mutes digitally) is reported once when its
silence passes 10 frames; the rule takes that as part of the suspicion.

![Figure 11](figures/framework_zero_runs.png)

*Figure 11. The states of the check on one input channel: waiting for a non-zero sample, armed, a run of exact zeros
counted, reported when it passes 10 frames (an event with arg1 0) and again with its length when it ends; a non-zero
sample before the 11th zero ends a run unreported, and the zeros the ingest writes itself, or a new session, send the
channel back to waiting. Drawing: `scripts_archive/e2x2_rate/fig_zero_runs.py`.*

### 9.2 The engine reports each run twice; the gateway counts them for the input

The capture thread checks the samples of every packet it writes, per channel and after the channel mapping, in
`engine/src/ingest.cpp` (`zero_runs_scan`), at the cost of one comparison per sample. A run gives the event 25,
`EV_ZERO_RUN` (`interfaces.md`, Section 33), twice: when it passes 10 frames, with `arg1` 0, and when it ends, with its
length in `arg1`; both carry the run's first frame in `index` and the channel in `arg0`. The gateway counts the first
of the two for the input stream now open and keeps the channel and length of the last run that ended; it sends them as
the input's `counters.zero_runs` and `zero_run_last`, starts again with another input stream, and clears them with the
input's counters. The main page's Input panel shows "Clipped samples N · Zero runs N" on one line, the count in the
caution colour above zero, the last run's input, length, duration and length in USB packets of 125 µs in the count's
tooltip, and the reason behind an information icon; the existing × clears both counts. The count stays off the
header's acquisition summary, where the gaps and underruns are (the user's choice: the Input panel alone). Every
page's status line says "running, runs of exact zeros in the input" in the caution colour while the count is above zero
and the input has no break, with the count and the last run in its tooltip: worded as a suspicion and not as a break
(the user's choice), and said after the breaks and after an input that gives only zeros. The header's Clear, which
resets both streams' counters, shows with this status as it does with the breaks, and clears the count as well.

### 9.3 Checks, a live test on the E2x2, and the rule's limits

`engine/diagnostics/core_checks` feeds the ingest a sine on one channel and silence on the other, with runs of exact
zeros put in, and checks that a run of 48 frames across two packets and one of 11 frames are reported twice each, with
their first frame, channel and length, and that a run of exactly 10 frames, the silent channel, and zeros next to a
silent packet are not. `gateway/checks/gen_check` (part 7) checks the gateway's count: the events of the input slot
alone, a new count with another generation, the state's `counters.zero_runs` and `zero_run_last`, and the counters'
reset, and `gateway/checks/main_check` the status's detail; `frontend/checks/page_logic_check.js` checks the Input
panel's line, its colour, its tooltip and its ×, and `frontend/checks/header_check.js` that the header's Clear shows
with the status, leaves the summary's colour alone and resets both streams' counters.

The engine was then opened five times on the E2x2 at 192 kHz on the Linux machine with `e2x2_chop_probe.py`
(Section 4.1): a 1 kHz tone at $-10$ dBFS on output 1, cabled back to inputs 1 and 2, and on output 3, which the device
loops back digitally to input 3, recorded for 33 s from about 1.85 s after the streams opened and analysed with
`e2x2_chop_analyse.py` (Table 21). The E2x2 slipped in openings 1 and 5. The engine reported both slips on input 3, at
the frame where the probe found the run of exact zeros in its own copy of the samples and with the same length: 48
frames (two packets of 24) and 47 frames (packets of 23 and 24). The phase on all three inputs stepped lastingly by as
many frames, while the streams' other counters (gaps, discontinuities, position corrections, timestamp errors, silent,
repeated and refused packets, time mismatches) stayed at 0. The engine reported nothing else: nothing in the three
openings without a slip; nothing on inputs 1 and 2, where both slips came back through the converters as two cycles
with the amplitude down to 0.76 and 0.90 of its median and no exact zeros; and nothing on inputs 4 to 6, whose digital
loops carried silence from the start and so were never counted. The slips came 26.29 s and 3.67 s after the streams
opened; Section 4.5 found four of five at 23 to 27 s and one at 3.6 s, and the slip test's first trial one at
1.54 s (Section 5.1). The probe's report files of these openings were
removed from the measuring machine before they were copied; `research_records/e2x2_link/zero_runs/live_openings.txt`
keeps the console output of the five openings, the five analyses and the engine's events and counters as read from
the reports.

*Table 21. The five openings of the live test: the engine's events 25 (the input, the event's frame counted from the
stream's first, and `arg1`), what the probe found in its recording, which began at the stream frame given, and the
streams' other counters.*

| Opening | Engine's events 25 | Probe: exact zeros on input 3 | Probe: lasting phase step on inputs 1 to 3 | Other counters |
|---|---|---|---|---|
| 1 | Input 3, frame 5 048 175 (26.29 s): `arg1` 0, then 48 | 48 frames at 24.4096 s of the recording, which began at frame 361 532 | $-48.00$ frames on all three | 0 |
| 2 | None | None | None | 0 |
| 3 | None | None | None | 0 |
| 4 | None | None | None | 0 |
| 5 | Input 3, frame 703 999 (3.67 s): `arg1` 0, then 47 | 47 frames at 1.8207 s of the recording, which began at frame 354 429 | $-47.00$ frames on all three | 0 |

In opening 1, $361\,532 + 24.4096\ \mathrm{s} \times 192\,000\ \mathrm{s^{-1}} = 361\,532 + 4\,686\,643 = 5\,048\,175$,
and in opening 5, $354\,429 + 1.8207\ \mathrm{s} \times 192\,000\ \mathrm{s^{-1}} = 354\,429 + 349\,570 = 703\,999$: the
engine's first frame of each run is the probe's, to the probe's printed 0.1 ms.

Analog loops are a limit of the rule: the E2x2's inserted silence passed its converters and came back on inputs 1 and
2 as a 250 µs dropout with noise, not as exact zeros (Section 4.3, and Table 21 again), so a slip in a purely analog
loop is not seen by this check. A pilot on a digital loop channel would see every slip but works only on interfaces
that have one, and was left out (the user's choice); a lock-in phase step and a closing pilot of the stepped FRA remain
possible ways to see a slip in an analog loop during a measurement, and are not built; the slip test of Section 5
sees such slips in its own openings as lasting phase steps.

An idle input whose noise is small against the converter's step is the other limit: there the rule can raise a
suspicion without a fault. Section 9.4 works out how often, for 16-bit and 24-bit converters, and leaves the choice for
16 bits open until a 16-bit interface is at hand.

### 9.4 How often an idle input gives a run by chance, for 16-bit and 24-bit converters

The check is useful only while it stays silent without a fault, and whether it does depends on how the converter's
noise compares with its step. An input that carries a signal is safe: a tone passes through zero within one sample, and
a 1 kHz tone at $-10$ dBFS sampled at 48 kHz changes by $2\pi \times 1000 \times 0.316 / 48\,000 = 0.0414$ of full
scale per sample at its zero crossings, about 1360 steps of 16 bits. The risk is an idle input, whose noise arms the
check with its first non-zero sample and then alone decides how long its runs of zeros are. This subsection estimates
how often such a run comes on converters of 16 and 24 bits. No 16-bit interface is at hand, so the choice it leads to
stays open until one is (`framework_plan.md`, Table 17).

**The model.** Take white, zero-mean Gaussian noise of standard deviation $\sigma_a$ ahead of a converter of $B$ bits,
whose step $q$ is $2^{1-B}$ of full scale (`framework_plan.md`, Eq. 20's $q = 2V_\mathrm{FS}/2^{B}$ with $V_\mathrm{FS} = 1$): $2^{-15}$ for
16 bits and $2^{-23}$ for 24 bits. A rounding converter codes a sample as zero when the noise lies within half a step of
zero, which happens with the probability

$$
p_0 = \mathrm{erf}\left(\frac{q}{2\sqrt{2}\,\sigma_a}\right) \tag{18}
$$

and a run of $L$ or more zeros begins after a non-zero sample at the rate

$$
r = f_s\,(1 - p_0)\,p_0^{L} \tag{19}
$$

where $f_s$ is the sample rate; the check reports the runs with $L = 11$, more than 10 zeros. The rate is largest,
$f_s \times \tfrac{1}{12} \times \left(\tfrac{11}{12}\right)^{11} = 0.032 f_s$ or 1536 a second at 48 kHz, at
$p_0 = 11/12$; with still less noise the runs merge into long silences and their count falls again.

**From a measured noise level to steps.** A noise reading of the input gives its level $N$ in dB below a full-scale sine,
as `framework_plan.md`, Eq. (20)'s SNR, unweighted over the stream's whole band from 0 to $f_s/2$ and with the rounding's own noise in it.
A full-scale sine has the rms value $1/\sqrt{2}$, so the noise in steps is

$$
\frac{\sigma}{q} = \frac{2^{B}}{2\sqrt{2}}\,10^{-N/20} \tag{20}
$$

and the rounding adds the power $q^2/12$ of `framework_plan.md`, Eq. (20) to the analog noise, which leaves

$$
\frac{\sigma_a}{q} = \sqrt{\left(\frac{\sigma}{q}\right)^2 - \frac{1}{12}} . \tag{21}
$$

Rounding alone, $N = 98.09$ dB for 16 bits by `framework_plan.md`, Eq. (20), gives
$\sigma/q = 23\,170 \times 10^{-98.09/20} = 0.2887 = 1/\sqrt{12}$ and so $\sigma_a = 0$, as it should. Eq. (21)
holds while the analog noise is at least about half a step, so that the rounding error spreads evenly over a step;
Table 22 and Figure 12 stay within that range.

**16 bits.** At 48 kHz, a 16-bit converter whose noise lies $N = 90$ dB below a full-scale sine has by Eq. (20)
$\sigma/q = 23\,170 \times 10^{-4.5} = 0.733$, by Eq. (21) $\sigma_a/q = \sqrt{0.537 - 0.083} = 0.673$, by Eq. (18)
$p_0 = \mathrm{erf}(0.525) = 0.542$, and by Eq. (19) with $L = 11$

$$
r = 48\,000\ \mathrm{s^{-1}} \times 0.458 \times 0.542^{11} = 26\ \mathrm{s^{-1}},
$$

about $9.4 \times 10^{4}$ an hour. At 84 dB the analog noise is 1.43 steps and the rate 78 an hour, and only at about
73 dB, with 5.1 steps of analog noise, does it fall to one a year (Table 22). A 16-bit converter whose analog noise lies
between half a step and two steps, levels of 92 to 81 dB, would therefore give an idle input between about 2 and
800 000 reported runs an hour.

**24 bits.** The step is $2^{8} = 256$ times smaller, 48.2 dB, so the same rates come at levels 48.2 dB further below
full scale. The Scarlett 2i2 4th Gen's noise, measured in a loopback at 192 kHz as 110.4 dB below full scale from 20 Hz
to 20 kHz [S2] (`framework_plan.md`, Section 25, Table 46 and Eq. 48), gives by Eq. (20)
$\sigma/q = 5\,931\,642 \times 10^{-110.4/20} = 17.9$ steps, by Eq. (18) $p_0 = \mathrm{erf}(0.0197) = 0.0223$, and
by Eq. (19)

$$
r = 192\,000\ \mathrm{s^{-1}} \times 0.978 \times 0.0223^{11} = 1.3 \times 10^{-13}\ \mathrm{s^{-1}},
$$

about $4.5 \times 10^{-10}$ an hour. Its noise over the whole band up to 96 kHz is larger than over 20 Hz to 20 kHz,
which lowers the rate further. A 24-bit converter reaches one chance run a year only when its noise over the whole band
lies about 120 dB below a full-scale sine (5.7 steps of analog noise at 192 kHz, 121 dB and 5.1 steps at 48 kHz), and
at 130 dB it would give 22 an hour. The premise of the rule, that an interface does not give runs of exact zeros, thus
holds for 24-bit converters whose noise over the stream's band lies less than about 120 dB below a full-scale sine, and
fails for 16-bit converters unless their analog noise exceeds about 5 steps, 73 dB below a full-scale sine.

*Table 22. Chance runs of exact zeros on an idle input, from its noise level $N$ by Eqs. (20), (21), (18) and
(19): 16-bit converters at 48 kHz, and 24-bit converters at 192 kHz, which gives four times as many runs an hour as
48 kHz for the same noise in steps. The 110.4 dB row is the level measured from 20 Hz to 20 kHz; over the whole band
the noise is larger and the rate lower. The last column is one of the open cases below. Script:
`scripts_archive/e2x2_rate/fig_chance_runs.py`.*

| Converter and rate | Noise below a full-scale sine, $N$ | $\sigma/q$ (Eq. 20) | $\sigma_a/q$ (Eq. 21) | $p_0$ (Eq. 18) | Runs of more than 10 zeros an hour (Eq. 19) | Runs of 48 zeros or more an hour |
|---|---|---|---|---|---|---|
| 16-bit, 48 kHz | 81 dB | 2.07 | 2.04 | 0.193 | 1.9 | $7.4 \times 10^{-27}$ |
| 16-bit, 48 kHz | 84 dB | 1.46 | 1.43 | 0.273 | 78 | $1.0 \times 10^{-19}$ |
| 16-bit, 48 kHz | 87 dB | 1.03 | 0.994 | 0.385 | 2934 | $1.4 \times 10^{-12}$ |
| 16-bit, 48 kHz | 90 dB | 0.733 | 0.673 | 0.542 | $9.4 \times 10^{4}$ | $1.4 \times 10^{-5}$ |
| 16-bit, 48 kHz | 92 dB | 0.582 | 0.505 | 0.678 | $7.7 \times 10^{5}$ | 0.43 |
| 24-bit, 192 kHz | 110.4 dB (the Scarlett 2i2 4th Gen, measured [S2]) | 17.9 | 17.9 | 0.0223 | $4.5 \times 10^{-10}$ | $3.3 \times 10^{-71}$ |
| 24-bit, 192 kHz | 120 dB | 5.93 | 5.92 | 0.0673 | $8.2 \times 10^{-5}$ | $3.5 \times 10^{-48}$ |
| 24-bit, 192 kHz | 125 dB | 3.34 | 3.32 | 0.120 | $4.4 \times 10^{-2}$ | $3.3 \times 10^{-36}$ |
| 24-bit, 192 kHz | 130 dB | 1.88 | 1.85 | 0.213 | 22 | $2.9 \times 10^{-24}$ |

![Figure 12](figures/framework_chance_runs.png)

*Figure 12. Chance runs of exact zeros on an idle input against its analog noise in steps of the converter (Eqs. 18
and 19): the check's runs of more than 10 zeros at 48 and 192 kHz, and runs of 48 zeros or more at 48 kHz, one of the
open cases; the dotted line is one run a year. The markers place converters on the curves through Eqs. (20) and (21):
16-bit ones at 48 kHz (circle and square), 24-bit ones at 192 kHz (triangle, and the diamond for the Scarlett 2i2 4th
Gen's measured 110.4 dB [S2]). Script: `scripts_archive/e2x2_rate/fig_chance_runs.py`.*

**What the estimate leaves out.** Four things move the rates by factors that Table 22 does not show.

*Correlated noise.* Eq. (19) takes the samples as independent. For any zero-mean Gaussian noise, whatever the
correlation between its samples, the probability that eleven given samples all lie within half a step of zero is at
least the product of their single probabilities, $p_0^{11}$ (Šidák's inequality [A17, Corollary 1, Eq. (4), p. 628]).
The factor $p_0^{11}$ of Eq. (19) is thus the least that the probability of eleven zeros in a row can be for a given
$\sigma_a$, and noise whose neighbouring samples are alike, as when most of it lies at low frequencies, gives runs more
often.

*An offset.* Eq. (18) takes the noise as centred on zero. An offset $d$ moves the window of the zero code against the
noise:

$$
p_0 = \frac{1}{2}\left[\mathrm{erf}\left(\frac{q/2 - d}{\sqrt{2}\,\sigma_a}\right)
+ \mathrm{erf}\left(\frac{q/2 + d}{\sqrt{2}\,\sigma_a}\right)\right] \tag{22}
$$

At $\sigma_a = q$, an offset of two steps gives

$$
p_0 = \tfrac{1}{2}\left[\mathrm{erf}(-1.061) + \mathrm{erf}(1.768)\right] = \tfrac{1}{2}(-0.866 + 0.988) = 0.061
$$

instead of 0.383, and a rate $2.4 \times 10^{-9}$ times as large. An offset of a few steps would thus remove the chance
runs, but a converter that removes its offset with a high-pass filter keeps the noise centred, and Eq. (18) then holds
as written.

*The zero code's place.* Eq. (18) takes the zero code as centred on zero. A converter whose zero code spans 0 to $q$
gives $p_0 = \tfrac{1}{2}\,\mathrm{erf}\left(q/(\sqrt{2}\,\sigma_a)\right) = 0.341$ at $\sigma_a = q$ instead of 0.383,
and a rate 0.30 times as large; the estimates are good to such factors and no better.

*The sample format.* The step that counts is the converter's, not the format's. A 16-bit converter whose samples arrive
in a wider format, 24 or 32 bits or floating point (a shared-mode stream on Windows carries the mix format, normally
32-bit float, `framework_plan.md`, Section 4, Table 3), keeps its step of $2^{-15}$, and a gain applied on the way keeps zero at zero. A
choice keyed to the stream's format (`FMT_I16`) would therefore not reach every 16-bit converter; the step can instead
be read off the samples, for example as the smallest non-zero magnitude over a second of an idle input.

**Open until a 16-bit interface is at hand.** When one is, its idle noise over the whole band, unweighted, at the gain it
will be used with, turned into steps by Eqs. (20) and (21), places it in Table 22 and Figure 12; or, more directly,
its inputs left idle for an hour with the program running give the count of zero runs on the Input panel, which is the
measurement itself. The cases, none chosen (`framework_plan.md`, Table 17):

- leave the rule as it is, and take the warnings that an idle 16-bit input gives as known;
- ask for a longer run when the step is $2^{-15}$: runs of 48 zeros or more fall to one a year at 0.64 steps of analog
  noise, 90.4 dB at 48 kHz (Figure 12), but let insertions shorter than 48 frames pass, up to seven packets at 48 kHz;
- leave converters with a step of $2^{-15}$ out of the check, found by the stream's format or by the step read off the
  samples;
- a level condition, which the user left out for every converter (Section 9.1), taken up again for 16 bits.

### 9.5 Holding the lock-in and the feedback on a reported run is a small change, but no hold undoes the shift

A dropout in the capture path like the one of Section 8.16 disturbs a lock-in measurement in two ways. The zeros pass
through the demodulators' low-pass filters and disturb their outputs for about a settling time, and the frames lost
with them shift the input's frames for good. This subsection works out what holding the lock-in's data and the
feedback's output on a reported run would take, and what it would not fix. Nothing of it is built.

**The pieces are in place.**

- The lock-in bank restarts on a break. A piece of the capture stream that follows a break (`after_break`) starts
  every filter again and breaks every PLL's lock (`engine/src/live.cpp`, `lockin_piece`, from line 592;
  `lockin_restart`); its outputs count as settled again only after the chain's settling time (`lockin_settled`); and
  the lock-in stream, which the gateway records to disk, marks the break with a new session (`BLK_SESSION_START`), so
  that the record shows it.
- The overload flag shows how a suspicion can follow a demodulator's outputs. A clipped sample sets it, and it holds
  for 7 time constants of the sections, or $T + K(D-1)$ frames for a synchronous mean (`engine/src/lockin.cpp`, line
  204), in the status word that the gateway and the pages read (`live.cpp`, line 499, bit 4).
- The feedback controller holds its actuator while its fast measurement is not valid, and once valid outputs return it
  rebases, keeping the actuator and the integral (`engine/src/feedback.cpp`, lines 484 to 511).

**Where the run must be known.** The check finds a run in the capture thread as the ingest writes a packet's frames
(`zero_runs_scan`) and reports it to the gateway through the event ring. The feedback's fast lock-in is fed in the same
thread at the end of the same call (`fast_feed`, called last in `ingest_packet`), so the ingest can make the fast
measurement invalid before the frames with the run are demodulated, and the controller then holds by its existing
rule, with no other thread involved. The lock-in bank runs in the processing thread and reads the capture stream
through its block records, which the ingest writes before the frames; a flag in them would therefore come one read
late. A count of exact zeros in the bank's own feed (`lockin_feed`), one comparison per sample of each demodulated
channel as the overload flag makes, finds the run at the same sample, with the same rule and length (`kZeroRunFlag`).
The run is known at its 11th zero, so at most one output can come between its first zero and the 11th, and that
output's filter has seen at most 10 of the zeros.

**What the lock-in could do on a run.** These are the cases, none chosen (`framework_plan.md`, Table 17):

- start the affected demodulators' filters again at the run, as after a break, mark the lock-in stream with a new
  session, and let the settled flag wait the settling time: the data after the run come from fresh filters, and the
  record shows the cut;
- give the affected demodulators' outputs as NaN for the overload flag's hold after the run, as the bank gives the
  outputs of a demodulator whose means are not whole (`engine/src/lockin.h`, `LockinOutput`), with the filters running
  on: the record holds no value that the zeros touched;
- only flag the outputs for that hold, as the overload flag does, and leave the values and the record as they are.

**What no hold undoes.** The event of Section 8.16 took 48 frames and gave 24 zeros, so after it the input's frames
came 24 earlier against the output's. A demodulator whose reference is the generator's tone then reads its phase off by

$$
\Delta\varphi = 2\pi h f \, \frac{\Delta n}{f_s} \tag{23}
$$

where $h$ is the harmonic, $f$ the tone's frequency, $\Delta n$ the frames lost net and $f_s$ the sample rate. For
$h = 1$, $f = 1$ kHz, $\Delta n = 48 - 24 = 24$ and $f_s = 192$ kHz,

$$
\Delta\varphi = 2\pi \times 1 \times 1000\ \mathrm{Hz} \times \frac{24}{192\,000\ \mathrm{Hz}} = \frac{\pi}{4}
= 0.785\ \mathrm{rad} ,
$$

45°, for the rest of the stream. A hold only moves the moment at which that step shows. The zeros do not tell
$\Delta n$, because they need not stand one for one in the place of the frames lost. With $Z$ zeros in the record and
$M$ frames of the signal missing, the signal after the zeros comes $Z - M$ frames late, which is the step that the slip
test measures from the tone's phase, and $\Delta n = M - Z$. Zeros written over frames leave the timing as it was
($M = Z$, no step). Zeros added while no frame is lost, as in the playback slips, delay the signal by their own length
($M = 0$: 48 zeros and a step of $+48$ frames in the sixth opening of the control, Section 8.12). In the event of
Section 8.16, 24 zeros stood in for 48 frames: $Z = 24$ and a step of $-24$ frames give $M = 24 - (-24) = 48$ and
$\Delta n = 48 - 24 = 24$. The phase gives the step only modulo the tone's period, 192 frames at 1 kHz and 192 kHz;
$-24$ is the reading nearest zero, and $+168$ would need 144 frames more delay than the zeros give. The check counts
$Z$ only, so only a new measurement of the delay between output and input after the run (the bank's $\Delta$,
`lockin_set_delta`) could undo the step. A demodulator on a PLL reference
finds its phase again when a restart breaks the lock, and a ratio of two demodulators on inputs of the same capture
stream does not see the step, since both inputs lose the same frames. Playback slips that come back through the
converters give no exact zeros (Section 4.5) and so set off no hold; with the playback-first flag the E2x2 had none
in 5.8 hours (Section 8.16).

**The size of the change.** The feedback's hold is a call from the ingest when a run is reported, and a check. The
lock-in's is a count in `lockin_feed` with one of the three actions above, the status bit or the stream's new session
for the pages and the record, and checks in `core_checks` alike for each. Both build on mechanisms that exist, and
neither changes how the threads work together. Which action the lock-in takes, and whether the feedback holds as well,
are open (`framework_plan.md`, Table 17).

## 10. Under Windows the device's rule is the same, and what sets it off under Linux most likely is not

The E2x2 drops sound under Windows as well, less often than under Linux: the slip test found a step in 3 of 33
openings against 20 of 23 (Section 6), and in use drops do happen there, more rarely. This section asks which of the
findings of Sections 2 to 9 hold for any host by their working principle and which belong to Linux's driver, so that
a drop under Windows can be placed. It follows the path of a playback sample backwards from the converters: the
device's firmware (Section 10.1), the host's USB controller and the transfers its driver queues for it (Section 10.2),
and the way the driver starts the two streams (Section 10.3). Section 10.4 places the drops that Windows does show,
Section 10.5 lists the observations that would decide what remains open, Section 10.6 answers whether the playback-first start can be had from the program or under Windows, and Section 10.7 whether ASIO would do better than WASAPI.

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
when the FIFO runs dry while the packets come on time (Eq. 26; when the host falls behind, the silence is its delay,
Eq. 30) and the lateness a packet may have once it plays (Eq. 27). Inferred from lib_xua v3.5.1 [U26], not measured;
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
underflow then inserts while the packets come on time (red), at each rate the device offers, by XMOS's reference firmware with its prefill sized
from 192 kHz (Table 23); the number over each red bar is the packets the FIFO must hold before it plays again.
Inferred, not measured. Script: `scripts_archive/frame_drops_note/fig_prefill_by_rate.py`.*

Three consequences follow, each holding only as far as the E2x2's firmware keeps the reference's FIFO, which it does
not in every respect (Sections 6.5 and 8.14):

- The tests of Sections 2 to 9 ran at 192 kHz, the rate at which the device's margin is smallest. At 48 kHz a packet
  may come four times as late, 500 µs against 125 µs, before the device inserts
  anything, and at 44.1 kHz as well. A timing fault that slips the E2x2 at 192 kHz may therefore leave it untouched
  at 48 kHz, under either system, and a drop that the device inserts at 44.1 or 48 kHz needs a packet four times as
  late. A single packet lost on the way would no longer empty the FIFO either: it removes one of four to five packets.
- A slip at 48 kHz from a FIFO that runs dry while the packets come on time would last 30 frames, five packets, and
  not the 12 frames that Section 2.1 expected for two packets of 6 frames; a host stream that falls behind by more
  than the four packets of margin would leave a silence as long as its delay (Eq. 30). The zero-run rule of Section
  9.1, more than 10 exact zeros, catches either.
- Openings at 48 kHz under Linux without the playback-first flag test both points at once and tell the two pictures
  of Section 11.6 apart: a FIFO that runs dry while the packets come on time gives steps of 30 frames with runs of 30
  zeros on a digital loop, if the firmware follows the reference, and steps of 12 frames would show that it sizes its
  prefill from the rate in use; a host stream two microframes behind gives few slips or none.

### 10.2 Between the host's software and the device, the host controller keeps the packets on time

Once an isochronous stream runs, the host's USB controller sends the packets that its driver has queued, one in each
microframe for the E2x2 (`framework_plan.md`, Section 65.1), on the bus's clock and without the processor. The host's
software only refills that queue ahead of time. A delay in the software, an interrupt or a deferred procedure call
(DPC) that runs long, a thread scheduled late, a page fault, therefore reaches the device only when it exceeds the
lead of the queued transfers, and then it removes whole transfers rather than delaying a packet by a fraction of one.
Under Linux a transfer submitted to an empty ring starts at least 10 microframes later where the controller schedules
by frame number (Section 8.3 [U18]), and as soon as the controller can send it where it does not (Section 11.2). Under
Windows the USB stack discards every packet of a transfer whose frame has already passed, with a status such as
`USBD_STATUS_ISO_NOT_ACCESSED_LATE`, and since a high-speed transfer's start frame is counted in frames of 1 ms, a
transfer one frame late can lose up to eight packets [FD5, "Specify the starting USB frame number for the transfer"].
Under Windows, and under Linux with frame-number scheduling, the device then goes without playback for whole frames
of packets, ten or more under Linux and up to eight for each frame of 1 ms under Windows, not for two packets, and
under Windows the late packets' samples are lost. Under Linux without frame-number scheduling the playback can instead
resume a few microframes late with every sample kept, the signature of the E2x2's slips (Sections 11.2 and 11.3), so
whether those slips come from the host's software falling behind depends on the controller.

What differs between the systems is the lead. Linux's driver keeps about twelve transfers of 1 ms queued with the
playback-first flag and, by the loop delay of the recorded slips, about one without it (Sections 8.14 and 11.5),
where Section 8.14 had reckoned two to four from frame-number scheduling. Thesycon's driver keeps two layers of buffers, the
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

### 10.3 What the flag changes under Linux, the start and the queue, has no counterpart in the Windows records

Under Linux the slips depend on what the playback-first flag changes, how the playback begins and how far ahead it
stays queued (Section 8.14): with the flag none came in 8 openings of 500 s and 14 of 1200 s, and without it 8 of 8
openings slipped on the same evening (Sections 8.11, 8.12 and 8.16). The early slips, within 2 s, came in 9 of 23 openings of 100 s (Section 5.4). Under Windows none of
33 openings slipped within 15 s, 22 of them after a fresh plug-in, where Linux's rates predict about 23 steps before 20 s
(Section 6.2), and none of the three steps had the size of the Linux slips, two packets (Section 6.3). In 3300 s of
openings the mechanism of the Linux slips therefore did not show under Windows at all.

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
  flag changes under Linux, and it protects against a host that falls behind, which on a controller without
  frame-number scheduling can cause the Linux slips (Section 11.2).

The lattice of Section 7.2 carries over in principle and not in its numbers. By Eq. (10) its period is the packet's
length over the fractional difference of the device's sample clock and the host controller's microframes. Every host
has such a clock, but another computer's controller differs by another fraction, so a Windows computer that let the
device slip on a lattice would show another period, as the dropouts of Table 14 changed period with the computer.

### 10.4 The drops that Windows does show most likely come from the host's side

The three steps under Windows were one of $+24$ frames, a single packet, and two of $-2$ frames, each with two
disturbances of the tone 8 to 14 ms apart (Section 6.3). None has the two-packet size of the Linux slips. A step of $-2$ frames
removes frames from the path, which neither the device's refill nor a gap of whole packets does: a lost or inserted
run of packets moves the loop by a multiple of 24 frames, and $-2$ frames, or $+190$ read modulo the tone's period of
192 frames, is none. Which stage of the shared-mode chain, Windows' audio engine or the driver, removed them is not
established. The step of $+24$ frames has the size of one packet, which a FIFO running dry while the packets come on
time does not give at 192 kHz, though a host stream one microframe behind would (Eq. 30). Table 24 sets out the mechanisms
that the layers of Sections 10.1 and 10.2 allow, what each delivers to the device, and the mark each leaves in the slip
test; Figure 14 places them along the playback's path.

*Table 24. Ways the E2x2's playback can drop under any host, by the layer where they act. The sizes are the device's
at 192 kHz (Table 23 for other rates) and Windows' discard of late packets [FD5]; the last column says where each was
seen, or may have been.*

| Mechanism | Layer | What reaches the device | Mark in the slip test | Seen |
|---|---|---|---|---|
| The device's FIFO runs dry while the host's packets arrive on time, and refills | Device firmware (Section 10.1) | Every packet, on time | A lasting step of $+n$ packets ($+48$ frames at 192 kHz), every sample kept; on a digital loop a run of exactly as many zeros; the FIFO then holds the silence (Eq. 29) | The Linux slips, if the E2x2's FIFO is far larger than the reference's (Section 11.3) |
| The host's stream falls $k$ microframes behind and stays behind, after its ring ran empty, on a controller without frame-number scheduling | Host controller (Section 11.2) | Every packet, $k$ microframes late | A lasting step of $+k$ packets, every sample kept; on a digital loop a run of exactly as many zeros (Eq. 30) | The Linux slips, if the controller lacks the capability (Sections 11.2 and 11.3) |
| The host's software falls behind the queued lead (long DPC or interrupt, dispatch-level work, page faults) | Host driver and audio stack | No packets, or empty ones, for one transfer or more; late packets are discarded | A gap of 1 ms or more; samples lost or delayed by the host's choice, and the device's refill on top if its FIFO runs dry | Not seen in these tests; Microsoft's and LatencyMon's guidance address it [FD6, FD8] |
| The host controller misses its service intervals (PCIe link power states, DMA latency) | Host controller | Missing or zero-filled packets, in both directions | Runs of zeros from the host, gaps; with implicit feedback the playback follows the capture's faults | An XMOS reference design under Thesycon's driver [FD3] |
| Frames dropped or added in the host's chain (rate matching, mixing) | Host audio stack | Every packet, on time | A step of a few frames, sign either way, no run of zeros | Windows, the two steps of $-2$ frames (Section 6.3); stage not established |

![Figure 14](figures/framework_e2x2_drop_layers.png)

*Figure 14. The playback's path from the program to the E2x2's converters under either system, with the layer at
which each mechanism of Table 24 acts and the mark it leaves. A refill keeps every sample and inserts a whole number of
packets of silence, whether the FIFO ran dry with the packets on time or the host's stream fell a few microframes
behind; the other mechanisms lose whole transfers or move frames. Script:
`scripts_archive/frame_drops_note/fig_drop_layers.py`.*

For the drops that happen under Windows in use, Table 24 gives the reading. A drop of a millisecond or more points at the
host: its software falling behind the driver's lead, or its controller missing service intervals, both of which the
deeper queue under Windows makes rarer than a thin one would, and neither of which is specific to the E2x2. A drop of
a whole number of packets with every sample kept points at the device's refill, whatever starved it, which under
Windows did not show in these tests and at 44.1 or 48 kHz needs a packet four times as late as at 192 kHz (Section
10.1). The working principle of Sections 2 to 9 thus carries over in its device part, the FIFO's refill, and in its USB
part, the host controller's timing and the lattice it could produce; what the flag changes under Linux, the start of
the two streams and the queue's depth, has no counterpart in the 33 openings under Windows.

### 10.5 Observations that would place a Windows drop

Which to make, and in what order, is the user's choice:

- Openings in exclusive mode under Windows at 192 kHz (Section 5.5 gives the command), which remove Windows' audio
  engine from the chain; steps of a few frames that vanish there would point at the shared-mode chain.
- Openings at 48 kHz, without the playback-first flag under Linux and in either mode under Windows: under Linux they
  test Table 23 (steps of 30 frames, and fewer of them), and under Windows they show whether the steps change with
  the rate.
- A digital loop under Windows, rendering 'Playback 3/4' and recording 'Loopback 1/2', if those carry the device's
  USB channels 3 and 4, which is not established (Sections 5.5 and 10.7). A run of exact zeros as long as the step marks the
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
the administrator sets, changes the start, and with it the queue's depth; `engine/README.md`, "Setting up a Linux machine", step 7, gives the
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
6.3), so the driver's own start and queue already leave the device its margin, whatever they are, and the steps that did
come under Windows were of other kinds (Section 10.4), which a playback-first start would not touch. Should the refill
show under Windows, as steps of two packets at 192 kHz with every sample kept, a USB recording of the start (Section
10.5) would show how the driver started the streams in that opening, and exclusive-mode openings with the program
starting the render stream before the capture, and the other way round, would show whether a program's order reaches
the device at all. The engine has no option for that order since the change of Section 8.13 was reverted, so those
openings need a change to the engine, which is the user's to decide.

### 10.7 ASIO runs above the same USB layer: it cannot change what reaches the bus, but it removes Windows' audio engine and gives every channel at once

The user asked whether ASIO could work better under Windows, or whether it sits in another layer than the drops. It
sits above the layer where the slips of the Linux records arise, and below the one where the two steps of $-2$ frames
may have arisen.

Thesycon's driver keeps two layers of buffers: the USB streaming buffers, which exchange the isochronous packets with
the device, are driven by the USB clock and are sized in whole frames of 1 ms, and the ASIO buffers, which carry the
samples between the driver and an application; the driver computes the USB buffers from the ASIO buffer setting of
its control panel and the sample rate [FD1, Section 3.1, page 24]. The WDM interface, on which MME, DirectSound and
WASAPI run, sits on the same USB layer [U16]. A program that uses ASIO therefore reaches the bus through the same
queue as one that uses WASAPI, of the same depth for the same setting of the control panel, and the setting that
sets it is the ASIO buffer itself; a smaller ASIO buffer, chosen for latency, makes that queue shallower. What
Section 11 found to matter under Linux, how far ahead of the bus the playback is queued and how the device's FIFO
refills, ASIO cannot change beyond what that setting already does, and it leaves the device's margin of Section
10.1 as it is.

What ASIO does change lies above that layer:

- It bypasses Windows' audio engine, as WASAPI's exclusive mode also does (Section 5.5). The two steps of $-2$ frames
  under Windows came in shared mode, where that engine mixes the streams and matches them to the device (Section
  10.4); exclusive-mode openings of the slip test, which the engine can run now (Section 10.5), test the same thing.
- It hands a program the input and the output of one period in one callback (`framework_plan.md`, Section 24.2), so
  input and output stay aligned at the interface by construction. After a drop-out, Thesycon's driver moves the ASIO position forward so that it always
  reflects the device's stream and skips the callbacks that were missed, instead of issuing them in a loop to catch up
  [FD12, V4.86.0]: a missed deadline then loses whole periods on both sides and keeps the loop's alignment, where a
  silence inserted in the device, such as the E2x2's refill, still shows as a lasting step.
- It brings a deadline of its own: a program whose processing in the callback runs into the next period causes a
  drop-out in the playback unless the driver's safe mode is on [FD1, Section 3.1.2, page 25].
- It presents a device's channels as one set, as many as the device implements, where the WDM interface presents
  them as the driver's configuration exposes them, for example an 8-channel unit as 7.1 or as four stereo devices
  [FD1, Section 1.2, page 9]. Under WDM the E2x2 is three stereo devices each way (Section 5.5), so the slip test
  under Windows could not record the digital loop together with the analog one; through ASIO it could, and a step's
  run of exact zeros would show under Windows as under Linux. The driver can also define virtual loopback channels,
  routed inside the driver [FD1, Section 1.3, page 11], so the WDM devices named 'Loopback' may carry the driver's
  loopback rather than the device's channels 3 to 6; ASIO's channel names would tell.

ASIO is thus not the layer of the mechanism that Section 11 weighs; it is the better instrument for looking at it
under Windows, and for a program that needs input and output aligned, a cleaner interface. The engine does not use
ASIO yet: its build option only checks that Steinberg's SDK is in place (`engine/README.md`, "Drivers: WASAPI, and
ASIO® in a build with it", then headed "Drivers: WASAPI first, ASIO later"), so the openings through ASIO wait for
that work, while the openings in WASAPI's exclusive mode can run
now. Since then the engine runs on ASIO (`framework_plan.md`, Section 110.18), and Section 12 records the slip
test through it.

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
1200 s; 11 in 8 (8) of the control; 15 in 8 (8) of the capture-first start (`stats_counts.py`). The recount corrected
three statements of this note, which now read accordingly:

- Table 19 and Section 8.16 counted 177 events. Two of them are each one event listed twice: in the 500-s run's
  openings 28 and 52, at 140.904 s and 394.833 s, input 3 stepped by $-97$ frames and inputs 1 and 2 by $+95$, which
  agree modulo 192 frames, and each has one run of 95 exact zeros, on input 3 only. Merged, the count is 175, as they now give. The two
  events are 95 frames by their zero runs, not 96 as Section 7.1 had it.
- The control's event at 16.062 s of its opening 8, which Section 8.12 called a step of minus three packets ($-71$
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

Section 8.14's former conclusion that the device inserts the silence "while every packet of the host arrives on
time" is therefore not supported by the records, and Section 8.14 now leaves the question open. Either the host's delivery fell behind at each slip, as Eq. (29) requires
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

These findings changed the reading of several earlier statements, which have since been revised to agree with them:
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

## 12. Through ASIO under Windows the E2x2 still drops frames: five of ten openings of 500 s, none in the first minute, of two kinds

Section 10.7 found that ASIO runs above the USB layer, where the slips arise, and so cannot change what reaches the
bus, but that it hands a program every channel at once, so that the slip test under Windows can record the device's
digital loop together with the analog one. The user asked whether the frame drops remain with ASIO. The engine now
runs both of its streams on one ASIO driver (`framework_plan.md`, Section 110.18), and the slip test of Section 5 ran
through it with its own analysis, extended only by an option that starts the engine on the driver
(`frontend/checks/loopback_slip_test.py --asio`).

### 12.1 Ten openings of 500 s at 192 kHz with buffers of 256 frames, the digital loop recorded with the analog one

The E2x2 was on the Windows computer, under Topping's ASIO driver ('TOPPING Pro USB Audio Device', which reports
itself as version 1354), at 192 kHz with buffers of 256 frames (1.333 ms) and latencies of 544 frames for the input and
672 for the output. Each opening started the engine, and with it the driver, afresh, played 1 kHz at $-10$ dBFS on
outputs 1 to 3 and recorded inputs 1 to 3. Inputs 1 and 2 are the analog loop, cabled from outputs 1 and 2; input 3 is
the device's digital loop of output 3, which returns it exactly (`framework_plan.md`, Section 110.17). Each recording
began 0.41 to 0.59 s after the streams started and lasted 500 s; the openings followed each other 3 s apart, from
11:58 to 13:28, and no build or other measurement ran meanwhile. The settings of Topping's control panel were not read
for this run. The results file, the test's log, the events sorted by path (`scripts_archive/e2x2_rate/
slip_event_paths.py`), the comparison of Section 12.3 (`slip_asio_compare.py`) and the numbers of this section
(`slip_asio_numbers.py`) are in `research_records/e2x2_link/slip_test/windows_asio/`.

Five of the ten openings had an event that the test counts as a slip, six events in all (Table 27), and five had none.
In no opening did the engine count a gap, an underrun, a refused packet or any other increment of its counters, and no
frame was lost in reading. The engine's only events were its reports of the runs of exact zeros in Table 27 (Section
9.2), two for each run. The driver therefore fed both rings without a break: the ASIO position never jumped, and every
event lay below the driver's callbacks.

*Table 27. The events of the slip test's ten openings of 500 s through ASIO; openings 1 to 3, 8 and 9 had none. The
time after the streams started, the lasting step on each input (positive: a longer loop), the runs of exact zeros
within 10 ms of the step, the smallest amplitude of the tone in a cycle as a share of the channel's median, and the
path that `slip_event_paths.py` gives the event (Section 8.16).*

| Opening | Time (s) | Step (frames) | Exact zeros (frames) | Smallest amplitude | Path |
|---|---|---|---|---|---|
| 4 | 59.508 | −24 on inputs 1, 2 and 3 | 24 on inputs 1, 2 and 3 | 0.73 to 0.74 | Capture |
| 5 | 306.358 | 0 on inputs 1 and 3, −192 on input 2 | 632 on input 3 | 0.0001 or less | Playback |
| 6 | 59.961 | −24 on inputs 1, 2 and 3 | 24 on inputs 1, 2 and 3 | 0.74 to 0.79 | Capture |
| 6 | 213.039 | +25 on inputs 1, 2 and 3 | 985 on input 3 | 0.0001 or less | Playback |
| 7 | 212.453 | −24 on inputs 1, 2 and 3 | 24 on inputs 1, 2 and 3 | 0.67 to 0.72 | Capture |
| 10 | 382.695 | +2 on inputs 1, 2 and 3 | 962 on input 3 | 0.0001 or less | Playback |

### 12.2 Two kinds: a capture packet of zeros that shortens the loop by one packet, and a silence of 26 to 41 packets in the playback

**The capture-path events.** The three events of this kind are alike. All three inputs stepped by exactly $-24$ frames,
one USB packet at 192 kHz, and showed a run of exactly 24 zeros at the same instant, the analog inputs as well as the
digital loop. A live analog input does not give a run of exact zeros (Section 9.4), so these zeros came after the
converters, in the capture's path, and the loop became one packet shorter. Section 8.16 found this mark once under
Linux, with the playback-first flag set, and read it as the device sending one packet of zeros where two packets of
captured frames belonged, $24 - 48 = -24$ frames: the capture FIFO of XMOS's reference firmware (lib_xua) sends
packets of zeros while it refills after an underflow and drops its oldest packets when it overflows, which, in turn,
would leave this mark (an inference).
Under Windows a second picture gives the same mark: a microframe in which neither direction's packet got through, the
capture packet replaced by zeros and the playback packet dropped, so that each stream stays on the device's clock.
Whether Topping's driver puts zeros in place of a capture packet it did not receive is not known. The loop alone cannot
tell the two pictures apart; a USB record of such an event could (Sections 8.15 and 11.5).

The kind is far more frequent through ASIO: three events in 5000 s, against one in the 87 100 s of every Linux run
(Table 19) and none in the 4655 s of the Windows openings through WASAPI. If the rate were the same, the four events of
ASIO and Linux would fall into ASIO's share of the time, $5000 / (5000 + 87\,100) = 0.054$, three or more times with
the chance $6.1 \times 10^{-4}$ (the upper tail of Eq. (17)'s binomial); against the openings through WASAPI the
chance is 0.14.

**The playback-path events.** The three events of this kind are silences of the playback. For four to seven cycles of
the tone its amplitude fell to $10^{-4}$ of the median or less on all three inputs. The digital loop on input 3
carried exact zeros for 632, 985 and 962 frames, 26.3, 41.0 and 40.1 packets or 3.29, 5.13 and 5.01 ms, while the
analog inputs carried their noise without a run of exact zeros. The device thus played nothing for that long, and its
digital loop of the playback carried the silence as zeros, as it carried the silences of Linux's slips (Section 5.4);
the capture ran on.

A tone fixes a step only modulo its period, here $P = 192$ frames, so a silence of $z$ frames inserted into the
playback, which delays every later frame by its whole length, shows as a step $s$ with

$$
s \equiv z \pmod{P} . \tag{33}
$$

For opening 6, $985 = 5 \times 192 + 25$, and the step was $+25$ frames; for opening 10, $962 = 5 \times 192 + 2$, and
the step was $+2$ frames. Both silences thus most likely lengthened the loop by their whole length, 5.13 and 5.01 ms,
as each silence under Linux lengthened it by its two packets (Section 4.5), but about twenty times longer. For opening
5, $632 = 3 \times 192 + 56$, while the step was 0 modulo 192 frames: on inputs 1 and 3 the phase across the silence
came back to where it was, and on input 2 it was unwrapped one period the other way, which the test counts as a slip of
$-192$ frames on input 2 alone. This silence did not lengthen the loop by its length; the loop moved by a whole number
of periods, which the tone cannot count.

### 12.3 Fewer playback slips than under Linux without the flag, none in the first minute, and more capture-path events

Five of the ten openings through ASIO had an event that the test counts as a slip, against 54 of the 58 openings of
500 s under Linux without the playback-first flag (Fisher's exact test, $p = 2.3 \times 10^{-3}$), and they had 6
events in 5000 s against the 14.66 that the rate of those openings predicts (Eq. 17, $p = 0.014$; Figure 16). Every
event of those Linux openings came from the playback (Table 19). Counting the playback's events alone, 3 of the 10
openings slipped ($p = 3.4 \times 10^{-5}$), with 3 slips against the 14.66 predicted ($p = 5.8 \times 10^{-4}$).
None came in the first 59 s, where 29 of the 58 Linux openings had slipped within 10 s. Against the 0 of 8 openings
with the flag under Linux, the 5 of 10 are more (two-sided $p = 0.036$). Within the first 100 s, 2 of the 10 openings
had an event against 3 of the 33 openings through WASAPI's shared mode under Windows (Table 6; $p = 0.57$), so the test
does not tell the two Windows paths apart in that span. Table 19 counts all 47 Windows openings of that day, with five
playback slips; the comparison here takes Table 6's 33, as Figure 6 does.

![Figure 16](figures/framework_e2x2_slip_asio.png)

*Figure 16. The share of the slip test's openings on the E2x2 at 192 kHz that had slipped by each time after the
streams started: through ASIO under Windows with buffers of 256 frames (ten openings of 500 s), under Linux without the
playback-first flag (58 openings of 500 s, Section 7.1) and with it (8 openings, Section 8.11), and through WASAPI's
shared mode under Windows (33 openings of 100 s, Section 6.1) over the 100 s they recorded. Each opening counts from
its first event of either path, steps on different inputs within 0.1 s whose sizes agree modulo the tone's period
being one event. The side panel gives the tests of this section. Script: `scripts_archive/e2x2_rate/fig_slip_asio.py`;
data: `research_records/e2x2_link/slip_test/`.*

The playback-path events are the mechanism of Linux's slips, a silence inserted into the playback that lengthens the
loop by its length (Section 4.5), but at about forty packets instead of two, or at 26 packets with the loop moved by a
whole number of periods. The capture-path events are the kind that Section 8.16 found once under Linux, here three
times in 5000 s. Under WASAPI's shared mode the three steps of Table 6 were of $+24$ and twice $-2$ frames, with the
analog loop recorded alone (Section 6.3).

Two pairs of events came at nearly the same time after the streams started, in different openings: the capture-path
events of openings 4 and 6 at 59.508 and 59.961 s, and the events of opening 7 (capture path) and opening 6 (playback
path) at 212.453 and 213.039 s. For two independent times spread evenly over $T = 500$ s, the chance that they lie
within $\delta = 0.59$ s of each other is

$$
p_\delta = 1 - \left(1 - \frac{\delta}{T}\right)^2 = 1 - \left(1 - \frac{0.59}{500}\right)^2 = 0.00236 ,
\tag{34}
$$

and the 14 pairs of events from different openings give $\lambda = 14 \times 0.00236 = 0.033$ such pairs expected. The
Poisson chance of two or more is $1 - e^{-\lambda}(1 + \lambda) = 5.3 \times 10^{-4}$. The span $\delta$ was chosen
after the pairs were seen, which makes this chance smaller than a test fixed beforehand would give. The pairs hint at
something that recurs at a time after the streams start, as Linux's lattice of 11.5 s did (Section 7.2), but ten
openings cannot establish it.

### 12.4 What remains open

1. The steps of the playback-path events are known only modulo the tone's period. The non-periodic sequence on the
   digital loop that Section 11.6 proposes (item 5) would fix them, and with them the loop's offset after each event.
2. The settings of Topping's control panel were not read for this run. The driver sizes its USB buffers from the ASIO
   buffer setting there (Section 10.7), which may set how late a transfer can come before the device runs dry.
3. The slip test does not keep the engine's console lines, where the engine on ASIO reports callbacks whose work took
   longer than a half (`framework_plan.md`, Section 110.18). The counters show that none moved the position, but not
   whether a callback ran long near an event; keeping those lines with each opening would show it.
4. Openings with larger buffers would show whether a deeper queue absorbs the playback's silences, if they come
   from transfers that reach the device late: 2048 frames for example (10.67 ms per half, an output latency of
   14.5 ms against 3.5 ms at 256 frames; `framework_plan.md`, Section 110.16). The driver's preferred size gives no
   hint here: it is the size of the buffers the driver created last (`framework_plan.md`, Section 110.20).
5. A USB record around an event (Sections 8.15 and 11.5) would show which direction lost what in the capture-path
   events.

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

## References

- [A17] Z. Šidák, "Rectangular confidence regions for the means of multivariate normal distributions", Journal of the
  American Statistical Association 62 (318), 626–633 (1967): Theorem 1, Eq. (1), pp. 626–627, and Corollary 1,
  Eq. (4), p. 628, for a zero-mean normal vector with any correlation matrix. doi:10.1080/01621459.1967.10482935. Read
  from the copy at https://www.math.utoronto.ca/mccann/assignments/477/Sidak67.pdf
- [S2] AV Watch (K. Fujimoto), the Scarlett 2i2 4th Gen measured with RightMark Audio Analyzer 6.4.5 Pro in an
  external loopback from line output to line input, 24 March 2025: the summary at 48 kHz and the noise level at
  192 kHz. https://av.watch.impress.co.jp/docs/series/dal/1672230.html
- [U1] ktoulgaridis, toppingctl, `PROTOCOL.md`, sections "Frame" (16-byte reports, the header, group, parameter,
  big-endian signed value, CRC-16 with the reflected polynomial 0xA001, initial value 0 and final XOR 0x785A over bytes
  0 to 10, the trailer 66 77), "Echo" (frames only for changed button registers and the Monitor Mix knob), "Value
  encodings" (levels as $V/2^{25}$, meters in tenths of a dB), the register tables, "Open questions" (no full-state
  read) and "Verified against" (E2x2 hardware V1.14, firmware V1.13; the frames from the project's own captures and
  replays); `README.md`, "Known limits" (the phone volume analog only); release v0.3.0, commit b526a115, 26 November
  2026; Apache-2.0 or MIT licence.
  https://github.com/ktoulgaridis/toppingctl/blob/b526a115309b70e2e3adb1433e788beea950124b/PROTOCOL.md
- [U4] USB Implementers Forum, Universal Serial Bus Specification, Revision 2.0 (April 2000), Section 9.6.6, Table 9-13,
  `bInterval` (for high-speed isochronous and interrupt endpoints a period of $2^{\mathrm{bInterval}-1}$ microframes of
  125 µs); Section 5.12.4.1, Table 5-12, p. 72 (the synchronisation types: asynchronous, free running, a sink giving
  explicit feedback; synchronous, the sample clock locked to the start of frame; adaptive, locked to the sink or to the
  data flow); Sections 5.12.4.1.1 to 5.12.4.1.3, pp. 72 and 73 (synchronous endpoints slave their sample clock to the
  1 ms start-of-frame tick by a programmable PLL; an adaptive source's example, a CD player with a fully adaptive
  sample-rate converter); Section 5.12.4.2, pp. 73 and 74 (feedback $F_f$ in samples per (micro)frame, resolved to
  1 Hz or better over $2^K$ (micro)frames, $K = 10$ at full speed and 13 at high speed; $F_m = F_s \times 2^P$; a 10.10
  number in a 10.14 field of three bytes at full speed, a 12.13 number in a 16.16 field of four bytes at high speed).
  https://www.usb.org/document-library/usb-20-specification
- [U5] Topping, E2x2 product page, the image "High-resolution production experience" ("E2x2 adopts the excellent XMOS
  chip"). https://topping.pro/e2x2/ (image
  https://upload.topping.pro/contents/2024/31/d7/4iew7yUK4ZlFZQvrEyWDiEXnBDJjyFpHRT7h06Xs.jpg)
- [U6] XMOS, XU208-128-QF48 Datasheet (X010462, 2018): Section 8.2, boot from SPI master (a READ from address 0 of
  an external SPI flash); Section 10, USB PHY (the PHY's data reach the digital node through ports; a library, XUD,
  implements the USB device); Section 14.1, Figure 33, part marking (line 1 family, logical cores, RAM, flash,
  temperature and speed grade; line 2 manufacturer, year and week); Section 15, Figure 34, ordering information
  (XU208-128-QF48-C10 marked U30870C10). The same die comes in TQ64 and TQ128 packages with the same marking [U13].
  Copy at https://atta.szlcsc.com/upload/public/pdf/source/20260721/C1808D94D680285AC3FFD29DF56529DB.pdf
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
- [U13] XMOS, AN02037: XCORE Part Number List (XM-015269-PC v1.0.0, 2025-02-12), Table 2, XCORE200 (U30870C10:
  XU208-128-TQ64-C10, -TQ128-C10 and -QF48-C10, commercial, 500 MHz, active).
  https://www.xmos.com/download/XMOS-Part-Numbers-and-Part-Markings(1).pdf (archived copy:
  https://web.archive.org/web/20251011162546/https://www.xmos.com/download/XMOS-Part-Numbers-and-Part-Markings(1).pdf/)
- [U15] Mackie, USB Driver Installation Instructions (for Mackie's USB audio driver, a build of Thesycon's driver),
  page 4, "SAFE MODE" (the driver "tolerates that a processing interval extends and overlaps with the next interval").
  https://mackie.com/img/file_resources/USB%20Driver%20Installation%20Instructions.pdf
- [U16] Allen & Heath, "General Windows USB Audio Drivers understanding and troubleshooting" (support article; its
  driver has a USB Streaming Mode setting beside its ASIO buffer), the sections on
  the processing period ("determined by the buffer size the driver uses to exchange data with the USB"), "Why is the
  ASIO Buffer Size dependent on the USB Streaming Mode?" and "Can I change the WDM Buffer Size?". Archived copy of
  2023-10-01: https://web.archive.org/web/20231001143657/https://support.allen-heath.com/hc/en-gb/articles/4403658837009-General-Windows-USB-Audio-Drivers-understanding-and-troubleshooting-
- [U17] XMOS, lib_xua v3.5.1, `lib_xua/src/core/buffer/ep/ep_buffer.xc`: the start-of-frame handler, the
  master-clock count at line 557, `g_speed` every 128 start-of-frame tokens with the remainder carried at lines 673 to
  695, `FB_USE_REF_CLOCK` at lines 553 to 557 and 574 to 633.
  https://github.com/xmos/lib_xua/blob/v3.5.1/lib_xua/src/core/buffer/ep/ep_buffer.xc ; lib_xua change log, entries
  of versions 0.1.2, 3.3.0 and 4.0.0: https://github.com/xmos/lib_xua/blob/v5.5.0/CHANGELOG.rst
- [U18] Linux v7.0, `drivers/usb/host/xhci-ring.c`, `xhci_queue_isoc_tx_prepare`: a transfer continues a running ring
  at the next frame ID (lines 4307 to 4309), otherwise it starts at the current microframe plus the scheduling
  threshold plus `XHCI_CFC_DELAY`, rounded up to a frame (lines 4319 to 4322); `drivers/usb/host/xhci.h`, line 1695,
  `XHCI_CFC_DELAY` 10. https://github.com/torvalds/linux/blob/v7.0/drivers/usb/host/xhci-ring.c
- [U19] Linux v7.0, `sound/usb/implicit.c`: `add_generic_uac2_implicit_fb` (lines 111 to 131) and the cases that set
  `QUIRK_FLAG_PLAYBACK_FIRST` (lines 171, 320 and 344); `sound/usb/quirks.c`, lines 2300 to 2305 (Behringer UMC202HD,
  UMC204HD, UMC404HD). T. Iwai, "ALSA: usb-audio: Workarounds for Behringer UMC 204/404 HD", commit ae8b1631 (Linux
  5.19-rc6, 2022): https://lore.kernel.org/all/20220624101132.14528-1-tiwai@suse.de/T/
- [U20] Linux v7.0, `sound/usb/card.c`: the option `quirk_flags` (lines 112 to 130, mode 0644), its reading at
  probe (`snd_usb_init_quirk_flags`, lines 714 to 736, the older numeric meaning at lines 720 to 725; called at line
  797); `sound/usb/quirks.c`: `snd_usb_quirk_flags_from_name` (lines 2536 to 2549), `snd_usb_apply_flag_dbg` (lines
  2551 to 2571), `snd_usb_init_quirk_flags_parse_string` (lines 2588 to 2675), the vendor entry for 152a (line 2445);
  `sound/usb/endpoint.c`, the debug messages at lines 1598 and 1644; `Documentation/sound/alsa-configuration.rst`,
  the option `quirk_flags` (line 2299 onwards: the string form, flag names, bit 4 `playback_first`).
  https://github.com/torvalds/linux/blob/v7.0/sound/usb/card.c ;
  https://github.com/torvalds/linux/blob/v7.0/Documentation/sound/alsa-configuration.rst
- [U21] Linux kernel Bugzilla, bug 215934, "Behringer UMC 404 HD : clock source 41 is not valid and audio stuttering
  (confirmed for bcdDevice = 1.35)", reported 2022-05-02, last modified 2023-03-03, comments 1 to 82: the firmware
  versions (comments 3 and 19), the kernel's debug log with the feedback endpoint 0x84 and the endpoints 0x08 and 0x88
  (comment 31), the stutter's period and its dependence on rate and computer (comments 33 and 36), the flags tried
  (comment 29), the fix `quirk_flags=0x20010` and its tests (comments 61 to 71), the UMC202HD (comments 73 to 77).
  https://bugzilla.kernel.org/show_bug.cgi?id=215934 (the tracker refuses automated reads; read from a copy of the
  page). The Windows driver for 1397:0509 as Thesycon's TUSBAudio:
  https://drivermax.com/BEHRINGER-UMC-404HD-192k-BEHRINGER-TUSBAUDIO-ENUM-VID-1397-PID-0509-KS-5_57_0_27269-2023-05-11-4578684-driver.htm
- [U22] Reports read for Section 75.9: Zhang Heng, "usb-audio: Fix boot-time crackling for Generic USB Audio device",
  and the reply by T. Iwai (linux-kernel, 14 July 2026): https://lkml.iu.edu/2607.1/13345.html ,
  https://lkml.iu.edu/2607.1/13480.html ; L. Crestez, "[RFC] ALSA: usb-audio: Fix missing xrun report in lowlatency
  mode" (20 November 2024): https://lkml.iu.edu/2411.2/04726.html ; XMOS, sw_usb_audio issue 120, "Analogue output
  glitches at 44.1, 48kHz with built-in Windows driver": https://github.com/xmos/sw_usb_audio/issues/120 ; XMOS,
  lib_xua issue 434, "UAC2 mode does not come out of input underflow when FS=16k and ch=2":
  https://github.com/xmos/lib_xua/issues/434 ; Ubuntu bug 1908634, "[USB-Audio - DAC-X6, playback] Underruns,
  dropouts or crackling sound": https://bugs.launchpad.net/ubuntu/+source/alsa-driver/+bug/1908634
- [U23] Read for Section 75.10; the kernel's Bugzilla and lore.kernel.org refuse automated reads, so the first five were
  read from copies of the pages. Linux kernel Bugzilla, bug 211211, "Sound stutters with TC-Helicon GoXLR", reported
  2021-01-15, resolved as obsolete, last modified 2022-04-26: description, comments 6, 10, 11, 14 and 15,
  https://bugzilla.kernel.org/show_bug.cgi?id=211211 ; bug 215079, "No more sound after kernel update", reported
  2021-11-19, status new, last modified 2022-05-24: comments 8, 24, 32 to 41, 60, 64, 70, 86, 89, 94, 103 and 105 to
  115, https://bugzilla.kernel.org/show_bug.cgi?id=215079 ; bug 219567, "Yamaha THR5 popping sounds during playback",
  reported 2024-12-06, resolved with a code fix, last modified 2025-02-22: description, comments 5 and 6,
  https://bugzilla.kernel.org/show_bug.cgi?id=219567 . alsa-devel, "Steinberg UR22 Crackling and Clicks", 8 and
  9 December 2020, 17 messages (the device's descriptors in the message of 8 December, 14:50; `implicit_fb=1` and the
  quirk in those of 9 December, 12:00 to 16:09): https://lore.kernel.org/all/s5hczzjtbww.wl-tiwai@suse.de/T/ ;
  alsa-devel, "Clock sync problem?", 7 to 11 June 2020, 9 messages (the SSL 2+'s descriptors in the message of
  10 June, 07:44; the fix in that of 10 June, 16:29):
  https://lore.kernel.org/all/14f91307-c121-a9f8-4045-1319ee0ca49e@bollie.de/T/ . iFixit, "Solid State Logic SSL 2
  Teardown", guide 135354, step 4 (one board for the SSL 2 and the SSL 2+) and step 8 (XMOS XU212-256-FB236, marked
  XMOS U11280C20): https://www.ifixit.com/Teardown/Solid+State+Logic+SSL+2+Teardown/135354 . DigiKey TechForum,
  "Hello everyone, Please i need a help, Can someone Say Me how to find microcontroller , in photo,", 5 October 2022,
  post 1 (the part for sale, marked XMOS, 8U6C5, SK1748SU1, PGGF13.00), post 3 (the UMC404HD's board, IC6) and post 4:
  https://forum.digikey.com/t/hello-everyone-please-i-need-a-help-can-someone-say-me-how-to-find-microcontroller-in-photo/25788 .
  XMOS, XS1-U8A-64-FB96 Datasheet (X6319, 2013-07-19), page 36: Section 19.1, Figure 36 (the part marking scheme:
  logical cores, family, RAM in log 2, temperature grade, MIPS grade) and Section 20, Figure 37 (XS1-U8A-64-FB96-C5
  marked 8U6C5, commercial, 500 MIPS); copy at https://www.farnell.com/datasheets/1738847.pdf . B. Rogerson,
  "TC Electronic and TC Helicon acquired by Behringer owner", MusicRadar, 30 April 2015 (Music Group, Behringer's
  owner, takes over TC Group):
  https://www.musicradar.com/news/guitars/tc-electronic-and-tc-helicon-acquired-by-behringer-owner-620555
- [U24] XMOS, lib_xua v3.5.1: `lib_xua/src/core/endpoint0/xua_ep0_descriptors.h`, the string table (lines 67 to
  341: `langID` at line 69, the MIDI jacks from line 106, the first input channel at line 211, the first mixer output at
  line 312) and its contents (`.mixOutStr_1 = "Mix 1"` at line 395);
  https://github.com/xmos/lib_xua/blob/v3.5.1/lib_xua/src/core/endpoint0/xua_ep0_descriptors.h ;
  `lib_xua/src/core/endpoint0/xua_endpoint0.c`, `concatenateAndCopyStrings` and the strings it writes at start
  (lines 307 to 359): https://github.com/xmos/lib_xua/blob/v3.5.1/lib_xua/src/core/endpoint0/xua_endpoint0.c ;
  lib_xua change log, entries of versions 0.1.0, 0.1.2, 3.2.0, 3.3.0, 4.0.0 and 4.1.0 and of sc_usb_audio 6.13.0:
  https://github.com/xmos/lib_xua/blob/v5.5.0/CHANGELOG.rst . XMOS, sc_usb_audio 6.15.2, from a copy published in
  2020 (XMOS's own repository was not found): `module_usb_audio/devicedefines.h`, the endpoint numbers (lines 1110 to
  1146) and the unit numbers (lines 1184 to 1200); `module_usb_audio/endpoint0/descriptors.h`, the clock and DFU
  strings built from the vendor's name (lines 318, 319 and 327); `module_usb_audio/endpoint0/chanstrings.h`, the
  generated channel names ("Analogue 1" at line 11): https://github.com/snawrocki/sc_usb_audio
- [U25] The kernel's changes that built the playback-first flag, all by T. Iwai: "ALSA: usb-audio: Apply implicit
  feedback mode for BOSS devices", commit ebe8dc5afb39, 14 April 2021, reported and tested by M. Oliphant,
  https://github.com/torvalds/linux/commit/ebe8dc5afb3912e2d4f5c62cf7c492a13143a77a ; "ALSA: usb-audio: Re-apply
  implicit feedback mode to Pioneer devices", commit fd9db1058c6c, 19 April 2021,
  https://github.com/torvalds/linux/commit/fd9db1058c6c2a8c02f00707b26c4647d95e6acc ; "ALSA: usb-audio: Move
  playback_first flag into quirk_flags", commit 019c7f912ca9, 29 July 2021,
  https://github.com/torvalds/linux/commit/019c7f912ca947c80b9b6f090fee90f90e1be9c8 ; "ALSA: usb-audio: Workarounds
  for Behringer UMC 204/404 HD", commit ae8b1631, 24 June 2022, its message,
  https://github.com/torvalds/linux/commit/ae8b1631561a3634cc09d0c62bbdd938eade05ec . Linux v7.0,
  `sound/usb/endpoint.c`: `synced_next_packet_size` (lines 163 to 180), `snd_usb_endpoint_next_packet_size` with the
  fall-back from a zero (lines 216 to 234), `snd_usb_queue_pending_output_urbs` (from line 466), the refill when a
  playback transfer completes (line 569), `snd_usb_endpoint_start` (from line 1556; the flag at lines 1596 to 1600,
  the transfers submitted from line 1603, the rest to the ready list at lines 1647 to 1651), `snd_usb_handle_sync_urb`
  (from line 1749); `sound/usb/pcm.c`: `start_endpoints` (from line 283; the data endpoint at line 291, the source of
  sizes at line 300), the playback's endpoints started at prepare (lines 711 to 714), the debug message for a capture
  packet with an error status (lines 1335 to 1338); `sound/usb/card.h`, `MAX_URBS` 12 (line 8).
  https://github.com/torvalds/linux/blob/v7.0/sound/usb/endpoint.c ;
  https://github.com/torvalds/linux/blob/v7.0/sound/usb/pcm.c
- [U26] XMOS, lib_xua v3.5.1: `lib_xua/src/core/buffer/decouple/decouple.xc`, the packet and buffer sizes (lines 28
  to 58), the playback's prefill (lines 236 to 256), the end of a playback packet and the underflow (lines 618 to
  647), `SetupZerosSendBuffer` (lines 654 to 683), the playback packets taken in and short ones ignored (from line
  966), the capture's exit from underflow (lines 1044 to 1057); `lib_xua/src/core/buffer/decouple/get_adc_counts.c`,
  `GetADCCounts`; `lib_xua/src/core/buffer/ep/ep_buffer.xc`, the rate reset at a change of rate (lines 427 to 442):
  https://github.com/xmos/lib_xua/tree/v3.5.1/lib_xua/src/core/buffer . lib_xua v5.5.0: `lib_xua/api/xua_buffer.h`
  (lines 135 to 158), `lib_xua/src/core/buffer/decouple/decouple.xc` (`SetupZerosSendBuffer`, lines 643 and 644),
  `tests/xua_sim_tests/test_decouple_out_underflow/src/main.xc` (line 104): https://github.com/xmos/lib_xua/tree/v5.5.0 ;
  lib_xua change log, entries of versions 0.1.2, 3.3.0, 4.0.0 and 4.1.0:
  https://github.com/xmos/lib_xua/blob/v5.5.0/CHANGELOG.rst
- [FD1] Thesycon, TUSBAudio Driver for Windows, User Manual, version 5.0.0 of 4 December 2020: Section 1.2, page 9 (stereo and multi-channel configurations with as many channels as the device implements; the ASIO buffer depth set in the control panel; WDM sound devices configurable, an 8-channel unit for example as 7.1 or as four stereo devices); Section 1.3, page 11 (optional virtual channels, such as loopback channels, routed inside the driver); Section 2.2, page 15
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
- [FD9] Linux v7.0, `sound/usb/endpoint.c`: `snd_usb_queue_pending_output_urbs` (line 466); `snd_complete_urb` (line
  540), where the last completed transfer of an implicit-feedback playback notifies no xrun (lines 573 to 575); the
  transfers' flags, `URB_NO_TRANSFER_DMA_MAP` only, without `URB_ISO_ASAP` (lines 1258 and 1301).
  https://github.com/torvalds/linux/blob/v7.0/sound/usb/endpoint.c
- [FD10] Linux v7.0, `drivers/usb/host/xhci-ring.c`: the ring-underrun event, reported at debug level (line 2756);
  `xhci_get_isoc_frame_id` (line 3987), which moves a first transfer whose frame is out of range to the first valid
  frame plus one (line 4036); `xhci_queue_isoc_tx`, which writes a Frame ID into a transfer only without
  `URB_ISO_ASAP` and with the Contiguous Frame ID capability, and SIA otherwise (lines 4141 to 4147);
  `xhci_queue_isoc_tx_prepare` (line 4270), which continues a running ring at the next frame ID only with the
  capability (line 4309) and otherwise starts at the current microframe plus the scheduling threshold plus
  `XHCI_CFC_DELAY` (line 4321). `drivers/usb/host/xhci-caps.h`, line 78: `HCC_CFC`, bit 11 of HCCPARAMS1.
  https://github.com/torvalds/linux/blob/v7.0/drivers/usb/host/xhci-ring.c ;
  https://github.com/torvalds/linux/blob/v7.0/drivers/usb/host/xhci-caps.h
- [FD11] Public boot logs of Intel xHCI controllers with the line "hcc params 0x200077c1 hci version 0x100": an Arch
  Linux forum thread of October 2018 on a computer whose `lspci` names the controller at 00:14.0 "Intel Corporation
  200 Series PCH USB 3.0 xHCI Controller" (post 5; the log in post 10),
  https://bbs.archlinux.org/viewtopic.php?id=241473 ; and a Linux Mint forum thread of March 2026 on a MacBookPro14,1,
  whose boot log (post of 9 March 2026) shows the same value for the controller at 00:14.0 and, with hci version
  0x110, for a second controller at 07:00.0, https://forums.linuxmint.com/viewtopic.php?t=465296 .
- [FD12] Thesycon, TUSBAudio revision history, the vendor's file: V4.86.0 of 19 June 2020 (the ASIO position jumps forward after a drop-out, "so position always reflects device stream position"; after a drop-out, missed ASIO buffer-switch callbacks are skipped rather than issued in a loop to catch up).
  https://www.thesycon.de/usbaudio/TUSBAudio_history.txt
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
