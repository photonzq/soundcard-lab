"""Plan Section 48.3 (the J-test as built: Eqs. 180 to 182, Table 98, references J1 to J4) after Section 48.2's
minimarathon paragraph, Section 48's opening list, and the contract's preset note in interfaces.md Section 12.
Each replaced text must occur once.  Run from the repository's root: python jtest_notes.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")

SECTION = r"""### 48.3 The J-test: Dunn's exact samples as a preset

A digital audio interface carries a converter's clock with its data, and a receiver that recovers the clock from the
data transitions takes on jitter that depends on the data itself: on a long cable the transitions after runs of zeros
move later than those after ones. The J-test is the signal that provokes this data jitter as strongly as a simple
signal can, so that a receiver's or a DAC's sensitivity to it shows as lines in the spectrum of its analog output
[J1, Sections 2.5 and 2.6, printed pages 3 and 4]. REW and several of the programs of Table 29 offer it, and the bench
analysers generate it with "no amplitude control, since the signal definition specifies exact data values" and with
dither switched off [J2, p. 9-14]. It therefore belongs among the short tables of Section 48.1, played sample for
sample, not among the generator's computed sources.

**The definition.** Dunn and Dennis define it in 24-bit words at 48 kHz as a square wave of period 4 samples,
`C00000 C00000 400000 400000`, added to a square wave of one LSB with values 0 and $-1$ that repeats every 192
samples, giving the 192-sample cycle `C00000 C00000 400000 400000` ($\times 24$) `BFFFFF BFFFFF 3FFFFF 3FFFFF`
($\times 24$) [J1, Section 2.6, printed page 4]. For a word length of $b$ bits, in full-scale units (full scale 1),

$$
\begin{aligned}
x[n] &= \frac{s[n]\,2^{b-2} - \ell[n]}{2^{b-1}}, \\
s[n] &= \begin{cases} -1, & n \bmod 4 \in \{0, 1\} \\ +1, & n \bmod 4 \in \{2, 3\} \end{cases}, \qquad
\ell[n] = \begin{cases} 0, & n \bmod 192 < 96 \\ 1, & n \bmod 192 \ge 96 \end{cases},
\end{aligned} \tag{180}
$$

so that the high-level square wave takes half of full scale, $\pm 2^{b-2}$ LSB, and the second half of the cycle reads
$-2^{b-2} - 1$ and $2^{b-2} - 1$ LSB: in 24 bits $-4\,194\,305$ and $4\,194\,303$, which in two's complement turns
`C00000` into `BFFFFF` and `400000` into `3FFFFF`, so that the 22 low bits of every word change together at $f_s/192$.
That coherent change of the ones' density is what moves the interface's transitions [J1, Section 2.6]. The 16-bit
form follows from the same construction, `C000 C000 4000 4000` ($\times 24$) `BFFF BFFF 3FFF 3FFF` ($\times 24$);
the paper prints the 24-bit form only.

**Its spectrum.** A square wave of period 4 sampled at the instants above has the samples of a sine at $f_s/4$ at the
phases $\pm 45°$ and $\pm 135°$, so its peak is $\sqrt{2}$ times the samples' magnitude; the square wave of period
$P = 192$ has odd harmonics only. With $a = 2^{-b}$, half an LSB in full-scale units,

$$
\begin{aligned}
L_{f_s/4} &= 20\log_{10}\!\left(\sqrt{2}\,\frac{2^{b-2}}{2^{b-1}}\right) = 20\log_{10}\frac{\sqrt{2}}{2} = -3.01\ \mathrm{dBFS}, \\
L_k &= 20\log_{10}\frac{4a}{P\sin(\pi k/P)}\ \mathrm{dBFS}, \quad k \text{ odd},
\end{aligned} \tag{181}
$$

where $L_k$ is the level of the line at $k f_s/192$ as a sine's peak, and the mean is $-\tfrac12$ LSB. For $k = 1$ in
24 bits, $4a/(P\sin(\pi/P)) = 4 \times 2^{-24}/(192 \times 0.016\,362) = 7.59 \times 10^{-8}$, $-142.40$ dBFS; in 16
bits $-94.23$ dBFS. Table 98 gives the lines nearest the high-level tone and the lowest. A jitter of the converter's
clock with peak-to-peak amplitude $J$ at the angular frequency $\omega_j$ puts sidebands at $\omega_i \pm \omega_j$
around a tone at $\omega_i$, each at the ratio

$$
R_j = 20\log_{10}\frac{J\,\omega_i}{4}\ \mathrm{dB} \tag{182}
$$

to the tone [J1, Section 3.1, printed page 5, Model 1]; at $f_i = f_s/4 = 12$ kHz, a pair of sidebands at $-120$ dBc
means $J = 4 \times 10^{-6}/(2\pi \times 12\,000) = 53$ ps. The data jitter the J-test provokes lies at $f_s/192$ and
its odd multiples, so its sidebands fall at $(48 \pm k)\,f_s/192$, the very frequencies of the LSB square wave's own
harmonics: Stereophile marks their levels and reads the components that stand above them as jitter [J3, J4]; since a
sideband adds to a line as a vector, a line can also read below its level. Stereophile reads 16-bit data at 44.1 kHz
in a window of $\pm 3.5$ kHz about 11.025 kHz and labels the tone "at $-6$ dBFS" [J4], which matches the samples'
magnitude, half of full scale ($-6.02$ dB), rather than the sine's peak.

*Table 98. The J-test's lines (Eq. 181): the high-level tone, the first harmonic of the LSB square wave, and the
harmonics beside the tone ($k = 47$ and $49$ are $f_s/4 \mp f_s/192$); dBFS as a sine's peak. The check
`arb_table_check.cpp` computes the levels of $k = 1$, 33 and 63 from the preset's samples within 0.01 dB.*

| Line | Frequency | 16 bit (dBFS) | 24 bit (dBFS) |
|---|---|---|---|
| high-level tone | $f_s/4$ | $-3.01$ | $-3.01$ |
| $k = 1$ | $f_s/192$ | $-94.23$ | $-142.40$ |
| $k = 3$ | $3 f_s/192$ | $-103.77$ | $-151.94$ |
| $k = 33$ | $33 f_s/192$ | $-124.18$ | $-172.34$ |
| $k = 47$ | $f_s/4 - f_s/192$ | $-126.80$ | $-174.96$ |
| $k = 49$ | $f_s/4 + f_s/192$ | $-127.08$ | $-175.25$ |
| $k = 63$ | $63 f_s/192$ | $-128.62$ | $-176.79$ |

**In this program.** The Generator page's arbitrary-waveform presets "J-test, 24 bit" and "J-test, 16 bit" load the
192-sample cycle of Eq. (180) at the output's rate (`arb_preset`, `jtest24` and `jtest16`) and play it as a native loop
at a level of 0 dB, without normalisation, which would scale the LSB; the reply sets the dialog's level, playback and
Normalise box to match. Every value is exact in float32 ($0.5 - 2^{-23}$ needs 24 significant bits), so the engine's
output ring holds Dunn's words exactly, and a device of that word length receives them bit for bit when the output is
opened in exclusive mode at that length (WASAPI exclusive, or ALSA `hw:`); a shared output passes through the
system's mixer, and the engine converts to an integer format without dither (interfaces, Section 12). A level other
than 0 dB, or a level limit below 0 dBFS, changes the words and so the test. At rates other than 44.1 and 48 kHz the
192-sample definition puts the components at $f_s/4$ and $f_s/192$ (500 Hz at 96 kHz), which no source read here
measures. A new output rate makes the preset again at that rate, as for the DIM presets. To read a converter's
jitter, play the J-test into it and look at its analog output in the main page's spectrum, beside Table 98.

**Checks.** `gateway/checks/arb_table_check.cpp` checks both presets: 192 samples at the output's rate, every sample
Dunn's word exactly (16 and 24 bits), the $f_s/4$ line at $-3.0103$ dBFS, the lines $k = 1$, 33 and 63 at Eq. (181)'s
levels, no even line besides $f_s/4$, a mean of $-\tfrac12$ LSB, and the samples unchanged when prepared without
normalisation. `frontend/checks/generator_page_check.js` checks the presets offered and the reply's level, playback
and Normalise box. `frontend/checks/arb_live_check.py` (part 6) loads `jtest24` through the gateway's route and finds,
over one second of the engine's output ring, every frame equal to Dunn's 24-bit word in order (Windows, 48 kHz).

*References.* [J1] J. Dunn and I. Dennis, "The Diagnosis and Solution of Jitter-Related Problems in Digital Audio
Systems", AES 96th Convention, Amsterdam, February 1994, preprint 3868. [J2] Audio Precision, *System Two User's
Manual for APWIN version 2*, 1999, Chapter 9, "Special J-Test", p. 9-14 (the 2700 Series manual, 2004, pp. 114-115,
reads the same). [J3] J. Atkinson, "A Case of the Jitters", *Stereophile*, 1 January 2009, and its Figures 1 and 2.
[J4] J. Atkinson, "Jitterbuggin' 2020 Measurements", *Stereophile*, 2020, Figures 1 to 6.

"""

plan = ROOT / "notes/framework/framework_plan.md"
s = plan.read_text(encoding="utf-8")
anchor = "## 49. Loudspeaker Thiele"
if s.count(anchor) != 1 or "### 48.3 The J-test" in s:
    raise SystemExit("the anchor is not there once, or Section 48.3 exists")
s = s.replace(anchor, SECTION + anchor)
for a, b in [
    ("""Both are built: the short tables in Section 48.1, the file playback in Section 48.2, which leaves the short-table
contract unchanged.""",
     """Both are built: the short tables in Section 48.1, the file playback in Section 48.2, which leaves the short-table
contract unchanged. The J-test, a short table of exact samples, is Section 48.3."""),
]:
    if s.count(a) != 1:
        raise SystemExit(f"expected one occurrence of:\n{a}")
    s = s.replace(a, b)
plan.write_text(s, encoding="utf-8")

iface = ROOT / "notes/framework/interfaces.md"
t = iface.read_text(encoding="utf-8")
a = """- `GET /api/generator/table/preview?slot=k` returns up to 256 decimated samples for the miniature waveform preview in the Source dialog."""
b = a + """
- The presets `jtest24` and `jtest16` (`mode: "preset"`) are the J-test of the plan's Section 48.3: 192 samples at the output's rate, loaded without normalisation whatever `normalize` says; the reply adds `level_db: 0` and `sub: 1`, so that the page plays the words unchanged as a native loop."""
if t.count(a) != 1:
    raise SystemExit("interfaces.md: the preview line is not there once")
iface.write_text(t.replace(a, b), encoding="utf-8")
print("plan Section 48.3 and interfaces Section 12 written")
