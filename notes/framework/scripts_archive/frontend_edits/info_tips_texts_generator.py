"""The Generator page's information tips written again (interfaces.md, Section 9.3): every symbol defined in the tip and
named by the control that sets it, the facts checked against generator.js, genfilter.js, filterblocks.js, polezero.js,
fftdialog.js, knob.js, units.js and the engine's generator.cpp, gen_commands.cpp, gen_filter.cpp, passthrough.cpp,
output.cpp and engine_main.cpp, and the gateway's generator.cpp, genfilter.cpp, genfilter_design.cpp, preview.cpp,
processing.cpp, measure.cpp, arb_table.cpp and arb_stream.cpp. Prose with LaTeX, converted by info_tips_apply.py. TIPS
maps (page, id) to the text.

Three of the page's tips stay plain text, without LaTeX, because generator.js writes them with textContent: units-about,
whose text generator.js reads at load and writes again with a sentence appended when an output has no calibration factor
(MathML would be flattened there); pv-meas-about, which generator.js replaces at load (its text here is the full-scale
variant that generator.js writes); and d-units and t-units, which are empty in the page and are written by unitInfo
(JS below)."""

TIPS = {}

TIPS["generator.html", "diagram-about"] = r"""Input 1 and Input 2, at the left, play their input on the outputs ticked at
their crossings, the check boxes where the row's line meets each output's bus; Input 2's row shows when the input stream
has two channels or more. Each plays its input after the Filters page's filter and the calibration's equaliser (Signal:
Filtered) or as the interface gives it (Raw), times its Gain (dB), through its own filter box, and summed in Σ with the
other rows on each output before the level limit. Output frame $n$ plays input frame $n-L$, the offset $L$ in frames
being chosen when the pass-through starts: the least the interface allows plus the Margin, or what gives the Latency set,
both in the Pass-through box of the row's Settings…, whose line shows the latency from input jack to output jack. Their
rows stay; the On box starts and stops them."""

# Plain text: generator.js reads this text at load (UNITS_ABOUT) and writes it again with a sentence appended.
TIPS["generator.html", "units-about"] = r"""Units shows levels in Full scale (dBFS, FS), or in Volts (dBV, V) or Volts
(dBu, V), offered where the calibration in force gives an output its factor K, the volts at its connector for a sample
of 1 FS; the choice is kept in this browser for this page. In volts, a level L in dBFS shows as L + 20 log10(K/√2) dBV,
2.2185 dB more in dBu (0 dBu = √0.6 V): the rms at the connector of a sine, a sweep, each tone of a multitone and the
noises, and for a square, triangle, sawtooth, sequence or arbitrary waveform, whose level is a peak, the rms of a sine of
that peak; the field in volts beside it gives that rms, or the peak K·10^(L/20), twice that for a square's or pulse's
peak to peak. A value in FS, a DC value, the trigger level or a sample, shows as K times it in V. A source or tone
converts with the first output it plays on, the lowest ticked at its crossings. Levels can be typed in these units, and
the page still sends dBFS and FS. The preview converts each output with its own K when every output has one, and
otherwise stays in full scale."""

TIPS["generator.html", "row-add-full"] = r"""Every tone slot (Tone 2 to 4) and every source slot that is not an input's
(Source 1 to 6; Sources 7 and 8 are the rows Input 1 and Input 2) has a row. Remove a row with its × button to add
another."""

TIPS["generator.html", "pv-about"] = r"""What the engine gives the output device, read back from its output: on each output,
the sum of every row ticked at that output's crossing (the tones, the sources, the inputs' pass-through and the FRA
stimulus), after the level limit, which clips each sample at the level set when the engine starts (full scale, 0 dBFS,
unless lowered there). The samples read in FS, or in V when Units is in volts and every output has a factor K, the volts
at its connector for 1 FS. With a trigger, time 0 is the trigger point, a tenth of the Time span from the left edge."""

TIPS["generator.html", "pv-trig-help"] = r"""Free running shows the newest Time span of output without a trigger. Output N,
rising edge puts time 0, a tenth of the span from the plot's left edge, where output N rises through the Trigger level
(FS, or V at that output's connector). Tone k, phase (Tone 1 the tone generator, Tones 2 to 4) and Source n, phase put
it where that tone's or source's own phase, counted from output frame 0, passes the Trigger phase (degrees). The
generator gives that phase, so the phase trigger needs no signal at the outputs; it is the phase before the row's
filter, whose phase shift moves the trace against it. 0 degrees is a sine's rising zero crossing, a square's rising
edge, a triangle's lowest point, a sawtooth's step down and the first sample of an arbitrary waveform's cycle; the list
offers the source rows that keep a phase, Square, triangle, sawtooth and Arbitrary waveform in Cycle (alias-free
harmonic). When the chosen tone or source does not play or no longer keeps a phase, the preview falls back to the
rising edge of the output last chosen in this list (Output 1 if none), at the Trigger level, and says so beside the time
plot's heading."""

# Plain text: generator.js (previewUnitTexts) replaces it at load with the variant of the units in force; this is the
# full-scale variant it writes.
TIPS["generator.html", "pv-meas-about"] = r"""Each column is one output, over the newest frames x of that output, as many
seconds as the line gives. RMS (dBFS) is 20 log10(√2·x_rms), so that a full-scale sine reads 0 dBFS; Peak (FS) is the
largest |x|; DC (FS) is the mean; Crest factor is the largest |x| over the rms; Frequency (Hz) comes from the crossings,
after a mean over one period of the strongest line has taken out what is slower. The largest tone comes from the Output
spectrum instead, with the FFT length, Window and Averaging of Preview settings: the strongest bin above 10 Hz, Largest
tone (Hz) the power-weighted centre of the window's main lobe around it, and Largest tone (dBFS) from the lobe's power
divided by the window's ENBW in bins, read as a sine's peak in dBFS, so that a sine of peak A FS reads 20 log10 A."""

TIPS["generator.html", "knob-about"] = r"""Click a digit to choose it, then + or − to step it; a step carries into the next
digit and stops at the field's limits: a frequency from 1 Hz to the last millihertz below half the output's sample rate,
a level in dB from 160 dB below its largest value up to it, a level in volts from 1 µV. The arrow keys Left and Right
choose the digit, Up and Down step it; the mouse wheel over a digit steps that digit. A level can be stepped in its other
form, chosen in the list beside the digits: a level in dBFS as FS, one in dBV or dBu as V rms (0 dBu being
$\sqrt{0.6}$ V), one in volts as dBV. Each step writes the field and goes to the gateway as a typed value does, at most
every 50 ms: a tone or source that plays changes with a short cross-fade, and one that is off takes the value for its
next start, as the line under the digits says."""

TIPS["generator.html", "fft-about"] = r"""Each row is one FFT length $N$ (Points) at the output stream's sample rate $f_s$,
which the line above the table gives with the window's ENBW $B$ in bins,
$B=N\sum_n w[n]^2/\left(\sum_n w[n]\right)^2$ for the window $w[n]$. Bin is the spacing of the spectrum's points,
$f_s/N$. ENBW is $Bf_s/N$, the bandwidth over which a bin collects noise: noise of one-sided density $G$ (FS²/Hz) reads
$10\log_{10}\left(2GBf_s/N\right)$ dBFS in a bin, so a longer length or a window of smaller $B$ lowers the floor.
Segment is the stretch of output one FFT takes, $N/f_s$. New frame every gives how often a new FFT frame comes,
$N/(2f_s)$, as the preview's frames overlap by half, a fixed setting. A flat top reads a tone's level to within
0.01 dB wherever the tone lies between two bins. Flat top, HFT144D, HFT116D and HFT90D (Heinzel et al. 2002) end
smoothly at the segment's ends, so their leakage falls 18 dB per octave from −144, −117 and −90 dB; Flat top, SciPy
steps there, so a tone between bins leaks a skirt that falls only 6 dB per octave and changes from frame to frame. A
click on a row applies its length; the dialog stays open."""

TIPS["generator.html", "d-kind-help"] = r"""The level $L$ in dBFS is the field Peak level (dBFS), RMS level (dBFS, a
full-scale sine is 0) for the noises, or Peak level of each tone (dBFS) for a multitone. It is the peak,
$a=10^{L/20}$ FS, for Square, triangle, sawtooth, Sine sweep, Maximum-length sequence and Arbitrary waveform, and for
each tone of a Multitone; for White noise, Pink noise and Periodic noise it is the rms, $\sigma=10^{L/20}/\sqrt{2}$ FS,
so that noise at $L$ dBFS has the rms of a sine of peak level $L$. Below, $n$ is the output frame and $f_s$ the output
stream's sample rate. White noise has that rms over 0 to $f_s/2$ (one-sided density $2\sigma^2/f_s$ in FS²/Hz),
Gaussian or Uniform as Distribution chooses (Uniform has the crest factor $\sqrt{3}$); Pink noise (Voss-McCartney, 16
rows) falls by 3 dB per octave above about $f_s/2^{17}$; both are drawn from Seed and the output frame. A Multitone is
$$x[n]=\sum_i a\cos\left(2\pi k_i n/N+\varphi_i\right),\qquad k_i=\mathrm{round}\left(f_i N/f_s\right),$$
$f_i$ being the first four frequencies in Tones (Hz) and $N$ the Period (frames); a tone with $k_i=0$ or
$k_i\geq N/2$ is left out. Phases sets $\varphi_i$ to Zero, to Random, or to Schroeder's,
$$\varphi_i=-2\pi\sum_{l<i}(i-l)\,p_l,\qquad p_l=\frac{a_l^2}{\sum_m a_m^2},$$
with $i$ counting the tones from 0 in the order typed ($-\pi i(i+1)/M$ for $M$ equal tones), which keep the crest
factor, given on the state line, low. Periodic noise has every bin $k$ of its Period $N$ from
$\mathrm{ceil}\left(f_1N/f_s\right)$ to $\left\lfloor f_2N/f_s\right\rfloor$, $f_1$ being the Frequency (Hz) and $f_2$
the To frequency (Hz), at one magnitude (Spectrum: White) or at $1/\sqrt{k}$ (Pink), with random phases from Seed,
scaled to the rms $\sigma$. A Maximum-length sequence of Order $m$ is $\pm a$ with the period $2^m-1$ frames. These
three repeat from output frame 0, so an FFT of any $N$ consecutive frames of the first two holds whole periods and,
with the Rectangular window, sees no leakage. A Sine sweep from $f_1$, the Frequency, to $f_2$, the To frequency, in
$T$, the Length (s), plays $a\sin\phi(t)$ at the time $t$ from its start: Exponential
$\phi(t)=2\pi f_1\tau\left(e^{t/\tau}-1\right)$ with $\tau=T/\ln(f_2/f_1)$; Exponential, synchronized the same with
$f_1\tau$ rounded to a whole number and the length $\tau\ln(f_2/f_1)$, which the state line gives; Linear
$\phi(t)=2\pi\left(f_1t+(f_2-f_1)t^2/(2T)\right)$. Fade (ms) ramps both of its ends within $T$, and Repeat every (s, 0:
once) starts it again. In Square, triangle, sawtooth, with $d$ the Duty or symmetry (%) over 100, a square or pulse runs
from $-2ad$ to $2a(1-d)$, zero mean and peak to peak $2a$; a triangle runs from $-a$ to $a$, rising over the fraction
$d$ of each cycle; a sawtooth rises from $-a$ to $a$ and steps back; the engine band-limits all three, flat to
$0.40f_s$. An Arbitrary waveform plays its table times $a$, and DC plays its Value (FS). Sine moves the row to a free
tone slot (Tone 2 to 4), which the lock-in can take as its reference, with its frequency, level, phase, outputs and
filter."""

TIPS["generator.html", "d-ring-help"] = r"""Filtered plays the input after the Filters page's filter and the calibration's
equaliser, as the scope shows it; a change of that filter makes one input frame missing, so the output ramps to silence
and back over the Margin (at most the engine's ramp, 10 ms unless set when the engine starts). Raw plays the input as the
interface gives it."""

TIPS["generator.html", "d-gain-help"] = r"""The output at output frame $n$ is $g\,x_\mathrm{in}[n-L]$, the input frame read
$L$ frames earlier times $g=10^{G/20}$, with $G$ the Gain (dB) and $L$ the pass-through's offset in frames, chosen when
it starts (the Pass-through box below). A Gain above the Gain limit (dB), 0 dB unless raised there, is refused, so the
row amplifies only once the limit is raised. The level limit, set when the engine starts (full scale unless lowered
there), still clips the output."""

TIPS["generator.html", "d-cq-help"] = r"""The output is $y=s\,v+o$ in FS, with $v$ the quantity chosen in Value, $s$ the
Scale (FS per unit) and $o$ the Offset (FS). $v$ is the newest output of the fast demodulator chosen in Fast
demodulator (1 or 2; Lock-in page, Feedback): X (FS rms) and Y (FS rms), its in-phase and quadrature parts, R (FS rms),
$\sqrt{X^2+Y^2}$, or Phase (rad), the angle of $X+iY$; or Controller output, the feedback controller's actuator value in
its own units, valid while the controller is on. The value is taken at every block the engine renders for the output
and $y$ moves to it in a straight line over the block; while the value is not valid the last one is held, and until a
first valid value the row plays nothing. Ramp (ms) fades $y$ in and out, and the level limit clips it. Most interfaces
couple their outputs through a capacitor, so a slow value reaches the jack only as its changes: use an output coupled
down to DC."""

TIPS["generator.html", "d-tbl-play-help"] = r"""Cycle (alias-free harmonic) plays the table's $N$ samples as one cycle of a
waveform at the Frequency $f$, from the Phase (degrees) at output frame 0: its harmonics, from the table's DFT, are
summed in double precision at $kf$ for each harmonic $k$ with $kf$ below $0.45f_s$, $f_s$ being the output stream's
sample rate (those above $0.40f_s$ faded by a raised cosine; at most 2047 a frame), so that nothing aliases. The
table's mean (DC) and its Nyquist term are left out, and it needs at least 3 samples. Native rate (loop) plays the
samples one per output frame, from the first sample when it starts, again and again; Native rate (once) plays them
once, ramping out over the Ramp (ms), at most half the table, before the last sample. A WAV file or recording is read up
to 4 194 304 frames, about 87 s at 48 kHz, before any resampling."""

TIPS["generator.html", "d-vrms-about"] = r"""RMS gives, in V, $K$ times the rms of the wave as the engine defines it, with
$K$ the output's factor in V/FS and $a=10^{L/20}$ FS its level, $L$ in dBFS (the Level in dBV less
$20\log_{10}(K/\sqrt{2})$; in dBu 2.2185 dB less again). For a square or pulse of duty $d$, the Duty or symmetry over
100, which runs from $-2ad$ to $2a(1-d)$, so that Peak to peak (V) gives $2Ka$, it is $2a\sqrt{d(1-d)}$; for a triangle
of any symmetry and for a sawtooth $a/\sqrt{3}$; for a maximum-length sequence $a$; for an arbitrary waveform $a$ times
the prepared table's rms, its rms over its peak with Normalise peak ticked and its own rms as loaded without. The engine band-limits the square, triangle and sawtooth (flat to $0.40f_s$,
$-6$ dB at $0.45f_s$, $f_s$ being the output stream's sample rate), so their rms as played is lower by the harmonics it
leaves out: at 48 kHz, for a square 1 % at 1 kHz and 10 % at 10 kHz, for a pulse of duty 10 % 2.8 % and 36 %, for a
sawtooth 1.4 % and 13 %, for a triangle under 0.01 % and 0.7 %. The sequence is not filtered; an arbitrary waveform
played in Cycle (alias-free harmonic) loses its mean and its harmonics from $0.45f_s$."""

TIPS["generator.html", "d-tbl-rate-help"] = r"""For a WAV file or recording (Upload file or Data folder) whose sample rate
differs from the output stream's by more than 0.5 Hz, when it is loaded: Resample to output rate converts it once with a
Kaiser-windowed sinc ($\beta=9$, about −90 dB of aliasing, 24 samples of the lower rate on each side, cut off at 0.96 of
half the lower rate); Play natively (no resample) plays its samples one per output frame, so that its duration and every
frequency in it scale by the output's rate over the file's; Refuse if rate differs does not load it. A CSV or text file,
a preset and pasted samples carry no rate and are taken as they are."""

TIPS["generator.html", "d-tbl-norm-help"] = r"""Ticked, the loaded table is divided by its largest magnitude, so that its
peak is 1 and the level $a=10^{L/20}$ FS, $L$ being the Peak level (dBFS), is the peak played at Native rate; in Cycle
(alias-free harmonic) the table's mean and its harmonics from $0.45f_s$ ($f_s$ the output's sample rate) are left out,
so that the peak played can differ. Unticked, the samples are kept as loaded, in FS (1 a full-scale sample of the file),
and multiplied by $a$, so that Peak (V) and RMS give $a$ times their peak and their rms; the line under the waveform
gives their raw peak. A change prepares the loaded table again."""

TIPS["generator.html", "d-str-file-help"] = r"""A WAV or RF64 file (PCM of 8, 16, 24 or 32 bits, or float of 32 or 64
bits) or a recording in the gateway's data folder, read from disk while it plays, so that its length is not limited. A
file on this computer, chosen in From this computer, is sent to the gateway with Send and then plays as the folder's
files do; it is listed in File with "(sent)" and kept until the gateway stops. The list gives each file's channels, rate
and length."""

TIPS["generator.html", "d-str-pair-help"] = r"""For a file of two or more channels played from Channel 1 by a row with its
own transport (Plays with: Its own transport): Start or Play gives its Channel 2 a row of its own, in the first free
source slot, that plays with this one; this row keeps the lowest of its outputs and the new row takes the next. Each row
then has its own outputs and Gain (dB) on the diagram; while two rows or more play together, the engine plays them
without their filter boxes' filters."""

TIPS["generator.html", "d-str-with-help"] = r"""Plays with is Its own transport, or the row (Source n) whose transport
this row follows. Rows that play together start in the same output frame and share Play, Pause, the position and Loop;
each keeps its own outputs and Gain (dB), and together they play without their filter boxes' filters. To play two files
on two outputs, choose the second file on a row of its own and set it to play with the first. The first row's Rate
mismatch and Loop count for all, and the other rows hide theirs; at most 8 rows play together."""

TIPS["generator.html", "d-str-rate-help"] = r"""For a file whose sample rate is not the output stream's: Resample to output
rate converts it as it plays (a Kaiser-windowed sinc, $\beta=9$, about −90 dB of aliasing), Play natively (no resample)
plays it sample for sample at the output's rate, faster or slower, with every frequency scaled by the output's rate over
the file's, and Refuse if rate differs does not start it."""

TIPS["generator.html", "d-pmargin-help"] = r"""The Margin $T_m$ is added to the least offset $L_\mathrm{min}$ in frames that
the engine measures over the first second after the pass-through starts or is set again (the smallest offset at which
every block of that second found its input frames captured), so that the input frames are there when the render thread
reads them: with Latency 0 the offset is $L=L_\mathrm{min}+\mathrm{round}\left(T_m f_s\right)$, $f_s$ being the sample
rate. A shorter margin lowers the latency by the difference and makes missing frames, played as silence, likelier when
the capture thread wakes late. The ramps at missing frames last $T_m$, at most the engine's ramp (10 ms unless set when
the engine starts). On an ASIO driver the margin is left out of the offset, $L=L_\mathrm{min}$, 0 frames
there: the driver's callback takes in each input buffer before it fills the output buffer that plays next, so no input
frame can come late, and the latency is the driver's round trip alone. A Latency set is then refused only below
$L_\mathrm{min}$, and the margin sets only the ramps."""

TIPS["generator.html", "d-platency-help"] = r"""With 0 the offset is $L=L_\mathrm{min}+\mathrm{round}\left(T_m f_s\right)$
frames, the least the interface allows, measured each time the pass-through starts, plus the Margin $T_m$; output frame
$n$ plays input frame $n-L$. With a value $D$ in ms, $L=\mathrm{round}\left(Df_s/1000-\Delta\right)$, so that the
latency from input jack to output jack, $(L+\Delta)/f_s$, is $D$ in every run; it is refused if $L$ is below
$L_\mathrm{min}+\mathrm{round}\left(T_m f_s\right)$. $f_s$ is the sample rate and $\Delta$ the Lock-in page's
Output-to-input offset in frames, measured there or set by hand; while it is not set, $\Delta=0$ and the latency shown
leaves out the converters' and the drivers' part."""

TIPS["generator.html", "d-plimit-help"] = r"""The highest Gain (dB) a pass-through row may be set to, 0 dB unless raised,
so that a loop through the air from a loudspeaker to a microphone, whose coupling is below 0 dB, cannot howl; a higher
gain is refused. It takes any value in dB, comes into force with Set the pass-through, and holds for every start or
change of a row's gain after it is set."""

TIPS["generator.html", "d-pstate-help"] = r"""The state follows Pass-through: off (no input row plays), measuring (for one
second after a start or Set the pass-through, the engine finds the least offset $L_\mathrm{min}$ while the input rows
play silence), playing, refused (the Latency set gives an offset below $L_\mathrm{min}$ plus the Margin; silence), no
input, or rates differ (the input's and the output's sample rates differ; silence). While it plays, the line gives the
Latency $(L+\Delta)/f_s$ in ms, with "(offset not measured)" while the Lock-in page's Output-to-input offset $\Delta$ is
not set and counts as 0; $L$, the offset in frames by which output frame $n$ plays input frame $n-L$; the headroom in
ms, how far the newest captured input frame is ahead of the last one the block being rendered needs, and in brackets its
least since $L$ was chosen; the drift, the smallest headroom of the last whole second less that of the first, in
frames, which stays near 0 on one clock and grows when the input and the output run from different clocks; and
missing, the input frames played as silence since $L$ was chosen, $f_s$ being the sample rate."""

TIPS["generator.html", "t-kind-help"] = r"""A kind other than Sine moves the row to a free source slot (Source 1 to 6;
Sources 7 and 8 are the rows Input 1 and Input 2) with its frequency, level, phase, outputs and filter. The lock-in
takes tones only as its reference."""

TIPS["generator.html", "t-tone-help"] = r"""A tone is $x[n]=A\,e[n]\sin\theta[n]$ at output frame $n$, with the peak
amplitude $A=10^{L/20}$ FS for $L$ the Peak level (dBFS) (a full-scale sine is 0 dBFS; its rms is $A/\sqrt{2}$; in
volts Level (dBV) reads $L+20\log_{10}(K/\sqrt{2})$, $K$ being the output's factor in V/FS, and dBu 2.2185 dB more),
$e[n]$ the raised-cosine ramp of the engine's ramp time (10 ms unless set when the engine starts), and the phase counted
from output frame 0,
$$\theta[n]=\varphi+2\pi fn/f_s,$$
$\varphi$ being the Phase (degrees), $f$ the Frequency (Hz) and $f_s$ the output stream's sample rate, so that tones of
one frequency keep their phase difference whenever each starts. A new frequency, phase, level or set of outputs
cross-fades over the ramp into the tone with the new settings. The frequency is that of a 64-bit oscillator,
$f_s\,\mathrm{round}\left(2^{64}f/f_s\right)/2^{64}$. Lock to a bin of the main page's spectrum (tone 1) plays
$f=kf_\mathrm{in}/N$, $k=\mathrm{round}\left(fN/f_\mathrm{in}\right)$ kept within 1 to $N/2-1$, with $N$ the FFT length
of the main page's Spectrum panel and $f_\mathrm{in}$ the input stream's sample rate; the state line gives $k$ and $f$.
With a filter in the row's filter box the tone plays $A\,e[n]\,|H(f)|\sin\left(\theta[n]+\mathrm{arg}\,H(f)\right)$,
$H$ being that filter's response, while $\theta$ stays the reference of the lock-in and of the preview's trigger. The
engine holds $A$ at the level limit, $10^{L_\mathrm{lim}/20}$ FS with $L_\mathrm{lim}$ set when the engine starts
(0 dBFS unless lowered), and says so on the state line."""

# The tips the scripts write at run time, plain text (textContent): (file, old string, new string), each old string
# found once.
JS = [
    # the preview's readout table, in full scale and in volts (generator.js, previewUnitTexts)
    ("generator.js",
     """    $("pv-meas-about").textContent = "The largest tone is the strongest line of the spectrum above 10 Hz, " +
        (pu.volts ? `in ${pu.unit}: the rms at the connector of a sine of that peak.` : "in dBFS of a sine's peak.");""",
     """    $("pv-meas-about").textContent = "Each column is one output, over the newest frames x of that output, as many " +
        "seconds as the line gives. " +
        (pu.volts ? `RMS (${pu.unit}) is the rms at the connector, 20 log10(K·x_rms) in dBV and 2.2185 dB more in ` +
                    "dBu, K being the output's factor in V/FS; Peak and DC read in V, K times the largest |x| " +
                    "and the mean; "
                  : "RMS (dBFS) is 20 log10(√2·x_rms), so that a full-scale sine reads 0 dBFS; Peak (FS) is the " +
                    "largest |x|; DC (FS) is the mean; ") +
        "Crest factor is the largest |x| over the rms; Frequency (Hz) comes from the crossings, after a mean over " +
        "one period of the strongest line has taken out what is slower. The largest tone comes from the Output " +
        "spectrum instead, with the FFT length, Window and Averaging of Preview settings: the strongest bin above " +
        "10 Hz, Largest tone (Hz) the power-weighted centre of the window's main lobe around it, and " +
        `Largest tone (${pu.unit}) from the lobe's power divided by the window's ENBW in bins, read as a sine's ` +
        (pu.volts ? "peak and shown as the rms at the connector of a sine of that peak."
                  : "peak in dBFS, so that a sine of peak A FS reads 20 log10 A.");"""),
    # the dialogs' units bubbles, d-units and t-units (generator.js, unitInfo)
    ("generator.js",
     """        t = `Levels at the connector of output ${u.ch + 1}, the first this ${what} plays on, with its factor ` +
            `K = ${Number(u.k.toPrecision(5))} V/FS. ${extra} What is sent to the gateway stays in dBFS and FS.`;
    } else if (u.sys !== "fs") {
        t = `Output ${u.ch + 1}, the first this ${what} plays on, has no calibration factor: its levels stay in dBFS ` +
            "and its values in FS.";""",
     """        t = `Levels at the connector of output ${u.ch + 1}, the first this ${what} plays on (the lowest ticked at ` +
            `its crossings), with its factor K = ${Number(u.k.toPrecision(5))} V/FS from the calibration in force, ` +
            `the volts there for a sample of 1 FS. ${extra} What is sent to the gateway stays in dBFS and FS.`;
    } else if (u.sys !== "fs") {
        t = `Output ${u.ch + 1}, the first this ${what} plays on, has no calibration factor, no K in V/FS in the ` +
            "calibration in force: its levels stay in dBFS and its values in FS.";"""),
    # what the source dialog's levels mean in volts (d-units)
    ("generator.js",
     """const SOURCE_UNITS = "A level in dBV or dBu is an rms: that of the sweep, of each tone of a multitone and of the " +
    "noises; for the square, triangle, sawtooth and sequence, whose level is a peak, that of a sine of the same " +
    "peak, and their field in V gives the peak itself, for a square or pulse its peak to peak, since a pulse of " +
    "duty d runs from -2ad to 2a(1 - d). A DC value shows as K times it, which an output coupled " +
    "through a capacitor does not hold.";""",
     """const SOURCE_UNITS = "A level L in dBFS shows as L + 20 log10(K/√2) in dBV, 2.2185 dB more in dBu " +
    "(0 dBu = √0.6 V). For the sweep, each tone of a multitone (Level of each tone) and the noises (RMS level) " +
    "it is their rms at the connector, given in V by Level (V rms), Each tone (V rms) and RMS level (V). For the " +
    "square, triangle, sawtooth, maximum-length sequence and arbitrary waveform, whose level is a peak " +
    "a = 10^(L/20) FS, it is the rms of a sine of that peak; Peak (V) gives K·a and, for a square or pulse, Peak " +
    "to peak (V) gives 2K·a, since a pulse of duty d (Duty or symmetry over 100) runs from −2ad to 2a(1 − d); RMS " +
    "gives their own rms in V. Value (V) of DC is K times the value in FS, which an output coupled through a " +
    "capacitor does not hold.";"""),
    # what the tone dialog's levels mean in volts (t-units)
    ("generator.js",
     """    unitInfo("t", u, "tone", `The level is the sine's rms: its peak level in dBFS plus 20 log10(K/√2)` +
        `${u.sys === "dbu" ? ", plus 2.2185 dB in dBu" : " in dBV"}.`);""",
     """    unitInfo("t", u, "tone", `Level (${u.unit}) is the sine's rms at the connector: its peak level L in dBFS plus ` +
        `20 log10(K/√2)${u.sys === "dbu" ? ", plus 2.2185 dB in dBu (0 dBu = √0.6 V)" : " in dBV"}; Level (V rms) ` +
        "is K·10^(L/20)/√2.");"""),
    # the filter editor's bubbles (genfilter.js): gf-about, gf-kinds, gf-phase-about, gf-pz-about
    ("genfilter.js",
     """    const ABOUT = "A filter you set in software on this generator slot. The gateway designs it from the blocks, in " +
        "their order, at the output's sample rate, and the engine filters what plays in the slot: tones, waves, DC " +
        "and periodic tables exactly, so that they start in the filter's steady state, and noise and sweeps through " +
        "a streaming filter. Measurement runs in the slot play through it, and nothing divides it out. A level set " +
        "for a source is its level before the filter. Apply loads the blocks into the engine, Revert takes back the " +
        "applied ones, Off removes the filter; a bypassed block is kept but left out. The plots show the blocks " +
        "being edited.";""",
     """    const ABOUT = "A filter you set in software on this generator slot. The gateway designs it from the blocks, in " +
        "their order, at the output's sample rate fs: second-order sections in cascade (those of a step-invariant " +
        "Bessel in a parallel group) and one FIR, whose response H(f) the plots show. The engine filters what plays " +
        "in the slot. Exactly, so that they start in the filter's steady state: a tone of peak A and frequency f " +
        "plays A|H(f)| sin(θ + arg H(f)), its phase θ, the reference of the lock-in and of the preview's trigger, " +
        "unchanged; DC plays its value times H(0); a square, triangle, sawtooth, or an arbitrary waveform in Cycle, " +
        "has each harmonic at k·f multiplied by H(k·f); periodic noise, a multitone, a maximum-length sequence and a " +
        "table at its native rate are filtered over their period. Through a streaming filter that starts from rest: " +
        "white and pink noise, sweeps, the inputs' pass-through, control outputs and a file played on one row; these " +
        "take at most 1023 taps, and after the source ends the filter's free response plays on and then fades over " +
        "the engine's ramp. Rows of one file that play together are not filtered. Measurement runs in the slot, the " +
        "FRA stimulus's among them, play through it, and nothing divides it out. A level set for a source is its " +
        "level before the filter. Apply loads the blocks into the engine, Revert takes back the applied ones, Off " +
        "removes the filter; a bypassed block is kept but left out. The plots show the blocks being edited.";"""),
    ("genfilter.js",
     """    const KINDS_ABOUT = "High-pass and low-pass: the Filters page's families, corner at -3 dB; the step-invariant " +
        "Bessel and the Gaussian FIR are low-pass only, and a filter holds one step-invariant Bessel. Peaking, " +
        "notch and the shelves: second-order sections of the Audio EQ Cookbook, with Q as there and the gain in dB " +
        "(the shelves' frequency is where they reach half their gain in dB). Graphic equaliser: a peaking section " +
        "per band at the base-10 centres of IEC 61260-1, 10 octave bands from 31.5 Hz or 31 third-octave bands from " +
        "20 Hz, Q = √r/(r - 1) for the ratio r between neighbouring centres, so that neighbours cross where each is " +
        "at half its gain in dB; gains within ±18 dB, a band at 0 dB adds nothing, and a band at or above 0.45 fs " +
        "is left out. FIR from a response: a linear-phase FIR (as SciPy's firwin2, Hann window) through the points " +
        "given as frequency in Hz and level in dB, separated by commas, the level linear in dB against log " +
        "frequency and held beyond the first and last point; an odd number of taps L from 15 to 4095 delays " +
        "everything by (L - 1)/(2 fs), and features narrower than about 2 fs/L are lost. Coefficients (imported): " +
        "second-order sections, zeros and poles with a gain, or FIR taps of any length and shape, designed with " +
        "another tool at the output's sample rate, pasted or loaded from a .csv or .txt file. A filter holds at " +
        "most 48 sections and 4095 taps; noise and sweeps take at most 1023 taps.";""",
     """    const KINDS_ABOUT = "High-pass and Low-pass take the Filters page's families in Type, Butterworth and Bessel " +
        "(bilinear), and for Low-pass also Bessel (step-invariant) and Gaussian FIR, of Order 1 to 8 (not for the " +
        "Gaussian FIR), 3 dB down at the Corner, -3 dB (Hz); a filter holds one step-invariant Bessel. Peaking, " +
        "Notch, Low shelf and High shelf are second-order sections of the Audio EQ Cookbook at the Frequency (Hz), " +
        "with Q (0.1 to 100) as there and the Gain (dB) (the shelves' frequency is where they reach half their gain " +
        "in dB). Graphic equaliser puts a peaking section per band at the base-10 centres of IEC 61260-1, 10 octave " +
        "bands from 31.5 Hz or 31 third-octave bands from 20 Hz (Bands: Octave or Third-octave), with " +
        "Q = √r/(r − 1) for the ratio r between neighbouring centres (10^0.3 or 10^0.1), so that neighbours cross " +
        "where each is at half its gain in dB; gains are within ±18 dB, a band at 0 dB adds nothing, and a band at " +
        "or above 0.45 fs is left out, fs being the output's sample rate. FIR from a response is a linear-phase FIR " +
        "(as SciPy's firwin2, Hann window) through the Points (Hz dB, …), each a frequency in Hz and a level in dB, " +
        "separated by commas, the level linear in dB against log frequency and held beyond the first and last " +
        "point; an odd number of Taps L from 15 to 4095 delays everything by (L − 1)/(2 fs), and features narrower " +
        "than about 2 fs/L are lost. Coefficients (imported) are second-order sections, zeros and poles with a " +
        "gain, or FIR taps of any length and shape, designed with another tool at the output's sample rate, pasted " +
        "or loaded from a .csv or .txt file. A filter holds at most 48 sections and 4095 taps; white and pink " +
        "noise, sweeps, the inputs' pass-through, control outputs and file playback take at most 1023 taps.";"""),
    ("genfilter.js",
     """    const PHASE_ABOUT = "A linear-phase FIR's constant delay, (L - 1)/(2 fs), is taken out of the phase, which would " +
        "otherwise turn by 360° every 1/delay hertz; the group delay includes it. An FIR that is neither symmetric nor " +
        "antisymmetric has no constant delay, and its phase keeps its own delay.";""",
     """    const PHASE_ABOUT = "The FIR part (the Gaussian low-pass, FIR from a response and imported taps, convolved " +
        "into one FIR of L taps, as the design line gives them) is linear-phase when its taps are symmetric or " +
        "antisymmetric; its constant delay, (L − 1)/(2 fs) with fs the output's sample rate, is then taken out of " +
        "the phase, which would otherwise turn by 360° every 1/delay hertz; the group delay includes it. An FIR " +
        "that is neither symmetric nor antisymmetric has no constant delay, and its phase keeps its own delay.";"""),
    ("genfilter.js",
     """    const PZ_ABOUT = "The poles (crosses) and zeros (circles) of the blocks being edited, exact from their sections. " +
        "In the s-plane each root z of the digital filter is shown at s = fs ln z divided by 2π, in hertz: across, " +
        "the rate at which its mode decays, up, the frequency at which it rings, so that a 20 Hz high-pass's poles " +
        "lie on a circle of 20 Hz. The log radius runs from 0.1 Hz at the centre to half the sample rate at the edge, " +
        "keeping each root's angle, which sets its Q; the other radii are linear. The z-plane shows the roots as the " +
        "digital filter has them, with the unit circle; there the roots of the audio band crowd at z = 1. Below the " +
        "map, each block's roots as a natural frequency and a Q (a pole pair rings at that frequency and decays in " +
        "about Q/(π f) seconds per factor e). A FIR's zeros are left out, and the step-invariant Bessel's zeros are " +
        "not computed.";""",
     """    const PZ_ABOUT = "The poles (crosses) and zeros (circles) of the blocks being edited, exact from their sections. " +
        "In the s-plane maps each root z of the digital filter is shown at s/2π = fs ln z/2π in hertz, fs being the " +
        "output's sample rate: across, the rate at which its mode decays, up, the frequency at which it rings, so " +
        "that a 20 Hz high-pass's poles lie on a circle of 20 Hz. s-plane, log radius runs the radius " +
        "logarithmically from 0.1 Hz at the centre to fs/2 at the edge, keeping each root's angle, which sets its " +
        "Q; s-plane to 100 Hz, to 1 kHz and to 10 kHz run it linearly to that frequency. z-plane shows the roots " +
        "as the digital filter has them, with the unit circle; there the roots of the audio band crowd at z = 1. " +
        "Below the map, each block's roots appear as a natural frequency f = |s|/2π and a Q = |s|/(2|Re s|), a " +
        "real root marked (real) at its corner |Re s|/2π; a pole pair rings at f and decays in about Q/(π f) " +
        "seconds per factor e. An FIR's zeros are left out, and the step-invariant Bessel's zeros are not computed.";"""),
    # the limits sentence of a Coefficients (imported) block's bubble (filterblocks.js)
    ("filterblocks.js",
     """limits: "A filter holds at most 48 sections and 4095 taps; noise and sweeps take at most 1023 taps."});""",
     """limits: "A filter holds at most 48 sections and 4095 taps; white and pink noise, sweeps, the " +
                        "inputs' pass-through, control outputs and file playback take at most 1023 taps."});"""),
    # the coefficients bubble names its field as the page labels it (coeffparse.js)
    # coeffparse.js's "Designed at (Hz)" is in info_tips_texts_impedance.py's rewrite of the whole bubble
]
