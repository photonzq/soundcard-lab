"""The main page's information tips written again (interfaces.md, Section 9.3): every symbol defined in the tip and named
by the control that sets it, the facts checked against app.js, plot.js, units.js, fftdialog.js, knob.js and
inputcontrols.js, the engine's spectrum.cpp, live.cpp, scope_average.cpp, persistence.h, ingest.cpp, input_filter.h,
input_controls.h and wasapi_input_controls.cpp, and the gateway's main_page.cpp, measure.cpp, processing.cpp,
input_controls.cpp, input_filter.cpp, record.cpp and gw_core.cpp. #m-spec-help follows the lobe half widths the readout
uses today (meas_lobe_by_code, measure.cpp), which give 5 bins for the three HFT flat tops and Albrecht's window; the
clause for after a fix of that table is in the comment above the entry. Prose with LaTeX, converted by
info_tips_apply.py. TIPS maps (page, id) to the text. JS lists the tips that scripts write at run time, as (file, old
string, new string), each old string found once: the Engine panel's accent line (app.js), the Settings dialog's
Audio interface and Display tips (settings.js; its Engine tip stays), the Files page's Record panel (record.js), and a
space before the live sentence written into #ic-digital (inputcontrols.js)."""

TIPS = {}

TIPS["index.html", "spec-scale-help"] = r"""Each FFT frame takes $N$ samples $x[n]$ of one channel, full scale being 1, $N$ being the FFT length (the Spectrum
panel's FFT length, or FFT on this plot); the samples are the input's after the input filter when the plot says
filtered. A new frame starts every $h=\mathrm{round}\left(N(1-o)\right)$ samples, $o$ being the Overlap, or with
Trigger with scope at each scope trigger. Each frame's mean $\bar{x}$ is removed and the Window $w[n]$ applied:
$$X_k=\sum_{n=0}^{N-1}\left(x[n]-\bar{x}\right)w[n]\,e^{-2\pi i k n/N},\qquad k=0,\ldots,N/2,$$
bin $k$ lying at $kf_s/N$, $f_s$ being the input's sample rate. The power of bin $k$ (FS²) and the level plotted are
$$P_k=\frac{c_k\,\langle\left|X_k\right|^2\rangle}{S_1^2},\qquad L_k=10\log_{10}\left(2P_k\right)\ \mathrm{dBFS},$$
with $S_1=\sum_n w[n]$, $c_k=2$ (1 at 0 Hz and at $f_s/2$, the one-sided spectrum) and $\langle\cdot\rangle$ the
average chosen in Averaging's Mode. A sine of peak amplitude $A$ (FS) at a bin's centre reads $20\log_{10}A$: 0 dBFS
is a full-scale sine (AES17). Between two bins its highest bin reads lower by the window's scalloping loss: up to
3.92 dB with Rectangular, 1.42 dB with Hann, 0.83 dB with Blackman-Harris, 4 terms, 0.49 dB with the two 7-term
windows and 0.01 dB or less with the flat tops. Noise of one-sided density $G$ (FS²/Hz) reads
$$L=10\log_{10}\left(2\,G\,B\,\Delta f\right),\qquad B=\frac{N\sum_n w[n]^2}{S_1^2},\qquad \Delta f=\frac{f_s}{N},$$
so the floor falls by 3 dB for each doubling of $N$ and rises with the window's noise bandwidth $B$ in bins: 1.00
Rectangular; 1.50 Hann; 2.00 Blackman-Harris, 4 terms; 2.63 Blackman-Harris, 7 terms and Albrecht minimum sidelobe,
7 terms; 3.77 Flat top, SciPy; 3.88 Flat top, HFT90D; 4.22 Flat top, HFT116D; 4.54 Flat top, HFT144D. With the
Spectrum panel's Units set to dBFS/√Hz the plot shows $L_k-10\log_{10}\left(B\,\Delta f\right)$ instead."""

TIPS["index.html", "filt-about"] = r"""The filters set per channel on the Filters page, opened with Filters…: a High-pass, a Low-pass and Imported
coefficients, each where it is ticked there. The engine applies them in software to the input before the scope, the
spectrum, the spectrogram, the meters and the X–Y display, whose plots then say filtered; this line names what is
applied. The lock-in always reads the unfiltered input."""

TIPS["index.html", "zero-runs-about"] = r"""Zero runs counts the runs of more than 10 samples in a row that are exactly zero on an input channel that carried
signal before them, since the input stream opened or its counts were cleared (× beside the counts, or Reset counters in
the Engine panel). Zeros the program writes itself, for a gap in the data or a silent packet, are not counted, and no
run continues across them. A live analog input never gives exact zeros, so such a run is a suspicion: data replaced by
silence between the converter and the program, for instance by the interface's own buffer. The samples are left as
they are. The count's tooltip gives the last run's input and its length in frames, milliseconds and USB packets of
125 µs."""

TIPS["index.html", "f-range-about"] = r"""The spectrum and the spectrogram show the frequencies from Lowest frequency to Highest frequency on the Frequency
axis chosen above them. Auto starts at 20 Hz on a Logarithmic axis and at 0 Hz on a Linear one, and a logarithmic axis
never starts below one bin of that plot's FFT, $f_s/N$ for the input's sample rate $f_s$ and that plot's FFT length
$N$. Half the rate ends at half the input's sample rate. Highest frequencies above half the rate are not offered, and
one chosen before draws to half the rate. A lowest frequency at or above the highest is not taken: Auto's start is
used instead, or a tenth of the highest on a logarithmic axis where even that lies above it."""

TIPS["index.html", "units-about"] = r"""The page shows Full scale (dBFS, FS) until physical units are chosen here; the choice is kept for this page. Volts
(dBV, V) and Volts (dBu, V) need a channel's factor $K$, its volts per full scale (V/FS), and Pascals (dB SPL, Pa) needs
its full-scale level $L_\mathrm{FS}$, the level in dB SPL of a full-scale sine. Both are set on the Calibration page,
and the list offers only what the calibration in force has. A value in FS is multiplied by $K$ for volts, or by the
peak pressure of a full-scale sine, $\sqrt{2}\cdot20\,\mu\mathrm{Pa}\cdot10^{L_\mathrm{FS}/20}$, for pascals; a level
in dBFS gains $20\log_{10}\left(K/\sqrt{2}\right)$ dB in dBV, 2.2185 dB more in dBu, or $L_\mathrm{FS}$ in dB SPL. A
channel without them stays in FS or dBFS, and its unit says so. The vertical range and the spectrum's and
spectrogram's scales keep their places in their lists, shown as round values in the unit chosen. Ratios (dBc, THD,
THD+N, SINAD, SNR, the crest factor, the cross-spectrum's noise line) do not change. The trigger levels (Trigger level,
Hysteresis, Window low, Window high) and the Peak level and Value of the tone and the sources stay in full scale, as the
engine takes them."""

TIPS["index.html", "savg-help"] = r"""Each triggered trace adds one record to the average, sample by sample: with $x_j(t)$ the record of trigger $j$
and $t$ the time from that trigger,
$$\bar{x}(t)=\frac{1}{m}\sum_{j=1}^{m}x_j(t)$$
for the linear average of $m$ records. Linear, triggers stops at $m=N_t$, $N_t$ being the number in Triggers, and
Linear, until stopped goes on until Stop averaging. Exponential, triggers takes the mean of its first $N_t$ records and
then adds each with the weight $1/N_t$, a time constant of $N_t$ triggers. What is locked to the trigger stays; noise
that is not falls in rms as $1/\sqrt{m}$: 64 records lower it by $20\log_{10}\sqrt{64}=18.1$ dB. Each record is
resampled to its trigger's interpolated time by a windowed sinc of 32 taps, flat within 0.003 dB up to 0.40 of the
sample rate, so that aligning the records adds no jitter of its own. The trigger's own jitter still smooths what changes
fast: a jitter of $\sigma_t$ seconds rms lowers a component at frequency $f$ by the factor
$e^{-\left(2\pi f\sigma_t\right)^2/2}$, and an edge trigger on a noisy signal jitters by about the noise's rms over the
signal's slope at the Trigger level. The Trigger type Generator tone follows the tone's phase and has no such jitter:
use it for a signal buried in noise. With the Trigger mode Auto only triggered traces are added; Free running adds none.
The average starts again at Restart averaging and when a scope setting changes (Time span, Trigger position, Trigger
mode, the trigger's type and fields, Holdoff). With Linear, triggers, Single trace collects $N_t$ triggers and stops.
While the average is shown the measurements below are of it, and the scope's Save CSV saves it; the persistence still
draws every trace."""

TIPS["index.html", "persist-help"] = r"""Every trace the engine takes goes into one picture, as a digital-phosphor oscilloscope draws it: the more often
the traces pass through a pixel, the brighter it is, so that the steady waveform stands out and a rare glitch or a
jittering edge shows as a faint haze. Traces that would overlap the one before are not taken, so that every moment is
counted once. With a length in traces (8, 32 or 128 traces) or in seconds (0.5, 2 or 10 s), a hit fades to 1/255 of a
fresh one after that many traces or seconds of capture; Infinite keeps every hit. The scope's heading gives the number
of traces the picture holds. With Counts set to Once per trace, each pixel the trace passes through counts once per
trace (how often the waveform goes there); Per sample (dwell) counts the time the waveform spends in each pixel, as on
an analog oscilloscope, so that slow parts are brighter than fast edges. With Colouring set to Channel colour, each
pixel takes its channel's colour with an opacity that grows with the square root of its share of the channel's
brightest pixel; Colour map uses the Spectrogram panel's Colour map. The newest trace is not drawn while the picture is
shown. A change of a scope setting, of the Vertical range or of the plot's size starts the picture again, as does Clear
persistence; Single trace, Run scope and Stop scope do not, so that single traces build up one by one (with a length in
seconds they still fade in that time). The picture needs the engine."""

TIPS["index.html", "spec-units-help"] = r"""With dBFS per bin each bin shows its power, a full-scale sine reading 0 dBFS: a tone reads its own level, and the
noise floor moves with the FFT length and the Window. With dBFS/√Hz each bin shows the power spectral density, a
full-scale sine's power in 1 Hz being 0 dB. Each value is the bin's power less $10\log_{10}\left(B\,f_s/N\right)$,
the window's noise bandwidth in Hz, with $B=N\sum_n w[n]^2/\left(\sum_n w[n]\right)^2$ the Window's equivalent noise
bandwidth (ENBW) in bins (4.54 for Flat top, HFT144D, 1.50 for Hann), $f_s$ the input's sample rate and $N$ the FFT
length. Broadband noise then reads the same whatever the FFT length and Window, and a tone reads lower by that amount.
The cross-spectrum, the octave bands (each band's power per hertz of its width), the spectrogram (with its own FFT
length and Window), the cursors, the peaks and Save CSV follow; the measurements and the band power stay as they are.
With physical Units chosen in the Display panel the unit is dBV/√Hz, dBu/√Hz or dB SPL/√Hz."""

TIPS["index.html", "rta-help"] = r"""Resolution sets $b$, the bands per octave: 1/1, 1/3, 1/6, 1/12 or 1/24 octave set $b$ to 1, 3, 6, 12 or 24. The
bands are those of IEC 61260-1, base 10: with $G=10^{0.3}$ and the band number $m$, an integer, the centres are
$f_c=1000\,G^{(m+s)/b}$ Hz ($s=0$ for odd $b$, $1/2$ for even $b$) and the edges $f_c\,G^{\pm 1/(2b)}$. They run from
the band holding the plot's lowest frequency (20 Hz where that is 0 Hz, and never below one bin) to the one holding
$f_s/2$. Each band sums the bins of the averaged spectrum it covers, bin $k$ spanning $\left(k\pm 1/2\right)\Delta f$
and counting with the share $o_k$ of its width inside the band (the bin at 0 Hz is left out):
$$P_\mathrm{band}=\frac{1}{B}\sum_k o_k\,2P_k,\qquad L=10\log_{10}P_\mathrm{band}\ \mathrm{dBFS},$$
with $P_k$ the power of bin $k$ in FS² (its plotted level is $L_k=10\log_{10}2P_k$ dBFS),
$B=N\sum_n w[n]^2/\left(\sum_n w[n]\right)^2$ the Window's noise bandwidth in bins, $\Delta f=f_s/N$, $N$ the FFT
length and $f_s$ the input's sample rate. A full-scale sine reads 0 dBFS in its band; white noise rises by 3 dB per
octave, and pink noise is flat. The bars stand in for the channels' traces, and the cross row is left out. With Units
dBFS/√Hz each band shows $L-10\log_{10}\left(f_\mathrm{hi}-f_\mathrm{lo}\right)$, its power per hertz of its width
from $f_\mathrm{lo}$ to $f_\mathrm{hi}$; with physical units each channel takes its offset."""

TIPS["index.html", "avg-help"] = r"""Mode sets how each new FFT frame $m$, counted from the start of the average, updates the average power
$\bar{P}_k$ of every bin $k$ with a weight $w_m$:
$$\bar{P}_k\leftarrow\bar{P}_k+w_m\left(P_k^{(m)}-\bar{P}_k\right),$$
$P_k^{(m)}$ being the frame's own power in bin $k$ (FS²). Linear, until stopped takes $w_m=1/m$, the arithmetic mean of
every frame since the start. Linear, FFT frames takes the same mean of $N_a$ frames, $N_a$ being the number in FFT
frames, and Linear, duration of the frames that fit in $T$ seconds, $T$ being the Duration (s):
$$N_a=\left\lfloor\frac{Tf_s-N}{h}\right\rfloor+1,$$
at least 1; both then stop, and the line under the buttons says complete. Exponential, FFT frames takes $w_m=1/m$ for
the first $N_a$ frames and then $1/N_a$, a time constant of $N_a$ frames or $N_ah/f_s$ seconds; Exponential, seconds
takes $N_a$ from the Duration (s) as above. Peak hold keeps $\bar{P}_k=\max_m P_k^{(m)}$ over every frame since the
start, and None (latest FFT frame) shows the newest frame alone. Here $N$ is the FFT length, $f_s$ the input's sample
rate and $h=\mathrm{round}\left(N(1-o)\right)$ the hop between frames for the Overlap $o$. The number of frames the
average is worth, which sets how far the scatter of a noise floor falls, is
$$m_\mathrm{eq}=\frac{1}{\sum_m v_m^2},$$
$v_m$ being frame $m$'s weight in the average now (the weights sum to 1): $m_\mathrm{eq}=m$ for a linear average of $m$
frames and for Peak hold, it tends to $2N_a-1$ for an exponential one, and it is 1 for None. Overlapping frames are
counted as independent, which overstates it a little. With Trigger with scope ticked each frame starts at a scope
trigger, and Mode also offers Vector, FFT frames, Vector, until stopped and Vector, exponential. These average the
frames' complex spectra instead, each rotated to its trigger, with the weights above (written here for the linear
ones):
$$\bar{X}_k=\frac{1}{m}\sum_{j=1}^{m}X_k^{(j)}\,e^{-2\pi i k d_j/N},\qquad P_k=\frac{c_k\left|\bar{X}_k\right|^2}{S_1^2},$$
with $X_k^{(j)}=\sum_n\left(x_j[n]-\bar{x}_j\right)w[n]\,e^{-2\pi i k n/N}$ the transform of frame $j$ after its mean
$\bar{x}_j$ is removed and the Window $w[n]$ applied, $S_1=\sum_n w[n]$, $c_k=2$ (1 at 0 Hz and at $f_s/2$), and
$d_j=\lceil t_j\rceil-t_j$, $t_j$ being trigger $j$'s interpolated crossing in sample periods, so that the frame starts
$d_j$ sample periods after it. The row shows $10\log_{10}\left(2P_k\right)$ dBFS, the spectrum of the time-averaged
frame. A tone locked to the trigger keeps its level while noise not locked to it falls by $10\log_{10}m_\mathrm{eq}$ dB
(18 dB for 64 frames), which the line under the buttons gives, where a power average only steadies the noise at its
level. Vector, exponential counts as $2N_a-1$ frames once settled."""

TIPS["index.html", "avg-reject-help"] = r"""An FFT frame in which any sample of any input channel, shown or not, reaches 0.999 of full scale or more,
$|x|\ge0.999$, is not added to the average, and the line Clipped FFT frames left out counts these frames. The samples
tested are those the spectrum analyses, after the input filter when one is set. A frame that clipped carries the
clipping's harmonics over the whole spectrum, so one such frame in a long average can raise the floor for good. The
frames keep their places on the hop grid, a frame every $h=\mathrm{round}\left(N(1-o)\right)$ samples for the FFT
length $N$ and the Overlap $o$, so the frames that are added are the same as without it. The count starts again with
the average."""

TIPS["index.html", "cross-help"] = r"""The Form list chooses what the cross row shows for the pair chosen in Channels, channel $a$ in the first list and
channel $b$ in the second. Both come from the spectrum's own FFT frames: each takes $N$ samples of each channel, $N$
being the FFT length, removes their mean and applies the Window $w[n]$, giving $X_{a,k}$ and $X_{b,k}$ at bin $k$
(frequency $kf_s/N$, $f_s$ being the input's sample rate). The averaged cross-spectrum is
$$\bar{G}_{ab,k}=\frac{c_k\,\langle X_{a,k}^{*}X_{b,k}\rangle}{S_1^2},$$
with $S_1=\sum_n w[n]$, $c_k=2$ (1 at 0 Hz and at $f_s/2$) and $\langle\cdot\rangle$ the average of the complex
products with the weights of Averaging's Mode (linear under Peak hold). Real part (preferred) draws
$g_k=\mathrm{Re}\,\bar{G}_{ab,k}$ and Magnitude draws $g_k=\left|\bar{G}_{ab,k}\right|$, as the trace Cross on the
spectrum at $10\log_{10}\left(2g_k\right)$ dBFS, so that a sine of peak amplitude $A$ on both channels reads
$20\log_{10}A$. With Units dBFS/√Hz the row is lowered by $10\log_{10}\left(B f_s/N\right)$ as the channels are,
$B=N\sum_n w[n]^2/S_1^2$; with physical units it takes the mean of the two channels' offsets where both are
calibrated; with Octave bands (RTA) on it is not drawn. A signal common to both channels keeps its level; noise that
the two channels do not share averages towards zero, as the mean of $m_\mathrm{eq}$ phasors of random phase, so its
level falls by about
$$\Delta=5\log_{10}m_\mathrm{eq}\ \mathrm{dB}$$
below one channel's own floor, which the line under the lists gives with $m_\mathrm{eq}$. Here
$m_\mathrm{eq}=1/\sum_m v_m^2$ is the number of frames the average is worth, $v_m$ being frame $m$'s weight in it: $m$
for a linear average of $m$ frames or for Peak hold, tending to $2N_a-1$ for an exponential one of $N_a$ FFT frames,
and 1 for None (latest FFT frame); overlapping frames are counted as independent. The real part has no bias from that
noise but needs the common signal in phase on both channels; where it is not positive the row has a gap, and an input
that inverts the common signal needs Invert second. The magnitude
is never negative but keeps a residue of the noise. Noise the channels share, from a common source or ground, stays.
Correlation (delay) and Correlation, phase transform put in place of the cross row the correlation of channel $b$
against channel $a$ at the lag $\tau$ in frames (a frame being one sample of each channel, $1/f_s$). It is drawn in the
plot under the lists over the Lag range (Whole range is $\pm 0.7\,N/(4f_s)$, the edges of the lags the record of $N$
frames gives being left out), from the same averaged products summed over
all $N$ bins, $k=0,\ldots,N-1$, the upper half being the complex conjugate of the lower:
$$\rho(\tau)=\frac{\frac{1}{N}\sum_k\langle X_{a,k}^{*}X_{b,k}\rangle\,e^{2\pi i k\tau/N}}{c_w(\tau)\sqrt{\bar{P}_a\bar{P}_b}},$$
$$\bar{P}_a=\frac{1}{N}\sum_k\langle\left|X_{a,k}\right|^2\rangle,\qquad c_w(\tau)=\frac{\sum_n w[n]\,w[n+\tau]}{\sum_n w[n]^2},$$
with $\bar{P}_b$ likewise, $n+\tau$ taken modulo $N$ and $c_w$ not below 0.001, for lags from $-N/4$ to $N/4$; a
positive lag means that channel $b$ is later. Dividing by $c_w(\tau)$ removes the window's pull of the peak towards lag
0. The plain form is a correlation coefficient: 1 for one signal delayed, and otherwise the share of the power the two
channels have in common, 0.71 when one channel carries noise of its own as strong as the signal and 0.5 when both do.
The phase transform keeps only the phase of every bin:
$$\rho_\mathrm{PHAT}(\tau)=\frac{\frac{1}{N}\sum_k\frac{G_k}{\left|G_k\right|}e^{2\pi i k\tau/N}}{c_w(\tau)},\qquad G_k=\langle X_{a,k}^{*}X_{b,k}\rangle,$$
so that every frequency counts alike and a broadband signal gives a sharp peak whatever its colour; bins whose
$\left|G_k\right|$ lies below $10^{-12}$ of the largest are left out. Its height depends on the band the channels
share. The line under the plot gives the delay of $b$ against $a$ in ms and in frames and the peak's height: the
value of largest magnitude $\rho_0$ among the lags $\left|\tau\right|\le 0.7\,N/4$, at lag $\tau_0$, refined, when
$\left|\rho_0\right|$ is no smaller than its neighbours', by a parabola through it and its neighbours $\rho_{-1}$ and
$\rho_{+1}$,
$$\delta=\frac{\rho_{-1}-\rho_{+1}}{2\left(\rho_{-1}-2\rho_0+\rho_{+1}\right)},\qquad \tau=\tau_0+\delta,\qquad \rho_\mathrm{peak}=\rho_0-\frac{\left(\rho_{-1}-\rho_{+1}\right)\delta}{4},$$
or no peak when every value is zero. A negative height, marked inverted, means that the second input inverts the
signal the two channels share; Invert second makes it positive. The averaging is that of the spectrum, so the correlation's noise falls as its
frames add up. A delay must stay well inside a quarter of the FFT length: at a lag $\tau$ only $N-|\tau|$ samples of a
frame overlap, and the division restores the height but not the noise of the overlap lost; that is why the edges
are left out. Snapshot keeps the whole row, from $-N/4$ to $N/4$, with the delay, the peak and the limit in its
header."""

TIPS["index.html", "cross-inv-help"] = r"""Takes channel $b$, the one chosen in the second list of Channels, with the opposite sign, so that
the averaged products become $\langle X_{a,k}^{*}\left(-X_{b,k}\right)\rangle$, the negative of the cross-spectrum without it,
$X_{a,k}$ and $X_{b,k}$ being the transforms of channels $a$ and $b$ at bin $k$ and $\langle\cdot\rangle$ their average
over the FFT frames. Tick it when the second input inverts the signal the two channels share, as when the two legs
of a balanced output go to the two inputs or one path has an inverting stage. The common signal's real part is
then negative in every bin, so Real part (preferred) leaves a gap where the common signal lies, and the
correlation's peak is negative. With the tick, Real part (preferred) draws the common signal and the correlation's
peak is positive at the same lag; Magnitude is the same either way. Without the tick, a negative peak, marked
inverted in the line under the correlation plot, says that the second input inverts. Changing it starts the
average again."""

TIPS["index.html", "band-help"] = r"""Each bin's level $L_k$ (dBFS per bin, as the spectrum plots it before any dBFS/√Hz shift) is the power of a sine
at that bin, a full-scale sine reading 0 dBFS. The window spreads a sine's power, and that of noise, over the bins so
that their sum is the power times the window's equivalent noise bandwidth
$\mathrm{ENBW}=N\sum_n w[n]^2/\left(\sum_n w[n]\right)^2$ in bins, $w[n]$ being the Window and $N$ the FFT length (4.54
for Flat top, HFT144D, 1.50 for Hann). The band's power is so
$$L_\mathrm{band}=10\log_{10}\left(\frac{1}{\mathrm{ENBW}}\sum_{f_1\le k\Delta f\le f_2}10^{L_k/10}\right)$$
over the bins $k$ whose centres $k\Delta f$ lie from $f_1$, From (Hz), to $f_2$, To (Hz), with $\Delta f=f_s/N$ and
$f_s$ the input's sample rate. Each channel's line gives it in dBFS, or with physical Units chosen in the Display panel
in dBV, dBu or dB SPL (its calibration's offset added), and the rms $10^{L_\mathrm{band}/20}/\sqrt{2}$ FS, or that
times the channel's volts or pascals per full scale. A tone within a few bins of an edge is counted only in part; the
spectrum removes each frame's mean, so the bin at 0 Hz holds little. The cross row is not counted. The band follows
the spectrum's averaging, FFT length and Window, and is shaded on the spectrum."""

TIPS["index.html", "sg-cmap-about"] = r"""viridis, magma, inferno, cividis and plasma grow steadily lighter from Bottom of the colour scale to Top of the
colour scale, so that lightness reads as level; cividis also stays readable with red-green colour blindness. turbo is a
rainbow, higher in contrast, whose lightness rises to the middle of the scale and falls again: its two ends look alike
in lightness, and its bright middle can look like a band or an edge that the data do not have. The scope's persistence
uses this colour map too when its Colouring is Colour map."""

TIPS["index.html", "sg-slices-help"] = r"""Two plots show under the spectrogram. The left one is the row under the pointer, its level against frequency on
the spectrogram's frequency axis; the right one is the bin under the pointer, its level against time over the History,
the newest row at the right and the time in seconds before it. Both span Bottom of the colour scale to Top of the
colour scale, in the spectrogram's units. A click on the spectrogram holds the point, marked with a cross, so that the
slices stay while the pointer moves; another click lets them follow the pointer again. A held point keeps its place on
the plot, so with the rows moving on it shows the row that many seconds old; Hold plots stops them."""

TIPS["index.html", "m-wave-help"] = r"""From the samples $x_i$, $i=1,\ldots,M$, of each channel's trace shown, full scale being 1, $M$ being the Time span
times the input's sample rate $f_s$ (the input after the input filter when one is set; while the scope shows the
triggered average, the average's samples):
$$\bar{x}=\frac{1}{M}\sum_i x_i,\qquad x_\mathrm{rms}=\sqrt{\frac{1}{M}\sum_i x_i^2},\qquad \mathrm{AC\ RMS}=\sqrt{x_\mathrm{rms}^2-\bar{x}^2},$$
$$\mathrm{RMS\ level}=20\log_{10}\left(\sqrt{2}\,x_\mathrm{rms}\right)\ \mathrm{dBFS},$$
$$\mathrm{crest\ factor}=\frac{\max\left(|x_\mathrm{max}|,|x_\mathrm{min}|\right)}{x_\mathrm{rms}},$$
with $x_\mathrm{max}$ and $x_\mathrm{min}$ the Maximum and the Minimum and $x_\mathrm{max}-x_\mathrm{min}$ the Peak to
peak, $\bar{x}$ being the mean and $x_\mathrm{rms}$ the rms with the mean in it. The RMS level follows AES17: a full-scale sine reads 0 dBFS, a full-scale square
+3.01 dBFS. The values are in FS, or with physical Units in V or Pa ($Kx$ for a channel of $K$ volts per full scale),
the RMS level then in dBV, dBu or dB SPL. The Frequency first takes a line $f_0$: the same channel's Fundamental from
the table below when the trace holds at least two periods of it, otherwise the trace's own largest line from a
Hann-windowed FFT zero-padded four times. A moving average over one period of $f_0$,
$\mathrm{round}\left(f_s/f_0\right)$ samples, is removed, and the rising crossings of the result's mean are counted
with a hysteresis of 10 % of half its peak-to-peak value, each crossing interpolated between samples:
$$f=\frac{\left(n_c-1\right)f_s}{t_\mathrm{last}-t_\mathrm{first}}$$
for $n_c$ crossings, $t_\mathrm{first}$ and $t_\mathrm{last}$ being the first and the last in sample periods; with
fewer than two crossings it is $f_0$. The pulse rows follow IEEE 181. The Low level $L$ and the High level $H$ are the
most common values in the lower and the upper half of a histogram of the trace with 100 bins from its minimum to its
maximum, each the centre of its bin; $A=H-L$. The Rise time runs from the first upward crossing of $L+0.1A$ to the next
upward crossing of $L+0.9A$, and the Fall time from the first downward crossing of $L+0.9A$ to the next downward
crossing of $L+0.1A$, each crossing interpolated between samples; the Overshoot is
$100\left(x_\mathrm{max}-H\right)/A$ %, at least 0. The Pulse width runs from the first upward crossing of $L+0.5A$ to
the next downward one, and the Duty cycle is the width times the Frequency, shown only up to 100 % (above, the two do
not belong to one pulse train). The trace counts as a pulse train only when $A$ exceeds a tenth of the Peak to peak and
at least half of its samples lie within $0.1A$ of one of the two levels (a square wave or a train of pulses, not a sine
or noise); otherwise every pulse row shows "-". The edges are those of the trace shown: at least a few samples per edge
are needed, so a rise time near one sample period is the trace's resolution, not the signal's."""

# The half widths below are those of every window since the lobe-table fix (fix_code_faults_83.py; plan Section 83.6).
TIPS["index.html", "m-spec-help"] = r"""The band runs from Band from (Hz) to Band to (Hz), and Harmonics sets $H$. The figures come from each channel's
averaged spectrum, with $P_k$ the power of bin $k$ in FS² (a full-scale sine centred on a bin gives $P_k=1/2$, its
plotted level $10\log_{10}2P_k=0$ dBFS), the bins being $\Delta f=f_s/N$ apart for the input's sample rate $f_s$ and
the FFT length $N$. $B=N\sum_n w[n]^2/\left(\sum_n w[n]\right)^2$ is the Window's noise bandwidth in bins (1.00
Rectangular; 1.50 Hann; 2.00 Blackman-Harris, 4 terms; 2.63 the two 7-term windows; 3.77 to 4.54 the flat tops), and
$h$ its main lobe's half width in bins (1 Rectangular; 2 Hann; 4 Blackman-Harris, 4 terms;
5 Flat top, SciPy and Flat top, HFT90D; 6 Flat top, HFT116D; 7 Blackman-Harris, 7 terms, Albrecht minimum sidelobe, 7 terms and Flat top, HFT144D). The band's bins run from $k_\mathrm{lo}$,
the first at or above Band from but at least $h+1$ so that the lobe at 0 Hz stays out, to $k_\mathrm{hi}$, the last at or below Band to and $f_s/2$; $n_\mathrm{band}=k_\mathrm{hi}-k_\mathrm{lo}+1$.
The Fundamental is the largest bin $k_1$ in the band:
$$P_1=\frac{1}{B}\sum_{|k-k_1|\le h}P_k,\qquad \mathrm{Level}=10\log_{10}\left(2P_1\right)\ \mathrm{dBFS},$$
and its frequency $f_1$ is the lobe's power-weighted centre. The rows Harmonic 2 to Harmonic $H+1$ give, for
$n=2,\ldots,H+1$ (so 9 means the 2nd to the 10th), $P_n$ in the same way at the bin nearest $nf_1$ up to the band's
top, with the lobe clipped to the band, and $10\log_{10}\left(P_n/P_1\right)$ dBc; a harmonic whose lobe overlaps one
already counted is left out. With $P_\mathrm{band}=\frac{1}{B}\sum_{k_\mathrm{lo}}^{k_\mathrm{hi}}P_k$:
$$\mathrm{THD}=\sqrt{\frac{\sum_n P_n}{P_1}},\qquad \mathrm{THD{+}N}=\sqrt{\frac{P_\mathrm{band}-P_1}{P_1}},$$
$$\mathrm{SINAD}=10\log_{10}\frac{P_1}{P_\mathrm{band}-P_1},\qquad \mathrm{SNR}=10\log_{10}\frac{P_1}{P_\mathrm{noise}}.$$
THD and THD+N in % are 100 times these ratios, in dB $20\log_{10}$ of them. For the noise the bins within $2h$ of the
fundamental and of each harmonic counted are left out, and the mean of the $n_\mathrm{free}$ bins left is taken over
the whole band: $P_\mathrm{noise}=\frac{n_\mathrm{band}}{n_\mathrm{free}}\cdot\frac{1}{B}\sum_\mathrm{free}P_k$. Noise
in band is $10\log_{10}\left(2P_\mathrm{noise}\right)$ dBFS, and Noise density is
$10\log_{10}\left(2P_\mathrm{noise}/\left(n_\mathrm{band}\Delta f\right)\right)$ dBFS/√Hz, a full-scale sine's power in
1 Hz being 0 dB. Noise, A-weighted and SNR, A-weighted weight each bin by $W_A(f_k)$, the A-weighting's power gain of
IEC 61672-1 (0 dB at 1 kHz); they scale the noise to the band by $\sum_\mathrm{band}W_A/\sum_\mathrm{free}W_A$ and take
the SNR against $P_1W_A(f_1)$. ENOB, full scale is $\left(\mathrm{SINAD}_\mathrm{FS}-1.76\right)/6.02$ bits with
$\mathrm{SINAD}_\mathrm{FS}=10\log_{10}\left(0.5/\left(P_\mathrm{band}-P_1\right)\right)$. The same figure is Dynamic
range, tone at -60 dBFS (AES17), shown while the Level lies from −61 to −59 dBFS, with Dynamic range, A-weighted beside
it. With a second tone in the band within 20 dB of the strongest, the rows IMD method, Tone 1 and Tone 2 ($f_a<f_b$,
powers $P_a$ and $P_b$), IMD, Second order, d2 and Third order, d3 follow the ratio $f_b/f_a$. Above 7 the method is
SMPTE/DIN: IMD is the root-sum-square of the sidebands at $f_b\pm f_a$ and $f_b\pm 2f_a$ relative to the tone at $f_b$,
d2 of the first pair and d3 of the second. Below 2 it is CCIF: d2 is the amplitude at $f_b-f_a$ and d3 the sum of the
amplitudes at $2f_a-f_b$ and $2f_b-f_a$, each over the two tones' summed amplitudes, and IMD the root-sum-square of the
three over $\sqrt{P_a+P_b}$. In between it is Power: IMD is the root-sum-square of the six products of orders 2 and 3
over $\sqrt{P_a+P_b}$, without d2 and d3. With three tones or more within 12 dB of the strongest and 20 dB above the
band's median bin, Multitone tones counts them and Multitone TD+N is
$\sqrt{\left(P_\mathrm{band}-P_\mathrm{tones}\right)/P_\mathrm{tones}}$, $P_\mathrm{tones}$ being their lobes' summed
power. Crosstalk takes the channel with the strongest line in the band and gives, on each other channel, its lobe power
at that line's bin relative to the line, where 20 dB or more below it. Dynamic intermodulation, the rows DIM, DIM d2 and
DIM d3, needs DIM 30 or DIM 100: a 3.15 kHz filtered square plus a 15 kHz sine, 4:1, on the Generator page under Kind
Arbitrary waveform, Waveform source Built-in preset, Preset DIM 30 (3.15 + 15 kHz) or DIM 100 (3.15 + 15 kHz). It
reports the root-sum-square of the nine products from 0.75 to 13.35 kHz over the 15 kHz sine, d2 of the five beats of
the square's odd harmonics with the sine and d3 of the four beats of their even differences; use the Window
Blackman-Harris, 7 terms at 96 kHz (DIM 30) or 192 kHz (DIM 100). Levels take the channel's offset with physical
Units; ratios do not change."""

TIPS["index.html", "knob-about"] = r"""On this page the dialog steps the Tone generator's Frequency (Hz), from 1 Hz to the last millihertz below half the
output's sample rate, to 1 mHz, or its Peak level (dBFS), from −160 to 0 dBFS, to 0.01 dB. For the level, the Unit list
beside the digits also offers FS, the peak as a fraction of full scale, $10^{L/20}$ for the level $L$, to 1 µFS. Click
a digit to choose it, then + or − to step it; a step carries into the next digit and stops at the field's limits, which
the line under the digits then names. The arrow keys Left and Right choose the digit, Up and Down step it; the mouse
wheel over a digit steps that digit. Each step writes the field. While the tone plays, each step retunes it or changes
its level with a short cross-fade, at most every 50 ms and the last step always; while it is off, the value waits for
Start tone, as a typed value does."""

TIPS["index.html", "fft-about"] = r"""The dialog serves the panel whose button opened it, Spectrum: FFT length and window or Spectrogram: FFT length and
window. Each row is one FFT length $N$ (Points) at the input's sample rate $f_s$, which the line above the table gives
with the Window, its noise bandwidth in bins and the panel's Overlap $o$. Bin is the spacing of the spectrum's points,
$f_s/N$. ENBW is the window's equivalent noise bandwidth, the width a noise density is read in, $B\,f_s/N$ with
$B=N\sum_n w[n]^2/\left(\sum_n w[n]\right)^2$ in bins (1.00 Rectangular; 1.50 Hann; 2.00 Blackman-Harris, 4 terms;
2.63 the 7-term windows; 3.77 Flat top, SciPy; 3.88 Flat top, HFT90D; 4.22 Flat top, HFT116D; 4.54 Flat top,
HFT144D); a longer length or a narrower window gives a smaller one. Segment is the stretch of signal one FFT takes,
$N/f_s$. New frame every (New row every for the spectrogram) is how often a new FFT frame comes, $h/f_s$ with
$h=\mathrm{round}\left(N(1-o)\right)$. A flat top reads a tone's level to within 0.01 dB wherever the tone lies between
two bins. Flat top, HFT144D, HFT116D and HFT90D (Heinzel et al. 2002) end smoothly at the segment's ends, so their
leakage falls 18 dB per octave from −144, −117 and −90 dB; Flat top, SciPy steps there, so a tone between bins leaks a
skirt that falls only 6 dB per octave and changes from frame to frame. A click on a row applies its length; the dialog
stays open."""

TIPS["index.html", "ic-kinds"] = r"""The table lists the gains that act on the input, each with its Kind. An analog gain raises the signal before
conversion. A digital gain scales the samples and their noise together, so the engine puts each digital stage it knows
at 0 dB, or at its step nearest 0 dB, and its Setting says kept at 0 dB, nearest available step or 0 dB not confirmed.
A gain of kind unknown is one the device does not identify; it is left as found and offered as an analog one is. On
Linux in Shared mode PipeWire sets the card's mixer: its Combined route gain (kind combined) stands for those stages,
and the card's controls read set by PipeWire. On Windows the Endpoint level is digital where Windows applies it in
software, and then bypassed in Exclusive mode, and unknown where the device applies it. The Gain line in the Input panel
sums the known values of the gains on the microphone in use, each stage once, PipeWire's combined gain left out.
Channels sets which of a two-channel device's channels become In 1 and In 2 (In 1 left, In 2 right; Both from left; Both
from right; In 1 right, In 2 left), for every measurement of the input.<span id="ic-digital"></span>"""

# The tips that scripts write at run time: (file, old string, new string), each old string found once. Plain text.
JS = [
    # The Engine panel's bubble: where the pages' accent colour comes from (gateway/src/gw_core.cpp, read_accent).
    ("app.js",
     r"""    const accent = `Accent colour from ${m.accent_source === "UISettings" ? "Windows settings" : "the fallback value"}`;""",
     r"""    const accent = m.accent_source === "UISettings" ?
        "The pages' accent colour is the Windows accent colour of the gateway's computer, read when the gateway " +
        "started." :
        "The pages' accent colour is the fallback #0F6CBD, since the gateway could not read a Windows accent colour " +
        "when it started, or does not run on Windows.";"""),
    # The Settings dialog's Audio interface bubble: the lists and the buttons named.
    ("settings.js",
     r""""A device, mode or rate chosen here reopens that stream: the engine closes the device and opens it " +
                "again as chosen. Shared mode goes through the system's mixer (on Linux, PipeWire) and runs at its " +
                "rate; exclusive mode opens the device alone and offers the rates the device accepts. On Windows, " +
                "Shared, raw bypasses Windows' processing of the input; on Linux a card opens only in exclusive " +
                "mode. Open opens a stream while none is open; Reopen opens it again after its device was unplugged " +
                "or failed, with the device and mode shown. Refresh the device list asks the engine for its devices " +
                "again, for one plugged in after it started.")""",
     r""""A device, mode or rate chosen here reopens that stream: the engine closes the device and opens it " +
                "again as chosen. Input and Output each have a device list, a mode list and a rate list. Shared " +
                "goes through the system's mixer (on Linux, PipeWire) and runs at its rate, so the rate list holds " +
                "that rate alone and is off; Exclusive opens the device alone, and the rate list offers the rates " +
                "the device accepts. On Windows the input's Shared, raw bypasses Windows' processing of the input, " +
                "which Shared keeps; on Linux a card opens only in exclusive mode. Open input and Open output open " +
                "a stream while none is open; Reopen input and Reopen output open it again after its device was " +
                "unplugged or failed, with the device and mode shown. Refresh the device list asks the engine for " +
                "its devices again, for one plugged in after it started.")"""),
    # The Settings dialog's Display bubble: Plot redraws and its choices named, in sentences.
    ("settings.js",
     r""""Limit plot redraws to reduce CPU use. Measurements and saved data keep their original rates. " +
                "Low-power drawing limits each canvas to one pixel per CSS pixel. On a high-density screen this " +
                "makes plot lines and text less sharp. These settings apply to all pages of this gateway in this " +
                "browser.")""",
     r""""Plot redraws limits how often each page draws its plots, to lower the processor's load: Automatic " +
                "draws at most once per screen refresh, and 30, 20, 15 or 10 frames/s at most that often. The " +
                "measurements and the saved data keep their own rates, and a plot shows the newest data at its " +
                "next drawing. Low-power drawing draws each canvas at one pixel per CSS pixel; on a high-density " +
                "screen this makes plot lines and text less sharp. Both settings hold for every page of this " +
                "gateway in this browser.")"""),
    # The Record panel's bubble (the Files page): its controls and lines named, the size's rule and the GB stated.
    ("record.js",
     r"""popover="manual">Records the streams chosen into the folder as the engine delivers them: the 32-bit float samples (.f32), the block records (.blocks) and a sidecar (.json), always. When it ends the gateway can also save it as WAV, 32-bit float (RF64 past 4 GB), or as HDF5, one file with the samples, the block records and the sidecar; either needs about the recording's size again. A start in the past takes frames the engine's ring still holds, as far back as the recorder reaches (with the engine's default ring, about 10.6 s at 48 kHz). Size is what the recording writes, for its length or per hour, at the rate shown; a size limit stops it when it reaches that size. Free is the free space on the folder's disk and how long it lasts at that rate. A recording with a length or a size limit that would not fit, with its export, is not started. The third line warns when the folder's file system limits a file's size (FAT32: 4.29 GB, which Windows also reports for Google Drive's drive): a recording with a length or a size limit whose file would pass it is not started, and one without stops there with a write error. With the WAV export, a file past WAV's 4.29 GB is saved as RF64, which the third line notes. An empty folder is the default folder, ~/ the home folder; an empty name is rec- with the date and time.</span></h2>""",
     r"""popover="manual">The panel records the Streams chosen into the Folder as the engine delivers them: the 32-bit float samples (.f32), the block records (.blocks) and a sidecar (.json), always. With When it ends, also save as set to WAV or HDF5, the gateway also saves the recording when it ends as WAV, 32-bit float (RF64 past 4 GB), or as HDF5, one file with the samples, the block records and the sidecar; either needs about the recording's size again. Start in the past (s) takes frames the engine's ring still holds, as far back as the recorder reaches (with the engine's default ring, about 10.6 s at 48 kHz). The Size line gives what the recording writes, 4 bytes per sample of each channel of each stream at its sample rate, for the Length (s) or per hour; a GB here is 10^9 bytes. Size limit set to Stop at a size stops it at Stop at (GB). The Free line gives the free space on the folder's disk and how long it lasts at that rate. A recording with a length or a size limit that would not fit, with its export, is not started. The third line warns when the folder's file system limits a file's size (FAT32: 4.29 GB, which Windows also reports for Google Drive's drive): a recording with a length or a size limit whose file would pass it is not started, and one without stops there with a write error. With the WAV export, a file past WAV's 4.29 GB is saved as RF64, which the third line notes. An empty Folder is the default folder, ~/ the home folder; an empty Name is rec- with the date and time.</span></h2>"""),
    # The live sentence at the end of the Gain and microphone bubble (#ic-digital) followed the bubble's last sentence
    # with no space between them.
    ("inputcontrols.js",
     r"""        digital.textContent = (off ? "Digital gain differs from 0 dB." :""",
     r"""        // a space first: the sentence follows the bubble's last sentence on the same line (index.html, ic-kinds)
        digital.textContent = " " + (off ? "Digital gain differs from 0 dB." :"""),
]
