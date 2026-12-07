# Scarlett 4th-gen and Topping interfaces as pulse digitisers: hardware and measured performance (read 2026-12-07)

Research record, kept unchanged except that local paths now point at the copies kept in this
project (sources/interfaces/ for documents and images, scripts_archive/research_helpers/interfaces/ for scripts).

Stage labels: [ANALOG] the interface's analog input stage or coupling; [ADC-HW] fixed digital hardware inside the ADC
chip (decimation filter, digital HPF); [IF-DSP] the interface's own DSP or firmware; [SW] host software. "p.N / idx K"
gives the printed page N and the 0-based PDF index K. PDFs were rendered to PNG at 130–200 dpi and read as images.
Everything not marked "secondary" comes from a maker document or chip datasheet.

## Headline findings

1. **ADC in the Scarlett 2i2 4th Gen: Cirrus Logic CS5381-KZZ, high certainty.** A board photo shows "CIRRUS LOGIC
   CS5381-KZZ AADXDK2203" at U4 beside a CIRRUS CS43198 DAC; silkscreen "SCARLETT GEN4 2I2 MAIN BOARD", "(C) FOCUSRITE
   AUDIO ENGINEERING 2022" (soundref.com review photos, downloaded and read). No teardown found for the Solo, 4i4, 16i16,
   18i16 or 18i20; their ADCs are unknown.
2. **CS5381 at 192 kHz (quad speed) is a narrow-passband, low-latency filter** [ADC-HW], datasheet DS563F3 (Oct 2021),
   p.7 / idx 6: passband (−0.1 dB) to 0.24 Fs = 46.1 kHz; stopband from 0.78 Fs = 149.8 kHz, ≥97 dB; ripple
   −0.1/+0.035 dB; group delay 5/Fs = 26 µs. Inference: content between 96 and 150 kHz folds into 42–96 kHz without
   full attenuation; only about 0–42 kHz is fully alias-protected. The digital HPF is enabled by a pin (not
   software-switchable); −3 dB at 1 Hz at 48 kHz, scaling with Fs.
3. **ADC in the Topping E2x2 family: probably AKM AK4621 (24-bit/192 kHz codec), low-to-medium certainty.** Sources: a
   Chinese review naming it and an ASR forum post ("It seems to be an AK4621"); no photo. Consistency checks
   (inferences): AK4621 ADC S/N 115 dB A-weighted equals Topping's "Input DNR (ADC) 115 dB"; Topping's graphic shows one
   "AD/DA" chip (a codec); the AK4621 has an external VREF pin, matching Topping's marketed "LNRD reference module"; the
   measured E2x2 response at 192 kHz extends to about 90 kHz, matching the AK4621's 87 kHz passband and not a
   CS5381-type 46 kHz passband. If AK4621, at 192 kHz [ADC-HW] (datasheet MS1258-E-02, 2017/09): sharp filter passband
   87.0 kHz (−0.005 dB), stopband 106 kHz at ≥100 dB, group delay 36/fs = 187.5 µs; short-delay filter passband
   76.1 kHz (−0.01 dB), stopband 141.1 kHz at ≥79 dB, group delay 11/fs = 57 µs; HPF −3 dB at 4.0 Hz, disabled per
   channel only in serial-control mode.
4. **Line-input maximum levels (maker specifications):** Scarlett 4th gen, all models, +22 dBu at minimum gain = 9.75
   Vrms = 13.8 V peak; Topping E1x2/E2x2/E2x2 OTG/E4x4 Pre/E8x8 Pre +23.9 dBu = 12.1 Vrms = 17.2 V peak.
5. **Noise above 20 kHz at 192 kHz sampling** (AV Watch, RMAA loopback, DAC plus ADC): both the 2i2 and the E2x2 OTG
   have a flat floor to about 40–50 kHz, then a steep rise of roughly 30 dB towards 90 kHz; at 96 kHz neither shows the
   rise. ASR forum users attribute the Topping's rise to ADC noise shaping; one E4x4 owner reports a spurious tone near
   75 kHz at 192 kHz.
6. **Scarlett DSP features** (2i2 guide v4, p.17–18 and p.40; Focusrite product page; Sound On Sound): Air "Presence" is
   analog [ANALOG]; Air "Presence & Harmonic Drive" is DSP [IF-DSP] and unavailable at 176.4/192 kHz; Clip Safe
   [IF-DSP plus analog gain change] unavailable at 176.4/192 kHz; Auto Gain is a one-shot 10 s procedure that leaves a
   fixed gain. All switch off from the front panel or Focusrite Control 2 (off = "the preamp is clean"). Gain on the
   2i2/4i4 and larger models is a digitally controlled preamp in 1 dB steps; the Solo keeps an analog-pot input stage.
   Topping has no EQ or dynamics DSP; front gain is an analog pot plus optional +0 to +20 dB digital gain [IF-DSP].

## A. Focusrite Scarlett 4th gen

Primary documents: 2i2 v4.0 (specifications p.43 / idx 42; physical p.44 / idx 43); Solo v4.0 (p.36 / idx 35); 4i4
v2.0 (p.47 / idx 46); 16i16 v3.1 (p.52 / idx 51); 18i16 v3.0 (p.53 / idx 52); 18i20 v3.0 (p.59 / idx 58). All guides
state figures measured "following AES17" where possible. Newer guide versions (v5–v8) exist but were not downloadable.
Common: 44.1–192 kHz, 24-bit; mic EIN −127 dBu A-weighted; no response limit beyond 20 Hz–20 kHz and no latency figure.

**A1. Scarlett 2i2 4th Gen** (guide v4.0, 2024-06-13), p.43 / idx 42: line inputs 20 Hz–20 kHz ±0.05 dB; DR 115.5 dB
A-weighted; THD+N −100 dB (−1 dBFS at 8 dB gain); maximum +22 dBu at minimum gain; gain range 69 dB; input impedance
60 kΩ. Mic 116 dB A-weighted, +16 dBu, 3 kΩ. Instrument +12 dBu, 1 MΩ, 113 dB. No unweighted DR, no DR per rate.
Gain: software gain in ±1 dB increments (p.11 / idx 10); AV Watch saw 0–70 dB in 1 dB steps (secondary); SOS (Oct 2023)
describes digitally controlled preamps with rotary encoders; Inst mode raises minimum gain to +7 dB (p.15 / idx 14).
Chips: ADC CS5381-KZZ and DAC CS43198 (high certainty); preamps under a shield, not identified.
Input coupling [ANALOG]: not documented. ASR measured the ADC response at 192 kHz: −0.115 dB at 20 Hz, about −0.3 dB at
10 Hz (plot reading), an equivalent single-pole corner of about 2.7–3.3 Hz (calculation), combining analog coupling and
the CS5381 HPF if enabled.
Processing [IF-DSP]: Air modes Off ("The preamp is clean"), Presence (analog), Presence + Harmonic Drive ("Only
available up to 96kHz"); Clip Safe monitors "up to 96,000 times a second", "a combination of analogue preamp adjustment
and DSP", not available at quad rates (p.17 / idx 16); Auto Gain 10 s then fixed (p.15–17); Air Harmonic Drive and Clip
Safe unavailable at 176.4/192 kHz (p.40 / idx 39). No documentation of any always-on digital trim in the record path.
Driver: USB 2.0 Type-C; Windows driver with Focusrite Control 2 (p.7 / idx 6); release 4.150.0 (17 Aug 2026), Windows
10/11 64-bit, ASIO and WDM with multiple WDM endpoints; macOS class compliant (SOS). Windows without the vendor driver,
WASAPI-exclusive behaviour and the ASIO container format not determined. SOS latency (macOS, 44.1 kHz, 32 samples): round
trip "north of 7ms" without the kernel extension, under 5 ms with it.
Measurements (secondary):
- ASR (amirm, 26 Nov 2024; plots 24 Nov 2024; front TRS line input; ASIO): ADC full scale at "1.7 volt input" with gain
  annotated "0 dBFS"; SINAD 92.3 / 90.1 dB; THD+N 0.0024 % / 0.0031 %; H3 near −93 dBFS. The 1.7 V clip point conflicts
  with +22 dBu; forum replies suggest gain not at minimum or Inst on; unresolved on thread pages 1–6. Dynamic range
  (AES17, weighting not stated) 111.6 / 111.7 dB. Response at 192 kHz: −0.055 dB at 20 kHz, about −0.45 dB at 50 kHz,
  −0.9 dB at 60 kHz, −2.2 dB at 70 kHz, below −5 dB at about 78 kHz (steeper than the CS5381 quad-speed curve alone,
  about −3 dB at 0.4 Fs = 77 kHz in datasheet Fig. 11, so some extra analog roll-off; inference). Linearity within
  ±0.05 dB down to about −95 dBV; 0.5–1 dB deviations below −110 dBV. THD+N vs frequency at 48 kHz −89 to −93 dB (Ch1),
  −88 to −90 dB (Ch2) from 20 Hz to 2 kHz, rising to −83 dB near 7 kHz.
- AV Watch (Fujimoto Ken, 24 Mar 2025, RMAA 6.4.5 Pro, ASIO, external loopback, Air off; DAC included): DR (A) 112.7 dB
  at 48 kHz, 113.4 dB at 96 kHz, 112.4 dB at 192 kHz; noise (A) −112.5, −112.8, −111.6 dB; THD 0.00053 %; crosstalk
  about −95 dB. Noise spectrum at 192 kHz flat near −144 dB (per-bin RMAA units) from 100 Hz to about 45 kHz, then rising
  from about 45–50 kHz to about −110 dB at 90 kHz; at 96 kHz flat to 48 kHz with no rise. Inference: the rise starts at
  the CS5381 quad-speed passband edge (0.24 Fs = 46 kHz); the modulator runs at 6.144 MHz, so at 192 kHz the oversampling
  ratio is only 32 and shaped noise in the 46–150 kHz transition band is only partly removed; the DAC could contribute.

**A2. Scarlett Solo 4th Gen** (v4.0): line input +22 dBu, 60 kΩ, DR 113 dB A-weighted, THD+N −100 dB, gain 57 dB (p.36 /
idx 35); mic +9.5 dBu, 113 dB; Air only on mic (p.13 / idx 12); no Clip Safe or Auto Gain; SOS: analog-pot input stage of
the 3rd generation retained; all 4th-gen models get improved converters. ADC unknown; no independent measurements.

**A3. Scarlett 4i4 4th Gen** (v2.0, 2024-06-13; v1 2023-08-30), p.47 / idx 46: variable line inputs 1–2 +22 dBu, 60 kΩ,
115.5 dB A-weighted, −100 dB THD+N, gain 69 dB; fixed line inputs 3–4 +22 dBu, 60 kΩ, 115.5 dB, THD+N −105 dB, ±0.02 dB
(inference: no variable preamp on 3–4). Soundref (secondary) asserts the same converters as the 2i2; unverified. DSP
monitor mixer [IF-DSP] feeds outputs and loopback; record inputs routed directly.

**A4. Scarlett 16i16 / 18i16 / 18i20 4th Gen:** variable line inputs +22 dBu, 24 kΩ, 115.5 dB A-weighted, −100 dB at 8 dB
gain, 69 dB; 16i16 fixed inputs 3–6 at +22 dBu, 48 kΩ, −106 dB, ±0.02 dB (p.52 / idx 51); 18i16 fixed inputs 5–8 at
48 kΩ (p.53 / idx 52); 18i20 eight combo inputs at 24 kΩ (p.59 / idx 58), line outputs 122 dB. All have Auto Gain, Clip
Safe and Air; ADCs unknown; no independent ADC measurements.

## B. Topping Professional

Products: E1x2 OTG, E2x2, E2x2 OTG, E4x4 Pre, E8x8 Pre (no "E4x4 Pro"). Manuals from download.topping.pro dated Sept
2025 (E8x8 Pre July 2025), read as images; specification tables "@24bits/96kHz", "the result of the test in TOPPING
laboratory". Common line input (E2x2 V1.6 p.6 / idx 14; E2x2 OTG V1.3 p.6 / idx 15; E4x4 Pre V1.3 p.6 / idx 14; E8x8 Pre
V1.2 p.14 / idx 31; E1x2 OTG V1.3 p.6 / idx 15): maximum +23.9 dBu; 9 kΩ (ASR's copy of the earlier E2x2 spec read
6 kΩ); 20 Hz–40 kHz ±0.1 dB; THD+N −107 dB A-weighted; DR 115 dB A-weighted (E2x2, E2x2 OTG, E4x4 Pre, E8x8 Pre), 118 dB
(E1x2 OTG); gain "58dB + 20dB (20dB digital gain)". Mic EIN −130.5 dBu, +8.6 dBu, 1.5 kΩ; instrument +14.8 dBu, 1 MΩ.
Rates: 44.1–192 kHz except E8x8 Pre (44.1–96 kHz). OTG port: USB 2.0 Full-Speed at 48 kHz through a "Digital ASRC"
(phone path, not the PC path).
Chips: AK4621 at low-to-medium certainty (E2x2); ASR post (Jun 2024): the E1x2's +3 dB may come from summing both ADC
channels (speculation, matches 115 → 118 dB). USB controller XMOS (Topping image); XU308 a retailer claim (secondary).
An ASR user who opened an E2x2 (Jul 2024) reports dual-gang analog pots for input gain (secondary).
Gain [ANALOG plus IF-DSP]: front knob analog, continuous; Control Center "Digital gain knob" up to +20 dB stacked on the
analog gain (Control Center guide V1.6, p.5 / idx 18), default "+0"; where applied not stated (AK4621 lists no ADC
digital volume, so XMOS firmware likely; inference); users report a non-linear taper near 80–90 % rotation (secondary).
Other processing [IF-DSP]: routing, direct monitoring, solo/mute, polarity only; no EQ or dynamics (AV Watch); no clip
safe or auto gain; settings storable on the device.
Input coupling: not documented; ASR measured −0.229 dB at 20 Hz and about −0.8 dB at 10 Hz at 192 kHz, a single-pole
corner of about 4.5–4.7 Hz, consistent with the AK4621 HPF (4 Hz at 192 kHz, −0.17 dB at 20 Hz) plus analog coupling
(inference).
Driver: Windows ASIO "TOPPING Pro USB Audio Device" (ASR and AV Watch screenshots); buffer set in Control Center
(p.9 / idx 22); manual: "compatible with any DAWs that supports Core Audio on Mac or ASIO on Windows" (E2x2 OTG p.4 /
idx 13); "PC mode / Mobile mode" setting. Class-compliant Windows use, WASAPI exclusive and container format not
determined.
Measurements (secondary):
- ASR E2x2 (amirm, 31 Oct 2023; plots 28 Oct 2023): line in 4 V rms gives −0.15 dBFS (gain setting not stated); SINAD
  110.8 / 109.1 dB at 44.1 kHz; DR (AES17, 4 V reference) 111.0 / 111.5 dB; THD+N vs level about −108 dB near −2 dBFS,
  −54 dB at −55 dBFS; response at 192 kHz flat to 20 kHz (−0.026 dB), about −0.2 to −0.3 dB at 50 kHz, about −1.2 dB at
  about 90–95 kHz; captions "Very mild high-pass filter", "Essentially flat in audible band".
- AV Watch E2x2 OTG (26 May 2025, RMAA loopback, input gain raised slightly): DR (A) 109.7 dB at 48 kHz, 108.4 dB at
  192 kHz; noise (A) −109.7 and −108.0 dB; noise spectrum at 192 kHz about −140 dB floor, slow rise from about 30 kHz,
  steep rise above about 50 kHz to about −114 dB at 90 kHz, spur near 27 kHz at about −125 dB; at 96 kHz flat to 48 kHz
  with spurs near 13 and 27 kHz; loopback response at 192 kHz rolls off from about 30 kHz, about −2.5 dB near 75 kHz (DAC
  included; ASR's ADC-only response is flatter).
- ASR thread users: Feb 2025, the ADC "does include ultrasonic noise shaping" at 192 kHz; Nov 2025, an E4x4 owner saw a
  spurious tone near 75 kHz when recording at 192 kHz.
- No independent ADC measurements found for the E1x2 OTG, E4x4 Pre or E8x8 Pre.

## C. ADC chip datasheets

**C1. Cirrus Logic CS5381, DS563F3, Oct 2021.** 5th-order multi-bit delta-sigma, "Low-Latency Digital Filtering"
(p.1 / idx 0); modulator at 6.144 MHz, no rejection near n × 6.144 MHz, external RC needed (p.16 / idx 15); recommended
input buffer AC-coupled through 10 µF with 100 kΩ to ground and 10 kΩ to VQ (Fig. 24, p.17 / idx 16).
Dynamic range [ADC-HW] (p.6 / idx 5), 10 Hz–20 kHz unless noted, identical at 48, 96 and 192 kHz: A-weighted 120 typ /
114 min dB; unweighted 117 / 111 dB; 40 kHz bandwidth unweighted 114 dB (96 and 192 kHz); THD+N at −1 dBFS −110 typ /
−104 max dB; −107 dB in 40 kHz bandwidth.
Decimation filter [ADC-HW] (p.7 / idx 6), "scales precisely with Fs":

| Mode | Passband (−0.1 dB) | Ripple | Stopband | Attenuation | Group delay |
|---|---|---|---|---|---|
| Single speed (48 kHz) | 0.47 Fs | −0.1 / +0.035 dB | 0.58 Fs | −95 dB | 12/Fs = 250 µs |
| Double speed (96 kHz) | 0.45 Fs | −0.1 / +0.035 dB | 0.68 Fs | −92 dB | 9/Fs = 93.8 µs |
| Quad speed (192 kHz) | 0.24 Fs = 46.1 kHz | −0.1 / +0.035 dB | 0.78 Fs = 149.8 kHz | −97 dB | 5/Fs = 26.0 µs |

Readings from Figs. 9–12 (p.9 / idx 8): about −3 dB near 0.4 Fs, about −10 dB at 0.5 Fs at quad speed. Phase type not
stated (a single group delay suggests linear phase; not explicit). No selectable filters.
Digital HPF [ADC-HW] (p.7 / idx 6; §3.5 p.17 / idx 16): −3 dB at 1 Hz, −0.13 dB at 20 Hz, 10° at 20 Hz, settling 10⁵/Fs,
all for Fs = 48 kHz and scaling with Fs (at 192 kHz: −3 dB about 4 Hz, time constant about 40 ms, settling 0.52 s). The
−3 dB at 1 Hz and the −0.13 dB / 10° at 20 Hz are not consistent for a first-order filter (the latter imply about
3.5 Hz at 48 kHz). The HPF pin (pin 11) high freezes the current DC offset and keeps subtracting it; how Focusrite wires
it is unknown.
Full scale and reference (p.6 / idx 5; p.1 block diagram): full scale 1.13 × VA Vpp differential (1.07–1.18 × VA), 5.65
Vpp = 2.0 Vrms differential at VA = 5 V; internal reference powered from the 5 V analog supply, so full scale is
ratiometric to VA. Gain error ±5 % (min/max); gain drift ±100 ppm/°C typical; interchannel gain mismatch 0.1 dB; offset
0 LSB with HPF on, 100 LSB off; input impedance 2.5 kΩ differential; isolation 110 dB; the FILT+ reference capacitor
affects low-frequency THD (Fig. 25, p.19 / idx 18).

**C2. AKM AK4621, MS1258-E-02, 2017/09** (Topping; identification uncertain). "Enhanced Dual-Bit" 2-channel ADC with
2-channel DAC; selectable ADC filters Sharp (group delay 39/fs at 48 kHz) and Short Delay Sharp (14/fs) (p.1 / idx 0).
Analog characteristics [ADC-HW] (p.7 / idx 6; fs = 48 kHz, 20 Hz–20 kHz, VREF = AVDD = 5 V): input ±2.82 Vpp × VREF/5
(5.64 Vpp differential; min ±2.62, max ±3.02), full scale scaling with the external VREF pin; input resistance 13 kΩ;
S/(N+D) at −1 dBFS 102 dB at 48 kHz (min 92), 101 dB at 96 and 192 kHz (40 kHz bandwidth); DR 115 dB A-weighted; S/N
115 dB A-weighted (min 105), DR given only at 48 kHz; isolation 110 dB; gain mismatch 0 typ / 0.3 dB max; gain drift
20 ppm/°C, stated with VREF held at +5 V externally.

| Filter / rate | Passband | Stopband | Ripple | Attenuation | Group delay | HPF −3 dB / −0.1 dB |
|---|---|---|---|---|---|---|
| Sharp, 48 kHz (p.9 / idx 8) | 21.8 kHz (−0.005 dB) | 26.5 kHz | ±0.005 dB | 100 dB | 39/fs | 1.0 / 6.5 Hz |
| Sharp, 96 kHz (p.9 / idx 8) | 43.7 kHz | 53.0 kHz | ±0.005 dB | 100 dB | 39/fs | 2.0 / 13 Hz |
| Sharp, 192 kHz (p.10 / idx 9) | 87.0 kHz (−0.005 dB); −6 dB at 96 kHz | 106 kHz | ±0.01 dB | 100 dB | 36/fs = 187.5 µs | 4.0 / 26 Hz |
| Short delay, 192 kHz (p.11 / idx 10) | 76.1 kHz (−0.01 dB); −3 dB at 99.9 kHz | 141.1 kHz | ±0.01 dB | 79 dB | 11/fs = 57 µs | 4.0 / 26 Hz |

Group-delay distortion 0 µs for the sharp filter (constant delay; linear phase inferred); short-delay filter 0 at
192 kHz and ±0.01 µs at 48 kHz, phase type not stated. Which filter Topping uses is unknown. HPF control (p.24 / idx 23):
always enabled in parallel mode; switchable per channel (HPLN/HPRN) in serial mode; Topping's setting unknown.

## D. Summary table

| Interface | ADC (certainty) | Line max (V peak) | Spec DR A (rate) | DR at 48 kHz measured | DR at 192 kHz | Passband at 192 kHz | HPF / coupling | Gain control | Windows driver |
|---|---|---|---|---|---|---|---|---|---|
| Scarlett Solo 4G | unknown | 13.8 (+22 dBu) | 113 | n/a | n/a | n/a | n/a | analog pot | Focusrite ASIO/WDM |
| Scarlett 2i2 4G | CS5381 (high) | 13.8 | 115.5 | ASR 111.6 (ADC); AVW 112.7 (loopback) | AVW 112.4 (loopback); chip 120 | chip −0.1 dB at 46 kHz; measured −0.45 dB at 50 kHz, −3 dB at about 72 kHz | about 3 Hz equivalent; chip HPF about 4 Hz if enabled | digitally controlled preamp, 1 dB steps | Focusrite ASIO/WDM |
| Scarlett 4i4 4G | unknown (claimed CS5381) | 13.8 | 115.5 | n/a | n/a | n/a | n/a | digital steps; fixed inputs 3–4 | Focusrite ASIO/WDM |
| Scarlett 16i16 / 18i16 / 18i20 4G | unknown | 13.8 | 115.5 | n/a | n/a | n/a | n/a | digital steps; some fixed inputs | Focusrite ASIO/WDM |
| Topping E2x2 / E2x2 OTG | AK4621 (low–medium) | 17.2 (+23.9 dBu) | 115 (96 kHz) | ASR 111.0–111.5 (ADC); AVW 109.7 (loopback) | AVW 108.4 (loopback) | chip 87 kHz (sharp); measured about −0.3 dB at 50 kHz, −1.2 dB at about 90 kHz | about 4.6 Hz; chip HPF 4 Hz | analog pot plus 0 to +20 dB digital | Topping ASIO |
| Topping E1x2 OTG | same chip (forum) | 17.2 | 118 | n/a | n/a | n/a | n/a | as E2x2 | Topping ASIO |
| Topping E4x4 Pre | not identified | 17.2 | 115 | n/a | n/a | n/a | n/a | as E2x2 | Topping ASIO |
| Topping E8x8 Pre | not identified | 17.2 | 115 | n/a | not supported (96 kHz max) | n/a | n/a | as E2x2 | Topping ASIO |

## E. Not determined

ADC chips in the Solo, 4i4, 16i16, 18i16, 18i20, E4x4 Pre and E8x8 Pre (no FCC internal photos); photo confirmation of
the AK4621; whether the CS5381 HPF pin (Focusrite) and AK4621 HPF bits (Topping) are enabled; any always-on firmware
gain or trim in the Scarlett record path; where Topping's +20 dB digital gain is applied; ADC-only (not loopback) noise
spectra above 20 kHz at 192 kHz; the cause of ASR's 1.7 V clip point on the 2i2; Windows class-compliant operation,
WASAPI-exclusive bit depth and ASIO container format; gain or level stability against temperature or warm-up (no
measurements found); reference interfaces (MOTU, RME) not covered; Julian Krause's measurements (video only) not used.

## F. Sources (local copies in sources/interfaces/)

- Focusrite user guides (https://fael-downloads-prod.focusrite.com/customer/prod/downloads/<name>):
  scarlett_2i2_4th_gen_user_guide_v4-pdf-en.pdf (v4.0, 2024-06-13), scarlett_solo_4th_gen_user_guide_v4-pdf-en.pdf,
  scarlett_4i4_4th_gen_user_guide_v2-pdf-en.pdf (and v1), scarlett_16i16_4th_gen_user_guide_v3_en.pdf (v3.1),
  scarlett_18i16_4th_gen_user_guide_v3_en.pdf, scarlett_18i20_4th_gen_user_guide_v3_en.pdf.
- Topping manuals (https://download.topping.pro/downloads/): topping_e2x2.pdf (V1.6), topping_e2x2_otg.pdf (V1.3),
  topping_e1x2_otg.pdf (V1.3), topping_e4x4pre.pdf (V1.3), topping_e8x8_pre.pdf (V1.2),
  topping_control_center_guide.pdf (V1.6). Product page https://topping.pro/e2x2-otg/ (images in img/topping_e2x2otg/).
- Cirrus Logic CS5381 DS563F3: https://statics.cirrus.com/pubs/proDatasheet/CS5381_F3.pdf → CS5381_F3.pdf.
- AKM AK4621 MS1258-E-02: https://www.akm.com/content/dam/documents/products/audio/audio-codec/ak4621ef/ak4621ef-en-datasheet.pdf → AK4621EF.pdf.
- Soundref 2i2 4th Gen review (secondary): https://soundref.com/focusrite-scarlett-2i2-4th-gen-review/ (Jan 2024; photos
  img/soundref_212_gallery_04.png and _05.png).
- ASR reviews (secondary): https://www.audiosciencereview.com/forum/index.php?threads/focusrite-scarlett-2i2-4th-gen-interface-review.58790/
  (26 Nov 2024; plots img/asr2i2_*); https://www.audiosciencereview.com/forum/index.php?threads/topping-e2x2-audio-interface-review.49127/
  (31 Oct 2023; thread pages 1–34 checked; plots img/asre2x2_*).
- AV Watch (secondary; images img/avw/): https://av.watch.impress.co.jp/docs/series/dal/1672230.html (2i2 4th Gen, 24 Mar
  2025); https://av.watch.impress.co.jp/docs/series/dal/2016963.html (E2x2 OTG, 26 May 2025).
- Sound On Sound (secondary): https://www.soundonsound.com/reviews/focusrite-scarlett-4th-gen (Oct 2023);
  https://www.soundonsound.com/reviews/focusrite-scarlett-18i20-4th-gen (Jan 2025).
- Focusrite pages: https://us.focusrite.com/scarlett-in-depth; https://support.focusrite.com/hc/en-gb/articles/13070702714130
  (Windows driver 4.150.0, 17 Aug 2026).
- Other secondary: https://www.exound.com/articles/61db5f37-faab-429f-b3b3-eabcc73060a0 (2023-10-08; AK4621 claim);
  https://www.rainlain.com/index.php/2023/10/22/1788/ (gain knob "not very linear").
- Helper scripts: scripts_archive/research_helpers/interfaces/pdftool.py (find, render, info), contact_sheet.py (page
  thumbnails).
