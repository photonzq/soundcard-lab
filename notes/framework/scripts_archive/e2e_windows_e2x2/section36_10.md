### 36.10 The live suite through a cable loop on the E2x2 at 192 kHz, and the checks that assumed 48 kHz

The live checks had passed through the built-in speaker and microphone at 48 kHz, the rate their fixed values assume
(Sections 36.8 and 36.9). With the E2x2's output 1 cabled to its inputs, the user asked for the checks and the
end-to-end tests to run through that loop, not sure how good it still was. The live checks start the engine in
shared mode (`--capture-shared --render-shared`) on Windows' default devices, and the user made the E2x2's
"Playback 1/2" the default output, beside its "Analog 1/2", the default input. Windows runs both at the E2x2's shared
mix format of 192 kHz and two channels, so every check ran at four times the rate it had been written at.

**The loop, measured first.** `scripts_archive/e2e_windows_e2x2/loop_probe.py` starts the engine and the gateway as the
checks do, plays a 1 kHz tone at $-30$ dBFS on each output alone, and reads each input's level at 1 kHz from the
spectrum (flat top, 8192 points). Output 1 reached input 1 at $-32.1$ dBFS, a loop gain of $-2.1$ dB, 88.7 dB over the
$-120.8$ dBFS that input reads at 1 kHz with no tone, and input 2 at $-46.8$ dBFS, a gain of $-16.8$ dB, 86.2 dB over
its $-133.0$ dBFS with no tone. Output 2 reached neither input. The cable therefore runs from output 1 to input 1
and, split, to input 2, as `gateway/tools/live_suite.py` asks (a loop gain of at least $-40$ dB at 1 kHz that does
not clip the inputs); output 2 is not cabled, and the suite asks for no cable from it.

**The first run and the faults of the checks.** `end_to_end_check.py` ran alone first, as a test of the link, and was
fixed as items 1 and 2 below say. The whole suite then ran on commit `210a0718` with that fix, in 406 s, each check
with its own engine, and 15 of the 19 checks passed. Five faults of the checks, none of the program, came to light at
a rate the checks had not met before:

1. `end_to_end_check.py` waited for a scope frame of 480 values, 10 ms at 48 kHz. At 192 kHz the frame holds 1920,
   and the wait ended with "scope frame" timed out. The check now waits for 10 ms at the input's rate.
2. The same check expected a spectrogram row every hop of 512 frames. The gateway combines
   $a=\lceil (f_s/512)/r_\mathrm{max}\rceil$ hops into one row, so that the rows stay at or under the row limit
   $r_\mathrm{max}$, 100 a second by default (Section 156.7). At 48 kHz $a=1$ and the rows come 93.75 times a second,
   so the check had never met the limit; at 192 kHz $a=\lceil 375/100\rceil=4$, a row every 10.67 ms, where the check
   expected 2.67 ms and 375 rows a second. The check now takes $a$ from the row limit in the page's state.
3. `calibration_end_to_end_check.py` judged, as a check, whether the equaliser it designs itself has as many biquad
   sections as the gateway's, though its description calls that comparison information only: the gateway designs its
   own equaliser, which differs from the check's at the rounding level (Section 36.7). At 192 kHz the check designed 6
   sections and the gateway 5. Everything judged passed: the gateway's 5 sections meet the curve within 0.090 dB, and
   the engine's equaliser, measured from the rings in 28 third-octave bands, lies within 0.05 dB of the one designed
   in the check, against a tolerance of 0.21 dB. The count is now printed as information.
4. `fra_live_check.py` expected the swept sine's impulse to begin $b=\max(0.1\ \mathrm{s},\ L\ln 6)$ ahead of the
   origin (Section 46, Eq. 171, with $K=5$). The engine keeps at most 524288 frames of impulse
   (`kImpulseMaxFrames`), and `sweep_harmonics_before` in `engine/src/fra_run.cpp` gives the frames ahead of the
   origin only what the frames after it leave. At 192 kHz, with $L=0.43$ s, $L\ln 6$ comes to 147928 frames, while the
   384000 frames after the origin (the delay search's window and the 1 s tail) leave 140288. The engine kept 140288,
   as designed, and the check now expects the smaller of the two. At 48 kHz the bound is not reached.
5. The same check reads the room's noise at each stepped frequency as the median of the bins within 5 % of it. At
   192 kHz a bin of 8192 points is 23.4 Hz wide, so at 100 Hz the window of $\pm 5$ Hz held no bin: the printed noise
   was "nan" and NumPy warned of the mean of an empty slice. No check used that value, since the margins are judged
   from 300 Hz to 5 kHz, but the window now reaches at least 1.5 bins either side of the frequency, three or four bins.

The two other failures were of another kind. `meters_live_check.py` and `histogram_live_check.py`, which ran one
after the other, found no tone on input 1: the levels rose 0.05 dB over the room's where the tone raises them by some
86 dB, and the samples' crest factor (4.8, where a sine gives 1.4) and their kurtosis were those of the room's noise.
Run again after the suite, each on its own, both passed, the meters with the tone at $-18.1$ dBFS, 86.3 dB over the
room.

**The run after the fixes.** With the three checks fixed, the whole suite ran again on the same commit in 405 s, and
all 19 checks passed, `meters_live_check.py` and `histogram_live_check.py` among them: the missing tone did not come
back. Its cause is not known. Each check starts an engine of its own, and the FRA check, two places before them in the
first run, had heard its tone through the same loop; the failure is recorded here so that a recurrence can be compared
with it.

**The user's data folder.** Before the runs its 25 entries were recorded, the names, sizes and times but not the
contents, and after every run they were the same (Section 185.18). Each check kept its files in a folder of its own,
and no check's engine, gateway or recorder was left running.

**A live check stopped by force keeps its folder.** A live check's temporary data folder (`gateway_data_dir()` in
`frontend/checks/gateway_cmd.py`) is removed by the check's exit handler, which does not run when the check's process
is ended from outside. An earlier start of the suite, stopped by force during its second check, left that check's
folder, empty, in the system's temporary folder; it was removed by hand. The check programs' folders carry their
process's number, and the next check program removes them once that process has ended (Section 185.18). The live
checks' folders end in letters instead, and nothing removes them. Two cases are open to the user: such folders are
left to the system's cleaning of its temporary folder, as now; or each live check removes, as it starts, the live
checks' folders whose check and gateway have both ended, which needs the two processes' numbers kept with each folder.
