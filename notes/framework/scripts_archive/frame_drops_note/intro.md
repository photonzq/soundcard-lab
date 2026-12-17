# The E2x2's frame drops: two USB packets of silence in its playback, and what carries over to Windows

## 1. The interface inserts silence into its playback, mostly under Linux, and starting the playback first stops it

Several of the program's measurements rely on a fixed alignment between the output's frames and the input's: a
single-channel frequency response, the lock-in's phase, and the offset that the FRA and the scope's generator trigger
share (`framework_plan.md`, Sections 24.5 and 24.6). On the Topping E2x2 that alignment slips. The interface inserts two
USB packets of silence into its playback, 48 frames or 250 µs at 192 kHz, and every later output frame reaches the
converters that much later. At 1 kHz the lock-in's phase then steps by 90°. This note gathers the investigation of
these frame drops, which the plan held in its Sections 65.4 and 65.5, 67, 69, 70, 72, 74, 75 and 77. Section 10 asks
whether the findings carry over to Windows, where such drops happen more rarely but do happen.

The investigation established the following:

- **The silence is inserted inside the device.** On the USB wire the host's playback packets ran on unbroken through a
  slip (Section 4.5), and in the slip test the device's digital loop of the playback showed a run of exact zeros as
  long as each slip (Section 5.4). A host that fell behind would have left out at least ten packets, not two
  (Section 8.3).
- **Two packets follow from the firmware's playback buffer.** XMOS's reference firmware, which the E2x2 runs with its
  names changed (Section 8.11), keeps about one packet of margin in its playback FIFO and, after an underflow, plays
  silence until it holds one packet of the largest size again: two packets of 24 frames at 192 kHz (Section 8.4,
  Eq. 7).
- **Under Linux the slips follow the stream's start.** In openings of 100 s, 20 of 23 slipped, most of them within 2 s
  of the streams starting (Section 5.4). The later slips come on a lattice of 11.5 s counted from the streams' start
  (Section 7.2) and thin out with a time constant of 6 to 7 minutes (Sections 7.7 to 7.9). A record of two hours,
  most likely started from the pages, held none (Sections 3 and 7.5), and the external power supply made no
  difference (Section 5.4).
- **Under Windows they are rare and look different.** The same test found a step in 3 of 33 openings, none within the
  first 2 s, even when every opening started the device afresh; two of the three steps shortened the loop instead of
  lengthening it (Section 6).
- **Under Linux, starting the playback first stops them.** The Linux driver's `playback_first` quirk flag, which
  submits the playback's transfers without waiting for the capture's first packets, removed every playback slip: none in
  8 openings of 500 s and none in 14 openings of 1200 s, 4.7 h (Sections 8.11 and 8.16), while the control without the
  flag slipped in all 8 of its openings (Section 8.12). The engine starting the capture first did not help (Section
  8.13). The flag changes only how the playback begins (Section 8.14).
- **The program now flags what it cannot prevent.** The engine reports runs of exact zeros on a live input, the trace
  that inserted silence leaves on a digital path (Section 9). The flag's long run had one event of that new kind, a
  capture packet of zeros (Section 8.16).
- **What carries over to Windows is the device's part.** The FIFO's refill and its length are the firmware's and the
  same under any host; by XMOS's reference firmware, whose prefill is sized from 192 kHz, a packet may come four times
  as late at 44.1 or 48 kHz as at 192 kHz before the device inserts anything, and the silence then lasts five packets
  (Section 10.1). Delays in the host's software reach the device only as gaps of whole frames, under either system
  (Section 10.2). The trigger found under Linux, the way the driver starts the two streams, showed no sign under
  Windows, where none of the three steps had the device's size and the drops most likely come from the host's side
  (Sections 10.3 and 10.4).

Sections 2 to 9 are the plan's sections, moved here whole, with their own text, dates and records. Their headings
keep the plan's order, and Section 2 holds the two subsections of the plan's Section 65 that found the first slips.
This note numbers its sections, equations, tables and figures on its own; a reference to `framework_plan.md`,
`interfaces.md` or `gain_stability.md` names that note's own section, equation or table. Each moved section of the plan
keeps its heading there, with a line naming its section here and the numbers that its equations, tables and figures
have in this note, so that references from other notes and from the code still resolve. The scripts stay in
`scripts_archive/e2x2_rate/` and the records in `research_records/e2x2_link/`.
