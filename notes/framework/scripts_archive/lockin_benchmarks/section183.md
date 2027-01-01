## 183. Commercial lock-in amplifiers state their specifications in volts and at settings of their own; of fifteen benchmarks a comparison needs, the E2x2 measurements match one and bound or estimate three

`notes/lockin_performance.md` measured what the program's lock-in reaches on a Topping E2x2: the range from a test
level of about $-4$ dBFS down to the noise, the reserve as far as noise sets it, and the stability of the level and the
phase it reads, all in dBFS, ppm and µrad. The user asked which benchmarks a comparison with real lock-in amplifiers
needs. A commercial instrument's specification states each quantity in volts at its connector, at a named setting (an
input range, a time constant, a filter slope), and by a definition that is not always the obvious one; dynamic reserve
in particular is defined one way by an older instrument and another way by a newer one. A number from the note placed
beside a number from a specification sheet therefore compares like with like for only a few quantities. This section
lists what three commercial lock-ins of different designs specify (183.1, Table 418), states for each quantity the
benchmark that would put the sound card beside them, with what the E2x2 measurements give now and what is missing
(183.2, Table 419), turns the note's measured ranges into the sheets' terms where that takes only arithmetic (183.3,
Eqs. 583 to 585), and draws the two bench setups that the missing measurements need (183.4, Figure 541). Nothing was
measured for this section. It is a plan, and 183.5 lists the choices it leaves to the user. The numbers come from
`scripts_archive/lockin_benchmarks/benchmark_numbers.py`, which checks each against a second computation.

### 183.1 Three commercial lock-ins of different designs serve as the benchmarks

The benchmarks are named by their design, as this project's notes do for commercial instruments, and their manuals are
cited without page numbers. Each manual is the edition its maker serves now, and the record of which instruments
and which pages lies outside the repository.

- **Benchmark 1**, a benchtop lock-in of the early 1990s: an analog front end whose gain is switched with the
  sensitivity, then a 16-bit converter sampling at 256 kHz behind a 102 kHz anti-aliasing filter; references from
  1 mHz to 102 kHz; a voltage input and a current input; one reference with its $X$ and $Y$ (manual).
- **Benchmark 2**, a newer benchtop lock-in: an input amplifier whose input range, 10 mV to 1 V peak, is the only
  analog gain, then the converter; references from 1 mHz to 500 kHz; a 10 MHz timebase input and output (manual).
- **Benchmark 3**, a digital lock-in that samples its input directly with a 16-bit converter at 60 MSa/s behind input
  ranges of $\pm 1$ mV to $\pm 3$ V; DC to 500 kHz, or 5 MHz with an option; up to four demodulators; a
  temperature-compensated crystal oscillator and a 10 MHz clock input and output. Its specifications hold after 30 min
  of warm-up and from 18 to 28 °C (manual).

Table 418 lists what the three manuals specify for the quantities a lock-in is judged by. A value marked typical is
what a usual unit shows; the others are limits the maker guarantees. A dash marks a quantity the manual does not state
in that form.

*Table 418. What the three benchmark instruments specify (their manuals).*

| Quantity | Benchmark 1 | Benchmark 2 | Benchmark 3 |
|---|---|---|---|
| Input voltage noise | 6 nV/√Hz at 1 kHz (typical) | 2.5 nV/√Hz above 1 kHz on the 10 mV range (typical) | 2.5 nV/√Hz above 1 kHz on the 1 and 3 mV ranges (typical), 3.2 nV/√Hz at most on the 1 to 10 mV ranges; input shorted |
| Largest input, sensitivity | Full-scale sensitivity 2 nV to 1 V | Input range 10 mV to 1 V peak; sensitivity 1 nV to 1 V | Input ranges $\pm 1$ mV to $\pm 3$ V; sensitivity 1 nV to 3 V |
| Input impedance; common-mode rejection | 10 MΩ and 25 pF; 100 dB to 10 kHz, dc coupled | 10 MΩ and 25 pF; above 90 dB at 1 kHz | 50 Ω or 10 MΩ; AC coupling at 1.6 Hz |
| Gain accuracy | $\pm 1$ % from 20 to 30 °C, $\pm 0.2$ % typical | 1 % below 200 kHz | Below 1 % to 2 MHz |
| Amplitude stability | Sine output: 50 ppm/°C | – | Input: 0.1 %/°C |
| Dynamic reserve | Above 100 dB, without the signal filters | Above 120 dB | Up to 120 dB |
| Harmonic distortion | $-80$ dB, signal input | $-80$ dB below 100 kHz | $-80$ dBc at a $-1$ dBFS carrier (typical); output to input $-70$ to $-72$ dBc below 200 kHz (at most) |
| Harmonic rejection | $-80$ dB | $-80$ dB | – |
| Coherent pickup | – | – | Below $-140$ dB to 5 MHz and below $-180$ dB to 100 kHz, 50 Ω input |
| Phase noise at 1 kHz | External reference 0.005° rms at 100 ms, 12 dB/oct; internal below 0.0001° rms, no setting stated | At 100 ms, 12 dB/oct: external TTL reference below 0.001° rms (typical); internal below 0.0001° rms | – |
| Phase drift | Below 0.01°/°C below 10 kHz | Below 0.002°/°C below 20 kHz, sine output to signal input at 200 mV rms, dc-coupled input | – |
| Absolute phase error | Below 1° | – | – |
| Frequency accuracy | 25 ppm + 30 µHz | 25 ppm + 30 µHz; 10 MHz timebase | $\pm 1.5$ ppm at first, 0.05 ppm/°C; 10 MHz clock input |
| External reference | 1 mHz to 102 kHz; locked within 2 cycles + 5 ms, or 40 ms, whichever is longer | 1 mHz to 500 kHz; the same | 1 Hz to 500 kHz; locked typically within 100 cycles or 1.2 ms, whichever is longer |
| Filters | 10 µs to 30 s (30 ks below 200 Hz); 6 to 24 dB/oct; synchronous below 200 Hz | 1 µs to 30 ks; 6 to 24 dB/oct; synchronous below 4 kHz | 337 ns to 250 s; 6 to 48 dB/oct; sinc filter |
| Data rate; latency | Stored at up to 512 Hz | Streamed at up to 1.25 MHz; a low-latency output within 2 µs plus the filter's rise time | 200 kSa/s over Ethernet |
| Sine output | Amplitude accuracy 1 %; distortion below $-80$ dBc below 10 kHz | – | Distortion $-85$ dBc below 200 kHz (typical); noise 43 nV/√Hz on the 10 and 100 mV ranges |

The two benchtop instruments define dynamic reserve differently, and the difference matters for the sound card.
Benchmark 1's manual takes the traditional definition: the ratio of the largest interfering signal the instrument
tolerates to the full-scale signal of the sensitivity set, where "tolerates" means no overload anywhere and an output
disturbed by no more than a few percent of full scale. Its reserve is 0 dB at the reference frequency, rises with the
low-pass filter's roll-off away from it, and the specified value holds for interferers within the operating range. An
analog front end must trade its gain before the converter against that reserve, which is why the instrument has a
reserve setting. Benchmark 2's manual defines the reserve as the ratio of the largest interferer to the actual signal
at the reference, a property of the signal the experiment delivers. The instrument has no reserve setting, and its
only choice is the input range, which must take the largest signal present. The sound card is of the second kind: its
one analog gain is the interface's knob, and everything after the converter is computed. Its reserve is therefore the
largest clean interferer over the smallest signal at the reference that it still reads to a stated accuracy with that
interferer present (Eq. 584).

### 183.2 Fifteen benchmarks, and what the E2x2 measurements give for each

Four things make a benchmark fair. The first is the unit: every input quantity on a sheet is in volts at the connector,
while the program reads full-scale units, which become volts only through the factor $K$ of Eq. (75) measured at the
gain in use (Section 29.2). The note measured no $K$ at the gains of its spectra, so none of its numbers can yet be
given in nV/√Hz. The second is the setting the sheet names. Input noise is quoted at the most sensitive range, where
the front end's own noise dominates, and benchmark 3's manual plots it for every range, rising more than tenfold
toward the largest. Phase noise is quoted at 100 ms with 12 dB/oct, phase drift from the instrument's own output at
200 mV rms, and pickup with a 50 Ω input. The third is the definition, as the reserve above shows, and as amplitude
stability shows too: benchmark 3 states it for the input alone and benchmark 1 for the sine output alone, where the
note measured the two together. The fourth is what a number claims. A sheet's limit holds for every unit over a
temperature range, and a typical value describes a usual unit, while one measurement of one E2x2 is at best a typical
value of that unit.

Table 419 takes the quantities of Table 418 one by one. Of the fifteen, one is comparable now in kind, the phase drift
from the interface's output to its inputs. Three are bounded or estimated from the note's numbers: the dynamic reserve
and the phase noise from noise alone (Eqs. 584 and 585), and the pickup as an upper bound. Four are measured in
relative units only, one is a comparison of features, and six have no measurement yet. The last column names the
setup of Figure 541 that each missing measurement needs.

*Table 419. The benchmarks, what the E2x2 measurements give now (`notes/lockin_performance.md` and
`gain_stability.md`; in `gain_stability.md` input 1 is the line input and input 2 the microphone input), and what
is missing.*

| Benchmark | The sheets' definition or condition | What the E2x2 measurements give now | What is missing, and the measurement |
|---|---|---|---|
| Input voltage noise | Volts per root hertz at the connector, input shorted or terminated in 50 Ω, at the most sensitive range | $-156.8$ and $-156.3$ dBFS/√Hz near 1 kHz, microphone input at its lowest gain and line input at a low gain, inputs shorted (note, Table 3): relative only | $K$ at those gains and at the highest gain (Eq. 583), and the noise at the highest gain; the calibrated source, then the termination |
| Largest input | The input range: the largest signal before overload, per setting | A test level of about $-4$ dBFS that the path handled cleanly; the top itself was not measured | The level at which the input clips or its distortion rises, in volts, per gain; the calibrated source with the level raised in steps |
| Gain accuracy | $\pm 1$ % class over a stated temperature range | None: the program reads full-scale units, and volts only through a calibration (Section 29) | The lock-in's $R$ in volts against the voltmeter at several frequencies and levels after one calibration at 1 kHz; the calibrated source |
| Amplitude stability | Per kelvin, of the input alone or of the sine output alone | $+264.8$ and $+179.7$ ppm/K of the loop to the line and microphone inputs, the output and the input together, against the room's temperature (`gain_stability.md`, Table 3): relative to a mixed quantity | The output and the input apart: the input fed from a source steadier than the interface, and the output read by the voltmeter, each logged with the temperature |
| Dynamic reserve | Largest tolerated interferer over full scale (benchmark 1) or over the signal at the reference (benchmark 2), within the operating range | From noise alone, 114 to 134 dB with the inputs alone and 100 to 120 dB through the loop for $\tau = 0.1$ to 10 s and 1 % accuracy (Eq. 584); about 75 dB where the loop's second harmonic of an interferer at half the reference lands on it (note, Section 3): an estimate | A weak tone at the reference with an interferer at the test level at several offsets, the weak tone's error read against the interferer's level; the two tones |
| Harmonic rejection, distortion | The response to an input at a harmonic of the reference ($-80$ dB); the signal input's distortion ($-80$ dB) | The reference is a computed sine, so an input at $hf_r$ reaches the output only through the filter, at the filter's gain at $(h-1)f_r$ (the form of Eq. 29); the loop's second harmonic is $-74.5$ dBc at $-4.05$ dBFS, output and input together (note, Section 2) | The input's own distortion from the low-pass-filtered generator, and the response to a tone at $3f_r$ as a check; the calibrated source and the two tones |
| Coherent pickup | Pickup of the instrument's own output at its input, 50 Ω input, in dB | At most 140.0 dB below the test level at the output's frequency on the microphone input and 140.7 dB on the line input, inputs shorted, output playing (note, Section 2): an upper bound | The lock-in's own reading at the output's frequency with the input terminated while the output plays, over a long record: at $\tau = 10$ s its noise lies 173.9 dB below the test level (note, Table 4), 33.9 dB under the spectra's bound; the termination |
| Phase noise | rms phase at 1 kHz with 100 ms and 12 dB/oct, internal and external reference | Allan deviation at 0.1 s of 52.5 and 30.4 nrad, line and microphone inputs, four sections of 0.1 s (`gain_stability.md`, Section 4); from noise alone, 0.126 µrad rms through the loop at the sheets' setting (Eq. 585): an estimate | A record with two sections of 0.1 s and the rms of $\theta$, with the generator's tone as reference and with the PLL on a generator on its own clock |
| Phase drift | Per kelvin; benchmark 2 from its sine output to its signal input at 200 mV rms | $-10.67$ and $-6.19$ µrad/K at 1 kHz from the interface's output to its line and microphone inputs, against the room's temperature (`gain_stability.md`, Table 3): $6.1 \times 10^{-4}$ and $3.5 \times 10^{-4}$ °/K against benchmark 2's bound of $2 \times 10^{-3}$ °/K (34.9 µrad/K): comparable in kind | The same up to 20 kHz, and the level in volts |
| Absolute phase | The phase's error against the true phase (below 1°) | None: the phase against the generator's tone includes the offset $\Delta$ and the interface's own phase response | The phase of an RC network of known parts against its computed phase, with the ratio of two inputs (Section 22) taking out the interface's common phase |
| Frequency accuracy | ppm of the internal oscillator; a 10 MHz input on benchmarks 2 and 3 | None: the output and the inputs share one clock, to $9 \times 10^{-13}$ (`gain_stability.md`, Section 5), but the clock's own offset was not measured, and the E2x2 takes no clock | The output tone's frequency against a counter locked to a 10 MHz standard |
| External reference | Frequency range; time to lock; phase noise with an external reference | None on hardware: the PLL locked in the engine's checks (Section 22), and it reports itself locked after at least $(2\ln(1/L) + 2)/B_L$, 0.80 s with the Lock-in page's defaults, $B_L = 10$ Hz and a limit $L = 0.05$ rad (Section 78.5) | The time to lock and the phase noise against a generator on its own clock, sine and square wave, through an attenuator into the audio input |
| Filters, data rate, latency | Time constants, slopes, a synchronous filter; the stored or streamed rate; a low-latency output | One to four sections (6 to 24 dB/oct) with $\tau$ up to $10^4$ s, the synchronous mean, eight demodulators and two PLLs (Section 22, `engine/src/lockin.h`): a comparison of features | The latency from a step at the output to the reading, and the largest output rate the gateway sustains |
| Input impedance, common-mode rejection, current input | 10 MΩ and 25 pF; 90 to 100 dB; a current input | None; the E2x2 has no current input | Each input's impedance from the level lost across a known series resistor; the rejection of the balanced microphone input with both legs driven together; a current input only through an external transimpedance amplifier |
| Sine output | Amplitude accuracy and stability, distortion, noise density | The output's share of the looped noise near 1 kHz, $-143.2$ dBFS/√Hz referred to the microphone input (note, Table 3, by difference); its distortion only together with the input's: relative only | The output's noise and distortion in volts, read on an input at a higher gain, the distortion through a notch at the fundamental |

The phase drift is the one quantity measured the way a sheet states it: benchmark 2 specifies it from its own sine
output to its own signal input, and the E2x2 record is the same loop through the interface's output and inputs. It
still differs in three ways, which the benchmark closes: the note's coefficient is for 1 kHz alone, where the sheet's
bound covers everything below 20 kHz; the levels were about $-8.3$ and $-3.6$ dBFS (`gain_stability.md`, Section
8.4), not a stated voltage; and the temperature is the room's, logged beside the interface, where a maker's figure
comes from a controlled change.

### 183.3 What the note's ranges give in the sheets' terms

**Volts.** A channel's factor $K$ relates a sample $s$ to the voltage $v = Ks$ at the connector (Eq. 75), so a noise of
one-sided density $S$ in FS²/Hz has the density $K^2 S$ in V²/Hz. With $S = 10^{D/10}/2$ for a density $D$ in
dBFS/√Hz (`notes/lockin_performance.md`, Section 1) and $V_\mathrm{FS} = K/\sqrt{2}$ the rms voltage of a full-scale
sine (Section 29.2),

$$
e_n = K\sqrt{S} = V_\mathrm{FS}\,10^{D/20} , \qquad
R_1 = L_t - D = 20\log_{10}\frac{V_t}{e_n \times 1\ \sqrt{\mathrm{Hz}}} ,
\tag{583}
$$

with $e_n$ the input-referred noise in V/√Hz, $L_t$ the test level in dBFS and $V_t$ its rms voltage, and $R_1$ the
range below the test level in a bandwidth of 1 Hz, a ratio that needs no $K$. For the shorted microphone input,
$10^{-156.8/20} = 1.45 \times 10^{-8}$, so each volt rms of full scale at its gain gives $e_n = 14.5$ nV/√Hz: the
noise in volts waits only for $V_\mathrm{FS}$ at that gain. Its range in 1 Hz is $R_1 = -4.05 - (-156.8) = 152.8$ dB,
and the line input's $-3.78 - (-156.3) = 152.5$ dB. A sheet gives the same ratio from its input range $V_r$ (peak) and
its noise at that range: $20\log_{10}[V_r/(\sqrt{2}\,e_n \times 1\ \sqrt{\mathrm{Hz}})]$, which is
$20\log_{10}[0.01/(\sqrt{2} \times 2.5 \times 10^{-9})] = 129.0$ dB for benchmark 2 at its 10 mV range and
$20\log_{10}[0.001/(\sqrt{2} \times 2.5 \times 10^{-9})] = 109.0$ dB for benchmark 3 at its 1 mV range. These two
figures describe the benchmarks' most sensitive settings, where their noise in volts is lowest and their range in 1 Hz
smallest; the E2x2's figures describe the microphone input at its least sensitive setting and the line input near
its least sensitive, and are taken at the test level, not at the top. The sheets give no noise for their larger ranges
in numbers, so the comparison of like settings waits for the E2x2's $K$ and noise at each gain, and for the
benchmarks' noise at their larger ranges.

**Dynamic reserve.** A component of rms amplitude $A$ reads with the scatter $\sigma_X$ of Eq. (28) in each of $X$ and
$Y$, so its level reads to the fraction $\varepsilon = \sigma_X/A$. The smallest signal read to $\varepsilon$ therefore
lies $20\log_{10}(1/\varepsilon)$ above the noise $N = 20\log_{10}(\sqrt{2}\,\sigma_X)$ in dBFS, the noise that the
note's Table 4 subtracts from the test level. With an interferer at the level $L_\mathrm{int}$ and nothing but noise
limiting the reading,

$$
\mathrm{DR} = L_\mathrm{int} - L_\mathrm{min} , \qquad L_\mathrm{min} = N + 20\log_{10}\frac{1}{\varepsilon}
\quad\Rightarrow\quad \mathrm{DR} = (L_t - N) - 20\log_{10}\frac{1}{\varepsilon}
\quad \text{for } L_\mathrm{int} = L_t ,
\tag{584}
$$

in benchmark 2's definition. With $\varepsilon = 1$ %, $20\log_{10}(100) = 40.0$ dB, and the ranges of the note's
Table 4 give, for four sections of $\tau = 0.1$, 1 and 10 s, $154.0 - 40.0 = 114.0$, 123.9 and 133.9 dB on the
shorted microphone input, 113.8, 123.6 and 133.6 dB on the shorted line input, and 100.2, 110.1 and 120.1 dB through
the interface's own loop. These are upper values that noise alone allows. The two-tone benchmark finds whether anything
else lowers them: the converter's spurs and intermodulation, the interferer's own noise at the reference (which the
notch of Figure 541 removes, and which benchmark 1's manual names as what limits any real test at 100 dB), and the
filter's leakage for interferers close to the reference. The 1 % is a case, not a value the sheets fix: benchmark 1's
"a few percent of full scale" at 5 % would add $20\log_{10}(0.05/0.01) = 14.0$ dB.

**Phase noise.** A scatter $\sigma_X$ in the quadrature component of a signal of rms amplitude $R$ turns its phase by
$\sigma_X/R$ radians, so that with the noise $N$ in the lock-in's bandwidth $B$,

$$
\sigma_\theta = \frac{\sigma_X}{R} = 10^{-(L_t - N)/20}\ \text{rad} , \qquad N = D + 10\log_{10}B , \qquad
B = \frac{1}{8\tau}\ \text{for two sections} ,
\tag{585}
$$

$B$ from Eq. (27). At the sheets' setting, $\tau = 0.1$ s with 12 dB/oct, $B = 1.25$ Hz and $10\log_{10}1.25 = 0.97$
dB. Through the loop, $N = -143.0 + 0.97 = -142.0$ dBFS, $L_t - N = -4.05 + 142.0 = 138.0$ dB and
$\sigma_\theta = 10^{-138.0/20} = 1.26 \times 10^{-7}$ rad, 0.126 µrad or $7.2 \times 10^{-6}$ degrees. With the
inputs alone it is 0.026 µrad. Benchmarks 1 and 2 bound theirs with the internal reference below 0.0001°, 1.75 µrad,
and state 0.005° (87.3 µrad) and below 0.001° (17.5 µrad) with an external reference. Eq. (585) counts only the noise
the spectra show. A phase record at that setting, with the generator's tone as the internal reference and with the
PLL as the external one, is the benchmark; `gain_stability.md` measured an Allan deviation, a different statistic,
with four sections, not two.

### 183.4 Two bench setups that the spectra cannot replace

Figure 541 draws the two setups that the missing measurements of Table 419 need beyond a cable from the output to an
input. **The calibrated source** drives one input from a generator through a low-pass filter that removes the
generator's harmonics, with a true-rms voltmeter across the input. It gives $K$ at the gain under test, the gain's
accuracy against the voltmeter, the largest clean input as the level is raised, and the input's own distortion. A
50 Ω termination in the source's place then gives the noise and the pickup in volts. **The two tones** sum, in a
resistive adder, the E2x2's own output tone at the reference frequency, through an attenuator of known ratio, and a
generator's interferer away from the reference, through a notch at the reference that removes the interferer's noise
there. The lock-in, referenced to the output's own tone, reads the weak tone as the interferer is raised. The
frequency counter, the generator on its own clock for the external reference, the RC network and the temperature log
need no more than one cable each and are not drawn.

![Figure 541](figures/framework_lockin_benchmark_setups.png)

*Figure 541. The two bench setups that the benchmarks against commercial lock-ins need: (top) a calibrated source, a
generator through a low-pass filter into one E2x2 input with a true-rms voltmeter across it, and a 50 Ω termination in
its place for the noise and the pickup; (bottom) two tones, the E2x2's own output tone at the reference through an
attenuator and a generator's interferer through a notch at the reference, summed into the input. Drawing:
`scripts_archive/lockin_benchmarks/fig_lockin_benchmark_setups.py`.*

### 183.5 What this leaves to the user

The benchmarks need choices that are the user's, and none is made here.

- **Which gains to measure.** The sheets quote noise at their most sensitive setting; the E2x2's knob is continuous.
  The cases are the lowest and the highest gain of each input, or those and one between; each adds a calibration and a
  noise spectrum.
- **The accuracy $\varepsilon$ of the reserve's smallest signal.** The cases are 1 %, which Eq. (584) uses, and the
  "few percent" of benchmark 1's definition; the choice moves the reserve by up to 14 dB.
- **The instruments the setups need.** A true-rms voltmeter, a second generator, a notch and a low-pass filter, an
  attenuator and adder of known ratios, a 50 Ω termination, a frequency counter with a 10 MHz standard, and the
  temperature logger already used.
- **Where the results go.** The cases are `notes/lockin_performance.md`, which already holds the E2x2 measurements, or
  a note of their own.
- **Naming the benchmarks.** This section describes them by design, as the project's notes do for commercial
  instruments; naming them is the user's decision.
