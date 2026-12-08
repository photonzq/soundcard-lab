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
| `void scm_fence(void)` | Full memory barrier |
| `uint32_t scm_abi_version(void)` | Version of this table of functions (1) |

### 7.1 Whether the client needs the helper library

The helper library is the only native code of our own that a Python client loads. Without it a client would be pure
Python with NumPy, needing no build of ours and no search for a DLL; with it, every client depends on the engine's
build tree or on a copy of the library. Whether it can go depends on which operations Python performs on the shared
memory and on what the processor guarantees for plain loads and stores.

**What the client does with it.** The client package uses the library for four kinds of access:

1. loads of counters written by the engine: the write counts of the stream rings, the block count, the heartbeat, the
   sequence counts of the state record and of the events, and the sequence number, status and counts of the command
   records;
2. stores of words that only this client writes: a command record's sequence number and status, and the release of
   its client slot;
3. two read-modify-write operations on words that several clients write: reserving a command record (fetch-and-add on
   `reserved_count`) and claiming a client slot (compare-and-swap on `in_use`), and the heartbeat, which today is a
   fetch-and-add although only its client writes it;
4. fences in the readers, between the copy of a record or of samples and the second load of its count.

**What the compiled library does on x86-64.** The disassembly of `shm_access.dll` as built by MSVC for x64
(`dumpbin /disasm`) shows that `scm_load_u64` is the single instruction `mov rax, qword ptr [rcx]`, `scm_store_u64` is
`mov qword ptr [rcx], rdx`, the 32-bit load and store are plain `mov` as well, `scm_fence` is `lock inc` on the stack,
`scm_fetch_add_u64` is `lock xadd` and `scm_cas_u32` is `lock cmpxchg`. The acquire load and the release store are
therefore ordinary moves, and the library adds nothing to them at the level of the instructions except the certainty
that each is one aligned 8-byte (or 4-byte) access.

**What the processor guarantees for plain accesses.** On 64-bit Windows, simple reads and writes of properly aligned
64-bit variables are atomic [A1]. Intel guarantees that a read or write of a quadword aligned on a 64-bit boundary is
carried out atomically [A2, §11.1.1], and AMD gives the same guarantee for naturally aligned accesses of up to a
quadword to cacheable memory [A3, §7.3.2]. For ordering, both describe the same model for write-back memory: reads are
not reordered with other reads, writes are not reordered with older reads or with other writes, and only a read may
pass an older write to a different location [A2, §11.2.2; A3, §7.2]. A plain load thus already orders like an acquire
load, and a plain store like a release store. None of the client's protocols relies on the one reordering that is
allowed: a reader of the state record, of the events or of a ring only loads (count, data, count again), the client
writing a command record only stores (sequence number 0, the fields, the sequence number), and the engine's side uses
`std::atomic` throughout. On x86-64 the loads, stores and fences of items 1, 2 and 4 are therefore correct as plain
aligned accesses.

**Where Python is the weak point.** The guarantee holds for one aligned 8-byte access, and Python does not promise to
make one. `memoryview` items of format `Q` and `ctypes` fields of type `c_uint64` are read and written with `memcpy`
of 8 bytes [A5]; indexing a NumPy `uint64` array element copies it into a scalar with `memcpy` as well, and only
`ndarray.item()` dereferences a typed pointer [A6]. An optimising compiler turns an aligned 8-byte `memcpy` of
constant size into a single move, which is what makes these paths work in practice, but neither CPython nor NumPy
documents it, and a future build could differ without notice. A check that reads a word while another process writes
two alternating patterns into it can show tearing if it occurs, but cannot prove its absence.

**What cannot be done without native code.** The read-modify-write operations of item 3 need a locked instruction,
and Python has none. The Windows API does not offer one either on x64: `kernel32.dll` and `ntdll.dll` export no
`Interlocked*` function there (checked with `ctypes` on the development computer; on x64 these are compiler
intrinsics). `FlushProcessWriteBuffers` is exported, but it acts on the processors that run threads of the calling
process [A8], so it is no barrier against the engine's process.

**A protocol in which every word has one writer.** The two shared read-modify-write operations can be designed out:

1. each client slot gets its own small ring of command records, written only by its client (one writer, one reader),
   so no client reserves records in a ring shared with others;
2. a client claims a slot by taking a named mutex of that slot (`CreateMutexW` and `WaitForSingleObject` with a zero
   timeout, both exported by `kernel32.dll` and callable through `ctypes`); if the owning process ends without
   releasing it, the next wait returns `WAIT_ABANDONED` and hands over ownership [A7], so the engine and the next
   client learn of the death from the operating system, and the heartbeat remains only for a client that hangs;
3. the heartbeat becomes a load and a store by its one writer.

Every word in the shared memory then has one writer, and a client needs only aligned loads and stores.

**Arm processors.** On 64-bit Arm an aligned 8-byte load or store is still single-copy atomic [A4, §B2.2.1], but the
memory model is weakly ordered [A4, §B2.1]: without a load-acquire, store-release or data memory barrier
[A4, §B2.6.2, §B2.6.10], a reader may see the second count before the data it guards, and the engine may see a command
record's sequence number before its fields. Python cannot emit these instructions, so on Windows on Arm, Linux on Arm
and macOS on Apple silicon a client needs native code for its loads and stores, whatever the protocol.

**The cases.** Keeping the library as it is gives defined behaviour on every processor at the cost of building one
small DLL and finding it. A single-writer protocol with the library optional gives a pure-Python client on x86-64,
resting on the processor's guarantees and on the unpromised 8-byte copy of CPython and NumPy, with the library used
where it is found and required on Arm; it needs a new command mapping (Section 4), per-slot mutexes and new checks in
the engine. Dropping the library entirely is the same as the second case restricted to x86-64.

## 8. The gateway and the page

The gateway is a Python process on the engine's computer. It reads the shared memory, computes the scope, the
spectrum and the rows of the spectrogram with NumPy, serves the page and its files over HTTP, and talks to the page over one WebSocket. It listens on
127.0.0.1 unless told otherwise.

The gateway is `frontend/gateway.py`; it uses the client package `frontend/scm_client` (Sections 3 to 7) and serves
`frontend/web` at `/static/`, the page at `/`, the accent colours at `/theme.css` (Section 9) and the WebSocket at
`/ws`. Settings are shared by every page connected to one gateway, except the views each page shows. The gateway
uses tone 0 of the generator; other clients can use tones 1 to 3.

**Page to gateway**: text messages, one JSON object each, with a `type` field. Fields left out keep their value.

| `type` | Fields |
|---|---|
| `scope` | `span` (s, 0.0001 to 1), `mode` (`auto`, `normal` or `free`), `level` (trigger level, full scale = 1), `channel` (trigger channel, from 0), `slope` (`rising` or `falling`), `position` (fraction of the span before the trigger, 0 to 1), `holdoff` (s, 0 to 1: after an accepted trigger, crossings within this time are ignored; triggers are accepted in time order over all the data), `pixels` (width of the plot in device pixels; above two values per pixel the scope is sent as minimum-maximum pairs), `action` (`run`; `stop`, which keeps the last trace; `single`, which arms the scope, shows the first trigger after the arming and stops; in free-running mode `single` takes the first full span after the arming) |
| `spectrum` | `nfft` (a power of two from 256 to 262144), `window` (`rect`, `hann`, `blackmanharris` or `flattop`), `averages` (segments in the average, 1 to 1000), `clear` (true: drop the average) |
| `tone` | `on` (true or false), `freq_hz`, `dbfs` (peak amplitude in dB relative to full scale, a full-scale sine being 0 dBFS), `channels` (mask of output channels, bit 0 = first; 0 = all) |
| `spectrogram` | `nfft` (a power of two from 256 to 16384), `window` (as for the spectrum), `overlap` (0, 0.5, 0.75 or 0.875 of a segment), `channel` (input channel, from 0) |
| `views` | `scope`, `spectrum`, `spectrogram` (true or false): the traces this page shows; the gateway sends a page only these. A new page starts with all three |
| `run` | `running` (false: the gateway stops sending traces) |

**Gateway to page**: text messages (JSON) and binary messages for traces.

| `type` | When | Fields |
|---|---|---|
| `state` | once a second and after a change | `status` (text), `level` (`ok`, `warning` or `error`), `running`, `engine` (`pid`, `heartbeat_ms`, or null), `input` and `output` (the engine's first input and output stream: `slot`, `device`, `state`, `share_mode`, `wait_mode`, `rate`, `channels`, `format`, `buffer_frames`, `measured_rate_hz`, `session`, `counters` with the counters of the stream status record; or null), `tone` (`on`, `freq_hz`, `dbfs`, `channels`, `applied_dbfs`, the level after the engine's limit, `message`, the engine's reply), `scope` (the settings, with `run_state`: `running`, `armed` or `stopped`), `spectrum` (the settings, with `bin_hz`), `spectrogram` (the settings, with `bin_hz`, `bins`, `row_interval_s` and `rows_averaged`), `events` (the newest engine events: `number`, `code`, `name`, `stream`, `index`, `session`, `arg0`, `arg1`), `accent_source` (`UISettings` or `fallback`), `last_error` (if the engine reports one) |
| `readout` | five times a second | `peaks` (per input channel, the largest tone above 10 Hz: `channel`, `freq_hz`, the power-weighted centre of its main lobe, and `level_dbfs`, the power in the main lobe divided by the window's equivalent noise bandwidth in bins), `triggered`, `run_state` (as in `state`), `missed_frames` (frames the gateway's reader lost since it started), `segments` (segments in the average) |

Scope traces are sent at the gateway's update rate (30 per second by default) when a new trace exists; a spectrum is
sent when a new segment has entered the average, with every bin from 0 Hz to half the sample rate. Spectrogram rows
are sent at the update rate, all rows made since the last message in one message. A row is the one-sided power
spectrum of one windowed segment of `nfft` samples, with the conventions of the spectrum, in dBFS; a new segment
starts every `nfft (1 - overlap)` samples. When segments would come faster than 100 per second, consecutive segments
are averaged (power) into one row, and `rows_averaged` says how many. At a break in the data (Section 2) the partial
segment and the partial average are dropped and the next row is flagged. A binary message starts with a 32-byte
header, little-endian:

| Offset | Field | Type | Content |
|---|---|---|---|
| 0 | `kind` | 32-bit unsigned | 1 scope, 2 spectrum, 3 spectrogram rows |
| 4 | `channels` | 32-bit unsigned | Channels in the message |
| 8 | `points` | 32-bit unsigned | Values per channel |
| 12 | `flags` | 32-bit unsigned | Bit 0: the values are minimum-maximum pairs (`points` is then twice the pixel count) |
| 16 | `x0` | 64-bit float | Scope: time of the first value in s, relative to the trigger; spectrum: frequency of the first bin in Hz |
| 24 | `dx` | 64-bit float | Spacing of the values in s or Hz |

For a scope or a spectrum the header is followed by `channels` × `points` 32-bit floats, channel after channel:
sample values (full scale = 1) for the scope, dB relative to full scale for the spectrum.

For spectrogram rows `channels` is 1, `points` is the number of bins (`nfft / 2 + 1`), `x0` is 0 and `dx` the bin
width in Hz, and the header continues:

| Offset | Field | Type | Content |
|---|---|---|---|
| 32 | `rows` | 32-bit unsigned | Rows in the message |
| 36 | `channel` | 32-bit unsigned | Input channel of the rows |
| 40 | `row_interval` | 64-bit float | Time between rows in s (`rows_averaged × nfft (1 - overlap) / rate`) |
| 48 | `time0` | 64-bit float | Time of the first row in s: engine index of the end of its data divided by the sample rate |
| 56 | `flags` | `rows` bytes, then zeros to a multiple of 4 | Bit 0: the data before this row do not follow on (a break) |

followed by `rows` × `points` 32-bit floats in dBFS, row after row, the oldest first.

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
| Trigger level and markers, breaks in the spectrogram | `#CA5010` | Fluent charting palette, qualitative 7 [U4] |
| Spectrogram colour maps | `viridis` (default), `magma`, `inferno`, `cividis`: 256 RGB entries each | Copied unchanged from matplotlib 3.10.6, `lib/matplotlib/_cm_listed.py` [U8], into `frontend/web/colormaps.js` by `frontend/tools/make_colormaps.py`; each value v (0 to 1) is shown as round(255 v). viridis, magma and inferno by N. J. Smith and S. van der Walt (viridis also E. Firing), released under CC0 [U6]; cividis by J. R. Nuñez, C. R. Anderton and R. S. Renslow, derived from viridis, released under CC0 [U7] |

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
- [U6] N. J. Smith, S. van der Walt, E. Firing, mpl-colormaps (viridis, magma, inferno, plasma), `colormaps.py` and
  `LICENSE.txt` (CC0 public domain dedication). https://github.com/BIDS/colormap
- [U7] J. R. Nuñez, C. R. Anderton, R. S. Renslow, "Optimizing colormaps with consideration for color vision deficiency
  to enable accurate interpretation of scientific data", PLOS ONE 13(7): e0199239 (2018), CC0.
  https://doi.org/10.1371/journal.pone.0199239
- [U8] matplotlib 3.10.6, `lib/matplotlib/_cm_listed.py` (the installed copy; the tables `_viridis_data`,
  `_magma_data`, `_inferno_data`, `_cividis_data`). https://github.com/matplotlib/matplotlib
- [A1] Microsoft, "Interlocked Variable Access" (Win32 synchronization), paragraphs 2 and 3, and "Synchronization and
  Multiprocessor Issues", section "Memory Ordering".
  https://learn.microsoft.com/en-us/windows/win32/sync/interlocked-variable-access
  https://learn.microsoft.com/en-us/windows/win32/sync/synchronization-and-multiprocessor-issues
- [A2] Intel, Intel 64 and IA-32 Architectures Software Developer's Manual, Volume 3A, order number 253668-093US
  (September 2026): §11.1.1 "Guaranteed Atomic Operations", p. 11-2; §11.2.2 "Memory Ordering in P6 and More Recent
  Processor Families", p. 11-7. https://cdrdv2.intel.com/v1/dl/getContent/671190
- [A3] AMD, AMD64 Architecture Programmer's Manual, Volume 2: System Programming, publication 24593, revision 3.42
  (March 2024): §7.2 "Multiprocessor Memory Access Ordering", pp. 189-190; §7.3.2 "Access Atomicity", p. 195. Read
  from the Internet Archive capture of
  https://www.amd.com/content/dam/amd/en/documents/processor-tech-docs/programmer-references/24593.pdf
- [A4] Arm, Arm Architecture Reference Manual for A-profile architecture, DDI 0487 version M.d: §B2.1 "About the Arm
  memory model", p. B2-248; §B2.2.1 "Requirements for single-copy atomicity", p. B2-250; §B2.6.2 "Data Memory
  Barrier", p. B2-299; §B2.6.10 "Load-Acquire, Load-AcquirePC, and Store-Release", p. B2-304.
  https://developer.arm.com/documentation/ddi0487/latest/
- [A5] CPython, tag v3.13.18: `Objects/memoryobject.c`, `UNPACK_SINGLE` and `PACK_SINGLE` (lines 1754-1759 and
  1854-1859, `memcpy` at lines 1757 and 1858); `Modules/_ctypes/cfield.c`, `Q_get` and `Q_set` (lines 928-934 and
  899-909). https://github.com/python/cpython/tree/v3.13.18
- [A6] NumPy, main at commit c7ec8415ddf60962cea8a183baaaa25fca4aea35: `numpy/_core/src/multiarray/scalarapi.c`,
  `PyArray_Scalar` (copyswap at line 606); `numpy/_core/src/multiarray/arraytypes.c.src`, `_basic_copy` (`memcpy`,
  line 2132), the copyswap functions (line 2166) and `@TYPE@_getitem` (typed dereference, line 348).
  https://github.com/numpy/numpy
- [A7] Microsoft, WaitForSingleObject (return value `WAIT_ABANDONED`), Mutex Objects (abandoned mutexes), CreateMutexW
  (named mutexes, the `Local\` prefix) and Kernel Object Namespaces.
  https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitforsingleobject
  https://learn.microsoft.com/en-us/windows/win32/sync/mutex-objects
- [A8] Microsoft, FlushProcessWriteBuffers (flushes the write queue of each processor that runs a thread of the
  calling process, by an inter-processor interrupt).
  https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-flushprocesswritebuffers
