"""interfaces.md and preset_file_format.md for the FRA's external mode as built (framework_plan.md, Section 176.11).

One-off edit, run from the repository's root: Section 13.14 (new) after 13.13; command 70's and 73's rows; the
External trigger's paragraph and the cross-spectral estimator's sentence in Section 13; the fra_outputs message and
Section 8.5's mask; the results header's layout version, slot count and kinds; Section 13.5's status kind; and the
preset file format's FRA outputs and fields. Each replacement must match exactly once; the files keep their own line
endings.
"""
from pathlib import Path


def edit(path, pairs):
    p = Path(path)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = t.count(old)
        assert n == 1, (path, n, old[:90])
        t = t.replace(old, new)
    if crlf:
        t = t.replace("\n", "\r\n")
    p.write_bytes(t.encode("utf-8"))
    print("edited", path)


S1314 = r"""
### 13.14 The external mode: the two inputs averaged per FFT bin with no stimulus played

The program plays nothing and divides the two inputs per FFT bin, for a device excited by something else: a shaker on
another generator, the device's own operation, an impact hammer (framework_plan.md, Section 176; the user's choices in
176.8 and 176.10; as built, 176.11). It has two forms, and both write the results slot `xresponse` below.

**Running free.** The Stepped sine with no output ticked, the shared mask `fra_out.outputs` 0 (Section 8.5), starts
command 70 with bit 17 of `iargs[1]` set, the outputs mask in bits 32 to 63 empty (else "Outputs given for a run
without outputs."), and in `args[6]` the delay of the response behind the reference, in seconds. `fra_start_free`
(`engine/src/fra_run.cpp`) needs a reference input, the signal that excites the device. Its segment is the power of two
of frames at or above the minimum dwell times the rate, at most $2^{18}$ frames; the segments are Hann-weighted, half a
segment apart and their means removed, and averaged linearly until the run is stopped. A delay line holds the
reference back by the delay's whole frames, and `xspec_response` removes the rest of a frame as a phase. A reader of the
FRA's own (`engine/src/stream_reader.h`) takes the input ring's pieces of continuous data in the FRA's thread. A piece
after a break (a gap, a discontinuity, a new session or frames missed) drops the segment being filled, and a segment in
which either input reaches 0.999 FS is left out. Frames missed and an input that delivers nothing go to the engine's
console. A stop (Cancel, the urgent stop or a stream closing) completes the run with the average so far, "Averaging
stopped."; an input that delivers nothing for 3 s fails it, "The input stopped: the average so far is kept.", the
average kept. The start replies "Averaging the inputs."; the status stays measuring, its `done` counting the segments
averaged and its `total` 0, since the run has no end. The refusals, each at most 63 characters: "No output ticked:
choose a reference input.", "Minimum dwell: above 0 ms.", "Dwell too long: segments hold at most 262144 frames.",
"No FFT bin between Start and Stop: lengthen the dwell.", "Delay: from 0 to below a segment's length." and "No memory
for the segments.", besides the band's and the inputs' refusals that every method has.

**A record per hit.** The External trigger (command 73, excitation 6) takes in bits 37 to 52 of `iargs[0]` the hits
to average, 0 or 1 being the single hit and its impulse as before, which a gateway that does not know the field sends.
For more than one hit, `args[7]`, the sequence order of the other excitations, is the time constant $\tau_w$ in seconds
of the exponential window on the response, 0 for none. `start_hits` needs a reference input, the force ("Averaging
hits needs a reference input."), a record of at most $2^{18}$ frames ("Decay tail too long to average hits.") and
$\tau_w \ge 0$ ("Window time constant: 0 s or more."). The trigger is the reference input's crossing of the Trigger
level, armed by a frame on the other side first. Each record runs from 0.1 s before the crossing to the Decay tail
after it. Each input's offset, the mean of the first half of that lead, is removed. The force takes the force window,
1 over the pulse with half-cosine edges and 0 beyond, and the response $e^{-t/\tau_w}$ from the crossing on
(framework_plan.md, Section 176.11, gives the force window's rule). The record is padded with zeros to the power of two
at or above its frames and averaged as one segment. A record that cannot be read, that reaches 0.999 FS or that holds a
second hit, the force at the Trigger level again after its window, is left out and counted; a gap in the trigger input
is stepped over, and the trigger is armed again after each record. The status is aligning while the run waits for a
hit and measuring while it records one; its `done` counts the hits averaged and its `total` is the hits asked for. The
run completes at that count, "Measurement complete."; a stop keeps the hits so far, "Averaging stopped." (cancelled
when there is none); and no hit within the Trigger timeout, which counts from the start and from each hit, fails it,
"Trigger timed out: the hits so far are kept." or, with none, "External trigger timed out.". The window adds
$1/\tau_w$ to every mode's decay rate (Herlufsen, pp. 52 and 53; plan Eq. 577), which the result reports.

**The slot.** Slot 14, `xresponse`, kind `RES_XRESPONSE` = 15 (results layout version 18), has room for 7 rows of
$2^{17} + 1$ float32 values, every bin up to the Nyquist frequency of the longest segment. A result holds one value per
FFT bin from Start to Stop in each row: the bin's frequency (Hz), H1's gain (dB) and wrapped phase (degrees), H2's gain
and phase, the coherence, and the SNR of the average in dB, $10\log_{10}$ of $M\gamma^2/(1 - \gamma^2)$ (plan Eq. 575)
with $M$ the equivalent count of segments (Eq. 578), bounded to −30 and 200 dB as the stepped sine's SNR row is. The
coherence and the SNR are NaN until two segments are averaged, since one segment's coherence is 1 whatever the
signals; H1 and H2 are NaN where an input has no power. The worker writes the slot about every 0.25 s while anything
changed (running free) or after each hit, and its last result before the run's state changes; the command thread
writes nothing there. The flags are `RESF_PARTIAL` while the run goes and after a failure, `RESF_COMPLETE` after a
completion, and `RESF_FILTERED` on the filtered input. The buffer header gives the bins' frequencies (`x0`, `dx`),
`segments`, `nfft`, `hop`, `window` (Hann running free; rectangular per hit, the records having windows of their own),
`equivalent_segments`, and in `first_index` and `end_index` the response's frames averaged. `XResponseResultInfo` at
byte 152, 104 bytes: `run_id`, `segments`, `rejected`, `breaks`, `missed`, `equivalent`, `delay_frames`, `tau_w_s`,
`nfft`, `hop`, `mode` (1 running free, 2 a record per hit), `response_channel`, `reference_channel`, `first_bin`,
`hits`, `low_hz`, `high_hz` and `reserved`; `engine/src/results_layout.h` says what each holds.

**The gateway.** A start with no output ticked, the shared mask 0 or `outputs` 0 with that mask, goes as follows: the
Stepped sine as command 70 with bit 17 and `delay_s` (s; absent, 0) in `args[6]`; the External trigger as before,
with `hits` (1 to 65535; absent, 1) and `tau_w_s` (s; absent, 0); any other stimulus of the Impulse response is refused
with "No output is ticked: use the Stepped sine or External trigger.". No automatic level or refinement goes with a
free run. The `fra_outputs` message takes the mask 0, and a preset keeps it as an empty list. The gateway reads the
slot `xresponse` at every poll and sends it as a `fra_result` of `method` "stepped", with the fifteen rows of a
two-input stepped run (the slot's seven in rows 0 to 5 and 10, the others `null`), `output` −1, `level_dbfs` `null`,
`dwell_ms` the segment's or the record's length, `filtered`, `partial` while it is, and `external`: `{mode, segments,
equivalent, rejected, breaks, missed, nfft, hop, bin_hz, delay_s, tau_w_s, hits, low_hz, high_hz}`. The input filters'
and the calibration's corrections apply as to a stepped table. A partial result goes out at most every 2.5e-4 s per
bin, as a large stepped table does; a run's last result always. A `fra_status` of a run started as external, or whose
result names it, carries `kind: "external"`. The FRA form kept by the gateway holds `delay_ms`, `hits` and `tau_w_s`.

**The page.** Every output box of the FRA page may be unticked; with none ticked, a line says so, the fields that act on
a stimulus go (Stimulus peak, Settle, Log-spaced points, Automatic refinement and level, Align time and Align delay)
and the Delay (ms) field comes; Run needs two inputs. The External trigger has Hits averaged and Window time constant
(s). An external result is drawn as lines without markers, and the result bar names its counts. The curve fit's table
of a measurement averaged over hits with the window adds "Q, window out", each root's Q with $1/(2\pi\tau_w)$ added to
its real part. The generator page's row of the FRA stimulus may be left with no output.

Checks: `engine/diagnostics/dsp_checks.cpp` (the equivalent count against Eq. 578 over runs, breaks and overloaded
segments; a free run on an in-memory stream: H1 and H2 of $0.5\,x[n - 37]$ with the delay given in seconds, a gap and
an overload, noise against Eq. 575, a stalled input and the refusals; a simulated hammer on one mode, H1 against the
mode with its decay rate raised by $1/\tau_w$ and the rate read from H1's half-power width, Eq. 577, a second hit and
an overload left out, a stop, a timeout and the refusals); `frontend/checks/layout_check.py` (the struct and the
constants); `gateway/checks/fra_check.cpp` (the commands with no output, the result's fifteen rows and counts, the
status kind); `gateway/checks/preset_check.cpp` (an empty FRA output list); `gateway/checks/gen_check.cpp` (its
replayed trace sends a `fra_outputs` without a mask where it sent 0); `frontend/checks/fra_page_check.js` and
`generator_page_check.js`.
"""

edit("notes/framework/interfaces.md", [
    ("| `fra_outputs` | `mask`: the outputs the frequency-response excitation plays on (bit $c$ = output $c+1$; 0 is "
     "ignored). Section 8.5 |",
     "| `fra_outputs` | `mask`: the outputs the frequency-response excitation plays on (bit $c$ = output $c+1$; 0: no "
     "output, the FRA's external mode, Section 13.14; a message without `mask` changes nothing). Section 8.5 |"),
    ("  `{type: \"fra_outputs\", mask}` sets it (the generator page's crossings of the excitation's row, the FRA page's "
     "boxes),\n  and an FRA start with `outputs` sets it too.",
     "  `{type: \"fra_outputs\", mask}` sets it (the generator page's crossings of the excitation's row, the FRA page's "
     "boxes),\n  and an FRA start with `outputs` sets it too. A mask of 0, no output ticked, is the FRA's external mode\n"
     "  (Section 13.14), and a preset keeps it as an empty list."),
    ("version 17 gave the `fra` slot two rows more, the gain and phase of $H_\\mathrm{r}$, Section 13.13). The current "
     "version is 17 |",
     "version 17 gave the `fra` slot two rows more, the gain and phase of $H_\\mathrm{r}$, Section 13.13; version 18 "
     "added slot 14, `xresponse`, after the others, the FRA's external mode, Section 13.14). The current version is 18 |"),
    ("| 64 | `slots` | 13 × 64 bytes (`kMaxResultSlots`) | The slot directory below |",
     "| 64 | `slots` | 15 × 64 bytes (`kMaxResultSlots`) | The slot directory below |"),
    ("12 the recording trigger (Section 15.6), 13 the zoom spectrum (Section 40.1) |",
     "12 the recording trigger (Section 15.6), 13 the zoom spectrum (Section 40.1), 14 the correlation page's averager "
     "(Section 41), 15 the FRA's external mode (Section 13.14) |"),
    ("| 70, start | `args`: start and stop frequency (Hz), level (dBFS), settle and minimum dwell (s), normalize (0 or "
     "1). `iargs`: logarithmic point count (2 or more, no upper limit: framework_plan.md, Section 57), zero-based output, "
     "response and reference channels (reference −1 uses the generator). Returns run ID and actual step count. |",
     "| 70, start | `args`: start and stop frequency (Hz), level (dBFS), settle and minimum dwell (s), normalize (0 or "
     "1), and with bit 17 of `iargs[1]` the delay of the response behind the reference (s) in `args[6]`. `iargs`: "
     "logarithmic point count (2 or more, no upper limit: framework_plan.md, Section 57), zero-based output, response "
     "and reference channels (reference −1 uses the generator); bit 17 of `iargs[1]`, no output, starts the external "
     "mode running free (Section 13.14). Returns run ID and actual step count (0 running free). |"),
    ("then the three channel selectors used by command 70. |",
     "then the three channel selectors used by command 70. For the external trigger, bits 37 to 52 of `iargs[0]` are the "
     "hits to average (0 or 1: a single hit) and, for more than one hit, `args[7]` is the window's time constant on the "
     "response (s) in place of the order (Section 13.14). |"),
    ("External mode uses the recorded reference as the trigger input in two-channel mode and the response input in\n"
     "single-channel mode. It stores the triggered waveform directly for a single-channel external pulse measurement.",
     "External mode uses the recorded reference as the trigger input in two-channel mode and the response input in\n"
     "single-channel mode. It stores the triggered waveform directly for a single-channel external pulse measurement.\n"
     "With more than one hit asked for, it averages the hits per FFT bin instead (Section 13.14)."),
    ("The broadband cross-spectral estimator in `xspectrum.h` is available to later modes.",
     "The broadband cross-spectral estimator in `xspectrum.h` serves the external mode (Section 13.14)."),
    ("`fra` view when it changed, and to a new subscriber. A `fra_status` of a run with a total of 0 carries\n"
     "`kind: \"align\"`.",
     "`fra` view when it changed, and to a new subscriber. A `fra_status` of a run with a total of 0 carries\n"
     "`kind: \"align\"`, except a free run of the external mode, whose total is 0 as well and which carries\n"
     "`kind: \"external\"` (Section 13.14)."),
    ("(rows 13 and 14 corrected exactly as H1's); `frontend/checks/fra_page_check.js` (the cursor, the magnitude "
     "picture's\nShown line, the CSV and the 1k Norm switch).\n",
     "(rows 13 and 14 corrected exactly as H1's); `frontend/checks/fra_page_check.js` (the cursor, the magnitude "
     "picture's\nShown line, the CSV and the 1k Norm switch).\n" + S1314),
])

edit("notes/framework/preset_file_format.md", [
    ("| `fra_outputs` | The outputs the FRA's stimulus plays on, a list or `\"all\"` |",
     "| `fra_outputs` | The outputs the FRA's stimulus plays on, a list or `\"all\"`; an empty list for none, the FRA's "
     "external mode (interfaces.md, Section 13.14) |"),
    ("| `outputs` | The stimulus's outputs, a list or `\"all\"` |",
     "| `outputs` | The stimulus's outputs, a list or `\"all\"`; an empty list for none, the external mode "
     "(interfaces.md, Section 13.14) |"),
    ("| `settle_ms`, `dwell_ms`, `sweep_s`, `order`, `repeats`, `trigger_level`, `timeout_s`, `tail_s`, `align_s` | As "
     "the FRA page's fields (`align_s`: Align time (s), framework_plan.md, Section 89) |",
     "| `settle_ms`, `dwell_ms`, `sweep_s`, `order`, `repeats`, `trigger_level`, `timeout_s`, `tail_s`, `align_s` | As "
     "the FRA page's fields (`align_s`: Align time (s), framework_plan.md, Section 89) |\n"
     "| `delay_ms`, `hits`, `tau_w_s` | The external mode's fields (interfaces.md, Section 13.14): the free run's Delay "
     "(ms), and the External trigger's Hits averaged and Window time constant (s) |"),
])
