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
4. Openings with larger buffers, 2048 frames for example, would show whether a deeper queue absorbs the playback's
   silences, if they come from transfers that reach the device late.
5. A USB record around an event (Sections 8.15 and 11.5) would show which direction lost what in the capture-path
   events.
