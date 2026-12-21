## 129. Amplitude modulation of a wave folds back as predicted, and the fix has to make room for the sidebands

The user asked to consider fixing the folding that Section 128 predicted for amplitude modulation of a wave carrier,
on a branch of its own. Section 100.4 states the condition: a product is exact on any source as long as its lines
stay below $0.45 f_s$. Its band rule, Eq. (395), and the gateway's warning built on it (`gm_top_line` in
`gateway/src/genmod.cpp`) count the carrier as its fundamental $f_c$. A wave, though, has harmonics up to the
kernel's edge, and an arbitrary waveform played as a cycle up to $0.45 f_s$, so the product's sidebands on those
harmonics cross $f_s/2$ unseen. This section measures the folding on the engine itself, states the rule a fix has to
keep, and gives the cases for the fix. Nothing in the program is changed yet.

### 129.1 The engine folds back as predicted, up to 29.5 dB below the fundamental

A probe drives the real `gen_add_wave`, `gen_mod_attach`, `gen_mod_set` and `gen_render`: a band-limited 50 % square
of 997 Hz at 48 kHz, modulated 100 % by the row's own sine with the band the gateway sends, $0.45 f_s - f_c$
(`scripts_archive/am_fold/am_fold_probe.cpp`, built on this computer with `probe_am_windows.cmd`). One second of
output, whole periods of every line, goes through an FFT with 1 Hz bins. Every bin that is neither a harmonic
$997 k$ nor a sideband $|997 k \pm f_m|$ below $f_s/2$, for odd $k$, is a line folded back (`am_fold_lines.py`).
Table 321 gives the largest one for each modulating frequency, beside the prediction of Section 128.2,
$(1/k)\, G(k f_0 / f_s)\, m/2$ for the highest harmonic whose sideband crosses $f_s/2$. The two agree to 0.1 dB
wherever the line stands above the square's own floor of about $-174$ dB. Up to 5 kHz the folded lines land between
20 kHz and $f_s/2$; at 10 kHz they also land below 20 kHz, $-31.6$ dB at 19 050 Hz (Figure 387).

*Table 321. The largest folded line of a 997 Hz square at 48 kHz amplitude-modulated 100 % by a sine of $f_m$, as the
engine plays it, re the fundamental, beside the prediction.*

| $f_m$ (Hz) | Largest folded line | Its frequency (Hz) | Predicted | Largest below 20 kHz |
|---|---|---|---|---|
| None | $-174.6$ dB (the square's own floor) | 23 075 | | $-174.8$ dB at 19 087 Hz |
| 1000 | $-173.9$ dB (the floor) | 23 075 | $-179.9$ dB at 22 075 Hz | $-176.9$ dB |
| 3001 | $-72.3$ dB | 22 068 | $-72.3$ dB | $-179.2$ dB |
| 5003 | $-33.7$ dB | 22 060 | $-33.7$ dB | $-176.6$ dB |
| 10 007 | $-29.5$ dB | 23 038 | $-29.5$ dB | $-31.6$ dB at 19 050 Hz |

![Figure 387](figures/framework_am_fold_lines.png)

*Figure 387. The lines of a 997 Hz square at 48 kHz amplitude-modulated 100 % by a sine of 5003 Hz, as the engine
plays it: the product's own lines and the lines folded back.*

### 129.2 The carrier's top line and the modulator's must share the band

The product of a carrier with lines up to $f_{\mathrm{top}}$ and a modulating signal with lines up to $B_m$ has lines
up to their sum, so Eq. (395) generalises to

$$
f_{\mathrm{top}} + B_m \le 0.45\, f_s ,
\tag{497}
$$

$f_{\mathrm{top}} = f_c$ for a tone and $B_m = f_m$ for a sine. For the 997 Hz square modulated by a sine of 5003 Hz at
48 kHz, the carrier may keep its lines up to $21\,600 - 5003 = 16\,597$ Hz, its odd harmonics up to the 15th at
14 955 Hz, and gives up the 17th to the 21st. A triangle, square or sawtooth modulator has lines without end, cut today
at the band $0.45 f_s - f_c$ (Section 100.11, item 4). With the carrier at its full band nothing would be left for
them, and with them at today's band the carrier would keep its fundamental alone, so Eq. (497) needs a split of the
band between the two.

### 129.3 The cases for the fix

The engine already plays a wave from its harmonics while its phase is modulated, below $0.45 f_s$ at the highest
instantaneous frequency (`harmonic_value`; Section 128.2). Playing an amplitude-modulated wave the same way, below
$0.45 f_s - B_m$ with the fade moved down alike, keeps Eq. (497) for any carrier frequency, and a table played as a
cycle takes the same path already. The work is one term per harmonic and frame: a square at 100 Hz keeps up to
$(21\,600 - B_m)/100$ harmonics, against the two corrections its edges take now (Table 318). Three other ways exist.
The edges' corrections can carry the modulating factor's derivatives, $J\, g^{(n)}(t_e)\, R_n$, which keeps the
carrier's whole band but needs residuals of many orders when $f_m$ is high and the derivatives of $g$, known only for
the row's own oscillator. The row can be played faster and filtered down, for any modulator, at several times the
work. Or the band rule can count the carrier's top line and only warn. A modulator whose band the gateway does not
know, another row or an input, needs its own case, and so do other carriers whose lines reach high: periodic noise or
a multitone up to the top of the band. Table 322 gives the cases; Figure 388 shows the first.

*Table 322. The decisions for keeping an amplitude-modulated carrier's sidebands below $0.45 f_s$, each with its cases
and what follows.*

| Decision | Cases | What follows |
|---|---|---|
| How the carrier is limited | A wave played from its harmonics below $0.45 f_s - B_m$, as under phase modulation, recommended | Nothing folds; the carrier loses its lines above $0.45 f_s - B_m$; one term per harmonic and frame |
| | The edges' corrections with the modulator's derivatives | The carrier's whole band kept; residuals of high order; the row's own oscillator only |
| | The row played faster and filtered down | Any modulator; several times the work |
| | Warn only, the band rule counting the carrier's top line | Nothing changes in the sound; the page says what folds |
| The split for a triangle, square or sawtooth modulator | The modulator keeps today's band, $0.45 f_s - f_c$ | The carrier keeps its fundamental alone |
| | Half of $0.45 f_s$ each | Both keep half the band |
| | A band for the modulator set by the user | Any split; a field more in the dialog |
| A modulator of unknown band (another row, an input) | Warn and play as now | Folding possible, said on the page |
| | Taken as the full band | The carrier keeps its fundamental alone |
| | A band set by the user | As for the own modulator's split |
| Other carriers with high lines (periodic noise, multitone, white noise) | Warn, the band rule counting each kind's top line | The page says what folds; noise folds into noise |
| | Leave as now | No change |

![Figure 388](figures/framework_am_fold_flow.png)

*Figure 388. The proposed fix: the gateway finds the modulator's top line, and the wave plays from its harmonics below
the band less that line before the product, so that no line folds back.*
