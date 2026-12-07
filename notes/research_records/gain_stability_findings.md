# Gain stability of audio-interface digitizers for a software MCA: findings (read 2026-12-07)

Research record, kept unchanged except that local paths now point at the copies kept in this
project (sources/gain_stability/ for documents, scripts_archive/research_helpers/gain_stability/ for scripts). Labels:
[A] analog hardware (input stage, gain chip, resistors, reference or supply); [D] fixed digital hardware (ADC internals,
interface firmware); [S] software (digital stabilisation in the MCA program). Pages are printed page / 0-based PDF index;
PDFs were rendered and read as images. "(snippet)" means a search-engine summary only (site blocked); "(secondary)" forum
or blog; "(unverified background)" general knowledge not checked.

**Bottom line.** No primary, quantitative measurement of gain drift against temperature or time was found for any
commercial audio interface; the one relevant study (Ljubljana, ERK 2014, two USB sound cards) is no longer online. Among
readable audio ADCs only three families state a gain temperature coefficient: Cirrus ±100 ppm/°C typical; AK4621
20 ppm/°C typical with the reference held fixed externally; PCM1840 −4.4 ppm/°C typical over 15–35 °C. Cirrus, AKM in its
recommended circuit, and the PCM1808 take full scale from the analog supply, so the ADC gain moves 1:1 with the supply:
about 200 ppm per mV on a 5 V rail. Commercial MCAs are specified at 10–75 ppm/°C, with INL ±0.02–0.05 % and DNL
±0.6–1 %, and usually built-in peak-tracking stabilisation.

## 1. ADC datasheets [D core; reference [A] where full scale follows the supply]

| Chip (document, date) | Gain drift | Gain error | Interchannel mismatch | How full scale is set | PSRR | Source page |
|---|---|---|---|---|---|---|
| CS5381 (DS563F3, Oct 2021) | ±100 ppm/°C typ | −5 to +5 % | 0.1 dB typ | Follows the supply: FS = 1.13·VA Vpp (1.07–1.18·VA); VQ 2.5 V; FILT+ 5 V; revision A3 (May 2004) "changed full-scale voltage specification to reflect VA supply voltage" | 65 dB at 1 kHz | p.6/idx5; p.13/idx12; p.24/idx23 |
| CS5361 (DS467F2) | −100 min / +100 max ppm/°C (the only guaranteed limits found) | ±2 % | 0.1 dB | Follows the supply: 1.13·VA (1.10–1.15) | 65 dB at 1 kHz | p.5/idx4; p.10/idx9 |
| CS4272 codec, ADC (Oct 2021) | ±100 typ | ±5 % max | 0.1 dB | Follows the supply: 1.13×VA (1.07–1.19); FILT+ = VA; VCOM = 0.48·VA | 60 dB at 1 kHz | p.14/idx13; p.17/idx16 |
| CS5368 (DS624F5) | ±100 typ | ±5 % | 0.1 dB | Follows the supply: 1.13·VA (1.07–1.19); VQ = VA/2; FILT+ = VA | 65 dB at 1 kHz | p.12/idx11; p.11/idx10 |
| CS5308P (DS1314F2, Jan 2026) | ±100 typ | not specified | 0.1 dB typ | 2.0 Vrms typ; full scale "scales with VDD_A" | 65 dB (100 mVpp, 1 kHz) | p.9/idx8 |
| AK5578 (015016736-E-03, 2022/02) | not specified | FS ±2.7/±2.8/±2.9 Vpp (±3.6 %) | 0 typ / 0.5 dB max | External reference: Vin = 0.56×(VREFH−VREFL) Vpp, VREFH 4.75–5.25 V; recommended VREFH from the analog 5 V via 20 Ω, 0.1 µF and 100 µF, so in practice it follows the supply | 60 dB (VREFH held fixed) | p.9/idx8; p.8/idx7; p.68/idx67 |
| AK5572 (015016766-E-04) | not specified | as AK5578 | 0 / 0.5 dB | same VREFH scheme | 60 dB | p.9/idx8 |
| AK5552 (015099871-E-03) | not specified | as AK5578 | 0 / 0.5 dB | same VREFH scheme | 60 dB | p.9/idx8 |
| AK4621 codec (MS1258-E-02, 2017/09) | 20 ppm/°C typ, "with VREF held +5 V externally" (reference drift excluded) | input ±2.62/±2.82/±3.02 Vpp | 0 / 0.3 dB | Vin = ±2.82 Vpp × VREF/5; VREF pin tied to AVDD | 50 dB (VREF held constant) | p.7/idx6; p.35/idx34 |
| ES9822PRO (advance information 0.3, 2021; third-party mirror) | not specified | not specified | ±0.05 typ / ±0.4 dB max | 3.2 Vrms; on-chip bandgap plus per-side regulators fed from AVCC_L/R (4.5 V), which the pin list calls "ADC reference voltage"; whether full scale follows AVCC not stated | not specified | p.37/idx36; p.6/idx5; p.8/idx7 |
| ES9821 (v0.5.3, esstech.com) | not specified | not specified | ±0.05 / ±0.1 dB | 2 Vrms diff; bandgap → low-noise regulator → VREF_BUF → ADCs | not specified | p.50/idx49; p.7/idx6 |
| PCM4222 (SBAS399A, 2007) | not specified | not specified | not specified | 5.6 Vpp diff; on-chip bandgap at VREFL/R; the on-chip reference "enhances the power-supply noise rejection" | not specified | p.5/idx4; p.17/idx16 |
| PCM4220 (SBAS407C, 2009) | not specified | not specified | not specified | as PCM4222 | not specified | p.4/idx3; p.16/idx15 |
| PCM4204 (SBAS327A, 2004) | not specified | not specified | not specified | ≈6.0 Vpp diff; "two on-chip voltage references" | not specified | p.3/idx2; p.15/idx14 |
| PCM1808 (SLES177B, 2015) | not specified | ±3 % typ, ±6 % max of FSR | ±1 % typ, ±3 % max | Follows the supply: 0.6·VCC Vpp, centre 0.5·VCC | not specified | p.5/idx4; p.6/idx5; p.21/idx20 |
| PCM1840 (SBAS989, Apr 2019) | −4.4 ppm/°C typ, 15–35 °C | not specified | 0.1 dB | Bandgap, VREF 2.75 V, 2 Vrms diff | 102 dB (100 mVpp, 1 kHz on AVDD) | p.5/idx4; p.16/idx15 |
| PCM1865 (SLAS831D, 2018) | not specified | PGA + ADC accuracy 0.5 dB typ | 0.05 dB | Integrated bandgap; 2.1 Vrms single-ended | 80 dB | p.13/idx12; p.15/idx14; p.1/idx0 |

Not obtained: AK5394A (404; a snippet mentioned 150 ppm/°C, unverified); CS53L30 (404); ADAU1977/1979/1361 (timeouts);
ES9826, ES9842PRO, ES9820 (bot check, not bypassed).
What the table shows: (a) apart from the CS5361 the drift values are typical, not limits; (b) for supply-following parts
$N \propto V_{in}/(k V_A)$, so $\delta G/G = -\delta V_A/V_A$; with $V_A = 5$ V and $\delta V_A = 1$ mV that is −200 ppm,
and the 60–65 dB PSRR figures are 1 kHz ripple specs saying nothing about this DC effect; the interface's analog regulator
[A] becomes part of the ADC gain (its tempco in real interfaces unknown); (c) the Cirrus drift spec does not state whether
VA was held fixed; the AK4621's explicitly excludes the reference.

## 2. Input-stage gain chips [A]

| Chip | Gain error | Channel matching | Temperature drift | Other | Source |
|---|---|---|---|---|---|
| THAT 6261/6263/6266 (Doc 600190 Rev 05, ©2018) | −8 to 30 dB: ±0.2 dB typ, ±0.5 dB min/max; 31–34 dB: ±0.3 typ, ±1 dB | ±0.02 dB typ, ±0.25 dB limits | not specified | preamp PSRR 85 dB DC (3.9–5.5 V); ADC-driver PSRR 95 dB DC | page 2 of 20 / idx1; page 3 / idx2 |
| PGA2500 (SBOS289A) | 0.5 dB typ | not specified | not specified | 1 dB steps, 10–65 dB | p.3/idx2 |
| PGA2505 (SBOS396B, 2009) | ±0.5 dB typ | not specified | not specified | 3 dB steps, 9–60 dB | p.3/idx2 |
| CS3318 (DS693F1) | ±0.5 dB typ at +22 dB | ±0.1 dB | not specified | PSRR 80 dB at 250 Hz | p.8/idx7 |
| PCM1865 PGA | 0.5 dB typ | 0.05 dB | not specified | — | p.13/idx12 |

0.5 dB = 5.9 %, 0.2 dB = 2.3 %, 0.1 dB = 1.16 %, 0.02 dB = 0.23 %. No preamp vendor specifies a gain tempco. In the GBS
MCA166 (§3.5) the adjustable gain amplifier was the most temperature-sensitive part, with drift changing sign with gain
setting. Resistor tempco (unverified background): thick film 100–200 ppm/K, thin film ≤25 ppm/K; for a non-inverting
stage $\delta G/G = \frac{G-1}{G}(\alpha_f-\alpha_g)\,\delta T$ (derivation in this record): the TCR mismatch matters. Firmware or
software can change the gain setting [D/S], which breaks the energy calibration; lock the gain after calibration.

## 3. Measured stability evidence

1. Beguš, Policardi, Drnovšek, "Time stability of sound-card sensitivity in acoustic measurement systems", ERK'2014
   Portorož, pp. 269–272 (primary, not read): sensitivity stability and temperature dependence of the EMU 0404 and UGM96
   USB sound cards against an HP 3458A; the PDF URL returns 404; a surviving snippet says the generator's stability was
   "worse by a factor 2" than the EMU 0404 (context missing; unverified).
2. Gammaspectacular forum (secondary), "Spectrum shifts to the left between run", Sept 2024: LaBr3 10×10 with R980 PMT
   at 675 V, GS-USB-PRO, PRA at 384 kHz; Cs-137 peak at bins 1959/1945/1937/1927 at 24/48/72/168 h, −1.6 % over a week with
   room temperature ±1 °C; with 0.1 °C average difference smaller but present; cause unresolved (vendor: HV unchanged,
   divider resistors suspected [A, detector side]); ADC contribution not separable.
   https://www.gammaspectacular.com/phpBB3/viewtopic.php?p=6000
3. Same forum (secondary), "Calibration drift: temperature or voltage?", June 2025: GS-PRO-V5 with Scionix 2×2; "5 % -
   10 %" drift over multi-day runs, lab 65–72 °F; vendor attributes it to PMT divider and crystal.
   https://gammaspectacular.com/phpBB3/viewtopic.php?p=6350
4. Same forum (secondary), "Idea for MCA algorithm", Dec 2021 and May 2024: BecqMoni's stabiliser "works, but produces
   somewhat strange non gaussian peaks"; other methods: PRA's thermistor divider, LED flasher, temperature sensor,
   list-mode post-correction. https://gammaspectacular.com/phpBB3/viewtopic.php?p=4732
5. GBS Elektronik MCA166-USB application note "Behavior at different temperatures" (vendor primary; HTML pages 1–6 of 8 on
   manualsdir.com; date not shown): thermal time constant 33 min; switch-on drift equivalent to a 4–7 °C change; "at least
   3 hours" for equilibrium; gain changes linearly with temperature to first order; drift "depends strongly on the gain
   setting", sign varying; most sensitive part the adjustable gain amplifier [A]; results "reproducible within 100 ppm/°C
   between different MCAs"; Fig. 4 axis ±6×10⁻⁴/°C. Detector drift: CZT500 about 1×10⁻³/°C (τ ≈ 5 min); planar HPGe about
   1×10⁻⁴/°C, from its preamp (τ ≈ 25 min). Drift tolerance (relative drift = 10 % of FWHM): HPGe 1.4×10⁻⁴; CZT 1.8×10⁻³;
   NaI 7.5×10⁻³. Stabiliser [D/S]: ROI centroid, default cycle every 25,000 counts.
   https://www.manualsdir.com/manuals/770094/gbs-elektronik-mca166-usb-behavior-at-different-temperatures.html
6. QuantAsylum QA403 product sheet, Rev H, Feb 2022 (primary spec of an audio-ADC-based analyser): operating range
   10–35 °C with 5 min warm-up; absolute accuracy ±2 %; relative accuracy over the operating range better than ±0.5 %
   (about 200 ppm/°C as an envelope; a spec bound, not a measurement). p.2/idx1.
7. Tavčar, Bojkovski, Beguš, sound-card Johnson-noise thermometer (abstract, NIST-hosted, p.1/idx0): an RME ADI-2 Pro FS
   R BE as ADC/DAC; its DAC reference signal measured with an HP 3458A "to account for the non-ideal voltage reference of
   the sound card". Journal version Measurement 225, 114077 (2024), doi:10.1016/j.measurement.2023.114077 (not read).
8. P.-H. Kamp, time-nuts list, 27 Jun 2010 (secondary opinion): audio-ADC stability concerns "top out at 30 seconds";
   a long-term reference would need a buried zener, a new input stage and a thermal enclosure. No data.
9. Wen et al., Sensors 24, 2621 (2024), doi:10.3390/s24082621 (read via Europe PMC full text): NaI(Tl) detector in a
   thermostat from −20 to 50 °C; Co-57 peak at channel 45.67 (20 °C), 42.99 (30 °C), 37.97 (50 °C) (Table 2); relative
   deviation from the 15 °C spectrum up to 18.64 %, 0.91 % after background-peak correction; Na-22 511 keV up to 19.39 %.
   (42.99 − 45.67)/45.67 = −5.9 % per 10 °C ≈ −0.6 %/°C ≈ 6000 ppm/°C (derivation in this record), about 60× a ±100 ppm/°C ADC.

Per use case at 100 ppm/°C with the GBS tolerances (derivation in this record): NaI 7.5×10⁻³ (ADC negligible); CZT 1.8×10⁻³, used
up by about 18 °C; HPGe 1.4×10⁻⁴, used up by 1.4 °C, so stabilisation is mandatory; SDD (130 eV at 5.9 keV assumed) 10 %
of FWHM ≈ 2.2×10⁻³, about 22 °C; a supply-following ADC adds 200 ppm per mV of VA.

## 4. Commercial MCA/DPP specifications and stabilisation

| Product | Gain drift | INL | DNL | Stabilisation | Status / source |
|---|---|---|---|---|---|
| Mirion Osprey | <75 ppm/°C after 15 min | ±0.025 % FS, top 99 % | ±1 %, top 99 %, incl. INL | digital spectrum stabilisation; LED-stabilised probes (US 7,005,646 B1; 7,049,598 B1); ADC 14-bit, 20 MHz | read: SPC-257 rev B p.3/idx2, p.2/idx1 |
| Ortec DSPEC 50/502 | <50 ppm/°C (typ <30); offset <5 ppm/°C FS | — | — | digital stabiliser, gain and zero | read: brochure p.6/idx5 (distributor copy) |
| Ortec digiBASE | not found | <±0.05 % | <±1 % (top 99 %) | centroid of a designated peak adjusts fine gain | (snippet) |
| Ortec 928 EASY-NIM MCB | +50 ppm/°C | — | — | — | (snippet), unverified |
| Amptek DP5 / PX5 / MCA8000D | <20 / <30 / ±10 ppm/°C typ | MCA8000D <±0.02 % | MCA8000D <±0.6 % | — | (snippet) |
| CAEN DT5780 | not specified | not specified | not specified | external input for detector temperature | read: datasheet p.4/idx3, p.5/idx4 |
| CAEN DT5771 | — | 0.04 % | <±3 % | — | (snippet), unverified |
| Parsek 4K-SADC-USB (Wilkinson) | generator-peak drift ≤0.1 % within 8 h | 0.04 % | +1.0 % | — | read: reproduced in Ruskov 2015, Table 5, p.4/idx3 |
| GBS MCA166 | ≈100 ppm/°C scatter between units | — | — | ROI centroid stabiliser | §3.5 |
| Bridgeport Instruments | no ppm figure | — | — | temperature lookup tables for threshold, maximum energy and keV/bin | read: technology overview p.1/idx0 |

Kromek GR1/SIGMA, RadiaCode, Atom Spectra: no stability specification found. GS-MAX-8000: temperature probe with
user-calibrated compensation over −40 to +40 °C (vendor page; no numbers). Theremino claims HV feedback gives "no initial
thermal drift" and recommends a two-marker calibration before each measurement (vendor blog, secondary).

Stabilisation methods: (1) reference-peak tracking [S or D]: the centroid of a chosen peak sets the fine gain; GBS
derives an optimal cycle length; the classic two-peak gain-and-zero scheme is Dudley, NIM 25, 297–313 (1963),
doi:10.1016/0029-554X(63)90201-5. (2) Artificial reference [A + S]: LED or light pulser, Bi-207 light pulser, electronic
pulser: Yamashita, NIM 114, 75 (1974), doi:10.1016/0029-554X(74)90332-2; Bolton, NIM 174, 411 (1980),
doi:10.1016/0029-554X(80)91091-5; Hendrick, RSI 27, 240 (1956), doi:10.1063/1.1715535; Ageno, RSI 34, 997 (1963),
doi:10.1063/1.1718673. What each sees (reasoning in this record): an electronic pulser at the interface input tracks only
interface drift; an LED tracks PMT plus electronics; a gamma line tracks the whole chain. (3) Temperature-sensor
feed-forward [A/D/S]: Bridgeport's tables, the CAEN temperature input, SiPM bias updates (Hackaday "Pomelo" log, 2024,
secondary). (4) Background-peak or full-spectrum software correction [S]: Wen 2024; le Roux & Bezuidenhout, Appl.
Radiat. Isot. 181, 110069 (2022), doi:10.1016/j.apradiso.2021.110069; Casanovas, Radiat. Meas. 47, 588 (2012),
doi:10.1016/j.radmeas.2012.06.001; Salathe et al., arXiv:2603.03461 (v2, 21 Apr 2026; abstract read). (5) List-mode
post-correction [S] (forum, secondary). Dudley, le Roux, Casanovas and the pulser papers known from Crossref metadata only.

## 5. Nonlinearity

Datasheet THD+N [D core]: CS5381 −110 dB typ (−104 max) at −1 dBFS; CS5361 and CS5368 −105/−99 dB; CS4272 −100/−94 dB;
AK5578/AK5572 S/(N+D) 112 dB typ (min 100), AK5552 106 dB, AK4621 102 dB; PCM1808 −93/−87 dB at −0.5 dB; PCM1840 −98/−80 dB;
ES9822PRO −117/−114 dB; ES9821 −112/−109 dB; PCM4222 Fig. 8 (p.10/idx9) about −121 dB from −140 to −20 dB, rising to about
−107 dB near full scale; Fig. 10 a straight transfer line from −140 to 0 dB.
THD to INL (derivation in this record, memoryless polynomial, valid only insofar as 1 kHz distortion reflects the static curve):
$y=x+a_2x^2+a_3x^3$, $x=A\sin\omega t$ gives $HD_2=a_2A/2$, $HD_3=a_3A^2/4$; for unipolar pulses on $[0,X]$, $X\approx A$:
$\mathrm{INL}_2=HD_2/2$, $\mathrm{INL}_3=\tfrac{2}{3\sqrt3}a_3X^2=1.54\,HD_3$. At −110 dB ($3.2\times10^{-6}$) INL ≈
1.6–4.9×10⁻⁶ FS; worst listed (PCM1808, −87 dB max, $4.5\times10^{-5}$) INL ≤ 7×10⁻⁵ = 0.007 % FS. THD+N includes noise, so
these are upper bounds for the ADC core, 3–25× better than commercial MCA INL specs (0.02–0.05 %).
Caveats: shaped pulses are not 1 kHz sines; the input stage [A] usually dominates distortion; the CS5381 datasheet warns
that capacitors with a large voltage coefficient "can degrade signal linearity" and recommends C0G (p.16/idx15), and says
the internal reference settles within 2500 LRCK cycles after reset. ESS parts apply a deliberate digital predistortion
[D] ("THD Compensation", $x+c_2x^2+c_3x^3$; ES9821 hardware-mode defaults C2 = 6, C3 = −13 in register units, "should be
tuned for each device in-situ", p.24/idx23; the ES9822PRO has the same block, p.9/idx8); interface firmware could set
these without the user seeing it.
DNL (unverified background): delta-sigma ADCs are monotonic with no missing codes; noise of many LSB dithers code-width
errors. A 2¹³-channel histogram of unipolar pulses from a 24-bit converter spans 2²³/2¹³ = 1024 codes per channel (arithmetic in
this record). DNL-like combs come mainly from the MCA software [S] (peak picking on a 5.2 µs grid, non-integer rebinning).
With 16-bit codecs such as the CM108AH there are only 2¹⁵/2¹³ = 4 codes per channel, so the rebinning risk is real.
No published sound-card MCA DNL or INL found. The "INL 0.04 % / DNL 1 %" that search engines attribute to Ruskov (JINR
2015) belongs to the Parsek Wilkinson ADC (Table 5), not the sound card (Realtek ALC889). Sugihara et al., AJP 81, 792
(2013), doi:10.1119/1.4816264, and Ibrahim et al., AIP Conf. Proc. 1584, 50 (2014), doi:10.1063/1.4866103, build
sound-card MCAs; not read.

## 6. Unknowns

No measured gain drift against temperature or time for any audio interface; ERK 2014 text inaccessible. ADC chips of the
Scarlett 4th gen (other than the 2i2) and Topping E2x2/E4x4 not determined in this record (Focusrite marketing says only
"RedNet converters", secondary). Whether the Cirrus drift spec holds VA fixed; whether the ES9822PRO's full scale follows
AVCC; no preamp gain tempco; regulator type and tempco in interfaces; unread datasheets (AK5394A, CS53L30, ADAU1977/1979/
1361, ES9826, ES9842PRO, ES9820); Amptek and digiBASE numbers from snippets only; no specs for Kromek, RadiaCode, Atom
Spectra; metadata only for Dudley, Casanovas, le Roux, the pulser papers, Šaliga et al. (Comput. Stand. Interfaces 25,
45, 2003, doi:10.1016/S0920-5489(02)00077-6) and Georgakopoulos (CPEM 2004, doi:10.1109/CPEM.2004.305466); Iuzzolino, CPEM
2012 (10.1109/CPEM.2012.6251040) not verified (Crossref 429).

## 7. Sources (local copies in sources/gain_stability/)

Cirrus Logic (statics.cirrus.com/pubs/proDatasheet/…, cirrus.com/docs/ds/cs5308p-datasheet.pdf): CS5381_F3.pdf,
CS5361_F2.pdf, CS4272_F2.pdf, CS5368_F5.pdf, cs5308p-datasheet.pdf, CS3318_F1.pdf. AKM
(akm.com/content/dam/documents/products/audio/…): ak5578en-en-datasheet.pdf, ak5572en-en-datasheet.pdf,
ak5552vn-en-datasheet.pdf, ak4621ef-en-datasheet.pdf. ESS: ES9821_Datasheet_v0.5.3.pdf (esstech.com),
ES9822PRO_ofweek_mirror.pdf (third-party mirror). TI (ti.com/lit/ds/symlink/…): pcm4222, pcm4220, pcm4204, pcm1808, pcm1840,
pcm1865, pga2500, pga2505. THAT (thatcorp.com/datashts/…): THAT_626x_Datasheet.pdf; THAT_5263_Datasheet.pdf (not read).
Commercial MCAs and analyser: Mirion_SPC-257_Osprey_B.pdf (assets-mirion.mirion.com), Mirion_OPS1722_NaI_Osprey_appnote.pdf,
Ortec_DSPEC-50-502_htds_mirror.pdf (htds.fr), CAEN_DT5780_datasheet.pdf (caen.it), Bridgeport_bpi_technology.pdf,
QA403_Product_Sheet_REVH_Feb2022.pdf, Amptek_DP5_Programmers_Guide_B1.pdf (no stability specs). Papers:
Ruskov_inspire_8480ca.pdf (inspirehep.net, JINR 2015), NIST_Tavcar_soundcard_JNT_p218.pdf, Wen2024_PMC11054546.xml,
arxiv_physics0506068.pdf (Groeger et al. 2005, clock locking). Web pages (not downloaded): gammaspectacular.com phpBB
threads p=6000, 6350, 4732; manualsdir.com GBS MCA166 note pages 1–6; theremino.com/en/blog/gamma-spectrometry;
hackaday.io project 194457 log 229589; mail-archive.com time-nuts msg29797; export.arxiv.org entry 2603.03461;
gammaspectacular.com/blue/gs-max-8000. Helper scripts (scripts_archive/research_helpers/gain_stability/): locate_terms.py,
render_pages.py, crossref_query.py (generic User-Agent, no mailto).

## 8. The ERK 2014 paper, read from the Internet Archive

The paper of item 3.1 was found in the Internet Archive after this record was written (user's question, 2026-12-07): the
original https://erk.fe.uni-lj.si/2014/begus(casovna)p.pdf returns 404, but the capture of 9 May 2021
(http://web.archive.org/web/20210509190121/https://erk.fe.uni-lj.si/2014/begus(casovna)p.pdf, 724,681 bytes, PDF created
2014-09-04) is complete. Copy: sources/gain_stability/Begus_Policardi_Drnovsek_ERK2014_269-272.pdf. All four pages were
rendered at 160 dpi and read (the text is Slovenian; English title and abstract on p. 269).

S. Beguš, F. Policardi, J. Drnovšek (University of Ljubljana), "Časovna stabilnost občutljivosti zvočne kartice v
akustičnih merilnih sistemih" / "Time stability of sound card sensitivity in acoustic measurement systems", ERK'2014,
Portorož, A:269–272.

- Devices (p. 269): E-MU 0404, inputs on combo XLR/6.3 mm with adjustable gain 0 to +65 dB, ADC AKM AK5385A, DAC AKM
  AK4396, up to 196 kHz; ESI UGM96, unbalanced input, up to 96 kHz/24 bit, ADC Cirrus CS5341.
- Method (pp. 269–270, Fig. 2): the amplitude of the test signal measured with an Agilent 3458A (synchronous sub-sampled
  mode; at 1 kHz relative error at most 0.0002, temperature coefficient below 0.000012/°C), the card's temperature with a
  Pt100 and an Agilent 34401A, room temperature and humidity with an Ebro EBI 20TH; LabView program; the test signal is
  generated by the card itself (a separate signal generator was tried, but its signal was less stable by a factor of 2
  than the EMU 0404's output); 1 kHz, 1 Vrms, fs = 48 kHz, RMS over 2 s. Air-conditioned laboratory; climate chamber cycle
  22 → 32 → 22 °C. The card's reading U is compared with the 3458A's Um of the same signal, so (U − Um)/Um is the input
  sensitivity's deviation.
- Table 1 (p. 271), sensitivity at 22 °C, measured vs data sheet (dB/V): EMU L +11.64 vs +12; EMU R +12.00 vs +12; UGM L
  +6.71 vs +4.5; UGM R +6.67 vs +4.5; EMU at minimum preamplifier gain, UGM96 with no extra gain in its control program.
- EMU 0404 over 24 h (Fig. 5, p. 271), room 22.2–22.6 °C, RH 51–57 %: (U − Um)/Um from about +1×10⁻⁴ to −2×10⁻⁴ (L) and
  −1.2×10⁻⁴ (R) (read off plot); text: maximum relative deviation below 0.0003; the channels differ, possibly from the
  gain potentiometers' resistance; relative change of the output amplitude 0.00004.
- EMU 0404 versus temperature (Fig. 6, p. 271): hysteresis, deviation up to about +0.0035 near 28–33 °C (read off plot);
  estimated relative temperature coefficient of sensitivity +0.0003 /°C.
- EMU gain-setting repeatability (Figs. 7–8, p. 271): gain to maximum for 1 s and back to minimum, maximum relative
  deviation 0.00017 (L) and 0.00009 (R) over 16 repetitions; merely touching the knob without moving it, 0.00006 for L and
  R.
- UGM96 over 12 h (second Fig. 8, p. 272; the paper numbers two figures 8), room 22.1–22.3 °C, RH 55–58 %: maximum
  relative deviation below 0.002, ten times the EMU 0404's; relative change of the output amplitude 0.0001 (text p. 271).
- UGM96 versus temperature (Fig. 9, p. 272): deviation falling to about −0.0035 between 23 and 32.8 °C, with hysteresis
  (read off plot); estimated coefficient −0.0003 /°C.
- Table 2 (p. 272), standard deviation of the measured 1 V with drift correction: EMU L 80/70/12 µV and EMU R 60/50/12 µV
  over 24 h/12 h/0.5 h; UGM L and R 300 µV (12 h) and 130 µV (0.5 h).
- Conclusions (p. 272): EMU 0404 long-term deviation below 0.0003 over 24 h, short-term below 0.00005 over 30 min; output
  below 0.00004 (24 h) and 0.00003 (30 min); bridging the gain potentiometer would improve long-term stability; gain-setting
  repeatability with the potentiometer below 0.0002; coefficients +0.0003 /°C (EMU, hysteresis) and −0.0003 /°C (UGM96).
