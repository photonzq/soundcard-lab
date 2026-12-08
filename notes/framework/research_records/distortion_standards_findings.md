
# Distortion and noise measurement research for the sound-card measurement program

## How the sources were read, and their caveats

I read every PDF listed at the end by rendering its pages to PNG with PyMuPDF and looking at the images. Text extraction was used only to find pages. "Verified" below means I saw the statement on the page I cite. "Unverified" means I could not read the primary text. "Inference" means my own reasoning or arithmetic.

Several primary documents are paywalled and were **not read**:
- AES17 (any edition)
- the IEC 60268-3 body text (only its 2018 preview table of contents was read)
- IEC 61672-1 Annex E (only its 2013 preview table of contents was read)
- SMPTE RP120
- DIN 45403
- DIN 45412 and DIN 45405
- Albrecht 2001, the paper behind the 7-term Blackman-Harris window

For these I report what secondary sources say and label it accordingly.

Four of the copies I read came through non-publisher routes:
- **Metzler, *Audio Measurement Handbook*.** Audio Precision distributes it free but behind a login. I read a mirror copy from a Hungarian electronics forum. It identifies itself as the "Second edition for PDF, January, 2005", AP document 0058.0003 r1.
- **IEEE Std 1241-2010.** I read a copy hosted on an Iowa State lab page. It carries an IEEE Xplore licensing watermark for "BME OMIKK". You may prefer to cite from your own licensed copy. IEEE 1241-2023 now supersedes the 2010 edition, and I did not read 2023.
- **Analog Devices MT-003, Heinzel et al. 2002, and Novak et al. 2015.** All three were fetched from Internet Archive captures, because the live sites refused automated requests or put up a bot check.
- **Farina's preprint.** I read it from the author's own site (angelofarina.it). It is 25 pages, and the equations are on p. 6.

All downloads are under `sources/distortion/`, one folder per source. My small arithmetic-check script is `scripts_archive/research_helpers/distortion/checks.py`, for archiving if you keep it.

---

## 1. THD and THD+N

### 1a. Relative to the fundamental versus relative to the total

Two conventions are in use:
- $\mathrm{THD}_F=\sqrt{\sum_{k\ge2}P_k/P_1}$, where $P_1$ is the fundamental power and $P_k$ the power of the $k$-th harmonic.
- $\mathrm{THD}_R=\sqrt{\sum_{k\ge2}P_k/P_\text{total}}$.

**Sources that use the fundamental as the reference ($\mathrm{THD}_F$):**
- **IEEE Std 1241-2010, §8.8.1, p. 51 and Eq. (50), p. 52 (verified).** The standard says "THD amplitude is always expressed relative to the amplitude of the applied signal."
  - Eq. (50) is $\mathrm{THD}=\sqrt{\tfrac{1}{M^2}\sum_h|X[f_h]|^2}\,/A_\text{rms}$.
  - Eq. (51) defines $A_\text{rms}$ from the averaged DFT magnitude at $f_i$ and at $f_s-f_i$.
  - Here $M$ is the record length, $X[f_h]$ is the DFT value at the $h$-th harmonic, and $A_\text{rms}$ is the rms of the input sine.
- **Analog Devices MT-003 (Kester, Rev. A 10/08), p. 3 (verified).** THD is "the ratio of the rms value of the fundamental signal to the mean value of the root-sum-square of its harmonics". Note that ADI quotes it as a positive dB number (Eq. 4, p. 6: $\mathrm{THD}=20\log(S/D)$).
- **Audio Precision blog (J. Begin, "THD and THD+N – Similar, but not the same", 28 Aug 2019) (verified through a fetched-page summary).** The IEEE method divides by the rms of the fundamental. The APx THD and distortion-product ratios divide by the fundamental.

**Sources that use the total signal as the reference ($\mathrm{THD}_R$):**
- **Rohde & Schwarz Application Note 1GA64 (K. Schiffner, 06.2014), §5.1, p. 15 (verified).** "Distortion is defined by IEC 60268-2 … the amplitudes of the harmonics … are measured selectively, their RMS values added and a ratio is formed to the total signal."
- **The same Audio Precision blog.** The IEC method divides by "the rms level of the total signal (fundamental plus harmonics plus noise)".
- The IEC 60268-2 and IEC 60268-3 texts themselves were not read (unverified at source).

**ARTA user manual v1.9.8, §2.2, pp. 32–33 (verified).** ARTA gives both forms:
- THD as $100\sqrt{\sum H_n^2/H_1^2}$ and alternatively $100\sqrt{\sum H_n^2/(H_1^2+\sum H_n^2)}$.
- THD+N as $100\sqrt{(\text{Harm.}+\text{Noise})/\text{FundamentalPower}}$ and alternatively $/\text{TotalPower}$.
- ARTA says the first (fundamental) form "is becoming more popular in measurements of AD/DA converters, ANSI standard also use it for hearing aids", that the alternative is used "in older instrumentation and for loudspeaker measurements", and that for THD < 10 % the two give almost identical results.
- ARTA's "Normalize with full power" checkbox (p. 29) switches THD to the total-power form.
- **Version difference.** The 2016 US government digitisation report (the FADGI ADC report, p. 18) quotes an older ARTA manual in which THD+N was relative to *TotalPower*. ARTA's default has therefore changed between versions.

**THD+N relative to the total.** This is the dominant THD+N convention:
- AP blog: "rms level of the residual divided by the rms level of the entire signal".
- REW RTA help, "Harmonic distortion": THD+N is "the ratio of the input power minus the fundamental power to the total input power". REW adds that THD+N can therefore come out lower than THD.
- Virtins Multi-Instrument 3.9.17 manual, §3.3.2.8.3.1, p. 273: total power less fundamental power, over total power.
- The AES17-based FADGI guideline (FADGI report p. 18): "The RMS amplitude is reported as a ratio to the RMS amplitude of the unfiltered signal" (secondary; AES17 itself unverified).

**THD+N relative to the fundamental:**
- Daqarta's THD meter (dw_0d0t, "How It Works"): THD+N is the energy at all frequencies except DC and the fundamental, divided by the fundamental energy.
- ARTA's primary definition.
- MT-003, p. 3.

**Conversion between the two forms (derivation; inference).** Let $P_H$ be the total harmonic power. Then $\mathrm{THD}_R=\mathrm{THD}_F/\sqrt{1+\mathrm{THD}_F^2}$:
- 10 % $\mathrm{THD}_F$ gives 9.950 % $\mathrm{THD}_R$.
- 1 % gives 0.99995 %.

THD+N converts the same way, with $P_H+P_N$ in place of $P_H$, where $P_N$ is the noise power.

### 1b. Which harmonics are included

- **IEEE 1241-2010, §8.8.1, p. 52 (verified).** "Unless otherwise specified … the lowest nine harmonics, second through tenth inclusive". Eq. (53) gives the aliased bin of each harmonic as $n_h=\mathrm{mod}(h\,n_i,M)$ for $h=\pm[2,3,\dots,N_H]$, with default $N_H=10$. Aliased harmonics are therefore counted.
- **MT-003, pp. 3 and 6 (verified).** "Generally, only the first 5 harmonics are significant." SNR excludes the first 5 harmonics.
- **Metzler, pp. 29 and 34 (printed page numbers) (verified).** THD specifications usually state the highest order, for example "THD through 5th harmonic". The upper bandwidth limit also caps the order:
  - A 22 kHz band limit removes harmonics above the 22nd of 1 kHz.
  - Only the 2nd harmonic of 10 kHz passes the 22 kHz filter.
  - No harmonic technique is useful above half the band limit, or more conservatively above one-third of it.
- **R&S 1GA64, p. 16 (verified).** The UPV and UPP measure up to the 9th harmonic.
- **What the programs include** (details in §6):
  - REW: up to the 50th harmonic or as many as displayed, with a separate HHD figure for the 10th to 50th.
  - STEPS: 2nd to 12th.
  - Visual Analyser: 2nd to 10th within the analysis band.
  - Daqarta: default Max Harmonic 25, and only below Nyquist.
  - Virtins: all harmonics inside the band, with an optional maximum order.
  - TI SLAA114 (p. 7) uses "THD for 2nd to 7th harmonics" as an example.

### 1c. THD+N analysis: notch or sine-fit residual, bandwidth, test frequency and levels

**Notch analyzer.** Metzler pp. 30–31 and Figs. 20–21 (verified):
- The signal chain is notch (band-reject) filter, band-limiting filter, true-rms detector.
- A notch can attenuate the fundamental by 100–120 dB with "only a few tenths of a dB insertion loss at second harmonic and above".
- Common high-frequency cutoffs for THD+N are 22 kHz, 30 kHz and 80 kHz.
- "Weighting filters are rarely used for THD+N measurements."
- Instrument requirements are on p. 35: generator distortion at least 10 dB below the reading, and a true-rms detector.

**Sine-fit residual.** IEEE 1241-2010:
- §9.2.1, Eqs. (65)–(66), p. 65: fit a sine at the fundamental, then $\mathrm{NAD}=\sqrt{\tfrac1M\sum(x[n]-x'[n])^2}$ and $\mathrm{SINAD}=A_\text{rms}/\mathrm{NAD}$. Here $x[n]$ is the data and $x'[n]$ the best-fit sine.
- §5.3, p. 29: the recommended method is the four-parameter fit with at least five cycles in the record. With exact coherent sampling, a DFT gives the same result as a three-parameter fit.
- Visual Analyser's Distortion tool uses this residual approach: "THD+N measures the AC residual across the full acquired band after removing the fitted fundamental" (sillanumsoft.org/en/distortion.html).

**AES17 analyzer filters.**
- **Standard low-pass filter, clause number (verified at secondary source).** TI SLAA114 (Neesgaard, January 2001, p. 5) names "AES17 §4.2.1.1" as the low-pass filter type Audio Precision implements as its "AES17 filter".
- **Standard low-pass filter, values (unverified).** A search-engine excerpt of a third-party copy of AES17-1998 (reaffirmed 2009), §4.2.1.1, gives a passband deviation of 0.1 dB from 10 Hz to 20 kHz and stopband attenuation of more than 60 dB above 24 kHz. I did not read the AES text. AES17-2015 and AES17-2020 may differ.
- **Purpose.** Audio Precision's own article describes AES17 pre-analyzer filters as "low-pass filters with a steep brick-wall cut-off just above the measurement range", for removing out-of-band converter noise.
- **Standard notch (secondary).** The FADGI 2015 specification (FADGI report p. 81) gives the standard notch a Q of at least 1.2 and at most 3, with Q = centre frequency over −3 dB bandwidth. It gives THD+N analyzers a notch Q of 1 to 5. REW implements an "AES17-2015 standard notch" as the power within a one-octave span around the fundamental ("Distortion settings", "Harmonic distortion").
- **Measurement bandwidth (conflict).** R&S 1GA64 p. 17 says AES17 limits the THD+N bandwidth to half the sampling frequency. The FADGI guideline (p. 18) says "bandwidth limited from 20 Hz to 20 kHz". This is unresolved without the AES17 text.
- **Other common bandwidths.** Metzler p. 15 gives 20 Hz–20 kHz, or "the nearly-equivalent 22 Hz–22 kHz specified in CCIR 468". R&S 1GA64 p. 22 says DIN 45412 uses a 22.4 Hz–22.4 kHz band-pass for unweighted noise. RMAA's default "Analyze noise and distortion only in 20 Hz – 20 kHz range" is described as a "frequency range filter similar to the standard AES17" (RMAA 6.0 User's Guide, p. 7).

**Test frequency of 997 Hz.**
- R&S 1GA64 p. 21, REW and the FADGI guideline all use 997 Hz for AES17 tests (secondary; the AES17 text was not read).
- **The rationale is unverified.** No source I could read states it.
- **Inference with arithmetic.** $\gcd(997,f_s)=1$ for $f_s$ = 44.1, 48, 88.2, 96 and 192 kHz, so a sampled 997 Hz tone repeats only after $f_s$ samples (997 cycles) and visits $f_s$ distinct phases. A 1000 Hz tone repeats every 48 samples at 48 kHz and every 441 samples at 44.1 kHz, which makes the quantisation error periodic and harmonically related to the tone.
- **Corresponding standard.** IEEE 1241-2010 §5.4.1, p. 29 states the same principle: choose $f_i=(J/M)f_s$ with $J$ relatively prime to $M$ "for which the sampled values will all be different".
- **Planning consequence (inference).** Because 997 is prime, a record of $M=f_s$ samples, or any multiple, is exactly coherent for 997 Hz. This needs a non-power-of-two FFT, which pocketfft handles.

**Levels.**
- R&S 1GA64 p. 17 (verified): "In accordance with AES 17, THD+N are to be performed at a level of −1 dBFS and −20 dBFS."
- The FADGI guideline (p. 18): −1 dBFS at 41 Hz, 997 Hz and 6597 Hz; −10 dBFS, −20 dBFS and −60 dBFS at 997 Hz.
- RMAA measures THD+N at −3 dBFS (X-Fi methodology report, p. 8).
- MT-003 p. 2: harmonic distortion is "generally specified with an input signal near full-scale (generally 0.5 to 1 dB below full-scale to prevent clipping)".

### 1d. SINAD, SNR, SFDR and ENOB

**MT-003 (verified).**
- **SFDR (p. 3, Fig. 4).** The ratio of the rms signal to the rms value of the worst spur, harmonic or not, in dBc or dBFS.
- **SINAD (p. 5).** The ratio of the rms signal to the "mean value of the root-sum-square of all other spectral components, including harmonics, but excluding dc".
- **ENOB, Eq. 1 (p. 5).** $\mathrm{ENOB}=(\mathrm{SINAD}-1.76\,\mathrm{dB})/6.02$.
- **ENOB at reduced amplitude, Eq. 2 (p. 6).** $\mathrm{ENOB}=[\mathrm{SINAD}_\text{meas}-1.76+20\log(\text{FS}/\text{A}_\text{in})]/6.02$.
- **SNR (p. 6).** Computed like SINAD but excluding harmonics; "only necessary to exclude the first 5 harmonics".
- **Relations, Eqs. 12–14 (p. 7).** $\mathrm{SINAD}=-10\log[10^{-\mathrm{SNR}/10}+10^{-\mathrm{THD}/10}]$, valid only for the same input frequency and amplitude.
- **THD+N and SINAD (p. 3).** THD+N equals SINAD when the bandwidth is dc to $f_s/2$, "in audio applications the measurement bandwidth may not necessarily be the Nyquist bandwidth".
- **Process gain (p. 1, Fig. 2).** The FFT noise floor sits $10\log(M/2)$ below the SNR. The example is 74 dB + 36 dB = 110 dB for $M=8192$.

**IEEE 1241-2010 (verified).**
- **SINAD (§9.2, p. 65).** SINAD = $A_\text{rms}/\mathrm{NAD}$.
- **SINAD from a coherent DFT (§9.2.2, Eq. 67, p. 66).** $\mathrm{NAD}=\sqrt{\sum_{m\in S_0}X_\text{avm}[f_m]^2}\,/\sqrt{M(M-3)}$. Here $S_0$ is all bins from 1 to $M-1$ except the two fundamental bins, $X_\text{avm}$ is the averaged DFT magnitude, and DC is excluded.
- **SNR (§9.3, Eqs. 68–69, p. 66).** $\mathrm{SNR}=A_\text{rms}/\eta$ with $\eta=\sqrt{\mathrm{NAD}^2-A_\text{rms}^2\mathrm{THD}^2}$.
- **ENOB (§9.4, Eq. 70, p. 67).** $\mathrm{ENOB}=\log_2\!\big(\tfrac{\mathrm{FSR}/G}{\mathrm{NAD}\sqrt{12}}\big)$, where FSR is the full-scale range and $G$ the measured gain.
- **ENOB from SINAD (Eq. 71, p. 67).** $\mathrm{ENOB}=\log_2(\mathrm{SINAD})-\tfrac12\log_2 1.5-\log_2\tfrac{2GA}{\mathrm{FSR}}$.
- **Reduction to MT-003 (my derivation).** At full scale ($G=1$, $A=\mathrm{FSR}/2$), Eq. 71 becomes $\mathrm{ENOB}=\mathrm{SINAD_{dB}}/6.0206-0.2925=(\mathrm{SINAD_{dB}}-1.761)/6.0206$, which is MT-003 Eq. 1. The $\log_2(2GA/\mathrm{FSR})$ term is MT-003's amplitude correction.
- **Check.** $6.02\times16+1.76=98.08$ dB maps back to 16.00 bits.

**Virtins Multi-Instrument (verified).** It uses the same ENOB formula (§3.3.2.8.3.1, p. 273). It defines SFDR as the highest peak over the second-highest peak (p. 289).

**How SINAD relates to THD+N.**
- Metzler p. 116 (verified): SINAD = (Signal+Noise+Distortion)/(Noise+Distortion) "is merely the reciprocal of THD+N". The example is 3.3 % THD+N (−30 dB) giving 30 dB SINAD.
- REW and the AP blog state the same reciprocal relation.
- **Derivation (inference).** Under this definition SINAD $=1/\mathrm{THD{+}N}_R$. Under the IEEE and ADI definition, SINAD $=1/\mathrm{THD{+}N}_F$ over equal bandwidth. In power ratios the two are related by $\mathrm{SINAD}_R^2=1+\mathrm{SINAD}_F^2$. At 30 dB they differ by only 0.004 dB.

---

## 2. Dynamic range and noise

### 2a. AES17 dynamic range

**Secondary statements of the method (verified at those sources).**
- **The FADGI guideline, 2012 wording (FADGI report p. 19), "Based on AES-17":**
  - the ratio of full-scale amplitude to the weighted rms noise and distortion, in the presence of signal;
  - a 997 Hz tone producing −60 dBFS;
  - the tone removed by a standard notch filter;
  - A-weighting, filter limited to 20 kHz;
  - results reported unweighted and A-weighted, in dBFS.
- **The FADGI 2015 wording (p. 74)** adds "A-weighted with a 20 kHz low-pass filter applied". Its limits are −110 dBFS unweighted and −112 dBFS A-weighted.
- **Metzler pp. 137–138.**
  - Dynamic range is a THD+N measurement (in dB) on a signal 60 dB below full scale, with 60 dB then added. The example is −32 dB giving 92 dB.
  - "The signal at −60 dB assures that the digital converter continues to operate, generating quantization noise and distortion."
  - Good 16-bit devices reach at least 90 dB, and very good ones approach 98 dB.
- **TI SLAA114 p. 10.** Same method, 20 Hz–20 kHz bandwidth, example 53 + 60 = 113 dB. TI also gives an FFT version: the ratio of bin power in a narrow window around the −60 dB tone to all other bin power from 20 Hz to 20 kHz, plus 60 dB.
- **REW RTA help, "Harmonic distortion".** N+D is A-weighted, "for a meaningful N+D result per AES17-2015 the system should be driven with a 997 Hz sine wave at 60 dB below the maximum input level".
- The AES17 text itself is unverified.

### 2b. Idle-channel noise

- **R&S 1GA64 §6.1, p. 22 (verified).** S/N is the ratio of the nominal output to the broadband or weighted output with the source EMF set to zero: $20\lg(V_{2\text{ref}}/V_2')$ dB.
- **Metzler p. 18.** Set the 0 dB reference, remove the signal, and terminate the input.
- **Metzler p. 137 (inference from it).** For digital devices dynamic range is preferred because a converter with no signal may go idle or mute.
- **RMAA.** Reports "Noise level" both unweighted and A-weighted.
- **AES17's own idle-channel definition is unverified.** Prism Sound's dScope AES17 suite lists "idle channel noise" as a test but gives no parameters.

### 2c. Weightings

**A-weighting (IEC 61672-1).**
- The 2013 preview table of contents confirms that Table 3 (p. 22) gives "Frequency weightings and acceptance limits". It also confirms that Annex E (normative, p. 49) is "Analytical expressions for frequency-weightings C, A, and Z" (verified).
- **The constants are unverified at the standard.** I used the commonly published pole frequencies 20.598997 Hz, 107.65265 Hz, 737.86223 Hz and 12194.217 Hz in $R_A(f)=\frac{f_4^2f^4}{(f^2+f_1^2)\sqrt{(f^2+f_2^2)(f^2+f_3^2)}(f^2+f_4^2)}$.
- With those constants, my calculation (inference) gives:
  - an un-normalised value of −1.9997 dB at 1 kHz, which is the normalisation offset;
  - A(31.5 Hz) = −39.52 dB, A(100 Hz) = −19.14 dB, A(10 kHz) = −2.49 dB and A(20 kHz) = −9.35 dB;
  - an equivalent noise bandwidth over 20 Hz–20 kHz of about 12.47 kHz, so white noise reads about 2.05 dB lower A-weighted than flat 20 Hz–20 kHz.
- Metzler Fig. 5 (p. 17) shows measured A, C, CCIR-468 and C-message curves and notes that "ANSI and C weighting filters are undefined above 20 kHz".

**ITU-R BS.468-4 (1986, editorial amendment 2002) (verified, free from ITU).**
- §1 and Figs. 1a and 1b give the passive network (600 Ω). Table 1 gives the response and tolerance at each frequency.

  | Frequency | Response | Tolerance |
  |---|---|---|
  | 31.5 Hz | −29.9 dB | ±2.0 dB |
  | 100 Hz | −19.8 dB | ±1.0 dB |
  | 1 kHz | 0 dB | ±0.5 dB |
  | 2 kHz | +5.6 dB | ±0.5 dB |
  | 6.3 kHz | +12.2 dB | 0 |
  | 10 kHz | +8.1 dB | ±0.8 dB |
  | 12.5 kHz | 0 dB | ±1.2 dB |
  | 20 kHz | −22.2 dB | ±2.0 dB |
  | 31.5 kHz | −42.7 dB | +2.8 dB / −∞ |

- NOTE 1 (p. 3): an rms meter with this filter gives figures "not directly comparable". The recommendation requires a quasi-peak detector.
- §2.1, Table 2 (p. 4): single 5 kHz tone bursts with limits per duration. For example, a 5 ms burst must read 40 % of the steady reading (−8.0 dB), with limits 34–46 %.
- §2.2, Table 3: repetitive 5 ms bursts at 2, 10 and 100 per second.
- §2.3: overload capacity more than 20 dB. §2.4: reversibility error at most 0.5 dB. §2.6: calibration so that 1 kHz at 0.775 V rms reads 0 dB.
- **CCIR-ARM (also called "CCIR 2k").** R&S 1GA64 p. 23 (verified) says AES17 specifies a filter with the BS.468-4 shape but 0 dB at 2 kHz, read with an rms detector. The BS.468 quasi-peak reading needs about 3 s to settle.
- **Inference from Table 1.** Shifting the curve to 0 dB at 2 kHz lowers it by 5.6 dB at every frequency.
- **Conflict.** FADGI's AES17-based guideline uses A-weighting where R&S says AES17 uses CCIR-ARM (or CCIR-RMS) with rms detection. Both cannot be checked against AES17 here.

### 2d. Measurement noise bandwidth

- **Metzler p. 15.** A noise figure is meaningless without its bandwidth, and white noise rises 3.01 dB per doubling of bandwidth.
- **FFT form (Heinzel et al. 2002).**
  - Eq. (21), p. 14: $\mathrm{NENBW}=N S_2/S_1^2$ bins, with $S_1=\sum w_j$ and $S_2=\sum w_j^2$.
  - Eq. (22): $\mathrm{ENBW}=\mathrm{NENBW}\cdot f_s/N$.
  - Eq. (23), p. 15: $\mathrm{PS_{rms}}=2|y_m|^2/S_1^2$.
  - Eq. (24), p. 16: $\mathrm{PSD}=\mathrm{PS_{rms}}/\mathrm{ENBW}=2|y_m|^2/(f_s S_2)$.
  - Heinzel's rule: always record the ENBW, because the noise level in a power spectrum falls as $N$ grows while the PSD does not.
- **Inference.** The total noise power in a band is $\sum_m \mathrm{PS}_\text{rms}(m)/\mathrm{NENBW}$, which is the "corrected according to the window's equivalent noise bandwidth" step in REW. Relative to rectangular, a window raises the per-bin noise by $10\log_{10}\mathrm{NENBW}$: 1.76 dB for Hann and 3.02 dB for the 4-term Blackman-Harris.
- **TI SLAA114 p. 7.** Worked example: 16384-point FFT at 44.1 kHz, bins 7 to 7430 for 20 Hz–20 kHz, $V_\text{rms}=K\sqrt{\sum V^2_\text{bin}}$. Table 1 gives K = 0.8165 for Hanning ($=1/\sqrt{1.5}$) and 0.7610 for Blackman-Harris. The latter implies NENBW 1.727, so it is not the 4-term BH92 (inference).

---

## 3. Intermodulation

### 3a. SMPTE RP120 and DIN 45403

**Metzler pp. 36–38 (verified).**
- Both standards use a low-frequency high-amplitude tone plus a high-frequency tone at ¼ amplitude (−12.04 dB).
- SMPTE RP120-1983 uses 60 Hz + 7 kHz. DIN 45403 permits several pairs; 250 Hz + 8 kHz is common, and 70 Hz + 7 kHz is also used.
- The 2nd-order sidebands sit at $F_2\pm F_1$ and the 3rd-order at $F_2\pm2F_1$.
- IMD is "the percentage of amplitude modulation which these sidebands represent of the high frequency carrier".
- The analyzer chain (Fig. 26) is high-pass ≈2 kHz, AM demodulator, low-pass ≈700 Hz, then a true-rms detector. Orders 2 and 3 are captured if the LF tone is below about 250 Hz.
- Residuals of −90 dB (0.003 %) are achievable.

**ARTA manual §2.8.1, p. 49 (verified).** ARTA follows DIN's "total intermodulation factor": $\mathrm{IMD_{DIN}}=100\sqrt{\sum_{n>0}\big(I(f_2+nf_1)+I(f_2-nf_1)\big)^2/I^2(f_2)}$. The upper and lower sideband amplitudes are summed within each order, then rms-summed across orders, relative to the upper tone. ARTA's text misprints the standards as "DIN 45043" and "IEC-60286".

**R&S 1GA64 §5.3, p. 18 (verified), "in accordance with IEC 60268-3".**
- The 4:1 tones are placed with $f_1$ 0.5–1.5 octaves above the lower band limit and $f_2$ 0.5–1.5 octaves below the upper limit.
- "The squares of the four intermodulation products" at $f_2\pm f_1$ and $f_2\pm2f_1$ are added and referred to the level of $f_2$.
- The UPV setup uses 60 Hz + 7 kHz at 1 V total.
- "All setups for digital interfaces use 41 Hz and 7993 Hz with full-scale amplitude … in compliance with AES 17." FADGI (p. 21) also quotes AES17 IMD at 41 Hz + 7993 Hz, 4:1.

**Conflict.** ARTA p. 49 gives the IEC 60268-5 loudspeaker modulation-distortion factors as arithmetic amplitude sums per order: $MD_2=100\,[I(f_2+f_1)+I(f_2-f_1)]/I(f_2)$ and $MD_3=100\,[I(f_2+2f_1)+I(f_2-2f_1)]/I(f_2)$. R&S says squares are summed. The IEC text is unverified, so I cannot tell which is right.

**Inference for parity testing.** For AM-like, equal-amplitude sidebands, the amplitude-sum form reads √2 (3 dB) higher than an rss of individual sidebands. REW and Virtins use the rss form; ARTA and the analog demodulator use the sum.

### 3b. CCIF (ITU-R) twin tone and difference-frequency distortion (DFD)

**Metzler pp. 38–40 (verified).**
- Two equal-amplitude tones: 13 + 14 kHz for 15 kHz band-limited systems, 19 + 20 kHz for full audio bandwidth.
- Simplified analyzers measure only $F_2-F_1$: low-pass at 1–2 kHz plus a band-pass at the difference (Fig. 27).
- This measures only the 2nd-order product, so it is not useful for symmetric nonlinearities such as tape.
- A one-third-octave band-pass gives a noise bandwidth of 200 Hz or less, and residuals below −100 dB are possible.

**IEC 60268-3 DFD.** Clause 15.12.8, "Difference-frequency distortion of the nth order (where n = 2 or n = 3)", is on p. 40. Clause 15.12.10, "Total difference frequency distortion", is on p. 43. Both are verified from the 2018 table of contents only. The formulas come from secondary sources:
- **ARTA p. 49.** $DFD_2=100\,I(f_2-f_1)/[I(f_1)+I(f_2)]$ and $DFD_3=100\,[I(2f_2-f_1)+I(2f_1-f_2)]/[I(f_1)+I(f_2)]$.
- **R&S p. 19 (§5.4).**
  - IEC 60268-3 uses a fixed spacing ("mainly 80 Hz") and the arithmetic mean frequency.
  - Results are referred to twice the output voltage of $f_2$.
  - For $d_3$, the absolute values of $2f_1-f_2$ and $2f_2-f_1$ are added.
  - IEC 60118 (hearing aids) refers to $U(f_2)$ and uses only $2f_1-f_2$, so its $d_2$ differs by 6 dB.
  - The UPV analog setup uses a 7 kHz centre with a 1 kHz difference.
- For 19 + 20 kHz, $d_2$ falls at 1 kHz and $d_3$ at 18 and 21 kHz (arithmetic).

**AES17 twin tone (secondary).**
- The FADGI guideline (p. 22): 20 kHz + 18 kHz at 1:1, peak −1.0 dBFS, the "rms sum of second- and third-order difference frequency components" reported in dBFS.
- R&S p. 19: the upper frequency is set by the sample rate, the second tone 2 kHz below, the peak equal to a full-scale sine's, and the result referred to the total output.
- REW: "AES17 DFD" uses 2 kHz, 16 kHz and 22 kHz, each measured "across a 500 Hz bandwidth centred on the component … per the AES17-2015 specification", with the percentage referred to $f_1$ (18 kHz).

### 3c. Dynamic intermodulation (DIM, also called TIM)

**IEC 60268-3:2018 §15.12.9, p. 41.** The clause title is verified from the table of contents. Table 2 is "Distortion components due to dynamic intermodulation distortion falling in the frequency range up to 20 kHz", and Fig. 8 shows the spectrum.

**Parameters from secondary sources (R&S 1GA64 §5.5, pp. 20–21; Virtins §3.3.2.8.3.11, pp. 296–297; both verified).**
- A 3.15 kHz square wave, band-limited by a single-pole low-pass at 30 kHz (DIM30) or 100 kHz (DIM100).
- Plus a 15 kHz sine 12 dB below the square, that is ¼ of its amplitude.
- Nine products are measured selectively; my arithmetic check reproduces the frequencies:

  | Product | Frequency |
  |---|---|
  | $5f_q-f_s$ | 0.75 kHz |
  | $f_s-4f_q$ | 2.40 kHz |
  | $6f_q-f_s$ | 3.90 kHz |
  | $f_s-3f_q$ | 5.55 kHz |
  | $7f_q-f_s$ | 7.05 kHz |
  | $f_s-2f_q$ | 8.70 kHz |
  | $8f_q-f_s$ | 10.20 kHz |
  | $f_s-f_q$ | 11.85 kHz |
  | $9f_q-f_s$ | 13.35 kHz |

- $\mathrm{DIM}=\sqrt{\sum_{i=1}^{9}U_i^2}\,/U(15\,\text{kHz})$, in % or dB.
- The U-numbering differs between R&S and Virtins, but the frequencies agree.
- Broadcast variant: 2.96 kHz square with 14 kHz sine (R&S p. 21; Metzler p. 42).

**Metzler pp. 41–42.** The method comes from Schrock and Otala, with Skritek's simplification. The analyzer band-pass is 400 Hz–2.9 kHz (Fig. 30).

**ARTA §2.9, pp. 50–51.** The "Square + sine" multitone uses 3.18 kHz + 15 kHz, 4:1. DIM is $100[\sum_{n=1}^{9}V_{nt}^2]^{1/2}/V_2$ with $V_{nt}$ at $f_2-nf_1$. ARTA recommends 96 kHz or 192 kHz sampling for amplifiers.

### 3d. Multitone total distortion plus noise (TD+N)

- **Metzler pp. 74–75, "FASTTEST" (verified).**
  - About 15 log-spaced tones, synchronous with a generator buffer equal to, or ½ or ⅓ of, the record, so no window is needed.
  - Summing the bins between the fundamentals gives total distortion (harmonic plus IM) plus noise.
  - With a generator buffer half the record, alternate empty bins give "noise in the presence of test signal".
- **REW ("Multitone Total Distortion").** TD+N is the square root of noise-plus-distortion power over tone power. It needs a shared clock and a rectangular window. SNR is shown only when the FFT is at least twice the signal length.
- **ARTA p. 51.** TD+N is the percentage square root of the power of all noise-plus-distortion bins over the multitone bins. Windowing "should be turned off".
- **Virtins p. 289.** TD+N is $\sqrt{(P_\text{total}-P_\text{fund})/P_\text{fund}}$, default band 20 Hz–20 kHz, usually fewer than 32 tones.
- **Standards.** ARTA p. 52 says IEC 60268-21 and CTA-2034A define multitone construction and output filters (unverified at those standards).

---

## 4. Distortion versus frequency

### 4a. Farina, AES 108th Convention (Paris, 19–22 Feb 2000), preprint 5093 (verified)

- **The sweep (p. 6).** $x(t)=\sin\!\big[\tfrac{\omega_1T}{\ln(\omega_2/\omega_1)}\big(e^{\frac tT\ln(\omega_2/\omega_1)}-1\big)\big]$.
- **The harmonic delay (p. 6).** $\Delta t=T\,\ln N/\ln(\omega_2/\omega_1)$, that is $\Delta t_N=L\ln N$ with $L=T/\ln(\omega_2/\omega_1)$. Farina notes that this delay is constant over the sweep and that higher orders are spaced less widely.
- **Deconvolution (pp. 4–5).** Linear deconvolution with an inverse filter (the time-reversed sweep with amplitude modulation) pushes the distortion products before the linear impulse response.
- **What the separated responses are (p. 5).** Each separated response corresponds to "the rows of the Volterra kernel", the $h_N$ convolved with $x^N$.
- **Validation (p. 11).** Headphone test: 1 kHz tone versus a 100 Hz–5 kHz log sweep. The levels at 1, 2, 3 and 4 kHz were −62.2 / −98.91 / −88.39 / −107.27 dB from the tone and −61.96 / −99.70 / −88.75 / −107.03 dB from the sweep.
- **Example (inference).** For 20 Hz–20 kHz in 10 s, $L=1.4476$ s and $\Delta t_{2..5}$ = 1.003, 1.590, 2.007 and 2.330 s.

### 4b. Novak, Simon and Lotton, J. Audio Eng. Soc. 63(10):786–798, 2015 (author-archived version, HAL hal-02504321) (verified)

- **The model, Eq. (10).** $y(t)=\sum_n \sin[n\varphi(t)]*h_n(t)$. The higher-harmonic frequency responses are $H_n(f)=\mathcal F[h_n(t)]$ (Eqs. 8 and 46).
- **Synchronisation condition, Eq. (18).** $\sin[n\varphi(t)]=\sin[\varphi(t+\Delta t_n)]$.
- **Synchronized sweep, Eqs. (33) and (47).** $x(t)=\sin[2\pi f_1L\exp(t/L)]$ with $L=T/\ln(f_2/f_1)$ (Eq. 48). For zero initial and final phase, $L=\tfrac1{f_1}\mathrm{round}\big[\tfrac{f_1\tilde T}{\ln(f_2/f_1)}\big]$ (Eqs. 3 and 49), where $\tilde T$ is the approximate duration and $f_2$ should be an integer multiple of $f_1$.
- **Delays, Eqs. (34) and (52).** $\Delta t_n=L\ln n$. Also $f_i(\Delta t_n)=nf_1$ (Eq. 36) and $x(\Delta t_n)=0$ (Eq. 37).
- **Why the "−1" matters (Fig. 1).** Farina's sweep, Eq. (1), contains the "−1" term, so it is not synchronized. Amplitudes are still right, but the phases of $H_n$ for $n>1$ are wrong (Fig. 7, Sec. 7).
- **Analytic inverse filter.**
  - Eq. (51): $\tilde X(f)=2\sqrt{f/L}\,\exp\{-j2\pi fL[1-\ln(f/f_1)]+j\pi/4\}$, applied in the frequency domain via Eq. (50).
  - Eq. (45): group delay $\tau_g=L\ln(f/f_1)$.
  - Fig. 6: deconvolving with the measured signal (Eqs. 4 and 7) limits $H_n$ to $[nf_1,f_2]$, while the analytic filter gives $[nf_1,nf_2]$.
- **Implementation notes (Appendix A.2).**
  - Fade-in and fade-out of 4800 samples each.
  - Remove DC before deconvolution (Eq. A.17), otherwise DC leaks in as a scaled inverse filter.
  - Separate at the rounded integer delay, then apply the fractional delay as a phase shift (Eq. A.18).
  - Optionally taper the impulse responses with Hamming, Bartlett or Kaiser windows.
- **Example (Sec. 7).** 50 kHz sampling, $f_1=5$ Hz, $f_2=500$ Hz, $\tilde T=10$ s, 5 V rms, woofer current.
- **Harmonic level from the HHFRs (inference).** Eq. (10) places $H_n$ on the output (harmonic) frequency axis (Fig. 6), and Fig. 7 plots each harmonic against the fundamental frequency. So the $n$-th harmonic level relative to the fundamental, for excitation at $f$, should be $|H_n(nf)|/|H_1(f)|$, valid at the sweep amplitude only. REW does the same by default and offers "Plot harmonics at the harmonic frequency" as an option.

### 4c. Stepped-sine THD versus frequency

**STEPS user manual v1.9.8 (December 2024) (verified).**
- **Method (§1.3, pp. 5–7).** A heterodyne (Fourier-coefficient) estimate of each harmonic, with a Kaiser window against leakage.
- **Reported quantities (pp. 5–6).** $D_n(\%)=100A_n/A_1$ and $\mathrm{THD}=100\sqrt{(A_2^2+\dots+A_{12}^2)}/A_1$, that is harmonics 2 to 12 relative to the fundamental.
- **Settings (p. 7).**
  - Steps of 1/6, 1/12, 1/24 or 1/48 octave.
  - Integration time typically 100 ms to 1 s.
  - Transient and pause times greater than one-fifth of the reverberation time, which keeps the magnitude error below 1 dB.
- **Distortion versus amplitude (§3.1, pp. 38–39).** THD, DIN IMD (250 Hz / 8 kHz), SMPTE IMD (60 Hz / 7 kHz), CCIF 13 / 14 kHz and CCIF 19 / 20 kHz.

**REW RTA help, "Stepped sine distortion".**
- Steps of 1–96 points per octave in frequency, or level steps down to 0.1 dB.
- Test frequencies are snapped to FFT bin centres "to avoid scalloping loss".
- Per-test settling time and silence interval.
- The minimum start frequency depends on FFT length: about 60 Hz for an 8192-point FFT at 44.1 kHz, and about 15 Hz for 32768 points.
- N and THD+N or TD+N are captured at each step.
- It is "much, much slower than a log sweep" but measures low distortion more accurately, especially at high frequencies and higher harmonics. REW's comparison is a −12 dB loopback: stepped sine with a 64k FFT at 24 points per octave versus 8 × 1M log sweeps.

---

## 5. FFT estimator details that set the measurement floor

### 5a. Coherent sampling

- **IEEE 1241-2010 §5.4.1, Eq. (18), p. 29 (verified).**
  - $f_i=(J/M)f_s$ with $J$ relatively prime to $M$ (the definition is on p. 16).
  - If $M$ is a power of two, any odd $J$ works.
  - The maximum phase step is then $2\pi/M$.
- **Coherent sampling versus window sampling (Maxim, 29 Mar 2002, now hosted by Analog Devices) (verified).**
  - Condition: $f_\text{IN}/f_\text{SAMPLE}=N_\text{WINDOW}/N_\text{RECORD}$.
  - A prime $N_\text{WINDOW}$ is the "best choice to ensure an irreducibility" with $N_\text{RECORD}$ a power of two.
  - Example: 25.0544433 MHz at 82 MHz, 8192 points, 2503 cycles.
  - Its footnote 1 says "$N_\text{WINDOW}$ must be a power of 2", which I take to be a misprint for $N_\text{RECORD}$ (inference).
  - Its table gives highest sidelobes of −13.2 dB (rectangular), −41.9 dB (Hamming), −31.6 dB (Hanning) and −58 dB (Blackman).
- **Metzler pp. 71–75.** Signals not synchronous with the record spread energy across the spectrum. FASTTEST is synchronous and needs no window.
- **Measured effect of leakage (Daqarta THD and IMD meter pages) (verified).**
  - Daqarta uses a 1024-point FFT at 48 kHz, with 46.875 Hz lines.
  - The generator signal read before the D/A converter gives THD+N 0.0012 % and THD 0.0002 % at a line-locked 984.375 Hz.
  - The same signal at an arbitrary 1000 Hz with a Blackman-Harris window gives 0.1335 % and 0.0180 %.
  - IMD, standard frequencies versus line-locked: SMPTE 0.1310 % vs 0.0019 %, DIN 0.1236 % vs 0.0017 %, CCIF 0.0462 % vs 0.0003 %.

### 5b. Window sidelobes and equivalent noise bandwidth

**Heinzel, Rüdiger and Schilling, MPI für Gravitationsphysik, 15 Feb 2002 (verified).** Table 2 is on p. 29. In the table below, PSLL is the peak sidelobe level, SLDR the sidelobe drop rate, NENBW the normalized equivalent noise bandwidth, flatness the worst amplitude error at a half-bin offset ($e_\text{max}$), and ROV the recommended overlap.

| Window (section, page) | PSLL (dB) | SLDR | NENBW (bins) | 3 dB BW (bins) | Flatness (dB) | ROV |
|---|---|---|---|---|---|---|
| Rectangular (C.1, p. 30) | −13.3 | $f^{-1}$ | 1.0000 | 0.8845 | −3.9224 | 0 % |
| Hanning (C.4, p. 31) | −31.5 | $f^{-3}$ | 1.5000 | 1.4382 | −1.4236 | 50 % |
| Hamming (C.5, p. 32) | −42.7 | $f^{-1}$ | 1.3628 | 1.3008 | −1.7514 | 50 % |
| BH92, minimum 4-term Blackman-Harris (C.6, pp. 32–33) | −92.0 | $f^{-1}$ | 2.0044 | 1.8962 | −0.8256 | 66.1 % |
| Nuttall4c (C.7) | −98.1 | $f^{-1}$ | 1.9761 | 1.8687 | −0.8506 | 65.6 % |
| Kaiser5 (C.8) | −119.8 | $f^{-1}$ | 2.2830 | 2.1553 | −0.6403 | 70.5 % |
| HFT70 (D.3.1, p. 45) | −70.4 | $f^{-1}$ | 3.4129 | 3.3720 | −0.0065 | 72.2 % |
| HFT90D (D.3.3, p. 46) | −90.2 | $f^{-3}$ | 3.8832 | 3.8320 | −0.0039 | 76.0 % |
| HFT95 (D.3.2, p. 46) | −95.0 | $f^{-1}$ | 3.8112 | 3.7590 | +0.0044 | 75.6 % |
| HFT116D | −116.8 | $f^{-3}$ | 4.2186 | 4.1579 | −0.0028 | 78.2 % |
| HFT144D | −144.1 | $f^{-3}$ | 4.5386 | 4.4697 | +0.0021 | 79.9 % |
| HFT169D | −169.5 | $f^{-3}$ | 4.8347 | 4.7588 | +0.0017 | 81.2 % |
| HFT196D | −196.2 | $f^{-3}$ | 5.1134 | 5.0308 | +0.0013 | 82.3 % |
| HFT223D | −223.0 | $f^{-3}$ | 5.3888 | 5.3000 | −0.0011 | 83.3 % |
| HFT248D (D.3.9, p. 49) | −248.4 | $f^{-3}$ | 5.6512 | 5.5567 | +0.0009 | 84.1 % |

Further details from the report:
- Hanning's first zero is at ±2.00 bins and its highest sidelobe at ±2.36 bins (p. 31).
- BH92's coefficients are 0.35875, −0.48829, 0.14128 and −0.01168 (Eq. 80). Its first zero is at ±4.00 bins and its highest sidelobe at ±4.52 bins (pp. 32–33).
- HFT90D's coefficients are 1, −1.942604, 1.340318, −0.440811 and 0.043097 (Eq. 170). Its first zero is at ±5.00 bins (p. 46).
- HFT248D's first zero is at ±11.00 bins (p. 49).
- At 20 bins offset, Hann sidelobes are at −88 dB and rectangular sidelobes at −36 dB (p. 14).
- Note that BH92 decays only as $f^{-1}$, which is 6 dB per octave.

**My numerical check (inference).** Computing NENBW, PSLL and half-bin error reproduces Heinzel's values for Hann, BH92 and HFT90D exactly.

**7-term Blackman-Harris (unverified).** It is not in Heinzel. With coefficients from memory (Albrecht 2001, not read), I get PSLL −180.1 dB, NENBW 2.632 bins, first null at 7 bins, and a half-bin error of 0.485 dB. REW states "side lobes 180 dB down" and a maximum error of 0.4 dB.

**Metzler p. 74.** Hann can be in error by up to 1.5 dB at the bin edge, Blackman-Harris by 0.8 dB, and the flat-top essentially not at all.

### 5c. Computing THD+N from an FFT

**IEEE 1241-2010 Eq. (67), coherent case.** Sum all bins except DC and the fundamental bin(s), and rescale for the excluded bins.

**What the programs do:**
- **REW:**
  - Fundamental power is the main lobe, or with "AES17-2015 standard notch" the power within one octave around the fundamental.
  - Band edges are the first bin (DC excluded) up to 95 % of Nyquist, or the user's distortion high-pass and low-pass.
  - Bin powers are summed over each component span and corrected by the window ENBW.
- **Virtins (p. 274):** total, fundamental, harmonic and noise powers within a user band, 20 Hz–20 kHz by default.
- **TI SLAA114 (p. 7):** bins 7 to 7430 with a window correction.
- **Daqarta:** everything except DC and the fundamental, below Nyquist.
- **ARTA (p. 32):** no high-frequency limit other than the converter's anti-alias filter; low cut-off set by the user.

**Leakage envelope estimate (inference).** For a non-bin-centred tone, the leakage at an offset of $k$ bins is bounded by roughly PSLL minus SLDR times the number of octaves from the highest sidelobe. For a 1 kHz tone in a 65536-point FFT at 48 kHz, the 2nd harmonic is about 1366 bins away:
- rectangular: about −73 dB;
- BH92: about −141 dB;
- Hann: about −197 dB.

These are rough envelopes only. THD+N sums the skirt over every bin, so close-in leakage matters more than this estimate suggests. This is why REW calls Hann, Blackman-Harris 4 and Flat-Top "not recommended" for distortion.

---

## 6. What each program offers

### REW (Room EQ Wizard), help pages fetched 7 Dec 2026, version not stated

**RTA window** (https://www.roomeqwizard.com/help/help_en-GB/html/spectrum.html), sections "Distortion measurements", "Harmonic distortion", "Intermodulation distortion", "Multitone Total Distortion", "Stepped sine distortion", "Distortion settings" and "Window".

The distortion panel shows THD, N+D (A-weighted), N, THD+N, SNR, ENOB, HHD (10th to 50th harmonic) and H2–H9.

**Harmonic distortion:**
- THD is relative to the fundamental power.
- THD+N is relative to the total input power, and SINAD is its reciprocal.
- N = THD+N − THD.
- Coherent averaging (phase-aligned) lowers noise by about 3 dB per doubling of averages but is valid for harmonic levels only.
- Recommended windows: Dolph-Chebyshev 150, Blackman-Harris 7 (180 dB), Dolph-Chebyshev 200, and Cosine-sum 9-235.
- "Lock frequency to RTA FFT" allows a rectangular window.

**IMD presets:** SMPTE, DIN, CCIF, AES17-2015 and TDFD, plus custom pairs at 1:1 or 4:1. The figures computed are:
- **CCIF:** DFD2 and DFD3, with the reference $f_1+f_2$.
- **IMD pwr:** the IM components rss over ($f_1$, $f_2$ and the IM components) rss.
- **TDFD:** with Phono and Bass variants.
- **AES17 DFD and AES17 MD.**
- **IMD DIN:** for $f_2/f_1>7$, the rss of the d2 and d3 sidebands relative to $f_2$, called "MOD IMD".
- **TD+N:** for every IMD type.

**Clipping.** 1:1 signals clip at −3.0 dBFS and 4:1 at −1.8 dBFS. The generator page says 1.7 dB lower for 4:1; my arithmetic gives a crest factor of 4.69 dB, that is 1.67 dB lower than a sine.

**Triple-tone signals (TD+N):**

| Preset | f1 | f2 | f3 |
|---|---|---|---|
| Borberly | 9000 Hz | 19030 Hz | 20000 Hz |
| Cordell | 9000 Hz | 10050 Hz | 20000 Hz |
| Klingelnberg | 10504 Hz | 19027 Hz | 19997 Hz |

The quad-tone text sits in an HTML comment and is not displayed (siggen.html).

**Multitone.** Linear, octave, decade or "NID" spacing, tones at bin centres, TD+N, and SNR when the FFT is at least twice the signal length.

**Stepped sine.** Harmonic, IMD or multitone, stepping frequency or level. Details are in §4c.

**Distortion graph** (https://www.roomeqwizard.com/help/help_en-GB/html/graph_distortion.html):
- H2–H9, THD and the noise floor, from log-sweep impulse responses or stepped sine.
- Sweeps of 1M or longer are advised for high distortion, and sweeps of 256k or shorter should start at 0 Hz.
- The upper limit is 95 % of Nyquist (20.95 kHz at 44.1 kHz) and the lower limit 10 Hz.
- Results are smoothed to 1/24 octave.
- "Use harmonic frequency as ref" follows a recommendation by Steve F. Temme.
- Harmonics below the noise floor can be masked; the sweep's discrimination below the floor ranges "from 3 dB for the second harmonic to almost 10 dB for the ninth".

**Signal generator** (https://www.roomeqwizard.com/help/help_en-GB/html/siggen.html), sections "Dual Tone", "Triple Tone", "Multitone" and "Lock frequency to RTA FFT".

### ARTA, STEPS and LIMP (manuals v1.9.8, Dec 2024, https://www.artalabs.hr/download.htm)

**ARTA** (https://www.artalabs.hr/download/ARTA-user-manual.pdf):
- THD, THD+N, IMD (or DIM) and multitone TD+N, with A, B or C weighting for THD+N and TD+N (§2.1, Fig. 2.3, p. 29).
- Definitions in §2.2, pp. 31–33. The windows offered are Uniform, Flat-top, Hanning, Blackman3, Blackman4, Kaiser5 and Kaiser7.
- **Two-sine IMD (§2.8, p. 47).** The text says the presets are 11 / 12 kHz at 1:1 and 100 Hz / 8 kHz at 4:1. The dialog in Fig. 2.20 shows 13 / 14 kHz at 1:1 and 250 Hz / 8 kHz at 4:1, so the manual is internally inconsistent.
- **IMD methods (§2.8.1, pp. 48–50).**
  - Power method, using components with $1<m,n<8$.
  - SMPTE/DIN ($\mathrm{IMD_{DIN}}$, $MD_2$, $MD_3$).
  - IEC 60268 ($MD_2$, $MD_3$; $DFD_2$, $DFD_3$).
  - CCIF, reporting DFD2 and DFD3 plus a power-method IMD from the 20 strongest components.
  - The method is chosen automatically: $f_2/f_1<2$ gives CCIF, $>7$ gives DIN, and in between the power method.
- **Multitone (§2.9, pp. 50–53).** Audio-range, A/D-range, speech, ITU-T O.81 (39 tones, 100–3800 Hz) and square+sine (DIM). Generator filters follow IEC 60268-21 and CTA-2034A.
- **Log-sweep harmonics (§6.1.8, pp. 104–107).** "Farina method", H2–H4 or D2–D4. It needs a sequence of 64k or longer, and the impulse-response pieces are gated by the 4th-to-3rd harmonic spacing.

**STEPS** (https://www.artalabs.hr/download/STEPS-user-manual.pdf): §1.3 (pp. 5–7) and §3.1 (pp. 38–39), as described in §4c.

**LIMP** (https://www.artalabs.hr/download/LIMP-user-manual.pdf): impedance measurement only. In stepped-sine mode it shows the THD of the voltage across the impedance (p. 24, just before §4.6, "Procedure in Stepped sine mode"). It reports no IMD.

### Visual Analyser (https://www.sillanumsoft.org/en/distortion.html)

The "Distortion analysis" tool offers:
- **Single measurement.** THD over the 2nd–10th harmonics, and THD+N as the residual after removing the fitted fundamental.
- **SMPTE-style IMD.** 60 Hz + 7 kHz at 4:1, reporting the received ratio, an IMD index and the sideband levels.
- **Generator presets** (.fun files). SMPTE 60 / 7000 Hz, DIN 250 / 8000 Hz and CCIF 19000 / 20000 Hz. DIN and CCIF are offered "for spectrum analysis" only, and CCIF needs a sample rate above 40 kHz.
- **Frequency sweep.** Automatic THD and THD+N versus frequency, with start, stop, step, level and settling time, and CSV export.
- **Classic THD**, which keeps the original controls.

SINAD and crosstalk are **not found** in the current documentation (unverified). Older versions may have had them, but the archived pages were unreachable.

### Daqarta

- **THD_Meter and THD_Meter_LF mini-apps** (https://www.daqarta.com/dw_0d0t.htm, sections "How It Works" and "Spectral Line Lock").
  - THD+N and THD are both relative to the fundamental energy, and limited to below Nyquist.
  - Max Harmonic defaults to 25. The default line-locked fundamental is 984.375 Hz.
  - A Blackman-Harris window is used when the frequency is arbitrary or the source is external.
- **IMD_Meter** (https://www.daqarta.com/dw_0d0d.htm, "IMD Modes").
  - **SMPTE (60 / 7000 Hz, 4:1) and DIN (250 / 8000 Hz).** The energy in two bands of about 1200 Hz either side of $f_2$, covering the first 20 products on each side, divided by the $f_2$ energy.
  - **CCIF / ITU-R (19 / 20 kHz, equal amplitude).** The 1 kHz product divided by the total energy of both primaries, plus a "4-term" figure from 18, 17, 21 and 22 kHz.
  - Line-lock frequencies: 93.750 / 6984.375 Hz, 234.375 / 8015.625 Hz and 18984.375 / 20015.625 Hz.
- **Background** (https://www.daqarta.com/dw_0d0i.htm, "Sound Card Inharmonic (Intermodulation) Distortion").

### RightMark Audio Analyzer (RMAA) 6.0

**Test list.** From the screenshot in the RMAA 6.0 User's Guide (p. 2) and the reports:
- Frequency response.
- Noise level and dynamic range, each also A-weighted.
- THD + Noise at −3 dBFS: THD, THD+N, and THD+N A-weighted.
- Intermodulation distortion: IMD+N, and IMD+N A-weighted.
- Stereo crosstalk at 100 Hz, 1 kHz and 10 kHz, in both directions.
- IMD + Noise (swept tones), reported at 5, 10 and 15 kHz.
- Speaker tests: frequency response (swept sine) and THD (set of tones), with an option to plot THD in the swept-sine test.

**Option (p. 7).** "Analyze noise and distortion only in 20 Hz – 20 kHz range … similar to the standard AES17", on by default. The test signals can be changed only in RMAA PRO.

**Not documented.** The IMD and swept-IMD tone frequencies are not given (unverified). The X-Fi report's IMD spectrum (p. 8) looks like a low-frequency plus high-frequency pair (inference).

**Sources:** http://audio.rightmark.org/products/rmaa.shtml, http://audio.rightmark.org/downloads/RMAA%206.0%20User's%20Guide.pdf and the X-Fi methodology PDF.

### Virtins Multi-Instrument 3.9.17 (https://www.virtins.com/Multi-Instrument-Manual.pdf)

- **Feature list (p. 16).** THD, THD+N, SINAD, SNR, noise level, IMD-SMPTE/DIN, IMD-CCIF2, IMD-CCIF3, DIM, crosstalk, wow and flutter, "Total Non-Coherent Distortion + Noise", GedLee metric, and TD+N.
- **Definitions (§3.3.2.8.3.1, pp. 272–275).** THD is relative to the fundamental. THD+N and SINAD use the total power. ENOB = (SINAD − 1.76)/6.02.
  - It gives a table of bin-centred test frequencies, for example 999.0234375 Hz for 48 kHz and 16384 points.
  - Kaiser 6 is the default window; Kaiser 7–20, BH7 and Cosine-sum 220/233/246/261 are also offered.
  - The default band is 20 Hz–20 kHz.
- **IMD (§3.3.2.8.3.2, pp. 278–279).**
  - SMPTE/DIN uses the sidebands $f_H\pm f_L$ and $f_H\pm2f_L$, rss relative to the upper tone.
  - CCIF2 uses $f_H-f_L$ relative to the sum of the two tones' rms amplitudes.
  - CCIF3 adds $2f_L-f_H$ and $2f_H-f_L$.
- Crosstalk is in §3.3.2.8.3.4 (p. 284), TD+N in §3.3.2.8.3.7.1 (p. 289), and DIM30/DIM100 in §3.3.2.8.3.11 (pp. 296–297).

---

## 7. Gaps that remain unverified

- The full AES17 text: the filter numbers, the notch, the IMD rules, and why 997 Hz was chosen.
- The IEC 60268-3 formulas, including whether modulation distortion sums squares or amplitudes.
- The IEC 61672-1 Annex E constants.
- The SMPTE RP120 and DIN 45403 texts.
- The 7-term Blackman-Harris coefficients (Albrecht 2001).
- IEEE 1241-2023, and whether it changed anything from 2010.
- The test-signal frequencies RMAA uses for its IMD tests.
- Whether older Visual Analyser versions offered SINAD or crosstalk.

---

## Sources I actually read

- Metzler, *Audio Measurement Handbook*, Audio Precision, 2nd ed. for PDF, Jan 2005. Mirror at https://hobbielektronika.hu/forum/getfile.php?id=388021; official free download (login required) at https://www.ap.com/download/the-audio-measurement-handbook-2.
- Kester, MT-003 (Rev. A, 10/08): https://www.analog.com/media/en/training-seminars/tutorials/MT-003.pdf, via a Wayback capture dated 2026-10-24.
- Heinzel, Rüdiger and Schilling 2002: https://holometer.fnal.gov/GH_FFT.pdf, via a Wayback capture dated 2026-10-13.
- IEEE Std 1241-2010: https://amst.ece.iastate.edu/paper/comparative_study/IEEE_Std_1241_2010.pdf (watermarked licensed copy).
- Farina 2000, preprint 5093: http://www.angelofarina.it/Public/Papers/134-AES00.PDF.
- Novak, Simon and Lotton 2015: https://hal.archives-ouvertes.fr/hal-02504321/file/2015_JAES_sweep.pdf, via a Wayback capture dated 2020-05-08.
- ITU-R BS.468-4: https://www.itu.int/dms_pubrec/itu-r/rec/bs/R-REC-BS.468-4-198607-I!!PDF-E.pdf.
- IEC 60268-3:2018 preview (table of contents only): https://webstore.iec.ch/preview/info_iec60268-3%7Bed5.0%7Den.pdf, via a Wayback capture dated 2019.
- IEC 61672-1:2013 preview (table of contents only): https://webstore.iec.ch/preview/info_iec61672-1%7Bed2.0%7Db.pdf, via Wayback.
- Rohde & Schwarz 1GA64_1E (2014): https://scdn.rohde-schwarz.com/ur/pws/dl_downloads/dl_application/application_notes/1ga64/1GA64_1E.pdf.
- TI SLAA114 (Neesgaard, 2001): https://www.ti.com/lit/pdf/slaa114.
- FADGI ADC performance-testing report (16 Feb 2016): https://www.digitizationguidelines.gov/audio-visual/documents/ADC-report_20160216.pdf.
- Coherent sampling versus window sampling (Maxim, 2002): https://www.analog.com/en/resources/technical-articles/coherent-sampling-vs-window-sampling.html, via a Wayback capture dated 2025-11-13.
- Audio Precision blog (Begin, 2019): https://www.audioprecision.com/blog/thd-and-thdn-similar-but-not-the-same.
- Audio Precision AES-17 filter article: https://www.audioprecision.com/news/selecting-appropriate-aes-17-pre-analyzer-filters-for-the-2700-series-analyzers.
- Audio Precision dynamic-range article: https://www.audioprecision.com/news/measuring-dynamic-range-in-apx500.
- REW spectrum.html, graph_distortion.html and siggen.html (URLs in §6).
- ARTA, STEPS and LIMP manuals (URLs in §6).
- Visual Analyser distortion.html, features.html and spectrum.html.
- Daqarta dw_0d0t.htm, dw_0d0d.htm and dw_0d0i.htm.
- RMAA product page, 6.0 User's Guide and X-Fi methodology PDF: http://audio.rightmark.org/downloads/Sound%20Blaster%20X-Fi%20Testing%20Methodology%20And%20Results%20For%20RMAA%20v5.5.pdf.
- Virtins Multi-Instrument 3.9.17 manual.
- Prism Sound AES17 page (test list only): https://www.prismsound.com/test_measure/support_subs/apps/aes17_tests.php.
- AES17 low-pass filter values came only from a search-engine excerpt of a third-party copy: https://es.scribd.com/document/256170486/AES-17-1998-r2009-pdf. I did not open that copy.
