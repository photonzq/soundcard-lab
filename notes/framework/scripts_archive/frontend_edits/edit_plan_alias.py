"""framework_plan.md: Section 26, aliasing when the program decimates (the lock-in as built and a zoom spectrum), and
the reference [S4]. Hash-guarded; keeps CRLF. Run from the repository root."""
import hashlib
import pathlib

P = pathlib.Path(r"notes\framework\framework_plan.md")
EXPECT = "b42e5bd4d2c91c23"

raw = P.read_bytes()
h = hashlib.sha256(raw).hexdigest()[:16]
assert h == EXPECT, f"framework_plan.md changed since it was read: {h}"
t = raw.decode("utf-8").replace("\r\n", "\n")

SECTION = r"""## 26. Aliasing when the program decimates

Whenever a stage filters a signal and then keeps only every $D$-th value, whatever the filter left above half the new
rate folds into the band that remains. The lock-in does this today, and a zoom spectrum (the row "zoom FFT" of
Table 29) would. The question is whether folding can make the program report something that is not there, in a
spectrum and in the lock-in alike. This section lists where the program filters before it keeps fewer values, derives
what folding does and what it cannot do, bounds its effect on the lock-in as built, states what a zoom spectrum needs,
and lists the choices. `scripts_archive/lockin_alias_checks.py` checks every number: it copies the lock-in's filter
and decimation from `engine/src/lockin.cpp` and runs 24 checks, whose output is in
`research_records/lockin_alias_checks_output.txt`. Figure 48 comes from `scripts_archive/fig_alias.py`.

**Three stages filter before fewer values are kept.** Table 47 lists them with the kind of filter each one is.

*Table 47. Where the signal is filtered before fewer values are kept.*

| Stage | Kind of filter | What it protects | Its protection |
|---|---|---|---|
| The interface's converter | The analog input stage, then the converter's decimation filter, fixed digital hardware in the chip | Every result at the full rate: scope, spectrum, spectrogram, meters, recorder, and the lock-in's input | In the Scarlett 2i2's CS5381 at 48 kHz: within 0.1 dB up to 0.47 $f_s$, at least 95 dB down from 0.58 $f_s$ [S4, p. 7] |
| The lock-in's output | One to four first-order sections, or a mean over whole periods of the reference (software; the user sets the sections, $\tau$ and the periods), then one value in $D$ kept (software, fixed) | $X$, $Y$, $R$, $\theta$, the strip chart and the statistics | The rate rule: at least 40 dB down at half the output rate (interface note, Section 16.1) |
| A zoom spectrum, proposed | A decimation filter fixed in the program (software) | Every bin of the zoomed span | To be designed to Eq. (54) |

The scope, the spectrum, the meters and the frequency-response measurement work on every sample at the full rate, so
the program adds no folding to them. What reaches them from above half the sample rate is set by the converter: an
input between 0.5 $f_s$ and 0.58 $f_s$ is not yet 95 dB down in the CS5381 and folds to between 0.42 $f_s$ and
0.5 $f_s$, 20.2 to 24 kHz at 48 kHz. The top of every full-rate spectrum, above 0.42 $f_s$, can therefore hold folded
components attenuated by less than 95 dB. The program cannot remove them, only mark that band.

**Folding moves what the filter left; it does not make it larger.** Let the filter $H$, running at $f_s$, leave a
residue $c\,H(g)\,e^{i 2\pi g n/f_s}$ at an offset $g$ from the reference. Keeping the values at $n = mD$, at the output
rate $f_\mathrm{out} = f_s/D$, gives

$$
c\,H(g)\,e^{i 2\pi g m D/f_s} = c\,H(g)\,e^{i 2\pi g' m/f_\mathrm{out}}, \qquad
g' = g - k f_\mathrm{out}, \quad k = \mathrm{round}(g/f_\mathrm{out}). \tag{50}
$$

The kept values cannot be told from a component at $g'$, between $-f_\mathrm{out}/2$ and $f_\mathrm{out}/2$, with the
amplitude that the filter left. Decimation never enlarges a residue; it changes its frequency, and a residue whose
offset is a whole multiple of $f_\mathrm{out}$ lands at $g' = 0$. An input line $x = a\cos(2\pi f t + \psi)$ gives the
mixer of Eq. (25), at harmonic $h$ of the reference frequency $f_r$, two residues:

$$
\sqrt{2}\,x\,e^{-i 2\pi h f_r t} = \frac{a}{\sqrt{2}} \left( e^{i(2\pi (f - h f_r) t + \psi)}
+ e^{-i(2\pi (f + h f_r) t + \psi)} \right), \tag{51}
$$

at $g_1 = f - h f_r$ and $g_2 = -(f + h f_r)$. For the component being measured, $f = h f_r$, the first is the
measurement at $g_1 = 0$ and the second is the $2f_r$ term of Eq. (29), at $g_2 = -2 h f_r$.

**For the lock-in, only lines that land on or near 0 Hz matter.** The lock-in reports the mean of its outputs over the
statistics window $T_w$. A residue at $g' \neq 0$ is a ripple in the outputs, which the mean over whole periods of it
removes and a mean over $T_w$ reduces to at most about $1/(\pi |g'| T_w)$. A residue at $g' = 0$ is a constant: it adds
$(a/\sqrt{2})\,H(g)$ to $Z$, and no averaging removes it. One within about $1/T_w$ of 0 Hz is a slow wobble that looks
like drift. Without decimation the same residue would have stayed a ripple at $g$ and averaged away. The lock-in is
therefore exposed to lines at $f = h f_r \pm k f_\mathrm{out}$ and at $f = k f_\mathrm{out} - h f_r$, $k = 1, 2,
\ldots$, and the error that such a line causes in $Z$, relative to its own rms amplitude $a/\sqrt{2}$, is
$|H(k f_\mathrm{out})|$, at most $|H(f_\mathrm{out})|$, since the filters' response falls with frequency. The rate
rule bounds it. For $n$ sections, $|H(f)| = (1 + (2\pi f \tau)^2)^{-n/2}$; at the rule's limit
$|H(f_\mathrm{out}/2)| = 0.01$, so $2\pi (f_\mathrm{out}/2)\,\tau = (100^{2/n} - 1)^{1/2}$, and at $f_\mathrm{out}$ the
argument doubles:

$$
|H(f_\mathrm{out})| = \left(1 + 4\,(100^{2/n} - 1)\right)^{-n/2}. \tag{52}
$$

Table 48 gives the values (check 4). A line as large as the signal, exactly at such a frequency, thus shifts $X$ and $Y$
by up to 0.50 % with one section and 0.073 % with four; a line 40 dB below the signal, by a hundred times less.

*Table 48. The largest error from a line that lands on 0 Hz, relative to the line's rms amplitude, at the limit of the
rate rule (Eq. 52).*

| Sections $n$ | $\lvert H(f_\mathrm{out}) \rvert$ | As a fraction |
|---|---|---|
| 1 | $-46.0$ dB | 0.50 % |
| 2 | $-52.0$ dB | 0.25 % |
| 3 | $-57.6$ dB | 0.13 % |
| 4 | $-62.7$ dB | 0.073 % |

The $2f_r$ term is the common case. It lands on 0 Hz whenever $2 h f_r$ is a whole multiple of $f_\mathrm{out}$, which
round numbers make frequent: $f_r = 1$ kHz with $f_\mathrm{out} = 100$ Hz, or $f_r = 50$ Hz with
$f_\mathrm{out} = 100$ Hz. Its relative error is $|H(2 h f_r)|$, Eq. (29). With $f_r = 50$ Hz, $f_\mathrm{out} =
100$ Hz and one section of $\tau = 1$ s, which the rule allows since it asks only 31.8 Hz,
$|H(100\ \mathrm{Hz})| = 1/\sqrt{1 + (2\pi \times 100 \times 1)^2} = 1/628.3 = 1.59 \times 10^{-3}$, or $-56.0$ dB:
$X$ and $Y$ carry a constant error of 0.16 % of the signal, at a phase set by the signal's own. The check reproduces it
to $6 \times 10^{-14}$, and the same filter without decimation, or with the $D$ values averaged, leaves less than
$10^{-12}$ (check 1). At $f_r = 50.3$ Hz the same term lands at 0.6 Hz instead, and the outputs wobble by
$1.58 \times 10^{-3}$ (check 2). With four sections at the same $\tau$ the term is $(1 + 628.3^2)^{-2} = 6 \times
10^{-12}$ and does not matter.

Folded noise does not matter. Broadband noise folds as well, but it raises the noise density at 0 Hz only by the
fraction

$$
\frac{\Delta S(0)}{S(0)} = 2 \sum_{k \geq 1} |H(k f_\mathrm{out})|^2, \tag{53}
$$

which at the rule's limit is $8.2 \times 10^{-5}$ ($-40.9$ dB) for one section and $1.1 \times 10^{-6}$ ($-59.7$ dB)
for four (check 5). The noise of the mean, and the noise bandwidth that command 50 reports, change by less than
0.0004 dB, and keeping one value in $D$ leaves each output's variance as it was.

The synchronous mean is the weak case. Its response $|\sin(\pi g T)/(\pi g T)|$, with $T$ the length of the mean, has a
zero at every multiple of $1/T$; since $T$ holds whole periods of $h f_r$, the zeros include $2 h f_r$ and every
harmonic of $h f_r$, so these never fold (check 7: $|H(2 f_r)|$ below $10^{-15}$). But the sidelobes fall only as
$1/(\pi g T)$. The rule asks $f_\mathrm{out} \geq 2/T$, and unless $f_\mathrm{out}$ is a whole multiple of $1/T$, a
non-harmonic line one output rate from the reference lands on 0 Hz attenuated only by about $1/(\pi f_\mathrm{out}
T)$. With a mean over 10 periods of 100 Hz, $T = 0.1$ s, and $f_\mathrm{out} = 25$ Hz, $|H(25\ \mathrm{Hz})| =
|\sin(2.5\pi)|/(2.5\pi) = 0.127$, or $-17.9$ dB; with the line's second residue the check measures an error of 11.3 %
of the line's rms amplitude (check 7). For the mean, the rule's 40 dB at half the rate holds only at that one
frequency.

**A spectrum needs its whole span protected.** A zoom spectrum shows every offset $g'$ in its span, and any residue with
$|g| > f_\mathrm{out}/2$ folds to some $g'$ and appears there as a false line or a raised floor. If the display shows
$|g'| \leq B$, the residues that fold into it come from $|g| \geq f_\mathrm{out} - B$, so the filter must be flat over
the span shown and far down beyond it:

$$
\bigl|\,|H(g)| - 1\,\bigr| \leq \epsilon \quad \text{for } |g| \leq B, \qquad
|H(g)| \leq 10^{-R/20} \quad \text{for } |g| \geq f_\mathrm{out} - B, \tag{54}
$$

with $\epsilon$ the flatness and $R$ the rejection wanted: 80 dB, as the 35670A specifies for alias responses within its displayed span [H1, p. 5], or
100 dB, to match a current interface's noise floor (Section 25). With $B = 0.4 f_\mathrm{out}$, a span of 80 % of the
output rate, the response must fall from flat to $R$ between 0.4 and 0.6 $f_\mathrm{out}$. The lock-in's filters cannot
do that: four sections stay within 0.1 dB only up to 0.076 of their corner frequency $f_c$ and reach $-80$ dB only at
$9.95 f_c$ (check 6). A flat, protected half-span must then satisfy $B \leq 0.076 f_c$ and $f_\mathrm{out} - B \geq
9.95 f_c$, which leaves $2B \leq 2 \times 0.076/(9.95 + 0.076) \times f_\mathrm{out} = 1.5$ % of the output rate. An FFT
of the lock-in's output stream is therefore a picture of what the demodulator passes, not a calibrated spectrum. A
finite-impulse-response filter meets Eq. (54) cheaply. Done in halving stages, the last stage runs at $2
f_\mathrm{out}$ and needs the transition from 0.4 to 0.6 $f_\mathrm{out}$; a Kaiser-window design for $R = 100$ dB
takes 67 taps and is flat within $10^{-4}$ dB (check 8). The earlier halving stages have wide transitions and need
fewer taps, and half-band filters set every other coefficient to zero. Figure 48 shows both cases.

![Figure 48](figures/framework_alias.png)

*Figure 48. (a) The lock-in's filters at the limit of its rate rule: one and four first-order sections, a mean over
$T = 2.5/f_\mathrm{out}$, and one section with the $D$ values before each output averaged. Dotted: the offsets that land
on 0 Hz after decimation; the dot marks the rule, 40 dB down at half the output rate. (b) What a zoom spectrum needs
(Eq. 54 with $B = 0.4 f_\mathrm{out}$ and $R = 100$ dB): four first-order sections made flat to $0.4 f_\mathrm{out}$,
and a 67-tap Kaiser-window filter at $2 f_\mathrm{out}$. Drawing: `scripts_archive/fig_alias.py`; numbers:
`scripts_archive/lockin_alias_checks.py`.*

**What can be chosen.** Table 49 lists the choices with their consequences; none is made here. The lock-in's code
belongs to its own line of work (interface note, Section 1).

*Table 49. Choices about folding.*

| Choice | Cases | Consequence |
|---|---|---|
| How the lock-in keeps one value in $D$ | Pick the filter's value at every $D$-th frame (as built) | A line at the frequencies above leaves a constant or slowly wobbling error of up to $\lvert H(f_\mathrm{out}) \rvert$ (Table 48), and up to about $1/(\pi f_\mathrm{out} T)$ with the synchronous mean |
| | Average the $D$ values before each output: a running sum per demodulator, an integrate-and-dump stage | Every residue at a whole multiple of $f_\mathrm{out}$ is nulled (check 1: below $10^{-12}$), those near one are reduced; the passband droops by the same sinc, $-0.40$ dB at $f_\mathrm{out}/6$, the corner of four sections at the rule's limit, and the noise bandwidth and settling time of command 50 must include it |
| | Keep picking, with a larger margin in the rule, such as 60 or 80 dB at half the rate | Smaller errors, at the cost of higher output rates: more data in the stream and the history |
| The output rate of the synchronous mean | Any rate at or above $2/T$ (as built) | A non-harmonic line one output rate away can pass at about $-18$ dB |
| | A whole multiple of $1/T$ | Every multiple of $f_\mathrm{out}$ lands on a zero of the mean |
| A zoom spectrum | An FFT of the lock-in's output stream | About 1.5 % of the output rate is flat and protected; a view of what the demodulator passes |
| | An engine stage with halving FIR filters to Eq. (54) | Flat to 0.4 $f_\mathrm{out}$ and 100 dB down from 0.6 $f_\mathrm{out}$, with tens of taps per stage |

"""
assert t.count("\n## References\n") == 1
t = t.replace("\n## References\n", "\n" + SECTION + "## References\n")

S3 = "  https://www.audiosciencereview.com/forum/index.php?threads/focusrite-scarlett-2i2-4th-gen-interface-review.58790/\n"
assert t.count(S3) == 1
t = t.replace(S3, S3 + "- [S4] Cirrus Logic, CS5381 data sheet DS563F3, October 2021, the decimation filter, p. 7.\n"
                        "  https://statics.cirrus.com/pubs/proDatasheet/CS5381_F3.pdf\n")

out = t.replace("\n", "\r\n").encode("utf-8")
P.write_bytes(out)
print("written; sha", hashlib.sha256(out).hexdigest()[:16])
