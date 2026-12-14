## 71. Runs of exact zeros on a live input are flagged as a suspicion

Section 69 found two ways in which an interface changes the samples where the program cannot see it: a bad connection
that lost packets, and an interface (the E2x2) that inserted silence into its own playback. Where the inserted silence
comes back on a path that is digital from end to end (a digital loop, a digital input, or an interface that inserts
silence into its capture), it arrives as exact zeros. A live analog input of 24 bits never gives exact zeros, since its
noise fills every sample, so a run of them in a channel that carried signal is a cheap, general sign of such a fault on
any interface, with no pilot signal and no particular routing. The engine now looks for these runs on every input
channel and reports them; it flags them only, and leaves the samples and the measurement as they are. The slip test of
Section 70 counts slips over openings made for that purpose; this check watches every measurement.

### 71.1 The rule is more than 10 exact zeros after a non-zero sample

A channel's samples are counted from its first non-zero sample on; a run of exact zeros (a sample equal to 0.0) that
grows longer than 10 frames is reported (Figure 171). The rule has no level threshold: whether the channel carries
"real signal" is decided by its having given a non-zero sample before the run. Zeros that the engine writes itself
(the zeros of a gap it fills, a packet the driver marks as silent) and a new session send every channel back to
waiting for signal, since those are reported as gaps and silent packets already. The minimum length was the user's
choice among the cases of Table 137; its last column is the one case in which the rule can fire without a fault, an idle
16-bit input, worked out in Section 71.3.

*Table 137. The shortest run of exact zeros reported, its cases and their consequences; more than 10 was chosen. A USB
packet holds 5 or 6 frames at 44.1 kHz, 6 at 48 kHz, 11 or 12 at 88.2 kHz, 12 at 96 kHz and 24 at 192 kHz (Eq. 253).
The last column is Eq. (257) with the run's length in place of 11.*

| Shortest run reported | What it catches | What it lets pass | Chance runs on an idle 16-bit input at 48 kHz, noise of 1 and of 2 steps |
|---|---|---|---|
| 2 frames | Every insertion longer than one sample | Single zeros | 4300 and 1500 a second |
| 4 frames | One packet at every rate | Insertions shorter than one packet | 640 and 59 a second |
| 8 frames | One packet at 88.2 kHz and above, two at every rate | One packet at 44.1 and 48 kHz | 14 a second and 320 an hour |
| More than 10 (chosen) | One packet at 88.2 kHz and above, two at every rate (11 or 12 frames at 44.1 and 48 kHz) | One packet at 44.1 and 48 kHz | 0.77 a second and 2.5 an hour |

A channel that only ever carries digital silence, such as a digital loop whose output plays nothing or a digital input
with nothing connected, never gives a non-zero sample and so is never counted. A channel that stops carrying signal (a
generator switched off on a digital loop, or an input that its interface mutes digitally) is reported once when its
silence passes 10 frames; the rule takes that as part of the suspicion.

![Figure 171](figures/framework_zero_runs.png)

*Figure 171. The states of the check on one input channel: waiting for a non-zero sample, armed, a run of exact zeros
counted, reported when it passes 10 frames (an event with arg1 0) and again with its length when it ends; a non-zero
sample before the 11th zero ends a run unreported, and the zeros the ingest writes itself, or a new session, send the
channel back to waiting. Drawing: `scripts_archive/e2x2_rate/fig_zero_runs.py`.*

### 71.2 The engine reports each run twice; the gateway counts them for the input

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

### 71.3 Checks, a live test on the E2x2, and the rule's limits

`engine/diagnostics/core_checks` feeds the ingest a sine on one channel and silence on the other, with runs of exact
zeros put in, and checks that a run of 48 frames across two packets and one of 11 frames are reported twice each, with
their first frame, channel and length, and that a run of exactly 10 frames, the silent channel, and zeros next to a
silent packet are not. `gateway/checks/gen_check` (part 7) checks the gateway's count: the events of the input slot
alone, a new count with another generation, the state's `counters.zero_runs` and `zero_run_last`, and the counters'
reset, and `gateway/checks/main_check` the status's detail; `frontend/checks/page_logic_check.js` checks the Input
panel's line, its colour, its tooltip and its ×, and `frontend/checks/header_check.js` that the header's Clear shows
with the status, leaves the summary's colour alone and resets both streams' counters.

The engine was then opened five times on the E2x2 at 192 kHz on the Linux machine with `e2x2_chop_probe.py`
(Section 69.1): a 1 kHz tone at $-10$ dBFS on output 1, cabled back to inputs 1 and 2, and on output 3, which the device
loops back digitally to input 3, recorded for 33 s from about 1.85 s after the streams opened and analysed with
`e2x2_chop_analyse.py` (Table 138). The E2x2 slipped in openings 1 and 5. The engine reported both slips on input 3, at
the frame where the probe found the run of exact zeros in its own copy of the samples and with the same length: 48
frames (two packets of 24) and 47 frames (packets of 23 and 24). The phase on all three inputs stepped lastingly by as
many frames, while the streams' other counters (gaps, discontinuities, position corrections, timestamp errors, silent,
repeated and refused packets, time mismatches) stayed at 0. The engine reported nothing else: nothing in the three
openings without a slip; nothing on inputs 1 and 2, where both slips came back through the converters as two cycles
with the amplitude down to 0.76 and 0.90 of its median and no exact zeros; and nothing on inputs 4 to 6, whose digital
loops carried silence from the start and so were never counted. The slips came 26.29 s and 3.67 s after the streams
opened; Section 69.5 found four of five at 23 to 27 s and one at 3.6 s, and the slip test's first trial one at
1.54 s (Section 70.1). The probe's report files of these openings were
removed from the measuring machine before they were copied; `research_records/e2x2_link/zero_runs/live_openings.txt`
keeps the console output of the five openings, the five analyses and the engine's events and counters as read from
the reports.

*Table 138. The five openings of the live test: the engine's events 25 (the input, the event's frame counted from the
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
2 as a 250 µs dropout with noise, not as exact zeros (Section 69.3, and Table 138 again), so a slip in a purely analog
loop is not seen by this check. A pilot on a digital loop channel would see every slip but works only on interfaces
that have one, and was left out (the user's choice); a lock-in phase step and a closing pilot of the stepped FRA remain
possible ways to see a slip in an analog loop during a measurement, and are not built; the slip test of Section 70
sees such slips in its own openings as lasting phase steps.

An idle input of a 16-bit capture is the other limit: there the rule can raise a suspicion without a fault. The engine
accepts 16-bit samples on both platforms (`FMT_I16` in `engine/src/sample.cpp`), whose step $q$ is $2^{-15}$ of full
scale, $-90.3$ dB. Take white, zero-mean noise of standard deviation $\sigma$ at the converter's output and no signal.
A sample is coded as zero when the noise lies within half a step of zero, which happens with the probability

$$
p_0 = \mathrm{erf}\left(\frac{q}{2\sqrt{2}\,\sigma}\right) \tag{256}
$$

and a run of more than 10 zeros begins after a non-zero sample at the rate

$$
r = f_s\,(1 - p_0)\,p_0^{11} \tag{257}
$$

where $f_s$ is the sample rate. At $f_s = 48$ kHz, noise of one step ($\sigma = q$, an rms of $-90.3$ dB of full scale)
gives $p_0 = \mathrm{erf}(0.354) = 0.383$ and

$$
r = 48\,000\ \mathrm{s^{-1}} \times 0.617 \times 0.383^{11} = 0.77\ \mathrm{s^{-1}},
$$

two steps ($-84.3$ dB) give $p_0 = \mathrm{erf}(0.177) = 0.197$ and $r = 6.8 \times 10^{-4}\ \mathrm{s^{-1}}$, 2.5 an
hour, and four steps ($-78.3$ dB) give $p_0 = 0.0995$ and $r = 1.5 \times 10^{-3}$ an hour. A DC offset of a few steps
at the converter's output would remove these runs, but most converters filter their offset away. The step of a 24-bit
capture is $2^{-23}$ of full scale, $-138.5$ dB, so a converter's noise near $-110$ dB covers about 27 steps
($p_0 = 0.0148$), and Eq. (257) gives $5 \times 10^{-12}$ an hour even at 192 kHz; a floating-point capture carries the
converter's 24 bits. The premise of the rule, that an interface does not give runs of exact zeros, thus holds for
24-bit and floating-point captures but not for a 16-bit capture of an input whose noise is below about two steps, such
as an idle input at low gain. Whether to leave this as it is, to ask for a longer run with 16-bit samples, or to leave
16-bit captures out of the check is the user's choice; the rule is built as chosen, for every format.
