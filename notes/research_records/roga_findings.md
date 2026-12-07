# ROGA Instruments' freeware page and its sound-card software: findings, read 2026-12-07

The user asked to check https://roga-instruments.com/fft-spectrum-analyzer-freeware/. All pages were fetched with curl
and kept in sources/roga/ (HTML plus a text conversion made with scripts_archive/research_helpers/va/html2text.py).
The NVH Analyzer Pro datasheet was rendered at 110 dpi and pages 1 and 5 were read as images.

## The page today

- On 2026-12-07 the page is titled "FFT Analysis Software – NVH Analyzer Software – NVH Measurement Technology" and
  carries the heading "FFT analysis software with a 384 kHz USB audio IEPE AC - DC interface"
  (sources/roga/fft-spectrum-analyzer-freeware.html, page.txt lines ~420–470).
- It no longer offers any freeware. It describes USB audio DAQ cards in general (standard USB audio protocol, no driver
  installation, usable from MATLAB, LabVIEW and Audacity; 24–32-bit, up to 384 kHz; IEPE supply; DC coupling "down to
  0.3 Hz" for AC-coupled IEPE use), and advertises NVH Analyzer PRO, the Plug.n.DAQ Lite vibration kit with the NVH-FFT
  analyzer software, and an ODS (operational deflection shape) demonstration.

## What the page offered before (Internet Archive)

- The archive holds 26 captures of the URL from 2021-04-15 to 2026-08-10
  (http://web.archive.org/cdx/search/cdx?url=roga-instruments.com/fft-spectrum-analyzer-freeware*).
- 2021-04-15 capture (sources/roga/wayback_freeware_20210415012236.html): title "FFT Spectrum Analyzer Freeware – Roga
  Instruments". The page presented Visual Analyser ("Visual Analyser 2021 version now available (32 bit platform), no
  longer compatible with Windows 9x") with VA's feature list.
- 2023-03-27 capture (wayback_freeware_20230327095502.html): "FFT Analyzer Software Free Download" with a download of
  VA 2021.R1 32 bit (https://roga-instruments.com/wp-content/uploads/2021/05/VA2021_R1_Beta.zip), next to ROGA's
  2-channel IEPE USB audio interface and the MP48 IEPE-XLR adapter set.
- 2026-02-09 capture (w_20260209045702.html): heading "Measurement Data Acquisition Freeware - FFT Analysis Software
  Freeware". It offered three downloads:
  - ARTA ("Microphone Software Download", https://roga-instruments.com/downloads/ARTA-Software.zip), with the remark
    that ARTA has been freeware since December 2024 and thanks to its maker;
  - Visual Analyser, "VA 25 Silvia edition" (https://roga-instruments.com/downloads/Visual_Aanalyzer_Freeware.zip);
  - RogaREC, ROGA's own recorder (https://www.roga-messtechnik.de/wp-content/uploads/2021/05/rogarec.zip).
- By the 2026-12-07 reading the freeware block had been removed from this URL.

## Where the freeware is now

https://roga-instruments.com/free-measurement-data-acquisition-software/ (sources/roga/
free-measurement-data-acquisition-software.html, heading "DAQ Software Freeware - Data Recorder Freeware"):
- **RogaREC** (freeware): a recorder for "any PC sound card" and for ROGA's Plug.n.DAQ, RogaDAQ2, RogaDAQ 384, RogaDAQ 4
  and RogaDAQ16; per-channel overload indicators, pre- and post-trigger, recording duration; data saved in the TEAC
  TAFFmat format, read by NVH Analyzer, FlexPro, DaDisp and others; "No additional data format converters are provided".
  Download https://roga-instruments.com/downloads/NVH-Analyzer/Setup-RogaREC.zip. Licence text, language and audio API
  are not stated.
- **Visual Analyser** redistributed as https://roga-instruments.com/downloads/NVH-Analyzer/VASetup.zip, described as
  freeware that runs on Windows and on Linux under Wine.
- **Infrasound and hum analysis**: a script for the open-source program SciLab, with manual and report template,
  "provided free of charge by engineer Edwin Krasser", for use with a calibrated USB measurement microphone
  (https://roga-instruments.com/downloads/Infrasound_Hum_Analysis.zip).
- No archive was downloaded.

## ROGA's own analysis software (commercial)

- **NVH Analyzer Pro** (modules NVH-FFT, NVH-IMP impulse-hammer modal test, NVH-ODS, blast test): FFT, order analysis,
  1/n-octave, sound level, sound power to ISO 3741/3744/3745, FRF, triggers on any channel, calibration with a
  microphone or vibration calibrator, UFF/UNV export (software.html; nvh-analyzer.html; datasheet).
- **Audio interface: ASIO.** The datasheet's first page carries the ASIO logo with "ASIO Driver Technology by Steinberg
  Media Technologies" and says the software focuses on "ROGA and ASIO compatible hardware from professional studio
  world" (NVH_Analyzer_Pro-EN.pdf, p. 1, PDF created 2024-02-28). The price list says software connectivity of a
  24-bit multichannel device is "provided via the widely adopted ASIO (Audio Stream Input/Output) standard"
  (roga-mrsp-price-list.txt).
- **Platform and licence:** Windows 10 or 11, 32 GB RAM for 64-bit, DirectX 9 graphics; "From November 2026, the NVH
  Analyzer software will be supplied with a USB licence dongle" (nvh-analyzer-faq.html). WAV export of stored channels
  "can also be done free of license" (datasheet p. 5).
- **Price:** NVH-FFT + NVH-IMP 7200 € (price list, row "NVH-FFT + NVH-IMP").

## ROGA's sound-card hardware (USB Audio Class devices)

- **RogaDAQ2:** 2 channels, 24 bit, 48 kHz, switchable AC/DC coupling, DC–24 kHz (±0.05 dB), IEPE 0.3 Hz–24 kHz; Windows
  and Linux; works with MATLAB, ARTA, Audacity, DASYLab, NVH-IMP, NVH-FFT, Visual Analyser, WavePad (rogadaq2.html).
  Visual Analyser's DC input and output came from this board (VA record, P3 p.218, L1).
- **RogaDAQ 384:** 2 channels, up to 384 kHz per channel, 32/24/16 bit selectable, "32-bit floating-point processing",
  AC or DC coupling, DC–120 kHz (±0.3 dB) and DC–160 kHz (±3 dB), IEPE, galvanic isolation; recognised as a USB audio
  device without drivers; macOS, Linux, Android, Windows, iPhone
  (usb-daq-card-384-khz-32bit-24bit-adc-iepe-daq-120-khz.html; dc-coupled-usb-audio-interface-dc-coupled-sound-card.html).
- Hardware prices appear on the price list, but its table layout in the saved text does not tie each price to a product
  reliably, so none is recorded here.
