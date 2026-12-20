### 110.18 The engine runs both streams on one ASIO driver with `--asio`, so that the slip test runs through ASIO unchanged

The user asked for the E2x2's slip test (`e2x2_frame_drops.md`, Section 5) through ASIO, ten openings of 500 s, and
for the existing test to be reused and extended rather than a new one written. The test drives the engine: it starts
the engine on the interface, plays the engine's tone and reads the engine's rings and counters
(`frontend/checks/loopback_slip_test.py`). The engine therefore got the smallest part of phase 4 (step 6 of Section
110.12), the ASIO stream of Section 110.17 as its two streams from the start, and the test one option that starts the
engine that way (branch commit d0f5acc0).

**The engine's option.** `engine --asio NAME [--asio-size N] [--rate HZ]` opens the ASIO stream before the streams
and runs both of the engine's streams on it, with every channel of the driver:

- The input's and the output's stream records describe the ASIO stream: its rate, its channels, the format the
  ingest takes, its buffer, and the name `ASIO: ` followed by the driver's own name. No WASAPI object stands behind
  them, so the slots, the generator and its commands, the live processing, the pass-through and the status take them
  as they take WASAPI streams. Closing such a record, reading its volume and listing its input controls do nothing.
- The input's ingest takes positions as exact, keeps every half and has no time rule (Section 110.17).
- Neither stream gets a thread. Once both slots are set, the driver starts, and its callback feeds the input and
  renders the output, the fast demodulators before the controller (D8).
- The main loop serves the driver's reset requests, by opening and starting the driver again with the same slots,
  which begin new sessions, and the driver's changes of its latencies, both on the control thread. It writes to the
  console, as they happen, the position's jumps, positions back, callbacks whose work took longer than a half, and
  the driver's resynchronisations and overloads.
- While the engine runs on ASIO, it refuses codes 60 and 64 and the codes that switch Windows' enhancements. Choosing
  ASIO from the pages, an ASIO mode in codes 60 and 64, and the device list's version 2 (D6, D7) remain phase 4's.
- At the stop, the driver stops before the pass-through's input is taken back, since the engine waits there for a
  render thread and the driver's callback is none, and the driver closes after the slots.

`interfaces.md`, Section 17, states the option. The builds with ASIO (debug, and release with FFTW) and without it
have 0 warnings, and a build without ASIO refuses the option.

**The slip test's option.** `loopback_slip_test.py --asio NAME [--asio-size N]` starts the engine with `--asio`
instead of the device options. Each opening's line records the driver and the size, and the analysis is the test's
own. A trial opening of 20 s, with buffers of 256 frames at 192 kHz, 1 kHz at −10 dBFS on outputs 1 to 3 and inputs 1
to 3 recorded, began 0.49 s after the streams started, found no event and lost no frame in reading. The digital loop
on input 3 returned the tone at −10.0 dBFS and the analog loop on inputs 1 and 2 at −43.7 dBFS
(`scripts_archive/asio_plan/slip_asio_trial_levels.py`).

**Ten openings of 500 s through ASIO: the frame drops remain, below the driver's callbacks.** With buffers of 256
frames at 192 kHz, the slip test's ten openings of 500 s ran without a jump of the ASIO position, a gap, an underrun
or a frame lost in reading, but five of them had an event that the test counts as a slip. Three were silences of 26
to 41 packets in the playback, which lengthen the loop by their length as Linux's slips of two packets do; three were
packets of zeros in the capture that shorten the loop by one packet, a kind that Linux showed once in all its runs.
None came in the first minute. The drops therefore lie below the driver's callbacks, as `e2x2_frame_drops.md`,
Section 10.7, expected, and that note's Section 12 analyses them (Table 27, Figure 16).
