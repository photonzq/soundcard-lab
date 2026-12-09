"""interfaces.md after building Section 16.7: the markers "not built" removed from the gateway's `means`, command 50's
args[5] and command 56's poles, Section 16.6's fast demodulators described with their new filter, and Section 16.7
given its heading as built and a part on how it is built and checked. Run once on the state before the change; it
stops at the first anchor that is not found exactly once.

    python edit_docs_lockin_means.py <repository root>
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
s = P.read_text(encoding="utf-8").replace("\r\n", "\n")


def sub(a, b):
    global s
    assert s.count(a) == 1, (a[:70], s.count(a))
    s = s.replace(a, b)


sub("`means` (the bank's $K$, 1 or 2, used at the next `set`; Section 16.7, not built);",
    "`means` (the bank's $K$, 1 or 2, used at the next `set`, kept in `state.lockin.means`; Section 16.7);")
sub("`args[5]` the bank's number of means $K$ before each output (1 or 2; 0 keeps it; Section 16.7, not built) |",
    "`args[5]` the bank's number of means $K$ before each output (1 or 2; 0 keeps it; any other value is refused, "
    "\"means must be 1 or 2\"; Section 16.7) |")
sub("Sets the demodulator (`lockin_set_demod`, with the tone's `ToneState` for a generator reference) and starts its "
    "filter again;",
    "Sets the demodulator (`lockin_set_demod`, with the tone's `ToneState` for a generator reference) and starts its "
    "filter again; a change of $K$ (`lockin_set_means`) starts every demodulator's filter again first;")
sub("demodulators read the new float frames from the input ring. Each has one or two poles, no statistics and no "
    "ratio, and",
    "demodulators read the new float frames from the input ring. Each has one first-order section, or a mean over one "
    "period of its demodulation frequency followed by one section (Section 16.7), no statistics and no ratio, and")
sub("`iargs[1]` = harmonic + 256 × poles (1 or 2; 2 is to become a mean over one period and one section, Section "
    "16.7, not built);",
    "`iargs[1]` = harmonic + 256 × poles (1: one section; 2: a mean over one period of the demodulation frequency and "
    "one section, Section 16.7);")
sub("`results[0]` equivalent noise bandwidth (Hz), `results[1]` settling to 99 % (s) |\n",
    "`results[0]` equivalent noise bandwidth (Hz), `results[1]` settling to 99 % (s), of the filter as set: for poles "
    "2, with the mean as long as the reference's frequency makes it at the command |\n")
sub("### 16.7 Means before each output, and a one-period mean in the fast demodulators (decided, not built)",
    "### 16.7 Means before each output, and a one-period mean in the fast demodulators")
sub("constant error; and the controller reads the newest fast output once per render block, which does the same at the\n"
    "block rate. The user decided the two changes below; the lock-in's line of work builds them, with checks against the\n"
    "plan's numbers.",
    "constant error; and the controller reads the newest fast output once per render block, which does the same at the\n"
    "block rate. The user decided the two changes below; they are built as described, with the details at the end of\n"
    "this section, and checked against the plan's numbers.")
sub("""and at 1003 Hz, $L = 48$, the mean leaves $3.0 \\times 10^{-3}$ of the $2f$ term (check 12).
""", """and at 1003 Hz, $L = 48$, the mean leaves $3.0 \\times 10^{-3}$ of the $2f$ term (check 12).

**How the bank's means are built** (`engine/src/lockin.h`, `.cpp`). Each demodulator holds, for the block of $D$
frames that ends at the next output, the plain sum $S$ and the position-weighted sum $P$ of its filtered values, and
$P$ of the block before, all in doubles; an output divides by $D$ ($K = 1$) or forms
$(D\\,S_\\mathrm{this} - P_\\mathrm{this} + P_\\mathrm{last})/D^2$ ($K = 2$), and the sums start again. A frame's position
in its block is $(n - 1) \\bmod D$, so that the block ends at an output index, a multiple of $D$. A restart of the filter
clears the sums, so that the frames before it count as the filter's zero output, which is what the settling time
assumes. A change of $D$ (another demodulator set, or another rate) clears the sums without starting the filters again,
and the settled flag then waits $(K + 1) D$ frames as well as the chain's settling time. $K$ is kept across a reopen
of the input, like the demodulators' settings. Auto-phase rotates the sums with the filter's state.

The figures (`lockin_chain_figures`, also for the fast demodulators):

- **Noise bandwidth of sections and means.** The filter's own figure, $\\Gamma(n - 1/2)/(4\\sqrt{\\pi}\\,\\Gamma(n)\\,\\tau)$,
  times the ratio of $\\int_0^{f_s/2} |H(f)|^2 |H_K(f)|^2\\,df$ to $\\int_0^{f_s/2} |H(f)|^2\\,df$, both for the digital
  sections on the frame rate, by Simpson's rule (16 panels) between consecutive zeros of Eq. (55) and on a geometric
  grid from a sixteenth of the sections' corner up to the first zero. With $D = 1$ it is the filter's figure exactly.
- **Noise bandwidth of the synchronous mean and means.** Exactly, as $(f_s/2) \\sum h^2$ from the two autocorrelations:
  the mean's triangle $(L - |m|)/L^2$ and the means' (the frame weights of $2K$ boxes of $D$ frames), summed over the
  lags.
- **Settling time.** The time at which the chain's step response reaches 99 %, by bisection to a hundredth of a frame:
  the filter's continuous step response (the gamma distribution's CDF for $n$ sections; a ramp over $T$ for the
  synchronous mean; their convolution for the fast mean and one section), weighted by the means' frame weights. The
  synchronous mean with means reports the end of its step response, $T + K(D - 1)/f_s$, as the mean alone reported $T$.

**How the fast demodulators' mean is built** (`engine/src/feedback.h`, `.cpp`). Each fast demodulator keeps a history of
its mixed values of $f_s/1$ Hz frames (`kFastMeanMinHz`; 48 000 frames, 768 kB for both at 48 kHz), allocated with the
fast demodulators and again when the input reopens at another rate, never by the capture thread. At every frame the
demodulator takes the reference's phase step there: the oscillator's, or for a tone the difference of the two
reference points it reads for the phase anyway, so that a retune by the controller or by a command reaches $L$ at the
frame where it reaches the phase. When the step changes, $L = \\mathrm{round}(f_s/f_d)$, from 1 to the history's
length, is taken again, and if it changed the running sum is formed again over the newest $L$ values; the sum is also
formed again every $L$ frames, so that rounding cannot accumulate. An oscillator below 1 Hz is refused for this filter
("one-period mean needs >= 1 Hz"); a tone below it is averaged over the whole history, 1 s. A fast output counts as
valid once $L$ frames and the section's settling time have passed since the setting (an upper bound of the chain's
settling time). The fast output carries the $L$ in force (`FastOut.L`), from which the snapshot's row gives its noise
bandwidth; command 56 reports the figures with $L$ from the oscillator's frequency or the tone's at the command.

**The gateway and the page.** The gateway keeps `means` and, beside it, the value last sent (`means_applied`); a
`set` sends `means` as `args[5]`, and when it changed, the gateway sets the other demodulators that are on again, with
`args[5] = 0`, so that their noise bandwidth and settling time in `state.lockin.demods` are those in force (their
filters start again in any case). A change of the rate alone changes the figures a little too, through $D$; the
`set` reply of each demodulator gives them as of that command, and snapshot column 12, which the page's table shows,
follows every change. The Lock-in page offers "Means before each output" (2 or 1) beside the output rate, explained in
the panel title's information bubble, and names the fast demodulators' filters "one section" and "one-period mean and
one section".

**Checks** (each prints its value, the reference, the error and the tolerance):

- `scripts_archive/engine_diagnostics/dsp_checks.cpp`, `check_lockin_means` and `check_fast_mean`, at 48 kHz with
  $D = 480$: a line at $f_r + f_\\mathrm{out}$ leaves $2.5 \\times 10^{-12}$ of itself with $K = 1$ and with $K = 2$
  (picking would leave $-46.0$ dB); the 1 Hz wobble from a line at $f_r + 1.01 f_\\mathrm{out}$ is $-86.19$ dB with
  $K = 1$ and $-126.28$ dB with $K = 2$, as Eq. (55) times the section predicts to $7 \\times 10^{-5}$ dB; $K = 2$ from
  the two sums equals two means in cascade over the filtered values to $1.5 \\times 10^{-18}$; the noise bandwidth
  falls by 1.04 and 1.45 % for one section and 1.77 and 3.40 % for four, as the impulse responses give to
  $10^{-6}$ %; the settling time lies between the filter's own and that plus $K(D - 1)/f_s$, and the first output at
  99 % of a tone switched on comes 201 frames after it, within the output period; a change of $K$ restarts the
  filters and $K = 3$ is refused. A fast demodulator at 1 kHz read every 480 frames leaves $3.6 \\times 10^{-9}$ of the
  signal (two sections of 0.5 ms would leave 0.0248); at 1003 Hz the mean leaves $2.9995 \\times 10^{-3}$ of the $2f$
  term, as $|\\sin 2\\pi\\epsilon|/(L\\,|\\sin(2\\pi f_d/f_s)|)$ gives to $10^{-12}$; $L$ follows a tone retuned from 1000 to
  800 Hz, 48 to 60 frames, with $X$ right to $1.5 \\times 10^{-9}$; the noise bandwidth of the mean of 48 frames and one
  section of 0.5 ms, 283.94 Hz against the section's 500 Hz, matches the impulse response, and its settling time
  matches the digital step response within half a frame.
- `core_checks.cpp`: the snapshot's column 12 is the chain's noise bandwidth.
- `frontend/checks/gateway_actions_check.py`: `means` sent as `args[5]`, kept in the state, and a change sets the other
  demodulator that is on again with `args[5] = 0`.
- Live, with the engine, the gateway and a tone through the room: `lockin_end_to_end_check.py` (the snapshot's noise
  bandwidth equals the reply's, 0.13 % below the filter's own with two means at 100 outputs per second; `means` 2 in
  the state) and `feedback_end_to_end_check.py` (the controller holds $R$ through the room with the fast demodulator's
  mean and one section of 20 ms, through a step of 6 dB up and back).
""")
P.write_text(s, encoding="utf-8", newline="\n")
print("done")
