# Interfaces between the engine and its clients

This note is the contract between the parts of the program that are written separately: the engine (C++), the Python
client library, the gateway and the web page. Code on either side of an interface is built against this note, and a
change to an interface is made here first. The byte layouts of the shared memory that already exist are defined in
`../../engine/src/shm_layout.h`, `block_log.h`, `events.h` and `ring.h`; this note adds what the front end needs and
states the rules that the headers alone do not show.

## 1. Who changes what

Each part has one owner at a time, so that two writers never edit the same file. An interface change that reaches into
another part's files is listed here before it is made.

| Part | Files | Interfaces it provides |
|---|---|---|
| Engine core and streams | `engine/src/*` except those below, `engine/apps/fft_demo.cpp`, `engine/apps/loopback_probe.cpp`, `engine/checks/core_checks.cpp` | Control and stream mappings (Section 2), output ring |
| Engine command path | `engine/src/command_ring.h`, `engine/src/engine_dir.h`, `engine/src/engine_dir.cpp`, `engine/src/gen_commands.h`, `engine/src/gen_commands.cpp`, `engine/src/shm_access.cpp`, `engine/apps/engine_main.cpp`, `engine/checks/command_checks.cpp` | Directory mapping, command mapping, helper library (Sections 3 to 6) |
| Front end | `frontend/` | Gateway and page protocol (Section 8), page colours and fonts (Section 9) |

Changes the command path makes to files of the engine core, all additive:

- `output.h` and `output.cpp`: the output gains a pointer to a render-time command queue (Section 6), null unless the
  engine executable sets it, and `output_render` applies the queue at the first index of each block before rendering.
- `engine/CMakeLists.txt`: one block at the end, for the helper library, the engine executable and the command checks.

## 2. The mappings that exist

The engine creates a control mapping for its lifetime (header with heartbeat, state record, event ring) and one stream
mapping per open stream slot (stream header with the ring counts, block records, interleaved 32-bit float samples).
Readers follow these rules:

1. Attach by name, then check the magic value and the layout version before reading anything else.
2. Copy the state record under its sequence count: retry while the count is odd or changes during the copy.
3. Read a ring without the writer waiting: load the write count $w_1$, copy, load it again as $w_2$, and keep only the
   frames from $\max(s, w_2 + K - C)$ on, with $K$ the largest write and $C$ the capacity from the stream header
   (`ring_copy_lossy` in `ring.h`).
4. Split the copied frames into continuous pieces with the block records (`blocks_pieces` in `block_log.h`) and start
   any averaging or phase-sensitive processing again at each piece marked as following a break.
5. Treat the engine as gone when the heartbeat in the control header has not changed for three heartbeat intervals.

## 3. Finding the engine: the directory mapping

Every run of the engine uses fresh mapping names, so a client finds the current ones through a mapping with a fixed
name, `Local\scm-engine` (the prefix `scm` is a placeholder until the program has a name). The engine creates it, or
opens the one an earlier run left behind while a client still held it, and overwrites it at start-up.

| Offset | Field | Type | Content |
|---|---|---|---|
| 0 | `magic` | 8 bytes | `SCMDIR01` |
| 8 | `layout_version` | 32-bit unsigned | 1 |
| 12 | `engine_pid` | 32-bit unsigned | Process ID of the engine that wrote the entry |
| 16 | `engine_start_utc_100ns` | 64-bit unsigned | UTC start time, 100-ns units since 1601 |
| 24 | `sequence` | 64-bit unsigned | Sequence count (odd while the engine writes the entry) |
| 32 | `control_mapping` | 96 bytes | Name of the control mapping, zero-terminated |
| 128 | `command_mapping` | 96 bytes | Name of the command mapping, zero-terminated |

The mapping is 4096 bytes long. A client reads it under the sequence count, then attaches to the two mappings it
names and checks that the control header's process ID equals `engine_pid`.

## 4. Commands: the command mapping

Commands travel through shared memory, like the data. All clients that talk to the engine run on the same computer; a
remote page talks to the gateway, never to the engine. The command mapping holds a header, a table of clients and a
ring of fixed 256-byte command records that any client may write and the engine executes in order.

**Header**, 4096 bytes:

| Offset | Field | Type | Content |
|---|---|---|---|
| 0 | `magic` | 8 bytes | `SCMCMD01` |
| 8 | `layout_version` | 32-bit unsigned | 1 |
| 12 | `record_capacity` | 32-bit unsigned | Command records, a power of two (256) |
| 16 | `client_capacity` | 32-bit unsigned | Client slots (16) |
| 20 | `reserved` | 32-bit unsigned | 0 |
| 24 | `total_bytes` | 64-bit unsigned | Size of the mapping |
| 32 | `clients_offset` | 64-bit unsigned | Offset of the client table |
| 40 | `records_offset` | 64-bit unsigned | Offset of the command records |
| 64 | `reserved_count` | 64-bit unsigned, atomic | Records reserved by clients so far |
| 128 | `done_count` | 64-bit unsigned, atomic | Records the engine has finished so far |

**Client slot**, 64 bytes each:

| Offset | Field | Type | Content |
|---|---|---|---|
| 0 | `in_use` | 32-bit unsigned, atomic | 0 free, 1 claimed |
| 4 | `pid` | 32-bit unsigned | Process ID of the client |
| 8 | `heartbeat` | 64-bit unsigned, atomic | Incremented by the client at least every 500 ms |
| 16 | `name` | 48 bytes | Short name, zero-terminated |

**Command record**, 256 bytes each:

| Offset | Field | Type | Content |
|---|---|---|---|
| 0 | `seq` | 64-bit unsigned, atomic | Record number plus one once the client has written it; 0 while it writes |
| 8 | `status` | 32-bit unsigned, atomic | 0 pending, 1 done, 2 failed, 3 abandoned, 4 unknown command |
| 12 | `client` | 32-bit unsigned | The client's slot number |
| 16 | `code` | 32-bit unsigned | Command code (Section 5) |
| 20 | `target` | 32-bit unsigned | Stream slot or tone number the command is for |
| 24 | `result_code` | 32-bit signed | 0 or an error code |
| 28 | `reserved` | 32-bit unsigned | 0 |
| 32 | `args` | 8 × 64-bit float | Arguments |
| 96 | `iargs` | 4 × 64-bit signed | Integer arguments |
| 128 | `results` | 4 × 64-bit float | Results |
| 160 | `text` | 64 bytes | Text argument, zero-terminated |
| 224 | `reply` | 32 bytes | Short reply text, zero-terminated |

**The protocol.**

1. A client claims a free client slot by changing `in_use` from 0 to 1 with one compare-and-swap, writes its process
   ID and name, and increments `heartbeat` at least every 500 ms while it runs. It releases the slot by storing 0.
2. To send a command, the client waits until `reserved_count - done_count` is below `record_capacity`, reserves record
   number $i$ with one atomic fetch-and-add on `reserved_count`, writes the record in slot $i \bmod$ `record_capacity`
   with `seq` = 0 and `status` = 0, and then stores `seq` = $i + 1$ with release ordering.
3. The engine checks the ring at least every 5 ms and executes the records in order from `done_count`. It waits up to
   1 s for a reserved record to be written; a record still unwritten then is marked abandoned. After executing a
   command it writes `result_code`, `results` and `reply`, stores `status` with release ordering, and increments
   `done_count`.
4. The client waits, with a time-out, until `status` is no longer 0 while `seq` still equals $i + 1$, and reads the
   results.
5. Once a second, the engine checks every claimed client slot. A slot whose heartbeat has not changed for 3 s, or whose
   process has ended, is freed, and what that client started that must not outlive it is undone: tones it started are
   ramped out.

## 5. Command codes

The first version of the engine executable opens one capture stream and one render stream at start-up, from its
command line, and keeps them running; the commands change the output and stop the engine. Codes for opening and
closing streams and for recordings (plan, Table 9) are added here when they are built.

| Code | Name | Target | Arguments | Results | Effect |
|---|---|---|---|---|---|
| 1 | `PING` | none | none | `results[0]`: engine heartbeat | Nothing; checks the path |
| 20 | `TONE_SET` | tone number 0 to 3 | `args[0]` frequency in Hz, `args[1]` peak amplitude (full scale 1), `iargs[0]` output channel mask | `results[0]`: output index at which the change starts | Starts the tone with a ramp, or changes a playing tone: frequency phase-continuously, amplitude by a ramp |
| 21 | `TONE_OFF` | tone number 0 to 3 | none | `results[0]`: output index of the ramp-out | Ramps the tone out |
| 99 | `SHUTDOWN` | none | none | none | Stops the streams and ends the engine |

Amplitudes above the output's level limit are held at the limit, and the reply says so.

## 6. Changes to the output while it plays

A setting that changes while the render stream runs must be applied by the render thread, between two blocks, so that
the generator is never read and written at once. The command path therefore keeps a single-producer, single-consumer
queue of generator changes: the engine's command thread writes, and the render thread drains it at the first index of
each block in `output_render`, before `gen_render`. A change takes effect at that index. Frequency changes use the
generator's phase-continuous retune; an amplitude change cross-fades a ramp-out of the old tone into a ramp-in of a
new one with the same frequency and phase, so that the output never steps.

## 7. Atomic operations from Python: the helper library

Python has no atomic operations on shared memory, so the engine's build produces a small library, `shm_access.dll`
on Windows, that a client loads with `ctypes`:

| Function | Operation |
|---|---|
| `uint64_t scm_load_u64(const void* p)` | Load with acquire ordering |
| `void scm_store_u64(void* p, uint64_t v)` | Store with release ordering |
| `uint64_t scm_fetch_add_u64(void* p, uint64_t v)` | Atomic add, returns the old value |
| `uint32_t scm_load_u32(const void* p)` | Load with acquire ordering |
| `void scm_store_u32(void* p, uint32_t v)` | Store with release ordering |
| `int scm_cas_u32(void* p, uint32_t expected, uint32_t desired)` | Compare-and-swap, returns 1 on success |

## 8. The gateway and the page

The gateway is a Python process on the engine's computer. It reads the shared memory, computes the scope and the
spectrum with NumPy, serves the page and its files over HTTP, and talks to the page over one WebSocket. It listens on
127.0.0.1 unless told otherwise.

The gateway is `frontend/gateway.py`; it uses the client package `frontend/scm_client` (Sections 3 to 7) and serves
`frontend/web` at `/static/`, the page at `/`, the accent colours at `/theme.css` (Section 9) and the WebSocket at
`/ws`. Settings are shared by every page connected to one gateway. The gateway uses tone 0 of the generator; other
clients can use tones 1 to 3.

**Page to gateway**: text messages, one JSON object each, with a `type` field. Fields left out keep their value.

| `type` | Fields |
|---|---|
| `scope` | `span` (s, 0.0001 to 1), `mode` (`auto`, `normal` or `free`), `level` (trigger level, full scale = 1), `channel` (trigger channel, from 0), `pixels` (width of the plot in device pixels; above two values per pixel the scope is sent as minimum-maximum pairs) |
| `spectrum` | `nfft` (a power of two from 256 to 262144), `window` (`rect`, `hann`, `blackmanharris` or `flattop`), `averages` (segments in the average, 1 to 1000), `clear` (true: drop the average) |
| `tone` | `on` (true or false), `freq_hz`, `dbfs` (peak amplitude in dB relative to full scale, a full-scale sine being 0 dBFS), `channels` (mask of output channels, bit 0 = first; 0 = all) |
| `run` | `running` (false: the gateway stops sending traces) |

**Gateway to page**: text messages (JSON) and binary messages for traces.

| `type` | When | Fields |
|---|---|---|
| `state` | once a second and after a change | `status` (text), `level` (`ok`, `warning` or `error`), `running`, `engine` (`pid`, `heartbeat_ms`, or null), `input` and `output` (the engine's first input and output stream: `slot`, `device`, `state`, `share_mode`, `wait_mode`, `rate`, `channels`, `format`, `buffer_frames`, `measured_rate_hz`, `session`, `counters` with the counters of the stream status record; or null), `tone` (`on`, `freq_hz`, `dbfs`, `channels`, `applied_dbfs`, the level after the engine's limit, `message`, the engine's reply), `scope` and `spectrum` (the settings, with `bin_hz`), `events` (the newest engine events: `number`, `code`, `name`, `stream`, `index`, `session`, `arg0`, `arg1`), `accent_source` (`UISettings` or `fallback`), `last_error` (if the engine reports one) |
| `readout` | five times a second | `peaks` (per input channel, the largest tone above 10 Hz: `channel`, `freq_hz`, the power-weighted centre of its main lobe, and `level_dbfs`, the power in the main lobe divided by the window's equivalent noise bandwidth in bins), `triggered`, `missed_frames` (frames the gateway's reader lost since it started), `segments` (segments in the average) |

Scope traces are sent at the gateway's update rate (30 per second by default) when a new trace exists; a spectrum is
sent when a new segment has entered the average, with every bin from 0 Hz to half the sample rate. A binary message
starts with a 32-byte header, little-endian:

| Offset | Field | Type | Content |
|---|---|---|---|
| 0 | `kind` | 32-bit unsigned | 1 scope, 2 spectrum |
| 4 | `channels` | 32-bit unsigned | Channels in the message |
| 8 | `points` | 32-bit unsigned | Values per channel |
| 12 | `flags` | 32-bit unsigned | Bit 0: the values are minimum-maximum pairs (`points` is then twice the pixel count) |
| 16 | `x0` | 64-bit float | Scope: time of the first value in s, relative to the trigger; spectrum: frequency of the first bin in Hz |
| 24 | `dx` | 64-bit float | Spacing of the values in s or Hz |

followed by `channels` × `points` 32-bit floats, channel after channel: volts relative to full scale (full scale = 1)
for the scope, dB relative to full scale for the spectrum.

## 9. Colours and fonts of the page

The page uses the light theme of Windows 11 apps and the user's own Windows accent, with no colour of its own. Every
colour has a source:

| Role | Value | Source |
|---|---|---|
| Page background | `#F3F3F3` | WinUI light theme, `SolidBackgroundFillColorBase` [U1] |
| Panels | `#B3FFFFFF` | WinUI light theme, `CardBackgroundFillColorDefault` [U1] |
| Panel outline | `#0F000000` | WinUI light theme, `CardStrokeColorDefault` [U1] |
| Plot background | `#FFFFFF` | WinUI light theme, `SolidBackgroundFillColorQuarternary` [U1] |
| Plot grid | `#0F000000` | WinUI light theme, `DividerStrokeColorDefault` [U1] |
| Plot frame and ticks | `#29000000` | WinUI light theme, `ControlStrokeColorSecondary` [U1] |
| Text | `#E4000000` | WinUI light theme, `TextFillColorPrimary` [U1] |
| Secondary text, axis labels | `#9E000000` | WinUI light theme, `TextFillColorSecondary` [U1] |
| Disabled text | `#5C000000` | WinUI light theme, `TextFillColorDisabled` [U1] |
| Input fields | `#FFFFFF` | WinUI light theme, `ControlFillColorInputActive` [U1] |
| Control outline | `#0F000000` | WinUI light theme, `ControlStrokeColorDefault` [U1] |
| Strong control outline | `#72000000` | WinUI light theme, `ControlStrongStrokeColorDefault` [U1] |
| Focus outline | `#E4000000` | WinUI light theme, `FocusStrokeColorOuter` [U1] |
| Accent fill (primary button, sliders) | the user's accent, dark shade 1 | `UISettings.GetColorValue(UIColorType.AccentDark1)` [U2], as WinUI's light theme uses `SystemAccentColorDark1` for `AccentFillColorDefault` [U1]; fallback `#0F6CBD`, Fluent 2 `brandWeb` 80 [U3] |
| Accent text | the user's accent, dark shade 2 | `UISettings.GetColorValue(UIColorType.AccentDark2)` [U2], as WinUI's light theme uses `SystemAccentColorDark2` for `AccentTextFillColorPrimary` [U1]; fallback `#0F6CBD` [U3] |
| Text on accent | `#FFFFFF` | WinUI light theme, `TextOnAccentFillColorPrimary` [U1] |
| Status: running | `#0F7B0F` | WinUI light theme, `SystemFillColorSuccess` [U1] |
| Status: warning (gaps, repeats, clipping) | `#9D5D00` | WinUI light theme, `SystemFillColorCaution` [U1] |
| Status: error, engine gone | `#C42B1C` | WinUI light theme, `SystemFillColorCritical` [U1] |
| Trace, channel 1 | `#637CEF` | Fluent charting palette, qualitative 1 [U4] |
| Trace, channel 2 | `#E3008C` | Fluent charting palette, qualitative 2 [U4] |
| Trace, channel 3 | `#2AA0A4` | Fluent charting palette, qualitative 3 [U4] |
| Trace, channel 4 | `#9373C0` | Fluent charting palette, qualitative 4 [U4] |
| Trigger level and markers | `#CA5010` | Fluent charting palette, qualitative 7 [U4] |

On this computer the accent read at start-up is `#0078D4`, with dark shades `#0067C0` and `#003E92`. Colours with
eight hex digits carry an alpha channel first (`#AARRGGBB`, as in the WinUI source); CSS writes the same four bytes
with the alpha last (`#RRGGBBAA`), so `#E4000000` becomes `#000000E4`. The page's colours are all in the variables at
the top of `frontend/web/style.css`, and the accent variables `--accent`, `--accent-dark1` and `--accent-dark2` in the
`/theme.css` that the gateway writes.

Type sizes follow the Windows type ramp [U5]: text 14/20 epx (size/line height), small 12/16 for captions and axis
labels, text semibold 14/20 for panel titles, display semibold 20/28 for the page title.

The page uses the Windows system font: Segoe UI Variable is the system font of Windows [U5], so the font list is
`"Segoe UI Variable Text", "Segoe UI", system-ui, sans-serif`. Controls are the browser's own (buttons, fields, lists,
check boxes), with the accent colour given to them through the CSS `accent-color` property and no other decoration.

## References

- [U1] Microsoft, WinUI (microsoft-ui-xaml), `controls/dev/CommonStyles/Common_themeresources_any.xaml`, light theme
  dictionary, at commit `43873f24f230a3825ce324b708fd7f32acdfd5ea` (MIT licence).
  https://github.com/microsoft/microsoft-ui-xaml/blob/43873f24f230a3825ce324b708fd7f32acdfd5ea/controls/dev/CommonStyles/Common_themeresources_any.xaml
- [U2] Microsoft, UISettings.GetColorValue method (the user's accent colour and its shades).
  https://learn.microsoft.com/en-us/uwp/api/windows.ui.viewmanagement.uisettings.getcolorvalue
- [U3] Microsoft, Fluent UI, `packages/tokens/src/global/brandColors.ts`, `brandWeb`, at commit
  `d0836b9c2607ef5ba8da3b776af48780aa419478` (MIT licence).
  https://github.com/microsoft/fluentui/blob/d0836b9c2607ef5ba8da3b776af48780aa419478/packages/tokens/src/global/brandColors.ts
- [U4] Microsoft, Fluent UI charts, `packages/charts/react-charts/library/src/utilities/colors.ts`, `QualitativePalette`,
  at commit `d0836b9c2607ef5ba8da3b776af48780aa419478` (MIT licence).
  https://github.com/microsoft/fluentui/blob/d0836b9c2607ef5ba8da3b776af48780aa419478/packages/charts/react-charts/library/src/utilities/colors.ts
- [U5] Microsoft, Typography in Windows (Segoe UI Variable, the system font).
  https://learn.microsoft.com/en-us/windows/apps/design/style/typography
