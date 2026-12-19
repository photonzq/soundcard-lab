"""One-off edit of framework_plan.md: Section 95, the averaged input reading and the peak-to-peak entry of the
Calibration page, as designs with their cases, before the user's decisions.

Argument: the path of framework_plan.md. The section is appended at the end; the script refuses to run twice.
"""
import sys

SECTION = r"""

## 95. The input's reading averaged over several seconds, and the DMM's value entered as peak to peak

The Calibration page's Read takes the newest second of the input and reads the tone in it (Section 29.2, Eq. 77). The
user asked for two additions: a reading averaged over a time set in the page's right column, a whole number of the 1 s
acquisitions; and, beside each DMM (V rms) field, a field in volts peak to peak, the convention of signal generators,
each of the two filled from the other as the user types. This section gives the designs and their cases; the decisions
follow in Section 95.7.

### 95.1 One second of the input makes a reading now

The page's Read sends `read` with `seconds` 1 (`calibration.js`, `buildInputs`). The gateway (`calibration.cpp`,
`do_read`) copies the newest $n = f_s \times 1\ \mathrm{s}$ frames of the input stream from the engine's ring, those
written before the request, finds the largest line within a sixth of an octave of $f_\mathrm{cal}$ with the 7-term
Blackman–Harris window (`sweep_measure_point`, as the level sweep measures, Section 28.2), and keeps its level $L$ in
dBFS, $x_\mathrm{rms} = 10^{L/20}/\sqrt{2}$, the line's frequency, the THD+N and whether a sample reached 0.999 FS.
The Inputs table's Set K (Eq. 77) and the sound pressure table's Set of the calibrator (Eq. 40) take this last
reading, and refuse while it is of another input. The engine's ring holds 10 s unless set otherwise (`ring_seconds`
in `engine_main.cpp`), rounded up to a power of two of frames: 524 288 frames, 10.9 s, at 48 kHz, and 2 097 152
frames, 10.9 s, at 192 kHz. `do_read` takes 0.2 to 5 s of it.

One second scatters from one press to the next where the tone shares the line's lobe with noise that changes from
second to second: a microphone in its calibrator with the room's noise near $f_\mathrm{cal}$, a tone a few tens of dB
above the input's noise in that lobe, or a source whose level wanders. An average of several seconds narrows that
scatter, by $\sqrt{N}$ for independent seconds.

### 95.2 Which seconds an averaged reading takes

An averaged reading of $N$ seconds takes $N$ blocks of $n$ frames each, one after the other without a gap, and reads
each block as `do_read` reads its one block now. Three ways to choose the blocks:

- **A. The newest second before the request and the $N - 1$ seconds after it.** The gateway reads the first block at
  once, as now, and each further block when the engine has written it, from a pass of its loop (as `fra_tick` runs the
  FRA). The result comes $N - 1$ s after the press. $N = 1$ is today's reading, at once. The first second comes from
  before the press, as today's reading does.
- **B. The $N$ seconds after the request.** No block holds what came before the press (a source still being set, a
  hand on the cable). The result comes $N$ s after the press, and $N = 1$ then waits one second, a change from today.
- **C. The newest $N$ seconds before the request, all from the ring at once.** No waiting, but $N$ can be at most 10
  (the ring's 10.9 s), the limit of 5 s in `do_read` must rise, and the seconds may come from before the user had set
  the source; the user has to wait $N$ s before pressing Read.

What can happen with A and B: the gateway's loop has to read each block before the ring overwrites it, so a loop held
up for more than about $10.9 - 1 = 9.9$ s loses a block, and the reading ends refused, "the frames of input $n$ were
not available", as `do_read` refuses now. A stream that starts again (another rate, another device, another engine)
starts its frame count again, and the reading ends refused. The reading runs in the gateway, so closing the page does
not stop it, and its result is in the state for the next page. The work is one `do_read` measurement per second, the
same as pressing Read once a second. With C nothing runs after the press.

Recommended: A, which keeps $N = 1$ as it is and waits $N - 1$ s.

### 95.3 How the $N$ readings combine

Block $k$ gives the level $L_k$ in dBFS and $x_k = 10^{L_k/20}/\sqrt{2}$ in FS. Three means:

$$
\bar{x}_\mathrm{P} = \sqrt{\frac{1}{N}\sum_{k=1}^{N} x_k^2}, \qquad
\bar{x}_\mathrm{A} = \frac{1}{N}\sum_{k=1}^{N} x_k, \qquad
\bar{L}_\mathrm{dB} = \frac{1}{N}\sum_{k=1}^{N} L_k. \tag{356}
$$

$\bar{x}_\mathrm{P}$ (the power mean) is the line's rms over the $N$ seconds, the energy average a sound level meter
takes. $\bar{x}_\mathrm{A}$ (the amplitude mean) is what a DMM's statistics function gives as the mean of its readings
in volts: when each second's DMM reading is $V_k = K x_k$, the mean of the $V_k$ divided by $\bar{x}_\mathrm{A}$ is $K$
exactly. $\bar{L}_\mathrm{dB}$ (the dB mean) is the mean of the numbers the page shows; in volts it is the geometric
mean $\bar{x}_\mathrm{G} = 10^{\bar{L}_\mathrm{dB}/20}/\sqrt{2}$.

The three differ only through the scatter. With $x_k = \bar{x}_\mathrm{A}(1 + \varepsilon_k)$, where the
$\varepsilon_k$ have mean 0 and variance $\sigma^2$, the power mean is
$\bar{x}_\mathrm{P}^2 = \bar{x}_\mathrm{A}^2 \frac{1}{N}\sum_k (1 + 2\varepsilon_k + \varepsilon_k^2)
= \bar{x}_\mathrm{A}^2 (1 + \sigma^2)$, and the geometric mean, from $\ln(1 + \varepsilon) \approx \varepsilon -
\varepsilon^2/2$, is $\ln \bar{x}_\mathrm{G} \approx \ln \bar{x}_\mathrm{A} - \sigma^2/2$. To second order in
$\sigma$:

$$
\bar{x}_\mathrm{P} \approx \bar{x}_\mathrm{A}\left(1 + \frac{\sigma^2}{2}\right), \qquad
\bar{x}_\mathrm{G} \approx \bar{x}_\mathrm{A}\left(1 - \frac{\sigma^2}{2}\right), \qquad
20 \log_{10} \frac{\bar{x}_\mathrm{P}}{\bar{x}_\mathrm{G}} \approx \frac{20}{\ln 10}\,\sigma^2
= 8.69\,\sigma^2\ \mathrm{dB}. \tag{357}
$$

A scatter of $\sigma = 1\,\%$ (0.087 dB from second to second) gives $8.69 \times 10^{-4}$ dB between the power and
the dB mean; $\sigma = 10\,\%$ (0.83 dB) gives 0.087 dB.

Where the scatter comes from noise in the line's lobe, the means also differ in how far the noise moves them. Take
each block's line as $x_k = |T + n_k|$, with $T$ the tone's rms and $n_k = a_k + \mathrm{i}\, b_k$ the noise in the
lobe, of random phase, $\langle a_k^2 \rangle = \langle b_k^2 \rangle = s^2/2$, and $r = s^2/T^2$ the noise-to-tone
power ratio in the lobe. Then $x_k^2 = T^2 (1 + u_k)$ with $u_k = (2 T a_k + a_k^2 + b_k^2)/T^2$, so that
$\langle u \rangle = r$ and, to first order in $r$, $\langle u^2 \rangle = 4 \langle a^2 \rangle / T^2 = 2r$. The
expansions $\sqrt{1 + u} \approx 1 + u/2 - u^2/8$ and $\tfrac{1}{2}\ln(1 + u) \approx \tfrac{1}{2}(u - u^2/2)$ give,
to first order in $r$:

$$
\bar{x}_\mathrm{P} \to T\left(1 + \frac{r}{2}\right), \qquad
\bar{x}_\mathrm{A} \to T\left(1 + \frac{r}{4}\right), \qquad
\bar{x}_\mathrm{G} \to T, \tag{358}
$$

that is, the power mean reads $4.34\,r$ dB high, the amplitude mean $2.17\,r$ dB high, and the dB mean has no error to
this order. For a tone 20 dB above the noise in its lobe, $r = 0.01$: 0.043, 0.022 and 0 dB; for 40 dB, $r = 10^{-4}$:
0.0004, 0.0002 and 0 dB. Each single reading has the same expected error as the mean of its kind, so averaging narrows
the scatter but does not take this error away. The relative scatter of one reading is $\sigma^2 = \langle u^2
\rangle/4 = r/2$, which Eq. (357) turns into the same $4.34\,r$ dB between the power and the dB mean.

For an electrical calibration the tone stands far above the noise in a lobe of a few hertz, and the three agree to far
less than a DMM's accuracy. They part only for a weak tone, or a microphone in a calibrator in a loud room. The
reading keeps the line's frequency as the mean of the blocks' frequencies, the THD+N as the power mean of the blocks'
ratios, and "clipped" when any block clipped. It could also give the standard deviation of the $L_k$, from which the
standard error of the mean is that divided by $\sqrt{N}$, as a measure of how steady the tone was; that is offered,
not decided.

Recommended: the dB mean, which averages the number the page shows, as the request names it, and which the noise in
the lobe moves least.

### 95.4 What the page shows while the reading runs

While a reading of $N > 1$ seconds runs, the reading's cell in the Inputs table shows how far it has come, "3 of 10 s",
in its fixed room (the cell is 11 em wide), so nothing moves. The reading in force is cleared when a run starts, so
that Set K and the calibrator's Set refuse until it ends, with the reason that the reading of input $n$ runs. Read on
another input while one runs is refused, naming the input that runs. Three ways to end a run early:

- **Stop, the blocks read so far kept.** The input's Read button reads Stop while its reading runs. Stop ends the run
  and keeps the mean of the blocks read so far as the reading, saying how many of the $N$ it holds, as an abandoned
  FRA run keeps its points.
- **Stop, nothing kept.** As above, but a stopped run leaves no reading.
- **No Stop.** The run always ends after $N$ seconds, or refused.

Recommended: Stop with the blocks kept, as the FRA does.

The setting is a field "Averages (s)" in a panel "Input reading" of the right column, under the calibration file's
panel, whole numbers from 1. The browser keeps it, as it keeps the plot's choice (`localStorage`), since it describes
how a reading is taken, not the calibration, and the calibration file does not hold it. The page sends it with each
Read as `averages`; the gateway refuses a value outside its range.

### 95.5 The largest number of seconds

The gateway keeps a sum per block, not the frames, so a long reading costs only its time and one measurement per
second. The largest $N$ only guards against a mistyped value: 60 s covers a DMM's statistics over a minute, 600 s a
room's slow noise, and 3600 s an hour's drift (Eq. 78's $u_\mathrm{drift}$ belongs to hours).

### 95.6 The DMM's value entered as peak to peak

For a sine of rms $V_\mathrm{rms}$ the peak is $\sqrt{2}\, V_\mathrm{rms}$ and the peak to peak twice that:

$$
V_\mathrm{pp} = 2\sqrt{2}\, V_\mathrm{rms} = 2.8284\, V_\mathrm{rms}. \tag{359}
$$

Both tables, Outputs and Inputs, get a field "(V pp)" to the right of "DMM (V rms)". Typing in either writes the other
at once, by Eq. (359), rounded to 6 significant digits: 1 V pp writes 0.353553 V rms, and 1 V rms writes 2.82843 V pp.
The field typed last is the one Set K takes, converted exactly, so the rounding of the field it wrote does not reach
$K$. The request still sends `v_dmm` in V rms, so the gateway and `interfaces.md`'s requests do not change. Eq. (359)
holds for a sine alone; a tone with harmonics has another ratio of peak to peak to rms, and the field's information
says so. A signal generator's amplitude setting is its open-circuit or its matched-load voltage depending on the
generator's mode (into a 50 $\Omega$ load a 50 $\Omega$ source gives half its open-circuit voltage), so a generator's
setting stands for the DMM's reading only where the generator's mode matches the input's load; the DMM's reading is
what Eq. (77) needs.

### 95.7 Decisions

Open: the seconds (Section 95.2), the mean (Section 95.3), ending a run early (Section 95.4) and the largest $N$
(Section 95.5).
"""


def main():
    path = sys.argv[1]
    with open(path, "r", encoding="utf-8", newline="") as f:
        text = f.read()
    if "\n## 95. " in text:
        sys.exit("Section 95 is there already")
    nl = "\r\n" if "\r\n" in text else "\n"
    body = SECTION.strip("\n").replace("\n", nl)
    text = text.rstrip("\r\n") + nl + nl + body + nl
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    print("appended Section 95,", len(body), "characters")


if __name__ == "__main__":
    main()
