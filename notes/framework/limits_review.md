# Limits a user can hit, and which of them are needed

The user asked why the frequency-response page stopped at 127 points, said that the number should have no limit, and
asked for an overview of other limits of that kind so that they could be removed. This note is that overview. Each
entry names the limit, its value, where the code sets it, and what forces it. The entries fall into three groups:

- **A, arbitrary:** nothing in the program needs the value; a validation or a page's input field sets it.
- **B, a fixed buffer:** a compile-time array, a results slot sized when the input opens, or a field of the 256-byte
  command record holds it; the buffer could be made larger or dynamic, at the cost of a change in the layout.
- **C, genuine:** a physical bound (Nyquist, full scale), a field width of a file format, or a guard against
  exhausting memory.

The 127-point limit of the stepped sine and the 1024-step limit of the generator's step schedule under it are removed
(framework_plan.md, Section 57), and so are the limits the user picked from groups A and B (Table 117 there).
The tables below are the survey as it was taken; the rows removed since are those of the Removed table. The survey covered
`engine/src`, `engine/apps`, `gateway/src` and `frontend/web`; vendored code (CivetWeb, yyjson) was left out. Line
numbers are those of main when the survey ran and drift as the files change.

## Removed

| Limit | Was | Where | Now |
|---|---|---|---|
| Stepped-sine points (FRA page, Impedance page) | 2 to 127 | `engine/src/results_layout.h` (`kFraMaxPoints` 128), `engine/src/fra_run.cpp`, `gateway/src/impedance.cpp`, `fra.html`, `impedance.html` | 2 or more; the table travels in windows of 128 columns (plan Section 57) |
| Steps of a stepped-sine source | 1024 | `engine/src/generator.h` (`kMaxSteps`) | allocated to the run's length |
| The user's picks: the FRA's and the Impedance page's timing, frequency, level, sweep and sequence ranges; the main page's setting caps; the generator's; the Sweeps page's | see group A | as listed there | removed, each keeping only its genuine bound (plan Section 57, Table 117) |
| Scope span, scope points, spectrum FFT | 1 s, 8192, 262144 | `engine_main.cpp`, `main_page.cpp` | 10 s, 131072, 524288 (the user's sizes; plan Section 57) |
| Impedance spot CSV | the page's last hour | `impedance.js` | the lock-in's recording on disk, any length (`/impedance/spot.csv`; plan Section 57); the strip chart keeps its hour |

## A. Arbitrary limits

### Engine

| Limit | Value | Where | Forced by |
|---|---|---|---|
| Stepped-sine settle | 10 to 2000 ms | `fra_run.cpp` (prepare_steps) | nothing |
| Stepped-sine minimum dwell | 50 to 2000 ms | `fra_run.cpp` (prepare_steps) | nothing; the ring check after it is the real bound |
| FRA start frequency | at least 10 Hz | `fra_run.cpp` | nothing (the dwell grows to 16 periods) |
| FRA stop above start (sweep, periodic, external) | at least 10 Hz | `fra_run.cpp` | nothing |
| FRA stimulus | at least -75 dBFS | `fra_run.cpp`; `fra.html`, `impedance.html`; `impedance.cpp` (clamp -75 to 0) | nothing |
| Sweep length | 0.25 to 8 s | `fra_run.cpp`; `fra.html` | nothing (the swept record has its own cap, below) |
| Decay tail | 0.05 to 5 s | `fra_run.cpp`; `fra.html` | nothing (the impulse slot is the bound, group B) |
| Periodic and MLS sequence order | 10 to 17 | `fra_run.cpp`; `fra.html` | nothing; the impulse slot would hold order 19 |
| External-trigger timeout | 0.25 to 60 s | `fra_run.cpp`; `fra.html` | nothing |
| Swept record | 2^20 frames (about 5 s at 192 kHz) | `fra_run.cpp` (`kMaxSweepRecord`) | nothing; the record is a dynamic vector |
| Scope triggered-average count | 0 to 10^6 | `engine_main.cpp`; `main_page.cpp`; `index.html` | nothing |
| Spectrum overlap | 0 to 0.875 | `engine_main.cpp`; `main_page.cpp` | nothing |
| Persistence pictures | 0.5 to 100 per second | `engine_main.cpp`, `live.cpp`; `main.cpp` (`--persist-rate`) | nothing |
| File-playback gain | at most +20 dB | `engine_main.cpp`; `generator.html` | nothing |
| Pass-through gain | -60 to +40 dB | `engine_main.cpp`; `generator.html` | nothing |
| Pass-through margin | 0 to 50 ms | `engine_main.cpp` | nothing |
| Lock-in means before each output | 1 or 2 | `engine_main.cpp`, `lockin.cpp` | nothing |
| Lock-in filter poles | 0 to 4 | `lockin.cpp` | nothing |
| Fast-demodulator poles | 1 or 2 | `feedback.cpp` | nothing |
| Lock-in statistics window | at most 10^6 s | `engine_main.cpp` | nothing |
| MLS order (Generator page) | 2 to 20 | `gen_commands.cpp`; `generator.html`, `index.html` | nothing |
| Arbitrary table at the native rate | 262144 samples (about 5.5 s at 48 kHz) | `gen_commands.h` (`kMaxArbTable`), `engine_main.cpp`, `arb_table.cpp` | nothing; the engine copies it into a vector |
| Cycle-mode table | 3 to 4096 samples (2047 harmonics) | `gen_commands.h`, `gen_commands.cpp` | nothing (cost per harmonic per frame) |

### Gateway

| Limit | Value | Where | Forced by |
|---|---|---|---|
| Scope holdoff | 0 to 1 s | `main_page.cpp`; `index.html` | nothing |
| Persistence length | 0.01 to 10^6 records or seconds | `main_page.cpp` | nothing |
| Measurement harmonics | 1 to 50 | `main_page.cpp`; `index.html` | nothing (results in a vector) |
| Spectrum average count / time | 1 to 10^7 / 1 ms to 86400 s | `main_page.cpp` | nothing |
| Spectrogram FFT length | 256 to 16384 | `processing.cpp`; `index.html` | nothing (vectors) |
| Spectrogram rows | at most 100 per second; at most 2000 waiting for a slow page | `processing.h` | a choice of rate and of the slow-link design |
| Generator-page preview | span 0.1 ms to 1 s; channel 0 to 63; FFT 256 to 65536; averages 0 to 1000; pixels 100 to 4000 | `preview.cpp`; `generator.html` | nothing (the span's 1 s is also the preview history, group B) |
| Page display rate | 0 to 120 frames per second | `gw_core.cpp` | nothing |
| Histogram bins | powers of two, 64 to 4096 | `histogram.cpp` | nothing (vectors) |
| Histogram window | 0, 1 or 10 s only | `histogram.cpp` | nothing |
| Sweeps page steps | at most 2000 (levels times frequencies) | `sweep_calc.h`, `sweep_calc.cpp`; `sweeps.js` | nothing (vectors) |
| Sweep settling / dwell | 10 ms to 10 s / 20 ms to 5 s | `sweep_calc.h`, `sweeper.cpp`; `sweeps.html` | nothing |
| Sweep levels | -140 to 0 dBFS | `sweep_calc.h`, `sweep_calc.cpp` | 0 is full scale; -140 nothing |
| Impedance frequencies, spot time constant, settle, dwell | 1 Hz to 1 MHz; 1 ms to 100 s; 10 to 2000 ms; 50 to 2000 ms | `impedance.cpp`; `impedance.html` | nothing (Nyquist is the real bound) |
| Set and calibration names | at most 60 characters | `impedance.cpp`, `calibration.cpp`; `impedance.js` | nothing |
| Compensation tolerance | 0.005 to 3 dB | `calibration.cpp`; `calibration.html` | nothing |
| Generator-filter Q / peak and shelf gain / graphic EQ | 0.1 to 100 / ±30 dB / ±18 dB, 1 or 3 bands per octave | `genfilter_design.cpp`; `filterblocks.js` | nothing |
| Custom filter response | 1 to 256 points, ±60 dB | `genfilter_design.cpp` | nothing |
| Butterworth order (generator and input filters) | 1 to 8 | `genfilter_design.cpp`, `input_filter.cpp`; `filterblocks.js` | nothing in second-order sections; the section count is group B |
| Delta burst level / length | -60 to -6 dBFS / 0.1 to 2 s | `delta.cpp`; `lockin.html` | nothing |
| Recording pre-trigger clamp | 0 to 3600 s | `record.cpp`; `record.js` | nothing; the ring is the real bound (group B) |
| Streams per recording | two | `record.cpp` | a choice of file layout |
| Recording name / data-folder names | 64 / 80 characters | `record_files.cpp`, `files_data.cpp` | nothing |
| Snapshots kept in memory | 20 | `files_data.h` | nothing |
| Lock-in history and meters log on disk | 10 s to 1000 h | `files_data.h`, `files.cpp`, `meters.cpp`; `lockin.html`, `meters.html`, `meters.js` | nothing (disk) |
| Meters log traces | channels below 64 only | `meters.cpp` | nothing |
| File playback | at most 64 channels in the file | `arb_stream.cpp` | nothing |
| Simultaneous connections | 64 threads | `server.cpp` (CivetWeb `num_threads`) | a server setting |
| `--series-age` / `--tcp-unsent` | 0 to 3600 s / 0 to 16 MiB | `main.cpp` | nothing |
| Calibration page fields | frequency 20 to 20000 Hz; tone -60 to 0 dBFS; calibrator 40 to 140 dB SPL; boost 0 to 30 dB | `calibration.html`, `calibration.js` | nothing (browser only) |

### Pages only

| Limit | Value | Where | Forced by |
|---|---|---|---|
| Spectrogram history | 4096 rows, 64 MB | `app.js` | browser memory |
| Lock-in strip chart and X-Y history | 100000 frames | `lockin.js` | browser memory |
| Meters panel history / trend | 300 values / 3600 s per trace, 6 traces, 2 units | `meters.js` | a drawing choice |
| Impedance spot strip and CSV | 3600 s | `impedance.js` | nothing |
| Lock-in input channels | 1 to 32 | `lockin.html` | nothing (the engine checks the device's count) |
| Sweeps page fields | points per decade 1 to 100; level step 0.1 to 60 dB; THD+N target 0.0001 to 100 %; stops | `sweeps.html` | nothing |
| Thiele-Small inputs | Re, Dd, Sd, mass, Vb ranges | `impedance.html` | nothing |
| Periodic noise and multitone period | 4096 to 262144 offered | `generator.html`, `index.html` | nothing; the engine takes any power of two from 16 |
| Duty cycle | 1 to 99 % | `generator.html`, `index.html` | nothing |

## B. Limits held by a fixed buffer

| Limit | Value | Where | Buffer |
|---|---|---|---|
| Tones of the tone generator | 4 (tone and tones 2 to 4) | `gen_commands.h` (`kMaxTones`); `generator.js`, `lockin.html`, `main_page.cpp`, `meters.cpp` | fixed arrays in `GenCommandQueue`, the filter slots (`kGfSlots` 13) |
| Source rows on the Generator page | 8, two of them kept for inputs 1 and 2 | `gen_commands.h` (`kMaxSourceSlots`); `generator.h`, `generator.cpp`, `preview.cpp`, `generator.js` | fixed arrays and filter slots |
| Sources playing at once | 16, cross-fades included | `generator.h` (`kMaxSources`) | `Source src[16]` |
| Multitone tones | 1 to 4 | `gen_commands.cpp`, `engine_main.cpp`; `generator.cpp`, `app.js`, `generator.js` | `tone_freq[4]`, and the pairs travel as text in the command's 64 bytes |
| File playback channels or rows | 8 | `playback.h` (`kPlaybackMaxChannels`); `generator.cpp`, `stream_play.h` | the playback ring's header |
| Generator filter | 48 sections (8 parallel), 4095 taps; 1023 taps for streaming kinds | `gen_filter.h`; `genfilter_design.h`, `filterblocks.js` | `sos[48][5]`, `fir[4095]`; the 1023 is a render-thread budget |
| Generator command queue | 64 pending changes | `gen_commands.h` (`kGenQueue`) | a ring |
| Scope span | 1 s | `engine_main.cpp`; `main_page.cpp`, `index.html` | the trace buffer and slots sized at the sample rate when the input opens |
| Scope points per channel | 8192 (pixels 100 to 4000) | `engine_main.cpp` (`kScopePoints`); `main_page.cpp` | the scope slot |
| Spectrum FFT length | 16 to 262144 | `engine_main.cpp` (`kMaxNfft`); `main_page.cpp`, `index.html` | the spectrum slot |
| Persistence picture | 1600 × 800, first 8 channels | `persistence.h`; `main_page.cpp` | the persistence slot |
| Generator-page preview span | 1 s | `processing.cpp`, `preview.cpp` | the preview history (2.2 × rate) |
| Impulse response and decay tail | 524288 frames | `results_layout.h` (`kImpulseMaxFrames`), `fra_run.cpp` | the impulse slot |
| Dwell, period, sweep record, tail, pass-through latency, recording pre-trigger | the rings (`--ring-seconds`, 10 s) | `fra_run.cpp`, `engine_main.cpp`, `record.cpp` | the input and output rings, sized at start |
| Harmonics read | 1 to 10 | `harmonics.h` (`kHarmonicsMax`); `sweep_calc.h`, `sweeper.cpp`, `sweeps.html`, `meters.html` | fixed arrays, the harmonics slot's 25 columns, the meters' 48 |
| Meters | at most 16 input channels; **more and the meters do not start at all** | `meters.h` (`kMeterMaxChannels`), `meters.cpp` (`meters_init`) | `ch[16]`, `row[16*48]` |
| Lock-in | 8 demodulators, 2 PLLs, 2 fast demodulators | `lockin.h`, `feedback.h`; `lockin.h` (gateway), `files_data.h`, `lockin.js` | fixed arrays, the lock-in slot and stream |
| Input filter | 16 sections and 255 taps per channel; 32 channels | `input_filter.h`; gateway `input_filter.h`, `filters.js` | `sos[16][5]`, `taps[255]`, `ch[32]` and a 32-bit mask |
| Calibration compensation | 16 sections less those of the input filter | `calibration_calc.h`; `calibration.html` | the input filter's sections |
| Command record text / reply | 63 bytes (endpoint ids, microphone names, mapping names) / 31 characters | `command_ring.h` | `text[64]`, `reply[32]` |
| Engine clients / stream slots | 16 / 8 | `command_ring.h`, `shm_layout.h` | the control mappings |
| Devices, input controls, routes, control steps | 32, 16, 8, 128 | `device_list.h`, `input_controls.h` | fixed lists |
| HDA codec parse (Linux) | 96 nodes and controls, 16 connections, 4 codecs | `codec_parse.h` | fixed arrays (extras dropped) |
| Effects journal, clip counts | 32 endpoints, 32 outputs | `sysfx_journal.h`, `output.h` | fixed arrays |

## C. Genuine limits

| Limit | Where | Why |
|---|---|---|
| Frequencies below $f_s/2$; harmonics below $0.49 f_s$; filter corners 0.1 Hz to $0.45 f_s$ | generator, lock-in, FRA, harmonics, filter design | Nyquist |
| Stepped frequencies distinct as float32 ("Too many points for the range.") | `fra_run.cpp` | the resolution of the table's frequency row |
| Levels at most the output limit or 0 dBFS; ±1 FS fields | FRA, generator, histogram | full scale |
| External trigger level $10^{-5}$ to below 1 FS | `fra_run.cpp` | full scale |
| Outputs 1 to 32 in a channel mask | FRA, generator, impedance, calibration, pages | a 32-bit mask (a 64-bit one would lift it) |
| Periods averaged 1 to 65535 | `fra_run.cpp`, `fra.cpp` | 16 bits of `iargs[0]`, bit 16 the rms flag (the 64-bit field has room) |
| Harmonics command channel mask | `harmonics_command.cpp` | 16 bits of an `iarg` (room to widen) |
| FAT32 files; WAV RIFF size; WAV export channels and byte rate | `record.cpp`, `record_files.cpp` | file-format fields (RF64 beyond RIFF) |
| Raw frames before resampling a WAV for the arbitrary table | `arb_table.cpp` (`kMaxRawFrames`, about 87 s at 48 kHz) | a memory guard |
| Lock-in history in RAM; statistics window; playback ring; filter time responses | `files_data.h`, `lockin.cpp`, `playback.h`, gateway `input_filter.h` | memory guards |
| Real-time priority 0 to 99 | `engine_main.cpp` (`--rt-priority`) | Linux's SCHED_FIFO range |
