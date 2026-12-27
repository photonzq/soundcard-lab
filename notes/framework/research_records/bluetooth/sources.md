# Sources on Bluetooth audio devices under Windows, for framework_plan.md Section 163

The sources behind Section 163 of the plan, with what each says and how it was read. Microsoft's pages were read in
their source files (MicrosoftDocs on GitHub) or on learn.microsoft.com, the engine's code in the repository at main
fe8cb824. Statements under "Inferences" are reasoning from these sources, not measurements; no Bluetooth device was
at hand, and nothing was built or run.

## Microsoft's pages

- "Bluetooth Classic audio" (`windows-driver-docs-pr/bluetooth/bluetooth-classic-audio.md`, dated 14 November 2024)
  [W26]:
  - A2DP: stereo playback only; SBC required of every device and host; the codecs in Windows' order of choice, aptX
    Adaptive (lossless; Windows 11 24H2, select devices with compatible Qualcomm radios), AAC (Windows 11 21H2; not in
    Windows 10), aptX Classic (Windows 10 1507, Windows 11 21H2), SBC (the same); the first that both support is taken.
  - HFP: concurrent mono capture and mono playback; wideband 16 kHz (mSBC; Windows 10 1703, Windows 11 21H2, some
    devices falling back to narrowband with select radios), narrowband 8 kHz (Windows 10 1507, Windows 11 21H2); the
    page's glossary names SBC for narrowband.
  - Windows 10: up to three endpoints, "{Device Name} Stereo" (A2DP output), "{Device Name} Hands-Free" (HFP output
    and input); while the hands-free endpoints are used the device runs HFP and audio to the stereo output is discarded.
  - Windows 11: one output and one input endpoint (only an output for an A2DP-only device); HFP when an application
    opens the input or creates an output stream of the category Communications, A2DP otherwise; Windows resamples to
    the profile in use; the device switches back to A2DP once the microphone is closed and media still plays.
  - No word on exclusive mode, latency or how the device matches its rate.
- "Bluetooth Low Energy (LE) Audio" (`windows-driver-docs-pr/bluetooth/bluetooth-low-energy-audio.md`, dated 5 May
  2025) [W27]: introduced in Windows 11 22H2 (KB5026446); ACX drivers; LC3 in software or on the DSP or controller;
  frames of 7.5 and 10 ms both required; "Audio format requirements": unicast render for media to a stereo device at
  48 kHz (80 or 96 kbps), 32 kHz (64 kbps), 24 kHz (48 kbps), two channels, 16 bits; to a single earbud the same in
  mono and 16 kHz (32 kbps); voice render and capture mono at 32, 24 or 16 kHz (64, 48 or 32 kbps); the raw
  signal-processing mode not supported, so drivers advertise no format for it.
- "Bluetooth Classic audio accessories (BR/EDR transport)" (design guidelines, read on learn.microsoft.com) [W28]:
  A2DP 1.3 or newer; AVRCP 1.6.2, absolute volume: the accessory changes its audible volume on Windows'
  SetAbsoluteVolume and mutes fully at 0; HFP 1.8; Windows 11 unifies the HFP and A2DP render endpoints.
- IAudioClient::IsFormatSupported and IAudioClient::Initialize (`sdk-api-src/content/audioclient/`, both dated
  5 December 2018) [W29]: exclusive mode, S_OK or `AUDCLNT_E_UNSUPPORTED_FORMAT`; Initialize,
  `AUDCLNT_E_EXCLUSIVE_MODE_NOT_ALLOWED` when the user has disabled exclusive use.
- "Audio signal processing modes" (`windows-driver-docs-pr/audio/audio-signal-processing-modes.md`, dated 26 March
  2025) [W30]: raw mode, no signal processing applied; the stream categories, Communications for voice calls.

## Third-party sources

- FlexASIO's FAQ, "How reliable are the latency numbers reported by FlexASIO?" (github.com/dechamps/FlexASIO,
  FAQ.md) [L10]: reported latency usually leaves out the underlying hardware; over Bluetooth it leaves out the
  Bluetooth stack and is far too low.
- QuantAsylum's PyQa40x at commit b893859 (27 May 2026) [M23]: `bluetooth.py` finds a Bluetooth output by name
  through PyAudio; `analyzer.py` plays the stimulus on it in a background thread while the analyzer records (lines 150
  to 168); `LibTest/PyQa40x_acoustic_chirp_spl_bt.py` plays a chirp in dBFS through the device and windows the
  acoustic response around the impulse response's peak.

## The engine's code (main fe8cb824)

- `engine/src/wasapi_devices.cpp`, line 90: `EnumAudioEndpoints(flow, DEVICE_STATE_ACTIVE, ...)`, every active
  endpoint, whatever its connection.
- `engine/src/wasapi_stream.cpp`: raw mode only where the endpoint reports support (lines 215 to 226); exclusive mode
  tries I24 in 32, I32, I24, I16 and F32 (line 254) and refuses with "no format accepted in exclusive mode ..." (line
  268); shared mode takes the mix format or asks for floats with Windows' resampler (lines 272 to 280); a device
  invalidated mid-stream ends the loop as a lost device.
- `engine/apps/engine_main.cpp`: the duplex loop's conditions (lines 709 to 718: exclusive, event-driven, one rate,
  one device by container ID); a lost stream kept with its results until reopened (from line 5201; plan Section 61).
- `engine/src/fra_run.h`, lines 89 to 93: the pilot searched for over the buffering plus 0.5 s, `--pilot-search-s` for
  a longer path such as a wireless link.

## Inferences

- Shared mode opens any Bluetooth endpoint; whether exclusive mode does is the driver's, and the engine's refusal
  cannot say which of the two causes it is.
- The engine's output alone keeps a Classic device in A2DP; opening its input moves it to HFP.
- The radio delay is absent from every latency figure the engine reads; the methods that read the delay from the
  response (stepped sine with a widened pilot search, the impulse method, the synchronised sweep) cope, the fixed
  alignment checks do not.
