## 110. ASIO in the engine: one duplex stream that feeds the existing rings, chosen and sized in the Settings dialog

The user asked for a plan to bring ASIO into the engine under the ASIO SDK's GPLv3 licence, with the changes to the
pages that choosing ASIO and setting buffer lengths need. ASIO would give the engine what the investigation of the
E2x2's frame drops found missing under Windows (`e2x2_frame_drops.md`, Section 10.7): one callback that hands over the
input and the output of the same period, every channel of an interface in one stream, no Windows audio engine in
between, and the driver's own latencies and sample position. It would not change the driver's USB layer below it. This
section describes how the engine runs audio now, what the SDK defines, the proposed design, the choices it leaves to
the user, and the work in phases. Nothing is built.

### 110.1 The engine runs one compiled-in backend per platform, with separate capture and render threads

The engine chooses its audio backend when it is compiled, not when it runs. `engine/src/audio.h` makes the Windows
stream an alias, `using AudioStream = WasapiStream;` (line 25), with the wrappers `audio_open`, `audio_capture_loop`,
`audio_render_loop` and the others calling the WASAPI functions (lines 20 to 49); on Linux it includes
`alsa_stream.h` instead (lines 51 to 55). There is no interface or table of functions, and CMake builds either the
WASAPI or the ALSA sources (`engine/CMakeLists.txt`, lines 134 to 163).

A stream is described by `StreamConfig` (`engine/src/stream_types.h`, lines 26 to 42): the device's identifier, shared
or exclusive, event- or timer-driven, the rate, the channels, the format, the buffer, the poll interval and the period.
WASAPI in exclusive event-driven mode takes a buffer equal to its period, the device's default period unless
`--buffer-ms` sets it and never less than its minimum period; timer-driven it takes 200 ms; shared it takes 20 ms
event-driven or 200 ms timer-driven (`engine/src/wasapi_stream.cpp`, lines 241 to 277). ALSA takes a period of 10 ms
and a buffer of four periods for the input and three for the output when event-driven, and a buffer of 200 ms with a
period of at most 10 ms when timer-driven (`engine/src/alsa_stream.cpp`, lines 155 to 172).

Capture and render each run in a thread of their own. The capture loop hands interleaved packets in the device's
format to `ingest_packet(in, data, frames, device_position, qpc_100ns, flags)` (`engine/src/ingest.h`, lines 142
and 143), whose comment already names "a later ASIO" loop among its callers (lines 2 and 3); the render loop takes its
samples from `output_render(o, frames, play_position, qpc_100ns, flags)` and reports the frames it could not write
with `output_skip` (`engine/src/output.h`, lines 83 to 86). The two streams start one after the other
(`engine/apps/engine_main.cpp`, lines 1283 and 1284), each counting its own frames from zero, and the program links
them afterwards by the offset $\Delta$ of Eq. (14), measured for each pair of sessions (Section 18; Section 24.3,
Eq. 43).

The engine's options choose the devices (`--capture-device`, `--render-device`), the mode of each direction
(`--capture-shared`, `--render-exclusive` and the like), the rate (`--rate`), the waiting (`--event` or `--timer`)
and the buffers (`--buffer-ms`, `--poll-ms`, the output queue `--queue-ms` of 100 ms and the rings `--ring-seconds`)
(`engine/apps/engine_main.cpp`, lines 213 to 243 and 270 to 355). The pages reach the device, the mode and the rate
through the commands 60 (`INPUT_REOPEN`) and 64 (`OUTPUT_REOPEN`) (`interfaces.md`, Section 5), which the gateway's
`input` and `output` messages send (`gateway/src/generator.cpp`, lines 1298 to 1396), and none of the buffer options.
The device list's records (`engine/src/device_list.h`, lines 20 to 31; 416 bytes each, version 1) carry an
identifier, a name, the mix rate and channels and the exclusive formats and rates, and no backend. The Settings
dialog behind the gear (Section 78) offers the input's device, mode and rate, the output's device, mode and rate and
the buttons that reopen them (`frontend/web/settings.js`, lines 92 to 110); no control anywhere sets a buffer, the
waiting or a period, and the stream's line only shows "buffer N frames" (`frontend/web/app.js`, lines 2332 to
2338). A preset's `audio_interface` section holds the name, mode and rate of each direction (`preset_file_format.md`,
Section 6).

### 110.2 The ASIO SDK holds one driver per program, buffers of the driver's sizes, and a callback with position and time

The SDK's host interface, version 2.3 [L3], defines what an ASIO host does:

- **Drivers are COM objects listed in the registry.** Each driver has a key under
  `HKEY_LOCAL_MACHINE\SOFTWARE\ASIO` with a CLSID and a description; the SDK's list initialises COM with
  `CoInitialize` and creates the driver with `CoCreateInstance` (`host/pc/asiolist.cpp`). Its `AsioDrivers::loadDriver`
  removes the current driver before it loads another, so a host holds one driver at a time (`host/asiodrivers.cpp`).
- **The driver names the buffer sizes.** `ASIOGetBufferSize` returns a minimum, a maximum, a preferred size and a
  granularity, $-1$ meaning powers of two from the minimum to the maximum; when the minimum and the maximum are equal,
  the preferred size equals them and the granularity is 0. `ASIOCreateBuffers` accepts only one of these sizes and
  answers `ASE_InvalidMode` otherwise, and it allocates two halves for each channel the host activates.
- **A callback per half.** After `ASIOStart` the driver calls `bufferSwitchTimeInfo`, or `bufferSwitch`, once per half,
  with the index of the half to read and to fill; the other output half goes to the hardware whether it was filled in
  time or not. Its `ASIOTime` carries the sample position, zero at `ASIOStart`, and a system time in nanoseconds that on
  Windows "must be derived from timeGetTime()".
- **The driver asks, the host acts.** `asioMessage` brings the driver's requests: `kAsioResetRequest` asks the host to
  close the driver and open it again, as after a change in the driver's own settings; `kAsioResyncRequest` reports lost
  sync; `kAsioLatenciesChanged` asks the host to fetch the latencies again; `kAsioOverload` reports an overload;
  `kAsioBufferSizeChange` is "not yet supported", the reset request being the way to a new size.
- **Latencies and settings.** `ASIOGetLatencies` gives the input latency, the age of the first frame of the input half
  when the host reads it, and the output latency, the time from the buffer switch until the half filled then sounds.
  `ASIOControlPanel` asks the driver to open its own settings window. `ASIOGetChannelInfo` gives each channel's name,
  sample type and group; the sample types include 16-, 24- and 32-bit integers, 32-bit containers of 16 to 24 bits, and
  32- and 64-bit floats.

### 110.3 The design: a duplex ASIO stream that calls the ingest and the output once per half

Figure 344 shows the proposed design, and Table 267 compares it with the WASAPI and ALSA paths of Section 110.1. With
`ENGINE_WITH_ASIO` on, the Windows engine gets a second backend, chosen when it runs:

1. **The backend is chosen at run time.** `audio.h` dispatches on a backend tag in the stream, WASAPI or ASIO, instead
   of a type alias; with the option off the engine compiles and runs as today.
2. **A control thread owns the driver.** One thread, initialised as a COM single-threaded apartment, running a message
   loop and owning a hidden window whose handle goes to `ASIOInit` as `sysRef`, makes every call to the driver:
   listing, loading, initialising, describing, creating and disposing the buffers, starting, stopping and the control
   panel. The engine's main thread asks it through a small queue and waits for the answer. The SDK keeps one driver in
   global state; it creates the drivers from a thread it initialises with `CoInitialize`, while the engine's threads
   join the multithreaded apartment (`engine/src/platform_win.cpp`, lines 83 and 92); and a driver's settings window
   needs a thread that runs messages.
3. **One callback feeds both slots.** In each callback the stream converts the active input channels of the filled
   half to floats, interleaves them into a buffer allocated when the stream opens, and calls `ingest_packet` with the
   sample position as the device position; then it calls `output_render` for the same number of frames, converts and
   de-interleaves the result into the output half the driver names, and calls `ASIOOutputReady` where the driver
   supports it. Capture and render thus count the same frames in the same call, and $\Delta$ between them follows
   from the driver's latencies (Eq. 447) instead of being measured for each pair of sessions.
4. **The time of a packet.** The ingest takes the time of a packet's first frame. With $t_\mathrm{cb}$ the time of
   QueryPerformanceCounter at the callback's entry, the clock of the WASAPI path (`engine/src/ingest.h`, line 143),
   and $L_\mathrm{in}$ the driver's input latency, the age of that frame when the host reads it [L3],

   $$
   t_0 = t_\mathrm{cb} - \frac{L_\mathrm{in}}{f_s} . \tag{446}
   $$

   For $L_\mathrm{in} = 2048$ frames at $f_s = 192$ kHz,
   $t_0 = t_\mathrm{cb} - 2048 / 192\,000\ \mathrm{s} = t_\mathrm{cb} - 10.67$ ms. The driver's own system time, from
   `timeGetTime`, moves in steps of a millisecond, too coarse for the ingest's checks; it is kept as a second reading.
5. **Drop-outs and the driver's requests.** A driver that misses periods moves its sample position forward; Thesycon's
   does so since version 4.86.0, and skips the missed callbacks instead of calling them in a burst [U28]. The ingest
   already treats a jump of the device position as a gap, fills it with zeros and counts it (`engine/src/ingest.cpp`,
   lines 320 to 335), and the render side reports the frames it could not write with `output_skip`.
   `kAsioResyncRequest` and `kAsioOverload` become engine events written to the console log. A reset request sets a
   flag in the callback, and the control thread then stops, disposes, closes, loads and opens the driver again, outside
   the callback (Figure 345); the engine marks a new session, as after any reopening.
6. **One driver, one rate, one buffer size.** Both directions use the same driver, rate and buffer size, and a change
   of any of them reopens both, as the linked reopening of an ALSA card does (`reopen_pair`,
   `engine/apps/engine_main.cpp`, lines 1409 to 1444).
7. **The fast path runs in the callback.** `ingest_packet` runs the fast demodulators (`fast_feed`,
   `engine/src/ingest.cpp`, line 373) and `output_render` the controller (`ctl_render`, `engine/src/output.cpp`, lines
   104 to 155), so in the ASIO stream both run in the driver's callback, the demodulators first: the open design of
   Section 24.2 comes with it. The callback must then finish within one half, $N / f_s$ for a buffer of $N$ frames;
   the engine's work per packet is bounded and allocates nothing, which the checks must confirm by timing the callback
   in every call.

The driver's latencies also fix the loop's delay. A frame written at position $p$ in a callback sounds
$L_\mathrm{out}$ after the buffer switch, and the input frame of the same position $p$ was taken $L_\mathrm{in}$
before it, so the input frame taken when output frame $p$ sounds has the position $p + D$, with

$$
D = L_\mathrm{in} + L_\mathrm{out} \tag{447}
$$

frames: the driver's share of every loop's delay, constant while the stream runs. For
$L_\mathrm{in} = L_\mathrm{out} = 2048$ frames, $D = 4096$ frames, $4096 / 192\,000\ \mathrm{s} = 21.3$ ms at
192 kHz; for 64 frames, $D = 128$ frames, 0.67 ms.

![Figure 344](figures/framework_asio_structure.png)

*Figure 344. The proposed ASIO stream: the control thread, a single-threaded COM apartment with a message loop and a
hidden window, makes every call to the driver; the driver's callback reads the input half into the ingest and fills
the output half from the output's render, both of which the engine already has; the main thread asks the control
thread for openings and reopenings and serves the driver's reset requests through it. Script:
`scripts_archive/asio_plan/fig_asio_plan.py`.*

![Figure 345](figures/framework_asio_lifecycle.png)

*Figure 345. The ASIO stream's states: listed, loaded (`ASIOInit`), prepared (`ASIOCreateBuffers`) and running
(`ASIOStart`), and the way back on a stop, a reset request or a change of rate or buffer. Script:
`scripts_archive/asio_plan/fig_asio_plan.py`.*

*Table 267. The engine's audio path today and with the proposed ASIO stream.*

| Property | WASAPI and ALSA today (Section 110.1) | The ASIO stream |
|---|---|---|
| Choice of backend | At compile time, one per platform | At run time on Windows, WASAPI or ASIO |
| Threads | A capture thread and a render thread | The driver's callback for both directions, and a control thread for the driver |
| Input and output | Two streams, started one after the other, each counting from zero | One driver, one rate, one buffer size, one count of frames |
| Offset $\Delta$ between them | Measured for each pair of sessions (Section 24.3) | $L_\mathrm{in} + L_\mathrm{out}$, from the driver (Eq. 447) |
| Channels | The device's mix channels, or two on Linux | Every channel the driver offers, named by the driver |
| Buffer | `--buffer-ms` and the output queue, from the engine's options | One of the driver's sizes (Section 110.4) |
| Time of a packet | QueryPerformanceCounter, or the monotonic clock on Linux | QueryPerformanceCounter at the callback, Eq. (446) |
| Drop-outs | Gaps, discontinuities and underruns counted by the loops | A jump of the sample position, counted by the same ingest and output; the driver's resync and overload messages |
| Windows' audio engine | In shared mode | Never |

### 110.4 Buffer lengths: what a size means in each mode, and three ways to offer it

A buffer size means a different thing in each mode (Table 268). In ASIO it is the half of $N$ frames the driver hands
over per callback, $N / f_s$ apart, and it sets the latency of Eq. (447); with Thesycon's driver it also sets the depth
of the driver's USB buffers, which the driver computes from the ASIO buffer setting and the rate [U27, Section 3.1].
Many drivers, Thesycon's among them, offer one size only, the one set in their own settings window, and report it as
minimum, maximum and preferred at once. In WASAPI's exclusive event-driven mode it is the device's buffer, written
whole at each event; in the timer-driven and shared modes the engine keeps its own buffer and output queue above
Windows' audio engine; in ALSA it is the period and the buffer of periods, and on a USB device the period also bounds
the size of the USB audio driver's transfers below 200 frames (`e2x2_frame_drops.md`, Section 6.5).

*Table 268. What a buffer size means in each mode, where it is set today, and what a larger one does.*

| Mode | What the size is | Set today by | Smallest | A larger size |
|---|---|---|---|---|
| ASIO | $N$ frames per half, a callback every $N/f_s$; with Thesycon's driver also its USB buffers' depth | The driver, often only in its own settings window | The driver's minimum | More latency (Eq. 447), fewer drop-outs |
| WASAPI exclusive, event-driven | The device's buffer, equal to its period | `--buffer-ms`, by default the device's period | The device's minimum period | More latency, more time for the render thread |
| WASAPI exclusive or shared, timer-driven | The stream's buffer of 200 ms, filled every 2 ms poll, and the output queue of 100 ms | `--buffer-ms`, `--poll-ms`, `--queue-ms` | Set by the device or Windows | More latency, more tolerance of late wake-ups |
| WASAPI shared, event-driven | The stream's buffer of 20 ms, above the audio engine's own period | `--buffer-ms` | Windows' audio engine | More latency |
| ALSA | The period (10 ms) and a buffer of three or four periods, or 200 ms timer-driven | `--buffer-ms` | 16 frames | More latency, fewer xruns; shorter USB transfers below 200 frames |

Three ways to offer the size on the page, for the user to choose (Table 270):

- **A. ASIO's size only.** The Settings dialog shows the ASIO buffer; the other modes keep their options as today. The
  smallest change; the WASAPI and ALSA sizes stay invisible to the pages.
- **B. A buffer list for every mode.** The dialog shows one "Buffer" list whose meaning follows the mode, as in Table
  268: ASIO's sizes from the driver, the others in milliseconds; the commands, the status and the presets carry the
  size. The waiting and the output queue stay options.
- **C. As B, with the waiting and the output queue as well**, in a fold of their own.

In every case, a driver that offers one size only shows it read-only, with a button that opens the driver's settings
window through `ASIOControlPanel`. The window opens on the computer that runs the engine, which may not be the one
showing the page, and the button's information tip says so. When the user changes the size there, the driver's reset
request reopens the stream at the new size (step 5 of Section 110.3), and the dialog shows it.

### 110.5 The Settings dialog: a driver list, the ASIO driver in place of the devices, one rate and buffer for both directions

Figure 346 shows the dialog's flow. Its Audio interface section gains a "Driver" list above the devices, with "Windows
audio" for WASAPI and, in an ASIO build, ASIO; Linux shows no list. With ASIO chosen:

- The input and output device lists give way to one list of the ASIO drivers, by their registry descriptions, since
  one driver serves both directions; the mode lists, which belong to WASAPI, are hidden.
- One rate list serves both directions, filled after the driver is loaded from the rates it accepts
  (`ASIOCanSampleRate`).
- The buffer control follows the case chosen in Section 110.4, with the driver-settings button where the driver
  offers one size only.
- A read-only line gives the driver's channels, input and output, its latencies in frames and in milliseconds, and its
  sample type; the channel names from `ASIOGetChannelInfo` reach the pages' channel lists.
- One button opens the driver with these settings, replacing the two reopen buttons; the dialog's messages keep their
  fixed room, the explanations sit behind information icons, and the dialog stays non-modal.

Using the name ASIO on the pages brings Steinberg's rules with it [L5]. Where ASIO is switched on by hand, the "ASIO
Compatible" logo must appear in every dialog that enables or configures it (Section 1 f); wherever the term "ASIO"
appears, the logo must appear in its context (Section 2); its first use carries the ® sign; and every product credit
and every document must carry the sentence "ASIO is a registered trademark of Steinberg Media Technologies GmbH."
(Section 15). The Settings dialog would therefore carry the logo beside the Driver list, and the status lines
elsewhere would name the driver and its buffer, such as "Topping USB Audio, 2048 frames", rather than the word ASIO.
A preset's `audio_interface` section would gain the backend, the driver's name and the buffer size
(`preset_file_format.md`, Section 6, Table 6).

![Figure 346](figures/framework_asio_settings.png)

*Figure 346. The Settings dialog's flow with ASIO: the driver list, the driver loaded to read its channels, rates and
buffer sizes, the user's rate and buffer, or the driver's own settings window when it offers one size only, and the
opening; a reset request from the driver brings the dialog back to the loaded driver's new settings. Script:
`scripts_archive/asio_plan/fig_asio_plan.py`.*

### 110.6 The licence and the trademark: GPLv3 for a build with ASIO, the name optional but bound to Steinberg's rules

Steinberg offers the ASIO SDK under two licences since version 2.3.4 of 16 October 2025, its own and the GPL version 3
[L4; L3, `LICENSE.txt` and the README's "Dual Licensing"]. A product may take the GPLv3 option "if your product is
released under GPLv3 License terms (including source code disclosure)" [L3, README, FAQ]. The program's own code is
under the MIT licence (Section 38.4), and the package already carries the GPL, version 2 or later, because the engine
and the gateway are linked with FFTW (`licenses/README.txt`, lines 26 to 29). A build with ASIO makes that GPL
version 3, which both MIT and FFTW's "or later" allow; its `licenses/` folder then needs the GPLv3 text and the
attribution of Section 110.5. Section 38.4 keeps the ASIO build out of the package for now. Whether a build with
oneMKL (Section 94) may include ASIO needs MKL's licence read against GPLv3.

The host needs a few of the SDK's files: `common/asio.h` and `asio.cpp`, `host/asiodrivers.h` and `.cpp`,
`host/pc/asiolist.h` and `.cpp`, and the headers they include [L3, README, "SDK Content"], to be confirmed on the
unpacked SDK. Today they are expected in `engine/third_party/asiosdk/`, which git ignores, and the CMake option only
checks that `common/asio.h` is there (`engine/CMakeLists.txt`, lines 11 to 23). Under GPLv3 the source that goes with a
build must include the SDK files it compiles, so the files either come into the repository or are fetched by the build
with a checksum, as the dependencies of the Linux build are (Table 270). Under GPLv3 the name and the logo are
optional, "but, if used, must comply with Steinberg's official trademark rules" [L3, README]; `engine/README.md`
calls the logo required under both licences and would be corrected to that.

### 110.7 The work in phases, with its checks

*Table 269. The phases of the work, what each changes, and its checks.*

| Phase | What changes | Checks |
|---|---|---|
| 1. SDK and build | CMake compiles the SDK's host files under `ENGINE_WITH_ASIO` and defines a symbol for the code; the SDK files are fetched or added (Table 270); the licence files | The engine builds with and without the option, without warnings |
| 2. Control thread and probe | Listing, loading, describing (channels, names, types, rates, sizes, latencies), the settings window; the ASIO host probe of Table 16, step 4a, as a console tool | The probe lists the E2x2's driver and its sizes, rates and channels on the Windows computer |
| 3. Duplex stream | The callback, the conversions, Eq. (446), the drop-outs, the reset, the stop | A simulated driver that calls the stream's callback from a test thread, with jumps of the position, resets and slow callbacks; no real driver needed |
| 4. Engine | Run-time dispatch in `audio.h`; the options; the commands, either a new mode in codes 60 and 64 with the buffer in `args[1]` or a new code for the duplex opening; the device list's version 2 with a backend field and the driver's sizes; the stream status's backend and latencies | The engine's checks and its layout check, with the layout version raised if the status grows |
| 5. Gateway | The messages, `stream_info`, `device_view`, the presets | The gateway's checks and the preset check |
| 6. Pages | The Settings dialog (Section 110.5), the status lines, the information tips | The settings, page-logic and generator page checks |
| 7. Notes | `interfaces.md` (Sections 5, 8, 9.7 and 17.6, and a new section), `preset_file_format.md` (Section 6), `engine/README.md`, `BUILDING.md`, Section 38.4 | The notes' checks |
| 8. Live | The Windows computer with the E2x2 through its ASIO driver | The slip test with the digital loop through ASIO (`e2x2_frame_drops.md`, Section 10.7); $\Delta$ constant across reopenings and equal to Eq. (447) plus the loop's own delay; a size changed in the driver's window served by a reset; the callback's time within its half |

### 110.8 The decisions this plan leaves to the user

*Table 270. The decisions of Sections 110.3 to 110.7, their options and what each does; the suggestion is a
suggestion only.*

| Decision | Options | What each does | Suggested |
|---|---|---|---|
| D1. The ASIO build and the package | (a) ASIO only in builds made for this computer, the package as today (Section 38.4); (b) a second package with ASIO under GPLv3; (c) ASIO in the one package | (a) changes no licence; (b) and (c) carry the GPLv3 text, the attribution and the source of the SDK files; (c) makes every user's package GPLv3 | (a) until the stream is proven, then (b) |
| D2. The SDK's files | (a) fetched by the build from Steinberg with a checksum, outside git; (b) the host files in the repository | (a) keeps the repository free of the SDK and relies on Steinberg's download staying in place; (b) makes the source complete for GPLv3 | (b) |
| D3. The name ASIO on the pages | (a) the name in the Settings dialog with the logo, the ® at first use and the attribution in the credits and documents; (b) a description instead of the name | (a) follows Steinberg's rules [L5] and is the name users look for; (b) needs no logo but hides what the choice is | (a) |
| D4. ASIO for both directions | (a) one driver for input and output; (b) ASIO for one direction and WASAPI on another device for the other | (a) gives one callback and a fixed $\Delta$; (b) brings back two streams and their offset, with one driver per program still | (a) |
| D5. The channels | (a) buffers for every channel the driver offers; (b) for the channels the user picks | (a) is simpler and keeps every channel in the ring; (b) converts fewer channels in the callback | (a) |
| D6. The buffer control | Case A, B or C of Section 110.4 | A changes least; B offers every mode's size; C adds the waiting and the output queue | B |
| D7. The interface between gateway and engine | (a) a new mode in codes 60 and 64 and the device list's version 2; (b) a new code for the duplex opening, and an identifier prefix "asio:" in today's device list | (a) keeps one path for every backend; (b) leaves the WASAPI path untouched and puts the ASIO details where today's records have no room | (a) |
| D8. The fast path | (a) the fast demodulators and the controller in the callback, as they come (Section 110.3, step 7); (b) a thread fed by the callback | (a) realises Section 24.2's open design with one half of latency; (b) keeps the callback light at the cost of a period more | (a), with (b) the fallback if the callback runs late |
