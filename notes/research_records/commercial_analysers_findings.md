## Survey of four sound-card measurement programs, read on 7 December 2026

All four programs were surveyed. The facts below come from each maker's own pages, help files and manuals, and each one is cited to its page or section. My own conclusions are marked "(inference)", and anything I could not confirm at the maker's source is marked "(unverified)".

**How the pages were read.**
- **SpectraPLUS-SC and RightMark.** I fetched these pages raw and extracted the text.
- **Virtins.** Most pages were fetched raw. The home page was read through a summarising fetch.
- **Rational Acoustics (Smaart).** www.rationalacoustics.com refuses direct fetches (HTTP 403), so I read those pages through a summarising fetch. I confirmed the Smaart prices against an Internet Archive capture of the pricing page dated 18 Feb 2026.
- **PDF manuals.** I rendered the cited pages to PNG and read the images; text extraction was used only to find pages. The PDFs are saved under sources/parity/{rmaa,multi-instrument,smaart}\. Other agents' folders also sit under parity_sources\. My working files are in (working files, not kept)/ and in the scratchpad's web\ folder, under the prefixes sp_, vt_, rmaa_ and ra_.

---

# 1. SpectraPLUS-SC (Pioneer Hill Software)

These short source keys are used in the citations below.
- **[SP-home]** https://www.spectraplus.com/ (home page)
- **[SP-new]** /WhatsNew.htm
- **[SP-opt]** /ProductOptionsSC.htm
- **[SP-cmp]** /FeaturesAndSpecifications.htm
- **[SP-spec]** /FeaturesAndSpecifications_SC.htm
- **[SP-price]** /PricingInfo.htm
- **[SP-dl]** /Downloads.htm
- **[SP-hw]** /Hardware.htm
- **[SP-faq]** /FAQ.htm
- **[SP-log]** /Downloads/SpectraPLUS_SC_ChangeLog.txt
- **[H:page]** the HTML help at https://www.spectraplus.com/SC_help/ (for example H:zru2po.htm), cited by help-topic title

## A. Identity and licence

- **Maker.** Pioneer Hill Software LLC, 342 Lavender Meadows Dr., Sequim, WA 98382, USA (footer of every site page).
- **Version.**
  - The Downloads page lists "SpectraPLUS-SC (v5.3.3.5)", 22.8 MB [SP-dl].
  - The change log's last entry reads "6/4/26 – SpectraPLUS-SC version 5.3.3.5B – release", with no change text [SP-log]. I read the date as 4 June 2026 (US date format, inference).
  - Recent entries in the change log:
    - 5.3.3.4, 1/20/26: "Fixed crash due to Microsoft Update KB5077181".
    - 5.3.3.5, 2/12/26.
    - 5.3.3.5A, 2/23/26.
  - The home page carries a February 2026 note to install 5.3.3.5 or newer to avoid that crash with the SpectraDAQ-200v2 [SP-home].
  - Version history milestones:
    - 5.0.00 was released 4/10/06.
    - The name changed to SpectraPLUS-SC in 5.0.27.6 (8/7/12).
    - The 5.1 change list (10/22/12) added ASIO support and a new COM API [SP-log].
- **Editions and prices** (US pricing, "subject to change without notice") [SP-price]:
  - SC-A, base analyser with no options: $495.
  - SC-B, base plus any 3 options: $695.
  - SC-C, base plus any 6 options: $995.
  - SC-D, base plus all 10 options: $1295.
  - Individual options: $200 each.
  - Licence keys: the software key is free, a USB hardware key is $69, and a licence key held on the SpectraDAQ-200 is free.
  - Hardware: SpectraDAQ-200 $595, iSEMcon EMM-13D082-CCP microphone $249, Digiducer 333D01 $899, iSEMcon SC-1 calibrator $299.
  - Sister products: SpectraPLUS-RT costs $279 (RT-A) or $579 (RT-B), with options at $150. SpectraPLUS-DT costs $995 to $2995, with options at $400 [SP-price].
- **What the base and the ten options contain** [SP-opt]:
  - **Base.** Single-channel operation, real-time mode, spectrum, time-series and phase displays, FFT sizes to 32,768 points, 1/1 and 1/3-octave, triggering, markers, overlays, averaging, peak hold, decimation, mic compensation, and A, B, C weighting.
  - /01 dual-channel processing.
  - /02 recording and post-processing.
  - /03 signal generator.
  - /04 spectrogram.
  - /05 3-D surface.
  - /06 distortion analysis.
  - /07 high resolution: 24-bit sampling, rates above 48 kHz, FFT sizes to 1,048,576 points, and octave bands to 1/96.
  - /08 advanced scaling and calibration.
  - /09 acoustic tools.
  - /10 automation tools.
- **Trial.** "Please feel free to download either edition and use it for 30 days. This is the real thing – not a cut down demonstration version" [SP-dl]. The download "includes all options for the 30 day evaluation period" [SP-opt].
- **Licensing and source.** The program is closed and copy-protected by a software key (site code plus authorisation key), a USB or parallel hardware key, a network hardware key, or a licence held on the SpectraDAQ-200 [H:1289_j3.htm "Licensing"; SP-faq]. An end-user licence agreement is linked from the Downloads page.

## B. Software stack and audio input

- **Implementation language.** Not stated. The help pages are made with HelpScribble 7.8.7, and the automation layer is a COM type library and DLL (SPAxnCOMwrapSC.tlb/.dll) [H:com_api_init.htm]. That suggests a native Windows program (inference).
- **Operating systems.** "Win 10, Win11 (both 32 and 64 bit versions supported)", 1 GB RAM, 40 MB of disk [SP-dl]. The help topic "System Requirements" is out of date (150 MHz Pentium, 128 MB) [H:system_requirements.htm].
- **Windows audio interfaces.** "Sound card driver modes supported: ASIO or Multimedia Extension (MME)" [SP-spec]. The "Device Options" help page describes MME, which "converts the physical sampling rate … In some cases this sampling rate conversion can introduce spectral artifacts", and ASIO. It also notes that in ASIO mode "the signal generator cannot be started and stopped independently of the main analyzer" [H:device_options.htm]. ASIO support for cards with more than one channel pair arrived in 5.2.0.18c (12/1/17) [SP-log]. WASAPI, DirectSound and kernel streaming are not documented.
- **Sample rates.** Any rate the hardware supports ("192 kHz cards are widely available"), with the span up to half the sampling rate and decimation up to 50:1 [SP-spec]. The comparison chart gives a 200 kHz maximum, hardware dependent [SP-cmp]. You can type any rate and the program tries it [H:sampling_rate.htm]. Rates above 48 kHz need option /07 [SP-opt].
- **Bit depths.** 8, 16 or 24 bit, hardware dependent [SP-spec]; 24 bit needs option /07 [SP-opt]. Post-processing of 32-bit floating-point WAV files was added in 5.3.0.15A (2/28/22) [SP-log].
- **Channels.** Two at most [SP-spec, SP-cmp]. A Run Control option starts every open copy of the program together, "to increase the channel capacity", provided each copy uses a different input device [H:runcontrol.htm].
- **Other acquisition hardware.**
  - SpectraDAQ-200 (v2). The site lists 24-bit/192 kHz, two channels, IEPE at 4 mA, fixed ranges of ±10 V, 2.5 V, 625 mV and 156 mV, THD < 0.002 %, noise floor < −110 dBVrms, and USB 3.0 [SP-hw].
  - Digiducer 333D01, a USB accelerometer whose embedded calibration the program reads [SP-hw, H:calibration.htm].
  - Data Translation modules are supported only in the SpectraPLUS-DT edition [SP-cmp].
- **Lost buffers and gaps.** Dropout detection is not documented. The help says that in real-time mode the computer "may not be able to perform an FFT on the current data block … In this case, there will be gaps in the processed data. To perform gap free analysis, simply record the audio segment and analyze the data using the post-processing mode" [H:zru2po.htm "Real-Time Mode"]. That describes analysis gaps, not acquisition dropouts. Post-processing gives "no gaps in the processed data" [H:aviats.htm]. Overload (clipping) detection can flag or exclude blocks [H:1289_i6.htm], and the COM call GetOverloadCount reports it [H:com_api_readdata.htm]. The recorder warns that Windows "cannot guarantee immediate access to system resources" [H:recorder_mode.htm].

## C. Features

1. **Oscilloscope with trigger, and measurements on the trace.** Yes. The Time Series view "is similar to an oscilloscope display" and shows the last 60 seconds in real-time mode [H:time_series_view.htm]. Triggering offers level or edge detection, polarity, threshold in calibrated units, pre- or post-delay, re-arm, stop or continue modes, and accept or reject of each trigger [H:triggering.htm]. Right-click menus compute RMS, max, min and peak-to-peak, crest factor, the Hilbert envelope and Schroeder integration [H:1289_k5.htm]. Frequency on the trace comes from the Peak Frequency utility, which uses Gaussian interpolation when the Gaussian window is chosen [H:1289_hz.htm, H:smoothing_windows.htm].
2. **Spectrum, octave bands, zoom and spectrogram.**
   - Averaged FFT with a choice of windows: yes. FFT sizes run from 32 to 1,048,576 points. Twelve windows are offered: Bartlett, Blackman, Exponential, Flat Top, Force, Gaussian, Hamming, Hanning, Kaiser, Parzen, Triangular, Uniform. Averaging can be exponential, linear or vector, or follow sound-level-meter speeds [SP-spec, H:smoothing_windows.htm, H:averaging_block_size.htm].
   - Fractional-octave bands: yes, 1/1, 1/3, 1/6, 1/9, 1/12, 1/24, 1/48 and 1/96 octave (beyond 1/3 needs option /07). The bands are derived from the FFT [SP-spec, H:5rgv_2u.htm].
   - Zoom FFT: partly. Decimation up to 50:1, with an optional low-pass filter, and "Video Zoom" of the display are offered [SP-spec, H:decimation_ratio.htm]. A true zoom FFT is not documented.
   - Spectrogram and 3-D surface: yes, options /04 and /05 [SP-opt].
3. **Counter, voltmeter and sound level meter.**
   - Frequency counter: partly, through the Peak Frequency utility [H:1289_hz.htm].
   - True-RMS voltmeter: partly. The Total Power utility gives RMS level, and calibration can be in V, mV, dBV, dBu and other units [H:1289_i1.htm, H:calibration.htm].
   - Sound level meter: partly. Weighting is Flat, A, B or C; Z is not named, but "Flat is equivalent to no weighting" [H:standard_frequency_weighting.htm]. A sound-level-meter averaging mode offers Fast, Medium and Slow [H:averaging_block_size.htm]. An Leq utility gives LeqT, Leq, Lsel, Lpk, Lmax, Lmin, L10, L50 and L90 [H:hs865.htm].
4. **Signal generator** (option /03). Waveforms: white and pink noise, noise burst, 1 kHz tone, multiple tones (up to 10, each with level and phase), tone burst, IMD test tones, frequency sweep (linear or log, jump-back or sweep-back, single shot), frequency step (linear or fractional-octave, with a dwell time), level sweep, sawtooth, triangle, pulse, square, user WAV file, DTMF and digital zero [H:signal_generator.htm and the sub-topics]. Dithering is TPDF at 1 LSB peak-to-peak and "is applied to all signal types" [H:1289_l5.htm]. Maximum-length sequences, modulation, tones locked to an FFT bin and the J-test are not documented.
5. **Distortion measurements** (option /06).
   - THD and THD+N: yes, by searching the whole spectrum for the peak [H:total_harmonic_distortion.htm].
   - SNR, SINAD and noise figure: yes [H:2hqgyk0.htm, H:crqit_.htm, H:11sgxbe.htm].
   - IMD: yes. It uses the two strongest tones; the example given is 250 Hz plus 8020 Hz at 4:1 [H:1289_i2.htm].
   - THD+N against frequency: yes, a stepped-sine utility that takes 1 to 2 s per step and accepts a limit file [H:hs745.htm].
   - ENOB, AES17-style dynamic range, distortion against level, crosstalk, multitone TD+N, and the DIN, CCIF, DFD, MD and DIM variants: not documented.
6. **Frequency and impulse response.**
   - Transfer function against a reference channel with coherence: yes, as a real or complex transfer function, with cross-spectrum, coherence, cross-channel delay and a Delay Finder based on cross-correlation (option /01) [H:1289_kz.htm, H:delay_finder.htm, H:transfer_functions.htm].
   - Stepped-sine response: yes, using Frequency Step plus peak hold [H:hs515.htm].
   - Response to noise: yes [H:transfer_functions.htm].
   - Impulse response: partly, by an inverse FFT from the right-click menu [H:1289_k5.htm].
   - Smoothing: "Smooth Spectrum N" averages N adjacent bins, which is not fractional-octave smoothing [H:1289_k5.htm].
   - Decay views: yes, in the RT-60 decay and 3-D decay plots [H:2ajq3hp.htm].
   - Loopback calibration of the card: partly. You measure the card's response and save it as a mic-compensation file [H:measurement_accuracy.htm].
   - Log-sweep impulse response, maximum-length sequences, minimum phase, group delay and clock-drift correction: not documented.
7. **Impedance and components.** Impedance with a reference resistor: yes, as an application note using a two-channel transfer function, calibrated on a 10 Ω resistor, with a 1 kΩ resistor in the circuit [H:impedance_measurements.htm]. Component values (L, C, Q, D) and Thiele–Small parameters: not documented. The "Bandwidth and Q Factor" menu item gives the Q of a spectral peak, not of a component.
8. **Acoustics.**
   - Microphone correction: yes, a tab-delimited .MIC file of up to 32,768 points with cubic-spline interpolation [H:microphone_compensation.htm].
   - SPL calibration: yes, by an external reference such as a 94 dB calibrator, or from transducer sensitivity when the SpectraDAQ-200 is used [H:calibration.htm, SP-faq].
   - Room parameters: partly. RT-60 runs RT-10 to RT-60 with extrapolation from RT-10, RT-20 or RT-30 (default RT-20), offers Average or Schroeder smoothing, covers 1/3-octave bands from 80 Hz to 20 kHz, and has 10 ms resolution (option /09) [H:2ajq3hp.htm]. C50, D50, EDT and STI are not documented.
   - Equaliser setting: partly, as a 1/3-octave room-response application note [H:acoustic_response_of_a_room.htm].
   - Directivity: not documented.
   - A sound power utility (ISO 3744/3746) appears in the What's New list next to DT items but is absent from the SC help (unverified for SC) [SP-new].
9. **Calibration, files and automation.**
   - Physical units: yes, including Pa in air or water, psi, acceleration, velocity, displacement and force [SP-spec].
   - Recording and offline analysis: yes. Recorder and post-processing modes (option /02) record to hard disk and roll over automatically at the 2 GB WAV limit [H:file_options.htm, H:recorder_mode.htm].
   - Export and import: yes [D below].
   - Automation: yes, through macros, DDE and a COM API (option /10) [D below].
   - Simulated input: partly. "Save Signal To Wave File" writes generator output to a WAV file for post-processing [H:1289_l1.htm].
   - Uncertainty estimates and pulse-height spectrum: not documented. The closest feature, "Export Peak Values", writes the time, peak, RMS and 1-s SEL of each event [H:1289_k5.htm].
10. **Other relevant features.**
    - Data logging with thresholds [H:data_logging.htm].
    - Alerts that can set SpectraDAQ-200 digital outputs [H:hs432.htm].
    - Up to 12 overlays plus composite overlays (average or difference) [H:1289_k3.htm].
    - Cumulative sound exposure level (cSEL) for underwater work [H:hs867.htm, SP-new].
    - Stereo phase scope and DTMF decoding [H:hs947.htm, H:1289_k5.htm].
    - Cepstrum [H:1289_k5.htm].
    - Impact-hammer windows [H:smoothing_windows.htm].
    - Conversion between acceleration, velocity and displacement [SP-opt].
    - Order analysis and tachometer support exist only in the DT edition [SP-cmp].

## D. Automation and data formats

- **Native and documented formats.** The native format is WAV. Calibration data, a time stamp and user metadata can be embedded in it [H:file_options.htm].
- **Undocumented formats.** No layout is published for the embedded WAV calibration and metadata chunks or for the configuration files.
- **Documented text formats.** Overlay (.OVL) and mic (.MIC) files are documented two-column ASCII [H:1289_k3.htm]. Multitone settings are saved as ".tones" INI-type files [H:1289_l5.htm].
- **Export.** WAV data can be exported as ASCII integer or float, or as binary 8, 16 or 32-bit integer or 32-bit float [H:exporting_files.htm]. Spectra can be written as text, and plots as bitmaps [H:1289_k5.htm].
- **Import.** The same ASCII and binary forms can be imported to WAV, with header skipping and rescaling [H:importing_files.htm].
- **Automation interfaces.**
  - **COM API** (SPAxnCOMwrapSC). It exposes many read functions, for example GetSpectrum, GetTHD, GetSNR, GetSINAD, GetLeqValues, GetTimeSeriesFromFile and GetOverloadCount [H:com_api_init.htm, H:com_api_readdata.htm]. It has served both 32 and 64-bit clients since 5.3.1.2 (5/31/23) [SP-log].
  - **DDE**, with server "Specplus" and topic "Data", and roughly 160 commands [H:12894m3.htm, H:dde_commands.htm].
  - **Macro language.** It offers Send, Output, Wait, Loop, GoTo and Return, with files up to 32 KB. A macro file passed on the command line starts automatically [H:macro_command_processor.htm].
- **Sample code.** Automation samples are offered for Excel, Visual Basic, C++ and .NET [SP-dl].

---

# 2. Multi-Instrument (Virtins Technology)

These short source keys are used in the citations below.
- **[VT-home]** https://www.virtins.com/ (home page)
- **[VT-mi]** /multi-instrument.html, including the licence-level table
- **[VT-store]** /store.html
- **[VT-upg]** /upgrade.html
- **[VT-about]** /about.html
- **[MI-man p.N]** Multi-Instrument 3.9.17 Manual, https://www.virtins.com/documents/Multi-Instrument-Manual.pdf (517 pages; the PDF metadata gives a creation date of 2 Aug 2026; the printed page numbers equal the PDF page numbers)
- **[MI-auto p.N]** Multi-Instrument Automation Server Interfaces version 1.13, https://www.virtins.com/Multi-Instrument-Automation-Server-Interfaces.pdf (39 pages)

## A. Identity and licence

- **Maker.** Virtins Technology, 6 Tao Ching Road #03-12, Singapore 618723, established 2004 [VT-about]. Payments go to OCBC Bank, Singapore [VT-store].
- **Version.** 3.9.17 [VT-home, MI-man title page]. The upgrade page is headed "Upgrade to Multi-Instrument 3.9.17 to Get the New VT DSO Hardware Driver (July 23, 2026)". Earlier versions on that page:

  | Version | Date |
  |---|---|
  | 3.9 | Apr. 22, 2020 |
  | 3.8 | Aug. 31, 2018 |
  | 3.0 | Nov. 28, 2007 |

  [VT-upg]
- **Editions and prices** (licence-level table) [VT-mi]:

  | Licence level | Price |
  |---|---|
  | Sound Card Oscilloscope | US$39.95 |
  | Sound Card Spectrum Analyzer | US$59.95 |
  | Sound Card Signal Generator | US$39.95 |
  | Multi-Instrument Lite | US$79.95 |
  | Multi-Instrument Standard | US$129.95 |
  | Multi-Instrument Pro | US$229.95 |

  - **Add-on modules**, US$99.95 each: Spectrum 3D Plot, Data Logger, LCR Meter, Device Test Plan, Vibrometer, and Dedicated Hardware Support (which covers RTX6001 remote control).
  - The add-ons run only with Lite, Standard or Pro, and the Vibrometer only with Standard or Pro.
  - The "Full Package" is Pro plus all add-ons. Its price is not in the page HTML, which uses a PayPal cart widget (unverified).
- **Licence terms.** "The software license is perpetual, with no annual fees. Software upgrades are free for life for the same license level" [VT-mi]. Licences are activated by a softkey locked to the computer, by Virtins hardware, or by an optional USB hardkey [VT-mi, VT-store].
- **Trial.** "21-day fully functional free trial". The store adds: "There is no functional difference between the trial version and the registered version, except that the trial version is only authorized for temporary use for 21 days" [VT-home, VT-mi, VT-store].
- **Source.** Closed. The program is licence-key protected and can be rebranded for OEM customers "through configuration" [MI-man p.511].

## B. Software stack and audio input

- **Implementation language.** Not stated. It is an ActiveX/COM automation server (MI.exe) with a Scins.cfg configuration file [MI-auto p.32], which suggests a native Windows program (inference).
- **Operating systems.** "Microsoft Windows XP or greater. Both 32-bit and 64-bit Windows are supported" [MI-man p.29]. The product page says "Windows XP/VISTA/7/8/10/11, 32 or 64 bit, screen resolution 1024x600 or higher" [VT-mi]. The program's interface is available in 11 languages [MI-man p.47].
- **Windows audio interfaces.**
  - Only "Sound Cards with MME driver" and "Sound Cards with ASIO driver" are supported [MI-man p.116 §2.6.2.6.1].
  - ASIO and MME are mutually exclusive per card, and with ASIO one DLL serves both ADC and DAC [MI-man p.116].
  - ASIO requires the Pro licence; MME is available at every level [VT-mi table].
  - The manual recommends ASIO "to avoid the possible Sampling Rate Conversion (SRC) performed automatically by Sound Card MME driver" [MI-man p.277].
  - WASAPI, DirectSound and kernel streaming do not appear anywhere in the manual (I searched the full text).
- **Sample rates, bit depths and channels.** Selectable sampling frequency "up to 768kHz", resolution of 8, 16, 24 or 32 bits plus 32-bit float, and one or two channels, all sound-card dependent [MI-man p.45 §1.5.1, p.49 §1.5.3]. There are two logical ADC channels (A, B) and two DAC channels [MI-man p.98, p.101]. Running several program instances allows more cards or channels at once [MI-man p.515 FAQ 5].
- **Other acquisition hardware.**
  - NI DAQmx cards; Virtins VT DSO (H1, F1, H2, H3) and VT DAQ 1 and 2 [MI-man p.116].
  - User-written "My DAQ Device" DLLs following the vtDAQ/vtDAO specification [MI-man p.115, p.117].
  - The RTX6001 analyser through an add-on [MI-man p.29].
- **Lost buffers and gaps.** Yes, in Record mode. "When the recorded data are continuous, the DAQ progress bar … will be filled with green color. Once a discontinuity is detected, red color will be used instead" [MI-man p.178 §2.12 "Record Mode"]. A separate "Discontinuity" measurement on the waveform is aimed at "detection of digital audio dropouts and speaker rub & buzz" and requires Pro [MI-man pp.146–148 §2.6.2.8.3.3; VT-mi table].

## C. Features

In this section, "Pro" or "Standard" means the item needs at least that licence level, according to [VT-mi].

1. **Oscilloscope with trigger, and measurements on the trace.** Yes.
   - Trigger: Auto, Normal, Single and Slow modes; rising, falling or both edges; level or amount of change; pre- and post-trigger of 0–100 %; frequency rejection [MI-man p.45 §1.5.1].
   - Measurements per sweep: Maximum, Minimum, Mean, RMS, Skewness and Kurtosis [MI-man p.46].
   - Frequency: from the multimeter's frequency counter (Lite and above).
   - Peak-to-peak and crest factor: these are documented only in the Vibrometer add-on, for acceleration, velocity and displacement [MI-man p.51 §1.5.4].
2. **Spectrum, octave bands, zoom and spectrogram.**
   - FFT size: 128 to 4,194,304 points [MI-man p.48]. Sizes above 32768 need Pro; the web table prints the upper limit as "65536~4194034".
   - Windows: "69 window functions" [MI-man p.48].
   - Averaging: segment overlap of 0–99.9 % plus inter-frame linear or exponential averaging, peak hold, and cross-power-spectrum vector averaging [MI-man pp.48–49].
   - Fractional-octave bands: 1/1, 1/3, 1/6, 1/12, 1/24, 1/48 and 1/96 [MI-man p.47].
   - Zoom FFT: not documented. Peak frequency is read with "sub-FFT-bin-size accuracy" [MI-man p.48].
   - Waterfall and spectrogram: yes, short-time FFT or cumulative spectral decay, in the Spectrum 3D Plot add-on [MI-man pp.52–53].
3. **Counter, voltmeter and sound level meter.** Yes.
   - The multimeter shows RMS in Vrms, dBV or dBu, and SPL in dB, dB(A), dB(Z) or dB(C) (Standard and above).
   - It also has a frequency counter (Lite and above), RPM, counter, duty cycle, F/V conversion and pulse width.
   - It reports jitter statistics (Pro) [MI-man p.51 §1.5.4; VT-mi].
   - Fast and Slow time weighting is not documented in the pages I read.
4. **Signal generator.**
   - Waveforms: sine, rectangle, triangle, sawtooth, and white and pink noise.
   - Multitones: up to 200 tones per channel, with automatic alignment "to FFT bands or fractional octave bands". FFT-band alignment gives periodic white, pink or arbitrary-spectrum noise [MI-man p.50 §1.5.3 item 4, p.324 §4.3.1.8.2.1].
   - Arbitrary waveforms from .wfl and bit-perfect .bpl libraries [MI-man p.50].
   - Maximum-length sequences of length 127 to 16,777,215 [MI-man p.50].
   - DTMF, musical scale, unit impulse and unit step [MI-man TOC §4.3.1.10–13].
   - Sweeps: linear or log frequency and amplitude sweeps, with a reverse sweep [MI-man p.50].
   - Bursts: masks of normal, locked-phase or window-shaped type, with an on/off amplitude ratio [MI-man p.51].
   - Modulation: AM, FM and PM, plus fade in and out [MI-man p.51].
   - Tones locked to an FFT bin: yes. There is a table of recommended "N × [Sampling Frequency]/[FFT Size]" frequencies, and a "No Spectral Leakage" option in the Device Test Plan [MI-man pp.273–274, p.438 §8.2.7].
   - J-test: yes, as a bit-perfect library file [MI-man p.333 §4.3.1.9.2.1].
   - Generator dither: not documented.
5. **Distortion and noise measurements.** Yes, at the Sound Card Spectrum Analyzer level and above unless noted.
   - THD, THD+N, SINAD, SNR, noise level and ENOB = (SINAD − 1.76)/6.02 [MI-man p.273 §3.3.2.8.3.1].
   - An optional AES17-2015 one-octave notch for the fundamental, disabled automatically above 1100 Hz [MI-man p.275].
   - IMD types: SMPTE/DIN (sidebands fH±fL and fH±2fL, "also called Modulation IMD (MOD)"), CCIF2 and CCIF3 ("also called Difference Frequency Distortion (DFD)"), and DIM [MI-man pp.278–279 §3.3.2.8.3.2, §3.3.2.8.3.11].
   - Multitone TD+N [MI-man p.289 §3.3.2.8.3.7.1].
   - SFDR [MI-man p.289].
   - Harmonics with phase [MI-man p.48].
   - Crosstalk A→B and B→A [MI-man §3.3.2.8.3.4].
   - Device Test Plan stepped measurements: THD+N, THD and SNR against frequency; THD and THD+N against level and power; SMPTE IMD against level; crosstalk against frequency [MI-man pp.448–452 §8.8.3–8.8.6].
   - An AES17-style dynamic-range test at −60 dBFS is not documented as a named measurement.
6. **Frequency and impulse response.**
   - Transfer function against a reference channel, with coherence: yes, with Channel B as reference and Channel A as response (Pro) [MI-man p.239 §3.2.6].
   - Impulse response: from the transfer function by inverse FFT, using chirp, white noise or multitone stimulus [MI-man p.249 §3.2.7]. Circular cross-correlation with a maximum-length sequence is also offered [MI-man §3.2.4].
   - Stepped-sine response: in the Device Test Plan [MI-man p.447 §8.8.1].
   - Non-coherence and total non-coherent distortion + noise (TNCD) [MI-man §3.2.5.10].
   - Smoothing by moving average, linear or octave [MI-man p.49].
   - Decay views: cumulative spectral decay in the 3D Plot add-on, and a Schroeder integration curve as a derived data curve (Pro) [VT-mi table].
   - Correction of the two input channels: a gain and phase compensation file corrects differences between the two input channels [MI-man p.239].
   - Generator latency: there is a "Latency for Synchronized Output/Input" calibration [MI-man p.108 §2.6.2.3.7].
   - Minimum phase, group delay and clock-drift correction: not documented. When ADC and DAC clocks differ, the manual recommends a Kaiser 6 window and allows zero padding [MI-man p.274].
7. **Impedance and components.**
   - Impedance with a reference resistor: yes. An impedance-analyser mode in the transfer-function view uses a reference resistor Rr (Pro) [MI-man p.244 §3.2.6.10].
   - Component values: the LCR Meter add-on measures inductance, capacitance, resistance or impedance using a series or parallel reference resistor and calibration of the card's input impedance [MI-man p.54 §1.5.8, p.464]. Q and D are not documented (searched).
   - Thiele–Small parameters: not documented.
8. **Acoustics.**
   - Microphone correction: yes, through a frequency compensation file (*.fcf) [MI-man p.49].
   - SPL calibration: yes, by the "0dB Reference Vr" procedure with a sound level meter or calibrator, and a 20 µPa or 1 µPa standard reference [MI-man p.107 §2.6.2.3.5].
   - Room parameters (Pro): EDT, T20 and T30 "calculated automatically according to ISO3382", plus C50, C80, D50 and centre time Ts, in 1/1 or 1/3-octave bands [MI-man pp.133–136].
   - Speech intelligibility (Pro): STI derived indirectly from the impulse response, with male and female weightings, and %ALcons [MI-man pp.142–143, p.146]. The manual cites "IEC 60286-16:2011", which appears to be a misprint for IEC 60268-16 (inference). Deriving STI from directly measured modulation transfer functions is "not directly supported" [MI-man p.143].
   - Equaliser design and directivity: not documented.
9. **Calibration, files and automation.**
   - Physical units: yes, through input calibration, sensor sensitivity and engineering units [MI-man p.45, §2.6.2.3].
   - Recording to disk: Record mode writes WAV files continuously (Standard and above) [MI-man p.178].
   - Offline analysis: WAV or TXT files, with long WAV files loaded frame by frame [MI-man p.46, p.515].
   - Export and import: yes [D below].
   - Automation: yes [D below].
   - Simulated input: yes. Software loopback modes route the generator to the inputs, which the manual calls a "simulation mode" [MI-man §4.10, p.230 (read as text only)].
   - Uncertainty estimates and pulse-height spectrum: not documented.
10. **Other relevant features.**
    - Device Test Plan with "Automated Audio Parameter Test" grading (Excellent to Very Poor) [MI-man p.452].
    - Pass/fail limit test [MI-man p.448].
    - Reference curves with HH, H, L and LL limits [MI-man p.46].
    - Data logger: 254 derived data points plus 16 user-defined, up to 8 windows of 8 traces, text logs with a configurable maximum of 32,767 lines per file [MI-man p.52].
    - Derived-data-point viewer with alarms (Pro).
    - Order tracking through a tachometer or RPM reference [MI-man p.48, p.275].
    - Wow and flutter (Full Package).
    - Loudness, sharpness, articulation index, noise rating and noise criterion, GedLee metric, and sound intensity (Full Package) [MI-man p.48; VT-mi].
    - Shock response spectrum, step response, echo and damping ratio [MI-man p.46, p.56].
    - AM, FM and PM demodulation; equivalent-time sampling; persistence display [MI-man pp.46–47].

## D. Automation and data formats

- **Native format.** WAV; notes persist in the file [MI-man p.115].
- **Documented text format.** TXT exports have documented ";"-prefixed header lines (sampling frequency, bit resolution, channels, full-scale voltage, sensor sensitivity) followed by number, time and value columns [MI-man p.353]. Text can also be imported.
- **Other files.**
  - Panel settings (.psf), Device Test Plans (.dtp), frequency compensation (.fcf), frequency response (.frf), tone configurations (.tcf), waveform libraries (.wfl) and bit-perfect libraries (.bpl) [MI-man p.49, p.50, p.279, pp.330–333]. The library formats are described on pp.330–333, of which I viewed p.333.
  - Graphs export as BMP [MI-man p.46].
- **ActiveX automation server.** Version 1.13 of the interface defines 47 functions, for example SetSignalGeneratorParameters, SetDAQParameters, StartDAQ, Record, GetDDP, LoadFile, OscilloscopeExport and SpectrumAnalyzerExport [MI-auto p.2]. Sample clients are provided in Visual Basic 6.0, Visual C++ 6.0, Visual C# 2012 and Python 3.7.3 [MI-auto p.4, MI-man p.511]. The server is registered with "MI /regserver" [MI-auto p.32].
- **Device Test Plan scripting.** The manual says "Supports 30 instructions", with variables [MI-man p.53]; the web table says "27 Instructions" [VT-mi].
- **Driver and DSP interfaces.** vtDAQ/vtDAO DLL interfaces have samples in C++, C# and LabVIEW, and there is a vtSPA signal-processing API [MI-man p.511].
- **Not read.** The brochure PDF was downloaded but not read.

---

# 3. Smaart v9 (Rational Acoustics)

These short source keys are used in the citations below.
- **[RA-price]** https://www.rationalacoustics.com/pages/smaart-v9-pricing (summarising fetch, plus the Internet Archive capture 20260218183550 read raw)
- **[RA-cmp]** /pages/smaart-edition-comparison
- **[RA-demo]** /pages/demo-main-page
- **[RA-eula]** /pages/smaart-end-user-license-agreement
- **[KB-doc]** support.rationalacoustics.com/support/solutions/articles/150000070760 (Smaart Platform Documentation)
- **[KB-new]** …/150000181439 (What's New in Smaart)
- **[KB-rel]** …/150000069197 (Smaart Suite Release Notes)
- **[KB-int]** …/150000070344 (Third Party Integrations)
- **[KB-pol]** …/150000221845 (Support Policy)
- **[KB-req]** …/150000092628 (Minimum System Requirements)
- **[KB-api]** …/150000092223 (Tips for Using Smaart's API)
- **[LE p.N]** Smaart_LE_v9.1_User_Guide.pdf (Release 9.1, 112 pages)
- **[WN p.N]** Whats_New_in_Smaart_v9.pdf (23 pages, 2022)
- **[R92]** Smaart9.2ReleaseOverview.pdf (6 Sep 2023)
- **[SPL p.N]** SmaartSPLv9UserGuide.pdf (Release 9.1)
- **[V8 p.N]** Smaart-v8-User-Guide.pdf, Release 8.5 (cited by printed page; PDF page = printed + 17). There is no v9 Suite or RT guide: [KB-doc] lists them as "Coming Soon". [WN p.20] says the IR and SPL mode updates "are documented in the v8.5 Smaart User Manual".

All downloads came from https://downloads.rationalacoustics.com/documentation/…

## A. Identity and licence

- **Maker.** "Rational Acoustics LLC, a Connecticut Limited Liability Company"; the agreement is governed by Connecticut law [RA-eula]. The street address, 32 Crabtree Lane, Woodstock, CT 06281, appears only in third-party listings such as an AES directory entry (unverified at the maker's site).
- **Version.** The Suite release notes run to 9.6.4 ("Fixed a bug with the command bar"). That article was "Modified on Thu, 21 May"; 2026 is inferred because 21 May falls on a Thursday in 2026 [KB-rel]. "Smaart 9.6" was released 13 Aug 2025 [KB-new]. v9.2 was released 6 Sep 2023 [R92]. The support policy, "current as of March 3rd, 2026", dates v9 to 2022 [KB-pol].
- **Editions.**
  - Suite has all three modes: Real-Time, Impulse Response and SPL.
  - RT is the dual-channel real-time toolset.
  - LE is a streamlined RT.
  - SPL covers SPL monitoring, logging and reporting [LE p.7].
  - Impulse Response mode is in Suite only, and RT and LE lack multiple SPL meters and logging [RA-cmp].
- **Perpetual prices** (identical on the live page and the 18 Feb 2026 archive capture) [RA-price]:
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
- **Annual subscriptions.** $399, $279 and $159 per year. The live page assigns them to Suite, RT and LE; the archived text shows the three figures without labels.
- **Trial.** 30 days, with demo installers for Suite, LE and SPL. In the demo you cannot save or load a configuration file, the maximum transfer-function reference delay is 50 ms, and SPL logs are limited to 10 minutes. The demo cannot be converted to a full licence [RA-demo].
- **Source.** Closed. The licence agreement forbids decompiling or reverse engineering [RA-eula].

## B. Software stack and audio input

- **Implementation language.** Not stated. v9 rebuilt rendering on DirectX for Windows and Metal for macOS, is 64-bit, and is Apple-silicon compatible [WN p.8].
- **Operating systems.** Windows 10 or later, 64-bit only, not on ARM; macOS 10.14 or later; a 6th-generation Core i5 or Apple silicon; 4 GB RAM; DirectX 12 / WDDM 2.0+ graphics [KB-req, modified "Tue, 25 Aug", 2026 inferred].
- **Windows audio interfaces.**
  - The requirements page says "Sound: ASIO® or WAV/WDM drivers"; macOS uses Core Audio [KB-req].
  - "Windows machines may have ASIO and Wave API devices … the Wave API only supports two input channels per device" [LE p.16].
  - The operating system or driver may limit you to "a single ASIO-based device at once on a Windows computer" [LE p.10].
  - WASAPI and kernel streaming are not documented.
- **Sample rates and bit depths.** Sample rate and bits per sample are global settings [V8 p.59]. Specific values are not listed; 48 and 96 kHz are mentioned [WN p.21].
- **Channels.** "There are no software-imposed limitations on the number of signals or devices" [LE p.10]. Since v9 the generator can drive any output channels [WN p.22], and multichannel WAV playback arrived in 9.3.0 [KB-rel].
- **Other hardware.**
  - Gain tracking and phantom-power control for Roland OctaCapture and Audient EVO interfaces [LE p.55].
  - Network audio such as a Dante Virtual Soundcard [WN p.22; V8 Appendix E].
  - Class-compliant 10EaZy SPL hardware is referred to [SPL p.18].
- **Lost buffers and gaps.** Not documented. What is documented:
  - Overload protection: "three or more consecutive samples with maximum (0 dBFS) amplitude" pause transfer-function updates.
  - Magnitude thresholding and signal-presence detection [LE p.78].
  - MTW+ was created "to remove any data time gaps (gaps between subsequent FFT's)" [WN p.22]; this is analysis continuity, not detection of driver dropouts.
  - A bug fix: "Fixed a bug where Impulse Response measurements might drop out every 5 seconds" [KB-rel].

## C. Features

1. **Oscilloscope with trigger, and measurements on the trace.** No; there is no time-domain scope view. The impulse-response time-domain displays (log, linear, energy-time curve) apply to measured impulse responses only [V8 Ch.9].
2. **Spectrum, octave bands, zoom and spectrogram.**
   - RTA with averaging: yes [V8 Ch.5].
   - Data window: selectable, default Hann; "banded spectrum measurements always use a Hann window" [V8 p.108]. The list of windows is not given in the text I read.
   - Fractional-octave banding: "from 1/3rd to 1/48th octave" plus octave [V8 p.68].
   - Real-time FFT up to 128k [WN p.21].
   - Spectrograph: yes [LE p.32, V8 p.105].
   - Zoom FFT: no.
3. **Counter, voltmeter and sound level meter.**
   - Frequency counter: partly. "Track Peak" shows the magnitude and frequency of the highest data point [V8 p.109].
   - True-RMS voltmeter: no.
   - Sound level meter: yes in Suite and SPL. It offers A, C, C−A and Z weighting [SPL TOC p.13–15]; SPL Fast at 125 ms and Slow at 1 s, Leq from 1 s to 24 h, and Peak [SPL p.16]; NIOSH and OSHA exposure [V8 p.22]. Compliance is not certifiable for the software alone [V8 pp.22–23; SPL pp.17–18 (IEC 61672-1)].
4. **Signal generator.**
   - Pink noise, random or pseudorandom: the pseudorandom form has power-of-two periods up to 512k samples, can be band-limited, or follows the ANSI S3.5 speech spectrum (speech-weighted); levels are relative to 0 dBFS peak [LE p.52; V8 p.41].
   - "Pink Sweep", a logarithmic sweep for impulse-response measurement (Suite IR mode) [V8 pp.41–42].
   - Sine and dual sine [V8 p.42].
   - WAV or AIFF files [V8 p.42].
   - Square, multitone, maximum-length sequence, modulation, bursts and J-test: no. Tones locked to an FFT bin: partly; pseudorandom periods can be matched to the FFT size, and "Drop IR Data Window" sets the sequence length to the FFT size [V8 p.41].
5. **Distortion measurements.** Partly. In v8.5, "Show THD" puts a cursor readout on RTA plots at 1/12 octave or finer, defined as the ratio of the band at the cursor to "the next three harmonic frequencies" [V8 p.109]. Its presence in v9 is not verified. THD+N, SNR, SINAD, ENOB, dynamic range, IMD, TD+N and crosstalk are not available.
6. **Frequency and impulse response.**
   - Dual-channel transfer function with coherence: yes, computed as MTW plus a single FFT, with Live IR and L-IFFT [WN p.21; R92 p.4; LE pp.65–69].
   - Delay finder, tracker and advanced delay finder [LE pp.71–73].
   - Phase as group delay [V8 p.129].
   - Fractional-octave smoothing [LE p.41].
   - Response to noise or music: yes, with magnitude thresholding [LE p.78].
   - Impulse response in Suite: dual-channel transfer-function method with pink sweep or period-matched noise [V8 pp.177–179]. The energy-time curve, Schroeder integration and impulse-response spectrograph are available [V8 Ch.9].
   - Stepped sine and maximum-length sequences: no. The maximum-length sequence is mentioned only to contrast methods [V8 p.177].
   - Minimum phase and clock-drift correction: not documented.
   - Loopback: the reference channel is part of the dual-channel method. "Smaart Loopback" replaced the virtual generator device in 9.3.0 [KB-rel].
7. **Impedance, component values and Thiele–Small parameters.** None are documented.
8. **Acoustics.**
   - Microphone correction files: yes [LE p.79].
   - SPL calibration with a 94, 110 or 114 dB calibrator [LE p.80]. Version 9.6 added a new calibration dialog and SPL compensation offsets [KB-new].
   - ISO 3382 parameters (Suite): EDT, T20 and T30, C35, C50 and C80, plus an All Bands table with STI, ALCons, Bass Ratio, T Mid and T Low [V8 pp.161–166, p.196].
   - STI and STIPA(IR), derived indirectly from the impulse response [V8 pp.172–174].
   - Equaliser work: partly. The LE guide's chapter 7 shows "Setting EQ for a Loudspeaker" by measurement [LE TOC], and target curves are supported.
   - DSP and equaliser modelling: partly. The separate product Smaart Data Modeler gets a "Create DSP Channel from Selected" command [KB-rel]; I did not read its documentation.
   - Directivity: not documented.
9. **Calibration, files and automation.**
   - Physical units: partly, as SPL calibration only.
   - Recording to disk: partly. In IR mode, Record acts as "a simple digital recorder" of the measurement channel, for impulsive stimuli [V8 p.150].
   - Offline analysis: partly. Impulse-response WAV files can be loaded [R92 p.3], and traces can be imported and exported [D below].
   - Automation: yes, through the API and the Timer macro [D below].
   - Simulated input: partly, through Smaart Loopback.
   - Uncertainty estimates and pulse-height spectrum: no.
10. **Other relevant features.**
    - Multiple simultaneous measurement engines [LE p.10].
    - Live and stored spatial averaging [LE pp.76–78].
    - SPL logging with alarms, lollipop markers, PDF reports and a web viewer [SPL pp.33–38].
    - A log checksum (9.6) [KB-new].
    - Target and weighting curves [LE p.19].
    - Timer macro [WN p.23].
    - Third-party integrations [KB-int].

## D. Automation and data formats

- **Native formats.**
  - .srf (spectrum) and .trf (transfer function) [LE p.19].
  - SPL logs as .txt and impulse responses as .wav [R92 p.3].
  - Configuration in SmaartConfig.xml and skins as .xml [LE p.19].
  - No public specification of .srf or .trf was found (unverified).
- **Export.**
  - ASCII, tab-delimited. Spectrum exports contain frequency, magnitude and peak; transfer-function exports contain frequency, magnitude, phase and coherence [LE p.50].
  - The All Bands table can be copied or saved [V8 p.166].
  - From 9.6: Save As, Export as Weighting Curve, Export as Target Curve, and copy to .trf or .srf [KB-new].
- **Import.**
  - Two-column ASCII: frequency in Hz and magnitude in dB, tab-delimited, with ";" and "*" comment lines [LE p.112].
  - The guide contradicts itself on commas. LE p.79 says microphone curves may be "comma- or tab-delimited", while LE p.112 says "CSV … is therefore not supported".
- **API.**
  - Enabled under Options > Preferences > API. Engine data is streamed at a chosen IP address, hostname and port [LE p.55].
  - Discovery is by UDP broadcast, and the example address is 192.168.0.1:26000 [KB-api].
  - Used by the web viewer, the client window and third-party products: Waves TRACT v14.12, Eclipse Audio FIR Designer v3.5 and Designer M v2.6, Lake Controller v7.1.2, and Globcon v1.12.0 [KB-int].
  - "New v9 API SDK available" in 9.0.2 [KB-rel]. I found no public SDK or protocol document (unverified).

---

# 4. RightMark Audio Analyzer (RMAA)

These short source keys are used in the citations below.
- **[RM-news]** http://audio.rightmark.org/, which redirects with a meta refresh to https://audio.rightmark.org/index_new.shtml
- **[RM-dl]** /download.shtml
- **[RM-prod]** /products/rmaa.shtml
- **[RM-arch]** /news_archieve.shtml
- **[RM-rus]** /index_new_rus.shtml
- **[RM-dlrus]** /download_rus.shtml
- **[G60 p.N]** "RMAA 6.0 User's Guide" PDF (14 pages, April 2007)
- **[G55 p.N]** "RMAA 5.5 User's Guide" (a ZIP containing a 16-page PDF, 2005)
- **[XON p.N]** ASUS "Xonar D2/D2X RMAA v6.0.5 Test Guide" v1.2, 13 Sep 2007, hosted on the RMAA download page

## A. Identity and licence

- **Maker.** "The project of iXBT.com, 2000–2007" [G60 p.2 About box]; the site footer reads "© 2001-2014, iXBT.com". The RMAA team is Alexey Lukin, Maxim Liadov and Marat Gilyazetdinov [G60 p.2, p.14]. Russia is inferred from the Russian-language site and the 2007 note that PRO was "available in Russia only yet" [RM-arch] (inference).
- **Version.** "21 July 2018 | RightMark Audio Analyzer 6.4.5", which "added Pro Tools HD/HDX compatibility, that uses Float32LSB ASIO I/O format" [RM-news]. The download is "RMAA 6.4.5", 3.0 MB, dated 21/07/18 [RM-dl].
- **Editions and prices.**
  - Free version: "RMAA 6.4.5 and instruction in English is available for free" [RM-news].
  - RMAA PRO launched on 4 June 2007 at "99.95 EUR/USD". From 6.0.6 (24 Sep 2007) to 6.2.4 (2 Apr and 2 May 2012) it sold at "79.95 EUR" through shareit.com [RM-arch].
  - PRO features: ASIO, ASIO diagnostics, kernel streaming, 15 skins, any ASIO input and output channels, several devices in one test, cross-API testing (MME, DirectSound, KS, ASIO), and the FFT-size option [RM-arch].
  - In 6.3.0: "ASIO device in freeware version! ASIO diagnostics … in freeware version!" [RM-news].
  - Whether PRO is still sold today is not stated on the current pages (unverified).
- **Trial.** Not applicable, since the program is freeware.
- **Source.** Closed. The software is distributed "as is" [RM-dl]. The 2005 news quotes a Softpedia award calling 5.5 "freeware … both for personal and commercial use" [RM-arch]. That is a third party's statement quoted on the RMAA site; no licence text was found.

## B. Software stack and audio input

- **Implementation language.** Not stated. The program uses the Intel IPP DSP library under a commercial licence (6.1.1 to 6.2.3) [RM-news]. Its skins come from "Prof-UIS" [RM-arch]. Both point to a native Windows C or C++ program (inference).
- **Operating systems.** Windows only.
  - 6.2.5 dropped XP ("Windows XP не поддерживается", Windows XP not supported) [RM-rus], and 6.3.0 restored it ("Windows XP support is coming back") [RM-news].
  - Vista is mentioned under 6.1.0 [RM-arch].
  - Windows 10 and 11 are not mentioned (unverified).
  - The download page says to use "Run as Administrator" [RM-dl].
- **Windows audio interfaces.**
  - MME, including the Wave Mapper [G60 p.5].
  - DirectSound since 5.3 [RM-arch].
  - Kernel streaming since 6.0.5, PRO only [RM-arch].
  - ASIO: PRO from 6.0, free from 6.3.0 [RM-arch, RM-news].
  - "WinSound multichannel playback device (WASAPI exclusive mode)", added in 6.2.5 for playback [RM-news].
  - "Use WDM drivers" option [G60 p.7].
- **Sample rates and bit depths.**
  - 24-bit/96 kHz since 3.0 [RM-arch]; 88.2 and 176.4 kHz added in 6.0 [RM-prod]; 352 and 384 kHz added in 6.4.0 [RM-news].
  - The "Modes" button checks which rates the driver supports [G60 p.6].
  - The ASUS guide tested 44.1, 48, 96 and 192 kHz at 16 and 24 bit [XON p.12].
  - Test-file formats: 8-bit, 24-bit packed and 32-bit IEEE float WAV files (6.0.4) [RM-arch].
- **Channels.** Stereo, with a mono mode [G60 p.7]. ASIO channel selection is offered [RM-arch].
- **Lost buffers and gaps.** Not documented. The level-adjustment window shows recorded level, inter-channel leakage and "Distortion (clipping?)" [G60 p.9]. Latency is measured in the calibration window (6.1.2) [RM-news].

## C. Features

1. **Oscilloscope with trigger, and measurements on the trace.** No.
2. **Spectrum, octave bands, zoom and spectrogram.**
   - FFT spectrum: partly. A "Spectrum analysis" of any WAV file offers FFT size, zero padding, overlap and window, with a Kaiser β of 0–20 (the dialog shows Kaiser) [G60 p.13].
   - FFT sizes: 128 to 262,144 in 5.5 [RM-arch]; "2, 4, 8 millions" for WAV analysis in 6.4.1 [RM-news].
   - Display scales: log, linear or mel [G60 p.12].
   - Fractional-octave bands, zoom FFT and spectrogram: no.
3. **Counter, voltmeter and sound level meter.** No.
4. **Signal generator.**
   - Only fixed test signals are produced. Defaults are a 1 kHz calibration tone; THD at 1000 Hz, 3 dB below full scale; and IMD at 60 Hz (−5 dBFS) plus 7000 Hz (−17 dBFS) [G55 p.9].
   - Signals are swept sine, multitone and a "set of tones".
   - Test WAV files can be generated for asynchronous tests [G60 pp.3–4].
   - TPDF dither: "Standardized dithering algorithm (standard TPDF dither)" in 3.3 [RM-arch].
   - A general-purpose generator, maximum-length sequences and the J-test: no.
5. **Distortion and noise measurements.**
   - The test list contains frequency response (multitone), noise level, dynamic range, THD, IMD + noise, stereo crosstalk, IMD + noise (swept frequency), frequency response (swept sine), and THD (set of tones) [G60 p.5].
   - The report adds THD + N in dB(A) [RM-prod], a polarity test [RM-prod], and crosstalk at 100 Hz, 1 kHz and 10 kHz [XON p.20].
   - IMD standards: SMPTE from 5.1, and a swept CCIF twin-tone (two tones 1 kHz apart) from 5.4 [RM-arch].
   - Band-limiting: an "AES17"-like 20 Hz – 20 kHz filter [G60 p.7].
   - Distortion against frequency and level, in acoustics mode: "sines with growing amplitudes and constant frequencies"; harmonics 2, 3, 2+3 or THD+N; 20–15000 Hz with 100 test frequencies down to −30 dBFS [G55 p.10].
   - Not documented: the stimulus level of the dynamic-range test (unverified), SINAD, ENOB, DFD, MD, DIM and multitone TD+N.
6. **Frequency and impulse response.**
   - Multitone and swept-sine frequency response: yes [G60 p.5].
   - "Thorough" log-sweep mode for speakers [G60 p.8].
   - Impulse/phase response test from 6.2.0 [RM-arch]; "phase testing is coming back" in 6.4.1 [RM-news].
   - "Subtraction of frequency responses option" in 4.3 [RM-arch].
   - Loopback test of the card itself: yes, "Complete sound card test" [G60 p.3].
   - Transfer function with coherence, maximum-length sequences, group delay, smoothing, decay views and clock-drift correction: not documented.
7. **Impedance, component values and Thiele–Small parameters.** No.
8. **Acoustics.** Microphone correction: yes, as "MDF (Microphone Data File)" and plain-text frequency-response correction from 5.1 [RM-arch]. SPL calibration, room parameters, STI, equaliser design and directivity: no.
9. **Calibration, files and automation.**
   - Physical units: no; levels are in dBFS.
   - Recording: "Save resulting WAV file" [G60 p.7].
   - Offline analysis: yes, through the asynchronous CD and MP3 modes and WAV spectrum analysis [G60 pp.3–4, p.13].
   - Export: yes [D below].
   - Automation: not documented.
   - Uncertainty estimates and pulse-height spectrum: no.
10. **Other relevant features.**
    - Automated interface test report in HTML with verbal grades. The ASUS example reports "Excellent" for every item and an "Excellent" general performance [XON p.16; G60 p.11].
    - Up to 4 result slots for comparison, raised to 8 in 6.2.5 [G60 p.11; RM-news].
    - Test modes: playback, recording, loopback, digital I/O, external device, and asynchronous CD or MP3 [G60 pp.3–4].
    - ASIO diagnostics [RM-news].
    - IPP benchmark [RM-arch].

## D. Automation and data formats

- **Native format.** Result files (.SAV) store "all report information and spectral graphs". Their format is not documented [G60 p.11].
- **Export.**
  - HTML report [G60 p.11].
  - Graphs as images (PNG from 3.3) [G60 p.12; RM-arch].
  - Plain .txt results (6.4.2) [RM-news].
  - Recorded WAV files [G60 p.7].
- **Scripting and SDK.** None documented.

---

# Pages and documents read (all on 7 December 2026)

**SpectraPLUS-SC.**
- Site pages:
  - https://www.spectraplus.com/ (summarising fetch)
  - https://www.spectraplus.com/WhatsNew.htm
  - https://www.spectraplus.com/ProductOptions.htm
  - https://www.spectraplus.com/ProductOptionsSC.htm
  - https://www.spectraplus.com/FeaturesAndSpecifications.htm
  - https://www.spectraplus.com/FeaturesAndSpecifications_SC.htm
  - https://www.spectraplus.com/PricingInfo.htm
  - https://www.spectraplus.com/Downloads.htm
  - https://www.spectraplus.com/Hardware.htm
  - https://www.spectraplus.com/FAQ.htm
  - https://www.spectraplus.com/TechnicalArticles.htm (list only)
  - https://www.spectraplus.com/Downloads/SpectraPLUS_SC_ChangeLog.txt
- HTML help: https://www.spectraplus.com/SC_help/SpectraPlusSC.html and these topics in the same folder: 1289_j2, system_requirements, device_options, performance_issues, zru2po, settings, runcontrol, sampling_rate, sampling_format, smoothing_windows, averaging_block_size, overlap_percentage, 1289_i6, triggering, time_series_view, 1289_k5, cursor_measurements, signal_generator, 12894lx, 1289_l5, 12894m4, 12894m5, 12894m6, hs515, 12894m2, total_harmonic_distortion, hs745, 1289_i2, 2hqgyk0, crqit_, 11sgxbe, 1289_kz, transfer_functions, impedance_measurements, 2ajq.op, delay_finder, calibration, microphone_compensation, standard_frequency_weighting, 5rgv_2u, 2ajq3hp, hs865, 1289_hz, 1289_i1, measurement_accuracy, exporting_files, importing_files, file_options, recorder_mode, aviats, working_with_audio_files_1, data_logging, hs432, macro_command_processor, com_api, com_api_init, com_api_readdata, 12894m3, dde_commands, 1289_j3, hs415, acoustic_response_of_a_room, 1289_k3, decimation_ratio, fft_size, 1289_hy (all .htm). All 132 topics were downloaded; only these were read.

**Multi-Instrument.**
- Site pages:
  - https://www.virtins.com/ (summarising fetch)
  - https://www.virtins.com/multi-instrument.html, including both tables
  - https://www.virtins.com/store.html
  - https://www.virtins.com/upgrade.html
  - https://www.virtins.com/about.html
- Manual, https://www.virtins.com/documents/Multi-Instrument-Manual.pdf:
  - Pages viewed as images: 29, 45–56, 107, 108, 116, 133–136, 142, 143, 178, 273, 275, 278, 279, 324, 333, 353, 358, 438, 452, 453, 464, 466, 510, 511, 515.
  - Pages read as text only: TOC pp.2–14, 98–101, 115–121, 146–149, 229–230, 239–250, 272–299, 447–451, 516.
- Automation interface, https://www.virtins.com/Multi-Instrument-Automation-Server-Interfaces.pdf: pages 4 and 32 viewed; TOC pp.1–3 as text.
- https://www.virtins.com/documents/Multi-Instrument-Brochure.pdf was downloaded but not read.

**Smaart v9.**
- Maker's site:
  - https://www.rationalacoustics.com/ (summarising fetch)
  - /pages/smaart-v9-pricing (summarising fetch, plus http://web.archive.org/web/20260218183550id_/https://www.rationalacoustics.com/pages/smaart-v9-pricing read raw)
  - /pages/smaart-edition-comparison
  - /pages/demo-main-page
  - /pages/smaart-end-user-license-agreement
  - /pages/documentation (this redirects to the support article 150000070760)
- Support articles, at https://support.rationalacoustics.com/support/solutions/articles/ followed by:
  - 150000070760
  - 150000181439
  - 150000069197-smaart-suite-release-notes
  - 150000070344
  - 150000221845
  - 150000092628
  - 150000092223
- PDFs, at https://downloads.rationalacoustics.com/documentation/ followed by:
  - smaart-v9/Smaart_LE_v9.1_User_Guide.pdf: pp.7, 10, 16, 19, 50, 52, 55, 72, 78, 79, 80, 112 viewed; pp.9, 40–41 as text.
  - smaart-v9/Whats_New_in_Smaart_v9.pdf: p.22 viewed; pp.6–11 and 19–23 as text.
  - smaart-v9/ReleaseOverview/Smaart9.2ReleaseOverview.pdf: p.3 viewed; pp.1–5 as text.
  - smaart-spl/SmaartSPLv9UserGuide.pdf: pp.33 and 38 viewed; pp.16–18 as text.
  - smaart-v8/Smaart-v8-User-Guide.pdf (Release 8.5): PDF pp.126 and 183 viewed; PDF pp.4–11, 39–40, 58–59, 76–78, 85, 125, 127, 146, 167–171, 179–183, 189–191, 194–196 and 213 as text.
  - smaart-v9/Smaart_Suite_Quickstart.pdf was downloaded but not read.
- Third party, used only for the street address: a web search returning an AES company listing.

**RightMark Audio Analyzer.**
- Site pages:
  - http://audio.rightmark.org/ → https://audio.rightmark.org/index_new.shtml
  - https://audio.rightmark.org/download.shtml
  - https://audio.rightmark.org/products/rmaa.shtml
  - https://audio.rightmark.org/news_archieve.shtml
  - https://audio.rightmark.org/index_new_rus.shtml
  - https://audio.rightmark.org/download_rus.shtml
- Guides:
  - https://audio.rightmark.org/downloads/RMAA%206.0%20User%27s%20Guide.pdf: all 14 pages viewed.
  - https://audio.rightmark.org/downloads/RMAA%205.5%20User%27s%20Guide.zip, a 16-page PDF: all text; pp.5, 9 and 10 viewed.
  - https://audio.rightmark.org/downloads/Xonar_D2_RMAA605_TestGuide_V12.pdf: all text; p.16 viewed.

**Access notes.**
- rationalacoustics.com refused direct fetches with HTTP 403. I checked the Internet Archive CDX index; it was briefly offline (HTTP 503), and the 18 Feb 2026 capture confirmed the prices.
- The Virtins Full Package price is not in the page HTML (unverified).
- No executables were downloaded or run, and no personal data was sent in any request.