## Wrap-up: findings on SpectraPLUS-SC, Multi-Instrument, Smaart v9 and RightMark Audio Analyzer (all read 7 December 2026)

This report has the same content as the one I delivered a moment ago. What changes is that every gap is now marked "Not checked" or "Not found", and the pages I did not get to are listed at the end. No new pages were fetched after your message.

**How each item is labelled.**
- **Yes** or **Partly** means a source says so. Each claim carries its source key and page or section.
- **Not found** means I searched the stated sources and found nothing on it.
- **Not checked** means I did not search for it, or a relevant page was not read.
- My own conclusions are marked "(inference)".

**How the sources were read.**
- **PDF manuals.** I rendered the cited pages to PNG and read the images; text extraction was used only to find pages.
- **Rational Acoustics site.** It refuses direct downloads (HTTP 403), so I read it through a summarising fetch. The prices were then confirmed against an Internet Archive capture dated 18 Feb 2026, read raw.
- **Downloaded PDFs.** They are under sources/parity/{rmaa,multi-instrument,smaart}\. Other agents' folders also sit under parity_sources\.
- **My working files.** They are in (working files, not kept)/ and in the scratchpad's web\ folder, under the prefixes sp_, vt_, rmaa_ and ra_.

---

# 1. SpectraPLUS-SC (Pioneer Hill Software)

These short source keys are used in the citations below. All site pages are under https://www.spectraplus.com/.
- **[SP-home]** the home page, read through a summarising fetch
- **[SP-new]** WhatsNew.htm
- **[SP-opt]** ProductOptionsSC.htm
- **[SP-cmp]** FeaturesAndSpecifications.htm
- **[SP-spec]** FeaturesAndSpecifications_SC.htm
- **[SP-price]** PricingInfo.htm
- **[SP-dl]** Downloads.htm
- **[SP-hw]** Hardware.htm
- **[SP-faq]** FAQ.htm
- **[SP-log]** Downloads/SpectraPLUS_SC_ChangeLog.txt
- **[H:x]** the HTML help topic SC_help/x.htm

"All help searched" below means I ran a text search over all 132 help topics I downloaded.

## A. Identity and licence

- **Maker.** Pioneer Hill Software LLC, 342 Lavender Meadows Dr., Sequim, WA 98382, USA (footer of every site page).
- **Version.**
  - The download is "SpectraPLUS-SC (v5.3.3.5)", 22.8 MB [SP-dl].
  - The change log's last line is "6/4/26 – SpectraPLUS-SC version 5.3.3.5B – release", with no change text after it [SP-log]. I read the date as 4 June 2026 (inference).
  - 5.3.3.4 (1/20/26) "Fixed crash due to Microsoft Update KB5077181" [SP-log]. The home page carries a February 2026 note saying to install 5.3.3.5 or newer [SP-home].
  - History: 5.0.00 was released 4/10/06; the program was renamed SpectraPLUS-SC on 8/7/12; the 5.1 change list (10/22/12) added ASIO support and the COM API [SP-log].
- **Prices (US)** [SP-price]:

  | Package | Contents | Price |
  |---|---|---|
  | SC-A | base analyser, no options | $495 |
  | SC-B | base + any 3 options | $695 |
  | SC-C | base + any 6 options | $995 |
  | SC-D | base + all 10 options | $1295 |
  | Single option | — | $200 each |

  - Licence keys: the software key is free, a USB hardware key is $69, and a key held on the SpectraDAQ-200 is free.
  - Hardware: SpectraDAQ-200 $595, iSEMcon EMM-13D082-CCP microphone $249, Digiducer 333D01 $899, iSEMcon SC-1 calibrator $299.
  - Sister editions: RT costs $279 or $579, with options at $150. DT costs $995 to $2995, with options at $400.
- **Base analyser and options** [SP-opt]:
  - **Base.** Single channel, real-time mode, FFT up to 32,768 points, 1/1 and 1/3-octave, triggering, overlays, averaging, decimation, mic compensation, and A, B, C weighting.
  - **Options.**
    - /01 dual channel
    - /02 recording and post-processing
    - /03 signal generator
    - /04 spectrogram
    - /05 3-D surface
    - /06 distortion analysis
    - /07 high resolution: 24 bit, rates above 48 kHz, FFT up to 1,048,576 points, octave bands to 1/96
    - /08 advanced scaling and calibration
    - /09 acoustic tools
    - /10 automation
- **Trial.** "use it for 30 days. This is the real thing – not a cut down demonstration version" [SP-dl]. The download includes all options for the evaluation [SP-opt].
- **Source.** Closed and copy-protected: software key, USB or parallel hardware key, network key, or SpectraDAQ-200 key [H:1289_j3 "Licensing"; SP-faq]. The licence agreement text itself: not checked.

## B. Software stack and audio input

- **Language.** Not stated. The help is made with HelpScribble 7.8.7, and the COM layer is SPAxnCOMwrapSC.dll/.tlb [H:com_api_init]. That suggests a native Windows program (inference).
- **Operating systems.** "Win 10, Win11 (both 32 and 64 bit versions supported)", 1 GB RAM [SP-dl]. The help's own requirements page is out of date (150 MHz Pentium) [H:system_requirements].
- **Windows audio interfaces.** "ASIO or Multimedia Extension (MME)" [SP-spec].
  - MME sample-rate conversion "can introduce spectral artifacts" [H:device_options].
  - In ASIO mode the generator cannot be started on its own [H:device_options].
  - ASIO for cards with several channel pairs came in 5.2.0.18c (12/1/17) [SP-log].
  - WASAPI, DirectSound and kernel streaming: not found (all help searched).
- **Rates, bits and channels.**
  - Rates: whatever the hardware supports; the chart gives "200 kHz*" [SP-spec, SP-cmp]. Decimation goes up to 50:1.
  - Bits: 8, 16 or 24 [SP-spec]. Post-processing of 32-bit float WAV files arrived in 5.3.0.15A (2/28/22) [SP-log].
  - Channels: at most 2 [SP-spec]. Several open copies of the program can be run together to add channels [H:runcontrol].
- **Other hardware.**
  - SpectraDAQ-200 v2: 24-bit/192 kHz, IEPE at 4 mA, ranges of ±10 V, 2.5 V, 625 mV and 156 mV, THD < 0.002 %, noise floor < −110 dBVrms [SP-hw].
  - Digiducer USB accelerometer [SP-hw].
  - Data Translation modules work only in the DT edition [SP-cmp].
- **Lost buffers.** Detection of driver dropouts: not found (all help searched).
  - Real-time mode may leave "gaps in the processed data" when the computer cannot keep up; the help recommends recording and then post-processing, which is gap-free [H:zru2po; H:aviats].
  - Overload detection is offered [H:1289_i6], and the COM call GetOverloadCount reports it [H:com_api_readdata].

## C. Features

1. **Oscilloscope with trigger, and measurements on the trace.** Yes.
   - The Time Series view is "similar to an oscilloscope" [H:time_series_view].
   - The trigger offers level or edge detection, polarity, delay, re-arm, stop or continue, and accept or reject [H:triggering].
   - The right-click menu computes RMS, max, min, peak-to-peak and crest factor [H:1289_k5].
   - Frequency comes from the Peak Frequency utility [H:1289_hz].
2. **Spectrum, octave bands, zoom and spectrogram.**
   - Averaged FFT with a choice of windows: yes. Sizes run from 32 to 1,048,576 points. Twelve windows are offered: Bartlett, Blackman, Exponential, Flat Top, Force, Gaussian, Hamming, Hanning, Kaiser, Parzen, Triangular, Uniform. Averaging is exponential, linear or vector [SP-spec, H:smoothing_windows, H:averaging_block_size].
   - Octave bands: 1/1, 1/3, 1/6, 1/9, 1/12, 1/24, 1/48 and 1/96 [SP-spec, H:5rgv_2u].
   - Zoom FFT: partly, through decimation and display zoom only [H:decimation_ratio].
   - Spectrogram and 3-D surface: yes, options /04 and /05.
3. **Counter, voltmeter and sound level meter.**
   - Frequency counter: partly (Peak Frequency).
   - True-RMS voltmeter: partly (Total Power, with calibration to V, dBV and dBu) [H:1289_i1, H:calibration].
   - Sound level meter: partly.
     - Weighting is Flat, A, B or C [H:standard_frequency_weighting]. Z is not named; Flat is described as no weighting.
     - Sound-level-meter averaging: Fast 32 dB/s, Medium 20 dB/s, Slow 4 dB/s [H:averaging_block_size].
     - The Leq utility gives LeqT, Leq, Lsel, Lpk, Lmax, Lmin, L10, L50 and L90 [H:hs865].
4. **Signal generator.**
   - Waveforms: white and pink noise, noise burst, 1 kHz tone, up to 10 tones with level and phase, tone burst, IMD tones, frequency sweep (linear or log), frequency step (linear or fractional-octave), level sweep, sawtooth, triangle, pulse, square, user WAV, DTMF and digital zero [H:signal_generator and sub-topics].
   - Dither: TPDF at 1 LSB peak-to-peak, "applied to all signal types" [H:1289_l5].
   - Maximum-length sequences, modulation, tones locked to an FFT bin and the J-test: not found (all help searched).
5. **Distortion measurements.**
   - Yes: THD and THD+N [H:total_harmonic_distortion]; SNR, SINAD and noise figure [H:2hqgyk0, H:crqit_, H:11sgxbe].
   - IMD: yes, from the two strongest tones; the example is 250 Hz plus 8020 Hz at 4:1 [H:1289_i2].
   - THD+N against frequency: yes, stepped at 1–2 s per step, with a limit file [H:hs745].
   - ENOB, AES17 dynamic range, distortion against level, crosstalk, multitone TD+N, and the DIN, CCIF, DFD, MD and DIM variants: not found (all help searched).
6. **Frequency and impulse response.**
   - Real or complex transfer function with coherence, cross-channel delay and delay finder: yes [H:1289_kz, H:delay_finder, H:transfer_functions].
   - Stepped-sine response: yes [H:hs515].
   - Response to noise: yes.
   - Impulse response: partly, through an inverse FFT [H:1289_k5].
   - Smoothing: partly, an N-bin average [H:1289_k5].
   - Decay views: yes, in RT-60 [H:2ajq3hp].
   - Card calibration by loopback: partly, by saving the card's measured response as a mic-compensation file [H:measurement_accuracy].
   - Log-sweep impulse response, maximum-length sequences, minimum phase, group delay and clock drift: not found (all help searched).
7. **Impedance and components.**
   - Impedance with a reference resistor: yes, as an application note using a two-channel transfer function calibrated on 10 Ω [H:impedance_measurements].
   - L, C, Q and D; Thiele–Small parameters: not found. The "Bandwidth and Q Factor" item refers to a spectral peak.
8. **Acoustics.**
   - Microphone correction: yes, a .MIC file of up to 32,768 points [H:microphone_compensation].
   - SPL calibration: yes [H:calibration, SP-faq].
   - RT-60: yes, RT-10 to RT-60 with extrapolation from RT-10, RT-20 or RT-30, Average or Schroeder smoothing, 1/3-octave bands from 80 Hz to 20 kHz, and 10 ms resolution [H:2ajq3hp].
   - C50, D50 and STI: not found.
   - Equaliser setting: partly, as an application note [H:acoustic_response_of_a_room].
   - Directivity: not found.
   - A sound power utility (ISO 3744/3746) appears in the What's New list next to DT items [SP-new]. Whether SC has it: not checked.
9. **Calibration, files and automation.**
   - Physical units: yes, including Pa (air or water), psi, acceleration, velocity and force [SP-spec].
   - Recording: yes, to hard disk with rollover at the 2 GB WAV limit [H:file_options, H:recorder_mode]. Offline post-processing: yes.
   - Export, import and automation: yes [D below].
   - Simulated input: partly, by saving generator output to a WAV file [H:1289_l1].
   - Uncertainty and pulse-height spectrum: not found. "Export Peak Values" writes per-event peak, RMS and 1-s SEL [H:1289_k5].
10. **Other relevant features.**
    - Data logging with thresholds [H:data_logging].
    - Alerts that can drive SpectraDAQ digital outputs [H:hs432].
    - 12 overlays plus composite overlays [H:1289_k3].
    - Cumulative sound exposure level (cSEL); stereo phase scope; DTMF decoding; cepstrum; impact-hammer windows.
    - Order analysis exists only in the DT edition [SP-cmp].

## D. Automation and data formats

- **Native and documented formats.**
  - The native format is WAV with optional embedded calibration, time stamp and metadata [H:file_options]. The layout of those embedded chunks: not checked.
  - .OVL and .MIC files are documented two-column ASCII [H:1289_k3]. Multitone settings are saved as .tones files.
- **Export and import.** WAV can be exported as ASCII integer or float, or binary 8, 16 or 32-bit integer or 32-bit float [H:exporting_files]. Import goes the same way, into WAV [H:importing_files].
- **Automation interfaces** (option /10):
  - **COM API.** The read functions include GetSpectrum, GetTHD, GetSNR, GetLeqValues, GetTimeSeriesFromFile and GetOverloadCount [H:com_api_readdata]. It has served 32 and 64-bit clients since 5.3.1.2 (5/31/23) [SP-log]. The control-functions page was not checked in detail.
  - **DDE**, with server "Specplus" and topic "Data" [H:12894m3, H:dde_commands].
  - **Macro language**, with files up to 32 KB and a command-line start [H:macro_command_processor].
  - **Sample code** for Excel, VB, C++ and .NET [SP-dl].

---

# 2. Multi-Instrument (Virtins Technology)

These short source keys are used in the citations below.
- **[VT-home]** https://www.virtins.com/ (summarising fetch)
- **[VT-mi]** /multi-instrument.html, including the licence-level table
- **[VT-store]** /store.html
- **[VT-upg]** /upgrade.html
- **[VT-about]** /about.html
- **[MI p.N]** Multi-Instrument 3.9.17 Manual PDF (517 pages; PDF created 2 Aug 2026)
- **[MA p.N]** Multi-Instrument Automation Server Interfaces 1.13 PDF (39 pages)

"Full-text search" below means a text search over all 517 manual pages.

## A. Identity and licence

- **Maker.** Virtins Technology, 6 Tao Ching Road #03-12, Singapore 618723, established 2004 [VT-about].
- **Version.** 3.9.17 [VT-home, MI title]. Upgrade notice dated "July 23, 2026". Earlier versions on the same page:

  | Version | Date |
  |---|---|
  | 3.9 | Apr. 22, 2020 |
  | 3.8 | Aug. 31, 2018 |
  | 3.0 | Nov. 28, 2007 |

  [VT-upg]
- **Prices** [VT-mi]:

  | Licence level | Price |
  |---|---|
  | Sound Card Oscilloscope | US$39.95 |
  | Sound Card Spectrum Analyzer | US$59.95 |
  | Sound Card Signal Generator | US$39.95 |
  | Lite | US$79.95 |
  | Standard | US$129.95 |
  | Pro | US$229.95 |

  - **Add-ons at US$99.95 each:** Spectrum 3D Plot, Data Logger, LCR Meter, Device Test Plan, Vibrometer, Dedicated Hardware Support (for the RTX6001).
  - Add-ons need Lite, Standard or Pro; the Vibrometer needs Standard or Pro.
  - Full Package price: not checked. It is not in the page HTML, which uses a PayPal widget.
- **Licence terms.** "perpetual, with no annual fees … upgrades are free for life for the same license level". Activation is by softkey, by Virtins hardware, or by USB hardkey [VT-mi, VT-store].
- **Trial.** 21 days, fully functional; the only difference from the registered version is the 21-day limit [VT-store].
- **Source.** Closed. The program can be rebranded for OEM customers [MI p.511].

## B. Software stack and audio input

- **Language.** Not stated. It is an ActiveX/COM server, MI.exe with Scins.cfg [MA p.32] (inference: native Windows).
- **Operating systems.** "Windows XP or greater. Both 32-bit and 64-bit" [MI p.29]. The site says "Windows XP/VISTA/7/8/10/11" [VT-mi].
- **Windows audio interfaces.** Only "Sound Cards with MME driver" and "Sound Cards with ASIO driver" are supported [MI p.116 §2.6.2.6.1].
  - ASIO requires Pro [VT-mi].
  - ASIO is recommended to avoid MME sample-rate conversion [MI p.277].
  - WASAPI, DirectSound and kernel streaming: not found (full-text search).
- **Rates, bits and channels.** Up to 768 kHz; 8, 16, 24 or 32 bit plus 32-bit float; one or two channels [MI p.45, p.49]. There are two logical ADC channels and two DAC channels [MI p.98, p.101]. Multiple program instances give more cards or channels [MI p.515 FAQ 5].
- **Other hardware.** NI DAQmx; VT DSO (H1, F1, H2, H3) and VT DAQ 1 and 2; user "My DAQ" DLLs through vtDAQ/vtDAO [MI pp.115–117]; RTX6001 [MI p.29].
- **Lost buffers.** Yes, in Record mode: "Once a discontinuity is detected, red color will be used instead" in the DAQ progress bar [MI p.178 §2.12]. There is also a waveform "Discontinuity" measurement "for detection of digital audio dropouts", which needs Pro [MI pp.146–148; VT-mi].

## C. Features

In this section, "Pro" or "Standard" means the item needs at least that licence level, according to [VT-mi].

1. **Oscilloscope with trigger, and measurements on the trace.** Yes.
   - Trigger: Auto, Normal, Single and Slow modes; rising, falling or both edges; level; pre- and post-trigger of 0–100 % [MI p.45].
   - Measurements: Max, Min, Mean, RMS, Skewness and Kurtosis [MI p.46].
   - Frequency comes from the counter.
   - Peak-to-peak and crest factor are documented only in the Vibrometer [MI p.51].
2. **Spectrum, octave bands, zoom and spectrogram.**
   - FFT size: 128 to 4,194,304 points [MI p.48]. Sizes of 65536 and above need Pro; the web table prints "65536~4194034".
   - Windows: "69 window functions" [MI p.48]. The full list on pp.199–206: not checked.
   - Overlap 0–99.9 %; linear or exponential averaging, peak hold, vector average [MI pp.48–49].
   - Octave bands: 1/1 to 1/96 [MI p.47].
   - Zoom FFT: not found (full-text search).
   - Waterfall and spectrogram: yes, short-time FFT or cumulative spectral decay, in the 3D Plot add-on [MI pp.52–53].
3. **Counter, voltmeter and sound level meter.**
   - Frequency counter: yes (Lite and above).
   - RMS in Vrms, dBV or dBu, and dB, dB(A), dB(Z) or dB(C) (Standard and above) [MI p.51; VT-mi].
   - Jitter statistics (Pro).
   - Time weighting (Fast/Slow): not checked; a search for "time weighting" found nothing.
4. **Signal generator.**
   - Waveforms: sine, rectangle, triangle, sawtooth, white and pink noise.
   - Multitones: up to 200 per channel, alignable to FFT bins or fractional-octave bands (periodic noise) [MI p.50, p.324].
   - Arbitrary waveforms from .wfl and .bpl libraries.
   - Maximum-length sequences from 127 to 16,777,215.
   - DTMF and musical scale.
   - Linear or log frequency and amplitude sweeps, with reverse [MI p.50].
   - Bursts (masks); AM, FM and PM; fades [MI p.51].
   - Tones locked to an FFT bin: yes [MI pp.273–274; "No Spectral Leakage" option, p.438].
   - J-test: yes [MI p.333].
   - Generator dither: not found.
5. **Distortion measurements.**
   - THD, THD+N, SINAD, SNR, noise level, and ENOB = (SINAD − 1.76)/6.02 [MI p.273].
   - Optional AES17-2015 notch, disabled automatically above 1100 Hz [MI p.275].
   - IMD types: SMPTE/DIN ("Modulation IMD (MOD)"), CCIF2 and CCIF3 ("Difference Frequency Distortion (DFD)") [MI pp.278–279], and DIM [MI §3.3.2.8.3.11, text only].
   - TD+N and SFDR [MI p.289].
   - Crosstalk [MI §3.3.2.8.3.4].
   - Test plans: THD+N, THD and SNR against frequency; THD against level and power; SMPTE IMD against level; crosstalk against frequency [MI pp.448–452].
   - AES17 −60 dBFS dynamic range as a named test: not found.
6. **Frequency and impulse response.**
   - Transfer function against a reference with coherence (Pro) [MI p.239].
   - Impulse response by inverse FFT, from chirp, noise or multitone stimulus [MI p.249]. Maximum-length-sequence cross-correlation [MI §3.2.4, text only].
   - Stepped sine in the test plan [MI p.447].
   - TNCD [MI §3.2.5.10].
   - Moving-average smoothing, linear or octave [MI p.49].
   - Cumulative spectral decay (3D Plot add-on); Schroeder curve (Pro).
   - Gain and phase compensation between the two input channels [MI p.239]; latency calibration [MI p.108].
   - Minimum phase and group delay: not found (full-text search).
   - Clock-drift correction: not found on the pages read. Pages 101, 120, 161–164, 330 and 332 mention "clock" and were not checked. Page 274 advises a Kaiser 6 window when the ADC and DAC clocks differ.
7. **Impedance and components.**
   - Impedance analyser with reference resistor (Pro) [MI p.244].
   - LCR Meter add-on for L, C, R and impedance, with a series or parallel reference [MI p.54, p.464].
   - Q and D: not found (search for "dissipation" and "quality factor").
   - Thiele–Small parameters: not found.
8. **Acoustics.**
   - Microphone correction: yes, .fcf files [MI p.49].
   - SPL calibration ("0dB Reference Vr") [MI p.107].
   - Room parameters (Pro): EDT, T20 and T30 "according to ISO3382", C50, C80, D50, Ts [MI pp.133–136].
   - STI derived from the impulse response, with male and female weightings, and %ALcons (Pro) [MI pp.142–143, p.146]. The manual prints "IEC 60286-16:2011", probably a misprint for IEC 60268-16 (inference).
   - Equaliser design and directivity: not found.
9. **Calibration, files and automation.**
   - Physical units: yes [MI p.45].
   - WAV record mode (Standard and above) [MI p.178].
   - Offline analysis of WAV or TXT files, with long files loaded frame by frame [MI p.46].
   - Simulated input: software loopback, called a "simulation mode" [MI p.230, text only].
   - Uncertainty and pulse-height spectrum: not found.
10. **Other relevant features.**
    - Automated audio parameter test plan with grades [MI p.452].
    - Pass/fail tests [MI p.448]; HH, H, L and LL reference limits [MI p.46].
    - Data logger: 254 derived plus 16 user-defined data points, log files of up to 32,767 lines [MI p.52].
    - Derived-data-point alarms; order tracking [MI p.275].
    - Wow and flutter, sound intensity, echo and damping ratio (Full Package only).
    - Loudness, sharpness, articulation index, noise rating and criterion, GedLee metric.
    - Shock response spectrum, step response, AM/FM/PM demodulation [MI pp.46–48, p.56].

## D. Automation and data formats

- **Native format.** WAV; notes persist in the file [MI p.115].
- **TXT format.** Documented: ";" header lines followed by number, time and value columns [MI p.353].
- **Other file types.** .psf, .dtp, .fcf, .frf, .tcf, .wfl and .bpl [MI pp.49–50, p.279, p.333]. The .wfl and .bpl formats on pp.330–332: not checked. BMP export.
- **ActiveX automation server.** 47 functions in interface version 1.13 [MA pp.2–3]. Samples in VB6, VC++6, C# 2012 and Python 3.7.3 [MA p.4]. Registered with "MI /regserver" [MA p.32]. The function details on MA pp.5–31: not checked.
- **Test-plan scripting.** "30 instructions" in the manual [MI p.53]; "27 Instructions" in the web table.
- **Other interfaces.** vtDAQ/vtDAO interfaces with C++, C# and LabVIEW samples, and the vtSPA signal-processing API [MI p.511]. Their PDFs: not checked.

---

# 3. Smaart v9 (Rational Acoustics)

These short source keys are used in the citations below.
- **[RA-price]** pricing page, live and in the archive capture 20260218183550
- **[RA-cmp]** edition comparison
- **[RA-demo]** demo page
- **[RA-eula]** licence agreement
- **[KB-doc / KB-new / KB-rel / KB-int / KB-pol / KB-req / KB-api]** support articles 150000070760, 150000181439, 150000069197 (Suite release notes), 150000070344, 150000221845, 150000092628 and 150000092223
- **[LE p.N]** Smaart LE v9.1 User Guide
- **[WN p.N]** What's New in Smaart v9 (2022)
- **[R92]** 9.2 Release Overview (6 Sep 2023)
- **[SPL p.N]** Smaart SPL v9 User Guide (Release 9.1)
- **[V8 p.N]** Smaart v8 User Guide, Release 8.5, cited by printed page (PDF page = printed + 17)

There is no v9 Suite or RT guide; it is listed as "Coming Soon" [KB-doc]. The What's New guide [WN p.20] says the IR and SPL mode features are documented in the v8.5 manual.

## A. Identity and licence

- **Maker.** "Rational Acoustics LLC, a Connecticut Limited Liability Company"; Connecticut law governs [RA-eula]. A street address in Woodstock, CT comes only from a third-party listing (not checked at the maker's site).
- **Version.**
  - The Suite release notes run to 9.6.4; that article was modified "Thu, 21 May" (2026 inferred from the weekday) [KB-rel].
  - 9.6 was released 13 Aug 2025 [KB-new]; 9.2 on 6 Sep 2023 [R92]; v9 dates from 2022 [KB-pol].
- **Editions.** Suite (Real-Time, IR and SPL modes), RT, LE and SPL [LE p.7]. IR mode is Suite only; multiple SPL meters and logging are in Suite and SPL only [RA-cmp].
- **Perpetual prices** (identical live and in the archive capture) [RA-price]:
  - **Suite** $1,299, additional installs $520 each. Upgrades:

    | Upgrade from | Price | Each additional install |
    |---|---|---|
    | v9 RT | $499 | $200 |
    | v9 LE | $899 | $360 |
    | v8 | $650 | $260 |
    | Di v2 | $779 | $312 |
    | v7 or v7 Di | $909 | $364 |

  - **RT** $899, additional installs $360 each. Upgrades:

    | Upgrade from | Price | Each additional install |
    |---|---|---|
    | v9 LE | $499 | $200 |
    | v8 | $450 | $180 |
    | Di v2 | $539 | $216 |
    | v7 or v7 Di | $629 | $252 |

  - **LE** $499, additional installs $200 each. Upgrades:

    | Upgrade from | Price | Each additional install |
    |---|---|---|
    | Di v2 | $299 | $120 |
    | v7 or v7 Di | $349 | $140 |

  - **SPL** $349.
- **Annual subscriptions.** $399, $279 and $159 per year. The live page labels them Suite, RT and LE.
- **Trial.** 30-day demos of Suite, LE and SPL. In the demo you cannot save or load a configuration file, the transfer-function reference delay is limited to 50 ms, and SPL logs to 10 minutes. The demo cannot be converted to a full licence [RA-demo].
- **Source.** Closed; the licence agreement forbids reverse engineering [RA-eula].

## B. Software stack and audio input

- **Language.** Not stated. Rendering uses DirectX on Windows and Metal on macOS; the program is 64-bit and runs on Apple silicon [WN p.8].
- **Operating systems.** Windows 10 or later, 64-bit only, not ARM; macOS 10.14 or later; DirectX 12 graphics; 4 GB RAM [KB-req].
- **Audio interfaces.**
  - "ASIO® or WAV/WDM drivers" on Windows; Core Audio on macOS [KB-req].
  - The Wave API "only supports two input channels per device" [LE p.16].
  - Possibly "a single ASIO-based device at once" [LE p.10].
  - WASAPI and kernel streaming: not found in the LE guide (text search); not checked in other v9 documents.
- **Rates, bits and channels.**
  - Sample rate and bits per sample are global settings [V8 p.59]. The list of allowed values: not checked.
  - "No software-imposed limitations on the number of signals or devices" [LE p.10].
  - The generator can drive any outputs [WN p.22]; multichannel WAV playback since 9.3.0 [KB-rel].
- **Other hardware.** Gain tracking on Roland OctaCapture and Audient EVO [LE p.55]; Dante network audio [WN p.22]; 10EaZy SPL hardware [SPL p.18].
- **Lost buffers.** Detection: not found.
  - Overload protection ("three or more consecutive samples" at 0 dBFS), magnitude thresholding and signal-presence detection [LE p.78].
  - MTW+ removes "time gaps" between FFTs [WN p.22].

## C. Features

1. **Oscilloscope with trigger, and measurements on the trace.** No. A scope view is not in the v8.5 or LE 9.1 tables of contents. The IR-mode time-domain views show measured impulse responses only [V8 Ch.9].
2. **Spectrum, octave bands, zoom and spectrogram.**
   - RTA: yes [V8 Ch.5]. Data window default Hann; banded spectra always use Hann [V8 p.108]. The window list: not checked.
   - Banding: octave and 1/3 to 1/48 [V8 p.68].
   - Real-time FFT up to 128k [WN p.21].
   - Spectrograph: yes [LE p.32].
   - Zoom FFT: not found.
3. **Counter, voltmeter and sound level meter.**
   - Frequency counter: partly ("Track Peak") [V8 p.109].
   - Voltmeter: not found.
   - Sound level meter: yes in Suite and SPL. A, C, C−A and Z weighting [SPL pp.13–15]; Fast 125 ms and Slow 1 s; Leq from 1 s to 24 h; Peak [SPL p.16]; NIOSH and OSHA exposure [V8 p.22]. Not certifiable as software alone [V8 pp.22–23; SPL pp.17–18].
4. **Signal generator.**
   - Random or pseudorandom pink noise: periods up to 512k samples, band-limited, or speech-weighted to ANSI S3.5 [LE p.52; V8 p.41].
   - Pink Sweep (log sweep, IR mode) [V8 pp.41–42].
   - Sine and dual sine; WAV or AIFF files [V8 p.42].
   - Square, multitone, maximum-length sequence, modulation, bursts and J-test: not found.
   - Tones locked to an FFT bin: partly, as pseudorandom noise with its period matched to the FFT size [V8 p.41].
5. **Distortion measurements.** Partly.
   - v8.5 has a "Show THD" cursor readout: the band at the cursor against "the next three harmonic frequencies" [V8 p.109]. Whether v9 has it: not checked.
   - THD+N, SNR, SINAD, ENOB, IMD, crosstalk and TD+N: not found.
6. **Frequency and impulse response.**
   - Dual-channel transfer function with coherence: yes, MTW plus single FFT, Live IR and L-IFFT [WN p.21; R92 p.4].
   - Delay finder and tracker [LE pp.71–73]; group delay [V8 p.129]; fractional-octave smoothing [LE p.41]; magnitude thresholding [LE p.78].
   - Impulse response in Suite by the dual-channel method, with pink sweep or period-matched noise [V8 pp.177–179]; energy-time curve and Schroeder integration [V8 Ch.9].
   - Stepped sine and maximum-length sequences: not found.
   - Minimum phase and clock drift: not found in the sources read.
   - Loopback: "Smaart Loopback" since 9.3.0 [KB-rel].
7. **Impedance, components and Thiele–Small parameters.** Not found (not in the v8.5 or LE tables of contents). A text search for these terms was not run.
8. **Acoustics.**
   - Microphone correction [LE p.79] and SPL calibration with a 94, 110 or 114 dB calibrator [LE p.80]: yes.
   - ISO 3382 parameters: EDT, T20 and T30; C35, C50 and C80; an All Bands table with STI, ALCons, Bass Ratio, T Mid and T Low (Suite) [V8 pp.161–166, p.196].
   - STI and STIPA(IR) [V8 pp.172–174].
   - Equaliser: partly. A measurement example sets loudspeaker EQ [LE ch.7, read in the TOC only]. The separate product Data Modeler was not checked.
   - Directivity: not found.
9. **Calibration, files and automation.**
   - Physical units: SPL only.
   - Recording: partly, as single-channel record in IR mode [V8 p.150].
   - Offline analysis: partly, by loading IR WAV files and imported traces [R92 p.3; LE p.50].
   - API and Timer macro: yes [D below].
   - Simulated input: partly (Smaart Loopback).
   - Uncertainty and pulse-height spectrum: not found.
10. **Other relevant features.**
    - Multiple measurement engines; spatial averaging [LE pp.76–78].
    - SPL logging with alarms, PDF reports and web viewer [SPL pp.33–38]; log checksum (9.6) [KB-new].
    - Target and weighting curves; Timer macro [WN p.23].
    - Third-party integrations [KB-int].

## D. Automation and data formats

- **Native formats.**
  - .srf, .trf, and SmaartConfig.xml [LE p.19]; SPL logs as .txt and impulse responses as .wav [R92 p.3].
  - A specification of .srf and .trf: not found.
- **Export.**
  - Tab-delimited ASCII: spectrum gives frequency, magnitude and peak; transfer function gives frequency, magnitude, phase and coherence [LE p.50].
  - The All Bands table [V8 p.166].
  - 9.6 adds Save As, weighting-curve and target-curve export, and copy to .trf or .srf [KB-new].
- **Import.** Two-column ASCII [LE p.112]. The guide contradicts itself on commas: p.79 says "comma- or tab-delimited", while p.112 says CSV is "not supported".
- **API.**
  - Enabled under Preferences > API, using an IP, hostname and port [LE p.55]; UDP-broadcast discovery, with the example 192.168.0.1:26000 [KB-api].
  - Integrations: Waves TRACT v14.12, Eclipse Audio FIR Designer v3.5 and Designer M v2.6, Lake Controller v7.1.2, Globcon v1.12.0 [KB-int].
  - "New v9 API SDK available" (9.0.2) [KB-rel]. The SDK document itself: not checked; none was found publicly.

---

# 4. RightMark Audio Analyzer (RMAA)

These short source keys are used in the citations below.
- **[RM-news]** http://audio.rightmark.org/, which redirects to https://audio.rightmark.org/index_new.shtml
- **[RM-dl]** /download.shtml
- **[RM-prod]** /products/rmaa.shtml
- **[RM-arch]** /news_archieve.shtml
- **[RM-rus]** /index_new_rus.shtml
- **[RM-dlrus]** /download_rus.shtml
- **[G60 p.N]** RMAA 6.0 User's Guide (14 pages, 2007)
- **[G55 p.N]** RMAA 5.5 User's Guide (16 pages, 2005)
- **[XON p.N]** ASUS Xonar D2 RMAA 6.0.5 Test Guide v1.2, 13 Sep 2007, hosted on the RMAA site

## A. Identity and licence

- **Maker.** "The project of iXBT.com, 2000–2007". The team is Alexey Lukin, Maxim Liadov and Marat Gilyazetdinov [G60 p.2, p.14]. Russia is inferred from the Russian-language site and the 2007 note that PRO was "available in Russia only yet" [RM-arch] (inference).
- **Version.** 6.4.5, dated 21 July 2018, 3.0 MB [RM-news, RM-dl].
- **Editions and prices.**
  - The program is freeware [RM-news].
  - PRO launched 4 June 2007 at 99.95 EUR/USD. From 6.0.6 (Sep 2007) to 6.2.4 (2012) it sold at 79.95 EUR through shareit.com [RM-arch].
  - In 6.3.0, ASIO and ASIO diagnostics became free [RM-news].
  - Whether PRO is still sold today: not checked.
- **Trial.** Not applicable.
- **Source.** Closed. The software is distributed "as is" [RM-dl]. Licence text: not found.

## B. Software stack and audio input

- **Language.** Not stated. It uses the Intel IPP library [RM-news] and Prof-UIS skins [RM-arch] (inference: C or C++).
- **Operating systems.** Windows only. 6.2.5 dropped XP [RM-rus] and 6.3.0 restored it [RM-news]. Windows 10 and 11: not checked or stated.
- **Windows audio interfaces.**
  - MME [G60 p.5].
  - DirectSound since 5.3 [RM-arch].
  - Kernel streaming since 6.0.5, PRO only [RM-arch].
  - ASIO: PRO from 6.0, free from 6.3.0.
  - WASAPI exclusive multichannel playback since 6.2.5 [RM-news].
  - WDM driver option [G60 p.7].
- **Rates, bits and channels.**
  - Rates: 24/96 since 3.0; 88.2 and 176.4 kHz added in 6.0; 352 and 384 kHz added in 6.4.0 [RM-arch, RM-prod, RM-news]. The ASUS guide tested 44.1, 48, 96 and 192 kHz [XON p.12].
  - Bits: 8-bit, 24-bit packed and 32-bit float test WAV files (6.0.4) [RM-arch].
  - Channels: stereo plus a mono mode [G60 p.7].
- **Lost buffers.** Not found. The level window shows inter-channel leakage and clipping [G60 p.9]; latency measurement was added in 6.1.2 [RM-news].

## C. Features

1. **Oscilloscope with trigger, and measurements on the trace.** No.
2. **Spectrum, octave bands, zoom and spectrogram.**
   - WAV spectrum analysis: partly. FFT size, zero padding, overlap and window, with Kaiser β 0–20 [G60 p.13]. Sizes 128 to 262,144 in 5.5 [RM-arch]; 2, 4 and 8 million in 6.4.1 [RM-news].
   - Display scales: log, linear or mel [G60 p.12].
   - Octave bands, zoom FFT and spectrogram: not found.
3. **Counter, voltmeter and sound level meter.** Not found.
4. **Signal generator.**
   - Only fixed test signals. Defaults: THD at 1000 Hz, 3 dB below full scale; IMD at 60 Hz (−5 dBFS) plus 7000 Hz (−17 dBFS) [G55 p.9].
   - Swept sine, multitone and "set of tones"; test WAV files can be generated [G60 pp.3–4].
   - TPDF dither (3.3) [RM-arch].
   - Maximum-length sequences and J-test: not found.
5. **Distortion measurements.**
   - Tests: frequency response, noise, dynamic range, THD, IMD + noise, crosstalk, swept IMD, swept frequency response, and THD with a set of tones [G60 p.5].
   - Report extras: THD + N in dB(A) and a polarity test [RM-prod]; crosstalk at 100 Hz, 1 kHz and 10 kHz [XON p.20].
   - IMD: SMPTE from 5.1, and swept CCIF (two tones 1 kHz apart) from 5.4 [RM-arch].
   - A 20 Hz – 20 kHz filter "similar to the standard AES17" [G60 p.7].
   - Distortion against level and frequency in acoustics mode [G55 p.10].
   - The stimulus level of the dynamic-range test: not checked or found.
   - SINAD, ENOB, DFD, MD, DIM and TD+N: not found.
6. **Frequency and impulse response.**
   - Multitone and swept frequency response; "thorough" log sweep [G60 p.5, p.8].
   - Impulse/phase response test since 6.2.0 [RM-arch].
   - Subtraction of frequency responses (4.3) [RM-arch].
   - Loopback test of the card: yes [G60 p.3].
   - Coherence, group delay, smoothing and clock drift: not found.
7. **Impedance, components and Thiele–Small parameters.** Not found.
8. **Acoustics.** Microphone correction from 5.1: MDF files and text frequency-response files [RM-arch]. The rest: not found.
9. **Calibration, files and automation.**
   - Physical units: not found; levels are in dBFS.
   - WAV saving [G60 p.7].
   - Offline analysis in asynchronous mode [G60 pp.3–4, p.13].
   - Automation, uncertainty and pulse-height spectrum: not found.
10. **Other relevant features.**
    - HTML report with verbal grades [XON p.16; G60 p.11].
    - Up to 4 comparison slots, raised to 8 in 6.2.5.
    - Test modes: playback, recording, loopback, digital I/O, external device, and asynchronous CD or MP3 [G60 pp.3–4].
    - ASIO diagnostics; IPP benchmark.

## D. Automation and data formats

- **Native format.** .SAV, holding the report and spectra; its format is not documented [G60 p.11].
- **Export.** HTML report, PNG graphs, .txt results (6.4.2), and WAV.
- **Scripting.** Not found.

---

# Pages I did not get to

**SpectraPLUS.**
- Site pages: Screenshots, Videos, Testimonials, Links, ContactInfo, OrderForm and its PDF, the EULA and warranty text, Download_SC.htm, and the RT and DT option and spec pages.
- PDFs: the SpectraDAQ-200 datasheet and user manual, and the technical-article PDFs.
- Help: about 65 of the 132 downloaded topics, including the COM control functions, filtering, the spectrogram and 3-D options, the phase view, cSEL, DTMF and the phase scope. The middle of the change log was only skimmed.

**Multi-Instrument.**
- The brochure PDF; vtDAQ-and-vtDAO-Interfaces.pdf; Signal-Processing-and-Analysis-APIs.pdf; the application notes on IMD, THD and sound-card reports; the site FAQ.html; and the downloads list beyond its links.
- Manual pages not read: 14–28, 30–44, 61–97, 102–106, 109–114, 122–132, 150–177 and 183–238, except where cited above.
- Also not read in the manual: 251–271, 300–352 (except 324, 333 and 353), 359–437 (except 438), 454–509 (except 464 and 466), and 512–514.
- Automation PDF pages 5–31 and 33–39.

**Smaart.**
- The online v9 user-guide articles (downloaded, not read) and the RT, LE and SPL release notes.
- The Suite Quickstart PDF (downloaded, not read); the perpetual and subscription licensing guides; the deactivation guide; the edition-comparison chart images; the product pages; and the Data Modeler page.
- The licensing-terms page; the web-viewer and client-window articles; and the API SDK.
- Most of the LE guide, the SPL guide and the v8 guide beyond the pages cited.

**RightMark.**
- The Russian manuals, the Creative methodology PDFs and ZIPs, the Russian news archive and product page, the RM 3DSound pages, forum.rightmark.org, and Liadov's PDF on audio measurement basics.
- I did not run the installer and did not look for a PRO purchase page in the Internet Archive.