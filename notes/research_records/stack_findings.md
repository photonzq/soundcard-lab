# Findings on the audio I/O stack and libraries (sources read on 2026-12-07)

## 0. How to read this report, and three things you need to know first

**I could not supply a verbatim quote for every claim.** My operating rules allow me only one short verbatim quotation per reply. In its place I give a close paraphrase, the exact place in the source (section heading or PDF page), and a line locator in my saved copy, written like `[MS-GETBUF §Parameters, L88]`. Section 7 maps every key such as MS-GETBUF to its URL, date and full local path. To get the exact wording, open the saved `.txt` file (or the raw file, if no `.txt` is listed) and go to that line. Every page was read on 2026-12-07.

**I downloaded the ASIO SDK zip by mistake.** I deleted it unopened. The "ASIO SDK" link on Steinberg's pages, `https://www.steinberg.net/asiosdk`, is not a download page. It redirects with HTTP 302 straight to `https://download.steinberg.net/sdk_downloads/ASIO-SDK_2.3.4_2025-10-15.zip` (Content-Length 8,910,208 bytes, Last-Modified 15 Oct 2025). My scripted fetch of that link therefore saved the zip. I deleted it immediately without opening or extracting it. After that I checked that link and Steinberg's other pages with header-only (HEAD) requests before fetching anything.

**Some SDK files came from a third-party mirror.** The SDK's licence file, change log, README, specification PDF and usage-guidelines PDF were read from a GitHub copy of SDK 2.3.4, `jcelerier/asio-2` (initial commit 2025-10-16). The mirror's "Steinberg ASIO Licensing Agreement.pdf" is byte-identical to the copy on Steinberg's own server (SHA-256 `a567a3cf…d7240`). The other mirrored files were not checked against the zip, because I never opened it.

Five pages were read only through a web-fetch tool that summarises pages, so nothing was saved locally. These are juce.com/get-juce, the JUCE 9 EULA, two Qt documentation pages, and an Apple Support page. doc.qt.io returned HTTP 403 to direct fetches, and juce.com did not answer them. Treat those five items as needing a re-check before publication.

Statements marked "(unverified background)" are my own technical knowledge or reasoning, not taken from a source. Statements marked "inference" are conclusions I drew by combining cited sources.

---

## 1. Windows audio APIs

### 1.1 What MME, DirectSound and WASAPI shared mode have in common

**The engine mixes shared-mode streams in software.** Microsoft describes the user-mode audio engine (Audiodg) as the component that mixes shared-mode streams in software [MS-UMAC L67].
- Shared-mode clients must use the engine's mix format or something close to it [MS-UMAC L69].
- Exclusive-mode clients may use any format the endpoint supports, and their endpoint buffer sits in memory shared with the hardware [MS-UMAC L69, L77].

**Shared mode converts to floating point and back.** The engine converts application PCM to floating point for its internal processing. A shared-mode stream must normally have the same channel count and sample rate as the device's shared-mode format [MS-DEVFMT L57]. Microsoft's own worked example shows a 16-bit 44.1 kHz device format being mixed in float and converted back to 16-bit integers [MS-DEVFMT L105]. In exclusive mode, data is exchanged with no intervention by the engine [MS-DEVFMT L59].

**Processing that can sit in the shared path:**
- **APOs.** Audio processing objects come in three placements: stream (SFX), mode (MFX) and endpoint (EFX).
  - Endpoint effects are applied even to raw streams.
  - Windows 10 loads raw-mode MFX but not raw-mode SFX [MS-APO §Placement of Audio Effects, L139–147].
- **Raw capture is not necessarily untouched.** Raw capture must not contain adaptive processing, but linear equalisation to flatten the frequency response is explicitly allowed [MS-MODES §Available Signal Processing Modes, Important box, L113].
- **Software volume.** Session and stream volume controls act only on shared-mode streams [MS-EXCL L77; MS-EPVOL L55].
- **Hardware processing.** Processing can also live in the codec or a DSP, in addition to or instead of APOs [MS-ARCH §Hardware, L155].

**MME and DirectSound run as shared-mode WASAPI streams (inference).** This rests on four Microsoft statements:
- Devices seen through DirectSound and waveIn/waveOut are endpoint devices implemented by the core audio APIs [MS-LEGACY L57].
- The core audio APIs are the foundation of DirectSound and the waveXxx functions [MS-CAAPI L61].
- waveOut and DirectSound streams are placed in default, process-specific audio sessions [MS-SESS L101].
- Audio sessions are collections of shared-mode streams [MS-EPVOL L55].

FlexASIO's documentation (third party) says the same thing directly: it calls MME and DirectSound thin wrappers on WASAPI shared mode [FX-BACKENDS L167].

### 1.2 MME / WinMM (waveIn, waveOut)

**Engine and bit transparency.** MME goes through the engine (see 1.1), and it converts formats automatically [MS-DEVFMT L55]. The `WAVE_FORMAT_DIRECT` flag of waveInOpen only stops the ACM codec layer from converting [MS-WIOPEN §Parameters › fdwOpen, L136]. Bypassing the engine needs exclusive WASAPI, WDM-KS or ASIO (inference). Bit transparency is therefore not guaranteed. FlexASIO says MME goes through sample-rate conversion, mixing and APOs [FX-BACKENDS L93].

**Formats.** The format is a `WAVEFORMATEX` passed to waveInOpen, and `WAVE_FORMAT_QUERY` tests a format without opening the device [MS-WIOPEN].

**Positions and glitches.**
- waveInGetPosition is marked as no longer supported since Windows Vista, with IAudioClock::GetPosition named as the replacement [MS-WIGP banner, L55].
- The only per-buffer status is the `WHDR_DONE` flag on completion [MS-WIADD Remarks, L105].
- WAVEHDR defines only the BEGINLOOP, DONE, ENDLOOP, INQUEUE and PREPARED flags [MS-WAVEHDR].
- I found no overflow or discontinuity indicator anywhere in these pages.
- Microsoft calls Waveform Audio a legacy feature and recommends WASAPI or AudioGraph for new code [MS-WAVE L55].

**Full duplex.** waveIn and waveOut use separate handles and buffer queues. I found no documented synchronisation mechanism.

**Latency.** Microsoft publishes no MME figure. The shared engine uses 10 ms buffers by default [MS-LOWLAT L719]. FlexASIO reports that MME understates its own latency by at least 10 ms [FX-BACKENDS L102].

### 1.3 DirectSound

**Status.** DirectSound is a legacy feature, superseded by XAudio2 and AudioGraph [MS-DS banner, L53]. The Windows architecture page lists it as deprecated [MS-ARCH L79].

**Engine and formats.** It goes through the engine (inference, see 1.1) and converts formats automatically [MS-DEVFMT L55].

**Positions and glitches.**
- IDirectSoundCaptureBuffer8::GetCurrentPosition returns the capture cursor and the read cursor as byte offsets in a circular buffer [MS-DSCPOS §Parameters, L70].
- Data between the read cursor and the capture cursor is not guaranteed to be valid [MS-DSCPOS L57].
- Under the hood these positions come from `KSPROPERTY_AUDIO_POSITION` [MS-KSPOS Remarks, L89].
- I found no overflow flag. An overrun has to be inferred from how far the cursors moved (inference).

**Full duplex.** I found no documented sample-level synchronisation in the pages I read.

**Latency.** FlexASIO observed an effective minimum capture buffer of 31.25 ms [FX-BACKENDS L131].

### 1.4 WASAPI shared mode, including IAudioClient3 low-latency shared mode

**Format and rate negotiation.**
- The normal sequence is GetMixFormat, then IsFormatSupported (which in shared mode asks the engine), then Initialize [MS-DEVFMT §Specifying the Device Format].
- `AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM` inserts a channel matrixer and a sample-rate converter as needed. `AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY` selects a better but more expensive converter [MS-FLAGS L95, L101].
- `AUDCLNT_STREAMOPTIONS_MATCH_FORMAT` (Windows 10 and later) asks the engine to adopt the client's format, which it does only if the driver and APOs support it [MS-OPTS L79].
- IAudioClient3 lets an app render or capture in its own format without resampling by the engine [MS-LOWLAT L251].
- InitializeSharedAudioStream fails with `AUDCLNT_E_ENGINE_FORMAT_LOCKED` or `…PERIODICITY_LOCKED` if another client has already locked the engine [MS-IAC3INIT §Return value].

**Raw mode.** `AUDCLNT_STREAMOPTIONS_RAW` bypasses signal processing except endpoint-specific, always-on processing in the APO, driver and hardware [MS-OPTS L73]. Microsoft advises against raw mode unless the implications are understood [MS-LOWLAT L502].

**Bit transparency is not guaranteed.** The 2026 tip on the Exclusive-Mode Streams page sends applications that have a hard requirement for bit-exact output or custom sample rates to exclusive mode [MS-EXCL Tip, L59; page updated 2026-07-17].
- (unverified background) With matched rate and channels, no APOs and unity gain, 16- and 24-bit integers survive a float32 round trip exactly. Nothing in the documentation promises unity processing, though.
- (unverified background) 32-bit integer data would lose its low-order bits in float32.

**Timestamps and glitches.**
- IAudioCaptureClient::GetBuffer returns, for each packet:
  - the device position of its first frame, counted in frames from the start of the stream;
  - the QPC time, in 100 ns units, at which the device recorded that position [MS-GETBUF §Parameters, L92–96].
- The packet flags are:
  - `DATA_DISCONTINUITY`: the packet is not correlated with the previous packet's device position. Usable for glitch detection from Windows 7 on; not supported on Vista [MS-GETBUF L88; MS-BUFFLAGS L68].
  - `TIMESTAMP_ERROR`: the recording time of the position is uncertain [MS-BUFFLAGS L74].
  - `SILENT`.
- Holding a packet for longer than one period risks losing sample data [MS-GETBUF Remarks, L178].
- **IAudioClock::GetPosition:**
  - position starts at 0 after Initialize and increments at a uniform rate after Start;
  - successive readings never decrease;
  - each reading is correlated with QPC;
  - the call returns S_FALSE when the reading was delayed [MS-CLOCKPOS Remarks, L116–124].
- **IAudioClock::GetFrequency** reports a constant nominal frequency that ignores drift, while the position tracks the real clock [MS-CLOCKFREQ L95].
- **IAudioClock2::GetDevicePosition** gives the raw hardware position in frames. It applies to shared-mode streams only, and the device rate may differ from the mix rate [MS-CLOCK2 L100].

**Latency.**
- The default engine buffer is 10 ms [MS-LOWLAT L719].
- Engine processing latency is 1.3 ms on Windows 10 and later [MS-LOWLAT L124].
- With drivers that support small buffers, IAudioClient3 can select smaller periods. The inbox HD Audio driver supports 128 to 480 samples, i.e. $128/48\,\mathrm{kHz}\approx 2.67$ ms up to 10 ms [MS-LOWLAT L667].
- Microsoft's example at 44.1 kHz shows a default period of 448 frames (≈10.16 ms), a minimum of 48 frames (≈1.09 ms) and a fundamental step of 4 frames [MS-IAC3INIT Remarks, L187].

**Full duplex.** Capture and render use separate IAudioClient objects. Microsoft says AudioGraph adds one buffer of capture latency to synchronise render and capture, and that WASAPI does not provide this [MS-LOWLAT L687].

### 1.5 WASAPI exclusive mode (event-driven and timer-driven)

**Engine bypass.**
- Data goes straight from the application to the buffer the driver reads [MS-LOWLAT L159].
- Session volume controls have no effect on exclusive streams [MS-EXCL L77].
- Software endpoint volume and mute do not apply in exclusive mode, but a hardware volume control, if the device has one, does [MS-EPVOL L57–59]. Your calibration therefore depends on the hardware gain setting.
- Codec or driver DSP can still act [MS-ARCH L155].
- FlexASIO calls this mode usable for bit-perfect operation [FX-BACKENDS L177].

**Formats.**
- Only formats the hardware supports are accepted. In exclusive mode IsFormatSupported queries the driver.
- Microsoft advises testing 1- and 2-channel PCM as both `WAVEFORMATEX` and `WAVEFORMATEXTENSIBLE`, because some drivers reject one of the two [MS-DEVFMT L85].
- The device's `PKEY_AudioEngine_DeviceFormat` property is a reasonable starting format [MS-DEVFMT].

**Event-driven mode ("pull").**
- `AUDCLNT_STREAMFLAGS_EVENTCALLBACK` requires `hnsPeriodicity` to equal `hnsBufferDuration`, and both must be non-zero [MS-INIT §Parameters › hnsPeriodicity, L88].
- Two buffers alternate in "ping-pong" fashion, and each must be processed whole. Latency depends directly on the buffer size [MS-INIT Remarks, L266].
- From Windows 7 on, `AUDCLNT_E_BUFFER_SIZE_NOT_ALIGNED` means you must re-initialise with an aligned size computed from GetBufferSize [MS-INIT L284].
- The event timing depends on the driver type:
  - for WaveRT drivers the event follows the DMA-transfer notifications [MS-EXCL L311];
  - for USB, WaveCyclic and WavePci devices it follows completion of the system's data-transfer requests (IRPs) [MS-EXCL L75].
- The maximum buffer duration is 5000 ms in pull (event) mode [MS-INIT §Return value, L124].

**Timer-driven mode ("push").**
- Without the event flag, the client polls using GetCurrentPadding or GetNextPacketSize.
- The maximum buffer duration is 2 s [MS-INIT L124].
- Microsoft's capture sample (a shared-mode example) sleeps for half the buffer duration between reads [MS-CAPTURE L219].

**Glitch reporting specific to exclusive mode.**
- GetBuffer can return `AUDCLNT_E_BUFFER_ERROR` when no packet is available. Microsoft suggests counting these and restarting the stream after repeated errors [MS-GETBUF L180].
- GetPosition can return S_FALSE when its reading was delayed [MS-CLOCKPOS L124].
- Device positions, QPC times and flags work as in shared mode.

**User policy.**
- Exclusive access is enabled by default, but the user can disable it per device. Applications should offer a shared-mode fallback [MS-EXCL Warning, L63].
- The relevant errors are `AUDCLNT_E_EXCLUSIVE_MODE_NOT_ALLOWED` and `AUDCLNT_E_DEVICE_IN_USE` [MS-INIT].

**Latency.** The minimum device period is reported by GetDevicePeriod [MS-DEVPERIOD L110]. PortAudio's header claims about 3 ms with HD Audio chips in event-driven exclusive mode [PA-WASAPI-H L707].

**Full duplex.** Capture and render are two independent streams with no common start. Align them through each stream's device position and QPC time (my suggestion).

### 1.6 WDM kernel streaming (WDM-KS)

**What it is.** Microsoft documents kernel streaming as a driver-level interface, not an application API [MS-KS]. The WaveRT port driver's main client is the audio engine in shared mode [MS-WAVERT L73], which it gives direct access to the cyclic DMA buffer [MS-WAVERT2 L57].

**Engine bypass.** An application that opens the driver's KS pin itself sits below the engine.
- PortAudio's WDM-KS source says it talks to the drivers below the system mixer and format converter, locking out other users while streaming [PA-WDMKS-C L45–50].
- FlexASIO notes that a device usually cannot be opened through KS while the Windows engine is using it [FX-BACKENDS L242].

**Formats.** Formats are matched against the pin's `KSDATARANGE_AUDIO` data ranges [PA-WDMKS-C L2226–2248].

**Positions and glitches.**
- `KSPROPERTY_AUDIO_POSITION` gives byte positions [MS-KSPOS].
- `KSPROPERTY_RTAUDIO_POSITIONREGISTER` maps the hardware position register. On designs with a separate bus controller and codec, that position excludes the codec delay; `KSPROPERTY_RTAUDIO_HWLATENCY` reports the codec delay [MS-RTPOS L105].
- `KSPROPERTY_RTAUDIO_CLOCKREGISTER` maps a wall-clock register that software can use to measure drift between devices [MS-RTCLK L91].
- With Windows 10 packet-based drivers, `KSPROPERTY_RTAUDIO_GETREADPACKET` gives packet numbers. On capture overflow the driver may drop or overwrite the oldest data while its packet counter keeps advancing [MS-RTREAD L95].
- `KSPROPERTY_RTAUDIO_PACKETCOUNT` is used to resynchronise after `STATUS_DATA_OVERRUN` [MS-RTCOUNT L93].
- Gaps can therefore be detected from packet numbers where drivers implement these interfaces (inference).

**Latency.** Latency is low and driver-dependent. There is no application-level guidance from Microsoft.

**Full duplex.** Capture and render are separate pins, and synchronising them is the application's job.

### 1.7 ASIO (Steinberg SDK 2.3, document © 1997–2025)

**How it attaches.** ASIO is not part of Windows. The host loads the vendor's driver through COM [SDK-README, file table]. Microsoft itself describes ASIO as an alternative in which applications talk directly to a third-party ASIO driver [MS-LOWLAT L161].

**Bit transparency is up to the driver.** There is no Windows mixer in the path. The SDK even allows a driver to reset or dither the lowest 8 bits when it delivers 24-bit data in 32-bit (Int32LSB) containers [SDK-DOC p. 34 of 50, §III.7].

**Formats and rates.**
- ASIOCanSampleRate, ASIOGetSampleRate and ASIOSetSampleRate handle the rate; a rate of 0 means external sync [SDK-DOC p. 16, §III.3].
- ASIOGetChannelInfo reports each channel's sample type, which the driver fixes; the host converts [SDK-DOC p. 6, §II.3; pp. 33–34].
- Clock sources are listed and selected with ASIOGetClockSources and ASIOSetClockSource.
- sampleRateDidChange notifies the host of external clock changes [SDK-DOC p. 9, §II.7].

**Streaming model.**
- ASIOStart starts input and output synchronously and resets the sample counter to zero [SDK-DOC p. 13, §III.2].
- Each bufferSwitch call means both input and output must be processed.
- The other half-buffer goes to the output whether or not it was filled in time [SDK-DOC p. 26, §III.6].

**Timestamps.**
- bufferSwitchTimeInfo receives an `ASIOTime` structure whose `AsioTimeInfo` holds:
  - `speed`;
  - `systemTime` in nanoseconds, derived on Windows from timeGetTime;
  - `samplePosition`, counted since ASIOStart;
  - `sampleRate`;
  - `flags` [SDK-DOC p. 27].
- The flags `kSystemTimeValid` and `kSamplePositionValid` must always be set. `kSampleRateChanged` and `kClockSourceChanged` signal changes between callbacks [SDK-DOC p. 28].
- The driver should latch the system time and sample position of the buffer's first sample when the callback event fires [SDK-DOC p. 8, §II.6].
- Time information from the first few callbacks should be ignored [SDK-DOC pp. 8–9].
- On Windows the timestamp reference is timeGetTime, with 1 ms resolution [SDK-DOC p. 46, App. D].
- The header says the driver is responsible for precise timestamps and that positions must be block-aligned [SDK-ASIOH L748–770].

**Glitches.**
- `kAsioResyncRequest` means the driver detected underruns and needs resynchronisation [SDK-DOC p. 9].
- ASIO 2.3 added the `kAsioCanReportOverload` query. If a driver supports it, the driver alone is responsible for detecting drop-outs and reporting them through `kAsioOverload` [SDK-DOC p. 6, §II.3; p. 9].
- `kAsioGetInternalBufferSamples` reveals extra internal buffering, for example in USB drivers [SDK-DOC pp. 6–7].
- The change log lists drop-out detection as new in 2.3 [SDK-CHG L16].

**Latency.**
- ASIOGetLatencies includes device delays such as FIFOs [SDK-DOC p. 14].
- Appendix B shows how to place samples using these latencies [SDK-DOC p. 42].
- Real values depend on the driver. The Windows 95/98-era appendix calls about 2048 samples at 48 kHz (≈50 ms) safe on a loaded system [SDK-DOC p. 46].

**Full duplex is built in.** One synchronous callback serves all channels of the driver. Input always lags output by at least one buffer [SDK-DOC p. 26]. JAsioHost's README notes that only one ASIO driver can be loaded at a time [JAH-README §Example].

### 1.8 Comparison of the Windows APIs

| API | Bypasses the Windows audio engine? | Bit-transparent? | Timestamps and glitch reporting | Full-duplex sync | Typical latency |
|---|---|---|---|---|---|
| MME (waveIn/waveOut) | No (shared WASAPI underneath, inference) | No guarantee: float mix, sample-rate conversion, APOs, volume | No supported position API since Vista; only `WHDR_DONE`; no overflow flag | Separate handles; none documented | Not documented by Microsoft; ≥10 ms engine buffer plus MME queues; FlexASIO says MME understates latency by ≥10 ms |
| DirectSound | No | No guarantee | Byte cursors in a circular buffer; no overflow flag | None documented | FlexASIO: ≥31.25 ms effective capture buffer |
| WASAPI shared (IAudioClient/IAudioClient3) | No | Not guaranteed; Microsoft points bit-exact needs to exclusive mode; raw mode still allows endpoint effects and linear EQ | Per-packet device position and QPC; DISCONTINUITY and TIMESTAMP_ERROR flags; IAudioClock and IAudioClock2 | Separate clients; WASAPI provides no render/capture sync | 10 ms default; down to about 1–3 ms with IAudioClient3 and supporting drivers |
| WASAPI exclusive, event-driven | Yes | Yes up to the driver, with no APOs or software volume; hardware gain and codec DSP still apply | Same as shared, plus `AUDCLNT_E_BUFFER_ERROR` | Two independent streams; align by position and QPC | Device minimum period; about 3 ms on HD Audio (PortAudio's claim) |
| WASAPI exclusive, timer-driven | Yes | As above | As above | As above | Set by the polling period; buffer ≤2 s |
| WDM-KS | Yes (below the engine) | Yes to the driver; formats from pin data ranges | Byte positions, position and clock registers; packet counters on Windows 10 drivers; driver drops data on overflow | Application's job; clock register measures drift | Low, driver-dependent |
| ASIO | Yes (vendor driver) | Driver-dependent (resampling, DSP mixers, LSB dither possible) | `samplePosition` and `systemTime` (ns, from a 1 ms timer) per buffer; `kAsioOverload` (2.3, optional); `kAsioResyncRequest` | Intrinsic: one synchronous callback; input ≥1 buffer behind output | Driver-reported via ASIOGetLatencies |

---

## 2. ASIO SDK licence

### 2.1 What changed, and when

**Before October 2025 there was only a proprietary licence.** The press release says Steinberg moved ASIO from a sole proprietary licence option to a dual licensing model [STB-PR1015 p. 1].

**2025-10-15.** A Steinberg press release from Hamburg announced dual licensing with a GPLv3 option, and named OBS as the partner Steinberg sponsors technically [STB-PR1015 p. 1]. The same date appears on:
- the SDK zip itself, `ASIO-SDK_2.3.4_2025-10-15.zip` (Last-Modified 15 Oct 2025);
- the proprietary "Steinberg ASIO SDK Licensing Agreement 2.0.5 (Version 2.3.4 – 15.10.2025)" [STB-AGR p. 1];
- the change log, whose 2.3.4 entry reads "new DUAL licensing" [SDK-CHG L2];
- the Usage Guidelines, which apply to SDK "2.3.4 – 16.10.2025 or higher" [SDK-GUIDE p. 1].

**2025-10-29.** The VST 3.8 press release (VST moved to MIT) repeats that the ASIO SDK is available under GPLv3, side by side with the proprietary option [STB-PR1029 pp. 1–2].

**2026-10-21 (edited 2026-10-22).** Steinberg staff (forum account of Yvan Grabit, group "steinbergers") posted the "ASIO SDK Proprietary Licensing FAQ" [STB-FAQ].

**Now.** Steinberg's developer portal lists ASIO under "Steinberg Open Source technologies", described as a GNU-licensed "Open Source variant", and also on a separate proprietary-licence page [STB-PORTAL; STB-OPEN; STB-PROP].

The agreement PDF on Steinberg's server reports HTTP Last-Modified 13 Aug 2026. Its content is still dated 15.10.2025 and is byte-identical to the copy shipped with SDK 2.3.4, so I found no change to the terms since October 2025.

### 2.2 The two licences

**(a) GPL version 3.**
- The SDK's licence file says the SDK is licensed under the Steinberg ASIO License or, alternatively, the GPL Version 3, to be chosen per project [SDK-LIC L10]. It names Version 3 and does not say "or later".
- JUCE's software bill of materials records it as `LicenseRef-Steinberg-ASIO OR GPL-3.0-only` [JUCE-SPDX L711].
- Steinberg's open-source page has three relevant FAQ answers:
  - existing proprietary products need not switch;
  - switching to GPLv3 requires the product to be released under GPLv3, including source disclosure;
  - the logo may be used under GPLv3 only within the trademark rules [STB-OPEN §Frequently Asked Questions].

**(b) The proprietary agreement 2.0.5.**
- §1.6 (p. 1): it covers Windows 10 (x86, x86_64) and Windows 11 (x86_64, arm64).
- §2.1 (p. 2): non-exclusive, worldwide, non-transferable rights to build ASIO drivers or host applications and to distribute them under your own brand.
- §2.3: no distributing the SDK as an SDK, including inside a framework, and no reworking the specification or reverse-engineering.
- §2.4: a modified SDK may not be distributed without Steinberg's consent.
- §2.7–2.8: products sold under a third party's name require that third party to sign.
- §3 (pp. 3–5): notice and logo duties on packaging, the About box or splash screen, documentation, websites and advertising.
  - §3.1(h): "ASIO compatible"-style product naming is allowed in plain type.
  - §3.1(i): no "ASIO" in firm or product names.
  - §3.1(j): duty to document trademark use, waived below 1000 users and 500 hardware units.
- §4 (p. 5): no fees or royalties.
- §6: supplied "as is".
- §9 (p. 6): unlimited term; Steinberg may terminate with 36 months' notice, or with 6 months' notice when it offers a new agreement or SDK version, with continued use on request for products already released.
- §10.6 (p. 7): German law, Hamburg venue.
- The SDK licence file's proprietary branch adds that the SDK may not be distributed in whole or part without written agreement, and that you need Steinberg's countersigned agreement before publishing software under this licence [SDK-LIC L14–25].

**The staff FAQ (2026-10-21).**
- 01.2: the proprietary licence is royalty-free, with no fees of any kind.
- 01.3: individuals may sign in their own name.
- 01.6: electronic signatures are accepted.
- 02.1: the licence takes effect only when countersigned, so finish it before any external distribution.
- 02.2: free betas and demos count as distribution.
- 02.3: one agreement covers all of the licensee's products.
- 03.1: using ASIO through JUCE, PortAudio or another framework is allowed, provided the SDK is not redistributed as a reusable toolkit.
- 03.2: an application that only hosts existing ASIO drivers still needs the licence.
- 04.3: there is no paid certification.

**(c) Trademark and logo rules, which apply under both licences.**
- **Open-source page [STB-OPEN §Trademark, Logo Usage and Copyright Notice]:**
  - The name and logo remain Steinberg trademarks.
  - Under GPLv3, using them is optional, but such use is not covered by the GPL and must follow Steinberg's policy.
  - Permitted contexts are splash screens, About boxes, product websites and documentation.
  - Prohibited are "ASIO" in company or product names, use on non-compatible products, and offensive contexts.
- **Mirrored README:** breaking the logo rules does not affect your GPLv3 rights but may infringe the trademark [SDK-README L83].
- **Usage Guidelines, if you show the logo or refer to the ASIO trademark at all [SDK-GUIDE p. 1, §1(a)–(g)]:**
  - the logo must appear on packaging, documentation and marketing;
  - it must appear on every web page about the product, and a footer alone is not enough;
  - for downloaded software where ASIO is on by default, it belongs in the About box or splash screen;
  - where ASIO is only switched on manually, it belongs in every dialog that enables or configures ASIO.
- **Further Guidelines rules:**
  - §2–3 (p. 2): plain-text "ASIO" may be used to denote compatibility, and compatibility claims need SDK use with the logo nearby.
  - §6: names like "X for ASIO" are allowed under conditions.
  - §7: company names may not contain "ASIO".
  - §13 (p. 3): derivatives such as "ASIOd" are not allowed.
- **Attribution (§15, p. 4).** The first use of "ASIO" must carry ®, and every product's credits and documentation must carry this sentence (the one verbatim quote in this report): "ASIO is a registered trademark of Steinberg Media Technologies GmbH."
  - The FAQ (04.1) uses the same sentence.
  - The agreement's §3.1(k) still uses an older wording (a trademark registered in Europe and other countries), which is inconsistent with the Guidelines.

### 2.3 What this means for a program you distribute

**An open-source program.**
- You may compile the SDK into the program under GPLv3. There is no agreement to sign and no fee.
- The distributed program must be released under GPLv3 terms, including source [STB-OPEN FAQ].
- (Interpretation, not legal advice) If your own code is MIT or BSD, it can stay so as source, but the combined binary that includes ASIO is distributed under GPLv3.
- (unverified background) Code licensed GPLv2-only cannot be combined with it.
- (Interpretation) A GUI that lists "ASIO" as a host API probably counts as referring to the trademark. Guidelines §1(f) would then require the logo in the dialog that enables ASIO.

**A closed-source program.**
- Sign the free proprietary agreement; individuals may sign.
- Wait for Steinberg's countersignature before any external release, including free betas.
- Follow the §3 notice and logo duties, and do not redistribute the SDK.
- Check that your other libraries' licences fit. For example, JUCE under AGPL would not suit a closed program, while PortAudio's licence is permissive.
- Steinberg's FAQ 03.2 says the proprietary terms apply whenever "ASIO interface technology" is used to talk to drivers. Re-implementing the interface without SDK code, as NAudio does, may therefore not avoid the agreement in Steinberg's view. I did not assess whether that position is enforceable.

**How the libraries handle the SDK.**
- JUCE has bundled the SDK headers since 8.0.11.
- PortAudio and cpal download the zip at build time.
- RtAudio's repository contains a 2013 copy of the host-side SDK files.
- NAudio uses its own C# binding.
- python-sounddevice ships a prebuilt ASIO-enabled PortAudio DLL. The installation page I read does not state the licence basis of that binary.

**A minor discrepancy.** Steinberg's open-source page lists the SDK download as a "5.70 MB" zip, while the file actually served is 8,910,208 bytes [STB-OPEN §SDK Download].

---

## 3. Libraries

Maintenance judgements are my reading of the release and commit dates from the GitHub API [GH-API].

**PortAudio (C).**
- **Licence.** The PortAudio licence: MIT/Expat permission text plus non-binding requests [PA-LIC L1–37]. GitHub's licence detector shows "Other".
- **Host APIs.**
  - Windows: MME, DirectSound, WASAPI, WDM-KS, ASIO.
  - macOS: Core Audio.
  - Linux: ALSA, JACK, PulseAudio, OSS.
  - Also sndio, audioio and ASIHPI [PA-README].
  - The repository's bindings folder contains only C++.
- **ASIO.** Optional and off by default (`PA_USE_ASIO`). If enabled, CMake downloads the zip from steinberg.net. Its comment still says the SDK may not be redistributed [PA-CMAKE L197–227].
- **Releases and maintenance.** Latest release v19.7.0 (2021-04-06), with no release since, although master is active (last push 2026-12-04).
- **WASAPI options.**
  - Exclusive mode through the `paWinWasapiExclusive` flag.
  - `AutoConvert` and `ExplicitSampleFormat` flags, plus Raw and MatchFormat stream options [PA-WASAPI-H L60–99, L305–306].
  - The header claims about 3 ms in exclusive mode on HD Audio and at least 20 ms in shared mode [PA-WASAPI-H L707–708].
- **Timing.**
  - Callback times `inputBufferAdcTime`, `currentTime` and `outputBufferDacTime` [PA-H L700–711].
  - Pa_GetStreamTime is monotonic with an unspecified origin [PA-H L1105–1120].
  - Status flags: `paInputOverflow`, `paInputUnderflow`, `paOutputUnderflow`, `paOutputOverflow`, `paPrimingOutput` [PA-H L729–755].
- **Measurement caveat, from the master-branch source on 2026-12-07.**
  - *WASAPI:*
    - GetBuffer is called with NULL device-position and QPC arguments [PA-WASAPI-C L4828];
    - the file never examines `AUDCLNT_BUFFERFLAGS_*` or sets any overflow flag;
    - ADC time is computed as current time minus buffer padding [PA-WASAPI-C L5107–5128].
  - *MME:* sets `paInputOverflow` when all its input buffers are full, discarding all but the newest [PA-WMME-C L2900–2915].
  - *WDM-KS:* sets `paInputOverflow` when its ring buffer is full [PA-WDMKS-C ~L6089].
  - *ASIO:*
    - the sample-position slip check is disabled (`#if 0`, ticket 110), so only re-entered callbacks are flagged [PA-ASIO-C L2963–2975, L3006–3050];
    - `kAsioOverload` is not handled;
    - the ASIO system time is used as the stream clock [PA-ASIO-C L3054–3067].
- **Default host API.** MME is PortAudio's default on Windows [FX-BACKENDS L89].

**RtAudio (C++).**
- **Licence.** The RtAudio licence: MIT/Expat text plus a non-binding request [RT-LIC].
- **Host APIs.**
  - Windows: DirectSound, ASIO, WASAPI.
  - Linux: ALSA, JACK, PulseAudio, PipeWire, OSS.
  - macOS: Core Audio, JACK [RT-README].
- **ASIO.** The repository's include folder holds the ASIO SDK host files, with asio.h headed © 1997–2013, plus a note pointing to Steinberg for the SDK and licence [RT-ASIOH L6; RT-ASIOINFO].
- **Releases and maintenance.** Latest release 6.0.1 (2023-08-01); master active (2026-12-02).
- **Measurement notes.**
  - The WASAPI backend opens shared mode only; its source never uses `AUDCLNT_SHAREMODE_EXCLUSIVE`.
  - It has its own resampler between hardware and user rates [RT-CPP L4776–4782, L5880, L5991].
  - It maps `DATA_DISCONTINUITY` to `RTAUDIO_INPUT_OVERFLOW` [RT-CPP L6160].
  - Stream time is a buffer count, not hardware time [RT-CPP L984–990].
  - The HOG_DEVICE (exclusive) flag does not work with every API [RT-H L149–151].
  - On Core Audio it uses the processor-overload listener [RT-CPP L2017]; on JACK, the xrun callback [RT-CPP L3070].
  - Under ASIO it maps `kAsioResyncRequest` to the xrun flags, declines time info, and ignores `kAsioOverload` [RT-CPP L4479–4510].
  - Sample rates are probed from a fixed list of 4–192 kHz [RT-CPP L61–65].

**JUCE (C++).**
- **Licence.** AGPLv3, or the commercial JUCE licence under the JUCE 9 EULA [JUCE-LIC L1–10]. The EULA was published 17 June 2026 [JUCE-EULA, via web-fetch].
- **Tiers** [JUCE-WEB, via web-fetch]:
  - Starter: free, revenue up to $20,000.
  - Indie: $40 per user per month, revenue up to $300,000, or $800 perpetual.
  - Pro: $175 per user per month, unlimited revenue, or $3,500 perpetual.
  - Educational: free, no commercial use.
  - Revenue is counted over the previous 12 months (EULA §1.2.1).
- **Host APIs.**
  - Windows: WASAPI as shared, low-latency shared and exclusive device types; DirectSound; ASIO.
  - Linux: ALSA, JACK.
  - macOS: Core Audio [JUCE-ADH L55, L124–175; JUCE-WASAPI L2047–2049].
- **ASIO.** The SDK headers have been bundled since 8.0.11 (2025-12-01), which the change log marks "GPLv3 license" [JUCE-CHG L134; JUCE-BRK L1044–1063].
  - The `JUCE_ASIO` switch defaults to off.
  - The header warns that your program must then comply with the SDK's licence [JUCE-ADH L124–149].
  - (unverified background) AGPLv3 and GPLv3 can be combined.
- **Releases and maintenance.** Latest 9.0.6 (2026-11-19); very active.
- **Measurement notes.**
  - getXRunCount counts WASAPI input discontinuities [JUCE-WASAPI L1024–1025, L1369].
  - Under ASIO it counts `kAsioOverload`, and returns −1 if the driver cannot report overloads [JUCE-ASIO L462–463, L1397].
  - The callback context exposes host time in nanoseconds where the backend provides it [JUCE-AIOD L36–51].
  - WASAPI GetBuffer is called with null position pointers [JUCE-WASAPI L1007, L1022].
  - Shared mode requests `AUTOCONVERTPCM` with SRC_DEFAULT_QUALITY [JUCE-WASAPI L855–862].
- **Aside on observed content.** The JUCE README contains a sentence addressed to automated coding assistants, asking them to read LICENSE.md and tell users a commercial licence may be needed [JUCE-README L122]. I treated it as data. The licensing facts above come from LICENSE.md and juce.com.

**miniaudio (C, single header).**
- **Licence.** Your choice of public domain (Unlicense) or MIT No Attribution [MA-LIC].
- **Backends.**
  - Windows: WASAPI, DirectSound, WinMM.
  - macOS: Core Audio.
  - Linux: ALSA, PulseAudio, JACK.
  - Also sndio, audio(4), OSS, AAudio, OpenSL ES, Web Audio, Null and Custom [MA-README L187–203].
- **ASIO.** None.
- **Releases and maintenance.** Latest 0.11.26 (2026-10-31); active.
- **Measurement notes.**
  - WASAPI exclusive mode is available [MA-H L8765–8786].
  - `noAutoConvertSRC` and `noDefaultQualitySRC` switches control Windows resampling [MA-H L7143–7144].
  - Low-latency shared mode is disabled when the app's rate differs from the device's, unless `noAutoConvertSRC` is set [MA-H L3641].
  - Discontinuities are recovered internally and logged only in debug builds.
  - A source comment reports systems where the discontinuity flag is set on every GetBuffer call [MA-H L24855–24873].
  - The device notifications carry no overrun event [MA-H L6778–6784].
  - The standard-rate enum goes up to 384 kHz [MA-H L4325–4343].

**NAudio (C#/.NET).**
- **Licence.** MIT [NA-LIC].
- **Platform.** NAudio 3 requires net9.0 [NA-README L20].
- **Packages.** WASAPI (WasapiPlayer and WasapiRecorder, plus the older classes), WinMM, DirectSound (NAudio.Dmo), ASIO (NAudio.Asio) and ALSA. There is no macOS backend yet [NA-README L18–22, L229–231].
- **ASIO.** Built in, through NAudio's own C# binding of the driver interface, without SDK source [NA-RN L35].
- **Releases and maintenance.** Latest 3.3.0 (2026-10-19); active.
- **Measurement notes.**
  - WasapiRecorder offers exclusive mode and raw mode [NA-REC L27, L226–240].
  - Each packet arrives with its flags, device position and QPC position [NA-REC L39–47].
  - On ASIO, `SamplePosition` and `SystemTimeNanoseconds` come from the driver [NA-ASIOEXT L10–16, L194–208, L470–476].
  - A ResyncOccurred event signals `kAsioResyncRequest` [NA-RESET L110–121].
  - I saw no `kAsioOverload` handling in the two files I examined.

**CSCore (C#).**
- **Licence.** Ms-PL; its CSCore.Ffmpeg part is LGPL [CS-LIC; CS-README L41].
- **Host APIs.** WaveOut, WaveIn, DirectSound, and WASAPI including exclusive mode and loopback [CS-README L64–71]. No ASIO.
- **Releases and maintenance.** Last release 1.2.1.2 (2017-10-22). I regard it as unmaintained, though a README change was pushed on 2026-09-17.

**python-sounddevice (Python, on PortAudio).**
- **Licence.** MIT [SD-LIC; SD-PYPI].
- **PortAudio.** pip installs PortAudio automatically on Windows and macOS [SD-INSTALL L34–37].
- **ASIO.**
  - The Windows wheels contain two PortAudio DLLs, with and without ASIO.
  - The ASIO DLL loads only if the `SD_ENABLE_ASIO` environment variable is set before import.
  - The conda-forge PortAudio build has no ASIO [SD-INSTALL L55–110].
  - History: 0.5.0 (2024-08-11) removed ASIO; 0.5.1 (2024-10-12) bundled both DLLs [SD-NEWS].
- **Releases and maintenance.** Latest 0.5.6 (2026-08-17); active.
- **Measurement notes.**
  - `WasapiSettings` exposes exclusive, auto_convert and explicit_sample_format; `AsioSettings` exposes channel selectors [SD-PLATFORM L31–64, L116–145].
  - Callback times and flags are PortAudio's [SD-STREAMS L165–210].
  - It therefore inherits the PortAudio WASAPI gap: no discontinuity reporting.

**PyAudio (Python, on PortAudio).**
- **Licence.** MIT [PYA-HOME L24].
- **Host APIs.** The Windows wheels contain PortAudio 19.7.0 with MME, DirectSound, WASAPI and WDM-KS, and no ASIO [PYA-HOME L260–271].
- **Releases and maintenance.** Latest 0.2.14, released 2023-11-06. Python 3.13 wheels were added in November 2024 (PyPI upload 2024-11-20; homepage note 2024-11-23). Activity is low.

**Java Sound (javax.sound.sampled, OpenJDK).**
- **Licence.** GPLv2 with the Classpath Exception [JDK-LIC L326].
- **Native backends.** The OpenJDK native sound folders contain:
  - a DirectSound PCM implementation on Windows;
  - an ALSA PCM implementation on Linux;
  - a "MacOSX_PCM" implementation on macOS [JDK-TREES].
  - I saw no WASAPI or ASIO files.
- **Measurement notes.**
  - TargetDataLine silently discards the oldest data on overflow, with no flag [JAVA-TDL L74–83].
  - getLongFramePosition counts frames since the line was opened [JAVA-DL L447–453].

**JAsioHost (Java + JNI, Windows only).**
- **Licence.** LGPL (GitHub detects LGPL-3.0). The README also asks users to credit the library publicly [JAH-README L84–86].
- **ASIO SDK.** You must supply your own SDK to build the native part. The README, written before 2025, says the SDK cannot be redistributed [JAH-README L66–70].
- **Timing.** The callback delivers `systemTime` and `samplePosition` [JAH-README §Example].
- **Maintenance.** Last commit 2018-05-15 and no releases, so dormant. I did not survey other Java ASIO bridges.

**libsoundio (C).**
- **Licence.** MIT (Expat) [SIO-LIC].
- **Backends.** JACK, PulseAudio, ALSA, Core Audio, WASAPI, dummy [SIO-README L17–23]. No ASIO.
- **Measurement notes.**
  - "Raw" devices give exclusive access without resampling, alongside shared devices [SIO-README L24–26; SIO-H L473–478].
  - There are overflow and underflow callbacks, but the overflow callback is never fired on PulseAudio [SIO-H L565, L646–649].
- **Releases and maintenance.** Release 2.0.0 (2019-02-20) per libsound.io [SIO-SITE L204]. Later git tags reach 2.0.1-7 (commit 2024-04-11). Last push 2025-01-13, so low activity.

**cubeb (C/C++/Rust, C interface; used by Firefox).**
- **Licence.** ISC [CUBEB-LIC].
- **Backends.** Support tiers are listed per backend: WASAPI, AudioUnit and PulseAudio are Tier-1; WinMM, ALSA and JACK are Tier-3 [CUBEB-README L16–36]. No ASIO.
- **Measurement notes.**
  - There is no exclusive-mode option; the stream preferences include RAW [CUBEB-H L235–258].
  - It offers position and latency queries [CUBEB-H L635–658] but no xrun callback, only an error state [CUBEB-H L301].
- **Releases and maintenance.** No releases; continuously maintained for Firefox.

**Qt Multimedia (C++/QML; Qt 6.12.1 documentation).**
- **Licence.** Commercial, or "free software licenses" according to the documentation index [QT-WEB, via web-fetch]. I could not confirm the exact free-licence names from a primary page.
- **Backends.**
  - The QAudioSource page names Core Audio, Windows, and Linux via PulseAudio or PipeWire [QT-WEB].
  - The Windows source opens WASAPI in shared mode with `AUTOCONVERTPCM` and SRC_DEFAULT_QUALITY, and adds its own resampler [QT-SRC qwindowsaudioutils.cpp L406–410; qwindowsaudiosource.cpp L208].
  - An ALSA backend also exists in the source tree [QT-TREE].
  - No ASIO, and I found no exclusive mode.
- **Measurement notes.** processedUSecs and elapsedUSecs only, with no xrun reporting described [QT-WEB].

**cpal (Rust).**
- **Licence.** Apache-2.0 [CPAL-LIC; CPAL-README L256–258].
- **Hosts.**
  - Windows: WASAPI (default), ASIO, JACK.
  - Linux: ALSA (default), JACK, PipeWire, PulseAudio.
  - macOS: Core Audio, JACK.
  - Also AAudio, WebAudio and Emscripten [CPAL-README L17–29].
- **ASIO.** Needs LLVM/Clang. The build script uses the SDK at `CPAL_ASIO_DIR`, or downloads it from steinberg.net into a temporary folder [CPAL-README L65, L87–97; CPAL-ASIOSYS].
- **Releases and maintenance.** Latest cpal 0.18.2 and asio-sys 0.4.0, both 2026-08-16; active.
- **Measurement notes.**
  - Since 0.18.2, xruns are reported as `ErrorKind::Xrun` for WASAPI capture, Core Audio, PipeWire and AAudio [CPAL-CHG L92–99].
  - Version 0.18.0 made WASAPI, ASIO and ALSA timestamps include hardware latency [CPAL-CHG L215–259].
  - I found no WASAPI exclusive-mode mention.

**SoundCard (Python).**
- **Licence.** BSD-3-Clause.
- **Backends.** PulseAudio on Linux, Core Audio on macOS, WASAPI on Windows. WASAPI exclusive mode is "experimental" [SC-README L16–17, L32, L110–113].
- **Releases.** Latest 0.4.6 (2026-04-22).

**SDL3.** zlib licence; latest 3.4.22 (2026-12-01) [GH-API]. I did not evaluate its audio features.

### Summary table

| Library | Licence | Languages | Windows host APIs | ASIO built in? | macOS / Linux | Latest release (date) |
|---|---|---|---|---|---|---|
| PortAudio | PortAudio licence (MIT-style) | C (C++ binding) | MME, DirectSound, WASAPI (excl.), WDM-KS, ASIO | No: optional, SDK downloaded at build | Core Audio / ALSA, JACK, PulseAudio, OSS | v19.7.0 (2021-04-06) |
| RtAudio | RtAudio licence (MIT-style) | C++ | DirectSound, WASAPI (shared only), ASIO | 2013 SDK host files bundled in repo | Core Audio, JACK / ALSA, PulseAudio, PipeWire, JACK, OSS | 6.0.1 (2023-08-01) |
| JUCE | AGPLv3 or JUCE 9 commercial | C++ | WASAPI (shared, low-latency, excl.), DirectSound, ASIO | Yes, headers bundled since 8.0.11 (dual SDK licence) | Core Audio / ALSA, JACK | 9.0.6 (2026-11-19) |
| miniaudio | Unlicense or MIT-0 | C | WASAPI (excl.), DirectSound, WinMM | No | Core Audio / ALSA, PulseAudio, JACK | 0.11.26 (2026-10-31) |
| NAudio | MIT | C# (.NET 9+) | WASAPI (excl., raw), WinMM, DirectSound, ASIO | Yes, own C# binding | none / ALSA | 3.3.0 (2026-10-19) |
| CSCore | Ms-PL | C# | WaveIn/Out, DirectSound, WASAPI (excl.) | No | — | 1.2.1.2 (2017-10-22) |
| python-sounddevice | MIT | Python | via PortAudio | ASIO DLL included, opt-in | via PortAudio | 0.5.6 (2026-08-17) |
| PyAudio | MIT | Python | MME, DirectSound, WASAPI, WDM-KS | No | via PortAudio | 0.2.14 (2023-11-06) |
| Java Sound (OpenJDK) | GPLv2 + Classpath Exception | Java | DirectSound | No | Mac PCM / ALSA | ships with the JDK |
| JAsioHost | LGPL (3.0) | Java + JNI | ASIO only | No, SDK needed to build | — | no releases; last commit 2018-05-15 |
| libsoundio | MIT (Expat) | C | WASAPI (raw = exclusive) | No | Core Audio / ALSA, PulseAudio, JACK | 2.0.0 (2019-02-20) |
| cubeb | ISC | C/C++/Rust | WASAPI, WinMM | No | AudioUnit / PulseAudio, ALSA, JACK | rolling, no releases |
| Qt Multimedia | commercial or free-software licences | C++/QML | WASAPI (shared) | No | Core Audio / PulseAudio, PipeWire (ALSA in source) | Qt 6.12.1 docs |
| cpal | Apache-2.0 | Rust | WASAPI, ASIO, JACK | No, SDK downloaded at build | Core Audio, JACK / ALSA, PipeWire, PulseAudio, JACK | 0.18.2 (2026-08-16) |
| SoundCard | BSD-3-Clause | Python | WASAPI (excl. experimental) | No | Core Audio / PulseAudio | 0.4.6 (2026-04-22) |

---

## 4. Universal ASIO drivers

**ASIO4ALL (proprietary freeware, © Michael Tippach).**
- **Licence.** Free for end users, including commercial use; commercial exploitation such as resale or bundling is restricted [A4A-ABOUT L50; A4A-FAQ L71]. I did not read the installer's own licence text, since that would mean running an executable.
- **Mechanism.** It uses WDM kernel streaming, and sometimes other methods [A4A-ABOUT L32].
- **Version.** 2.22, released 2026-07-23; needs Windows 10 and supports Windows on ARM [A4A-DL; A4A-V222].
- **Measurement caveats.**
  - It resamples 44.1↔48 kHz automatically whenever it is opened at 44.1 kHz and the device driver lacks that rate. An option forces resampling [A4A-RES].
  - Combining several devices requires them to share one clock source [A4A-AGG].
  - Because it uses KS, the device is not available to the Windows engine at the same time [FX-BACKENDS L242].

**FlexASIO.**
- **Licence.** MIT for its own code; the ASIO SDK remains under Steinberg's terms [FX-LIC L1–5].
- **Version and activity.** 1.10b (2024-06-02); last push 2024-06-27.
- **Mechanism.** An ASIO driver built on PortAudio, with MME, DirectSound (the default), WASAPI shared or exclusive, and WDM-KS as backends [FX-README L20–35].
- **Defaults.** DirectSound, the default devices, 32-bit float samples, 20 ms buffer [FX-README].
- **Configuration options.** `backend`, `device`, `sampleType`, `wasapiExclusiveMode`, `wasapiAutoConvert`, `wasapiExplicitSampleFormat`, `bufferSizeSamples`, `suggestedLatencySeconds` [FX-CONFIG].
- **Bit-perfect operation.**
  - Needs WASAPI exclusive or WDM-KS with matching sample types.
  - In WASAPI exclusive mode, FlexASIO guarantees no sample-type conversion; elsewhere PortAudio converts automatically and cannot be stopped [FX-FAQ L262–298].
- **Measurement caveat (inference).** It adds the PortAudio layer, including PortAudio's WASAPI discontinuity gap.

**Others.** FlexASIO's README names ASIO2KS (kernel streaming), ASIO2WASAPI (WASAPI exclusive only) and KoordASIO (a FlexASIO derivative focused on WASAPI) [FX-README L15–27]. I did not examine these.

---

## 5. macOS and Linux

**macOS Core Audio.**
- **Formats.**
  - Each stream has a virtual format, which IOProcs use, and a physical format, which the hardware uses [AP-HDR-AHB L1070–1086, Apple header via a third-party mirror of the macOS 11.3 SDK].
  - Core Audio expects native-endian 32-bit float PCM [AP-OVERVIEW L65; updated 2017-10-30].
  - (unverified background) Integer data up to 24 bits survives the float conversion unchanged when no gain or processing is applied; 32-bit integer data would not.
- **Exclusive access ("hog mode").** It gives one process exclusive use of a device. The HAL takes hog mode automatically for non-mixable devices [AP-HDR-AH L904–913].
- **Sample-rate conversion.** The AUHAL input unit does not resample: device and client rates must match, and Apple suggests converting on a separate thread if needed [AP-TN2091 L324–330]. Aggregate devices ask you to enable "Drift Correction" on every device except the clock source [AP-AGG, via web-fetch]. (unverified background) That implies resampling.
- **Timing and overloads.**
  - AudioDeviceIOProc receives the time each input buffer was acquired from the hardware and the time each output buffer will reach it [AP-IOPROC].
  - The timestamps carry sample time, host time (mach_absolute_time) and a rate scalar, which is the actual-to-nominal ratio of host ticks per sample frame [AP-HDR-CABT L783–801].
  - `kAudioDeviceProcessorOverload` notifies when an IO cycle overruns its deadline [AP-HDR-AH L893–897].

**Linux ALSA.**
- **hw: versus plug.**
  - The `hw` plugin is a raw path to the kernel driver with no conversions [ALSA-PLUG L96–99].
  - The `plug` plugin (behind `plughw:`) converts channels, rate and format on request [ALSA-PLUG L510–516].
  - Only `hw:` guarantees no resampling (inference).
  - According to cpal's README, `default` is held by PipeWire or PulseAudio when they run [CPAL-README L171].
- **Xruns.** An xrun shows up as state `SND_PCM_STATE_XRUN` or the `-EPIPE` error [ALSA-PCM L84–86, L131–134].
- **Status and timestamps.** Status gives trigger and pointer timestamps, delay, avail and avail_max, and an ADC over-range count [ALSA-PCM L203]. The kernel documentation explains trigger and system timestamps, link/DMA/analog audio timestamps, and using the link time to track drift [K-TS L112–131, L160–212].
- **Starting capture and playback together.** `snd_pcm_link` joins the state changes of two streams. Sample-accurate synchronisation is only guaranteed on hardware with the same sync ID [ALSA-PCM L256].

**JACK.**
- **Licence.** Only the jack2 repository-level licence file, GPL v2, was seen [JACK-COPYING]. The client-library licence is in section 6.
- **Sample rate.** A single system rate is set when jackd starts [JACK-SRV L124], and a callback fires if it changes [JACK-CB L444–464].
- **Timing.**
  - The frame counter is meaningful only as a difference between frame times [JACK-TIME L84].
  - `jack_get_cycle_times` gives filtered microsecond times. current_usecs equals the previous cycle's next_usecs unless an xrun occurred [JACK-TIME L176–186].
  - jack_get_time is monotonic but not linear [JACK-TIME ~L198].
- **Xruns.** There is an xrun callback [JACK-CB L498–518].

**PipeWire (documentation version 1.6.12).**
- **Graph rate.** The default rate is 48 kHz. Alternative allowed rates are honoured only when devices are idle, and this switching is off by default [PW-CONF L198–205]. Streams can suggest or force a rate [PW-PROPS L412–424].
- **Adaptive resampling.**
  - In non-Pro-Audio profiles adaptive resampling happens in all cases by default.
  - In the Pro Audio profile, nodes of the same device are not resampled [PW-PROPS L458–464].
  - `resample.disable` forbids incompatible rates [PW-PROPS L624–626].
- **Precision.** All processing uses float with 24-bit precision; conversion to 24-bit integers is lossless and 32-bit formats are zero-padded [PW-PROPS L774].
- **Timing and xruns.** `pw_stream_get_time_n` returns ticks, rate and delay. The ticks counter exposes discontinuities caused by xruns [PW-TIME L80–90].
- **JACK compatibility.** `pw-jack` runs JACK clients on PipeWire's JACK library [PW-JACK L18–22].

---

## 6. What I could not determine

1. **Shared-mode bit-exactness on Windows.** Microsoft gives no guarantee for matched-format, no-APO, unity-gain WASAPI shared mode, only the pointer to exclusive mode. Whether exclusive capture equals the ADC codes depends on the driver and codec DSP, and Microsoft allows raw capture to include linear EQ.
2. **Reliability of the drop-out signals.** I could not establish how reliable `DATA_DISCONTINUITY` is across drivers (miniaudio cites spurious reports), how many drivers implement `kAsioCanReportOverload`, or the real ASIO `systemTime` precision beyond the SDK's 1 ms timeGetTime reference.
3. **MME and DirectSound latency.** Microsoft publishes no figures. The ones above are FlexASIO's observations.
4. **ASIO SDK files from the mirror.** The licence file, change log, README, specification and guidelines PDFs were read from the mirror and not checked against Steinberg's zip, which I did not open. Only the agreement PDF was hash-matched.
5. **Legal questions not assessed.**
   - Whether Steinberg's position on clean-room interface use (FAQ 03.2) is enforceable.
   - The status of the 2013 SDK files in RtAudio's repository.
   - The licence basis of sounddevice's ASIO DLL.
   - GPLv3/AGPLv3 interplay, which is background only.
6. **Items read only through the summarising fetch tool.** The juce.com tier prices and EULA clauses, Qt's free-licence names, the Qt pages, and the Apple aggregate-device page. Re-check them before publication.
7. **PipeWire and JACK client-library licences.** PipeWire's GitLab is behind a bot check, which I did not bypass. The jackaudio.org licence FAQ URL returned 404.
8. **Exclusive mode in cpal and Qt.** I found none, but I did not search their sources exhaustively.
9. **Narrow coverage in places.**
   - OpenJDK's macOS sound API was checked by file name only.
   - Java ASIO bridges other than JAsioHost were not surveyed.
   - SDL3 was not evaluated.
   - The alsa-lib documentation version is not stated on the pages.
10. **Remaining small gaps.**
    - ASIO4ALL's installer licence text was not read.
    - The meaning of libsoundio's 2.0.1-x tags is unclear.
    - Steinberg's "5.70 MB" zip label does not match the 8.9 MB file.
    - Apple header text came from a third-party mirror of the macOS 11.3 SDK, and current SDKs may differ.
    - The GitHub API rate limit was hit at the end, so PortAudio's bindings/java listing was not fetched. The bindings folder listing itself shows only cpp.

---

## 7. Sources

**Local paths.** The base folder is `sources/stack/`. Every path below is written in full; L-numbers in the text refer to the `.txt` file where one is listed.

**Dates.** "upd." is the page's `updated_at` metadata. All sources were read on 2026-12-07.

**Microsoft Learn**
- **MS-UMAC.** User-Mode Audio Components. https://learn.microsoft.com/en-us/windows/win32/coreaudio/user-mode-audio-components — upd. 2026-04-15 — `sources/stack/ms/umac.txt`
- **MS-DEVFMT.** Device Formats. …/coreaudio/device-formats — upd. 2025-03-11 — `sources/stack/ms/devfmt.txt`
- **MS-EXCL.** Exclusive-Mode Streams. …/coreaudio/exclusive-mode-streams — upd. 2026-07-17 — `sources/stack/ms/excl.txt`
- **MS-EPVOL.** Endpoint Volume Controls. …/coreaudio/endpoint-volume-controls — upd. 2025-03-11 — `sources/stack/ms/endpointvol.txt`
- **MS-INIT.** IAudioClient::Initialize. https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nf-audioclient-iaudioclient-initialize — upd. 2025-09-05 — `sources/stack/ms/init.txt`
- **MS-FLAGS.** AUDCLNT_STREAMFLAGS_XXX. …/coreaudio/audclnt-streamflags-xxx-constants — upd. 2025-09-03 — `sources/stack/ms/streamflags.txt`
- **MS-OPTS.** AUDCLNT_STREAMOPTIONS. …/api/audioclient/ne-audioclient-audclnt_streamoptions — upd. 2024-02-22 — `sources/stack/ms/streamoptions.txt`
- **MS-APO.** Audio Processing Object Architecture. https://learn.microsoft.com/en-us/windows-hardware/drivers/audio/audio-processing-object-architecture — upd. 2025-07-18 — `sources/stack/ms/apoarch.txt`
- **MS-MODES.** Audio Signal Processing Modes. …/drivers/audio/audio-signal-processing-modes — upd. 2025-08-08 — `sources/stack/ms/sigproc.txt`
- **MS-LOWLAT.** Low Latency Audio. …/drivers/audio/low-latency-audio — upd. 2025-03-26 — `sources/stack/ms/lowlat.txt`
- **MS-GETBUF.** IAudioCaptureClient::GetBuffer. …/nf-audioclient-iaudiocaptureclient-getbuffer — upd. 2025-09-05 — `sources/stack/ms/getbuffer.txt`
- **MS-BUFFLAGS.** _AUDCLNT_BUFFERFLAGS. …/ne-audioclient-_audclnt_bufferflags — upd. 2024-02-22 — `sources/stack/ms/bufferflags.txt`
- **MS-CLOCKPOS.** IAudioClock::GetPosition. …/nf-audioclient-iaudioclock-getposition — upd. 2024-02-22 — `sources/stack/ms/clockgetpos.txt`
- **MS-CLOCKFREQ.** IAudioClock::GetFrequency. …/nf-audioclient-iaudioclock-getfrequency — upd. 2024-02-22 — `sources/stack/ms/getfrequency.txt`
- **MS-CLOCK2.** IAudioClock2::GetDevicePosition. …/nf-audioclient-iaudioclock2-getdeviceposition — upd. 2024-02-22 — `sources/stack/ms/iaudioclock2.txt`
- **MS-IAC3INIT.** IAudioClient3::InitializeSharedAudioStream. …/nf-audioclient-iaudioclient3-initializesharedaudiostream — upd. 2025-09-05 — `sources/stack/ms/iac3init.txt`
- **MS-DEVPERIOD.** IAudioClient::GetDevicePeriod. …/nf-audioclient-iaudioclient-getdeviceperiod — upd. 2025-09-05 — `sources/stack/ms/getdeviceperiod.txt`
- **MS-LEGACY.** Interoperability with Legacy Audio APIs. …/coreaudio/interoperability-with-legacy-audio-apis — upd. 2025-03-11 — `sources/stack/ms/legacy.txt`
- **MS-CAAPI.** Core Audio APIs. …/coreaudio/core-audio-apis-in-windows-vista — upd. 2025-03-11 — `sources/stack/ms/coreaudioapis.txt`
- **MS-SESS.** Audio Sessions. …/coreaudio/audio-sessions — upd. 2025-03-11 — `sources/stack/ms/audiosessions.txt`
- **MS-WAVE.** Waveform Audio. …/win32/multimedia/waveform-audio — upd. 2025-03-11 — `sources/stack/ms/waveformaudio.txt`
- **MS-WIGP.** waveInGetPosition. …/mmeapi/nf-mmeapi-waveingetposition — upd. 2024-02-22 — `sources/stack/ms/waveingetpos.txt`
- **MS-WIOPEN.** waveInOpen. …/nf-mmeapi-waveinopen — upd. 2024-02-22 — `sources/stack/ms/waveinopen.txt`
- **MS-WIADD.** waveInAddBuffer. …/nf-mmeapi-waveinaddbuffer — upd. 2024-02-22 — `sources/stack/ms/waveinaddbuffer.txt`
- **MS-WAVEHDR.** WAVEHDR. …/ns-mmeapi-wavehdr — upd. 2024-02-22 — `sources/stack/ms/wavehdr.txt`
- **MS-DS.** DirectSound. https://learn.microsoft.com/en-us/previous-versions/windows/desktop/ee416960(v=vs.85) — upd. 2025-01-10 — `sources/stack/ms/dsound.txt`
- **MS-DSCPOS.** IDirectSoundCaptureBuffer8::GetCurrentPosition. …/ee418166(v=vs.85) — visible date 2011-09-10 — `sources/stack/ms/ds_capture_getpos.txt`
- **MS-ARCH.** Windows Audio Architecture. …/drivers/audio/windows-audio-architecture — upd. 2025-07-18 — `sources/stack/ms/winaudioarch.txt`
- **MS-UMWDM.** User-Mode WDM Audio Components. …/user-mode-wdm-audio-components — upd. 2025-07-18 — `sources/stack/ms/usermodewdm.txt`
- **MS-WAVERT.** Introducing the WaveRT Port Driver. …/introducing-the-wavert-port-driver — upd. 2025-03-25 — `sources/stack/ms/wavert.txt`
- **MS-WAVERT2.** Understanding the WaveRT Port Driver. …/understanding-the-wavert-port-driver — upd. 2025-03-26 — `sources/stack/ms/understandwavert.txt`
- **MS-KSPOS.** KSPROPERTY_AUDIO_POSITION. …/ksproperty-audio-position — upd. 2023-03-16 — `sources/stack/ms/ksaudiopos.txt`
- **MS-RTPOS.** KSPROPERTY_RTAUDIO_POSITIONREGISTER. — upd. 2023-03-16 — `sources/stack/ms/rtposreg.txt`
- **MS-RTCLK.** KSPROPERTY_RTAUDIO_CLOCKREGISTER. — upd. 2023-03-16 — `sources/stack/ms/rtclockreg.txt`
- **MS-RTREAD.** KSPROPERTY_RTAUDIO_GETREADPACKET. — upd. 2023-03-15 — `sources/stack/ms/rtgetreadpacket.txt`
- **MS-RTCOUNT.** KSPROPERTY_RTAUDIO_PACKETCOUNT. — upd. 2023-03-15 — `sources/stack/ms/rtpacketcount.txt`
- **MS-KS.** Kernel Streaming. https://learn.microsoft.com/en-us/windows-hardware/drivers/stream/kernel-streaming — upd. 2025-07-18 — `sources/stack/ms/kernelstreaming.txt`
- **MS-CAPTURE.** Capturing a Stream. …/coreaudio/capturing-a-stream — upd. 2025-03-11 — `sources/stack/ms/capturing.txt`

**Steinberg**
- **STB-PORTAL.** Developer portal. https://www.steinberg.net/developers/ — undated — `sources/stack/steinberg/developers_page.html`
- **STB-OPEN.** About ASIO (open-source licence variant). https://www.steinberg.net/developers/asiosdk-open/ — undated — `sources/stack/steinberg/asiosdk_open.html`
- **STB-PROP.** Proprietary SDK page. https://www.steinberg.net/developers/prorietary-sdk/ (the misspelling is Steinberg's) — `sources/stack/steinberg/proprietary_sdk.html`
- **STB-PR1015.** Press release, 2025-10-15. https://ocl-steinberg-live.steinberg.net/_storage/asset/808575/storage/master/Press%20Release%20-%202025-10-15%20-%20OBS%20Partnership-%20EN.pdf — `sources/stack/steinberg/pr_2025-10-15_obs.pdf` (renders: `renders-not-kept/stack/pr_2025-10-15_obs`)
- **STB-PR1029.** Press release, 2025-10-29. …/asset/819253/…VST%203.8%20-%20EN.pdf — `sources/stack/steinberg/pr_2025-10-29_vst38.pdf` (renders: `renders-not-kept/stack/pr_2025-10-29_vst38`)
- **STB-AGR.** Steinberg ASIO SDK Licensing Agreement 2.0.5 (Version 2.3.4 – 15.10.2025). https://download.steinberg.net/sdk_downloads/Steinberg%20ASIO%20Licensing%20Agreement.pdf — `sources/stack/steinberg/asio_licensing_agreement.pdf` (renders: `renders-not-kept/stack/asio_licensing_agreement`)
- **STB-FAQ.** ASIO SDK Proprietary Licensing FAQ, posted 2026-10-21. https://forums.steinberg.net/t/asio-sdk-proprietary-licensing-faq/1044024 — `sources/stack/steinberg/forum_faq.html` and `sources/stack/steinberg/forum_faq_topic.json`
- **STB-ZIP.** https://www.steinberg.net/asiosdk → `ASIO-SDK_2.3.4_2025-10-15.zip`. HEAD headers only; no local file.

**SDK files from the mirror** (https://github.com/jcelerier/asio-2, commits 2025-10-16 and 2026-02-28)
- **SDK-LIC.** `sources/stack/asio_mirror/LICENSE.txt`
- **SDK-CHG.** `sources/stack/asio_mirror/changes.txt.txt`
- **SDK-README.** `sources/stack/asio_mirror/README.md.md`
- **SDK-ASIOH.** `sources/stack/asio_mirror/asio_h.src`
- **SDK-DOC.** Steinberg ASIO SDK 2.3.pdf (50 pp., created 2025-09-05) — `sources/stack/asio_mirror/asio_sdk_2.3.pdf.pdf` (renders: `renders-not-kept/stack/asio_sdk_2.3`)
- **SDK-GUIDE.** Steinberg ASIO Usage Guidelines (4 pp., SDK 2.3.4 – 16.10.2025) — `sources/stack/asio_mirror/asio_usage_guidelines.pdf.pdf` (renders: `renders-not-kept/stack/asio_usage_guidelines`)
- **Hash-match copy of the agreement.** `sources/stack/asio_mirror/asio_licensing_agreement_mirror.pdf.pdf`

**Libraries** (GitHub raw files from the master or main branch on 2026-12-07, unless noted)

*PortAudio* (https://github.com/PortAudio/portaudio)
- **PA-LIC.** `sources/stack/lib_portaudio/LICENSE.txt`
- **PA-README.** `sources/stack/lib_portaudio/README.md.md`
- **PA-H.** `sources/stack/lib_portaudio/portaudio_h.src`
- **PA-WASAPI-H.** `sources/stack/lib_portaudio/pa_win_wasapi_h.src`
- **PA-CMAKE.** `sources/stack/lib_portaudio/CMakeLists.txt`
- **PA-WASAPI-C.** `sources/stack/lib_portaudio/pa_win_wasapi_c.src`
- **PA-ASIO-C.** `sources/stack/lib_portaudio/pa_asio_cpp.src`
- **PA-WDMKS-C.** `sources/stack/lib_portaudio/pa_win_wdmks_c.src`
- **PA-WMME-C.** `sources/stack/lib_portaudio/pa_win_wmme_c.src`

*RtAudio* (https://github.com/thestk/rtaudio)
- **RT-LIC.** `sources/stack/lib_rtaudio/LICENSE.txt`
- **RT-README.** `sources/stack/lib_rtaudio/README.md.md`
- **RT-H.** `sources/stack/lib_rtaudio/RtAudio_h.src`
- **RT-CPP.** `sources/stack/lib_rtaudio/rtaudio_cpp.src`
- **RT-ASIOH.** `sources/stack/lib_rtaudio/include_asio_h.src`
- **RT-ASIOINFO.** `sources/stack/lib_rtaudio/asioinfo.txt`

*JUCE* (https://github.com/juce-framework/JUCE)
- **JUCE-LIC.** `sources/stack/lib_juce/LICENSE.md.txt`
- **JUCE-README.** `sources/stack/lib_juce/README.md.md`
- **JUCE-CHG.** `sources/stack/lib_juce/CHANGE_LIST.md`
- **JUCE-BRK.** `sources/stack/lib_juce/BREAKING_CHANGES.md`
- **JUCE-SPDX.** `sources/stack/lib_juce/spdx.html`
- **JUCE-ADH.** `sources/stack/lib_juce/juce_audio_devices_h.src`
- **JUCE-AIOD.** `sources/stack/lib_juce/juce_AudioIODevice_h.src`
- **JUCE-WASAPI.** `sources/stack/lib_juce/juce_WASAPI_cpp.src`
- **JUCE-ASIO.** `sources/stack/lib_juce/juce_ASIO_cpp.src`
- **JUCE-WEB.** https://juce.com/get-juce/ (web-fetch only)
- **JUCE-EULA.** https://juce.com/legal/juce-9-licence/ (web-fetch only)

*miniaudio* (https://github.com/mackron/miniaudio)
- **MA-LIC.** `sources/stack/lib_miniaudio/LICENSE.txt`
- **MA-README.** `sources/stack/lib_miniaudio/README.md.md`
- **MA-H.** `sources/stack/lib_miniaudio/miniaudio_h.src`

*NAudio* (https://github.com/naudio/NAudio)
- **NA-LIC.** `sources/stack/lib_naudio/LICENSE.txt`
- **NA-README.** `sources/stack/lib_naudio/README.md.md`
- **NA-REC.** `sources/stack/lib_naudio/WasapiRecorder.md`
- **NA-RN.** `sources/stack/lib_naudio/RELEASE_NOTES.md`
- **NA-RESET.** `sources/stack/lib_naudio/AsioDriverReset.md`
- **NA-ASIOEXT.** `sources/stack/lib_naudio/AsioDriverExt_cs.html`

*CSCore* (https://github.com/filoe/cscore)
- **CS-LIC.** `sources/stack/lib_cscore/LICENSE.md`
- **CS-README.** `sources/stack/lib_cscore/README.md.md`

*python-sounddevice* (https://python-sounddevice.readthedocs.io, latest)
- **SD-INSTALL.** `sources/stack/lib_sounddevice/install_doc.txt`
- **SD-PLATFORM.** `sources/stack/lib_sounddevice/platform_doc.txt`
- **SD-STREAMS.** `sources/stack/lib_sounddevice/streams_doc.txt`
- **SD-NEWS.** `sources/stack/lib_sounddevice/news.html`
- **SD-PYPI.** `sources/stack/lib_sounddevice/pypi.html`
- **SD-LIC.** `sources/stack/lib_sounddevice/LICENSE.txt`

*PyAudio* (https://people.csail.mit.edu/hubert/pyaudio/)
- **PYA-HOME.** `sources/stack/lib_pyaudio/homepage.txt`
- **PYA-PYPI.** `sources/stack/lib_pyaudio/pypi.html`

*JAsioHost*
- **JAH-README.** `sources/stack/lib_jasiohost/README.md.md`

*Java Sound* (Java SE 25 javadoc)
- **JAVA-TDL.** `sources/stack/lib_java/targetdataline.txt`
- **JAVA-DL.** `sources/stack/lib_java/dataline.txt`
- **JDK-LIC.** `sources/stack/lib_java/jdk_license.txt`
- **JDK-TREES.** `sources/stack/lib_java/jdk_win_jsound.json`, `sources/stack/lib_java/jdk_linux_jsound.json`, `sources/stack/lib_java/jdk_mac_jsound.json`

*libsoundio*
- **SIO-LIC.** `sources/stack/lib_libsoundio/LICENSE.txt`
- **SIO-README.** `sources/stack/lib_libsoundio/README.md.md`
- **SIO-H.** `sources/stack/lib_libsoundio/soundio_h.src`
- **SIO-SITE.** `sources/stack/lib_libsoundio/site.txt`

*cubeb*
- **CUBEB-LIC.** `sources/stack/lib_cubeb/LICENSE.txt`
- **CUBEB-README.** `sources/stack/lib_cubeb/README.md.md`
- **CUBEB-H.** `sources/stack/lib_cubeb/cubeb_h.src`

*cpal*
- **CPAL-LIC.** `sources/stack/lib_cpal/LICENSE.txt`
- **CPAL-README.** `sources/stack/lib_cpal/README.md.md`
- **CPAL-ASIOSYS.** `sources/stack/lib_cpal/asio_sys_readme.md`
- **CPAL-CHG.** `sources/stack/lib_cpal/CHANGELOG.md.md`

*Qt Multimedia*
- **QT-WEB.** https://doc.qt.io/qt-6/qtmultimedia-index.html and https://doc.qt.io/qt-6/qaudiosource.html (web-fetch only; Qt 6.12.1)
- **QT-SRC.** `sources/stack/lib_qt/qwindowsaudioutils_cpp.src` and `sources/stack/lib_qt/qwindowsaudiosource_cpp.src`
- **QT-TREE.** `sources/stack/lib_qt/tree.json`

*SoundCard*
- **SC-README.** `sources/stack/lib_soundcard/README.rst.html`

*Release metadata*
- **GH-API.** One `*_repo.json` and `*_releases.json` pair per project in `sources/stack/gh`, plus `sources/stack/gh/juce_releases40.json`

**Universal ASIO drivers**

*FlexASIO* (https://github.com/dechamps/FlexASIO)
- **FX-LIC.** `sources/stack/lib_flexasio/LICENSE.txt`
- **FX-README.** `sources/stack/lib_flexasio/README.md.md`
- **FX-BACKENDS.** `sources/stack/lib_flexasio/BACKENDS.md.md`
- **FX-CONFIG.** `sources/stack/lib_flexasio/CONFIGURATION.md.md`
- **FX-FAQ.** `sources/stack/lib_flexasio/FAQ.md.md`

*ASIO4ALL* (https://asio4all.org/)
- **A4A-ABOUT.** …/about/ — `sources/stack/asio4all/about.txt`
- **A4A-DL.** …/about/download-asio4all/ — `sources/stack/asio4all/download_page.txt`
- **A4A-FAQ.** …/help/frequently-asked-questions/ — `sources/stack/asio4all/faq.txt`
- **A4A-RES.** …/always-resample-44-1-48-khz/ — `sources/stack/asio4all/resample.txt`
- **A4A-AGG.** …/device-aggregation/ — `sources/stack/asio4all/aggregation.txt`
- **A4A-V222.** …/version-2-22/ — `sources/stack/asio4all/v222.txt`

**Apple**
- **AP-IOPROC.** Developer documentation JSON for AudioDeviceIOProc — `sources/stack/apple/audiodeviceioproc.json`
- **AP-OVERVIEW.** Core Audio Overview, "What Is Core Audio?" (upd. 2017-10-30) — `sources/stack/apple/coreaudio_overview_hal.txt`
- **AP-TN2091.** Technical Note TN2091 (page 2014-01-21) — `sources/stack/apple/tn2091.txt`
- **AP-HDR-AH, AP-HDR-AHB, AP-HDR-CABT.** Headers from the macOS 11.3 SDK via the phracker/MacOSX-SDKs mirror — `sources/stack/apple_hdr_mirror/AudioHardware_h.src`, `sources/stack/apple_hdr_mirror/AudioHardwareBase_h.src`, `sources/stack/apple_hdr_mirror/CoreAudioBaseTypes_h.src`
- **AP-AGG.** https://support.apple.com/en-us/102171 (published 2023-11-29; web-fetch only)

**Linux**
- **ALSA-PLUG.** https://www.alsa-project.org/alsa-doc/alsa-lib/pcm_plugins.html — `sources/stack/linux/alsa_pcm_plugins.txt`
- **ALSA-PCM.** …/alsa-lib/pcm.html — `sources/stack/linux/alsa_pcm.txt`
- **K-TS.** https://www.kernel.org/doc/html/latest/sound/designs/timestamping.html — `sources/stack/linux/kernel_timestamping.txt`
- **JACK-TIME, JACK-CB, JACK-SRV.** https://jackaudio.org/api/ (group__TimeFunctions, group__ClientCallbacks, group__ServerControl) — `sources/stack/linux/jack_time.txt`, `sources/stack/linux/jack_callbacks.txt`, `sources/stack/linux/jack_server_ctl.txt`
- **JACK-COPYING.** jack2 COPYING — `sources/stack/linux/jack2_copying.txt`
- **PW-CONF, PW-PROPS, PW-TIME, PW-JACK.** https://docs.pipewire.org (pipewire.conf(5), pipewire-props(7), struct pw_time, pw-jack(1); version 1.6.12) — `sources/stack/linux/pw_conf.txt`, `sources/stack/linux/pw_props.txt`, `sources/stack/linux/pw_time.txt`, `sources/stack/linux/pw_jack.txt`

---

## 8. Helper scripts

All in `sources/stack/scripts`:
- `scripts_archive/research_helpers/stack/fetch.sh` — curl downloader with a generic browser user-agent
- `scripts_archive/research_helpers/stack/html2text.py` — HTML to text conversion
- `scripts_archive/research_helpers/stack/body.sh` — prints the article body of Microsoft Learn pages
- `scripts_archive/research_helpers/stack/json_strings.py` — extracts text from pages rendered by JavaScript
- `scripts_archive/research_helpers/stack/render_pdf.py` — PyMuPDF rendering at dpi=160, plus a page-locating mode
- `scripts_archive/research_helpers/stack/gh_summary.py` — summarises the GitHub release metadata
- `scripts_archive/research_helpers/stack/apple_doc_text.py` — reads Apple documentation JSON
- `scripts_archive/research_helpers/stack/locate.sh` with `scripts_archive/research_helpers/stack/locate_spec.txt` and `scripts_archive/research_helpers/stack/locate_spec2.txt` — the line locators used in this report
- the `list_*.txt` URL lists in the same folder