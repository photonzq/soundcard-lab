### 110.21 Each drop and each run of zeros on the engine's console, with when it happened

The user asked that every dropped segment and every run of exact zeros be printed to the engine's console, on ASIO and
on the original Windows interface alike, "with the best effort time stamp to allow pin point the time". Until now the
console had only the input's counts ("input warnings: gaps=… repeated=… time_mismatches=…", written with the moment
the count was seen), the ASIO stream's counts, and nothing for the runs of zeros, which only the gateway counted
(interfaces.md, Section 34.2).

**What the engine writes.** Its main loop reads the control ring's events as they come, every pass of 2 to 5 ms, and
writes a line for each event that says frames were lost, dropped or skipped, in either direction: a gap filled with
zeros, a gap too long that starts a new session, the device's position going back, a packet dropped by the time rule,
refused, or dropped as a repeat, the driver's discontinuity mark, and the output's underrun, which on an ASIO driver
is also how a jump of the driver's position shows on the output (`output_skip`). It writes a line for each run of
exact zeros on the input (Section 77): one when the run passes 10 frames and one with its length when it ends. Each
line gives the moment the event happened as the local time of day to the millisecond, and the frame's index in the
stream's ring, which a recording of the stream keeps; interfaces.md, Section 34.6, lists the lines.

**Where the moment comes from.** An event carries the frame's index in the stream's ring and, except for the runs of
zeros, the packet's time stamp. The engine takes the frame's time from the stream's block records
(`blocks_time_of`, in `block_log.h`): the time stamp of the packet that holds the frame, moved by the frames before it
at the nominal rate, or for a frame that no packet holds (the first frame of a gap) the nearer packet's stamp moved to
it. A gap's record and a dropped packet's record count for nothing, since the one has no stamp and the other carries
the stamp the time rule doubted. On WASAPI and ALSA the stamps are the packets' own positions in time; on an ASIO
driver they are the callbacks' times smoothed by the delay-locked loop of design C (Section 110.20). Only if no record
holds a stamp does the engine take the event's own stamp, and only if that too is missing the moment the line is
written, which the line then says. The moment, in the packets' clock (the performance counter on Windows,
CLOCK_MONOTONIC on Linux), becomes a time of day through the two clocks read together:
$t_\text{local} = t_\text{UTC, now} - (t_\text{mono, now} - t_\text{mono, event})$, converted to local time by the
time zone's rule for that moment (`plat_local_clock`).

How close that is depends on the stamps, not on the console: a WASAPI packet's stamp is the moment its first frame was
captured, as the driver gives it; an ASIO callback's smoothed time scatters by about 21.6 µs rms in the core's check
(Section 110.20); and the nominal rate moves the moment from the stamped frame to the event's frame with an error of
the two clocks' relative difference, some tens of parts per million, times that distance: under a microsecond within
a packet of 10 ms, and $50 \times 10^{-6} \times 1\ \text{s} = 50$ µs for a frame in the middle of a gap of 2 s, the
longest gap the ingest fills (`gap_max_seconds`).

**How much it writes.** A run that starts at one frame on several channels is one line ("all 6 channels"); the
driver's discontinuity mark on the packet right after a gap adds no line of its own. At most 20 lines a second are
written, the rest counted in a line of their own when the second ends, so that a stream that fails continuously
cannot flood the console or slow the main loop. Events that the ring overwrote before the console read them are
counted too. The line with the input's counts stays.

**Checks.** `core_checks` gained eight checks of `blocks_time_of`. From three packets with 50 frames lost between the
second and the third, a frame inside a packet, the gap's first frame, a frame in the gap nearer the packet after it and
a frame after the last packet each get their own time within 100 ns, the stamps being rounded to 100 ns; records
without a stamp give 0, a dropped packet's record is passed over, and no rate gives 0. The shared checkout held
another session's work in progress, so the change was checked on an export of main with the change laid over it:
`build.ps1 -Asio on -RunChecks` compiled it with no warning and passed the 11 engine diagnostics, the 40 gateway check
programs and the 29 page checks, and `build.sh --run-checks` on Linux did the same, with no warning, in 286 s.

`event_console_live_check.py` (new) ran the E2x2's digital loop at 192 kHz, and its 13 checks passed. Through WASAPI
(exclusive, timer-driven), stopping the tone on Playback 3/4 gave one line for both loop channels, "all 2 channels
exactly zero from 19:37:56.572, longer than 10 frames so far (frame 507740)", whose time lay 0.124 s after the stop was
sent, within the loop's delay through buffers of 200 ms, and one line with the run's length, 1.490 s against the
1.508 s for which the tone was off. On the ASIO driver at 256 frames, output 3 to input 3 gave the lines for "channel
3", 0.015 s after the stop (the tone's ramp of 10 ms, the loop of about 6 ms and the command's way through the
gateway), and a length of 1.497 s against 1.507 s. No gap, dropped packet or underrun can be made on demand, so their
lines were not seen live; they pass through the same reading, timing and limit as the runs of zeros.
