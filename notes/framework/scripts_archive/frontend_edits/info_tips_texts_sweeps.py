"""The Sweeps page's and the Files page's information tips written again (interfaces.md, Section 9.3): every symbol
defined in the tip and named by the control that sets it, the facts checked against sweeps.js, files.js and the
gateway's sweeper.cpp, sweep_calc.cpp, measure.cpp, input_filter.cpp, files.cpp and files_data.cpp. Prose with LaTeX
($...$ inline, $$...$$ display), converted to MathML by info_tips_apply.py. TIPS maps (page, id) to the text."""

TIPS = {}

TIPS["sweeps.html", "sw-help"] = r"""Each step sets the stimulus to its level $L$, in dBFS peak at the generator (a full-scale sine is 0 dBFS), and
to its frequency $f$, on the Outputs ticked. Its block starts Settle (ms) after the stimulus reaches the Response input
by the delay kept (Align time), or without one Settle (ms) after the step's command, counted in input frames, and lasts
Dwell (ms) or 16 periods of the step's lowest tone, whichever is longer (of two tones the lower: for SMPTE, DIN and
AES17 the method's tone, or $f$ where that is lower; for CCIF $f$): $N$ frames of the Response input (and of the
Reference input unless it is None), $N$ being that time times the sample rate $f_s$, which the input and the output
must share. The engine's demodulator reads
the fundamental and harmonics 2 to $K$ of the block coherently, $K$ being Harmonics up to, only harmonics below
$0.49\,f_s$ counted. For Tone it reads them against the Tone generator's phase with the Window chosen; for two tones
it reads each tone alone with Hann. THD+N, the noise and the SNR come from the block's spectrum (7-term
Blackman-Harris window) in the band set under Measurements on the Scope and spectrum page (Band from, Band to); for
two tones the intermodulation comes from the same spectrum. The levels run from Start level to Stop level in steps of
Level step, the last falling short of Stop level by less than a step. The frequencies are the one typed with
Frequencies One, or with Range they run from the start to Stop (Hz), evenly spaced on a logarithmic axis with both
ends included and at least Points per decade. The two lists make the steps, one inner sweep of the inner list for
each value of the outer list as Order sets, at most 10 000 000 steps. Each tone must lie inside that band (for two
tones, from Band from to $0.49\,f_s$). A step whose
block holds a break in the input (zeros written for a gap or a silent packet, a discontinuity, a new session or a
change of the input filter) says so in the cursor's line. The stimulus's own settings are kept before the sweep and
put back after it, except after Stop output or when the engine went away."""

TIPS["sweeps.html", "sw-stimulus-help"] = r"""With Tone, the Generator page's Tone generator (tone 1) plays a sine of the step's level and frequency on the
Outputs ticked, its phase 0 at output frame 0. With SMPTE, DIN, AES17 or CCIF, two tones play on the Outputs ticked as
a multitone on the first of Source 1 to 6 that is neither on nor playing (its row on the Generator page reads Sweep
stimulus meanwhile; with all six on or playing the sweep is refused). They have zero phases, and the step's level $L$
(dBFS) is the peak of the two together, $a_\mathrm{low}+a_\mathrm{high}=10^{L/20}$ FS, where $a_\mathrm{low}$ and
$a_\mathrm{high}$ are the lower and the upper tone's peak amplitudes. Each tone is moved to the nearest multiple of
$f_s/P$, with $f_s$ the sample rate and $P$ the smallest power of two of frames that lasts at least 1 s, so it moves by
at most 0.5 Hz. The step's frequency $f$ is typed in Upper tone (Hz) for SMPTE, DIN and AES17 and in Lower tone (Hz)
for CCIF (with Frequencies Range, each frequency from that field's start to Stop (Hz)). SMPTE plays 60 Hz and $f$, DIN
250 Hz and $f$, and AES17 (modulation distortion) 41 Hz and $f$, each with $a_\mathrm{low}=4\,a_\mathrm{high}$. CCIF
plays $f$ and $f+1$ kHz at equal amplitudes. Choosing one of them with Frequencies One puts its standard frequency in
the field: 7 kHz for SMPTE, 8 kHz for DIN, 7993 Hz for AES17 and 19 kHz for CCIF (19 and 20 kHz). The filter in that
row's filter box on the Generator page's Block diagram applies to the stimulus."""

TIPS["sweeps.html", "sw-input-help"] = r"""Raw is the converter's input. While compensation is on (On in the Calibration page's Compensation panel) and the
Response input has an equaliser, the gateway runs that equaliser on the block for THD+N, the noise and the SNR; it also
multiplies the levels and the harmonics by the equaliser's gain and adds its phase to the phase, each at its own
frequency. Filtered is the engine's filtered input, after the Filters page's input filter (High-pass, Low-pass,
Imported coefficients) and, while compensation is on, the equaliser. THD+N, the noise and the SNR are then those of the
filter's band, and the levels, the harmonics and the phase are divided by the filter's response without the
equaliser's, each at its own frequency. Filtered can be chosen only while the Filters page applies a filter. Clipping
is judged on the Response input's raw samples either way."""

TIPS["sweeps.html", "sw-order-help"] = r"""Levels first makes a sweep of level, from Start level to Stop level, at each frequency of the range, one curve per
frequency. Frequencies first makes a sweep of frequency over the range at each level, one curve per level. The key
above the plots names each curve by its frequency or its level. Order shows only with Frequencies set to Range and
more than one level; with one frequency the sweep is one of level, and with one level one of frequency. A stop rule
ends the inner sweep it acts in, and the next one starts."""

TIPS["sweeps.html", "sw-window-help"] = r"""For Tone, the demodulator's window gives the fundamental (the received and reference levels, the gain and the phase)
and the harmonics up to Harmonics up to, all fitted together with a constant by least squares against the Tone
generator's phase. A bin is $f_s/N$, with $f_s$ the sample rate and $N$ the block's frames (Dwell times $f_s$), and
$f$ is the step's frequency. Whole periods weights by 1 the largest whole number $m$ of periods of $f$ that the block
holds, its first $\mathrm{round}(m f_s/f)$ frames: a noise bandwidth of 1 bin of those frames, so a harmonic carries
about $10\log_{10}15=11.8$ dB less noise than when it is read from the block's spectrum as the sum over the 15 bins
of its main lobe. Hann weights the whole block by $0.5-0.5\cos(2\pi i/N)$ at frame $i$, a noise bandwidth of 1.5 bins,
$10\log_{10}(15/1.5)=10.0$ dB less than those 15 bins. THD+N, the noise and the SNR keep the spectrum's 7-term
Blackman-Harris window whatever is chosen. Two tones are read with Hann whatever is chosen, each tone alone, so that
neither leaks into the other's reading."""

TIPS["sweeps.html", "sw-target-help"] = r"""In a sweep of level, the Readings' row At $x$ % THD+N gives the generator's level at which THD+N reaches this value
$x$, going up from the step of least THD+N. THD+N in dB is compared with $20\log_{10}(x/100)$ and interpolated
linearly against the level between the two steps on either side. Steps whose input clipped are left out. THD+N in %
is 100 times the amplitude ratio whose $20\log_{10}$ the THD+N plot shows in dB."""

TIPS["sweeps.html", "sw-stops-help"] = r"""An inner sweep always ends at the first step whose Response input reaches 0.999 FS in a raw sample of its block.
Each other rule acts only while its box is ticked. With THD+N above (dB), the sweep ends at the first step whose THD+N
exceeds that value; THD+N is measured for Tone only. With Gain fallen by (dB), in a sweep of level, it ends at the
first step whose gain lies more than that below the median gain of the earlier steps of that inner sweep that stand
clear of the noise, once there are at least three of them. A step stands clear when its input did not clip and its SNR
exceeds 40 dB, or, for two tones, which have no SNR, when it has a gain. The step that met a rule stays in the record,
ringed on the plots, and the rest of its inner sweep is skipped. The output limits act at the generator's outputs,
$V_\mathrm{rms}=K s$ and $P=V_\mathrm{rms}^2/R$: $K$ is the largest Factor (V/FS) on the Calibration page among the
Outputs ticked, $R$ is Into (Ω), and $s$ is the stimulus's rms in FS, $10^{L/20}/\sqrt{2}$ for a tone of level $L$
(dBFS) and $\sqrt{(a_\mathrm{low}^2+a_\mathrm{high}^2)/2}$ for two tones of peak amplitudes $a_\mathrm{low}$ and
$a_\mathrm{high}$. Output above (V rms) caps $V_\mathrm{rms}$ and Output above (W) caps $P$. Every step is checked
against them before the sweep starts; a sweep with a step beyond them, or with an output ticked that has no Factor, is
refused, naming the step or the output."""

TIPS["sweeps.html", "sw-align-help"] = r"""The Sweeps page shares the delay kept with the FRA page: the lag $\ell$, in samples, between the input's and the output's sample counts for the same sample of the stimulus, the streams' own offset, new each time a stream opens, plus the path's delay. Align delay here plays a burst of uniform noise of peak $A_g=10^{L/20}$, $L$ the sweep's highest level (dBFS), for the Align time (s) $T$ on the Outputs ticked, and finds it on the Response input by cross-correlation with the burst as played; it counts as found when the correlation at the peak reaches $6/\sqrt{N}$, $N=Tf_s$ the burst's samples and $f_s$ the sample rate. The Align time is the FRA page's, shared. With a delay kept, each step's block starts Settle (ms) after the stimulus's change reaches the Response input, at its output sample count plus $\ell$, and the tone's phase is read against the Tone generator's phase $\ell$ samples earlier. A sweep without a Reference input and without a delay kept aligns first, in the same way, before its first step. With a Reference input a sweep uses a delay kept and never aligns; without one it runs as before, its block starting Settle (ms) after the step's command, counted in input frames, and its phase read through the Output-to-input offset $\Delta$ set on the Lock-in page. The line gives the delay kept in ms and in samples, its quality and when it was taken, and × forgets it for both pages. It is kept until either stream reopens: align again after changing the path."""

TIPS["sweeps.html", "sw-units-help"] = r"""Full scale (dBFS, FS) holds until another unit is chosen here; the choice is kept for this page, and the list offers
only what the calibration in force allows. Under Volts (dBV, V) or Volts (dBu, V) each level moves to its connector
with its channel's Factor $K$ (V/FS) on the Calibration page, $L_\mathrm{dBV}=L_\mathrm{dBFS}+20\log_{10}(K/\sqrt{2})$
and $L_\mathrm{dBu}=L_\mathrm{dBV}+2.2185$ dB. The generator's levels read at the lowest-numbered of the Outputs
ticked, the received level at the Response input and the reference level at the Reference input. Under Pascals (dB
SPL, Pa) the received and reference levels read in dB SPL, $L_\mathrm{dBFS}+L_\mathrm{FS}$, with $L_\mathrm{FS}$ the
input's Full-scale sine (dB SPL) on the Calibration page; the generator's levels read in dBV. For two tones these are
the levels of a sine of the pair's peak. The gain becomes dB re 1 V/V (dB re 1 Pa/V under Pascals), with
$20\log_{10}(K_\mathrm{in}/K_\mathrm{out})$ added for the input's and the output's factors, and reads in dB re FS/FS
when either factor is missing. A channel without what the choice needs stays in dBFS. THD+N, THD, the harmonics, the
SNR and the intermodulation are ratios and do not change. The plots, the Readings and Save CSV follow the choice; the
CSV keeps the dBFS columns beside the converted ones and names the calibration. The level fields stay in dBFS, which is
what the engine is sent."""

TIPS["sweeps.html", "sw-axis-help"] = r"""Generator level is the step's level $L$, dBFS peak (a full-scale sine is 0 dBFS). Under Volts it reads
$L+20\log_{10}\left(K_\mathrm{out}/\sqrt{2}\right)$ dBV, and 2.2185 dB more in dBu, at the lowest-numbered of the
Outputs ticked, $K_\mathrm{out}$ being its Factor (V/FS) on the Calibration page; under Pascals it stays in dBV.
Received level is the fundamental's level $L_\mathrm{in}$ on the Response input, and Reference level the same on the
Reference input (the device's input voltage, when that input is wired there), both in the Units chosen; for two tones
each is the peak of the pair. Power into a load is the power that the received level puts into the resistance $R$
typed in R (Ω),
$$P=\frac{\left(K_\mathrm{in}\,10^{L_\mathrm{in}/20}\right)^{2}}{2R},$$
in W on a logarithmic axis, with $L_\mathrm{in}$ in dBFS and $K_\mathrm{in}$ the Response input's Factor (V/FS, an
attenuator included) whatever the Units. Frequency is the step's frequency $f$ as typed, in Hz on a logarithmic axis.
A measured axis (Received level, Reference level, Power into a load) draws a step only where its value lies above that
of the step drawn before it in the same inner sweep, in the order measured. A step where the device folded back stays
in the record and the CSV, and the note beside the key says how many were not drawn."""

TIPS["sweeps.html", "sw-p-level-help"] = r"""The fundamental's level on the Response input is $20\log_{10}a_1$ dBFS, $a_1$ being its peak amplitude in FS as
the engine's demodulator reads it with the Window chosen, corrected as Input says; a full-scale sine reads 0 dBFS. Under
Units it reads in dBV, $20\log_{10}a_1+20\log_{10}(K/\sqrt{2})$ with $K$ the input's Factor (V/FS), in dBu (2.2185 dB
more) or in dB SPL, $20\log_{10}a_1+L_\mathrm{FS}$ with $L_\mathrm{FS}$ the input's Full-scale sine (dB SPL), both from
the Calibration page. For two tones it is $20\log_{10}(a_\mathrm{low}+a_\mathrm{high})$, the peak of the pair, each
tone read alone with Hann. Its bend below a line of slope 1 against Generator level is the device's compression."""

TIPS["sweeps.html", "sw-p-gain-help"] = r"""The gain is the received level $L_\mathrm{in}$ less the generator's level $L$ (the step's level), both in dBFS,
$G=L_\mathrm{in}-L$ in dB. Under Volts it reads in dB re 1 V/V (dB re 1 Pa/V under Pascals), with
$20\log_{10}(K_\mathrm{in}/K_\mathrm{out})$ added, $K_\mathrm{in}$ being the Response input's Factor and
$K_\mathrm{out}$ that of the lowest-numbered of the Outputs ticked; with either missing it reads in dB re FS/FS. The
Readings take as the small-signal gain $G_0$ the median gain of the inner sweep's steps whose input did not clip and
whose SNR exceeds 40 dB (for two tones, which have no SNR, every unclipped step). The 1 dB compression point lies
where, going up in level from the lowest such step, the gain first falls to $G_0-1$ dB, interpolated linearly between
the two steps around it."""

TIPS["sweeps.html", "sw-p-thdn-help"] = r"""THD+N comes from the block's power spectrum on the Response input (7-term Blackman-Harris window, the block's mean
removed; a bin is $f_s/N$, with $f_s$ the sample rate and $N$ the block's frames). $P_1$ is the fundamental's power,
that of the largest line in the band summed over its main lobe of 15 bins, and $P_\mathrm{band}$ the power summed over
the band from Band from to Band to under Measurements on the Scope and spectrum page (at most $f_s/2$, from above the
lobe of 0 Hz). THD+N is $10\log_{10}\left((P_\mathrm{band}-P_1)/P_1\right)$ dB, the harmonics and the noise together
over the fundamental; the cursor's line adds it in %, $100\sqrt{(P_\mathrm{band}-P_1)/P_1}$. It is measured for Tone
only, and a step whose largest line lies more than 14 bins from its frequency has none. As the level rises it falls
1 dB per dB where the noise rules and rises 2 dB per dB where a cubic distortion does."""

TIPS["sweeps.html", "sw-p-thd-help"] = r"""THD is $20\log_{10}\left(\sqrt{a_2^2+\cdots+a_K^2}/a_1\right)$ dB, with $a_k$ the peak amplitude of harmonic $k$
on the Response input, read coherently by the engine's demodulator with the Window chosen and corrected as Input says;
$K$ is Harmonics up to, and only harmonics below $0.49\,f_s$ count ($f_s$ the sample rate). The cursor's line adds it
in %, $100\sqrt{a_2^2+\cdots+a_K^2}/a_1$. It is measured for Tone only."""

TIPS["sweeps.html", "sw-p-harmonics-help"] = r"""Each harmonic's amplitude over the fundamental's is $20\log_{10}(a_k/a_1)$ dBc for $k=2$ to 5, with $a_k$ the peak
amplitudes on the Response input as the engine's demodulator reads them with the Window chosen, corrected as Input
says. A harmonic above Harmonics up to, or at $0.49\,f_s$ or above ($f_s$ the sample rate), has none. The line's
pattern tells the harmonic, solid the 2nd, dashed the 3rd, dotted the 4th and dash-dot the 5th; the colour tells the
inner sweep. The harmonics are measured for Tone only."""

TIPS["sweeps.html", "sw-p-phase-help"] = r"""The fundamental's phase $\theta$ is in degrees, from −180 to 180. The demodulator fits the Response input as
$a_1\sin\left(\varphi(n-\ell)+\theta\right)$ over the block's frames $n$, where $\varphi(n)$ is the Tone generator's
(tone 1's) phase at output frame $n$ and $\ell$ is the delay kept (Align time), in frames, or without one the
Output-to-input offset $\Delta$ measured or set on the Lock-in page, so that the offset between the output's and the
input's frame numbers, with the path's delay that each holds, is taken out. As Input says, the
equaliser's phase at the step's frequency is added (Raw, with compensation on) or the filter's is taken off
(Filtered). The phase is measured for Tone only."""

TIPS["sweeps.html", "sw-p-snr-help"] = r"""The SNR is $10\log_{10}(P_1/P_N)$ dB, from the block's power spectrum on the Response input (7-term
Blackman-Harris window; a bin is $f_s/N$, with $f_s$ the sample rate and $N$ the block's frames). $P_1$ is the
fundamental's power over its main lobe of 15 bins. $P_N$ is the noise in the band from Band from to Band to under
Measurements on the Scope and spectrum page: the mean power of the band's bins outside the lobes of the fundamental and
of harmonics 2 to $H+1$, with a guard of 7 more bins on each side of each lobe, times the number of the band's bins.
$H$ is Harmonics under those Measurements, not this page's Harmonics up to. The SNR is measured for Tone only. The
Readings' small-signal gain takes the steps whose SNR exceeds 40 dB."""

TIPS["sweeps.html", "sw-p-imd-help"] = r"""Intermodulation is measured for two tones only, each value in dB as $20\log_{10}$ of an amplitude ratio. The block's
power spectrum on the Response input (7-term Blackman-Harris window) is read over the band from Band from (under
Measurements on the Scope and spectrum page) to $0.49\,f_s$, $f_s$ being the sample rate. Its two largest lines are the
tones $f_1<f_2$, of amplitudes $A_1$ and $A_2$, and $A(f)$ is the amplitude of the product at $f$, each from the power
over its main lobe of 15 bins; a product whose lobe leaves the band or overlaps a tone's lobe is left out. The method
follows the ratio $f_2/f_1$. Above 7, as for SMPTE, DIN and AES17 at their standard frequencies,
$$d_2=\frac{\sqrt{A(f_2-f_1)^2+A(f_2+f_1)^2}}{A_2},\qquad d_3=\frac{\sqrt{A(f_2-2f_1)^2+A(f_2+2f_1)^2}}{A_2},$$
and IMD is the root-sum-square of all four sidebands over $A_2$. Below 2, as for CCIF with its lower tone above 1 kHz,
$$d_2=\frac{A(f_2-f_1)}{A_1+A_2},\qquad d_3=\frac{A(2f_1-f_2)+A(2f_2-f_1)}{A_1+A_2},$$
$$\mathrm{IMD}=\frac{\sqrt{A(f_2-f_1)^2+A(2f_1-f_2)^2+A(2f_2-f_1)^2}}{\sqrt{A_1^2+A_2^2}}.$$
From 2 to 7, IMD is the root-sum-square of the products at $f_2\pm f_1$, $|2f_1-f_2|$, $2f_1+f_2$ and $2f_2\pm f_1$
over $\sqrt{A_1^2+A_2^2}$, with no $d_2$ or $d_3$. The line is solid for IMD, dashed for $d_2$ and dotted for $d_3$."""

TIPS["sweeps.html", "sw-readings-help"] = r"""There is one block per inner sweep, named by its frequency in a sweep of level and by its level in a sweep of
frequency. The gateway computes it when the sweep ends, from that inner sweep's steps whose Response input did not
clip; $L$ is the generator's level, dBFS peak. Gain is the small-signal gain $G_0$, the median gain of the steps with
an SNR above 40 dB (for two tones, which have no SNR, of every step). 1 dB compression is the level $L$ where, going up
from the lowest such step, the gain first falls to $G_0-1$ dB, interpolated linearly between the two steps around it;
the row below gives the received level there. At $x$ % THD+N, $x$ being THD+N reading (%), is the level where THD+N,
going up from its least, reaches $20\log_{10}(x/100)$ dB, interpolated linearly in dB. Least THD+N gives it in dB and
%, with the level (in a sweep of level) or the frequency (in a sweep of frequency) of its step. Dynamic range is
$-L-\mathrm{THD{+}N}$ in dB at the step whose $L$ lies nearest −60 dBFS and within 1 dB of it. Largest without
clipping is the highest $L$ among the steps whose block stayed below 0.999 FS. Clipping at gives the $L$ of the first
step that clipped, and Stopped by names the stop rule that ended the inner sweep. A sweep of frequency gives only the
gain and the least THD+N with its frequency, besides Stopped by. Levels are in the Units chosen."""

TIPS["files.html", "snap-about"] = r"""A snapshot (Take a snapshot) keeps the results the gateway has now, with all its settings (its state message): the
scope's samples, the spectrum and the correlation, the measurements, the generator's preview, the frequency responses
(stepped sine; the impulse and its gated response), the lock-in's demodulators and history, the meters' newest
interval and the Impedance page's result. The Sweeps page's result and the Meters trend log are not taken. A snapshot
is named snap-YYYYMMDD-HHMMSS by the local time. The newest 20 stay in this list; an older one leaves it and is lost
unless it was saved. Saved, it is the folder snapshots/NAME of the data folder, with settings.json and, as Saving
says, one CSV file per result and snapshot.h5. Save each snapshot to the data folder at once saves it as it is
taken."""

TIPS["files.html", "csv-about"] = r"""Each link downloads that result as it is now as a CSV file. Three lines starting with # give its title, its unit and
its settings as JSON with the calibration in force; then come the column names and one row per point or per table row.
The values are in full scale (FS, dBFS). Where the calibration in force has a channel's Factor (or an input's
Full-scale sine in dB SPL), columns with the same values in volts or pascals are added, their names ending in the unit.
The links are grouped by the page that shows each result and named as that page names it, and a link's tooltip says
what it holds; a result this page does not name is listed under Other by its key. A result that has not arrived yet
has no link."""
