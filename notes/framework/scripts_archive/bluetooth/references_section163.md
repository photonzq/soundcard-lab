- [W26] Microsoft, "Bluetooth Classic audio" (Windows driver documentation, dated 14 November 2024): A2DP for stereo
  output only, the codecs and the versions of Windows that carry them, the first codec that both sides support taken;
  HFP for mono in both directions, wideband speech at 16 kHz (mSBC) and narrowband at 8 kHz; Windows 10's three
  endpoints, the stereo output's audio discarded while HFP runs; Windows 11's single output and input, HFP while the
  input is open or a stream of the category Communications plays, every stream resampled to the profile in use, A2DP
  again once the microphone is closed; read 26 December 2026.
  https://learn.microsoft.com/windows-hardware/drivers/bluetooth/bluetooth-classic-audio
- [W27] Microsoft, "Bluetooth Low Energy (LE) Audio" (Windows driver documentation, dated 5 May 2025): introduced in
  Windows 11 version 22H2; drivers in the ACX framework; LC3 in frames of 7.5 or 10 ms; section "Audio format
  requirements", the unicast render formats for media and voice and the capture formats, and no format in the raw
  signal-processing mode; read 26 December 2026.
  https://learn.microsoft.com/windows-hardware/drivers/bluetooth/bluetooth-low-energy-audio
- [W28] Microsoft, "Bluetooth Classic audio accessories (BR/EDR transport)" (Windows hardware design guidelines):
  A2DP 1.3 or newer; AVRCP 1.6.2 with absolute volume, the audible volume changed when Windows sends a new value and a
  full mute at 0; HFP 1.8, and Windows 11's single speaker endpoint for HFP and A2DP; read 26 December 2026.
  https://learn.microsoft.com/windows-hardware/design/accessory-guidelines/bluetooth-accessory-guidelines/bluetooth-accessory-guidelines-classic-audio
- [W29] Microsoft, IAudioClient::IsFormatSupported and IAudioClient::Initialize (audioclient.h, both dated 5 December
  2018): in exclusive mode the format check returns S_OK or `AUDCLNT_E_UNSUPPORTED_FORMAT`; Initialize returns
  `AUDCLNT_E_EXCLUSIVE_MODE_NOT_ALLOWED` when the user has disabled exclusive use of the device.
  https://learn.microsoft.com/windows/win32/api/audioclient/nf-audioclient-iaudioclient-isformatsupported ;
  https://learn.microsoft.com/windows/win32/api/audioclient/nf-audioclient-iaudioclient-initialize
- [W30] Microsoft, "Audio signal processing modes" (Windows driver documentation, dated 26 March 2025): the raw mode,
  in which no signal processing is applied to a stream; the stream categories, Communications for voice calls.
  https://learn.microsoft.com/windows-hardware/drivers/audio/audio-signal-processing-modes
- [M23] QuantAsylum, PyQa40x (Python library for the QA40x analyzers), commit b893859 of 27 May 2026:
  `src/PyQa40x/bluetooth.py` (a Bluetooth output found by its name and opened through PyAudio),
  `src/PyQa40x/analyzer.py` (the stimulus played on it while the analyzer records, lines 150 to 168),
  `LibTest/PyQa40x_acoustic_chirp_spl_bt.py` (a chirp in dBFS through the Bluetooth device, the acoustic response
  windowed around the impulse response's peak). https://github.com/QuantAsylum/PyQa40x
