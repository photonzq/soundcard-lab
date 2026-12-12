r"""framework_plan.md, Section 41: a histogram of the samples on the Meters page (Figures 110 and 111, Table 81,
Eqs. 130 to 135). Appended at the end; skips when the section is there.

    python histogram_plan.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes/framework/framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
if "## 41. A histogram of the samples" in s:
    print("already there")
    sys.exit(0)

section = r"""

## 41. A histogram of the samples

A histogram of the samples shows how a signal's values are distributed: a sine's two peaks at its extremes, noise's
bell, a converter's missing codes, an offset, a clipped edge piled into the end bins. It is a row of the feature
comparison that the program still lacked (Table 29, "Histogram of the samples"), and the user chose it as the next
piece of work, on the Meters page, taking the suggestions of this section as they stand. Daqarta sorts every input
sample into 512 bins over full scale, accumulated over a set number of frames (`../research_records/daqarta_findings.md`,
item 15, from its page dw_0vhh); HP's 35670A shows the histogram, the probability density and the cumulative
distribution of its samples with 4 to 1024 bins (`research_records/hp_dsa_findings.md`, row 54); SIGVIEW shows a
probability distribution and a histogram (`research_records/dsa_rows_findings.md`).

**Where it is computed.** Two designs were weighed (Figures 110 and 111). The gateway already reads every frame of the
input from the ring for the spectrogram, with the reader of Section 5 that loses no frame it can still copy; a second
reader of its own on the same stream (the filtered one when an input filter is on, as for the meters and the scope)
sees every sample, at the cost of a few operations per sample. The page, on the other hand, receives only the scope's
traces: at most one per pass of the gateway, each a span of the signal chosen by the trigger, so that it would count a
part of the signal that depends on the span and the trigger (with a span of 10 ms and 30 traces a second, under a third
of the samples, and those around the trigger's level). The engine could compute it too, but it would need a command and
a results slot of its own and gains nothing over the gateway's reader for a measurement that needs no real-time work.
The gateway computes it, and only while a page shows it.

![Figure 110](figures/framework_histogram_gateway.png)

*Figure 110. The chosen design: the gateway's own reader takes every sample of the input from the ring while the
panel is open, sorts it into the bins and adds it to the moments in blocks of a tenth of a second, keeps the blocks
until cleared or over the last seconds, and sends the counts and the statistics to the Meters page. Drawing:
`scripts_archive/fig_histogram.py`.*

![Figure 111](figures/framework_histogram_traces.png)

*Figure 111. The design not taken: the page would count only the frames of the scope's traces it receives, a part of
the signal that the span and the trigger select. Drawing: `scripts_archive/fig_histogram.py`.*

**What it counts.** For a range from $a$ to $b$ in full scale divided into $B$ bins of width $\Delta = (b - a)/B$, a
sample $x$ goes into bin

$$
k = \left\lfloor \frac{x - a}{\Delta} \right\rfloor, \qquad a \le x < b, \tag{130}
$$

and the last bin also takes $x = b$, so that a full-scale sample of $+1$ falls inside the full-scale range. Samples
below $a$ and above $b$ are counted apart, and so are the samples at or beyond full scale, $|x| \ge 1$, which a float
input can carry. With $c_k$ the count of bin $k$ and $N$ all the samples counted, in the range or not, the page shows
the counts, the probability density and the cumulative distribution at the bin's upper edge,

$$
p_k = \frac{c_k}{N \Delta}, \qquad F_k = \frac{n_\mathrm{below} + \sum_{j \le k} c_j}{N}, \tag{131}
$$

so that the density's area over the range is the share of the samples inside it. In physical units $\Delta$, $a$ and
$b$ take the channel's factor (Section 29), and the density is per volt or per pascal.

**The statistics.** The mean $\mu$, the standard deviation $\sigma$, the skewness $\gamma_1$ and the excess kurtosis
$\gamma_2$ are those of the samples themselves, not of the bins, so that they do not depend on the range or the bins:

$$
\mu = \frac{1}{N}\sum_n x_n, \qquad M_r = \sum_n (x_n - \mu)^r, \qquad \sigma = \sqrt{M_2/N}, \qquad
\gamma_1 = \frac{\sqrt{N}\, M_3}{M_2^{3/2}}, \qquad \gamma_2 = \frac{N M_4}{M_2^2} - 3, \tag{132}
$$

with the RMS $\sqrt{\mu^2 + \sigma^2}$, the smallest and the largest sample. Each block keeps $N$, $\mu$ and $M_2$ to $M_4$,
updated sample by sample in one pass; two blocks $A$ and $B$ combine exactly, with $\delta = \mu_B - \mu_A$ and
$N = N_A + N_B$ (P. Pébay, "Formulas for robust, one-pass parallel computation of covariances and arbitrary-order
statistical moments", Sandia report SAND2008-6212, 2008):

$$
\begin{aligned}
\mu &= \mu_A + \delta \frac{N_B}{N}, \qquad M_2 = M_{2,A} + M_{2,B} + \delta^2 \frac{N_A N_B}{N},\\
M_3 &= M_{3,A} + M_{3,B} + \delta^3 \frac{N_A N_B (N_A - N_B)}{N^2} + 3\delta \frac{N_A M_{2,B} - N_B M_{2,A}}{N},
\end{aligned} \tag{133}
$$

$$
M_4 = M_{4,A} + M_{4,B} + \delta^4 \frac{N_A N_B (N_A^2 - N_A N_B + N_B^2)}{N^3}
+ 6\delta^2 \frac{N_A^2 M_{2,B} + N_B^2 M_{2,A}}{N^2} + 4\delta \frac{N_A M_{3,B} - N_B M_{3,A}}{N}. \tag{134}
$$

The normal curve drawn over the histogram has the same mean, deviation and number of samples, in counts
$N \Delta\, \varphi(x)$ and in density $\varphi(x)$, with

$$
\varphi(x) = \frac{1}{\sigma \sqrt{2\pi}} \exp\!\left(-\frac{(x - \mu)^2}{2\sigma^2}\right). \tag{135}
$$

Three signals of known distribution serve as checks: a sine of amplitude $A$ over whole periods has $\mu = 0$,
$\sigma = A/\sqrt{2}$, $\gamma_1 = 0$ and $\gamma_2 = -1.5$ and piles up at $\pm A$; a square wave of $\pm A$ has
$\sigma = A$ and $\gamma_2 = -2$; samples spread evenly over a range of width $w$ fill every bin alike and have
$\sigma = w/\sqrt{12}$ and $\gamma_2 = -1.2$.

**The settings.** Table 81 lists the choices and the one taken; the user took them all as suggested and will ask for
changes later.

*Table 81. The histogram's settings, the cases weighed and the one taken.*

| Setting | Cases | Taken |
|---|---|---|
| Where it is computed | The gateway, from every sample; the page, from the scope's traces; the engine, with a command and a results slot | The gateway (Figures 110 and 111) |
| Bins | 64 to 4096, powers of two (Daqarta 512, HP 4 to 1024) | 256 at first |
| Range | Full scale, $\pm 1$ FS; symmetric spans down to $\pm 10^{-5}$ FS in steps of 1, 2 and 5; fitted to the signal, the smallest span that holds $\lvert\mu\rvert + 6\sigma$ of every channel shown | Full scale at first, with a Fit button |
| Time | Until cleared; the last second; the last ten seconds | Until cleared at first |
| Display | Counts, probability density or cumulative distribution (Eq. 131); a linear or a logarithmic vertical axis; the normal curve (Eq. 135) on or off | Counts, linear, with the normal curve |
| Channels | Every input channel in its colour, or one | Every channel |
| When it counts | While the panel is open; always | While the panel is open, so that a closed panel costs nothing |
| Updates | Four a second; with every block | Four a second |

A setting that changes the bins or the range clears the histogram; Hold stops the counting and keeps what was counted;
Clear starts again. The statistics go into a table under the plot, laid out as the measurements tables are (interface
note, Section 9.4), and Save CSV writes the bins, the counts, the density and the cumulative distribution with the
statistics and the calibration.

**Cost.** A sample costs a comparison, a division and some twenty multiplications and additions for the moments: at
192 kHz and eight channels, $1.5 \times 10^6$ samples a second, about $3 \times 10^7$ operations a second, a percent or
two of a core (an estimate, measured in Section 41's checks). Each update carries $12 + B$ numbers of 8 bytes per channel:
two channels of 256 bins are 4.3 kB, 17 kB/s at four updates a second; eight channels of 4096 bins, the most, are
263 kB, about 1 MB/s.

**Checks.** `gateway/checks/histogram_check.cpp` sorts the three signals above and Gaussian noise into bins and compares
the counts and the statistics with their exact values and their sampling tolerances; it checks the bins' edges, the
counts below and above the range and at full scale, the combination of blocks against one pass, the last seconds
against the blocks they hold, and the layout of the message. `frontend/checks/histogram_page_check.js` checks the page:
the message read, the density and the cumulative distribution against Eq. (131), the normal curve, the table, the Fit
button's span, and the views asked for while the panel is open. The contract is in the interface note, Section 29.
"""
s = s.rstrip("\n") + section
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("appended Section 41")
