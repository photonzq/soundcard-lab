# Interfaces between the engine and its clients

This note is the contract between the parts of the program that are written separately: the engine (C++), the
gateway (C++, `gateway/`), the web pages, and the Python library the checks use (`frontend/scm_client`). Code on either side of an interface is built against this note, and a
change to an interface is made here first. The byte layouts of the shared memory that already exist are defined in
`../../engine/src/shm_layout.h`, `block_log.h`, `events.h` and `ring.h`; this note adds what the front end needs and
states the rules that the headers alone do not show.

## 1. Who changes what

Each part has one owner at a time, so that two writers never edit the same file. An interface change that reaches into
another part's files is listed here before it is made.

| Part | Files | Interfaces it provides |
|---|---|---|
| Engine core and streams | `engine/src/*` except those below | Control and stream mappings (Section 2), output ring, results mapping and live processing (Sections 10 and 11), generator sources (Section 12), frequency-response methods (Section 13) |
| Engine command path | `engine/src/command_ring.h`, `engine/src/engine_dir.h`, `engine/src/engine_dir.cpp`, `engine/src/gen_commands.h`, `engine/src/gen_commands.cpp`, `engine/src/shm_access.cpp`, `engine/apps/engine_main.cpp` | Directory mapping, command mapping, helper library, the commands the engine executable executes (Sections 3 to 6) |
| Engine diagnostics | [Engine diagnostics](../../engine/diagnostics/) | Optional native checks, layout dump, FFT demo and loopback probe |
| Front end | `frontend/` | Gateway and page protocol (Section 8), page colours and fonts (Section 9), measurements (Section 18) |
| Gateway | `gateway/` | The gateway and the recorder as compiled programs (Sections 8 and 15.5; plan Section 36) |

The Python gateway, `frontend/gateway.py` with the services of `frontend/scm_client`, and the Python recorder,
`frontend/recorder/`, which the paragraphs below name as they were when written, were retired once the compiled
gateway had passed the end-to-end test (plan Sections 36.8 and 36.9); the repository's history keeps them up to commit
`eed46f5`.

The command path and the front end are edited by one line of work, which owns these files: the engine executable and the
render-time queue, the gateway (`frontend/gateway.py`), the client package (`frontend/scm_client/`), the pages
(`frontend/web/index.html`, `app.js`, `style.css` with the rules several pages share and each page's own stylesheet or
`<style>` block for the rest (ui_audit.md, SHR-21), the generator page `generator.html` and `generator.js`, and
`plot.js`, the drawing both pages share, the Files page `files.html` and `files.js`, the Record panel `record.js` and
the Snapshot buttons' `save.js`) and the front end's checks. Another line of work that needs a change in one of them,
such as the layout rules of Section 9.1 applied to a panel, waits until the owner has committed its edits, makes its
change in its own commit, and says here what it changed; the two never edit the same file at the same time.

Changes made under this rule by another line of work: Section 9.1 applied to the spectrum's panel (the averaging and
the cross-spectrum in folded boxes whose summaries state what is in force, the frame count, the duration, the channel
pair and the noise line shown only where they apply, the cross-spectrum box hidden with fewer than two input channels,
Stop and Continue as one button `avg-hold`), the tone's Start and Stop merged into one button `tone-toggle`, with
`page_logic_check.js` and `page_render_check.py` following them, in the commit that adds this paragraph.

The intermodulation, A-weighted noise and AES17 dynamic range of Section 18, made by the line of work that keeps
the plan's Sections 20 and 21, in its own commit after e28679a: `scm_client/measure.py` (`intermod`,
`a_weighting_power` and the new fields of `spectrum`), `intermodRows` and the new rows of `showMeasurements` in
`web/app.js`, `check_intermod_and_weighting` in `checks/processing_checks.py`, and the two-tone readout in
`checks/page_logic_check.js`; then the removal of slow components before the waveform's crossings are counted, in
`scm_client/measure.py` (`peak_frequency`, `crossing_frequency` with a hint, `waveform` with `f_hints`), one line in
`gateway.py` that passes the spectrum's fundamental as the hint, `check_crossing_frequency` in
`checks/processing_checks.py`, and the same hint in `checks/engine_results_check.py`.

The meters of Section 19, made by the same line of work in its own commit: in the engine core, `meters.h` and
`meters.cpp` (new), the meters in the live processor (`live.h`, `live.cpp`: `live_meters_init`, `live_meters_set`,
`live_meters_reset`, a sixth results slot), `RES_METERS` and `kMetersSlot` in `results_layout.h` and `meters.cpp` in
`engine/CMakeLists.txt`; in the command path, codes 80 and 81 in `command_ring.h` and `engine_main.cpp`; the
diagnostic `meters_checks.cpp`; in the front end, `scm_client/meters.py` (new), the `meters` view, messages and route
and the interval sent again to a new engine in `gateway.py`, the Meters page `web/meters.html` and `web/meters.js`
(new), the checks `checks/meters_page_check.js` and `checks/meters_page_render_check.py` (new), and `/meters` among
the pages of `checks/pages_header_check.py`.

Windows' processing of the input (Section 17), made on the branch `input-processing-ui` and merged with the
owner's commit 6b0b584 after it: in the engine executable, the input as a structure that can be reopened
(`Input`, `input_open`, `input_reopen`), `--processing`, codes 60 to 62, the restore of the enhancements setting
at start-up, at the loss of the client that asked and at shutdown, the effects listed again once a second; the
live processor and the results mapping are freed before the input is reopened and set up again for its new slot
(`live_attach`, `live_detach`); in `command_ring.h`, codes 60 to 62; in the gateway, the `input` message, the
streams' `processing` and `input_message`, and the restore at its shutdown; in `scm_client/layout.py`, layout
version 5 and the effect names; on the page, the "Input processing" panel; `page_logic_check.js`,
`page_render_check.py` (`--processing`) and the new `input_processing_check.py`. Then, on the same branch, the
device selection of Section 17.6: in the engine executable, streams opened by endpoint identifier, the output
opened, started and closed by steps of its own so that it can be reopened, the device list mapping, codes 63 and
64 and an endpoint in code 60; in `command_ring.h`, codes 63 and 64; in the gateway, the `output` and `devices`
messages and the state's `devices`, `output_message` and the streams' `device_id`; in `scm_client`, the device
list's layout and its reader (`DeviceList`); on the page, the Input and Output panels at the top of the sidebar,
replacing the "Input processing" panel; the checks follow, and `page_logic_check.js` also checks that every
element the script looks up exists in the page.

The recorder of `recording.md`, Section 6, made by the line of work that wrote that note, in commit 3fcf026: a new
folder `frontend/recorder/` (`core.py`, `record.py`, `export.py`, `recorder_checks.py`, `recorder_live_check.py` and
`README.md`). It imports the client package (`scm_client.engine`, `scm_client.reader` and `scm_client.layout`) and
`engine_bin` from `checks/end_to_end_check.py` without changing them, so no file of the owner's changed. Its
interfaces for the gateway and the page, and what it asks of them, are in Section 15.5. Who keeps the folder from now
on is the user's decision; until then the line of work that made it changes it, and the gateway's owner asks for
changes to it in Section 15.5.

Changes the command path makes to files of the engine core, all additive:

- `output.h` and `output.cpp`: the output gains a pointer to a render-time command queue (Section 6), null unless the
  engine executable sets it, and `output_render` applies the queue at the first index of each block before rendering.
- `engine/CMakeLists.txt`: targets for the helper library and engine executable, plus the optional archive subdirectory.
- `engine_host.h` and `engine_host.cpp` (for Section 17): `host_close_results` closes the results mapping and clears
  its name in the state record, so that a reopened input gets a new one; each results mapping after the first has
  a new name (a suffix counting them), because a client may still hold the previous one.
- `device_list.h` and `device_list.cpp` (new, for Section 17.6), `shm_layout.h` (`devices_mapping` in the state
  fields), the diagnostic `layout_dump.cpp` (the new structures), `core_checks.cpp` (the state record's size) and
  `engine/CMakeLists.txt` (`device_list.cpp` in `engine_win`).

Changes the engine core asks of the other parts:

- Command path: create the results mapping, call the live processor and execute codes 30 to 38 and 40 to 42 in the
  engine executable (Sections 11.4 and 12); print the results structures and the state record's `results_mapping` in
  the diagnostic `layout_dump.cpp`.
- Front end: read the scope and the spectrum from the results mapping (Section 10) and send them to the page as the
  binary messages of Section 8, setting the engine's scope and spectrum with the commands of Section 11.3 instead of
  computing them; the gateway's own computation stays as the reference in its checks.
- Engine core, asked by the command path: the sweep source does not pass through the source envelope
  (`sweep_value` in `generator.cpp` applies neither the stop index with its ramp nor the burst gate), so a sweep can
  be neither ramped out nor gated in bursts. Until it does, the engine executable ends a stopped or replaced sweep by
  letting the sweep in progress finish with its fade and not repeat (Section 5), and code 42 has no effect on a sweep.
- Every client: the control mapping's layout version is 7; version 7 added `input_controls_mapping` (64 bytes,
  zero-terminated, Section 28) to the state record after `devices_mapping`, the state record being 5840 bytes;
  version 6 added Windows' volume settings to the stream status
  after its reserved word (Section 22.1), a stream status being 688 bytes and the state record 5776 bytes. Version 3 added `time_mismatches` (64-bit unsigned, stale
  packets dropped by the capture's time rule; a packet that the rule writes after finding its reference off counts
  as none, and gives the event 24, `EV_TIME_REBASE`, with `arg0` its disagreement with the old reference in frames,
  signed, and `arg1` the stale frames put back; framework plan, Section 4) to the stream status after
  `clipped_samples`; version 4 added
  `results_mapping` (64 bytes, zero-terminated) to the state record after `last_error_text`; version 5 added ten
  32-bit fields to the stream status after `stream_mapping`, for Windows' processing of the input (Section 17.4),
  and `devices_mapping` (64 bytes, zero-terminated, the device list of Section 17.6) to the state record after the
  streams, so that a stream status is 656 bytes and the state record 5520 bytes. No earlier offset moved. A client
  built for an older version refuses the mapping at rule 1 of Section 2.
- Lock-in (Section 16): built through to the page. The engine core holds the demodulator bank, the PLLs, the lock-in
  stream and the snapshot slot (`engine/src/lockin.cpp`, `.h`, `engine/src/pll.cpp`, `.h`, the live processor and
  `host_create_lockin_stream`); the engine executable carries codes 50 to 55; the gateway forwards the snapshot and
  the stream and takes the page's `lockin` messages (Section 8); the lock-in has its own page at `/lockin`
  (Section 16.5), where the offset $\Delta$ for a generator reference is shown, measured and set (the `delta` message and
  state record of Section 8); and the feedback path, fast demodulators and a controller (Section 16.6, codes 56 to 59). Checks: `frontend/checks/lockin_end_to_end_check.py` and `lockin_page_render_check.py`.

## 2. The mappings that exist

The engine creates a control mapping for its lifetime (header with heartbeat, state record, event ring) and one stream
mapping per open stream slot (stream header with the ring counts, block records, interleaved 32-bit float samples),
and, when it processes a capture stream for the clients, a results mapping (Section 10) whose name is in the state
record.
Readers follow these rules:

1. Attach by name, then check the magic value and the layout version before reading anything else.
2. Copy the state record under its sequence count: retry while the count is odd or changes during the copy.
3. Read a ring without the writer waiting: load the write count $w_1$, copy, load it again as $w_2$, and keep only the
   frames from $\max(s, w_2 + K - C)$ on, with $K$ the largest write and $C$ the capacity from the stream header
   (`ring_copy_lossy` in `ring.h`). The rule holds because every writer publishes at most $K$ frames at once: a
   writer with more frames writes them in several steps, as the lock-in stream does after the processing fell behind
   (Section 16).
4. Split the copied frames into continuous pieces with the block records (`blocks_pieces` in `block_log.h`) and start
   any averaging or phase-sensitive processing again at each piece marked as following a break. A break that no
   piece of the present read carries, because a gap or a silent packet ends the frames copied, marks the first piece
   of the next read (`blocks_pieces`' `break_owed`, kept by `reader_poll` in `stream_reader.h` and by
   `scm_client/reader.py`).
5. Treat the engine as gone or not answering when the heartbeat in the control header has not changed for three
   heartbeat intervals. The gateway tells the two apart: while the engine process it attached to still runs (on
   Windows a handle on that process, opened when it attached; on Linux `kill(pid, 0)`) and the directory still names
   that engine's control mapping and pid, the engine is busy or paused, so the gateway keeps the link and every setting
   the engine holds, shows "the engine is not answering; waiting for it, settings kept" at the warning level and
   carries on when the heartbeat moves again. Once that process has ended, or the directory names another engine, it
   lets the engine go, and the next engine it finds gets every setting again (`gateway/src/engine_link.cpp`,
   `engine_same_runs`). A client attaches only to an engine whose process runs, since on Linux a killed engine leaves
   its mappings and the directory behind (Section 27.1). Check: `gateway/checks/engine_link_check.cpp`, with a stand-in
   engine in the check's own process whose heartbeat stops for 0.5 s, a directory changed to name another engine, a
   child process standing in for the engine and killed, and a pid that names no process.

## 3. Finding the engine: the directory mapping

Every run of the engine uses fresh mapping names, so a client finds the current ones through a mapping with a fixed
name, `Local\scm-engine` (the prefix `scm` is a placeholder until the program has a name). The engine creates it, or
opens the one an earlier run left behind while a client still held it, and overwrites it at start-up. When it stops it
withdraws the entry (`engine_dir_withdraw`): if the entry still names it, it writes 0 into `engine_pid`, so that a client
still holding the mapping reads that no engine runs, and on Linux it removes the mapping's name (Section 27.1).

| Offset | Field | Type | Content |
|---|---|---|---|
| 0 | `magic` | 8 bytes | `SCMDIR01` |
| 8 | `layout_version` | 32-bit unsigned | 1 |
| 12 | `engine_pid` | 32-bit unsigned | Process ID of the engine that wrote the entry |
| 16 | `engine_start_utc_100ns` | 64-bit unsigned | UTC start time, 100-ns units since 1601 |
| 24 | `sequence` | 64-bit unsigned | Sequence count (odd while the engine writes the entry) |
| 32 | `control_mapping` | 96 bytes | Name of the control mapping, zero-terminated |
| 128 | `command_mapping` | 96 bytes | Name of the command mapping, zero-terminated |

The mapping is 4096 bytes long. A client reads it under the sequence count, checks that a process with the number
`engine_pid` runs (0 never does; a crashed engine's number no longer does), then attaches to the two mappings it names
and checks that the control header's process ID equals `engine_pid`. The gateway (`gateway/src/engine_link.cpp`) and
the client package (`scm_client/engine.py`, `process_running`) do so; both say "the engine named in the directory has
stopped" otherwise.

One engine runs per Windows session: the directory mapping's name is fixed, so a second engine that starts while one
runs takes the directory over (or fails to open a device the first holds in exclusive mode). A client that started an
engine itself compares the directory's `engine_pid` with the process it started before it trusts the directory.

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
| 8 | `status` | 32-bit unsigned, atomic | 0 pending, 1 done, 2 failed, 3 abandoned, 4 unknown command (a client's poll answers 255, lost, when a later command has taken the record; 255 is never stored) |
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
2. To send a command, the client reserves record number $i$ by changing `reserved_count` from $i$ to $i + 1$ with one
   compare-and-swap, made only while $i$ - `done_count` is below `record_capacity` and repeated until it succeeds;
   it then writes the record in slot $i \bmod$ `record_capacity` with `seq` = 0 and `status` = 0, and stores `seq` =
   $i + 1$ with release ordering. A check of the room followed by a separate fetch-and-add would let two clients
   that both found one record free take the record the engine is executing (race_audit.md, RACE-10).
3. The engine checks the ring at least every 5 ms and executes the records in order from `done_count`. It waits up to
   1 s for a reserved record to be written; a record still unwritten then is marked abandoned. After executing a
   command it writes `result_code`, `results` and `reply`, stores `status` with release ordering, and increments
   `done_count`.
4. The client waits, with a time-out, until `status` is no longer 0 while `seq` still equals $i + 1$, reads the
   results, and checks `seq` again after an acquire fence. The client wrote $i + 1$ itself, and only the reservation
   of a later command (the `record_capacity`-th after it, once this one is done) changes it, so a `seq` that is no
   longer $i + 1$, before or after the copy, means the result is lost: the command ran (or was abandoned), and the
   client says so at once instead of waiting for its time-out, and never takes a copy torn between two commands
   (`command_poll`, `CS_LOST`; race_audit.md, RACE-12). The gateway's reply is then "result lost: later commands took its record".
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
| 20 | `TONE_SET` | tone number 0 to 3 | `args[0]` frequency in Hz, `args[1]` peak amplitude (full scale 1), `iargs[0]` output channel mask (0: no output; bits above the stream's outputs are cut, so `0xFFFFFFFF` is every output) | `results[0]`: output index at which the change starts | Starts the tone with a ramp, or changes a playing tone: frequency phase-continuously, amplitude by a ramp |
| 21 | `TONE_OFF` | tone number 0 to 3 | none | `results[0]`: output index of the ramp-out | Ramps the tone out |
| 23 to 26 | `CORR_SET`, `CORR_ENTRIES`, `CORR_OFF`, `CORR_AVERAGE` | none | Section 41.2 | Section 41.2 | The correlation page's averager (framework_plan.md, Section 145) |
| 30 to 38 | the live oscilloscope and spectrum | | as in Section 11.3 | as in Section 11.3 | as in Section 11.3, with the details below |
| 40 | `SOURCE_SET` | source number 0 to 7 | as in Section 12, with the details below | `results[0]`: output index at which the change starts, `results[1]`: the amplitude applied, `results[2]`: the multitone's crest factor or the sweep's length in s | Starts the source with a ramp, or replaces the source of that number with a cross-fade |
| 41 | `SOURCE_OFF` | source number | Optional `iargs[0]` guards the output generation returned by code 40 in `results[3]` | none | Ramps the source out (a sweep finishes the sweep in progress) |
| 42 | `SOURCE_BURST` | source number | `args[0]` period (s), `args[1]` on time (s); period 0 ends the bursts | none | Gates the source (not a sweep, Section 1) |
| 44 | `PASS_SET` | none | the pass-through's margin, latency and gain limit (Section 23.2) | none | Sets the pass-through and measures its offset again |
| 45 | `PASS_STATUS` | 0 or 1 | none | the state, the offset, the latency, the missing frames; the least offset, the headroom and the drift (Section 23.2) | Reads the pass-through's status |
| 46 | `TABLE_LOAD` | source number 0 to 7 | `iargs[0]` length in samples (2 or more, inside its 32 bits), `iargs[1]` load number ($> 0$), `text` shared-memory mapping name (`ArbTableShmHeader` + `length` float32 samples; Section 12) | `results[0]`: load number, `results[1]`: sample count | Copies a finite float32 waveform table into the command thread's staging buffer for source slot `target` |
| 43 | `SOURCE_STATUS` | none | none | `results[0]`: bit $k$ set while source number $k$ plays, a start or stop of it that the engine has posted but the render thread not yet applied counted as done (race_audit.md, RACE-4), `results[1]`: source changes dropped because the generator was full, `results[3]`: bit $t$ set while tone $t$ plays, counted the same way (race_audit.md, RACE-5) | The command path's query, so that a client sees a sweep played once end by itself, and, after a command that got no answer in time, what came of it: the engine answers it only after carrying out every earlier command, and the gateway then sets the tones and sources whose last command got no answer as the engine has them |
| 60 | `INPUT_REOPEN` | none (the engine's input) | `iargs[0]`: 0 shared and raw, 1 shared with Windows' processing, 2 exclusive, 3 ASIO; `text`: an endpoint identifier from the device list (Section 17.6), empty for the same endpoint, or with mode 3 `asio:` followed by a driver's name; `args[0]`: the exclusive-mode rate (Hz, 8000 to 768000; 0 as before); `args[1]`: the buffer (ms, with mode 3 frames per half; 0 as before, negative the default; Section 17.6) | `results[0]`: the input's new stream slot | Closes the input and opens it again as asked; if that fails, opens it as it was (`result_code` 6). Mode 3 moves both directions onto the ASIO driver named, and any other mode moves them off a driver (Section 17.6); the reply is then "input and output reopened", or "ASIO failed; see the console" and "reopen failed; ASIO as before" when it fails. If the render thread does not finish an output block within 1 s while the engine takes the pass-through's input back, the input is left open as it was and the command is refused with "The output is busy: try again." (`result_code` 6); the engine's console reports the stalled render thread (race_audit.md, RACE-9). It also reopens an input whose device was lost or whose stream failed (Section 8.12), on the lost endpoint unless `text` names another, and opens an input when none is open, on the endpoint named or the default (answering as a reopen, or "open failed; no input"). Leaving an endpoint whose enhancements the engine switched off puts them back first |
| 61 | `SYSFX_DISABLE` | none (the engine's input) | `iargs[0]` = 1: the user agreed to this change (Section 17.3) | `results[0]`: the endpoint's value afterwards (1 disabled, 0 enabled, $-1$ not set) | Switches the device's enhancements off and reopens the input; puts them back at once if the reopened stream still lists an effect (`result_code` 9). Refused without consent (7) or when the write is refused (8) |
| 62 | `SYSFX_RESTORE` | none (the engine's input) | none | `results[0]`: as for 61 | Puts the device's enhancements back as they were and reopens the input |
| 63 | `DEVICES_REFRESH` | none | none | `results[0]`: endpoints listed | Lists the active endpoints again into the device list (Section 17.6), for example after a device was plugged in |
| 64 | `OUTPUT_REOPEN` | none (the engine's output) | `iargs[0]`: 0 shared, 2 exclusive, 3 ASIO; `text`: an endpoint identifier, empty for the same endpoint, or with mode 3 `asio:` followed by a driver's name; `args[0]` and `args[1]`: the rate and the buffer, as for code 60 | `results[0]`: the output's new stream slot | Closes the output and opens it again as asked, with the generator made again for its channels and rate, so every tone and source stops; if that fails, opens it as it was (`result_code` 6). Mode 3 and a mode off a driver move both directions, as for code 60. It also reopens an output whose device was lost or whose stream failed (Section 8.12), on the lost endpoint unless `text` names another, and opens an output when none is open, on the endpoint named or the default (answering as a reopen, or "open failed; no output") |
| 67 | `INPUT_CONTROLS_REFRESH` | none (the engine's input) | none | `results[0]`: controls listed; `results[1]`: microphones (routes) listed | Reads the input's controls again, with PipeWire's tools and the codec's description (Section 28.2) |
| 68 | `INPUT_CONTROL_SET` | none (the engine's input) | `iargs[0]`: the control's index in the list; `args[0]`: the gain in dB, the nearest position taken | `results[0]`: the value read back, dB | Sets one control (Section 28.4) |
| 69 | `INPUT_ROUTE_SET` | none (the engine's input) | `text`: PipeWire's route name | none | Chooses the microphone in shared mode (Section 28.4) |
| 75 | `INPUT_CHANNELS_SET` | none (the engine's input) | `iargs[0]`: 0 In 1 left and In 2 right, 1 left on both, 2 right on both, 3 swapped | none | Maps the input's channels to In 1 and In 2 (Section 28.5) |
| 77 | `GEN_REFERENCE` | none (the engine's output) | `iargs[0]`: 0 a tone, 1 a source slot, 2 the generator's last applied change (`results[0]` only; framework_plan.md, Section 89.7), 3 a row's own modulating oscillator (Section 42.2, with `iargs[2]` its part); `iargs[1]`: its number, or the row | `results[0]`: the output index $n_0$; `results[1]`, `results[2]`: the phase $\phi_0$'s high and low 32 bits; `results[3]`: the phase step per frame | A tone's or periodic source's phase reference, for the preview's phase trigger (Section 8.10); result code 3 when it does not play or keeps no phase |
| 85 to 87 | the zoom spectrum: `ZOOM_SET`, `ZOOM_OFF`, `ZOOM_AVERAGE` | the demodulator (85) | as in Section 40.2 | as in Section 40.2 | as in Section 40.2 |
| 88 | `GEN_MOD_SET` | the row (0 to 11) | as in Section 42.2 | as in Section 42.2 | A row's modulation (Section 42) |
| 89 | `FRA_REFINE` | none | as in Section 13.7 | none | The automatic refinement of the next stepped run (Section 13.7) |
| 99 | `SHUTDOWN` | none | none | none | Stops the streams and ends the engine |

Amplitudes above the output's level limit are held at the limit, and the reply says so; for code 40 this applies to
the peak amplitude, the rms value of a noise and the value of DC alike, and for a multitone to the peak of its tones'
sum, the sum of their amplitudes, which is held there with every tone scaled alike (`gen_hold_multitone`,
framework_plan.md, Section 123; an excess under 1e-3 of the limit, the gateway's rounding, held without a word).
A multitone's `results[1]` is that sum as played.

**Code 40 in detail**, as the engine executable reads it (`iargs[0]` = kind + 256 × sub-kind):

| Kind | Code | Sub-kind | `iargs[2]` | `iargs[3]` | `args` used |
|---|---|---|---|---|---|
| White noise | 3 | 0 uniform, 1 Gaussian | seed | | `args[1]` rms, `args[5]` ramp |
| Pink noise | 4 | | seed | | `args[1]` rms, `args[5]` ramp |
| Wave | 5 | 0 square or pulse, 1 triangle, 2 sawtooth | | | `args[0]` frequency, `args[1]` peak amplitude, `args[2]` duty, strictly between 0 and 1, refused otherwise with "duty not between 0 and 100 %" (framework_plan.md, Section 126.7; 0 was once read as 0.5), `args[5]` ramp, `args[7]` phase |
| DC | 6 | | | | `args[1]` value, `args[5]` ramp |
| Sweep | 7 | 0 exponential, 1 synchronized, 2 linear | | | `args[0]` $f_1$, `args[1]` amplitude, `args[3]` $f_2$, `args[4]` length, `args[5]` fade, `args[6]` repeat period (0 once) |
| Periodic noise | 8 | 0 white, 1 pink, 2 IEC 60268-16's speech spectrum (Section 13.6) | period ($2^k$ frames, at least 16) | seed | `args[0]` band low, `args[1]` rms, `args[3]` band high, `args[5]` ramp |
| Multitone | 9 | 0 Schroeder, 1 random, 2 zero phases | period ($2^k$ frames) | number of tones, 1 to 4 | the tones in `text` as pairs "frequency amplitude" separated by spaces, for example `700 0.1 2100 0.1`, at most 63 characters: the gateway writes each frequency to 6 significant digits and each amplitude to 6, or 5 or 4 where four tones need it (framework_plan.md, Section 123); `args[1]` is not used; `args[5]` ramp |
| Maximum-length sequence | 10 | | order, 2 to 20 | | `args[1]` amplitude, `args[5]` ramp |

`iargs[1]` is the channel mask, cut to the stream's outputs: 0 plays on no output, as a row that only modulates
another (framework_plan.md, Section 119; until then 0 meant every channel), and `0xFFFFFFFF` on every output.
Times are in seconds; a ramp of 0 takes the engine's ramp
(`--ramp-ms`), and a negative ramp means none: the gateway sends −1 when the page asks for a ramp of 0 ms. White noise (kind 3) is an addition of the command path to the kinds of Section 12.

**Codes 30 to 38 in detail.** Code 30 with an auto time-out of 0 (`args[5]`) takes 0.25 s. The generator trigger
reads the tone's phase reference, which the render thread publishes after every change of the tone. The engine
follows the tone's grid, its step and its phase at output index 0, not each reference: a change of level alone
republishes the reference on the same grid and changes nothing, while a new frequency or phase, the tone starting
or stopping, or a new $\Delta$ from code 35 writes the new grid into the running trigger. The scope's settings, a
Stop, Single's held trace and the triggers waiting stay; only the average starts again (race_audit.md, RACE-2). A
tone's new grid holds from the input index its change reaches, the change's output index plus $\Delta$: the input
before it still carries the tone as it was and keeps the old grid's triggers, or none when the tone had not played
(RACE-8). A tone that does not play gives no triggers, and the reply of code 30 says so. Code 33's
`args[1]` is the shortest time between two published spectra. Codes 37 and 38 act on the spectrum last set, so a
client sends code 37 again after each code 33.

## 6. Changes to the output while it plays

A setting that changes while the render stream runs must be applied by the render thread, between two blocks, so that
the generator is never read and written at once. The command path therefore keeps a single-producer, single-consumer
queue of generator changes: the engine's command thread writes, and the render thread drains it at the first index of
each block in `output_render`, before `gen_render`. A change takes effect at that index. Frequency changes use the
generator's phase-continuous retune; an amplitude change cross-fades a ramp-out of the old tone into a ramp-in of a
new one with the same frequency and phase, so that the output never steps.

**Sources (codes 40 to 42).** The command thread builds each source whole on a staging generator with the output's
channels and rate, including the tables of the periodic noise, the multitone and the maximum-length sequence, and
posts the finished source through the same queue; the render thread copies it into the generator at the first index of
a block, with its start index there, and never allocates. A source that replaces another of the same number
cross-fades with it. A source that has ended (its ramp-out done, or a sweep played to its end) is removed at a later
block, and the memory it owns goes back to the command thread through a second queue of 64 pointers, which frees it;
when that queue is full the removal waits. The render thread also publishes, for each source number, whether it plays
(read by code 43), and for each tone its phase reference under a sequence count (read by the generator trigger).

**An urgent stop and the starts around it.** An urgent stop silences every tone and source at the render thread's
next block. Until the render thread has applied it, codes 20 and 40 and the FRA's starts are refused with "Stop
still settling. Try again.". A tone or source start that the command thread took before the stop, and that would
be posted after it (a long sequence takes up to about 100 ms to build), is refused with "Stopped while starting.".
As a backstop, every change the command thread posts carries the stop the render thread had applied when the
command was taken, and the render thread drops a tone start, a source start or rebuild, or an FRA start whose
stop is older than the one it has applied since, so that nothing taken before a stop plays after it, whatever the
timing (race_audit.md, RACE-3). The engine's console says how many starts a stop dropped this way.

## 7. Atomic operations from Python: the helper library

Python has no atomic operations on shared memory, so the engine's build makes a small library, `shm_access.dll`
on Windows, that a client loads with `ctypes`; it comes with the engine's check programs (Section 7.2):

| Function | Operation |
|---|---|
| `uint64_t scm_load_u64(const void* p)` | Load with acquire ordering |
| `void scm_store_u64(void* p, uint64_t v)` | Store with release ordering |
| `uint64_t scm_fetch_add_u64(void* p, uint64_t v)` | Atomic add, returns the old value |
| `uint32_t scm_load_u32(const void* p)` | Load with acquire ordering |
| `void scm_store_u32(void* p, uint32_t v)` | Store with release ordering |
| `int scm_cas_u32(void* p, uint32_t expected, uint32_t desired)` | Compare-and-swap, returns 1 on success |
| `int scm_cas_u64(void* p, uint64_t expected, uint64_t desired)` | Compare-and-swap, returns 1 on success (version 2) |
| `void scm_fence(void)` | Full memory barrier |
| `uint32_t scm_abi_version(void)` | Version of this table of functions (2; the client requires it) |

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
3. two read-modify-write operations on words that several clients write: reserving a command record (compare-and-swap
   on `reserved_count`, `scm_cas_u64`) and claiming a client slot (compare-and-swap on `in_use`), and the heartbeat,
   which today is a fetch-and-add although only its client writes it;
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

### 7.2 Where the helper library is built

The user asked whether `shm_access.dll` is still used and, if only the Python test programs use it, for it to be built
only where they need it. What uses it now:

1. **Built.** `engine/CMakeLists.txt` added it to the default target of every preset
   (`add_library(shm_access SHARED src/shm_access.cpp)`), so every engine build made it beside `engine.exe`, about
   100 kB on Windows.
2. **Not loaded by the program.** The engine, the gateway, the recorder, `fft_wisdom` and the launcher do not load it;
   the package does not hold it (its `bin` holds `engine`, `gateway`, `recorder` and `fft_wisdom`). The Python gateway,
   which loaded it, was retired when the compiled gateway took its place (framework_plan.md, Section 36.9).
3. **Loaded by the Python client only.** `frontend/scm_client/atomics.py` loads it for `engine.py`, `reader.py`,
   `results.py`, `delta.py` and `shm.py`, and 45 Python programs import these: the live and end-to-end checks in
   `frontend/checks`, `engine/diagnostics/capture_records_probe.py` and `frontend/tools/persist_measure.py`; the live
   suite (`gateway/tools/live_suite.py`) runs the checks. `build.ps1 -RunChecks` and `build.sh --run-checks` do not run them: they run
   the compiled check programs and the page checks, which need no library.
4. **How the checks find it.** `atomics.py` takes the first folder that holds it: `SCM_ENGINE_BIN`, then each preset's
   folder under `%LOCALAPPDATA%\soundcard-engine-build` (`msvc-release`, `msvc-debug`, `msvc-asan`; on Linux
   `~/soundcard-engine-build` with `linux-release`, `linux-debug`, `linux-tsan`). The checks run the release engine as a
   rule (`programs.engine_dir()` takes `msvc-release` first). The library holds atomic loads, stores, fetch-and-add,
   compare-and-swap and a fence, nothing of the engine's build: one built for debugging works with a release engine, and
   only its version (2, `scm_abi_version`) must match.

The ways it could be built:

| Way | What changes | What can happen |
|---|---|---|
| (a) In debug builds only | Built where `CMAKE_BUILD_TYPE` is `Debug` (`msvc-debug`, `msvc-asio-debug`, `linux-debug`) | A Python check run against a release engine finds the library only in a debug build's folder, so each computer that runs those checks needs a debug build of the engine as well (this computer has only `msvc-release` under `%LOCALAPPDATA%` now); the sanitizer presets (`RelWithDebInfo`) would not make it either |
| (b) With the check programs | Left out of the default target (`EXCLUDE_FROM_ALL`) and built by the target `diagnostics`, which `build.ps1 -Checks` and `build.sh --checks` already build, in every preset | A build of the program alone no longer makes it; any build made with the checks has it beside its engine, so the Python checks run against the release engine as now |
| (c) As now | Nothing | Every build makes it; the program never loads it |

In every way, a library already built stays in its folder until that folder is built afresh, since CMake does not
remove the outputs of a target it no longer builds.

**The user's choice: (b), with the check programs.** As built, `engine/CMakeLists.txt` adds the library with
`EXCLUDE_FROM_ALL` and makes the target `diagnostics` depend on it (`add_dependencies(diagnostics shm_access)`), on
Windows and Linux alike; `cmake --build --preset <preset> --target shm_access` builds it alone, as the hand-built
commands in `frontend/README.md` already did. When `atomics.py` finds it nowhere, its message says that the engine's
build makes it with the check programs and names `build.ps1 -Checks`, `build.sh --checks`, the target and
`SCM_ENGINE_BIN`; `engine/README.md` and `frontend/README.md` say the same. Checks on Windows
(`scripts_archive/shm_access_build/`): an engine configured afresh with `msvc-release` has no step naming
`shm_access` among the commands of the default target `all` (0, and 1 naming `engine.exe`) and 2 among those of
`diagnostics` (its compile and its link); the target `shm_access` alone builds `shm_access.dll`; with that library,
`atomics.py` stores, loads, adds and compares and swaps on a local buffer as it must (6 checks), and with no library
to be found it raises the new message. Not checked on Linux, where the same CMake lines apply. The permanent build
on this computer keeps its `shm_access.dll`, built before; its programs do not change.

## 8. The gateway and the page

The gateway is a compiled program on the engine's computer (`gateway/`, plan Section 36). It sets the engine's live
oscilloscope and spectrum with the commands of Section 11.3 and forwards their results (Section 10), computes the rows
of the spectrogram and the measurements of Section 18, serves the page and its files over HTTP, and talks to the page
over one WebSocket. It listens on every network interface unless told otherwise (Section 8.9):
`gateway.exe [--local-only | --host 0.0.0.0] [--port 8765] [--fps 30] [--persist-rate 10] [--web DIR] [--no-mdns] [--mdns-name NAME]`, with `recorder.exe` (Section 15.5) in the same
folder; `--web` names the folder of the pages, by default `frontend/web`. `start.ps1` in the repository's root starts
the engine and the gateway together.

The gateway's loop makes `--fps` passes a second (30 by default): each pass starts one period after the last deadline,
and a pass late by more than a period starts the schedule again from now. On Windows it waits on a high-resolution
waitable timer, since a sleep there ends on the system timer's 15.625 ms tick, which made 30 passes 21
(performance_review.md). The spectrogram's rows wait for a page up to 2000 rows; beyond that they are trimmed back to
2000 once 500 more have come, in one move. CivetWeb runs with `tcp_nodelay`, so that a small message goes at once.
`--persist-rate` (0.5 to 100, 10 by default) is the number of persistence pictures a second the gateway asks of the
engine (Section 24.5). A page gets at most one scope trace, one spectrum and one picture per pass, so a picture rate
near the pass rate beats against it: on the Windows computer 60 pictures a second arrived as 43 to 54 a second at 60
passes and as 59.6 at 120 (performance_review.md, Faster frame rates). For $N$ pictures a second the passes should be
about $2N$.

The gateway reaches the engine through the engine's own headers (Sections 2 to 6) and serves
`frontend/web` at `/static/`, the page at `/`, the generator page at `/generator` (Section 8.1), the Files page at
`/files` and its downloads under `/api/` (Section 8.2), the lock-in page at `/lockin` (Section 16.5), the impedance page at `/impedance` (Section 13.1), the zoom spectrum window at `/zoom` (Section 40.5),
the accent colours at
`/theme.css` (Section 9), the WebSocket at `/ws`, and the REST routes for programs under `/api/v1/` (Section 39). Settings are shared by every page connected to one gateway, except the views each page shows. The gateway
uses tone 0 of the generator; other clients can use tones 1 to 3.

The gateway was ported from a Python gateway (`frontend/gateway.py` with the services of `frontend/scm_client`),
retired once both had passed the end-to-end test (plan Sections 36.8 and 36.9). Where a later section names a Python
module or function as the gateway's, the port's note (archived as
`notes/framework/scripts_archive/gateway_port/PORTING.md`) names the C++ file that ports it; the differences the port
made on purpose are in the plan's Section 36.7. The live checks of `frontend/checks` start `gateway.exe` from its preset
build, or the one the variable `SCM_GATEWAY_BIN` names.

**Page to gateway**: text messages, one JSON object each, with a `type` field. Fields left out keep their value.

| `type` | Fields |
|---|---|
| `scope` | `span` (s, 0.0001 to 10; framework_plan.md, Section 57), `mode` (`auto`, `normal` or `free`), `level` (trigger level, full scale = 1), `channel` (trigger channel, from 0), `slope` (`rising` or `falling`), `position` (fraction of the span before the trigger, 0 to 1), `holdoff` (s, 0 or more: after an accepted trigger, crossings within this time are ignored; triggers are accepted in time order over all the data), `pixels` (width of the plot in device pixels; above two values per pixel the scope is sent as minimum-maximum pairs), `action` (`run`; `stop`, which keeps the last trace; `single`, which arms the scope, shows the first trigger after the arming and stops; in free-running mode `single` takes the first full span after the arming) |
| `spectrum` | `nfft` (a power of two from 256 to 524288), `window` (`hft144d`, the default, `hft116d` or `hft90d` (Heinzel's flat tops), `flattop` (SciPy's flat top), `blackmanharris7` (7 terms), `albrecht7` (Albrecht's minimum-sidelobe window, 7 terms), `blackmanharris`, `hann` or `rect`; framework_plan.md, Section 63, Table 123), `overlap` (0 to 0.96875 of a segment, which the page offers as 0, 0.5, 0.75, 0.875, 0.9375 and 0.96875; a higher one refuses the whole message, the reason in `spectrum.message`; framework_plan.md, Section 132), `triggered` (true: each FFT frame starts at the scope's trigger, one frame per trigger), `average` (`linear`, `exponential`, `peak` or `none`, with the rules of Section 11.2), `length_by` (`unbounded`: a linear average that runs until it is stopped; `count`: `count` segments, for the exponential average its time constant; `seconds`: `seconds` of data, converted to segments as Section 14.4 gives), `count` (1 to 2^32 − 1, the engine's 32 bits), `seconds` (above 0), `cross` (`off`, `real`, `magnitude` or `real_signed`: the cross-spectrum of the pair, Section 14.1; `real_signed`, the real part with its sign, the engine's alone, comes in linear values, plan Section 96), `pair` ([a, b], two different input channels from 0; a pair of one channel twice is not taken), `invert` (true: channel b of the pair taken with the opposite sign, for an input that inverts the signal the two share; framework_plan.md, Section 85.6), `action` (`restart`: drop the average; `stop`: add no more segments, keep the average; `continue`: add segments again) |
| `tone` | `index` (absent or 0: the tone generator, tone 1; 1 to 3: tones 2 to 4, Section 8.5, without `lock_fft_bin`), `phase_deg` (the phase at output frame 0, Section 8.6; absent: kept), `on` (true or false), `freq_hz` (the frequency asked for), `dbfs` (peak amplitude in dB relative to full scale, a full-scale sine being 0 dBFS), `channels` (mask of output channels, bit 0 = first; 0 = no output, the tone on and heard nowhere, as a modulating signal; the full mask, `0xFFFFFFFF`, every output; 3, outputs 1 and 2, by default for the tone and tones 2 to 4, framework_plan.md, Section 68), `lock_fft_bin` (true: the gateway plays the bin centre nearest to `freq_hz` in the live spectrum, $f = k f_s / N_\mathrm{fft}$ with $k = \mathrm{round}(f_\mathrm{asked} N_\mathrm{fft} / f_s)$ held to $1 \le k \le N_\mathrm{fft}/2 - 1$, so that a rectangular window shows the tone without leakage; when the spectrum's `nfft` changes the gateway snaps again from the frequency asked for and, if the tone plays, sets it again) |
| `fra_outputs` | `mask`: the outputs the frequency-response excitation plays on (bit $c$ = output $c+1$; 0 is ignored). Section 8.5 |
| `scope`, further fields | `trigger` (`edge`, `window`, `pulse` or `generator`), `slope` may also be `either`, `hysteresis` (FS), `low` and `high` (the window, FS), `window_when` (`exit` or `enter`), `pulse_negative` (true or false), `pulse_condition` (`shorter`, `longer`, `inside` or `outside`), `width_min` and `width_max` (s), `gen_tone` (0 to 3), `gen_phase_deg` (the trigger phase in degrees), `delta` (the offset $\Delta$ in frames, code 35; it sets the gateway's one offset, the `delta` record of the state, as set by hand). With the engine's results, `action` `single` in free-running mode takes the first trace and then stops the scope |
| `spectrogram` | `nfft` (a power of two from 16 to 2^24; the page offers 16 to 1048576), `window` (as for the spectrum), `overlap` (0, 0.5, 0.75 or 0.875 of a segment), `channel` (input channel, from 0) |
| `measure` | `f_lo` and `f_hi` (the measurement band in Hz), `harmonics` (1 or more; the measurement stops at the band's top and at Nyquist) |
| `source` | `slot` (source number 0 to 7), `kind` (`white`, `pink`, `wave`, `dc`, `sweep`, `periodic`, `multitone`, `mls`, or `pass` and `control` with the fields of Section 23.5), `sub` (the sub-kind of code 40), `freq`, `freq2` (Hz), `level_db` (dBFS: a peak amplitude for the wave, the sweep and the sequence, and for the multitone the peak of its tones' sum, which the pages divide among the tones (framework_plan.md, Section 123); an rms value referred to a full-scale sine, $\sigma = 10^{L/20}/\sqrt{2}$, for the noises), `value` (DC, FS), `duty` (0 to 1), `phase_deg`, `length` and `repeat` (s), `fade_ms` and `ramp_ms` (ms), `period` (frames), `order`, `seed`, `tones` (up to four pairs [frequency, level in dBFS], each tone at its own level), `signal` (a multitone's standard signal: `smpte`, `din`, `din70`, `ccif`, `ccif13`, `aes17md`, `aes17dfd`, `borberly`, `cordell` or `klingelnberg`, the key of the pages' Signal list; empty or absent for a custom one; `tones` sent without `signal` clear it; the state carries it only while it is set), `pulse_width` and `pulse_unit` (a square set by its width, framework_plan.md, Section 126.7: the width in output samples, `pulse_unit` `samples`, or in microseconds, `us`; 0 for none. While it is set the gateway gives the square, sub-kind 0, the duty $d = w f / f_s$ or $w \cdot 10^{-6} f$ at every message, a change of the frequency alone included, and refuses a width not shorter than the period with "pulse width refused: not shorter than the period", sending nothing; other shapes take `duty` as given. The state carries both only while a width is set), `channels` (output mask; 0 = no output; the full mask, `0xFFFFFFFF`, every output; by default 3, outputs 1 and 2, for sources 0 to 5, and outputs 1 and 2 alone for sources 6 and 7), and then `on` (true: start or change; false: stop) or `burst` (true: set `burst_period` and `burst_on`, in s). The bursts change only with `burst`; the gateway stores them only when the on time lies above 0 and at most the period and the engine accepts them, keeps them for a source that does not play (they start with it), and sends them again (code 42) after every source set (code 40), because a set makes a new source in the engine without bursts |
| `views` | `scope`, `spectrum`, `spectrogram`, `out_scope`, `out_spectrum`, `lockin`, `meters`, `impedance`, `zoom`, `readout` (true or false): the traces this page shows; the gateway sends a page only these. A new page starts with the first three and `readout`, and a `views` message without `readout` leaves it on, so that a connection that never says otherwise keeps the readout; the main page and the Meters page ask for it, every other page, the header's connection and the recorder's say `readout: false` (performance_review.md); `out_scope`, `out_spectrum`, `lockin`, `meters`, `impedance`, `histogram` (Section 29) and `zoom` (Section 40) are sent only to a page that asks for them, and a `views` message without such a field leaves it off. A view newly asked for gets its newest trace at once. While its tab is hidden (`document.hidden`) the main page asks for no `scope`, `spectrum` or `persist`, whose newest frame is all it would draw, and for them again when the tab shows; the spectrogram's rows and the readout keep coming (Section 24.5). While the X–Y window is open the main page asks for `scope` with its tab hidden too, and for `xy_persist`, the window's picture, while the window's persistence is on (Section 33.5). While the 3D waterfall window is open the main page asks for `spectrogram` with the spectrogram unticked too (Section 35.3) |
| `run` | `running` (false: the gateway stops sending the scope, spectrum and spectrogram; the generator page's preview and the lock-in go on) |
| `record` | the recorder (Section 15.5): `streams` (`input`, `output` or `input,output`), `seconds` (the length; null: until stopped), `pre` (s before the start, 0 to 3600), `dir` (the folder), `limit_gb` (a size limit in GB of $10^9$ bytes, turned into the length; null: none), `export` (`none`, `wav` or `h5`: what the gateway also writes when the recording ends), and then `action`: `start` with `name` (letters, digits, dots, hyphens and underscores; empty: `rec-` and the date and time; refused when a recording of that name, any of its stream files, sidecars, WAVs or its log, is in the folder or starting, so that none is overwritten; the page clears the name once the state shows that recording started, a recorder of that name in `running` whose `pid` was not listed when Record was pressed or a stream of that name in `finished` that was not, and not from the reply's text; a refused start leaves the name, and so does a name the user has changed since or is editing), `stop` or `forget` with `pid`, `export` with `file` (a finished sidecar's file name in `dir`) and `format` (`auto`, `wav` or `rf64`); without `action` the settings are only stored. The gateway answers in `state`, field `record`: `settings` (the four above), `running` (per recorder in the status folder: `pid`, `name`, `dir`, `alive`, false for a status file left by a process that no longer runs, and `streams` with the status fields of Section 15.5 and `seconds`), `starting` (names not registered yet), `finished` (the newest 12 finished sidecars in `dir`: `file`, `name`, `stream`, `device`, `started_utc`, `sample_rate`, `channels`, `frames`, `seconds`, `frames_missed`, `ended`, `error`, `exported`, the WAV's name or null, `exporting`), `message` and `level` (`ok` or `error`: the replies to `start`, `stop` and `forget`), `export_message` and `export_level` (the exports' replies, on a line of their own: an export that starts while none runs clears the line and says "Exporting NAME_STREAM to WAV." (or HDF5, RF64); an error ("Export of NAME_STREAM to WAV failed: …", "NAME_STREAM is not a finished recording in DIR.") stays until an export starts while none runs or the user's next `start`, `stop` or `forget`, and another export's start or success does not replace it; a success reads "Wrote NAME_STREAM.wav (WAV, N frames)."), `default_dir`, `estimate` (`bytes_per_s`, the data rate $R$ of the streams chosen or null while one is not open; `streams`, per stream `rate`, `channels`, `bytes_per_s`, `file_seconds` (the seconds of that stream until its sample file reaches the folder's file-size limit, null when the file system has none) and `wav_seconds` (until it passes the WAV export's limit, after which the export writes RF64); `free_bytes` of the folder's disk; `file_limit_bytes` (the largest file the folder's file system holds, $2^{32} - 1$ on FAT, or null) and `file_system` (its name where known: `FAT32` and the other FAT names on Windows, `FAT` or `exFAT` on Linux, or null); `free_seconds`; `seconds` and `bytes` of the recording when a length or a limit bounds it; `limit_seconds`), `hdf5` (true where the gateway has h5py), `exports` (per recorder process started here, the format it is exported in when it ends) |
| `files` | the Files page (Section 8.2), `action`: `snapshot` (take one now), `save` or `discard` with `id` (a snapshot of the history), `save_all`, `options` with `autosave` (true: each snapshot is saved to the data folder when taken) and `formats` (a list of `csv` and `hdf5`), `delete_recording` or `delete_snapshot` with `name`. The gateway answers in `state`, field `files`: `items` (the history, newest first: `id`, `name`, `time_utc`, `saved`, the folder or null, `traces` with `key`, `title`, `points`), `autosave`, `formats`, `hdf5` (true where the gateway has h5py), `available` (the traces that `/api/trace` can give now), `message` and `level` (`ok` or `error`: the Snapshots panel's replies, to `snapshot`, `save`, `save_all` and `discard`; `POST /api/snapshot` answers with the same two), `folder_message` and `folder_level` (`ok` or `error`: the data folder's replies, to `delete_recording` and `delete_snapshot`, on a line of their own beside the folder's tables, Section 8.2; absent until the first deletion) |
| `preview` | the generator page's preview of the output (Section 8.1): `span` (s, 0.0001 to 10), `trigger` (`auto`: a rising edge through `level` on output `channel`, free-running after a third of a second without one; `generator`: the phase of a tone, a source or a row's own modulator, Section 8.10, with `gen_ref`, `gen_number`, `gen_part` and `gen_phase_deg`; `free`: the newest span), `channel` (output channel from 0), `level` (FS, −1 to 1), `nfft` (a power of two from 256 to 65536; 32768 at first, the user's choice, 8192 before), `window` (as for the spectrum; `blackmanharris7` at first), `average` (0: the latest FFT frame; N from 1 to 1000: an exponential average with a time constant of N frames), `pixels` (width of the time plot in device pixels). FFT frames overlap by half |
| `genmod` | a generator row's modulation (Section 42.3): `slot` (`tone0` to `tone3`, `source0` to `source7`) with `am` and `angle`, each with `type`, `source`, `shape`, `depth`, `freq`, `phase_deg`, `row`, `input`, `ring` and `band_hz`; or `action` `off`. Code 88. Section 42 |
| `lockin` | `action`: `set`, `off`, `autophase` or `reset` for demodulator `index` (0 to 7; codes 50 to 53), `pll_set` or `pll_off` for PLL `index` (0 or 1; codes 54 and 55); `rate` (the bank's output rate asked for, Sa/s, used at the next `set`); `means` (the bank's $K$, 1 or 2, used at the next `set`, kept in `state.lockin.means`; Section 16.7); `history_s` (the length of the lock-in history kept for download, s: 10 to 3 600 000, that is up to 1000 h, with the history on disk as the gateway program keeps it, 10 to 3600 in memory alone as the check programs keep it; Section 8.2; may come without `action`); `history_record` (true or false: the page's Start saving or Stop saving, the history written to disk or not; off when the gateway starts; framework_plan.md, Section 56); `history_clear` (true: delete the history behind Save CSV, on disk and in memory, the Lock-in page's Clear CSV after its question; the strip chart is the page's own and is not touched; may come without `action`); `settings`, for `set`: `input` (`single` or `difference`), `a`, `b` (input channels from 0), `ref` (`oscillator`, `generator` or `pll`), `ref_index` (tone or PLL number from 0), `freq_hz` (oscillator), `harmonic`, `phase_deg`, `poles` (1 to 4, 0 synchronous mean), `tau` (s), `periods` (of the synchronous mean), `ratio_to` (demodulator from 0, −1 none); the statistics window is not a demodulator setting: the gateway sends its
one `stats_window` with every `set`; `stats` with `window` (s, every demodulator's statistics window, kept as the state's
`lockin.stats_window`, the page's strip-chart span) and `reset` (true: the statistics start again), code 65; for `pll_set`: `channel`, `f_start` (Hz, 0: find it), `bandwidth` (loop bandwidth $B_L$, Hz), `lock_limit` (rad rms), `min_amplitude` (FS). Fields left out keep the gateway's stored value; the gateway encodes the command as Section 16.4 gives. `off`, `pll_off`, `fast_off` and `ctl_off` may carry `settings` too: for an item that is off after the command, the gateway keeps them, merged as a `set` merges them, for its next `set`, and sends the engine nothing more (a preset's load, Section 36.5). Feedback (Section 16.6): `fast_set` or `fast_off` for fast demodulator `index` (0 or 1) with `settings` `input`, `ref` (`generator` or `oscillator`), `tone`, `freq_hz`, `harmonic`, `phase_deg`, `poles` (1 or 2), `tau`; `ctl_set` or `ctl_off` for the controller with `settings` `demod`, `quantity` (`x`, `y`, `r` or `phase`), `actuator` (`amplitude`, `phase` or `frequency`), `tone`, `setpoint` (FS rms, or degrees for the phase), `kp`, `ki`, `out_min`, `out_max`, `slew`; the state's `lockin` record keeps them under `fast` and `ctl`. `retune` for demodulator `index` and `fast_retune` for fast demodulator `index`, with `freq_hz`: the fixed oscillator retuned live, code 76 (Section 16.8). `phase` for demodulator `index` and `fast_phase` for fast demodulator `index`, with `phase_deg`: the phase offset set live, code 78 (Section 16.9) |
| `delta` | `action`: `measure` (the gateway plays a white-noise burst from a free source number on `outputs`, a channel mask with 0 for all, at `level_db` dBFS rms for `seconds`, and finds $\Delta$ by correlating the output ring's frames with the input ring's on channel `input`, from 0, in a window of 0.25 s round the coarse value from the two rings' time stamps, widened to 1 s when the peak lies at its edge or is not clear; the fraction of a frame comes from the slope of the cross-spectrum's phase once the integer lag is removed; the result is accepted when the peak is at least 2 times the largest correlation more than 2 ms away from it (lowered from 3 by the user's decision for a noisy room; correct measurements through the room had ratios from 2.07 to 3.62, the one wrong one 1.01) (through the room the same sound arrives again 0.5 to 1 ms after the main peak, which counts as part of it), and then goes to the engine by code 35), or `set` (`frames`, by hand). `level_db` ($-60$ to $-6$), `seconds` (0.1 to 2), `outputs` and `input` are kept for the next measurement. One offset serves the lock-in and the scope's generator trigger (framework_plan.md, Section 24.5) |
| `input` | `action`: `raw`, `default`, `exclusive` or `asio` (code 60, the last with the mode 3), `sysfx_off` with `consent` true (code 61; without it the gateway sends nothing), `sysfx_restore` (code 62), or `open_settings` (the gateway opens Windows' sound settings on its own computer); with `raw`, `default`, `exclusive` or `asio`, `device`: an endpoint identifier from `devices`, or a driver's `asio:NAME` (empty: the same one), `rate` (Hz; absent or 0: as before) and `buffer` (ms, frames with `asio`; absent or 0: as before; -1: the default; `framework_plan.md`, Section 110.20). Section 17.3 |
| `output` | `mode` (`shared`, `exclusive` or `asio`), `device` (an endpoint identifier or a driver's `asio:NAME`; empty: the same one), `rate` and `buffer` as for `input`: code 64; the tone and the sources stop. Section 17.6 |
| `devices` | `action`: `refresh` (code 63) |
| `meters` | `interval_s` (the update interval in s, 0.001 or more; 0 switches the meters off): code 80; or `action` `reset`: code 81; or `log_traces` (the page's trend traces, each `key`, `reading`, `ch`, `unit`, `weighting`, `time`, `title`), `log_s` (the length of the gateway's log, s, 10 to 3 600 000) or `log_clear` (true: delete the log) or `log_record` (true or false: Start saving or Stop saving, off when the gateway starts), Section 19.5. The gateway keeps the interval only when the engine accepts it and sends it again to an engine it finds later; the state's `meters_interval` is the interval in force and `meters_message` the reply to a refused interval or to a reset. Section 19 |
| `counters` | `action` `reset` with `streams` (`input`, `output` or `both`): the streams' health counters back to zero, code 66 (Section 8.4); the gateway's reply goes into the state's `counters_message` |
| `impedance` | the impedance page (Section 13.1), `action`: `settings` with any of `mode` (`series` or `shunt`), `u1`, `u2` (the inputs read as $U_1$ and $U_2$, from 0), `input_type` (`mic`, `line`, `instrument` or `custom`), `input_ohm` (the resistance in ohms that `custom` stands in with, a number above 0; written into the state once entered; impedance_plan.md, Section 9.2), `outputs` (mask), `dbfs`, `low_hz`, `high_hz`, `points` (2 or more), `settle_ms`, `dwell_ms`, `r` and `std` (the reference resistor and the load standard: `ohm`, `extra` (`none`, `c` or `l`), `c_pf`, `l_nh`), `skip` (`thru`, `open`, `short`, `load`: true to skip), `interp` (`linear` or `pchip`), `spot_hz`, `spot_tau`; `measure` with `role` (`thru`, `open`, `short`, `load` or `device`): a stepped sine, code 70; `cancel` (code 71); `clear` with `role` (`device` from the Sweep panel's Clear, after a question; impedance_plan.md, Section 9.4); `spot_start` (with the settings) and `spot_stop`; `spot_clear` (the Spot reading's ×: code 65 starts the statistics of the spot's two demodulators again while the spot runs; impedance_plan.md, Section 9.5); `set_save` with `name` and `comment`; `set_load` with `name` and `keep_thru`; `set_delete` with `name`; `set_import` with `data` (a set as exported) and `name` |
| `impedance_ts` | loudspeaker Thiele–Small extraction on the impedance page (Section 13.1; `framework_plan.md`, Section 49), `action`: `capture_free`, `capture_loaded`, `clear_free`, `clear_loaded`, `clear_all`, `hello`, or `settings` (`method`: `free`, `mass` or `box`; `fit_mode`: `model` or `three_point`; optional positive numbers or null `re_ohm`, `diameter_mm`, `sd_cm2`, `added_mass_g`, `box_volume_l`) |
| `fra` | the FRA page (Section 13), from a page that shows the `fra` view: `action` `start` with `method` (`stepped` or `impulse`), `low_hz`, `high_hz`, `dbfs` (the level, dBFS), `outputs` (a mask; absent: the setting of Section 8.5), `output`, `response` and `reference` (input channels from 0; the reference −1 uses the generator), `filtered` (true: measured on the filtered input, Section 20.4); for `stepped` also `points`, `settle_ms`, `dwell_ms` and `normalize`; for `impulse` also `sweep_s`, `tail_s`, `trigger_level`, `excitation` (the codes of Section 13), `order`, `repeats` (the periods averaged, 1 to 65535) and `level` (`peak`, the default, or `rms`: the level as the stimulus's rms re a full-scale sine's; any other value is refused); a start is refused while a sweep of the Sweeps page runs. `cancel`. `gate` with `run`, `start_ms`, `end_ms`, `taper_ms`, `at_peak` (true: the phase from the peak) and `revision` (returned with the answer). From any page, also `fit` and `fit_cancel`, the curve fit of a measurement the page sends (Section 13.8) |

**Gateway to page**: text messages (JSON) and binary messages for traces.

| `type` | When | Fields |
|---|---|---|
| `state` | once a second and after a change (the folder scan of the recordings, every 0.5 s, counts as a change only when the running or finished recordings changed; the free space alone waits for the next second; a change of the traces offered, `files.available`, looked at five times a second, also counts) | `status` (text), `level` (`ok`, `warning` or `error`), `status_detail` (text, usually empty: what the status sums up, at present the counts of the breaks in the input or the input's runs of exact zeros, Section 34.3; the pages put it in the status line's tooltip), `platform` (`windows` or `linux`: the platform the gateway was built for; the main page words its Input and Output panels from it, Section 27.5), `running`, `engine` (`pid`, `heartbeat_ms`, or null), `input` and `output` (the engine's first input and output stream: `slot`, `device`, `state`, `share_mode`, `wait_mode`, `rate`, `channels`, `format`, `buffer_frames`, `buffer_asked_ms` (the buffer asked, 0 for the mode's default and on an ASIO driver), `asio` (true for a stream on an ASIO driver; Section 17.6), `measured_rate_hz`, `session`, `counters` with the counters of the stream status record and, for the input, `zero_runs`, the gateway's count of the input's runs of exact zeros, with `zero_run_last` beside `counters` (Section 34.2); or null), `tone` (`on`, `freq_hz`, the frequency played, `requested_freq_hz`, the frequency asked for, `lock_fft_bin`, `fft_bin`, the bin played while locked or null, `dbfs`, `channels`, `applied_dbfs`, the level after the engine's limit, `message`, the engine's reply), `scope` (the settings, with `run_state`: `running`, `armed` or `stopped`), `spectrum` (the settings, with `overlap`, `bin_hz`, `hop`, `target`, the count $N$ in force, 0 for an unbounded linear average, `hold` and `complete`), `engine_live` (true while the engine computes the scope and the spectrum; false when the gateway computes them with its reference code, for an engine without a results mapping), `measure` (the band and harmonics), `sources` (eight records with the settings of each source number and `on`, `playing` from code 43, `applied_db`, `info` and `message`), `spectrogram` (the settings, with `bin_hz`, `bins`, `row_interval_s` and `rows_averaged`), `events` (the newest engine events: `number`, `code`, `name`, `stream`, `index`, `session`, `arg0`, `arg1`), `accent_source` (`UISettings` or `fallback`), `last_error` (if the engine reports one), `delta` (the offset record: `frames`, `source` (`none`, `measured` or `hand`), `in_key` and `out_key` (the input's and the output's stream mapping name, generation and session when it was set), `stale` (true when either stream's key has changed since, so the offset belongs to other streams), `set_at` (seconds since 1970), `quality`, `ratio` (the peak over the next) and `coarse` (frames) of the last measurement, with `queue_ms` (the median output queue from the output ring's block records), `outside_ms` (fine minus coarse offset), `loop_ms` (their sum plus 4 ms for the two polls, framework_plan.md Eq. 41) and `crossover_hz` (Eq. 42 at a 45° margin), `measuring`, `message`, `rate` (Hz), and the measurement's settings `level_db`, `seconds`, `outputs` and `input`), `input_message` (the engine's reply to the page's last `input` request; "reopening the input" while a reopening waits for the engine), `output_message` (to the last `output` request), `counters_message` (the last reset of the streams' counters, with its time, or the engine's refusal), `request_message` (the last page request the gateway could not understand, with its time; only the page that sent it shows it, under the panel that sent it), `meters_message` and `meters_interval` (the `meters` row), `replies` (the origin of the stored replies, Section 8.3: an object whose keys are the replies' paths in this message and whose values are the number of the page connection whose request the reply answers; a reply the gateway made on its own has no key), `impedance` (Section 13.1: `cfg`, the settings of the `impedance` message with `set_name` and `set_comment`; `steps`, per step `measured`, `skipped`, `measured_at`, `points`, `f_lo`, `f_hi`, `found` (its parameter at 1 kHz), `check` (why it lies outside its expected size, or empty), `differs` (the settings it was measured with that differ from the present ones); `used` (the steps in the correction); `pending` (the role of the sweep running, or null); `device` (`measured_at`, `run`, `differs`); `spot` (`on`, `message` and `level`: the spot mode's reply to Start and Stop and its level, `demods`); `sets` (`name`, `comment`, `saved_at`, `mode`, `steps`); `messages` and `levels` (per panel of the page, `device`, `thru`, `open`, `short`, `load`, `calibration` and `sets`, its last reply and that reply's level, `ok`, `warning` or `error`, `ok` while empty; Section 13.1); `message`, `level` (the last reply of any panel, kept for older clients); `input_types` and `limits`), `calibration` (Section 22.4: the calibration in force, its volume settings against the streams', the last reading, and each panel's reply in `messages`), `devices` (`refreshes`, `inputs` and `outputs`: per endpoint `id`, `name`, `default`, `rate`, `channels`, `format`, `exclusive`, true if it accepts a format in exclusive mode, `in_use`, `rates`, the exclusive-mode rates in Hz, and since version 2 of the list `backend` (`system` or `asio`), `sizes`, an ASIO driver's buffer sizes in frames as the pages offer them, and `preferred_size`; Section 17.6), `remote` (a program's last change over the REST routes, `address`, `type`, `time` and `count`, or null; Section 39.2), `zoom` (the zoom spectrum's settings and the reply to its last setting or action, Section 40.3). Each stream also carries `device_id`, its endpoint identifier, and `processing` (Section 17.4): `raw_supported`, `raw_active`, `effects_known`, `effects_on`, `effects_fixed` and `switched_off` (lists of effect names), `sysfx` (`not set`, `on` or `off`), `sysfx_changed`, `mode` (`raw`, `default` or `exclusive`) |
| `page` | once, to each page connection as it opens, before anything else the gateway sends it, its first `state` and the latest traces included | `id`: the connection's number, which `replies` in the state names (Section 8.3); a page that connects again gets a new number |
| `lockin` | at most ten times a second, when the engine has published a newer snapshot, to pages that show the `lockin` view | `demods` (eight records from the snapshot's rows, Section 16.3: `enabled`, `settled`, `overload`, `ref_missing`, `x`, `y`, `r`, `phase` (rad), `mean_x`, `mean_y`, `std_x`, `std_y`, `ref_hz`, `tau`, `poles`, `enbw`, `rate`, `index`, `generation`), `plls` (two records: `enabled`, `locked`, `freq_hz`, `phase_err` (rad rms), `amplitude` (FS), `bandwidth`, `channel`, `locked_s`), `stream` (the lock-in stream's mapping name), `rate` (Sa/s). The settings themselves travel in `state`, field `lockin`: `demods` (eight records with the fields of `settings` above and `on`), `plls` (two records with the fields of `pll_set` and `on`), `rate`, `history_s`, `history_frames` (the frames the history holds at the stream's rate, 0 before it is known; on disk round(`history_s` × rate) + 1, both ends of the length counted), `history_kept` (the frames kept so far), `history_capped` (true when the frame cap shortens the history; on disk, true when the history could not be written), `history_bytes` (with the history on disk: the bytes of its files) and `history_recording` (with the history on disk: whether the gateway is saving it), `history_recent` (with the history on disk: the frames of the memory ring, which Save CSV gives while nothing is recorded), `history_error` (with the history on disk: why it is not being written, such as a full disk, followed by "; Save CSV gives the last 10 minutes, kept in memory", or empty), `message` (the gateway's text for the last reply: ENBW, settling time and output rate after a `set`, otherwise the engine's reply), `messages` (the last reply per panel: `demod`, `pll`, `fast`, `ctl` and `stats`, which the page shows each in its own panel) and, in each demodulator record, `enbw` and `settle_s` of its last accepted `set`. The gateway stores a setting only when the engine accepts it; a refused one leaves the settings in force and its reply says so |
| `impedance_result` | after a sweep of the device, a change of a setting or of a step, and to a page that newly shows the `impedance` view; while the device's sweep measures, after each partial stepped result, with `partial`: true and the points so far, stored nowhere (impedance_plan.md, Section 9.6) | `run`, `measured_at`, `dwell_ms` and `dwell_max_ms` (the run's shortest and longest point's dwell as `fra_result` gives them, for the result bar; left out when not known; impedance_plan.md, Section 9.8), `mode`, `r`, `std`, `used`, `skipped`, `set_name`, `f`, `z_re`, `z_im` (the corrected impedance), `raw_re`, `raw_im` (Eq. 1 or 2 of impedance_plan.md with $R$ as entered), `h_re`, `h_im` (the measured ratio), `coherence`, `drive_dbfs` (each point's stimulus level, for a sweep made with the automatic level, Section 13.11; left out otherwise), `flags` (bits, `flag_names` names them), `rep` (the quantities of the plan's Eq. 27: `abs`, `phase_deg`, `rs`, `xs`, `cs`, `ls`, `gp`, `bp`, `cp`, `lp`, `rp`, `q`, `d`), `params` (real and imaginary parts of `r_eff`, `y`, `z_l`, `h_thru` per frequency); `f` is empty without a sweep |
| `impedance_status` | when the FRA's status changes, to pages that show the `impedance` view | the fields of `fra_status` and `role`, the step or the device the run measures for this page (null for a run of the FRA page) |
| `impedance_spot` | with each lock-in snapshot while the spot mode runs | `freq_hz`, `settled`, `overload`, `ref_missing`, `now` and `mean` (the quantities of Eq. 27 from the latest ratio and from its mean over the statistics window), `z_re`, `z_im`, `spread_ohm` (the ratio's standard deviation carried to $Z$ to first order), `window_s`, `flags`, `used`, `time` |
| `impedance_ts` | after any `impedance_ts` action and to a page that newly shows the `impedance` view | `cfg` (`method`, `fit_mode`, `re_ohm`, `diameter_mm`, `sd_cm2`, `added_mass_g`, `box_volume_l`), `free` and `loaded` (null or `{run, measured_at, points, f_lo, f_hi}`), `result` (null or extracted T/S parameters: `ok`, `tier`, `method_used`, `fit_used`, `re_source`, `used_lr2`, `rms_error_pct`, `re_ohm`, `fs_hz`, `zmax_ohm`, `r0`, `f1_hz`, `f2_hz`, `qms`, `qes`, `qts`, `le_mh`, `le_1k_mh`, `le_10k_mh`, `r2_ohm`, `l2_mh`, `ebp_hz`, loaded resonance fields, `compliance_shift_pct`, `sd_cm2`, `mms_g`, `cms_mm_per_n`, `rms_kg_per_s`, `vas_l`, `bl_tm`, `eta0_pct`, `spl_1w_db`, `spl_283v_db`, `warnings`, and overlay arrays `fit_f`, `fit_abs`, `fit_phase_deg` plus `fit_loaded_*`), `message`, `level` |
| `meters` | when the engine has published a newer result, at most at the gateway's update rate, to pages that show the `meters` view; with an interval shorter than the gateway's update period, only the newest interval is sent | `first_index`, `end_index` (the interval's capture indices), `sample_rate`, `interval_s`, `channels` (per input channel, from the row of Section 19.2: `rms`, `mean`, `ac_rms`, `peak`, `max`, `min`, `pkpk` (FS), `crest`, `peak_hold`, `max_hold`, `min_hold` (FS), `leq_seconds`, `interval_s`, `levels` with `zf`, `zs`, `af`, `as`, `cf`, `cs`, `zeq`, `aeq`, `ceq`, `zfmax`, `afmax`, `cfmax` (dB re a full-scale sine; `null` for a mean square of zero), `valid`, `break`, `clipped`) |
| `out_readout` | five times a second, to pages that show `out_scope` or `out_spectrum` | `channels` (per output channel: the waveform measurements of Section 18 over the newest `seconds` of output, `mean`, `rms`, `ac_rms`, `max`, `min`, `pp`, `crest`, `rms_dbfs`, `freq_hz` (from the crossings, with the preview spectrum's strongest line as the hint, as the main page's readout has it), with `peak`, the largest magnitude; and from the preview's spectrum `tone_hz` and `tone_dbfs`, the strongest line above 10 Hz as for `peaks` below), `seconds` (0.5 once that much output has been read), `triggered`, `segments` (FFT frames in the average), `missed_frames` (output frames the gateway's reader lost), `bin_hz`, `enbw_bins`. The preview's settings travel in `state`, field `preview`: the fields of the `preview` message, with `open` (true while the gateway reads the output ring for a page), `rate` and `bin_hz` while it is open |
| `readout` | five times a second, to the connections that show the view `readout`, and built only while one does | `peaks` (per input channel, the largest tone above 10 Hz: `channel`, `freq_hz`, the power-weighted centre of its main lobe, and `level_dbfs`, the power in the main lobe divided by the window's equivalent noise bandwidth in bins), `triggered`, `run_state` (as in `state`), `missed_frames` (frames the gateway's reader lost since it started), `engine_missed_frames` (the input frames the engine's live analysis lost, from the results mapping's header, Section 10; 0 without a results mapping; framework_plan.md, Section 134.4), `segments` (segments in the average), `target`, `complete`, `hold`, `data_seconds` (the continuous data the averaged segments span), `equivalent_segments`, `rate` (the input's sample rate the measurements were taken at, in Hz, or null without them; the Meters page's periodicity, Section 19.6), `source` (`engine` or `gateway`), `measurements` (`waveform`: per input channel `mean`, `rms`, `ac_rms`, `max`, `min`, `pp`, `crest`, `rms_dbfs`, `freq_hz`; `spectrum`: per input channel `f1_hz`, `level_dbfs`, `harmonics` [`n`, `freq_hz`, `dbc`], `thd_pct`, `thd_db`, `thdn_pct`, `thdn_db`, `sinad_db`, `snr_db`, `enob`, `noise_dbfs`, `noise_density_db`, `noise_a_dbfs`, `snr_a_db`, `dynamic_range_db`, `dynamic_range_a_db`, `intermod` (None, or `method`, `f_low_hz`, `f_high_hz`, `level_low_dbfs`, `level_high_dbfs`, `imd_pct`, `imd_db`, `d2_pct`, `d3_pct`, `products` [`freq_hz`, `order`, `dbc`]), `band_hz`; Section 18) |
| `fra_reply` | to the page that sent a `fra` `start` or `cancel` | `action`, `ok`, `message` (the engine's reply), `warning` (other signals on the driven outputs, Section 8.5), and after an accepted start `run` and `total` (the steps or stages), else null |
| `fra_status` | when the measurement's status changes, to pages that show the `fra` view | `run`, `phase` (`idle`, `aligning`, `measuring`, `analyzing`, `complete`, `cancelled` or `failed`; a run ends in one of the last three, which the engine keeps until the next start), `done`, `total`, `message`, and `origin` = `"impedance"` for a run the Impedance page started (the FRA page then only
says that page is measuring, and keeps its own result; ui_audit.md, ACT-1) |
| `fra_result` | after a stepped sine, to pages that show the `fra` view, and to a page that newly shows it | `run`, `level_dbfs`, `settle_ms`, `dwell_ms` (the shortest point's dwell), `dwell_max_ms` (the longest, equal to `dwell_ms` where every point dwelt the same; framework_plan.md, Section 90), `offset_frames`, `sample_rate`, `output`, `response`, `reference`, `normalized` (true: H1's gain divided by its magnitude at 1 kHz, the phase as measured; with `norm_db` and `norm_deg` when true: the value at 1 kHz that H1 was divided by, after the filter's and the calibration's corrections, so that H1's gain plus `norm_db` and its phase plus `norm_deg` are the corrected H1 as measured, `norm_deg` 0 since the phase is not divided, a result kept from before carrying the phase it was divided by; framework_plan.md, Sections 88 and 115), `filtered`, `rows` (the rows of Section 13, null where the engine has no value), and `origin` =
`"impedance"` for a run the Impedance page started, which the FRA page does not show as its own (ACT-1) |
| `fra_impulse` | after a swept measurement, to pages that show the `fra` view, and to a page that newly shows it | `run`, `level_dbfs` (the peak as played), `low_hz`, `high_hz`, `sweep_s` (the length played, Section 13), `tail_s`, `first_frame`, `end_frame`, `peak_frame`, `sample_rate`, `output`, `response`, `reference`, `excitation`, `rms_dbfs` (the rms as played re a full-scale sine's, or null), `periods` (the periods averaged, 0 for a sweep), `level` (`peak` or `rms`, as asked); the samples come from `GET /fra/impulse/{run}` |
| `fra_gate` | to the page that sent a `fra` `gate` | the fields of `fra_impulse`, with `method`, `start_ms`, `end_ms` and `taper_ms` as applied (on whole samples), `at_peak`, `gate_resolution_hz`, `rows` (frequency in Hz, magnitude in dB, phase in degrees), `unwrapped_phase_deg`, `snr_db` (the SNR in dB on the same frequencies, only when the impulse came with a noise impulse, Section 13) and `revision`; or `error` and `revision` |

With the engine's results, the scope and spectrum messages carry the engine's values unchanged (Section 10: the
pairs flag, `x0`, `dx`, the cross row with flag bit 1 of the page's header for flag bit 5 of the result, and flag bit 2 when that row is the
signed real part, cross form 5, in linear values rather than dB; plan Section 96), and a
result published before a command that changed the settings is not sent. Scope traces are sent at the gateway's
update rate (30 per second by default) when a new trace exists; a spectrum is
sent when a new segment has entered the average, with every bin from 0 Hz to half the sample rate. Spectrogram rows
are sent at the update rate, all rows made since the last message in one message. A row is the one-sided power
spectrum of one windowed segment of `nfft` samples, with the conventions of the spectrum, in dBFS; a new segment
starts every `nfft (1 - overlap)` samples. When segments would come faster than 100 per second, consecutive segments
are averaged (power) into one row, and `rows_averaged` says how many. At a break in the data (Section 2) the partial
segment and the partial average are dropped and the next row is flagged. A binary message starts with a 32-byte
header, little-endian:

| Offset | Field | Type | Content |
|---|---|---|---|
| 0 | `kind` | 32-bit unsigned | 1 scope, 2 spectrum, 3 spectrogram rows, 4 lock-in stream frames, 5 the output's trace and 6 the output's spectrum (the generator page's preview, Section 8.1), 7 the scope's persistence picture (Section 24.5), 8 the histogram of the samples (Section 29), 9 the X–Y window's picture (Section 33.5), 10 the zoom spectrum's average and record in progress and 11 its rows (Section 40.4) |
| 4 | `channels` | 32-bit unsigned | Channels in the message |
| 8 | `points` | 32-bit unsigned | Values per channel |
| 12 | `flags` | 32-bit unsigned | Bit 0: the values are minimum-maximum pairs (`points` is then twice the pixel count); bit 1, spectrum: the last row is the cross-spectrum of the pair (`channels` counts it). Bits 0 to 15 are for what the engine's results carry (a persistence picture passes the engine's result flags as they are); the gateway's own flags start at bit 16: bit 16, persistence picture, its bytes are zero-run coded (Section 24.5); bit 17, persistence picture: its fade, rate and rows touched follow, and its bytes start at 88 (Section 24.5); bit 18, persistence picture: its bytes (zero-run coded when bit 16 is set) are deflated in the zlib format, to be inflated first (Section 24.5); bit 19, X-Y picture: the frames it holds follow the rows touched as a 64-bit float, and its bytes start at 96 (Sections 24.5 and 33.5) |
| 16 | `x0` | 64-bit float | Scope: time of the first value in s, relative to the trigger; spectrum: frequency of the first bin in Hz |
| 24 | `dx` | 64-bit float | Spacing of the values in s or Hz |

A scope trace's `x0` (kinds 1 and 5) holds the fraction of a frame at which the trigger's interpolated crossing
fell, so it changes from trace to trace within one frame interval. The pages draw the time axis from the trigger
position set (the main page's `tpos` × span; the preview's tenth of its span), not from a trace's `x0`, and each
trace at its own `x0` on that axis: the trace moves by the fraction and keeps its crossing on t = 0, while the axis,
its grid and the t = 0 line stand still. An axis taken from each trace's `x0` would cancel the fraction and move
the t = 0 line by up to one frame instead (`page_logic_check.js` checks both).

A lock-in message (kind 4) carries the lock-in stream's new frames as the gateway's reader got them: `channels` is
24 (the frame of Section 16.2: $X$ and $Y$ of demodulators 1 to 8, in that order, then four values of each of the two
PLLs), `points` the frames, `x0` the first frame's time (s), its capture index over the capture rate (Section 16.2,
the time of a frame), `dx` the frame interval, 1 over the output rate; it is followed by 24 × `points` 32-bit floats,
channel after channel: the demodulators' in FS rms, NaN where a demodulator has no value, and the PLLs' as Section
16.2 gives them (the frequency in two parts in Hz, the lock 1 or 0, the phase error in rad rms; NaN for a PLL that is
off). The frames of one message lie `dx` apart in the capture; consecutive messages join without a gap unless
the reader lost frames or the capture has a gap, and a new output rate goes on from the same time base. A smaller `x0`
than the last one received means that the capture started again.

Kinds 5 and 6 have the layout of kinds 1 and 2, with one row per output channel and no cross-spectrum row: the trace
of the preview (time relative to its trigger, or to the start of the span when free-running) and its spectrum, from
0 Hz to half the output's sample rate. They are computed by the gateway (`frontend/scm_client/monitor.py`) from the
engine's output ring, which holds every block after the sources are summed and held within the level limit, as the
block goes to the device (`engine/src/output.cpp`, `output_render`); the ring is read without the engine waiting, as
in Section 2. As in the spectrum of the input, the mean of each FFT frame is removed before the transform, so a DC
source shows in the trace and in `mean` of `out_readout`, not in the spectrum. The gateway opens the output ring only
while a page shows `out_scope` or `out_spectrum`, and sends a trace only when new frames have arrived.

For a scope or a spectrum the header is followed by `channels` × `points` 32-bit floats, channel after channel:
sample values (full scale = 1) for the scope, dB relative to full scale for the spectrum. The cross-spectrum row holds
$10 \log_{10}(|G_{ab}|/0.5)$ or $10 \log_{10}(\max(\mathrm{Re}\,G_{ab}, 0^+)/0.5)$ with $G_{ab}$ in the one-sided power
scaling (Section 14.1); a value of $-300$ stands for a value that is not positive, as in Section 10.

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

**Sending to pages.** The gateway never waits for a page. Each page has a queue and a thread of its own that writes
it to the page's WebSocket; a broadcast only puts the message in the queues, and a slow or frozen page holds up neither
the gateway's loop nor the other pages. Section 8.11 gives the queue's rules: the messages of which a page needs only
the newest (the traces and pictures, the state, the readout, the lock-in snapshot) take the place of a waiting one; the
time series (the spectrogram's rows, the lock-in's kind-4 frames, the meters) wait in a lane of their own and are
dropped oldest first beyond a budget of bytes per page, with the gap marked; replies and results are never dropped; a
page is told what was dropped for it, can ask for its frames at most so often, and is closed when it falls behind for
5 s. A missed batch of kind-4 frames leaves a short gap in the lock-in page's strip chart: the page starts its
history again only when `x0` goes back (the capture started again), so a forward jump draws on. This replaces the queue of 64 messages of
earlier versions, which dropped the newest message of any kind when full.

### 8.1 The generator page

The generator page, `frontend/web/generator.html` with `generator.js`, shows a block diagram of the generator in a
panel across the page above a preview of what the engine gives the output device, in time and in frequency
(framework_plan.md, Section 100.11). The panel takes the diagram's height up to 55 % of the page's and scrolls the
diagram beyond it; a separator across the page between the panel and the preview sets the panel's height (Section
9.5). It uses only the messages above: the
diagram is drawn from `state` (`tone`, `sources`, `output`), and every change goes out as a `tone` or `source` message,
so pages open side by side agree. Which rows the diagram shows, each row's filter box, and adding, removing and
moving rows between a tone slot and a source slot are described in Section 25.5; each row's modulation box, after
its filter box, in Section 42.4.

- **Blocks.** The gateway's tone and sources 1 to 8 stand in a column, each with an On box (a `tone` or `source` message
  with `on`), a Settings button and two lines under them: what the block plays (its kind, shape, frequency or range) and
  how much (its level in the units chosen, Section 22.6, with the volts, its phase and its bursts); an input's row reads
  "Filtered" or "Raw" over its gain, the FRA stimulus's row "Measuring" while the measurement aligns or measures and
  "Idle" otherwise. The geometry is fixed for each build from what does not change with the state: a block is 70 px high
  and the rows stand 78 px apart; the blocks' width is that of the widest row head (On box, name, buttons) as the page's
  fonts draw it, measured at each build and held between 230 and 300 px, the diagram being built once more when it
  changed, and again when a font that arrives later changes it; a longer name is cut with an ellipsis before the
  buttons, which are never cut. Every line of a block, a filter box and the output device is one line tall, cut with an
  ellipsis where it does not fit, its full text as its title. The settings open in a dialog that is not modal, beside
  the diagram and level with its block, so the diagram and the preview stay in use; Close or Escape shuts it, and one
  dialog is open at a time. A changed setting is sent at once: a block that plays changes (the engine cross-fades,
  Section 6), and one that does not keeps it for its next start, which the diagram shows. The dialog's fields are those
  of the main page's source panel, shown only where they apply (Section 9.1).
- **The sweep's row.** A sweep of the Sweeps page plays on the tone generator (one tone) or on the first of Source 1
  to 6 that is neither switched on nor playing (two tones), and gives the slot's own settings back when it ends
  (Section 26.3); the inputs' rows are never taken. While it runs, that row (`state.sweep.slot`) is shown as "Sweep
  stimulus", also when it was not added to the page (then before the FRA stimulus): its On box ticked and disabled,
  a Sweeps page button in place of Settings, no remove button, a dashed border, its two lines the stimulus at the
  step being measured ("Tone, 1 kHz, −20.0 dBFS" or "CCIF two tones, 19 kHz, −12.0 dBFS") and "Step n of N", and
  its crossings the sweep's `outputs`, disabled; the block's tooltip names the slot. The row has no replies of its
  own meanwhile; its name, settings and replies come back when the sweep ends.
- **Routing.** One bus per output channel runs up to the right of the blocks to its output's symbol at the top (a
  speaker and the output's number), with a check box where each block's wire crosses it: ticked, the block plays on that
  output (the `channels` mask, within the outputs there are: a mask of 0 shows no box ticked, the full mask every
  box). A tone or a source may be left with no output and stay on, to modulate another row (Section 42.1;
  framework_plan.md, Section 119): unticking its last box sends mask 0, the line of what plays names it "Tone 2 (no
  output)", and its live wire runs from its block to its modulation box's right edge. The FRA stimulus keeps at
  least one output: unticking its last box is refused with a note on the refusals line under the diagram.
- **Sum and output.** Above the first row the buses pass through a narrow strip that spans only the buses: a Σ for the
  sum and the limiter's clipped transfer characteristic as a bare curve (flat, rising, flat; IEC 60617 draws it in a
  box), with no count: the curve is drawn in the error colour while the output clips, that is while the output
  stream's `clipped_samples` has risen within the last 5 s and has not fallen since (the rule of the header's
  clipping badge), and greyed without an output stream; its tooltip, the strip's
  ("Sum and level limit: the output clips" or "does not clip")
  and the strip's label say the same, and the count stays in the output stream's counters under the diagram. Above it are the outputs' symbols; the output device's name and, under it, its state first and its
  format ("Running · 48000 Hz, 2 channels, float32, shared, buffer 480 frames") stand at the diagram's top left. The
  wires of every block that plays, and of the buses it reaches from its row up to the output, are drawn in the accent
  colour.
- **Under the diagram.** Three lines, always there and one line tall each, cut with an ellipsis, the full text as title:
  what plays ("Playing: Tone generator, Source 3." or "Nothing plays."); the refusals in the error colour (first the
  page's own note, such as a refused routing click or Add, which goes at the user's next press of the pointer or of a
  key on the page, then the engine's refusals by row); the warnings in the caution colour (the engine's replies taken
  with a reservation, such as "Tone generator: held at the level limit.", and outputs whose factors differ from a
  block's first output), rows with the same text named together. A row with a warning there is drawn in the caution
  colour; plain confirmations are not shown.
- **Preview.** The time plot and the spectrum of kinds 5 and 6, side by side, half the width each, under one line with
  two folded boxes and the Snapshot button at its right: the `preview` settings, whose summary states them, and the
  Measurements, a table of `out_readout` with a column per output (the user's choice, framework_plan.md, Section
  105). Unfolded, the settings take the line's width, so that they stand in as many columns of a label and its field
  as the page's width holds, and the other two move under them; the Measurements unfold in a column 360 px wide, a
  table of many outputs scrolling across in it. The time span runs from 1 ms to 10 s. While the data are old the table keeps its rows
  and columns with "-", and the headings drop "triggered" or "waiting for a trigger" and the bin width (the time plot
  keeps "free running"). The Output stream box's summary reads "Output stream counters", followed by the counts above
  zero other than packets as the table names them; the device and its format are the diagram's lines.

The engine does not report its level limit yet (Section 15.4), so the sum block's tooltip says only that it is set when
the engine starts. Checks: `frontend/checks/generator_page_check.js` (the page in Node with stand-ins),
`generator_render_check.py` (headless Edge against a stand-in gateway, no engine; it also counts the lines that the
ellipsis cuts and the row buttons past their block's inner edge, and checks the three lines under the diagram at 16 px
each), the output monitor in `processing_checks.py`, and `end_to_end_check.py --quiet-output` (the output stream open,
nothing played).

### 8.2 The Files page and the data folder

The Files page, `frontend/web/files.html` with `files.js`, holds what is kept on disk, after Zurich Instruments'
LabOne: its plots' Save CSV icon, its tools' history lists with Save All and Save Selected, and its File Manager tab,
which downloads files of the data folder through the browser ([L1], [L2]). The gateway's side is
`frontend/scm_client/filesweb.py` with `datafiles.py`.

- **The data folder** is the recorder's folder (Section 15.5; `soundcard-recordings` in the user's home folder unless
  the Record panel names another). Recordings lie at its top level as the recorder writes them, snapshots in
  `snapshots/NAME/`. Nothing outside it is listed, read or deleted: every name a page sends is matched against these
  patterns (letters, digits, dots, hyphens and underscores) and resolved inside the folder.
- **Record** is the panel of Section 15.5, moved here from the main page; on this page it leaves the folder's list to
  the page.
- **Your files** lie in the data folder's subfolders that are not the program's own (`snapshots`, `presets`,
  `calibration`, `impedance_sets`, `lockin_history`, `meters_log`). The page lists them under Your files by their name
  relative to the data folder (`GET /api/data/files`: `{folder, items: [{file, bytes, mtime}]}`, `mtime` in seconds since
  1970, sorted by name, up to 8 folders deep and 5000 files), with a download (`GET /api/data/file/REL`) and Delete (the
  `files` message's action `delete_file` with `name`, answered on the folder's line: "Deleted REL." or the reason).
  **Upload** sends each file chosen as the body of `POST /api/data/upload?dir=SUB&name=NAME[&replace=1]`: the file is
  written as `SUB/NAME` (`files` when `dir` is empty; the folders made as needed), its name kept to ASCII letters,
  digits, spaces, dots, hyphens and underscores (any other character an underscore), as `NAME.part` first and renamed
  once whole. It takes WAV, RF64, CSV and text files. A `.json` file is read whole first, 16 MB at most, and goes by
  its `format` whatever `dir` says (framework_plan.md, Section 97): a preset (`soundcard-preset`) to `presets/`; a
  calibration file (`scm-calibration-1`) to `calibration/` when its name is one the Calibration page takes and its
  text reads as that page's Load reads it; a fixture calibration set (`soundcard-impedance-calibration`) to
  `impedance_sets/` when its name is one the Impedance page takes and its `version` one that page's Load reads; any
  other JSON is refused ("Not uploaded: NAME is not a preset, a calibration file or a fixture calibration set ...",
  or "Not uploaded: NAME is a calibration file, but REASON."). After an upload into `impedance_sets/` the state
  lists the sets again. The answer is `{ok, message, file, bytes}`, status 200; 409 with `exists: true` when the file
  is there and `replace` is not 1 (the page then asks and sends it again with `replace=1`); 400 for a kind, a folder
  (the program's own, `..`, another character), a JSON file of another format or one its page could not read, or a
  body that did not arrive whole; 507 when the disk lacks room for the body and 64 MiB.
- **Presets** lie in the folder's `presets/`, and each saved snapshot holds its own `preset.json`; the page lists the
  former in a table Presets below the saved snapshots, with a JSON download and Delete (Section 36.6).
- **Calibrations and Impedance fixture sets** lie in the folder's `calibration/` and `impedance_sets/`. The page
  lists them in two tables below Presets, from `GET /api/calibrations`: `{calibrations: [{file, name, note, created,
  instruments, bytes, mtime, in_force}], fixture_sets: [{file, name, comment, saved_at, steps, bytes, mtime}]}`, the
  calibration files whose `format` is `scm-calibration-1` by name without regard to case, `in_force` true for the
  file `current.txt` names, and the sets as the Impedance page lists them, `mtime` in seconds since 1970
  (framework_plan.md, Section 97). A row's Note gives "in force", the note or the set's comment and steps, and when
  the file was saved. Each row has a JSON download from its page's own route (`GET /calibration/file/NAME.json`,
  Section 22.4; `GET /impedance/sets/NAME.json`) and Delete, which asks first, saying of the calibration in force that
  it stays in force, marked not saved, and sends the owning page's own request (`{type: "calibration", action:
  "file", op: "delete", name}`; `{type: "impedance", action: "set_delete", name}`). A refusal of this page's
  request shows on the folder's line ("Calibration not deleted: REASON", or the Impedance page's "The set was not
  deleted: REASON"); a Delete done shows only as the row leaving its table.
- **Snapshots.** A snapshot keeps every result the gateway has at that moment, as traces: the scope's samples (the input
  frames of the trace shown, at full rate, with the time from the trigger), the spectrum (dBFS, with a cross row if on),
  the measurements, the generator page's preview (the output's trace and spectrum) while it is open, the frequency
  response, the lock-in's snapshot and its history (below), and the newest interval of the meters (Section 19: a row per
  quantity, the scalars in FS, the levels in dB re a full-scale sine, empty for no signal, and the flags; read without
  changing what the Meters page receives); with the whole `state` message except the events and `replies` as its
  settings. The newest 20 stay in a history in the gateway's memory; each is saved to the data folder when taken (by
  default) or later with Save, as `settings.json` (the time, the names of the traces, the formats and the settings), one
  CSV per trace and, where h5py is installed, `snapshot.h5`. The Snapshot buttons of the pages (`save.js`) take one with
  `POST /api/snapshot`, which answers `message` and `level`. Each page shows the answer on its line marked
  `data-snapshot-msg`, one line tall also when empty and cut with an ellipsis, the whole answer as the line's title: a
  snapshot taken reads "Took snap-20261210-162038.", its traces and folder in the title; a refusal shows in full in the
  error colour. A snapshot taken clears from the line after 5 s (the user's choice); a refusal and any other answer stay
  until the next snapshot, which also cancels a clear still pending.
- **The lock-in history.** Whenever the engine publishes results, whether or not a page shows the lock-in, the
  gateway keeps the newest frames of the lock-in stream (Section 16.2) with their capture indices
  (`stream_history_add_spaced` in `gateway/src/files_data.cpp`), for a length the lock-in page sets (`history_s`, 10
  to 3600 s, 600 s at the start). The ring holds round(`history_s` × rate) frames at the highest output rate since
  the history started, at most 4 000 000 (`kLockinHistoryMaxFrames`, 288 MB with the indices), so a high output rate
  cannot exhaust memory; at the default 100 Sa/s, 600 s are 60 000 frames, 4.3 MB. A new output rate keeps the frames
  held, the ring growing when the new rate needs more room; a new length keeps the newest frames that fit. Only the
  capture starting again (a capture index below the end of the frames kept, or another capture rate) starts the
  history again; frames that the reader missed leave a gap in the times. Frames without capture time (Section 16.2)
  go in by their lock-in index, and then another rate starts the history again as well. The lock-in's readouts below
  come from the newest snapshot the gateway has read, not from a newer one, so a download never takes a snapshot from
  the lock-in page. As the trace `lockin_stream` it holds the frames within `history_s` of the newest: `time_s` (as
  its `info` field `time_basis` says: the output's capture index over the capture rate, or the lock-in frame's index
  over the output rate) and $X$ and $Y$ in FS rms of each demodulator with a value in those frames, on or off now
  (`X1`, `Y1`, `X3`, `Y3`, …), an empty cell where it had none, then for each PLL with a frequency in those frames
  `PLL1_freq` (Hz, the sum of the frame's two 32-bit parts, written in full digits), `PLL1_locked` (1 or 0) and
  `PLL1_phase_err` (rad rms), empty where it had none (Section 16.2; framework_plan.md, Section 92). Its `info` line
  holds the newest frames' rate (`sample_rate`), `index_rate` (the indices per second) and, per demodulator shown,
  `on` (at the download), `first_s` and `last_s` (its first and last value) and, for one that is on, its reference
  frequency, $\tau$, poles and ENBW; with a PLL, `plls` (per PLL `on`, and for one that is on `channel` and
  `bandwidth_hz`, then `first_s` and `last_s`) and `pll_units`. The calibrated columns `X1_V`, `Y1_V`, … come after
  the PLLs' columns.
- **The lock-in history on disk** (framework_plan.md, Sections 54 and 56; `gateway/src/lockin_disk.h`). Once a page
  has started saving (`history_record` true; off when the gateway starts), the gateway program also writes the same
  frames to segment files `seg-N.lkh` in a folder `lockin_history` of the data folder, for a
  length of 10 s to 1000 h, 10 h at the start, and the Lock-in page sets it in hours. Save CSV, on the Lock-in page
  and as the Files page's History link, then streams `lockin_stream.csv` from those files: the response begins at
  once, a first pass over the files makes the header, and a second pass writes the rows. The rows are those of the
  memory trace above for the same frames: the frames within `history_s` of the newest, both ends included, the same
  `time_s` and the same columns. The `info` line has `history_s` and `kept_in` ("files in the data folder") in place
  of `kept_at_most`. The memory ring stays at 600 s and serves snapshots, which therefore hold the last 10 minutes,
  and Save CSV when the files cannot be written: the state's `history_error` then says why. A new data folder, Clear
  CSV (`history_clear`) and what starts the memory history again (above) delete the files, and so do the files left
  by an earlier run, when the history is first used. Files still being read by a download are deleted once it ends.
  The Files page does not list the segment files, which are the gateway's binary blocks, not a recording.
  The Lock-in page's strip chart keeps its own points in the browser. Save CSV and Clear CSV act on the gateway's
  history only, and the hover texts of both say that the two are separate buffers. The CSV, from memory as from disk,
  writes each 32-bit value in the shortest digits that read back to it (`repr_float32`); with a calibration, the
  columns `X1_V`, `Y1_V`, … of $(X + jY)\,h$ in V rms follow, and the whole trace is then written in full digits.
  Stop saving (`history_record` false) writes what was gathered and keeps the files for Save CSV; Start saving again
  continues them, with a gap; while nothing is recorded, Save CSV gives the memory ring's last 10 minutes.
- **A trace as CSV**: comment lines beginning with `#` (the trace's title, its unit, and an `info` line holding as JSON
  what it was made with), one header line, then one line per point: `time_s` or `frequency_hz` followed by a column
  per channel (`ch1`, `ch2`, … for the input, `out1`, … for the output, `cross`); a table (measurements, frequency
  response, lock-in) has its own columns. An empty field is a value that does not exist.
- **The HDF5 file** has the settings as JSON in the root's attribute `settings_json`, `name` and `time_utc`, and one
  group per trace with the datasets `x` (s or Hz, attribute `x_unit`) and `values` (rows × points, the rows named by
  the attribute `columns` as JSON), or for a table a text dataset `rows` (JSON); `title`, `unit` and `info_json` are
  attributes of the group. LabOne reads its own HDF5 files back into its history; loading ours back is not offered.

The HTTP routes, all answering 404 for a name that is not there:

| Route | Answer |
|---|---|
| `GET /api/files` | The data folder: `dir`, `recordings` (newest first: `name`, `files` with `file` and `bytes`, `bytes`, `running`, `streams` with `stream`, `sidecar`, `phase`, `sample_rate`, `channels`, `frames`, `seconds`, `frames_missed`, `ended`, `device`, `started_utc`, `wav`, true when the WAV export exists, is newer than the sidecar and is at least the samples' length plus its 58-byte header, `wav_exporting` and `h5_exporting`, true while the gateway exports the stream to WAV or HDF5 (a link's export or the Record panel's); `wav_done` and `h5_done`, the share of the samples' length that the export's temporary file (OUT.PID.SERIAL.tmp, renamed when complete) holds while it runs, 1 once the file is written, or null), `snapshots` (`name`, `time_utc`, `files`, `traces`), `hdf5` |
| `GET /api/trace/KEY.csv` | The current result KEY (`scope`, `spectrum`, `measurements`, `out_scope`, `out_spectrum`, `fra`, the stepped-sine result with eleven named columns (`frequency_hz`, then `h1_db`, `h1_phase_deg`, `h2_db`, `h2_phase_deg`, `coherence` with a reference input, `relative_gain_db`, `phase_deg` when normalized (the gain alone; framework_plan.md, Section 115) or `gain_db`, `phase_deg` otherwise, and `thd_dbc`, `hd2_dbc`, `hd3_dbc`, `hd4_dbc`, `snr_db`, the names of the FRA page's Export CSV; a result of ten rows has no `snr_db`), `fra_impulse`, the impulse of the newest swept measurement, `fra_gated`, the newest gated response a page asked for (with an `snr_db` column when it has one), `lockin`, the lock-in's newest snapshot, `lockin_stream`, its history, or `meters`, the meters' newest interval) as CSV, as a download; the plots' Save CSV links. `spectrum.csv?units=density` gives the spectrum in dBFS/sqrt(Hz), each value less $10\log_{10}$ of the window's noise bandwidth in Hz, −300 kept, with `units` and `enbw_hz` in its info (the main page's density view, plan Section 60); `axis=linear`, alone or with `units=density` (`?units=density&axis=linear`), gives rms amplitudes in FS rms or FS rms/sqrt(Hz), $10^{L/20}/\sqrt{2}$ of each level $L$ and 0 for −300, the signed cross row as $\mathrm{sgn}(x)\sqrt{\lvert x \rvert/2}$, with `level_axis` in its info (the main page's linear Level axis, plan Section 96; `spectrum_csv_value`). `scope`, `spectrum`, `correlation` and `measurements` give the results the pages show while plots run and a page or the REST page is open, the held ones under Hold plots, and with plots running and no page open the engine's newest results, read at the request (framework_plan.md, Section 135.3) |
| `GET /api/download/PATH` | A file of the data folder, `PATH` being its name or `snapshots/NAME/FILE` |
| `GET /api/zip/recording/NAME`, `GET /api/zip/snapshot/NAME` | A zip of a recording's files or of a snapshot's folder, stored without compression and written while it is sent, so a large recording is neither held in memory nor copied on disk |
| `GET /api/h5/NAME_STREAM.json` | A finished recording's stream as HDF5 (Section 15.5), exported beside the recording first if it has not been; a second request while an export of the same stream to that format runs is answered 409 |
| `GET /api/wav/NAME_STREAM.json` | A finished recording's stream as WAV (RF64 past 4 GB), exported beside the recording first if it has not been; a second request while an export of the same stream to that format runs is answered 409 |
| `POST /api/snapshot` | Takes a snapshot, as the `files` message's `snapshot` |

Delete asks first in the page and removes the files from the disk; a recording that runs is not deleted. Its Delete
stays in the row, disabled, with the title "Stop the recording first"; every row's last cell holds Zip and Delete in the
text font, and the Size column is at least eleven characters wide, so the columns keep their widths while a recording
grows or ends. The folder's lists are headed "Recordings" and "Saved snapshots". The recorder's warnings (missed frames,
a stream ended by `engine stopped` or `stream reopened`) show in the caution colour, a `write error` and its message in
the error colour. The page writes its lists and tables only when their content changed, and then only the nodes that
changed. Each panel answers on a reserved line of its own (Section 8.3): the Snapshots panel on the line under its
buttons (`#snap-msg`, one line) with `files.message`, the data folder on the line beside its tables (`#files-msg`, two
lines) with `files.folder_message`, and the Record panel on its own lines (Section 15.5). Each line shows only the
replies to this page's own requests or the gateway's own, and only refusals (the level `error`, and Discard's "That
snapshot is no longer in the history.", which comes at the level `ok`), cut with an ellipsis, the full text as its
title. The folder's line shows, first to last: the page's note of a Delete that could not be sent; the gateway's refusal
of this page's deletion, until the page's next Delete or an export link followed; while the listing cannot be read, "no
data since hh:mm:ss: the gateway is not reachable" with the time of the last listing; and an export this page asked for
that ended without its file ("The export of NAME's STREAM to WAV ended without its file."), until the next action in the
folder. An export's progress stands in its recording's row in place of its link ("WAV 42 %", "HDF5 42 %", the share in a
box three characters wide); a second click while it runs sends nothing. The folder's heading and line sit above the
tables' scrolling box. A snapshot's row is one row 26 px high: its name, "N results" with the traces' names as title,
and Save and Discard or "saved"; the gateway's reply to a snapshot reads "Took NAME (N results), saved." ("Took NAME (N
results)." without saving). The CSV links are grouped by the page that shows each result, under that page's link name,
each named as that page names it with what it holds in its title. A click while the gateway is unreachable asks nothing,
sends nothing and says "the gateway is not reachable; the last change was not sent" on the line of the panel clicked,
until that panel's next request goes out. Checks also: `frontend/checks/files_page_check.js` (with the lost connection),
`files_replies_check.js` (both reply lines by origin) and `record_page_check.js`; `gateway/checks/files_check.cpp`,
`recorder_check.cpp` and `replies_check.cpp` check the folder's line, its level and its tag. Checks:
`frontend/checks/files_check.py` (the routes with aiohttp's test server and a gateway whose loop is not started,
synthetic results and a stand-in recording: the CSVs against the signals, a snapshot's CSV and HDF5 files, the zips read
back, the WAV, names that would leave the folder, Delete).

WAV downloads, a recording's stream and an impulse response alike, are sent as `audio/wav`.

### 8.3 What every page shares

Every page (`index.html`, `generator.html`, `lockin.html`, `fra.html`, `sweeps.html`, `impedance.html`, `meters.html`,
`files.html`, `filters.html`, `calibration.html`, and the X-Y and 3D waterfall windows, `xy.html` and `waterfall.html`)
has the same header and loads `web/header.js` last. The header is one row, as the user asked: no line is kept for
messages. The current link identifies the page visually and the heading remains available to screen readers. After the
links, at the row's right end, come the messages, then the acquisition summary: the input rate and mode, input gaps and
output underruns, with a Clear that resets the streams' counters, in a slot of fixed width, its text at the slot's right
end (framework_plan.md, Section 68.2); then the Settings button, the output indicator and Stop output. The messages,
each shown only while it has something to say, are packed against the summary, from the least to the most needed:
Stop output's reply, the recording's indicator with Stop recording, the clipping badges, and the status line next to
the summary (`span.header-msgs`, header.js and style.css). None of them moves the links, the summary's text, Clear,
Settings, the output indicator or Stop output, or changes the header's height; they move only among one another as
they come and go. Where the row is short, the messages and the summary's slot shrink together, the slot first giving up
the room its text leaves: with the side panel and a status message alone the status gets 232 px of its 232 at a window
1440 px wide and 173 at 1280 px, the summary whole. With every message at once, those that do not fit are cut off at the
messages' left edge, never over the links, and the status line, longer than its room, is cut with an ellipsis; the
summary may then be cut as well. Each cut text has its whole text as its title. During recording the Files link shows
the longest reported stream duration. Stop recording targets the single active recorder by PID. With several
recordings, the link shows a count and Files offers individual stops.

1. **Links to the pages.** Scope and spectrum, Generator, Lock-in, FRA, Sweeps, Impedance, Meters, Files, Filters and
   Calibration, in that order, each opening in a window of its own (`target` `scm-main`, `scm-generator`, `scm-lockin`,
   `scm-fra`, `scm-sweeps`, `scm-impedance`, `scm-meters`, `scm-files`, `scm-filters`, `scm-calibration`); a new page
   copies this header and loads `header.js` last. The page's own link is marked `aria-current="page"` and drawn as plain
   text. Each page's heading and window title are its link's name ("Scope and spectrum", "Generator", "Lock-in", "FRA",
   "Sweeps", "Impedance", "Meters", "Files", "Filters", "Calibration").
2. **Stop output** at the right end, posting to `/stop` (the out-of-band stop). The gateway's reply shows for 5 s as the
   first of the messages, cut with an ellipsis where the messages are short of room. Its title gives the full reply.

3. **Indicators** before it. Right beside it, always shown, an icon of whether anything sends output, which the user
   asked for: the speaker glyph of the Windows icon font (U+E767) in the success colour while a tone, a source or a
   frequency-response sweep plays (the state's `tone.on` and `tones[k].on`, the sources' `on` or `playing`, and
   `fra_phase` `aligning` or `measuring`); the mute glyph (U+E74F) in the text colour while the output stream is open
   and nothing plays; the mute glyph in the disabled text colour without an output stream or a connection to the
   gateway. Its tooltip, also its accessible name, says which: "Sending output: tone 1, 2 sources, FRA" (the tones by
   their numbers on the generator page), "Output open; nothing is sending", "No output stream" or "The gateway is not
   reachable", and "Connecting to the gateway" before the header's connection opens. Among the messages, before the
   status line, "Input clipping" and "Output clipping" in the error colour while the stream's `clipped_samples` count
   has risen within the last 5 s, so that a short overload is still seen, with the count since the stream opened or
   its counters were reset in the tooltip. A falling count is not a rise and ends the hold at once: the stream's
   counters were reset (the × beside the input's clipped samples in the main page's Input panel, Reset counters in
   its Engine panel or on the Generator page, the header's Clear on any page) or the stream reopened, so the badge
   goes off on every page with the next state and shows again at the next rise. Off, each takes no room in the header
   (the class `off`), and the status line beside it does not move.
4. **The status line**, the last of the messages, next to the acquisition summary, on one line cut with an ellipsis
   where the messages are short of room, its full text as its title. It shows trouble only: the gateway's `status`
   while its `level` is `warning` or `error`, in that level's colour, with `status_detail` in brackets in the title;
   and the page's own words about its
   connection: "connecting to the gateway", in the plain colour, until the first state, "the gateway is not reachable;
   retrying" while its WebSocket is closed, "the gateway is not reachable; the last change was not sent" when a change
   could not be sent. A window without a connection of its own (the 3D waterfall's and the X–Y window's, whose data
   come from the main page) sets `globalThis.scmStatusFromHeader` before `header.js` runs, and the header then writes
   the line from its own connection's states, and "the gateway is not reachable; retrying" when that connection closes
   (plan Section 80.8). No other line of a page repeats that the gateway is not reachable, except a panel's line that
   answers a click there (the Calibration, Filters, Files and Lock-in pages: "the gateway is not reachable; the last
   change was not sent") and old data that say since when they are old ("no data since hh:mm:ss: the gateway is not
   reachable", below): the FRA page's device line and message line and the Sweeps page's device line stay empty
   meanwhile. While all is well it is empty: the gateway's "running" at the level `ok` is not shown. A page may put its
   own state in front: the Sweeps page "sweeping" while the state's `sweep.running`, the FRA page "measuring" while its
   own run aligns, measures or analyzes, the Impedance page "measuring" while its own sweep (a step or the device,
   `impedance.pending`) runs, but not during the FRA page's runs or the spot reading; in the accent text colour while
   nothing is wrong, otherwise before the trouble and in its colour ("sweeping · running, with breaks in the input").
   The pages write it through `ScmHeader` (header.js): `gateway(m, pageState)`, `connection(socket, m, pageState)`,
   `retrying()`, `notSent()`, `status(text, level, pageState, detail)`; `ScmHeader.last` holds the last call for the
   checks. The page scripts call it as `globalThis.ScmHeader?.…`, since they load before header.js. Every page with
   the status line has a script of its own that writes it, through `gateway` or `connection` with each state message
   or by `scmStatusFromHeader`; the zoom spectrum window passes each state to `connection`, since without it the
   line kept "connecting to the gateway" while the window worked. `header_check.js` checks, for every page whose
   markup has the status line, that one of the page's own scripts does so.
5. **The page's connection.** Each page registers every WebSocket it opens with `(globalThis.scmSockets ||=
   []).push(ws)`, before header.js runs or after (a reconnection); `header.js` listens on the newest one for the
   messages that start as a state message (`{"type":"state"`) and parses only those, so that a tab has one connection
   and receives each state once (performance_review.md: a connection of the header's own doubled every state and
   readout). A page that registers none within a second gets a connection of the header's own, which sends `views` with
   `scope`, `spectrum`, `spectrogram` and `readout` false; a page that registers later replaces it.
6. **The layout kept across reloads**, in `localStorage` under `scm-ui:<path>:<id>`: the open state of every
   `details` element with an id, and the value of every control marked `data-persist` (restored with a `change`
   event, so the page acts on it). Controls the gateway sets at a page's first state message are not marked. The view-only controls are marked: on the main page the frequency axis, the lowest and highest frequency, the vertical range, the bottom of the scale, the octave bands and their resolution, and the spectrogram's orientation, history, colour map and the top and bottom of its colour scale; on the generator page the preview's vertical range, frequency axis, lowest and highest frequency and spectrum bottom; on the Lock-in page the strip chart's quantity, the X-Y persistence and the fading; on the FRA page the magnitude's scale, the smoothing, the phase wrap and the history's Relative to Ref. The main page's channel tickboxes beside Scope and beside Spectrum, made for the input's channels, are kept by the page itself under `scm-ui:/:plot-scope-hidden` and `scm-ui:/:plot-spec-hidden` (the channels unticked, from 0), as the plots' layout is; with one input channel there is no tickbox and the channel is shown. A plot closed with its Close button goes through its Show box's change event, so that it is remembered as one closed with the box. A channel list that is still empty, before the page's first state or while no input is open, sends the gateway's channel, not channel 1: the main page's trigger channel, the spectrogram's channel and the spectrum's cross pair (`listChannel` in `app.js`; framework_plan.md, Section 86.3).
7. **The lists' titles.** Every list (`<select>`) whose title the page does not set itself shows its selected option's
   text as its title, so that a text cut by a narrow list can be read: `header.js` writes it when the user picks an
   option (a `change` event on the document, in the capture phase) and once a second for a value a script set, and marks
   such a list with `data-auto-title`. A title the page sets (units.js, the device lists) is never overwritten; once the
   page has set one, the list is left to it until the page empties the title again.

On the scope and spectrum page:

- The sidebar's panels fold, like Input and Output, each to its title and a one-line summary of what is in force
  (the scope's span and trigger mode, the spectrum's FFT length and window, the tone's state, the sources
  playing, the engine's status). Display, Scope and Spectrum start open, the others folded; the Input panel still
  opens by itself when Windows applies an effect (Section 17.3).
- A pointer over a plot draws a crosshair and puts a readout in the strip above the plot area, right of the y unit
  (Section 9.2), read through the same axis mapping the plot was drawn with: on the scope the time, the value under
  the pointer and each channel's sample at that time (or the minimum and maximum of the pixel column); on the
  spectrum the frequency, the level under the pointer and each row's level in the nearest bin; on the spectrogram the
  frequency, the time before the newest row and the level of that bin in that row. The readouts are set in 11 px
  figures. Above the plot area they have the plot's width less the unit: with the side panel at its 320 px, 754 px on
  the spectrum at a window 1280 px wide, where in the heading they had 168 px and two inputs (380 px of text) were
  cut; the headings keep their own lines, the spectrogram's while the pointer is over it too.
- Minimized and maximized plots, and plots closed with the Show boxes, are kept across reloads.
- The scope's heading holds its run state in a slot 13 em wide whatever it says, cut only where the heading is out of
  room, its text as title; while persistence is on, its count stands in a box of its own ("persistence of 1234 traces",
  "-" before the first picture): the traces the picture holds (Section 24.5), which rises as traces come and stays
  level once new traces replace old ones, or, from a gateway without that count, the traces counted since the last
  clear. The input frames the gateway missed stand on a line of their own under the Scope
  panel's buttons in the caution colour, empty while there are none; Reset counters starts that count again (Section
  8.4). The spectrum's and spectrogram's heading lines give way with an ellipsis; a "filtered" mark keeps its room and
  is shown by its visibility. The scope's left margin holds its widest tick label, at least 60 px.
- Every reply and note line of the side panels keeps its room: the Spectrum panel's reply under its form; the device
  list's refresh note on its own line under the panel whose Refresh asked, for 6 s; the sources' state line two lines,
  empty when nothing plays. The Averaging and Cross-spectrum summaries are one line of fixed width, cut, with their text
  as title; the cross-spectrum's line gives its figures only. The Measurements source line names the band only where it
  differs from the band set.
- The readout tables keep their rows: harmonics 2 to H+1 for the setting H, "-" where none is reported; the
  dynamic-range, intermodulation, multitone and crosstalk rows stay once shown; the Engine panel lists every input
  counter, also at zero. While the data are old, the largest tones and the tables keep their lines, rows and columns
  with "-", since when in their titles. A refusal the page makes itself ("Tick at least one output.", "The tone keeps at
  least one output; Stop switches it off.", "refused here: …" with its entry kept) stays in the error colour until the
  user's next click or key press; meanwhile the scope's other fields send the gateway's value for a field that holds no
  number. The Reset counters refusal is left out from the next action until Reset counters is pressed again. "…; the
  last change was not sent" stays until the next action. While the gateway is not reachable, the tone's and sources'
  summaries read "unknown" in the plain colour. The Input and Output panels stay without a stream, saying "No input
  stream." / "No output stream."; the input's line gives the rate, channels and format; the Engine panel's information
  icon holds the accent colour's source.
- Shut down, in the Engine section of the header's Settings dialog on every page (Section 9.7; until plan Section 78 in
  the main page's Engine panel, beside Reset counters), stops the engine and the gateway, each as on its own Ctrl+C, so
  that a program started on a computer reached over the network can be ended from the page (plan Section 38.8). It asks
  first ("Shut down the instrument? The engine and the gateway stop, every page loses its connection, and the program
  has to be started again on its computer.", with "The recording that is running ends." while one runs), then posts an
  empty JSON body (`Content-Type: application/json`) to `/shutdown`. The gateway turns tones, sources and the meters'
  bank off as at its own stop, sends the engine `SHUTDOWN` (code 99) and waits up to 2 s for its reply, closes its link
  to the engine, answers 200 with `engine` (true when the engine accepted) and `message` ("The engine and the gateway
  stop.", "The engine did not answer; the gateway stops." or, without an engine, "No engine was attached; the gateway
  stops."), and ends its loop; a launcher that started both ends with them. Another method than POST is answered 404,
  another content type 415. The reply stands on the dialog's line under the button (`#shutdown-msg`, one line), a
  failure as "Not shut down: …" in the error colour. Once the gateway has answered, the header's flag is set
  (`ScmHeader.isShutDown`): the page where Shut down was pressed no longer connects, its scripts and the header's own
  connection asking the flag before they connect again, while other open pages keep trying (the user's choice); the
  header's status line reads "the engine and the gateway were shut down from this page; start them again on their
  computer" whatever comes after, and the dialog's lists and buttons stay off. Like every control of the pages it needs
  no password: anyone who can open the page can shut the instrument down (Section 8.9). Checks:
  `frontend/checks/page_logic_check.js` (the question, its recording sentence, the request, a refusal and the reply, no
  reconnection), `settings_check.js` (the header told, its own connection not opened again), `header_check.js` (the
  status line) and the package checks (`packaging/package_check_*.py`, the route end to end).

On the frequency-response page, the impulse gate's edges are drawn on the impulse plot and can be dragged; the
view holds still while an edge moves, the Start or End field follows, and releasing the edge applies the gate.
The choice between the full record and the gate view, and the phase wrap, are kept across reloads.

The gateway's state field `fra_phase` is the frequency-response run's phase as last read (`idle`, `aligning`,
`measuring`, `analyzing`, `complete`, `cancelled` or `failed`), set in `_poll_fra` from the status it reads, with
a state message on a change. The gateway reads the status while a page shows the frequency response or the impedance
view, and also while `fra_phase` is `aligning`, `measuring` or `analyzing`, so that a run whose page was closed is
still followed to its end.

Every page answers the user where the user acted (usability review, Section 2). An engine's or the gateway's reply is
shown under the panel whose button or field caused it: a refusal in the error colour, a reply taken with a reservation
(a tone held at the level limit, a trigger tone that does not play, bursts kept for a source's start) in the caution
colour; plain confirmations such as "scope set" are not shown. Where the gateway gives a reply's level (`ok`, `warning`
or `error`), as the Impedance and Calibration pages' replies have it (Sections 13.1 and 22.4), the page takes the colour
from the level, never from the words. Before sending, a page checks its number fields and names an empty field or one
outside its min and max next to the button instead of sending nothing or a default. The fields that the gateway also
stores (the scope's, the spectrum's, the band's, the tone's and the sources' settings on the main page) follow the
gateway's values whenever they are not being edited, so that a value the gateway clamped or another window changed
shows, and a click never sends an old value back. On the Calibration page the file's name, note, instruments and
calibration frequency, each curve's rule and boost limit, and the tolerance keep the user's value from the first edit
until it is sent and a state message carries it (or the user puts the gateway's value back); a sent value that the state
does not carry within three state messages gives way to the gateway's; New and Load drop the edits of the file's fields.

**Replies by origin** (the user's decision on the UI audit, `ui_audit.md`, decision 4, and the user's rule for the
gateway's own replies). A reply to a page's request is shown only on the page that sent the request, under the panel
that sent it; a reply the gateway makes on its own is shown on every page that shows its panel; and either only when it
is a refusal or a warning. The gateway knows the connection each request comes from: it sends each page connection its
number once, in a `page` message, as the connection opens, and it tags every reply it stores in the state with the
number of the connection whose request it answers, in the state's `replies`: an object whose keys are the replies' paths
and whose values are those numbers. A path names a field from the state's root by its keys joined by dots, an element of
a list by its index from 0: `tone.message`, `sources.2.message`, `tones.0.message`, `lockin.messages.demod`,
`impedance.messages.thru`, `impedance.spot.message`, `calibration.messages.outputs.text`,
`generator.filter_messages.source3`, `files.folder_message`, `request_message`. The tag is set where the reply is made:
while the gateway handles a page's request, every reply it stores takes that page's number, also a reply that repeats
the text already stored; a reply that continues a run a page started (an FRA, impedance or sweep run, a recording, a
calibration step) takes the number of the page that started it; a reply to a request that came over an HTTP route (the
Snapshot button's POST `/api/snapshot`) is tagged -2 (`kGwRouteOrigin`), a number that names no page, since the route's
own answer carries it; a reply the gateway makes on its own (a source that ended, a filter, equaliser or generator
filter that could not be loaded again at a new rate, a stream that reopened, an engine that restarted) has no tag. A
part with several panels keeps a reply per panel, each at a path of its own, and where the page has to tell a refusal or
a warning from a confirmation, the reply's level beside it (`impedance.levels.thru`, `impedance.spot.level`), which has
no tag of its own; the page decides by the level, never by the words. A reply cleared to empty loses its tag. Replies
the gateway sends in a message of their own (`fra_reply` and `fra_gate`, `sweep_reply`, the impedance service's
`impedance_result` to `hello`, the generator filters' `generator_rows_reply` and `genfilter_view`, the input filter's
`filter_view` of a preview) go to the requesting connection alone, and a request that no page sent goes to no page. The
calibration answers in the state, each panel of the Calibration page under its own path
(`calibration.messages.<panel>.text`, Section 22.4), and `calibration.message` repeats the last reply of any panel under
its own tag; its `calibration_view` is the view's data and goes to every page that shows the view. A snapshot keeps the
state without `replies`, whose page numbers mean nothing in a saved file. A page shows a stored reply when `replies`
names its own number for that path, when `replies` has no key for the path (the gateway's own reply), or when the state
has no `replies` or has `replies` null (a gateway that does not tag); it does not show a reply that `replies` tags with
another number, -2 among them. So a page that was just opened, reloaded or opened in a second window shows none of the
replies to requests made before, and every page shows the gateway's own. The pages share the rule through `ScmReplies`
(`replies.js`, loaded before the page's scripts): `ScmReplies.hello(m)` takes the `page` message of the page's own
connection, `ScmReplies.mine(state, path)` says whether a stored reply is shown on the page, and `ScmReplies.page` is
the page's number, null before its `page` message. A panel that keeps a connection of its own (the Record panel,
`record.js`) takes a tracker of its own from `ScmReplies.connection()`, with the same members, and gives it that
connection's `page` message. The shared header keeps a connection of its own too; it takes no `page` message and shows
no stored reply. In particular it no longer shows `request_message`: the page that sent the request shows it under the
panel that sent it, in the error colour (the Generator page on the refusals line under the diagram, the Filters page on
its reply line; the main page's requests cannot fail to be understood).

A message line keeps its room on every page (the user's rule: a message never moves another element unless the page is
really out of room). A status, reply or warning line is always in the layout, one or two lines tall (`.msg-line` and
`.msg-line-2` of `style.css`), cut with an ellipsis where it is longer and with its full text as its title; a line with
nothing to say is left empty, or hidden by its visibility when its text is fixed, and never taken out of the layout with
`hidden`.

The FRA page's settings panel is the user's exception: its messages are rare, so they take no room until they have
something to say and then show their whole text, wrapping, and the page may move. The filtered-input note under
"Measure on the filtered input", the warning above Run with the reasons it is disabled, and the shared-output warning
with its link to the Generator page are `hidden` while empty. The run's message line under the progress bar shows its
whole text and, while it has nothing to say, "Idle" (`#fra-message:empty::before` in `fra.css`). The step counter of a
normalized stepped run reads "Measured 5 of 13 steps." and says in its title that the steps are the points asked for and
the 1 kHz reference.

On the generator page the source and tone dialogs' state lines say "Playing" or "Off" with what the row does not show (a
multitone's crest factor, a sweep's length, the bin of a locked tone), and the engine's reply only when it is a refusal
or a warning, in their colours; two lines are reserved for each, the rest cut, the full text as title. A dialog that
grows past the window's bottom moves up, and one taller than the window scrolls.

A page asks before it throws something away (usability review, Section 5), and names what is lost: on the Meters page Reset Leq and holds, Default panels and the trend's Clear; on the Files page Discard and Delete; on the main page a new input device or mode while the spectrum's average or the spectrogram holds something, and a new output while a tone or a source plays; closing the spectrogram while it has rows. The FRA page keeps the gate last applied for the next run, relative to the impulse's peak.

One name for one thing (usability review, Section 6): the engine's tone 0 is "the tone generator" and "tone 1" where a
number is asked for; the signal a frequency-response measurement or a sweep plays is the stimulus on every page ("FRA
stimulus" for the Generator page's row, "Stimulus" on the FRA and Sweeps pages, "Input 1 / stimulus" and "Gain is
relative to the stimulus." on the FRA page, "Stimulus outputs" and "Stimulus peak (dBFS)" on the Impedance page, "Start
level, peak (dBFS)" and "Stop level, peak (dBFS)" on the Sweeps page); a page that names the generator's signals uses
the Generator page's names for its rows ("the tone generator", "Tone 2", "Source 5", "input 1" for a pass-through row;
"Output 1" in its readout table); the two Blackman-Harris windows are "Blackman-Harris, 4 terms" and "Blackman-Harris, 7
terms" in every list, summary and bubble, and an average counts "FFT frames"; the input's modes are "Exclusive",
"Shared" and "Shared, raw", and the output's "Exclusive" and "Shared", wherever the main page names them, on Linux too
(the lists' titles say PipeWire and the card); the Sweeps page names clipping one way (", clipping", "Largest without
clipping", "Clipping at", "stopped by clipping") and writes a load in Ω; a button names what it acts on where a page has
several of a kind (Hold plots, Stop scope, Stop averaging, Start tone, Start source n; on the Lock-in page Set
demodulator, Demodulator off, Start PLL, Stop PLL, Set fast demodulator, Fast demodulator off, Set controller,
Controller off; on the Impedance page Save result CSV, Save spot CSV, Start spot, Stop spot, Export present steps,
Export set; on the Calibration page one Start tone or Stop tone per output; on the Filters page Switch off, or Switch
off input n while one channel is chosen; removing an item is "×" with a title "Remove …", the Calibration page's curves
"Remove input n's curve", a Generator row "Remove Tone 2", a meter panel "Remove Ch 1 · RMS", a trend trace and a filter
block likewise; the Close glyph closes only a plot panel or, in its title bar, a floating dialog (Section 9.10), and a
settings button reads "Settings…", except a meter
panel's head, which keeps the Settings glyph (titled "Settings") so that the panel's title has its room (the user's
choice); the Lock-in page's demodulator buttons take two rows, Set demodulator and Demodulator off then Auto phase and
Restart, and the fast demodulator's two, since the longer names do not fit one row of a side panel); Save CSV and Save
WAV download; a demodulator has one colour, from its number, in every plot, with its number in that colour in the tables
as the key. A held plot says "held" at its top right in the caution colour; the Lock-in page's Hold freezes its strip
chart, X-Y plot and statistics. A level's label says whether it is a peak or an rms level referred to a full-scale sine,
and so does a level the main page writes for the tone or a source ("-20.0 dBFS peak", "dBFS rms" for the noises, "dBFS
peak of the sum" for a multitone). Joined summaries are separated by " · " ("Source 3: square, -20.0 dBFS peak ·
Source 3: refused: output queue full.", "8192 points · Blackman-Harris, 7 terms"). Numbers in page text, the bubbles'
plain-text formulas included, take the hyphen-minus; only MathML and the scale buttons' "−" keep U+2212.

Values can be selected and copied (usability review, Section 7): the readouts go through `showIn` (`plot.js`, the same in `lockin.js`), which leaves a readout with a selection in it alone until the selection goes and otherwise writes only the text and attributes that changed. A meter panel moves by its head only. Escape anywhere on the generator page shuts its open dialog.

No page shows old data as if it were live (usability review, Section 3). The main page (readouts five times a second),
the Lock-in page (snapshots ten times a second), the Meters page (meters messages and readouts) and the generator page
(its preview) note when their data last came. When the gateway connection is lost, the engine is gone or nothing has
come for a few update intervals (2 to 3 s), the plots say "no data since hh:mm:ss: reason" over their last picture in
the error colour (a canvas too narrow for it, as the Lock-in page's X-Y plot and phasors, takes "no data since
hh:mm:ss", or "no data", the box kept inside the canvas), the readouts and tables show that line or "-" instead of their
last values (the Lock-in page keeps every row of its readout and statistics tables, and its PLL, fast-demodulator and
controller lines, with "-" for each value and the state "no data", since when and why in its title; a PLL line only for
a PLL that was on), and the main page stops claiming that the tone or a source plays. On the Files page the Record
panel's running list keeps its names and buttons with "-" for each value, since when and why in each line's title, and
the folder's line says since when the tables are old while the listing cannot be read. On the Meters page a reading
taken from the main page's measurements says "held" while that page's spectrum average is held or complete or its scope
stopped, and the trend takes no point from a held or stale reading. A change made while the gateway is unreachable is
said not to be sent; the Files page says it on the line of the panel clicked (the Snapshots line, the folder's line, the
Record panel's reply line), asks nothing and sends nothing. The Lock-in page says it on the reply line of the panel
clicked (the demodulator's, the PLL's, the fast demodulator's, the controller's and the offset's lines, and the line
under the statistics table for the time span and Clear), held there until that panel sends again; a change of the
history's length is said in the header only. The forms that set what the gateway stores follow its settings at every
state message, keeping a field the user is editing or has changed but not sent: on the Lock-in page the demodulator,
PLL, fast-demodulator and controller forms (and the bank's output rate and means, which apply at the next Set), which
say "not applied: press Set demodulator", "not applied: press Start PLL", "not applied: press Set fast demodulator" or
"not applied: press Set controller" while such edits are pending (one line, cut with an ellipsis, the full text as its
title: in the rest of the PLL's and the controller's button rows and of the Set fast demodulator row, and on a reserved
line under the demodulator's buttons), mark the numbers that are on ("3 (on)") and take Enter as the panel's Set; on the
generator page the open source and tone dialogs; on the Files page the snapshot format boxes and the Record panel's
form. The Lock-in page's folded Feedback summary is built from the engine's snapshot (acting, held, at a limit, no tone,
not started, off), shows the stale note when data stop coming; a reserved two-line line under the Feedback box names the
fast demodulators and the controller that are set on in the gateway but not running in the engine. Demodulators that are
on in the gateway's settings but not running in the engine are named once, on a reserved line under the readout table
("Demodulator 3 is on in the gateway's settings but not running in the engine (it may have been restarted): Set it
again."); one the engine runs that was set before this gateway started says so in its own row only. The selected
demodulator's ENBW and settling time are a row of its form right after Time constant (s), "As set: ENBW 1.2345 Hz,
settles to 99 % in 0.46 s", or "As set: -" while it is off; the offset box and the Feedback box give the loop in one
wording ("Loop about 12.3 ms, crossover about 14 Hz."). While a frequency-response sweep owns the output, the
generator's diagram says so and its On boxes wait.

The engine's refusals name the setting at fault, for example "time constant must be above 0", "channel A not in the
input", "amplitude limits: 0 to 1 FS", "overlap out of range" or, for a source, "1 to 4 tones"; and since
framework_plan.md, Section 147.5, "time constant at most 10000 s", "mean longer than 2^26 frames" (a synchronous mean)
and "period: power of 2, 16 to 2^24" (a periodic noise's or a multitone's). A reply holds at most 31
characters (`CommandRecord.reply`, 32 bytes of the 256-byte record every client shares), so every reply is written to
fit; the full explanation goes to the engine's console. The owner decided to keep the field at 32 bytes rather than
change the shared record's layout. For the lock-in demodulators, the PLLs, the fast demodulators and the controller the
reason comes from a problem function that the setter itself uses (`lockin_demod_problem`, `lockin_pll_problem`,
`fast_problem`, `ctl_problem`), so that the check and its message cannot drift apart; the scope, spectrum,
cross-spectrum, burst and source refusals are split by cause. The gateway marks a failed reply "refused: " (tone,
sources, scope, spectrum, the lock-in's panels and its statistics request, "statistics: refused: …"), so that the pages
show it as a refusal whatever its words. "statistics: no lock-in" is no refusal: with no demodulator running the gateway
keeps the window for when one runs. The Lock-in page tells a refusal by that mark alone and shows a refused statistics
request on a reserved line under the statistics table.

The engine's console prints, under a command's own line, what was requested and what is allowed when the command is
refused, and what it adjusted when it accepted the command with a change: a value clipped to a limit (a tone or source
held at the level limit, the trigger position held to 0 to 1, a negative hysteresis, a statistics window held to 2 to
2^20 outputs) or replaced (a lock-in output rate moved to a divisor of the sample rate, a PLL default for an unset
value, the default duty). A refusal without its own detail prints the command's raw arguments.
`scripts_archive/engine_refusal_log_diagnostic.py` shows these lines for a few refused and clamped commands, with no
output stream.

On the main page, a trigger level or window edge is dragged on the scope only from within 8 px of its line. A level
outside the visible vertical range is drawn as a triangle at that edge of the plot with its value ("0.500 above"),
moved to the right of the trigger-time line when its label would cross it, and a press within 8 px of that marker
brings it to the pointer; a drag keeps the level within the visible range.

The plots of `plot.js` (main page, generator, FRA, meters) draw the y unit above the plot area at the axis, as the
lock-in page does, with a top margin of 18 px (20 px on the lock-in page), so that a wide top tick label such as "0.010"
cannot touch it.

Checks: `frontend/checks/header_check.js` (header.js in Node with stand-ins: the marked link, the indicators, the
clipping hold with the badges switched by their class, the Stop reply and its title cleared, a folding box kept, the
status line's rule for ok, warning and error with the page states and the lost connection; the lists' titles (the
selected text, a page's own title kept); from the markup of the twelve pages the same one-row outline with no element
hidden by the attribute, and the stylesheet's rules for the messages), `settings_check.js` (where the gear, the summary
and the recording's indicator go), `header_row_render_check.py` (in a headless Edge without an engine or a gateway, the
twelve pages at 1600, 1440 and 1280 px: one row, 36 px tall; a status message alone and then every message at once
leave the header's height, the links, the summary's right end, Clear, Settings, the output indicator and Stop output
unchanged within 0.5 px; with a status message alone the summary's text is whole and the status ends 12 px left of the
summary; with every message none lies over the links and the status keeps its room), `pages_header_check.py` (in a
browser against the engine and the gateway: the outline on every page, and with the longest status, both badges and a
Stop reply written at once the header's height, `main`'s top, Stop output, the output icon, the links, Settings, Clear
and the summary's right end unchanged within 0.5 px; the fonts drawn, Section 9), `page_logic_check.js` (the summaries
and the three readouts against known frames), `page_render_check.py` (the header, the readouts and a reload in a
browser) and `usability_interactions_check.py` (the interactions of usability review Sections 5 to 9 in a browser, with
the input only: Hold, a kept selection, the trigger level's step, the confirmation before an input reopening, Close and
a view setting across a reload, the level labels, Escape, the lock-in's Hold of its statistics and the controller in
degrees, the meters' Reset). The gate's dragging has been tried only by reading the code, for want of a measured impulse
in the checks.

### 8.4 Statistics the engine accumulates, and how each is reset

The user set this rule: every statistic the engine accumulates can be started again, and the page that shows it has a
control for that. Table 8.4 lists them as built. A reset is applied by the thread that owns the statistic, so that no
count is lost to a race between that thread and the command: the processing thread for the spectrum, meters and
lock-in, which also handles the commands, and for the streams' counters the capture thread at its next packet and the
render thread at its next block (code 66 asks them through a request number that each thread acknowledges).

The pages' status line says "running, with breaks in the input" (in the caution colour) while the input stream's
counters show a break: gap events, repeated or refused packets, and discontinuities and time mismatches beyond one of
each per stream session; the state's `status_detail` gives the counts ("3 gap events, 1 repeated packet"), which the
pages put in the status line's tooltip, and the main page's Engine panel lists the counters themselves. The first packet
of a session carries the driver's discontinuity flag in shared mode, and a stream's first time stamps may not yet agree
with its positions, so one of each per session is not a break.

The status says "input silent: every sample zero" (caution colour) when every channel of the running input has given
only exact zeros for 2 s, from the gateway's own reading of the newest quarter second of the input (the `levels` of the
state's `input`); `status_detail` names the likely causes for the platform: on Windows, microphone access switched off
for desktop programs (Settings, Privacy and security, Microphone), or a muted or disabled input; on Linux, a muted
capture switch or a disconnected input. Any non-zero sample clears it. A break in the input is said before it, and
the stream's own state before both. While it holds, the main page's empty scope, spectrum and spectrogram say "input
silent" rather than "no data" (ui_audit.md, REN-3).

The status says "running, runs of exact zeros in the input" (caution colour) while the gateway's count of the input's
runs of exact zeros (Section 34) is above zero; `status_detail` gives the count and the last run. The stream's own
state, a silent input and a break in the input are said before it, and the counters' reset of the input clears it.

*Table 8.4. The engine's accumulated statistics, their reset and the control on the pages.*

| Statistic | Kept by | Reset | Control |
|---|---|---|---|
| Spectrum average (linear, exponential, peak hold) and the cross-spectrum's averages | processing thread (Welch) | `spectrum` `action` `restart` (code 34, `SPECTRUM_CLEAR`); also a change of the spectrum's settings (code 33) | Main page, Spectrum panel: Restart |
| Meters: Leq, the largest Fast levels, peak, largest and smallest holds | processing thread (meters) | code 81, `meters` `action` `reset` | Meters page: Reset Leq and holds |
| Lock-in statistics: mean and standard deviation of $X$ and $Y$ over the window, of settled outputs only (impedance_plan.md, Section 9.4) | processing thread (lock-in bank) | code 65 with bit 0, `lockin` `stats` `reset` (Section 16.4); also a `set` | Lock-in page, strip chart: Clear (the window is the chart's time span) |
| Lock-in filters (their state, and so the settling) | processing thread | code 53, `lockin` `reset` | Lock-in page: Restart |
| Input stream counters: packets, clipped samples, gap events and frames, refused packets, discontinuities, time-stamp errors, silent packets, steps back, long gaps, repeats dropped, position corrections, the largest correction, packets dropped by the time rule | capture thread (ingest) | code 66 bit 0, `counters` `reset` `input`; the first repeat after it is reported again | Main page, Engine panel: Reset counters; Input panel: the × at the end of the clipped samples and the runs of exact zeros |
| Output stream counters: packets, underruns, frames skipped, clipped samples | render thread (output) | code 66 bit 1, `counters` `reset` `output`; the first clip after it is reported again | Generator page, output box: Reset counters |

Some figures are not reset because they are not accumulated statistics: the frames written, the sessions and the ring's
write count (positions, which readers and the offset's stream keys rely on); the measured sample rate, an estimate over
the stream's session that starts again with each session; a PLL's phase-error rms and time locked, which follow the loop
and start again when it is set (code 54); and the fast demodulators and the controller, which keep no statistics (the
controller's integral starts again with each `ctl_set`). The gateway's own count of the input frames its reader missed
(the readout's `missed_frames`) is not the engine's; an input counters reset that the engine accepts starts it again at
0 as well (`generator.cpp`, `counters_message`; `gen_check.cpp` part 5). The gateway's count of the input's runs of
exact zeros (Section 34.2) is its own as well, and the same reset sets it to 0 (`gen_check.cpp` part 7). The preview's
count of missed output frames is not reset. The engine's count of the input frames its live analysis lost (the
results header's `analysis_missed_frames`, the readout's `engine_missed_frames`) starts again at 0 with an input
counters reset too (framework_plan.md, Section 134.4).

### 8.5 The FRA and the lock-in beside the generator's sources

A measurement need not take the whole output: a frequency response measured on output 1 leaves output 2 free for a tone
or a noise source, and a tone that the lock-in references can play on one output while a source plays on another. The
generator page shows the frequency-response excitation and tones 2 to 4 as rows beside tone 1 and the eight sources,
wired to the outputs with the same crossing boxes; a signal may share an output with the excitation, with a warning,
since the response then contains it.

**One generator.** Every signal the engine plays is one source of the same generator (`engine/src/generator.cpp`): each
has a channel mask, and the render thread adds each into the channels of its mask before the level limit. The
excitation is such a source, in its own slot, `kFraSourceSlot` (number 8, after the user's sources 0 to 7), on the mask
of its outputs; nothing mutes the other sources while it plays. The lock-in plays nothing of its own: a demodulator's
reference is a generator tone, an internal oscillator (not played) or a PLL that follows an input, and its controllers
act on a generator tone. Tones 2 to 4 are the engine's tones 1 to 3, which the lock-in can reference and act on by
number; tone 1 (the engine's tone 0) is the main page's tone.

**Engine.**

1. `FRA_START` and `FRA_SWEEP_START` are no longer refused while tones or sources play, and `TONE_SET` and `SOURCE_SET`
   no longer while a measurement runs. Reopening the input or output during a measurement is still refused.
2. The excitation plays on a mask of outputs. The start commands' `iargs[1]` carries the mask in bits 32 to 63 and the
   output channel in bits 0 to 7; with a mask, the output channel is the mask's lowest output, whose rendered samples
   are the measurement's reference (the alignment pilot and, for a sweep, the generated stimulus). A mask of 0 keeps the
   old meaning: the one output channel. As a signed 64-bit value, a mask with output 32 is negative.
3. A measurement fails on the level limit only when its own outputs are held there: the output keeps a count of held
   samples per channel (`OutputCounters::clipped_channel`, the first 32 channels; `output_clipped_on(counters, mask)`)
   beside the stream's total, and the measurement compares the sum over its mask. Underruns still fail it, since they
   break every channel.

**Gateway.**

- `fra_out` in the state: `outputs` (the excitation's mask, bit $c$ = output $c+1$), `playing` (true while the
  measurement aligns or measures) and `shared` (per output number as text, the names of the signals that play there,
  "tone 1" to "tone 4" and "source 1" to "source 8"). The mask is one setting for every page: the message
  `{type: "fra_outputs", mask}` sets it (the generator page's crossings of the excitation's row, the FRA page's boxes),
  and an FRA start with `outputs` sets it too.
- The start's reply `fra_reply` carries `warning` when other signals play on the driven outputs, worded as the FRA
  page's note while the measurement plays: "Output 1 also plays the tone generator: the response contains it." Outputs
  that carry the same signals share one clause ("Outputs 1 and 2 also play Source 5 and Tone 2"), clauses are joined by
  "; " ("…; output 2 also plays Tone 3"), the signals go by the generator page's names for its rows ("tone 1" the tone
  generator, "tone 2" to "tone 4" Tone 2 to Tone 4, the inputs' pass-through slots input 1 and input 2, "source n"
  Source n), and "them" stands for more than one signal. The sweeper and the impedance page word their warnings the same
  way (Sections 26 and 13.1); `fra_out.shared` keeps the slots' own names, which the pages translate.
- `tones` in the state: tones 2 to 4 (`on`, `freq_hz`, `dbfs`, `channels`, `applied_dbfs`, `message`); the `tone`
  message with `index` 1 to 3 sets them (no lock to an FFT bin; that stays tone 1's). Every reset of the tone (Stop
  output, a reopened output, the gateway stopping) also resets them.

**Pages.** The generator page has thirteen rows: tone 1, the eight sources, tones 2 to 4 and "FRA stimulus". The
stimulus's On box shows whether the measurement plays and cannot be switched; its button opens the FRA page; its
crossings set the outputs. The excitation's row reads "Measuring" while the measurement plays (`fra_out.playing`) and
"Idle" otherwise. While it plays, the rows whose signals share an output with the excitation, and the excitation's own
row, are drawn in the caution colour, and no text of the FRA's is written under the diagram (the FRA page has it); when
no measurement plays the rows say nothing of the FRA. The other rows stay usable during a measurement. The FRA page has
a tick box per output ("Stimulus outputs", at least one ticked) and the shared outputs note under its message, worded by
`fra_out.playing` ("Output 1 also plays the tone generator: the response contains it." while playing, "…: a run's
response would contain it." before; the signals named by the generator page's names for its rows: the gateway's "tone 1"
as "the tone generator", "tone 2" to "tone 4" as "Tone 2" to "Tone 4", "source n" as "Source n"), with a link to the
generator page beside it; the note takes no room while there is nothing to say (Section 9's exception for the FRA
panel), shows its whole text when there is, and names the inputs'
pass-through rows "input 1" and "input 2" (the slots of `generator.inputs`), as the generator page does, rather than by
their source numbers.

**Limits.** A signal on another output can still reach the response input through the room (speakers to a microphone)
or through crosstalk, which no rule in the engine sees; the coherence of a two-channel measurement shows it, a
single-channel one does not. The level limit applies to each channel's sum, so signals sharing the excitation's outputs
leave it less room before clipping. A tone that follows a PLL's frequency would be new in the render thread and is not
built.

**Checks.** `engine/diagnostics/core_checks.cpp` (held samples counted per channel: a burst beyond the
limit on output 2 is counted there and not on output 1, and the channels add up to the stream's count);
`frontend/checks/fra_outputs_check.py` (the gateway without the engine: the shared outputs, the warning, the state row,
the packed output argument, tones 2 to 4); `generator_page_check.js` (the thirteen rows, the excitation's row and its
crossings, the warnings, tones 2 to 4 by number); `frontend/checks/fra_parallel_check.py`, live: a stepped response on
output 1 while output 2 is held at the level limit and a second tone starts during the measurement. Two runs completed;
a third failed on gaps in the input (the input stream's time rule dropped packets from the start, before any tone), and
the same measurement with nothing else playing (`--alone`) completed.

### 8.6 Phase-coherent sources

Two signals of the same or of harmonically related frequencies have a defined relative phase only if their phases are
counted from one time origin. That relation is what a quadrature drive needs (a sine on output 1 and the same sine
shifted by 90° on output 2), as does a fundamental with a harmonic at a chosen phase, or a balanced pair at 180°, and
it lets a source be stopped and started again at the same phase. The generator counts the phase of every tone, wave
and natively played table of the user's from output frame 0 of the output stream's session.

**Before, the phase was counted from each source's own start**: a tone or a wave held its phase at its first frame,
the frame at which the render thread applied the command, so two tones of one frequency started at different moments
differed by $2\pi f\,\Delta n_\mathrm{start}/f_s$, which depended on when the commands arrived; tones started at phase
0 and kept their phase continuous on a change of frequency; tables read sample $(n - n_\mathrm{start}) \bmod L$.

**Now.** A source's phase $\varphi$ is its phase at output frame 0: at frame $n$ its phase is $\varphi + 2\pi f n/f_s$
whenever it was started (64-bit: $\mathrm{phase0} = \varphi + n_\mathrm{start}\,\mathrm{step}$, wrapping;
`count_from_origin` in `engine/src/gen_commands.cpp`). Then:

1. Sources of one frequency keep the relative phase $\varphi_1 - \varphi_2$ exactly, since they have the same 64-bit
   step. For a harmonic $k f$ the step is rounded once and differs from $k$ times the fundamental's by at most $k/2$ in
   $2^{64}$ per frame, a drift below $10^{-10}$ cycle per day at 48 kHz.
2. A source stopped and started again returns to the same phase relation.
3. A change of phase or of frequency of a tone by command cross-fades (two raised-cosine ramps) into the tone at its
   phase from the origin, so it keeps its relation to the others and is heard as a short blend, not a click. A change
   of level or outputs keeps the tone's phase exactly, as before. The lock-in's controller, acting on a tone's frequency
   or phase, still retunes it continuously, as a control loop needs; that tone then follows the controller until it is
   set again.
4. Tables played natively (multitone, periodic noise, maximum-length sequences) read sample $n \bmod L$ (the source's
   `coherent` flag), so they are aligned to the frame count, and a table of $L$ frames sits on the bins of an FFT of
   $L$ frames counted from frame 0.

It applies to tones 1 to 4, square, triangle and sawtooth waves, and natively played tables; not to noise, DC, sweeps
(their phase law is counted from their start) or the frequency-response excitation, which keeps its own reference.
The origin is the output stream's frame 0, so it starts again when the output is reopened.

**Interfaces.** `TONE_SET` `args[2]`: the tone's phase at output frame 0, in radians (0 from older clients). The `tone`
message's `phase_deg` (tone 1 and tones 2 to 4; absent: kept) and the state's tones carry it in degrees; a wave
source's `phase_deg` (`SOURCE_SET` `args[7]`) has the same meaning now. On the generator page the tone dialog has
"Phase (degrees)", the source dialog's wave phase is "Phase (degrees)", and a row whose phase is not 0 shows it
("Sine, 1 kHz, −20.0 dBFS, 90°"); the relative phase of two rows is the difference of their fields. A per-output shift
of one signal is two sources of the same frequency on different outputs.

**Checks.** `engine/diagnostics/command_checks.cpp` (two tones of one frequency started 3360 frames
apart keep a quarter cycle exactly, also 48 million frames later; a restarted tone, a phase change to 180° and a retune
land on their phases from the origin; two copies of one multitone table and of one square wave started apart agree
sample by sample); `frontend/checks/fra_outputs_check.py` (the gateway sends the phase in radians, and keeps it when a
message has none); `generator_page_check.js` (a tone's row shows its phase; the tone dialog sends it); and
`frontend/checks/phase_coherence_check.py`, live: tones at 1 kHz on outputs 1 and 2 started 0.37 s apart at 0° and 90°,
measured in the output ring against the frame count, came out at 0.000° and 90.000° (within $2 \times 10^{-10}$ degree),
and kept 180° after a phase change and after a restart.

### 8.7 The FFT length and window, chosen in a dialog

The user asked that the FFT length be chosen where its consequences can be seen: a list of lengths alone says nothing
about the spectrum's resolution, and the same length gives a different resolution at another sample rate. The three
spectra that take a length, the main page's spectrum and spectrogram and the Generator page's preview of the output,
therefore open one dialog, `fft-dialog`, that lists every length the spectrum offers with what it gives at the stream's
sample rate. The user chose the columns, the window in the dialog beside the lengths, and that a click on a row applies
its length. The dialog is not modal (opened with `show()`), so the plots stay in use while it is open and a length can
be tried and compared with the next one; Close and Escape shut it. The code is `frontend/web/fftdialog.js`, used by both
pages.

**The settings' store stays the pages' own lists.** Each page keeps its `<select>` elements for the length and the
window, now hidden: `nfft` and `window` (spectrum), `sg-nfft` and `sg-window` (spectrogram), `pv-nfft` and `pv-window`
(Generator preview). The gateway's state is followed into them as before, and the messages sent are unchanged (Sections
8 and 8.1). In their place each panel shows two buttons, the length ("8192 points") and the window ("Flat top, HFT144D"),
with a line under them giving the bin spacing and the noise bandwidth at the current rate ("bin 5.859 Hz · ENBW
26.59 Hz"):
`nfft-pick`, `window-pick` and `spec-res` on the Spectrum panel; `sg-nfft-pick`, `sg-window-pick` and `sg-res` on the
Spectrogram panel; `pv-nfft-pick`, `pv-window-pick` and `pv-res` on the Generator page's preview. The line keeps its
height while it is empty (no stream yet), so that nothing below it moves. Either button opens the dialog for its panel.

The dialog is opened with a target, `FftDialog.open(target, button)`, where the target names the two hidden lists, a
title, the stream whose rate applies, the overlap, and a `changed(select)` function. A row's click or the dialog's
window list sets the hidden list's value and calls `changed`, which sends the settings exactly as the lists' change
events did (`sendSpectrum`, `sendSpectrogram`, or the preview's `sendPreview`) and updates the buttons. The dialog stays
open after a click, with the row of the applied length marked (in the accent colour, and `aria-current`), and follows a
change made elsewhere: the page calls `FftDialog.refresh()` whenever the state, the rate or the overlap changes.

**The dialog's markup**, the same in `index.html` and `generator.html`: the title `fft-title`, with an information icon
`fft-about-i` whose bubble `fft-about` explains each column; the window list `fft-window`, filled from the target's own
window list so that the two pages' orders are kept; a line `fft-basis` that states what the numbers rest on, "At 48000
Hz (input); Flat top, HFT144D, ENBW 4.54 bins; overlap 50 %." (for the preview "(output)" and "overlap 50 % (fixed)"), or "No input stream
yet: the frequencies and times follow once it runs." while the rate is unknown; the table `fft-table`; and `fft-close`.

**The table** has one row per length the panel offers: 1024 to 524288 points for the spectrum (524288 is the engine's
largest, `kMaxNfft`), 16 to 1048576 for the spectrogram, 1024 to 65536 for the preview. Its columns are given in Table
8.7, with $N$ the length in points, $f_s$ the sample rate of the stream the spectrum is taken from (the input for the
spectrum and the spectrogram, the output for the preview), $E$ the window's equivalent noise bandwidth in bins and $o$
the overlap as a fraction. The length is a button in its cell, so that the keyboard reaches each row; the current row's
button takes the focus when the dialog opens (not the information icon, which would open its bubble). A cell is "–"
while the rate is not known.

*Table 8.7. The FFT dialog's columns, at $f_s = 48000$ Hz with 8192 points, HFT144D and 50 % overlap as the
example.*

| Column | Quantity | Formula | Example |
|---|---|---|---|
| Points | the FFT length | $N$ | 8192 |
| Bin | the spacing of the spectrum's points | $\Delta f = f_s / N$ | 5.859 Hz |
| ENBW | the equivalent noise bandwidth, the width a noise density is read in | $B_\mathrm{EN} = E \, f_s / N$ | 26.59 Hz |
| Segment | the stretch of signal one FFT takes | $T = N / f_s$ | 171 ms |
| New frame every (spectrum, preview), New row every (spectrogram) | how often a new FFT comes | $\mathrm{round}\!\left(N (1 - o)\right) / f_s$ | 85.3 ms |

The window's noise bandwidth in bins is computed from the engine's coefficients $w_k$ (`engine/src/spectrum.cpp`) as
$E = N \sum_k w_k^2 / \left(\sum_k w_k\right)^2$, and is the same for every length to the digits shown: Rectangular
1.000, Hann 1.500, Blackman-Harris, 4 terms 2.004, Blackman-Harris, 7 terms 2.632, Flat top, SciPy 3.770, Flat top,
HFT90D 3.883, Flat top, HFT116D 4.219, Flat top, HFT144D 4.539, Albrecht minimum sidelobe, 7 terms 2.630
(`FftDialog.ENBW_BINS`, which keeps them to 16 digits, from framework_plan.md, Eq. (249)). The example's ENBW is
$4.5386 \times 48000/8192 = 4.5386 \times 5.8594 = 26.59$ Hz.
The hop $\mathrm{round}(N(1 - o))$ is the engine's own (at least 1 sample); the preview's overlap is fixed at 0.5 in the
gateway (`gateway/src/preview.cpp`, `monitor_configure`), so its dialog says "(fixed)" and offers no overlap.
Frequencies are shown with four significant digits in Hz or kHz and times with three, using the time prefix for the
interval.

**Placement.** The dialog is placed beside the panel of the button it was opened from and kept inside the window, so
that the panel's own settings stay in view: for the main page's side panel, to the left of the panel, over the plots
(the target's `place` is "left"), its top 40 px above the button; for the Generator page's preview, whose settings span
the panel's width, above the whole panel, over the plot (`place` "above"), its right edge at the button's.

**The headings and summaries carry the same figures.** The spectrum's right margin (`spec-info`, Section 9.2) gives
"points" over 8192 and "ENBW" over 22.09 Hz, with "8192 points · bin 5.859 Hz · ENBW 22.09 Hz" as its title, and with
the RTA on "bands" over "1/3 octave" and "points" over 8192, titled "1/3 octave bands · 8192 points, bin 5.859 Hz";
the spectrogram's heading (`sgram-info`), at its defaults of 2048 points, Hann and 75 % overlap, "channel 1, 2048
points · bin 23.44 Hz · ENBW 35.16 Hz, a row every 10.7 ms, 10.0 s shown"; the preview's
spectrum heading (`pf-info`), with its default window of 7 Blackman-Harris terms, "8192 points · bin 5.859 Hz · ENBW
15.42 Hz, 12 FFT frames averaged". The main page's
collapsed-panel summaries add the ENBW ("8192 points · Flat top, HFT144D · ENBW 26.59 Hz"), and so does the Generator page's
preview summary ("FFT 8192 points, Blackman-Harris, 7 terms, ENBW 15.42 Hz", at the preview's default window). The headings take the length and bin spacing from the
engine's state, so that they describe the spectrum on the plot; the buttons and the dialog describe the settings.

**Checks.** `frontend/checks/page_logic_check.js`, part "FFT length and window", at 48000 Hz: the buttons read the
length and the window, and the lines under them, the spectrum's margin (the bin in its title) and the folded box's
summary give the bin and the ENBW (5.859 Hz and 22.09 Hz for 8192 points with SciPy's flat top, 26.59 Hz with
HFT144D; 23.44 Hz and 35.16 Hz for the spectrogram's 2048 points with Hann); a length button opens the dialog, not
as a modal one; the spectrum's table has ten rows, 1024 to
524288 points, and its 262144 row reads bin 0.1831 Hz, ENBW 0.6904 Hz, segment 5.46 s and a new frame every 2.73 s;
the basis line names the input's rate and the overlap; a clicked row sends the spectrum's settings with its length and
the button follows; the dialog's window list sends the window (65536 points with Hann: bin 0.7324 Hz, ENBW 1.099 Hz);
the spectrogram's button retargets the open dialog (17 rows, 16 to 1048576, "New row every", the 2048 row current with
a row every 10.7 ms at 75 % overlap), and a clicked row sends the spectrogram's settings; Escape shuts the dialog. The
expected values are computed in the check from the formulas of Table 8.7, not taken from the page.
`frontend/checks/generator_page_check.js` does the same for the preview: the buttons and the line under them, the
preview's summary with the ENBW ("FFT 8192 points, Blackman-Harris, 7 terms, ENBW 15.42 Hz") and the spectrum's heading
with points, bin and ENBW; seven rows, 1024 to 65536, the 8192 row marked, the 65536 row at bin 0.7324 Hz, ENBW
1.928 Hz, segment 1.37 s and a new frame every 683 ms; the basis line with the output's rate and the fixed overlap; a
clicked row sends the preview's settings with 16384 points and the dialog stays open with the new row marked; the window
list sends Hann (bin 2.930 Hz, ENBW 4.395 Hz); Close shuts the dialog.

### 8.8 A frequency or a level stepped digit by digit

The user asked for a way to set a frequency as with the knob of a bench instrument: a button beside the plain field
opens a dialog in which one digit is chosen and stepped with + and −. The user then asked for the same on levels, in
full scale or in a calibrated unit. The user's choices: a step of a lock-in demodulator's fixed oscillator retunes it
live, the phase going on and the filter keeping its state (Section 16.8); the knob also on the generator's tone
frequencies; digits down to 1 mHz for a frequency; the arrow keys and the mouse wheel as well as the buttons; no
frequency ramp (a step is a jump of the frequency, Section 16.8; a tone keeps its cross-fade, Section 8.6); for levels,
the tones and the sources, to 0.01 dB in a unit of dB and 1 µV in volts, with no guard on large upward steps (the
field's largest value and the generator's own level limit still hold); and on every level knob a switch between the
level's dB unit and its absolute unit, a full-scale level shown as $10^{L/20}$ of the field's own quantity in FS, to
$10^{-6}$ FS. The code is `frontend/web/knob.js`, used by the
main page, the Generator page and the Lock-in page.

**The dialog** is not modal (opened with `show()`), so the page stays in use while it is open; Close and Escape shut it.
Its markup, the same on the three pages: `knob-dialog`, the title `knob-title` with an information icon `knob-about-i`
whose bubble `knob-about` explains the controls; the digits `knob-digits` and the unit `knob-unit` beside them; the
buttons `knob-minus` and `knob-plus` with the chosen digit's step between them, `knob-step` ("Step 100 mHz", "Step
0.01 dBV", "Step 1 µV"); the line `knob-note`, which says what a step does now ("Each step retunes the demodulator at
once.", "Not applied: press Set demodulator.", "The tone is off: Start tone plays this frequency.") or that the value
stopped at a bound ("At the largest value, 23999.999 Hz."), in room of its own two lines high so that nothing below it
moves; and `knob-close`. The button beside a field (class `knob-open`, "±") shares the field's cell of the form
(`span.knob-field`) and is hidden with the field when the page hides it (a source kind without a level, volts not
chosen).

**The digits.** With $d$ the number of decimals (3 for a frequency, 2 for dB, 6 for volts), the field's value $v$ is
held as the whole number $N = \mathrm{round}(v \cdot 10^d)$, kept within $\lceil v_\mathrm{min} 10^d \rceil$ and
$\lfloor v_\mathrm{max} 10^d \rfloor$. The dialog shows as many digits above the point as the bound of larger
magnitude has, grouped by three, the leading zeros grey, and before them a sign where the range reaches below 0 (a
minus, a plus, or a figure space at 0). A step of the digit of $10^p$ adds $\pm 10^{p+d}$ to $N$, so that it carries
into the digits above; a step past a bound stops at the bound and says so, except for a phase, which goes round:
its whole number is taken into $(N_\mathrm{min}, N_\mathrm{max}]$ by whole turns of $N_\mathrm{max} - N_\mathrm{min}$, so that 180.001° reads −179.999° (`wrap` in the target; the step's text is written "Step 1°", without a space). A digit is chosen by a click, by the arrow
keys Left and Right, or by the wheel over it; + and −, the arrow keys Up and Down and the wheel (up raises) step it.
Each step writes the field with $d$ decimals and calls the page's `apply`, which does what a typed change of the field
does (Table 8.8). A value between the grid's points is first taken to the nearest one: a step of 1 mHz from 1000.0004
Hz gives 1000.001 Hz, and a step of $10^{-6}$ FS from −29.99 dBFS (0.0316592 FS) gives 0.031660 FS. The dialog starts on the units digit ($p = 0$) for each field and keeps the digit chosen while it
stays on that field.

**Sending.** The messages of a run of steps go out at most one per 50 ms: the first at once, then the latest value
when the 50 ms are up, so that the last value is always sent (`Knob.throttle`). A field the knob stepped is left alone
by the page's following of the state for 1.5 s after the last step (`Knob.holds`, in each page's `follow` and the
Generator page's `followField`), so that a state message sent before the gateway had the step does not put the old
value back; after that the field follows the state again, and a value set elsewhere comes into the field and into the
open dialog (`Knob.refresh` at each state message).

*Table 8.8. The fields with a knob, their unit, finest digit and range, and what a step does.*

| Page and field | Button | Unit | Finest digit | Range | A step |
|---|---|---|---|---|---|
| Lock-in: a demodulator's Frequency (`li-freq`) | `li-freq-knob` | Hz | 1 mHz | 0.001 Hz to the last millihertz below $f_s/(2h)$, $f_s$ the input's rate, $h$ the form's harmonic | `retune` (Section 16.8) when the demodulator is on, on a fixed oscillator, set by this gateway and with no other change of its form waiting; otherwise the field waits for Set demodulator, marked as edited |
| Lock-in: a fast demodulator's Frequency (`li-f-freq`) | `li-f-freq-knob` | Hz | 1 mHz | the same with its harmonic | `fast_retune` likewise; otherwise the field waits for Set fast demodulator |
| Lock-in: a demodulator's Phase offset (`li-phase`) | `li-phase-knob` | ° | 0.001° | −180° to 180°, going round at the bounds | `phase` (Section 16.9) when the demodulator is on, set by this gateway and with no other change of its form waiting; otherwise the field waits for Set demodulator, marked as edited |
| Lock-in: a fast demodulator's Phase offset (`li-f-phase`) | `li-f-phase-knob` | ° | 0.001° | the same | `fast_phase` likewise; otherwise the field waits for Set fast demodulator |
| Lock-in: a PLL's start frequency (`li-pf`) | `li-pf-knob` | Hz | 1 mHz | 0 (the PLL finds it) to the last millihertz below $f_s/2$ | the field waits for Start PLL |
| Main page: the tone generator's Frequency (`freq`) | `freq-knob` | Hz | 1 mHz | 1 Hz to the last millihertz below half the output's rate | a playing tone: the tone message (a cross-fade, Section 8.6); a tone that is off: kept for Start tone, marked as edited |
| Main page: the tone generator's Peak level (`level`) | `level-knob` | dBFS | 0.01 dB | −160 to 0 dBFS | the same |
| Generator page: the tone dialog's Frequency (`t-freq`) | `t-freq-knob` | Hz | 1 mHz | as on the main page | the tone's settings sent, as a change of the field sends them |
| Generator page: the tone dialog's level (`t-level`) | `t-level-knob` | the label's: dBFS, dBV or dBu | 0.01 dB | 160 dB below the field's largest value to it | the tone's settings sent; the field in volts written from it |
| Generator page: the tone dialog's level in volts (`t-volts`) | `t-volts-knob` | V rms | 1 µV | 1 µV to the field's largest value | the tone's settings sent; the dB field written from it, the volts field kept as stepped |
| Generator page: the source dialog's level (`d-level`) | `d-level-knob` | the label's | 0.01 dB | as `t-level` | the source's settings sent when the dialog's fields are valid (a source that plays cross-fades; one that does not keeps them for its start); the field in volts and the rms below them written |
| Generator page: the source dialog's level in volts (`d-volts`) | `d-volts-knob` | the label's: V rms, V (peak) or V (peak to peak) | 1 µV | as `t-volts` | as `d-level`; the dB field written from it |

A level stepped in volts writes only the dB field beside it: the conversion that a typed value in volts takes
(`levelFromVolts`) writes the volts field again with four significant figures, which would undo a step of 1 µV. A tone
locked to a bin of the main page's spectrum plays the centre of the bin nearest the frequency stepped, as it does for a
typed one; the field holds the frequency asked for.

**The other form of a level.** For a level the dialog shows a Unit list (`knob-form`) in place of the unit's text
(hidden for a frequency): a field in dB offers its absolute form, FS for dBFS ($x = 10^{L/20}$, the same quantity as
the field: a peak where the label says peak) and V rms for dBV and dBu ($x = r\,10^{L/20}$ with $r = 1$ V, and
$r = \sqrt{0.6} = 0.7746$ V for 0 dBu), stepped to $10^{-6}$ FS or 1 µV; a field in volts offers dBV
($L = 20\log_{10}(x/1\,\mathrm{V})$ of the field's quantity), stepped to 0.01 dB. In the other form a step writes the
field in its own unit with digits enough to hold it: a dB field as $L = 20\log_{10}(x/r)$ to six decimals (a step of
$10^{-6}$ FS at 0.1 FS is $8.7 \times 10^{-5}$ dB, which two decimals would lose), a field in volts as
$x = 10^{L/20}$ V to nine. The form chosen is kept for each field while the page is open; the digit chosen first is
0.001 FS or 1 mV in the absolute form and 1 dB in dBV. The level fields take any value (`step="any"`, 0.5 before): with
a step of 0.5 a browser counts −19.99 as invalid, and the pages' field checks (`checkValidity`) would refuse what the
knob writes; their spin arrows now move by 1 dB.

**Placement.** The dialog opens to the left of the panel (or dialog) that holds the field, its top 40 px above the
button, inside the window; where there is no room on the left (the Generator page's tone and source dialogs at the
window's left edge), to its right.

**Checks.** `frontend/checks/lockin_units_check.js`, part "the frequency knob", the Lock-in page run whole with the
check's own clock and timers: the dialog opened non-modally; at 48 kHz the digits "01000.000", "Step 1 Hz" and the line
saying a step retunes at once; + writing 1001.000 and sending `retune` for demodulator 1 at once, the field not marked;
two more steps within 50 ms sending nothing until the 50 ms are up, then 1003 once; a digit chosen by a click, by the
wheel (up three times: 1003.003 sent; down over the 10 mHz digit: chosen and stepped) and by ArrowLeft, ArrowUp and
ArrowDown stepping it; a state that has not caught up leaving the field alone, and the field and the dialog following
the state after 1.5 s; the 10 kHz digit stopping at 23999.999 Hz and saying so; with another change of the form
waiting, nothing sent, the field marked, "not applied: press Set demodulator" on the panel and in the dialog; the button
disabled with its field for a PLL reference; the fast demodulator's `fast_retune`; the PLL's start frequency waiting for
Start PLL; Close. `page_logic_check.js`: the tone generator's frequency and level, off (kept, marked, nothing sent) and
playing (the tone message with 1001.1 Hz, with −18 dBFS), the level's sign and digits ("−020.00"), its bounds −160 and
0 dBFS (shown with a blank sign) and their notes, and its Unit list: dBFS and FS, 0 dBFS as 1.000000 and −20 dBFS as
0.100000 FS, a step of $10^{-6}$ FS written to the dBFS field as $20\log_{10}(0.100001)$ to six decimals and sent to
$1.4 \times 10^{-7}$ dB, and back in dBFS. `generator_page_check.js`: the tone dialog's frequency (the tone's
settings with 1001 Hz); source 3's level in dBFS (sent with −19 dB); with output 1 calibrated ($K = 2$ V/FS), the tone's
level in dBV stepped by 1 dB and sent as that less $20\log_{10}(2/\sqrt{2}) = 3.0103$ dB, and its field in V rms stepped
by 1 µV, kept to the microvolt and sent as $20\log_{10}\!\left(V/(K/\sqrt{2})\right)$ dBFS to $10^{-9}$ dB; the dBV
field's Unit list offering V rms, a step of 1 mV there sent as $20\log_{10}V - 3.0103$ dBFS, and the volts field's
offering dBV. `lockin_units_check.js`: no Unit list for a frequency. The
screenshots of `scripts_archive/knob/knob_shots.py` (pages served as files, no gateway, no engine) were looked at by eye.
Live, in `frontend/checks/retune_live_check.py` (Section 16.8): the Lock-in page's knob in a headless Edge, three quick
presses giving the last value; the main page's tone level stepped by 0.01 dB, accepted by the browser's own field
check and played at −29.99 dBFS, and by $10^{-6}$ FS in its absolute form, played at
$20\log_{10}(0.031659 + 10^{-6})$ dBFS to $2 \times 10^{-7}$ dB.

### 8.9 Where the page is opened

The page is meant to be opened from other computers and phones as well as from the computer that runs the program, so
the gateway offers it on the network unless told not to.

- **Every network interface by default.** The gateway listens on `0.0.0.0`, on Windows and Linux alike, so another
  computer or a phone opens the page at this computer's network address with no option given. `--local-only`, the same
  as `--host 127.0.0.1`, keeps the page to this computer, and `--host ADDRESS` listens on one address. The setting is a
  command-line option only, kept for no later run, as the user decided. The launcher (`soundcardlab --local-only`),
  `start.sh --local-only` and `start.ps1 -LocalOnly` pass it on.
- **No password.** Every device on the networks this computer is on can open the pages and control the instrument,
  what it plays included. On a network that is not trusted, start with `--local-only` and reach the page from another
  computer through an SSH tunnel (`ssh -L 8765:127.0.0.1:8765 <user>@<machine>`, then `http://127.0.0.1:8765/` there).
- **The addresses printed at start.** Once it listens, the gateway prints `open http://127.0.0.1:PORT/ on this
  computer`, then `on the network:` followed by one address for each of this computer's IPv4 addresses, and a line that
  names the missing password and `--local-only`. The addresses are those of the interfaces that are up, without the
  loopback (127.0.0.0/8) and the link-local addresses (169.254.0.0/16) a computer gives itself when no network assigns
  one; Windows lists them with `GetAdaptersAddresses`, Linux with `getifaddrs` (`gateway/src/net_addresses.cpp`). With
  `--local-only` the gateway prints `open http://127.0.0.1:PORT/ (this computer only)`, and with one address the page's
  address on it. `gateway/checks/net_addresses_check.cpp` checks these lines and that the list holds no loopback,
  link-local or repeated address. With IPv6 on every interface (`--ipv6` or `--host ::`) the list goes on with this
  computer's global (2000::/3) and unique-local (fc00::/7) IPv6 addresses, in brackets: `http://[2001:db8::5]:8765/`.
  It leaves out the loopback `::1`, the link-local `fe80::` addresses, the temporary addresses that change daily
  (RFC 4941) and those that are deprecated or not yet usable. Linux reads them from `/proc/net/if_inet6`, whose flags
  mark the temporary, deprecated and tentative ones (`getifaddrs` gives no flags), and keeps those on interfaces
  `getifaddrs` lists as up; Windows lists them with `GetAdaptersAddresses`, leaving out tunnels (Teredo, 6to4), the
  addresses not in the preferred state and those it marks with a random suffix, its temporary ones. With
  `--local-only --ipv6` the gateway prints `open http://127.0.0.1:PORT/ or http://[::1]:PORT/ (this computer only)`,
  and with an IPv6 address in `--host` that address in brackets.
- **Announced on the network by mDNS.** Once it listens on the network, the gateway registers the pages' service,
  `_http._tcp` on its port with the TXT entries `txtvers=1` and `path=/`, with the system's own mDNS responder: the
  DNS Client on Windows (`DnsServiceRegister`) and Avahi on Linux (`libavahi-client`), each loaded when the gateway
  starts (`gateway/src/announce.h`; framework_plan.md, Section 112). The service's name is `soundcardlab on HOST`, HOST
  being the computer's own host name, cut to 63 bytes of UTF-8; `--mdns-name NAME` gives another, of at most 63
  bytes without control characters, dots or backslashes, and a name refused ends the gateway with exit code 2 and
  the reason. The responder answers for the computer's own name, so `http://HOST.local:PORT/` opens the page wherever
  names ending in `.local` resolve, and service browsers list the program. On by default; `--no-mdns` switches it
  off, and a gateway on this computer only (`--local-only`, `127.0.0.1`, `localhost`, `::1`) is not announced. With
  `--host` and one address the service is announced on that address's interface alone. Every outcome is a console
  line that begins with `mDNS:`: `mDNS: announcing "NAME" (_http._tcp, port PORT) through Avahi, so that
  http://HOST.local:PORT/ opens the page` (on Windows, through Windows's DNS Client) at once; then `mDNS: "NAME" is
  announced on the network`, or `mDNS: "NAME" is taken on the network; announced as "OTHER"` when another device
  or gateway holds the name and the responder gives the next one, or `mDNS: not announced: REASON`, which names the
  missing part and its fix (Avahi not installed or not running, a gateway built without Avahi's headers, a Windows
  without `DnsServiceRegister`). On Linux a gateway started before `avahi-daemon` says so and announces itself once
  the daemon runs. When the gateway ends it withdraws the service, and the responder sends its goodbye; a gateway
  that is killed loses its registration with its process (Windows) or its D-Bus connection (Linux). The launcher
  (`soundcardlab --no-mdns`, `--mdns-name NAME`), `start.ps1 -NoMdns -MdnsName NAME` and `start.sh --no-mdns
  --mdns-name NAME` pass the options on. `gateway/checks/announce_check.cpp` checks the names, the cases and the lines;
  `frontend/checks/mdns_live_check.py` finds a running gateway by mDNS queries as another computer would. A gateway
  built with `-DSCM_MDNS=OFF`, or on Linux without Avahi's headers, announces nothing and says so at its start.
- **IPv6 only when asked.** Without an option the gateway listens on IPv4 alone, as it always did; IPv6 is opt-in, as
  the user decided. `--ipv6` adds it to the choice above: on every interface one socket takes IPv6 and IPv4 alike
  (CivetWeb's `+PORT`, with `IPV6_V6ONLY` off), and with `--local-only` the gateway listens on `::1` beside
  `127.0.0.1`, a socket for each. `--host` also takes an IPv6 address, with or without brackets: `::` (or `[::]`) is
  every interface on both families, as `--ipv6` is, and any other IPv6 address, `::1` or one of this computer's, is
  listened on over IPv6 alone. `--ipv6` with the address of one interface (an IPv4 address other than 127.0.0.1) is
  refused, since there is no IPv6 counterpart to add; so is a host with a comma or a space, which CivetWeb would read
  as a list. One header, `gateway/src/listen_address.h`, turns the two options into CivetWeb's listening addresses and
  into the page's address on this computer (`http://[::1]:PORT/` for `--host ::1`, `http://127.0.0.1:PORT/` for every
  interface), for the gateway and the launcher alike; CivetWeb is built with `USE_IPV6` for it
  (`gateway/CMakeLists.txt`). The launcher (`soundcardlab --ipv6`), `start.sh --ipv6` and `start.ps1 -IPv6` pass the
  option on. When the gateway cannot listen it ends with CivetWeb's own reason, such as an address this computer does
  not have, and with IPv6 asked for it adds that IPv6 needs the address on this computer and IPv6 switched on. A
  link-local address (`fe80::`) can be listened on with `--host`, but Chromium-based browsers, Edge and Chrome among
  them, take no zone index in a page's address, so the page is not opened there.
- **Firewalls.** On Windows, the first start of a gateway program at a new path makes Windows's firewall ask whether to
  let it through; the page on this computer works either way. On Linux a firewall such as ufw or firewalld may need
  the port opened. The checks start the gateway and the package's launcher with `--local-only`, so a run of the checks
  asks nothing (`frontend/checks/gateway_cmd.py`, `packaging/package_check_windows.py`, `package_check_linux.py`).

### 8.10 The preview triggered on the generator's phase

The preview's level trigger looks for a crossing on one output; with that output switched off, silent or missing, it
finds none and the trace runs free. The generator knows the phase of what it plays, so the preview can trigger on it
instead, whatever the outputs carry. The level trigger stays, as a choice of its own and as the fallback, for what has
no generator phase: a pass-through or loopback of an input, noise, a sweep.

**The choices.** The preview's Trigger list offers "Free running"; "Output N, rising edge" for each output channel (the
level trigger, as before); "Tone k, phase" for the tones 1 to 4; "Source n, phase" for each source row of the
generator page whose source keeps a phase, a sine or a waveform (square, triangle, sawtooth); and, for each row's own
modulating oscillator (Section 42.1), "Source n, AM modulator's phase" or "Source n, FM modulator's phase" (PM
for a phase modulation), 0 degrees being the oscillator's rising zero crossing, a square's rising edge. With a phase choice the
field "Trigger phase (degrees)" sets the phase at t = 0: 0 is a sine's rising zero crossing and a waveform's start of
cycle. The phase choices are offered whether or not the tone or source plays; one that does not play falls back.

**The preview's settings.** The `preview` message (Section 8, the message table) takes `trigger`: `free`, `auto` (the
level trigger) or `generator`; with `generator`, `gen_ref` (`tone`, `source` or `mod`), `gen_number` (0 to 3 for a
tone, 0 to 7 for a source slot, the row from 0 to 11 for a modulator), `gen_part` (a modulator's part: 0 the
amplitude part, 1 the angle part; 0 at first) and `gen_phase_deg` (0 to 360). `channel` and `level` keep their
meaning and are the fallback's. The page sends `gen_part` only with `mod`.

**The phase reference (code 77).** `GEN_REFERENCE` with `iargs[0]` 0 for a tone or 1 for a source slot and `iargs[1]`
its number returns the output index $n_0$ at which the phase $\phi_0$ holds (`results[0]`), $\phi_0$ in 1/2^64 of a
cycle as its high and low 32 bits (`results[1]`, `results[2]`), and the phase step $s$ per frame (`results[3]`, a
double). It refuses with result code 3 ("no phase: not playing") a tone that does not play and a slot that is empty or
holds a source without a phase. The render thread publishes the sources' references after every batch of commands, as
it does the tones' (`gen_commands.h`). For a modulator the gateway asks with `iargs[0]` 3, `iargs[1]` the row and
`iargs[2]` the part (Section 42.2); the engine refuses with code 3 a part that is off or not an own oscillator, and
the fallback's note reads "The AM modulator of source 3 is not the row's own oscillator, or is off: level trigger
on output 1."

**The trigger times.** The preview reads the output stream, whose frame indices are the generator's, so the trigger
times are those of the engine's generator trigger with no output-to-input offset (`trig_generator_next`,
`trigger.cpp`): for the chosen phase $\phi$ (in 1/2^64 of a cycle),

$$t_m = n_0 + \frac{(\phi - \phi_0) \bmod 2^{64}}{s} + m \frac{2^{64}}{s}, \qquad m \in \mathbb{Z}.$$

The preview's scope takes the newest $t_m$ with its pre-trigger frames and a full span after it in the stream, starts
the trace at $\lfloor t_m \rfloor + 1 - P$ and gives it $x_0$ to the fraction of a frame, as the level trigger does. No
sample is examined. The gateway asks code 77 when the preview's trigger choice changes, after it sends a tone or source
command or a modulation (Section 42.3), and once a second while the preview shows a phase trigger, and keeps the
last answer between.

**The fallback.** When code 77 refuses, or the engine does not answer it, the preview triggers on the rising edge of
output `channel` at `level`, as the level choice does, and says so. The state's `preview` record gains `trigger_used`
(`generator`, `level` or `free`) and `trigger_note`, empty with the trigger chosen and otherwise a sentence such as "Tone
2 does not play: level trigger on output 1." The page shows the note in the preview's status line, whose room is kept.

**The history and long spans.** The preview's scope keeps the newest 2.2 s of every output for a span up to 1 s, and
the span and 1.2 s more for a longer one (up to 11.2 s for 10 s), grown when the span is set and given back when the
monitor closes. Its buffer holds a quarter more than that and is written forward, the frames that stay moving to its
start only when that slack is full (framework_plan.md, Section 104), so that a poll costs about the frames it adds
however long the history is; growing it keeps the newest frames. A trace of a span above
a second, the minimum and maximum of each pixel's frames over the whole span, is made at most every hundredth of the
span (every 0.1 s for 10 s).

**Slow tones.** For a tone whose period exceeds the preview's history less its span (1.2 s or more), no trigger time
fits most of the time. Once a phase-triggered trace has been taken for the present reference, the preview keeps it until
the next trigger time yields a full trace, instead of running free; the state's `preview` record gives `next_trace_s`,
the seconds until then, and `null` otherwise, and the status line shows "next phase crossing in N s". A new reference
(the tone or source changed, its frequency or phase changed, or the chosen phase changed) releases the held trace; the
once-a-second reading of the same reference does not.

**Saved with the traces.** The Files page saves `gen_ref`, `gen_number`, `gen_part` and `gen_phase_deg` with the
preview's other settings; the state gives `gen_ref`, `gen_number`, `gen_part` and `gen_phase_deg` as `tone`, 0, 0
and 0 until a page sets them.

**Checks.** `preview_check` (gateway): the trigger times from a stand-in reference, the trace's first frame and $x_0$
against the formula, for the tones, the sources and the modulators (code 77 asked with `{3, row, part}`), the
fallback when code 77 refuses, the held trace and `next_trace_s` of a slow tone, the settings' validation, a span of
10 s (the history grown to 11.2 s, the trace of the newest 480000 frames, at most one every 0.1 s) and the
forward-written history against the frames written, over its moves; `files_check`: the saved settings. `generator_page_check.js`: the
Trigger list's entries, the phase field shown for a phase choice, the messages sent and the fallback note.

### 8.11 The connection's queue, rates and stalls

The gateway runs on small boards (a Raspberry Pi with the page on a better computer of the LAN) and serves pages over
a WAN, a VPN or another slow or unreliable link. The main page alone receives about 0.9 MB/s (the spectrum 384 kB/s, the
spectrogram's rows 386 kB/s, the scope 100 kB/s), which an upload of a few Mbit/s cannot carry. TCP then stalls (a lost
packet is sent again and everything behind it waits), the page's writer waits in its write, and the page's queue fills.
This subsection says how each page's queue (`gateway/src/server.cpp`) keeps what a page needs, drops what it can do
without, limits what it sends to the page's display rate and gives up a page that has stopped taking messages. It
replaces the queue of 64 messages that **Sending to pages** in Section 8 describes.

**Three classes of message.** Every message to a page is in one of three classes, by what the page loses when a
message of that class does not reach it.

| Class | Messages | When the page falls behind |
|---|---|---|
| Newest-only | the frames of the views of which a page shows only the newest (kinds 1 scope, 2 spectrum, 5 and 6 the output's preview, 7 persistence, 8 histogram); `state`; `readout`; the lock-in snapshot `lockin` | At most one per key waits: a newer one takes the place of the waiting one of its key (a frame's key is its view; the state, the readout and the snapshot have one each), in that one's place in the page's line, so that a slow page gets the newest next rather than after everything queued since |
| Time series | the spectrogram's rows (kind 3), the lock-in stream (kind 4), `meters` | Beyond the page's budget (below) the oldest are dropped, and the page is told (the report, below) |
| Must-deliver | everything else: `page`, the replies and results sent to one page or to a view's pages (`fra_reply`, `fra_status`, `fra_result`, `fra_impulse`, `fra_gate`, the Sweeps page's `sweep_` messages, the impedance service's messages, `impedance_spot` among them, `calibration_view`, `filter_view`, `genfilter_view`, `generator_rows_reply`, `out_readout`), the traces a newly opened main page gets, and the report `queue` | Never dropped, whatever the budget |

The state is newest-only because each state message carries every setting and every stored reply as they are when it
is made (Section 8.3, replies by origin): a newer state holds all that an older one still waiting held. `events` are the
newest 12 at the time; a page that compares consecutive states (the header's clipping count, the recording's name, the
Calibration page's three states) sees the same changes, only fewer states on a slow link. A newer state takes the place
of the older one in the line, so it can reach the page before a must-deliver message that was queued after the older
state: a page must not take a state that arrives before a result as the state made after it. The lock-in snapshot holds
every value as it is now, and a hidden Lock-in page keeps only the newest (Section 9.7).

**Two lanes.** A page's queue has two lanes: the line, with the newest-only and the must-deliver messages in their
order, and the time series' lane, in its order. While both have a message the writer takes them in turn, one from each;
the page's number, queued before anything else (Section 8, `page`), goes first. With one lane a frame queued behind a
backlog of rows waited the backlog's time (2 MiB at 3 Mbit/s: 5.6 s), and the scope showed a new trace every 5.6 s. The
order is kept within each lane (but for the newest-only replacements); between the two lanes there is none. No page
needs it: the spectrogram's rows carry their own settings, kind 4 its own `x0`, and the meters their own interval.

**The budget.** Each page has a budget of 2 MiB (2 097 152 bytes) of backlog: the bytes of its must-deliver and
time-series messages that wait, the rows gathered for the page's rate included. Newest-only messages do not count: at
most two of each key wait (one in the line, one held for the rate), and their bytes are bounded by the frames' own
sizes, so a picture of several MB on a slow link holds up nothing and closes nothing. Beyond the budget the time series
nearest the front of the line go first (the oldest waiting), then the rows held for the rate, which would go after
them; a must-deliver message counts toward the backlog and pushes time series out, but is never dropped itself.
2 MiB is about 2 s of the main page's 0.9 MB/s, so that a LAN connection rides out a resent packet or a pause of the
radio of that length without losing a row (5.4 s of the spectrogram's 386 kB/s), and it is small against a small
board's memory (eight pages, 16 MiB). The memory a page holds is therefore its newest-only frames, the budget, and
must-deliver messages beyond the budget for at most 5 s (stalls, below); a backlog past 8 budgets (16 MiB) with more
than one message waiting gives the page up at once.

**The age limit.** The budget alone lets time series wait for a slow page as long as the budget takes to drain: 2 MiB
at half of the link's rate (the lanes' turns), 11 s at 3 Mbit/s, on top of what the kernel holds (the socket's cap,
below). Measured with a page that reads at a fixed rate (performance_review.md, The server end and slow links), with
neither limit, the spectrogram's rows came 14 to 15 s late at 2 Mbit/s, and 48 s late and still falling behind after a
minute at 0.5 Mbit/s. A time-series message therefore also goes once it has
waited longer than the age limit, 2 s by default (the user's choice), set with the gateway's option `--series-age`
(seconds, 0 for no limit, at most 3600). Its age counts from when it entered the page's queue; spectrogram rows joined
at the page's rate are as old as their oldest row. The gateway drops what is too old when the page's writer takes its
next message, and when the queue's service runs; such drops are reported and marked as those beyond the budget (the
report, below; the break flag of the next rows). A page on a slow link then sees gaps instead of a growing delay, while
on a LAN a pause of the link shorter than the limit loses nothing. Newest-only and must-deliver messages are never
dropped for their age.

**The socket's cap.** The writer counts a message as sent once the operating system has taken it, and Linux takes
megabytes for a slow page (2.5 MB unsent for a page reading at 0.5 Mbit/s, 40 s of delay that no limit in the gateway
reached). A page's socket therefore holds at most 131072 bytes unsent, the gateway's option `--tcp-unsent` (bytes, 0
for the system's own, at most 16777216; the user's choice), passed to CivetWeb's local option `tcp_notsent_lowat`
(gateway/README.md, "CivetWeb"): TCP_NOTSENT_LOWAT on Linux and macOS, which leaves the bytes in flight free, so that
a fast link is not slowed; the send buffer's size on Windows. The backlog of a slow page then stays in its queue, where
the age limit and the budget act. Measured with both (performance_review.md, The server end and slow links): the
spectrogram's rows 2.7 to 3.2 s late at 2 Mbit/s and 5.0 to 6.7 s at 0.5 Mbit/s, level, instead of 14 to 15 s and
48 s and rising.

When spectrogram rows are dropped for a page, the first row sent to it after them has bit 0 of its row flag set (the
break of Section 8's spectrogram layout), in a copy for that page, so that the page's history shows the gap where it is.
Lock-in frames dropped show as a forward jump of `x0`, across which the page draws on (Section 8); a dropped `meters`
message is an interval the Meters page does not get.

**The page's rate.** A page sends `{"type": "display", "max_rate": R}` when it connects and when the user's Display
setting (Section 9.7) changes (`header.js` does it for every page): R frames a second, a JSON number; 0 is no limit; a
number outside 0 to 120 is held to that range, and a value that is not a number leaves the rate as it was. The rate
belongs to the connection and starts at 0. It changes nothing of the state and makes no state message. For that page:

- each newest-only view's frames (kinds 1, 2, 5, 6, 7 and 8) enter the page's line at most R times a second per view. A
  frame that comes earlier waits as that view's newest, in place of an older one waiting so, and goes when its time
  comes: a frame is never lost, only later and replaced by a newer one, and the newest always goes;
- the spectrogram's rows are gathered and go as one message at most R times a second, with `rows` the sum and `time0`
  the first row's: every row goes once and in order, unless the budget drops it. Messages of different settings (bins,
  bin width, input channel, row interval) are not joined; each run of equal settings is a message of its own, in order;
- everything else (the state, the readout, the snapshot, the lock-in stream, the meters and every must-deliver message)
  goes as it comes. A new rate lets the frames and rows held for the old one go at once.

**The report.** While messages are dropped for a page, the gateway sends that page a text message, a must-deliver
message in the line, at once for the first drop after a second without a report and then at most once a second, and
none while nothing is dropped. Replacing a newest-only message is no drop and is not reported. The text starts exactly
with `{"type":"queue"` (the header tells it by that start) and has these fields, in this order:

| Field | Content |
|---|---|
| `dropped` | the time-series messages dropped for this connection since the previous report (since the connection opened, for the first), beyond the budget or for their age; a spectrogram message may hold several rows |
| `dropped_bytes` | their bytes |
| `kinds` | an object with a key for each kind that dropped messages in that time, `spectrogram`, `lockin_stream` or `meters`, each `{"messages": n, "bytes": b}`; kinds without drops are left out |
| `waiting_bytes` | the bytes of every message waiting for this page when the report was made: both lanes, the frames and rows held for the rate; not the message being written, nor the report |
| `backlog_bytes` | the part of `waiting_bytes` that the budget limits (all but the newest-only messages) |
| `budget_bytes` | the page's budget, 2097152 |
| `seconds` | the time the counts cover: since the previous report, or since the connection opened (three decimals) |

For example `{"type":"queue","dropped":3,"dropped_bytes":38712,"kinds":{"spectrogram":{"messages":3,"bytes":38712}},
"waiting_bytes":2131040,"backlog_bytes":2088122,"budget_bytes":2097152,"seconds":1.000}`.

**A page given up.** A page is given up when (1) no part of the message being written went out for 5 s: the writer
writes a message in parts of 16 KiB and each part that goes restarts the clock, so a slow link that carries more than
about 3.3 kB/s is not a stall, nor is one large message that takes long; (2) its backlog stayed over the budget for 5 s,
which only must-deliver messages can do, since time series are dropped; the clock starts again each time the backlog is
under the budget; or (3) its backlog passed 8 budgets with more than one message waiting (one message alone never gives
a page up, since it would be sent again after the page connects again). The page's queue is then emptied at once and
takes no more messages. When the write in progress returns, the writer sends a WebSocket close frame with code 4000 and
the reason "the connection fell behind: " and one of "nothing went out for 5 s", "its backlog stayed over the budget
for 5 s" or "its backlog passed the limit", and asks CivetWeb to close the connection; the gateway's log has a line
for it. The page connects again (every page does so a second after its connection closes), gets a new number, the
newest state and the newest frame of each view it asks for. A write that fails (the connection is gone, or CivetWeb gave
up waiting for it) closes the connection without a close frame, since a frame may have gone out in part.

The connection closes when the write in progress returns: at once on a connection that still moves, and on one that
moves nothing when CivetWeb gives up the write, after `request_timeout_ms` (30 s) without progress; CivetWeb's read
loop then ends within `websocket_timeout_ms` (10 s). When CivetWeb's own ping to the page was waiting for the
connection meanwhile, it ends only when that ping's write gives up too (up to another 30 s). The page's memory is
freed at the 5 s either way. The page closes such a connection from its side as well when nothing came for 6 s
(`header.js`). Nothing can deadlock against a write that waits: only the page's own writer thread writes to and closes
its connection; no thread waits for a write while it holds the gateway's lock, the pages' list or a page's queue; the
close handler waits for the writer while it holds no lock, and finds the page by its connection, so that the writer's
close (which, just as CivetWeb's read loop ends, runs CivetWeb's own close and clears the connection's user data)
touches only its own connection.

**Writing.** Each message goes as one WebSocket frame, its header and its first 16 KiB in one write, so that a small
message is one TCP segment (CivetWeb's `mg_websocket_write` writes the header on its own, which with `tcp_nodelay` went
as a packet of its own). A message's bytes are copied once and shared by every page it goes to and by the gateway's
cache of each view's newest frame, instead of a copy per page.

**A persistence picture sent again.** The newest picture that the gateway sends from its cache to a page that asks for
the view again (Section 24.5, a tab shown again) goes, when it has bit 17 and a fade rate above 0, as a copy for that
page with its fade (byte 64) made $F\,e^{-\lambda t_\mathrm{c}}$, $\lambda$ its rate (byte 72) and $t_\mathrm{c}$ the
seconds since the gateway read the picture, so that the page's fade, counted from the picture's arrival, continues the
engine's. The cached message and the other pages' copies are left as they are. A picture that waits in a page's queue
(held for the rate, or behind other messages on a slow link) is not aged: its fade lags by that wait, as every frame's
time does.

**The page files over a slow link.** The pages' files (the HTML of `/` and of every page's route, and the scripts and
styles under `/static/`) are served with `Cache-Control: no-cache` and an entity tag, `ETag: "<size>-<mtime>"`, the
file's size and its modification time in hexadecimal (in 100 ns since 1601 on Windows, in ns since 1970 on Linux). The
browser keeps a file and asks for it each time; a request whose `If-None-Match` names the file's tag (strong or weak,
in a list, or `*`) gets `304 Not Modified` with the tag and the cache rule and no body, and an edited file has a new tag
and comes whole. So a page opened again over a slow link loads none of the 1.7 MB of the pages' files that did not
change, and an edited page is never shown from a cache. The fonts under `fonts/` keep `max-age=86400` and carry the tag
as well. Everything the gateway makes (`/theme.css`, the API's answers, the downloads) keeps `no-store`. A route that
serves a page's file through `http_send_file` with `no-store` gets `no-cache` and the tag.

**Checks.** `gateway/checks/queue_check.cpp`, a pure check of the queue's functions with a clock of its own: the
classes and the budget (must-deliver kept beyond it, the oldest time series dropped, room made for a must-deliver
message, newest-only bytes not counted); the replacement in place of the state, readout, snapshot and frames; the two
lanes' turns with the page's number first; a rate of 10 for 30 frames a second (at most one frame each 0.1 s, every
frame sent or replaced, the newest sent); a rate of 5 for 30 rows a second (every row once and in order, at most one
message each 0.2 s, runs of other settings not joined, `time0`); a rate set to 0 letting a held frame go; dropped rows
and the break flag on the next row, in a copy; the report's text, its once-a-second rule and its kinds; the three ways
a page is given up and their times, and a large newest-only frame that gives up nothing; the frame header against RFC
6455's examples; one copy shared by two pages; the files' tags and `If-None-Match`; and a cached persistence picture's
fade aged by its time in the cache, in a copy. `replies_check` (through the server on a loopback port): the page
message first, also while messages go to every page, the latest trace second, and replies only to the connection that
asked.

### 8.12 A lost audio device

When the input's or the output's device is lost (unplugged; WASAPI's `AUDCLNT_E_DEVICE_INVALIDATED`, ALSA's
`-ENODEV`) or its stream fails while the engine runs, the engine keeps running (framework_plan.md, Section 61). It
writes the event `EV_DEVICE_LOST` (or the stream's error) as before, joins the stream's thread and leaves the stream's
slot open in the state `ST_DEVICE_LOST` ("device lost" in the state message's `input.state` or `output.state`) or
`ST_ERROR` ("error"). The stream's mapping, the results mapping and the live processing stay as they were, so every
result, download, snapshot and log keeps answering with what the engine had. A running FRA is cancelled; after a lost
output the tones and sources stop, and the codes that play something (tone, sources, generator filters, controller,
FRA) are refused with "output device disconnected", the FRA also with "input device disconnected" (a command's reply
holds 31 characters).
Codes 60 and 64 reopen the lost stream, the lost endpoint unless `text` names another; a reopened input replaces the
results kept with new ones.

The gateway's status, which every page shows in its header, is then at the level `error` and names the device: "the
input device was disconnected (<device>)", "the output device was disconnected (<device>)", or "the input and output
devices were disconnected (<input>; <output>)", and "the input stream failed (<device>)" for an error; `status_detail`
says that the engine keeps running with the results it had and that the device comes back with Reopen. It comes before
the input's other conditions. The header's Settings dialog (Section 9.7) has, beside "Refresh the device list", a button
for each direction, enabled while that stream is "device lost" or "error" (it reads "Reopen input" or "Reopen output")
and while no such stream is open and the device list holds one ("Open input", "Open output"); its width stays one.
(Until plan Section 78 these buttons were in the main page's Input and Output panels and the Generator page's output.)
It sends the device selected in the direction's device list with its mode, as choosing it does: `{type: "input", action,
device}` and `{type: "output", mode, device}`; after a loss the input's asks first, since the results kept are replaced.

An engine whose endpoint is missing at the start (the interface unplugged, an index that names none) says so and runs
on without that stream (framework_plan.md, Section 62); codes 60 and 64 open one later. While no input is open, the
gateway's status reads "no input device open" (level `warning`), its `status_detail` saying to plug the device in,
open Settings (the gear at the top right of any page), refresh the device list and choose it in the Input list.

For checks, the environment variable `SCM_TEST_DEVICE_LOSS=input:S` or `output:S` makes the engine end that stream S
seconds after its start as a lost device would (the thread stopped, `EV_DEVICE_LOST` written, the loop's end
`LOOP_DEVICE_LOST`); `frontend/checks/device_loss_live_check.py` uses it.

### 8.13 An error inside the gateway

The gateway catches a C++ exception at four boundaries (framework_plan.md, Section 147.5, fix E): a task (`gw_spawn`),
a page message, an HTTP request (a route) and a pass of the main loop. What threw is abandoned and the gateway goes
on: a task ends, a message ends where it was, a request is answered 500 with the text "Not done: " and the error's
words, and the main loop goes on with its next pass. The console has one line, "WHERE stopped on an error and was
abandoned; the gateway goes on: WHAT", the same words at most once in 10 s. A preset's load that stops on an error is
answered as a refused load (Section 36.4). A stack overflow and a corrupted heap cannot be caught; the paths to them
that framework_plan.md, Section 147, found are closed where they start.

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
| Trace, cross-spectrum | `#13A10E` | Fluent charting palette, qualitative 5 [U4] |
| Trigger level and markers, breaks in the spectrogram | `#CA5010` | Fluent charting palette, qualitative 7 [U4] |
| Links between the pages | the user's accent, dark shade 2 (`--accent-dark2`) | WinUI's `HyperlinkButtonForeground` is `AccentTextFillColorPrimaryBrush` in the light theme [U10], the accent text colour above |
| Generator page: blocks of the diagram | background `#FFFFFF`, outline `#29000000` | As the plot background and the plot frame above [U1] |
| Generator page: wires and buses that carry nothing | `#29000000`, 1 px | WinUI light theme, `ControlStrokeColorSecondary` [U1], as the plot frame |
| Generator page: wires and buses of what plays | the user's accent, dark shade 1 (`--accent-dark1`), 2 px | The accent fill colour above [U1], [U2] |
| Window controls of the plot panels | The browser's own buttons showing the caption glyphs ChromeMinimize U+E921, ChromeMaximize U+E922, ChromeRestore U+E923 and ChromeClose U+E8BB of the Windows icon font, `"Segoe Fluent Icons", "Segoe MDL2 Assets", "SCM Icons"` (`--icons`), at 10 px; no colour of their own | Microsoft, Segoe Fluent Icons font [U9]; Fluent UI System Icons [U12] |
| Spectrogram colour maps | `viridis` (default), `magma`, `inferno`, `cividis`, `plasma`, `turbo`: 256 RGB entries each; the scope's persistence and the X–Y window's use them too | Copied unchanged from matplotlib 3.10.6, `lib/matplotlib/_cm_listed.py` [U8], into `frontend/web/colormaps.js` by `frontend/tools/make_colormaps.py`; each value v (0 to 1) is shown as round(255 v). viridis, magma and inferno by N. J. Smith and S. van der Walt (viridis also E. Firing), released under CC0 [U6]; cividis by J. R. Nuñez, C. R. Anderton and R. S. Renslow, derived from viridis, released under CC0 [U7]; plasma by N. J. Smith and S. van der Walt, CC0 [U6]; turbo by A. Mikhailov, Copyright 2019 Google LLC, Apache License 2.0 [U13], whose notice and text ship as `licenses/turbo-colormap-LICENSE.txt` (matplotlib's table equals the original's at the eight entries compared, 0, 1, 64, 127, 128, 192, 254 and 255). The five others grow lighter from bottom to top; turbo, a rainbow, is lightest at its middle and dark at both ends |

On this computer the accent read at start-up is `#0078D4`, with dark shades `#0067C0` and `#003E92`. Colours with
eight hex digits carry an alpha channel first (`#AARRGGBB`, as in the WinUI source); CSS writes the same four bytes
with the alpha last (`#RRGGBBAA`), so `#E4000000` becomes `#000000E4`. The page's colours are all in the variables at
the top of `frontend/web/style.css`, and the accent variables `--accent`, `--accent-dark1` and `--accent-dark2` in the
`/theme.css` that the gateway writes.

Type sizes follow the Windows type ramp [U5]: text 14/20 epx (size/line height), small 12/16 for captions and axis
labels, text semibold 14/20 for panel titles, display semibold 20/28 for the page title.

The page uses the Windows system font: Segoe UI Variable is the system font of Windows [U5], so the font list is `"Segoe
UI Variable Text", "Segoe UI", "SCM Text", system-ui, sans-serif`, the variable `--sans` of `style.css`, which the
Impedance page's schematic also takes. "SCM Text" is Selawik, Microsoft's open replacement for Segoe UI [U11], for
systems without the Segoe fonts: the release's WOFF2 files of the regular, semibold and bold weights, unchanged, in
`frontend/web/fonts/` with the licence beside them. Its `unicode-range` is Selawik's character map, all of which Segoe
UI and Segoe UI Variable hold, so Windows never fetches it, and `font-display: block` keeps the text from being drawn
first in another font. Over the text the ten pages show at first (10 611 characters, 528 labels), against Segoe UI
Variable at optical size 14 with tabular figures and its kerning (Selawik has none), Selawik's regular is 0.32 % wider,
its bold 0.25 % and its semibold 1.71 %, which is therefore drawn at 98.31 % (`size-adjust`); one label in twenty is
still wider by 1.3 % (regular) or 1.1 % (semibold) or more, at most 4.8 %. Selawik's digits are tabular without a `tnum`
feature. The metric overrides give it Segoe UI's ascent and descent, 2210 and 514 units of 2048 (Selawik's own are 2027
and 431), and no line gap. Characters outside Selawik's map, among them the Greek letters and U+2212, come from the
system's font. The figures come from `scripts_archive/ui_fixes/font_widths.py`. The icon glyphs take `"Segoe Fluent
Icons", "Segoe MDL2 Assets", "SCM Icons"` (`--icons`): "SCM Icons" (`fonts/scm-icons.woff2`) holds the twelve code points
the pages use, each with the outline of a Fluent UI System Icons icon [U12] in the 16 px regular style, scaled about its
centre, the same in both directions, so that its larger side equals that of the Segoe Fluent Icons glyph at the same
code point (`--fit`, the user's choice after a render on Linux; the speakers then stand somewhat taller than Segoe's):
Info U+E946 (`info`), Mute U+E74F (`speaker_mute`), Volume U+E767 (`speaker_2`), Microphone U+E720 (`mic`),
ChromeMinimize U+E921 (`line_horizontal_1`), ChromeMaximize U+E922 (`square`), ChromeRestore U+E923 (`square_multiple`),
ChromeClose U+E8BB (`dismiss`), Setting U+E713 (`settings`), and for the zoom of the plots (Section 9.8) Zoom U+E71E
(`search`), Undo U+E7A7 (`arrow_undo`) and Home U+E80F (`home`), with the Segoe icon fonts' metrics (2048 units per em,
every advance 2048, ascent 2048, descent 0), built by `frontend/tools/make_icon_font.py`; its `unicode-range` is those
twelve. The gateway serves `fonts/` with `Cache-Control: max-age=86400`. Controls are the browser's own (buttons, fields,
lists, check boxes), with the accent colour given to them through the CSS `accent-color` property and no other
decoration. Formulas are MathML, which the browser lays out with a math font, one with an OpenType MATH table: `math {
font-family: "Cambria Math", "STIX Two Math", "Latin Modern Math", "Noto Sans Math", math; }` takes the first one
installed, Cambria Math on Windows. The program ships no math font (the user's choice): on Linux one is suggested
(engine/README.md, "A math font for the formulas"), and without it the browser falls back to what the system has; with
Noto Sans Math alone the formulas are drawn in one font but their brackets and braces do not stretch (ui_audit.md,
LCK-19, IMP-23, SHR-11).

The pages use 62 characters outside ASCII: 9 icons of the private use area, all in the shipped icon font (SCM Icons),
and 53 others (Latin-1 signs, Greek letters, dashes and spaces, arrows, mathematical operators and brackets), of which
the shipped text font, Selawik, lacks 41 (Ω, √, −, the Greek letters, the operators). The browser takes those from the
system's fonts. On the Linux test machine (Ubuntu 24.04) every one of the 53 is in at least three installed fonts:
DejaVu Sans Mono, the values' font there, holds 51 (not ∥ and ⏟, which only formulas use), Noto Sans, the system's text
font, the Latin-1 signs, Greek and punctuation, and Noto Sans Math every symbol of the formulas, ⏟ and ∥ included. A
render there in Chrome with the page's stylesheet drew all of them, in the text font and in the value cells, the icons
and the formulas, without a missing glyph. With Noto Sans Math as the only math font a formula's brackets and braces
do not stretch to their contents (engine/README.md, "A math font for the formulas"; the fix is a math font such as
Latin Modern Math, `fonts-lmodern`). `linux_font_coverage.sh` and `make_glyph_page.js` (`scripts_archive/splitter`)
repeat the check for a new character.

Every displayed value and all text inside the plots use a fixed-width font, on every page, so that digits keep their
places as the values change: `"Cascadia Mono", Consolas, monospace` (on Linux the system's monospaced font, DejaVu Sans
Mono on Ubuntu, whose "0" is 2.8 % wider, kept so: the user's choice, SHR-12; Cascadia Mono is the monospaced font that
comes with Windows 11, Consolas the older one). The list is the variable `--mono` of `style.css`; the fixed-width boxes
(`.fw`) and the table cells that hold numbers (`td.num`) take it, as do the cursor readouts and the meters' values. The
canvases take the same list (`FONT` in `plot.js` and `lockin.js`). Sentences, text columns, controls, field labels,
headings and explanations keep the system font, also where a sentence holds a boxed number (usability review 4.5): the
class `value` no longer sets the font. A new page or readout follows the same rule: a live number goes in a box (`fnum`,
`fsci`) or a `td.num` cell, and canvas text uses `FONT`.

The layout keeps its parts usable in a 1280 × 720 window (usability review, Section 4). A plot panel is at least about
180 px tall with its padding, and the column of plots scrolls when they do not fit, so that a plot never shrinks to a
sliver; three plots still fit a 720 px window. The plot helpers thin their grid labels: a y label is drawn only 16 px or
more from the last one, an x label only where it clears the last by 6 px; the grid lines stay. A plot's heading stays on
one line, a cursor readout in a heading that does not fit being cut with an ellipsis rather than pushing a second line
(the main page's readouts sit above their plot areas and wrap there, growing the strip, Section 9.2), and the main
page sends the scope's settings on a resize only when the scope's width changes. The header is one row (Section 8.3):
it wraps whole items only when the window is too narrow for it, and no status, badge or reply changes the header's
height or moves the links, the acquisition summary's text, Settings, the output indicator or Stop output. The Files
page never breaks a recording's or snapshot's name. The device
lists and the Input and Output summaries carry the endpoint's full name as a tooltip. A lock-in plot with nothing to
show draws no scale, and the statistics table appears only when a demodulator is on.

A live number also keeps a fixed number of digits, so that it does not move as it changes. The user set three
conditions: no padding characters (spaces or zeros added to fill a width would travel with a copied value into other
programs), ASCII wherever possible, and for the trigger level decimals that follow the vertical range (at first three; the owner chose on 2026-12-08 that small ranges get more). The page meets them as follows.

- **The width comes from a box, not from characters.** `fw(text, width)` in `plot.js` (copied in `lockin.js`) puts the
  text in a `span` of class `fw`, an inline block `width` characters of the monospaced font wide, with the text
  right-aligned. `fnum(v, int, dec, signed)` gives `v` with `dec` decimals in a box wide enough for `int` integer digits
  and, if `signed`, a sign. The box keeps its width whatever the value (the user's choice, ui_audit.md, LAY-1): a value
  that needs more room is fitted in it by `fitText`, with fewer decimals while it is too long and then in scientific
  notation, and the box's title holds the full value; only a box of fewer than 5 characters, which cannot hold
  scientific notation, widens for such a value. Copying the value copies only the number.
- **ASCII only in numbers.** The minus is the hyphen-minus `-` (no U+2212), a missing value is `-`, an infinite one
  `inf` or `-inf` (`fixedText`), and `-0.00` is shown as `0.00`. Separators between fields in a readout are commas.
- **Values that span many decades** (the lock-in's R, X, Y, their means and deviations, the controller's measured value,
  error and output) use scientific notation of one width, `sciText` and `fsci`: sign, mantissa with four decimals and a
  signed two-digit exponent, such as `-3.2010e-04`.
- **Readout tables** (`td.num`) are right-aligned already; a fixed format per column (`fixedText` or `sciText`) keeps the
  column still without boxes. The main page's measurements tables have a fixed layout of their own (Section 9.4).
- **Formats per display.**

  | Display | Format |
  | --- | --- |
  | Trigger level, window low and high, hysteresis (fields, off-scale markers and dragging) | Decimals that follow the vertical range, so that half the range holds at least 1000 steps: 3 on ±1 FS, 4 on ±0.5 to ±0.1, 5 on ±0.05 and ±0.01, 6 on ±0.001, at most 7 (with Auto, the range drawn); a value set more finely keeps its own decimals; the field's step is one shown digit; a drag rounds to the range's decimals |
  | Main page, largest tone | Hz with decimals from the bin width (5 integer digits); dBFS with 2 decimals, signed |
  | Scope cursor | time with decimals from the span; values with 4 decimals of full scale, signed |
  | Spectrum and spectrogram cursors | always Hz with 1 decimal; dBFS with 1 decimal; seconds with 2 decimals |
  | Averaging and missed-frame counts | integers in boxes of 6 digits; seconds of data with 1 decimal |
  | Lock-in table | R, X, Y in `sciText` in FS rms or as a ratio; in V or Pa as plain decimals of five significant digits with the row's SI prefix (Section 22.6); dB and degrees with 2 decimals; reference and ENBW in Hz with 4 |
  | Lock-in PLL line | Hz with 4 decimals; phase error with 4; amplitude in dBFS with 2; then the state at the end, "locked for" the time with 1 decimal, or "not locked" |
  | Fast demodulators and controller | the state on a line of its own above the numbers; `fsci` for R, X, Y and the controller's values, "FS rms" once after R; dB and degrees with 2 |
  | Frequency-response cursor | Hz with at least 1 decimal, increasing precision for closely spaced points; each value with 2 decimals, signed, `-` where a point has none; the unit once, after the last value |
  | Lock-in readouts' heading | output rate in Sa/s with 1 decimal |
  | Frequency-response impulse | the peak in ms with 2 decimals, signed; the gate's length in ms with 2 and its resolution 1/T in Hz with 1 |
  | Sweeps result line | the steps measured, the steps skipped by stop rules and the total, in boxes as wide as the total's digits |
  | Impedance values | five significant digits with an SI prefix from f to T; beyond them the exponent, `1.0000e+15 Ω` |
  | Times of day and dates | hh:mm:ss in 24 hours and yyyy-mm-dd, whatever the browser's language |
  | Meters panel | the panel's own decimals; integer digits by unit (dBFS and dB 3 signed, FS 1 signed, Hz 5, % 3) |
  | Files page | sizes always in MB with 1 decimal; a running recording's seconds, misses and queue in boxes |
  | Gateway messages on lock-in settings | ENBW in Hz with 4 decimals, settling time in s with 2, output rate with 1 |

- **Automatic axes in nice steps, with hysteresis.** An automatic axis (the scope, the generator's preview, the lock-in
  strip chart and X-Y plot, the meters' trend axes) takes its range from `niceRange(lo, hi, div, prev)`: `div` grid
  steps of 1, 2 or 5 times a power of ten, centred on the data, holding them with some room. The previous range stays
  while it still holds the data and the data fill at least a third of it, so the axis and its labels (whose decimals
  come from the step) change only when the signal really grows or shrinks. The phasor diagram keeps its outer circle
  under the same rule. Clear on the lock-in page starts the strip and X-Y ranges afresh.

Three rules keep the pages' drawing cheap; a new page or plot follows them too.

- **Colours are read once.** `cssVar(name)` in `plot.js` and `lockin.js` reads a theme variable with
  `getComputedStyle` the first time and keeps it, since reading styles on every use would make the browser recompute
  them in the middle of drawing whenever the page had just changed. The colours do not change while a page is open:
  `style.css` has no light or dark variant, and `/theme.css` is written by the gateway when it starts. The cache is
  emptied when the system's light or dark setting changes; code that changes a theme variable at run time must empty
  it as well (`cssCache.clear()`).
- **A plot is drawn only when its data or view changed.** `requestDraw(which)` on the main page and the lock-in page
  takes a plot's name or a list of names and draws them in the next animation frame. A new trace marks only the scope,
  a spectrum only the spectrum, spectrogram rows only the spectrogram, a pointer move only the plot under it and the one
  it left; on the lock-in page new frames mark the strip chart and the X-Y plot, a snapshot the phasor diagram (all
  three when the set of demodulators that are on changed). A call without a name, as settings, state and resizing
  make it, marks all plots.
- **Long histories live in typed arrays.** The lock-in page keeps its plots' history (Section 16) in a ring buffer: one
  array of times and one of values, written at a moving head, so that a new frame allocates nothing and the oldest
  frames are dropped without moving the rest; the first frame of the span is found by a binary search.

### 9.1 Controls that appear only where they apply

The user set this rule for the page's settings panels: settings that are not always needed sit in folded boxes, and a
setting is shown only while it is used or applicable. Every part of the page follows it:

1. **Folded boxes.** A group of settings that not every measurement needs is a box of the browser's own
   `<details>`/`<summary>` element, folded by default. Its summary line names the group and states what is in force,
   so that a folded box still informs: for example "Averaging: linear, 37 of 100 FFT frames" or "Cross-spectrum: off".
   In the spectrum's panel, the averaging (mode, length, Restart and Stop or Continue, the progress line) and the
   cross-spectrum (form, channel pair, the expected fall of uncorrelated noise) are such boxes; the FFT length, the
   window and the scale stay outside.
2. **Only what applies.** A field that the current choice does not use is hidden, not disabled: the number of FFT
   frames only when the length is a count, the duration only when it is a time, the channel pair and the noise line
   only when the cross-spectrum is on, a trigger's level, window, pulse width or generator fields only for the trigger
   type that uses them, and nothing of the trigger in free-running mode. A group that cannot apply at all is hidden as
   a whole, such as the cross-spectrum with fewer than two input channels.
3. **One button per state change.** Where two buttons undo each other, one button changes its label instead, such as
   Stop and Continue of an average.
4. **Remembered.** Whether a box is open is kept for the page's session, and opening a box never changes a setting.

### 9.2 Scale controls in the plot headings, and the spacing

The shared display rules in `units.js` and `plot.js` keep the axis coordinates in base units. A linear spectrum
uses one unit for its entire frequency axis, usually kHz. Sub-hertz tick spacing keeps Hz. Logarithmic axes
label decades with compact engineering notation (100, 1k, 10k). Wider plots also label 2 and 5 within decades.
Linear ticks use the decimal places required by the labelled interval, including fractional steps such as 0.25.
Frequency cursors use absolute Hz with at least one decimal and additional places for closely spaced bins.

Time axes choose one unit for the visible range. The impulse gate fields remain in ms at any zoom. The scope's and
the generator preview's time grids lie on the multiples of a tenth of the span counted from the trigger, labelled
on the even ones, so that the trigger's 0 is labelled whatever the trigger position (ui_audit.md, REN-1). A scale's
value box shows, while Auto holds, the list's value at or above the range the trace takes, in the secondary text
colour, or "–" before there is a trace, and never the word Auto beside the Auto button (REN-6).
The Filters cursor shares one time unit for the applied and edited delays. Live voltage and pressure readouts
use the prefix rules in Section 22.6. These choices only affect the displayed text.

The user asked for controls that set a plot's x and y scale in the free space of its heading, beside the window
buttons, stepping 1, 2, 5, and for a tighter layout. The time-axis controls below apply to the main
page's scope, the generator page's output in time and the lock-in page's strip chart.

On the main page, Spectrum and Spectrogram each have FFT, Top and Bottom buttons. FFT steps through that plot's
available lengths. Doubling the length halves the bin spacing at a fixed sample rate and doubles the segment time.
Top and Bottom independently step the vertical limits or colour limits by 20 dB. These limits follow the side
panel's units. The spectrum's top can be lowered by 20 or 40 dB from its default, leaving at least 20 dB above
the highest available bottom. On narrow plots the controls sit below the title and window buttons.

1. **Form.** Each axis has its letter, a "−" button, the value in force in a fixed-width box and a "+" button; a y axis
   also has Auto. The buttons are the browser's own; only their size is set, as for the window buttons. "−" makes the
   value smaller (a shorter time span, a smaller vertical range, so the trace grows), "+" larger. A button that cannot
   step further is greyed, and Auto is greyed while Auto is in force.
2. **Values.** A step goes to the next value of 1, 2 and 5 times a power of ten above or below the value in force. A
   value outside that sequence, such as a span typed into the lock-in page's field, steps to the nearest sequence value
   in that direction. With Auto in force, a step starts from the range Auto draws now (half its height), so that the
   first press gives the 1-2-5 range next to what is shown.
3. **One setting, two places.** On the main and generator pages the heading steps the lists that already hold the
   setting (Time span and Vertical range in the side panel or in Preview settings), and those lists' own handlers do
   the rest: send the span to the gateway and redraw. The generator preview has no separate ±1 FS box: ±1 FS
   is a value of the vertical range, one press of + from ±0.5 FS. The lists hold the full sequences: 1 ms to 1 s
   for the spans, ±1 FS to ±0.001 FS for the vertical ranges. The heading follows the list, also when the gateway
   changes it, because the plot refreshes the heading each time it draws, minimized or not.
4. **The lock-in strip chart.** The x buttons sit on either side of the Time span field and step it from 1 s to 10 000 s;
   a step changes the window of the engine's statistics as typing does (Section 8.4). The y scale is the page's own
   setting: Auto, or a value v for which the axis spans −v to v for X and Y and 0 to v for R, in the unit above the
   plot (FS, V or Pa, or ratio), from 10⁻⁹ to 10; a trace beyond it is cut at the frame. Its box shows the value with
   the axis's SI prefix and unit ("±2 mV" for X and Y, "2 mV" for R, "±0.002 FS" in full scale, or the number alone when
   an axis mixes units or shows ratios). θ keeps −180° to 180° and greys the
   y control. The y scale is not stored; a reloaded page starts at Auto.
5. **Code.** `steps125`, `scaleStep` and `scaleControl` are in `plot.js`, with a copy in `lockin.js`, which does not load
   it. A control's parts are elements with the ids `<name>-dn`, `<name>-val`, `<name>-up` and `<name>-auto`.
   `frontend/checks/scale_controls_check.js` checks the stepping in both copies.
6. **Spacing.** 6 px between panels and inside a panel, 6 px between the parts of a plot heading, 8 px at the window's
   edges, 4 px between the rows of a settings form and below a panel title. The plot area's top margin, which holds the
   y unit, is 18 px on the main and generator pages and 20 px on the lock-in page; the left margin, 60 px, holds the y
   labels and grows to the widest label as measured plus 10 px where that needs more (the FRA page's impulse plot, the
   Lock-in page's strip chart and X-Y plot, the main page's scope and the Meters page's trend, whose right axis likewise
   holds its labels from 64 px; `labelMargin` in plot.js); the bottom margin (30 px) holds the x labels and unit and
   stays. The spectrum's right margin is 70 px, as wide as the spectrogram's colour bar, so that the two frequency axes
   line up in the waterfall orientation. Its column, 6 px clear of the plot area and 64 px wide, holds Save CSV level
   with the y unit, then each word over its value, the pairs 6 px apart: "points" over the length and "ENBW" over the
   noise bandwidth, or with the RTA on "bands" over their width and "points" over the length, and "triggered" last.
   The column's title is the whole line with the bin width; a line too wide for the column, as a wider system font
   may make one, is cut with an ellipsis. `placeSpecSide` in `app.js` places the column at each resize of the canvas,
   and a minimized panel hides it. The strip above each plot area holds only the y unit at its left (`Plot.frame`
   records where it ends, `yUnitRight`): the "zoomed", "held" and no-data marks lie inside the plot area, and the
   spectrogram's colour bar and the spectrum's Save CSV in the right margin. On the main page the cursor readouts go
   there (`placeReadout` in `app.js`, each time a readout is written): from 12 px right of the unit to the plot area's
   right edge, the first line level with the unit's, letting the pointer through; a minimized panel hides them. A
   readout that does not fit one line wraps between its parts ("Ch 1 -0.12 V" stays whole), and the strip above the
   plot area grows by a 13 px line for each line more while the pointer stays on the plot; the plot's panel grows by
   as much (its `min-height`, from its height when the readout first wrapped), so that the plot area keeps its height
   and the other plots give up the room, the plots' column scrolling once they are at their least height. Neither
   shrinks while the pointer stays, so the plot does not jump as the text changes; both go back when it leaves
   (`writeReadout`, `growPanel`, `clearReadout`). The user gave the readouts this priority over a steady layout and
   chose that the panel grow. A readout gives the channels its plot
   draws and no others: the scope's those ticked beside Scope, the spectrum's those ticked beside Spectrum and the cross
   row while it is drawn. The units an axis and a scale list name per channel ("Ch 1 V, Ch 2 FS") likewise come from
   the ticked channels alone, every channel's while none is ticked (`chanRows`). The spectrum's Save CSV, written by the gateway, holds every channel. The Save CSV link in
   the column keeps 4 px below its text, so that its underline, 3 px below the text, is not cut by the column's
   ellipsis. The scope's heading keeps Save CSV and X-Y at its right with an empty part that takes the free room
   (`.grow`), which the readout used to fill.
7. **Lines at values.** Every line a page draws at a value goes through `lineAt(v, dpr)` (`plot.js`, and a copy of
   the same text in `lockin.js`, which does not load `plot.js`): the grid lines, the zero lines of the scope and of
   the X-Y window, the trigger's time and level, the crosshair, the markers of the FRA, Filters and main pages, and
   the 3D waterfall's ticks. It gives the centre of a crisp line one CSS pixel wide on the canvas's device pixels: an
   odd number of device pixels wide on a device pixel's centre, an even number on a pixel's edge, so that the line
   lies at most half a device pixel from its value, as often on one side as on the other, while the traces are drawn
   at their exact values. The pages used to round to whole CSS pixels and add a half, which put every line up to a
   whole CSS pixel below or right of its value, half a pixel on average, so that a trace at a line's value showed
   beside it: measured in the canvas's pixels, 0.42 to 1.80 device pixels above the line on the scope, the spectrum
   and the X-Y window at display scales of 1, 1.5 and 2, against 0 to 0.42 with `lineAt`. The lock-in page's X-Y
   plot goes further: its values fall on pixel centres, so that its axes lie exactly on them (Section 9.8).
   `frontend/checks/line_snap_check.js` checks `lineAt` itself, `frontend/checks/grid_lines_render_check.py` the
   pixels.

### 9.3 Descriptions behind information icons

The user asked for the pages' descriptive text to sit behind an information icon, shown on hover or click, so that the
panels show settings, values and messages and a description is read only when wanted.

1. **The icon.** A button showing the Info glyph (U+E946) of the Windows icon font, Segoe Fluent Icons or Segoe MDL2
   Assets (or SCM Icons where neither is installed), as the plot panels' window buttons do, but without the button's
   frame: about 14 px square, in the secondary text colour and the accent colour under the pointer, with the keyboard
   focus ring kept. It sits after the panel title, the folded box's summary or the line it explains.
2. **The bubble.** The browser's own popover element (`popover="manual"`), with its default frame and colours, in the
   small text of the type ramp, at most 340 px wide, placed below the icon, or above it where the window ends, and kept
   inside the window. It shows while the pointer rests on the icon or on the bubble, and while the icon has the
   keyboard focus; it goes 300 ms after the pointer leaves both, so that the pointer can move onto it and its text can
   be selected. A click on the icon pins it until a click elsewhere, a second click on the icon, or Escape. One bubble
   shows at a time. A click on an icon or a bubble inside a summary does not fold or unfold the box. A bubble is at
   most 400 px high (or the window's height less 16 px) and scrolls inside beyond that, without passing the scroll on
   to the page, so that a long description leaves the plots it explains in view (the user's choice); it opens at its
   start.
3. **What goes behind an icon.** Descriptions: what a panel or box does and how its result is meant (the Files page's
   snapshots and CSV links, the FRA's reference, what the generator's preview shows, the lock-in page's output rate,
   output-to-input offset and feedback). In a live line the values stay in view and the explanation or the breakdown
   goes behind the icon: the generator's measurement line keeps its window ("Measured over the newest 2.00 s of
   output.") and explains the largest tone in its bubble; the lock-in page's loop lines keep the loop and the crossover,
   and give the loop's parts and where the crossover comes from in theirs. Warnings, refusals, status lines and
   instructions for the next step stay in view, such as Windows' processing of the input, "Two capture channels are
   required." and "Rates differ: output 44100 Hz, input 48000 Hz." on the FRA page's line above Run, and "Measure the
   offset to see the loop through the interface and the crossover it allows." Tooltips of single controls (`title`) stay
   as they are.
4. **Code.** An icon is `<button type="button" class="info" id="<bubble id>-i" data-info="<bubble id>">`, its bubble a
   `<span class="info-pop" popover="manual">` (a span, so that it can sit inside a paragraph, a heading or a summary).
   `header.js`, which every page loads, gives the icons their behaviour. A page whose script writes a bubble's text
   hides the icon while there is none (`<bubble id>-i`). A bubble may hold equations in MathML, which the browser
   renders itself, with no library; such a bubble is a `<div>` beside the heading, with the classes `info-pop
   info-math` (460 px wide at most, the block equations spaced); inside a heading, a summary or a label it is a
   `<span>`. `frontend/checks/info_icons_check.js` checks the markup of every page and the behaviour.
5. **Definitions.** The user asked that every quantity whose definition can confuse carry its definition with
   equations, as the coherence does. Each bubble states what the program computes, read from its code (the engine,
   the gateway or the page), with every symbol defined, the units and the reference levels. They sit as follows:

   | Page | Where | What it defines |
   |---|---|---|
   | Main | Spectrum plot | The FFT, the power per bin and the dBFS level, a tone's and a noise floor's reading, the window's noise bandwidth |
   | Main | Averaging | The update weights of each mode, the hop, the equivalent number of frames |
   | Main | Cross-spectrum | The averaged cross-spectrum, real part and magnitude, the expected fall of uncorrelated noise |
   | Main | Measurements | DC, RMS, AC RMS, RMS in dBFS, crest factor, the frequency from crossings |
   | Main | Measurements' band | Fundamental, harmonics (Harmonics $H$ counts the 2nd to the $(H+1)$-th), THD, THD+N, SINAD, SNR, noise, A weighting, ENOB, dynamic range |
   | Main | Octave bands | The IEC 61260-1 bands and the power summed per band |
   | Main | Units (spectrum) | dBFS per bin against dBFS/√Hz, the shift by the noise bandwidth, what follows the choice |
   | Lock-in | Demodulators | The mixing, $X$, $Y$, $R$, θ, R in dB, the reference conventions, the ratio, overload |
   | Lock-in | Filter | Sections, synchronous mean, the rate rule, the noise bandwidth, settling |
   | Lock-in | Strip chart | The statistics and Auto phase |
   | Lock-in | Output-to-input offset | The cross-correlation, quality and the peak ratio |
   | Lock-in | Fast demodulator, Controller, PLL | The fast filters, the controller's law, the PLL's loop, phase error, amplitude and lock |
   | FRA | Magnitude, Phase, Group delay | Single-channel $H$, $H_1$, $H_2$, the alignment delay, normalization, smoothing, the phase, the group delay |
   | FRA | Coherence, Distortion | γ², HD and THD of the stepped sine (the level sweep's figures are on the Sweeps page, Section 26.4) |
   | FRA | Impulse response, Impulse gate | The regularized division, time zero, the gate and its spectrum |
   | Impedance | Fixture, Representation, At the cursor | $Z$ from $H_m$, the input type as a stand-in, the series and parallel values, $Q$, $D$, γ² and the flags |
   | Meters | Beside Reset Leq and holds | The weightings, the time weightings, $L_\mathrm{eq}$, Max, the interval readings and their dBFS |
   | Generator | Kind, Frequency (tone) | What each kind's level means, the noises, multitone phases, periodic noise, MLS, sweeps; the tone, its phase from frame 0, the bin lock |

   The user also asked that every symbol and parameter in a bubble be defined in that bubble, as close to the page's
   settings as possible (framework_plan.md, Section 83): a symbol set by a control is named by that control, with its
   label and option names as the page shows them ("$N$, the FFT length chosen in FFT length and window"); a symbol
   the program fixes gives its value or its source; a measured one says what it is measured from; no bubble defines
   a symbol by pointing at another bubble; and units and reference levels are stated. The Lock-in page's Filter
   bubble was the first written to this rule. The bubbles are written in LaTeX and converted to MathML with
   latex2mathml, so that the pages carry plain MathML: since that sweep, in the modules `info_tips_texts_*.py` of
   `scripts_archive/frontend_edits` (one per page group, applied by `info_tips_apply.py`), which also hold the texts that
   the pages' scripts write at run time, in plain text; the first bubbles are in `definition_bubbles.py`. A bubble
   with equations has the classes `info-pop info-math`. A bubble must follow the code: a change of what a quantity
   means changes its bubble in the same commit. A bubble is not placed inside an element whose text a script rewrites
   (`textContent` would remove the icon), such as the generator's level label.
6. **Terse pages.** The user asked that text too verbose for the page be folded into the bubbles: visible text keeps
   labels, values, short states and warnings, and explanations move behind an icon. So the Impedance page's notes under
   the reference resistor and the load standard sit in icons on their labels; a step not measured says only that (the
   stand-in rule is in the Fixture calibration bubble); the symbols under the equation show each definition's name, the
   full definitions in the bubble beside "where"; and the skipped steps' consequences are one warning line, "Not used:
   …", whose bubble holds the list (`imp-warnings`). The lock-in's note that it reads the unfiltered input ends the
   Demodulators bubble. The Calibration page explains each panel in its bubble (Section 22.5), and every page's Units
   choice in its own. A bubble that holds a list or other block content is a `div`, not a `span` inside a `p`: the HTML
   parser closes a `p` at a `ul`, which would put the list on the page.

### 9.4 The measurements tables in a fixed layout

The main page's measurements tables (the waveform's and the spectrum's, `showMeasurements` in `app.js`) once took
their column widths from their contents, so a long value, a cell with its unit appended or a text such as
"Difference frequency (CCIF)" widened a column and moved the whole table; the user asked for a fixed layout and chose
its rules. The tables sit in the main page's side column, 291 px wide in a 1600 px window.

1. **Widths that never follow the values.** Both tables have `table-layout: fixed` and one set of column widths, in
   characters of the monospaced font (`--mono`), given by a `colgroup`: a column of row labels 13 characters wide, in
   the system font, a long label wrapping onto further lines; and one column per channel, 10 characters for the value,
   right-aligned, and one of space. The widths change with the number of channels, the unit system and the
   calibration, and with nothing else. Two channels take 13 + 2 × 11 = 35 characters, 287 px, which the side column
   holds.
2. **The unit in the label where the channels share it.** Without a calibration, or with one that converts every
   channel alike, each row's channels share its unit, and the label carries it: "Level (dBFS)", "Noise density
   (dBFS/√Hz)", "THD (%)" and "THD (dB)". Where the calibration gives the channels different units (a channel in
   volts beside one left in full scale; `mtMixed`, decided from the settings alone), the labels carry none and every
   cell has a unit slot after its value, as wide as the longest unit the settings can give, counting a prefix on the
   units that take one (`mtUnitSlot`); in volts beside full scale that is "dBFS/√Hz", 8 characters, so a channel's
   column is 10 + 1 + 8 + 1 = 20 characters and the tables scroll.
3. **A value that does not fit.** A value is shown with its row's decimals, with fewer while it needs more than 10
   characters, then in scientific notation of 10 characters at most (`mtFit`: 123456789.123 Hz with two decimals reads
   `123456789`, 12345678901 reads `1.2346e+10`). The cell's tooltip holds the value to ten significant figures with
   its unit.
4. **More channels than the panel holds.** The tables sit in one box that scrolls sideways (`.mt-scroll`); the label
   column stays in place (`position: sticky`) on the panel's background, so the channel columns pass under it.
5. **Numbers only in the value columns.** The intermodulation rows are numbers: the method as a short code
   ("SMPTE/DIN", "CCIF", "Power", its full name in the tooltip) in the row "IMD method", then "Tone 1" and "Tone 2" in
   Hz, the IMD in % and in dB, and d2 and d3 in %. The RMS in dB is the row "RMS level".

The checks are in `frontend/checks/page_logic_check.js` ("the measurements tables in a fixed layout" and the physical
units): `mtFit`'s results, the shared columns, columns unchanged by values a million times larger, every value within
10 characters, the tooltip, the units in the labels in full scale (13, 11 and 11 characters, 35 in all) and the unit
slots with channels in different units (13, 24 and 24). `measure_table_shots.py` (`scripts_archive/measure_table`)
renders the side column in a headless Edge with two channels, values a million times larger, eight channels scrolled
and the intermodulation rows, and reports the widths and any cell whose content overflows (none).

The other tables of values follow the same rule (ui_audit.md, LAY-2 to LAY-9). A shared class, `table.fixed-values` in
`style.css`, gives a table the fixed layout in characters of the monospaced font, names and headings in the system
font and value cells that clip as the last resort; the page sets the columns' widths. The Generator page's output
readout table has a names column of 16 characters and one of 10 + 1 per output, its values fitted; the stream counters
tables (the main page's engine panel, the Generator's output) give each count 12 + 1 characters. The Meters page's
harmonics table takes its widths from the cells' number boxes, the fundamental's unit in its heading where the channels
share it; a meter's digits are sized from its box's fixed width and from the longest unit its setting can show (a
prefix counted on V and Pa), so they keep their size as the value or its prefix changes. The Impedance page's spot and
cursor tables are sized in characters of the monospaced font for values of up to 12 characters. The Filters page's
readouts carry their units in the rows' names and fit each value to the 10 characters a column holds in the side bar.
The Files page's tables keep within their panel, a long name cut with an ellipsis and shown whole on hover (the user's
choice).

The Lock-in page's readout and statistics tables follow the same rule. They had fixed widths already, but in
characters of the system font, while the numbers are drawn in the wider monospaced font, less 8 px of padding, so a
value in scientific notation ran into its neighbour. Both tables now take their widths in characters of the
monospaced font (the headings and the text cells keep the system font), each value column as wide as its widest
format and one character of space: R 11, R in dB 9, the phase 9, X and Y 12 (`-1.2345e-06` is 11 characters), the
reference 11 and the ENBW 10; in the statistics table the means and deviations 12 each. The values without a fixed
width are fitted to their columns as the measurements are (`lockinFit` in `lockin.js`: R in dB and the phase to 8
characters, the reference to 10, the ENBW to 9), the full value in the cell's tooltip; the Unit column cuts a long
unit with an ellipsis, its text in the tooltip. Each table is only as wide as its columns, not the panel's width (the
user: the readout table's "Input, reference" column stretched over the free room before "State"): "Input, reference"
is 20em wide, cut with an ellipsis and its full text in the tooltip, "State" follows it, and the readout table is
2.2em + 74ch + 8em + 20em + 7.5em, about 1135 px; the statistics table, its Unit column 8em, about 537 px. `lockin_units_check.js` checks `lockinFit`; `lockin_table_shots.py`
(`scripts_archive/measure_table`) renders both tables with the values of a laptop's microphone and with values too
long for their columns, and reports any cell whose content overflows (none).

### 9.5 A movable separator between the plots and each side bar

Every page lays out its plots and its side bars in one row, the side bars at fixed widths (320 px, the Impedance
page's calibration 470 px). The user asked for the boundary to be movable, provided it costs no performance;
`splitter.js`, loaded on every page before `header.js`, puts a separator between the plots and each side bar of the
row (the FRA, Impedance, Files and Sweeps pages have one on the left; the Sweeps page one on each side). The Generator
page, whose block diagram stands in a panel above its plots (Section 8.1), has one across the page instead (item 6).

1. **No cost while dragging.** While the separator is dragged only a guide line, 2 px in the accent colour, moves; the
   side bar takes its new width once, when the button is released, so the plots are laid out and drawn again once, as
   after a change of the window's size, and the main page sends the scope's width once.
2. **The width kept.** The width chosen is kept per page and side bar in the browser's storage
   (`scm-ui:<page>:side-width-<n>`, beside the folding boxes of `header.js`). A double click on the separator, or Home
   while it has the keyboard's focus, gives the side bar its usual width again; the arrow keys move the separator by
   16 px.
3. **Limits.** A side bar keeps at least 80 % of its usual width, since its forms are laid out for it, and the plots
   at least 400 px; a side bar takes at most 60 % of the row. A width kept from a wider window is held within the
   limits of the window as it is, and the width chosen comes back when the window does.
4. **A narrow window.** Where a page stacks its side bar above the plots (the FRA and Sweeps pages below 720 px, the
   Impedance page below 1100 px), the separator hides and the side bar takes the page's own width.
5. **Its look.** The separator lies in the 6 px gap of the row, shows the resize cursor, and a 2 px line in the accent
   colour while it is hovered or has the focus; it has the role `separator` and its width as `aria-valuenow`.
6. **A panel above the plots.** A page's panel of class `upper-panel` (the Generator page's diagram,
   framework_plan.md, Section 100.11) gets a separator across the page between it and the plots, in the column's 6 px
   gap, with the row-resize cursor: the same guide line while it is dragged, the panel's height on release, kept as
   `scm-ui:<page>:upper-height`, a double click or Home for the panel's own height, the arrow keys up and down by
   16 px; the panel keeps at least 120 px and the plots at least 240 px. Its role is `separator`, horizontal, with
   the panel's height as `aria-valuenow`.

`splitter_check.py` (`scripts_archive/splitter`) checks it in a headless Edge with the pages served from disk, the
Generator page's separator across the page included.

### 9.6 Clipped text shown whole on hover

The user's rule: wherever a text can be cut, resting the pointer on it shows the whole text. The pages cut text in
many places so that a line keeps its room (an ellipsis on a summary, a message line or a table cell, a clamp of two
lines, a table cell that clips, a text field narrower than its value), and most of them set a title of their own; the
rule closes the rest for every page at once. `header.js`, which every page loads, handles the pointer coming over an
element: for that element and up to three around it, the first that cuts its text (its content wider or taller than
its box where it hides the rest, `text-overflow: ellipsis`, or `-webkit-line-clamp`; for a text field, a value wider
than the field) and has no title of its own gets its whole text as its title, kept in `data-clip-title`; once the text
fits again on a later hover, that title is removed. A box that scrolls on either axis (`overflow: auto` or `scroll`,
such as the main page's side column and the column of plots) is never taken as cutting its text: it shows its content
by scrolling, and a box with `overflow-y: auto` also computes `overflow-x: auto`, so that a side column a few pixels
narrower than one of its lines would otherwise take the text of the whole column as its tooltip when the pointer rests
on a line in it. A title the page sets itself, on the element or nearer the pointer,
is never overwritten, and the lists keep their own routine (the selected option's text, above). Nothing runs until the
pointer moves over an element, and then only a few style reads, so the rule costs nothing while the page draws.

`clip_titles_check.py` (`scripts_archive/splitter`) checks it on every page in a headless Edge with the pages served
from disk: each element that can cut its text, with a text far too long for it, shows that text as its title on
hover; a text field longer than it shows, its value; a text that fits again loses the title; a title of the page's
own is kept; and every box that scrolls, given content wider than itself, gets no title when the pointer rests on a
line in it.

### 9.7 The Settings dialog shared by the pages

The gear beside the output indicator, on every page, opens a non-modal **Settings** dialog under it, in four sections:
Audio interface, Presets, Display and Engine (`web/settings.js`; plan Section 78, Figure 194 there; the Presets
section, its load window and its report window are in Section 36.6). Close, Escape or the gear
again closes it, and a change applies at once. `settings.js`, which every page loads second, after `display.js`,
builds the dialog at load, before `header.js`, so that the header wires its information icons with the page's.
`header.js` hands it the connection to send on, the page's own or the header's own where the page registers none, and
every state message, and says when the connection is lost: the dialog's lists and buttons are then off until the next
state.

**Audio interface.** For each direction a device list, with its Mode list, its Rate list and its Buffer list side by
side under it (`framework_plan.md`, Section 110.20): the device lists offer the ASIO drivers as "ASIO: " followed by
the driver's name, the Mode lists show ASIO while a driver serves the streams, and the Buffer list holds the driver's
sizes in frames there, otherwise Default and milliseconds, the size in use in its tooltip; while the lists hold a
driver, the ASIO Compatible logo stands beside them with an information icon that ends with Steinberg's trademark
sentence. Then Refresh the device list, Open input or Reopen input, and Open output or Reopen output; under them a reserved line
for the replies to the dialog's own requests, the input's and the output's on one line in the error or the caution
colour, and one for the refresh's note ("Device list refreshed: N inputs, M outputs.", for 6 s). The lists, the
modes with their words on Windows and Linux, the rates, the messages sent and the questions asked are those of
Sections 17.6 and 27.3 and plan Sections 61 and 62, moved here from the main page's Input and Output panels and the
Generator page's Output panel, which show the streams but choose nothing since plan Section 78. A page registers what
reopening the input restarts there (`ScmSettings.inputLosses`; the main page: the spectrum's average and the
spectrogram's history), which the question names. The main page's own processing buttons (Use Shared, raw; Use
Exclusive) send their mode through the dialog's path (`ScmSettings.inputMode`), asking the same questions. A reply
shows under the part of the page that sent the last request about its direction: in the dialog for the dialog's
requests, under the Input panel for the panel's own buttons. A reply to a request sent on the page's connection is
read with the page's number, one sent on the header's own connection with that connection's number, kept in a
tracker of its own (`ScmReplies.connection()`), so that the page's number stays the page's (Section 8.3); the X–Y
window, which loads no `replies.js`, shows every reply.

**Engine.** Shut down…, which asks first, with its reply on a reserved line under it (Section 8.3).

**Display.** The settings below apply to the pages of the same browser origin (protocol, host
and port). `display.js` reads `scm-display` in local storage and listens for changes from other tabs. If
storage is unavailable, the current page can still use the settings.

| Control | Stored value | Effect |
|---|---|---|
| Plot redraws | `redraw`, 0 (Automatic), 30, 20, 15 or 10 | Automatic draws changed plots on the next animation frame. A number limits the page's plot frames per second. |
| Low-power drawing | `lowPower`, false by default | Limits each canvas to one pixel per CSS pixel. At a device pixel ratio of two this quarters the pixel count. |

The limit applies to drawing. A message can still add a row to the spectrogram, samples to the lock-in
history or a value to a meter trend. The scope's `pixels` setting follows the native width, independent of
low-power drawing. Neither control changes sampling, recording or the engine's analysis settings.

The Generator page suspends its output preview while hidden and requests it again on return. The Meters
page requests the readout only when a panel or trend uses it. It keeps its meters and any open histogram
active while hidden. The Lock-in page continues accepting frames while hidden, subject to Hold and the
usual history limits. A return to the page refreshes the readouts from the newest snapshot.

A plot whose canvas was resized is drawn at once, in the resize observer's callback, rather than in the next frame the
setting allows (`request.now` of the scheduler): a resize empties the canvas, and the browser runs resize observers
after the frame's animation-frame callbacks, so a plot left for the next frame showed empty for a frame, and for as
long as a window or a separator was dragged. Only the resized plot is drawn then.

Checks of the dialog: `frontend/checks/settings_check.js` (every page loads `settings.js` second; the gear and the
three sections; opening and shutting; the display settings; the requests on the page's connection or the header's
own, and their replies; the lists off while the connection is lost; Shut down telling the header),
`page_logic_check.js` (the lists, modes, rates, questions, messages, replies, Open and Reopen, and Shut down, with the
main page) and `generator_page_check.js` (the Generator page's output line and summary).

### 9.8 Zooming a plot

The user asked for a way to zoom the plots, the ones that hold a result above all (a frequency response, a filter's
response, an impedance) rather than the live scope and spectrum: a magnifier button that, while it is on, turns a
rectangle dragged over the plot into the new view, and an Undo and a Home button. This section is the design; the code
follows it. The user decided the four choices it left open: the buttons sit in every plot's heading, plots stacked
over one axis share their x zoom, Zoom turns off after each rectangle, and the plots of results come first, the plots
that stream after them.

**Which plots.** Every plot drawn with `Plot` (`plot.js`) that is not the main page's scope, spectrum or spectrogram
or the generator page's preview, which keep their scale controls (Section 9.2) and their streams. The user has since
asked (2026-12-13) for the scope and the spectrum to have the zoom too; how it meets their scale controls, cursors and
trigger is in "The scope and the spectrum" below. The spectrogram and the generator's preview keep their scale controls
alone:

| Page | Plots | x axis | Shared x |
|---|---|---|---|
| FRA | magnitude, phase, group delay, coherence, SNR, distortion | log frequency | yes |
| FRA | impulse response; room decay | time; time | no |
| FRA | Nyquist or Nichols | equal scales (Nyquist); phase (Nichols) | no |
| Impedance | \|Z\|, phase, primary, secondary | log frequency | yes |
| Impedance | complex plane; strip chart | linear, Re and Im ranged apart as drawn; time (streams) | no |
| Filters | magnitude, phase, group delay | log frequency | yes |
| Filters | impulse; step | linear time; logarithmic time | no |
| Generator filter editor | magnitude, phase, group delay | log frequency | yes |
| Generator filter editor | pole-zero map | equal scales | no |
| Calibration | gain, phase (one heading) | log frequency | yes |
| Sweeps | one plot per quantity | the swept quantity | yes |
| Main page | correlation; spectrogram's row and bin slices | lag; frequency; time | no |
| Meters | trend (streams); histogram | time; value | no |
| Lock-in | strip chart (streams); X-Y; phasor | time; equal scales; equal scales | no |
| X–Y window | one input against another | equal scales, or each axis apart | no |

**The buttons.** At the right of the plot's heading, before its scale controls and window buttons, three buttons of
the browser's own kind showing glyphs of the icon font (Section 9): Zoom, the magnifier U+E71E; Undo, U+E7A7; Home,
U+E80F. All three code points are in Segoe Fluent Icons and Segoe MDL2 Assets alike (checked by drawing them from both
fonts on Windows 11); the fallback font `SCM Icons` gains the three, with outlines from Fluent UI System Icons, by
`frontend/tools/make_icon_font.py`, and its `unicode-range` lists them. Zoom is a toggle (`aria-pressed`) and shows its
state as a pressed button does; Undo is greyed while there is no step to undo, Home while the plot shows its own range.
Each has a title and an `aria-label`: "Zoom: drag a rectangle over the plot", "Undo the last zoom", "Show the whole
range". Their ids are the canvas's id followed by `-zoom`, `-undo` and `-home` (`fra-magnitude-zoom`); `fra-zoom`
stays the FRA impulse's Full record. Plots under one heading (the Calibration page's gain and phase) share one set:
Zoom arms the rectangle on each, the plot it is drawn on takes it, and Zoom turns off for both. The headings of the
result pages do not wrap: the cursor readout beside the buttons gives them room, cut with an ellipsis, as it does for
the other controls.

**The view.** A page draws a plot over a range it works out itself, from its settings, Auto and the data: the plot's
home range. While a plot is zoomed it is drawn over a view instead: for each axis the lowest and highest value shown,
in the axis's base units (Section 9.2), or "follow home" for an axis that is not zoomed. Each draw, the page hands the
plot its home range and the kind of each axis (linear, logarithmic, or equal scales for both) and draws over what the
plot returns, working out its grid and tick labels from that range rather than from its own; this is the one change
every page's drawing needs. The zoom keeps nothing in pixels, so a resize, a new pixel ratio or another unit prefix
keeps the view.

**Pixels to values.** With the plot area $w$ by $h$ pixels and an axis from $a$ to $b$, the value at the pixel $p$ from
the area's left (for y, from its bottom) is

$$v = a + \frac{p}{w}\,(b - a)$$

on a linear axis, and on a logarithmic axis, where both ends are positive,

$$v = a \left(\frac{b}{a}\right)^{p/w}.$$

The y axis counts pixels from the top, so $p = h - p_\mathrm{top}$ there.

**The rectangle.** While Zoom is on, the pointer is a crosshair over the plot area, and pressing the main button in it
starts a rectangle that follows the pointer, clipped to the area and drawn as a 1 px outline in the accent fill colour
(Section 9) without a fill, in an element laid over the canvas so that the plot is not drawn again while it moves.
Releasing the button decides, with $\Delta x$ and $\Delta y$ the rectangle's width and height in pixels:

1. $\Delta x \ge 5$ and $\Delta y \ge 5$: both axes take the rectangle's ranges.
2. $\Delta x \ge 5$, $\Delta y < 5$: the x axis alone takes its range; y keeps what it showed.
3. $\Delta x < 5$, $\Delta y \ge 5$: the y axis alone.
4. Both below 5 px: a click; nothing changes.

Zoom turns off once a rectangle has been taken (rules 1 to 3), so that each press of the magnifier gives one zoom
and the plot's own gestures return at once; to zoom further, press it again. Escape during a drag drops the rectangle
and turns Zoom off, as does Zoom pressed again before a drag; a click (rule 4) leaves it on. Escape is heard in the
capture phase, before a page's own Escape, and marked handled, so that it does not also shut the dialog that holds
the plot (the generator's filter editor); every plot whose Zoom is on hears it. The click that the browser sends
after the button's release belongs to the rectangle (or to the click of rule 4) and is kept from the page. The
secondary button is left to the browser. A view narrower than a
millionth of the home range on an axis is not taken, so that a slip of the hand cannot collapse an axis.

**Equal scales.** On a plot whose two axes must keep one scale (Nyquist, the pole-zero map, the lock-in's X-Y and
phasor), the rectangle's shorter side, in values per pixel, is widened about the rectangle's centre until both axes
have the same values per pixel, and rules 2 and 3 become a zoom of both axes about the rectangle's centre.

**Shared x axes.** Plots of one page marked "yes" above show the same quantity on x over the same home range, one
under another. A zoom of x in one of them gives all of them that x view; y is zoomed only in the plot where the
rectangle was drawn. Such plots keep one list of steps between them.

**Undo and Home.** Every rectangle taken is one step: the list keeps the views from before it, x of the plots that
share it and y of the plot it was drawn in. Undo goes back one step, whichever of the sharing plots it was taken in.
Home empties the list and draws every plot of the group over its home range again. A reloaded page starts at home:
views are not stored.

**New data and new settings.** A view stays while the values change: a new measurement, a filter being edited, more
points of a sweep, so that a zoomed detail can be watched as it changes. It is dropped, for that axis, when what the
axis shows changes: another quantity or unit system (the impedance's primary from resistance to inductance, the Units
list, a delay that is now a phase), a scale control of that axis pressed (Section 9.2), or the FRA page's Full record
switched. As built, the views dropped are: on the FRA page a plot's y when its unit changes (the Units list, the
stored response compared as a difference or a ratio, the group delay's view kept in seconds so that it outlives a
change between ms and µs), the phase's y when it is wrapped or unwrapped, the loop plot's view when Nyquist and
Nichols are switched or the ratio they are in changes, or a Range is chosen (the Nyquist plot's scale control), and
the impulse's view at Full record (or Fit gate), its y when its unit changes; on the Filters page the phase's y at
Wrapped; in the filter editor the map's view at another plane; on the Impedance page the primary's and secondary's y
at another representation; on the Sweeps page the shared x at another axis kind or unit, a plot's y at another unit.
Dropping a view also empties its group's list of steps. A plot whose x axis streams (a strip chart, the meters' trend)
stops following time while x is zoomed, and follows it again at Home; a y zoom alone keeps it following.

**Time that streams, as built.** Such a plot hands the zoom its home range in absolute time, ending at its newest value:
the Meters trend in the values' own times (seconds of the clock), the Impedance strip chart in the readings' times, the
lock-in strip chart in the history's frame times, and the spectrogram's bin slice in rows since its ring was last
reset times the row interval (`sg.total`). An x view is then a fixed stretch of that time, so that while x is zoomed
the picture holds still as values arrive, and its labels count back from the newest value (from now on the trend), so
that they say how long ago what is shown happened. The values after a view that ends before the newest are neither
drawn nor taken into the y range, except the first, which carries the line to the edge; a y axis that is not zoomed
keeps the page's own automatic range over the values in the time drawn. Values that leave the plot's buffer leave the
view empty. The spectrogram's ring starting again (another FFT length, row interval or channel) drops the bin slice's x
view, since its time starts again.

**The scope and the spectrum.** Each zooms on its own, its buttons in its heading before its scale controls. A zoom is
a view of what the plot receives: Time span, the trigger and its position, the Vertical range, the FFT and the
frequency lists stay as set, and a scale control pressed (Time span or Vertical range with their "-", "+" and Auto,
the lists From and To, the axis's kind, the spectrum's Top and Bottom) drops the view of its axis, as another unit
drops the y view. The scope's home is the time from the trigger over the span and the Vertical range (or Auto's); its
x is not a time that streams: it counts from each trace's trigger, so a view holds as traces come. The spectrum's
home is its frequency axis (logarithmic or linear) and its Top and Bottom.

- *The scope's detail.* The gateway sends a trace reduced to the plot's width (`pixels`, Section 8: above two values
  per pixel as minimum-maximum pairs), which a stretched view would show as coarse steps. As the user chose, while x is
  zoomed the page asks for the plot's width in device pixels times the span over the view's width, at most the trace's
  own samples and 32768, so that the part shown keeps a point or a pair per pixel; Home asks for the width again. The
  frames sent grow with the zoom, which a slow link feels. While the X–Y window is open, the page asks for at least
  every frame of the span when the gateway allows that many (Section 33.3).
- *The scope's persistence.* As the user chose, a y view is sent to the engine as the picture's level range, so that the
  picture stays sharp in level, and an x view crops the picture to the time shown and stretches it, coarser in time; the
  picture's width stays the plot's. A picture of the earlier range is not drawn once the range changes (its settings'
  number, Section 24.4), so the plot shows no picture until the engine's next one.
- *Cursors and the trigger.* The crosshairs' readouts and the trigger's level lines, with their handles and the edge
  markers of levels outside the view, follow the axes as drawn (`scopeMap`, `specMap`), so a level can be dragged on a
  zoomed scope; the drag does not start while Zoom is on.
- *The mark.* The mini legend takes the plot area's top left, so "zoomed" sits just right of it (plotLegend records
  its right edge).
- *The spectrum's drawing.* The traces, the octave bands (computed as at home and drawn in the view) and the band
  power's shading are drawn over the view's frequencies, the grid from `zoomFrequencyGrid`.

**A second y axis.** The Meters trend can show a second unit on a right-hand axis. A rectangle that takes y takes the
same rows of pixels on the second axis (`home.y2`, `yView2`); Undo, Home and the dropping of y act on both.

**Zoomed, not whole.** A plot drawn over a view shows "zoomed" at the top left of its area in the secondary text
colour on the plot area's colour, so that part of a range is not taken for all of it; the top right is where a held
plot shows "held" (usability review 6.8). The lock-in page places it otherwise (see Code below).

**What drops a view on the pages that stream.** The cross box's Lag range drops the correlation's x view, another
form of the cross-spectrum its y view; another kind of frequency axis drops the row slice's x view, another level unit
both slices' y views; the trend's span drops its x view, another pair of axis units its y views; the histogram's
range, Fit and units drop its x view, its Plot and scale lists its y view; the Impedance strip chart's span drops its x
view, another quantity its y view; the lock-in strip chart's time span drops its x view, its y scale control, another
quantity, other lines or another unit its y view; another unit drops the X-Y plot's and the phasor diagram's views.

**The grid under a zoom.** An axis that is not zoomed keeps its page's own grid. A zoomed logarithmic frequency axis
has the lines of `logTicks`: over a decade or more the 1, 2 and 5 of each decade, labelled as on the whole axis; over a
third of a decade to a decade the 1 to 9, each labelled to its digit (3k); below a third of a decade a linear grid
labelled to its step (1.25k). `Plot.gridX` leaves out labels that would overlap. A zoomed logarithmic y axis (the
Impedance |Z|; the Filters group delay, which is $\log_{10}$ of seconds drawn linearly) labels the 2 and 5 of a decade
only where a decade is at least 54 px tall: `Plot.roomY` keeps labels 16 px apart and works from the bottom, and 1 to 2
and 5 to 10 are $\log_{10} 2 \approx 0.301$ of a decade, so that a decade's label is never dropped for theirs. A zoomed
linear axis has the 1-2-5 step of `linearTicks`; a zoomed phase narrower than 135° leaves its 45° multiples for it.

**Other gestures on the plots.** The cursor readouts that follow the pointer keep working while Zoom is on, and read
the range as drawn; the Sweeps cursor searches only the points inside the plot area, and the Impedance complex plane's
cursor its axes as drawn (before, the values' extremes). The dragging that plots already have (the FRA impulse gate's
edges, the Filters page's corners on the magnitude plot) does not start while Zoom is on and returns with the
rectangle that turns it off; the click that pins the Impedance cursor is kept from the page when it ends a rectangle
or falls while Zoom is on. A zoom left the FRA impulse with a few samples in each pixel column, whose columns were
drawn unjoined and showed as dashes where the trace is steep; each column is now drawn from one extreme to the other
in the order they come and joined to the column before.

**Code.** In `plot.js`, a class `Zoom` made by `new Zoom(plot, {equal, group, onChange})`, kept as `plot.zoom`:
`view(home)`, with home = {x, y, xlog, ylog} and y2, y2log for a second y axis, returns {x, y, zoomed, xZoomed,
yZoomed, y2, y2Zoomed}, the range to draw and which axes are drawn over a view; `xAt(px)` and `yAt(py)` give the value under a pixel of the last draw; `reset(axis)` drops
an axis's view and its group's steps, drawing nothing; `undo()` and `home()` act on its group (`ZoomGroup`).
`zoomButtons(prefix, zoom)`, or with a list of a group's Zooms under one heading, wires the heading's buttons
`<prefix>-zoom`, `<prefix>-undo` and `<prefix>-home`, making them where the page's HTML has none. `linearTicks(a, b, n)`,
`logTicks(a, b)` and `zoomFrequencyTicks(a, b, pixelsPerDecade)` give the grid of any range, and
`zoomFrequencyGrid(P, range, log)` draws a zoomed frequency axis along x, so that the pages work their grids out from the
range they draw. The zoom buttons go into the plot's heading before its `.scales` group, else before its first single
`.scale` control (the lock-in's strip chart), else before its window buttons; a plot without a heading of its own (the
cross box's correlation, the spectrogram's two slices, the Meters trend and histogram) has an empty `.plot-head` above
its canvas for them. A page script declares no top-level name that `plot.js` declares: the Sweeps
page's own `logTicks` (the 1, 2 and 5 of each decade) replaced the one of `plot.js` until it was renamed `decadeTicks`.
`lockin.js` does not load `plot.js` (Section 9.2): both declare `class Plot`. As the user chose, it holds its own copy
of the zoom code, the section of `plot.js` from its heading to its end marker, the same text; the grids of zoomed
frequency axes stay after the marker, in `plot.js` only. Its own `Plot` draws "zoomed" with `zoomedMark(right, top)`
at the top right of the plot area, left of "held" while held, since the strip chart's names of its lines take the top
left; the phasor diagram puts it at the bottom right of its square, whose top corners hold the names and the unit.
The X-Y plot and the phasor diagram draw in a centred square, so their zooms are given a stand-in for the square's
place (`polarSquare`, `phasorSquare`) that each drawing updates. The square lies on whole pixels with an odd number of
them a side (`square` in `lockin.js`). The X-Y plot takes a value to the square's pixel centres, the view's ends to
those of its outer rows and columns, where the frame runs, and draws a grid line through the centre of the pixel its
value falls in. At home X = 0 and Y = 0 go to the centres of the middle column and row; a zoomed view with an axis in
it is moved by less than a pixel to put that axis on a pixel centre. A point with Y = 0, as at a phase of 0, thus lies
on the X axis, and one with X = 0 on the Y axis; the X-Y plot's stand-in is the square's outer pixels' centres. Lines
rounded to the nearest pixel and moved by a half had drawn the axes up to a pixel below and right of their values, and
such points showed above the X axis and left of the Y axis. `frontend/checks/lockin_units_check.js` checks the drawing
calls, and `frontend/checks/lockin_xy_axis_render_check.py` the pixels at display scales of 1, 1.5 and 2. Two checks:
`frontend/checks/zoom_logic_check.js`, in
Node against stand-ins, first compares the two copies' text and then runs on each: the pixel-to-value conversions on
both kinds of axis, the four rules of the rectangle, Zoom turning off after a rectangle, the equal scales, the shared
x, Undo, Home, the dropping of a view, Escape, the buttons alone and shared, the click after a rectangle, a second y
axis, an x axis that streams, and the grids; `frontend/checks/zoom_render_check.py`, in a headless Microsoft Edge with
a fresh temporary profile and no engine or gateway, serves the pages itself, gives the six pages of results and the
main (the scope, the spectrum, the correlation and the slices), Meters, Impedance (strip chart) and lock-in pages
made-up data, drags rectangles over their canvases with the mouse, checks each view against its rectangle within 1 px,
the shared x, the equal scales, the second axis, time that holds still while zoomed and follows at Home, the scope's
points asked for, the axes its cursor, trigger and persistence picture read, the views dropped and the page gestures
kept out, and saves a screenshot of each stage (`--pages` runs some of them).

**Order of work.** `Zoom` and its check; then the plots of results (FRA, Filters, the generator's filter editor,
Impedance, Calibration, Sweeps); then the main page's correlation and slices, the histogram, and the plots that stream.
Built so far: `Zoom` and both checks, the plots of results on all six pages, and the plots that stream and the others
in the table: the cross box's correlation, the spectrogram's slices, the Meters trend and histogram, the Impedance
strip chart, and the lock-in's strip chart, X-Y plot and phasor diagram; then, at the user's request, the scope and the
spectrum as "The scope and the spectrum" above describes. A zoomed scope's grid has a 1-2-5 step over the view on both
axes (time labelled on every other line, as at home); its points asked for are `scopePixels()`.

### 9.9 Plot areas that stay put

The user's rule: a plot's axes and grid are drawn once and stay; the data streaming in does not move them. A plot
area's left margin (and the right one of a second axis) holds its widest tick label (ui_audit.md, LCK-21, MTR-13,
MAIN-17), and the labels change width as an automatic range follows the data (a minus sign, one digit more), which
moved the plot area, its x axis and its grid sideways by a few pixels at such a draw: the user saw them "dither".
So the margins of the plots that stream are kept: `labelMargin` (`plot.js`, and `lockin.js` its own) takes a key
naming what the axis shows, and while the key stays the margin only grows. The keys: for the lock-in's strip chart,
the quantity, the demodulators drawn, the unit, the scale chosen, the history (a new one after Clear) and home or
zoomed; for its X-Y plot, the unit, the number of divisions, the history and home or zoomed; for the main page's
scope, the unit, the vertical range chosen (or Auto) and home or zoomed; for the Meters trend, each axis's unit and
home or zoomed; for the histogram, its quantity and scale, the unit and home or zoomed. A deliberate change (another
quantity, unit or range, or Clear) gives another key, whose margin starts from its own labels. The x axes of the
plots that stream were already fixed: their grid lines stand on the multiples of a step counted back from the newest
frame, at the same places whatever the data. The FRA page's impulse plot, drawn once for each measurement, keeps
the margin of its own labels. Checks: `lockin_units_check.js` (the strip chart keeps its margin when its labels get
shorter; after Clear it follows them again), `page_logic_check.js` (a range chosen back gives its own margin again)
and `meters_page_check.js` (`labelMargin` with and without a key).

With the plot area fixed, a plot that streams need not paint its axes at every frame. A `Plot` made with
`keepAxes` (in `plot.js` and in `lockin.js`'s own) paints only its plot area in `begin()`, its background, and then
the grid lines and traces the page draws into it; the tick labels, the units and a second axis's labels
(`marginText`) are recorded, and `frame()` paints the margins again with them only when what they hold differs
from the last frame painted into the canvas (its size, margins and colours, the texts and their places), after a
resize, or when the last frame drew into them besides (a stale line wider than the plot area, which then waits for
the margins to be painted). The backdrop is laid over whole pixels from the plot area's near edges to one pixel past
its far ones, where the grid's last lines lie, so that a frame comes out pixel for pixel as a full repaint draws it
(`keep_axes_bench.py`; performance_review.md, "Plot areas that stay put, and painting
only the plot area"), and no text is drawn twice, which would thicken it on an opaque canvas. Opted in: the main page's scope and spectrum, the lock-in's strip chart and the
Meters trend, the plots that redraw many times a second; every other plot paints whole, as before.

### 9.10 Floating dialogs have a title bar to move them by, with Close in it

The user asked for the dialogs to be movable, with a title bar that holds the close button where a dialog has one. The
pages' floating dialogs (`dialog.floating`: not modal, opened with `show()`, placed by their opener beside the button
that opened them) all begin with their title, an `h2`, and end with a row of buttons whose Close shuts them. So
`header.js`, which every page loads, gives them all the bar in one place (`titleBar`), and no page's markup changed.

1. **The bar.** The title spans the dialog's top, over the browser's padding of 1em, as a window's title bar does: at
   least 32 px high, in the page background (`--page`, `#F3F3F3`) with a divider in the plot frame's colour (`--frame`)
   under it, and the move pointer over it. It keeps the title's information icon where there is one, and it stays at
   the top while a dialog taller than the window scrolls (`position: sticky`). The styles are `h2.dlg-bar` and
   `button.dlg-close` in `style.css`.
2. **Close in the bar.** The dialog's own Close button, the button of its button row whose id ends in "close", moves to
   the bar's right end with its id and its listeners unchanged, so every page's code that shuts the dialog still does.
   It shows the close glyph of the Windows icon font (ChromeClose, U+E8BB; Section 9's icon font where Segoe is
   missing) without a frame, 40 px wide over the bar's height; under the pointer it turns red, in the pages' error
   colour (`SystemFillColorCritical` [U1]) with a white glyph, as a Windows window's close button does, and a little
   darker when pressed. Its name for screen readers and its tooltip are "Close". A row left without buttons goes: the
   knob, the FFT length and window, Settings, Preset loaded, Curve fit, both Automatic refinement dialogs and Plots. A
   row with other buttons keeps them at the dialog's foot: Start (Source, Tone generator), Refresh (Gain and
   microphone), Load (Load preset), Apply, Revert and Off (the filter editor), Apply and Off (the modulation editor),
   and Measure noise, Measure speech, Analyse recording and Cancel (STI levels). Escape shuts every dialog as before.
3. **Dragging.** A press of the left button on the bar, outside its buttons and the information icon, moves the dialog
   with the pointer until the button is released (the bar captures the pointer), and the dialog stays 8 px inside the
   window, the margin the openers keep. An information bubble of the dialog shuts at the press, since it would stay
   where it was. A press on the icon or on Close does what it did. The dialog keeps its new place while it is open; each
   opener places it again beside its button when it opens, as before (the user did not ask for places to be kept). A
   resize of the window, or a dialog grown by settings that appear, brings an open dialog back inside the window.
4. **The first focus.** Opening a dialog with `show()` focuses its element with `autofocus` or, without one, its first
   control in the document's order (the dialog focusing steps of HTML). With Close moved to the top, that control
   became the close glyph in six dialogs (Settings, Load preset, Preset loaded, both Automatic refinement dialogs and
   Plots), where a press of Enter or Space would have shut the dialog just opened. So the glyph is disabled while
   `show()` runs, and the focus goes where it went before the glyph moved, which the check below compares with the
   committed files for every dialog; Preset loaded, whose only control is Close, gives the focus to the glyph, as it
   gave it to Close at its foot. Opening Settings focuses its first information icon, which shows its bubble; it did
   so before.
5. **Dialogs built later.** The dialogs a script builds (the filter and modulation editors, Curve fit, both Automatic
   refinement dialogs, Settings and the preset windows) get their bar at their first `show()`, through a wrapper of
   `HTMLDialogElement.prototype.show` in `header.js`; the dialogs a page's markup holds get it when `header.js` loads.

Checks. `scripts_archive/dialog_bar/dialog_bar_shots.py` opens each dialog in a headless Microsoft Edge, the pages
served as files without a gateway: on the main page the knob, the FFT length and window, Gain and microphone,
Settings, Load preset and Preset loaded; on the Generator page Source, Tone generator, the filter editor and the
modulation editor; on the Lock-in page the knob; on the FRA page STI levels, Curve fit and Automatic refinement; on the
Sweeps page Plots and Automatic refinement (the Generator page's knob and FFT dialogs are the main page's markup and
were not opened there). Then it opens Settings, the filter editor and Curve fit again in a window 600 px high, where
they scroll. For each it checks that the title takes one line, that Close is in the bar, that the first focus is the
one before the glyph moved, that a drag of the bar with the browser's own mouse events moves the dialog by the
pointer's path (or up to 8 px from an edge), that a drag far past the top left corner stops 8 px inside, that a press
on the bar's information icon leaves the dialog in place, that the bar stays at the top of a scrolled dialog, and that
a click on the glyph shuts the dialog. It also places the Tone generator dialog against the right edge of a window
1600 px wide and narrows the window to 1280 px: the dialog comes back to 8 px inside. All 128 checks pass, and the
screenshots of every dialog, with the glyph under the pointer and scrolled, were looked at. The pages' node checks
(`frontend/checks/*.js`, 29 of them) pass. Two earlier runs failed on whole pages (no title bar on any of a page's
dialogs, an opener that threw) while another session's screenshot script used the same fixed ports, those of
`knob_shots.py`; a third could not start its file server for that reason. The script now takes ports of its own.

### 9.11 A positive entry in a level field that takes only values at or under 0 dBFS is taken as its negative

A number field that sets a level in dBFS and takes only values at or under 0 carries the attribute `data-negative-level`
(framework_plan.md, Section 124, Table 310). While the field's `max` is 0 or less, an entry above 0 is taken as its
negative when it is committed: `units.js` listens at the document, in the capture phase, for `change` and for a key
press of Enter, puts a minus sign before the text, and sends an `input` event, so that the field shows the negative
value and the page's listeners read it. An empty field, 0 and a negative value stay as typed, and so does any value
while the field's top lies above 0, as a level in dBV or dBu can have. Values a page writes itself are not touched. A
new level field of this kind takes the attribute; a field without it keeps every entry as typed. Checks:
`frontend/checks/negative_levels_render_check.py`.

### 9.12 The Nyquist pop-up shared by the FRA page and the Impedance page

`frontend/web/nyquist_popup.js` draws curves of the imaginary against the real part in a floating dialog (Section 9.10),
on equal scales with the zoom (Section 9.8), with a view fitted to the curves, a dot at each decade of frequency and,
behind a switch, the curves coloured by frequency through a map of `colormaps.js` (framework_plan.md, Section 144.7). A
page loads it after `plot.js`, `units.js` and `colormaps.js`, links `nyquist_popup.css`, puts a button Nyquist… in a
plot's heading and mounts the module once. `NyquistPopup.mount(o)` builds the dialog and returns
`{open, close, draw, isOpen, plot}`; the page calls `draw()` wherever it draws its plots again, and the pop-up draws
only while it is open. Without a document, as in the Node checks' stand-in pages, it returns a handle that does nothing.
Its Range list, switch and map carry `data-persist`, so that `header.js` keeps them per page. The accessor `o` holds:

1. **`id`, `title`, `info`, `button`.** The prefix of the dialog's element ids (`fra-nyq`, `imp-nyq`), its title, the
   text of its information bubble, and the button that opens it.
2. **`ranges`.** The Range list's keys: `curves` (fitted to the curves), `circle` (holding the unit circle) and the
   half-widths `2`, `5` and `20` on the shorter side. A list of one key is left out.
3. **`curves()`.** The curves in drawing order, the last on top, each
   `{f, re, im, colour, dash, dots, flags, main, labelled}`: the frequencies in Hz, the real and imaginary parts (null
   where there is none), a CSS colour, a dashed line, a dot at each point, the points flagged (drawn as rings in the
   warning colour), whether the page's cursor counts the curve's points (one curve at most), and whether its marks of
   the decades carry their frequencies.
4. **`unit()` and `labels(unit)`.** `{base, si}`: the unit of both axes and whether an SI prefix is chosen from the
   view's reach; and the two axes' names for the unit with its prefix.
5. **`critical()`.** Null, or `{x, label}`: the critical point on the real axis, drawn with the unit circle.
6. **`cursor()`, `hover(i)`, `leave()`, `click(i)`.** The page's cursor, an index of the main curve's points or null;
   the pointer nearest the main curve's point i, the pointer leaving the plot, and a click there (optional), each of
   which the page turns into its own cursor's rules.
7. **`readout(i, point)` and `empty()`.** The readout's HTML at the cursor, point being `{f, re, im}`; and the plot's
   message when no curve has a point.

The FRA page gives every measurement shown in the history as its magnitude plot draws it, the curve fit's response and
the critical point of Loop margins; the Impedance page gives the corrected impedance, and the uncorrected one and the
T/S fit's while they are ticked, in ohms with prefixes. Checks: `frontend/checks/nyquist_popup_check.js`, the two pages'
Node checks and `frontend/checks/nyquist_popup_render_check.py` (framework_plan.md, Section 144.7).

## 10. Results computed by the engine: the results mapping

The engine computes the oscilloscope traces and the spectra of a capture stream itself and publishes them in shared
memory; the gateway forwards them to the page instead of computing them. One implementation then serves the page, the
recordings, the frequency-response measurements and later the MCA, and the gateway's NumPy code stays as the
reference that checks the engine's results. The engine creates one results mapping for the capture stream it
processes, under a fresh name for each run, and writes that name into the state record's field `results_mapping`
(empty while there is none). The structures are defined in `../../engine/src/results_layout.h`, and
The diagnostic `layout_dump.cpp` should print them for clients in other languages.

**Header**, 4096 bytes:

| Offset | Field | Type | Content |
|---|---|---|---|
| 0 | `magic` | 8 bytes | `SCMRES01`, written last, so a reader that sees it sees a complete header |
| 8 | `layout_version` | 32-bit unsigned | 8 (version 2 added the fields from offset 128 of the result buffer; version 3 added slot 8, `harmonics`, after the others, and widened the meters' rows from 32 to 48 values, Sections 26.2 and 26.6; version 4 gave the `fra` slot an eleventh row, the SNR, and the `impulse` slot a second channel, the noise impulse, Section 13; version 5 added slot 9, `scope_average`, Section 31; version 6 carries the stepped-sine table in windows, plan Section 57; version 7 added slot 10, `xy_persist`, after the others, Section 33.5; version 8 added `PersistResultInfo`'s `frames_held`, Sections 24.4 and 33.5; version 9 fills it in the scope's pictures too, the traces the picture holds, Section 24.4 and plan Section 81; version 10 gives each step of the stepped sine its own dwell and adds `FraResultInfo`'s `dwell_max_s`, Section 13 and plan Section 90; version 11 added slot 11, `rec_trigger`, after the others, Section 15.6; version 12 added slot 12, `zoom`, after the others, Section 40.1; version 13 gave the `fra` slot two rows more, the drive of each point and the automatic level's mark, Section 13.11). The current version is 13 |
| 12 | `slot_count` | 32-bit unsigned | Result slots in use |
| 16 | `total_bytes` | 64-bit unsigned | Size of the mapping |
| 24 | `engine_pid` | 32-bit unsigned | Process ID of the engine |
| 32 | `analysis_missed_frames` | 64-bit unsigned, atomic | The input frames the engine's live analysis lost, overwritten in the stream's ring before its readers read them (the filtered and the raw reader), since the analysis started or the input's counters were last reset (code 66); written at the poll after it changes; 0 from an engine before this field (framework_plan.md, Section 134.4) |
| 64 | `slots` | 13 × 64 bytes (`kMaxResultSlots`) | The slot directory below |

**Slot directory entry**, 64 bytes:

| Offset | Field | Type | Content |
|---|---|---|---|
| 0 | `kind` | 32-bit unsigned | 1 scope, 2 spectrum, 3 frequency response, 4 lock-in snapshot, 5 impulse response, 6 meters, 7 input filter (Section 20.3), 8 the scope's persistence (Section 24.4), 9 harmonics (Section 26.2), 10 the scope's triggered average (Section 31), 11 the X–Y picture (Section 33.5), 12 the recording trigger (Section 15.6), 13 the zoom spectrum (Section 40.1) |
| 4 | `stream_slot` | 32-bit unsigned | The capture stream slot the results come from |
| 8 | `offset` | 64-bit unsigned | Offset of the slot's control block from the start of the mapping |
| 16 | `buffer_bytes` | 64-bit unsigned | Bytes of one buffer: 256 plus 4 × `max_channels` × `max_points`, rounded up to 64 |
| 24 | `max_channels` | 32-bit unsigned | Channels a result can hold |
| 28 | `max_points` | 32-bit unsigned | Values per channel a result can hold |
| 32 | `name` | 24 bytes | `scope`, `spectrum`, zero-terminated |

The first version has two slots: slot 0 `scope` and slot 1 `spectrum`, the latter with room for one row more than
the stream has channels, for the cross-spectrum. A slot is a 64-byte control block whose first
8 bytes are the count `published` (64-bit unsigned, atomic), followed by buffer 0 at `offset + 64` and buffer 1 at
`offset + 64 + buffer_bytes`. A buffer is a 256-byte header followed by 32-bit float values, channel after channel.

**Result buffer header**, 256 bytes:

| Offset | Field | Type | Content |
|---|---|---|---|
| 0 | `seq` | 64-bit unsigned, atomic | Odd while the engine writes the buffer; 2 × `number` when it is complete |
| 8 | `number` | 64-bit unsigned | Results of this slot published so far, this one included |
| 16 | `kind` | 32-bit unsigned | As in the slot directory |
| 20 | `channels` | 32-bit unsigned | Channels in the values (all channels of the stream) |
| 24 | `points` | 32-bit unsigned | Values per channel |
| 28 | `flags` | 32-bit unsigned | Bit 0: minimum-maximum pairs; bit 1: triggered; bit 2: the frames used contain a break; bit 3: the linear average is complete; bit 4: the scope has taken its single trace and waits to be armed; bit 5: the last row is the cross-spectrum of a channel pair, and `channels` counts it; bit 6: the average is held, and this result stays until it continues; bit 10, with bit 5: channel $b$ of the pair is taken with the opposite sign, $G_{ab} = -X_a^{*} X_b$, in the cross row and in the correlations (framework_plan.md, Section 85.6) |
| 32 | `first_index` | 64-bit unsigned | Input index of the first frame used |
| 40 | `end_index` | 64-bit unsigned | Input index after the last frame used |
| 48 | `trigger_time` | 64-bit float | Scope: the trigger as a fractional input index; for an untriggered trace, the place where the trigger would be |
| 56 | `x0` | 64-bit float | Scope: time of the first value relative to the trigger, in s, $(\mathrm{first\_index} - \mathrm{trigger\_time})/f_s$; spectrum: frequency of the first value, 0 Hz |
| 64 | `dx` | 64-bit float | Spacing of the values in s or Hz; for minimum-maximum pairs, the time one pair spans |
| 72 | `sample_rate` | 64-bit float | Hz |
| 80 | `segments` | 64-bit unsigned | Spectrum: segments in the average |
| 88 | `window` | 32-bit unsigned | Spectrum: 0 rectangular, 1 Hann, 2 Blackman-Harris (4 terms), 3 SciPy's flat top, 4 Blackman-Harris (7 terms), 5 HFT90D, 6 HFT116D, 7 HFT144D (Heinzel's flat tops; framework_plan.md, Section 63), 8 Albrecht's minimum-sidelobe window, 7 terms (Section 63.8) |
| 92 | `average` | 32-bit unsigned | Spectrum: 0 linear, 1 exponential, 2 peak hold, 3 latest segment |
| 96 | `average_count` | 32-bit unsigned | Spectrum: the count $N$ of the average |
| 100 | `scaling` | 32-bit unsigned | Spectrum: 0 power in dBFS, 1 density in dB relative to FS²/Hz |
| 104 | `enbw_bins` | 64-bit float | Spectrum: the window's equivalent noise bandwidth in bins |
| 112 | `nfft` | 32-bit unsigned | Spectrum: segment length in frames |
| 116 | `trigger_channel` | 32-bit unsigned | Scope |
| 120 | `trace_frames` | 64-bit unsigned | Scope: frames in the trace before any reduction to pairs |
| 128 | `cross_form` | 32-bit unsigned | Spectrum: 0 no cross row, 1 the magnitude $\lvert G_{ab} \rvert$, 2 the real part $\max(\mathrm{Re}\,G_{ab}, 0^+)$, 3 and 4 the correlation against lag (Section 30.1), 5 the real part with its sign, linear (plan Section 96) |
| 132 | `cross_a` | 32-bit unsigned | Spectrum: channel $a$ of the pair, $G_{ab} = X_a^{*} X_b$ |
| 136 | `cross_b` | 32-bit unsigned | Spectrum: channel $b$ |
| 140 | `hop` | 32-bit unsigned | Spectrum: frames between segment starts |
| 144 | `equivalent_segments` | 64-bit float | Spectrum: the equivalent number of averaged segments (Section 11.2) |

**Reading a result.** The engine never waits for a reader:

1. Load `published` with acquire ordering. If it is 0, there is no result yet.
2. Take buffer $b = (\mathrm{published} - 1) \bmod 2$, load its `seq`, copy the header and the
   `channels` × `points` values, and load `seq` again.
3. The copy is good if both loads are equal, even and not 0; otherwise start again at step 1. The engine writes into
   the other buffer, so a reader is overtaken only if two results are published during one copy, which at display
   rates does not happen in practice.

The writer's side is `results_begin` and `results_publish`, and a C++ reader is `results_read`, all in
`results_layout.h`.

**Values.** A scope value is in full-scale units (full scale = 1); value $i$ lies at $x_0 + i\,\Delta x$ seconds from
the trigger. With minimum-maximum pairs, `points` is twice the number of pairs, the values alternate minimum and
maximum, and pair $j$ covers the time from $x_0 + j\,\Delta x$ to $x_0 + (j + 1)\,\Delta x$. Because the trigger time
is fractional, the trace is not resampled: a page that places value $i$ at $x_0 + i\,\Delta x$ shows a trace that does
not jitter by a frame. A spectrum value $i$ belongs to the frequency $i\,\Delta x$ Hz, from 0 Hz to $f_s/2$. In the
power scaling it is $10 \log_{10}(2P)$ with $P$ the one-sided power in the bin in FS², so that a sine of peak amplitude
$A$ centred on a bin reads $20 \log_{10} A$ and a full-scale sine reads 0 dBFS; a sine between bins reads lower by the
window's scalloping loss, and noise of density $S$ reads $10 \log_{10}(2 S\,\mathrm{ENBW}\,\Delta f)$. In the density
scaling it is the one-sided density $10 \log_{10} S$ in dB relative to FS²/Hz; no page asks for it, since the main
page's density view converts the power scaling itself (plan, Section 60). A bin with no power reads $-300$. The
cross row, when flag bit 5 is set, follows the channels' rows in the same scaling: $10 \log_{10}(2\lvert G_{ab}\rvert)$ or
$10 \log_{10}(2\,\mathrm{Re}\,G_{ab})$ in the power scaling, with $G_{ab}$ one-sided in FS², so that a sine common to both
channels compares with the channels' rows, and $-300$ where the value is not positive. Cross form 5 writes the
real part with its sign as the linear value whose $10 \log_{10}$ form 2 would write, $2\,\mathrm{Re}\,G_{ab}$ in FS² in
the power scaling ($\mathrm{Re}\,G_{ab}$ in FS²/Hz in the density scaling), so that the main page's linear Level axis can
draw it below zero (plan Section 96).

**Rates.** The engine's processing thread polls the stream every few milliseconds. It publishes at most one scope trace
per poll, the earliest that is ready, and a spectrum whenever new segments have entered the average, but not more
often than once per `min_publish` (Section 11). The page's display rate is the gateway's business: it reads the latest
result of each slot when it sends.

## 11. The oscilloscope and the spectrum in the engine

The live processor, `../../engine/src/live.h`, reads the capture stream with the reader of Section 2, feeds each
continuous piece to the trigger and to the spectrum, starts both again at every break, and publishes into the results
mapping. One thread of the engine calls it and also applies every settings command, so the settings need no lock and
the capture thread is never touched.

### 11.1 The trigger

The trigger works on the stream's 64-bit index (`../../engine/src/trigger.h`). A trigger time is a fractional index:
the crossing is interpolated linearly between the two frames that straddle the level.

| Type | Code | Fires when | Parameters |
|---|---|---|---|
| Edge | 0 | The signal crosses `level`, rising, falling or either; it re-arms only after going back beyond `level` minus (or plus) `hysteresis` | channel, slope, level, hysteresis |
| Window | 1 | The signal leaves the band from `low` to `high` (or enters it); arming needs the signal `hysteresis` inside the band (or outside it) | channel, low, high, exit or enter, hysteresis |
| Pulse width | 2 | A pulse above `level` (or below it, for a negative pulse), timed from its leading to its trailing crossing, is shorter than `width_min`, longer than `width_max`, inside the two or outside them; the trigger time is the trailing crossing | channel, level, hysteresis, polarity, condition, width_min, width_max |
| Generator | 3 | The engine's own tone passes the trigger phase: the input index $n_\mathrm{in} = n_\mathrm{out} + \Delta$ of the output index at which the tone's 64-bit phase equals it; no input is examined, so a response buried in noise still stands still | tone, phase, and the offset $\Delta$ (command 35) |

| Mode | Code | Behaviour |
|---|---|---|
| Auto | 0 | A triggered trace when a trigger comes; an untriggered trace of the newest frames when none has come for the auto time-out |
| Normal | 1 | Triggered traces only; the last one stays |
| Single | 2 | One triggered trace, then the scope stops (flag bit 4) until it is armed again (command 31) |
| Free | 3 | The newest frames, no trigger |

A trace spans `span` frames, of which `pre` lie before the trigger. A trigger with fewer than `pre` frames before it in
the stream is not taken, and after a trigger is taken, triggers within `holdoff` frames are ignored. While a taken
trigger waits for its frames after the trigger, later triggers are ignored too, so the engine shows the first trigger
after each trace. A trace longer than the result's `max_points` values is reduced to `max_points` / 2
minimum-maximum pairs, so the gateway can ask for twice the plot's width in pixels and send what it receives.

### 11.2 The spectrum

The spectrum is Welch's method with the conventions of `scipy.signal.welch` (`../../engine/src/spectrum.h`):
periodic windows, the mean of each segment removed, segments of `nfft` frames advanced by the hop. The window, the
transform and the averages are computed in double precision, so the analysis adds a floor far below that of a
24-bit converter; the engine agrees with `scipy.signal.welch` to about $10^{-10}$ and with `scipy.signal.csd` to
about $10^{-13}$, relative to the largest value. For distortion products near a strong tone, the 7-term
Blackman-Harris window (code 4; Albrecht 2001) has sidelobes of $-180.4$ dB, where the 4-term window's reach
$-92$ dB. The averages:

| Average | Code | Behaviour |
|---|---|---|
| Linear | 0 | The mean of the segments since the last clear; with a count $N > 0$ it stops at $N$ segments and sets flag bit 3 |
| Exponential | 1 | The mean while fewer than $N$ segments have come, then each new segment weighted by $1/N$ |
| Peak hold | 2 | The largest value of each bin since the last clear |
| Latest | 3 | The latest segment only |

**The equivalent count.** The result's `equivalent_segments` is the number of independent segments a linear mean
would need for the same scatter. The first $N$ segments have equal weights in either mean. After that, each
exponential update scales the sum of squared weights $q$ by $(1-\alpha)^2$ and adds $\alpha^2$, where $\alpha=1/N$.
The equivalent count $1/q$ starts at $N$ and approaches $2N-1$. With overlap, two segments $s$ samples apart count
by $\rho(s) = \mathrm{OC}(s)^2$, the square of the window's overlap correlation at that distance, so that
$q = \sum_m \sum_l v_m v_l\, \rho(t_l - t_m)$ over the weights $v$ and the first samples $t$ of the segments in
the average, kept as each one enters (framework_plan.md, Sections 84.4 and 101.2); segments after a break, the
vector average's triggered ones among them, count independent of those before.

**Holding.** A held average keeps forming segments on the hop grid but adds none, and its last result stays
published with flag bit 6; continuing adds again. "Until stopped" is the linear average with $N = 0$, held and
continued by command 38.

**The cross-spectrum.** With a pair of channels set (command 37), the average of $G_{ab} = X_a^{*} X_b$ is kept from
the transforms already made, with the same weights (peak hold averages it linearly), and published as one more row.
Noise that the two channels do not share averages away as $1/\sqrt{m}$: from 4 to 400 segments the engine's floor
for independent noise fell by 10.1 dB (10 dB expected) in its check.

### 11.3 Commands

These codes extend the table of Section 5. The target is the capture stream slot (the engine's first input in the
first version). Times are given in seconds and converted to frames by the engine.

| Code | Name | Arguments | Results | Effect |
|---|---|---|---|---|
| 30 | `SCOPE_SET` | `args[0]` span (s), `args[1]` fraction of the span before the trigger (0 to 1), `args[2]` level, `args[3]` hysteresis, `args[4]` holdoff (s), `args[5]` auto time-out (s), `args[6]` window low or pulse `width_min` (s), `args[7]` window high or pulse `width_max` (s); `iargs[0]` = type + 256 × slope + 65536 × mode + 2^24 × (window: 0 exit, 1 enter; pulse: condition) + 2^32 × (pulse: 1 negative), `iargs[1]` trigger channel, `iargs[2]` `max_points`, `iargs[3]` generator trigger: tone number (0 to 3) + 256 × the trigger phase in 1/65536 of a cycle | `results[0]`: span in frames | Sets the scope and arms it |
| 31 | `SCOPE_ARM` | none | none | Arms the scope again; in single mode it takes its next trace |
| 32 | `SCOPE_OFF` | none | none | Stops publishing traces |
| 33 | `SPECTRUM_SET` | `args[0]` overlap (0 to 0.96875, a hop of at least `nfft`/32 frames; framework_plan.md, Section 132), `args[1]` shortest time between two published spectra (s); `iargs[0]` `nfft` (16 to 524288), `iargs[1]` window code (0 to 8), `iargs[2]` average code + 256 × scaling, `iargs[3]` count $N$ | `results[0]`: bin spacing (Hz), `results[1]`: the hop in frames | Sets the spectrum and starts the average again; the hop is $\mathrm{round}(n_\mathrm{fft}(1 - \mathrm{overlap}))$, at least 1 (`welch_hop_from_overlap`), the same rule as the page's |
| 34 | `SPECTRUM_CLEAR` | none | none | Starts the average again |
| 35 | `DELTA_SET` | `args[0]` the offset $\Delta$ in frames, $n_\mathrm{in} = n_\mathrm{out} + \Delta$, as the loopback probe measures it. For a measurement `iargs[0..3]` give input generation, input session, output generation and output session. Manual settings leave them zero | none | Sets the offset used by the generator trigger and lock-in. Rejects a measurement if either stream changed |
| 36 | `SPECTRUM_OFF` | none | none | Stops publishing spectra |
| 37 | `SPECTRUM_CROSS` | `iargs[0]` form (0 off, 1 magnitude, 2 real part, 5 the real part with its sign, linear; 3 and 4, the correlations, are refused as out of range: Section 41), `iargs[1]` channel $a$, `iargs[2]` channel $b$, `iargs[3]` not 0: channel $b$ taken with the opposite sign (framework_plan.md, Section 85.6) | none | Adds the cross-spectrum row (or removes it) and starts the average again; with `iargs[3]` the result carries flag bit 10 |
| 38 | `SPECTRUM_HOLD` | `iargs[0]` 1 to hold, 0 to continue | none | Holds or continues the average; holding publishes the current average once with flag bit 6 |
| 39 | `PERSIST_SET` | the picture's size, flags, length, rate and level ranges | `results[0]`: the generation | Sets the scope's persistence and clears its picture (Section 24.3) |

### 11.4 What the engine executable does with them

The functions exist in the engine core; wiring them into the engine executable is the command path's part
(Section 1):

1. After opening the capture stream, create the results mapping with `host_create_results(&host, capture_slot,
   max_scope_points, max_nfft, ...)` (for example 131072 points and 524288), which also writes its name into the state
   record, and set up the processor with `live_init(&live, &host.slots[capture_slot].views, results, 0, 1,
   max_trace_frames, max_nfft)`, with `max_trace_frames` the longest span (10 s of frames, at most the input ring less 0.1 s: `live_max_trace_frames`).
2. In the thread that executes the commands, call `live_poll(&live)` at least every 5 ms.
3. Execute codes 30 to 36 in that thread by filling a `LiveScopeSettings` or a `WelchConfig` and calling
   `live_set_scope`, `live_scope_arm`, `live_scope_off`, `live_set_spectrum` (with the hop from
   `welch_hop_from_overlap`), `live_spectrum_clear`, `live_spectrum_off`, `live_spectrum_cross` or
   `live_spectrum_hold`. For the generator trigger, fill `ref_index0`, `ref_phase0` and `ref_step` of the trigger from
   the tone's state (its source's `ToneState`, read when the tone is set, as `tone_set` in `gen_commands.cpp` knows
   it) and `ref_delta` from command 35.

## 12. The generator's sources

The generator (`../../engine/src/generator.h`) computes every output frame from its index and the settings alone, so
any client can recompute the stimulus of any frame. Amplitudes are peak values in full-scale units, noise levels are
root-mean-square values, and times are frames of the output index. Each source has a channel mask, a start and a stop
index with raised-cosine ramps, and an optional burst gate (on for a number of frames out of every period).

| Source | Signal | Settings |
|---|---|---|
| Tone | Sine from a 64-bit phase accumulator; a frequency change at a given index keeps the phase continuous | frequency, amplitude, phase |
| Stepped sine | A schedule of tones, each with settling time, measuring window, ramps and a gap, each starting at phase 0; each step's window has a length of its own, and step $k$ starts at the sum of the steps before it (`StepSchedule::begin`) | frequencies, amplitude, settle, a dwell per step (`gen_add_stepped_sine_dwells`; `gen_add_stepped_sine` gives every step the same), ramp, gap |
| Noise | White, uniform or Gaussian, a function of (seed, index) | rms, seed, Gaussian or uniform |
| Pink noise | $-3$ dB per octave from $f_s/2^{17}$, Voss-McCartney with rows that are functions of the index | rms, seed |
| Wave | Band-limited square or pulse (duty = width), triangle (duty = symmetry) or sawtooth; the correcting kernel stops at about $-140$ dB, and the check measures aliases at about $-177$ dB | shape, frequency, amplitude, duty, phase |
| DC | A constant, only on request | value |
| Sweep | Exponential, synchronized exponential (whole cycles of $f_1$ in $L$, harmonics in phase) or linear, with fades, once or repeated | $f_1$, $f_2$, length, amplitude, fade, period |
| Table | A table played frame by frame (exact), or as one cycle of a waveform at any frequency: by synthesis of its harmonics from the phase, limited to $0.45 f_s$ (error $-139$ dB, no aliases above $-175$ dB in the check), or, for previews only, by linear or cubic interpolation ($-59$ and $-98$ dB for a 64-point sine) | table, play mode, frequency, amplitude |
| Periodic noise | White, pink or IEC 60268-16's speech spectrum (Section 13.6) in a band, on the bins of a period of $2^k$ frames, random phases, exact rms | period, band, rms, seed |
| Multitone | Tones on the bins of a period of $2^k$ frames, with Schroeder, random or zero phases | period, frequencies, amplitudes, phases |
| Maximum-length sequence | Period $2^m - 1$, values $\pm$ amplitude, orders 2 to 20 | order, amplitude |
| Stream | Frames a client writes ahead into a playback ring (Section 12.1), one per output frame, up to 8 channels each on its own outputs; not a function of the index | the ring, each channel's outputs and gain, the ramp |

**Precision.** Every source is computed in double precision and rounded once to the 32-bit float output, whose
rounding lies about 150 dB below the amplitude, under the step of a 24-bit converter (about $-138$ dBFS). Sines come
from the exact sine of the 64-bit phase, not from the interpolated table of `nco.h` (whose worst error,
$2.9 \times 10^{-7}$, is $-131$ dB); tables built from spectra use the double-precision inverse FFT (the floor between
the lines of a multitone is $-172$ dB of a tone); a tone's largest other line in the check is $-176$ dB. Conversion to
an integer device format rounds without dither; for 16-bit devices, whose step is $-96$ dBFS, dither is the next
question.

**Commands for the sources.** Code 20 (`TONE_SET`) and 21 (`TONE_OFF`) of Section 5 cover tones. The other kinds take
these codes, with the source number (0 to 7, separate from the tone numbers) as target:

| Code | Name | Arguments | Effect |
|---|---|---|---|
| 40 | `SOURCE_SET` | `iargs[0]` kind (4 pink, 5 wave, 6 DC, 7 sweep, 8 periodic noise, 9 multitone, 10 maximum-length sequence, 11 pass-through and 12 control output with the arguments of Section 23.1, 13 arbitrary table `SRK_TABLE`, 14 file playback `SRK_STREAM` of Section 12.1: `args[1]` an overall gain (0 to 10), `args[5]` the ramp, `iargs[1]` the outputs the client means to use, `iargs[2]` the ring's number) + 256 × sub-kind (wave: 0 square, 1 triangle, 2 sawtooth; sweep: 0 exponential, 1 synchronized, 2 linear; periodic noise: 0 white, 1 pink, 2 speech of IEC 60268-16; multitone: 0 Schroeder, 1 random, 2 zero phases; table: 0 cycle harmonic up to 4096 samples, 1 native rate loop up to 262 144 samples, 2 native rate one-shot), `iargs[1]` channel mask, `iargs[2]` seed, period ($2^k$), order, or table load number (kind 13), `iargs[3]` number of tones (multitone); `args[0]` frequency or $f_1$ or band low, `args[1]` amplitude or rms, `args[2]` duty, `args[3]` $f_2$ or band high, `args[4]` length (s), `args[5]` fade or ramp (s), `args[6]` repeat period (s, 0 once), `args[7]` phase (rad); multitone frequencies and amplitudes in `text` as up to 4 pairs | Starts the source with a ramp, or replaces it with a cross-fade |
| 41 | `SOURCE_OFF` | none | Ramps the source out |
| 42 | `SOURCE_BURST` | `args[0]` period (s), `args[1]` on time (s); period 0 ends the bursts | Gates the source |
| 46 | `TABLE_LOAD` | `iargs[0]` length (2 or more, inside its 32 bits), `iargs[1]` load number ($> 0$), `text` name of a shared-memory mapping holding `ArbTableShmHeader` (magic `"SCMTBL01"`, `uint32` version 1, `uint32` length) followed by `length` `float32` samples | Stages an arbitrary waveform table for `SOURCE_SET` kind 13 on source slot `target` |

**Gateway arbitrary waveform routes (`kind = "table"`).** The Generator page loads short arbitrary tables (up to 262 144 samples, ~5.5 s at 48 kHz) into source slots 0 to 5 via three HTTP routes before starting them with WebSocket `source` (`kind: "table"`, `sub: 0` cycle harmonic, `1` native loop, `2` native once):

- `GET /api/generator/files` lists `.wav`/`.rf64`, `.csv`/`.txt`, and recording stream sidecars (`.json` + `.f32`) in the active recordings/data folder, and the `.wav`/`.rf64` and `.csv`/`.txt` files of its subfolders that are not the program's own, by their name relative to it (`files/speech.wav`; plan Section 86.18). The table route's `folder` mode and a source's `stream_file` take such a name (`rec_data_file`: folders joined by `/` or `\`, each of ASCII letters, digits, spaces, dots, hyphens and underscores, the path staying inside the data folder).
- `POST /api/generator/table` accepts either a raw file upload (`Content-Type: application/octet-stream`, query parameters `slot`, `name`, `channel`, `rate_mode`, `normalize`) or JSON (`mode`: `"folder"`, `"preset"`, `"text"`, or `"reprepare"`). WAV/RF64 supports PCM 8/16/24/32, IEEE float 32/64 and `WAVE_FORMAT_EXTENSIBLE`, with channel selection (`0..N-1` or `-1` mono mix). When a file's sample rate differs from the output stream's rate, `rate_mode` chooses `"resample"` (Kaiser-windowed sinc, $\beta = 9$), `"native"` (no resampling), or `"refuse"` (HTTP 400). `normalize` scales peak magnitude to 1.0 so `level_db` sets the exact peak dBFS.
- `GET /api/generator/table/preview?slot=k` returns up to 256 decimated samples for the miniature waveform preview in the Source dialog.
- The presets `jtest24` and `jtest16` (`mode: "preset"`) are the J-test of the plan's Section 48.3: 192 samples at the output's rate, loaded without normalisation whatever `normalize` says; the reply adds `level_db: 0` and `sub: 1`, so that the page plays the words unchanged as a native loop.

### 12.1 File playback from disk

A playback ring (framework plan, Section 48.2; `../../engine/src/playback.h`) carries frames that a client writes
ahead of the output, which the render thread plays one per output frame. The gateway uses it for files read from
disk; any client may make one.

| Code | Name | Arguments | Effect |
|---|---|---|---|
| 47 | `STREAM_OPEN` | target the source slot 0 to 7, `iargs[0]` the client's number for the ring ($> 0$), `text` the name of a mapping the client made | The engine opens the mapping, checks its header and stages it for the slot; results: the number, the capacity in frames, the channels. Refusals: "stream mapping not found", "not a playback mapping", "playback channels out of range", "playback capacity out of range", "playback mapping too small", "playback ring has no hold" |
| 40 | `SOURCE_SET`, kind 14 | `iargs[2]` the staged ring's number (0: whichever is staged), `args[1]` an overall gain (any finite gain, 0 or more), `args[5]` the ramp (s; below 0 none), `iargs[1]` the outputs the client means to use | Starts a stream on the staged ring; refused with "no stream opened", "stream open mismatch" or "gain not a finite number". A ring plays in one source only |

**The mapping.** A header of Table 97 of the plan (`PlaybackHeader`: magic `"SCMPLY01"`, version 2, `channels` 1 to
8, `capacity` a power of two from $2^{12}$ to $2^{22}$ frames, `sample_rate`, `data_offset`; the client's `command`,
`eof`, `flush_request`, `gain_bits[8]` and `out_mask[8]`; the render thread's `state`, `flush_done`, `underruns`,
`starved_frames` and `start_index`; and the ring's counts with its hold set), then `capacity` interleaved `float32`
frames. The client writes frames only into the room the render thread has freed (`ring_space` with the hold), sets each
channel's outputs and gain before code 47 and may change them at any block, writes 1 to `command` to pause and 0 to
play, raises `flush_request` for a seek and writes again only once `flush_done` equals it, and sets `eof` once every
frame has been written, to 1 plus the low 32 bits of `flush_request` (`playback_eof_mark`; 1 when there was no seek).
The render thread fades a pause, a flush and a ring that runs low (fewer than a block and a ramp of frames while no end
of file holds) with a raised cosine of the ramp's length (10 ms when the ramp is 0), resumes when the ring holds a
block, a ramp and 50 ms more, fades a changed gain or routing over one block, and ends the source once the ring is
empty and `eof` holds, that is, equals 1 plus the number of the last flush the render thread has done
(`playback_eof_holds`). An end of file written before a seek therefore no longer counts once the seek's flush is done,
even before the client clears it (race_audit.md, RACE-1; header version 2). A one-channel ring passes through the
slot's streaming filter (Section 25); a ring of more channels plays unfiltered.

**The Generator page's rows (`kind: "stream"`).** A row plays one channel of one file. Its fields in the `source`
message and in the state's `sources` are `stream_file` (a name in the data folder, or `"upload:<n>"`), `stream_channel`
(`"1"`, `"2"`, ... or `"mix"`), `stream_with` (the slot of the row it plays with, $-1$ to lead), `stream_rate_mode`
(`"resample"`, `"native"` or `"refuse"`, the leading row's counts), `stream_loop` (the leading row's), `gain_db` and
`ramp_ms`; `on: true` with `stream_pair: true` on a leading row playing the first channel of a file of two or more
channels gives the second channel a row of its own on the next output. The state adds `stream_label`, `stream_lead`,
`stream_state` (`"starting"`, `"playing"`, `"paused"`, `"buffering"`, `"seeking"`, `"ended"`, `"stopped"`),
`stream_position_s`, `stream_duration_s`, `stream_fill_s` (seconds read ahead), `stream_underruns`,
`stream_starved_frames`, `stream_paused`, `stream_error`, and for the row's file `stream_format`, `stream_file_rate`,
`stream_file_channels`, `stream_file_s` and `stream_note`. While a group plays the state is sent once a second, and
the page moves the position on between states. A row's `channels` and `gain_db` change while it plays; another
`stream_file`, `stream_channel` or `stream_with` restarts the group where it was; `on: false` stops the group on the
leading row and mutes another row. Bursts do not apply.

**The transport.** `{type: "stream", slot, action}` acts on the group of the row `slot`: `"pause"`, `"play"` (which
starts a stopped group at `position_s`), `"seek"` with `position_s` in seconds of the files, and `"loop"` with `loop`.
The answer is the leading row's message.

**Routes.** `GET /api/generator/files` gives each WAV/RF64 file's `rate`, `channels` and `duration_s` from its headers
(null if they cannot be read), and each recording's `duration_s`. `POST /api/generator/stream_upload?name=<file name>`
takes a WAV or RF64 file as the request's body, writes it to the system's temporary folder as it arrives, and answers
`{ok, file: "upload:<n>", label, format, channels, rate, duration_s}`, or `{ok: false, error}` with status 400; the
files are removed when the gateway stops.

Sources that own memory (periodic noise, multitone, maximum-length sequence, table, stepped sine) must be built
outside the render thread: the command thread calls the `gen_add_*` function on a staging generator, hands the
finished source to the render thread through the queue of Section 6, and frees an old source's memory only after the
render thread has reported, through `applied_index`, that it no longer uses it. The kinds without memory (pink noise,
wave, DC, sweep) can be added by the render thread directly, as tones are.

## 13. Frequency-response measurements

The stepped-sine page at `/fra` uses the engine's capture and render streams. The FRA job owns the selected output
while it runs. Start requires matching nominal sample rates; other signals may play beside it (Section 8.5). Scope, spectrum, generator preview
and lock-in views continue to receive data in their own sockets. The worker correlates a short captured noise burst
against the render-ring stimulus to locate the measuring windows. It checks those windows for gaps and clipping,
publishes the result so far after each step (Section 13.2), and the command thread publishes the completed result.
Cancel ramps the stimulus down at the next render block; the result so far stays, marked as incomplete (Section 13.2).

- **Single channel** uses the generated sine as the amplitude and phase reference after removing the pilot's estimated
  delay. Cross-correlation locates the pilot to the nearest frame. The phase slope of the aligned
  pilot's cross-spectrum supplies the fraction, with polarity inversion removed for the fit only. A peak
  parabola supplies the fallback. A delay kept for the streams open now (Section 13.5) stands in for the pilot.
  Normalization, enabled by default, divides the complex response by the measured value at 1 kHz. The engine
  measures that anchor even if it lies outside the requested range.
- **Two channels** takes $X$ from the recorded reference and $Y$ from the recorded response. It demodulates four
  nonoverlapping Hann-weighted windows of each dwell and averages $|X|^2$, $|Y|^2$ and $X^*Y$. It reports
  $H_1=G_{xy}/G_{xx}$, $H_2=G_{yy}/G_{yx}$ and $\gamma^2=|G_{xy}|^2/(G_{xx}G_{yy})$.
- **Dwell per point** (framework_plan.md, Section 90). In both modes each point dwells the minimum dwell asked or
  sixteen cycles of its own frequency, whichever is longer, $T_k = \max(T_\mathrm{min}, 16/f_k)$; the 1 kHz
  anchor of a normalized run likewise. The input ring must hold the longest. Before results layout version 10 one
  dwell served every point, sixteen cycles of the lowest frequency measured when that was the longer.

| Command | Arguments and response |
|---|---|
| 70, start | `args`: start and stop frequency (Hz), level (dBFS), settle and minimum dwell (s), normalize (0 or 1). `iargs`: logarithmic point count (2 or more, no upper limit: framework_plan.md, Section 57), zero-based output, response and reference channels (reference −1 uses the generator). Returns run ID and actual step count. |
| 71, cancel | Requests cancellation of the active run. |
| 72, status | Returns run ID, state (0 idle, 1 aligning, 2 measuring, 3 complete, 4 cancelled, 5 failed, 6 analyzing), completed and total stages or steps. The reply gives the current status or failure message. `iargs[0]`: 1 + the first column of the stepped table the caller lacks, or 0 for none (Section 13.2). Every FRA refusal and status reply fits the 31 characters of `CommandRecord.reply` and names one cause; refused starts print the full request to the engine console. |
| 73, impulse response | `args`: lower and upper frequency (Hz), level (dBFS: the peak, or with bit 16 of `iargs[0]` the rms re a full-scale sine's, Eq. 129 of the plan), sweep length or external-trigger timeout (s), decay tail (s; not used by the periodic excitations), signed trigger level (FS), excitation code, sequence order. `iargs`: the periods averaged (bits 0 to 15; 1 to 65535 for the periodic excitations) plus 65536 when the level is the rms, then the three channel selectors used by command 70. |
| 79, delay alignment | Reads, measures or forgets the delay kept for stepped runs with one input (Section 13.5). |

The `fra` slot of kind 3 stores thirteen float32 rows (`kFraRows`): frequency (Hz), gain (dB), wrapped phase (degrees),
H2 gain, H2 phase, coherence, THD (dB), the 2nd, 3rd and 4th harmonics (dBc), the signal-to-noise ratio of the point
(dB; framework_plan.md, Section 45.2: the response over the variance of its own estimate, from the scatter of the
measuring window's segments, -30 dB where no response stands above the noise), the drive the point was measured at
(dBFS, the stimulus's peak), and how the automatic level ended the point (Section 13.11; NaN without it). In two-channel
mode the first gain and phase are H1; with one input, H2 and the coherence are missing. A missing value is NaN in the mapping and `null` in
the JSON. A run's status ends in `complete`, `cancelled` or `failed`, and the engine keeps it until the next start.

The FRA page plots the SNR (row 10, or `snr_db` of a gated response) in a panel of its own on a scale of its own, so
that runs compare: 0 dB at the bottom, lower only for points below it (to the step below the lowest point), the top
the next multiple of 10 dB above the highest point and at least 40 dB, a grid every 10 dB, every 20 dB past a span of
100 dB. The Coherence, SNR and Distortion panels fold to their heading with a minimize button at the right of the
heading (the main page's ChromeMinimize U+E921, ChromeRestore U+E923 when folded); each panel's state is kept in the
browser (`scm-ui:/fra:minimized-coherence`, `-snr`, `-distortion`) and restored when the page opens (the user's
choices).

The coherence is the magnitude-squared coherence of the stepped sine with two inputs (`fra_stepped_pair` in
`engine/src/fra.cpp`). At each test frequency $f$ the step's measuring window is cut into $M = 4$ equal segments; in
segment $m$ each input is fitted, with Hann weights, to $A \sin(\varphi(n) + \theta)$ with $\varphi$ the exact phase
of the test tone, giving the complex amplitudes $X_m = A_{x,m} e^{i\theta_{x,m}}$ of the reference input and $Y_m$ of
the response input. From

$$
G_{xx} = \sum_{m=1}^{M} |X_m|^2, \qquad G_{yy} = \sum_{m=1}^{M} |Y_m|^2, \qquad G_{xy} = \sum_{m=1}^{M} X_m^* Y_m
$$

the result holds

$$
\gamma^2(f) = \frac{|G_{xy}|^2}{G_{xx}\,G_{yy}} = \frac{H_1}{H_2}, \qquad H_1 = \frac{G_{xy}}{G_{xx}}, \qquad
H_2 = \frac{G_{yy}}{G_{xy}^*},
$$

between 0 and 1, and 1 when $Y_m = H X_m$ in every segment. With $M = 4$ the estimate is biased upwards: two unrelated
signals give $\gamma^2 \approx 1/M = 0.25$ on average. The impedance page's $\gamma^2$ is the same quantity, with input
U1 as the reference and U2 as the response. Both pages give this definition, with the equations, in an information
bubble (the FRA page's Coherence panel, the impedance page's table at the cursor). `FraResultInfo` at buffer byte 152 holds the run ID, level, settle, the shortest point's dwell
(`dwell_s`), pilot offset, channel selections and normalization flag, since results layout version 6 the window's first column, the
table's columns so far and the 1 kHz value (`norm_db`, `norm_deg`) that $H_1$ is to be normalized by, the gateway dividing its gain by the magnitude alone (Section 13.2; framework_plan.md, Section 115), and since version 10 the longest point's dwell (`dwell_max_s`, at its byte 80; 88 bytes in all). The gateway sends `fra_status` and `fra_result` messages only
to sockets subscribed to the `fra` view and replays the latest result to a new subscriber.

Excitation codes are 0 synchronized logarithmic sweep, 1 linear sweep, 2 periodic white noise, 3 periodic pink
noise, 4 MLS, 5 periodic speech-shaped noise and 6 external trigger. The periodic modes (2 to 5) have a period of
$N = 2^m$ samples for the noise modes or $2^m-1$ samples for MLS, where $m$ is the order (4 to 20, the period at most the impulse result's 524288 frames), and play $P + 1$
periods: one lead-in period, not used, and the $P$ periods averaged (1 to 65535), ramped in over 5 ms at the start and out
after the last period. The run reads periods 1 to $P$ one at a time, averages the response and the reference frame by
frame, and divides the means on the period's own bins (framework_plan.md, Section 40, Eqs. 124 and 125); the impulse
response is one period long, from $\min(0.1\ \mathrm{s}, N/4)$ before the origin, and a response longer than the
period less the path's delay folds onto its start. The rings must hold one period (refusal "Period too long for
buffers."). The level of a periodic mode may be set as its peak or as its rms re a full-scale sine; the engine takes
the crest factor from the stimulus's own table and refuses an rms whose peak would pass the level limit ("Peak above
the level limit."). A sweep is a sine, whose rms level and peak level are the same number.
External mode uses the recorded reference as the trigger input in two-channel mode and the response input in
single-channel mode. It stores the triggered waveform directly for a single-channel external pulse measurement.

For a generated sweep and its decay tail, with two inputs, the reference is
the simultaneously recorded second channel. With a single input, the reference is the actual render-ring waveform
positioned on the capture timeline using the nearest valid stream timestamps. The latter retains the estimated
interface latency. The capture and sweep must fit in the configured rings. The worker's FFT size is at least twice
the record length. It uses the regularized division in `fra_sweep_deconvolve`, saves the linear response and reports
the strongest sample in the retained interval. One hundred milliseconds before the reference origin are retained, and for the synchronized sweep enough to hold its harmonics' responses (Section 13.3).

The `impulse` slot of kind 5 stores one float32 row in time order, the impulse response, and after it, when the
run has a noise estimate, a second row of the same length on the same frames, the noise impulse
(framework_plan.md, Sections 45.3 to 45.5: the alternating sum of the periods for the periodic excitations, the
frames after the impulse from a record longer by $E$ frames for the sweeps, the frames before the trigger for the
external trigger); `channels` is 2 then, 1 otherwise. The gateway gates the noise impulse with the impulse's gate
and sends the SNR of Eq. (163) of the plan in `fra_gate` as `snr_db`. `ImpulseResultInfo` at buffer byte 152 (96 bytes)
holds the ID, the level (the peak as played, dBFS), the band, the length played and the tail, the signed first frame
and signed peak frame, the channel settings and the excitation, then `rms_dbfs` (the rms as played, dB re a full-scale
sine's; NaN for the external trigger), `periods` (the periods averaged; 0 for the sweeps) and `level_rms` (1 when the
level was asked for as the rms). The gateway announces it with
`fra_impulse`, whose `sweep_s` is the length played, not the one asked for: the synchronized sweep (excitation 0)
takes $L = \max(1, \mathrm{round}(f_1 T / \ln(f_2/f_1)))/f_1$ for the length $T$ asked for and the band $f_1$ to $f_2$,
so that $f_1 L$ is a whole number, and plays $\mathrm{round}(L \ln(f_2/f_1) f_s)$ frames
(`gen_sweep_frames`, `engine/src/generator.cpp`). `GET /fra/impulse/{run}` returns little-endian float32 samples, or a float32 WAV with a reference
cue when `wav=1` is given. A `fra` message with action `gate` takes the run ID, start, end and taper in milliseconds,
the optional peak phase origin and a request revision. The gateway transforms that window off its event loop and
returns `fra_gate` to the requesting socket. The other subscribers can choose their own gates without another
hardware acquisition. The gateway keeps the newest gated response for snapshots and the Files page (`fra_gated`), and
forgets it when a new impulse arrives. The broadband cross-spectral estimator in `xspectrum.h` is available to later modes. The page's loop margins and group delay are in Section 21; its level sweep has moved to the Sweeps page (Section 26).

### 13.1 The impedance page

The page at `/impedance` measures a two-terminal device behind a reference resistor $R$ with input $U_1$ on the driven
end and input $U_2$ on the node between $R$ and the device (impedance_plan.md, Sections 1 and 5). The gateway does every
computation, in `scm_client/impedance.py` (the formulas: Eqs. 1, 2, 5 to 12, 27 to 30, the stand-ins of Table 3, the
interpolation, the flags, the swap check, the checks of each step, the CSV and ZMA text) and `scm_client/impedanceweb.py`
(the service: settings, steps, sets, routes); the page shows the results and sends the `impedance` messages of Section 8.

- **Sweeps.** Each calibration step (thru, open, short, load) and the device is a two-channel stepped sine, command 70,
  with $U_1$ as the reference, $U_2$ as the response and normalization off, so that $H_1 = U_2/U_1$. Each point dwells
  the Minimum dwell or 16 periods of its own frequency, whichever is longer (Section 13; framework_plan.md, Section 90;
  impedance_plan.md, Section 9.7); the result bar gives it after the run (impedance_plan.md, Section 9.8). The gateway
  polls the `fra` slot while a page shows the `fra` or the `impedance` view, and takes a result whose run it started
  from the impedance page. While any frequency-response run holds the engine (`fra_phase` is `aligning`, `measuring` or
  `analyzing`), the gateway refuses `measure`, `spot_start`, and (for another page's run) `cancel` without replacing or
  cancelling it; the page greys Measure device, the steps' Measure buttons and Start spot, enables Cancel only for its
  own pending run, and drives the progress bar only from its own active run (`role` non-null and active phase). A step
  is stored with the settings it was measured with: the sample rate, the input device, $U_1$, $U_2$, $U_2$'s input type,
  the mode and $R$; a setting that differs is listed in the page's words: "the sample rate was 44100 Hz", "U1 was input
  2", "U2's type was Mic", "the mode was series", "R was …", "unknown" for a value the step lacks. The page marks a step
  whose settings differ from the present ones; it is kept and used (an imported step whose timestamps or frequency
  bounds are `null` omits them). Each step's status takes three lines of fixed room, each cut with an ellipsis: its
  state (measuring, when it was measured with its points and range, skipped or not measured), the parameter it found,
  and its first warning, or in its place the gateway's reply to this page's request for the step while that reply is a
  refusal or a warning; every line, the reply and every warning in full in the status's title. The symbols under the
  equation call a step that is not used "skipped" or "not measured", as it is. Snapshot is offered whatever has been
  measured and goes through `save.js` with its reply on a line of its own under the Save buttons, as on every page: the
  gateway refuses it only when it has no result at all. An open or a short whose $|H|$ is on the wrong side of the
  other's (the plan's Section 5.6) is refused with the reason ("U1 and U2 are swapped, or the fixture is wired for the …
  mode"). U1 and U2 name the roles and "input n" a channel in every text of the page and the gateway, the definitions
  under the equation included. The Fixture panel names the stimulus as the FRA page does: "Stimulus outputs", "Stimulus
  peak (dBFS)".
- **Replies.** The gateway keeps one reply per panel, each with its level (`ok` a plain confirmation, `warning` a reply
  taken with a reservation, `error` a refusal), in `impedance.messages` and `impedance.levels` under the panel's key,
  and the spot's in `impedance.spot.message` and `impedance.spot.level`: `device` is the Sweep panel's (Measure device,
  Cancel of any of this page's sweeps, the device's sweep's start, end and result, a `measure` whose role is none of the
  five, `clear` of the device); `thru`, `open`, `short` and `load` are each step's row (its Measure, its sweep's start,
  failed or cancelled end and result, the swap check's refusal, `clear` of the step); `calibration` is the Fixture
  calibration panel's own line (a `settings` whose correction cannot be computed); `sets` is the calibration sets' panel
  (save, load, delete, import); the spot's answers Start and Stop. Each is tagged in `replies` with the page whose
  request it answers, a sweep's end and result with the page that started the sweep (Section 8.3). A sweep started while
  other signals play on its driven outputs leaves the warning of Section 8.5 alone in its panel at the level `warning`,
  so that it stays for the whole run; a device's sweep with points of too little signal is a `warning` too. `message`
  and `level` keep the last reply of any panel, the whole text of a start with its warning included. The page shows each
  reply on a reserved line under its panel (`.msg-line`, `.msg-line-2`, the full text as title), a step's in the third
  line of its row, only its own (Section 8.3) and only at the level `warning` or `error`. The progress of its own sweep
  ("Measuring the thru: 3 of 21 steps.") has a line of its own under the progress bar; the settings the device's sweep
  was measured with that differ from the present ones are on a reserved line in the Sweep panel; the skipped-steps line
  keeps its room; a file the page cannot read as a set is named on the sets' line until the next action on that panel. A
  sweep's warning of other sources is the FRA's (Section 8.5) with its own ending: "Output 1 also plays Source 2: the
  impedance measured includes it." A refusal begins with what was not done ("The correction could not be computed: ",
  "Not measured: ", "The set was not saved/loaded/deleted/imported: ") and names a file without its folder. The spot
  panel's values after Stop stay in the disabled colour under "stopped; the last reading came at …", and read "-" under
  "no data since …" while the gateway is lost or no reading has come for 3 s. A click on a plot pins the cursor, so that
  the values at it stay when the pointer leaves or moves and can be selected and copied; "where" then reads "(values at
  1.000 kHz, pinned)", and another click releases it at the pointer; a new result without that frequency releases it too
  (ui_audit.md, IMP-32). A number field left empty, or holding text it cannot read, sends nothing, since it would be
  read as 0: it gets the gateway's value back and says why in the browser's validation bubble at the field (IMP-28).
  Checks: `gateway/checks/impedance_check.cpp` (Sections 2 to 4), `gateway/checks/replies_check.cpp`,
  `frontend/checks/impedance_page_check.js`.
- **The correction.** A step is used when it is measured and not skipped; the stand-ins of the plan's Table 3 take the
  place of the others, and the page shows the equation (Eq. 28 or 29) with their terms greyed. The 32 equations, the
  symbols' definitions and the warnings are MathML written once by `frontend/tools/make_impedance_equations.js` with
  KaTeX into `frontend/web/impedance_equations.js`; the page loads no KaTeX. The steps are interpolated onto the
  device's frequencies in $\log f$, linearly or by PCHIP; a frequency outside a used step's range is flagged.
- **The spot mode.** The gateway sets tone 1 (tone 0 of the engine) on the outputs chosen and lock-in demodulators 7
  and 8: 8 on $U_1$, 7 on $U_2$ with its ratio to 8, both on the generator tone with the phase offset 0. Each lock-in
  snapshot's demodulator 7 is then $H_m$, corrected as a sweep point at the tone's frequency and sent as
  `impedance_spot`. Stopping turns both demodulators off and the tone off, unless it played before the spot mode
  started. The lock-in page shows demodulators 7 and 8 while the spot mode runs. The page keeps the spot readings of the last hour and draws one quantity against time over a span of 30 s to 1 h. Save spot CSV takes `/impedance/spot.csv` when the lock-in's recording holds frames of demodulator 7 (framework_plan.md, Section 57): every frame, its time in the recording's time base, the spot frequency and the calibration set at the download, $Z$ and every quantity of Eq. 27 from the ratio, without settled, overload, mean or flags columns. Otherwise it saves the page's readings (every quantity from the latest ratio and from its mean, the spread of $|Z|$ and the flags, against time). The Spot panel's Start saving / Stop saving drives the lock-in's recording (`lockin` with `history_record`) and follows `lockin.history_recording`.
- **Fixture calibration sets.** A set is a JSON file `impedance_sets/<name>.json` in the data folder: `format`
  (`soundcard-impedance-calibration`), `version` (1), `name`, `comment`, `saved_at`, `settings` (the present settings
  when saved), `cfg` (the mode, the inputs, the input type, the outputs, the level, the sweep, `r`, `std`, `skip`,
  `interp`, `auto_level`) and `steps` (per step null, or `f`, `re`, `im`, `coherence`, `measured_at`, `settings`, `run`). Names are
  letters, digits, spaces, dots, dashes and underscores, up to 60 characters. `calibration_file_format.md`, Section 3,
  specifies the format, version 1, field by field: the units and types, what Load, Import and Save do with each field,
  and the rules for a later version.
- **Routes.** `GET /impedance` (the page), `/impedance/result.csv` (the corrected sweep with every quantity of Eq. 27,
  the coherence, the flags and $H_m$, after comment lines naming the run, the mode, $R$, the standard, the set and the
  skipped steps), `/impedance/result.zma` (frequency, $|Z|$ and phase), `/impedance/ts.csv` (extracted loudspeaker
  Thiele–Small parameters and diagnostics, 404 without a valid T/S fit), `/impedance/spot.csv` (the spot readings
  from the lock-in's recording, written as read; 404, HEAD included, without frames of demodulator 7),
  `/impedance/sets/{name}.json` (a saved set)
  and `/impedance/set/current.json` (the present steps as a set). The Files page's snapshots carry the corrected sweep
  as the trace `impedance`, its title naming the set and the skipped steps.
- **Loudspeaker Thiele–Small parameters (`gateway/src/ts_params.{h,cpp}`).** A collapsible **Loudspeaker Thiele–Small**
  panel on `/impedance` sends `impedance_ts` messages to capture calibrated device sweeps as **Free-air** and (for
  **Added mass** or **Closed box**) **Loaded**, select **Complex model fit** (LR-2 voice-coil impedance model fitted via
  `lsq_trf`) or **3-point algebraic** extraction, enter optional $R_e$, cone diameter $D_d$ or area $S_d$, added mass
  $M_\mathrm{add}$ or test box volume $V_b$, overlay the fitted curve on $|Z|$ and Phase, and save `/impedance/ts.csv`.
  T/S state travels in view-scoped `impedance_ts` messages rather than `state.impedance`. Checks:
  `gateway/checks/ts_params_check.cpp` (78 checks) and `frontend/checks/impedance_page_check.js`.
- **Flags.** The bits are 1 ratio ($|Z|/R$ outside 0.01 to 100, the owner's choice), 2 no signal, 4 coherence
  ($\gamma^2$ below 0.9, the owner's choice), 8 suppression ($Q$ or $D$ above 10: the representation's values, not
  $|Z|$), 16 strong compensation ($|Z - Z_m|/|Z|$ above 0.5), 32 near a standard ($|Z|$ below 10 times the short's
  $|Z_L|$, or in the shunt mode $|Z|\,|Y_p|$ above 0.1), 64 input loading (series mode, $|Z|\,|Y_\mathrm{sh}|$ above
  0.1), 128 band edge (below 20 Hz or above 0.4 of the sample rate), 256 outside the calibration, 512 negative
  resistance. Every limit but the first two is a starting setting that the owner has not decided (`LIMITS` in
  `impedance.py`).

### 13.2 Results while the measurement runs

The user asked to see a frequency response while it is measured, not only when the run ends. The user's choices: the
stepped sine and the periodic excitations (periodic noise and the MLS) show their result so far; the single swept sine
and the external trigger do not (their deconvolution needs the whole recording; a preview of the frequencies swept so
far was offered and not chosen); a run cut short, cancelled or failed, keeps what it showed, marked as incomplete; and
a stepped single-channel curve stays unnormalized until its 1 kHz point is measured, the order of the steps unchanged.

**In the engine.** A result of a run that has not completed carries `RESF_PARTIAL` (bit 8 of the result's flags), in
the FRA's slot (`fra`) and in the impulse slot (`impulse`). The run's worker publishes these into the run's slot
(`FraRun::results`, set before the worker starts); the command thread publishes the complete result, flagged
`RESF_COMPLETE`, after joining the worker. Each slot has one writer at a time, so the two never meet
(`publish_result`, `engine/src/fra_run.cpp`).

- *Stepped sine:* after each point, the table of the points measured so far in their order (the hidden 1 kHz point,
  outside the range, is not a column). Each point's values are final when its dwell ends: $H_1$, $H_2$ and the
  coherence, the THD and harmonics. The result's `normalized` is 1 once the 1 kHz point has been measured and was
  usable, and the gains are then relative to it; before, they are relative to the stimulus, as in an unnormalized run.
  With 1 kHz outside the range it is measured last, so the results so far stay unnormalized until the complete one.
- *Stepped sine, any number of points (framework_plan.md, Section 57):* the run keeps its table in memory, one column
  per point, limited only by memory, and each result holds a window of it: at most `kFraWindowColumns` = 128 columns
  from `FraResultInfo::first_column`, with `columns` the table's columns so far (all of them in the complete result).
  The window is the newest columns, or those from the first column a gateway lacks, which it asks for with `iargs[0]` of
  the status command (code 72: 1 + that column, 0 for none). The worker serves such a request with its next window,
  once, and a status command without one leaves it in place; after the run the command thread publishes the window at
  once, complete for a complete run and partial for a cancelled or failed one. $H_1$ (rows 1 and 2) travels
  un-normalized, so that a column never changes once published: `norm_db` and `norm_deg` give the 1 kHz value; when
  `normalized` is 1 the gateway subtracts `norm_db` from the gain, and the phase stays as measured (framework_plan.md,
  Section 115).
- *Periodic noise and MLS:* after each period $p$ but the last, the impulse response of the means so far,
  $\bar{x}_p[i] = \frac{1}{p}\sum_{q=1}^{p} x_q[i]$ and $\bar{y}_p[i] = \frac{1}{p}\sum_{q=1}^{p} y_q[i]$ for
  $i = 0 \ldots N - 1$, by the deconvolution of the complete result, with `periods` $= p$ and its first and end
  indices origin $+ N$ and origin $+ (p + 1)N$. The noise in it falls as $1/\sqrt{p}$, so the curve settles as the
  periods come. The deconvolution of $N$ frames runs in the worker while the next period, $N/f_s$ long
  (0.34 s for $N = 2^{14}$ at 48 kHz), is recorded. A period whose mean is still silent, or that cannot be deconvolved,
  is skipped.
- A run cancelled or failed publishes nothing more: its last result so far stays in the slot. The `FRA_STATUS` reply
  is unchanged, so its phase (`cancelled`, `failed`) tells a cut-short result from a running one.

**In the gateway.** The gateway appends each window's columns to its own table of the run; a window beyond the
columns it holds leaves a gap, which its next status command asks for at the next tick. It divides $H_1$ by the 1 kHz
value and sends the whole table, a result still lacking columns as partial; a large table's partial results go out at
most every $2.5 \times 10^{-4}$ s per column (about 4000 columns a second), a complete one always. A partial stepped
result goes to the pages as `fra_result` with `"partial": true`, and a partial
impulse as `fra_impulse` with `"partial": true`, which the gated reply `fra_gate` carries as well; the field is left
out of a complete result, which is unchanged. The Impedance page's step takes complete results only. The Calibration
page's curve from the FRA refuses a newest result that is partial ("the latest FRA result is incomplete; measure the
loopback to the end"). The Files part keeps the flag in a saved result's information, and its title says "partial".

**On the FRA page.** The curve is drawn as each result comes, and the result bar says "measuring: the result so far"
while the run measures and "incomplete: what was measured before the run ended" once it has ended early; a stepped
single-channel curve not yet normalized says "normalized at 1 kHz once that point is measured", or after an early end
"not normalized: its 1 kHz point was not measured". After a cancel or a failure the status line says what was kept:
"Measurement cancelled. The 3 points measured are kept." (one point: "The point measured is kept."; a periodic run:
"The average of the 5 periods measured is kept."). The history's Save (Section 30.6) names a partial result's file
`fra-N-partial.csv`, N the measurement's number.

**Checks.** `frontend/checks/fra_page_check.js`, part "results so far": two points of a stepped run shown as measuring
and not yet normalized, then normalized once the 1 kHz point is measured; after the cancel the status line and the
result bar; a run cancelled before its 1 kHz point; a complete result without the note. `gateway/checks/fra_check.cpp`:
a complete result without the field, and a stepped result and an impulse flagged `RESF_PARTIAL` going out with
`"partial": true`. The engine's `dsp_checks` and `command_checks` pass unchanged.

Live, `frontend/checks/fra_partial_live_check.py`, with the engine and the gateway in shared mode on the Windows test
computer, from its speakers to its microphones at −16 dBFS peak: a stepped sine of 9 points from 200 Hz to 5 kHz
normalized at 1 kHz came as partial results of 3, 4, 5, 6, 7 and 8 points, each normalized exactly when its 1 kHz
point was in it, every normalized point equal to the complete result's (to the last bit), and one complete result
without the field; a periodic white noise of 6 periods of $2^{14}$ frames came as partial impulses of 2, 3, 4 and 5
periods, then the complete one of 6; a stepped sine of 12 points cancelled after a few points ended cancelled at 4 of
12, every result of it partial (2, 3 and 4 points). The gateway reads the results slot every 0.25 s, so a point or a
period that ends within the same read as the next one comes with it: here the first two points and the first period.

### 13.3 Harmonics from the synchronised sweep

The levels of the 2nd to the 5th harmonic against frequency from one synchronized sweep (excitation 0), as
framework_plan.md, Section 46, derives them (Eqs. 164 to 171). The deconvolution places the response of the $k$-th
harmonic $L \ln k$ ahead of the linear response, with $L$ the sweep's rate constant (Section 13).

**What the engine keeps.** For the synchronized sweep the impulse result starts
$b = \max(0.1\ \mathrm{s},\, L \ln(K + 1))$ ahead of the reference origin, with $K = \min(5, \lfloor f_2/f_1 \rfloor)$
the highest harmonic read for the band $f_1$ to $f_2$; where $b$ with the search and the tail would pass the impulse
result's 524 288 frames, $b$ is shortened to fit, down to 0.1 s. The other excitations keep 0.1 s. `first_frame` in
`ImpulseResultInfo` gives the start as before; the capture, the record and the commands are unchanged.

**What the gateway computes.** When the impulse result of a complete synchronized sweep arrives, the gateway computes
the levels from it and keeps them with the impulse, which they follow: a new impulse replaces them, and the impulse of
another excitation or a partial one has none. With $t_1$ the impulse's peak frame (`peak_frame`, which the engine takes at the sample of the largest $\lvert h \rvert$ over the whole impulse kept, the peak of the linear response rather than its onset; the harmonics' places are computed from it, not searched for), it cuts out each response $k = 1$
to $K$ from $t_k - p$ to $t_k + w$ around $t_k = t_1 - L \ln k$, with $w = \min(0.8\,L \ln(K/(K - 1)), 0.1\ \mathrm{s})$, $p = w/5$ and
half-Hann tapers of $p$ at both ends, $w$ at most 0.1 s; transforms each with zero padding to the power of two of at least twice its
length and half the sample rate; and reads, at the frequencies $f_j = f_1\,2^{j/24}$ for $j = 0, 1, \dots$ up to $f_2$,
$\mathrm{HD}_k(f) = \sqrt{P_k(kf)/P_1(f)}$, with $P_k(\nu)$ the mean of $\lvert H_k \rvert^2$ over the band from
$\nu\,2^{-1/48}$ to $\nu\,2^{1/48}$, or its value interpolated at $\nu$ where that band holds fewer than two bins. A
level is read only where $f \ge \max(f_1 e^{\tau/L},\, f_1 + 5/(w + p))$ and $f \le f_2 e^{-\tau/L}/k$, with
$\tau = 0.02$ s the sweep's fades. The THD at $f$ is $\sqrt{\sum_k \mathrm{HD}_k^2}$ over the harmonics read there.
With the input filter on during the run, each level is multiplied by $\lvert F(f)\rvert / \lvert F(kf)\rvert$, with $F$
the filter's response ratio of the response input to the reference (Section 20.4). $L$ is
$\mathrm{round}(f_1 T / \ln(f_2/f_1))/f_1$ from the length played $T$ (`sweep_s`), as the engine chose it. A harmonic
whose window starts before the impulse's first frame is cut. The noise floor of each level is the same reading of a
window of the same length that ends where the decay tail ends, `tail_s` after the origin,
$N_k(f) = \sqrt{P_n(kf)/P_1(f)}$, with the same filter correction (plan, Eq. 172); none when that window would reach
back into the linear response's.

**The message.** `fra_harmonics` goes to the sockets subscribed to the `fra` view after the run's `fra_impulse`, and to
a new subscriber after the impulse's replay:

| Field | Meaning |
|---|---|
| `run` | The run of the impulse |
| `low_hz`, `high_hz`, `sample_rate` | The sweep's band and the rate |
| `rate_constant_s` | $L$ (s) |
| `highest` | $K$, the highest harmonic read for the band (1 when the band holds less than an octave: no levels) |
| `window_ms`, `pre_ms` | $w$ and $p$ (ms) |
| `resolution_hz` | $1/(w + p)$ (Hz) |
| `freq_hz` | The frequencies $f_j$ (Hz) |
| `thd_dbc` | The THD at each frequency (dB relative to the fundamental), `null` where no harmonic is read |
| `thd_noise_dbc` | The THD's noise floor, from the floors of the harmonics read at each frequency |
| `noise_from_ms` | Where the noise window starts (ms from the origin), `null` without one |
| `harmonics` | For each $k$ from 2 to $K$: `k`, `low_hz` and `high_hz` (its range), `dbc` (its level at each frequency, `null` outside its range), `noise_dbc` (the floor of that level) and `offset_ms` ($-1000\,L\ln k$, its place relative to the linear response) |
| `cut` | The harmonics whose window starts before the impulse's first frame, read nowhere |
| `filter_corrected` | Whether the levels were corrected for the input filter |
| `message` | Empty, or why some harmonics or all are missing, with the remedy |

The messages: "No harmonics: the band is less than an octave." when $K < 2$; "Harmonics {list} cut: the response kept
is too short. Shorten the tail or the sweep." when some are cut; "No harmonics: the sweep is too short for this band."
when no frequency meets the limits.

**The page.** With the impulse method and a synchronized sweep, the FRA page's Distortion plot shows the THD and the
2nd to the 4th harmonic against frequency from `fra_harmonics`, in dBc, as for the stepped sine, whose plot draws the
same four (the 5th is in the THD); the cursor readout gives them at the harmonics' frequency nearest to the cursor, and
a line under the plot's title gives the message. The 2nd harmonic's noise floor is drawn dashed in the secondary
text's grey, keyed "noise", and the readout gives it last. **Save harm.**, in the Measurements panel after Save
norm. and shown only while the measurement picked last has them, writes `fra-N-harmonics.csv` with `frequency_hz`,
`thd_dbc`, `hd2_dbc` to `hd5_dbc`, `thd_noise_dbc` and `hd2_noise_dbc` to `hd5_noise_dbc` (empty where not read), a
file of its own since these frequencies are not the gated response's. The impulse
plot marks each harmonic's place, $t_1$ plus `offset_ms`, with a dashed line labelled H2 to H5 by its order where it
lies in the view, and labels the peak's solid line H1, the linear response; each label stands on a backdrop of the
plot area's colour (`--plot`), so that no grid or gate line runs through it. The plot's time axis says at its
ends which way time runs, "← earlier" at the left and "later →" at the right, with its title "Time (ms)" (µs or s at other spans) in the middle, or beside the right end as "Time (ms), later →" where the middle has no room, so that the harmonics read as earlier than the peak. The plot's tip says how H1 is found and how H2 to H5 are placed and used, as above. The levels are ratios and do not change with the units. The snapshots and the Files page do not hold them yet.

**Checks.** `gateway/checks/sweep_harmonics_check.cpp`: the synchronized sweep through a polynomial with band-limited
harmonics, deconvolved by the engine's regularized division, read within the plan's tolerance of the exact levels;
the limits of the range, the THD, the harmonics cut when the response kept is short, the input filter's correction,
the noise floor with and without white noise, the window's cap, the message's fields and the poll's order
(`fra_impulse`, then `fra_harmonics`). `frontend/checks/fra_page_check.js`: the plot, the readout with the floor, the
marks, the time axis's ends and the CSV. `frontend/checks/fra_live_check.py`, its part 6: a sweep through the built-in speaker and microphone,
its harmonics with their floors against the stepped sine's at the same level.

### 13.4 Room-acoustic parameters from the impulse response

ISO 3382 room-acoustic parameters computed from any complete impulse response of the FRA page (sweeps, periodic noise,
MLS, or external trigger), as `framework_plan.md`, Section 47, derives them.

**What the gateway computes.** When a complete impulse result arrives (`!imp.partial`), the gateway computes the room
parameters once (`gateway/src/room_acoustics.cpp`) and keeps them with the impulse: a new impulse replaces them, a
partial impulse has none, and forgetting the impulse forgets them. The analysis starts at the first sample within 0.1 s
before the impulse's peak that reaches $-20$ dB ($0.1\times$ peak), and ends at the end of the kept impulse, capped at
`tail_s` after the origin for sweeps (excitations 0 and 1). If the impulse is zero or less than 50 ms remains after the
start, `bands` is empty and `message` states why. Otherwise, it analyses broadband over `[low_hz, min(high_hz, 0.45 fs)]`
(defaulting to `[20, 0.45 fs]` when no band is stated, as for external trigger) and each base-10 octave band with
midband $f_m = 1000\cdot 10^{0.3m}$ Hz ($m = -4,\dots,3$; nominal labels `"63"` to `"8k"`) whose edges
$f_m \cdot 10^{\pm 0.15}$ lie inside that band. Each octave band is filtered by a 3rd-order Butterworth band-pass (six
poles, bilinear with prewarped edges) run on the time-reversed response so the filter's own decay falls before the
start. The filter also runs over 0.3 s of zeros placed before the start, and the band energy it moves into them, the
direct sound's, is added at the start (framework_plan.md, Section 109). In each band, Lundeby's iteration estimates
the noise floor from the tail, fits the late decay (5 to 25 dB above
the noise), places the truncation crossing $t_c$, and adds the late exponential's remaining energy $E_c$ and first
moment to Schroeder's backward integral. Fits to $10\log_{10}(E(t)/E(0))$ give EDT (0 to $-10$ dB, requiring
$\mathrm{INR} \ge 20$ dB), $T_{20}$ ($-5$ to $-25$ dB, $\mathrm{INR} \ge 35$ dB) and $T_{30}$ ($-5$ to $-35$ dB,
$\mathrm{INR} \ge 45$ dB), each with its correlation coefficient $r$, plus curvature $100(T_{30}/T_{20} - 1)$, $C_{50}$,
$C_{80}$, $D_{50}$ and centre time $T_s$. A band whose last tenth still decays significantly notes that the decay did not
reach the noise inside the record; an octave band with $(f_2 - f_1)T < 4$ notes that the filter shortens the decay.

**The message.** `fra_room` goes to sockets subscribed to the `fra` view after `fra_impulse` (and after `fra_harmonics`
when present), and is replayed in the same order to a new subscriber:

| Field | Meaning |
|---|---|
| `run`, `sample_rate` | The run of the impulse and its sample rate (Hz) |
| `start_ms`, `end_ms` | Start and end of the analysed window relative to the origin (ms) |
| `decay_step_ms` | Time step of each band's `decay_db` curve (5 ms) |
| `bands` | Broadband first, then the octaves inside the measured band; each entry holds `label`, `centre_hz` (0 for broadband), `low_hz`, `high_hz`, `edt_s`, `t20_s`, `t30_s`, `r_edt`, `r_t20`, `r_t30`, `curvature_pct`, `c50_db`, `c80_db`, `d50`, `ts_ms`, `inr_db`, `crossing_ms` (`null` when unavailable), `note`, and `decay_db` (dB every `decay_step_ms` from 0 up to truncation) |
| `message` | Empty, or why no room parameters or no octave bands were computed |

**The page.** With the impulse method, the FRA page's foldable **Room acoustics** panel (`#fra-room-panel`) shows the
per-band ISO 3382 parameter table (clicking a row or changing the band list selects its band), a plot of the selected
band's energy decay (Schroeder) curve against time with a dashed marker at Lundeby's crossing and a cursor readout, the
panel's
message/window line. **Save room**, in the Measurements panel after Save harm. and shown only while the
measurement picked last has room parameters, writes `fra-N-room.csv` (N the measurement's number in the history,
Section 30.6; one row per band). In stepped mode the panel is
hidden. The parameters are ratios of energies and do not change with physical units.

**Checks.** `gateway/checks/room_acoustics_check.cpp`: exponential decay without noise, over a $-60$ dB noise floor
(Lundeby vs naive integral), low-INR omissions, short record, zero impulse, short crossing (< 80 ms), full impulse with
direct sound and eight octaves (single room and eight-room mean), sweep tail cap, narrow band, JSON fields, and gateway
poll order/replay. `frontend/checks/fra_page_check.js`: table rows, missing values, decay curve and crossing marker,
cursor readout, row selection, folding, CSV export, and stepped-mode hiding. `frontend/checks/fra_live_check.py`: live
`fra_room` arrival, band list, decay monotonicity, INR rules, and second-page replay.

### 13.5 The delay alignment kept for stepped runs with one input

The engine keeps the offset a stepped run without a reference input aligns on: the input index at which the pilot's
first frame arrives, less the output index at which it was played, which is the streams' random index offset plus the
path's delay. It keeps it with both streams' generation and session, and drops it when either changes
(framework_plan.md, Section 89). A stepped run without a reference input (code 70) uses the offset kept for the streams
open now and plays no pilot: its excitation starts with 0.10 s of silence, then the first step. Without one it plays
its 0.35 s pilot, as before, and keeps what it finds. A run with a reference input aligns on its own pilot and neither
uses nor replaces the offset kept. Any pilot counts as found when the correlation at its peak reaches $6/\sqrt{N}$,
$N$ the pilot's frames (framework_plan.md, Section 89.3); otherwise the run ends with "No alignment signal found.".

| Code 79, `iargs[0]` | Arguments and response |
|---|---|
| 0, read | `results`: [0] the offset kept (frames; NaN when none is kept for the streams open now), [1] its quality, [2] its age (s), [3] output + 256 × response input + 65536 × taken on the filtered input + 131072 × taken by a run's own pilot + 262144 × the pilot's length in ms (channels from 0). An offset kept for other streams is dropped here. Reply "delay kept" or "no delay kept"; a successful read is not logged. |
| 1, measure | `args`: [0] the level (dBFS, the pilot's peak), [1] the pilot's length (s, at least 0.1). `iargs`: [1] as code 70's (the output, a mask of outputs in bits 32 to 63, the filtered input in bit 16), [2] the response input. Starts an alignment: `results` [0] its run ID, [1] its total, 0; reply "Aligning output and input.". Refused as code 70 is when the streams or a run stand in the way, and with "Align time: at least 0.1 s.", "Align time exceeds the buffers." or "No memory for the pilot.". |
| 2, forget | Drops the offset kept. Reply "delay forgotten". |

An alignment is an FRA run without steps: its status (code 72) gives a total of 0 and the phase aligning, then
complete with "Delay aligned.", or failed with "No alignment signal found.", "Alignment recording incomplete.", "Output
stream interrupted." or "Output reached its level limit.". Code 71 cancels it. It publishes no result, so the result
in the `fra` slot stays.

**The gateway.** The FRA page sends `{type: "fra", action: "align", seconds, dbfs, output, outputs, response,
filtered}` (as for Run: the outputs mask, 0 for the shared `fra_out` setting) and `{type: "fra", action: "forget"}`, and
gets `fra_reply` with that action (with `run` and `total` for align). Align is refused while the Sweeps page runs a
sweep, as start is. The gateway reads the offset with code 79 when the FRA's phase changes, after forget, when either
stream's generation or session changes, and once after it starts, and sends `fra_align` to the sockets that show the
`fra` view when it changed, and to a new subscriber. A `fra_status` of a run with a total of 0 carries
`kind: "align"`.

| `fra_align` field | Meaning |
|---|---|
| `have` | Whether an offset is kept for the streams open now; the fields below only when it is |
| `frames`, `ms` | The offset in frames, and in ms when the stream's rate is known |
| `quality` | The correlation at the pilot's peak, 1 for a scaled, delayed copy |
| `at` | When it was taken (Unix seconds, the gateway's clock less the engine's age) |
| `output`, `response` | The output and the response input it was taken on, from 0 |
| `filtered` | Taken on the filtered input |
| `by`, `seconds` | `"align"` (code 79) or `"run"` (a run's own pilot), and the pilot's length (s) |

The FRA page keeps the pilot's length of code 79 as `align_s` (s, default 1) in `fra_settings`, and a preset saves it
with the FRA's other fields (preset_file_format.md, Section 7.7).

**The Sweeps page shares the delay** (framework_plan.md, Section 89.7). The gateway accepts align and forget from a
page that shows the `sweep` view as from one that shows `fra`, sends `fra_align` and the `fra_status` of an alignment
to the `sweep` view as well, gives a page that adds that view the delay kept, and reads the FRA's status while a page
shows it. The Sweeps page's Align time is the same `align_s`. The sweeper itself uses the delay kept (Section 26.3).

### 13.6 The speech transmission index from the impulse response

The speech transmission index (STI) of IEC 60268-16:2020's indirect method, from any complete impulse response of the
FRA page and the speech and noise levels at the listener, as `framework_plan.md`, Sections 106 and 106.10, derive it.

**What the gateway computes.** After the room parameters of Section 13.4, from the same impulse and over the same
range (`start_ms` to `end_ms`), the gateway filters each of the seven base-10 octaves from 125 Hz to 8 kHz (midband
$f_m = 1000 \cdot 10^{0.3m}$ Hz, $m = -3, \dots, 3$, edges $f_m 10^{\pm 0.15}$) by an 8th-order Butterworth band-pass
run on the time-reversed response and over 0.3 s of zeros placed before the start, where the direct sound's band
energy, moved ahead of the start, is kept at its own times (`gateway/src/sti.cpp`; framework_plan.md, Section 109),
and takes the modulation transfer
$m(F) = \left| \sum_n h^2[n]\, e^{-j 2\pi F n/f_s} \right| / \sum_n h^2[n]$ at $F = 10^{(n-2)/10}$ Hz,
$n = 0, \dots, 13$. If less than 50 ms remains after the start, or the 8 kHz octave's upper edge reaches half the
sample rate, `bands` is empty and `message` says why. The levels of the state's `sti` then lower the transfer: the
noise by $1/(1 + 10^{-\rho/10})$, $\rho$ the octave's speech level less its noise level, and, where the levels are in
dB SPL, masking from the octave below and the reception threshold by $I/(I + I_{am} + I_{rt})$ (plan Eqs. 434 and
435). The transfer is kept with the impulse and forgotten with it.

**The message.** `fra_sti` goes to sockets subscribed to the `fra` view after `fra_room`, is replayed in that order to a
new subscriber, and is sent again after every `sti` request, so that a change of the levels shows at once.

| Field | Meaning |
|---|---|
| `run`, `sample_rate` | The run of the impulse and its sample rate (Hz) |
| `start_ms`, `end_ms` | The analysed range relative to the origin (ms), that of `fra_room` |
| `low_hz`, `high_hz` | The band measured, $[20, 0.45 f_s]$ when the run gives none |
| `mod_hz` | The fourteen modulation frequencies (Hz) |
| `sti_response` | The STI of the response alone, without levels; `null` when none was computed |
| `sti` | The STI with the levels; `null` when the levels cannot be used (`levels_note` says why) |
| `noise_applied`, `auditory_applied`, `absolute` | Whether the noise's factor and the masking and threshold's factor were applied, and whether the levels are in dB SPL |
| `speech_source`, `noise_source` | `"curve"`, `"measured"` or `"typed"`; `"none"`, `"measured"`, `"typed"` or `"file"` |
| `levels_note` | What the user should know about the levels, or why they cannot be used |
| `bands` | Seven entries, 125 Hz to 8 kHz: `label` (`"125"` to `"8k"`), `centre_hz`, `low_hz`, `high_hz`, `mti_response`, `mti` (`null` without levels), `speech_db`, `noise_db` (the speech alone and the noise, dB SPL or dB re full scale; `null` when absent), `c_noise` and `c_aud` (the two factors, 1 when not applied), `inr_db` (the room parameters' impulse-to-noise ratio, `null` when unknown), `note` (an octave partly outside the band measured, an INR under 20 dB), `m` (the fourteen transfer values of the response) and `m_eff` (with the levels applied) |
| `message` | Empty, or why no STI was computed |

**The requests.** A page sends `{type: "sti", action, ...}`; a refusal or what a measurement gave appears in the state's
`sti.status.message`, tagged with the page whose request it answers (Section 8.3): a refusal with the page that asked,
a measurement's end, which the gateway's loop reads, with the page that started the measurement.

| `action` | Fields and effect |
|---|---|
| `"settings"` | Any of `speech: {source, dba, typed_db}` (`source` `"curve"`, `"measured"` or `"typed"`; `dba` 20 to 120; `typed_db` seven numbers from $-50$ to 150 dB or `null`), `noise: {source, typed_db, file, file_channel}` (`source` `"none"`, `"measured"`, `"typed"` or `"file"`; `file` a WAV file or recording of the data folder; `file_channel` `"1"`, `"2"`, … or `"mix"`; another file or channel forgets the file's levels) and `measure_s` (1 to 600 s). A field out of range is refused and the others are set |
| `"measure"` | `what`: `"noise"` or `"speech"` measures the FRA page's response input (`fra_settings.response`) for 0.25 s plus `measure_s`, refused while an FRA run goes (aligning, measuring or analyzing; a run that has ended, complete, cancelled or failed, does not refuse) or another measurement is under way; `"file"` analyses the whole file named in `noise.file` |
| `"cancel"` | Stops the measurement under way; the levels before it stay |
| `"clear"` | `what`: `"speech"` or `"noise"` forgets its measured levels (and the file's, for the noise) |

**The state.** `sti` holds the settings and the measurement's status; a preset saves the settings but not the measured
levels or the file (`preset_file_format.md`, Section 7.7).

| Field | Meaning |
|---|---|
| `measure_s` | The measuring time (s), 10 by default |
| `speech` | `source` (`"curve"` by default), `dba` (60), `typed_db` (seven levels, Table A.4 at 60 dB(A) by default), `measured_dbfs` (seven levels in dB re a full-scale sine, or `null`), `measured_at` (Unix seconds), `measured_channel` (the input from 0) |
| `noise` | `source` (`"none"` by default), `typed_db`, `file`, `file_channel`, `file_dbfs` (the file's seven levels), `measured_dbfs`, `measured_at`, `measured_channel` |
| `status` | `measuring` (`""`, `"noise"`, `"speech"` or `"file"`), `done_s` and `total_s` of the measurement under way, `message`, `input` (the response input from 0) and `input_fs_spl` (its dB SPL at full scale, `null` without a sound pressure calibration) |

**The levels used.** A measured level in dB re full scale becomes dB SPL with the response input's `input_fs_spl`;
typed levels and the curve are dB SPL. With both measured, the speech alone is the measured speech less the noise,
power from power, refused where an octave lies less than 0.1 dB above the noise. A measured level without calibration
beside a typed one is refused. Levels that are all relative leave the masking and the threshold out, and
`levels_note` says so.

**The page.** With the impulse method, the FRA page's foldable STI panel (`#fra-sti-panel`), under Room acoustics,
shows the STI, the STI of the response alone and the sources; a row per octave with `mti`, `mti_response`,
`speech_db`, `noise_db`, `c_noise`, `c_aud`, `inr_db` and `note`; and `m` of each octave against the modulation
frequency on a logarithmic axis. **Levels…** opens the non-modal Levels dialog (`#fra-sti-dialog`) with the sources,
the curve's level, the typed levels, the file and its channel, the measuring time, the measured levels, Measure noise,
Measure speech, Analyse and Cancel. **Save STI**, in the Measurements panel after Save room, writes `fra-N-sti.csv`: a
summary line, then a row per octave.

**The test noise.** The Generator's periodic noise (code 40, kind 8) takes sub-kind 2, IEC 60268-16's speech spectrum
(Table A.4): each octave from 125 Hz to 8 kHz at its level, pink within it, nothing outside the seven octaves, and only
the bins within the band set, so the band must hold 89.1 Hz to 11.22 kHz (plan Section 106.9).

**Checks.** `gateway/checks/sti_check.cpp`: Eq. 433 against exponential decays, the band-pass, the masking slope,
A-21's Steps 6, 13, 17 and 18, a decaying noise impulse, A-21's impulse response through the whole chain when
`a21.fb` is given as its argument, the octave meter, the levels from the settings and `fra_sti` in the poll and its
replay. `engine/diagnostics/dsp_checks.cpp`: the test noise's octaves. `gateway/checks/preset_check.cpp`: the `sti`
field of a preset and the speech spectrum of a Generator row. `frontend/checks/fra_page_check.js`: the panel, its
table and plot, its replay and the Levels dialog.

### 13.7 Automatic refinement of the stepped sine

The stepped sine can add points where the response changes fast, in passes inside one run, as `framework_plan.md`,
Sections 108.9 and 108.10, design and build it.

**The page's message.** The start message (`{type: "fra", action: "start", ...}`) carries `refine`, an object
`{on, threshold_db, finest, k, cap, phase, phase_deg, trend}` whose fields are each optional, a missing one taking the
default of `engine/src/refine.h` (off, 2 dB, 200, 3, 200, off, 30, off). `threshold_db` is the threshold $T$, above
0 dB; `finest` is $R$, from 1 to $10^6$, the finest spacing being $1/R$ of the grid's; `k` is the noise margin in
standard deviations, 0 or more; `cap` is the points added at most, a whole number, 0 for none; `phase_deg` is the phase
test's step $P$, above 0 and at most 180 degrees. A stepped start with `on` true sends code 89 right before code 70. A
value out of range refuses the start with "Invalid refinement settings." before anything is sent, and an engine that
does not know code 89 (result code 5) refuses it with "This engine has no refinement.". A swept start ignores
`refine`.

**Code 89**, `FRA_REFINE`: `args[0]` the threshold $T$ (dB), `args[1]` $R$, `args[2]` $k$, `args[3]` $P$ (degrees);
`iargs[0]` bit 0 on, bit 1 the phase test, bit 2 the trend test; `iargs[1]` the cap (0: none). It sets the refinement
for the next FRA start only (code 70 or 73), which takes it whether or not that start is refused. Refused with result
code 3, "Refinement settings invalid.", for a setting out of range while on.

**The run.** The grid is measured as before. Then the engine measures passes, each a stepped sine of the frequencies
the rule chose, with the run's settle, dwells and ramps, no pilot, placed by the run's offset between input and output.
The status command's `results[3]` (the steps) grows by each pass's steps when the pass is posted, and its reply reads
"Refining the stepped sine." while a pass plays. The result slot's table keeps the order measured, the grid's columns
before each pass's; the windows of Section 13.2 are unchanged. The gateway's `fra_result` gives the rows in frequency
order.

**The kept form and the presets.** The store's `fra_settings.refine` holds the page's settings, with the defaults above
(`gateway/src/state_defaults.inc`); a preset's FRA section carries it as `refine` (`preset_file_format.md`, Section
7.7).

**The page.** The tick box "Automatic refinement" below Minimum dwell, with a gear that opens the popup of the settings
(`frontend/web/refine_ui.js`; not modal, Close and Escape shut it) and an information icon.

### 13.8 Curve fit of poles and zeros

The FRA page fits a measurement it shows with poles and zeros in $s = jf$, as `framework_plan.md`, Section 111,
designs it and Section 111.15 builds it. The gateway makes the fit (`gateway/src/pz_fit.cpp`; the messages in
`fra_fit.cpp`), so that a program can ask for one too.

**The request.** `{type: "fra", action: "fit", id, f, re, im, snr_db, settings}`, from any page or program: the fit
needs neither the `fra` view nor the engine. `id`, a number or a text, comes back with the progress and the reply. `f`
(Hz), `re` and `im` are lists of one length, the measured response $H$ at each frequency; the page sends $H_1$ as the
plots show it: its gain as the 1k Norm switch shows it, which divides the gain only, and with another measurement marked
Ref, over the reference's $H_1$ shown so, the reference interpolated against $\log f$ as the plots do it and `null`
beyond its span (plan Sections 114 and 115). It makes them from both as measured, a normalised result's `norm_db` and
`norm_deg` added back (the `fra_result` row of Section 8), and raises the gain by the dB the plots show it above that,
`shown_db`. `snr_db`, each point's SNR in dB with `null` for a point without one, is as long, or `null` when the
measurement has none; over a reference, each point's SNR comes from both by Eq. 470 of the plan. A point whose frequency
is not above 0, with a value `null`, or with $H = 0$ is left out. At most 20 000 points. Each field of `settings` is
optional, with the default given:

| Field | Meaning |
|---|---|
| `mode` | `max` (Max Order, the default) or `fixed` (Fixed Order) |
| `poles`, `zeros` | 0 to 20 (20 and 20): Max Order's bounds or Fixed Order's orders, of the free roots; the table holds 20 poles and 20 zeros at most, the fixed ones included |
| `test` | `chi2` (Eq. 456 of the plan, the default) or `hp` (Eq. 457) |
| `k` | Eq. 456's margin, 0 to 1000 (3) |
| `s0` | Eq. 457's $S_0$, 0.001 to 1000 (2) |
| `weights` | `snr` (from each point's SNR, the default), `uniform` or `relative` ($1/\lvert H \rvert^2$) |
| `floor` | Eq. 459's floor of a point's relative noise, 0 to 1 (0.003, plan Section 118.5) |
| `delay_mode` | `none`, `entered` or `fitted` (the default): fitted from three starts, Eq. 460's slope over the region's top octave, over the octave below it, and 0, each a whole fit; the fit kept is a good one before one that is not, among the good ones the one with the fewest free roots, then the lower score, and among the others the lower score (plan Section 120) |
| `delay` | The entered delay, s, −10 to 10 (0) |
| `f_lo`, `f_hi` | The region's ends, Hz; `null` for the measurement's own ends (the default) |
| `cancel` | Fixed Order: cancel the pole-zero pairs whose removal keeps the fit good (false) |
| `stable` | Hold the free poles in the left half-plane (true): a pole the reweighted fit puts on the right is moved to its mirror image, and the refinement keeps every free pole's real part at or below 0; false lets them lie on either side, where one on the right stands for response before $t = 0$ (plan Section 118.6) |
| `fixed_poles`, `fixed_zeros` | At most 20 roots each, `[real, imaginary]` in Hz, a complex root standing for its pair (none) |

A request that does not read so is answered at once with `fra_fit`, `ok` false and `error` naming the field, such as
"settings.poles: a whole number from 0 to 20".

**Refine.** With `start`, `{poles, zeros, delay}`, the roots to start from as a table gives them (`[real, imaginary]`
in Hz, a complex root standing for its pair) and a fitted delay's start (s), the gateway refines those roots alone at
their numbers by Eq. 454 of the plan: no reweighted fit, no climb and no second start; with `stable`, a start's poles
on the right are moved to their mirror images first. `settings.fixed_poles` and
`fixed_zeros` stay fixed beside them; `mode`, `poles`, `zeros` and `cancel` are not used, and the points need no noise.
The reply's `why` is `refined`, with one step. The page's Refine sends the table shown this way, its roots marked fixed
as the fixed ones.

**The fit.** It runs on a task of its own with the gateway's lock released. After each fit of the climb and of the
reduction the page gets `{type: "fra_fit_progress", id, poles, zeros, score}`, `score` the chosen test's ratio, at most
1 for a good fit (`null` without noise). A page's newer request stops its older one, and
`{type: "fra", action: "fit_cancel"}` stops the page's fit: the fit ends after the step it is making, and its reply
says `ok` false with `error` "cancelled". A fit needs the points' noise for Max Order and for the cancellation (an SNR,
or the floor above 0); without it they are refused.

**The reply.** `{type: "fra_fit", id, ok}`, with `error` alone when `ok` is false, and otherwise:

| Field | Content |
|---|---|
| `why` | `good` (a good fit), `bounds` (none within the bounds: the closest kept), `points` (the climb stopped where a fit would have as many parameters as the data have real values: the closest kept), `fixed` (Fixed Order) or `refined` (a Refine) |
| `gain`, `delay` | $K$ and $T$ (s) of Eq. 449 |
| `poles`, `zeros` | The table: `[real, imaginary]` in Hz for each real root and the upper member of each pair (imaginary part above 0), the fixed ones included, ordered by modulus |
| `pole_fixed`, `zero_fixed` | For each root of the table, true where it was entered as fixed |
| `steps` | Each fit made, `[poles, zeros, score]`: the climb, then the zeros reduced; with the delay fitted, those from each start in turn |
| `cancelled` | The poles cancelled with as many zeros |
| `free_poles`, `free_zeros` | The free roots, each pair counting two |
| `has_noise` | Whether the points had a noise, from their SNR or the floor |
| `chi2_nu`, `score` | $\chi^2_\nu$ and the chosen test's ratio of the fit kept (`null` without noise) |
| `es_db`, `ns_db` | The error-to-signal and the noise-to-signal level over the region, dB (`ns_db` `null` without noise) |
| `points`, `f_lo`, `f_hi` | The points fitted, and their lowest and highest frequency |
| `synth` | `{re, im}`: the fitted response of Eq. 449 at each of the request's frequencies, `null` where it is not finite |
| `settings` | The settings as read, every field given |

**What the page keeps.** The FRA page keeps a measurement's fit with it, as its history entry's `fit` (Section 30.6):
the reply's `gain`, `delay`, `poles`, `zeros`, `pole_fixed`, `zero_fixed`, `why`, `steps`, `cancelled`, `free_poles`,
`free_zeros`, `chi2_nu`, `score`, `es_db`, `ns_db`, `points` and `settings`, with `region` (`[f_lo, f_hi]`), `signature`
(the data fitted, so that a change shows), `made_at` (ms since 1970) and `shown_db`, the dB the data fitted were shown
above their gain as measured (plan Section 115); a fit made over a reference adds `relative_to`, `{id, no}`, the
reference's entry and number. The two free tables, in `localStorage` under `scm-ui:/fra:fit-tables`, hold `gain`,
`delay`, `poles`, `zeros`, the marks, `region` and `shown_db`, and `relative_to` when copied from such a fit or refined
over a reference; one begun empty takes those of the data shown then. Add to the list makes an entry whose `result` is a
stepped `fra_result` with `stored_only` true: the table's response at the measurement's frequencies, less its `shown_db`
and times the reference as measured for a table with `relative_to`, in `rows`, and `synthesized`,
`{name, from, from_id, table, region, shown_db, outcome, relative_to}`: the name with the band ("fit of #1, 201.6 to
446.1 Hz"), the measurement's number and id, the table, the band the table was fitted over (`[f_lo, f_hi]`, left out for
a table without one), its `shown_db`, for the measurement's own fit
`{why, free_poles, free_zeros, chi2_nu, steps, cancelled, signature, made_at}`, and the reference. The new entry is
picked at once.

**A fit's band on the page** (framework_plan.md, Sections 146.5 and 146.6). The dialog's Region row holds
`#fra-fit-from-view`, which puts the frequency plots' zoomed view (the response plots' shared x view) into From and to
at four significant digits, or empties both when they are not zoomed, and `#fra-fit-zoom-band`, which zooms them to the
band of the table shown with a tenth of its log span either side, as one more Undo step. `#fra-fit-beyond` (Fits dashed
outside their band, ticked at first, kept as `beyond` in `scm-ui:/fra:fit-view`) draws each fit's entry outside its band
dashed, else not at all; inside its band an entry is drawn as a measurement is, its dashed parts setting no range and
leaving the readout to the solid part. While a fit's entry is the one picked last its band is shaded on the magnitude,
phase and group-delay plots in its colour, and the dialog's own table's band in the text's colour while that table is
drawn on the plots. With a fit's entry picked last, the dialog shows its table in the Fit view, read only, and fits the
measurement the entry names by `from_id`, picking that measurement again when the fit comes back; an entry without
`from_id` leaves nothing to fit.

**The kept form and the presets.** The store's `fra_settings.fit` holds the page's settings
`{mode, poles, zeros, test, k, s0, weights, floor, delay_mode, delay, stable}` with the defaults above
(`gateway/src/state_defaults.inc`), merged from `{type: "fra", action: "settings", settings: {fit: {...}}}` as the
form's other fields are. The region and the fixed roots belong to a measurement's fit and are not kept. A preset's FRA
section carries `fit` (`preset_file_format.md`, Section 7.7).

**Programs.** `POST /api/v1/message` takes the request as a page's (Section 39.2); its `wait` also waits for a fit the
remote page asked for, until the reply is sent, and the reply is among the answer's `messages`. A page message may be
1 MiB, on the WebSocket and on that route (it was 64 KiB): room for a request of some thousands of points, about 80 kB
for a gated impulse response's 1800. Like every JSON the gateway reads, it may nest 64 levels at most, the message's
own object the first (framework_plan.md, Section 147.5, fix A); a deeper one is dropped as no message.

### 13.9 The measurement and the curve fit as MATLAB and Python scripts

The FRA page writes a measurement, with a table of the curve fit, as a script for MATLAB or for Python, and the browser
saves it (`framework_plan.md`, Sections 113 and 116; `web/fra_export.js`). No message goes to the gateway.

**Where.** The measurements' list's `#fra-hist-save-m` (Save .m) and `#fra-hist-save-py` (Save .py), after Save norm.,
write the measurement picked last with its own fit where it has one, as `fra_N.m` or `fra_N.py`, N its number. The
curve-fit dialog's `#fra-fit-save-m` and `#fra-fit-save-py`, beside Add to the list, write the table shown with the
measurement as `fra_N_fit`, `fra_N_table1` or `fra_N_table2` with `.m` or `.py`; its line, `#fra-fit-table-note`, says
"Saved fra_5_fit.m" or why not. The names hold letters, digits and underscores only, so that MATLAB runs a script by its
name and Python imports it.

**The data.** With a table, the measurement as the table was fitted to it: $H_1$ as measured, over its reference's $H_1$
as measured when the table has `relative_to` (the reference interpolated against $\log f$, NaN beyond its span, each
point's SNR from both by the plan's Eq. 470), the gain raised by the table's `shown_db` (Section 13.8). The dialog
refuses a table whose reference is gone; the list then writes the measurement without the model, and a comment line says
why. Without a table, the measurement as the list shows it, its gain as the 1k Norm switch shows it. The comment lines
say so in plain sentences (plan Section 121.2).

**The variables** (the plan's Table 294). `f_hz`; `H`, complex, NaN where a point has no value; `snr_db`, NaN where a
point has none. With a table: `z_hz` and `p_hz`, complex, each pair listed twice; `z_fixed` and `p_fixed`; `K_hz`; `T`
in seconds; `region_hz`, the band the table was fitted over, `[lo, hi]` or `(lo, hi)` in Hz, NaN without one;
`z`, `p` and `k` in rad/s ($z = 2\pi z_\mathrm{Hz}$, $p = 2\pi p_\mathrm{Hz}$, $k = K (2\pi)^{P-Z}$);
`H_model`, the model at `f_hz` with $e^{-j\omega T}$; the model as an object, MATLAB's
`sys = zpk(z, p, k, 'InputDelay', T)` where the Control System Toolbox is there, `zpk(z, p, k)` when $T < 0$ (an
advance, which no causal model holds; `H_model` keeps it), and Python's `model`, python-control's
`zpk` or else SciPy's `ZerosPolesGain`. Last `meas`, the data as frequency-response data: MATLAB's `frd` in hertz, the
points with a value, or python-control's `frd` in rad/s, else `None`.

**The text.** Comment lines first: the measurement (its number, the list's words, run, method, inputs, output and
level), how its data were taken, the model's source with a fit's outcome, region and setup, and the time written as
`written:` and `written_unix:` (Section 37). Each number is the shortest decimal text that reads back as the same
double; a missing one is `NaN` in MATLAB and `nan` in Python. The files are ASCII: the page's words with $\chi$, $\nu$,
a superscript, a minus sign or a degree sign are spelt out. The scripts name no notes of the repository.

**Examples.** `frontend/examples/`, installed in the package's `examples/`: `fra_script_bode.py` and
`fra_script_lti.py` read such scripts, and `fra_loopback_e2x2.py` is one, the E2x2's loop with its automatic fit (plan
Section 121).

**Checks.** `frontend/checks/fra_export_check.js` (the writers; the Python script run with a Python that has NumPy
and SciPy, else skipped and said so, plan Section 121.5; `--write DIR` for MATLAB),
`notes/framework/scripts_archive/fra_export/fra_export_matlab_check.m`, `fra_page_check.js` (the list's buttons) and
`notes/framework/scripts_archive/pz_fit/pzfit_dialog_render.py` (the buttons in a headless Edge, the downloads run).

### 13.10 Decay views of the impulse response

The FRA page's decay views (framework_plan.md, Section 122): slices of the impulse response kept for the run, each a
level against frequency at a delay after the impulse's peak, in three views, the sliding window, the cumulative spectral
decay (CSD) and the burst decay, with REW's definitions and names (framework_plan.md, Section 122.7). The gateway
computes them on the page's request (`gateway/src/decay_views.cpp`); a pop-up of the Room acoustics panel draws them
(`web/fra_decay.js`).

**The request.** The page sends `{type: "fra", action: "decay", run, revision, view, low_hz, high_hz, ...}` with the
fields of its view; a field left out takes the default.

| Field | Views | Meaning | Default |
|---|---|---|---|
| `run` | All | The run of the impulse kept (`fra_impulse`'s `run`) | Needed |
| `revision` | All | Any value, returned as it came, so that the page drops the replies to its older requests | `null` |
| `view` | All | `"window"` (sliding window), `"csd"` or `"burst"` | `"window"` |
| `low_hz`, `high_hz` | All | The band (Hz), low above 0 and below high | 20, 20 000 |
| `slices` | All | The slices, 2 to 401, whole | 51 |
| `ppo` | All | Points per octave of the frequency grid, 1 to 192, whole | 96 |
| `rise_ms` | Window, CSD | Rise time: the left side's width, before the delay (ms, more than 0) | 100 |
| `window_ms` | Window, CSD | Window: the right side's width, after the delay (sliding window) or after the peak (CSD) (ms, more than 0) | 500 |
| `range_ms` | Window, CSD | Time range: the last slice's delay (ms, 0 or more; in the CSD less than `window_ms`) | 300 |
| `smoothing` | Window, CSD | $N$ of the 1/$N$ octave smoothing, 1 to 96, 0 for none, whole | 48 |
| `bandwidth` | Burst | The band, 3 for 1/3 octave or 6 for 1/6 octave | 3 |
| `periods` | Burst | The span in periods of each frequency, more than 0 and at most 200 | 40 |

**What the gateway computes.** The delays count from the impulse's peak $t_0$ (`peak_frame`, the largest
$\lvert h \rvert$); samples outside the kept impulse count as zeros. Below, $f_\mathrm{lo}$ and $f_\mathrm{hi}$ are
`low_hz` and `high_hz`, $K$ the slices, $P$ the points per octave, $R$ the time range and $S$ the span in periods. The
work runs on a copy of the impulse with the gateway's lock released, as the gate's response does.

- **Sliding window and CSD** (the plan's Eqs. 480 and 481). Slice $k$ lies at the delay $\tau_k = R\,k/(K - 1)$, rounded
  to a sample. Its window starts the rise time before the delay with a Hann half rising over $n_r$ samples,
  $w_j = 0.5 - 0.5\cos(\pi (j + 0.5)/n_r)$, and goes on with the right side of $n_w$ samples, flat and then a Hann half
  over its last quarter (Tukey 0.25), which starts at the delay in the sliding window and at the peak in the CSD, whose
  right end so stays at $t_0 +$ `window_ms` for every slice. The windowed samples are transformed with a real FFT of the
  power of two at least $\max(4(n_r + n_w), 16\,384)$, and each level is $10 \log_{10}$ of the power averaged over the
  bins within half of 1/$N$ octave on either side of the point, or, where no bin falls inside (or with no smoothing),
  interpolated linearly between the two bins around it; a unit impulse at the peak reads 0 dB in the first slice. The
  grid is $f_i = f_1\, 2^{i/P}$ from $f_1 = \max(f_\mathrm{lo}, 1\ \mathrm{Hz})$ up to $\min(f_\mathrm{hi}, 0.45 f_s)$.
  The resolution reported is the first slice's, $f_s/(n_r + n_w)$.
- **Burst decay** (the plan's Eqs. 483 and 484). The grid runs from $\max(f_\mathrm{lo}, 10\ \mathrm{Hz})$ up to
  $\min(f_\mathrm{hi}, 0.45 f_s\, 2^{-b/2})$, $b$ the band in octaves (1/3 or 1/6). At each frequency $f$, with
  $\sigma_t f$ from Eq. 484 and $\sigma_f = 1/(2\pi\sigma_t)$, the response from $t_0 - 6\sigma_t$ to
  $t_0 + S/f + 6\sigma_t$ is transformed, multiplied by the Gaussian $e^{-(f' - f)^2/(2\sigma_f^2)}$, and turned back
  with its Hilbert transform (the spectrum times $-j$); the envelope, the magnitude of the two, is divided by the band's
  own response to a unit impulse at its centre, $(1/N)$ times the Gaussian summed over all $N$ bins, so that a unit
  impulse reads 0 dB at the reference. Slice $k$ reads it at $t_0 + n_k/f$, $n_k = S\,k/(K - 1)$, linearly between
  samples, as $20 \log_{10}$ of it.

**The reply.** `fra_decay`, to the page that asked:

| Field | Meaning |
|---|---|
| `run`, `revision`, `view` | As asked (`run` 0 when the request had none) |
| `error` | Present only when refused, with none of the fields below |
| `settings` | The settings used: `low_hz`, `high_hz`, `slices`, `ppo`, and `rise_ms`, `window_ms`, `range_ms`, `smoothing` or `bandwidth`, `periods` |
| `freq_hz` | The grid (Hz, to $10^{-4}$) |
| `delays`, `delay_unit` | Each slice's delay from the peak, to $10^{-6}$ and written as the shortest decimal, in `"ms"` or, for the burst decay, `"periods"` |
| `levels` | One array per slice, the first at the peak: a level in dB (to 0.01) per point of `freq_hz`, `null` where there is none |
| `resolution_hz` | Sliding window and CSD only: the first slice's resolution, $1/(T_r + T_w)$ |
| `peak_ms` | The peak, the delays' reference, in ms after the reference origin (frame 0 of the impulse) |
| `note` | Empty, or "The later slices reach past the recorded response's end, N ms after its peak, and take zeros there." when the burst decay's span at its lowest frequency, the CSD's fixed right end (its window) or the sliding window's range plus window passes the kept impulse's end |

The refusals: "Choose the view: window, csd or burst."; "Enter whole numbers for the slices, the points per octave, the
smoothing and the band."; "The impulse response is no longer available." (no `run`, another run kept, or none); "There
is no impulse response."; "The impulse response has no peak inside it."; "Give the band a low frequency above 0 and
below its high one."; "Take 2 to 401 slices."; "Take 1 to 192 points per octave."; for the burst decay "The burst
decay's band is 1/3 or 1/6 octave.", "Take a span of more than 0 and at most 200 periods." and "The band lies outside
what the burst decay shows: from 10 Hz to just under 0.45 times the rate."; for the other two "Enter finite times.",
"Give the rise time more than 0 ms.", "Give the window more than 0 ms.", "Give a time range of 0 ms or more.", "The rise
time and the window need a few samples each at this rate.", "Make the rise time and the window shorter: at most 2^20
samples together.", "Take a smoothing of 1/1 to 1/96 octave, or 0 for none.", in the CSD "In the cumulative spectral
decay the window's right end stays: make the time range shorter than the window.", and "The band lies outside what the
views show: up to 0.45 times the rate."; and "Out of memory for the transform.".

**The page.** **Decay…** (`#fra-room-decay-open`), beside the Room acoustics panel's band list, opens the floating
dialog `#fra-decay-dialog` (Section 9.10) beside the panel; Close and Escape shut it, and it shuts when the panel is
hidden. It holds View and Case, then the view's fields: Rise time (ms), Window (ms), Time range (ms) and Smoothing, or
Band (1/3 or 1/6 octave) and Span (periods); then Slices, Points per octave and Level range (dB). Each field's label is
hidden with it. The cases fill the fields: **Room**, the sliding window with 100 ms, 500 ms, 300 ms, 51 slices, 1/48
octave and 96 points per octave; **Speaker**, the CSD with 1 ms, 10 ms, 9 ms, 51 slices, 1/48 octave and 96 points per
octave, its time range of 9 ms shorter than its window of 10 ms as the CSD needs (the user's decision,
framework_plan.md, Section 122.8); both with the burst decay's 1/3 octave, 40 periods, 201 slices and 48 points per
octave. The band is the room table's picked row (Broadband the measured band, up to $0.45 f_s$). The page asks when the
dialog opens and at once when the view or the case changes, 250 ms after another field changes or a new impulse or band
arrives (Level range only draws again), and ignores a reply whose `revision` is not its last. A line under the form
gives the band, its edges and the resolution, and, when the plot cannot hold every slice, how many it draws; the message
line gives the note or the refusal in the error colour.

The plot draws the slices one behind another in 3D with `wf3d.js` at 45 degrees, each slice $0.55$ of the plot's height,
the first at the back, over a logarithmic frequency axis, its top the next 10 dB above the largest level plus 1 dB and
its floor Level range below that (60 dB at first). It draws every slice while each step between two slices' baselines
keeps 2 px, else every $s$-th from the first, $s$ the smallest step that fits or a larger one dividing the slices less
one while it draws at least half as many (framework_plan.md, Section 122.8). The cursor line gives the frequency, the
delay and the level of the slice drawn nearest the pointer, and is emptied by new slices.

**Save CSV** writes `fra-N-decay-<view>.csv` (N as Save room's) in REW's text conventions, lines ending in CR LF: header
lines that begin with `* ` (the measurement and run, the view, the band and resolution, the settings, the reference, the
unit), the last `* Freq(Hz), 0 ms, 6 ms, ...` (or periods); then a line per frequency, rising, the frequency to
$10^{-4}$ Hz and a level per slice to 0.01 dB, empty where there is none, separated by a comma and a space. REW imports
no decay data; it computes its own decay views from the impulse WAV (**Save WAV**, `fra_impulse_wav`), and with the same
settings it should draw the same slices, which has not been tried (framework_plan.md, Section 122.8).

**Checks.** `gateway/checks/decay_views_check.cpp` (Eq. 484's widths, a unit impulse, a resonance's slopes against Eqs.
485 and 486, three modes, the refusals, the reach past the end, the reply's fields and its delays' text);
`frontend/checks/fra_decay_render_check.py` (the pop-up in a headless Edge against a stand-in gateway: the cases'
requests, the form's pairs, the band line, the drawing, the cursor, the slices drawn, Save CSV, a refusal);
`fra_page_check.js` loads `wf3d.js` and `fra_decay.js` with the page.

### 13.11 Automatic level of the stepped sine

The stepped sine can set each point's drive from what the point measured, holding one input at a target, as HP's dynamic
signal analysers set their source level; `framework_plan.md`, Section 143, designs it and Section 143.8 says what was
built.

**The page's message.** The start message (`{type: "fra", action: "start", ...}`) carries `auto_level`, an object `{on,
hold, target_dbfs, band_db, ceiling_dbfs, other_ceiling_dbfs, start_dbfs, tries}` whose fields are each optional, a
missing one taking the default of `engine/src/auto_level.h` (off, `"response"`, -1, 2, -0.5, -0.5, -15.5, 4). `hold` is
`"response"`, `"reference"` or `"difference"`, the reference input less the response input; the levels are in dBFS from
-200 to 0, `band_db` lies above 0 and at most 40, `start_dbfs` at or under `ceiling_dbfs`, and `tries` is a whole number
from 0 (no count) to 100. A stepped start with `on` true sends code 22, then code 89 when the refinement is on, then
code 70, whose level is then `start_dbfs`. Settings of the wrong kind, or out of range while `on` is true, refuse the
start with "Invalid auto level settings." before anything is sent; settings that are off refuse nothing. An engine that
does not know code 22 (result code 5) refuses the start with "This engine has no auto level.". A swept start ignores
`auto_level`.

**Code 22**, `FRA_AUTO_LEVEL`: `args[0]` the target (dBFS), `args[1]` the band ($\pm$ dB), `args[2]` the drive's ceiling
(dBFS), `args[3]` the other input's ceiling (dBFS), `args[4]` the first point's drive (dBFS); `iargs[0]` bit 0 on,
`iargs[1]` what is held (0 the response input, 1 the reference input, 2 their difference), `iargs[2]` the measurements
of a point at most (0: no count). It sets the automatic level for the next FRA start only (code 70 or 73), which takes
it whether or not that start is refused. Refused with result code 3, "Auto level settings invalid.", for a setting out
of range while on. A start that takes it is refused with "Auto level needs a reference." when the reference input or the
difference is held without a reference input, "Stimulus ceiling above limit." when the ceiling lies above the output's
level limit, and "Too many points for auto level." for more than 16000 points.

**The run.** One point at a time: each try of a point is a pass of one step at its own drive, posted after the try
before has been measured, with the run's settle, dwell and ramps and no silence before it. The rule of
`framework_plan.md`, Section 143.8, decides after each try whether the point is kept, measured again or left out. A
window in which the response or the reference input reaches full scale ($|x| \geq 0.99999$) never ends a run with the
automatic level on; it lowers the drive instead. The next point starts from the drive the last try called for; a point
the refinement adds starts from the drive of the nearest point measured. The status command's total grows by one at each
try past a point's first.

**The result.** Rows 11 and 12 of the stepped table (Section 13): the drive each point was measured at, and its mark, 0
kept in the band, 1 kept at a ceiling (the drive's, or the level that puts the other input at its own), 2 kept where the
correction turned back, 3 kept at the count of measurements, 4 left out, its input still at full scale at its last try,
the point's other rows then missing. A run without the automatic level writes its level into row 11 and leaves row 12
missing. The gateway's `fra_result` carries the rows; its CSV names them `drive_dbfs` and `auto_level_mark`.

**The Impedance page.** Its settings (`{type: "impedance", action: "settings", auto_level}`) carry the same object,
merged into the page's own and taken only when the whole is valid; its `hold` defaults to `"difference"`, $U_1 - U_2$,
the voltage across the reference resistor, so that the device is measured at a constant current. Each Measure sends code
22 before code 70; a refusal of code 22 is named in the step's row ("This engine has no auto level.", or "The auto level
was refused: " and the engine's reply). The state's `impedance.cfg.auto_level` and the fixture calibration sets' `cfg`
hold it. The device's `impedance_result` carries `drive_dbfs`, each point's stimulus level, for a sweep made with the
automatic level (row 12 with a mark), its partial results too, and the page's plot readouts end with ", Stim. -12.5
dBFS" for the point at the cursor.

**The kept forms and the presets.** The store's `fra_settings.auto_level` (defaults in
`gateway/src/state_defaults.inc`), `impedance.cfg.auto_level` and `sweep_settings.auto_level` hold the pages' settings;
a preset's FRA, Sweeps and Impedance sections carry `auto_level` (`preset_file_format.md`, Sections 7.7 to 7.9).

**The pages.** A gear beside the level field opens the popup of the settings (`frontend/web/auto_level_ui.js`; not
modal, Close and Escape shut it), the tick box On first; while it is on, the level field shows Auto, greyed, its value
kept. The FRA page draws rows 11 and 12 in its Stimulus level panel, the Sweeps page its points' levels as the quantity
Stimulus level (Section 143.8); the pages say Stimulus where the data say drive. Checks: `dsp_checks`,
`gateway/checks/fra_check.cpp`, `impedance_check.cpp`, `sweep_check.cpp`, the pages' checks and
`frontend/checks/auto_level_render_check.py`.

## 14. Requests from the front end to the engine: averaging and the cross-spectrum

The page offers the averages of Section 11.2 with a length set as a number of segments, as a duration, or open until
the user stops it, and the cross-spectrum of two input channels, which lowers the floor of noise that the two
channels do not share. The gateway computes both in Python today (`frontend/scm_client/processing.py`, class
`Spectrum`), following `spectrum.cpp` step for step; these requests let the engine's live spectrum (Sections 10 and
11) produce the same results, so that the gateway can forward them and keep its code as the reference. Each request
ends with the check that shows it is met.

**Status in the engine core (commit 22c2bce).** 14.2: `welch_set_cross` and `live_spectrum_cross` keep the averaged
cross-spectrum from the channels' transforms, the result's cross row, flag bit 5 and the fields from offset 128 are
in Section 10, and command 37 is in Section 11.3; the engine agrees with `scipy.signal.csd` to $1.7 \times 10^{-13}$
relative (the archived `welch_reference_check.py` on a run of `fft_demo --cross 0,1`), and the uncorrelated floor
fell by 10.1 dB from 4 to 400 segments. The comparison with `Spectrum.cross_power` of the Python reference is the
front end's check. 14.3: `welch_hold` and `live_spectrum_hold`, flag bit 6 and command 38; the check of 10, hold,
10, continue, 10 gives the mean of segments 1 to 10 and 21 to 30. 14.4: `welch_hop_from_overlap`, stated with
command 33. 14.5: stated in `spectrum.h` and Section 11.2, and published as `equivalent_segments`. The engine
executable still has to execute commands 37 and 38 (Section 11.4).

### 14.1 Why two channels lower the floor

Two inputs carry the same signal $c$, for example the output of a device under test split to both inputs, and each
adds its own noise, $a$ and $b$:

$$x(t) = c(t) + a(t), \qquad y(t) = c(t) + b(t).$$

With $X_k$ and $Y_k$ the transforms of the windowed segment $k$ of the two channels ($k = 1, \ldots, m$) and $w_i$ the
window, the averaged cross-spectrum in the one-sided power scaling of `welch_power` is

$$\hat G_{xy} = \frac{2}{\left(\sum_i w_i\right)^2}\,\frac{1}{m}\sum_{k=1}^{m} X_k^{*}\,Y_k,$$

without the factor 2 at 0 Hz and at half the sample rate, so that the same sine of amplitude $A$ on both channels
reads $A^2/2$, as in the power spectrum. When $a$, $b$ and $c$ are independent, the products that contain $a$ or $b$
have zero mean, and $\hat G_{xy}$ converges to the power spectrum of $c$ alone [X1, Eqs. (10) and (11)]. What is left
of $a$ and $b$ falls as $1/\sqrt{m}$: for uncorrelated noise alone the expected magnitude is

$$E\,|\hat G_{xy}| = \sqrt{\frac{\pi}{4m}}\,\sqrt{G_{aa}\,G_{bb}}$$

[X1, Section 6.2.1], 5 dB lower for every tenfold increase of $m$ [X1, Section 3.1]. Noise that both channels share
is part of $c$ for this estimator and does not fall [X1, Section 3.2]: crosstalk between the channels, and, in a
stereo converter, noise of the common voltage reference, clock or supply, or a field that acts on both inputs.

The page shows the cross-spectrum in one of two forms. $|\hat G_{xy}|$ is never negative but carries the residue of
the uncorrelated noise as a bias. $\max(\mathrm{Re}\,\hat G_{xy}, 0^+)$ takes the real part of the average, which the
uncorrelated noise does not bias, and replaces negative values by the smallest positive number so that it can be
drawn in decibels; Rubiola and Vernotte prefer it [X1, Section 6.6]. The real part assumes that the common signal
arrives in phase on both channels: a delay $\tau$ between them multiplies it by $\cos(2\pi f \tau)$. An input that inverts the
common signal makes the real part negative; the spectrum message's `invert` then takes channel $b$ with the opposite sign
(framework_plan.md, Section 85.6).

**How long it takes.** To bring the uncorrelated floor $\Delta L$ dB below one channel's own floor takes
$m = 10^{\Delta L/5}$ segments. With $n_\mathrm{fft} = 8192$ at $f_s = 48$ kHz and 50 % overlap a segment comes every
$h = 4096$ frames, $h/f_s = 4096/48000 = 85.3$ ms, so

- $\Delta L = 10$ dB: $m = 10^{2} = 100$ segments, $100 \times 85.3\ \mathrm{ms} = 8.5$ s;
- $\Delta L = 20$ dB: $m = 10^{4}$ segments, $10^{4} \times 85.3\ \mathrm{ms} = 853$ s, about 14 minutes;
- $\Delta L = 30$ dB: $m = 10^{6}$ segments, $10^{6} \times 85.3\ \mathrm{ms} = 8.5 \times 10^{4}$ s, about 24 hours.

The method is therefore practical for 10 to 20 dB. On synthetic data (a common tone and independent white noise on
two channels, Hann window, 50 % overlap) the Python reference gives a fall of 9.9 dB from $m = 4$ to $m = 400$ and a
floor within 0.2 dB of $\sqrt{\pi/(4m)}$ at $m = 400$ (`frontend/checks/processing_checks.py`). Overlapping
segments are not fully independent, so the gain per segment is a little smaller than for separate segments.

### 14.2 The cross-spectrum in the live spectrum

`xspectrum.h` already averages $G_{xy}$ as a complex number with the weights of `spectrum.cpp` and takes channels from
an interleaved buffer through its strides, which is what the method needs; it outputs the frequency responses, the
coherence and the densities, but not $G_{xy}$ itself, and it keeps only $\sum w_i^2$, not $\sum w_i$. Requested:

1. The live spectrum computes, when it is switched on, the averaged cross-spectrum of a pair of input channels $a$
   and $b$, $G_{ab} = X_a^{*} X_b$, with the averaging rules of Section 11.2 (peak hold averages it linearly, as
   `xspectrum.cpp` does). It can be accumulated in `process_segment` of `spectrum.cpp` from the transforms already
   made for the channels, which avoids transforming the two channels a second time; that choice is the engine's.
2. The spectrum result then carries one more row after the channels: $|G_{ab}|$ or $\max(\mathrm{Re}\,G_{ab}, 0^+)$
   in the result's scaling (power: $10 \log_{10}(2|G_{ab}|)$ with $G_{ab}$ one-sided in FS², so that it compares
   with the channels' rows; density: the same with the density's normalisation), $-300$ where the value is not
   positive. A new flag bit, for example bit 5 `RESF_CROSS`, says that the last row is the cross-spectrum and that
   `channels` counts it; new header fields after offset 128 give the form (0 off, 1 magnitude, 2 real part) and the
   two channel numbers. The spectrum slot needs `max_channels` of one more than the stream's channels.
3. A command sets it, for example code 37 `SPECTRUM_CROSS` with `iargs[0]` the form, `iargs[1]` channel $a$ and
   `iargs[2]` channel $b$, and starts the average again. (The four `iargs` of code 33 are in use; a separate code
   leaves their meaning unchanged.)

Check: on the same frames, the engine's $G_{ab}$ agrees with `Spectrum.cross_power` of the Python reference and with
`scipy.signal.csd` (same window, `detrend="constant"`, `scaling="spectrum"`) within $10^{-5}$ relative, in a check like
the archived `welch_reference_check.py`; and for independent noise on the two channels $|G_{ab}|/\sqrt{G_{aa}G_{bb}}$
falls by 10 dB from 4 to 400 segments, within 1.5 dB.

### 14.3 Stopping and continuing an average

"Until stopped" is a linear average with $N = 0$ that the user stops and later continues without clearing. Requested:
`live_spectrum_hold(Live*, bool)` and a command, for example code 38 `SPECTRUM_HOLD` with `iargs[0]` 1 to stop and 0
to continue. While stopped, segments are still formed on the hop grid but not added, as `welch_feed` does once
`welch_complete` holds, the last result stays published, and a flag bit, for example bit 6 `RESF_HELD`, says so. The
same applies to the cross-spectrum. Check: 10 segments, stop, 10 more segments of data, continue, 10 more: the average
holds 20 segments and equals the mean of segments 1 to 10 and 21 to 30.

### 14.4 A duration as the length of an average

The page converts a duration $T$ into a count with the hop $h = \mathrm{round}(n_\mathrm{fft}(1 - \mathrm{overlap}))$:

$$N = \max\left(1,\ \left\lfloor \frac{T f_s - n_\mathrm{fft}}{h} \right\rfloor + 1\right),$$

the number of segments whose data lie within $T$ seconds of continuous data. For example $T = 0.1$ s at $f_s = 48$ kHz
with $n_\mathrm{fft} = 1024$ and $h = 512$: $N = \lfloor (4800 - 1024)/512 \rfloor + 1 = 7 + 1 = 8$. Requested: the engine
derives the hop from the overlap of code 33 with the same rounding, and states it in Section 11.3, so that a count the
page sends covers the duration the user set.

### 14.5 The equivalent number of averages of the exponential average

The page states how far the uncorrelated noise has fallen, $5 \log_{10} m$ dB after $m$ segments. For the exponential
average it uses its equivalent count. With the weight $\alpha = 1/N$ the average of independent segment estimates of
variance $\sigma^2$ settles at the variance

$$\sigma_\infty^2 = \frac{\alpha}{2 - \alpha}\,\sigma^2 = \frac{1/N}{2 - 1/N}\,\sigma^2 = \frac{\sigma^2}{2N - 1},$$

the variance of a linear mean of $m = 2N - 1$ segments. Between the arithmetic mean of the first $N$ segments and
steady state, the page uses the equivalent count published by the engine or the gateway, as described in Section 11.2.

### 14.6 On the front end's side

Section 11.4 asks the command path to wire the live processor and commands 30 to 36 into the engine executable, and
Section 10 asks `layout_dump` to print the results structures; both are the command path's files (Section 1). Once
they are done, the gateway reads the results mapping and forwards the engine's scope and spectrum, keeping its NumPy
code for the checks. The layout of the state record changed to version 4 with `results_mapping`; the Python mirror
follows it (`frontend/scm_client/layout.py`), and `layout_dump` prints the new field.

## 15. Requests from the front end to the engine: recording

The page will record the input and the output. `recording.md` compares six designs and suggests a recorder process of
its own that reads the rings like any client, with a queue in RAM between the copying and the writing; that recorder
now exists in `frontend/recorder/` (`recording.md`, Section 6), and Section 15.5 states what it offers the gateway and
the page. A recording needs three things from the engine core, listed here with the check that shows each is met.

### 15.1 The generator's changes as events

A recording of the input cannot say from its own files what was played: a tone set with command 20 and the sources of
Section 12 leave no event. Requested: an event for every change the render thread applies to the generator (a source
started, retuned, changed in level or channels, or stopped), with the output index at which the change takes effect
in `index`, and the source's number, kind and parameters in the arguments, encoded as the engine core chooses, so that
a recorder can copy the events of its span into the sidecar and a client can rebuild what the generator alone
produced. Check: frames rebuilt from the events of a recording's span agree with a recording of the output ring to the
rounding of 32-bit floats, wherever no sample was held at the level limit and no frame was skipped.

### 15.2 The offset between output and input in the state record

The loopback probe measures the offset $\Delta$, $n_\mathrm{in} = n_\mathrm{out} + \Delta$, and command 35 gives it to
the engine, but no client can read it back. Requested: $\Delta$ in frames as a 64-bit float in the state record, NaN
while it is unknown, so that a recorder writes it into both sidecars and starts the output's file at the input's first
index less $\Delta$. This changes the control mapping's layout (Section 2). Check: after command 35 the state record
shows the same $\Delta$, and `frontend/checks/layout_check.py` passes against the new layout.

### 15.3 The output ring and a hold

`output_render` appends its block record and then calls `ring_write` without looking at its result
(`engine/src/output.cpp`, line 69). If a reader held the output ring and the ring filled, the frames would reach the
device but not the ring, the write count, which is the output index, would stop, and the generator would render the
same indices again. Requested: either a refused write handled as the capture handles one (the frames still go to the
device, the index moves on, and a gap record marks the frames missing from the ring), or a stated rule that the
output ring is never held. Only the designs that hold a ring need it (`recording.md`, Sections 3.1 and 3.4). Check: a
held output ring that fills keeps the output index equal to the device's play position.

### 15.4 The level limit in the state record

The engine holds every output sample within a level limit that is set when it starts (`--limit-dbfs`, 0 dBFS, full
scale, by default, the user's decision; −6 dBFS before; `engine/apps/engine_main.cpp`; plan, Table 18) and holds a tone's or a source's amplitude at it, but no client can read the
limit: the generator page's sum block can only say that it exists, and a level held at the limit shows only in the
applied level of a reply. Requested of the engine executable (the command path) and of the state record (the engine
core): the limit in dBFS as a 64-bit float in the state record, or in the reply of code 43 if the layout should not
change. Check: `layout_check.py` with the new field, and the gateway's `state` carrying it as `output_limit_dbfs`.

### 15.5 The recorder process and what it offers the gateway and the page

The recorder is `recorder.exe` (`gateway/recorder`, ported from the retired `frontend/recorder/record.py`), a process
of its own that the gateway, a script or a terminal starts; `gateway/recorder/recording_guide.md` explains its use.
It is a client of the engine like the gateway (Section 4), registered under the name `recorder` followed by the
recording's name, and it changes nothing in the engine. These are its interfaces; a change to any of them is made here
first. A recording's name is 1 to 64 of the characters A to Z, a to z, 0 to 9, `.`, `_` and `-`; the Files page's
listing also shows names of up to 80 such characters, so that files named by other means are listed.

**Starting it.** The command line is

```
recorder.exe [--streams input|output|input,output] [--seconds T] [--pre S]
             [--dir DIR] [--name NAME] [--queue-seconds Q] [--poll-ms P]
```

`--streams` chooses the streams (default `input`); `--seconds` the length (default: until stopped); `--pre` how far in
the past the recording starts, limited to what the ring still holds (`recording.md`, Eq. (6)); `--dir` the folder
(default `soundcard-recordings` in the user's home folder); `--name` the base name (default `rec-` with the local date
and time); `--queue-seconds` the queue in RAM (default 60 s); `--poll-ms` the copy interval (default 30 ms). It exits
with 0 after a recording, and with 1 if no engine runs or the engine has no stream of the kind asked for. A gateway
that wants the recording to outlive it starts the process detached, in a process group of its own and without a
console window.

**Its files.** For each stream, `DIR/NAME_input.f32` or `NAME_output.f32` (interleaved 32-bit float frames,
little-endian; frame $k$ is engine index first $+\,k$; missed frames are zeros), `.blocks` (the stream's 32-byte block
records of the span, as in Section 2) and `.json` (the sidecar: `phase` `recording` or `ended`, `started_utc`,
`stream` with `slot`, `direction`, `device`, `share_mode`, `wait_mode`, `session`, `generation`, `stream_mapping` and
`pre_seconds`, then `sample_rate`, `channels`, `sample_format`, `first_index`, `stop_index`, `files`, `time` (below, "Its absolute time"), and at the end
`ended`, `frames`, `last_index`, `frames_missed`, `missed` as pairs of first index and length, `block_records_lost`,
`events` as the dictionaries of the engine's events, and `error`). `recorder.exe --export SIDECAR [--format
auto|wav|rf64] [--out OUT]` writes a WAV or RF64 file of the samples beside them.

For a stereo input or filtered recording, `channel_map` gives the map at `first_index` as `"LR"`, `"LL"`,
`"RR"`, or `"RL"`. It is `null` when the mapping for that frame is unavailable. This includes the initial
sidecar for a recording that begins at the write head before its first packet is published. The final
sidecar includes `channel_map_segments`, a list of known spans with `first_index` (absolute engine index),
`frames`, and `map`. Adjacent spans with the same map are combined, and segments are clipped to the
recorded span. Missing or untagged block records leave holes in that list. The separate `missed` field
continues to mark frames replaced with zeros by the recorder. The fields apply only to stereo input
and filtered streams.

For stereo capture, bits 10–12 of a block's `flags` encode the map. Code 0 means unavailable. Codes 1–4
mean LR, LL, RR, and RL, respectively. These bits carry through to the filtered block log. The block record
size and discontinuity flags retain their existing meaning.

**Its absolute time.** `started_utc` is the recorder's wall clock, to the second, when it opened the files, and no
sample's time; the sidecar's `time` gives that. The block records' `qpc_100ns` are on the engine's packet clock
(`CLOCK_MONOTONIC` on Linux, the performance counter on Windows, in 100-ns units; `engine/src/platform_*.cpp`,
`plat_monotonic_100ns`), which counts from the machine's start and has no date. `time` holds `clock` (that clock's
name), `units` (`100 ns`), `utc_epoch` (`1601-01-01T00:00:00Z`: UTC is counted in 100-ns units from then, as a Windows
FILETIME and the engine's `plat_utc_100ns`), `synchronized` (whether the system keeps its clock synchronized, from
`adjtimex` on Linux; null on Windows, where it is not known), `anchors`, and the first frame's time:
`first_frame_clock_100ns` (on the packet clock), `first_frame_utc_100ns` and `first_frame_utc` (text to the
microsecond), and `first_frame_packets` (how many packets gave it).

- An anchor is `[clock, utc, half_gap]`: the packet clock and UTC read together, the clock's value the middle of two
  reads around the UTC read, and half the time between those two, the anchor's uncertainty; the best of five tries.
  The recorder takes one at the start, one every 60 s and one at the end, about 60 bytes of the sidecar each, 180 in
  three hours. One costs 0.3 µs on the Linux test machine and 0.4 to 1.8 µs on the Windows test computer
  (`gateway/checks/recorder_check.cpp`). On Linux the time service steers UTC and `CLOCK_MONOTONIC` alike, so their
  difference changes only when the clock is stepped, which the anchors show; on Windows the performance counter is
  never steered while UTC is, and the anchors follow the drift between them.
- The first frame's packet-clock time is the mean, over the first 100 packets that carry a time, of each packet's time
  less its frames from the first frame at the nominal rate: a hundred packets divide the packets' scatter by ten, while
  a rate 19 ppm off adds about 10 µs over that second. Its UTC is the nearest anchor's UTC plus the packet clock's
  difference from it. Any other frame's time follows from its index, with the block records near it or the rate.
- What it does not hold: the time between the sound at the converter and the packet's time, a few milliseconds and the
  device's own, which only a loopback measurement can find; and UTC itself is only as good as the time service, within
  a few milliseconds on the Linux test machine (plan Section 41.5). The integers of 100-ns UTC pass $2^{53}$, so a
  JavaScript reader takes `first_frame_utc`.

**Its status.** Once a second, `DIR/NAME.status.json`, and `PID.json` in the folder `soundcard-recorder` under
`%LOCALAPPDATA%`, hold `pid`, `name`, `dir` and, for each stream, `file`, `frames`, `next_index`, `frames_missed`,
`queue_seconds`, `ended` (null while recording, otherwise one of `complete`, `stopped`, `engine stopped`,
`stream reopened`, `write error`) and `error`. The second file is removed when the process exits, so the files in that
folder list the recorders that are running; a file whose process no longer exists is left by a recorder that was
killed.

**Stopping it.** Any of: the named event `Local\scm-rec-stop-PID` (manual reset, created by the recorder; setting it
is what `recorder.exe --stop PID` does), a file `DIR/NAME.stop`, Ctrl+C in its console, or ending the process (the files
then lack the final sidecar). The recorder ends a stream's recording by itself when the engine stops or when the
stream is reopened.

**A write that fails.** A full disk, or a file at its file system's size limit (FAT32 stops a file at $2^{32} - 1$
bytes, 3.1 h of a stereo stream at 48 kHz; exFAT, NTFS, ext4, btrfs and ZFS have no such limit for a recording), ends
that stream's recording: its writer stops, `ended` becomes `write error` and `error` the system's text (on Linux
`OSError: [Errno 27] File too large` at a size limit, `[Errno 28] No space left on device` on a full disk). The sample
file keeps the whole frames that reached it, cut back to the last whole frame, and the sidecar's `frames` and
`last_index` count exactly those, so that the file, the sidecar and an export agree; the export of such a recording
works as of any other. A stream of the same recorder that has not failed goes on, the process exits when its last
stream has ended, and the engine, the gateway and other recorders are not affected (plan Section 41.6). A WAV is not
written during a recording, only by an export afterwards, which chooses RF64 past the WAV's limit.

**The file-size limit, before a recording.** The gateway finds the folder's file-size limit from the folder or its
nearest existing parent: on Windows from the volume's file system name (FAT, FAT12, FAT16 and FAT32 hold at most
$2^{32} - 1$ bytes; Windows also reports Google Drive's virtual drive as FAT32, and it counts as FAT32), on Linux from
`pathconf(_PC_FILESIZEBITS)` (32 bits on vfat, 64 on ext4, btrfs, ZFS, exFAT and NTFS). The state gives it in the
estimate (Section 8, `record`), with each stream's time to it,

$$t_\mathrm{file} = \frac{\lfloor (2^{32} - 1) / (4\,n) \rfloor}{f_s},$$

for $n$ channels at the rate $f_s$, 11 185 s = 3.1 h for a stereo stream at 48 kHz. A recording with a length or a
size limit whose sample file would pass it, counting its start in the past, is refused at `start` before any folder is
made, with the stream, the size it would write and the limit named; one without a length starts and stops there with a
write error. The Record panel shows it on the estimate's third line, whose room is always kept: the stream whose file
reaches the limit first, in the caution colour, with the time to it, or for a recording that would be refused, "Too
long … not started". With the WAV export chosen and no such limit, the same line notes when the export becomes RF64,
past $\lfloor (2^{32} - 1 - 50)/(4\,n) \rfloor / f_s$ (the 50 bytes of the WAV's header), not in the caution colour.

**Length, buffers and space.** A recording has no length limit of its own: without `--seconds` it runs until it is
stopped, and its memory does not grow with its length, because the recorder writes what it copies. Two buffers lie in
the path, and they decide only how long a stall may last before frames are lost:

1. The engine's ring holds the newest $C$ frames of the stream, $C = \mathrm{next\_pow2}(T_\mathrm{ring} f_s)$, the
   power of two at or above the frames of $T_\mathrm{ring}$ (10 s by default, the engine's `--ring-seconds`;
   `engine/src/engine_host.cpp`): at the sample rate $f_s = 48$ kHz, $C = 524\,288$ frames, 10.92 s. The recorder copies
   the new frames every 30 ms (`--poll-ms`), so the ring has to bridge only the time between two copies. It takes
   $4\,n\,C$ bytes for $n$ channels, for a stereo stream at 48 kHz $4 \times 2 \times 524\,288 = 4.19$ MB, the same
   however long the recording.
2. The recorder's queue, between the copy and the thread that writes to disk, holds at most $T_q = 60$ s
   (`--queue-seconds`), $4 \times 2 \times 48\,000 \times 60 = 23$ MB for the same stream. It fills only while the disk
   does not keep up; the Record panel shows how much of it is in use.

A disk that stalls is bridged for

$$T_q + \frac{C - K}{f_s},$$

with $K$ the stream's largest write (its device buffer, in frames): while the queue is full the copy pauses, and then
the ring's whole slack $C - K$ applies. With the defaults and $K = 9600$ frames (a buffer of 0.2 s) at 48 kHz that is
$60 + (524\,288 - 9600)/48\,000 = 60 + 10.72 = 70.7$ s. A recorder that stalls itself, such as a frozen process, is
bridged only by the ring's slack, 10.72 s. The tenth of a second of margin that `record.py` keeps applies only to a
start in the past (`--pre`), which reaches back at most $(C - K)/f_s - 0.1$ s, 10.62 s here. Frames lost beyond that are written as zeros
and listed in the sidecar's `missed`, so the recording's time line never shifts. A recording also ends by itself when
the engine stops or the stream is reopened (`ended` in its sidecar).

What bounds a recording is the disk. The streams chosen write

$$R = \sum_s \left(4\,n_s f_s + 32 \times 100\right)\ \mathrm{B/s},$$

4-byte samples of the $n_s$ channels of stream $s$ at its rate $f_s$, and a 32-byte block record per packet, taken as
one every 10 ms. For one stereo stream at 48 kHz, $R = 4 \times 2 \times 48\,000 + 3200 = 387\,200$ B/s, 1.39 GB per
hour; the input and the output together write twice that. The WAV export holds at most $2^{32}$ bytes of samples, so
for longer recordings it writes RF64 instead, after

$$T_\mathrm{WAV} = \frac{2^{32}\ \mathrm{B}}{4\,n f_s} = \frac{4\,294\,967\,296}{4 \times 2 \times 48\,000}\ \mathrm{s} = 11\,185\ \mathrm{s}
\approx 3.1\ \mathrm{h}$$

for a stereo stream at 48 kHz (1.55 h at 96 kHz, 47 min at 192 kHz).

**Before a start.** The gateway (`frontend/scm_client/recordings.py`) estimates, for the streams chosen, $R$ from their
rates and channels in the engine's state, reads the free space $F$ of the folder's disk, and the Record panel shows
$R$, $F$ and $F/R$, how long the space lasts; with a length or a size limit, also the recording's size $R\,T$. A size
limit $S$ (in GB of $10^9$ bytes) becomes the length

$$T = \min\left(T_\mathrm{set},\ \frac{S}{R}\right),$$

passed to the recorder as `--seconds`, so that it stops by itself and ends `complete`; for example $S = 1$ GB at
$R = 387\,200$ B/s gives $T = 10^9 / 387\,200 = 2583$ s, 43 min. The limit counts the samples and the block records;
the sidecar, the log and the status file add a few kilobytes. A recording with a length or a limit whose size, twice
that when an export is chosen, exceeds $F$ is not started, and the panel says how much it would need. A recording
without either starts, and the estimate says how long the space lasts.

**Formats.** The recorder always writes the raw files: the 32-bit float samples as they came (`.f32`), the block
records and the sidecar. Nothing is converted while recording, so a recording that is cut off is still readable with
its exact indices. When a recording started from the page ends, the gateway exports it if that was chosen at its
start, while the gateway runs: as WAV, 32-bit float (`WAVE_FORMAT_IEEE_FLOAT`, RF64 past $2^{32}$ bytes;
`recorder/export.py`), or as HDF5 (`scm_client.datafiles.export_hdf5`): the dataset `samples` (frames × channels,
float32, full scale = 1, with the attributes `sample_rate`, `first_index` and `unit`), `blocks` (the block records,
with the fields `first_index`, `device_position`, `qpc_100ns`, `frames`, `flags`), `missed` (first index and frames of
each span filled with zeros), and the sidecar as the root's attribute `sidecar_json`. The HDF5 file is written under
`.h5.tmp` and renamed when complete. Without a running gateway, or for a recording started elsewhere, the Files page's
WAV and HDF5 links export when they are used. Either export needs as much space again as the samples.

**The gateway and the page** (their owner, Section 1). The Record panel on the Files page (`frontend/web/record.js`,
Section 8.2)
and the gateway's `frontend/scm_client/recordings.py` offer what this section asked for, with the `record` message of
Section 8:

- **Start.** Record starts `record.py` with the streams, the length (or until stopped), the time before the start, the
  folder and a name. The gateway starts it detached, in a process group of its own and without a console window, with
  the recorder's printed lines in `DIR/NAME.log`, so the recording outlives the gateway. Within 4 s it reports whether
  the recorder registered in the status folder or why it ended (the log's last line).
- **Running.** The list is read from the status folder, at most twice a second: each recording's length so far,
  missed frames and queue per stream, and a Stop button that sets its named event. A status file whose process no
  longer runs is shown with a Forget button, which removes that file.
- **Finished.** The newest 12 sidecars with phase `ended` in the folder, each with an Export button that runs the
  export of `export.py` in the gateway (format `auto`). The page names a sidecar by its file name only, which must
  lie in the folder listed and be finished. Its replies, and those of the automatic exports, go to the state's
  `record.export_message`, which the panel shows on its own line under the start and stop replies.

Record checks the number fields shown before it sends anything: an empty or out-of-range field is named on the reply
line ("Length (s): a number of at least 0.1", "Stop at (GB): a number of at least 0.001", "Start in the past (s): a
number from 0 to 10.6"), and neither a start nor a setting is sent. The folder field shows the default folder as its
placeholder and is empty while that folder is in force; an empty field is the default folder, "~" and "~/…" the home
folder, and a folder still not absolute is refused ("The folder must be a full path, such as …, or begin with ~/.") with
the folder kept, a Record with it starting nothing. The state's `record.pre_max_s` is how far back a start reaches, (C −
K − f_s/10)/f_s of the stream the gateway has open, null without one; the field takes 0 to that, rounded down to a tenth
(3600 s while not known), and the summary reads ", from R s before the start, as far as the ring reaches" for a setting
beyond it. The summary names the folder only when it is not the default. The estimate is two one-line rows, "Size: 1.00
GB, 43 min 3 s (387 kB/s)" (or "… per hour") and "Free: 120.00 GB, about 86.1 h" (numbers in boxes) or, in the caution
colour, "Does not fit: needs 2.00 GB with the HDF5 file, 1.50 GB free"; the rules are in the panel's information bubble,
and the export options read "Nothing more", "WAV", "HDF5". A running stream's line is "input: 2.0 s, 3 missed frames,
queue 0.25 s" in groups that never break inside, the length in h, min and s in a box twelve characters wide, the
recorder's error on a line of its own in the error colour. The form follows the gateway's settings for a field not
focused and not changed, a sent value waiting up to three states.

The panel keeps its own WebSocket and reads only `state`, so any page can hold it. Any device that opens the page can
use it, since the gateway listens on the network unless started with `--local-only` (Section 8.9); the page's settings reach `record.py` as separate arguments, never through a shell. A start on a
trigger is Section 15.6's armed recorder; a start at a set time, and a stop at an index, need an option for a first
index or a stop index per stream, which the recorder will gain when the gateway asks for it here. Checks: `frontend/checks/recordings_check.py` (the
gateway's side with stand-in recorder scripts and stand-in status files, no engine) and `record_page_check.js` (the
panel in Node). Still to run against an engine of layout version 5: a recording started and stopped from the page
compared with one started from a terminal (the same files and sidecar), and
`frontend/recorder/recorder_live_check.py`.

### 15.6 Recording on a trigger

The recorder can be armed: it waits for the engine's recording trigger and records each event into files of its own,
from a set time before the event's first trigger to a set time after its last (`recording.md`, Section 7; the user's
choices in Section 7.9, the build in Section 7.10). Four parts work together: a trigger detector of the engine's own
with its results slot, the recorder's armed mode, the gateway's `record` message, and the Record panel.

**The engine's recording trigger.** A detector of its own (`engine/src/rec_trigger.h`) runs on the input the scope
reads, the filtered input where an input filter is set, whose frame indices are the raw input's. It takes the scope's
trigger kinds (Section 11.3) and none of the scope's mode, holdoff or trace length. These codes extend the table of
Section 5.

| Code | Name | Target | Arguments | Results | Effect |
|---|---|---|---|---|---|
| 83 | `REC_TRIGGER_SET` | none | `iargs[0]` the trigger's kind as code 30 packs it, without a mode: type + 256 slope + $2^{24}$ condition + $2^{32}$ negative; `iargs[1]` the channel; `iargs[3]` the generator's tone + 256 × its phase in 1/65536 of a turn; `args[2]` the level and `args[3]` the hysteresis (FS); `args[6]` and `args[7]` the window's low and high (FS) or the pulse's shortest and longest width (s); `args[0]` the least time between records (s; 0 or less: 10 ms; at most 1 s) | `results[0]` the setting's generation, `results[1]` the least time between records in frames | Sets the trigger and starts its records from none. The generator trigger follows its tone and the offset $\Delta$ as the scope's does; an input opened again gets the trigger again with a new generation |
| 84 | `REC_TRIGGER_OFF` | none | `iargs[0]` the generation of the setting to switch off, 0 for whichever is set | `results[0]` the generation in force | Switches the trigger off, unless a newer setting has come, which stays ("a newer trigger kept"). The records stay readable until the next setting |

Code 83 fails with "no input stream" (1) without live processing, and with "trigger kind out of range", "trigger channel
not in input" or "minimum gap out of range" (3).

**The slot.** Slot 11, `rec_trigger`, of kind 12 (`RES_REC_TRIGGER`), layout version 11, holds 64-bit values: one row of
$2n$ values, the newest $n \le 64$ records oldest first, each its first and its last trigger time as fractional input
indices; its `max_points` of 256 counts 32-bit units. A trigger that comes less than `min_gap` frames after the first
trigger of the newest record is joined to that record, whose last time it moves; any other starts a record. A record is
thus a burst shorter than `min_gap`, and only the newest record changes. With `min_gap` 10 ms, at most ten records come
in 100 ms, so a reader that looks every 100 ms, or half a second late, misses none of the 64. The header's
`first_index` is the first frame scanned since the setting and `end_index` the frame after the last one scanned, so
every trigger before `end_index` − 1 is in the records; `trigger_time` is the newest record's last time (−1 without
records), and `flags` carries `RESF_FILTERED` for the filtered input. The engine publishes the slot at a setting, at
each new trigger and at least every 50 ms of capture. `RecTriggerResultInfo` sits at byte 152:

| Byte | Field | Type | Meaning |
|---|---|---|---|
| 152 | `count` | 64-bit unsigned | Records written since the setting; the values hold the newest min(count, 64) |
| 160 | `triggers` | 64-bit unsigned | Triggers found since the setting, those joined to a record included |
| 168 | `generation` | 64-bit unsigned | The setting's number, counted from 1 since the engine started; 0 when never set |
| 176 | `min_gap` | 64-bit unsigned | The least time between records (frames) |
| 184 | `on` | 32-bit unsigned | 1 while the trigger is set, 0 after code 84 |
| 188 | `type` | 32-bit unsigned | 0 edge, 1 window, 2 pulse width, 3 the generator's phase |
| 192 | `channel` | 32-bit unsigned | The trigger channel (from 0) |
| 196 | `slope` | 32-bit unsigned | Edge: 0 rising, 1 falling, 2 either |
| 200 | `level` | 64-bit float | FS (edge, pulse width) |
| 208 | `hysteresis` | 64-bit float | FS |
| 216 | `low` | 64-bit float | FS (window) |
| 224 | `high` | 64-bit float | FS (window) |
| 232 | `width_min_s` | 64-bit float | s (pulse width) |
| 240 | `width_max_s` | 64-bit float | s (pulse width) |
| 248 | `sub` | 32-bit unsigned | Window: 0 when the signal leaves it, 1 when it enters; pulse width: 0 shorter, 1 longer, 2 inside, 3 outside |
| 252 | `negative` | 32-bit unsigned | Pulse width: 1 for a pulse below the level |

**Events from the records.** The armed recorder joins the records into events (`gateway/recorder/trigger_events.h`). An
event starts at a record that comes while the recorder is armed and no event is open, if its first trigger comes at or
after the input's write count when the recorder started. Its files start at $i_0 = \lfloor t_1 \rfloor - n_\mathrm{pre}$
(`recording.md`, Eq. (7)), or at the oldest frame the ring still holds less a tenth of a second (Eq. (6)), whichever is
later; the sidecar records the time before the trigger it got. A later record joins the event while its first trigger's
frame lies before the event's end, $\lfloor t_\mathrm{first} \rfloor < i_\mathrm{end}$, and moves the end to
$i_\mathrm{end} = \lfloor t_\mathrm{last} \rfloor + n_\mathrm{post}$ (Eq. (8)). The end is final when a record comes at or
after it, or when the slot's `end_index` reaches $i_\mathrm{end} + 1$, since a crossing between frames
$i_\mathrm{end} - 1$ and $i_\mathrm{end}$ is found only once frame $i_\mathrm{end}$ is scanned. The joining is exact for every trigger as
long as $n_\mathrm{post}$ is at least `min_gap`; with a time after the trigger shorter than 10 ms, triggers within 10 ms
of each other count as one burst. Records that left the slot's ring before they were read are counted (`records_lost`).

**The recorder's armed mode.** The command lines are

```
recorder.exe --trigger once|repeat --post A [--pre S] [--streams ...] [--dir DIR] [--name PREFIX]
             [--queue-seconds Q] [--poll-ms P]
recorder.exe --disarm PID
```

`--trigger` arms the recorder for one event or for every event until disarmed; `--post` is the time after the last
trigger (s, above 0) and `--pre` the time before the first; `--seconds` is refused with `--trigger`; the name, `rec` when
none is given, is the events' prefix. The recorder needs the trigger set in the engine: it waits up to 2 s for the slot
to show it set, since the engine answers code 83 at once and publishes the slot at its next poll, and ends otherwise
with "no recording trigger is set in the engine (the gateway sets it when it arms): …". It reads the slot at every poll
(30 ms by default). Each event's files are `PREFIX-YYYYMMDD-HHMMSS-N_<stream>.f32`, `.blocks` and `.json`, the date and
time being the local time of the event's first trigger and N its number from 1, a 32-bit unsigned integer (with `-2`,
`-3` … added when the name is taken). The input and the filtered input start at $i_0$; the output starts at the frame
the output's block records place at the time of input frame $i_0$, and its length is the input's scaled by the two
rates; without block records with times it starts as far behind its write count as the input's frame lies behind the
input's (the sidecar says which, `output_aligned_by`). NAME.disarm in DIR, which `recorder --disarm PID` writes from the
recorder's status file, disarms it: no new event starts, an event that runs goes on and its triggers still move its end,
and the recorder ends "disarmed" once no event runs. A stop (Section 15.5's three ways) ends the event that runs with
`stopped` and ends the recorder. Armed once, the recorder ends `complete` after its event. The engine stopping and a
stream opened again end it as they end a recording.

Each event's sidecar is Section 15.5's with a `trigger` object: `event` (its number), `mode`, `state` (`recording`, then
how it ended: `complete`, `stopped`, …), `pre_seconds` and `pre_seconds_got`, `post_seconds`, `input_first_index`
($i_0$), `first_trigger` and `last_trigger` (fractional input indices), `input_end_index` ($i_\mathrm{end}$, null while
it records), `bursts_total`, `bursts` (the first 10 000 records as pairs of first and last trigger time),
`output_aligned_by` (`time stamps` or `write counts`) and `setting` (the trigger as the slot gives it: `type`,
`channel`, `input` (`input` or `filtered`), the fields of its type, `hysteresis`, `min_gap_frames` and `generation`).

The status, NAME.status.json in DIR and PID.json in the status folder, is written four times a second while armed, so
that the panel's bar moves. Its `streams` are the rows of Section 15.5 for the newest event in flight (none while
waiting), and its `trigger` object holds `mode`, `state` (`armed`, `armed, no trigger set`, `recording`, `recording,
disarmed`, `ended`), `armed`, `trigger_on`, `pre_seconds`, `post_seconds`, `events` (events finished), `records_lost`,
`event`, `file`, `bursts` and `event_seconds` (null while waiting), `progress` ($p$ of `recording.md`, Eq. (10): the time
since the event's newest trigger against the time after it; 1 while a closed event finishes; null while waiting),
`finished` (the newest 32 events' names, every one in the last status) and `ended` (null until it ends).

**The gateway.** The `record` message (Section 15.5) takes three more fields and two actions:

| Field or action | Meaning |
|---|---|
| `post` | The time after the last trigger (s, above 0, at most 86 400; default 10) |
| `trigger` | The panel's trigger, an object of the scope's fields (`type`, `channel`, `slope`, `level`, `hysteresis`, `low`, `high`, `window_when`, `pulse_condition`, `pulse_negative`, `width_min`, `width_max` in s, `gen_tone`, `gen_phase_deg`); the first one sent makes the trigger the panel's own, which until then follows the scope's |
| `action` `arm` with `mode` `once` or `repeat` | Arms a recorder with the settings, the name as the events' prefix |
| `action` `disarm` with `pid` | Disarms that recorder ("Asked recorder N to disarm.") |

Arming refuses a second armed recorder ("Recorder N is armed already; disarm or stop it first."), since the engine has
one recording trigger, and a folder whose disk would not hold one event of the two times, $R\,(T_\mathrm{pre} +
T_\mathrm{post})$, twice that with an export; a length and a size limit apply to Record only. It sends code 83 with the
panel's trigger, starts the recorder with `--trigger`, `--post` and `--pre` and its log in
PREFIX-armed-YYYYMMDD-HHMMSS.log, and says "Armed NAME (process N) once in DIR." or "… repeatedly …". A recorder that
ends without output is reported with its exit code ("no output (exit code 0xC0000005)"). Once no armed recorder is left,
the gateway sends code 84 with the generation code 83 gave it, so that an arming that overtakes the off keeps its
setting. When an armed recorder has ended, the gateway exports its events as the settings ask, every event its final
status lists. The state's `record` gains `settings.post`, `settings.trigger` (the panel's own, or the scope's until
set), `settings.trigger_own`, `estimate.event_bytes` (one event's least size) and, in each running row of an armed
recorder, `trigger` (its status's object).

**The Record panel.** Arm once and Arm repeatedly sit beside Record. A folded Trigger box holds Time after the last
trigger (s), from 0.001 to 86 400, and the trigger's fields with the main page's words, the widths in ms, each shown for
its type; its summary reads, for example, "Trigger: falling edge on Ch2 at 0.25 FS (the scope's); 2 s before, 10 s after
the last", and its last line "Each event: at least 4.6 MB". A change of a trigger field sends the whole trigger. An
armed recorder's row is its name with Disarm (while armed) and Stop, then two lines that are always there: its state
("Armed repeatedly, waiting for a trigger; 0 events so far", "Event 3: 4.2 s, 2 bursts", with missed frames in the
caution colour and ", disarmed" when disarmed, or in the caution colour "Armed …, but no trigger is set in the engine"),
and the bar, the page's `<progress>` element with the status's `progress`, beside "3.0 of 10.0 s". The panel's
information bubble explains arming, the names and the bar.

**Checks.** `gateway/checks/rec_trigger_check.cpp` (the joining on its own; then the gateway, the recorder program and a
stand-in engine whose input carries its own frame index and whose output plays 37 frames behind it: two events armed
repeatedly and checked to the frame on both streams, Disarm during the second, a third trigger not recorded, Arm once,
Stop during an event, a second arming refused, the trigger following the scope's until set, code 84 naming its
setting; it needs the engine's directory free), `engine/diagnostics/dsp_checks.cpp` `check_rec_trigger` (bursts, the
ring of 64, a break, the generator's phase, the slot through the live processing), `command_checks` (slot 11's place)
and `frontend/checks/record_page_check.js` (the panel).

## 16. The lock-in

This section gives the interfaces of the lock-in; the design and its numbers are in the framework plan's lock-in
section. The engine core's part is built (`engine/src/lockin.h`, `pll.h`, `live.h`; commits 4579064 and 84460f6) and
checked (`dsp_checks`, `core_checks`); the commands of Section 16.4 and the front end's part are not built yet.

One demodulator at a time can be tapped by the zoom spectrum (Section 40.1): its IQ product goes to the zoom before its
sections, and its own output, history and log are unchanged; the zoom window sets its reference with this section's own
messages, so that the Lock-in page follows (Section 40.5).

### 16.1 What a demodulator is set to

The engine runs a bank of up to 8 demodulators on one capture stream. Each takes:

| Setting | Cases |
|---|---|
| Input | One channel $a$, or the difference of two channels $a - b$ |
| Reference | The phase of generator tone $k$ at the input index minus the offset $\Delta$ (command 35); a fixed oscillator at a frequency, with a 64-bit phase on the input index; or PLL $p$, locked to a reference on an input channel |
| Harmonic | $h = 1, 2, 3, \ldots$: the demodulator uses $h$ times the reference phase |
| Phase offset | $\varphi_0$, subtracted from the result's phase; auto-phase sets it so that $Y = 0$ |
| Low-pass filter | 1 to 4 cascaded first-order sections of time constant $\tau$, or a mean over whole periods of the reference (the synchronous filter) |
| Means before each output | $K = 1$ or 2 means over the $D$ frames before each output, one setting for the bank, 2 by default (Section 16.7) |
| Output rate | One rate for the whole bank: $f_s/D$ with $D$ a divisor of $f_s$, so that the rate is a whole number, chosen as the lowest such rate at or above the rate asked for and, for every demodulator, at or above the rate at which its filter is 40 dB down at half the rate |
| Ratio | None, or another demodulator whose result divides this one's (amplitude ratio and phase difference) |

The outputs are $X$ and $Y$, the in-phase and quadrature parts of the component at $h$ times the reference frequency,
as root-mean-square values in full-scale units: $X + iY = \sqrt{2}\,\mathrm{LP}\{x\,e^{-i(h\varphi + \varphi_0)}\}$, so
that a sine of peak amplitude $A$ in phase with the reference reads $X = A/\sqrt{2}$, $Y = 0$. $R$ and $\theta$ follow
as $\sqrt{X^2 + Y^2}$ and $\mathrm{atan2}(Y, X)$.

### 16.2 The lock-in stream

The engine publishes the demodulators' outputs as a stream mapping with the layout of Section 2 (stream header, block
records, ring of interleaved 32-bit floats), created by `host_create_lockin_stream` under a fresh name whenever the
bank's output rate changes, with its name and generation in the snapshot below. A frame holds $X$ and $Y$ of all 8
demodulators in the order of their numbers, NaN for a demodulator that is off and for an output whose means are not
whole (below), then four values of each of the two PLLs (below), so `channels` is 24 and a change of the
demodulators' or the PLLs' settings needs no new mapping. The stream header's `sample_rate` is the output rate. The writer
splits a batch larger than the stream's maximum write $K$ into chunks of at most $K$ frames. Each chunk has a block
record whose `first_index` counts lock-in frames and whose `device_position` is the capture index of the chunk's
first output. Lock-in frame $k$ within a chunk corresponds to capture index $\mathrm{device\_position} + kD$.
The first record after a capture break carries `SESSION_START`. If a lossless hold leaves too little room for the
batch, the writer drops it and the next record starts a session. Readers and the recorder treat this like a capture stream.

**The PLLs in each frame.** After the demodulators come four values for each of the two PLLs (framework_plan.md,
Section 92; `engine/src/lockin.h`, `kLockinPllColumns`), as the PLL stands after the frame of the output:

| Channel | PLL 1 | PLL 2 | Value |
|---|---|---|---|
| $f_\mathrm{hi}$ | 16 | 20 | The frequency rounded to a 32-bit float (Hz, on the capture stream's clock) |
| $f_\mathrm{lo}$ | 17 | 21 | The rest, $f - f_\mathrm{hi}$, so that $f_\mathrm{hi} + f_\mathrm{lo}$ gives the frequency to about $6 \times 10^{-11}$ Hz at 12 kHz, where one float keeps $10^{-3}$ Hz (plan Eq. 343) |
| Lock | 18 | 22 | 1 locked, 0 not |
| Phase error | 19 | 23 | The phase error rms (rad) |

A PLL that is off has NaN in all four; one that is on but not yet tracking has NaN as its frequency and phase error and
0 as its lock. The frequency is the integrator's part of the loop (`pll_frequency`), the snapshot's column 1.

**Outputs after a change of the output rate.** The means before each output (Section 16.7) average $K$ blocks of
$D$ capture frames, and a new $D$ starts their sums again while the filters go on. An output whose $K$ blocks do not
all lie after the change would read too low: in `dsp_checks`, a demodulator settled on a steady sine read
$R/R_0 = 0.0004$ and then $0.53$ at the first two outputs after the rate went from 100 to 960 Sa/s ($K = 2$), and
$4\times10^{-6}$ and $0.50$ after it went back. The engine therefore gives such an output no value: after a change of
$D$ at capture index $c$, an output at capture index $n$ has a value only if $n \ge c + KD - 1$ (`means_whole`,
`means_whole_at`); before that its frame holds NaN for the demodulator, the output stays out of its statistics, and
the snapshot's latest $X$ and $Y$ stay at the last output with a value. With $K = 2$ these are the first two outputs
after each change; the outputs after them depart from the steady $R_0$ by $4.6\times10^{-8}$ relative, the rounding of
the 32-bit frame. A reset of a demodulator (its Set, a change of $K$, a break in the capture) starts its means from
rest together with its filter, and its first outputs are the chain's settling, with values.

**The time of a frame.** The gateway gives each lock-in frame the time $t = c/f_s$, its capture index $c$ (the block
record's `device_position` plus $kD$ for the record's frame $k$) over the capture rate $f_s$ of the input stream it has
open, with $D = f_s/r$ for the output rate $r$ (`capture_pieces` in `gateway/src/lockin.cpp`). This time base is the
same whatever the output rate, so a new lock-in stream goes on from it. Frames whose capture indices do not go on $D$
apart (a gap in the capture, a batch the writer dropped) go out as separate kind-4 messages (Section 8). Without the
capture rate (no input stream open) or when the block records no longer reach back to the frames, the time is the
lock-in frame's index over the output rate, which starts again with each stream.

**A demodulator switched on or off within a history.** The bank writes a frame at every output whether or not a
demodulator is on, and a demodulator that is off has NaN in it (`lockin_feed`). The output rate is the larger of the
rate asked for and each demodulator's least rate (`min_rate`), so switching one on can raise it and switching it off
lower it; the engine then creates a new stream. The Lock-in page's plot history and the gateway's history for Save CSV
go on across the new stream on capture time. The strip chart draws the demodulators that are on now over the whole
span: a demodulator switched on has no line before the switch, then its filter's settling from zero over its settling
time (`settle_s`, the readout's "settling"); a demodulator switched off disappears from the plots while its frames stay
held, and they show again when it is on again. The automatic ranges take only frames with values. A line breaks where
two frames lie further apart than 1.5 times the later frame's own spacing: at a gap, and at a change of the output
rate, where the switch cost 67.5 ms of outputs in `lockin_end_to_end_check.py` (100 to 960 Sa/s and back) besides the
$K$ outputs without a value. With no demodulator on the plots show their empty-plot text. Save CSV gives a column pair
for every demodulator with a value in the frames it gives, on or off at the download, an empty cell where it had none,
and its time, first and last value and settings as Section 8.2 says; with no demodulator having a value it gives the
times alone. Hold plots and Clear act on the page's history only.

**What starts the plots' history again without Clear.** The page keeps one history for both plots: a ring of the
newest `LI_MAX_FRAMES` (100 000) frames, each with its time (8 bytes), its own spacing (4 bytes) and its 24 values (96
bytes), 10.8 MB when full. It keeps them whatever the strip chart's span and the X-Y persistence, so narrowing either
and widening it again loses nothing, and whatever the output rate. While the plots are held the frames go on into the
ring as long as they push out none that the held plots show (the span or the persistence back from the moment of
Hold, everything with persistence 0); the plots show the frames up to the moment of Hold until Resume, and frames
beyond that room are dropped, a gap after Resume. What still empties the chart or part of it:

| Cause | What the chart does |
|---|---|
| The capture started again: the engine restarted, or the input was opened again, so that the time goes back | Starts again; "started again" in the strip chart's heading for one span, its time and cause in the text's title; while held it waits for Resume. The gateway's history for Save CSV starts again too |
| Another frame layout (channels other than 24, as from an engine from before the PLLs' columns, which sends 16; the engine never changes it) | Starts again, noted the same way |
| More than `LI_MAX_FRAMES` frames | The oldest go: after 1000 s at 100 Sa/s, 104 s at 960 Sa/s |
| The page reloaded, or opened on another computer | Starts empty: the gateway does not send its history to a page that connects |
| Frames dropped by the gateway's queue for a slow page (Section 8.11), or sent while the page's connection was down | A gap in the lines |
| A restart of the gateway | The chart goes on if the engine kept running; the gateway's history for Save CSV starts again |

Checks: `lockin_history_check.js` (the page's ring in Node: frames kept whatever the span, another rate kept with its
spacing, the time going back and another layout noted, Hold), `lockin_check.cpp` (capture time from block records,
split at a capture gap), `files_check.cpp` (the history by capture index and Save CSV after the rate fell),
`dsp_checks.cpp` (NaN for a demodulator that is off; a running demodulator across both rate changes),
`lockin_end_to_end_check.py` and `lockin_page_render_check.py` (live: a demodulator raising the rate to 960 Sa/s and
back, the time never going back, Save CSV keeping the frames from before; the page's history and Hold).

### 16.3 The lock-in snapshot

The results mapping (Section 10) has a third slot, `lockin`, of kind 4, with `max_channels` 10 (13 with the feedback
path of Section 16.6) and `max_points` 32 (counted in 32-bit units). Its values are **64-bit floats**, `points` (16) counting them per row; row $j < 8$
belongs to demodulator $j$ and rows 8 and 9 to PLLs 0 and 1, rows of what is off being zero. The engine publishes it
at most ten times per second of capture and once after a settings change:

| Column | Demodulator row | PLL row |
|---|---|---|
| 0 | Flags: bit 0 enabled, bit 1 settled (the time since the last change exceeds the filter's settling to 99 %), bit 2 input overload (a sample at $\lvert x \rvert \ge 0.999$ within the hold before the latest output: $7\tau$ for the first-order sections, the user's choice, when 0.09 % to 8.2 % of that sample's effect is still to come for one to four sections; the length of the synchronous mean plus the means' $K(D-1)/f_s$), bit 3 reference missing | Flags: bit 0 enabled, bit 1 locked |
| 1, 2 | Latest $X$, $Y$ (FS rms) | Frequency (Hz, on the capture stream's clock), phase error rms (rad) |
| 3, 4 | Latest $R$ (FS rms), $\theta$ (rad) | Reference amplitude (FS rms, averaged over $1/B_L$), loop noise bandwidth (Hz) |
| 5, 6 | Mean of $X$, $Y$ over the statistics window, of settled outputs only (for a ratio, its divisor settled too; impedance_plan.md, Section 9.4); 0 before the first | Input channel, harmonic used for lock detection (1) |
| 7, 8 | Standard deviation of $X$, $Y$ over the window, of the same outputs | Time locked (s), — |
| 9 | Reference frequency $h f_r$ (Hz) | — |
| 10, 11 | $\tau$ (s), or the length of the synchronous mean (s); poles (0 for the synchronous mean) | — |
| 12 | Equivalent noise bandwidth (Hz) | — |
| 13 | Output rate (Hz) | — |
| 14 | Capture index of the latest output | Capture index of the latest update |
| 15 | Generation of the lock-in stream | — |

For kind 4, bytes 160 to 223 of the buffer header hold the name of the lock-in stream's mapping, zero-terminated;
the header fields that only scopes and spectra use stay zero.

### 16.4 Commands

| Code | Name | Target | Arguments | Results | Effect |
|---|---|---|---|---|---|
| 50 | `LOCKIN_SET` | demodulator 0 to 7 | `iargs[0]` = input mode (0 one channel, 1 difference) + 256 × channel $a$ + 65536 × channel $b$; `iargs[1]` = reference (0 generator tone, 1 fixed oscillator, 2 PLL) + 256 × tone or PLL number; `iargs[2]` = harmonic + 256 × poles (0 synchronous mean) + 65536 × periods of the synchronous mean; `iargs[3]` ratio demodulator (−1 none); `args[0]` oscillator frequency (Hz), `args[1]` phase offset (rad), `args[2]` $\tau$ (s), `args[3]` the bank's output rate asked for (Hz), `args[4]` statistics window (s), `args[5]` the bank's number of means $K$ before each output (1 or 2; 0 keeps it; any other value is refused, "means must be 1 or 2"; Section 16.7) | `results[0]` equivalent noise bandwidth (Hz), `results[1]` settling to 99 % (s), `results[2]` the bank's output rate (Hz), `results[3]` decimation factor $D$ | Sets the demodulator (`lockin_set_demod`, with the tone's `ToneState` for a generator reference) and starts its filter again; a change of $K$ (`lockin_set_means`) starts every demodulator's filter again first; if the bank's rate changed, the engine creates a new lock-in stream (`host_create_lockin_stream`, `live_lockin_stream`) |
| 51 | `LOCKIN_OFF` | demodulator | none | none | Removes it from the bank |
| 52 | `LOCKIN_AUTOPHASE` | demodulator | `iargs[0]` 0 to ask for Auto phase, 1 to read how it stands | `results[0]` the phase offset in force (rad, $-\pi$ to $\pi$ after an Auto phase), `results[1]` the time a wait still needs (s), `results[2]` the state: 0 none, 1 applied, 2 waiting | Sets the phase offset so that the mean phase of the newest 10 time constants of settled outputs (10 lengths of a synchronous mean; a ratio waits for its divisor to settle too) becomes 0 (the user's choice; framework_plan.md, Section 58): at once when they are in hand ("phase offset set"), otherwise the engine waits for them ("averaging 10 tau") and applies it at the end of the packet that completes them. A Set, Off or Restart of the demodulator, a restart of every filter and a change of the means cancel a wait; a retune starts its sums again and the wait goes on. A read changes nothing and says "phase offset set", "averaging 10 tau" or "no auto phase"; "applied" holds from the request until the next Set, Off or Restart |
| 53 | `LOCKIN_RESET` | demodulator 0 to 7, or −1 for all | none | none | For 0 to 7, starts that demodulator's filter and statistics again without disturbing the other demodulators or any PLL's lock ("filters started again"); for −1, starts every enabled demodulator's filter again and breaks every PLL's lock ("all filters and PLLs restarted"); an off or out-of-range target is refused ("no such demodulator") |
| 65 | `LOCKIN_STATS` | 0 (all demodulators) | `args[0]` statistics window (s; 0 keeps it); `iargs[0]` bit 0: start the statistics again; `iargs[1]`: the demodulators whose statistics start again, bit $j$ demodulator $j$, 0 every one (impedance_plan.md, Section 9.5) | none | Sets every demodulator's statistics window (`lockin_set_stats`), keeping the newest outputs that fit the new window, and empties the statistics on request; the filters keep running. A demodulator set again after a stream reopens keeps the window |
| 54 | `PLL_SET` | PLL 0 or 1 | `iargs[0]` input channel; `args[0]` starting frequency (Hz; 0: from the zero crossings), `args[1]` loop noise bandwidth (Hz), `args[2]` lock limit of the phase error rms (rad), `args[3]` smallest reference amplitude (FS rms) | `results[0]` starting frequency used (Hz) | Starts the loop |
| 55 | `PLL_OFF` | PLL | none | none | Stops the loop; demodulators that use it report the reference missing |
| 76 | `LOCKIN_RETUNE` | demodulator 0 to 7, or fast demodulator 0 or 1 | `iargs[0]` 0 the bank, 1 a fast demodulator; `args[0]` the frequency (Hz) | `results[0]` the frequency played; `results[1]` 1 when a synchronous mean started again | Retunes a fixed oscillator live, the phase going on and the filter keeping its state (Section 16.8) |

### 16.5 What the front end needs

The page needs, per demodulator, controls for the settings of Section 16.1, with the equivalent noise bandwidth and
the settling time shown next to the time constant (both returned by command 50); readouts of $X$, $Y$, $R$ and
$\theta$ in FS rms, dBFS or, once the interface is calibrated, volts, with the mean and standard deviation of the
statistics window; an auto-phase button; and, per PLL, its state (locked or not, in the status colours of Section 9),
frequency and phase error. Its plots are a strip chart of the lock-in stream ($X$ and $Y$, or $R$ and $\theta$, against
time) and optionally a polar plot of $X$ against $Y$. The gateway reads the snapshot at the readout rate and sends the
lock-in stream to the page in binary chunks; the message kinds and fields are the front end's to define in Section 8.

As built, the lock-in has its own page, `frontend/web/lockin.html` with `lockin.js`, served at `/lockin` and linked from
the header of the scope and spectrum page. Both pages connect to the same gateway, so the settings are the same in both
and the two can be open side by side; the lock-in page asks for the `lockin` view only and receives no scope, spectrum
or spectrogram traces. Its messages are the `lockin` rows of Section 8. The page holds a readout table (one row per
demodulator that is on: $R$ in FS rms and dBFS, $\theta$, $X$, $Y$, reference frequency, ENBW, input and reference, and
the state in the status colours: settled, settling, overload or no reference), a line per PLL that is on (frequency,
phase error and amplitude, then its state at the end: locked with the time locked, or not locked), a strip chart of the
time span set (30 s at first; the newest 100 000 frames are kept whatever the span, in a ring buffer of typed arrays,
Section 16.2) ($R$, $X$
and $Y$, or $\theta$ of the demodulators; or, for the PLLs, PLL frequency in Hz, the sum of the frame's two parts, or
PLL phase error in rad, with an automatic range; a PLL's line breaks where it was not tracking), with the time span and a Clear button in its header (the count of points it holds in the title of
its Save CSV link) and, under it, the engine's statistics of each demodulator that is on, whose unit column is headed
"Unit (30 s)" with the window and its meaning in the bubble beside it (the mean and standard deviation of $X$ and $Y$,
snapshot columns 5 to 8). The user set this layout: the statistics belong to the chart and follow it. The time span is
also the engine's statistics window: a change sends `stats` with the new window (command 65), and the page shows the
gateway's `stats_window`, so every open page and the engine agree. Clear empties the history of both plots and starts
the engine's statistics again (`stats` with `reset`), without starting the filters again; a `set` also starts them again
(the bank chooses its rate anew). Auto phase does not use this window: it takes the mean phase of the newest 10 time constants of settled outputs (command 52) from sums the engine keeps for it, whatever the window and its Clear. While the engine waits for them, the gateway asks for Auto phase's state every half second and the demodulator's reply line says the time left ("demodulator 1: Auto phase averaging the newest 10 time constants, 13 s left"), to the page that asked; when it applies, the gateway stores the new offset and the reply line says "phase offset set". Beside the strip chart is a
square $X$-$Y$ plot with equal scales, whose trail has a persistence of its own (seconds, or 0 to keep everything until
Clear) and fades with age linearly, exponentially or not at all, and below it a phasor diagram of each demodulator's
present $R\angle\theta$ (circles of constant $R$, spokes every 30°, 0° along $+X$, angles anticlockwise), and a side
column with one demodulator's settings (chosen by number; the controls that do not apply are disabled), the output rate,
the PLL settings and the plot choices. Among the plot choices, Demodulators shown (tickboxes 1 to 8) picks the
demodulators the strip chart and the X-Y plot draw and PLLs shown (1 and 2) the PLLs the strip chart draws for the PLL
quantities; the ticks are kept in the browser, and a plot with nothing ticked says so ("no demodulator ticked in
Demodulators shown", "no PLL ticked in PLLs shown", "no PLL on"). The phasor diagram shows every demodulator that
is on. Auto-phase writes the new offset into the phase field. The page's plot helpers
are its own copy of those of `app.js`, so that the two pages change independently.

### 16.6 Feedback: fast demodulators and the controller

The feedback path of framework_plan.md, Section 24.2, as built (`engine/src/feedback.h`, `.cpp`). Up to two fast
demodulators run in the capture thread: the ingest calls `fast_feed` after every packet it has written, and the fast
demodulators read the new float frames from the input ring. Each has one first-order section, or a mean over one period of its demodulation frequency followed by one section (Section 16.7), no statistics and no ratio, and
publishes its newest $X$ and $Y$ with the input index of the newest frame through a sequence lock. Its reference is a
fixed oscillator or a generator tone; for a tone it uses the tone's phase at the output index $n_\mathrm{in} - \Delta$,
between the two frames around it, from a history of the tone's reference points (`RefHistory`) that the render thread
keeps, so that the reference stays right when the tone is retuned (by the controller or by a command) after the frames
that arrive now were played. The mixing follows the bank's convention (Section 16.1), so their $X$, $Y$ and $\theta$
mean the same.

The controller runs in the render thread: `output_render` calls `ctl_render` after the command queue and before
rendering each block. It records the tones' reference points, and when on, reads the newest fast output and sets the
actuator from the first frame of the block: a tone's amplitude (peak, FS), phase (a phase jump through `gen_retune`) or
frequency (a phase-continuous retune). The control law is
$u = u_0 + k_p e + k_i \int e\, dt$, with $u_0$ the actuator's value when the controller was switched on, $e$ the
setpoint minus the quantity ($X$, $Y$, $R$ or $\theta$, the phase error wrapped to $\pm\pi$), the integral held where
the output reaches a limit, and an optional limit on the change per second. It holds the actuator when the fast output
is not valid (off, settling, or its reference missing). Settings reach both threads through sequence counters; neither
thread waits, allocates or takes a lock. The bank's generator-referenced demodulators keep the tone reference they
were set with, so they do not follow a tone that the controller retunes; a fast demodulator does.

| Code | Name | Target | Arguments | Results |
|---|---|---|---|---|
| 56 | `FAST_SET` | fast demodulator 0 or 1 | `iargs[0]` = input channel + 256 × reference (0 oscillator, 1 generator tone) + 65536 × tone number; `iargs[1]` = harmonic + 256 × poles (1: one section; 2: a mean over one period of the demodulation frequency and one section, Section 16.7); `args[0]` oscillator frequency (Hz), `args[1]` phase offset (rad), `args[2]` $\tau$ (s) | `results[0]` equivalent noise bandwidth (Hz), `results[1]` settling to 99 % (s), of the filter as set: for poles 2, with the mean as long as the reference's frequency makes it at the command |
| 57 | `FAST_OFF` | fast demodulator 0 or 1 | none | none |
| 58 | `CTL_SET` | 0 | `iargs[0]` = fast demodulator + 256 × quantity (0 $X$, 1 $Y$, 2 $R$, 3 $\theta$) + 65536 × actuator (0 amplitude, 1 phase, 2 frequency); `iargs[1]` tone number; `args[0]` setpoint (FS rms, or rad), `args[1]` $k_p$, `args[2]` $k_i$ (per s), `args[3]` and `args[4]` the actuator's minimum and maximum (FS peak, rad or Hz), `args[5]` the largest change per second (0: none). Refused without an output stream, and for the amplitude with a minimum below 0 or a maximum above 1 FS peak. While the actuator's present value lies outside the limits the controller does not act (snapshot flag 32, with that value as its output), because clamping would step the output at once; new limits that hold it start the controller | none |
| 59 | `CTL_OFF` | 0 | none; the actuator keeps its last value | none |

The snapshot (Section 16.3) then has 13 rows. Rows 10 and 11 hold the fast demodulators: 0 flags (1 on, 2 valid),
1 $X$, 2 $Y$, 3 $R$, 4 $\theta$, 5 input channel, 6 reference, 7 tone, 8 harmonic, 9 the oscillator's frequency times
the harmonic (0 for a tone), 10 $\tau$, 11 poles, 12 ENBW, 14 input index of the newest frame. Row 12 holds the
controller: 0 flags (1 on, 2 acting, 4 held, 8 at a limit, 16 no tone to act on, 32 not started: the actuator's present value lies outside the limits), 1 the quantity measured, 2 the error,
3 the actuator's value, 4 setpoint, 5 $k_p$, 6 $k_i$, 7 fast demodulator, 8 quantity, 9 actuator, 10 tone, 11 minimum,
12 maximum, 13 slew limit, 14 input index of the fast output used last. A client reads the rows the header gives
(`channels`), so it reads an engine without the feedback path as before.

The gateway sends these in its `lockin` message as `fast` (two records: `enabled`, `valid`, `x`, `y`, `r`, `phase`,
`input`, `ref`, `tone`, `harmonic`, `ref_hz`, `tau`, `poles`, `enbw`, `index`) and `ctl` (`on`, `acting`, `held`,
`limited`, `no_tone`, `measured`, `error`, `output`, the settings and `index`); the page's actions are in Section 8.
The Lock-in page shows every phase in degrees, for $\theta$ as the held quantity and for the tone's phase as the actuator, and converts when it sends and when it shows: the setpoint goes to the gateway in degrees (the gateway converts it), the limits and the slew limit are multiplied by $\pi/180$ for a phase actuator, and a gain by $s_a/s_q$, where $s_a$ and $s_q$ are $\pi/180$ for a phase actuator or quantity and 1 otherwise, since a gain is the actuator's change per unit of error. Each field's label carries its unit, for example "Integral gain (FS peak per FS rms per s)".
Checks: `check_feedback` in `dsp_checks.cpp` (a fixed oscillator, a generator reference retuned on the way with a
fractional offset, and the controller holding $R$ in a simulated loop with a delay of 50 ms).

### 16.7 Means before each output, and a one-period mean in the fast demodulators

framework_plan.md, Section 26, shows two places where a value is kept and the ones between are dropped, and why that
needs a filter that protects the kept value. Were the bank to keep each demodulator's filtered value at every $D$-th
frame, whatever the filter left at an offset $k f_\mathrm{out}$ from the reference would land on 0 Hz and stay in $X$
and $Y$ as a constant error; and the controller reads the newest fast output once per render block, which does the
same at the block rate. The user decided the two changes below; they are built as described, with the details at the
end of this section, and checked against the plan's numbers.

**The bank: $K$ means over the $D$ frames before each output.** After each demodulator's low-pass filter (the sections
or the synchronous mean), each output is the mean of the filtered values over the $D$ frames that end at it ($K = 1$),
or the mean over $D$ frames of that mean taken at every frame, which weights the last $2D - 1$ frames as a triangle
($K = 2$). $K$ is one setting for the whole bank, like the output rate: 1 or 2, and 2 by default. The response is the
plan's Eq. (55): zeros of order $K$ at every multiple of the output rate and a gain of exactly 1 at 0 Hz, so a steady
reading is unchanged. The delay is $K(D - 1)/(2 f_s)$, the plan's Eq. (56); a client computes it from $D$ (command
50's `results[3]`), so it needs no field of its own. Each output keeps the index of its last frame, as now.

- The sums are fresh for each output and held in 64-bit floats (integrate and dump), not free-running integrators
  with combs, so that rounding cannot accumulate. For $K = 2$, with $S$ the plain sum of a block of $D$ frames and $P$
  the sum weighted by each frame's position $p = 0, \ldots, D - 1$ in the block, the output is
  $(D\,S_\mathrm{this} - P_\mathrm{this} + P_\mathrm{last})/D^2$, from this block and the one before (the plan's check 13).
- Command 50 gains `args[5]`, the bank's $K$ (1 or 2; 0 keeps the present value). A change of $K$, like a change of
  the rate, starts every demodulator's filter again. `results[0]` and `results[1]` include the means: the noise
  bandwidth is that of the filter's response times the square of Eq. (55), computed numerically (the plan's check 11
  finds it 1.0 to 3.4 % below the filter's own at the limit of the rate rule), and the settling time is that of the
  whole chain, at most the filter's own plus $K(D - 1)/f_s$. Snapshot column 12 and the settled flag follow them.
- The gateway's `lockin` message gains `means` (1 or 2, for the whole bank, used at the next `set`, like `rate`), kept
  in `state.lockin.means`; the page offers it beside the output rate.
- The rate rule of Section 16.1 stays as it is.

**The fast demodulators: a mean over one period, then one section.** The fast demodulator's setting of two sections
(command 56, poles 2) becomes a mean over one period of its demodulation frequency $f_d$ (the reference frequency
times the harmonic), $L = \mathrm{round}(f_s/f_d)$ frames, followed by one section of $\tau$; the setting of one
section stays. The mean's zeros fall on $2 f_d$ and on every harmonic of $f_d$, so the $2f$ term never reaches the
controller's read, wherever the reads fall. In the plan's example (1 kHz, blocks of 10 ms at 48 kHz) two sections of
0.5 ms leave an error of 2.5 % of the signal; the mean and one section leave none, at a delay of
$0.49 + 0.5 = 0.99$ ms against 1.0 ms. The mean is exact when $f_s/f_d$ is a whole number; otherwise it leaves at most
about $1/(2L)$ of the $2f$ term, $-39.6$ dB at 1 kHz and 48 kHz.

- When a tone that is the reference is retuned, by the controller or by a command, $L$ follows it. How the sum is
  formed again over the new $L$ without the capture thread waiting or allocating is for the build to settle; one way
  is a history of the mixed values sized for the lowest frequency that the controller's limits allow.
- `results[0]` and `results[1]` of command 56, snapshot rows 10 and 11 and the gateway's `fast` records keep their
  fields: the code stays 1 or 2 (column 11, `poles`), and the noise bandwidth and settling time are those of the new
  filter. The page names the two settings "One section" and "Period mean, one section", the latter titled "A mean over
  one period of the demodulation frequency, then one section", so that both fit a 150 px list.

Checks to add, each printing value, reference, error and tolerance: a line at $f_r + f_\mathrm{out}$ leaves no
constant error with $K = 1$ and $K = 2$ (picking leaves $\lvert H(f_\mathrm{out}) \rvert$); a line whose residue folds
to 1 Hz at $f_\mathrm{out} = 100$ Hz is $-86.2$ and $-126.3$ dB down with one section at the rule's limit (the plan's
check 9); the noise bandwidths of check 11; a fast demodulator at 1 kHz read every 480 frames leaves no $2f$ error;
and at 1003 Hz, $L = 48$, the mean leaves $3.0 \times 10^{-3}$ of the $2f$ term (check 12).

**How the bank's means are built** (`engine/src/lockin.h`, `.cpp`). Each demodulator holds, for the block of $D$
frames that ends at the next output, the plain sum $S$ and the position-weighted sum $P$ of its filtered values, and
$P$ of the block before, all in doubles; an output divides by $D$ ($K = 1$) or forms
$(D\,S_\mathrm{this} - P_\mathrm{this} + P_\mathrm{last})/D^2$ ($K = 2$), and the sums start again. A frame's position
in its block is $(n - 1) \bmod D$, so that the block ends at an output index, a multiple of $D$. A restart of the filter
clears the sums, so that the frames before it count as the filter's zero output, which is what the settling time
assumes. A change of $D$ (another demodulator set, or another rate) clears the sums without starting the filters again,
and the settled flag then waits $(K + 1) D$ frames as well as the chain's settling time. $K$ is kept across a reopen
of the input, like the demodulators' settings. Auto-phase rotates the sums with the filter's state.

The figures (`lockin_chain_figures`, also for the fast demodulators):

- **Noise bandwidth of sections and means.** The filter's own figure, $\Gamma(n - 1/2)/(4\sqrt{\pi}\,\Gamma(n)\,\tau)$,
  times the ratio of $\int_0^{f_s/2} |H(f)|^2 |H_K(f)|^2\,df$ to $\int_0^{f_s/2} |H(f)|^2\,df$, both for the digital
  sections on the frame rate, by Simpson's rule (16 panels) between consecutive zeros of Eq. (55) and on a geometric
  grid from a sixteenth of the sections' corner up to the first zero. With $D = 1$ it is the filter's figure exactly.
- **Noise bandwidth of the synchronous mean and means.** Exactly, as $(f_s/2) \sum h^2$ from the two autocorrelations:
  the mean's triangle $(L - |m|)/L^2$ and the means' (the frame weights of $2K$ boxes of $D$ frames), summed over the
  lags.
- **Settling time.** The time at which the chain's step response reaches 99 %, by bisection to a hundredth of a frame:
  the filter's continuous step response (the gamma distribution's CDF for $n$ sections; a ramp over $T$ for the
  synchronous mean; their convolution for the fast mean and one section), weighted by the means' frame weights. The
  synchronous mean with means reports the end of its step response, $T + K(D - 1)/f_s$, as the mean alone reported $T$.

**How the fast demodulators' mean is built** (`engine/src/feedback.h`, `.cpp`). Each fast demodulator keeps a history of
its mixed values of $f_s/1$ Hz frames (`kFastMeanMinHz`; 48 000 frames, 768 kB for both at 48 kHz), allocated with the
fast demodulators and again when the input reopens at another rate, never by the capture thread. At every frame the
demodulator takes the reference's phase step there: the oscillator's, or for a tone the difference of the two
reference points it reads for the phase anyway, so that a retune by the controller or by a command reaches $L$ at the
frame where it reaches the phase. When the step changes, $L = \mathrm{round}(f_s/f_d)$, from 1 to the history's
length, is taken again, and if it changed the running sum is formed again over the newest $L$ values; the sum is also
formed again every $L$ frames, so that rounding cannot accumulate. An oscillator below 1 Hz is refused for this filter
("one-period mean needs >= 1 Hz"); a tone below it is averaged over the whole history, 1 s. A fast output counts as
valid once $L$ frames and the section's settling time have passed since the setting (an upper bound of the chain's
settling time). The fast output carries the $L$ in force (`FastOut.L`), from which the snapshot's row gives its noise
bandwidth; command 56 reports the figures with $L$ from the oscillator's frequency or the tone's at the command.

**The gateway and the page.** The gateway keeps `means` and, beside it, the value last sent (`means_applied`); a
`set` sends `means` as `args[5]`, and when it changed, the gateway sets the other demodulators that are on again, with
`args[5] = 0`, so that their noise bandwidth and settling time in `state.lockin.demods` are those in force (their
filters start again in any case). A change of the rate alone changes the figures a little too, through $D$; the
`set` reply of each demodulator gives them as of that command, and snapshot column 12, which the page's table shows,
follows every change. The Lock-in page offers "Means before each output" (2 or 1) beside the output rate, explained in
the panel title's information bubble, and names the fast demodulators' filters "one section" and "one-period mean and
one section".

**Checks** (each prints its value, the reference, the error and the tolerance):

- `engine/diagnostics/dsp_checks.cpp`, `check_lockin_means` and `check_fast_mean`, at 48 kHz with
  $D = 480$: a line at $f_r + f_\mathrm{out}$ leaves $2.5 \times 10^{-12}$ of itself with $K = 1$ and with $K = 2$
  (picking would leave $-46.0$ dB); the 1 Hz wobble from a line at $f_r + 1.01 f_\mathrm{out}$ is $-86.19$ dB with
  $K = 1$ and $-126.28$ dB with $K = 2$, as Eq. (55) times the section predicts to $7 \times 10^{-5}$ dB; $K = 2$ from
  the two sums equals two means in cascade over the filtered values to $1.5 \times 10^{-18}$; the noise bandwidth
  falls by 1.04 and 1.45 % for one section and 1.77 and 3.40 % for four, as the impulse responses give to
  $10^{-6}$ %; the settling time lies between the filter's own and that plus $K(D - 1)/f_s$, and the first output at
  99 % of a tone switched on comes 201 frames after it, within the output period; a change of $K$ restarts the
  filters and $K = 3$ is refused. A fast demodulator at 1 kHz read every 480 frames leaves $3.6 \times 10^{-9}$ of the
  signal (two sections of 0.5 ms would leave 0.0248); at 1003 Hz the mean leaves $2.9995 \times 10^{-3}$ of the $2f$
  term, as $|\sin 2\pi\epsilon|/(L\,|\sin(2\pi f_d/f_s)|)$ gives to $10^{-12}$; $L$ follows a tone retuned from 1000 to
  800 Hz, 48 to 60 frames, with $X$ right to $1.5 \times 10^{-9}$; the noise bandwidth of the mean of 48 frames and one
  section of 0.5 ms, 283.94 Hz against the section's 500 Hz, matches the impulse response, and its settling time
  matches the digital step response within half a frame.
- `core_checks.cpp`: the snapshot's column 12 is the chain's noise bandwidth.
- `frontend/checks/gateway_actions_check.py`: `means` sent as `args[5]`, kept in the state, and a change sets the other
  demodulator that is on again with `args[5] = 0`.
- Live, with the engine, the gateway and a tone through the room: `lockin_end_to_end_check.py` (the snapshot's noise
  bandwidth equals the reply's, 0.13 % below the filter's own with two means at 100 outputs per second; `means` 2 in
  the state) and `feedback_end_to_end_check.py` (the controller holds $R$ through the room with the fast demodulator's
  mean and one section of 20 ms, through a step of 6 dB up and back).

### 16.8 A fixed oscillator retuned live

A bench lock-in retunes its reference without starting its filter again, and the user chose that for the frequency
knob (Section 8.8): a step retunes a demodulator's or a fast demodulator's fixed oscillator at once. Before, the only
way was a Set, which builds the demodulator anew: its filter zeroed, its settling and statistics started again.

**The oscillator's phase.** A fixed oscillator's 64-bit phase at capture index $n$ is $P(n) = b + \Delta\,n \bmod
2^{64}$, with the step $\Delta = \mathrm{round}(f\,2^{64}/f_s)$ and the phase base $b$, which a Set makes 0. A retune
to $f'$ at the frame $n_0$ that the processing thread reads next takes $\Delta' = \mathrm{round}(f'\,2^{64}/f_s)$ and
moves the base so that the phase at $n_0$ is unchanged:
$b' = b + (\Delta - \Delta')\,n_0 \bmod 2^{64}$, so that $b' + \Delta' n_0 = b + \Delta n_0$. The phase goes on without a
jump; the frequency changes at once, with no ramp (the user kept it so: the filter's settling, not the oscillator,
sets how quickly the output moves). The demodulator's $\theta$ then differs from a fresh Set's at $f'$ by the base,
$\theta = \theta_\mathrm{Set} - 2\pi b'/2^{64}$; auto-phase or a Set removes it.

**What the filter does.** The first-order sections keep their state. A component at the old frequency $f$ now turns
at $h(f - f')$ and is attenuated by the filter's $\lvert H(h(f - f')) \rvert$; a component at $f'$ lands at 0 Hz, and
$X + iY$ moves to it along the filter's step response. The settled flag waits a settling time from $n_0$ again
(Section 16.3); the statistics go on (their window then holds outputs from both frequencies until it has passed;
`stats` `reset` starts them again); the overload hold and the means before each output go on. A synchronous mean is a
whole number of periods long, $L = \mathrm{round}(m f_s/(h f'))$: it starts again at its new length, and the bank's
output rate is chosen again for it (results[1] = 1; the reply "retuned, mean started again").

**The fast demodulators** (Section 16.6) take the new frequency at their next packet as a retune, not a Set: the
oscillator's phase accumulator goes on at the new step, the section and the one-period mean keep their state (the
mean's length follows the new frequency, as it follows a retuned tone, Section 16.7), and the output is not valid
until the section has settled again, so that a controller reading it waits.

**What does not change.** A demodulator referenced to a generator tone follows that tone as before: a tone retuned by
command sets the demodulators referenced to it again (their filters start again). The engine keeps the new frequency
in the settings it applies again when a stream starts again, and so does the fast demodulators' handover.

| Code | Name | Target | Arguments | Results | Effect |
|---|---|---|---|---|---|
| 76 | `LOCKIN_RETUNE` | demodulator 0 to 7, or fast demodulator 0 or 1 | `iargs[0]` 0 a demodulator of the bank, 1 a fast demodulator; `args[0]` the frequency (Hz) | `results[0]` the frequency the oscillator plays, $\Delta' f_s/2^{64}$; `results[1]` 1 when a synchronous mean started again | Retunes the fixed oscillator from the next frame, as above; refused with "demodulator is off", "reference is not an oscillator", "oscillator Hz must be above 0", "h times Hz must be below fs/2", "no lock-in", "kind must be 0 bank or 1 fast", and for a fast demodulator "fast demodulator is off" or `fast_problem`'s reasons; a refusal changes nothing |

**The page messages.** `{type: "lockin", action: "retune", index, freq_hz}` for demodulator `index`, and
`fast_retune` for fast demodulator `index`, send command 76. When the engine accepts it the gateway stores `freq_hz`
in the demodulator's settings (`state.lockin.demods[index].freq_hz`, `state.lockin.fast[index].freq_hz`), so that the
state reports it and the page's field follows, and the panel's line says "demodulator 1: retuned to 1500.125 Hz" (with
", the synchronous mean started again" when it did); a refusal reads "demodulator 1: refused: demodulator is off; the
settings in force stay", and a message without `freq_hz` sends nothing and reads "...: refused: no frequency given; the
settings in force stay".

**Checks.** `check_lockin_retune` in `engine/diagnostics/dsp_checks.cpp`, on two tones (0.2 FS at
1000 Hz, 0.1 FS at 1500 Hz): settled at 1000 Hz with $R = 0.2/\sqrt{2}$; retuned to 1500 Hz with the phase at the retune
frame kept exactly in all 64 bits, the step 1500 Hz's, the sections' state and the statistics kept, the settled flag
waiting; 2 s later $R = 0.1/\sqrt{2}$ to $4 \times 10^{-9}$ and $\theta$ the fresh Set's less the base to
$7 \times 10^{-13}$ rad; the refusals (off, 0 Hz, $f_s/2$, beyond the bank, a PLL reference) changing nothing, their
replies within the 31 characters of a reply; a Set after a retune at base 0; a synchronous mean of two periods going
from $L = 96$ to 64 frames, started again and settled 0.5 s later; a fast demodulator's accumulator going on at the new
step (not from 0, as after a Set), invalid one packet after and valid with $R = 0.1/\sqrt{2}$ to $2 \times 10^{-4}$
0.3 s after, its refusals, and a Set after it starting from 0. `check_retune` in `gateway/checks/lockin_check.cpp`,
through the stand-in for the engine: the command, its target and `iargs[0]` for both kinds, the stored frequency, the
panel's lines for a retune, a synchronous mean, a refusal (the stored frequency kept) and a message without
`freq_hz`, and nothing sent for a demodulator beyond the bank.

Live, `frontend/checks/retune_live_check.py`, with the engine and the gateway in shared mode on the Windows test
computer and a tone of 1500 Hz at −30 dBFS from its speakers to its microphones (R about 0.0043 FS rms, −47.4 dBFS):
three demodulators on fixed oscillators at 1500 Hz (four sections of 50 ms, 100 Sa/s) settled, the first was retuned
to 1500.1 Hz and the third was given a Set to 1500.1 Hz for comparison. In three runs the retuned demodulator's
smallest R in the 0.6 s after the retune was 0.995 to 1.000 of its R before, the Set one's 0.000 (it starts again from
0); the phase difference between the retuned demodulator and its untouched twin, which cancels the room's phase wander
and the two clocks' drift, turned at −36.003, −35.984 and −35.999 °/s against $-360\,\delta = -36$ °/s, with an rms
residual of 0.01 to 0.03°; and its line crossed the filter's phase at the new offset,
$4\arctan(2\pi \cdot 0.1 \cdot 0.05) + 360 \cdot 0.1 \cdot 479/48000 = 7.557°$, between the capture times at which
the retune was sent and answered (within 0.06 s of the send), so the oscillator's phase did not jump. The ratio of the
retuned demodulator's R to its twin's was 0.9974 and 0.9980 against $|H(-\delta)| = 0.99803$. The snapshot showed the
retuned demodulator not settled and then settled again, and its reference frequency 1500.1 Hz. A fast demodulator (a
one-period mean and one section of 100 ms) retuned the same way was reported not valid and then valid, its R after
0.93 and 0.99 of its R before (the latest output, not averaged, in the room's noise); a synchronous mean of 10 periods
retuned started again with its reply; the refusals at half the rate and for a demodulator that is off kept the stored
frequency. The pages in a headless Edge: three quick presses of + on the 0.1 Hz digit of the Lock-in page's knob left
1500.4 Hz stored and as the snapshot's reference (the first press sent at once, the last after 50 ms), and the field
showed it once the state had followed.

### 16.9 A phase offset set live

The user asked for the phase offsets on the same knob as the frequencies and the levels (Section 8.8). A knob steps a
value many times a second, and a Set builds the demodulator anew, its filter zeroed and its settling started again, so
each step turns the phase of a demodulator that runs instead, as a bench lock-in does when its phase is turned.

**What a turn does.** With $\phi_0$ the phase offset in force and $\phi_0'$ the new one, the output $X + iY$ is
multiplied by $e^{-i(\phi_0' - \phi_0)}$, and so is everything that holds it: the filter's states, the synchronous
mean's buffer, the means before each output, the latest output, the statistics window's history and Auto phase's sums
(Section 16.4, code 52) in the bank, and the section's states and the one-period mean's history and running sum in a
fast demodulator. The output therefore goes on in the new phase at once, without settling again: a component at the
reference's frequency reads $R$ unchanged and $\theta' = \theta - (\phi_0' - \phi_0)$. The offset is kept from $-\pi$ to
$\pi$. A demodulator of the bank turns between two packets, when the command is handled; a fast demodulator takes the
new phase at its next packet with its handover, as it takes a retune (Section 16.8), and both are taken live when they
come before the same packet. A waiting Auto phase is cancelled: the offset is the user's now. The engine keeps the new
offset in the settings it applies again when a stream starts again, and so does the fast demodulators' handover.

| Code | Name | Target | Arguments | Results | Effect |
|---|---|---|---|---|---|
| 78 | `LOCKIN_PHASE` | demodulator 0 to 7, or fast demodulator 0 or 1 | `iargs[0]` 0 a demodulator of the bank, 1 a fast demodulator; `args[0]` the phase offset (rad) | `results[0]` the phase offset in force (rad, $-\pi$ to $\pi$) | Turns the demodulator's phase as above; reply "phase set"; refused with "no such demodulator", "demodulator is off", "phase offset is not a number", "no lock-in", "kind must be 0 bank or 1 fast", and for a fast demodulator "no such fast demodulator" or "fast demodulator is off"; a refusal changes nothing |

**The page messages.** `{type: "lockin", action: "phase", index, phase_deg}` for demodulator `index`, and
`fast_phase` for fast demodulator `index`, send command 78 with the phase in radians. When the engine accepts it the
gateway stores the phase asked for, taken to −180 to 180 degrees, in the demodulator's settings
(`state.lockin.demods[index].phase_deg`, `state.lockin.fast[index].phase_deg`), so that the state reports it and the
page's field follows; it drops a waiting Auto phase of that demodulator, and the panel's line says "demodulator 1: phase
offset set to 30.250°". A refusal reads "demodulator 1: refused: demodulator is off; the settings in force stay", and a
message without `phase_deg` sends nothing and reads "...: refused: no phase given; the settings in force stay".

**The knob.** The Lock-in page's Phase offset fields (`li-phase`, `li-f-phase`) have the knob's button (`li-phase-knob`,
`li-f-phase-knob`); the dialog steps the phase to 0.001° from −180° to 180° and goes round at those bounds instead of
stopping there (Section 8.8). A step sends `phase` or `fast_phase` when the demodulator is on, set by this gateway, with
no other change of its form waiting, and otherwise marks the field for Set demodulator or Set fast demodulator, as
typing does.

**Checks.** `check_lockin_phase` in `engine/diagnostics/dsp_checks.cpp`, on a tone of 0.2 FS at 1 kHz
whose $\theta$ is 0.7 rad with the offset 0: the bank's demodulator (four sections of 50 ms) set to 0.7 rad turns its
latest output at once ($Y = 5 \times 10^{-10}$ FS), stays settled, and one time constant later reads $Y$ at the same
$5 \times 10^{-10}$ FS and $X = R = 0.2/\sqrt{2}$ to $2 \times 10^{-9}$; $0.7 + 2\pi$ is kept as 0.7 rad; a phase set
while Auto phase waits cancels it; an off demodulator, NaN and demodulator 9 are refused, changing nothing. A fast
demodulator (a one-period mean and a section of 20 ms) turned to 0.7 rad stays valid at the next packet, its frames
since the Set going on, with $Y = 5 \times 10^{-10}$ FS; a retune and a new phase before one packet are both taken live
(the accumulator goes on at the new step); a Set after them starts the accumulator at 0 at the Set's phase.
`gateway/checks/lockin_check.cpp`, `check_phase`: command 78 with 30.25° in radians for the bank and with `iargs[0]` 1
for fast demodulator 2, 190° stored as −170°, the panels' lines, a message without `phase_deg` refused, and a phase set
while Auto phase waits stopping the gateway's questions. `frontend/checks/lockin_units_check.js`, part "the frequency
knob": the phase knob's title, the digits "000.000" behind the blank room of the sign, "Step 1°", a step sent at once, the 100°
digit going round from 201° to −159° and from −259° to 101° with no bound reported, a step waiting for Set demodulator
while another change of the form waits, and the fast demodulator's `fast_phase`.

## 17. Windows' processing on a shared-mode input

In shared mode Windows can pass an input through the endpoint's audio processing objects before the engine sees it:
noise suppression, echo cancellation, automatic gain control, beamforming and others. For a measurement each of these
is a fault: noise suppression lowers the floor where there is no signal and gates small tones, gain control changes the
level with the signal, and echo cancellation subtracts what the output plays. Exclusive-mode streams bypass this
processing. This section states what the engine does about it, what it reports, and how the page asks the user when
the engine cannot avoid it alone.

### 17.1 What the built-in microphone does

A probe of the computer's built-in microphone ("Surface Stereo Microphones") found that the endpoint states raw
processing as supported, and that a shared-mode stream lists three effects, in the category "other" and in
"communications" alike: noise suppression on and not switchable by the stream, beamforming off and acoustic echo
cancellation off. The same stream opened in raw mode lists no effects. The engine's shared-mode streams did not ask for
raw mode before this section, so the shared-mode measurements made until then (the shared-mode spectra of the first
build and the shared-mode loopback run) went through noise suppression.

### 17.2 What the engine does on its own

These steps act on the engine's own stream only and change no setting of the system, so there is nothing to restore
afterwards (`engine/src/wasapi_stream.h`, `ProcessingMode`):

1. A shared-mode stream asks for raw mode (`AudioClientProperties.Options = AUDCLNT_STREAMOPTIONS_RAW` through
   `IAudioClient2::SetClientProperties`, before `Initialize`) when the endpoint states
   `System.Devices.AudioDevice.RawProcessingSupported`. This is the default; `PROC_DEFAULT` keeps Windows' processing,
   for comparison.
2. After opening, the stream lists its effects through `IAudioEffectsManager` (Windows 11) and, where raw mode was not
   available, switches off with `SetAudioEffectState` those that the stream may switch.
3. The stream records what is left: whether raw mode is supported and active, whether the effects could be listed,
   and which effects are still on and which of those the stream may not switch off (`raw_supported`, `raw_active`,
   `effects_known`, `effects_on`, `effects_fixed`, `effects_switched_off`; one bit per effect type, from acoustic echo
   cancellation at bit 0 to deep noise suppression at bit 18).

With the built-in microphone, step 1 alone leaves no effect on. Step 2 matters for an endpoint without raw mode whose
effects are switchable. Processing inside the converter or its driver, below the audio processing objects, is out of
reach of all of these; only a measurement shows it (Section 17.5).

### 17.3 When effects remain: what the user is asked

If `effects_on` is not zero on an input in use (or `effects_known` is false on an endpoint without raw mode), the page
shows a warning on that input, naming the effects, and offers three ways out:

1. **Use exclusive mode for this input.** It bypasses the processing and changes no setting, but takes the device away
   from other programs while the engine runs, and needs a format the device accepts exclusively.
2. **Open Windows' sound settings for this device**, where the user switches "Audio enhancements" off. The engine
   changes nothing itself and needs no rights; the warning clears when the reopened stream reports no effects.
3. **Switch the device's enhancements off while measuring.** This changes a setting of the system that affects every
   program using the device, so the page explains exactly that and asks each time; only on the user's yes does the
   engine read and keep the endpoint's current value of `PKEY_AudioEndpoint_Disable_SysFx`
   (`ENDPOINT_SYSFX_ENABLED` 0, `ENDPOINT_SYSFX_DISABLED` 1), set it to 1 and reopen the stream. It restores the kept
   value when the stream closes, when the engine stops, and, if it stopped without restoring, at its next start from a
   file in which it noted the change before making it. On the development computer the write needed no
   administrator rights; where it is refused, nothing changes and the page says so.

While a setting of the system is changed, the page shows it permanently next to the input, with a button that
restores it at once.

**The third way is built in the engine core** (`engine/src/sysfx.h`, `sysfx_journal.h`), with a
command-line tool, `sysfx_tool` (`list`, read only; `disable N`; `restore N`; `restore-all`; `settings`, which opens
Windows' sound settings for the second way):

1. `sysfx_disable` reads the endpoint's value (0 enabled, 1 disabled, $-1$ not set), notes the endpoint and that value
   in the journal, and only then writes 1 through the endpoint's property store (`IMMDevice::OpenPropertyStore` with
   `STGM_READWRITE`, `SetValue`, `Commit`). If the write fails, the note it made is removed and nothing has changed.
2. `sysfx_restore` writes back the value noted for the endpoint and removes the note; a value that was not set is
   removed again (an empty value written), so the endpoint ends exactly as it was.
3. `sysfx_restore_all` puts back every value left in the journal.
4. The journal is `%LOCALAPPDATA%\soundcard-engine\sysfx_journal.txt`, one line per endpoint (previous value, a tab,
   the endpoint's identifier), rewritten through a temporary file and a rename. The first value noted for an endpoint
   is kept, so switching the same endpoint off twice still returns it to the value it had before the first time.
   The core checks test these rules on a journal of their own.

The engine executable (the command path's part) calls `sysfx_restore_all` at start-up, before it opens any stream, so a
change left by a crash is undone; restores every endpoint it changed when the client that asked for the change
disconnects or its heartbeat stops (Section 4, rule 5) and when it shuts down; and reopens the input after each change,
so that the stream's effects show the result. Whether a written value takes effect for a stream opened afterwards
varies by driver, so the page trusts the reopened stream's `effects_on`, not the write.

**Tried on the built-in microphone, the switch does not remove its noise suppression.** `sysfx_tool disable 0` wrote
the value without administrator rights and read it back as disabled, but streams opened afterwards, in the categories
"other" and "communications", still listed noise suppression on and not switchable, while raw-mode streams listed no
effect, as before. `sysfx_tool restore 0` then put the endpoint back as it was, with its value not set and the journal
empty. On this device the third way therefore changes a setting of the system without helping; raw mode is what
works. The third way stays in the page for devices on which the reopened stream shows that it helps, and the page
offers it only if raw mode is not available; if the reopened stream still lists the effect, the engine restores the
setting at once and the page says that the switch did not help on this device.

**The page is wired.** The engine executable takes `--processing raw|default` for its input and executes codes 60 to
62 (Section 5). The gateway reports each stream's processing in its state message and passes the page's `input`
requests to the engine (Section 8). The page's Input panel (Section 17.6), first in the sidebar, is shown while an
input is open:

1. A line says how the input is open: exclusive, shared and raw, or shared with Windows' processing, and whether the
   device offers a raw input.
2. While `effects_on` is not empty on a shared input, a warning in the caution colour names the effects, says which of
   them the stream cannot switch off, and offers: "Use Shared, raw" (where the device has one), "Use Exclusive", "Open
   Windows sound settings" and, only where the device has no raw input, "Switch enhancements off while measuring…". The
   last asks first, in a confirmation that names the device and says that the setting applies to every program using it
   until it is restored or the engine closes; a declined confirmation sends nothing.
3. While `sysfx_changed` is set, the panel says so permanently and offers "Restore Windows' setting".
4. Its mode dropdown sets the input to shared and raw, shared with Windows' processing (for the comparison of
   Section 17.5) or exclusive; raw is not offered on a device that states no raw input, exclusive not on one that
   accepts no format in exclusive mode.
5. The engine's reply to the last request is shown under the buttons.
6. While no effect is on and the setting is not changed, the panel is folded to its title and a one-line summary, the
   device and its mode ("Surface Stereo Microphones — Shared, raw"). It opens by itself when an effect appears or the
   setting is changed, with the effects named in the caution colour beside the title, and folds again when the problem
   is gone; between those changes, the user's own opening or folding stands.

The gateway asks the engine to restore the setting when the gateway stops, if it was the gateway that asked for the
change; the engine restores it in any case when the client's heartbeat stops, when it shuts down, and at its next
start. The checks are `frontend/checks/page_logic_check.js` (when the warning and each button show, the confirmation,
the messages sent) and `frontend/checks/input_processing_check.py`, live. On the built-in microphone the live check
found noise suppression listed, on and fixed, with Windows' processing; no effect listed on the raw input; Windows'
processing back on request; the system switch refused without consent; the exclusive input opened and the shared
input reopened after it. Its option `--sysfx`, which changes the Windows setting, was not run for this. Noise
suppression has since been switched off for this microphone in Windows' settings, so the live check now finds no
effect listed with Windows' processing either, and the warning does not show.

### 17.4 The interfaces as built

- **Stream status** (layout version 5, `engine/src/shm_layout.h`), after `stream_mapping`, all 32-bit:
  `raw_supported` (offset 616), `raw_active` (620), `effects_known` (624), `effects_on` (628), `effects_fixed` (632),
  `effects_switched_off` (636), `sysfx_value` (640, signed: 1 disabled, 0 enabled, $-1$ not set), `sysfx_changed`
  (644, 1 while the engine holds a change of the setting), `processing_mode` (648, 0 raw, 1 default) and a reserved
  word (652). The effect fields hold one bit per effect type, bit $k$ for the $k$-th `AUDIO_EFFECT_TYPE` of Windows'
  `ksmedia.h`, from acoustic echo cancellation at bit 0 to deep noise suppression at bit 18, and bit 31 for an effect
  of another type; `scm_client/layout.py` names them (`EFFECT_NAMES`, `effect_names`).
- **Event** 18, `EV_EFFECTS_CHANGED`, with the input's slot as stream, `arg0` the new `effects_on` and `arg1` the
  new `effects_fixed`. The engine lists the input's effects again once a second and writes the event when the list
  changed, because another program or the user can switch an effect while the engine runs. A notification client
  (`IAudioEffectsChangedNotificationClient`) would report the change at once; the polling was simpler and is fast
  enough for a warning.
- **Commands** 60 to 62 (Section 5). They act on the engine's input, the only one this engine executable opens, so
  the target is not used. A reopened input takes a new stream slot; the gateway follows it, as after any reattach.
- **Gateway and page**: the `input` message and the `processing` and `input_message` fields of Section 8, and the
  panel of Section 17.3.

### 17.5 How to tell from a measurement

The comparison is a pair of shared-mode captures of the same input, with `fft_demo --processing raw` and
`--processing default`: noise suppression shows as a lower and more uneven floor in the default capture, gain control
as a level that follows the signal. On the built-in microphone, two captures of 6 s (34 segments of 16384 frames)
made one after the other in a quiet room gave, at their end:

| Capture | Floor, channel 0 and 1 (dB re FS²/Hz) | Largest line, at 20.5 Hz (dBFS) | Total (dBFS) |
|---|---|---|---|
| Windows' processing on (noise suppression) | $-126.6$, $-122.6$ | $-68.3$, $-62.7$ | $-65.6$, $-62.6$ |
| Raw mode | $-127.8$, $-124.3$ | $-43.6$, $-41.1$ | $-54.9$, $-52.5$ |

The floor is the median of the one-sided density above 20 Hz. With the suppression it stayed within 2 dB of the raw
capture's, but the low-frequency sound of the room, the largest line, was $-43.6 - (-68.3) = 24.7$ dB and
$-41.1 - (-62.7) = 21.6$ dB weaker and the total level 10.7 and 10.1 dB lower: the suppression removes what it takes
for steady noise, which in a measurement may be the signal. In the first second of the capture with processing the
floor read 26 dB lower than in raw mode, while the suppression was still adapting, so a short capture can mislead in
either direction. This is one pair of captures, and the room's sound differs between captures made minutes apart.

### 17.6 Choosing the devices

The engine opens its input and output on the endpoints its command line names, the defaults otherwise, and the
page can move either to another endpoint while the engine runs:

1. **The device list.** The engine lists every active capture and render endpoint into a mapping of its own
   (`engine/src/device_list.h`; its name in the state record's `devices_mapping`): a 64-byte header (`magic`
   `SCMDEV01`, `layout_version` 2, `capacity` 32, then a sequence count `seq` at offset 16 over everything after
   it: `count` at 24 and `refreshes` at 32) and 448-byte records from offset 64 (`direction`, `is_default`, the
   shared-mode mix format `mix_rate`, `mix_channels`, `mix_format`, `exclusive_formats`, the number of formats
   the endpoint accepts in exclusive mode among those tried, `in_use`, `exclusive_rates` (the former padding at
   byte 28, bits 0 to 7 for 44.1, 48, 88.2, 96, 176.4, 192, 352.8 and 384 kHz), then the endpoint identifier `id`, 256
   bytes, and the friendly `name`, 128 bytes, both UTF-8; since version 2 (`framework_plan.md`, Section 110.20)
   `backend` at 416, 0 for the system's endpoints and 1 for an ASIO driver, the driver's buffer sizes in frames
   `asio_min_size`, `asio_max_size`, `asio_preferred_size` and `asio_granularity` at 420 to 432, 32-bit signed as
   `ASIOGetBufferSize` gives them (0 when not known), and three reserved words). In a build with ASIO the drivers
   follow the system's endpoints, each in both directions under the identifier `asio:` followed by its name in the
   registry, with its rate in `mix_rate`, its inputs or outputs in `mix_channels` and the rates it accepts in
   `exclusive_rates`; the engine describes each driver once, at start-up, and a refresh loads only drivers not
   described yet, none while a driver is open. A reader copies from offset 24 under the sequence count,
   as for the state record (`scm_client/engine.py`, `DeviceList`). The engine writes the list at start-up and on
   code 63, which takes a moment because it asks every endpoint for its exclusive-mode formats, and marks
   `in_use` again after each reopen. It probes before opening the streams. If probing an active exclusive PCM
   fails on refresh, its previous result is retained for that direction and identifier.
   The gateway expands the bits into `rates` in Hz. The main page and Generator page enable Rate only in
   exclusive mode when there is a choice. Codes 60 and 64 take the requested rate in `args[0]`. Zero keeps
   the request on the same endpoint and uses the default on a new one. Changing the rate on a common ALSA
   card closes playback, reopens capture, then opens playback. Failure triggers an attempt to restore both
   streams. Recreating playback stops the generator even when the original rate is restored.
   At startup `--capture-device` and `--render-device` also accept a word of the identifier or name such as
   `E2x2`. `--rate 192000` sets both exclusive streams. Space-separated `SCM_ENGINE_ARGS` follow the command
   line, so `--capture-exclusive --render-exclusive` can override shared mode in a launcher.
   With `--asio NAME` (Windows builds with `ENGINE_WITH_ASIO`), the engine runs both streams on that ASIO driver
   instead of WASAPI, with every channel of it, and the driver's callback feeds both. The input and the output are
   the driver's inputs and outputs. Their status carries the name `ASIO: ` followed by the driver's name in the
   registry, and the identifier `asio:NAME`. The input takes positions as exact, keeps every half and has no time
   rule. `--asio-size N` chooses the driver's buffer in frames per half (default: its preferred size), and `--rate`
   its rate (default: the driver's). On a driver the codes that switch Windows' enhancements are refused ("no
   enhancements on ASIO"; `framework_plan.md`, Section 110.18).
2. **Reopening on another endpoint.** Code 60 takes an endpoint identifier in its text field and code 64 does
   the same for the output (Section 5); an identifier is 55 characters on this computer and the field holds 63.
   A reopened input gets a new stream slot and new live processing (Section 17.4); a reopened output gets a new
   generator, so the tones and sources stop, and the page asks first if one plays.
   **Onto an ASIO driver and off it** (`framework_plan.md`, Sections 110.19 and 110.20). Code 60 or 64 with the mode
   3 and the text `asio:NAME` opens that driver for both directions, at the rate in `args[0]` (0: the rate the
   driver runs at now if it is the one in use, else the driver's own) and the buffer in `args[1]` (frames per half;
   0: the size asked so far, which `--asio-size` sets; negative: the driver's preferred size). What ran is closed
   first; the WASAPI endpoints and modes are kept for the way back; if the driver cannot be opened, what ran is opened
   again. Code 60 or 64 with another mode while a driver is in use closes it, opens the direction asked on the endpoint
   named (else the one it used before the driver, else the default), and puts the other direction back on what it
   used before the driver (else the default endpoint in the engine's own mode for it); if the direction asked cannot
   be opened, the driver opens again as it was. Each answers "input and output reopened", and the generator is made
   again, so every tone and source stops.
   **The buffer.** Codes 60 and 64 take the buffer in `args[1]` in every mode: off a driver in milliseconds, which the
   engine keeps for the direction as it keeps the rate and gives the stream as `--buffer-ms` does (0: the one asked
   so far; negative: the mode's default). Its meaning follows the mode: in WASAPI's event-driven exclusive mode the
   device's buffer, equal to its period, which Windows raises to the device's shortest; timer-driven, and in WASAPI's
   event-driven shared mode, the stream's buffer; on Linux, event-driven, the period of ALSA's buffer of three or four
   periods, and timer-driven the buffer. The stream status gives the buffer asked in `buffer_asked_us` (microseconds,
   0 for the mode's default and on a driver), in the word after `buffer_frames` that was reserved, so the layout keeps
   version 6; the gateway's stream objects give it as `buffer_asked_ms`, with `asio` true for a stream on a driver.
3. **The page.** The Input panel and the Output panel come first in the sidebar, each with a device dropdown
   (the list, with the endpoint in use selected) and a mode dropdown (input: shared and raw, shared with Windows'
   processing, exclusive; output: shared, exclusive), a line with the stream's rate, channels and format, a button
   that lists the devices again, and the engine's reply. Each folds to its title and the device with its mode. Since
   plan Section 78 the lists, the button and the reply are in the header's Settings dialog (Section 9.7), on every
   page; the panels keep the stream's line and their summaries.

Checks: `page_logic_check.js` (the dropdowns, the messages, the confirmation before the output changes),
`page_render_check.py` (the dropdowns in a browser, the endpoints in use selected) and
`input_processing_check.py`, which reopens the input by its identifier, sees a refresh of the list and, with
`--output`, reopens a shared output by its identifier. On this computer, with one microphone and one pair of
speakers, these all passed; a move to a different endpoint was not tried, for want of a second one.

## 18. Measurements in the gateway

The page shows basic measurements of the waveform and of the spectrum for every input channel. The gateway computes
them (`frontend/scm_client/measure.py`) at the readout rate from what the page shows: the waveform measurements from
the raw frames of the latest trace, read from the input ring by the trace's `first_index` and `end_index` (so a trace
reduced to minimum-maximum pairs is measured on all its frames), and the spectrum measurements from the latest
spectrum, converted back from dBFS to the one-sided power $P_k$ in FS² per bin. They can move into the engine later
like the scope and the spectrum did.

**Waveform.** For the frames $x_i$ of one channel: the mean, the rms value $\sqrt{\overline{x^2}}$, the ac rms value
$\sqrt{\overline{x^2} - \bar{x}^2}$, the largest and smallest value and their difference, the crest factor (largest
magnitude over rms), the rms level $20 \log_{10}(x_\mathrm{rms}\sqrt{2})$ dBFS (a full-scale sine reads 0 dBFS), and the
frequency from the rising crossings of the mean, armed after the signal has gone a tenth of the half peak-to-peak value
below it and located between frames by linear interpolation: $f = (n_c - 1) f_s / (t_{n_c} - t_1)$ for $n_c \ge 2$
crossings at fractional frame times $t_1 \ldots t_{n_c}$. Before the crossings are counted, the components slower than
the line being followed are removed: a moving average over one period of that line, $\mathrm{round}(f_s/f_0)$ frames,
is subtracted, which passes everything well below $f_0$ and nothing at $f_0$ and its harmonics. The line $f_0$ is the
fundamental of the channel's averaged spectrum, which the gateway passes as a hint, or without one the largest line of
the trace itself, from a Hann-windowed transform zero-padded four times. Without this, a 1 kHz tone reaching the
microphone at $-43$ dBFS beside the room's noise below 60 Hz gained or lost a cycle in a 60 ms trace (1016.1 and
984.5 Hz in two end-to-end runs); with it, 40 such synthetic traces read within $5 \times 10^{-5}$ of 1 kHz
(`check_crossing_frequency` in `frontend/checks/processing_checks.py`). With fewer than two crossings the frequency is
$f_0$ itself.

**Spectrum.** The first bin for spectrum measurements is $\max(h+1,\lceil f_\mathrm{lo}/\Delta f\rceil)$.
This excludes the main lobe around DC left by segment mean removal and windowing. To include a low frequency,
choose an FFT long enough that bin $h+1$ is at or below it. In the band from `f_lo` to `f_hi` (limited to $f_s/2$), with $B$ the window's equivalent noise
bandwidth in bins and $h$ the half width of its main lobe in bins (1 rectangular, 2 Hann, 4 and 7 for the 4- and
7-term Blackman-Harris windows, 5 SciPy's flat top, 5, 6 and 7 HFT90D, HFT116D and HFT144D, 7 Albrecht's
7-term window: the first zero of
each window's response, framework_plan.md, Section 63, Table 123):

- the fundamental is the largest line; its power is $P_1 = \sum_{|k - k_1| \le h} P_k / B$, its level
  $10 \log_{10}(2 P_1)$ dBFS, and its frequency the power-weighted centre of the lobe;
- harmonic $n$ is the power in a lobe of $h$ bins around $n f_1$, $P_n$, given in dBc, $10 \log_{10}(P_n/P_1)$, for
  $n = 2$ to `harmonics` + 1 inside the band;
- $\mathrm{THD} = \sqrt{\sum_n P_n / P_1}$ (also in dB), $\mathrm{THD{+}N} = \sqrt{(P_\mathrm{band} - P_1)/P_1}$ with
  $P_\mathrm{band} = \sum_\mathrm{band} P_k / B$, and $\mathrm{SINAD} = -\mathrm{THD{+}N}$ in dB;
- the noise $P_N$ is the mean of $P_k$ over the band's bins outside the fundamental's and the harmonics' lobes and a
  guard of $h$ more bins on each side, times the band's bins, divided by $B$; $\mathrm{SNR} = P_1/P_N$; the noise also
  as an rms level $10 \log_{10}(2 P_N)$ dBFS and as a mean density $10 \log_{10}(2 P_N/\Delta f_\mathrm{band})$ in
  dBFS/√Hz, a full-scale sine's power in 1 Hz as 0 dB (plan, Section 60);
- ENOB referred to full scale, $(\mathrm{SINAD}_\mathrm{FS} - 1.76)/6.02$ with
  $\mathrm{SINAD}_\mathrm{FS} = 10 \log_{10}(0.5/(P_\mathrm{band} - P_1))$, which equals the usual ENOB for a full-scale
  tone and refers a weaker tone's noise and distortion to full scale;
- the noise A-weighted, every bin's $P_k$ times the power gain of the A-weighting at its frequency (the analytic
  expression of IEC 61672-1, Annex E, with the pole frequencies 20.598997, 107.65265, 737.86223 and 12194.217 Hz,
  normalised to 1 at 1 kHz). The bins left out of the noise are scaled up by the weighting's share of the band rather
  than by their count, because they lie where the weighting is high; scaling by the count read 0.12 dB low for a
  1 kHz tone with white noise. The SNR against it weights the fundamental too;
- the dynamic range of AES17, measured with a tone at $-60$ dBFS: $10 \log_{10}(0.5/(P_\mathrm{band} - P_1))$, which
  is THD+N in dB plus 60 dB referred to full scale, unweighted and A-weighted; `null` unless the fundamental lies
  within 1 dB of $-60$ dBFS;
- the intermodulation of the two largest tones, or `null` when no second tone lies within 20 dB of the largest (a line
  at 2 to 5 times the largest tone's frequency is a harmonic, not a second tone). With $f_a < f_b$ the two tones, the
  method follows their ratio as in ARTA's automatic choice. Above 7, modulation distortion (SMPTE 60 Hz and 7 kHz,
  DIN 250 Hz and 8 kHz, AES17 41 Hz and 7993 Hz, 4:1): the sidebands $f_b \pm f_a$ and $f_b \pm 2 f_a$,
  $\mathrm{IMD} = \sqrt{\sum P_\mathrm{sidebands}/P_b}$, and $d_2$, $d_3$ the same over each order's two sidebands,
  as root-sum-squares (REW, Multi-Instrument and the R&S analysers; adding the two amplitudes instead reads 3 dB higher
  for equal sidebands). Below 2, difference-frequency distortion (CCIF, 19 and 20 kHz, 1:1):
  $d_2 = A(f_b - f_a)/(A_a + A_b)$ and $d_3 = (A(2f_a - f_b) + A(2f_b - f_a))/(A_a + A_b)$ with $A = \sqrt{2P}$, and
  IMD the root-sum-square of the three products over $\sqrt{P_a + P_b}$. In between, the power method: IMD over
  $P_a + P_b$ of the products of orders 2 and 3. A product whose lobe leaves the band or overlaps a tone's lobe is left
  out and listed with `dbc` `null`.

On the test nonlinearity $y = x + 10^{-3} x^2 + 10^{-3} x^3$ the SMPTE, DIN and CCIF figures equal their analytic
values within $10^{-11}$ %, the A-weighted noise lies 2.07 dB below the flat noise for white noise from 20 Hz to
20 kHz (2.05 dB from the weighting's noise bandwidth), and the dynamic range of a $-60$ dBFS tone with noise of rms
$10^{-4}$ reads within 0.05 dB of $10 \log_{10}(0.5/P_N)$, flat and A-weighted (`check_intermod_and_weighting` in
`frontend/checks/processing_checks.py`). The page shows the A-weighted noise and SNR always, the dynamic range only
for a tone near $-60$ dBFS, and the intermodulation rows only when a channel holds two tones.

**The window matters for noise.** On a tone of amplitude 0.5 (997 Hz) with harmonics of 0.005 and 0.0005 and white
noise of rms $10^{-4}$, averaged over 4 s with $n_\mathrm{fft} = 16384$, the THD reads 1.00497 % (1.00499 % expected)
and the THD+N 1.00533 % (1.00532 %). The noise is $-77.79$ dBFS in the band from 20 Hz to 20 kHz. With the 7-term
Blackman-Harris window the measured noise is 0.02 dB from that, and so is the SNR. With SciPy's flat top the noise
reads 0.48 dB high, and a guard of 20 bins still leaves 0.33 dB: its far sidelobes lie above a floor about 104 dB
below the tone, since its ends step (framework_plan.md, Section 63). The 4-term Blackman-Harris window needs the
guard of $h$ bins to come within 0.02 dB. Noise, SNR and THD+N next to a strong tone are therefore measured with a
window whose ends do not step, HFT144D (the default) or the 7-term window, and the levels of the lines, where a flat
top's flatness matters, with a flat top (`frontend/checks/processing_checks.py`).

### 18.1 The J-test reading

The Measurements panel reads Dunn's J-test (framework_plan.md, Sections 48.3 and 87) in each channel's averaged
spectrum while the user has it on. It is off by default, and it does not check that the J-test plays: the pattern may
come from the Generator page or from another source, so the page asks for it and warns, and the gateway reads what the
spectrum holds.

**Settings.** The main page's `measure` settings carry two more fields, sent with the others in
`{type: "measure", ...}` and kept in the state:

| Field | Values | Default | Meaning |
|---|---|---|---|
| `jtest` | 0, 16, 24 | 0 | Off, or the word length of the pattern, which sets the lines' expected levels; any other value leaves the setting as it was |
| `jtest_margin_db` | any finite number | 10 | How far, in dB, a line must stand above the floor beside it to count |

**The readout.** While `jtest` is 16 or 24, each channel's spectrum measurements carry `jtest` (`null` when the
spectrum holds no tone):

| Field | Meaning |
|---|---|
| `bits`, `margin_db` | The settings it was read with |
| `tone_hz`, `tone_dbfs` | The tone $f_t$: the largest line above DC's lobe, the power-weighted centre of its main lobe, and its level |
| `rate_hz` | $4 f_t$, the rate the pattern was played at, which the lines follow whatever the input's rate |
| `lines` | 16 objects for $k = 1, 3, 35, 37, \ldots, 61$: `k`; `freq_hz`, $k f_t/48$; `dbc`, the main lobe's power over the tone's, `null` where the lobe leaves the spectrum or lies within $2h$ bins of the tone's or another odd line's centre; `expected_dbc`, Eq. (187) less the tone's level; `floor_dbc`; `above`; `jitter_lo_s` and `jitter_hi_s`, the bounds of Eq. (326) of the plan in seconds peak to peak, `jitter_lo_s` `null` for a line within the floor |
| `jitter_s` | The largest `jitter_lo_s` over the lines above the floor, `null` when none is: the least jitter the lines prove |
| `bound_s` | The largest `jitter_hi_s` over the lines read: the most jitter the lines allow |

A line's power $M$ is read as the products of the intermodulation are (Section 18): the sum of $P_k$ over its main
lobe of $2h + 1$ bins divided by the window's noise bandwidth $B$ in bins. Its floor $F$ is the median $P_k$ of the
bins from the odd line $k - 2$ to $k + 2$ outside every odd line's and the tone's lobe and a guard of $h$ bins
($2h$ bins from each centre), times $(2h + 1)/B$: the power the floor puts in a line's lobe. The median reads up to
1.6 dB below the mean bin for a single FFT frame ($\ln 2$ for an exponential distribution) and approaches it as frames
are averaged. A line counts (`above`) when $M > 10^{\mathrm{margin}/10} F$. The band from `f_lo` to `f_hi` does not
limit the reading: the lines lie where the pattern puts them, up to the input's $f_s/2$.

**The page.** The settings box has the list J-test (Off, 16-bit pattern, 24-bit pattern) and, while it is on, Floor
margin (dB) and the button Set for the J-test, which sets the spectrum to 65 536 points or more, the 7-term
Blackman-Harris window and a linear average until stopped, as the spectrum's own lists would. The box's summary adds
", J-test 24 bit". A line under the source line, in a room of four lines whatever it says (index.css), asks in the
caution colour for the pattern until a source plays the preset ("Load the J-test pattern to use this reading:
Generator page, arbitrary waveform, preset J-test, 24 bit; or play it from another source."); then it names the source
and, in the caution colour, what keeps the words from the converter unchanged: a reading set for the other word
length, a shared output, an output with shorter words. The spectrum table adds the rows J-test tone (Hz), J-test
jitter, at least (ps) (`jitter_s`, or "<" and `bound_s` when no line counts), J-test lines above the floor, and one row
per line, J-test line k = 1 (dBc) to k = 61, each with its frequency, expected level and floor in its tooltip. On the
spectrum (`drawJtestMarks`, after the traces, not over the octave bands) a triangle 8 px wide and 7 px high in each
shown channel's colour marks every line, its tip at `tone_dbfs + expected_dbc` in the trace's own units and shift:
filled when the line is `above`, open otherwise; a level outside the levels shown holds its triangle at that edge of
the plot, so that the 24-bit lines expected near $-175$ dBFS show on the bottom edge. The marks follow each readout
and go when the J-test is turned off. The
Measurements CSV (Save CSV) has the same rows, the jitter in seconds, and the two settings in its `band` line.

**Checks.** `gateway/checks/main_check.cpp` (`check_jtest`) runs the presets `jtest16` and `jtest24` at 48 kHz through
the gateway's own spectrum (65 536 points, the 7-term Blackman-Harris window): every line within $10^{-6}$ dB of
Eq. (187) and the lower bounds 0 without noise; white noise at 120 dB below a full-scale sine puts line 47's floor
within 0.05 dB of $(2h + 1)\,\sigma^2/(N/2)$ and leaves lines 35 to 61 within it, with no jitter claimed; a timing
jitter of 168 ps peak to peak at 750 Hz is held between the bounds of lines 45 and 51, and the summary reads 167.9 ps.
`frontend/checks/page_logic_check.js` checks the messages sent, the four messages, the rows and the marks (2 filled
and 14 open for a readout with two lines above the floor, the tip of line 47 at its level; none with the J-test
off). The protocol for taking the J-test of a converter is `jtest_protocol.md`.

## 19. The meters

A meter tells how large a signal is over time rather than over the span of one trace: the true rms value of every
sample, the sound level with its frequency and time weighting, the equivalent level over minutes, and the largest
values since a reset. The waveform measurements of Section 18 cover only the frames of the trace on view, so they are
not meters. This section gives the interfaces of the meters, which the engine computes on every frame of every input
channel; the design, the comparison with the other places they could run and the checks are in the framework plan's
meters section. Built: the engine core's part (`engine/src/meters.h`, `meters.cpp` and the live processor), codes 80
and 81, the gateway's forwarding and the Meters page at `/meters`.

### 19.1 What the engine computes

For each channel the engine sums over an update interval of $N = \mathrm{round}(f_s T)$ frames, where $f_s$ is the
capture stream's sample rate and $T$ the interval set by code 80 (0.1 s at start-up). With $x_i$ the interval's
samples in full-scale units (FS):

| Quantity | Definition |
|---|---|
| rms | $\sqrt{\frac{1}{N}\sum_i x_i^2}$, the true rms value |
| mean | $\bar{x} = \frac{1}{N}\sum_i x_i$ |
| ac rms | $\sqrt{\frac{1}{N}\sum_i x_i^2 - \bar{x}^2}$, the rms value without the mean |
| peak | $\max_i \lvert x_i \rvert$ |
| maximum, minimum, peak to peak | $\max_i x_i$, $\min_i x_i$ and their difference |
| crest factor | peak over rms, 0 when the rms value is 0 |

The sound levels run on every sample, independently of the interval. The signal is weighted in frequency ($x_w = x$
for the weighting Z, or the A or C filter below), squared and smoothed by an exponential time weighting with time
constant $\tau$:

$$
\overline{x_w^2}[n] = \overline{x_w^2}[n-1] + k\left(x_w[n]^2 - \overline{x_w^2}[n-1]\right), \qquad k = 1 - e^{-1/(f_s \tau)},
$$

with $\tau = 0.125$ s for Fast and 1 s for Slow. A level is $L = 10 \log_{10}\left(2\,\overline{x_w^2}\right)$ in dB
relative to full scale, so that a full-scale sine reads 0 dB, as the rms level of Section 18 does (the dBFS of AES17).
The equivalent continuous level since the last reset is
$L_\mathrm{eq} = 10 \log_{10}\left(\frac{2}{M} \sum_{n=1}^{M} x_w[n]^2\right)$ over the $M$ frames since the reset; the
largest Fast level since the reset is the level of the largest Fast mean square reached. The holds keep the largest
magnitude, the largest sample and the smallest sample since the reset. The level of a mean square of exactly zero is
$-999$ in the result.

The A and C weightings are the analytic curves of IEC 61672-1, Annex E, with the pole frequencies 20.598997,
107.65265, 737.86223 and 12194.217 Hz, built as cascades of biquad sections: the poles below 1 kHz by the bilinear
transform, the double pole at 12194.217 Hz by the bilinear transform prewarped to its own frequency, the zeros at 0 Hz
at $z = 1$ and those at infinite frequency at $z = -1$, and the gain normalised to 1 at 1 kHz. Their deviation from
the analytic curves depends on the sample rate only above a few kilohertz and is the same for A and C within 0.01 dB:

| Sample rate | Largest deviation up to 12.5 kHz | At 16 kHz | At 20 kHz |
|---|---|---|---|
| 44.1 kHz | +0.85 dB (near 8.4 kHz) | $-4.17$ dB | $-19.33$ dB |
| 48 kHz | +0.70 dB (near 8.3 kHz) | $-3.04$ dB | $-11.75$ dB |
| 96 kHz | +0.16 dB (near 8.0 kHz) | $-0.48$ dB | $-1.36$ dB |

Whether these lie within the tolerance limits of a class 1 or class 2 sound level meter has not been checked against
the standard's table. The levels and amplitudes stay in full-scale units in the engine: a calibration of a channel
(in volts or pascals) later adds one offset to every level of that channel and multiplies every amplitude by one
factor, in the gateway or the page, and changes nothing here. A break in the capture stream (a session start) marks
the interval that holds it; the filters and the averages run on across it.

### 19.2 The meters slot

The results mapping (Section 10) has a sixth slot, `meters` (slot 5), of kind 6, with `max_channels` equal to the
stream's channels and `max_points` 48 (32 before layout version 3). A result holds one row of 48 float32 values per
channel: `points` is 48,
`first_index` and `end_index` are the capture indices of the interval, `sample_rate` is the stream's rate and `dx` the
interval asked for, in seconds. The engine publishes one result at the end of each interval while the meters are on.

| Column | Content |
|---|---|
| 0 | Flags: bit 0 valid, bit 1 the interval held a break in the data, bit 2 a sample reached full scale (magnitude 1) |
| 1 to 8 | rms, mean, ac rms, peak, maximum, minimum, peak to peak (FS), crest factor |
| 9 to 14 | $L_\mathrm{ZF}$, $L_\mathrm{ZS}$, $L_\mathrm{AF}$, $L_\mathrm{AS}$, $L_\mathrm{CF}$, $L_\mathrm{CS}$ at the end of the interval (dB re a full-scale sine) |
| 15 to 17 | $L_\mathrm{Zeq}$, $L_\mathrm{Aeq}$, $L_\mathrm{Ceq}$ since the reset |
| 18 to 20 | $L_\mathrm{ZFmax}$, $L_\mathrm{AFmax}$, $L_\mathrm{CFmax}$, the largest Fast levels since the reset |
| 21 to 23 | Peak hold, maximum hold, minimum hold since the reset (FS) |
| 24 | Time integrated since the reset (s) |
| 25 | Length of this interval (s) |
| 26 to 35 | The harmonic readings of Section 26.6 (from layout version 3; zero while they are off) |
| 36 to 47 | Zero, room for later columns |

The symbols follow IEC 61672-1: $L$, then the frequency weighting (A, C or Z), then the time weighting (F for Fast,
S for Slow), with "eq" for the equivalent level and "max" for the largest. `frontend/scm_client/meters.py` decodes a
result into the message of Section 8.

### 19.3 Commands

These codes extend the table of Section 5. The engine fails both with "no meters" while it has no live processor.

| Code | Name | Target | Arguments | Results | Effect |
|---|---|---|---|---|---|
| 80 | `METERS_SET` | none | `args[0]` the interval (s); 0 or less switches the meters off; between 0 and 0.001 it is taken as 0.1 | `results[0]` the interval in force (s; 0 when off), `results[1]` its length in frames | Sets the interval and starts the current one again; Leq, the largest levels and the holds go on. Switching the meters on from off starts the bank afresh, as an open of the input does: Leq, the largest levels, the holds, the time weightings and the weighting filters from nothing, and the harmonic readings as code 82 left them, their reference handed over again. The engine executable keeps the interval for an input it opens again |
| 81 | `METERS_RESET` | none | none | none | Starts Leq, the largest Fast levels and the holds again |
| 82 | `METERS_HARMONICS` | none | as in Section 26.6 | as in Section 26.6 | Switches the meters' harmonic readings on or off (Section 26.6) |

The bank is on only while a page uses it. While the meters are on, the engine runs the A and C filters and the two time
weightings on every sample of every channel, whether or not anyone reads the results: 5.5 % of the engine's time,
measured on a mini PC at default settings with only the main page open. The gateway therefore switches the bank off with
code 80 and 0 while no page shows the meters view (Section 8, `views`) and the trend's log is not being saved with a
trace the meters feed (Section 19.5), and on again with the page's interval when one does or saving needs it; it sends code 80 again for each new results mapping (a new engine, or the input opened again, for which the engine
keeps the bank as it was). The interval a page set and the harmonic setting stay the gateway's meanwhile, so the state's
`meters_interval` and `meters_harmonics` keep them; with the bank off the harmonic readings are off too (code 82 with
0), and they are switched on again after the bank, since the engine refuses code 82 while the meters are off. A page's
`interval_s` while no page shows the meters is kept as the setting and sent as code 80 with 0. Nothing else in the
gateway reads the meters slot to compute with: the recorder, the Calibration page and the sweeps do not use it. The
Files page's `meters` trace and the snapshot take the newest interval in the slot, which, while the bank is off, is the
one published before it went off, its `first_index` and `end_index` telling when it was measured.

A page that asks for the meters gets fresh ones. The bank restarts from nothing, and the gateway sends the pages no
interval the slot held before the command that switched it on, so the first meters message comes one interval after the
bank is on, holds no break, and gives Leq and the holds over the time since then. The bank comes on when the page sends
its interval, as the Meters page does on connecting, or else at the gateway's next check, within a quarter of a second
of the page's `views` message. The time-weighted levels rise from no signal as after an open of the input: at the end of
the first interval of length $T$ a steady level reads $10 \log_{10}\left(1 - e^{-T/\tau}\right)$ dB from its value,
$-2.6$ dB for Fast and $-10.2$ dB for Slow at $T = 0.1$ s, and lies within 0.1 dB of it after 0.5 s (Fast) and 4 s
(Slow). The Meters page's trend keeps its own history in the page, so a page that stays open keeps its traces across a
pause of another page's.

Checks: `meters_checks` (engine diagnostics) feeds a bank a loud tone, pauses it and starts it afresh on a quiet one,
whose first interval holds no break and the quiet tone's Leq, peak hold and rising time weightings, where a bank kept
across the pause still reads near the loud tone's Slow level; `meters_check` (gateway) follows codes 80 and 82 and the
meters messages to the pages as pages show the meters or not, through a stand-in for the engine and a meters slot of
its own.

### 19.4 The Meters page

The page `frontend/web/meters.html` with `meters.js`, served at `/meters` and linked from the shared header, shows
the readings as small panels in a grid, in the manner of the numerical panels of laboratory instrument software. Each
panel shows one reading of one channel in a large number with its unit, and optionally a line of its recent history
(the newest 300 values, the newest at the right). The user adds a panel by channel and reading from the toolbar,
closes it with its close button, sets it with its gear button (channel, unit, the weighting and time weighting of a
sound level, the number of digits, the history line) and moves it by dragging. The layout and the interval are kept
in the browser's local storage under `scm.meters.v1`; "Default panels" restores the four default panels (rms, $L_\mathrm{AF}$,
peak to peak and peak frequency of channel 1), and "Reset Leq and holds" sends code 81. The toolbar also holds the
pages' common Snapshot button (`save.js`, Section 8.2), which keeps every result the gateway has, the meters
included, and a Save CSV link to `/api/trace/meters.csv`, the newest interval as a table with a row per quantity
and a column per input channel. With Harmonics ticked in the toolbar, a table under it shows each channel's
harmonic readings of Section 26.6, and the CSV holds their rows. The peak frequency and the frequency from crossings
come from the gateway's readout (Section 18), whose band the main page's `measure` message sets (`f_lo`, `f_hi`): the
Meters page has no band of its own, so a room's hum below a tone is its peak unless the main page's band starts above
it.

| Reading | Source | Units offered |
|---|---|---|
| RMS, AC RMS | The engine's meters | dBFS, $20 \log_{10}(\sqrt{2}\,x_\mathrm{rms})$; FS |
| DC (mean), maximum, minimum, peak to peak | The engine's meters | FS |
| Peak, peak hold | The engine's meters | FS; dBFS, $20 \log_{10}(\mathrm{peak})$ |
| Crest factor | The engine's meters | ratio; dB |
| Sound level: A, C or Z with Fast, Slow, Leq or Max (Fast) | The engine's meters | dBFS (dB re a full-scale sine) |
| Peak frequency, THD, THD+N, SNR | The gateway's spectrum measurements in `readout` (Section 18) | Hz, also samples, s and RPM (Section 19.6); %; %; dB |
| Frequency from crossings | The gateway's waveform measurements in `readout` (Section 18) | Hz; samples, s, RPM (Section 19.6) |
| Note | The Peak frequency or the frequency from crossings, as the panel's Source says, gated by the spectrum's fundamental level (Section 19.6) | Note (the MIDI number); Cents |
| THD (fit), 2nd to 5th harmonic (fit), Fundamental (fit), Fundamental phase (fit) | The engine's harmonic fit in the meters message's `harmonics` (Section 26.6), with the Harmonics setting's tone and window | THD %, dB; harmonics dBc; the fundamental dBFS (dB re a full-scale sine); its phase ° |

The readings from `readout` follow the main page's spectrum and scope: the measurement band, the averaging and the
trace span set there, and they stop when the main page stops its traces. A panel title uses the standard's symbols
for a sound level ("Ch 1 · LAF") and spells the reading out in its tooltip. Checks: `frontend/checks/meters_page_check.js`
runs the script in Node against a stand-in document; `meters_page_render_check.py` runs the page in a headless Edge
against the engine and the gateway.

The bottom of the page holds a trend plot in a folding box: chosen readings as traces against time. A trace is added
from the box's own controls (channel, reading, the weighting and time weighting of a sound level, unit) or with a
panel's "Add to trend" button, and removed with the "×" beside its name, titled "Remove <trace>"; a panel is removed
with the "×" in its head and set with the Settings glyph (U+E713, titled "Settings") beside it. The plot takes at most
six traces, in the six colours of Section 9 (`--ch1` to `--ch4`, `--cross` and `--marker`), on at most two vertical
axes, one per unit, the first unit's on the left; it refuses a trace that would need a third unit, a seventh trace, or
one already plotted, and says why in the plot's heading, left of its zoom buttons. Each trace keeps the values of the
last hour, stamped with the browser's clock when their message arrived: the engine's readings once per meters message,
those from `readout` five times a second, whether or not the main page's traces have moved on. The plot shows the last
30 s, 1 min, 5 min, 15 min or 1 h; where several values fall in one pixel column it draws their lowest and highest, and
a missing value leaves a gap. Clear empties the plot's values, after asking; Save CSV downloads the gateway's log of the
trend's traces (Section 19.5), one row per value in time order (`time_utc`, `seconds` from the first value, the trace in
words, `value`, `unit`), or, from a gateway without the log, writes the hour the page holds as a file from the browser.
The traces and the span are kept with the panels in local storage, the values are not. With nothing stored, the plot
shows the rms value and $L_\mathrm{AF}$ of channel 1.

A reading from `readout` without a value shows "-" with the reason as its number's title (connecting, the gateway not
reachable, no measurement yet or none since a time, no spectrum or trace or channel in the main page's measurements, a
band with too few bins or no signal, or the reading missing). A fit reading without a value says why as well: an
engine without harmonic readings, the fit off in the engine, no reading while the tone is off or changing, or the
harmonic not read (at or above $0.49 f_s$, or no signal). The stale note counts from the page's first connection.
The Units choice has its information icon.

Reset Leq and holds and its icon form one group; the Units list is 11 em wide, its longest option, "Pascals (dB SPL,
Pa)", with the list's arrow and padding in a font up to 6 % wider. Under the toolbar a status strip of two lines of
three fixed cells holds the time Leq and Max (Fast) have run ("Leq and Max (Fast) over 12.3 s", or "no data since …" in
the error colour), "a break in the data" (caution colour, held 5 s), the units warning, the interval or reset refusal,
the harmonics refusal, and the Snapshot reply; each is cut, with its text as title. The input's clipping is the header's
badge. A panel's "held" has its own slot in its head; its number's size follows the panel's width (a container query),
up to 32 px. The harmonics table keeps its header and a row per channel, with any message in the channel's row, and its
columns read "2nd (dBc)" to "5th (dBc)". The trend keeps room for two rows of chips; a trace without an axis keeps its
chip in the disabled colour, the reason in its title. A sound level's lists are labelled Weighting and Time; Save CSV
says nothing on success; the plot's margins hold its tick labels.

### 19.5 The trend's log kept by the gateway

The gateway program logs the Meters trend's traces to disk for Save CSV (framework_plan.md, Section 55;
`gateway/src/meters_log.h`); the check programs leave it off. Each Meters page sends `{type: "meters", log_traces}`
when it connects and whenever its traces change; the gateway logs the union of the traces of the pages open, and a
closed page's traces leave it. Each meters message and each readout the gateway builds gives every trace it feeds a
value, by the page's rules (an rms in dBFS as $20\log_{10}(\sqrt 2\, x)$, a peak as $20\log_{10} x$, the crest
factor in dB as $20\log_{10} x$, a fit reading as the meters message's `harmonics` gives it, `thd_db` or `thd_pct` for
THD (fit) by its unit and `hd_dbc` for the harmonics, a Note and a frequency in samples, s or RPM as Section 19.6
gives them, none where the message has none or the fit has no reading),
stamped with the gateway's clock in UTC. While saving a trace that takes a fit reading, the gateway keeps the engine's
harmonic fit on (Section 26.6). While
saving (`recording`), the last page with trend traces that closes leaves its traces in the log, held until a page sends
`log_traces` again or saving stops, and the gateway keeps the bank on (Section 19.3) and builds the readout for them
with or without a page; with saving off the bank follows the pages and a closed page's traces leave the log
(framework_plan.md, Section 56.4). The readout the log takes is made of the engine's newest scope and spectrum: the
pages' readout while a page is open and plots run, and otherwise, with no page or under Hold plots, which the log
ignores, a readout of copies the gateway reads from the engine for the log alone (framework_plan.md, Section 131). The
values go to segment
files `seg-N.mlg` in a folder `meters_log` of the data folder, 24-byte records (time, value in full-scale terms,
trace), for a length of 10 s to 1000 h, 10 h at the start (`log_s`), whole segments older than it deleted; a new data
folder, `log_clear` and an earlier run's files start it again. The state carries `meters_log`: `seconds`, `kept`
(the values within the length; the oldest segment counted by its span), `bytes` on disk, `traces` logged now and
`error` (why it is not being written, or empty; with an error also `error_time`, the time of the first value not
written, framework_plan.md, Section 138) and `recording`. Nothing is written until a page sends
`log_record` true (Start saving; off when the gateway starts, framework_plan.md, Section 56); Stop saving keeps the
files for Save CSV, and Start saving again continues them, with a gap in the times. While the log holds nothing, the
page's Save CSV writes the hour the page holds.

`GET /api/trace/meters_log.csv` streams the log in the page's columns: `time_utc` (ISO 8601 with milliseconds),
`seconds` (from the first value, three decimals), the trace's title in quotes, `value` (as JavaScript writes a
number) and `unit`, in full-scale terms; a Note's, Cents' and RPM's unit is the one the page sends (Section 19.6),
quoted when it holds a comma. With `system`, the page's system of physical units (`dbv`, `dbu` or `spl`; any other
value, or none, gives full scale), each value is converted by the pages' rules (Section 22.6) with the calibration in
force when it was logged, which the gateway records with the values (the calibration's name, each input's factor $K$
and full-scale level $L_\mathrm{FS}$, the input volume's warning), and three more columns follow: `value_fs`,
`unit_fs` and `calibration`, that calibration as the pages describe one (framework_plan.md, Section 138). It
answers 404 while the log holds nothing or cannot be written. After a write error the gateway's console says so once,
with the folder and the reason, and the page's Save CSV, which then writes the page's own hour, says so on the
trend's line and in a header line `# log_error:` of its file, after the time lines (Section 138). The Files page
lists the log as "Trend log" (no
conversions). The page's trend plot keeps its own hour: Save CSV and Clear CSV act on the gateway's log, the trend's
Clear on the plot, and the hover texts of all three say that the two are separate buffers. Clear CSV asks first and
sends `log_clear`; the entry "Kept by the gateway (h)", right of Clear CSV, sends `log_s` in seconds from hours, 0.01
to 1000.

### 19.6 The Note reading and the frequency's periodicity, period and RPM

The Meters page names a frequency on the chromatic scale, and gives its two frequency readings in three more units
(framework_plan.md, Sections 93.9 and 93.10). None of it shows at first: a Note panel is added from the list of
readings, and Hz stays the frequencies' first unit.

**The Note reading.** A Note panel or trace converts its channel's Peak frequency (`source` `peak`, the spectrum's
`f1_hz`) or its frequency from crossings (`crossings`, the waveform's `freq_hz`), as the panel's Source says, against
its reference A4 in Hz (`ref`, 440 for a new panel, any positive value):

$$
n = 12 \log_2 \frac{f}{f_\mathrm{ref}}, \qquad N = \lfloor n + 1/2 \rfloor, \qquad c = 100\,(n - N), \qquad
m = 69 + N, \qquad f_N = f_\mathrm{ref}\,2^{N/12},
$$

with $n$ the semitones from A4, $N$ the nearest semitone, $c$ the cents from it ($-50 \le c < 50$, so that a tone
exactly 50 cents above a note names the note above), $m$ the MIDI number and $f_N$ the note's own frequency. The note
is the name of $m \bmod 12$ among C, C♯, D, D♯, E, F, F♯, G, G♯, A, A♯ and B, counted from C, and its octave is
$\lfloor m/12 \rfloor - 1$; $m$ continues past 127 and below 0 by the same rule. While the spectrum's fundamental
level on the channel (`level_dbfs`) is below the panel's gate (`gate`, in dBFS, $-60$ for a new panel), or is not
given, the reading has no value.

The whole number kept for a note is its MIDI number. At A4 = 440 Hz the mapping gives, for example:

| MIDI number $m$ | Note | Frequency (Hz) |
|---|---|---|
| 0 | C−1 | 8.176 |
| 21 | A0, the piano's lowest key | 27.500 |
| 40 | E2, the guitar's lowest string | 82.407 |
| 60 | C4, middle C | 261.626 |
| 69 | A4 | 440.000 |
| 70 | A♯4 | 466.164 |
| 108 | C8, the piano's highest key | 4186.009 |
| 127 | G9, the end of the MIDI range | 12 543.854 |
| 135 | D♯10, near 20 kHz | 19 912.127 |

The unit Note keeps $m$, the unit Cents keeps $c$, and the panel shows the same with either: the note in large type,
its sharp as the music sign and its octave as a subscript (the CSS class `meter-note`), and on its right three lines,
$f_N$ with 2 decimals, $c$ with the panel's Digits and, smaller, $f - f_N$ in Hz with 2 decimals, each number in a box
of fixed width and the units in a column after them; the two offsets read `Δ=` before their box and `+` when they show
more than zero. Its settings hold Source, A4 (Hz) and Gate (dBFS). The trend
labels a Note axis's whole-number ticks with the note names. The panel's title reads "Ch 1 · Note", or
"Ch 1 · Note (crossings)"; its tooltip and the trace's title in a CSV add the source, the reference and the gate
("Channel 1: note of the peak frequency, A4 = 440 Hz, gate -60 dBFS").

**Periodicity, period and RPM.** The Peak frequency and the frequency from crossings also read in `samples`, the
periodicity $f_s/f$, with $f_s$ the readout's `rate` (Section 18); in `s`, the period $1/f$, with an SI prefix; and in
`RPM`, $60 f/k$. The events per revolution $k$ follow from the panel's Machine (`kind`) and its count (`count`, a
whole number from 1): $k$ is the count for Events per revolution (`events`) and for a Two-stroke engine (`two`, the
count being its cylinders), and half the count for a Four-stroke engine (`four`). Machine and the count, labelled
Events or Cylinders, show while the unit is RPM. A value typed that is no number, an A4 at or below 0, and a count
that is not a whole number from 1 are refused, and the field shows the value kept again.

**Kept and sent.** A panel keeps `source`, `ref` and `gate` (a Note) or `kind` and `count` (a frequency) in the
layout (Section 19.4). A trace keeps them too, and its log key adds them: `note|<ch>|<unit>|<source>|<ref>|<gate>` and
`<reading>|<ch>|RPM|<kind>|<count>`. The page's `log_traces` entries carry them and `csv_unit`, the unit as the CSV
names it: `MIDI (A4=440 Hz)`, `cents (A4=440 Hz)`, and RPM with its machine, `RPM (four-stroke, 4 cylinders)`,
`RPM (two-stroke, 1 cylinder)` or `RPM (2 events per revolution)`; samples and s keep their own. A CSV field holding a
comma is quoted, its quotes doubled, in the page's file and the gateway's alike. The gateway's log computes the same
values from each readout (`meters_log.cpp`, `note_value` and `frequency_in`). A trace added from the trend's own list
takes the defaults, the Peak frequency, A4 440 Hz, a gate of $-60$ dBFS and one event per revolution; "Add to trend"
in a panel's settings takes the panel's.

**Checks.** `frontend/checks/meters_page_check.js` ("the Note reading and the samples, s and RPM units") and
`gateway/checks/meters_log_check.cpp` (the same values from readouts, and the CSV's unit column); the readout's `rate`
in `gateway/checks/data/main_gateway.json`.

## 20. The input filter

A high-pass and a low-pass that the engine applies in software to the input ahead of the measurements, set on a page of
their own. The reasons and the design are in `framework_plan.md`, Section 27. The gateway designs every filter with
SciPy (`frontend/scm_client/input_filter.py`) and loads it into the engine as second-order sections in 64-bit float; the
engine checks that they are finite and stable and runs them (`engine/src/input_filter.h`). The lock-in, its PLL, the
fast demodulators and the controller always read the unfiltered input.

### 20.1 Commands

These codes extend the table of Section 5. The target is the capture stream slot, as for codes 30 to 38. A filter is
staged section by section, and imported taps eight at a time (code 98, Section 32.3), under a load number, then
applied.

| Code | Name | Target | Arguments | Results | Effect |
|---|---|---|---|---|---|
| 90 | `FILTER_LOAD` | capture stream slot | `args[0]` to `args[4]`: $b_0, b_1, b_2, a_1, a_2$ of one section ($a_0 = 1$); `iargs[0]`: the section's number, 0 to 15; `iargs[1]`: the load number | `results[0]`: sections staged under this load number | Stages one section. A new load number starts the staging afresh |
| 91 | `FILTER_APPLY` | capture stream slot | `args[0]`: the sample rate the sections were designed for (Hz); `args[1]`: the Gaussian FIR's width in samples, 0 for none; `args[2]`: the number of taps staged by code 98, a whole number from 0 to 255, 0 for none (with taps, `args[1]` is 0); `iargs[0]`: the number of sections, 0 to 16, numbered from 0; `iargs[1]`: their load number; `iargs[2]`: channel mask (bit $k$ for channel $k$; 0 for every channel); `iargs[3]`: how many of the last sections form the parallel group | `results[0]`: the change's generation; `results[1]`: the input index at which it started ($-1$ if the input took no packet within 0.3 s; it starts at the next one); `results[2]`: its settling time (s); `results[3]`: the largest pole modulus | The staged sections become the filter of the channels named: the first ones chained, the parallel group summed after them, then the FIR: the taps staged by code 98, of any shape, or the Gaussian the engine makes from its width ($e^{-k^2/2\sigma^2}$ for $\lvert k\rvert \le \lceil 4\sigma \rceil$, at most 255 taps, normalised to a sum of 1). The capture thread takes them at its next packet, starting from the steady state of the first frame. Refused (`result_code` 3, the reason in `reply`) for another sample rate, a section not staged under the load number, a section not finite or not stable, a FIR of more than 255 taps, a taps' count that is not a whole number from 0 to 255 ("tap count out of range"), a width and taps together ("a Gaussian width and taps"), a tap not staged under the load number ("taps not all staged"), a tap that is not finite; `result_code` 6 if the previous change was not taken within 0.2 s |
| 92 | `FILTER_OFF` | capture stream slot | `iargs[2]`: channel mask (0: every channel) | as for 91 | No filter on those channels: from the change on, the filtered stream copies their frames |
| 98 | `FILTER_TAPS` | capture stream slot | `args[0]` to `args[7]`: eight taps; `iargs[0]`: the first's index, 0 to 254; `iargs[1]`: the load number | `results[0]`: taps staged under this load number | Stages eight taps for code 91, those past index 254 ignored; a new load number starts the staging afresh, as code 90's does (Section 32.3). Refused ("tap number out of range") for a first index outside 0 to 254 |

After a reopen of the input at the same sample rate the engine applies the filter again by itself; at another rate it
switches it off and sets flag bit 2 in the filter slot, and the gateway designs it again for the new rate and loads
it.

### 20.2 The filtered stream

The engine creates the filtered stream mapping with each capture stream, under the capture stream's name with `-str-`
replaced by `-flt-` (`Local\scm-flt-<pid>-<start>-<generation>`), with the layout of Section 2: the capture stream's
`generation`, `sample_rate`, `channels` and ring capacity, and interleaved 32-bit float samples. Filtered frame $n$ is
capture frame $n$ after the filter, so the indices, the offset $\Delta$ between output and input and every result's
`first_index` mean the same in both. The capture thread writes each packet's filtered frames right after the raw ones.
The block records copy the capture stream's and add the flag `BLK_FILTER_BREAK` (bit 9, a break for every reader,
Table 6 of the plan) on the first record of each change and on the first record at or after the change's settled index,
where the slowest pole has decayed by 80 dB. At a break of the capture stream (a gap, a new session, a discontinuity,
silence) the filter starts again from the steady state of the next frame; the zeros of a gap are copied as zeros.
Without a filter on a channel its frames are copied unchanged, so the filtered stream is always complete. A packet that
does not fit the filtered ring, while a lossless reader holds it, is refused like one that does not fit the capture
ring. Readers use the same reader as for a capture stream, and the recorder records it on request (Section 20.5).

### 20.3 The filter slot

The results mapping (Section 10) has a seventh slot, `filter` (slot 6), of kind 7. Like the lock-in's (Section 16.3),
its values are 64-bit floats, `points` counting them per row and `max_points` counting 32-bit units (178);
`max_channels` is the stream's channel count. Bytes 160 to 223 of its buffer header hold the filtered stream's mapping
name. `first_index` is the input index of the latest change, `end_index` where it settled (0 before), `sample_rate` the
stream's rate. The engine publishes a result after every accepted code 91 or 92, after a reopen, and when the capture
thread reports a change started or settled. Each channel's row of 89 values:

| Columns | Content |
|---|---|
| 0 | Flags: bit 0 a filter is set, bit 1 the latest change has settled, bit 2 the filter was set for another sample rate and is off |
| 1 | Sections, the parallel group included |
| 2 | FIR taps |
| 3 | The FIR's width in samples |
| 4, 5 | Input index at which the latest change started, and at which it settled ($-1$ before) |
| 6 | Generation of the change that set this channel |
| 7 | Settling time of that change (s) |
| 8 | How many of the last sections form the parallel group |
| 9 to 88 | 16 rows of $b_0, b_1, b_2, a_1, a_2$, unused rows 0 |

### 20.4 Marks in the other results, and the FRA

A scope, spectrum or meters result computed from the filtered input while a filter is set has bit 7 of its `flags` set
(`RESF_FILTERED`). The engine writes the event `EV_FILTER_CHANGE` (19) at each change: `index` where it started, `arg0`
its generation, `arg1` the frames until it has settled, so that a recording carries what the readers saw. The FRA reads
the filtered stream when bit 16 of `iargs[1]` of code 70 or 73 is set; its result then has `RESF_FILTERED` set. The
gateway divides such a result by the filter's known response: $H_1$ and $H_2$ by
$H_\mathrm{response}/H_\mathrm{reference}$ ($H_\mathrm{reference} = 1$ against the generator), the levels of the second
to fourth harmonics relative to the fundamental by $\lvert H(f)\rvert/\lvert H(kf)\rvert$, and the THD row follows from
the corrected second to fourth harmonics, with the fifth, which the result does not keep apart, as measured (the same
after the calibration's equaliser, Section 22.2). For a result normalized at 1 kHz the correction is divided by its
magnitude at 1 kHz, so that the 1 kHz point stays at 0 dB, and the phase is the corrected one (framework_plan.md,
Section 115). For the swept methods the impulse is kept as measured, through the filter, and each gated response is
divided by $H_\mathrm{response}/H_\mathrm{reference}$ as the filter was set for that measurement.
`frontend/checks/fra_filtered_check.py` checks the three.

### 20.5 The gateway and the pages

**Page to gateway**: a message of type `filter` with `action` `preview`, `apply` or `off`, the fields `highpass` and
`lowpass` (each `on`, `type`, `order`, `corner_hz`; types `butterworth`, `bessel`, `bessel_step` (low-pass only) and
`gaussian` (low-pass only)), `imported` (`on` and coefficients designed elsewhere, Section 32.3), `channels` (a list of
input channels, or absent for every channel) and `time` (false leaves out the time responses). Before a preview or Apply, the Filters page checks the corner of each side that is on
(empty, below 0.1 Hz, above 0.45 times the sample rate), sends nothing and names it on the reply line ("High-pass
corner: 0.1 Hz to 21600 Hz"). A preview is designed by the gateway alone and answered to that page; while one is
computed, a newer request from the same page replaces the waiting one. `apply` designs and loads the filter (codes 90,
98 and 91), `off` sends code 92. The FRA page's start message has `filtered` (true: measure on the filtered input).

**Gateway to page**: the state message's field `filter`: `active`, `summary`, `channels` (per channel `summary` and
`cfg`), `fs` (the rate of the applied design), `message` (the last reply), `level` (`ok` when every channel loaded,
"applied: …" or "no filter"; `error` when a channel's filter could not be designed or loaded, also in a reload at a new
rate; the Filters page colours its reply by it), `engine` (per channel, from the filter slot: `set`, `settled`,
`other_rate`, `start`, `settled_index`, `settle_s`, `sections`, `parallel`, `taps`), `mapping` (the filtered stream's
name), `fra_filtered`, `types`, `side_types`, `presets`, `preset_settings` and `limits`. And the message `filter_view`,
to the page that asked or, after an apply or off, to every page that shows the `filter` view: `fs`, `channel`, `applied`
and `preview`, each with `cfg`, `summary`, (preview) `problems` and `plots`: `f`, `mag_db`, `phase_deg` (unwrapped,
within $\pm 180°$ at the passband reference `f_ref`), `group_delay_s`, `enbw_hz`, `settle_s`, `gain_at_corner_db`,
`impulse_t_s` and `impulse_per_s` ($h[n] f_s$), `step_t_s` and `step`, `time_frames`, and for a low-pass
`lowpass_overshoot_pct` and `lowpass_rise_s` (of the low-pass alone). The FRA result message has `filtered`.

**The pages**: `/filters` is `frontend/web/filters.html` and `filters.js`, with the shared header (Section 8.3), whose
links now include it. The main page's Input panel has a button Filters… that opens it in the window named `scm-filters`,
and a line with the filter in force; the scope, spectrum and spectrogram show "filtered" in their heads while a filter
is set. The lock-in page states that the lock-in reads the unfiltered input. The Record panel offers the filtered input
(`--streams filtered`, `filtered,output`, `input,filtered` of `record.py`) while an input filter is on
(`filter.active`), and the one the settings hold while it is chosen (Section 9.1). The Filters page's line of the filter
in force reads "Applied: …" (the `summary`) while the same filter is edited for every channel, and "Input n: …" (that
channel's `summary`, or "no filter") while one channel is chosen; the group delay's unit reads "s, log scale"; the
Impulse and Step plots' captions sit behind information icons. The engine's line is one line: empty while the filter
runs as applied, "Settling after the last change.", and a filter set for another rate in the caution colour. The
readouts are a table of six rows (Noise bandwidth, Settles (80 dB), At the high-pass corner, At the low-pass corner,
Low-pass overshoot, Low-pass rise, 10 to 90 %) with a column for the applied filter and one for the filter being edited,
each heading titled with its summary: Hz with 1 decimal, ms with 3, dB with 2, % with 2, "-" for none; the edited
filter's problem on two reserved lines under it. The cursor's readout is in the heading of the plot under the pointer:
Hz with 1 decimal, then "applied" and "being edited" with dB, degrees and ms in boxes. The Preset list offers the
gateway's `presets` by short labels ("AC coupling, 1 Hz", "AC coupling, 4.1 Hz", "Audio band, 20 Hz to 20 kHz"); the
information icon on its label holds what each sets, written from `preset_settings` and `types`, and why it is there; no
commercial instrument is named. Each type's description behind the Type label's information icon is the side's own: a
high-pass step undershoots (35 % at order 4 for the Butterworth, 29 % for the Bessel) where a low-pass step overshoots;
the Gaussian FIR, which has no order, hides the Order row, and the corner's row moves up (ui_audit.md, FLT-19). The
button beside Apply and Revert reads "Switch off", or "Switch off input n" while one channel is chosen, titled "Acts at
once: switches the filter off without Apply"; it sends `off`, with `channels` only then.

## 21. Loop margins and group delay on the FRA page

The reasons and the derivations are in `framework_plan.md`, Section 28.

### 21.1 On a measured response

The page computes both from the response it shows, in `frontend/web/fra_math.js` (loaded before `fra.js`), with no
message to the gateway. The response must not move by $180^\circ$ or more between neighbouring points.

- **Loop margins**, a list in the Phase plot's head, kept across reloads: Off, Unstable at -180° (the response is the
  loop gain) or Unstable at 0° (the response is an injection ratio, minus the loop gain). From the first gain and phase
  rows (H1 with two inputs, or the single-channel response) the page finds every crossing of 0 dB and of the unstable
  phase (modulo $360^\circ$) between neighbouring points, by linear interpolation against $\log f$. It writes the least
  phase margin and the least gain margin with their frequencies in the result bar, with "the least of n gain and k phase
  crossings" when there are more, and draws dashed lines at 0 dB and at the unstable phase, dotted lines at each
  crossing, the phase margin on the phase plot and the gain margin on the magnitude plot.
- **Group delay**, a check box in the Phase plot's head, kept: a plot below the phase of
  $-(1/360^\circ)\, d\varphi/df$ for each estimator shown, by central differences with each phase step modulo
  $360^\circ$, smoothed with the magnitude's smoothing selection, with one time unit chosen from the largest absolute delay.
  The cursor reads it.
- The CSV is unchanged.

### 21.2 Distortion against level

The level sweep that this section described has moved to the Sweeps page and the gateway's sweeper (Sections 26.3 and
26.4), which step the level, the frequency or both. The frequency-response page no longer has the Level sweep method,
its fields and its two plots, and the gateway no longer takes or sends its messages (`fra` with `action` `level_start`
or `level_cancel`, `fra_level_status`, `fra_level_result`). `frontend/scm_client/levelsweep.py` is gone: its block
measurement (`power_spectrum`, `measure_point` and the 7-term Blackman–Harris window) is in
`frontend/scm_client/sweeper.py`, where the calibration's tone reading (Section 22.4) also takes it, and its checks
`level_sweep_check.py` and `fra_level_render_check.py` have given way to `sweeper_check.py` and
`sweeps_page_check.js`. The stepped sine's distortion plot stays on the frequency-response page.

### 21.3 Checks

`node frontend/checks/fra_math_check.js` (the calculations of Section 21.1); its results are in `framework_plan.md`,
Table 53. The level sweep's checks are now those of the sweeper (Section 26.5).

## 22. Calibration in physical units

The contract of `framework_plan.md`, Section 29, with the decisions of its Table 56. Full-scale units stay in the
engine; the engine runs the response compensation, an IIR equaliser of peaking and shelving biquads, in the input
filter's stage, and reports Windows' volume settings; the gateway keeps the calibration file, runs the procedures,
designs the equaliser and converts what the pages show. A calibration holds for one state of the interface, and
nothing here reads the interface's own controls.

### 22.1 Windows' volume settings in the stream status

The stream status (layout version 6, `engine/src/shm_layout.h`) gains, after the reserved word at 652:

| Offset | Field | Type | Content |
|---|---|---|---|
| 656 | `volume_known` | 32-bit unsigned | 1 when the endpoint's volume could be read |
| 660 | `volume_mute` | 32-bit unsigned | 1 while the endpoint is muted |
| 664 | `volume_hardware` | 32-bit unsigned | 1 when the endpoint states a hardware volume control (`ENDPOINT_HARDWARE_SUPPORT_VOLUME`) |
| 668 | `volume_changes` | 32-bit unsigned | Changes seen since the stream opened |
| 672 | `volume_db` | 64-bit float | The endpoint's master volume level, dB |
| 680 | `volume_scalar` | 64-bit float | The same on Windows' 0 to 1 slider scale |

A stream status is then 688 bytes and the state record 5776 bytes. For every open stream, capture and render, the
engine activates the endpoint's `IAudioEndpointVolume` from the stream's device and reads the level, the scalar, the
mute and the hardware support once a second on its main thread, as it lists Windows' effects (Section 17.4). When the
level or the mute changed it writes the event 20, `EV_VOLUME_CHANGED`, with the stream's slot, `index` the stream's
write count, `arg0` the mute and `arg1` the level in millidecibels as a signed 64-bit integer. The level is not only an attenuation: on this computer the built-in
microphone's endpoint read +16.25 dB at a slider position of 0.875, with a hardware volume control, so a capture endpoint's
slider can add gain (`frontend/checks/volume_live_check.py`). The gateway adds each
stream's `volume` to the state's `input` and `output` records: `known`, `mute`, `db`, `scalar`, `hardware`,
`changes`.

### 22.2 The equaliser in the input filter's slot

The gateway designs one equaliser for each input channel that has a curve, at the input's sample rate, and loads it
with that channel's high-pass and low-pass (Section 20) as one filter: the filter's sections first, the equaliser's
after them, all within the 16 sections of codes 90 and 91, under the channel's own mask. A channel with a curve and no
filter loads the equaliser alone; a channel without a curve loads as before. When the sections do not fit, the gateway
refuses the compensation for that channel and says so. After a new sample rate or a new engine the gateway designs and
loads the equalisers again, as it does the filters. The filter slot (Section 20.3) shows all the sections; the state's
`filter` adds `compensation` (per channel `on`, `biquads`, `max_error_db`). The Filters page's analysis stays that of
the high-pass and low-pass alone.

The equaliser is designed by `frontend/scm_client/calibration.py`. Its target is $-20 \log_{10} |C_n(f)|$ (plan,
Eq. 80) on a log-spaced grid over the curve's range, with the range rule (taper to 0 dB or hold the edge value) beyond
it and the optional boost limit; its biquads are a low shelf, a high shelf and peaking sections of the Audio EQ
Cookbook's forms, whose frequencies, gains and widths `scipy.optimize.least_squares` sets so that the biquads' digital
response meets the target. The gateway adds peaking sections one at a time while the largest error exceeds the
tolerance (a setting, 0.1 dB by default) and sections remain, and keeps the result with its largest error over the curve's range; outside it the target is a rule, fitted with a weight of 0.3 and not counted in the error.

Readers of the raw ring get the equaliser's response at their own frequencies from the gateway. An FRA result on the raw
input is multiplied by $H_\mathrm{eq,response}(f)/H_\mathrm{eq,reference}(f)$ ($H_\mathrm{eq,reference} = 1$ against the
generator), and its harmonic levels by $\lvert H_\mathrm{eq}(kf)\rvert/\lvert H_\mathrm{eq}(f)\rvert$; an FRA result on the
filtered input is divided by the high-pass and low-pass alone (Section 20.4), so the equaliser stays in it. The lock-in
message gives, per demodulator, the complex factor that turns its $X + iY$ into compensated physical units (Section
22.6).

### 22.3 The calibration file

The gateway keeps the calibrations in the data folder's `calibration` folder, one JSON file per state named by the user,
and the name of the one in force. A file holds `format` (`scm-calibration-1`), `name`, `note`, `created`, `f_cal_hz`
(1000 by default), `devices` (the input's and output's `id`, `name` and `rate` when made), `volume` (the input's and
output's `db` and `mute` when made), `instruments` (free text), `compensation` (`on`, `tolerance_db`, `mode`,
`phase_tolerance_deg`, `phase_ref`, `phase_ref_channel`), and:

- `outputs`: per channel `channel`, `k_v_per_fs`, `v_dmm`, `a_fs`, `date`;
- `inputs`: per channel `channel`, `k_v_per_fs`, `v_dmm`, `x_rms_fs`, `fs_spl_db`, `l_cal_db`, `s_v_per_pa`, `date`,
  and `curve`: `source` (`loopback`, `csv` or `mic`), `file` (the name it came from), `points` ($[f, \mathrm{dB}]$ or
  $[f, \mathrm{dB}, \mathrm{deg}]$), `range_rule` (`taper` or `hold`), `boost_limit_db` (null for none), and the
  equaliser it gave, `sos`, `max_error_db`, `mag_sections`, `ap_sections`, `max_phase_deg`, `rms_phase_deg`,
  `added_delay_samples`.

Absent values are null. Each part imports and exports alone as CSV in the columns of the plan's Table 54; curves read
REW's calibration format (frequency in Hz, gain in dB, optional phase in degrees, separated by commas, semicolons, tabs
or spaces, only lines that begin with a number read, frequencies rising, at least two points), with a line
"Sensitivity $x$ dBFS" or "Sens Factor $=x$ dB" read as the microphone's sensitivity.
`GET /calibration/{part}.csv` (`outputs`, `inputs`, `spl`, `curve-<channel>`) and `GET /calibration/file/{name}.json`
download them.

`calibration_file_format.md`, Section 4, specifies the file, `scm-calibration-1`, field by field: the units and types,
the curve's `sensitivity_dbfs`, `sens_factor_db` and `fs`, which the list above leaves out, how the gateway reads each
field and what it keeps on Save, and the rules for a later version.

### 22.4 The gateway's messages

**Page to gateway**: a message of type `calibration` with `action`:

| Action | Fields | What the gateway does |
|---|---|---|
| `tone` | `output`, `freq_hz`, `dbfs`, `on` | Plays tone 0 on that output at the peak level (code 20), moving it there, or stops it (code 21) wherever it plays, leaving its outputs as they are, for the DMM; refused while the Sweeps page's sweep plays tone 0 ("refused: the sweep on the Sweeps page is using the tone"; Section 26.3) |
| `read` | `input`, `freq_hz`, `seconds`, `averages` (optional) | Takes a block of the raw input and measures the tone's rms in FS as the level sweep does (Section 21.2), in the third of an octave round `freq_hz`, so that hum or a louder line elsewhere is not taken for the tone; answers `x_rms_fs` and `level_dbfs`. With `averages` $N$, a whole number from 1 to 10 (1 without it or with null), it takes the newest $N$ blocks of `seconds` each, one after the other and all at once from the engine's ring, measures each, and answers the mean of their $x_\mathrm{rms}$ (the amplitude mean, plan Section 95, Eq. 356), the level $20 \log_{10}(\sqrt{2}\, \bar{x})$ dBFS of that mean, the mean of the lines' frequencies, the power mean of their THD+N, and clipped when any block clipped; the reply adds ", the mean of N readings of 1 s", and for $N \ge 2$ ", standard error E ppm": the standard error of the mean relative to it, $s/(\sqrt{N}\,\bar{x})$ with $s$ the sample standard deviation of the blocks' $x_\mathrm{rms}$ (plan Section 95.10, Eq. 387), in ppm to two significant digits, whole from 99.5 ppm up, "less than 0.001" below 0.001 ppm. Refused with "the averages must be a whole number from 1 to 10", with "the engine's ring holds T s of the input, less than S s; take fewer averages" when the engine runs with a ring shorter than the reading (`--ring-seconds`), and with "no tone near f Hz on input n in reading k of N" when one block has no tone |
| `set_output` | `output`, `v_dmm`, `a_fs` (optional) | $K_\mathrm{out} = \sqrt{2}\, V_\mathrm{DMM}/a$ (plan, Eq. 77); without `a_fs`, $a$ is the peak at which tone 1 plays on that output as the engine applied it (`tone.applied_dbfs`; a tone held at the level limit plays below the level asked for), and the reply adds ", from the tone's peak of -6.02 dBFS"; refused while the tone does not play on that output ("the tone does not play on output n; play it there and read the DMM first") or its applied level is unknown ("the level the tone plays at on output n is not known; play it again") |
| `set_input` | `input`, `v_dmm`, `x_rms_fs` (optional) | $K_\mathrm{in} = V_\mathrm{DMM}/x_\mathrm{rms}$; without `x_rms_fs`, the last `read` of that input; refused with "read input n first" (and "; the last reading is of input m") when there is none or it is of another input |
| `set_spl` | `input`, `l_cal_db`, `level_dbfs` (optional) | $L_\mathrm{FS} = L_\mathrm{cal} - L_\mathrm{dBFS}$ (plan, Eq. 79); without `level_dbfs`, the last `read` of that input, refused as for `set_input` |
| `set_sensitivity` | `input`, `s_v_per_pa` | $L_\mathrm{FS}$ from $S$ and the input's $K$ (Eq. 79) |
| `curve_from_fra` | `input`, `run`, `range_rule`, `boost_limit_db` (each optional) | The latest FRA result (single-channel or two-channel), gain and phase, as the input's loopback curve; with `run`, refused unless the latest such result is that run ("refused: input n: the FRA result changed since the preview (run 12, now 13); preview it again"); the rule and limit as `curve_settings` takes them, the input's earlier ones without them |
| `curve_preview` | `input`, `from` (`fra` or `file`), `run` (optional, with `fra`), `source`, `file`, `text` (with `file`), `range_rule`, `boost_limit_db`, optional `mode`, `phase_tolerance_deg`, `phase_ref`, `phase_ref_channel` | Reads the curve as `curve_from_fra` or `curve_csv` would, designs the equaliser it would load (the rule and limit given, the compensation's mode and tolerances, the sections the input's filter leaves) and sends `calibration_preview` to the page that asked; stores nothing and reloads nothing. Refused as those actions are; an equaliser that cannot be designed is no refusal, the preview then has no equaliser and says why |
| `curve_csv` | `input`, `source` (`csv`, `mic` or `loopback`, the last for an FRA measurement the page sends as text), `file`, `text`, `range_rule` and `boost_limit_db` (optional) | Reads a curve, or a microphone file with its sensitivity; the rule and limit as for `curve_from_fra` |
| `curve_settings` | `input`, `range_rule`, `boost_limit_db`, `clear` | Sets the rule and the limit, or removes the curve |
| `compensation` | `on`, `tolerance_db`, `mode` (`gain`, `gain_phase` or `phase`), `phase_tolerance_deg` (0.05 to 45), `phase_ref` (`linear`, `match` or `linear_match`), `phase_ref_channel` | Designs and loads the equalisers (with optional Stage 2 all-pass phase compensation, relative channel matching, or shared linear-phase channel matching), or removes them |
| `import_csv` | `part`, `text` | Reads factors or SPL offsets |
| `file` | `op` (`new`, `save`, `load`, `delete`), `name`, `note`, `f_cal_hz`, `instruments` | Keeps the calibration files |

Each action belongs to a panel of the Calibration page and is answered in that panel's reply: `tone` and `set_output` in
`outputs`, `read` and `set_input` in `inputs`, `set_spl` and `set_sensitivity` in `spl`, `curve_from_fra`, `curve_csv`
and `curve_settings` in `curves`, `compensation` in `compensation`, `file` and `import_csv` in `file`; an action no
panel sends is answered in `message` alone. A refusal begins "refused: " and names what is wrong in the page's words,
not the request's keys ("output n: enter the DMM's reading in V rms", "input n: enter the calibrator's level in dB SPL",
"choose a saved calibration"), and a reply about one input or output names it. A tone the engine holds at its level
limit is answered "output n: held at the level limit, -6.02 dBFS peak", told from the level the engine applied. After a
change of the calibration (the compensation, a curve, a new or loaded file) the gateway loads every input's filter and
equaliser again without rewriting the Filters page's reply (`filter.message`), since the request was not the Filters
page's; what went wrong in that reload, judged per input, follows the action's reply after "; " and makes it a warning.
With no input stream there is no rate to design at, so such a change drops the stored designs of the inputs it touches
(the input alone in Gain only or with Linear phase, every curve otherwise); their design fields in the state are null,
the compensation's reply reads "compensation on: the equalisers are designed when an input stream opens", and the
gateway designs them when a stream opens, at its rate (framework_plan.md, Section 130.1).

**Gateway to page**: the state message's field `calibration`: `name`, `note`, `f_cal_hz`, `unsaved` (true while the
calibration in force holds a change no file holds: a factor, an offset, a curve, the compensation, an import or the
calibration frequency; New, Save and Load clear it; deleting the file in force sets it), `files` (the names in the
folder), `outputs` and `inputs` (per channel $K$ and, for inputs, $L_\mathrm{FS}$ and the curve's summary: points,
range, rule, limit, the equaliser's biquads, `mag_sections`, `ap_sections`, largest gain error, phase errors and added delay),
`compensation` (`on`, `tolerance_db`, `mode`, `phase_tolerance_deg`, `phase_ref`, `phase_ref_channel`, `loaded`),
`volume_ok` (false when a volume setting differs from the file's), `volume_message`, and each direction apart:
`volume_input_ok`, `volume_input_message`, `volume_output_ok`, `volume_output_message` (`volume_ok` and `volume_message`
cover both). A message begins "Windows' volume differs from the calibration's: " on Windows and "The system volume
differs from the calibration's: " elsewhere, then "input +3.00 dB (calibrated at +0.00 dB)", "output -10.00 dB
(calibrated at -6.00 dB)" or both joined by "; ". Then `messages`, one reply per panel (`file`, `outputs`, `inputs`,
`spl`, `curves`, `compensation`), each `{text, level, channel}`: `text` the reply (empty for none), tagged by
`calibration.messages.<panel>.text` (Section 8.3); `level` `ok` for a plain confirmation, `warning` for one taken with a
reservation (a tone held at the level limit, a reading of an input that clipped, a curve file's sensitivity line used or
its Sens Factor kept but not used, a reload of the input filters in which something went wrong, an equaliser that could
not be designed again at a new rate), `error` for a refusal; `channel` the input or output concerned, from 0, or null. A
request leaves the other panels' replies as they were. An equaliser that cannot be designed again at a new rate is the
gateway's own reply, without a tag, a warning in `compensation`. `message` repeats the last reply of any panel, also of
an action no panel sends; and `reading` (the last `read`: `input`, `freq_hz`, `level_dbfs`, `x_rms_fs`, `f1_hz`, `thdn_db`, `clipped`, `averages` (the blocks averaged, 1 for one), `std_error` (the relative standard error of the mean of Eq. 387, a fraction, not ppm; null for one block) and `at`). And the message `calibration_view` to the Calibration page:
per input with a curve, `channel`, `f` (200 frequencies from 10 Hz to $0.45 f_s$, log-spaced), `target_db`,
`realised_db` (the equaliser's response, null without one), `curve_f` and `curve_db` (the curve's own points), and on
the grid `f`:

- `response_db`: the curve, $C_\mathrm{dB}(f) - C_\mathrm{dB}(f_\mathrm{cal})$, interpolated linearly in $\log f$ as
  the target is, null outside the curve's first and last frequency;
- `response_deg`: the curve's phase, unwrapped over its points, interpolated linearly in Hz and wrapped to
  $(-180°, 180°]$; null outside the curve's range, and all null when a point of the curve has no phase;
- `realised_deg`: the equaliser's phase, $\arg H_\mathrm{eq}(f)$ in degrees, null without an equaliser;
- `compensated_db` and `compensated_deg`: the input as the compensation leaves it, `response_db` + `realised_db` and
  `response_deg` + `realised_deg` (wrapped), null where either part is null. Within the curve's range
  `compensated_db` is the fit's residual. The equaliser's largest error (`max_error_db`) is counted at the design's
  own 160 frequencies, so between them, near a corner of a curve given at few points, the residual can be larger:
  0.18 dB against a largest error of 0.071 dB for REW's example file at 48 kHz. Where the boost limit cuts the target,
  the residual is the part left uncorrected.

`calibration_preview` goes only to the page that sent `curve_preview`: `input`, `source` (`loopback`, `csv` or
`mic`), `file`, `run` (the FRA run, null for a file), `points`, `f_lo`, `f_hi`, `range_rule`, `boost_limit_db`,
`biquads`, `max_error_db`, `mag_sections`, `ap_sections`, `max_phase_deg`, `rms_phase_deg`, `added_delay_samples`
(null without an equaliser, or null phase metrics in `gain` mode), `design_error` (why there is no equaliser, or null), `note`
(what applying would also do, such as a microphone file's sensitivity line setting $L_\mathrm{FS}$, or empty), and the
traces of `calibration_view` for the candidate curve: `f`, `target_db`, `realised_db`, `response_db`, `response_deg`,
`realised_deg`, `compensated_db`, `compensated_deg`.

### 22.5 The Calibration page

`/calibration` is `frontend/web/calibration.html` and `calibration.js`, with the shared header, whose links gain
Calibration as the ninth. Its panels: the file (name, note, calibration frequency, instruments, new, save, load, delete,
the CSV imports and exports); the input reading (Averages (s), the newest seconds a reading averages, 1 to 10, kept
in the browser as `scm-ui:calibration:averages` and sent with each Read as `averages`); outputs (per output, a tone
at the calibration frequency and level, the DMM's reading, $K_\mathrm{out}$); inputs (per input, a reading of the
tone, the DMM's reading, $K_\mathrm{in}$); sound pressure (per
input, the calibrator's level and its reading, or the microphone's sensitivity, giving $L_\mathrm{FS}$); curves (per
input, from the latest FRA result, a CSV or a microphone file, each previewed before it applies; the range rule; the
boost limit; a small curve per row; a plot of the curves, the targets, the equalisers and the compensated result, in
gain and in phase); the compensation (on or off; Correction: `Gain only`, `Gain and phase` or `Phase only`; Tolerance, dB; Phase tolerance, deg; Phase reference: `Linear phase`, `Match channels` with Reference input, or `Match + linear phase`); and the volume settings against the file's, with the
warning (the panel "Volume settings"). The output's Set K sends no level: the gateway takes the level the tone plays at.
Each output row has one button, "Start tone" or "Stop tone" from the state's `tone` as on the main page, the level
played in its title; Start tone asks first while tone 1 plays on another output ("Tone 1 plays on output 2. Move it to
output 1?") and names an empty or out-of-range level instead of sending it ("refused here: enter output n's tone level,
-60 to 0 dBFS peak"), and Set K and Set send an input's reading only when the last reading is of that input.
Both tables give the DMM's value in two fields, DMM (V rms) and Amplitude (V pp), the convention of signal generators
and oscilloscopes: typing in either writes the other at once, $V_\mathrm{pp} = 2\sqrt{2}\, V_\mathrm{rms}$ for a
sine (plan Section 95.6, Eq. 359), rounded to 6 significant digits, and Set K takes the field typed last, converted
exactly, as `v_dmm` in V rms; the fields are the page's alone, and neither the request nor the file changes. The
reading's title adds ", the mean of N readings of 1 s" for an averaged reading.

Under each panel that sends requests a reserved line shows that panel's reply (Section 22.4) when the gateway's level
makes it a refusal (error colour) or a warning (caution colour), only on the page that sent the request or for the
gateway's own reply (Section 8.3); a plain confirmation is not shown. The sound pressure is a panel of its own
(calibrator, sensitivity, full-scale sine), its reply on the line under it. The lines in the wide column are one line
(`.msg-line`), those of the Calibration file and Compensation panels two (`.msg-line-2`), each cut with an ellipsis with
its full text as title and keeping its room when empty; there is no reply line at the bottom of the side column. A
refusal the page gives itself ("refused here: …") goes to the line of the panel whose control was used until that panel
sends its next request. A reading of an input that clipped shows ", clipped" in the caution colour, and every field is
checked before sending (DMM above 0 V rms or V pp, averages a whole number from 1 to 10,
calibrator 40 to 140 dB SPL, sensitivity above 0 mV/Pa, boost limit empty or
0 to 30 dB, tolerance 0.005 to 3 dB, calibration frequency 20 to 20000 Hz), a field at fault named "refused here: …" on
the panel's line. Each output row says "playing" or "off" for tone 1 beside its buttons. The factor reads "1.50000 V/FS"
and a "Full-scale sine" column "+0.51 dBV"; readout cells have fixed widths, the reading's cell its level with the rms
in its title, a curve's cell its kind and range with the rest in its title, and each curve has a Save CSV of
`/calibration/curve-<input>.csv`. The volume panel shows the present volume, "Calibrated at: …" always (caution colour
while they differ) and the warning, one line each. The compensation line is empty while off, "Loaded on inputs 1 and 2",
and "Input n: curve, no equaliser loaded" in the caution colour. The file panel shows "not saved: press Save" while
`unsaved` or a file field is typed and not saved, asks before New, Load and a curve's × (titled "Remove input n's
curve") only then, says in Delete's question that the file is removed, disables Load and Delete without files, and shows
"Made with: <input>, <output>, 48 kHz" from `devices`. A table without a stream says "No input stream." or "No output
stream.". The import option reads "Sound pressure (dB SPL)".

Missing values read "-". A curve's kind reads "Microphone file", "CSV file" or "FRA loopback", its range "20 Hz to 20
kHz". A curve file is sent as `mic` when its name ends in `.cal` or it holds a sensitivity line as the gateway reads one
("Sens Factor" or "Sensitivity" with a value in dB, on a line that is not a row of numbers), otherwise as `csv`; the
gateway keeps the kind only as the curve's label. The volume panel names each open stream: its level in dB, "not
readable" where the system gives none, "slider at 0" below -120 dB; "No streams." only without a stream. The plot's key
names each input in its traces' colour on one line. The links read "Save CSV:", the import row is labelled "Import CSV",
and the values are written through `setText`.

**Two-channel loopback curves.** A browser importing a two-channel run sends zero-based `response` and
`reference` alongside `source: loopback` on both `curve_preview` and `curve_csv`. For the gateway's latest
result, `curve_from_fra` and the corresponding preview read those indices from the result. Either measured
input can be selected. Choosing the denominator negates both dB and degrees. The other input receives an
explicit unity curve spanning the same band and keeps its voltage and SPL factors. The request fails if
that would replace an existing measured curve. The unity curve then stands or falls with the ratio: while the
ratio's input holds a curve, a new curve, a preview or a clear for the unity input is refused ("refused: input 2
holds the unity reference of input 1's FRA ratio. Clear input 1's curve, which removes both, or use a new
calibration, before changing input 2's curve"), and clearing the ratio's input removes both curves
(framework_plan.md, Section 130.2). A legacy normalised run with a recorded `norm_deg` has
that angle restored before conversion. A plain curve file without pair metadata retains single-input semantics.

The page previews using the applied Compensation settings. The gateway fits a private candidate, including
the other channels for a joint fit. A rejected fit leaves the existing calibration in force. A fitted
phase-only curve with zero sections has `identity: true` in its current curve state. It requires no filter
and is absent from `loaded`. The delay target can include delay already present in the measured response.
With Match channels and a single curve, on the reference input, the reference matches itself: Gain and phase
gives it Gain only's sections and Phase only none, with `ap_sections` 0, `added_delay_samples` 0 and
`max_phase_deg` 0 (framework_plan.md, Section 130.3).

**From FRA takes a measurement of the FRA page's list.** The box beside From FRA holds the measurement's number as
the FRA page's list shows it (`#1`, `#2` and so on; Section 30.6), 1 at first. From FRA reads that
measurement from this browser's FRA history (IndexedDB `scm-fra-history`, store `entries`), without changing it:
where the database does not exist yet, its opening is undone, so that the FRA page still makes it with its store. It
refuses, on the panel's line, a number that is not a whole number from 1, a number the list does not hold in this
browser, an incomplete measurement and one of fewer than two points, as the gateway refuses its
own latest result (`curve_from_fra`). Two-channel FRA results are also accepted. It sends the measurement's rows as measured, frequency, gain and phase, sorted
by frequency with a frequency measured twice kept once, as a curve file's text: `curve_preview` with `from` `file`,
`source` `loopback` and `file` `FRA #N, run R`, and Apply then sends `curve_csv` with the same text. The list is the
browser's own, so From FRA finds a measurement only in the browser where the FRA page showed it. `curve_from_fra`, the
gateway's latest result, stays for other clients. `frontend/checks/calibration_page_check.js` checks the box, the
read, the refusals and the text sent, with a stand-in for IndexedDB.

**A curve is previewed before it applies.** From FRA and a curve file send `curve_preview` with the row's range rule
and boost limit as they stand, so that the calibration changes only when the user has seen what the curve does. The
gateway's `calibration_preview` is drawn on the plot, and a line under the curves table, which keeps its room while
empty (`.msg-line`), reads "Preview of input n: FRA run 12, 301 points, 20 Hz to 20 kHz; 6 biquads within 0.081 dB"
(the design error instead of the equaliser, in the caution colour; the note after "; "), cut with an ellipsis and whole
in its title, with Apply and Discard beside it. Apply sends `curve_from_fra` with the previewed `run`, or `curve_csv`
with the file's text and name, each with the preview's rule and limit, so that the equaliser loaded is the one shown,
and closes the preview; Discard closes it. One input is previewed at a time: a new From
FRA or file replaces the preview, and a change of the previewed row's rule or limit (once a typed limit is valid) asks
for the preview again, a file's text being kept by the page. A refusal goes to the panel's line as any reply does.

**A small curve per row.** Each row of the curves table shows its curve's `response_db` in a fixed 64 × 20 px box
beside the curve's description, empty while the input has no curve: the curve within its range, a faint 0 dB line,
the scale symmetric about 0 dB at the smallest of ±3, ±6, ±12 or ±24 dB that holds the curve (larger values clipped),
named in the box's title ("input 1's curve, ±6 dB"). The box never changes the row's height or the columns' widths.

**The plot shows the curves, the targets, the equalisers and the result, in gain and in phase.** Its heading is
"Curves and equalisers", and a list Show beside it offers "Curve and result" (the default: `response` solid,
`compensated` dotted), "Target and equaliser" (`target` dashed, `realised` dash-dotted) and "All"; the choice is kept
in the browser (`scm-ui:calibration:show`). Two parts share the frequency axis: gain in dB above, phase in degrees
below from -180° to 180° in steps of 90°, the target having no phase. Each input is drawn in its trace colour. While a
preview is open, the stored traces of every input, the previewed one's included, are drawn at 35 % opacity and the
preview's at full, and the key names "preview of input n" last. The phase part says "No phase in the curves" when no
trace drawn has phase, and the plot says "No curve yet" with neither a curve nor a preview.

### 22.6 Units on the other pages

Every page shows full-scale units until the user picks physical ones on that page; the choice is kept per page in the
browser. A page offers only what the calibration in force allows: V, dBV and dBu where the channel has $K$, dB SPL and
Pa where it has $L_\mathrm{FS}$, and shows the warning while `volume_ok` is false. The conversions are those of the
plan's Eqs. (75), (76) and (79): the scope's traces and measurements in V; the spectrum's levels in dBV, dBu or dB SPL,
and in its density view (plan, Section 60) in dBV/√Hz, dBu/√Hz or dB SPL/√Hz, and the measurements' noise density in
V/√Hz; the meters' readings in V, dBV, dBu or dB SPL; the lock-in's $X$, $Y$ and $R$ in V rms,
multiplied by $K_\mathrm{in} H_\mathrm{eq}(h f_r)$, the factor that the lock-in message gives per demodulator as `cal`
($[\mathrm{re}, \mathrm{im}]$, null without $K$); the generator's levels shown in V rms and dBu at the connector, and set in
them with $a = \sqrt{2}\, V/K_\mathrm{out}$; and the frequency-response page's gain in V/V (plan, Eq. 82) and the level
sweep's axes in dBu. Exports carry both units and the calibration's name.

As built: `frontend/web/units.js` fixes the Units list's width at 11em (the longest option, "Pascals (dB SPL, Pa)", 8.57
em of text, with its arrow and padding in a font 6 % wider), which every option fits also in the 150 px form columns, at
most its container's, and holds each page's choice (full scale; volts with levels in dBV or dBu; sound pressure in dB
SPL and Pa) in the browser's storage under `scm-ui:<page>:units`, offers only what the calibration in force allows,
converts with `factor` (FS to V or Pa) and `offset` (dBFS to dBV, dBu or dB SPL), and shows the volume warning of the
kinds the page attached (`CalUnits.attach(select, {kinds, warn})`) in the page's own reserved line `warn`, one line cut
with ellipsis and its full text as the title, which keeps its room while empty so that the warning moves nothing (the
main page, Sweeps and FRA: a line across the form's grid under the Units list, class `units-line`; Lock-in: the line
under the readout table; Meters: a cell of the status strip under the toolbar; the Generator: a line under its Units
line; a page that passes no line gets a span after the list): a page that converts only inputs (main page, Meters,
Lock-in) warns only of the input's volume, the Generator only of the output's, the FRA and Sweeps pages of either, with
the text of both when both differ; from a gateway without the split fields, the combined warning; a channel without what
the choice needs stays in full scale and its unit says so. The lock-in's `cal` is also null for a demodulator the
gateway has not set (one on since before the gateway started, whose input it does not know), and the snapshot carries
the calibration's name as `calibration`. `frontend/scm_client/calexport.py` adds the calibration to every exported
trace's info and, beside the full-scale values, columns or rows in physical units named by their unit (`ch1_V`,
`ch1_Pa`, `ch1_dBV`, `ch1_dBu`, `ch1_dBSPL`, `rms (V)`, `L_AF (dB SPL)`, `gain_v_db`, `gain_pa_per_v_db`, `x_v`, `y_v`,
`r_v`, `phase_v_rad`, `X1_V`); a channel without the factor gets empty values. The Calibration page explains its steps
behind information icons (Section 9.3). One more reader of the raw input is corrected: a gated response of the swept
measurement's impulse is multiplied by $H_\mathrm{eq,response}/H_\mathrm{eq,reference}$ as the stepped sine's results
are (`equaliser_corrected` marks it). The level sweep that read each block through the input's equaliser has moved from
the frequency-response page to the Sweeps page, whose sweeper measures the raw or the filtered input, as chosen (Section
26.3). The FRA page finds the loop margins on the gain in V/V once both factors are known, a loop gain being a ratio of
voltages.

Values in volts or pascals, and their densities, show with SI prefixes (mV, µV, nV/√Hz, mPa) from `CalUnits.prefix` and `CalUnits.withPrefix` in `units.js`, which put the magnitude in [1, 1000): values shown together (an axis, the channels of a table row, a lock-in row's R, X and Y) share the prefix of the largest, and a live readout keeps its prefix while its magnitude stays from 0.9 of it up to the next prefix, so that it does not flicker below a decade and never shows four integer digits. dB units, FS and ratios take none. Frequency readouts use Hz or kHz according to context (Section 9.2). Fields the user types volts in stay in V, and the exports and everything sent to the gateway or the engine stay in base units. A scope axis shared by a converted channel and one left in full scale keeps plain numbers, since a prefix would scale the full-scale values too. The Generator page shows the rms of a square or pulse ($2a\sqrt{d(1-d)}$ for duty $d$), a triangle and a sawtooth ($a/\sqrt{3}$) and a maximum-length sequence ($a$) beside their peak $K a$, a square or pulse beside its peak to peak $2 K a$ (it runs from $-2ad$ to $2a(1-d)$), from the engine's waveforms (`engine/src/generator.cpp`, `wave_value`); it is the ideal waveform's rms, and the band-limited wave the engine plays is lower, by about 1 % at 1 kHz and 10 % at 10 kHz for a square at 48 kHz.

**The linear Level axis (plan Section 96).** The Spectrum panel's Level axis (`spec-laxis`: `db`, the default, or
`lin`) and the Spectrogram panel's (`sg-laxis`, the same) are kept in the browser and in the gateway's `spectrum_view`
(Section 36.1) as `level_axis` and `sg_level_axis` (`"db"` or `"linear"`). On a linear axis a level $L$ in the units
shown is drawn as its rms amplitude $A = A_\mathrm{ref}\,10^{L/20}$ (plan Eq. 364), $A_\mathrm{ref}$ being
$1/\sqrt{2}$ FS for dBFS (a full-scale sine reads 0.7071 FS rms), 1 V for dBV, $\sqrt{0.6}$ V for dBu and 20 µPa for
dB SPL; the unit is the level's base unit followed by "rms" per bin (FS rms, V rms, Pa rms) or its "/√Hz" in the density
view (`linearOf` in `app.js`). Volts and pascals take their SI prefix (`CalUnits.prefix`); full scale below 0.01 takes a
power of ten in steps of three in the unit ("×10⁻⁶ FS rms", `linPrefix`). Top of the scale is then a list of its own
(`ytop-lin`, `sg-top-lin`, not `data-persist` but kept under the same key by `app.js`, since its options depend on the
units): Auto and 28 steps of 1, 2 and 5 times a power of ten, from the first at or above the full-scale amplitude (the
dB list's 0 converted) down to $10^{-9}$ of it, labelled in the unit shown. Auto takes the step at or above the largest
amplitude drawn (the spectrum: the shown channels' bins in the frequency range, or their octave bands, and the cross
row; the spectrogram: every row kept) and keeps it while the values stay under it and fill at least a third of it
(`linAutoTop`). Bottom is not used, its list and heading controls hidden; the baseline is zero, or $-$Top while the
signed cross row is drawn (cross form `real_signed`), which then runs below zero as
$\mathrm{sgn}(x)\,A_\mathrm{ref}\sqrt{\lvert x \rvert}\,10^{o/20}$, $x$ the row's linear value and $o$ the cross row's
offset and density shift. The heading's Top and Bottom give way to a linear Top (`spec-ylin-dn`, `-val`, `-up`, `-auto`;
`sg-ylin-*`, Section 9.2) over the same list. The spectrogram's colour index is $255\,A/A_\mathrm{top}$ (plan Eq. 365),
its colour bar and slices in the same amplitudes. On the spectrum's linear axis the cursor readouts and the largest tones
show amplitudes; in the Measurements table the levels (Level, Noise in band, Noise density, Noise A-weighted) show as
rms amplitudes, the channels of one unit in one prefix and full scale below 0.001 in scientific notation; the harmonics,
the J-test lines and the crosstalk, ratios below 0 dB, in per cent, $100 \cdot 10^{R/20}$ (plan Eq. 366, scientific
notation below $10^{-4}$ %); SINAD, SNR, SNR A-weighted and the two dynamic ranges as the plain ratio $10^{R/20}$ in
scientific notation (Eq. 367); the rows with a per-cent twin (THD, THD+N, IMD, DIM, Multitone TD+N) keep both rows, and
the waveform table does not change. Save CSV adds `axis=linear` to its query (Section 8). The 3D window opens with the
spectrogram's Level axis (Section 35).

### 22.7 Checks

`frontend/checks/calibration_check.py`: the conversions, the CSV readers (REW's example file, each separator and
comment style, the sensitivity lines), the equaliser (a smooth curve within the tolerance, the boost limit and the range
rules kept, 0 dB at $f_\mathrm{cal}$, every pole inside the unit circle) and the gateway's actions through a stand-in for
the engine; `calibration_page_check.js`; and live: the scale at two Windows volume settings in each mode, and the chain
of an output calibrated with a DMM and read back through the input.

As built: `calibration_check.py` (the calculations), `calibration_gateway_check.py` (the gateway's actions, the equaliser loaded with the input filter, the FRA and lock-in factors, `filter.compensation`, the volume warning, the files), `calibration_export_check.py` (the exports), `calibration_page_check.js` (the Calibration page), `lockin_units_check.js` and the units checks added to `page_logic_check.js`, `meters_page_check.js`, `generator_page_check.js` and `fra_math_check.js`; live, `volume_live_check.py` and `calibration_end_to_end_check.py` (the chain of Eq. (77) with stand-in DMM readings through the speaker and the microphone, the spectrum's CSV in dBV, the equaliser in the engine against SciPy, the page). The scale at two Windows volume settings needs a change of a system setting and a real DMM for the chain; both wait for the user.

The preview of a curve and the plot's new traces: `gateway/checks/calibration_check.cpp` (`curve_preview` stores and
reloads nothing and answers only the page that asked; its equaliser is the one that applying the same curve loads; the
`run` pin; `response_db` 0 dB at $f_\mathrm{cal}$ and null outside the curve's range; `compensated_db` within the
largest error over the range; the phase of a pure delay unwrapped and wrapped back), `calibration_page_check.js` (the
preview line, Apply and Discard, a new preview on a change of the row's rule or limit, the thumbnails' scale, the Show
list and its stored choice), and the rendered page with stand-in messages in headless Edge
(`notes/framework/scripts_archive/cal_preview/cal_preview_shots.py`: no element moves when a preview opens, turns into
a caution or closes; the small curves stay 64 × 20 px).

## 23. The pass-through and the control outputs

The pass-through plays input frames on the outputs while the program runs, and a control output plays a value of the
lock-in or of the feedback controller as an output level (framework plan, Section 30, with the decisions of its Table
60). Both are sources of the generator, started, changed and stopped with codes 40 and 41 like the others, so their
ramps, cross-fades, channel masks and the level limit are those of every source; code 44 sets the pass-through's
settings and code 45 reads its status. The engine's parts are `engine/src/passthrough.h` and `.cpp`, the two source
kinds in `generator.h` and `gen_commands.h`, and `control_block` in `output.cpp`.

### 23.1 The sources: code 40, kinds 11 and 12

| Kind | `iargs[0]` | `iargs[1]` | `iargs[2]` | `args[0]` | `args[1]` | `args[5]` |
|---|---|---|---|---|---|---|
| 11, pass-through | 11 + 256 × ring (0 the filtered ring, 1 the raw ring) | output channel mask | input channel (0-based) | not used | gain (linear) | ramp (s; 0 the queue's ramp; less than 0 none) |
| 12, control output | 12 + 256 × quantity (0 X, 1 Y, 2 R, 3 the phase, 4 the controller's actuator value) | output channel mask | fast demodulator (0 or 1) | offset (FS) | scale (FS per unit) | ramp, as for kind 11 |

A pass-through source is refused (`result_code` 3, the reason in `reply`) without an input stream ("no input stream"),
for an input channel the input does not have, when the input's and the output's sample rates differ, for a gain above
the gain limit of code 44 ("gain above the gain limit"), for a gain between 0 and $-60$ dB ("gain below -60 dB"), and
for a ring other than 0 or 1. A gain of 0 plays nothing. The gain is not held at the level limit as a level is (Section
5); the output is. A control output is refused for a quantity above 4, a demodulator other than 0 or 1, or a scale or
offset that is not a number. `results[1]` of the reply is the gain or the scale.

A pass-through source plays output frame $n$ as the gain times input frame $n - L$ of its channel, with one offset $L$
for all such sources (framework plan, Eq. 84). The filtered ring is the one the Filters page and the calibration's
equaliser write (Section 20); without a filtered stream the raw ring is read. A control output plays
$y = \mathrm{scale} \cdot x + \mathrm{offset}$ in FS, with $x$ the newest value of the fast demodulator (X, Y and R in
FS rms, the phase in rad, Section 16.6) or the controller's actuator value in its own units (a tone's amplitude in FS
peak, its phase in rad or its frequency in Hz). The render thread takes the value at every block and the output moves
from the last value to the new one in a straight line over the block; a value that is not valid (the demodulator off
or not settled, the controller off or not started) keeps the last one, and a control output plays nothing until a
first value comes. Almost every interface couples its outputs through a capacitor, so a value that changes slowly
reaches the jack only as its changes; a control output needs an output coupled down to DC.

### 23.2 The settings and the status: codes 44 and 45

| Code | Name | Arguments | Results | Effect |
|---|---|---|---|---|
| 44 | `PASS_SET` | `args[0]` margin $T_m$ (s, above 0 and at most half the input ring), `args[1]` latency (s; 0: the least the interface allows plus the margin; otherwise the latency $D/f_s$ from input jack to output jack, at most half the input ring), `args[2]` gain limit (dB, any finite value) | none | The settings; the engine measures the offset again (the sources play silence for one second). The gain limit holds for pass-through sources started after it. The engine starts with 2 ms, 0 and 0 dB |
| 45 | `PASS_STATUS` | target 0 or 1 | target 0: `results[0]` the state (0 off, 1 measuring, 2 playing, 3 refused, 4 no input, 5 the rates differ), `results[1]` $L$ (frames), `results[2]` $D = L + \Delta$ (frames, with the $\Delta$ of code 35), `results[3]` missing frames played as silence since $L$ was chosen; target 1: `results[0]` the least offset measured (frames), `results[1]` the headroom (frames), `results[2]` its smallest value since $L$ was chosen, `results[3]` the drift (frames) | Reads the status the render thread published at its last block; "status busy, ask again" (`result_code` 4) if no consistent copy was had |

A latency set by the user gives $L = \mathrm{round}(\mathrm{latency} \cdot f_s - \Delta)$ with the $\Delta$ of code
35, and a new $\Delta$ sets it again; it is refused (state 3, silence) if $L$ is below the least offset plus the
margin. Without a measured $\Delta$ (code 35 never sent, so $\Delta = 0$), $D$ leaves out the latency of the converters
and the drivers, up to 32 ms on this computer (Section 30.7 of the plan).

### 23.3 The events

| Code | Name | `index` | `arg0` | `arg1` | `text` |
|---|---|---|---|---|---|
| 21 | `EV_PASS_OFFSET` | output index of the block at which $L$ was chosen | $L$ (frames, signed 64-bit) | the least offset (frames, signed) | `playing`, or `refused` |
| 22 | `EV_PASS_MISSING` | the first output index of a run of missing frames | frames of the run in this block | the first input index of the run | none |
| 23 | `EV_PASS_DRIFT` | output index | the drift (frames, signed) | $L$ | `drift` |

A run of missing frames that goes on into the next block gives no second event; the status counts every frame.
`EV_PASS_DRIFT` comes once per choice of $L$.

### 23.4 What the engine does

**The offset.** When a pass-through source first plays on an input, and again after code 44, a new input stream or a
new output session, the render thread measures for one second the largest value of $n_0 + B - w_\mathrm{in}$ over its
blocks of $B$ frames from $n_0$, with $w_\mathrm{in}$ the input's write count: the least $L$ for which the frames are
there. It then sets $L$ to that value plus $T_m f_s$ (or to the latency set) and writes `EV_PASS_OFFSET`; the gate
ramps in over $R$ frames. $L$ is kept while the input and the settings stay, also when every pass-through source is
switched off and one is started again.

**Missing frames.** At each block the render thread copies, with the lossy reader (Eq. 7 of the plan), the frames
$n_0 - L$ to $n_0 - L + B - 1$ of each ring a source reads, plus up to $R$ frames beyond, where
$R = \min(T_m f_s, \text{the generator's ramp})$. A frame is missing if it has not been written yet, was overwritten,
lies in a gap or silent record, or is the first frame after a break (a discontinuity, a new session, or a change of the
input filter in the filtered ring). Missing frames play as silence; the gate falls over the $R$ frames before them as
far as the lookahead shows them, and rises over the $R$ frames after them, with the weight
$w(d) = \tfrac{1}{2} - \tfrac{1}{2}\cos(\pi (d + \tfrac{1}{2})/R)$ for a frame $d$ frames from the nearest missing
one. A frame that has not been written cannot be seen ahead, so a late capture thread gives a ramp after its gap and a
step at its start.

**The clocks.** The headroom $w_\mathrm{in} + L - (n_0 + B)$ is how far the input is ahead of what the block needs. Its
smallest value in each second of output is compared with that of the first second after $L$ was chosen: on one clock
the two agree within a frame whatever the packets' jitter, while an input and an output on different clocks move it
steadily (about one frame a second for 20 ppm at 48 kHz). The difference is the drift of code 45; one beyond the margin
gives `EV_PASS_DRIFT`.

**Threads.** The input reaches the render thread as a pointer that the main thread exchanges: before the input is
reopened or closed, the main thread takes it back and waits until the render thread has finished a block without it
(at most 1 s; if it has not, the buffers are kept rather than freed). Settings come from the command thread under a
sequence count. Nothing in the render thread allocates, waits or takes a lock.

### 23.5 The gateway

The page's `source` message (Section 9) takes the kinds `pass` and `control` with the fields `sub` (the ring or the
quantity), `input` (0-based input channel), `gain_db`, `demod`, `scale` and `offset`; the gateway sends code 40 with
the gain $10^{\mathrm{gain\_db}/20}$. The message `{"type": "passthrough", "margin_ms", "latency_ms", "gain_limit_db"}`
sends code 44; a refusal keeps the settings before it, and the reply goes to the page as `passthrough.message`. The
gateway sends the settings again to an engine it finds, if they differ from the engine's defaults. While a pass-through
source plays it reads code 45 (targets 0 and 1) once a second. The state message carries `passthrough` with the
settings, `state` (the names of code 45), `L`, `D`, `latency_now_ms` ($D/f_s$ in ms), `least`, `headroom_ms`,
`headroom_min_ms`, `drift`, `missing`, `delta_measured` (whether $\Delta$ was measured, Section 8) and `acoustic`: true
when the input's endpoint name contains "microphone" and the output's "speaker", a rule from the names only, for the
warning that the pass-through can howl through the air.

### 23.6 The Generator page

The pass-through plays from the inputs' rows of the block diagram (Section 25.5); the source dialog of the other rows
has the kind "Control output", and "Pass-through of an input" only for a slot that already plays one. The dialog's
fields of both kinds go to the gateway as they change, as the other kinds' do. For a pass-through: Input (hidden on an
input's row), Signal (filtered or raw), Gain (dB) and Ramp, and a box with Margin (0.5, 1, 2 or 5 ms), Latency (ms, 0:
the least), Gain limit (dB), the button "Set the pass-through" and the status line (latency, $L$, headroom and its
smallest value, drift, missing frames), its numbers in boxes of fixed width (ms with 1 decimal, frames as integers), the
plain text as its title, and the warning "Microphone and loudspeaker: the pass-through can howl." when `acoustic` is
true. For a control output: Value (X, Y, R, the phase or the controller's output), Fast demodulator, Scale (FS per
unit), Offset (FS) and Ramp. The explanations sit behind information icons.

### 23.7 Checks

`engine/diagnostics/pass_checks.cpp`: a software loopback in memory with the render path, checking the least offset and
$L$, silence while measuring, the output equal to the gain times the input $L$ frames earlier to the bit, the ramp-in,
a gap and a break (silence on their frames, raised-cosine ramps either side, one event at the right index), a late
capture (the frames not written counted as missing), a latency set and refused, rates that differ, a drifting clock (one
event) and jitter on one clock (none), the hand-over of the input, the control values (linear over a block, held when
not valid, X, Y, R and the phase), and the refusals of code 40. `frontend/checks/passthrough_gateway_check.py`: the
gateway's commands and status without an engine. `passthrough_render_check.py`: the dialog in a headless Edge with a
fresh profile. `passthrough_live_check.py`: the engine on the interface, playing input 1 on the outputs at $-20$ dB,
checking the state, $L$, no missing frames, no drift, the output against the input frame by frame, and measuring
$\Delta$ from a noise burst for $D = L + \Delta$.

## 24. The scope's persistence

One trace at a time shows the waveform as it is now and hides how it varies: a glitch that comes once in a thousand
traces is on screen for one display frame, and the jitter of an edge shows only as a trace that moves. A
digital-phosphor oscilloscope instead adds every trace into one picture and shows each pixel by how often the traces
pass through it, so that the steady waveform burns in and rare events stay visible as a faint haze. This section is the
contract of the engine's version of that picture, which counts every trace the scope takes rather than the traces the
page happens to draw (at most one per display frame), and of its path through the gateway to the page. The design
discussion is in `../tonebench_analysis.md`, Section 3. Built: `engine/src/persistence.h` and `persistence.cpp`, the
trigger queue in `trigger.h` and `trigger.cpp`, the live processor's part in `live.cpp`, code 39, slot 7, the gateway's
forwarding and the main page's controls.

### 24.1 Every trace while the persistence is on, one trigger at a time while it is off

A picture of every trace needs every trigger, while a scope that shows only the newest trace needs one trigger at a
time. The scope therefore has two rules, and the persistence chooses between them (`scope_every_trace`; the user's
decision). In both, a trigger at the fractional input index $t$ is taken only when it lies at least the holdoff after
the trigger taken before it and at least $p$ frames precede it ($p$ the pre-trigger frames); its trace starts at
$s = \lfloor t \rfloor + 1 - p$ and spans $S$ frames.

**Persistence off: one trigger at a time.** A taken trigger waits for its post-trigger frames; the triggers that come
while it waits are passed over, and the frames after its trace has been taken decide the next one. A trace may then
start inside the one before it, and the page sees about one trace per poll of the processing thread (a few
milliseconds of capture). This is the scope's rule from before the persistence was built.

**Persistence on: every trace, no frame in two traces.** Every trigger whose trace starts at or after the end of the
trace taken before it waits in a queue of 1024 until its post-trigger frames have arrived, and the trigger detector's
scan, which stores at most 64 triggers per call, says how far it got when its output is full, so that the next scan
goes on from that frame (the scan does this under both rules); `ScopeState.dropped` counts accepted triggers lost to a
full queue. Traces do not overlap: every frame belongs to at most one trace, and the picture counts every moment of the
signal once. For a trigger that repeats exactly every $P$ frames, as the generator trigger does, the scope takes every
$\lceil S/P \rceil$-th trigger, so it takes

$$
R = \frac{f_s}{P\,\lceil S/P \rceil}
$$

traces per second, $f_s$ being the sample rate. For a 1 kHz tone at 48 kHz ($P = 48$) and a span of 2 ms ($S = 96$),
$R = 48000/(48 \times 2) = 500\ \mathrm{s^{-1}}$; with 2.5 ms ($S = 120$, $\lceil 120/48 \rceil = 3$),
$R = 48000/144 = 333\ \mathrm{s^{-1}}$. For a trigger that is not periodic in whole frames the rounding of $s$ can make
a trace start one frame early, and then the next trigger is taken instead.

`scope_feed` gives one ready trace per call. The live processor calls it until it has none, counts every trace into
the picture while the persistence is on, and publishes only the newest trace of each poll in the scope slot, since a
page draws only the newest.
The triggered spectrum (Section 14) takes that same newest trace, so that the spectrum and the trace on the page come
from one event. An untriggered trace (auto mode's, or free running's) is counted when it does not overlap the trace
counted before it.

### 24.2 The picture

For each of the first $\min(C, 8)$ channels of the stream ($C$ its channels) the engine keeps a buffer of $W \times H$
weighted hits: $W$ columns over the span and $H$ rows over the channel's level range $v_\mathrm{min}$ to
$v_\mathrm{max}$ (FS), row 0 at the top. Frame $i$ of a trace triggered at $t$ lies at column $x_i$ and row $y_i$,

$$
x_i = (i - t + p)\,\frac{W}{S}, \qquad y_i = (v_\mathrm{max} - v_i)\,\frac{H}{v_\mathrm{max} - v_\mathrm{min}},
$$

where $v_i$ is its value. The trigger therefore lies at column $pW/S$ in every trace, at the interpolated crossing and
not at a whole frame, and samples are joined by straight lines. What a pixel counts is a setting:

- **Once per trace.** In each column the trace's line runs from a lowest to a highest row; each pixel between them
  gets the trace's weight once. A pixel's value is how many traces passed through it, which shows jitter and rare
  events: a glitch seen in one trace of a thousand counts 1 where the steady waveform counts 1000.
- **Per sample (dwell).** Each interval between two samples adds its weight in all, shared among the pixels its line
  crosses in proportion to the time the line spends in each. Time runs linearly along the line, so a pixel's share is
  the range of the line's parameter, from 0 at one sample to 1 at the next, that lies in the pixel. A pixel's value is
  then the time the waveform spends in it, like the brightness of an analog oscilloscope: flat parts are brighter
  than fast edges. The part of a line outside the levels is not counted.

**Fading.** The hits of a trace weigh $w = e^{\lambda(u - u_0)}$, where $u$ is the trace's number (length in traces) or
its trigger time in seconds (length in seconds), $u_0$ that of the first trace since the last clear, and
$\lambda = \ln 255 / L$ for the length $L$. A hit $L$ traces or seconds older than another weighs
$e^{-\lambda L} = 1/255$ of it, one step of the byte the picture is sent in; $L \le 0$ is infinite persistence
($\lambda = 0$: every hit weighs 1). Giving new traces growing weights, instead of decaying the old ones at every trace,
gives every share below the same value as an exponential decay would, at the cost of one addition per pixel a trace
touches instead of one multiplication per pixel of the buffer. When $\lambda(u - u_0)$ passes 600, the buffer is
multiplied by $e^{-\lambda(u - u_0)}$ and $u_0$ moves to $u$, so that the weights stay below
$e^{600} \approx 4 \times 10^{260}$.

**The bytes.** The picture of a channel is sent as one byte per pixel,

$$
b = \mathrm{round}\!\left(255 \sqrt{\frac{h}{h_\mathrm{max}}}\right),
$$

with $h$ the pixel's weighted hits and $h_\mathrm{max}$ the channel's largest. The square root lifts rare pixels: a
pixel hit by 1 % of the traces reads $255\sqrt{0.01} = 25.5$, rounded to 26, rather than 3.

**The fade of the whole picture.** With a length in seconds the whole picture also fades while no trace comes, by

$$
F = e^{-\lambda(t_\mathrm{now} - u_\mathrm{last})},
$$

$t_\mathrm{now}$ being the capture time of the newest frame and $u_\mathrm{last}$ the latest trace's trigger time
($F = 1$ with a length in traces). $F$ is one factor for every pixel, so the engine sends the bytes $b$ above, without
it, and $F$ beside them (24.4), and the page applies it (24.5): it shows a pixel through the colour of index
$\mathrm{round}(b\sqrt{F})$. The engine's own faded byte would be $b_F = \mathrm{round}(255\sqrt{F h/h_\mathrm{max}})$.
With $x = 255\sqrt{h/h_\mathrm{max}}$ the unrounded byte, $|b - x| \le 1/2$, so before rounding the two differ by

$$
\left|\,b\sqrt{F} - x\sqrt{F}\,\right| \le \frac{\sqrt{F}}{2} \le \frac{1}{2},
$$

and after rounding by one step at most. Both round halves up: the engine truncates $y + 0.5$ (`vk_sqrt_u8`), and the
page's `Math.round` gives the same for $y \ge 0$. Over every share $h/h_\mathrm{max} = i/2047$ of a $64 \times 32$
picture at the fades 0.81, 0.5, 0.1, 1/255 and $10^{-5}$, 1003 of the 10 240 pixels lie one step apart and none
further (`dsp_checks`). Sending the fade apart is what lets the engine stop sending a picture that only fades (24.4).

A trace is not counted when it overlaps the trace counted before it (an auto or free-running trace can), when its
frames were overwritten in the ring before they could be copied, or when it contains a break; `skipped` counts these.

### 24.3 Command 39

| Code | Name | Arguments | Results | Effect |
|---|---|---|---|---|
| 39 | `PERSIST_SET` | `iargs[0]` width $W$ (16 to 1600, a multiple of 4), `iargs[1]` height $H$ (16 to 800), `iargs[2]` flags (bit 0 on, bit 1 per sample, bit 2 length in seconds), `iargs[3]` the channels (bit $c$ for channel $c$) whose level range becomes `args[2]` to `args[3]` (FS); `args[0]` the length $L$ in traces or seconds (0 or less: infinite), `args[1]` pictures per second of capture (0.5 to 100; 0 gives 10), `args[4]` a tag that the pictures carry back | `results[0]`: the generation | Takes the settings and clears the picture; without bit 0 the persistence is off and its buffers are freed. Channels not named keep their range ($\pm 1$ FS at start). Refused (`result_code` 3, the reason in `reply`) for a size or a rate out of range, a length that is not a number, or an empty range. The engine keeps the last settings and sets them again after a reopen of the input |

A scope setting (code 30) with another span or trigger position clears the picture, since its columns would mean other
times; other scope settings keep it, also when the scope was switched off (code 32) before them (plan Section 81.4). A client that wants different level ranges on different channels sends one
command per range, all but the last with tag 0.

### 24.4 The persistence slot

The results mapping (Section 10) has an eighth slot, `persist` (slot 7, the last of the directory's eight), of kind 8.
Its values are bytes, $W H$ per channel, channel after channel, row by row from the top; `points` counts 32-bit units,
$W H / 4$ per channel, and `max_points` is $1600 \times 800 / 4 = 320\,000$; `max_channels` is $\min(C, 8)$. `x0` is
the time of the first column's left edge from the trigger, $-p/f_s$ (s), `dx` the time of one column, $S/(W f_s)$,
`trace_frames` the span $S$, `end_index` the index after the latest trace counted and `trigger_channel` the scope's.
`flags` has bit 7 (`RESF_FILTERED`) as the scope's results have it, and bit 4 (`RESF_STOPPED`) once single mode has
taken its trace. Bytes 152 to 231 of the buffer header hold `PersistResultInfo` (`results_layout.h`):

| Offset | Field | Type | Content |
|---|---|---|---|
| 152 | `width` | 32-bit unsigned | $W$ |
| 156 | `height` | 32-bit unsigned | $H$ |
| 160 | `flags` | 32-bit unsigned | The settings' flags, as code 39's `iargs[2]` |
| 164 | `generation` | 32-bit unsigned | Incremented by every setting and every clear |
| 168 | `records` | 64-bit unsigned | Traces counted since the last clear |
| 176 | `skipped` | 64-bit unsigned | Traces not counted: overlapping, overwritten or broken |
| 184 | `length` | 64-bit float | $L$ (0: infinite) |
| 192 | `fade` | 64-bit float | $F$ (24.2) at the poll that published the picture; the bytes do not include it |
| 200 | `tag` | 64-bit float | The tag of the setting in force (code 39's `args[4]`) |
| 208 | `dropped` | 64-bit unsigned | Triggers accepted but lost because the scope's queue was full |
| 216 | `first_row` | 32-bit unsigned | The first of the rows any channel touched since the last clear |
| 220 | `end_row` | 32-bit unsigned | The row after the last of them: every byte outside `first_row` to `end_row` − 1 is 0 in every channel's picture; 0 and 0 when no row was touched (after a clear, or with every trace outside the levels) |
| 224 | `frames_held` | 64-bit unsigned | What the picture holds (`persist_held`). The scope's traces (layout version 9, plan Section 81): the last $L$ of them with a length in traces, those triggered within the last $L$ seconds of capture with a length in seconds, every trace since the last clear with an infinite length. The X-Y picture's frames (Section 33.5): those of the last $L$ seconds by frame number, the frames lost at a break left out, or every frame since the last clear with an infinite length |

The rows are the union over the channels of the row range each channel keeps as it adds hits (`persist_rows`); they
only grow until the next clear, so they may include rows whose bytes have faded to 0, never the reverse.

The engine publishes a picture at its next poll after a setting or a clear, and then at most at the rate of code 39,
counted in seconds of capture, while traces are counted. A picture that only fades (a length in seconds and no new
trace) is not published again: its bytes would be the same, and the page fades the latest picture itself from its
`fade` and the length (24.5). This rule's earlier form published, with a length in seconds, also while the picture
still faded, until its brightest pixel lay below half a step, which is now where the page stops redrawing. Measured by
`dsp_checks` (`check_persist_publishing`: the live processor polled every 2 ms of capture, a trace every 0.5 s, a
length of 2 s and pictures allowed 10 times a second): in the 5 s with traces the earlier rule published 48 pictures
(9.6 a second; none before the first trace at 0.25 s) and this one 10, one per trace (2 a second); in the 5 s after the
last trace the earlier rule published 43, the last 4.5 s after the trace ($2 \ln(2 \cdot 255)/\lambda$ with
$\lambda = \ln 255/2\ \mathrm{s}$), and this one none. The worst case costs a square root per pixel: $1600 \times 800$
pixels of 8 channels at 10 pictures a second would be $10^8$ a second, so the gateway asks for the plot's size rather
than the largest. Each picture is due one interval $1/r$ after the last one was due, $r$ being the rate of code 39, not
one interval after the poll that published it, so that polls coarser than the interval do not stretch it; after a
setting, a clear or a pause in the traces the schedule starts again from the next poll. The engine's main loop polls
every 2 ms, kept to the millisecond on Windows by a high-resolution waitable timer (`plat_sleep_ms_precise`): a plain
sleep there ends on the system timer's 15.625 ms tick, which held the scope's traces to about 64 a second and, with the
schedule restarted at every picture, 30 pictures a second to 22. The engine updates the channel peak and touched rows while adding
hits. Uniform rescaling preserves the peak order. Encoding takes a single pass over that row range, zeroes
untouched margins and skips empty groups of 16 pixels. The earlier two-pass encoder read 8 bytes per pixel twice; for $1168 \times 219$ pixels and two channels it cost the engine about 4 to 7 % of a core at 30
pictures a second, 9 to 12 % at 60 and 21 % at 100 on the Windows computer.

### 24.5 The gateway and the page

**Page to gateway.** `{"type": "persist", "on", "count": "record" | "sample", "length_by": "records" | "seconds" |
"infinite", "length", "width", "height", "ranges": [[v_min, v_max], ...], "seq"}`. The size is the plot area's in CSS
pixels, the width rounded down to a multiple of 4; each channel's range is the plot's vertical range divided by the
channel's factor (Section 22.6), so that the rows match the axis whatever the units; `seq` numbers the page's settings.
The page sends the message when any of these change, and Clear persistence sends it again.

**Gateway to engine.** One code 39 per distinct level range among the channels (usually one), the last with a new tag,
at the gateway's `--persist-rate` (10 pictures a second by default).
The gateway sends the settings again after a scope setting that differs from the one the picture was started under
(the trigger, span, position or trigger mode chosen; not Single's arming, nor the points asked for), so that a new
trigger, span or mode starts the picture again as on an oscilloscope, while Single trace, Run and Stop alone leave it
and single traces build up one by one (plan Section 81.4); and to every engine it finds, off as well, since an engine
keeps its last setting from an earlier gateway.

**Gateway to page.** Binary messages of kind 7 to the pages that ask for the view `persist` (the main page asks for it
with the scope): the 32-byte header of Section 8 (`kind` 7, `channels`, `points` $= W H$, `flags`, `x0`, `dx`), then
32 bytes (width, height, generation and flags as 32-bit unsigned integers; the traces counted and the page's `seq` as
64-bit floats), then, when the header's `flags` has bit 17 (131072) set, 24 bytes more, then the bytes:

| Offset | Field | Type | Content |
|---|---|---|---|
| 64 | fade | 64-bit float | $F$ at the picture's publication (24.2, the slot's `fade`); 1 unless the length is in seconds |
| 72 | rate | 64-bit float | $\lambda = \ln 255 / L$ per second for a length $L$ in seconds; 0 in traces and for infinite persistence |
| 80 | first row | 32-bit unsigned | The slot's `first_row`, at most $H$ |
| 84 | end row | 32-bit unsigned | The slot's `end_row`, at most $H$ |

The bytes then start at offset 88 instead of 64, and they are those of fade 1. The gateway sets bit 17 on every
picture; a page tells the two layouts apart by the bit alone: without it (a gateway from before these fields) the
bytes start at 64, carry their fade, and every row may be lit. Bit 17 is the second of the gateway's own flags, which
start at bit 16 (Section 8). When the header's `flags` has bit 16 (65536) set, the bytes are zero-run coded
(`gateway/src/zero_runs.h`): tokens of the number of zero bytes and the number of literal bytes that follow, both
unsigned LEB128 (7 bits per byte, least significant first, the high bit set on every byte but the last), then the
literal bytes, until the picture's $C\,W\,H$ bytes ($C$ = `channels`) are filled; a literal may hold gaps of up to two zeros, which a token of their
own would make longer. The other bits of `flags` are the engine's result flags. The gateway codes each picture once for
every page, in one pass (0.11 ms for a picture of $1168 \times 219$ pixels and two channels on the Windows computer,
0.14 ms on the Linux one), and sends it uncoded, without the bit, when the coding would be longer (a picture lit almost
everywhere). In the live measurements a picture of 511 584 bytes coded to 32 to 84 kB with a tone and 32 traces
(6 to 16 times smaller), 53 to 180 kB with infinite persistence and 9 to 25 kB with the input's noise alone
(performance_review.md, The persistence after its fixes).

When the header's `flags` has bit 19 (524288) set, which the gateway does on every persistence picture, the scope's
of kind 7 and the X-Y pictures of kind 9 (Section 33.5), 8 bytes more follow those of bit 17: what the picture holds
(the slot's `frames_held`: the scope's traces, plan Section 81; the X-Y picture's frames) as a 64-bit float at offset
88, and the bytes then start at offset 96. The count is a field, never coded or deflated
with the bytes.

When the header's `flags` has bit 18 (262144) set, the bytes after the header and its fields, as bits 16 and 17
describe them, are deflated in the zlib format (RFC 1950): the page inflates them first, with the browser's
`DecompressionStream("deflate")`, and then reads them as a picture without bit 18. A gateway built with zlib-ng
(`GATEWAY_ZLIBNG`, `gateway/src/picture_deflate.h`) deflates every picture at level 1 after its zero-run coding, and
sends it undeflated, without the bit, when deflating would not make it shorter; a gateway built without zlib-ng never
sets the bit. On the 48 pictures of performance_review.md ("The FFT engines and zlib on the Linux computer") level 1
made a picture of the default case 22.6 kB instead of 45.9 kB, for 0.21 ms more per picture on the Linux computer
(framework_plan.md, Section 73). Inflating is asynchronous in a browser: of pictures that arrive while one is inflated,
the page takes the newest, and drops a picture that finishes after a newer one has come; a picture that does not
inflate is left out, with a warning on the page's console. The gateway forwards only pictures that carry its latest
tag. The state message has
`persist`: the settings, `message` (the engine's reply) and the latest picture's `records`, `skipped` and `dropped`.

**Page.** The main page draws a picture only while it carries the page's latest `seq`, scaled to the plot from `x0` over
$W\,dx$, in place of the newest trace. A pixel is shown through the colour of its index $v$, the byte $b$ as sent
faded by the page (below): $v = \mathrm{round}(b\sqrt{F(t)})$. In the channel's colour its opacity is $v/255 \approx
\sqrt{F h / h_\mathrm{max}}$; with the colour map (the spectrogram's) the share $s = (v/255)^2$ picks the colour and the
opacity is $\min(1, s/0.2)$, so that pixels below a fifth of the brightest fade into the background.

*The page's fade.* The page takes a picture's fade from the moment the picture came, on its own clock
(`performance.now()`): $t$ seconds later it is

$$
F(t) = F\,e^{-\lambda t},
$$

$F$ and $\lambda$ as the message carries them, which is the fade the engine's own picture of $t$ seconds later would
have had (the picture reaches the page later than the engine published it, by the gateway's pass and the connection,
and the fade lags by the same, as every frame does). It applies the fade to the colour tables, not to the pixels: entry
$i$ of each channel's table of 256 colours becomes the colour of entry $\mathrm{round}(i\sqrt{F(t)})$ (`Math.round`),
256 lookups per channel, and the picture is coloured through these tables as through the plain ones. The pixels shown
are within one step of the engine's faded bytes (24.2). A picture whose rate is above 0 asks for the next frame each
time it is drawn, so that it fades smoothly at the page's own redraws (at most as often as the Display setting allows,
Section 9.7), until $\mathrm{round}(255\sqrt{F(t)}) = 0$: the brightest byte of a picture with traces is 255, so from
then on every pixel is dark, and the page asks for no more frames (after $\ln(4 \cdot 255^2)/\lambda = 2.25\,L$ from
the latest trace, 4.5 s for $L$ = 2 s). A colouring is skipped when the index map $\mathrm{round}(i\sqrt{F})$ is the
one drawn last. While the plots are held (Hold plots, `running` false), the fade stops at its value when the page
first draws them held and no frame is asked for; when they run again, the fade is that of the time since the picture
came.

*A picture sent again.* The gateway sends its newest picture to a page that asks for the view again (`views`, Section
8), as when the tab shows again. A picture with the `seq`, generation, traces counted, size and fade of the one the
page holds is that same picture, since the engine publishes no two pictures with the same generation and traces
counted, and it keeps the moment the first copy came, so that its fade runs on. A picture published while the tab was
hidden reaches the page only when the tab shows again, $T$ seconds after its publication: the gateway, sending it from
its cache, puts in that page's copy the fade multiplied by $e^{-\lambda T}$ for the $T$ seconds it held the picture
(Section 8.11), so that the page's fade runs on from the engine's of that moment. A picture that waits in a page's
queue (held for the page's rate, or behind other messages on a slow link) is not aged, and shows brighter by
$e^{\lambda T}$ in $F$ for its wait $T$ until the next picture comes. A page newly opened does not meet this: it sends
its own settings, which start the picture again under its `seq`.

*Only the rows touched.* The page keeps the band of rows its image of the picture may have lit. A new colouring (a
new picture, a step of the fade, another colouring) clears that band in the image, paints the new picture's lit bytes,
which all lie in its rows touched (an uncoded picture is read only there; a coded literal outside them would widen
them), and uploads only the union of the old and the new band, with `putImageData`'s dirty rectangle
(`putImageData(image, 0, 0, 0, top, W, rows)`), rather than clearing and uploading the whole image. A fully faded
picture uploads its band once more, cleared, and then nothing. A picture without bit 17 has every row in its band.

The page colours a picture when it first draws it (of several pictures between two frames of the display only the
newest) and at each step of its fade, straight from the zero-run coding so that the runs of zeros are never visited,
each byte through a table of its 256 colours, onto one canvas for all channels, which it keeps while the picture's size
stays; where two channels light the same pixel, the
later channel's colour goes over the earlier one's (source-over without premultiplying, with $c_1$, $\alpha_1$ the
earlier channel's colour component and opacity and $c_2$, $\alpha_2$ the later one's:
$\alpha = \alpha_2 + \alpha_1 (1 - \alpha_2)$ and each component $(c_2 \alpha_2 + c_1 \alpha_1 (1 - \alpha_2))/\alpha$, rounded), as one channel's
layer drawn over the other's. While a picture is shown, a scope frame alone does not redraw the scope, since its trace
is not drawn; the pictures redraw it, at most about 10 times a second, and a picture that fades with time at each
frame the display allows while it fades. The controls sit in the
scope's side panel, explained behind an information icon: Persistence (Off, 8, 32 or 128 traces, 0.5, 2 or 10 s,
Infinite), Counts (once per trace, per sample), Colouring (channel colour, colour map) and the button Clear persistence.
The scope's heading counts the traces in a box of its own beside the run state while persistence is on.

### 24.6 Checks

`dsp_checks` (`check_persistence`, and the scope modes of `check_trigger`): with every trace, every trigger of a
piece becomes a trace (999 rising edges and 999 generator triggers in one piece of 1 s, read 64 per scan), and with one
trigger at a time such a piece gives one; normal mode on a clean 1 kHz sine fed in blocks of 480 frames with a span of
two periods gives one trace per block, 100 in 1 s, with one trigger at a time, and with every trace a trace at every
trigger whose trace does not overlap the one before, 499, as the rule applied to the detector's own times gives;
refused sizes and ranges; a hit 8 traces old over a fresh one, $1/255$ (error $1.7 \times 10^{-18}$); in
seconds the same at 0.5 s, the fade $1/255$ 0.5 s after the latest trace and the engine's faded brightest byte then 16
(what the page's fade must show), and the rows touched, 8 to 24; the page's fade rule $\mathrm{round}(b\sqrt{F})$
against the engine's faded bytes over every share $i/2047$ at five fades, one step apart at most (1003 of 10 240 pixels
one step apart); rescaling
(the weights' origin moved to trace 109) keeps the shares (255 to within $2.8 \times 10^{-12}$); once per trace, a step
hits 93 pixels once each and fills its column from row 1 to row 30; the bytes 255 and 180 for $h/h_\mathrm{max} = 1$
and $1/2$; per sample, 639 intervals in all, a flat pixel 10 (the time of ten intervals in its column), a row the step
crosses whole $1/28.8$ of its interval, and a line leaving the levels only its time inside them (324.01).
`check_persist_publishing`, through the live processor and the results mapping, polled every 2 ms of capture with a
pulse every 0.5 s, a length of 2 s and 10 pictures a second allowed: 10 traces in 5 s and one picture per trace (10),
none in the 5 s after the last trace; the last trace's picture published 8 ms after its trigger with the fade
$e^{-\ln 255 \cdot 0.008 / 2} = 0.978$ (to $10^{-12}$), its bytes unfaded (the brightest 255), its rows touched 8 to 16
(`first_row` 8, `end_row` 17) and no lit byte outside them; a clear publishing one empty picture at the next poll
without traces (rows 0 and 0, fade 1).
`core_checks` (`check_live_persist`), through the live processor and the results mapping: 333 traces of a 1 kHz tone
with a span of 120 frames, the metadata and geometry, the trigger's column at 255 on both channels, nothing above
0.3 FS, a scope setting with the same span keeping the picture and another span clearing it, and off freeing the
buffers. `frontend/checks/layout_check.py` compares `PERSIST_INFO` with the compiled `PersistResultInfo`. Live,
`frontend/checks/persistence_render_check.py` plays a 1 kHz tone at −20 dBFS through the default output and drives the
page in a headless Edge: with the generator trigger and a span of 2 ms the page receives pictures of the plot's size,
498.5 traces are counted per second against the 500 of the rule, the per-sample and seconds settings are flagged, the
picture has faded to 0 two seconds after the scope stopped, and the page raises no JavaScript error.
`gateway/checks/zero_runs_check.cpp`: codings worked out by hand byte by byte (3 zeros, 5 6 0 7, 3 zeros, 9 codes to
`03 04 05 06 00 07 03 01 09`; a run of 20 000 zeros takes the three-byte count `a0 9c 01`), round trips of pictures of
$1168 \times 219$ pixels and two channels (a tone's band; noise lit everywhere, which codes to $N + 4$ bytes for the $N$ bytes of the picture; and
an all-dark picture, 4 bytes), the decoder refusing a coding cut short, filling too few or too many bytes, or a count that
never ends, and the time to code a picture (at most 1 ms). `frontend/checks/page_logic_check.js` (persistence
pictures): the page's decoding of the same hand-worked codings, a coded and an uncoded picture fed through the
connection with every pixel against the formulas above (channel colour and colour map, channel 2 over channel 1), the
canvas kept for a second picture of the same size and replaced for another size, a scope frame drawing nothing while a
picture is shown, and the views asked for while the tab is hidden and shown again; with bit 17, on a clock and
animation frames of the check's own and a canvas that keeps only the rows each upload names: the fade, rate and rows
as sent; one channel's opacities $\mathrm{round}(b\sqrt{F(t)})$ in its colour at arrival ($F$ = 0.9) and 0.25 s later without a
new picture, each within one step of the engine's faded bytes (18 and 17 of 96 pixels one step apart), and the colour
map faded through its table; a new canvas uploading only the rows touched (3 to 6), a picture of rows 5 to 8 after it
uploading the union (3 to 8) and showing everywhere; a picture left alone fading at frames 100 ms apart until the frame
of 4.6 s (the first after $\ln(4 \cdot 255^2)/\lambda$ = 4.500 s), then asking for no frame, its rows uploaded cleared;
a picture of rate 0 asking for no further frame; held plots keeping the fade where it was; and the same picture sent
again keeping the moment it first came (its fade $e^{-1.5\lambda}$ 0.5 s later), a picture with one trace more starting
from its own. Measured live,
`frontend/tools/persist_measure.py` compares the traces counted per second of capture with the trigger's rule and
reads the skipped and dropped counts and the pictures published and received (performance_review.md).

## 25. A filter on each generator source

The contract of `framework_plan.md`, Section 31, with the user's decisions of its Table 63: Tonebench's generator filter
realised in the engine. Each generator slot can carry a filter that shapes what plays in it. Periodic sources are
filtered exactly when they are built or retuned, so that they start in the filter's steady state; sweeps and continuous
noise, which have no period, go through a streaming filter in the render thread. The filter acts on everything that
plays in its slot, measurement runs included, and nothing divides it out. The level a source is set to means its level
before the filter.

### 25.1 Filter slots

There are 13 filter slots, numbered $f$: tones 0 to 3 are $f = 0$ to 3, source numbers 0 to 7 are $f = 4$ to 11, and
the FRA's reserved source (`kFraSourceSlot`) is $f = 12$. A slot's filter applies to every source that plays in that
slot while the filter is set, from the generator's pages or from a run: the level sweep plays on tone 0, the FRA's
stepped sine and sweep on slot 12, the output-to-input offset's burst on the free source it takes, and the feedback
controller acts on its tone. A filter is kept in its slot when the source stops and applies again when the slot plays
next, until it is switched off.

A filter is a cascade of at most 48 second-order sections, of which the last $P \le 8$ may form a parallel group (the
cascade's output enters each, and their outputs add, as in the input filter's step-invariant Bessel form, Section 20.1),
followed by an optional FIR of at most 4095 taps of any length and shape (the gateway combines the FIR blocks into
one; plan Section 64). Its
transfer function is $H(z) = H_\mathrm{ser}(z)\,H_\mathrm{par}(z)\,H_\mathrm{fir}(z)$ (plan, Eq. 86). Sections run in
direct form II transposed with 64-bit state, as the input filter's do.

### 25.2 How each source kind is filtered

| Kind | Path | What the engine does |
|---|---|---|
| Tone (codes 20, 21; the controller's tone) | Exact | Plays $A\,\lvert H(f)\rvert \sin(\varphi + \arg H(f))$ (plan, Eq. 87). The tone's own phase, the reference of the lock-in, the FRA, the controller and the scope's generator trigger, stays unfiltered. $H(f)$ is evaluated again in the render thread at every change of frequency (retune, bin lock, the controller's frequency actuator), and $\lvert H\rvert$ and $\arg H$ move to their new values over the ramp of a level change. |
| Stepped sine (the FRA) | Exact | Each step $k$ plays with $\lvert H(f_k)\rvert$ and $\arg H(f_k)$, computed when the source is built; the pilot burst is filtered as a periodic sequence of its own length. |
| Wave (square or pulse, triangle, sawtooth) | Exact | Played by harmonic synthesis (the table's harmonic mode) instead of the band-limited edges while filtered: the wave's harmonics $C_k$ of plan Eq. 89, each times $H(kf)$ (plan, Eq. 88), up to $0.45 f_s$ with the harmonic mode's fade above $0.40 f_s$. Built on the command thread; a change of its frequency builds it again there. |
| DC | Exact | Plays its value times $H(0)$. |
| Table played frame by frame (periodic noise, multitone, maximum-length sequence) | Exact | The table of $L$ frames is filtered circularly: its DFT times $H(k f_s/L)$, transformed back in 64-bit (plan, Eq. 90). Built on the command thread. |
| Table played by phase (harmonic, linear, cubic) | Exact | Its harmonics times $H(kf)$, played by harmonic synthesis. |
| White noise, pink noise, sweep, and any later kind without a period (the pass-through of plan Section 30) | Streaming | The source's samples, its envelope included, pass through the sections and the FIR in the render thread before they are added to the output channels; the state starts at zero with the source. The FIR may have at most 1023 taps for these kinds (plan, Eq. 92); a longer one is refused for them. |

Envelopes (the ramps in and out, bursts) multiply the filtered waveform of an exact source, so it starts in the
filter's steady state, without the transient the streaming filter would give (plan, Eq. 91). A change of filter while a
source plays starts at the next render block and keeps the output continuous: a tone's and DC's response moves to the
new one over the ramp of a level change (`--ramp-ms`); a wave or table built again replaces the old one, frame for
frame in phase, with the cross-fade of a source replaced by code 40; a streaming source runs the old and the new filter
side by side for the ramp, the new one from zero state, and cross-fades from the first's output to the second's. While
the FRA runs, its slot's filter cannot be changed.

### 25.3 Commands

These codes extend the table of Section 5, beside the input filter's codes 90 to 92 (codes 44 and 45 are the
pass-through's, Section 23). The target is the filter slot $f$ of Section 25.1. A filter is staged section by section
and eight taps at a time under a load number, then applied.

| Code | Name | Target | Arguments | Results | Effect |
|---|---|---|---|---|---|
| 93 | `GEN_FILTER_LOAD` | filter slot $f$ | `args[0..4]` $b_0, b_1, b_2, a_1, a_2$ ($a_0 = 1$), `iargs[0]` the section's index (0 to 47), `iargs[1]` load number | none | Stores one section in the staging area of the load; a new load number starts the staging afresh |
| 94 | `GEN_FILTER_TAPS` | filter slot $f$ | `args[0..7]` eight taps, `iargs[0]` the index of the first, `iargs[1]` load number | none | Stores taps in the staging area; taps past the FIR's length are ignored |
| 95 | `GEN_FILTER_APPLY` | filter slot $f$ | `args[0]` the sample rate the filter was designed for, `iargs[0]` sections $S$, `iargs[1]` load number, `iargs[2]` parallel $P$, `iargs[3]` taps $L$ (0 to 4095, any shape) | `results[0]` output index from which it acts | Sets the slot's filter from the staging area of that load and applies it to a source playing there. Refused (`result_code` 3, the reason in `reply`) when a section or tap is not staged under the load number, a section is not finite or not stable, $S > 48$, $P > 8$ or $P > S$, $L$ above 4095, the rate is not the output's, a streaming source plays in the slot and $L > 1023$, or the slot is the FRA's while it runs |
| 96 | `GEN_FILTER_OFF` | filter slot $f$ | none | `results[0]` output index | Removes the slot's filter; a source playing there continues unfiltered from the next render block |

All four answer `result_code` 1 without an output stream, 2 for a filter slot above 12, and 4 when the output queue is
full. A source started in a slot whose filter cannot apply to it (a streaming kind with $L > 1023$) is refused by its
own command (codes 40, 70, 73) with `result_code` 3 and that reason. The pass-through and the control outputs
(kinds 11 and 12 of code 40, Section 23) are streaming kinds and take their slot's filter like a noise. Code 43 (`SOURCE_STATUS`) gains `results[2]`: bit $f$ set while slot
$f$ has a filter. A new output stream or sample rate removes every filter (the gateway loads them again, designed for the
new rate).

As built (`engine/src/gen_filter.h` and `gen_filter.cpp`), the engine settles what the table leaves open. Code 93
refuses a section index outside 0 to 47 ("section index out of range") and code 94 a negative first index ("tap index
out of range"); taps at index 4095 and above are ignored. Codes 95 and 96 refuse, in this order, with these replies:
"sections: 0 to 48", "parallel sections: 0 to 8", "more parallel than sections", "taps: 0 to 4095",
"designed for another rate", "not all staged under this load", "section not finite or stable", "an FIR tap is not
finite", "the FRA runs in this slot" (from the run's start until the engine has collected it) and "streaming kind: over
1023 taps"; codes 40, 70 and 73 refuse a streaming source with the last. A slot above 12 answers `result_code` 2 with
"filter slot out of range". Each slot has its own staging area, so that two slots can be loaded at once, and it stays
after an apply. `results[0]` of codes 95 and 96 is the output ring's write count when the command is answered, as for
code 40. A streaming source plays in the slot, for the refusal of more than 1023 taps, when code 40 started one there,
no code 41 (nor the end of its client) has switched it off, and the render thread has not yet taken the start or
reports the slot playing.

Code 96 is a change to $H = 1$ like any other change of Section 25.2: it starts at the next render block and is complete
one ramp later (a tone's and DC's response moves to 1, a wave or table is built again without the filter, a streaming
source cross-fades to its unfiltered value). Code 96 on a slot without a filter succeeds and does nothing. While an
urgent stop settles, codes 95 and 96 set the slot's filter but build nothing again, since the stop ends what plays. A
wave or table built again keeps its burst (code 42), whose cycle starts again at the replacement. A second change of a
streaming source's filter during a cross-fade waits until that cross-fade has ended, and a third replaces the waiting
one. Inside the engine a filtered wave plays as a table's harmonic mode, and a table played frame by frame carries its
level in the filtered table, so that the output is rounded once. A tone's response moves by its magnitude and its
phase, the phase the shorter way round, each along the ramp's raised cosine; DC plays $\lvert H \rvert \cos(\arg H)$
along the same move, so that a change of sign passes through zero. A change of frequency by code 20 cross-fades into a
new tone that starts at the response at its own frequency; a retune by the controller moves the response.

After a streaming source's own end (its ramp-out, or a sweep's last frame) its filter's free response plays on exactly
for $L - 1$ frames and, when the filter has sections, then fades out over the ramp, so that the end does not step. The
source keeps its place in the generator for those frames; an urgent stop cuts them.

Every method of the FRA measures the filter times the device, as the user decided. The stepped sine's reference is the
generator's phase, which the filter does not change, and each step plays with $\lvert H(f_k)\rvert$ and
$\arg H(f_k)$. A swept or periodic run (code 73) deconvolves its whole record by a reference. Without a recorded
reference input and without a filter on slot 12, that reference is still the rendered output ring, as in Section 8.5.
With a filter on slot 12, `fra_start` renders the excitation itself, from the source the generator will play and
before the filter is attached, alone on one channel and over the excitation's frames (`fra_excitation_reference`).
The worker divides by that copy in place of the ring's frames, at the same place on the input's time line. Such a
deconvolution holds only if what plays is the excitation filtered linearly, from zero state at its start and with its
free response after its end. So with a filter, the FRA's periodic excitations (periodic noise, MLS) take the streaming
filter, as its sweep does, instead of the exact circular filtering of Section 25.2. The circular filtering starts in
steady state and leaves no tail, which a deconvolution reads as an error between the period's lines: the check
measured an error of about 4 relative there. The streaming filter's free response then plays on exactly for as long
as the run records after its excitation (its tail and the search for the device's delay) before it fades. A cancelled
run fades it at once. Both swept and periodic excitations are therefore held to 1023 taps, with the reply "streaming
kind: over 1023 taps" from code 73. A recorded reference input measures the device alone, since it records the filtered
excitation; that is inherent.

When other sources play on the excitation's outputs, the ring's reference included them, so the run took them as part
of the stimulus. The rendered excitation holds the excitation alone. The other sources then reach the response only,
as an interference that the deconvolution does not explain. They add to the measured response wherever they have power,
as noise or extra lines, rather than cancel out. Without a filter nothing changes. The gateway's warning when sources
share the excitation's outputs (Section 8.5) applies all the more with a filter.

### 25.4 The gateway

The gateway designs every filter (`frontend/scm_client/genfilter.py`) and loads it with codes 93 to 95. A filter is an
ordered list of blocks, each with `kind` and `bypass`:

| Kind | Fields | Design |
|---|---|---|
| `highpass`, `lowpass` | `type`, `order`, `corner_hz` | As the input filter's (Section 20.5): Butterworth, Bessel (bilinear), Bessel (step-invariant, low-pass only, the parallel group; one per filter), Gaussian FIR (low-pass only) |
| `peaking` | `freq_hz`, `q`, `gain_db` | Audio EQ Cookbook peaking section |
| `notch` | `freq_hz`, `q` | Cookbook notch |
| `lowshelf`, `highshelf` | `freq_hz`, `q`, `gain_db` | Cookbook shelves |
| `graphic` | `bands_per_octave` (1 or 3), `gains_db` | Peaking sections at the IEC 61260-1 base-10 centres (10 octave bands from 31.5 Hz, or 31 third-octave bands from 20 Hz), each with the $Q$ of plan Eq. 93, so that neighbours cross where each is at half its gain in dB; a band at 0 dB adds no section, a band whose centre is at or above $0.45 f_s$ is left out and named in `problems`; gains within $\pm 18$ dB |
| `response` | `points` ($[f, \mathrm{dB}]$ in rising frequency), `taps` (odd, 15 to 4095, default 255) | Linear-phase FIR as SciPy's `firwin2` makes it: the wanted level, linear in dB against log frequency and held beyond the first and last points, sampled at $k f_s/M$ with $M$ the smallest power of two not below $4L$, transformed back, moved by $(L-1)/2$, cut to $L$ taps and weighted by a symmetric Hann window (plan, Eq. 94) |
| `coefficients` | `form`, `fs_hz`, `gain`, `label`, and `sos`, `zeros` and `poles`, or `fir` (Section 32.1) | Coefficients designed by another tool at the output's rate: second-order sections, zeros and poles paired into sections as SciPy's `zpk2sos` pairs them, or FIR taps of any length and shape; its sections join the cascade and its taps the FIR (Section 32.2) |

The sections are the blocks' sections in the blocks' order, then the parallel group; the FIR is the convolution of the
FIR blocks' taps. A design that exceeds a limit of Section 25.1 is refused with the block that exceeds it named.

**Page to gateway**: a message of type `genfilter` with `slot` (`tone0` to `tone3`, `source0` to `source7`, `fra`),
`action` (`preview`, `apply`, `off`) and `blocks`. A preview is designed and answered to that page alone as
`genfilter_view`: `slot`, `fs`, the design's `summary`, `sections`, `taps`, `delay_ms` (the FIR's, plan Eq. 95; null for an FIR that is neither symmetric nor antisymmetric, Section 32.2),
`problems`, the plots `f`, `mag_db`, `phase_deg`, `gd_ms` on a log grid of 600 points from 10 Hz to $0.45 f_s$ with
the frequency of every complex zero and pole of the sections, and of the parallel group's poles, added from its angle
in the $z$-plane (a notch's null, or a narrow peak or cut, lies between the log grid's points, 1.29 % apart, and shows
in full only at its own frequency; at a point on a section's zero `mag_db` is −300, the floor, and `phase_deg` and
`gd_ms` are null, the phase being unwrapped over the other points), and `roots`, the
poles and zeros for the editor's map (plan, Section 32.6): `poles` and `zeros` as $[\mathrm{Re}\,z, \mathrm{Im}\,z,
\mathrm{block}]$, each serial section's from its own numerator and denominator and the parallel group's poles from its
sections' denominators; `parallel_zeros`, true when the parallel group's zeros are left out (they are not computed,
plan Section 27.3); `fir_zeros`, the FIR's $L - 1$ zeros, counted and not listed; and `blocks`, per block with roots
its `block`, `kind`, `poles` and `zeros` as lists of `{f, q, real, n}` for the roots with $\mathrm{Im}\,z \ge 0$: the
natural frequency $f = \lvert s \rvert/2\pi$ of $s = f_s \ln z$ (plan, Eq. 99), $Q = \lvert s \rvert/(-2\,\mathrm{Re}\,s)$
for a complex root left of the frequency axis (otherwise null), whether $s$ is real, and how many equal roots there
are. Within a block, roots at $z = 0$ cancel in pairs, a zero there against a pole there (an odd order leaves one in
each of two sections), and a root still at the origin is listed in `poles` or `zeros` but has no natural frequency,
since $\ln 0$ has no image in the $s$-plane. Apply loads it
into the engine; off removes it. **Gateway to page**: the state's field `generator.filters`, per slot with a filter:
`blocks`, `summary`, `sections`, `taps`, `delay_ms`, `streaming_ok` (false when $L > 1023$), and `message`. After a new
engine, output stream or sample rate the gateway designs and loads every slot's filter again.

As built, the gateway settles what the table leaves open: a cookbook section's frequency lies from 0.1 Hz to
$0.45 f_s$, its $Q$ from 0.1 to 100 and its gain within $\pm 30$ dB; a response has 1 to 256 points with levels
within $\pm 60$ dB; a graphic block gives one gain per band. A view also carries `output` (false without an output
stream, when it is designed at the rate seen last, or 48 kHz), `ok`, `parallel` and `streaming_ok`; a refused design
has `ok` false and its reason first in `problems`, while a graphic band left out is a problem that does not refuse.
`phase_deg` is the phase less a linear-phase FIR's constant delay $(L-1)/(2 f_s)$, which `gd_ms` includes; an FIR that
is not linear phase keeps its own delay in `phase_deg` (Section 32.2). Each entry of
`generator.filters` also carries `parallel`, `fs`, `loaded` (the engine has it for the present output stream) and
`in_engine` (the slot's bit of code 43, null before the first status), and `generator.filter_messages` holds the last
reply of every slot, also of one whose filter was refused or switched off. Apply with no blocks is Off; with every
block bypassed the gateway sends code 96 and keeps the blocks. A design, or a code 95, that is refused leaves the
previous filter. Without an engine or an output stream an applied filter is kept and loaded when one appears. The
loads of all slots go one after the other, each under a new load number. A load again that the engine refuses with
`result_code` 3 waits for the next output stream or rate; one that met no output stream or a full queue (1, 4) is
tried again at the next check, a quarter of a second later.

**Rows** (Section 25.5). The gateway keeps the rows the user added, as it keeps its other generator settings. Two source
slots are the inputs' rows: `source6` plays input 1 and `source7` input 2, each the pass-through of Section 23 (kind 11)
from the start, from the filtered ring, at 0 dB, on the output of its number, set up but not playing (`on` false) until
the user switches it on. A `source` message to them takes every setting but the kind and the input, which stay; Add
never takes them, Remove and Convert are refused, and the offset measurement of Section 8 takes its free slot below
them. **Page to gateway**: `{type: "generator_rows", action, slot, kind}` with `action` `add` (no `slot`), `remove` (the
row's `slot`) or `convert` (the row's `slot` and the `kind` chosen: `sine` or a source kind of code 40). Add takes the
first tone slot `tone1` to `tone3` that no row shows, as a sine, and otherwise the first such source slot with its kept
settings; it is refused when every tone and source slot has a row ("every tone and source slot has a row"). Remove stops
the slot if it plays (code 21 or 41), sends code 96 if it has a filter, and drops it from the rows added; the slot keeps
its settings, and `tone0` and `fra` cannot be removed ("the tone generator and the FRA stimulus stay"), nor an input's
row ("an input's row stays; its On box switches it off"); a slot that cannot be stopped or whose filter stays on keeps
its row, and its message says "refused: it still plays, so the row stays" or "refused: its filter is still on, so the
row stays". Convert of `tone0`, `fra` or an input's row is refused ("this row has no choice of kind"). Convert of a
source slot to `sine`, or of a tone slot to a source kind, takes the first free slot of the other sort and, in one step:
stops the old slot if it played; carries over the frequency, the level (a sine's peak in dBFS and a source's level in
dBFS, as each defines it), the phase and the outputs (a tone has no ramp of its own to carry); gives a source its new
kind, the kind's own sub-kind starting at its default when the kind changes; applies the old slot's blocks to the new
slot and sends code 96 to the old one; starts the new slot if the old one played; and puts the new slot in the old one's
place among the rows added. With no slot of that sort free it is refused, and the row's message (the tone's or the
source's `message`) says why ("refused: no free tone slot (tones 2 to 4); remove a row first", or the same with "source
slot (sources 1 to 8)"). **Gateway to page**: the answer `{type: "generator_rows_reply", action, ok, slot, from,
message}` to the asking page alone, `slot` being the row's slot after the action (the new one after a convert, the added
one after an add), which the page then opens; and the state's field `generator` gains `rows`, the slots shown in their
order (the inputs' slots, `tone0`, the rows added, every other slot that plays or has a filter, `fra`), `inputs`, the
inputs' slots with input 1 first, `added`, the rows added, and `engine_slots`, the slots whose bit of code 43 is set
(null before the first status). A slot whose bit is set without a filter the gateway knows, such as one loaded before
the gateway started, counts as having a filter.

### 25.5 The pages

The Generator page's block diagram shows the rows of `generator.rows` (Section 25.4): the tone generator (tone 0) first,
which stays a sine and cannot be removed, and the FRA excitation last, both always; between them the rows the user added
and every other slot that plays or has a filter, so that nothing plays unseen. Each row has a filter box between its
block and the output buses, on the row's wire, which is drawn through it in the accent colour while the row plays. The
box reads "No filter", dimmed, or a short summary of the active blocks ("High-pass 20 Hz, peaking 1 kHz +6 dB") over a
second line with the sections, the taps and the FIR's delay; its second line starts with "Not loaded" as a warning when
the engine does not have the filter ("Not loaded · 2 sections, 255 taps, 2.66 ms"), so that the ellipsis never cuts the
warning; the box says so when every block is bypassed, and warns of a filter the engine reports that the gateway does
not know ("Filter of an earlier session", with "Off or Apply replaces it." in its title). Each line is cut with an
ellipsis where the box is too narrow, and the box always has a title: the gateway's full summary (with "(not loaded)"),
or what the box says. At its right end a box with an active filter draws the applied filter's magnitude, small and
without axes: 48 × 36 px, three times the limiter's symbol, the frequency on a log axis over the preview's span (10 Hz
to 0.45 $f_s$) and the level from +12 dB at the top to −60 dB at the bottom, clipped; a notch's null is a point of
the preview's grid (Section 25.4), so a notch of any width reaches the bottom. Each pixel column holds the
lowest and the highest level of the points it covers, so that a notch narrower than a pixel shows, and the curve is
dimmed while the engine does not have the filter. The page asks for the curve as a `genfilter` preview of the applied
blocks (Section 25.4) and keeps an answer only when its summary is the applied filter's. The gateway keeps one waiting
preview per page, so the page asks for one slot at a time and only while the editor is shut; with the editor open, its
slot's curve comes from the editor's own preview once that shows the applied blocks. An answer that misses, or does
not come within 3 s, is asked for once more, and after a second miss the box stays without a curve. The box keeps the
curve's room from the moment the filter is applied, and its text gives way to it with its ellipsis; the curve has a
fixed size, clips what it draws and lies outside the box's flow, and every point of its line lies 1 px inside its
edges whatever an answer holds, so that it never moves or widens the box, the diagram or anything beside it. A click on the box opens the filter editor for that slot beside it, a non-modal dialog: the block
list (add a block of any kind, its fields, bypass, move up or down, remove), the response of the blocks being edited
(magnitude, phase and group delay, from previews), the map of their poles and zeros with each block's roots listed under
it, and Apply, Off and Close. The editor is `frontend/web/genfilter.js`, with the block list of `filterblocks.js` and
the map of `polezero.js`, which the Generator page loads before it; its explanations sit behind information icons
(Section 9.3). The map draws `roots` in one of five planes, chosen in its head: the s-plane in hertz with a logarithmic
radius from 0.1 Hz at the centre to $f_s/2$ at the edge (the first), the s-plane with a linear radius of 100 Hz, 1 kHz
or 10 kHz (roots beyond it counted), or the z-plane with the unit circle; poles are crosses, zeros circles, and roots on
one place are drawn once with their count. Under it, one line per block, for example "1. High-pass: poles 20 Hz Q 0.541,
20 Hz Q 1.31; zeros 0 Hz ×4", and what the map leaves out. The dialogs and the FRA page have no filter line: the
excitation's filter is set from its box.

**The inputs' rows.** The rows of `generator.inputs` come first, named Input 1 and Input 2, one for each channel the
input stream has and any other that plays, so that nothing plays unseen. Each input's row is fed by a straight line from
the diagram's left edge, which starts at the input's symbol (a microphone and the input's number) level with the
row; the blocks, filter boxes and output buses move right by the line's length. The line is drawn in the accent
colour while the row plays. An input's row has an On box, Settings, a filter box and its crossings with the outputs like
every row, and no remove button. Its settings open the source dialog without Kind and Input: Signal (filtered or
raw), Gain, Ramp and the pass-through's box (Section 23.6). The Kind list of the other source rows does not offer
the pass-through, unless the slot already plays one. An information icon by the diagram's heading says what the
inputs' rows do.

An Add button below the last row asks the gateway for a row: a free tone slot (Tone 2 to 4) as a sine if one is free,
otherwise a free source slot (Source 1 to 6) with its kept settings, and the new row's settings open at once. Add is
disabled, with the reason behind an information icon, when every tone and source slot has a row. Each row but the
tone generator and the excitation has a remove button (×) in its head, which stops its signal, switches its filter off
and hides it; the slot keeps its settings for its next use. One list of signals serves every added row: the tone
dialog of Tone 2 to 4 has a Kind list with Sine and the source kinds, and the source dialog's Kind list offers Sine.
Choosing Sine for a source, or another kind for a tone, moves the row to a free slot of the other sort, its settings
and its filter with it (Section 25.4), and the row takes that slot's name ("Tone 3", "Source 2"), so that the lock-in
page's tone numbers still match; its settings open in the other dialog. With no slot of that sort free the choice is
refused, the Kind list returns to what the row plays, and the row's message says why. The tone generator's dialog has
no Kind list.

As built, the editor also has Revert, which takes back the applied blocks. Its status lines (applied, design,
problems, the roots' list, note and the gateway's reply) keep no room (the user's choice, reversing ui_audit.md,
GEN-18): each takes none while empty and grows to its full text, wrapped, its text also as title (`.gf-line`,
`generator.css`). The block list takes the height its blocks need and does not scroll on its own; the dialog as a
whole scrolls when it is taller than the window, with Apply, Revert and Off kept at its bottom over the blocks
scrolling under them (the dialog's bottom padding moved into their row), and Close, the glyph in its title bar, kept
at its top (Section 9.10).
It opens beside its filter box unless that covers an open
settings dialog; then right of that dialog, left of it, or at either window edge, the first place that covers none, else
the one that covers least. A settings dialog opened later moves it clear (`GenFilter.avoidDialogs`). It keeps each
slot's blocks being edited while the page is open, and blocks not changed there follow a filter that another page
applies. `genfilter.js` builds the dialog when it loads, before the page's own script and `header.js`, so that
`header.js` gives its icons their behaviour and Escape shuts the editor before the page's own dialogs. For the slot
`fra`, Apply and Off are disabled while a measurement runs. The Add button and its information icon are in the page's
markup, so that `header.js` gives the icon its behaviour, and `generator.js` moves them into the diagram at each build
of it.

### 25.6 Checks

`engine/checks` (in `dsp_checks`): $H(f)$ of sections, a parallel group and a FIR against their impulse responses; for
every exact kind, the rendered output against the streaming filter run long enough to settle, within the float
output's rounding, $2^{-24}$ of full scale, and within $10^{-12}$ where the check reaches the value before rounding (the tone, a stepped sine, each wave shape and duty, DC, a periodic noise, a multitone, a maximum-length sequence of
odd length); a wave with the filter $H = 1$ against the band-limited wave below $0.40 f_s$; the continuity of a change of filter and of a filtered tone's frequency; the streaming kinds against an offline filter;
the commands' staging, refusals and the status bits. `frontend/checks/genfilter_check.py`: the designs against SciPy
(`freqz`, `sosfreqz`), the graphic equaliser's centres and Q, the response FIR's symmetry, delay and magnitude, the limits
and refusals, and the gateway's messages through a stand-in for the engine. `genfilter_page_check.js`: the editor. The inputs' rows: `genfilter_check.py` (their defaults, the state's `inputs`, Add,
Remove and Convert, a `source` message that cannot change their kind or input), `generator_page_check.js`
(their order, the input buses and the blocks moved right of them, the wires, the dialog without Kind and Input,
the gain sent at once, a row shown for a channel the input stream has or for playing, Add) and
`generator_render_check.py` (the same in a headless Edge with a fresh profile). The boxes' curves:
`generator_page_check.js` (one preview asked for at a time, of the applied blocks; the room kept for an active filter
only; dimmed when not loaded; the line inside 48 × 36 px, a null level at the bottom and a +6 dB peak where the scale
puts it; an answer with another summary not drawn and asked for once more, then no more; the editor's preview taken
while it is open; hostile answers, with zero, negative, NaN, infinite and text frequencies and levels, a falling grid,
lists of unequal length and 100 000 points, all drawn inside, and no line from fewer than two frequencies), and
`generator_render_check.py` (three filters' curves drawn in a real page from the stand-in's SciPy previews, each
48 × 36 px inside its box and right of its text; every element of the diagram's panel and the plots, the boxes' text
lines but for their width, where it is without the curves; a line drawn far outside its box clipped, with nothing
resized or scrolled; the stand-in answers with `scm_client/genfilter.py`'s plots, and a notch at 50 Hz with $Q = 30$
reaches the curve's bottom). The plots' grid: `gateway/checks/gen_check.cpp` against `gen_design.json` and
`gen_messages.json`, whose plots `regen_plot_references.py` (`notes/framework/scripts_archive/notch_grid`) computed
again with the roots' frequencies, the rest of both files kept. Live: `genfilter_curves_live_check.py` applies a
high-pass and a notch at 50 Hz with $Q = 30$ through the gateway, asks for a preview of the applied blocks as a box
does, and compares the summary, the sections and the rate, and the notch's null on the grid at the floor. Live:
a filtered tone, wave, periodic noise and white noise played and read back from the output ring against the same filter
applied offline.

As built, the engine's checks are `dsp_checks.cpp` and `command_checks.cpp` in
`engine/diagnostics`, with the filters that `gen_filter_coefficients.py` designs there
(a fourth-order Butterworth high-pass at 20 Hz, a peaking section, a 255-tap FIR, a parallel group, and for DC a shelf
and an inverting section). The steady state of every exact kind is the filter run in double-double arithmetic from
48 000 frames before the compared window. A step across a change is held to the bound
$A\,[\lvert m_1 - m_0\rvert\,\pi/(2R) + \max(m_0, m_1)\,(2\pi f/f_s + \lvert a_1 - a_0\rvert\,\pi/(2R))] + 2^{-24}$,
the unfiltered tone's own step scaled by the response plus the rate of the move, with $m$ and $a$ the response's
magnitude and phase before and after and $R$ the ramp in frames; a cross-fade of streaming filters is compared with the
two filters run offline and cross-faded. The FRA's swept and periodic runs (a synchronized and a linear sweep, a
periodic noise, an MLS, built as `fra_start` builds them) go through a loopback stand-in, with the input equal to the
output. Their deconvolution is compared bin by bin from 100 Hz to 10 kHz, wherever the reference holds at least
$10^{-4}$ of its largest power (there the regularisation errs by at most $10^{-4}$). It must equal $H$ of the filter
with a filter on slot 12, and 1 without one, within $2 \times 10^{-4}$. Without a filter, the excitation rendered
for the reference also equals the output frame for frame.

The live check is `frontend/checks/genfilter_live_check.py`. It starts its own engine and loads one filter (a
fourth-order Butterworth high-pass at 200 Hz, a peaking section at 2 kHz, +6 dB, $Q = 1$, and a 255-tap FIR from a
wanted response) with codes 93 to 95, then plays each case at $-30$ dBFS on outputs 1 and 2 and reads the output ring.
A tone's complex amplitude against the frame count equals $A\,H(f)$ within $10^{-5}$ relative. Each harmonic below
$0.40 f_s$ of a filtered pulse wave is that of the same wave unfiltered times $H(kf)$, also within $10^{-5}$. A
filtered periodic noise equals the unfiltered one filtered circularly, and a filtered white noise equals the
unfiltered one run through the filter offline, each within $10^{-7}$ of full scale. Code 43's bits follow the
filtered slots, and code 96 clears them. On the built-in output at 48 kHz the errors were $6.4 \times 10^{-9}$,
$6.5 \times 10^{-7}$, $7.4 \times 10^{-9}$ and $6.3 \times 10^{-9}$.

## 26. The general sweeper and the engine's harmonic demodulator

The contract of `framework_plan.md`, Sections 33 and 35, with the user's decisions of Tables 67 and 70. A new page, the
sweeper, steps the test signal's level, its frequency, or both as a grid, and measures each step. Every level sweep
leaves the frequency-response page for it; the frequency-response page keeps its own methods, the stepped sine's
distortion rows included. The harmonics of every step, and of every stepped-sine point, come from one demodulator in
the engine, which reads a range of input frames coherently at the fundamental and its harmonics. THD+N, the noise, the
SNR and intermodulation come from the gateway's spectrum measurement (`measure.py`), as on the main page. Each quantity
is thus computed in one place.

### 26.1 The harmonic demodulator

One engine function (`engine/src/harmonics.h`, `harmonics.cpp`), taken out of the harmonic loop of
`fra_stepped_point` (`engine/src/fra.cpp`), demodulates $n$ frames of one input channel at $k f$, $k = 1$ to $K$
($K \le 10$, and only harmonics below $0.49 f_s$), and returns for each $k$ the peak amplitude $a_k$ (FS) and the phase
$\theta_k$ (rad), and THD $= \sqrt{\sum_{k \ge 2} a_k^2} / a_1$. Two windows:

- **Whole periods** (the default): over the largest whole number $m$ of periods of $f$ that the range holds,
  $\mathrm{round}(m f_s / f)$ frames from the range's start, one least-squares fit of a constant and of the cosine and
  sine of $k\varphi$ for $k = 1$ to $K$. Where $f_s/f$ is a whole number this equals a plain mean per harmonic
  exactly; where it is not, the fit removes the fundamental's and the constant's leakage onto the harmonics, which in
  a plain mean would reach about $a_1/\mathrm{frames}$ (the two images at $(k \mp 1) f$ together). Its noise bandwidth
  is 1 bin of the frames used (plan, Eq. 113).
- **Hann**: a Hann window over the whole range, noise bandwidth 1.5 bins, as the stepped sine has used.

The phase reference is either a generator tone, whose 64-bit phase holds at output index $n_\mathrm{in} - \Delta$
($\Delta$ as set by code 35, Section 18 of the plan), so that $\theta_k$ is the harmonic's phase against $k$ times the
tone's phase; or none, so that $\theta_k$ is taken against frame 0 of the range at the frequency $f$. Amplitudes never
depend on the reference. The stepped sine calls this function for its points (with its own reference and window, Hann
as now), so its THD now counts harmonics 2 to 10 below $0.49 f_s$, where it counted 2 to 5; its rows 6 to 9 (THD and
harmonics 2 to 4, Section 13) stay as they are.

### 26.2 Command 97 and the harmonics slot

| Code | Name | Target | Arguments | Results | Effect |
|---|---|---|---|---|---|
| 97 | `HARMONICS_MEASURE` | capture stream slot | `args[0]` $f$ (Hz); `iargs[0]` the first input index; `iargs[1]` the number of frames; `iargs[2]` = channel mask (bit $c$ for input $c$) + 65536 × window (0 whole periods, 1 Hann) + 1048576 × the input (0 raw, 1 filtered) + 2097152 to read the reference tone by the FRA's delay kept in place of $\Delta$ (Section 13.5); `iargs[3]` the reference tone (0 to 3), or $-1$ for none; `args[1]` $K$, 0 meaning 10 | `results[0]` the request's number; `results[1]` the frames used; `results[2]` $a_1$ and `results[3]` THD of the lowest channel in the mask | Demodulates the range on each channel of the mask and publishes the result in the harmonics slot under the request's number. The range must be written already and still held by the ring; otherwise refused (`result_code` 3, "frames not in the ring"). Also refused for $f$ not above 0 or not below $0.49 f_s$, fewer than two periods, an empty mask or a channel the stream does not have, or the filtered input when no filter stream exists |

The results mapping gets a ninth slot, `harmonics` (slot 8, kind 9), placed after slot 7 so that no other slot moves.
`kMaxResultSlots` and `kLiveSlots` become 9 (the header still holds up to 63 entries), `MAX_RESULT_SLOTS` in
`frontend/scm_client/layout.py` follows, `kResultsLayoutVersion` becomes 3, and the header table of Section 10 reads
9 × 64 bytes. Like the lock-in's slot, its values are 64-bit floats, `points` counting them per row and `max_points`
counting 32-bit units. One row per input channel of the stream, in channel order; a channel outside the request's
mask holds zeros and has column 0 zero. Each row:

| Columns | Content |
|---|---|
| 0 | 1 if the row holds a result of this request, else 0 |
| 1 | $f$ (Hz) |
| 2, 3 | Frames used; periods used (0 for Hann) |
| 4 | THD (ratio) |
| 5 to 24 | $a_k$ (FS peak) and $\theta_k$ (rad) for $k = 1$ to 10, in pairs; 0 and 0 above $K$ or above $0.49 f_s$ |

`HarmonicsResultInfo` sits at byte 152 of the buffer header: the request's number (64-bit), the first input index,
the frame count of the request, the window, the input (raw or filtered) and the reference tone ($-1$ for none).
`first_index` and `end_index` give the range used.

**As built (engine).** The demodulator of Section 26.1 is `harmonics_measure` in `engine/src/harmonics.h`, which reads
every channel of a mask in one pass; `harmonics_plan` decides $K$ and the window's frames, and the meters (Section 26.6)
add the same sums frame by frame (`HarmonicsFit`). It fits a constant and $\cos k\varphi$, $\sin k\varphi$ for
$k = 1$ to $K$ together, by weighted least squares in double, with weights 1 over the whole periods or Hann over the
range ($w_i = 0.5 - 0.5\cos(2\pi i/n)$, as `demod_add`'s), and gives $a_k = \sqrt{C_k^2 + S_k^2}$ and
$\theta_k = \operatorname{atan2}(C_k, S_k)$, so that the range holds $a_k \sin(k\varphi + \theta_k)$. Where $f_s/f$ is a
whole number the basis is orthogonal over the frames used and the fit is exactly the plain mean of
$2x\,e^{-ik\varphi}$ (the check finds them $1.8 \times 10^{-17}$ FS apart at 1 kHz). Where it is not, a plain mean
leaks the fundamental onto harmonic $k$ through two images, at $(k-1)f$ and $(k+1)f$, each up to about
$a_1/(2\,\mathrm{frames})$, so the plain mean's leakage reaches about $a_1/\mathrm{frames}$, twice the figure above: at
1007.07 Hz, where 503 periods span 23974.5003 frames and the count rounds by half a frame, a plain mean read the absent
fourth harmonic at $1.76 \times 10^{-5}$ FS against $a_1/(2\,\mathrm{frames}) = 1.04 \times 10^{-5}$ FS. The joint fit
removes the leakage of the fundamental and of a DC offset altogether ($7.3 \times 10^{-12}$ FS there) at the same noise
bandwidth: the check measured floors of $-97.77$ dBc with whole periods and $-96.06$ dBc with Hann against $-97.78$ and
$-96.02$ dBc expected (plan, Eq. 113). A range holds $m$ periods when $n f/f_s$ lies within $10^{-9}$ of $m$ (the
64-bit step's rounding). THD is 0 when $K = 1$ or $a_1 = 0$.

With a reference tone the engine demodulates at the tone's own 64-bit step, with its phase taken as the lock-in takes it,
$P(n) = P_0 + s\,(n - \lfloor\Delta\rfloor - n_0) - \mathrm{round}(s\,\{\Delta\})$ for the tone's published phase $P_0$ at
output index $n_0$, step $s$ and $\Delta$ as code 35 last set it (0 before), and column 1 holds that frequency,
$s f_s/2^{64}$; without one, the step is $\mathrm{round}(2^{64} f/f_s)$ and the phase 0 at the range's first frame.
`iargs[2]` holds the mask in bits 0 to 15 (inputs 0 to 15), the window in bits 16 to 19, the input in bit 20, and in
bit 21 a request to read the reference tone by the FRA's delay kept for the streams open now in place of $\Delta$
(Section 13.5; refused with "no delay kept: align first" when none is kept); a higher bit is refused as an unknown
input.
The request's number counts accepted requests from 1 since the engine started; a refusal takes none and publishes
nothing. The engine checks, in this order, with `result_code` 1: "no input stream" (no capture stream or no results
mapping), "no harmonics slot"; then with `result_code` 3: "unknown input" (`iargs[2]` negative), "empty channel mask",
"channel not in the input", "unknown window", "unknown input" (the input field above 1), "no filtered input stream",
"harmonics: 1 to 10, 0 for 10" (`args[1]` not a whole number from 0 to 10), "reference tone: 0 to 3 or -1",
"f not in (0, 0.49 fs)", "fewer than two periods" (also `iargs[1]` below 1), "frames not in the ring" for a negative
first index; for a reference tone "reference tone does not play" (also without an output), "output and input rates
differ", "f is not the tone's frequency" (more than $10^{-6} f$ apart) and "tone changed in or after range" (the tone's
latest change, at input index $n_0 + \lfloor\Delta\rfloor$, lies after the range's first frame, so its reference does
not hold over the range); then "frames not in the ring" (longer than the ring less one packet, not yet written, or
overwritten before or during the copy) and "out of memory". A result's `flags` has bit 2 when the block records show a
gap, a silent packet, a discontinuity, a new session or a filter change after the first frame within the frames used
(or the records of the range were overwritten), and bit 7 for the filtered input while a filter is set on some channel;
`sample_rate` is the stream's, `x0` and `dx` are 0. `HarmonicsResultInfo` is 64 bytes: `request` (64-bit, offset 0),
`first_index` (64-bit, 8), `frames` (64-bit, 16), `window` (32-bit, 24), `input` (32-bit, 28), `reference` (signed
32-bit, 32), and three more than the list above: `mask` (32-bit, 36), `harmonics`, the request's $K$ (32-bit, 40), and
after 4 reserved bytes `frequency`, the request's $f$ (64-bit float, 48), and `delta`, the $\Delta$ the tone's phase was
taken with, 0 without a reference (64-bit float, 56). `layout_dump` prints it, with the constants `meter_columns`,
`harmonics_slot` and `harmonics_columns`, and `layout.py` mirrors it (`HARMONICS_INFO`). The C++ reader `results_read`
counts kind 9's values as 64-bit, as the lock-in's; so must every reader. The command runs on the engine's main loop,
which copies the range from the ring (all $n$ frames of every channel) and fits it there; an accepted request is not
logged, a refusal is, with its arguments. The stepped sine's response ($H_1$, $H_2$, the coherence) is computed as
before; `fra_stepped_point` takes its harmonics from `harmonics_measure` with the Hann window over the measuring window
and the point's reference, and `SteppedPoint.harmonics` holds $K$; rows 6 to 9 stay missing where harmonic 2, 3 or 4
is not read. The engine's checks (Section 26.5): `dsp_checks`, the harmonic demodulator, its noise floor and the
stepped sine's rows; `command_checks`, code 97 and code 82; `meters_checks`, the harmonic readings.

### 26.3 The sweeper in the gateway

`frontend/scm_client/sweeper.py` runs a sweep as a list of steps. A step is a level (dBFS peak at the generator) and a
frequency (Hz); the user gives a list of levels (start, stop, step in dB) and a list of frequencies (start, stop,
points per decade, or one frequency), and the order: the levels inside the frequencies (a family of level sweeps, one
per frequency) or the frequencies inside the levels (a family of frequency sweeps, one per level). One level or one
frequency gives a plain sweep of the other. At most $10^7$ steps (a memory guard).

**The delay shared with the FRA** (framework_plan.md, Section 89.7; Section 13.5). At its start the runner reads the
delay the engine keeps (code 79). Without one and without a reference input it aligns first with code 79: a pilot of
the FRA's `align_s` at the sweep's highest level on its outputs, found on its response input, on the input it reads;
it follows the alignment with code 72 and fails the sweep with its cause when it fails. With a reference input it
never aligns. With a delay $\ell$ kept, each step's block starts Settle after the stimulus reaches the input, at
$n_c + \mathrm{round}(\ell)$ input frames, $n_c$ the output index of the stimulus's change read with code 77 (tone 0's
phase reference, or for two tones the generator's last applied change), and code 97 reads the tone's phase by
$\ell$ (bit 21). Without one the block starts Settle after the input written when the stimulus's command returned,
and the phase is read by $\Delta$, as before. An engine that does not answer code 79 leaves the sweep as before.

For each step the runner sets the stimulus, waits the settling time the user sets (0 s or more), takes the block of
the dwell's length from the input (raw or filtered, as chosen), and measures it:

- the harmonics, from code 97 on the response input and, if set, the reference input, with the window chosen and the
  stimulus tone as the phase reference;
- THD+N, the noise and the SNR from `measure.spectrum` on the same block, as the level sweep does now (the 7-term
  Blackman–Harris window, the band of the main page);
- for two tones, intermodulation from `measure.intermod`.

The stimulus is tone 0 (one tone), whose settings are kept before the sweep and put back after it; or two tones, played
as a multitone locked to the FFT's bins (code 40, kind 9) on the first of sources 1 to 6 (engine source numbers 0 to
5) that is neither switched on nor playing, a start being refused when all six play, whose settings are kept and put
back in the same
way: SMPTE (60 Hz and 7 kHz, 4:1), DIN (250 Hz and 8 kHz, 4:1), AES17 modulation distortion (41 Hz and 7993 Hz, 4:1)
or CCIF (19 and 20 kHz, 1:1), the step's level being the peak of the two together; for a sweep of frequency with two
tones, the twin tone's pair moves together (CCIF: $f$ and $f + 1$ kHz). The slot's generator filter (Section 25)
applies, as to every source.

A sweep stops at the first step at which the response input reaches 0.999 FS (as now), and, where set, at the first
step at which THD+N exceeds a limit (dB), at which the gain has fallen below its small-signal value by more than a
limit (dB), or before a step whose level would exceed an output limit: a voltage (V rms at the output, needs the
output's calibration, Section 22) or a power into a load $R$ (W, plan Eq. 105). Cancel and Stop output end it. A step
the output limit refuses is checked before the sweep starts, and the sweep is refused with the step named. In a grid,
a stop rule ends the current inner sweep and the runner goes on with the next outer value.

**Readings**, per inner sweep, computed by the gateway from the points: the 1 dB compression point (the generator's
level and the received level where the gain has fallen 1 dB below the median gain of the steps whose SNR exceeds
40 dB); the level at a THD+N the user sets (default 1 %), interpolated linearly in dB between the two steps that
bracket it; the least THD+N and its level; the dynamic range of plan Eq. (104) when a step lies within 1 dB of
$-60$ dBFS; and the largest level before the input clipped.

**Page to gateway**: a message of type `sweep` with `action` `start` or `cancel`. A start has `levels`
(`start_dbfs`, `stop_dbfs`, `step_db`) and `freqs` (`start_hz`, `stop_hz`, `per_decade`, or `start_hz` alone),
`order` (`levels_inner` or `freqs_inner`), `stimulus` (`tone`, `smpte`, `din`, `aes17`, `ccif`), `outputs` (mask),
`response` and `reference` (input channels; `reference` may be null), `input` (`raw` or `filtered`), `settle_ms`,
`dwell_ms`, `window` (`periods` or `hann`), `harmonics` ($K$), `stops` (`thdn_db`, `compression_db`, `max_vrms`,
`max_w` with `load_ohm`; each may be null), and `thdn_target_pct`.

**Gateway to page**: `sweep_reply` to the sender (`action`, `ok`, `message`, for a start `run` and `total`);
`sweep_status` to every page that shows the `sweep` view (`run`, `phase` `measuring`, `complete`, `cancelled` or
`failed`, `done`, `total`, `message`); and `sweep_result` (`run`, the settings, `sample_rate`, `phase`, `message`, and
`points`, one record per step measured: `level_dbfs`, `freq_hz`, `outer` (the index of the inner sweep), `input_dbfs`
and `gain_db` of the fundamental, `phase_deg` of the fundamental against the tone, `thdn_db`, `thdn_pct`, `thd_db`,
`thd_pct`, `snr_db`, `hd_dbc` (harmonics 2 to $K$), `imd_pct` and `d2_pct`, `d3_pct` for two tones, `ref_dbfs` of the
reference input, `clipped`, `stopped_by`). The readings travel in `sweep_result` as `readings`, one record per inner
sweep. The CSV holds one row per point and the readings after the points.

**As built (gateway).** `SweepService` in `frontend/scm_client/sweeper.py` is the gateway's `sweeps`; pages ask
for the view `sweep`, and the state message carries `sweep` (`running`, `run`, `phase`, `done`, `total` and `slot`,
`tone0`, or `source0` to `source5` for two tones, while a sweep plays there; and, null when no sweep runs,
`stimulus` (`tone`, `smpte`, `din`, `aes17` or `ccif`) and `outputs` (the output mask) of the sweep running, and
`level_dbfs` and `freq_hz` of the step being measured, the state being sent again at each step, for the Generator
page's sweep row, Section 8.1), which the shared header's output indicator names as "sweep". The
Sweeps page takes `state.sweep` as the authority on whether a sweep runs (releasing a missed end and resetting its run
tracking when a restarted gateway starts counting from 0 again). The
levels run from the start up to the stop in the step given (one level when start and stop are equal), at or below
0 dBFS (full scale); the frequencies are spaced evenly on a logarithmic axis with both ends included,
$n = \max(2, \lceil p \log_{10}(f_2/f_1) \rceil + 1)$ of them for $p$ points per decade. One frequency makes a
sweep of level and one level a sweep of frequency, whatever order is asked. A start is refused, with the reason, without an engine or an
input stream, while a sweep or an FRA measurement runs, when the engine has no harmonics slot, when the output's rate
differs from the input's, for the filtered input without a filtered stream, for a tone outside the main page's
measurement band or a twin tone outside $f_\mathrm{lo}$ to $0.49 f_s$, a settling time below 0 s, a dwell of 0 s, $K$
outside 2 to 10, more than $10^7$ steps (a dwell longer than the input ring is refused when the run opens it), a
reference equal to the response, and for a step beyond an output limit (named), a limit without the output's
calibration, or a power limit without a load. The Dwell is a minimum: each step dwells it or 16 periods of the step's
lowest tone, whichever is longer (plan Eq. 338): the tone itself, or the lower of a twin tone's pair (60 Hz for SMPTE,
250 Hz for DIN and 41 Hz for AES17, or the frequency swept where that is lower; the frequency swept for CCIF, whose pair
is $f$ and $f + 1$ kHz). The input ring must hold the longest step. Until plan Section 90 the Dwell held at every step
and a dwell of fewer than 4 periods of the lowest tone was refused.

Tone 0 plays with code 20 at the step's frequency and peak $10^{L/20}$, phase 0 at output frame 0, on the outputs'
mask. Two tones play with code 40, kind 9 + 256 × 2 (zero phases, so that the two peaks meet and the pair's peak is
$a_\mathrm{low} + a_\mathrm{high}$), on that source, with a period of the smallest power of two of at least
$f_s$ frames (65536 at 48 kHz, bins 0.73 Hz apart), both frequencies locked to the nearest bin and sent in `text` as
"$f$ $a$" pairs, $a_\mathrm{low} = A\,r/(r+1)$ and $a_\mathrm{high} = A/(r+1)$ for the ratio $r$ (4 or 1) and
$A = 10^{L/20}$. In a sweep of frequency the upper tone of SMPTE, DIN and AES17 is the step's frequency and the lower
stays at 60, 250 or 41 Hz; the CCIF pair is $f$ and $f + 1$ kHz; the page fills in each method's own pair. Tone 0's
settings, or the source's record, are kept at the start; at the end tone 0 plays again with its own settings (code 20)
or is switched off (code 21), and the source plays its own source again (code 40 from the Generator page's settings, and
its bursts) or is switched off (code 41). The inputs' rows (sources 7 and 8, Section 25.5) are never taken, and on
the Generator page the row taken reads "Sweep stimulus" meanwhile (Section 8.1). While a sweep plays, a `tone` message for tone 0, a `source`
message for its source, an FRA start and the Calibration page's tone are refused, with the reason in their messages.
Stop output ends a sweep without playing anything again, and an engine that goes away fails it.

Each step's block starts at the input's write count when the stimulus's command returns plus the settling time, and
holds the dwell's frames; the settling time must cover the offset $\Delta$ between output and input and the ramp, as
code 97 refuses a block that a change of its reference tone reaches. On the raw input the gateway reads the capture
stream's own ring (it follows the filtered stream otherwise), through the input's equaliser from a pre-roll of up to
0.2 s; on the filtered input the filtered ring; clipping is judged on the raw samples either way. Code 97 goes to
target 0 with `args` ($f$, $K$) and `iargs` (the block's first index, its frames, the mask of the response and the
reference input + 65536 × the window + 1048576 for the filtered input, and 0, tone 0, as the reference); the gateway
reads the harmonics slot at once and takes the rows whose request number, at byte 152, is that of `results[0]`,
asking again, at most three times in all, when another client's result is there. Two tones are read one at a time
with $K = 1$, no reference and the Hann window, whatever window is set: over whole periods of one tone the other
would leak into its reading by about $a_\mathrm{other}/(\pi\,\Delta f\,T)$, 0.005 dB for the CCIF pair in 0.5 s. The
amplitudes are made the device's: on the raw input multiplied by $\lvert H_\mathrm{eq}(kf)\rvert$ (Section 22.2), on
the filtered input divided by the high-pass's and low-pass's $\lvert H(kf)\rvert$ (Section 20.4), the fundamental's
phase moved by the same factor's angle; THD follows from the corrected $a_2$ to $a_K$ below $0.49 f_s$. The received
level is $a_1$, or for two tones $a_\mathrm{low} + a_\mathrm{high}$, the received peak of the pair, and the gain is
the received level less the generator's; `ref_dbfs` is the same on the reference input. THD+N, the SNR and the noise
come from `measure_point` (the main page's band and harmonics count); for two tones `measure.intermod` reads up to
$0.49 f_s$, so that the CCIF product at $2f_2 - f_1$, 21 kHz for 19 and 20 kHz, counts beyond the main page's
20 kHz edge, and THD+N, THD and the SNR stay null. The compression rule acts in a sweep of level, against the median
gain of the earlier steps whose SNR exceeds 40 dB (for two tones every earlier step with a gain), from the fourth such
step; the output limits are checked only before the start, with $V_\mathrm{rms} = K_\mathrm{out}$ times the
stimulus's rms in FS for the largest $K_\mathrm{out}$ of the outputs played on, and $P = V_\mathrm{rms}^2/R$.

The messages carry more than the list above: `sweep_reply` has `warning` when other signals play on the stimulus's
outputs, worded as the FRA's (Section 8.5, "Output 1 also plays the tone generator: the response contains it.") and
leaving out the slot that plays the sweep's own stimulus (tone 1 for a tone, the source taken otherwise); each `sweep_status` of
a step measured has `point`, its record, so that a page draws the sweep as it runs; a page that starts to show the view
during a sweep gets a `sweep_result` with `phase` `measuring` and the points so far; `sweep_result` has `total`, and its
settings the levels and frequencies run (`levels_dbfs`, `freqs_hz`), the order run and `band_hz`. A point also has
`index`, `tones_hz` (the pair as played), `noise_dbfs`, `frames` (the frames the demodulator used) and `break` (the
harmonics result's flag of a gap, a new session or a filter change in the block). A readings record has `outer`, `kind`
(`level` or `frequency`), `freq_hz` or `level_dbfs` of the inner sweep, `steps`, `small_signal_gain_db`,
`compression_dbfs` and `compression_input_dbfs`, `thdn_target_pct` and `thdn_target_dbfs`, `least_thdn_db`,
`least_thdn_pct`, `least_thdn_dbfs` and `least_thdn_hz`, `dynamic_range_db`, `largest_unclipped_dbfs`, `clipped_dbfs`
and `stopped_by`. The compression point is sought going up from the lowest step whose SNR exceeds 40 dB; the level at
the THD+N target going up from the least THD+N; the dynamic range is $-L - \mathrm{THD{+}N}(L)$ at the step nearest
$-60$ dBFS within 1 dB of it, which is 60 dB less THD+N at $-60$ dBFS, as Eq. (104) has it. In an inner sweep of
frequency only the gain and the least THD+N with its frequency are read. The CSV is written by the page (Section 26.4).
`frontend/checks/sweeper_check.py` runs the gateway's sweeps through `sweep_standin.py`, a stand-in for the engine whose
code 97 fits the block as `engine/src/harmonics.h` does.

**The automatic refinement** (framework_plan.md, Sections 108.9 and 108.10). The start message's `refine`,
`{on, threshold_db, finest, k, cap, phase, phase_deg, trend, quantity}` with the fields and defaults of Section 13.7
and `quantity` `"auto"` (the default), `"gain"`, `"phase"` or `"thdn"`, inserts steps into each inner sweep where its
quantity changes fast. After a step, once the steps inserted before are measured, the rule (`engine/src/refine.h`) runs
on the inner sweep's points on $\ln f$ or the level, the list's spacing standing for the grid's, and its steps are
measured next. `"auto"` compares the gain in a sweep of frequency and the THD+N in a sweep of level; `"phase"` compares
the phase alone, with the phase test's step. A step added has the index `total` plus the steps added before it; the
stop rules judge the list's steps only; the cap counts the steps added in each inner sweep. While the refinement is on,
`sweep_status` and `sweep_result` carry `added`, the steps added so far, and the result's `settings` repeat `refine`.
Each inner sweep's readings take its points in the order of its variable. The store's `sweep_settings.refine` keeps the
page's settings, and the presets carry them (`preset_file_format.md`, Section 7.8). The page has the tick box and the
gear below Dwell.

**The automatic level** (framework_plan.md, Sections 143.7 and 143.8). The start message's `auto_level`, with the fields
and defaults of Section 13.11 and `hold` `"response"` or `"reference"` (`"difference"` is refused, and so is
`"reference"` without a reference input): with `on` true the sweep is one of frequency at one level, the start's,
whatever `levels` asks. Each step is measured until the rule of `engine/src/auto_level.h` ends it, the stimulus set
again at each try; the next step starts from the drive the last try called for, a step the refinement inserts from the
drive of its nearest measured neighbour on $\ln f$. A window in which the response or the reference input reaches full
scale ($|x| \geq 0.99999$) is never kept, the stop at clipping does not apply, and a step still overflowing at its last
try is kept with no values and `clipped` true. Each point's `level_dbfs` is the drive it was measured at, and it carries
`auto_level_mark` (0 to 4, as row 12 of Section 13.11), which the points of a sweep without the automatic level lack;
the readings' `level_dbfs` is null; the end message counts the steps left out; the output limits are judged at the
drive's ceiling; the result's `settings` repeat `auto_level`. The store's `sweep_settings.auto_level` keeps the page's
settings, and the presets carry them. The page has the gear beside Start level; while it is on, both level fields show
Auto and the step is greyed; it draws the stimulus level as the quantity Stimulus level, and its CSV has the column
`auto_level_mark` after `stopped_by`.

### 26.4 The page

`/sweeps` is `frontend/web/sweeps.html` and `sweeps.js`, with the shared header, whose links gain "Sweeps". Its setup
panel holds the settings of Section 26.3; its plots show the chosen quantities against the chosen axis: the
generator's level, the received level, the reference input's level (the device's input voltage), the power into a
load, or the frequency. One curve is drawn per inner sweep, and the quantities are the received level, the gain,
THD+N, THD, harmonics 2 to 5, the fundamental's phase, the SNR and, for two tones, IMD, $d_2$ and $d_3$. Units follow
the calibration (Section 22.6). The readings sit beside the plots. Explanations sit behind information icons (Section
9.3), and dialogs are not modal.

The frequency-response page loses its Level sweep method, its messages (`fra` with `level_start` and `level_cancel`,
`fra_level_status`, `fra_level_result`) and its plots; it keeps its other methods and the stepped sine's distortion
plot. `frontend/scm_client/levelsweep.py`'s block measurement moves into the sweeper.

**As built (page).** The setup panel holds Stimulus, Outputs (a box per output, kept in the browser), Response input,
Reference input (None or an input), Input (Raw, Filtered), the levels (dBFS), Frequencies (One or Range, with Stop and
Points per decade), Order ("Levels first", "Frequencies first", shown for a grid), Settle and Dwell (ms), Window,
Harmonics up to ($K$), the THD+N reading (%), a folding box of the stop rules whose summary names those set, and Units
(the stop rules and Units are held with the setup while a sweep runs); a line gives the count of steps and their time at
settle and each step's dwell (plan Eq. 338) plus 40 ms each (plan Eqs. 106 and 339), the frequencies spaced as the
gateway spaces them; Run, Cancel and Save CSV; a progress bar, the gateway's message and
its warning. The setup's fields, the inputs excepted, are kept across reloads. Above the plots stand the sweep's line
(its run, stimulus and inputs, the steps measured and those skipped by stop rules of the total, which with the progress
bar's steps passed give one count, and the phase), Against (Generator level, Received level, Reference level, Power into
a load with its R, Frequency) and Plots…, a dialog that is not modal (Close or Escape shuts it) with a box per quantity,
the received level, the gain and THD+N ticked at first, the choice kept. Each inner sweep has a colour of the page's six
(`--ch1` to `--ch4`, `--cross`, `--marker`), named in a key above the plots that holds every inner sweep of the settings
from the sweep's start and is built again only when the sweep or the units change; a quantity of several series draws
them solid, dashed, dotted and dash-dot (harmonics 2 to 5; IMD, $d_2$, $d_3$). Every point has a dot, and a ring where
the input clipped or a stop rule acted. The frequency and the power lie on logarithmic axes. A measured axis is drawn
only while it rises within each inner sweep, and the steps left out are counted in a slot of their own at the key's
right. A plot with nothing to draw says so in a short fixed text ("No points", "No reference input", "No K for input n
(Calibration page)", "No load resistance", "No values for this quantity"), cut with an ellipsis to the plot's width; the
gateway's message is in the message line only. The pointer reads the nearest point into the plot's head: its level and
frequency, which name its curve, and its value. The device line names the output and input devices and, while they share
it, their rate; when the rates differ the warning line says "Rates differ: output 44100 Hz, input 48000 Hz." (ahead of
the sweep's own warning) and Run stays disabled. A field error the page gives itself (the levels, the frequencies, more
than $10^7$ steps, one input as response and reference) stays on the message line only while the fields give it. While the
sweep shown is running, Save CSV's title says that it saves the points measured so far, without the readings. The stop
rules' summary writes "gain -3 dB" with the hyphen-minus. The levels in the plots and the readings follow the units: the
generator's at the first output ticked, the received and the reference levels at their inputs, the gain in V/V
(`fra_math.js`, `levelAxisOffsets` and `fraGainScale`); the power uses the response input's $K$ and needs it. The
readings beside the plots are one block per inner sweep. Save CSV writes `sweep-run-<run>.csv`: a row per point
(`index`, `outer`, `level_dbfs`, `freq_hz`, `tone_low_hz`, `tone_high_hz`, `input_dbfs`, `gain_db`, `phase_deg`,
`thdn_db`, `thdn_pct`, `thd_db`, `thd_pct`, `snr_db`, `noise_dbfs`, `hd2_dbc` to `hd<K>_dbc`, `imd_pct`, `d2_pct`,
`d3_pct`, `ref_dbfs`, `clipped`, `break`, `stopped_by`, and in physical units the levels and the gain with the
calibration's name), a blank line, and a row per readings record under its own heading. Every page's header has the link
Sweeps after FRA (`header_check.js` checks the ten links of every page). `frontend/checks/sweeps_page_check.js` runs the
page in Node against a stand-in document.

### 26.5 Checks

Engine, in `dsp_checks`: the demodulator against a synthetic block with known harmonics, amplitudes and phases, both
windows, with and without a whole number of samples per period, within the rounding the window allows; its noise
floor against plan Eq. (113) on blocks of white noise (whole periods: 1 bin; Hann: 1.5 bins), within the spread of the
mean over the blocks; the stepped sine's rows against the shared function. In `command_checks`: code 97's refusals and
its results slot. The layout check against `layout_dump` with nine slots. Gateway, `frontend/checks/sweeper_check.py`
through stand-ins for the engine and the input: the modelled device of plan Section 33.2 swept in level, in frequency
and as a grid, against Eqs. (100) to (104); each stop rule at its step; the readings; the twin tones' $d_3$ against
Eq. (102); the settings put back. `frontend/checks/sweeps_page_check.js`: the page's messages and plots. `frontend/checks/meters_harmonics_check.py`:
the gateway's code 82 as pages open and close (Section 26.6). Live: a cable
from output to input, a sweep of level and a sweep of frequency, read back against the converters' own figures.

### 26.6 Harmonics on the Meters page

The engine's meters (Section 19) gain the harmonic readings of the demodulator of Section 26.1, for every input
channel and every update interval, but only while they are switched on: when they are off, or while the reference
tone does not play, the meters spend nothing on them. The gateway switches them on only while a page shows them.

**Command 82**, `METERS_HARMONICS`, target none: `iargs[0]` 1 on, 0 off; `iargs[1]` the reference tone (0 to 3, the
page's tones 1 to 4); `iargs[2]` the window (0 whole periods, 1 Hann). `results[0]` is 1 while they are on. Refused
(`result_code` 3) for a tone above 3 or an unknown window, and (`result_code` 1) while the meters are off (code 80).

**What the meters compute.** While on, each channel is demodulated against the reference tone's 64-bit phase at the
output index $n - \Delta$ (as the lock-in does, Section 16) at $k f$ for $k = 1$ to 10 below $0.49 f_s$, over the
update interval: with whole periods, over the largest whole number of the tone's periods that the interval holds, from
the interval's first frame; with Hann, over the whole interval with a Hann window. An interval in which the tone
changed its frequency or its level, started or stopped, gives no reading (flag bit 0 clear).

**The meters slot** grows from 32 to 48 columns per channel (`kMeterColumns`; `max_points` 48), in the same layout
change as the ninth results slot (layout version 3). The new columns:

| Column | Content |
|---|---|
| 26 | Flags: bit 0 a reading of this interval; bit 1 the harmonic meters are on |
| 27 | The tone's frequency $f$ (Hz) |
| 28 | The fundamental's level, read coherently (dB re a full-scale sine, as the other levels) |
| 29 | The fundamental's phase against the tone (degrees, $-180$ to 180) |
| 30 | THD from harmonics 2 to 10 (dB) |
| 31 to 34 | Harmonics 2 to 5 (dBc) |
| 35 | Periods used (0 for Hann) |
| 36 to 47 | Zero, room for later columns |

**As built (engine).** `meters_harmonics_set`, `meters_harmonics_reference` and `meters_harmonics_problem` in
`engine/src/meters.h`; the meters add the sums of Section 26.2's fit frame by frame in `meters_feed`. Code 82 takes any
nonzero `iargs[0]` as on and refuses with `result_code` 1 "no meters" (no live meters), 3 "tone out of range (0 to 3)",
3 "window: 0 periods, 1 Hann" and 1 "meters are off (code 80)"; the last three only when switching on, so that switching
off is accepted whenever the meters exist. The gateway shows the last without the command code, "harmonics refused:
meters are off" (`meters.cpp`, `page_reply`). The reply is "harmonics on" or "harmonics off". The engine keeps the
setting, like the interval, across a reopen of the input. Before each poll the engine's main loop compares the reference
tone's published phase (its index, phase and step) and $\Delta$ with those it gave the meters; on any change (a new
frequency or level, any tone setting, a start, or a new $\Delta$) it gives them the new reference with the change's
input index $n_0 + \lfloor\Delta\rfloor$ and the generator's ramp (`--ramp-ms`) as the span after it during which the
tone still changes, and on a stop it tells them at once. The frames before a change keep the old reference; an interval
that holds a change, or starts before the change plus the ramp, gives no reading, and a change the meters learn of only
after reading its frames voids the interval under way. An interval also gives no reading when a break in the data falls
into it or when it holds fewer than two periods. A tone played at another sample rate than the input's counts as not
playing. Without a reading, columns 27 to 35 are 0; with one, a level or harmonic of zero amplitude, THD of zero, and a
harmonic not read (at or above $0.49 f_s$) read $-999$, as a level of no signal does in Section 19.2; the phase lies in
$(-180, 180]$ degrees. The readings come from the meters' input, the filtered stream when the input filter's stream
exists (Section 20), not the raw one the lock-in reads. While they are on and the interval is being read, each frame
costs one cosine and one sine, 231 multiply-adds for the sums all channels share and 21 per channel; while they are off,
or the tone does not play, nothing (`meters_checks` counts the frames read).

**The gateway and the page.** The Meters page gets a Harmonics setting: on or off (off by default), the reference
tone (tone 1 by default) and the window (whole periods by default), kept with the meters' other settings. The gateway
sends code 82 on while the setting is on and at least one page that shows the `meters` view is open, and off as soon as
none is; it sends it again after a new engine or a new input stream. The page shows, per channel, the fundamental's
level (in the calibration's units, Section 22.6), its phase, THD (dB and %) and harmonics 2 to 5, and "no reading"
while the tone is off or changing; the explanations sit behind an information icon. The CSV of the newest interval
holds the new rows.

**The fit's readings as meters and trend traces** (framework_plan.md, Sections 82.6 and 82.8; the user's choice). The
readings THD (fit), 2nd to 5th harmonic (fit), Fundamental (fit) and Fundamental phase (fit) can be meters and trend
traces like the others (Section 19.4), and the trend's log keeps them (Section 19.5). While a panel or trace takes one
of them, the page sends the setting on, with its tone and window, whether or not the Harmonics box is ticked: the box
then only shows the table, and the page keeps the box as the user left it in local storage. The tone and window lists
are enabled while the box is ticked or a fit reading is in use. The gateway also keeps code 82 on while the trend's log
is being saved with a trace that takes a fit reading, with or without a page (`mlog_wants_harmonics`), as it keeps the
bank on for saving (Section 19.5). The information text of Harmonics describes the fit as a measurement of its own,
not the main page's spectrum from which THD, THD+N and SNR come, and the general text of the readings names the
readings marked (fit).

**As built (gateway and page).** The Meters page sends `{type: "meters", harmonics: {on, tone, window}}`
(`tone` 0 to 3, `window` `periods` or `hann`) when it connects and at every change, from the setting it keeps with its
layout under `scm.meters.v1`; the state message carries `meters_harmonics` (`on`, `tone`, `window`, `active` while
the engine has them on, and `message`, a refusal). In its check of the engine every 0.25 s, and at once after a change
of the setting, the gateway compares what should be in force, on with the tone and the window while the setting is on,
the engine has a meters slot, the meters run (an interval above 0) and a page shows the `meters` view, with what it
last sent for the same engine (results mapping) and input stream, and sends code 82 when they differ. Off goes only to
the engine that had them on, as a new engine starts with them off; a refusal is not sent again until the setting, the
engine or the input changes; the gateway's own stop switches them off. `frontend/scm_client/meters.py` decodes columns
26 to 35 into each channel's `harmonics` (`reading`, `on`, `freq_hz`, `level_dbfs`, `phase_deg`, `thd_db`, `thd_pct`,
`hd_dbc` of harmonics 2 to 5, `periods`), every value null without a reading and $-999$ read as null; a row of 32
columns gives none. The page's toolbar has the box Harmonics with its information icon, Tone 1 to 4 and the window;
a table under the toolbar gives per channel $f$, the fundamental in the units chosen, its phase, THD in dB and %, and
harmonics 2 to 5, or "no reading (tone n off or changing)", and says so when the engine gives no readings. The CSV of
the newest interval holds rows "harmonics: …" for the reading's flag, $f$, the fundamental (dB re a full-scale sine,
with its dBV and dBu rows where $K$ is known), its phase, THD in dB and %, harmonics 2 to 5 and the periods. Checks:
the harmonic part of `meters_page_check.js`, and `frontend/checks/meters_harmonics_check.py` (the decoding, code 82
through a stand-in engine as pages open and close, after a new engine and a new input, a refusal, the meters off,
the gateway's stop, and the CSV's rows).

**Checks.** `meters_checks`: the readings against synthetic channels with known harmonics and phases, both windows;
no reading across a change of the tone; no work while off (the readings stay zero, flag bit 1 clear). `command_checks`:
code 82's refusals. `frontend/checks/meters_page_check.js`: the setting, the rows, "no reading". The gateway's on and
off with pages opening and closing, through a stand-in for the engine.

## 27. The engine and the gateway on Linux

What the earlier sections say about Windows' names, clocks and devices, on Linux (framework_plan.md, Section 37).

### 27.1 The names of the mappings

On Linux a mapping is a POSIX shared-memory object, which `shm_open` creates in `/dev/shm` and `mmap` maps with
`MAP_SHARED`. Its name is the Windows name with `/scm-<uid>` in place of `Local\scm`, where `<uid>` is the user's
numeric id (`getuid`): the directory mapping is `/scm-<uid>-engine` (Section 3), the control mapping
`/scm-<uid>-ctl-<pid>-<start>`, a stream `/scm-<uid>-str-<pid>-<start>-<slot>`, and so on (`kNamePrefix` in
`engine_host.h`). Windows' `Local\` names are private to a login session; `/dev/shm` is shared by all users, so the
user's id keeps each user's engine apart. The engine creates the objects with mode 0600, for the owner alone, and
removes them with `shm_unlink` when it stops.

An object stays in `/dev/shm` until its name is removed, whoever still maps it, and this makes two rules that Windows
does not need. The directory mapping is opened if it exists, and the engine removes its name when it stops, after
writing 0 into its `engine_pid` (Section 3): a stopped engine leaves nothing in `/dev/shm`, a client still holding the
old mapping reads that no engine runs, and a client finds the next engine by opening the name again, as it does at
every connection. (Before, the name was left in place, as a client's handle keeps the mapping on Windows, and every
stopped engine left `/scm-<uid>-engine` behind.) And an engine that ended without stopping (a crash, `SIGKILL`) leaves
its objects behind, the directory naming a process that no longer runs: clients check that process (Section 3), the
next engine overwrites the directory, and at its start it removes every object named `<prefix>-<kind>-<pid>-…`,
`<kind>` three letters, whose process no longer runs, and prints how many it removed. A mapping is refused if its
object belongs to another user. Checks: `platform_checks` (`check_engine_directory`), `engine_link_check`,
`frontend/checks/engine_client_check.py`.

A client opens a mapping with `shm_open(name, O_RDWR, 0)` and takes its length from `fstat`; from Python it opens the
file `/dev/shm/<name without the leading slash>` and maps it with `mmap.mmap(fd, length)`. The rules of Section 2 hold
unchanged, and so does the directory's record (Section 3).

### 27.2 Clocks

The times that the earlier sections give in units of 100 ns from the performance counter (`qpc_100ns` in block records
and events, the packets' time stamps) are times of `CLOCK_MONOTONIC` in units of 100 ns on Linux. The engine's start,
`engine_start_utc_100ns`, stays UTC in units of 100 ns since 1601, from `CLOCK_REALTIME`.

### 27.3 Endpoint identifiers

An endpoint's identifier (Section 17.6, the device list's `id`; the `text` of codes 60 and 64) is an ALSA PCM name:
`hw:CARD=<card>,DEV=<device>` for a PCM device of a card, `<card>` the card's id as `/proc/asound/cards` gives it (for
example `PCH`), opened directly in exclusive mode; and `default`, PipeWire's default sink or source, in shared mode.
The device list holds first `default` once per direction, named "Default input" or "Default output" (with
"(PipeWire)" when ALSA's configuration describes it so), `is_default` 1, and the rate and channels the engine asks
of it (48 kHz, 2 channels, float32), and then each card's PCM devices of the direction, named "<card>, <PCM>" (for
example "HDA Intel PCH, ALC283 Analog"), with `exclusive_formats` the formats its hardware accepts (0 while another
program holds the card) and `mix_rate` and `mix_channels` zero. A stream open on a device carries the name the list
gives it (the state's `input.device` and `output.device`), the shared one too ("Default input (PipeWire)" where the list
names it so), so that a name kept from the state, as a preset keeps it, finds the device in the list again; up to
07cef767 the shared stream was named "Default input" without the description, and a preset saved in shared mode skipped
its own device as not present (framework_plan.md, Section 37.5). Shared mode takes `default` only; a card's identifier
with shared mode is refused, and so is `default` with exclusive mode. With no identifier, exclusive mode opens the first
card's PCM of the direction. A card that PipeWire holds cannot be opened exclusively: the open fails with a message
saying so (Section 37.1 of the plan).

### 27.4 The stream status and the commands that do not apply

- `share_mode` is 0 for a card opened directly and 1 for PipeWire's PCM; `wait_mode` 0 waits on the PCM's
  descriptors (`poll`), 1 sleeps the poll interval.
- `raw_supported`, `raw_active`, the effects fields and `processing_mode` are zero, and `sysfx_value` is −1: Linux
  applies no system effects to a PCM.
- The volume fields (Section 22.1) come from ALSA's mixer: for a card, its mixer's `Master` (or `PCM`) element for
  playback and `Capture` for capture, with `volume_hardware` 1; for PipeWire's PCM, PipeWire's control plugin, with
  `volume_hardware` 0. `volume_db` is the mixer's level in dB and `volume_scalar` the control's value over its range.
  PipeWire's control gives no dB: its value is the cube root of the linear gain (the plugin's default volume
  method), so `volume_db` is $60 \log_{10}$ of `volume_scalar`, and −360 dB at zero. A card's element without dB
  information leaves the volume unknown.
- `buffer_frames` is the PCM's buffer and `period_100ns` its period: event-driven, a period of `--buffer-ms` (10 ms by
  default) and a buffer of four periods for an input and three for an output; timer-driven, a buffer of `--buffer-ms`
  (200 ms by default) and a period of a quarter of it, at most 10 ms.
- Codes 61 and 62 (`SYSFX_DISABLE`, `SYSFX_RESTORE`) are refused; code 60's processing choice 1 is the same as 0.
- The capture and render threads run with `SCHED_FIFO` at the priority `--rt-priority` (80 by default) when the user's
  limit allows it, and at normal priority otherwise; the engine prints which at start.

### 27.5 The gateway

- The gateway listens on every network interface by default, as on Windows, and `--local-only` keeps it to the machine
  itself (Section 8.9): every device on the network can open the pages and control the instrument, since the gateway
  asks for no password.
- The recorder runs as a child process started with `posix_spawn` (a `fork` and `exec`) from the gateway's own folder,
  in a session of its own, its output in `NAME.log`. `SIGTERM` is its stop, in place of the named event
  `Local\scm-rec-stop-<pid>`, and it closes its files as it does on that event. The gateway and `recorder --stop PID`
  send it only to a process that has `PID.json` in the status folder and whose program is the recorder.
- The status folder of Section 15.5 is `soundcard-recorder` in the user's runtime folder `$XDG_RUNTIME_DIR`
  (`/run/user/<uid>`), or in `~/.local/state` where that is not set.
- `SIGINT` and `SIGTERM` stop the gateway as Ctrl+C does on Windows.
- The data folder defaults to `soundcard-recordings` in the user's home, as on Windows.
- The page's accent colour is the fallback of Section 9, since Linux has no system accent to read.
- With `platform` `linux` in the state, the main page's Input panel says "Mode: Shared. The input goes
  through PipeWire." or "Mode: Exclusive. The engine opens the card directly, without PipeWire.", the Settings
  dialog's Mode lists (Section 9.7) offer
  "Shared" and "Exclusive", whose titles say PipeWire's default and the card, without the raw choice, a card chosen from
  the device list (mix rate 0 or an identifier starting "hw:") is sent with exclusive mode and PipeWire's `default` with
  shared mode, and a mode chosen is sent with a device it takes: `default` for shared, the card selected or else the
  first that accepts an exclusive format for exclusive (Section 27.3). Exclusive is offered while any card in the list
  accepts an exclusive format or exclusive mode is in use.

## 28. The input's controls

The gains that act on the engine's input, their kinds, the microphone in use and the input's channel mapping, shown
on the page and set from it (framework plan, Section 37.9, with the user's decisions). The engine lists them into a
mapping of its own; the gateway puts them into the state as `input_controls` and turns the page's requests into
codes 67, 68, 69 and 75.

### 28.1 The mapping

The engine creates the mapping `<prefix>-inc-<pid>-<start>` (`engine/src/input_controls.h`) of 24576 bytes and
writes its name into the state record's `input_controls_mapping` (64 bytes at 5768; the state fields are 5832 bytes
and the state record 5840 from layout version 7). One writer, the engine's main thread; a reader copies from offset
24 to the end under the sequence count at 16, as for the device list (Section 17.6).

| Offset | Size | Content |
|---|---|---|
| 0 | 64 | Header: `magic` `SCMINC01`, `layout_version` 1, `capacity` 16, `seq`, `count` (controls, at 24), `route_count` (28), `updates` (32), `mode` (40: 0 none, 1 a card opened directly, 2 PipeWire's shared input, 3 Windows' endpoint), `channel_map` (44, Section 28.5), `base_volume` (48, PipeWire's route base volume, linear, NaN unknown), `route_volume` (56, PipeWire's route volume, linear, NaN unknown) |
| 64 | 3 × 512 | The status of each outside source (Section 28.3), in the order PipeWire's tools, the codec's description, the card's mixer: `code` (32-bit signed), a reserved word, `tool` (56 bytes), `message` (448 bytes), UTF-8 and zero-terminated |
| 1600 | 64 | The card read, for example `hw:CARD=PCH` |
| 1664 | 96 | The microphone in use, in words, for example "Microphone" or "the headset microphone (Mic Jack on)" |
| 1792 | 16 × 1216 | Controls: `name` (64), `kind` (0 unknown, 1 analog, 2 digital), `place` (0 a card's mixer element, 1 Windows' endpoint level, 2 PipeWire's volume), `writable`, `db_known`, `step_count`, `value_step`, `node` (the codec node, −1 unknown), `set_by_engine`, `min_db`, `max_db`, `value_db` (64-bit floats), `where` (64 bytes: what the kind was read from), `in_path` (it acts on the microphone in use), a reserved word, `step_db` (128 64-bit floats, the dB of each position, lowest first; none when `step_count` is 0) |
| 21248 | 8 × 208 | Microphones, PipeWire's input routes: `name` (96), `description` (96), `available` (0 no, 1 yes, 2 unknown), `active`, `index`, `device` |

The source codes are 0 not used, 1 ok, 2 missing, 3 timeout, 4 failed, 5 output not readable, 6 not applied, 7 the
engine's input connected to something that is not a microphone's source.

### 28.2 What the engine lists and sets

The engine reads the controls after the input's capture starts (at start-up and after every reopen, code 60), on
code 67 (which reapplies the digital-gain policy), and once a second with the volume fields (Section 22.1): the values
every second, the codec's description and PipeWire's tools only when Section 28.3 says.

- **A card opened directly (Linux, exclusive).** Every element of the card's mixer that acts on capture: a capture
  volume, or a common volume with capture channels, as the boosts have. Its range and positions come from ALSA's dB
  information. Its kind comes from the codec's description, `/proc/asound/card<n>/codec#<m>`, where each control is
  listed under the node it acts on: a pin with `Conn = Digital` digital, a pin with another connection analog, a
  mixer or selector whose inputs are analog pins analog, a converter (`Audio Input`) whose inputs all lead to digital
  pins digital, a converter with an analog input unknown, and any control of a card without a codec description
  unknown. A control on a converter takes the kind of the converter that records (a converter with a stream tag), since
  the driver moves the recording to the converter of the microphone in use and carries the control across. The
  microphone in use is the one whose jack control (`Mic Jack`, `Headset Mic Jack`, and the like) is on, or the
  internal one. On opening, the engine puts every digital control at its position nearest 0 dB (`set_by_engine` 1)
  and leaves the analog and unknown ones as it found them. Digital settings are read back on every capture channel.
- **PipeWire's shared input (Linux, shared).** The engine resolves the source linked to its own capture stream,
  reads that card's ALSA controls, and lists the source device's available microphone routes. PipeWire owns the
  individual mixer controls. The route itself has `in_path` set when active. The dialog offers their combined route gain through "PipeWire volume" (place 2),
  $20 \log_{10}(v / v_0)$ for route volume $v$ and base volume $v_0$. At open, route change or refresh the engine
  targets $v_0 \cdot 10^{G/20}$, where $G$ is the sum of analog and unknown gains on the path. It verifies the
  resulting digital settings using the ALSA readback and any software volumes reported by PipeWire. A requested
  gain that cannot be verified or moves a known digital gain away from unity is refused. The engine attempts to
  restore the previous gain on the same route. Exclusive mode offers independent control of the card's analog gain.
- **Windows.** The device selector chooses a capture endpoint. Its level is read using `IAudioEndpointVolume`.
  If Windows reports software-only volume, the engine sets it to unity in shared mode. Exclusive mode bypasses it.
  Hardware-backed or unclassified endpoint levels are of unknown kind and change only on explicit request.

### 28.3 Outside sources and what the user is told

Every outside source has its status entry; a failure never stops the input, and its message says what failed, what
the program did instead and how to fix it, in full sentences, never a bare "failed".

- **PipeWire and WirePlumber tools**, `pw-dump` for readback, `pw-cli` for route selection and `wpctl` for volume,
  run as separate processes found on the `PATH`, each with 3 s to
  answer. Missing: "PipeWire's tool pw-dump was not found on this computer's PATH, so the program shows the card's
  gains but cannot set PipeWire's volume or choose the microphone. Install PipeWire's tools: the package pipewire-bin
  on Ubuntu and Debian, pipewire-utils on Fedora, pipewire on Arch, pipewire-tools on openSUSE." A time-out: the tool
  "gave no answer within 3 s and was stopped", with the same consequence, and "check that PipeWire runs for this user:
  systemctl --user status pipewire". An exit with an error: "ended with exit code N" or "was ended by signal N", the
  first line of its error output in quotation marks, the consequence, and the same check. Output not readable: what
  was missing from it (not JSON, no default source, the source's device or routes not found); a source found through
  the link of the engine's capture stream is named "the source … linked to the engine's capture stream", not the
  default source. When that link leads to a node that is not a source, PipeWire records something other than a
  microphone for the engine, which is no fault of the tool: code 7. For an output (`Audio/Sink`) the message says that
  PipeWire has connected the engine's input to the monitor of that output, so that the program records its playback,
  not a microphone, and shows no input gains; that this happens when the microphone's source has no available route
  or when the monitor is chosen as the input; and to choose an available microphone or plug one in. Another node is
  named with its class. The microphone in use then reads "the monitor of <output>, not a microphone", no card control
  is listed, and the total is null. When `pw-dump` runs is given below; after a missing tool, a time-out or an error
  exit only an open or code 67 runs it again.
- **The codec's description.** Missing or unreadable: the kinds of the card's controls are then unknown, and the
  message says so and which file was read; a card without one (a USB device) is no failure, its controls being of
  unknown kind by definition.
- **The card's mixer.** A card that cannot be opened or has no capture controls: the message names the card and
  ALSA's error text.

The sources differ in what a read costs, and the engine reads each as often as its cost allows
(`engine/src/input_controls_refresh.h`, used by `alsa_input_controls.cpp`).

- **The mixer's values, every second.** ALSA's mixer keeps the values in the engine's memory and updates them from
  the card's events, which the engine takes each second through the mixer's control handle (one `poll` and, when
  events came, one read): reading a value is a lookup without a system call.
- **The codec's description, when something changed.** On an Intel HD-Audio card the kernel builds the text of
  `codec#<m>` by querying the codec over its link at every read. Read every second, it took 20.8 % of the engine's
  processor time, measured on a mini PC at default settings with the main page open, where the engine took 4 % of one
  core at 4 GHz: $0.208 \times 0.04 \times 1\ \mathrm{s} = 8.3$ ms of processor time per read. It is read, with the
  jacks (a few calls on the card's control device), at an open, on code 67, after an event of any of the card's
  controls (a jack plugged or pulled, a control changed by the user, by PipeWire or by the driver's automatic
  microphone switch, which may move the recording to another converter), for another card, and after a `pw-dump` that
  reports another source, route or usability. A read in which no converter records yet (the driver sets a converter's
  stream tag when the capture is prepared, which PipeWire may do a moment after the engine's input opens, with no
  event) is followed by a read at each of the next updates, at most five, until one records. A card without a codec
  description (a USB device) costs a failed open of each file name when it is read.
- **`pw-dump`, PipeWire's shared input only.** A process of its own that dumps PipeWire's whole graph, which the
  engine then parses. It runs at an open, on codes 67 and 69, to read back a setting of code 68, after an event of the
  card's controls (PipeWire sets the card's controls when its route or its hardware volume changes), and otherwise
  every 30 s while its last answer was usable (status ok or not applied) and every 5 s after codes 5 and 7, so that
  the controls follow within 5 s when a microphone is connected again. A change made in PipeWire's software alone (its
  software volume, the source it links to the engine's stream) sends the card no event and shows within 30 s, or at
  once on code 67 (the dialog's Refresh).
- **Windows' endpoint level, every second.** A few calls through `IAudioEndpointVolume` to Windows' audio service,
  read every second as before.

### 28.4 Commands 67, 68 and 69

The reply (at most 31 characters) is short; the detail is in the status entries. Result codes: 1 no input; 2 no such
control or microphone; 3 the control is not writable in this mode (68) or the input is not PipeWire's (69); 4 not set,
see the status. Code 68 takes the position nearest `args[0]` (a card's control), or sets the endpoint's level, or
PipeWire's route volume to $v_0 \cdot 10^{\texttt{args[0]}/20}$, and reads the value back into `results[0]`. Code 69
sets PipeWire's route of that name on the source's device (`pw-cli set-param <device> Route`), then lists again.
Code 68 converts the linear PipeWire route volume to WirePlumber's cubic user scale before calling `wpctl set-volume`.

### 28.5 The channel mapping

Code 75 sets which of the stream's channels become In 1 and In 2: 0 left and right as the device gives them, 1 left on
both, 2 right on both, 3 swapped. The capture thread applies it as it converts a packet into the input ring
(`ingest.cpp`), so that everything reading the input, the scope, the spectrum, the meters, the recorder, the lock-in
and the frequency response, sees In 1 and In 2 as mapped. It holds for the engine's run, across reopens, and is the
header's `channel_map`. The first packet with a different mapping starts a new analysis piece. Inputs with a
  channel count other than two keep the device's channel order.

### 28.6 The gateway

The state's `input_controls` is `null` when the engine gives no mapping, and otherwise:

- `mode`: `"none"`, `"card"`, `"pipewire"` or `"endpoint"`; `card`, `microphone`; `channel_map`: `"LR"`, `"LL"`,
  `"RR"` or `"RL"`; `base_volume` and `route_volume` (numbers or `null`); `updates`;
- `total_db`: the sum of known active stage gains, excluding the combined PipeWire route to avoid counting the same gain twice. With no known active stage the value is `null`;
- `controls`: for each, `index`, `name`, `kind` (`"analog"`, `"digital"`, `"unknown"`), `place` (`"card"`,
  `"endpoint"`, `"pipewire"`), `writable`, `in_path`, `set_by_engine` (booleans), `min_db`, `max_db`, `value_db`
  (`null` when not known), `steps` (the list of dB values, possibly empty), `value_step` (`null` without steps),
  `where`;
- `routes`: for each, `name`, `description`, `available` (`"yes"`, `"no"`, `"unknown"`), `active`;
- `sources`: for each of `"pipewire"`, `"codec"` and `"mixer"`, `part`, `status` (`"not_used"`, `"ok"`, `"missing"`,
  `"timeout"`, `"failed"`, `"bad_output"`, `"not_applied"`, `"wrong_source"`), `tool`, `message`;
- `message`: the reply to the page's last request.

The page's message is `{"type": "input_controls", "action": ...}`: `"refresh"` (code 67); `"set"` with `index` and
`db` (code 68); `"route"` with `name` (code 69); `"channels"` with `map` (code 75). The gateway refuses a request
whose fields are missing or out of range with a message naming the field, and sends nothing.

### 28.7 The page

The Input fold of the side panel carries a line `#ic-line` with the input's total gain and the microphone in use, and
a button `#ic-open`, "Gain and microphone…", which opens the non-modal dialog `#ic-dialog` (Escape and Close shut
it). The dialog holds an information icon explaining the kinds; one line for each outside source whose status is not
ok or not used (`#ic-src-pipewire`, `#ic-src-codec`, `#ic-src-mixer`, sharing one reserved line and expanding for warnings); a
table `#ic-table` of the controls (name, kind, value, and a choice of positions or a number for a writable analog or
unknown control; the confirmed unity or nearest-step status for a digital one); the microphone `#ic-route` (a choice among the available routes in
shared mode, the microphone in use as text otherwise); the channels `#ic-channels`; the reply `#ic-reply`; and the
buttons `#ic-refresh` and `#ic-close`. The fold's summary adds the total gain. The information box reports active digital status and excludes the
combined route and inactive controls. Unclassified stages are identified separately.

The input panel keeps live levels visible while folded. When available, `state.input.levels` gives one
`{peak, rms}` pair in linear FS per mapped channel over the newest 250 ms before filtering. Peak is the
largest absolute sample. The display converts RMS to sine-referenced dBFS and shows headroom as negative
peak dBFS. The cumulative clip counter uses both int16 rails or absolute amplitude ≥ 0.99999 FS for other formats.
It stands on a line of its own under the levels, which stays while the levels are rebuilt: "Clipped samples"
and the count, in the error colour above zero, then "Zero runs" and the count of the input's runs of exact zeros, in
the caution colour above zero (Section 34.4), then a × that sends the input's counters reset (`counters`
`reset` `input`, code 66 bit 0), as Reset counters in the Engine panel does, so that every count of the input
stream returns to zero, the runs of exact zeros included (the user's choice: one reset for all the input's counts);
its reply shows on the Engine panel's line. The × is off while both counts are zero or unknown, and the line reads
"Clipped samples - · Zero runs -" without an input stream.
The generator preview gives null frequency, largest-tone frequency and largest-tone level for constant samples.

### 28.8 Checks

`input_controls_checks` (engine diagnostics): the codec description and `pw-dump` output of the Linux test machine
read into kinds, routes and volumes; the messages for each source status; when the slow sources are read (Section
28.3), as counts of codec reads and `pw-dump` runs over a minute of once-a-second updates with and without events, on
code 67, for another card, with a capture not yet prepared and with each PipeWire status; on Linux, a missing tool, a
tool ending with an error, a tool that does not answer, and output that is not JSON, each with its message. `input_controls_check`
(gateway): the state's `input_controls` from a mapping written by the check, and the page's messages turned into
commands, refusals included. `input_controls_page_check.js` checks the dialog's rows, choices and messages. The
engine checks include resolving the linked PipeWire source and comparing the four capture channel maps against the
published samples. Hardware checks read back the digital controls and an analog position with the ALSA card opened
directly, and verify the microphone route and combined gain readback after switching to shared capture.

## 29. The histogram of the samples

The Meters page shows a histogram of the input's samples (framework plan, Section 42): how the values of each channel are
distributed over a range, with their statistics. The gateway computes it, from every sample, while a page asks for it.

**Page to gateway.** `{"type": "histogram", "bins", "lo", "hi", "window_s", "hold", "seq"}` sets it: `bins` any number from 1 (the page
offers 16 to 65536); `lo` and `hi` the range in full scale, $-1 \le$ `lo` $<$ `hi` $\le 1$; `window_s` 0 to count until
cleared, or any time above 0 to count over the last seconds, kept in at most 100 blocks of
$\max(0.1\ \mathrm{s}, w / 100)$ (bins over a time whose blocks need more than 512 MB are refused); `hold` true to stop counting and keep what was counted; `seq` the
page's number for the settings, which the messages carry back. A change of `bins`, `lo`, `hi` or `window_s` starts the
histogram again; so does `{"type": "histogram", "action": "clear"}`. Settings out of range are refused, and the reply
says why in the state's `histogram.message`. The page asks for the view `histogram` while its panel is open.

**Counting.** The gateway reads the input stream the scope and the meters read (the filtered one when an input filter is
on, Section 27) with a reader of its own (Section 5), started when a page first asks for the view and stopped when none
does, so that no sample is counted while nobody looks. Each sample of each channel goes into its bin by Eq. (135) of
the plan, the last bin also taking `hi`; samples below `lo` and above `hi` are counted apart, and so are the samples at or
beyond full scale, $|x| \ge 1$. The mean, the deviation and the third and fourth central moments are kept for every
channel, sample by sample, in blocks of `round(0.1 rate)` frames, which combine exactly (plan, Eqs. 137 to 139). Until
cleared, every finished block goes into the total; over the last seconds, the newest 10 or 100 finished blocks are
kept and summed with the block being filled. Frames the reader missed are counted apart.

**Gateway to page.** Binary messages of kind 8 to the pages that ask for the view `histogram`, at most four a second;
counting until cleared, only when something was counted since the last, and over the last seconds every time, the
window moving on: the 32-byte header of Section 8 (`kind` 8, `channels` $C$,
`points` $B$, `flags` bit 0 while held, `x0` = `lo`, `dx` $= \Delta$ = (`hi` $-$ `lo`)/$B$), then six 64-bit floats
(`seq`, the seconds counted, the sample rate, `window_s`, the frames the reader missed, 0), then for each channel
twelve 64-bit floats (the samples counted $N$, the mean $\mu$, the deviation $\sigma$, the RMS, the smallest and the
largest sample, the skewness $\gamma_1$, the excess kurtosis $\gamma_2$, the samples below and above the range, the
samples at or beyond full scale, 0), all in full scale, then the $C \times B$ counts as 64-bit floats, channel by
channel. A statistic that the samples do not define (a deviation of 0 for the skewness and the kurtosis) is NaN.

**State.** `histogram`: `bins`, `lo`, `hi`, `window_s`, `hold`, `seq` and `message` (the reply to the last setting, kept
with its tag as Section 8.3 says).

**Page.** The Meters page has a panel "Histogram of the samples" under the trend plot, closed at first, which asks for
the view only while open. It offers the channels (every input channel in its colour, or one), the range (full scale,
symmetric spans down to $\pm 10^{-5}$ FS in steps of 1, 2 and 5, and Fit, which picks the smallest span that holds
$|\mu| + 6\sigma$ of every channel shown), the bins, the time (until cleared, the last second, the last ten seconds),
the display (counts, probability density or cumulative distribution by Eq. (136) of the plan, on a linear or a
logarithmic axis), the normal curve of Eq. (140), Hold, Clear and Save CSV. Under physical units (Section 22) the
horizontal axis, the statistics and the density take each channel's factor where every channel shown has one in the
same unit, and stay in full scale otherwise. The statistics table follows Section 9.4: fixed column widths in
characters, a row per statistic and a column per channel, each value with a unit slot. Save CSV writes, per bin, its
edges and centre in full scale and in the units shown, and per channel the count, the density and the cumulative
distribution, after header rows with the settings, the statistics and the calibration.

**Checks.** `gateway/checks/histogram_check.cpp`: the bins of a ramp spread evenly over the range hold the same count
each; a sine over whole periods, a square wave and Gaussian noise give the plan's statistics within their sampling
tolerance; samples at the range's edges, below it, above it and at full scale are counted where this section says;
blocks combined equal one pass to $10^{-12}$ relative; the last second holds the newest ten blocks; the message's
layout. `frontend/checks/meters_page_check.js`, its section on the histogram: the page reads a message, draws the
counts, the density and the cumulative distribution, the normal curve and the table, keeps its status line within its
34 characters and the vertical axis on labelled steps (from 0 to 1 for the cumulative distribution), picks the Fit
span, and asks for the view while the panel is open. `frontend/checks/histogram_live_check.py`, through the gateway
with a tone from the built-in speaker to the microphone: the messages' layout and rate, the samples counted per second
of wall time, the sums, the RMS against the meters' over the same second, the excess kurtosis against a sine with the
room's noise, a range of half the tone's amplitude holding a third of the samples above and a third below, Hold,
Clear, 4096 bins, the refusals, no message with the view off, and the gateway's processor time (plan, Section 42).

## 30. Eight additions on what the program already computes

The contract of the eight additions of `framework_plan.md`, Section 51: correlation against lag from the spectrum's
averaged cross-spectrum, clipped-frame rejection in the spectrum average, band power and spectrogram slices on the main
page, pulse measurements on the scope's trace, and Nyquist/Nichols plots, stored-response comparison and CSV limit lines
on the FRA page.

### 30.1 Correlation against lag: moved to the correlation page

The cross row's correlation forms, 3 and 4, moved to the correlation page (Section 41; framework_plan.md, Section
145.9): command 37 refuses them as out of range, the spectrum's `cross` takes `"off"`, `"magnitude"`, `"real"` and
`"real_signed"` (another name sets nothing), the readout has no `correlation`, and the trace `correlation` is the
correlation page's (Section 41.6). The Cross-spectrum box keeps the magnitude, the real part and the signed real part.

### 30.2 Clipped frames left out of the spectrum's average

**Engine.** `CMD_SPECTRUM_SET` (code 33) reads `iargs[2]` bit 17 (`1u << 17`) as `WelchConfig.reject_overload`. When set,
`welch_feed` checks every sample across all channels of each completed segment before windowing or detrending and leaves
the segment out of the average whenever any sample fails `|x| < 0.999f`, incrementing `Welch.rejected` while preserving
the hop grid. `welch_clear` resets `rejected` to 0. `publish_spectrum` copies `SpectrumResultInfo` (8 bytes:
`uint64_t rejected_segments`) into `ResultBuffer` at byte 152 (`pad`), leaving the shared 152-byte result header
unchanged; `frontend/scm_client/layout.py` and `layout_check.py` verify both `SpectrumResultInfo` and byte 152.

**Gateway and Main page.** `state.spectrum.reject_overload` (default `false`) toggles bit 17 and restarts the average on
change; `spectrum_settings` in saved traces includes it. `main_readout` reads `SpectrumResultInfo` at byte 152 and
publishes `"rejected"` (integer). The Averaging box offers "Skip clipped frames" (`#avg-reject`) and shows the count of
skipped frames on its own line.

### 30.3 Band power and spectrogram slices on the main page

**Band power.** The Band power box (`#band-box`) lets the user enable a band (`#band-on`) with lower and upper bounds
`#band-lo` and `#band-hi` in Hz, shaded on the spectrum plot. For each input channel (excluding any cross row), the page
sums $10^{L_k/10}$ over bins whose centres fall in $[f_1, f_2]$, divides by `enbw_bins`, reports the band level in the
active display unit and the rms $10^{L_\mathrm{band}/20}/\sqrt{2}$ (converted to V or Pa when calibrated) to four
significant figures.

**Spectrogram slices.** Checking "Slices at the cursor" (`#sg-slices`) opens `#sg-slices-box` below the spectrogram
(sharing the panel height equally with the spectrogram) with two canvases: the spectrum slice of the row under the
pointer and the time slice of the frequency bin under the pointer across the visible history, both using the colour
scale's top and bottom in the channel's units. Clicking the spectrogram holds the cursor at that age and frequency
(marked with a cross); a second click releases it.

### 30.4 Pulse measurements on the scope's trace

**Gateway.** `MeasWaveform` (`gateway/src/measure.h`, `meas_pulse` in `measure.cpp`) adds `low`, `high`, `rise_s`,
`fall_s`, `overshoot_pct`, `width_s` and `duty_pct` (serialized in `meas_waveform_json` as numbers or `null`). State
levels are the lower- and upper-half modes of a 100-bin histogram between `min` and `max`; all seven fields stay `null`
unless `high - low > 0.1 * pp` and at least half of the samples lie within `0.1 * (high - low)` of `low` or `high`.
Rise (10 to 90 %), fall (90 to 10 %) and width (50 % rising to 50 % falling) linearly interpolate crossings; `duty_pct`
is `width_s * freq_hz * 100`, omitted if outside `(0, 100]`. `kWaveformRows` in `files.cpp` adds the same seven rows to
the `measurements` CSV export.

**Main page.** The Measurements table displays Low level, High level, Rise time, Fall time, Overshoot, Pulse width and
Duty cycle, scaling times to µs or ms by the row's largest value and showing `"-"` when `null`.

### 30.5 FRA page: loop plots, stored response and limit lines

**Nyquist and Nichols loop plots.** The Loop plot selector (`#fra-loop`: `off`, `nyquist`, `nichols`) beside the phase
controls opens `#fra-polar-panel` (`min-height: 420px`) plotting the displayed response in the loop-margin ratio (V/V
when calibrated, FS/FS otherwise). Nyquist draws $\mathrm{Im}\,H$ vs $\mathrm{Re}\,H$ on equal axes with the unit circle
dashed, a Range selector (auto, $\pm 2$, $\pm 5$, $\pm 20$) and the critical point at $-1$ (or $+1$ when loop margins
mark 0° as unstable); Nichols draws gain (dB) vs unwrapped phase with critical points at 0 dB and the unstable phase
modulo 360°. Above the plot, the page reports the nearest approach $d_\mathrm{min}$ and implied sensitivity peak
$-20\log_{10} d_\mathrm{min}$ dB; moving the pointer synchronizes the page's frequency cursor to the nearest point.

**A reference to compare with.** The measurement history (Section 30.6) took the place of Store, Clear and the
Compare list's Overlay: any measurement in it can be the reference, and the measurements shown are drawn as measured
or relative to it.

**Limit lines.** The side column's Limits panel (`#fra-limits-panel`, below the measurement history) holds
`#fra-limits-load` ("Load…") and `#fra-limits-clear`. Load reads a CSV/TXT file (`frequency,upper,lower`,
commas/semicolons/tabs, optional header row, blank or `"-"` for an omitted bound, strictly rising frequencies) and
linearly interpolates each bound in $\log_{10} f$ against the unsmoothed H1 magnitude in the shown unit. Bounds draw in
the error colour, failing points are circled, and `#fra-limits-info` in the panel shows the filename, Pass/Fail
verdict, points checked, failing count and worst excess with its frequency. That line is hidden while no limits are
loaded and keeps no room then; shown, it wraps to give the whole verdict.

**The magnitude's scale.** `#fra-mag-scale` (`db`, `lin`) in the Magnitude plot's head, a view-only control kept with
`data-persist`, chooses how the magnitude is drawn: in dB, as before, or linear, as the ratio $|H| = 10^{G/20}$ of the
gain $G$ in dB, in the gain's own unit. That unit is V/V or Pa/V with the inputs calibrated (Section 22.6), FS/FS under
full scale or with a factor missing, and FS, V or Pa for the waveform an external trigger caught on one input. The
linear axis runs from 0 to the grid step above the highest point with 2 % to spare; a zoom on y shows the detail. The
smoothing works in dB before the conversion. The stored response drawn under the live one (`overlay`), the limit lines
and the loop margins' unity line convert with it. A limit, straight in dB against $\log_{10} f$ between two of its
points, is drawn as that curve on the linear scale, and the verdict is found in dB on either scale. Relative to a marked
reference the magnitude follows the scale as well, dB re Ref or × Ref on the linear scale (the Relative to Ref list that
chose between them is gone; framework_plan.md, Section 51.7), and the gain margin is written in dB. The cursor reads the
linear magnitude with three significant digits at the axis's top and at least two decimals. The CSV, the stored response
and the limits' file stay in dB. `frontend/checks/fra_page_check.js` checks the linear axis, its unit, the readout, the
return to dB, and a limit's curve on the linear scale.

### 30.6 FRA page: the measurement history

The FRA page keeps every measurement it receives in a list, so that measurements can be drawn together, one of them
taken as the reference and any of them saved, without the engine or the gateway: `web/fra_history.js` keeps the list,
`web/fra.js` draws it. The user asked for it in this form: a list with Delete, Ref, Save and Save norm.; a click to show
or hide; the buttons acting on the measurement picked last; marks for the shown ones, the reference and the measurements
normalized at 1 kHz; the Relative to Ref list beside it in place of Store and Overlay (later removed: a marked reference
turns the relative view on; framework_plan.md, Section 51.7); the list's colours as the traces' legend; kept in the
browser.

**Where it is kept.** Each measurement is an entry `{id, no, key, saved_at, result}` in the browser's IndexedDB,
database `scm-fra-history`, object store `entries`, key path `id`: `id` a number of the page's own; `no` the
measurement's number, which names it on the page, one above the largest number in the list when it arrives, so that the
number of a deleted measurement can come again and the numbers have no gaps from deleted ones (the user's choice), the
entries stored before numbers existed taking theirs once in the order they arrived; `saved_at` when it first arrived (ms
since 1970), `result` the gateway's `fra_result` message as received, and `key` the engine's process id, the method and
the run, `"<pid>:<method>:<run>"`. A message with the key of an entry updates that entry, so a run's partial results, a
new gate on its impulse, a calibration that recomputes it and the gateway sending it again make one entry; a partial
result is written at most once a second, a complete one at once. The keys of the last 200 deleted entries are
remembered, and a result with one of them is not added again. Which entries are shown, the order they were picked in,
the reference, their colours, the deleted keys, the next id and the 1k Norm switches that differ from how each
measurement was measured (`norm`, by id) are kept in `localStorage` under `scm-ui:/fra:history`. Where IndexedDB is
missing or refused the list lives in memory for the page's life, and the note line says so. An engine restart clears the
page's live results (its impulse, harmonics and room results) but not the history. Store's stored response,
`scm-ui:/fra:stored`, is moved into the history once, as an entry marked Ref whose result line says it holds H1's gain
and phase only, and the old key is removed.

**The panel.** `#fra-history-panel` in the side column, after the run's settings, holds `#fra-history-list`, newest
first, a toggle button per measurement: a colour square, kept in its room while the measurement is hidden; a tick while
it is shown; `#N method · inputs · time`, N its number (the date before the time when not today; "· measuring" or "·
incomplete" for a partial result), cut with an ellipsis, the whole text as the title; and the marks 1k Norm and Ref. The
row picked last is outlined. A click on a hidden measurement shows it and picks it last; a click on a shown one hides
it. A new measurement is shown and picked last, and the others are hidden (the user's choice); a click shows them again.
The measurement picked last is the latest picked that is still shown; with none shown there is none, and the buttons are
disabled. The buttons act on it: `#fra-hist-del` (Delete) removes it for good, and a measurement's fits of the list with
it (the entries whose `result.synthesized.from_id` names it, Section 13.8), the note line naming them until the next
action in the list; `#fra-hist-ref` (Ref) marks it as the reference, or unmarks it; `#fra-hist-norm` (1k Norm) switches
it between normalized at 1 kHz and as measured (below), pressed while it is shown normalized; `#fra-hist-save` (Save)
saves it as CSV; `#fra-hist-save-rel` (Save norm.), enabled while a reference is marked and another measurement is
picked last, saves it relative to the reference; `#fra-dist-csv` (Save harm.) and `#fra-room-csv` (Save room) save a
synchronised sweep's harmonics and its room parameters, which lie on grids of their own (1/24 octave apart; per band)
and so go to files of their own (Sections 13.3 and 13.4). The user chose the buttons together in this row, the files
apart; the two are shown only while the measurement picked last has what they save, and they stay last in the row, so
that no other button moves. While a measurement is marked Ref, the magnitude, the phase and the group delay are drawn
relative to it, the magnitude in dB re Ref or, with `#fra-mag-scale` on `lin`, as × Ref; `#fra-hist-ref` again on the
reference unmarks it (framework_plan.md, Section 51.7). `#fra-history-note` counts the measurements and the shown ones.
While a reference is marked and a measurement shown reaches below the reference's first or above its last frequency with
a gain, where it has no value relative to the reference, the line gives the reference's range instead, "Ref #N covers
only 10 Hz to 20 kHz" with three significant digits, in the caution colour (the user's choice); its title names those
measurements and the side where they have none, then the count.

**The 1k Norm switch** (framework_plan.md, Section 88). Each measurement is shown as its switch says (`shownResult` in
`web/fra.js`): as measured while the switch agrees with how the run was measured; normalized afterwards, the gain of H1
(and of H2 with a reference input) divided by its own gain at 1 kHz, the run's 1 kHz point or the value between the
nearest points either side, linear in dB against $\log f$ (`responseAt` in `web/fra_math.js`, plan Eq. 327), the phase
as measured (plan Section 115); or, for a run normalized when measured, H1 with the result's `norm_db` and `norm_deg`
added back. A run normalized when measured before the gateway divided the gain only, its `norm_deg` not 0, is shown
switched on with `norm_deg` added back to its phase. A run whose points do not lie on both sides of 1 kHz, or one
normalized when measured whose result lacks `norm_db`, is refused: `#fra-history-note` says why in the caution colour,
"#4 covers 2 kHz to 20 kHz, not 1 kHz: not normalized" or "#4 was measured normalized, its 1 kHz value not kept" (the
user's choice), while that measurement is picked last and until the next action in the list, and the measurement stays
as it was. The list's 1k Norm mark follows the switch, and the row's and the button's titles say how the measurement is
normalized: at its 1 kHz point, interpolated between which two points, or when measured. Everything that reads a
measurement reads it as shown: the plots and their readouts, the units (a normalized gain stays relative), the result
line ("normalized at 1 kHz (interpolated)"), the plots relative to the reference, the loop plots and margins, the limit
lines' verdict, Save and Save norm. Save's CSV names its columns as shown and, when the switch differs from how the run
was measured, adds a comment line after the time lines: "# normalized at 1 kHz, interpolated between 909 Hz and 1.1 kHz
by the 1k Norm switch" or "# as measured: the run's normalization at 1 kHz undone by the 1k Norm switch".

**What is drawn.** The magnitude, phase and group-delay plots draw every measurement shown, the one picked last on top,
in its colour: `--ch1` to `--ch4`, `--cross` and `--marker` in turn, the first colour no other shown measurement has;
past six shown, colours repeat. With a reference input H2 is drawn dashed beside H1 in the same colour. With Relative to
Ref on Difference, each measurement shown is drawn as $20\log_{10}|H/H_\mathrm{ref}|$ in dB re Ref and the phase
difference within $\pm 180^\circ$ in ° re Ref, from H1; on Ratio as $|H|/|H_\mathrm{ref}|$, × Ref, with the same phase
difference. The reference is read at each measurement's frequencies by linear interpolation of its dB and unwrapped
degrees against $\log_{10} f$ and is left out beyond its first and last frequency; the smoothing applies to the gain
difference as to the magnitude; the group delay is that of the phase difference. The magnitude's linear scale (Section
30.5) applies with Off. The stacked plots span the frequencies of every measurement shown. The coherence, SNR and
distortion plots, the loop margins and plots, the limit lines' verdict, the result line and the room and harmonic
results belong to the measurement picked last; the room and harmonic results show only while it is the run they came
with, and the impulse and its gate stay with the newest impulse. The SNR and the coherence, one trace each, are drawn in
that measurement's colour, its square in the list (the user's choice); the distortion plot keeps a colour per harmonic.
The cursor's readout gives each series at the frequency nearest the cursor's on its own frequencies, named by its number
(`#3`) when several are shown, then H1 or H2, the unit once at the end. The result line names the measurement picked
last by its number, "Measurement 3 · …", not by the engine's run, which the page no longer shows.

**The files.** Every file the page saves of a measurement is named by its number N. Save writes the measurement picked
last as `fra-N.csv` (`fra-N-partial.csv` for a partial result, `fra-N-gated.csv` for an impulse measurement; Section
22.6 for the columns); the Save CSV button beside Run, which wrote the same file, is gone. Save norm. writes
`fra-N-re-M.csv`, M the reference's number, with the columns `frequency_hz`, `gain_db_re_ref`, `gain_ratio_re_ref` and
`phase_deg_re_ref`, H1 at the measurement's frequencies, empty where the reference has no value. The distortion plot's,
the room results' and the impulse's files are `fra-N-harmonics.csv`, `fra-N-room.csv` and `fra-N-impulse.wav`; a run the
history holds no entry for keeps `fra-run-` and the engine's run.

`frontend/checks/fra_page_check.js` checks the list's order, the new measurement shown and picked last, the click that
hides and shows, the ticks, squares and outline, two shown in two colours, Ref and its mark, the buttons' states,
Difference, Ratio and Off at the cursor, Save's and Save norm.'s names and lines, the note line, the state in
`localStorage`, 1k Norm, the 1k Norm switch (on by interpolation, refused for a run without 1 kHz, off with `norm_db`
and `norm_deg`, refused without them, the CSV's comment line, the phase as measured, a run kept from before with its
phase added back), Delete and a result sent again staying deleted, the reference deleted, and Store's response moved
into the history. `scripts_archive/frontend_edits/fra_history_shots.py` draws the panel and the plots in a headless Edge
and reloads the page to see the history come back from IndexedDB.
## 31. The scope's triggered average and the spectrum's vector average

framework_plan.md, Section 52, defines both (Eqs. 208 to 216). This section gives the contract between the engine, the
gateway and the page.

### 31.1 The engine

Code 48 `SCOPE_AVERAGE` (target 0):

| `iargs` | Content |
|---|---|
| 0 | The action: 0 set the mode and count and start again, 1 stop (records are no longer added; the average stays), 2 continue, 3 start again |
| 1 | With action 0, the mode: 0 off, 1 linear, 2 exponential |
| 2 | With action 0, the count: linear, the records of a complete average (0: until stopped); exponential, the time constant in records, at least 1; at most $10^6$ |

The setting is kept and set again after a reopen of the input. The average starts again when code 30 changes the
trigger, the mode, the span or the position (not the pixel count alone). While it is on, the scope takes every trigger
whose trace does not overlap the one before. In single mode with a linear count the scope is armed again after each
trace until the average is complete.

The results mapping is of layout version 5, with a tenth slot after the others, so that none moved:

| Slot | Kind | Name | Channels | Points |
|---|---|---|---|---|
| 9 | 10, `RES_SCOPE_AVG` | `scope_average` | The input's | One second of the input (the longest span), 32-bit floats per channel |

While the average holds records, the scope's slot 0 holds the average instead of the newest trace, reduced as a trace is
(minimum-maximum pairs beyond `max_points`), with flag bit 9 `RESF_AVERAGED`, `x0` $= -P/f_s$ and `trigger_time` the
newest record's; at most 30 a second of capture. Slot 9 holds the same at full rate, one row of `points` = $S$ frames per
channel, at most 10 a second, and when the average completes or is stopped. Before the first record the scope's slot
holds the traces as before. Both carry `ScopeResultInfo` at byte 152 (each kind's own info, Section 30.2):

| Offset | Field | Type | Content |
|---|---|---|---|
| 152 | `records` | 64-bit unsigned | Records in the average |
| 160 | `skipped` | 64-bit unsigned | Triggered records not added: a break in their frames, or frames overwritten |
| 168 | `generation` | 64-bit unsigned | Incremented at every setting and start |
| 176 | `mode` | 32-bit unsigned | 0 off, 1 linear, 2 exponential |
| 180 | `count` | 32-bit unsigned | As code 48's `iargs[2]` |
| 184 | `held` | 32-bit unsigned | 1 while stopped |
| 188 | `complete` | 32-bit unsigned | 1 when a linear average of `count` records is complete |

Bit 18 of code 33's `iargs[2]` asks for the spectrum's vector average (Eq. 215 of the plan), with the linear, exponential
or latest-frame average code and only with the triggered spectrum (bit 16); peak hold or untriggered frames are refused
("vector average needs triggered frames").

### 31.2 The gateway and the page

The state gains `scope_average`: `mode` (`off`, `linear`, `exponential`), `length_by` (`count`, `unbounded`), `count`
(1 to $10^6$), `hold`, `message` (the engine's reply). The page message `scope_average` takes the same keys and
`action` (`restart`, `stop`, `continue`); a change of the settings starts the average again. The gateway sends the
setting when it finds an engine. The state's `spectrum` gains `vector` (true or false), sent as bit 18 when `triggered`
is true and `average` is not `peak`; the spectrum's CSV settings carry it.

The readout gains, while the average is on, `scope_average`: `mode`, `records`, `target` (the count), `complete`,
`held`, `skipped`, and `showing` (the scope's newest result is the average). While `showing`, the waveform measurements
(Section 18) and the scope's CSV trace (with `average_records` in its settings) are of slot 9's full-rate average.

The main page's Scope panel has the list "Averaging" (`savg`: `off:count`, `linear:count`, `linear:unbounded`,
`exponential:count`), "Triggers" (`savg-count`), the buttons Restart averaging and Stop/Continue averaging, a reply line
and the count in the heading (`scope-avg`); the list follows the state. The spectrum's Averaging list has
`vlinear:count`, `vlinear:unbounded` and `vexponential:count`, listed only while "Trigger with scope" is ticked.

## 32. Filter coefficients designed by other tools

The generator filter (Section 25) and the input filter (Section 20) take coefficients designed with another tool, such
as pyfda, SciPy, MATLAB or Octave, so that a filter made there need not be rebuilt from blocks (plan, Section 64). Both
read them with the same code (`gateway/src/coeff_import.h` and `.cpp`) and edit them with the same page fields
(`frontend/web/coeffparse.js`).

### 32.1 A set of coefficients

A set is an object with these fields; only the form's own list is read.

| Field | Meaning |
|---|---|
| `form` | `sos` (second-order sections), `zpk` (zeros, poles and gain) or `fir` (FIR taps); `fir` when absent |
| `fs_hz` | The sample rate the coefficients were designed at (Hz); required |
| `gain` | A factor on the whole filter: SciPy's $k$, the product of MATLAB's scale values, or 1 (the default) |
| `label` | A name for the summary, for example the file's (at most 120 bytes; longer is cut) |
| `sos` | Rows of six numbers $b_0, b_1, b_2, a_0, a_1, a_2$ as SciPy and MATLAB write them; at most 48 rows |
| `zeros`, `poles` | Roots in the $z$-plane, each $[\mathrm{Re}, \mathrm{Im}]$ (or a real number); at most 96 of each |
| `fir` | Taps of any length up to 4095 and any shape |

A field that is not as the table says is refused with the part named, for example "block 2 (coefficients): section 3
is not six numbers b0 b1 b2 a0 a1 a2", "…: tap 2 is not a number", "…: the form must be sos, zpk or fir" or "…: more
than 4095 taps".

What a set makes at the stream's rate $f_s$: a section per row, each divided by its $a_0$, the gain folded into the first
row's numerator; for `zpk`, sections paired as `scipy.signal.zpk2sos` pairs them (`pairing="nearest"`; more zeros than
poles add poles at $z = 0$, more poles than zeros add zeros at $z = 0$), with the gain $k$; for `fir`, the taps times the
gain. A root within $100 \times 2^{-53}$ of its size of the real axis counts as real; each root above the axis needs one
below it within $10^{-9}$ of its size of its conjugate, and the pair is replaced by its mean and that mean's conjugate.
The refusals, after the part's name:

| Reply | When |
|---|---|
| "no design rate is given" | `fs_hz` absent, null or not above 0 |
| "designed for 44100 Hz, but the stream runs at 48000 Hz; design it again at that rate" | `fs_hz` differs from the stream's rate by more than $10^{-9}$ of it |
| "no sections are given", "no taps are given" | An empty list for `sos` or `fir` |
| "49 sections, more than 48" (or 16 in the input filter); "300 taps, more than 255" | The part's limit |
| "section 1 has a0 = 0" | A row whose $a_0$ is 0 |
| "the zero 0.5+0.5j has no conjugate; complex zeros come in pairs" (and the same for a pole) | A complex root without its conjugate |
| "the pole 1.01+0j lies on or outside the unit circle (\|p\| = 1.01), so the filter would not be stable" | A pole of a `zpk` set with $\lvert p \rvert \ge 1$ |
| "a pole lies on or outside the unit circle (\|p\| = 1.1), so the filter would not be stable" | A section whose largest pole modulus is 1 or more |
| "the coefficients are not finite" | A value that overflowed in the division or the product |

An FIR is linear phase when its taps are symmetric or antisymmetric within $10^{-9}$ of the largest tap's size; it then
has the constant delay $(L-1)/(2 f_s)$ (plan, Eqs. 251 and 252).

### 32.2 The generator filter's block

A block of kind `coefficients` carries the fields of Section 32.1 beside `kind` and `bypass`. Its sections join the
cascade in the blocks' order and its taps the FIR (convolved with the other FIR blocks'), within the limits of Section
25.1. Its summary reads, for example, "coefficients, 6 second-order sections (ellip.csv)", "coefficients, 5 zeros and
5 poles" or "coefficients, FIR, 64 taps, not linear phase", and a refusal names it ("block 1 (coefficients): …"). When
the filter's FIR is not linear phase, `delay_ms` is null in the view and in `generator.filters`, `phase_deg` keeps the
FIR's own delay, and `gd_ms` is the group delay of plan Eq. (253); a point where the FIR's sum $S$ is within $10^{-9}$ of
$\sum \lvert h[n] \rvert$ counts as a null, as a section's zero does. The Generator page's block list offers
"Coefficients (imported)"; its design line and filter box read "64 taps, not linear phase" for such an FIR.

### 32.3 The input filter's imported part

The settings (the page's message, the state's `filter.channels[c].cfg`, the view's `cfg`) gain `imported`: `on` and
the fields of Section 32.1. The state and the view carry it only while it is on; a page's request that holds it asks
for a preview. Fields that cannot be read become the design's problem ("the imported filter: tap 2 is not a number").
Its sections follow the high-pass's and the low-pass's in the chain, before the parallel group, and share the 16
sections with them and with the calibration's equaliser (Section 22.2), which counts them. Its taps, times the gain,
run with the Gaussian low-pass's when both are on, convolved, at most 255 together ("the Gaussian low-pass and the
imported taps together need $N$ taps, more than 255", $N$ the two lengths' sum less one). Its summary reads "imported FIR, 64 taps, not linear phase" and
so on, after the sides'. The settling time is the slowest pole's decay by 80 dB plus the FIR's length. The FRA's
correction uses the response with the imported part. For an imported part alone, the passband reference of the plots
is the frequency of its largest gain on their grid.

With imported taps the gateway loads the FIR tap by tap: code 98 (`FILTER_TAPS`, Section 20.1) for every eight taps of
the FIR, under the apply's load number, then code 91 with the taps' count in `args[2]` and 0 in `args[1]`. Without
imported taps nothing changes: the engine makes the Gaussian from its width.

### 32.4 The pages

Both pages edit a set with the fields of `coeffparse.js`: the form (Second-order sections; Zeros, poles and gain; FIR
taps) with an information icon on its label that holds the formats and the part's limits; Designed at (Hz), which a
new set takes from the output's rate on the Generator page and from the input's on the Filters page; Gain, one number
or several that are multiplied; a box per list (Sections: b0 b1 b2 a0 a1 a2 per line; Zeros and Poles; Taps), each
with a Load file button that reads a `.csv`, `.txt`, `.tsv`, `.dat` or `.fcf` file into it and takes the file's name as
`label`; and a reserved line under the boxes that says what was read ("6 sections from ellip.csv"), or, in the caution
colour, what could not be read ("Not read: line 3 has 5 numbers; a section has six: b0 b1 b2 a0 a1 a2; the
coefficients read last stay in use"). Text that cannot be read sends nothing. The text may hold rows separated by new
lines, by semicolons as in MATLAB, or between a Python list's inner lists, numbers separated by spaces, tabs or
commas, and semicolons between columns when every one of several lines holds one; brackets, NumPy's `array(...)` and
`dtype=...`, an assignment's start (`b = `), comments after `%`, `#` or `//`, and rows of words (headings) are skipped;
in sections, the rows after a line `Scale Values:` are scale values whose product becomes the gain; as taps, a text
that holds a heading with "denominator" is refused. Complex numbers are written `0.5+0.2j`, `(0.5-0.2j)` or
`0.5000 - 0.2000i` (spaces on both sides of the sign; `0.5 -0.2i` is two numbers, as in MATLAB). Switching the form
drops the other forms' lists. On the Filters page the panel "Imported coefficients" follows the low-pass's, with its
tick box in its heading; its fields are disabled while it is off, a preset leaves it as it is, and Revert takes back
the applied one.

### 32.5 Checks

`gateway/checks/coeff_import_check` compares both parts with SciPy's designs (reference data from
`notes/framework/scripts_archive/fir_import/coeff_reference.py` in `gateway/checks/data/coeff_import.json`) and checks
the commands the input filter sends; `frontend/checks/coeffparse_check.js` checks the parser;
`genfilter_page_check.js` and `filters_page_check.js` check the fields on the pages; `engine/diagnostics/simd_checks`,
`dsp_checks`, `command_checks` and `input_filter_check.py` check the engine's general FIR and code 98 (plan, Table
123).

## 33. The X–Y window and the main page

The X–Y display runs in a browser window of its own, fed by the main page (plan, Section 76). It needs no route and no
message of the gateway: the gateway serves `/static/xy.html` as it serves every file of `frontend/web`, and the two
pages talk with `window.postMessage`.

### 33.1 Opening the window

The scope's heading on the main page has a button X–Y (`scope-xy`), which opens `/static/xy.html` in the window named
`scm-xy` with the features `popup,width=980,height=680`; a second press loads the page again in that window and brings
it forward. The window's header is every page's (Section 8.3), and its links open the other pages in their own
windows. The width leaves the header clear, which needs 848 px inside the window (plan, Section 76.5), and room for the
plot beside the side panel.

### 33.2 The messages

Both pages post at their own origin (`location.origin`) and ignore a message from another origin or one that is not an
object.

| Message | From, to | When | Fields |
|---|---|---|---|
| `scm-xy-hello` | The window to the main page (`window.opener`) | Once a second, from when the window has loaded, and at once when its persistence's settings change | `grade` (Section 33.5) |
| `scm-xy-bye` | The window to the main page | When the window closes or loads again (`pagehide`) | None |
| `scm-xy-trace` | The main page to the window | With every scope trace while the window counts as open, and at once at the first hello | Below |
| `scm-xy-picture` | The main page to the window | With every X–Y picture while the window's persistence is on | Section 33.5 |

The fields of `scm-xy-trace`:

| Field | Meaning |
|---|---|
| `channels`, `points` | The trace's channels, and its points per channel |
| `minmax` | The trace holds pairs of minima and maxima (the frame's flag `FLAG_MINMAX`); the window then draws nothing |
| `x0`, `dx` | The time of the first point from the trigger, and the time between points (s), as in the frame |
| `rate` | The input's rate (Hz) |
| `data` | A `Float32Array` of `channels` × `points` values, channel after channel, in full scale, copied from the frame |
| `factors`, `units` | Per channel, the factor from full scale to the unit the main page shows, and that unit (`FS`, `V` or `Pa`) |
| `stopped`, `held` | The scope is stopped; the display is held (Hold), as the main page marks its plots |
| `gradeMessage` | The gateway's reply about the window's persistence while it is on (Section 33.5), or empty |

The main page counts the window as open while the window it knows is not closed and its last hello is less than 3 s
old, and checks that once a second (`xyCheck`). It takes a hello from any window of its origin as the window
(`ev.source`), so that a window left open while the main page reloads is found again, and a bye only from that window.
At each hello the window checks its opener: when `window.opener.closed`, or when `window.opener` is null after the
window had an opener when it loaded (as Edge gives it once the opener is closed), it closes itself, and says that the
main page is closed if the browser keeps it open; without an opener from the start it asks to be opened from the main
page's scope.

### 33.3 The points asked for

While the window counts as open, the scope's `pixels` (Section 8) is the larger of the plot's own and
$\lceil \mathrm{round}(T f_s)/2 \rceil + 1$ for the span $T$ at the input's rate $f_s$ (`xyPixels`), so that the engine
sends every frame. The second applies only while it is at most 65 536, the gateway's largest, since a longer span comes
as minima and maxima whatever is asked for (plan, Eq. 276). While x is zoomed, the zoom's own rule applies as well
(Section 9.8). A change of the window's state sends the scope's settings again. The settings are every page's, so
every page's scope traces carry every frame while the window is open.

### 33.4 The window's display

The settings, kept in the browser (`data-persist`, under `scm-ui:/static/xy.html:<id>`): X input and Y input (`xy-x`,
`xy-y`; inputs 1 and 2 by default, a choice kept while that input exists); Scales (`xy-scale`: `equal`, the default,
or `independent`); Range (`xy-range`: `auto` or `hand`, with `xy-xlo`, `xy-xhi`, `xy-ylo` and `xy-yhi`); Draw
(`xy-draw`: `lines` or `points`). Equal scales apply only when both inputs have one unit (plan, Eq. 277), and the auto
range is the plan's Eq. (278). The zoom is the shared one, with equal scales (Section 9.8). The side panel has the
trace's frames and span; the rms of each axis and the correlation coefficient $r$ (plan, Eq. 279); and one message
line, the main page's state first, then the note on units. The plot is marked held or stopped as the scope is, and
"no new trace for 3 s" from the hello after 3 s without a trace.

The heading's scale controls (Section 9.2), x and y (`xy-x-scale-dn`, `-val`, `-up`, `-auto`, and the same for y):
Auto, or ± a value $v$ about zero in the axis's unit, $v$ from $10^{-9}$ to 10 in steps of 1, 2 and 5 times a power of
ten, not kept in the browser; on equal scales one value for the shorter axis, the longer one at 1:1 (plan, Eq. 284),
its box showing its own half-range. Range `auto` is labelled From the heading; while Range is `hand`, the boxes show the
four values' half-widths, and a press of − or + sets Range to `auto`, the pressed axis stepping from its half-width and
the other at the value at or above its own. The Persistence panel (Section 33.5): `xy-persist-length` (`0.5`, `2`, `10`
or `inf`), `xy-colour` (`channel` or `map`) and `xy-cmap` (viridis, magma, inferno, cividis, plasma or turbo), kept in
the browser, and the buttons On (`xy-persist-on`), Off (`xy-persist-off`) and Clear (`xy-persist-clear`), whose state is not kept.
On holds the axes: each axis on Auto takes the 1-2-5 value at or above its extent from zero, on equal scales the one
shared value that holds both, so that the picture starts again only on a deliberate change (plan, Section 76.8). Clear
sets the heading's axes back to Auto, fits them afresh, holds them and numbers the settings anew, so that the engine
starts the picture again; with By hand it only numbers them anew. The heading wraps onto a second line in a narrow
window.

### 33.5 The persistence, computed in the engine

The window's colour-graded picture of every frame (plan, Section 76.7) is computed in the engine and travels through
the gateway and the main page.

**Window to main page.** The hello carries `grade`: null while the persistence is off, or `{on: true, length_by:
"seconds" | "infinite", length, width, height, x, y, x_range: [lo, hi], y_range: [lo, hi], seq}`. The size is the
plot area's in CSS pixels, the width rounded down to a multiple of 4, both within 16 to 1600 by 16 to 800; `x` and `y`
are the inputs from 0, the ranges are the axes drawn divided by each input's factor (FS), and `seq` is the window's
number for these settings. The window says hello at once when they change.

**Main page to gateway.** At a hello whose `grade` differs from the one sent last, `{"type": "xy_persist", ...}` with its
fields; `{"type": "xy_persist", "on": false}` when the window's persistence goes off or the window goes. The views
message has `xy_persist` true while it is on. A page that connects again sends the settings again at the next hello.

**Gateway to engine.** Code 49, with a new tag at each setting, at the gateway's `--persist-rate`, and to every engine
the gateway finds, off as well:

| Code | Name | Arguments | Results | Effect |
|---|---|---|---|---|
| 49 | `XY_PERSIST_SET` | `iargs[0]` width $W$ (16 to 1600, a multiple of 4), `iargs[1]` height $H$ (16 to 800), `iargs[2]` bit 0 on, `iargs[3]` the channels $x + 256 y$; `args[0]` the length in seconds (0 or less: infinite), `args[1]` pictures per second of capture (0.5 to 100; 0 gives 10), `args[2]` and `args[3]` X's range, `args[4]` a tag that the pictures carry back, `args[5]` and `args[6]` Y's range (FS) | `results[0]`: the generation | Takes the settings and clears the picture; without bit 0 the picture is off and its buffer freed. Refused (`result_code` 3, the reason in `reply`) for a size or a rate out of range, a length that is not a number, a channel the stream does not have, or an empty range. The engine keeps the last settings and sets them again after a reopen of the input |

**The slot.** Slot 10, `xy_persist`, of kind 11 (`RES_XY_PERSIST`), layout version 7: one picture of $W H$ bytes, row
by row from the top, each byte $b = \mathrm{round}(255\sqrt{h/h_\mathrm{max}})$ of the pixel's weighted hits $h$
(Section 24.2); `points` $W H / 4$, `x0` the lower end of X's range and `dx` one column's width (FS); and
`PersistResultInfo` at byte 152 as in Section 24.4, with `records` the frames counted since the last clear,
`frames_held` (layout version 8 and later) the frames the picture holds, and `skipped` and `dropped` 0.
Every piece of input the live processor reads, after the input filter, is added, its column from X's value and its row
from Y's (plan, Eq. 280), by the per-sample rule, joined to the piece before unless a break lies between them; the
weights are in seconds of capture. The slot is published as the persistence slot is (Section 24.4).

The frames held (`persist_xy_held`, plan Eq. 291) are those of the last $L$ seconds by frame number: of the frames
numbered $m - \mathrm{round}(L f_s)$ to $m - 1$, $m$ the number after the latest frame counted and $f_s$ the
stream's rate, those counted, so that the frames lost at a break are left out. Without a break and once the picture
is older than $L$ they are $\mathrm{round}(L f_s)$, 96 000 at 48 kHz and 2 s. With an infinite length they are every
frame counted since the last clear, `records`.

**Gateway to page.** Binary messages of kind 9 to the pages that ask for the view `xy_persist`, laid out as those of
kind 7 (Section 24.5) with `channels` 1, the window's `seq` and bit 19 set: the frames held follow the rows touched as
a 64-bit float, and the bytes start at offset 96. They are sent only when they carry the latest tag. A picture sent
again from the gateway's cache is aged as one of kind 7 is. The state message has `xy_persist`: the settings, `message`
(the engine's reply) and the latest picture's `records`.

**Main page to window.** `scm-xy-picture`, with the picture decoded and inflated:

| Field | Meaning |
|---|---|
| `w`, `h` | The picture's size in pixels |
| `bytes` | A `Uint8Array` of `w` × `h` bytes, row by row from the top, handed over (transferred) |
| `fade`, `rate` | $F$ at the picture's publication and $\lambda$ per second (Section 24.5) |
| `rowFirst`, `rowEnd` | The rows touched; every byte outside them is 0 |
| `generation`, `records`, `framesHeld` | As the slot has them (`framesHeld` its `frames_held`; null from a gateway without bit 19) |
| `seq` | The window's number for the settings |
| `x0`, `dx` | The lower end of X's range and one column's width (FS) |

The trace messages carry `gradeMessage`, the gateway's `xy_persist.message` while the persistence is on.

**The window.** It shows a picture only while the picture carries its latest `seq`, stretched to the plot area in place
of the trace, through the colour tables and the fade of Section 24.5, in the Y input's colour or the colour map chosen;
the fade stops while the plots are held. With the persistence on, a trace of minima and maxima sets only the auto
ranges. The persistence panel's line gives the frames that picture holds: "96 000 frames in the last 2 s" with a
length in seconds, "1 234 567 frames since Clear" with an infinite one (Clear and every change of the settings
start a new picture), and "N frames counted", the `records`, from a gateway that sends no frames held.


## 34. Runs of exact zeros in the input

A run of more than 10 consecutive samples that are exactly zero on an input channel, after a non-zero sample on that
channel, is reported as a suspicion: a live input whose converter has 24 bits almost never gives exact zeros, so such a
run points to data replaced by silence between the converter and the program (framework_plan.md, Sections 69 and 77;
an idle input whose noise is small against the converter's step, as on a 16-bit converter, can give them by chance,
plan Section 77.4). The samples are left as they are and no count of the
stream status record changes.

### 34.1 The engine's event

The capture thread checks every packet it writes, per channel and after the channel mapping (`engine/src/ingest.cpp`,
`zero_runs_scan`; the length in `ingest.h`, `kZeroRunFlag` = 10). A channel is counted from its first non-zero sample on;
the zeros the ingest writes itself (a gap, a silent packet) and a new session send every channel back to waiting for
one. A run gives two events of code 25:

| Code | Name | `index` | `arg0` | `arg1` | `text` |
|---|---|---|---|---|---|
| 25 | `EV_ZERO_RUN` | the run's first frame (input index) | the channel, 0-based | 0 when the run passes 10 frames; its length in frames when it ends | none |

A run that has not ended when the stream stops gives the first event only. The control mapping's layout does not
change: the event ring holds the new code like the others, and its name is "zero run".

### 34.2 The gateway's count and the state

The gateway counts the events with `arg1` 0 whose `stream` is the input slot now open, for that slot and generation;
another input stream starts the count again. It keeps the channel (1-based) and length of the last run that ended.
The state's `input` carries them: `counters.zero_runs` (the count) and `zero_run_last` (`channel`, `frames`, or null).
The `counters` message with `streams` `input` or `both` sets both back to zero, with the engine's counters of the
input (code 66). The state's `events` name the code "zero run".

### 34.3 The status every page shows

While the count is above zero and the input has no break, the status reads "running, runs of exact zeros in the input"
in the caution colour (`level` `warning`, the user's choice of a wording of its own), after the stream's own state,
"input silent: every sample zero" and the breaks of Section 8.4, which come first. Its `status_detail`, which the pages
put in the status line's tooltip, gives the count, the last run that ended ("the last: input 3, 48 frames (0.25 ms)"),
that it is a suspicion only, and where to clear it. The header's Clear (Section 8.3), which resets both streams'
counters, shows with this status as it does with the breaks, and clears the count. The header's acquisition summary
does not show the count: the user chose the Input panel alone for it.

### 34.4 The main page

The Input panel's line under the levels reads "Clipped samples N · Zero runs N": the zero runs in the caution colour
above zero, "Zero runs -" without an input stream, an information icon beside them, and the last run's input, length,
duration and length in USB packets of 125 µs (Eq. 259 of the plan) in their tooltip. The × at the end of the line sends
the input's counters reset and clears both counts; it is off while both are zero or unknown.

### 34.5 Checks

`engine/diagnostics/core_checks` (runs of exact zeros), `gateway/checks/gen_check` (part 7),
`gateway/checks/main_check` (the status's detail), `frontend/checks/page_logic_check.js` (input zero runs) and
`frontend/checks/header_check.js` (the header's Clear with the status); framework_plan.md, Section 77.3.

### 34.6 The engine's console: each run of zeros and each drop, with when it happened

The engine writes a line to its console for every run of zeros and for every event that says frames were lost,
dropped or skipped, on WASAPI, ALSA and an ASIO driver alike (framework_plan.md, Section 110.21;
`engine/apps/engine_main.cpp`, `events_to_console`). Its main loop reads the control ring's events as they come, and
each line gives the moment the event happened, as the local time of day to the millisecond, and the frame's index in
the stream's ring, which a recording of the stream keeps. The moment is the frame's time from the stream's block
records, that is from the packets' time stamps (on an ASIO driver the callbacks' times, smoothed:
`block_log.h`, `blocks_time_of`), else the event's own time stamp, else the moment the line is written, which the line
then says ("read then; no time stamp"). The lines, after the console's usual "[hh:mm:ss] [engine]" of the moment they
are written:

| Event | Line |
|---|---|
| `EV_ZERO_RUN`, `arg1` 0 | "input: channel 3 exactly zero from 14:02:07.415, longer than 10 frames so far (frame 1234567)" |
| `EV_ZERO_RUN`, its length | "input: channel 3 exactly zero from 14:02:07.415 for 48 frames (0.250 ms) (frame 1234567)" |
| `EV_GAP` | "input: 192 frames (1.000 ms) missing at 14:02:07.415, written as zeros (frame 1234567)" |
| `EV_LONG_GAP` | "input: N frames (… s) missing at …, more than a gap may be: a new session starts (frame …)" |
| `EV_POSITION_BACK` | "input: the device's position went back by N frames at …: a new session starts (frame …)" |
| `EV_TIME_MISMATCH` | "input: a packet of N frames dropped at …, its position and time stamp M frames apart (frame …)" |
| `EV_REFUSED` | "input: a packet of N frames refused at …, the ring's lossless reader behind (frame …)" |
| `EV_REPEAT_DROPPED` | "input: a packet of N frames that repeated the one before dropped at …, the first in this session (frame …)" |
| `EV_DISCONTINUITY` | "input: the driver marked a discontinuity at … (frame …)" |
| `EV_UNDERRUN` | "output: N frames (… ms) skipped at …, the device ran out of frames (frame …)" |

A run that starts at one frame on several channels is one line ("channels 1 and 3", "all 6 channels"). The driver's
discontinuity mark on the packet right after a gap (an ASIO driver's jump, a WASAPI glitch) adds no line of its own. At
most 20 lines are written in a second; the events past that are counted in a line of their own when the second ends,
and events the ring overwrote before they were read are counted too. The engine's line with the input's counts
("input warnings: gaps=… repeated=… time_mismatches=…") stays as it was.

## 35. The 3D waterfall window and the main page

The 3D waterfall runs in a browser window of its own, fed by the main page (plan, Section 80.7). It needs no route and
no message of the gateway: the gateway serves `/static/waterfall.html` as it serves every file of `frontend/web`, and
the two pages talk with `window.postMessage`.

### 35.1 Opening the window

The spectrogram's heading on the main page has a button 3D (`sg-3d`), which opens `/static/waterfall.html` in the
window named `scm-waterfall` with the features `popup,width=1100,height=700`; a second press loads the page again in
that window and brings it forward. The window's header is every page's (Section 8.3), its links open the other pages
in their own windows, and the width leaves the header its 848 px (Section 33.1).

### 35.2 The messages

Both pages post at their own origin (`location.origin`) and ignore a message from another origin or one that is not
an object.

| Message | From, to | When | Fields |
|---|---|---|---|
| `scm-wf-hello` | The window to the main page (`window.opener`) | Once a second from when the window has loaded, and soon after slices are wanted | `seq`, `slices`, `every` (below) |
| `scm-wf-bye` | The window to the main page | When the window closes or loads again (`pagehide`) | None |
| `scm-wf-rows` | The main page to the window | With every frame of spectrogram rows while the window counts as open (`history` false), and as the answer to a hello whose `slices` is above zero while rows are kept (`history` true) | Below |
| `scm-wf-context` | The main page to the window | At each hello that wants no slices, or before any row is kept | The context (below) |

A hello's `slices` is the number of slices the window wants from the rows the main page keeps for its spectrogram, 0
when it wants none; `every` is the rows per slice and `seq` numbers the request. The window asks when it loads, when
its count of slices is set at or above the slices it holds, and when its rows per slice change, and asks again at each
hello until an answer with that `seq` comes. The fields of `scm-wf-rows`:

| Field | Meaning |
|---|---|
| `history`, `seq` | False for the rows of a frame as they come; true for an answer, with the request's `seq` |
| `bins`, `dx`, `rowInterval`, `channel` | The rows' bins, bin width (Hz), time between rows (s) and input channel (0-based), as in the frame (Section 8) |
| `rows`, `flags`, `data` | The rows in the message; a `Uint8Array` of their flags (bit 0: the data before the row do not follow on); a `Float32Array` of `rows` × `bins` levels in dBFS, the oldest row first; both copies, handed over (transferred) |
| The context | `rate` (the input's rate, Hz); `off` and `shift` (the offset from dBFS to the unit shown and the shift of the level scale's ends, as the spectrogram's, `sgScale`, Section 22.6); `unit`; `fLo` and `fHi` (the Display panel's lowest and highest frequency, 0 for the defaults; Section 8; the window chooses its axis's kind); `fftWindow` (the spectrogram's window as its list names it); `held` (the main page's display held); `laxis` (the spectrogram's Level axis, `db` or `lin`, which the window takes when it opens) |

An answer holds the slices themselves: every `every`-th row the main page keeps, back from the newest, at most `slices`
of them, the oldest first, each flagged when one of its `every` rows follows a break, the oldest row kept counting
none, as the spectrogram marks none on it. The window takes an answer only to its request in force and rebuilds its
stack from it; to a request made because more slices were wanted, only an answer with more slices than it holds. Rows
of other settings (bins, bin width, row interval or channel) start its stack again. The main page counts the window as
open as it counts the X–Y window (Section 33.2): a window of its origin that is not closed and whose last hello is
less than 3 s old (`wfCheck`, once a second), found again across a reload of the main page; the window closes itself
when the main page closes.

### 35.3 The rows asked for

While the window counts as open, the main page's `views` message (Section 8) asks for `spectrogram` with the
spectrogram unticked too, and a change of the window's state sends `views` again. The rows are the spectrogram's: its
channel, FFT length, window and overlap, as set on the main page.

### 35.4 The window's display

The settings, kept in the browser (`data-persist`, under `scm-ui:/static/waterfall.html:<id>`): Slices (`wf-slices`: 20,
40, 60, the default, 100 or 200); One slice every (`wf-every`: 1, the default, 2, 5, 10 or 20 rows); Angle (`wf-angle`:
0, 20, 30, 45, the default, or 60°); Height (`wf-height`: 30, 40, 55, the default, or 70 %); Draw (`wf-draw`: `filled`,
the default, or `lines`); Colouring (`wf-colour`: `channel`, the default, or `map`, with `wf-cmap`: viridis, magma,
inferno, cividis, plasma or turbo); Frequency axis (`wf-faxis`: `log`, the default, or `lin`); Level axis (`wf-laxis`:
`db`, the default, or `lin`; set to the main page's spectrogram Level axis, the context's `laxis`, when the window
opens, and the window's own after that); Floor (`wf-floor`: `none`, the default, shown as Auto: no floor of
its own, so that a level below Bottom stands at the baseline; or −160 to −60 dBFS in steps of 20 dB); in the
Ranges panel, X from and to (`wf-xlo`, `wf-xhi`, Hz, empty by default), Z from and to (`wf-zlo`, `wf-zhi`, s, empty by
default), Top (`wf-top`: 0, the default, −20, −40 or −60 dBFS) and Bottom (`wf-bottom`: −200 to −80 dBFS in steps of 20
dB, −140 by default). The level lists are labelled in the unit shown, each value plus `shift`, as the spectrogram's
(Section 22.6), and the Ranges panel's Top and Bottom steps (`wf-top-dn`, `-val`, `-up` and the same for `wf-bottom`;
Section 9.2), which stood in the plot's heading, step through them; on a linear Level axis Bottom's list and steps are
off, its box a dash. Y from and to (`wf-ylo`, `wf-yhi`) are not kept: they show the level scale in the unit shown, in dB
Bottom and Top, a value typed between the lists' steps becoming an option of its own in its list (marked typed, kept in
the browser as the others, and gone once another value is chosen); on a linear Level axis, from is an amplitude at the
baseline, zero by default, not kept, and to sets Top to the level of the amplitude typed. While X or Z is empty, its
fields show the range in force greyed (placeholders). Auto (`wf-x-auto`, `wf-y-auto`, `wf-z-auto`) empties X and Z, and
sets Top and Bottom back to their defaults and Y's linear from to zero. A from at or above its to is not taken, and the
panel's message line (`wf-range-msg`) says so. Clear (`wf-clear`) empties the stack, which starts again from the next
row, and the side panel's report of a drop (below).

The geometry is the plan's Eqs. (295) and (296) in device pixels of the plot area, $W$ by $H$, for the $n$ slices the Z
range draws (plan, Eq. 302: slices $i_0$ to $i_1$ by their ages, the stack's $N$ while Z is empty): a slice takes
$h_s = \mathrm{round}(\eta H)$; the steps are $\Delta y = \max(1, \lfloor (H - h_s)/(n - 1) \rfloor)$ and
$\Delta x = \mathrm{round}(\Delta y \tan\varphi)$, at most what leaves the front slice half the width; the front slice's
baseline is the last row, and the back slice's, slice $i_0$, lies $(n - 1)\Delta y$ above it and $(n - 1)\Delta x$ to
the right. The frequency axis lies along the front slice, logarithmic or linear as `wf-faxis` says, over X's from and
to, or over the Display panel's lowest and highest frequency (`fLo`, `fHi`) while they are empty; from 20 Hz on a
logarithmic axis and 0 Hz on a linear one where the lowest is Auto. A slice's level in each pixel column is the largest
bin in the column, or where the bins are wider than a pixel the two around its centre interpolated (as the spectrogram's
`sgColumns`), plus `off`; in dB it is drawn from Bottom (the baseline) to Top (the slice's full height), and on a linear
Level axis at its amplitude between Y's from and Top's, $(10^{(L - L_\mathrm{top})/20} - a)/(1 - a)$ with $a$ their
ratio (plan, Eqs. 300 and 301); above Top at the full height, and at the baseline below the floor or below Y's from. The
drawing is design B of the plan's Section 80.3 (its functions in `frontend/web/wf3d.js`, shared with the zoom
spectrum window, Section 40.5): the picture is a transparent canvas of $(W + L) \times (H + B)$ device pixels, the plot
area and the margins left of it and below it, $L$ and $B$ being the margins' 64 and 30 CSS px in device pixels
and the plot area lying at $x = L$ in it; the labels and the frame are drawn over it (plan Section 142.4; the
zoom spectrum window's picture is its plot area). A new slice makes every slice one slice older, copies the picture
one step toward the front, $(-\Delta x, \Delta y)$, into a second
canvas, and draws the slice that now comes to the back, slice $i_0$, there with `destination-over`, its stroke first and
its fill after it. The slices past the front sink on with each new slice until they leave the picture; the window keeps
them, as many places as still show by the plan's Eq. (369) (`spill`) with $h_s + w + B$ in place of $h_s + w$ and
$M_w + L$ in place of $M_w$, so that a slice is dropped only once its whole render has passed the margins' outer
edges, and a repaint draws them where the shift has them (plan Sections 80.8 and 142.4). Every slice is drawn again,
back to front with `source-over`, after a change of the settings, of the
plot's size or of the context, and once when no slice has come for 1 s. A slice is
filled with its colour at 15 % over the plot's background (by level, the colour map at 40 %), or, drawn as lines, with
the background; its line is its channel's colour (`--ch1` to `--ch4`), or a vertical gradient through the colour map
from its baseline to the top of its height; a slice with a break among its rows takes `--marker`. Under the picture lie
the floor's outline and a line from front to back at each frequency of the axis's grid.

The labels: the frequencies under the front slice, with the axis's unit at its end; the level scale at the front slice's
left edge, with the unit above it, in dB or, on a linear Level axis, as amplitudes from Y's from to Top's in steps of 1,
2 or 5 times a power of ten, as rms amplitudes in FS rms for dBFS (a full-scale sine reads 0.7071 FS rms, as on the
main page, plan Section 96), V rms for dBV and dBu and Pa rms for dB SPL, per √Hz in the density view, with the unit's
prefix (mV, µPa; FS takes none); the times at the slices' right ends, from the back
slice's age, 0 while Z starts at the newest, and negative toward the front, in steps of 1, 2 or 5 times a power of ten
(`niceStep`), each kept 16 px from the last. The plot is marked held as the main page's display is, and "no new row for
3 s" after $\max(3, 3\,T_\mathrm{row})$ seconds without a row, for rows $T_\mathrm{row}$ apart. The side panel has two
value lines, the slices held of $N$ with the time between them, the stack's span, the slices drawn where Z draws part of
the stack and the angle drawn where whole pixels make it differ by more than half a degree from the one chosen (the
whole line in its tooltip), and the rows' input, FFT length and window; and one message line (`wf-message`, two
lines, the whole text in its tooltip): about the main page, or otherwise the last drop of slices that could still show
other than by the drain, Clear or a setting of the window (plan Section 142.4), with the time of day, the count
and the cause (the slices kept fell with the plot's size; the stack rebuilt from the main page's rows that the
window asked for when it opened; rows of other settings, naming what changed), also written once to the browser's
console after "3D waterfall: ", and kept until the next such drop or Clear.

### 35.5 Checks

`frontend/checks/waterfall_page_check.js` (the window in Node: its requests, the slices it keeps, the axes, the ranges,
the geometry and design B's drawing calls), `frontend/checks/page_logic_check.js` (the main page's part: the button, the
views, the rows posted and the answers), `frontend/checks/waterfall_render_check.py` (in a headless Edge: design B
against a full repaint in the browser's canvas, the cost of each, the button and the rows reaching the window) and the
page lists of `frontend/checks/header_check.js` and `replies_check.js`; plan, Section 80.7.

## 36. Presets: the settings in a file, saved and loaded back

A preset is a JSON file of the settings that decide what is measured, written and read by the gateway
(`gateway/src/preset.cpp`, `preset.h`; plan, Sections 86.8 to 86.17). It is saved from the gear's Settings dialog
and with every snapshot, and loaded, whole or by section, from the same dialog. This section gives the file, the
settings the gateway keeps so that a preset can hold them, the routes, the messages and the windows. The file's
format in full, for writing one by hand (every field of every section, the paths section on Windows and on Linux, and
device names as patterns with examples), is `preset_file_format.md`.

### 36.1 Settings the gateway keeps for a preset

Five settings that pages used to keep in the browser alone are kept by the gateway, so that a preset saved from any
page holds them and a load reaches every open page. Each is a top-level field of the state. Four of them are `null`
until the first page connects: that page then sends the copy in its browser, and from then on every page follows the
state and writes it back into its own storage, so that an older copy in a browser never overrides the gateway's.

| State field | Holds | Set by | Pages |
|---|---|---|---|
| `fra_settings` | The FRA page's form: `method`, `excitation`, `mode`, `response`, `reference`, `normalize`, `low_hz`, `high_hz`, `points`, `level_dbfs`, `level`, `settle_ms`, `dwell_ms`, `sweep_s`, `order`, `repeats`, `timeout_s`, `trigger_level`, `tail_s`, `filtered`, `gate`: `{start_ms, end_ms, taper_ms, at_peak}` (`taper_ms` `null` for the page's automatic taper), `refine` (Section 13.7) and `fit` (Section 13.8). It has defaults (`state_defaults.inc`), never `null` | `{type: "fra", action: "settings", settings: {...}}`, from any page; each field merged only as the kind the kept one has; nothing is answered and nothing starts | `fra.js` sends the fields of its form that changed and follows the state, a field with the focus or one sent and not yet shown left alone (below) |
| `sweep_settings` | The Sweeps page's form as the start message's fields (`stimulus`, `outputs`, `response`, `reference`, `input`, `levels`, `freqs`, `order`, `settle_ms`, `dwell_ms`, `window`, `harmonics`, `thdn_target_pct`), and `stops` with each rule as `{on, value}` plus `load_ohm` | `{type: "sweep", action: "settings", settings: {...}}`; the fields named replace the kept ones whole | `sweeps.js` sends the fields that changed after the first state, and follows the state as `fra.js` does |
| `meters_layout` | The Meters page's `panels`, `trend: {span, traces}` and the harmonic box `harmonics: {on, tone, window}` | `{type: "meters", layout: {...}}`; the fields named replace the kept ones whole | `meters.js` adopts it at the first state or seeds it, then sends the interval, the harmonic fit and the log's traces; it no longer sends them at each connection; a layout it sent is held against a state that does not show it yet (below) |
| `spectrum_view` | The main page's `units` ("power" or "density"), `octave_bands: {on, bands}`, `band_power: {on, lo_hz, hi_hz}`, `level_axis` and `sg_level_axis` ("db" or "linear", the spectrum's and the spectrogram's Level axes, plan Section 96); the page computes all of them as before | `{type: "spectrum_view", units, octave_bands, band_power, level_axis, sg_level_axis}`; the fields given replace the kept ones whole | `app.js` sends the views that changed and follows the state as `fra.js` does |
| `histogram` | Its settings as before (Section 30), with `seq` 0 until a page has set them | `histogram` as before | `histogram.js` seeds them at the first state when `seq` is 0 and otherwise follows them |

The FRA, Sweeps and main pages send these forms and follow them through `follow.js` (`ScmFollow.form`), loaded after
`replies.js`, which keeps for each top-level field the value the gateway was last seen to hold and the fields the page
sent (race_audit.md, RACE-13 and RACE-14). A change sends only the fields that differ from the gateway's values, all of
them while the gateway holds none, so that a value typed while a state came is sent when its field is left and a field
the page did not change is never sent back. At each state a field this page sent and the state does not show yet is
left as it is, for up to 3 s (`HOLD_MS`), after which the gateway's value comes in, since another page or a preset may
have set it; the field with the focus is left alone as before. A new connection starts with nothing known. The Meters
page holds its layout the same way, and the Impedance page sends a member of a resistor's group (`r`, `std`: `ohm`,
`extra`, `c_pf`, `l_nh`) alone, which the gateway merges into the group.

Two more pages follow the gateway at every state, not only at the first: the main page follows the spectrum's
averaging, its cross form and pair, the triggered spectrum, the overload rejection and the spectrogram's FFT length,
window and overlap (`followScopeFields`), and the Filters page fills its form from the filter applied when the form
still shows the filter that was applied before.

The Generator's rows message has an action `set`: `{type: "generator_rows", action: "set", rows: ["tone1", "source2",
...]}` makes the tone and source slots named exactly the rows shown, in that order; every other row that Remove could
take is stopped and its filter switched off, as Remove does. The tone generator's first tone, the inputs' rows and
the FRA stimulus are not rows of this list. The answer is the usual `generator_rows_reply`, its `slot` the list of
rows added, `ok` false with the names it could not set.

The gateway is built with the program's version as `SCM_PROGRAM_VERSION` (`gateway/CMakeLists.txt`): the package's
`SCM_VERSION` when built as part of it, else `dev+` and `git describe --always --dirty` of the checkout.

### 36.2 The file

A preset is one JSON object, written with two spaces of indentation:

| Field | Value |
|---|---|
| `format` | `"soundcard-preset"`; a file with another format is refused whole |
| `version` | `1`; a newer version is loaded for what this program knows, and the report says so |
| `program` | The gateway's `SCM_PROGRAM_VERSION` |
| `saved_utc` | `YYYY-MM-DDTHH:MM:SSZ` |
| `name`, `note` | As given at Save; a snapshot's preset is named `snapshot NAME` |
| `sections` | One member per section, keys and fields as plan Table 200 lists them |

The sections are `audio_interface`, `input_controls`, `input_filter`, `generator`, `scope`, `spectrum`,
`spectrogram`, `measurements`, `lockin`, `meters`, `fra`, `sweeps` and `impedance`, in that order in a saved file,
and `paths`, which the gateway reads but never writes. Inputs, outputs, tones, demodulators, PLLs and the fast
demodulators count from 1; outputs are lists such as `[1, 2]` or `"all"`; a reference to nothing is `null`; the
Generator's rows are named "Tone 1" to "Tone 4", "Source 1" to "Source 6", "Input 1", "Input 2", and a filter row
also "FRA stimulus"; a source's variant is named, not numbered. A table pasted, uploaded or read from the data
folder is left out of a saved file as `table: {left_out: "..."}`, a playback file as `file_left_out`; the load
reports either and suggests a file named in `paths`.

A file written by hand may hold any sections and any fields: what it does not hold is left as it is; in a numbered
list, a member `null` or a list shorter than the tool's leaves those items alone; a section or a field the program
does not know, at any level, is skipped and named in the report. The text is strict JSON in UTF-8; a leading
byte-order mark is passed over (`preset_parse`), comments and trailing commas are refused.

An interface's `name` is matched against the device list exactly, then with Windows' instance number taken out
("(3- E2x2)" read as "(E2x2)"), and, when it holds `?` or `*`, as a pattern without regard to case (`?` one
character, `*` any run, none included). A pattern that finds more than one device takes the first in the device
list, and the report names the others in a note. The pattern is matched in one pass that goes back only to the last
`*`, so that its time grows with the name's length times its own.

What a file may hold is bounded (framework_plan.md, Sections 147.5 and 147.6): at most 16 MiB, a larger file being left
out of the list and refused unread; JSON nested 64 levels at most; the lock-in's first 8 demodulators, 2 PLLs and 2
fast demodulators, the items past them skipped with one line of the report; a row, an input or a control named twice
in one object loaded once, from its first entry, with one line for the others. A source's `burst_period` and
`burst_on` go to the gateway as a message of their own after the source's: numbers set the bursts, a period of 0 or
`null` turns them off, and a source that leaves both out keeps them; a source that is off keeps them, and they start
with it.

### 36.3 Routes

| Route | Answer |
|---|---|
| `GET /api/presets` | `{items: [{file, name, note, saved_utc, program, source, bytes, sections}], folder}`, newest first: the files of the data folder's `presets/` (`source` "preset", `file` `presets/NAME.json`) and each saved snapshot's `preset.json` (`source` "snapshot", `file` `snapshots/NAME/preset.json`) |
| `GET /api/preset/current.json` | A preset of the settings now, named `preset-YYYYMMDD-HHMMSS` (UTC), as a download; nothing is written |
| `GET /api/preset/file/FILE` | The file `FILE` of the list, as a download; 404 for any other path. `presets/NAME.json` takes letters, digits, spaces, `.`, `-` and `_` in `NAME`; `snapshots/NAME/preset.json` the same without spaces; 404 with the reason for a file larger than 16 MiB |

### 36.4 Messages

**Page to gateway**: `{type: "preset", action, ...}` with `action`:

- `save`, with `name` (by default `preset-YYYYMMDD-HHMMSS`), `note` and `replace`: writes `presets/NAME.json`, the
  name kept to letters, digits, spaces, `.`, `-` and `_` (80 characters at most). A file of that name is replaced only
  with `replace` true; otherwise the reply says that it exists.
- `delete`, with `file`, a file of `presets/` only; a snapshot's preset goes with its snapshot.
- `load`, with either `file` (a file of the list) or `preset` (the file's object, for one opened from the browser's
  computer), `sections` (the keys ticked; absent for every section) and `start_outputs` (by default true). The load
  runs as a task of its own; a second load is refused while one runs.

**Gateway to page**: the state's `presets`: `{message, level, loading}`, `message` a reply tagged for the asking page
(`replies` key `presets.message`, Section 8.3): "Saved presets/NAME.json.", "A preset named NAME exists; save again
to replace it, or choose another name.", "Deleted FILE.", "Loading NAME: SECTION…" while a load runs (the section it
has reached), "Loaded NAME." or "Loaded NAME: N items skipped, see the report", and the refusals beginning "Not
saved", "Not deleted", "Not loaded" or "A preset is loading". A load from the list refuses a file larger than
16 MiB ("Not loaded: NAME is larger than 16 MiB, the most a preset may be."), and a load that stops on an error inside
the gateway ends with "Not loaded: NAME stopped on an error (WHAT); what it set before stays." and takes the next load
(Section 8.13). When the load ends, the asking page alone gets
`{type: "preset_report", name, lines: [{section, kind, text}], skipped, notes}` with `kind` "set", "skipped" or
"note"; the gateway prints the same lines in its console.

### 36.5 The load's order

The loader sets, in order: the data folder (`paths.data_folder`); the audio interface, reopening a direction whose
device, mode or rate differs and waiting up to 15 s for it to run, the whole section skipped if a device is not found;
the input's controls, the calibration (`paths.calibration`) and the input filter; the scope, the spectrum with its
views, the spectrogram and the measurements; the Generator (the rows when `rows` is given, every tone and source off,
the tables and playback files, the filters, the pass-through and the FRA's outputs, then the ones saved on started
last when `start_outputs` is true); the lock-in; the meters; the FRA; the sweeps; the impedance, after
`paths.impedance_set`. Each setting goes as the page message plan Table 200 names, through the gateway's handler
with the asking page's number, after the checks of plan Table 202 against the streams then running: input and output
numbers, frequencies below half the rate (a demodulator's is its oscillator's frequency, or the frequency its
Generator tone plays after the Generator section, times its harmonic; a PLL's reference is not checked, since it
follows its input), filter corners up to $0.45 f_s$, imported coefficients at the stream's rate. An item that fails
is skipped alone (one demodulator, one tone, one source) and the load goes on. A lock-in member (a demodulator, a PLL,
a fast demodulator, the controller) that leaves out `on` keeps its `on` state, and a demodulator's missing `ref`,
`ref_index`, `freq_hz` or `harmonic` is taken from the demodulator for the check. A member that is off gets its
settings with its off action (`off`, `pll_off`, `fast_off`, `ctl_off` with `settings`), which the gateway keeps for its
next `set`, so that a load restores an off item's settings too; an input, a tone or a demodulator number the member
leaves out is not sent.

### 36.6 The pages

**The gear's Settings dialog** (`settings.js`, Section 9.7) has a section Presets between Audio interface and
Display: Name and Note fields, Save preset, a link "Download the current settings", the list Saved (the dialog fetches
`/api/presets` each time it opens and after a reply "Saved" or "Deleted"), Load…, From a file… and Delete… (asks
first; off for a snapshot's preset), and the reply line `pre-reply`, which keeps its room. Save sends `replace` true
only for a second Save of the same name right after the reply that it exists.

**The load window** (`pre-load-dialog`) is a dialog of its own, not modal, shut by Close or Escape. It shows the
preset's name, note, time and program, then a ticked box per section the file holds, in the order of Section 36.2,
labelled as plan Table 200 labels them (a key the program does not know by its own name), each with a short summary
(the devices; "N rows, M on"; "N demodulators on"; "N panels"). Under Generator sits "Start the outputs as saved",
ticked, off while Generator is unticked. Load sends the ticked keys; its reserved line shows "Loading…", then the
step the gateway names, or a refusal, which turns Load on again.

**The report window** (`pre-report`) opens when `preset_report` comes (header.js passes it to settings.js), titled
"Loaded NAME" with the count skipped, a line per report line, the skipped ones in the caution colour, and stays
until Close or Escape; each line is also written in the browser's console.

**The Files page** lists the presets of `presets/` in a table Presets below the saved snapshots, with the same columns
(name, note and time, size, actions): JSON downloads the file and Delete sends `preset` `delete` after asking. A
refused Delete shows on the data folder's line. A snapshot's `preset.json` is among its files, as every file is.

### 36.7 Checks

`gateway/checks/preset_check.cpp` (the kept settings, the rows set, the version, a preset built and parsed back, a
partial file, the skips of plan Table 202, the names and patterns, and plan Section 86.9's example giving Table 193's
messages), `gateway/checks/files_check.cpp` (a snapshot's `preset.json`), `frontend/checks/settings_check.js` (the
gear's section, the load and report windows), `files_page_check.js` (the Presets table), `fra_page_check.js`,
`sweeps_page_check.js`, `meters_page_check.js`, `filters_page_check.js` and `page_logic_check.js` (the pages following
the kept settings), and `frontend/checks/preset_live_check.py` (with the engine: save, every tool changed and loaded
back, the example's eight demodulators, the skips, the patterns, a snapshot's preset, Delete); plan, Section 86.17.
A malformed file's paths (plan Section 147): `preset_check.cpp`'s `check_nesting_limit`, `check_bounded_work`,
`check_preset_size`, `check_exception_boundary` and `check_sources_start`; `arb_table_check.cpp`'s `check_rf64_walk`
and `check_table_file_extent`; `arb_stream_check.cpp`'s rates; `calibration_check.cpp`'s name outside the code page;
the engine's `dsp_checks.cpp` (`check_lockin_limits`) and `command_checks.cpp` (`check_period_limit`); plan,
Section 147.6.

## 37. The absolute time in every CSV's header

A CSV's rows carry the program's own time: a stream's seconds from its start, a sweep's frequencies, or a trend's
seconds from its first value. To set a record beside another instrument's log, a thermometer or a second computer, a
reader needs the clock time as well; before this section a lock-in history carried none, and its clock had to be
guessed from the file's name (`gain_stability.md`, Section 8.1). Every CSV the program writes, by the gateway or by a
page, therefore states when it was written, and a time series also the absolute time of its time axis' zero
(`gateway/src/csv_time.h`, `csv_time.cpp`; `frontend/web/csvtime.js`).

### 37.1 The fields

Each time is given twice, to the millisecond and rounded the same way in both forms (Table 37.1).

*Table 37.1. The time fields of a CSV's header.*

| Field | Form | Meaning |
|---|---|---|
| `written` | ISO 8601 local time with its UTC offset, e.g. `2026-12-16T21:14:28.123-05:00` | When the file was written: the gateway's clock for a file from the gateway, the browser's for one a page builds |
| `written_unix` | Unix seconds (since 1970-01-01 00:00 UTC) with three decimals, e.g. `1797466468.123` | The same time |
| `time_zero` | ISO 8601 local time with its offset | The absolute time of the time axis' zero (`time_s = 0`, or `seconds = 0`); present only where Section 37.3 can give it |
| `time_zero_unix` | Unix seconds with three decimals | The same time; a row's absolute time is `time_zero_unix` plus its `time_s` |

The local time is the computer's time zone at that time, with the offset in force then, so a file written in summer
says `-04:00` where one written in winter says `-05:00`.

### 37.2 Where the fields go

**Trace CSVs.** Every CSV of `/api/trace/KEY.csv`, the lock-in history from disk and the CSVs of a snapshot come from
one writer (`files_data.cpp`, `trace_csv`), whose header has three comment lines: the title, the unit, and
`# info: {...}`. The times are keys of that JSON: `written` and `written_unix` are its last two keys, and a time
series' `time_zero` and `time_zero_unix` stand among the trace's own keys. The header keeps its three lines, so that a
reader that skips a fixed number of lines keeps working.

**Other CSVs** carry the fields as comment lines, `# written: ...`, `# written_unix: ...` and, for a time series,
`# time_zero: ...` and `# time_zero_unix: ...`:

- the Meters log from disk (`/api/trace/meters_log.csv`, `meters_log.cpp`) and the Meters page's own trend CSV
  (`meters.js`, `trendCsv`), alike, before the column header; their time zero is the first value's time, the zero of
  the `seconds` column, while each row's `time_utc` is already absolute;
- the impedance page's files: `/impedance/result.csv` among its other comment lines, `/impedance/ts.csv` after its title
  line, `/impedance/spot.csv` from the lock-in history on disk before its column header, with the history's time zero,
  and the page's own spot CSV with time zero `0`, since its `time_s` holds Unix seconds;
- the Calibration page's parts (`/calibration/PART.csv`): `outputs`, `inputs` and `spl` before their column header,
  which the program's readers skip (`cal_read_factors`, `cal_read_spl`, and the Python reference's `read_factors` and
  `read_spl`); a curve, `curve-N`, after its title line as `* ` lines, the comment mark of REW's calibration files,
  which REW and the program's curve reader ignore, since only lines that begin with a number are read;
- the pages' own CSVs: the FRA page's result, its relative curve, the synchronised sweep's harmonics and the room
  acoustics (`fra.js`), the Sweeps page's run (`sweeps.js`) and the Meters page's histogram (`histogram.js`), before
  their first line; none of these is a time series, so they carry the written time only.

Files that are not CSV keep their own form: the ZMA file, the WAV and RF64 recordings (whose own headers keep their
start), and the JSON files, whose times are their own (`saved_at` and `measured_at` of an impedance set, `created` and
`date` of a calibration file, `time_utc` of a snapshot).

### 37.3 How time zero is found

**The lock-in history.** Its time axis is the capture index over the capture rate (Section 16.2), so its time zero is
the absolute time of capture index 0. The capture stream's block records give it: each record's first frame carries
the performance counter's time of the packet, `qpc_100ns` (the time stamp of Section 27.2, 100-ns units of the
performance counter on Windows and of `CLOCK_MONOTONIC` on Linux). The gateway reads the counter and the precise
wall clock together and takes, from the newest record with a time stamp and without a gap or a time-stamp error,

$t_0 = t_\mathrm{UTC} - (c_\mathrm{now} - c_\mathrm{rec}) \times 10^{-7}\ \mathrm{s} - i_\mathrm{rec}/f_s$,

with $t_\mathrm{UTC}$ the wall clock, $c_\mathrm{now}$ and $c_\mathrm{rec}$ the counter now and at the record's first
frame, $i_\mathrm{rec}$ that frame's engine index and $f_s$ the capture rate (`csv_capture_time_zero`). It does so at
every addition of lock-in frames to the history (`files_lockin_history_add`). The history clears itself when a new
stream starts again from a lower index, so the time zero kept belongs to the history's stream; it stays after the
stream stops and is cleared with the history. A history on lock-in frame indices over the output rate, without the
capture rate, has none.

The impedance page's spot CSV from disk uses the same time zero, since its `time_s` is the history's.

**The scope.** The scope trace's time is measured from the trigger, and the sample at `first_index` lies at `x0`, so
its time zero is the capture's time zero plus `first_index` over the rate, less `x0`; for the triggered average, that
of its newest record.

**Not given.** The output's scope, whose time axis is on the output stream, which the gateway does not map; and every
trace on a frequency axis.

**How exact it is.** The counter's time stamps and the two clocks read together place time zero to well under a
millisecond for the frames near the newest. A frame earlier in a long record is placed by its index over the nominal
rate, so the difference between the interface's sample clock and the computer's clock adds up over the record: a
difference of 10 ppm over 10 h is $10 \times 10^{-6} \times 36\,000\ \mathrm{s} = 0.36$ s. The index counts the zeros
the engine writes for a gap, so a gap does not shift the later frames.

### 37.4 Checks

`gateway/checks/csv_time_check.cpp` (25 checks: the ISO text at fixed offsets either side of UTC and in summer, the
rounding to the millisecond, times before 1970, the Unix seconds' text, the header's lines in both comment marks, and
the time zero of a block record, against Python's datetime and the arithmetic written out), `meters_log_check.cpp` (the
Meters log's four time lines, its time zero the first value's time), `files_check.cpp` and `impedance_check.cpp` (every
trace CSV's info and the sweep's CSV with the time of the check's clock at a fixed -05:00, in the reference data that
`notes/framework/scripts_archive/csv_time/update_reference_data.py` updated, and the snapshots' listed sizes, which
`update_reference_listing.py` updated; the Meters log's time lines over HTTP), `frontend/checks/fra_page_check.js`,
`meters_page_check.js` and `sweeps_page_check.js` (each page's CSV: its time lines, each ISO text reading back as its
Unix seconds, and the rows after them as before), and
`notes/framework/scripts_archive/csv_time/check_lockin_temperature_clock.py` (`lockin_temperature.py` takes the clock
from a file's `time_zero_unix`, else from its name).

## 38. A crash's report on the error output

The engine, the gateway and the recorder report a crash on their error output (the user's choice; `recording.md`,
Section 7.10; `engine/src/crash_report.h`): the exception (Windows) or the signal (Linux) and the faulting address, then
the faulting stack, one frame per line as its module and its offset in the module, with the function and the line where
symbols can be had. Release builds are made without debug information, so the program's own frames show module and
offset only (the system's libraries name their functions); a map file or a debugger of the same build finds the
function from them. The report runs inside a process that has already failed and is therefore best effort: on Windows
an unhandled-exception filter, a SIGABRT handler and an invalid-parameter handler walk the stack with DbgHelp,
which may allocate; on Linux handlers of SIGSEGV, SIGBUS,
SIGFPE, SIGILL and SIGABRT, on a stack of their own for the main thread, write `backtrace()` with
`backtrace_symbols_fd()`, which do not allocate. A stack overflow on Windows gets one line without the stack walk, since
the overflowed thread has no stack left for it. Afterwards the crash goes on as before: on Windows the filter the report
replaced, the C runtime's, takes the exception next, so the exit code stays the crash's own (0xC0000005 for an access
violation, 0xC00000FD for a stack overflow, 0xC0000409 for an uncaught C++ exception, which the C runtime ends with
`terminate()`); on Linux the signal's default action ends the program. The recorder's error output is its log
in the recording folder, the gateway's and the engine's go where they are started. Every report gives the registers
at the crash, four to a line, from the context the system saved (x86-64: rax to r15, rip and the flags; ARM64: x0 to
x28, fp, lr, sp, pc and the status), also after a stack overflow on Windows. A Windows report reads

```
crash: exception 0xC0000005 at 00007FF6668273E7, thread 3936
crash: writing address 0000000000000000
crash: rax 0000000000000000  rbx 0000028326FA0D90  rcx 0000000000000000  rdx 0000028326DF0000
crash: rsi 0000000000000000  rdi 0000000000000000  rbp 000000EBD80FF480  rsp 000000EBD80FF380
crash: r8  7FFFFFFFFFFFFFFC  r9  0000000000000002  r10 0000000000000014  r11 0000028326FA1401
crash: r12 0000000000000000  r13 0000000000000000  r14 0000000000000000  r15 0000000000000000
crash: rip 00007FF6668273E7  efl 0000000000010202
  #0  crash_report_check.exe+0x73e7
  #1  crash_report_check.exe+0xe8df
  #2  KERNEL32.DLL+0x2dda7 BaseThreadInitThunk+0x17
  #3  ntdll.dll+0x7ee4c RtlUserThreadStart+0x2c
```

and a Linux one `crash: signal 11 (SIGSEGV), address 0x0`, the registers in lower-case hexadecimal, and lines such as
`./crash_report_check(+0x1b264)[0x5575a36fc264]`.

**The dump, opt-in (the user's choice).** On Windows, when the environment variable `SCM_CRASH_DUMP` names a folder as
the program starts, a crash also writes a minidump there, `PROGRAM-YYYYMMDD-HHMMSS-PID.dmp`: every thread's registers and
stack and the list of loaded modules (`MiniDumpNormal` with the threads' information), about 1 MB, which a debugger
opens with the same build's program and no symbols. The report names the file ("crash: dump written to …", or "crash:
no dump, error 0x…, writing …"). A thread made at the start waits for the crash and writes the dump, so a crashed thread,
even one whose stack overflowed, needs no stack for it, and the crash then ends with its own exit code as without the
dump. Without the variable, the default, nothing waits and nothing is written. The variable reaches the engine, the
gateway and every recorder the gateway starts, since each inherits the environment it is started with. On Linux the
variable does nothing: the system makes a core file when the core-size limit allows it (`ulimit -c unlimited` in the
shell that starts the program; where the file lands is the system's setting, on Ubuntu apport's).

Check: `gateway/checks/crash_report_check.cpp` runs copies of itself that crash on purpose and reads their error
output: the exception or signal, the registers (rip equal to the crash's address on Windows, and to the faulting
frame's address on Linux), the frames and the endings; on Windows also the dumps with and without the variable, each
read back for its exception code, threads and modules (checked on Windows and on the Linux machine).

### 38.1 What a release build's report gives

A test program with the report built in, compiled as the release builds are (MSVC with `/O2 /Ob2 /MD` and no debug
information; GCC with `-O3`, stripped as the Linux package's programs are), was crashed in eight ways, each also
without the report (`scripts_archive/crash_report/`). The table gives whether a report came, and the exit code
(Windows) or status (Linux) without the report and with it, with faults 1 and 2 below fixed.

| Crash | Windows: report | Windows: exit code without, with the report | Linux: report | Linux: status without, with |
|---|---|---|---|---|
| A null pointer written, main thread | yes | 0xC0000005, 0xC0000005 | yes | 139 (SIGSEGV), 139 |
| The same in another thread | yes | 0xC0000005, 0xC0000005 | yes | 139, 139 |
| An integer divided by zero | yes | 0xC0000094, 0xC0000094 | yes (SIGFPE) | 136, 136 |
| An uncaught C++ exception | yes, from the throw (exception 0xE06D7363), without the exception's text | 0xC0000409, 0xC0000409 | yes, after the C++ runtime's own two lines with the text (SIGABRT) | 134, 134 |
| `abort()` | no | 0xC0000409, 0xC0000409 | yes (SIGABRT) | 134, 134 |
| A heap block freed twice | no | 0xC0000374, 0xC0000374 | yes (the C library aborts) | 134, 134 |
| A stack overflow, main thread | one line, without the stack | 0xC00000FD, 0xC00000FD | yes, on the handler's own stack | 139, 139 |
| A stack overflow, another thread | one line, without the stack | 0xC00000FD, 0xC00000FD | no | 139, 139 |

**Reading the frames.** On Windows the program's own frames give module and offset only, such as
`crash_kinds.exe+0x14b0`. The system's libraries name their frames from their export tables, by the nearest exported
function below the address, so a name inside a system library can be wrong: one frame of the thread case read
`ucrtbase.dll+0x2cd30 wcsrchr+0x150`, which lies in the C runtime's thread start, not in `wcsrchr`. The walk itself is
reliable on x64 without symbols, since every x64 program carries the unwind tables it uses. On Linux the first two
frames are the handler and the C library's return from the signal, and the third is the faulting place; only the
shared libraries' exported functions are named. The Linux package strips its programs, while the build folder keeps the
same build unstripped, which names the program's frames without lines (there is no debug information): `addr2line -f -C
-e <the unstripped program> 0x2b20` gave `null_write()` for a frame reported as `crash_kinds_stripped(+0x2b20)`. On
Windows the same build and a disassembler find the function; a map file written at the link would name it without
changing the program. An offset holds only for the build that reported it, and a function the compiler inlined shows as
the one it was inlined into.

**Finding a frame in a disassembler.** On Windows the program's base is random at every start (address space layout
randomisation), so the absolute addresses differ from run to run while module and offset stay. A disassembler that loads
the program at its preferred base, 0x140000000 for the release programs (`dumpbin /headers`, "image base"), shows frame
`+0x1531` at 0x140001531: in the test program `mov dword ptr [rax],1`, the write through the null pointer, with rax 0
in the registers. Frame #0 is the faulting instruction; every later frame is a return address, the instruction after a
call, so the call itself is the instruction before it (`+0x1719` followed `call` at `+0x1714`). On Linux the first line's
address is the one the program accessed (for SIGSEGV and SIGBUS; for SIGFPE and SIGILL the instruction), and the
instruction is rip in the registers and the third frame line; the programs are position-independent, so the frame's
offset is also its address in the file (`objdump -d --start-address=…` or gdb's `disassemble` on the program).

**Where the reports go.** The engine and the gateway write to the launcher's console or terminal. On Windows the
launcher ends after a crash, and a console window it opened itself closes with it, so the report stays only when
`soundcardlab.exe` runs in a console of its own or with its output redirected; on Linux it stays in the terminal, or in
the file that the README's start line writes to. The recorder writes into its log in the recording folder.

**Faults found this way.** The first three are fixed, and `gateway/checks/crash_report_check.cpp` checks each, on
Windows and on the Linux machine; the fourth is fixed in part, for `abort()` and invalid arguments (below).

1. A stack overflow on Windows ended with 0xC0000005 instead of 0xC00000FD, and without a report: the filter needed more
   stack than the overflowed thread had left, and faulted itself. For a stack overflow the filter now writes one line
   from a static buffer with `WriteFile`, "crash: exception 0xC00000FD (stack overflow) at 00007FF60D8F14DA; no stack
   walk", and keeps the stack walk in a function of its own that an overflow never reaches; the exit code is 0xC00000FD
   again, in the main thread and in another.
2. An uncaught C++ exception on Windows ended with 0xE06D7363 instead of 0xC0000409, the code of the C runtime's
   `terminate()`: the report's filter replaced the C runtime's own. It now hands every exception on to the filter it
   replaced, after its report, so that every exit code is the one without the report.
3. The gateway's reply for a recorder that ended before registering was the last line of its log, with a report there
   the report's last frame. It now names the report's first line and the log that holds the stack, such as "rec did
   not record: crash: exception 0xC0000005 at 00007FF663A42196, thread 31044; the stack is in
   rec-armed-20261217-142305.log" (`rec_log_reason` in `record_files.h`, from the log's last 16 KiB); without a report
   it gives the log's last line that is not blank, as before, and "no output (exit code …)" for an empty log.
4. On Windows `abort()` and heap corruption leave no report: Windows ends the process at once without the
   unhandled-exception filter. `abort()` raises SIGABRT before that, which a handler could report; heap corruption
   cannot be reported from inside the process. On Linux an overflow of a thread other than the main one is not reported,
   since only the main thread has the handler's stack.

**Fault 4 probed further.** A second probe, `scripts_archive/crash_abort/crash_abort_probe.cpp`, ends a program in six
ways with the report built in as the programs install it. On Windows the report covered only the hardware fault; every
way that goes through the C runtime's own ending was silent. On Linux every way was reported, since each ends in a
signal the report handles. The outputs are in `research_records/crash_abort/crash_abort_probe_output.txt`.

| Ending | Windows: report, exit code | Linux: report, status |
|---|---|---|
| A null pointer written | yes, 0xC0000005 | yes (SIGSEGV), 139 |
| `abort()`, as `assert()` and the runtime's fatal paths call it | no, 0xC0000409 | yes (SIGABRT), 134 |
| An exception thrown out of a `noexcept` function, which calls `terminate()` at once | no, 0xC0000409 | yes (SIGABRT), 134 |
| An exception escaping a `std::thread`'s function, which calls `terminate()` | no, 0xC0000409 | yes (SIGABRT), 134 |
| A pure virtual function called from a constructor | no, 0xC0000409 | yes (SIGABRT), 134 |
| A C library call with an invalid argument (`fclose` of a null file) | no, 0xC0000409 | yes (SIGSEGV), 139 |

The reason on Windows is that the C runtime ends these through its fail-fast, which ends the process at once with
0xC0000409, past every exception filter. `abort()` calls a SIGABRT handler first when one is set, and `terminate()` and
the default handling of a pure virtual call both end in `abort()`. The invalid-argument handling goes to the fail-fast
directly, unless an invalid-parameter handler is set. The probe, run again with a plain SIGABRT handler and an
invalid-parameter handler that each write one line, showed the SIGABRT handler running in the four cases that end in
`abort()` and the invalid-parameter handler in the fifth, with every exit code still 0xC0000409. Each of these can
therefore be reported from inside the process before the fail-fast:

- **A SIGABRT handler** (`signal(SIGABRT, …)`) catches `abort()`, `terminate()` and the pure virtual call. It captures
  the current context with `RtlCaptureContext`, writes the report and the stack walk from there (the first frames are
  the C runtime's `abort` and `raise`, then the caller), and returns. `abort()` then ends the process as before, so the
  exit code stays 0xC0000409.
- **An invalid-parameter handler** (`_set_invalid_parameter_handler`) catches the invalid argument. It writes the
  report and then calls `abort()`, so that the program ends as it did, rather than going on with the call's error
  return.
- **A terminate handler** (`std::set_terminate`) would add the exception's type and message, which Windows does not
  print, as the C++ runtime on Linux does, before calling `abort()`.
- **Heap corruption and the stack cookie's check** (`/GS`) use the fail-fast without any handler, and stay without a
  report from inside the process. Windows Error Reporting's local dumps, a setting in the registry, can catch them from
  outside.

On Linux one small flaw shows: for SIGABRT the report's "address" is not an address. The kernel fills that field only
for faults; for a signal that a process sends, as `abort()` does, the same bytes hold the sender's process and user IDs
(0x3e8000ea859 is user 1000 and process 0xea859). The address could be written for SIGSEGV, SIGBUS, SIGFPE and SIGILL
alone, with the sending process named for a sent signal. An overflow of a thread other than the main one remains
unreported on Linux, as above.

**Fault 4 fixed for `abort()` and invalid arguments.** The user asked for the SIGABRT and the invalid-parameter
handlers on Windows. `crash_report_install` now also sets `signal(SIGABRT, …)` and
`_set_invalid_parameter_handler` (`engine/src/crash_report.cpp`).

- **What each handler writes.** Each captures the current context with `RtlCaptureContext` and writes a first line,
  "crash: abort() (SIGABRT), thread N" or "crash: invalid parameter in a C library call, thread N" (with the
  expression, function, file and line where the runtime gives them, in debug builds only). Then come the registers
  and the stack walk, as after an exception. The first frames are the report's own and the C runtime's, then the
  caller's.
- **The opt-in dump.** With `SCM_CRASH_DUMP` set, the dump is written as after an exception, with an exception record
  of `STATUS_FATAL_APP_EXIT` (0x40000015), the code `abort()` reports to the system.
- **How the process ends.** The SIGABRT handler returns, so that `abort()` ends the process as before. The
  invalid-parameter handler calls `abort()`, so that the program ends as it did rather than going on with the call's
  error return. The exit code stays 0xC0000409 in each case.
- **One report per process.** The exception filter and both handlers share one flag. An uncaught exception, whose
  filter reports and whose `terminate()` then calls `abort()`, and an invalid argument, whose handler calls `abort()`,
  each give one report.
- **The check.** `crash_report_check` adds `abort()` and an invalid argument to its copies. On Windows it checks each
  report's first line, the registers and frames for `abort()`, one report each, the uncaught exception's single
  report, and the exit code 0xC0000409. On Linux it checks `abort()`'s SIGABRT report and the invalid argument's
  SIGSEGV report. On Windows all 76 check programs passed, `crash_report_check` among them with no failure, and the
  build gave no compiler warning. On the Linux test computer, at 2a06da12, `build.sh --run-checks` also compiled
  with no warning and passed all 76 check programs, `crash_report_check` with no failure.
- **Still open.** The exception's type and message on Windows, which a terminate handler could add. The Linux
  report's "address" for a sent signal. A thread other than the main one overflowing its stack on Linux. Heap
  corruption and the stack cookie's check on Windows, which no handler inside the process reaches.

## 39. Programs over HTTP: the REST front end

A program controls the instrument as a page does, over three HTTP routes on the gateway's own port
(framework_plan.md, Sections 50.4 and 50.9): it sends the pages' messages of Section 8, reads the state message, and
fetches the traces and results the pages are sent. The routes take the gateway's options as the pages do: they listen
where the pages listen (Section 8.9) and ask no password. One program at a time is assumed, as an instrument serves one
controller; every request acts as one page of the gateway, the remote page, and programs that reach the gateway at
once share it. Any language with an HTTP client can use the routes; `frontend/examples/rest_example.py` is a complete
program in Python.

| Route | What it does |
|---|---|
| `POST /api/v1/message[?wait=S]` | Handles one page message as the remote page's; answers with its replies, the messages sent to the remote page meanwhile and the sequence numbers (Section 39.2) |
| `GET /api/v1/state[?field=PATH]` | The state message, as the pages get it, or one field of it (Section 39.3) |
| `GET /api/v1/traces/{name}[?after=N&wait=S]` | The newest message the remote page keeps under a name: a binary frame or a text message (Section 39.4) |
| `OPTIONS` on any of them | The answer to a browser's preflight (Section 39.6) |

Any other path under `/api/v1/` is answered 404 with the list of routes. Every answer of the routes, errors included,
carries `Access-Control-Allow-Origin: *` and `Cache-Control: no-store`; an error's body is a JSON object with `error`,
the reason.

### 39.1 The remote page

The remote page is a page of the server without a WebSocket (`remote_page` in `gateway/src/server.h`). It is made at
the first request to `/api/v1/` and kept until the gateway ends, and the gateway's console says so once ("a program
reached /api/v1/: the remote page is N"). Its number comes from the same count as the pages' (Section 8, the `page`
message), so the state's `replies` name it as they name a page (Section 8.3).

- **Views.** The remote page shows no view at first, so that the gateway does no work for a program that asks for
  nothing. It asks for views with the `views` message as a page does, with a page's rules: a field left out of the
  message keeps its default, so that `scope`, `spectrum`, `spectrogram` and `readout` are on unless the message says
  `false`. A program names every view it wants and every one of those four it does not. A part that serves only a
  page showing its view serves the remote page on the same terms: an FRA start, for one, is taken only from a page
  that shows `fra` (Section 8, the `fra` row).
- **What it keeps.** The gateway sends the remote page what it would send a page with its views, and the remote page
  keeps the newest message under each name, with the count of the messages received under that name, its sequence
  number, from 1. A binary message is kept under the name of its kind (Section 8's header): `scope` (1), `spectrum`
  (2), `spectrogram` (3), `lockin_stream` (4), `out_scope` (5), `out_spectrum` (6), `persist` (7), `histogram` (8),
  `xy_persist` (9), `zoom` (10) and `zoom_rows` (11; Section 40.3). A text message is kept under its `type`: `readout`, `lockin`, `meters`, `out_readout`,
  `fra_status`, `fra_result`, `fra_impulse`, `impedance_result` and the others of Section 8. The time series of
  Section 8.11 (the spectrogram's rows, the lock-in's kind-4 frames, the meters) keep only their newest message, so a
  program reads the newest rows or frames; a continuous stream reaches a program as a recording (Section 15.5) or the
  lock-in's history (Section 8.2). The state message is not kept: a program asks for it.
- **The scope's and the spectrum's input span.** With a scope trace and a spectrum the remote page keeps the engine's
  input span the result was computed from, `first_index` and `end_index` of the result (Section 10), which the
  answer's headers give (Section 39.4).
- **Messages to it alone.** The text messages sent to the remote page alone, not to a view, such as `fra_reply`,
  `sweep_reply` or a preset's `preset_report`, are numbered in a list of their own, the newest 256 kept, so that a
  request's answer can give those sent while it was handled.
- **Not counted as a page.** The gateway's count of pages leaves the remote page out: its console's "page connected
  (N open)", and the state message, which the gateway builds once a second and after a change only while a page with a
  connection is open. The scope's and the spectrum's results are read for the remote page too.

### 39.2 POST /api/v1/message

The body is one page message, a JSON object with its `type`, exactly as Section 8 gives it (the page's own number,
which a page never sends, is the remote page's); at most 1 048 576 bytes, as on the WebSocket. Any `Content-Type` is
taken. The gateway hands the message to the same handler as a page's, with the gateway's lock held as for a page, so a
refusal reads as it would on the page. The handler returns once the engine has answered every command the message sent
(`gw_cmd` waits for each answer).

`wait=S` (seconds, 0 or more; 0 when left out) waits, after the handler has returned, until no run that the remote page
started is still going, or for $S$ seconds, whichever comes first, asking every 50 ms with the lock released. The runs
are: an FRA run or alignment, until its status is `complete`, `cancelled` or `failed` (or a later run's status, or the
engine's FRA gone); a sweep of the Sweeps page; an impedance sweep, until its end is read; a recording's start, until the
recorder has registered or failed, and an export, until it is written; a preset's load, until its report is sent; and
a curve fit (Section 13.8), until its reply is sent; the STI levels' measurement (Section 13.6), until its levels
are taken, it is stopped or its input stream changes; and the zoom spectrum's single acquisition (Section 40.3), until
a result holds the records it waits for.
A recording itself is not waited for, since it runs until it is stopped or its length ends: a program reads its
progress in the state's `record`. The program gives $S$ with each request; the gateway has no wait of its own.

The answer is a JSON object:

| Field | Content |
|---|---|
| `type` | The message's type |
| `page` | The remote page's number |
| `done` | false while a run the remote page started is still going, when the wait ended at $S$; true otherwise |
| `waited_s` | The seconds waited |
| `replies` | The replies the state tags with the remote page's number (Section 8.3), by their paths, such as `{"tone.message": "ok"}`, read from the state at the answer's time |
| `messages` | The text messages sent to the remote page alone since the request came, in their order, as JSON |
| `sequences` | Every name the remote page keeps, with its newest sequence number, so that a program can ask for what comes after its command (`after=` in Section 39.4) |

A body that is not a JSON object or has no `type`, and a `wait` that is not a number of 0 or more, are answered 400; a
method other than POST 405; a body over 1 048 576 bytes 413.

Every message but `views` and `display`, which only set what the remote page receives, counts as a change made by a
program: the state's `remote` field (Section 8, the `state` row) holds the last one, `address` (the program's network
address), `type` (the message's type), `time` (seconds since 1970) and `count` (the changes since the gateway started),
or null before the first. Every page's header shows "A program at ADDRESS sent TYPE" for 5 s after a change among its
messages, after Stop output's reply, with the time in its title (Section 8.3); a page opened after the change does not
show it. No page is locked: the pages and the program share every setting, as two pages do (framework_plan.md, Section
50.3), and an open page shows a setting the program changed as it shows one another page changed.

### 39.3 GET /api/v1/state

The state message of Section 8, built when it is asked for, exactly as the pages get it, `application/json`. `field=`
with a dotted path, members by name and a list's elements by their index from 0, such as `spectrum.complete`,
`sources.0.on` or `remote.type`, answers with that one value as JSON (a text as a JSON string); a path the state does
not hold is answered 404. A method other than GET is answered 405.

### 39.4 GET /api/v1/traces/{name}

The newest message the remote page keeps under the name (Section 39.1): a binary message as `application/octet-stream`,
byte for byte as the pages get it, its 32-byte header included; a text message as `application/json`. The answer's
headers give its sequence number, `Message-Sequence`, and for a scope trace or a spectrum the input span,
`Message-First-Index` and `Message-End-Index` (capture indices; the span's length over the input's rate is the time of
input the result was computed from).

`after=N` (a sequence number; 0, any, when left out) asks for a message numbered above $N$, and `wait=S` waits up to
$S$ seconds for one; a message that comes meanwhile is answered at once. When none is newer than $N$ by the end of the
wait, the answer is 204 with no body and `Message-Sequence: N`. A name under which nothing has come is answered 404 with
`error` and, where a view brings messages of that name, `view`, the view to ask for; while the remote page does not
show that view the error says so: "nothing has come under histogram; ask for the view first: {"type": "views",
"histogram": true}". A sequence number counts every message kept under the name, so a program that asks with `after=`
the number it last read misses none of the newest-only messages it could have read, and skips those that came between
two of its requests, as a page that draws at a lower rate does.

**A fresh result.** A setting's change reaches a result only after the input measured with it (framework_plan.md,
Section 50.3, Eq. 178). A program restarts the spectrum's average with `{"type": "spectrum", "action": "restart"}`,
takes `sequences.readout` from the answer, follows `readout` with `after=` and `wait=` until its `segments` reaches its
`target` (or 1 for an unbounded average), and then fetches `spectrum`. The scope's trace after a change is the next
one: a result published before a command that changed the settings is not sent (Section 8).

### 39.5 Reading a binary frame

A frame's header is the 32 bytes of Section 8's table, little-endian: `kind`, `channels`, `points` and `flags` as
32-bit unsigned integers, then `x0` and `dx` as 64-bit floats. For a scope trace (kind 1) and a spectrum (kind 2) the
header is followed by `channels` × `points` 32-bit floats, channel after channel: samples in full scale for the scope,
dB re full scale for the spectrum, value $k$ of a row at $x_0 + k\,dx$ (seconds from the trigger, or hertz). With flag
bit 0 the scope's values are minimum-maximum pairs, alternating, `points` twice the pairs and pair $k$ at
$x_0 + k\,dx$; with flag bit 1 a spectrum's last row is the cross-spectrum of the channel pair. The other kinds' layouts
are those of Section 8 (spectrogram rows and the lock-in's frames) and Sections 24.5, 29 and 33.5 (the pictures and the
histogram). In Python:

```python
import struct
import numpy as np

kind, channels, points, flags, x0, dx = struct.unpack_from("<IIIIdd", frame, 0)
values = np.frombuffer(frame, dtype="<f4", count=channels * points, offset=32).reshape(channels, points)
x = x0 + dx * np.arange(points)  # for minimum-maximum pairs: values[:, 0::2] and values[:, 1::2] at x0 + dx * k
```

The example program draws the scope's pairs as a band and the spectrum on a logarithmic frequency axis.

### 39.6 Pages of other sites, and the browsers' limits

The routes refuse no request for its origin, by the user's choice, so that plug-ins, pages served from other sites with
JSON snippets of settings, can drive the instrument from a browser (framework_plan.md, Section 50.9). A browser lets a
page of another site read an answer only when the answer allows the page's origin [H1, §3.3.3]; every answer of the
routes carries `Access-Control-Allow-Origin: *`, which serves requests sent without credentials, as `fetch()` sends
them by default [H1, §3.3.5], and `Access-Control-Expose-Headers: Message-Sequence, Message-First-Index,
Message-End-Index`, so that such a page reads the sequence numbers too. A `POST` with `Content-Type`
`application/json` is sent only after a preflight, an `OPTIONS` request with `Origin` and
`Access-Control-Request-Method` [H1, §2.2.2 and §4.8]. CivetWeb answers a preflight itself before any route runs, with
its defaults `access_control_allow_origin`, `access_control_allow_methods` and `access_control_allow_headers`, all `*`:
200, `Access-Control-Allow-Origin: *`, the method and the headers asked for, and `Access-Control-Max-Age: 60`
(`civetweb.c`, the request's step "Check for CORS preflight requests"). It does so for every path of the gateway, the
pages' routes included, as it did before the REST routes. An `OPTIONS` request without those headers reaches the route,
which answers 204 with `Access-Control-Allow-Methods: GET, POST, OPTIONS` and `Access-Control-Allow-Headers:
Content-Type`.

Two limits of the browsers remain, whatever the gateway answers. A plug-in served over HTTPS may reach the gateway at
`http://127.0.0.1` or `http://[::1]`, which count as potentially trustworthy [H2, §3.1], but its request to the
gateway's network address over plain HTTP is blocked as mixed content [H3, §4.4]. And Chrome, from version 142, asks
the user's permission before a page of a public site reaches an address on the local network or the loopback; with that
permission it exempts a request to a private address written as a number from the mixed-content block [H4].

### 39.7 Its checks

`gateway/checks/remote_check.cpp` drives the routes through the gateway's own server on a loopback port, with a
stand-in for the engine's commands: the remote page made at the first request and left out of the count of pages; the
state and a field; the preflight and a request with another site's `Origin`; a tone's reply and the program's last
change; an engine's refusal among the replies; the requests refused (not JSON, no type, a bad wait, a wrong method, a
body over 64 KiB, a path that is no route); a scope frame byte for byte with its sequence number and input span; a wait
with `after=` that ends with no content and one that ends when the next frame comes; a text message by its type; a
name under which nothing came; the FRA's reply gathered in the answer; and a wait for an impedance sweep that the remote
page started, ended by the sweep's end. `frontend/checks/remote_live_check.py` starts an engine and a gateway on ports
of their own and drives the routes over HTTP: the state, a tone set and followed by a page connection's state, a fresh
spectrum after a restart, the scope, an FRA run with `wait=`, a refused start's reply, the preflight and another site's
`Origin`, and the example program run once. `frontend/checks/remote_pages_follow_check.py` opens each page in a
headless browser, changes one of its settings over `POST /api/v1/message` and waits for the page to show it: the main
page's FFT length, the Generator diagram's tone (the tone dialog's fields follow the state while the dialog is open and
when it opens), the lock-in's history, the FRA's points, the Sweeps page's settle time, the impedance's start
frequency, the meters' interval, and the Files page's autosave and recording length, each set back afterwards; and the
header's note. `frontend/checks/header_check.js` checks the note's 5 s, and that the same change does not show it
again.

## 40. The zoom spectrum

A narrow band around the centre of one lock-in demodulator, finely resolved (framework_plan.md, Section 99, as decided
in Sections 99.9 and 99.11 and built in 99.12). The engine taps the demodulator's IQ product, decimates it by $2^m$ in
half-band stages of 160 dB and transforms records of $N$ complex points in a worker thread of its own, which publishes
the RMS average of the completed records, the record in progress and the newest rows in results slot 12 (Sections 40.1
and 40.2). The gateway sets it with codes 85 to 87 from the page message `zoom`, keeps its settings in the state and
passes its results on to the pages that show the view `zoom` as binary messages of kinds 10 and 11 (Sections 40.3 and
40.4). The window at `/zoom` (the page `zoomspectrum.html`) shows it, opened from the main page's spectrum and from the Lock-in page
(Section 40.5). The zoom runs on in the engine until it is switched off, with or without a window.

### 40.1 What the engine computes

**The tap.** The lock-in bank (`engine/src/lockin.h`) holds a tap, `LockinTap`: while the zoom runs, `lockin_feed` writes
the IQ product of demodulator `demod`, $z = \sqrt{2}\,x\,e^{-i(h\varphi - \varphi_0')}$ (plan Eq. 370), for every
frame of the feed into the zoom's buffer, before the demodulator's sections, NaN for a frame whose reference was missing;
it also notes the demodulator's `offset_phase` and `reset_index` during the feed. The demodulator's own output, history
and log are unchanged. While the zoom runs, the live processor feeds the bank in pieces of at most 4096 frames
(`kZoomChunk`), each piece's product going into the zoom (`engine/src/live.cpp`, `lockin_piece`).

**The decimation** (`engine/src/zoom.h`, `zoom.cpp`). A chain of $m$ equiripple half-band stages, stage $j$ from the
start at the input rate $f_s/2^j$ taking the design of its distance $d = m - 1 - j$ from the chain's end ($d \ge 7$:
$d = 7$'s), the designs those of plan Table 225 at 160 dB, held as constants in `engine/src/zoom_coeffs.h`, generated by
`scripts_archive/zoom/zoom_coefficients.py`. Each stage computes only the outputs it keeps, at its inputs of even index,
skips its zero taps and adds each symmetric pair of inputs before it multiplies, in double precision. The outputs fall
at the capture indices that are multiples of $2^m$; each stands for its index less $\tau$, the chain's delay (plan
Eq. 375). A reset clears the stages and drops the outputs of the first $2\tau$ frames: a new setting, a jump or a break
in the frames, a new `reset_index` of the demodulator (a Set, a retune, a restart of its filters, a break), a new offset
$\Delta$ for a generator reference, a frame without a reference (the next one with a reference resets), the band leaving
the input's band, and a demodulator switched off (it waits from a reset when it is on again). A phase offset set on the
demodulator while the zoom runs (Auto phase, or one set live, Section 16.9) turns the product by a constant: the zoom
turns it back by the difference from the offset in force at its last reset, so that a record goes on without a step.

**The records.** The outputs counted after a reset go into a ring of at least $2N$ outputs and $N$ more than a quarter of
a second of outputs (a power of two), which the processing thread only writes. Records are the consecutive blocks of $N$
outputs from the first output counted. The worker thread wakes at most 50 ms apart and at each update: it transforms
every record completed since its last pass under the window over $N$ (Eq. 377: the lines $P_k = |Z_k|^2/(\sum w)^2$,
$k = -(L-1)/2$ to $(L-1)/2$, $L = 25N/32 + 1$) and adds it to the RMS average, unless the average is stopped or complete
(its count reached), and to the row being gathered; a record whose first output was overwritten before it could read
it is lost and counted. At the update rate it publishes a result with the record in progress, the $n$ outputs since the
last completed record ($n \ge 16$, else none), transformed under the window over $n$, the samples padded with zeros to
$N$; it transforms that record again only when an output or a reset came since its last transform, and keeps its lines
meanwhile (plan Section 99.14); it also publishes within 50 ms of new records, rows or a change, so that the rows a
result holds always reach back to the
previous result. Where records complete faster than 100 a second, $g = \lceil f_\mathrm{out}/(100 N) \rceil$ consecutive
records are averaged (power) into one row. The transform of $N$ complex points is two real ones of `engine/src/fft.h`,
planned from the wisdom (`fft_reald_create_reused`; Section 98 of the plan) at set-up. The levels are in dBFS in the
power scaling of the spectrum, $10\log_{10}(2P)$, so that a full-scale sine on a line reads 0 dBFS; a line without power
reads $-300$.

**The states** (`ZoomState`): 0 off; 1 settling (the first $2\tau$ frames after a reset); 2 running; 3 the demodulator
is off; 4 its reference is missing (a PLL not tracking, the offset $\Delta$ not known for a generator tone); 5 the band
lies outside the input's band, $S/2 < f_z < 0.47 f_s - S/2$ broken (plan Eq. 376), $f_z$ the centre $h f_r$.

**The console.** Once a second the engine's console names the records lost since the last line ("zoom spectrum: N
record(s) overwritten before its worker thread read them") and the feeds that held the processing thread longer than
5 ms, with the longest ("zoom spectrum: N feed(s) held the processing thread longer than 5 ms (longest T ms)").

**The slot.** Slot 12, `zoom`, of kind 13 (`RES_ZOOM`), layout version 12, written by the worker thread, its only writer
while it runs (the processing thread publishes once more when the zoom is switched off). Its values are 32-bit units
laid out flat, `channels` 1 and `points` all of them (the slot's `max_channels` 1 and `max_points` 524 288,
`kZoomValues`): the average's $L$ lines (float32, dBFS), the record in progress's $L$ lines, then `rows` rows of $L$
lines, the oldest first, each the average of `records_per_row` consecutive completed records, then for each row the
number of its last record since the reset (from 0) as two uint32, low and high. A trace without a value (no record
averaged yet; no record in progress) holds NaN. A result holds the rows of the last 2 s and one more, at most 256 and
within the slot. The buffer header's fields: `x0` the first line's offset from the centre (Hz), `dx` the lines' spacing
$f_\mathrm{out}/N$, `sample_rate` $f_s$, `nfft` $N$, `window` the window over a record, `enbw_bins` its noise bandwidth
in lines, `segments` and `equivalent_segments` the records averaged, `average` 0 (linear), `average_count` the count of
a complete average (0: until Clear), `first_index` and `end_index` the input indices the averaged records stand for
(their outputs' indices less $\tau$), and `flags` bit 3 (`RESF_COMPLETE`) when the average has reached its count and
bit 6 (`RESF_HELD`) while it is stopped. `ZoomResultInfo` at byte 152:

| Offset | Field | Type | Content |
|---|---|---|---|
| 152 | `generation` | 64-bit unsigned | The setting's number, from 1 since the engine started; every new zoom one more |
| 160 | `epoch` | 64-bit unsigned | Resets since the setting |
| 168 | `first_out` | 64-bit unsigned | The capture index of the first output counted since the reset, record 0's first |
| 176 | `lost` | 64-bit unsigned | Records overwritten before the worker read them, since the setting |
| 184 | `centre_hz` | 64-bit float | The centre $h f_r$ when published, as far as it is known (a PLL's once it tracks) |
| 192 | `tag` | 64-bit float | The number the client gave with its setting |
| 200 | `progress_enbw_hz` | 64-bit float | The record in progress's noise bandwidth, $B_\mathrm{enbw}(n) f_\mathrm{out}/n$ (Hz); 0 without one |
| 208 | `state` | 32-bit unsigned | `ZoomState` (above) |
| 212 | `demod` | 32-bit unsigned | The demodulator tapped, 0 to 7 |
| 216 | `stages` | 32-bit unsigned | $m$: the output rate is `sample_rate` / $2^m$ |
| 220 | `lines` | 32-bit unsigned | $L = 25N/32 + 1$ |
| 224 | `progress` | 32-bit unsigned | $n$: outputs in the record in progress, 0 to $N - 1$ |
| 228 | `rows` | 32-bit unsigned | Rows in the values |
| 232 | `records_per_row` | 32-bit unsigned | Records averaged into one row: 1, or more above 100 records a second |
| 236 | `flags` | 32-bit unsigned | Bit 0: an averaged record held a clipped input sample; bit 1: the record in progress does; bit 2: the record in progress has a value |
| 240 | `tau` | 64-bit unsigned | The chain's delay $\tau$ in frames |

A clipped sample ($|x| \ge 0.999$ on the demodulator's input) marks the records of the outputs it reaches, from the
start of its piece of frames to its index plus $2\tau$.

### 40.2 Commands

| Code | Name | Target | Arguments | Results | Effect |
|---|---|---|---|---|---|
| 85 | `ZOOM_SET` | the demodulator, 0 to 7 | `iargs[0]` the stages $m$ (1 to 20), `iargs[1]` the points $N$ (a power of two from 128 to 16 384), `iargs[2]` the window (the spectrum's codes, Section 10), `iargs[3]` the records of a complete average (0: until Clear); `args[0]` the updates a second (0.1 to 30), `args[1]` a tag that the results carry back | `results[0]` the setting's generation, `results[1]` the output rate (Hz), `results[2]` $\tau$ (frames), `results[3]` the lines $L$ | Sets the zoom. A setting that differs from the zoom running only in its update rate, count or tag changes those in place (reply "zoom updated"); any other starts a new zoom ("zoom set") |
| 86 | `ZOOM_OFF` | none | none | none | Stops the zoom and frees its memory; the slot says it is off |
| 87 | `ZOOM_AVERAGE` | none | `iargs[0]` 0 Clear (the average starts again from the next completed record), 1 Stop (no more records added), 2 Continue | none | Acts on the average of the zoom running |

Code 85 is refused (`result_code` 3, the reason in `reply`, the request's values and the band's numbers on the
console) for a setting out of range ("stages m must be 1 to 20", "N: power of 2, 128 to 16384", "no such window",
"update rate 0.1 to 30 per s", "zoom setting out of range"), with no lock-in ("the lock-in is not running"), and, where
the demodulator is on and its centre known, for a band outside the input's ("band outside input (Eq. 376)"); code 87 for
an action out of range or no zoom running ("zoom is off"). The engine keeps the last setting and sets it again, as a new
zoom with a new generation, after a reopen of the input, without the band's refusal (the state then says so).

### 40.3 The gateway

**Page to gateway.** `{"type": "zoom", "action": ...}`:

| `action` | Fields | What the gateway does |
|---|---|---|
| `set` | Any of `demod` (0 to 7), `stages`, `points`, `window` (the spectrum's names, Section 8), `count` (0: until Clear), `rate` (updates a second) | The stored settings with the fields given, sent as code 85, kept only when the engine takes them; while there is no engine or no zoom slot they are kept and sent when one is found |
| `off` | none | Code 86; the zoom is off in the state |
| `clear`, `stop`, `continue` | none | Code 87 with 0, 1 or 2; refused while the zoom is off ("the zoom is off") |
| `single` | The fields of `set` | One acquisition, then the zoom off (plan Section 99.15): as `set`, but while the zoom runs code 87 Clear goes first, and the setting then carries a new tag; the gateway counts only results of that tag and, once one holds the records asked for (the count, or one record with none), sends code 86 after that result's traces and rows went out, keeping its rows and the last frame. The reply reads "single acquisition: N records", then "single acquisition done: N records", both answering the page that asked (Section 8.3), the second also when the gateway's loop reads the result that ends it. A `set` or `off` meanwhile ends it; without an engine it is refused ("a single acquisition needs the engine") |
| `clear_rows` | none | Drops the rows the gateway keeps for a page that starts showing the view; the newest row sent is remembered, so that no row is sent twice. The pages showing the view keep theirs |

**The state.** The field `zoom`: `on`, `demod`, `stages`, `points`, `window`, `count`, `rate`, `generation` (the
engine's number for the setting in force), `single` (true while a single acquisition is under way; the gateway's own,
not kept with the settings), and `message` and `level` (`ok` or `error`): the engine's reply to the last
setting or action, tagged with the page whose request it answers (Section 8.3, path `zoom.message`).

**To the pages.** Each pass, while the zoom is on, the gateway reads the newest result of the slot `zoom` and sends it to
the pages that show the view `zoom` (Section 8, `views`): a message of kind 10 with the average and the record in
progress, newest only (cached, so that a page that starts showing the view gets the newest at once), and one of kind 11
with the rows not sent yet, a time series of its own (`zoom_rows`, Section 8.11). It keeps the newest rows of the zoom
running, at most 256 and 4 MiB, and sends them as one message of kind 11 marked as history to a page that starts
showing the view. Another setting or a reset (its generation or epoch) starts the rows again. An engine found later,
or a new results mapping, gets the setting again (code 85) while the zoom is on.

**Programs.** The REST front end (Section 39) keeps the binary messages under `zoom` (kind 10) and `zoom_rows` (kind
11); a program asks for the view `zoom` first.

### 40.4 The binary messages

Kind 10, the average and the record in progress (little-endian):

| Offset | Field | Type | Content |
|---|---|---|---|
| 0 | `kind` | 32-bit unsigned | 10 |
| 4 | `channels` | 32-bit unsigned | 2: the average, then the record in progress |
| 8 | `points` | 32-bit unsigned | The lines $L$ |
| 12 | `flags` | 32-bit unsigned | Bit 3: the average is complete; bit 6: it is stopped |
| 16 | `x0` | 64-bit float | The first line's offset from the centre (Hz) |
| 24 | `dx` | 64-bit float | The lines' spacing (Hz) |
| 32 | `centre` | 64-bit float | The centre (Hz) |
| 40 | `rate` | 64-bit float | The input's rate (Hz) |
| 48 | `enbw_lines` | 64-bit float | The window's noise bandwidth over a whole record (lines) |
| 56 | `progress_enbw_hz` | 64-bit float | The record in progress's noise bandwidth (Hz), 0 without one |
| 64 | `tag` | 64-bit float | The setting's tag |
| 72 | `first_index` | 64-bit float | The input index the averaged records start at (as the slot's) |
| 80 | `end_index` | 64-bit float | And end at |
| 88 | `records` | 32-bit unsigned | Records averaged |
| 92 | `count` | 32-bit unsigned | Records of a complete average, 0 until Clear |
| 96 | `progress` | 32-bit unsigned | $n$ |
| 100 | `N` | 32-bit unsigned | $N$ |
| 104 | `state` | 32-bit unsigned | `ZoomState` |
| 108 | `demod` | 32-bit unsigned | The demodulator |
| 112 | `stages` | 32-bit unsigned | $m$ |
| 116 | `window` | 32-bit unsigned | The window's code |
| 120 | `info_flags` | 32-bit unsigned | `ZoomResultInfo`'s `flags` |
| 124 | `lost` | 32-bit unsigned | Records lost since the setting |
| 128 | `generation` | 32-bit unsigned | The setting's number |
| 132 | `epoch` | 32-bit unsigned | Resets since the setting |
| 136 | | float32 × $L$ | The average (dBFS per line), NaN while none |
| $136 + 4L$ | | float32 × $L$ | The record in progress, NaN while none |

Kind 11, rows:

| Offset | Field | Type | Content |
|---|---|---|---|
| 0 | `kind` | 32-bit unsigned | 11 |
| 4 | `channels` | 32-bit unsigned | The rows in the message |
| 8 | `points` | 32-bit unsigned | The lines $L$ |
| 12 | `flags` | 32-bit unsigned | Bit 16: the rows the gateway kept, sent to a page that starts showing the view |
| 16 | `x0`, `dx`, `centre`, `rate` | 64-bit float each | As in kind 10 (to 47) |
| 48 | `row_seconds` | 64-bit float | The time a row spans, `records_per_row` × $N\,2^m/f_s$ |
| 56 | `first_out` | 64-bit float | The capture index of record 0's first output |
| 64 | `tau` | 64-bit float | The chain's delay (frames) |
| 72 | `records_per_row` | 32-bit unsigned | |
| 76 | `N` | 32-bit unsigned | |
| 80 | `stages` | 32-bit unsigned | $m$ |
| 84 | `generation` | 32-bit unsigned | |
| 88 | `epoch` | 32-bit unsigned | |
| 92 | | 32-bit | 0 |
| 96 | | 64-bit float × rows | Each row's last record $q$ since the reset |
| 96 + 8 rows | | float32 × rows × $L$ | The rows (dBFS per line), the oldest first |

Row $q$'s record ends at the input index $\mathrm{first\_out} + ((q + 1)N - 1)\,2^m - \tau$, which over the input's rate
is its time; a row's records are consecutive, so a gap between two rows' numbers beyond `records_per_row` is a loss or a
new start.

### 40.5 The window

**Opening.** The gateway serves the window's page at `/zoom` (plan Section 99.17), as it serves the other pages at
their routes, and still at `/static/zoomspectrum.html` as every file of `frontend/web`; it is not among the header's
links. The main page's spectrum heading has the link Zoom (`spec-zoom`, `href` `/zoom`) and the Lock-in page's
demodulator panel, on a row of its own, the link Zoom spectrum (`li-zoom`, `href` `/zoom?demod=J`, its address set
to the demodulator selected, J from 0), both with the target `scm-zoom`. A plain left click on either opens the
address in the window named `scm-zoom` with the features `popup,width=1200,height=820`, as the buttons did before;
a middle click, Ctrl, Shift, Alt or Meta and a click, the address copied and a bookmark use the link as a link, and
where the browser refuses the pop-up the click follows the link. The address's demodulator wins over the one kept
in the browser. The window keeps its values in the browser under its address (Section 8.3, `scm-ui:/zoom:…`); once,
where `/zoom` has none, it takes those kept under `/static/zoomspectrum.html`, the folded plots and the units
included. The window's header is
every page's (Section 8.3). Unlike the X–Y and 3D windows it has a connection of its own to the gateway: it asks for the
views `zoom` and no `scope`, `spectrum`, `spectrogram` or `readout`, takes its connection's page message (Section 8.3)
and every state.

**The cursor.** While the mouse hovers over the main page's spectrum, the main page posts `{type: "cursor", hz}`, the
frequency under the cursor, on the browser channel `scm-spectrum-cursor` (`BroadcastChannel`, which reaches every
window of the same origin listening on that channel's name [H5]), at most every 50 ms and when it changes. The window
keeps the last one it heard for the centre Spectrum cursor, whichever page opened it, while the main page is open.

**Setting the zoom.** The Zoom panel: Demodulator (`zs-demod`, all eight; its line gives its input, harmonic $h$ and
reference from the state's `lockin`), Centre (`zs-from`: `typed`, `tone`, `pll`, `cursor`), with Centre (Hz)
(`zs-centre`), Tone (`zs-tone`, 1 to 4) or PLL (`zs-pll`, 1 or 2) and the cursor's line; Span (`zs-span`, $m$ = 1 to 20,
labelled by the span at the input's rate); Lines (`zs-lines`, 100 to 12 800 for $N$ = 128 to 16 384); Window
(`zs-window`, the spectrum's list, HFT144D first); Updates (`zs-rate`, per second, empty for Auto, which the field shows
greyed: 10 while the lines lie more than 1 Hz apart and 3 otherwise, worked out in the page). Start (Set while the zoom
runs) sends the demodulator's reference with the Lock-in page's own message (Section 8, `lockin`), so that the Lock-in
page follows: for a typed centre or the cursor's, `retune` to $f_z/h$ when the demodulator is on with an oscillator,
else `set` with `ref` `oscillator` and `freq_hz` $f_z/h$, which switches an off demodulator on with its kept settings;
for a tone, `set` with `ref` `generator` and `ref_index`; for a PLL, `set` with `ref` `pll` and `ref_index`; then the
zoom's `set`. Nothing is sent, and the panel's line says why for 5 s, for a centre that breaks the band rule
(Eq. 376, with the band's ends and $0.47 f_s$), a PLL that is off, no cursor yet or no centre. While the zoom runs, a
new demodulator, tone or PLL or a typed centre starts it again in the same way, and a new Span, Lines, Window, Records,
Count or Updates sends the zoom's `set` alone. Off sends `off`. Single (`zs-single`, between Start and Off) sends what
Start sends with the zoom's action `single` (Section 40.3), and is disabled while the state's `zoom.single` is true.
The Average panel: Records (`zs-records`: Off, first and chosen at first; Until Clear; Count, with `zs-count`), Clear,
Stop (Continue while stopped); its line gives the records averaged, of how many, and whether it is complete or
stopped. Off is the window's own: it sends no count, as Until Clear, and draws the newest row of the frame's setting
and start (kind 11; the average of `records_per_row` records where records complete faster than 100 a second) as the
solid trace, Clear and Stop then disabled and the line reading "Off: the last completed record is drawn" or "Off: no
record completed yet"; a state with no count leaves Off or Until Clear as it is. While the zoom is on, the window follows the state's `zoom`: demodulator, span,
lines, window and count, unless the field has the focus or the window sent its own settings less than 3 s ago.

**The display.** The plot: the solid trace, the last completed record with the average Off or the average otherwise, in
the demodulator input's colour, none before the first record; the record in progress in that colour at 40 % over the
plot's background, beside it on the same axes, while Record in progress (`zs-live`, in the Display panel, ticked at
first, kept in the browser) is ticked; "The first record is still filling" while neither is drawn; and the centre line
dashed; where the lines are denser than the pixels, each column's lowest to highest value. The level scale is Auto (10
dB steps around the traces, at most 200 dB) until the heading's Top or Bottom steps it by 10 dB; Auto returns to it. The
heading also has a readout of the line under the pointer in six slots of fixed width (`.fw`, the monospace font;
framework_plan.md, Section 140.2): the frequency with its unit (16 characters), "average" or "last record" (11), the
level (6) and its unit (10), "in progress" (11) and its level (6), a slot without a value left empty but kept, and the
whole line in the readout's title, so that nothing beside it moves. The Display panel: Units (`zs-units`, the main
spectrum's, Section 22.6, for the demodulator's input $a$), Level (`zs-level`: `line`, the level per line; `density`,
less $10\log_{10}$ of the noise bandwidth in Hz, a whole record's `enbw_lines` × `dx` or the record in progress's
`progress_enbw_hz`, in dBFS/√Hz or the unit per √Hz; `dbc`, less the trace's own centre line; `dbchz`, both), Frequency
axis (`zs-faxis`: `offset`, from the centre, in Hz, mHz or µHz by the span; `absolute`, in Hz) and Colour map
(`zs-cmap`). The plot is marked "average stopped" while it is, "no new result for 3 s" after $\max(3, 3/\text{rate})$
seconds without a result while the zoom is on, and otherwise the state when it is not running. The Status panel
(`zs-status-panel`, framework_plan.md, Section 140), the side column's first, holds the progress bar of the record in
progress across its width, $n/N$, with "n of N, t of T" (its time and the record's) under it in a slot of fixed width
(`.fw`, the monospace font, 36 characters): $n$ and $N$ padded to five digits and each time to eight characters, three
significant digits in µs, ms, s, min or h, with no-break spaces. Then, each line in a reserved room (two lines for the
state, the centre, the span and the resolution, one for the records averaged), so that the panels below hold still: the
state, with clipped records and lost ones; the records averaged, as the Average panel's line says; the centre and the
reference; the span, the spacing and the output rate; the resolution of the record in progress and of a whole record
(each in a slot of fixed width, 9 characters of the monospace font, the line whole in its title) and a record's length.
Each line's whole text is its tooltip.

**The spectrogram and the 3D view.** Each folds to its heading (minimize, kept in the browser under
`scm-ui:/static/zoomspectrum.html:minimized-sg` and `-3d`); the rows keep coming. Each heading has Clear (`zs-sg-clear`, `zs-3d-clear`): that
view draws only rows newer than the newest one at its Clear, the other view and the solid trace keep theirs, a new
setting or start shows all its rows again, and the gateway's kept rows go too (`clear_rows`), so that a reload does not
bring them back. The spectrogram draws the rows the
window keeps (at most 400), the newest at the top, coloured by level between Bottom and Top through the colour map, a
mark at the left edge of a row after a gap, and the rows' ages from the newest. The 3D view draws them one behind
another with the 3D waterfall window's own drawing (`frontend/web/wf3d.js`, Section 35.4), with Slices (`zs-slices`),
Angle, Height, Draw and Colouring in the 3D view panel: each new row moves the picture one step and is drawn at its
back (design B), and every slice is drawn again after a change and once when no row has come for 1 s.

The controls marked `data-persist` keep their values in the browser (Section 8.3); the units are kept by `units.js`.

### 40.6 Checks

- `engine/diagnostics/zoom_checks` (built with the diagnostics, run by `build.ps1 -RunChecks` and `build.sh`): the
  stages from the coefficients as the engine holds them against Table 225; the chain flat over the span and at least 160
  dB down at every frequency that folds into it, for $m$ = 1 to 20; the chain as it runs against its response; the delay
  $\tau$ from an impulse; the cost of Eq. (374) and the delay at $m = 10$; and the whole zoom, with its worker, on a
  tone and an alias, the average's count, Clear, Stop and Continue, records lost when fed faster than a capture, a phase
  offset set mid-record, a new reference, a missing reference, a demodulator off and a band outside the input's; and a
  carrier on the centre line, its level in the average and in the record in progress, with the record in progress
  transformed once per output and not at every update (check 7). `zoom_checks --dump DIR` writes the chain at $m = 10$
  stage by stage for `engine/diagnostics/zoom_reference_check.py`, which compares each stage with `scipy.signal.upfirdn`
  on the same samples.
- `command_checks`: slot 12 laid out after slot 11; `layout_dump` with `frontend/checks/layout_check.py`:
  `ZoomResultInfo` and the zoom's constants in `frontend/scm_client/layout.py`.
- `gateway/checks/zoom_check`: the message through a stand-in for the engine's commands, the state field, and the slot's
  results passed on as kinds 10 and 11, field by field, the rows once each and the history; `clear_rows` (no history
  afterwards, no row sent twice) and `single` (Clear first while the zoom runs, the new tag's results alone counting,
  ended at the count or at one record, the zoom then off, a setting cancelling it).
- `frontend/checks/zoomspectrum_page_check.js`: the window in Node (its sends for each centre, the default rate, the band
  rule, the state followed, the frames decoded, the levels, the rows, the 3D view's design B, the folding; the
  progress text and the resolution in their fixed slots, the average Off with and without the record in progress,
  Single, and each view's Clear);
  `page_logic_check.js` (the main page's Zoom and the cursor on the channel), `header_check.js` and `replies_check.js`
  (the third window, with a connection), `waterfall_page_check.js` (with `wf3d.js`), `lockin_units_check.js` (the Lock-in
  panel's rows).
- `frontend/checks/zoom_route_live_check.py`: a gateway of its own, without an engine, serves the window's page at
  `/zoom`, with a demodulator in the address and at `/static/zoomspectrum.html`, byte for byte, and not at `/zoomx`;
  `page_logic_check.js` and `lockin_units_check.js` check the two links (a plain click's pop-up, a Ctrl and a click
  left to the browser, the Lock-in link's address following the demodulator), and `zoomspectrum_page_check.js` the
  values carried over from the old address.
- `frontend/checks/zoomspectrum_render_check.py`: the window in a headless Edge without a gateway, made-up results, the
  solid trace drawn with the average Until Clear and, from the newest row, with it Off, the 3D view's design B against
  a full repaint, screenshots.

## 41. The correlation page and the active channels

The correlation page (framework_plan.md, Section 145, as decided in 145.7 to 145.17) shows the autocorrelations of
single signals and the cross-correlations of pairs of them, averaged by an averager of the engine's own, whatever the
main page's spectrum does; the main page's Cross-spectrum box keeps the magnitude and the real parts (Section 30.1). The
list of active channels, held by the gateway for every page, decides which signals the page offers.

### 41.1 What the engine computes

The averager (`engine/src/correlation.h`, `correlation.cpp`) runs on the processing thread and takes the pieces of the
(filtered) input the spectrum takes. A setting names entries, each two signals $a$ and $b$ ($a = b$: the autocorrelation
of $a$). A signal is an input channel (id 0 to 1023) or an output channel of the output stream (id $1024 + j$): the
input's frame $n$ is paired with the output's frame $n - \Delta$ (framework_plan.md, Eq. 14), read from the output's
ring; the whole part of $\Delta$ picks the frames and the fraction delays the output's transform by
$e^{-i 2 \pi k f / M}$. $\Delta$ is none (0), command 35's offset, or the FRA's delay kept (code 79), as the setting
chooses; the main loop hands the averager the one in force before each poll, and a new value starts its average again.

Each signal an entry uses is cut into records of $N$ frames (1024 to 524 288, a power of two) advanced by the hop (the
overlap at most 31/32), the record's mean removed. The circular estimator puts the record under Hann and transforms
$M = N$ points; a row holds the lags $-N/4 \ldots N/4$ ($N/2 + 1$ values), the plain form divided by Hann's own circular
correlation at each lag (clamped below at $10^{-3}$). The linear estimator transforms the record padded with $N$ zeros
($M = 2N$); a row holds the lags $-(N - 1) \ldots N - 1$ ($2N - 1$ values), the plain form's sum at lag $\tau$ divided
by its $N - |\tau|$ products (framework_plan.md, Eq. 527). Each signal is transformed once a record.

The average keeps, for each autocorrelation, $|X_a|^2$; for each pair, $G_{ab} = \overline{X_a} X_b$ (with $b$ inverted,
its negative); for each signal, its record energy; all with the same weights: the mean since the start (linear, stopping
at the count when one is set), the exponential mean of time constant the count after the first count records, or the
latest record. A record holding an input sample at or above 0.999 FS on any input channel is left out when asked. A row
is the inverse transform of its average over the square root of its signals' mean record energies (the plain form: one
signal on both reads 1 at its lag, an autocorrelation exactly 1 at lag 0), or, for a pair's phase transform, of
$G_{ab}/|G_{ab}|$, not divided (bins below $10^{-12}$ of the largest zeroed). A positive lag means $b$ is later than
$a$. In the latest-record mode the records completing before the next publication are not transformed. A result is
published at most every 1/30 s of capture, when a linear average completes, and after a setting, a hold, a clear, a new
offset or a change of the averager's state.

### 41.2 Commands

| Code | Name | Target | Arguments | Results | Effect |
|---|---|---|---|---|---|
| 24 | `CORR_ENTRIES` | none | `iargs[0]` the first entry's index, `iargs[1]` the load number, `iargs[2]` the entries in this record (1 to 8); `args[0..7]` the entries, each a whole number: signal $a$ in bits 0 to 10, $b$ in bits 11 to 21, invert bit 22, phase transform bit 23 (`corr_entry_bits`) | none | Stages the entries of the next setting; a new load number drops those staged before |
| 23 | `CORR_SET` | none | `iargs[0]` $N$, `iargs[1]` the entries (1 to 1024, staged under the load number), `iargs[2]` the load number, `iargs[3]` bits: 0 the estimator (0 circular, 1 linear), 1 to 2 the average (0 linear, 1 exponential, 3 the latest record), 3 leave out a clipped record, 4 to 5 the offset (0 none, 1 command 35's, 2 the FRA's delay kept); `args[0]` the overlap, `args[1]` the count in records (linear: it stops there, 0 never; exponential: the time constant), `args[2]` a tag the results carry back, `args[3]` the shortest time between results (s) | `results[0]` the setting's generation, `results[1]` the lags a row holds, `results[2]` the most entries the slot holds at this $N$ and estimator, `results[3]` the hop | A new averager for the staged entries |
| 25 | `CORR_OFF` | none | none | none | Stops the averager and frees its memory; the slot says it is off (no rows) |
| 26 | `CORR_AVERAGE` | none | `iargs[0]` 0 Clear, 1 Stop (records cut but not added), 2 Continue | none | Acts on the average |

Code 23 is refused (`result_code` 3, the reason in `reply`) for a setting out of range ("record length out of range",
"overlap out of range", "average mode out of range", "correlation setting out of range"), entries not all staged under
its load number ("entries not staged"), an input not in the stream ("entry K: channel not in the stream"), an
autocorrelation with invert or the phase transform, and more entries than the slot's room holds ("too many entries: at
most K at N points circular"; framework_plan.md, Section 145.17); without an input stream with code 1. The engine keeps
the last setting and sets it again, as a new averager, after a reopen of the input. An output signal is taken whatever
the output stream; the averager waits, its state saying why, while the output is not open at the input's rate, lacks the
channel, the offset chosen is not known, or the output has not written the frames yet.

### 41.3 The gateway

**Page to gateway.** `{"type": "active_channels", "table": {"inputs": {DEVICE: [channels]}, "outputs": {...}}}` replaces
the table of active channels; `{"type": "active_channels", "direction": "input" | "output", "device": DEVICE,
"channels": [...]}` sets one device's list. A device is named as a preset names it (the device's name; an ASIO driver's
name on a driver), the channels from 1; a device the table does not name has every channel active, and a device whose
USB instance number changed is still matched (preset_file_format.md, Section 6.2). `{"type": "correlation", "action":
"settings", "settings": {...}}` merges the fields given over the settings kept (the defaults when none): `nfft`,
`estimator` (`circular`, `linear`), `overlap`, `average` (`none`, `linear`, `exponential`), `length_by` (`unbounded`,
`count`, `seconds`), `count`, `seconds`, `reject_overload`, `offset` (`none`, `delta`, `fra`) and `entries`, a list of
`{a, b, invert, phat}` with `a` and `b` `"in<k>"` or `"out<k>"` from 1; a value refused is kept as it was and named in
the reply. `{"type": "correlation", "action": "clear" | "stop" | "continue"}` sends code 26, refused while no entry
runs.

**What runs.** The entries whose signals are active and present (an output's at the input's rate) go to the engine, each
once: staged by code 24 in records of eight under a new load number, then code 23 with the count in records (a duration
converted with the hop, as the spectrum's); none: code 25. They are sent again when the settings, the table or the
streams change, and to an engine found later; nothing is sent again for the same setting. An entry whose signal is
inactive keeps its tick and waits.

**The state.** `correlation_settings` (null until a page sends its browser's copy, then the settings), `active_channels`
(null until a page sends its table, then the table), `active` (`input_device`, `inputs`, `output_device`, `outputs`: the
devices open and their active channels) and `correlation`: `state` (`off`, `running`, `no_offset`, `no_output`,
`output_behind`), `entries_running`, `entries_dropped` (ticked, waiting for their channels), `generation`, `held`,
`complete`, `max_entries`, and `message` and `level` (the reply to the last setting or action, path
`correlation.message`, Section 8.3).

**To the pages.** Each pass the gateway reads the newest result of the slot `correlation` and sends it to the pages that
show the view `correlation` as a message of kind 12 (cached, so that a page that starts showing the view gets it at
once), with each row's automatic peak (`meas_correlation_peak_range`): a pair's value of largest magnitude within
`kCorrSearchFraction` = 0.7 of its lags ($0.7\,N/4$ circular, $0.7 (N - 1)$ linear), an autocorrelation's largest value
past its first zero crossing after lag 0, none when it does not cross zero there; each refined by a parabola through it
and its neighbours where it is a local maximum, the height keeping its sign.

### 41.4 The binary message

Kind 12, little-endian:

| Offset | Field | Type | Content |
|---|---|---|---|
| 0 | kind | uint32 | 12 |
| 4 | rows | uint32 | The rows: the entries running; 0 when off |
| 8 | lags | uint32 | Values a row holds |
| 12 | flags | uint32 | Bit 3 a linear average complete, bit 6 held, bit 7 the input filtered |
| 16 | x0 | float64 | The first lag (s) |
| 24 | dx | float64 | The lags' spacing, $1/f_s$ (s) |
| 32 | rate | float64 | The input's rate (Hz) |
| 40 | equivalent | float64 | What the average is worth in independent records, overlap counted |
| 48 | offset | float64 | The $\Delta$ pairing the outputs' frames (frames); NaN for none |
| 56 | tag | float64 | The setting's tag |
| 64, 72 | first, end | float64 | The capture indices of the averaged records |
| 80 | center | uint32 | The index of lag 0 in a row |
| 84, 88 | nfft, hop | uint32 | $N$ and the hop |
| 92 | estimator | uint32 | 0 circular, 1 linear |
| 96 | records | uint32 | Records averaged |
| 100, 104 | average, count | uint32 | The engine's mode (0 linear, 1 exponential, 3 latest) and its count |
| 108 | state | uint32 | 0 off, 1 running, 2 no offset, 3 no output, 4 output behind |
| 112 | offset source | uint32 | 0 none, 1 command 35's, 2 the FRA's delay kept |
| 116, 120 | generation, rejected | uint32 | The setting's number; records left out for a clipped sample |
| 124 | most entries | uint32 | The most entries the slot holds at this $N$ and estimator |
| 128 + 24 r | row r | uint32, uint32, float64, float64 | Its entry (`corr_entry_bits`), 1 when it has an automatic peak, the peak's lag (frames) and height |
| 128 + 24 rows | values | float32 | rows × lags, row after row |

### 41.5 The results slot

Slot 13, `correlation`, kind `RES_CORRELATION` = 14 (results layout version 14), room for $2^{22}$ 32-bit values
(`kCorrValues`), laid out flat: the rows of lags, then one uint32 per row, its entry. `CorrResultInfo` at byte 152:
`generation`, `rejected`, `output_lost` (input frames whose output frames were not found), `offset_frames` (NaN: none),
`tag`, `rows`, `lags`, `center`, `estimator`, `state`, `offset_source`, `max_entries`. The header's `x0` is the first
lag in seconds, `dx` $1/f_s$, `nfft`, `hop`, `window` (Hann or rectangular), `segments`, `average`, `average_count`,
`equivalent_segments`, `first_index` and `end_index`; flags `RESF_COMPLETE`, `RESF_HELD`, `RESF_FILTERED`. The rows one
setting can tick are bounded by the room: at 524 288 points 15 circular or 4 linear, at 131 072 points 63 or 16, at 8192
points 1023 or 256 (framework_plan.md, Section 145.17).

### 41.6 The trace

The Files page's and the REST front end's trace `correlation` (`/api/trace/correlation.csv`,
`/api/v1/traces/correlation`) is the newest result while entries run: one column per row, named `in1` for an
autocorrelation and `in1-in2` for a pair (`_phat` for the phase transform, `_inv` with the second signal inverted),
against lag in seconds from `x0`; its header gives `estimator`, `nfft`, `segments`, `sample_rate`, `lag_limit_s` (the
search limit), `offset_frames` when an offset paired outputs, `peaks` (each row's `entry`, `lag_frames`, `delay_s` and
`peak`, null without one) and the `settings`. The REST front end keeps the binary message under `correlation`.

### 41.7 Presets

`audio_interface` gives each direction's `active` channels, saved for the devices open and loaded right after the
streams for the device the preset names (preset_file_format.md, Section 6.1); the section `correlation` gives the page's
settings (Section 7.10).

### 41.8 Checks

`engine/diagnostics/correlation_checks.cpp` (the averager: peaks at known delays with both estimators, the coefficient
$1/\sqrt{2}$, the phase transform's narrower peak, autocorrelations at 1 in every mode, inversion, rejection, output
signals paired by an integer and a fractional offset and the states, the room and the refusals, the equivalent count,
the descriptors, the latest record, the linear estimator's reach); `spectrum_extras_checks.cpp` (forms 3 and 4 refused);
`command_checks.cpp` and `layout_dump.cpp` (slot 13); `gateway/checks/correlation_check.cpp` (the table, the settings,
the commands, kind 12 and its peaks, presets); `main_check.cpp` (the peak rule over a range of lags); `files_check.cpp`
and `preset_check.cpp` (no correlation from the spectrum; the active lists saved).

## 42. Modulation on the generator's rows

The contract of `framework_plan.md`, Section 100, as decided in Sections 100.10 and 100.11 and built as Section 105 records: each
row of the Generator page but the FRA stimulus can be modulated after its filter, in amplitude and in angle at once,
each part by a modulating signal of its own. The engine renders it (`engine/src/gen_mod.h`, `gen_mod.cpp`) and takes it
with code 88; the gateway keeps each row's setting, checks it, sends it again when the output or the row changes, and
warns where its lines fold (`gateway/src/genmod.cpp`); the page shows it in a box on each row and sets it in a dialog
(`frontend/web/genmod.js`). The phase references of the tones and sources stay the unmodulated carrier's; each own
modulating oscillator has a reference of its own, on which the preview can trigger (Section 8.10).

### 42.1 The rows, the parts and the modulating signals

**The rows** are the filter slots of Section 25.1 without the FRA's: tones 0 to 3 are rows 0 to 3, source numbers 0 to
7 are rows 4 to 11. The gateway names them by their slots, `tone0` to `tone3` and `source0` to `source7`.

**Two parts.** The amplitude part multiplies what the row plays after its slot's filter by a factor $g[n]$: off
($g = 1$), AM ($g = 1 + m\,s[n]$) or AM with the carrier suppressed ($g = m\,s[n]$, the double-sideband product), with
$s[n]$ the modulating signal and $m$ the depth. A factor below zero is kept as it is, so the product stays exact and an
overmodulation reverses the carrier's phase. The angle part adds a phase term $\Phi[n]$ to the carrier's 64-bit phase
after the filter's response at the carrier: off, PM ($\Phi = \beta\,s[n]$, $\beta$ in rad) or FM ($\Phi$ the integral of
$2\pi\,\Delta f\,s$, $\Delta f$ in Hz). The level set stays the carrier's.

**The kinds.** The amplitude part acts on every kind but DC, the inputs' pass-through rows included. The angle part
needs a carrier phase: a tone, a wave (square, triangle or sawtooth, which plays from its harmonics while its row's
angle part is on, as a filtered wave does, Section 25.2, and while its amplitude part is on with a known band, below) or
a table played as one cycle; on a row of another kind it does nothing, and the gateway refuses it or, when the row's
kind changes later, warns. A row that a sweep of the Sweeps page borrows (Section 8.1) plays unmodulated while the sweep
runs, and its setting comes back after it.

**The modulating signals.** Each part takes one of three:

1. **The row's own oscillator**: a sine, triangle, square or sawtooth at the frequency $f_m$, with its phase at output
   frame 0 as a tone's (Section 8.6), so that a modulation set again repeats exactly. It runs between $-1$ and 1 and
   rises through 0 at phase 0: the triangle $4x$, $2 - 4x$, $4x - 4$ over the cycle $x$, the square $+1$ then $-1$, the
   sawtooth $2x$ then $2x - 2$ with its step at half the cycle. Its lines $k\,f_m$ are kept below the band the command
   gives (the gateway sends $0.45\,f_s - f_c$ for a row with a carrier $f_c$ and $0.45\,f_s$ otherwise, and for a
   triangle, square or sawtooth in the amplitude part of a row that plays a wave or a table as one cycle half of
   $0.45\,f_s$, at most $0.45\,f_s - f_c$; the fundamental is always kept): with fewer than 32 harmonics in the band,
   the shape is its Fourier series cut at the band; with more, its steps and corners are band-limited by the generator's
   edge kernel stretched in time by the band over $0.45\,f_s$.
2. **Another row**: all it plays, after its filter and its own modulation, in units of full scale, so that the depth,
   the radians and the hertz are per FS. The rows a row takes are rendered first in each block; rows that take one
   another in a loop are refused. Whether the modulating row is heard is up to its own crossings: with none ticked
   (mask 0) it stays on and is heard nowhere (framework_plan.md, Section 119).
3. **An input**: an input channel through the pass-through's filtered or raw ring (Section 23), late by the
   pass-through's offset, in units of full scale; missing frames give 0.

**Frequency modulation.** By the row's own oscillator, the phase term is a closed form of the output index (the shape's
integral with zero mean). By another row or an input, the engine integrates the signal by a running sum followed by a
symmetric FIR of 32 taps fitted from 0 to $0.30\,f_s$ (`engine/src/gen_mod_coeffs.h`), whose whole response is the
integral to $4.5 \times 10^{-11}$ up to $0.10\,f_s$, $5.7 \times 10^{-11}$ up to $0.20\,f_s$, $4.4 \times 10^{-10}$
up to $0.30\,f_s$ and $1.5 \times 10^{-2}$ up to $0.40\,f_s$, 15 frames late (framework_plan.md, Section 105). A mean in the modulating
signal becomes a constant frequency offset.

**Room for the sidebands.** Under amplitude modulation a wave, or a table played as one cycle, plays from its
harmonics (Section 25.2's harmonic mode), those above the fundamental below $0.45\,f_s - B_m$ and faded by a raised
cosine from $0.40\,f_s - B_m$, so that the product's lines stay below $0.45\,f_s$ and none folds back about $f_s/2$
(framework_plan.md, Eq. 497 and Section 129). $B_m$ is the amplitude part's top line: $f_m$ for an own sine; for an
own triangle, square or sawtooth its highest harmonic $K f_m$ when it plays as its series, or its band when the edge
kernel band-limits it, its lines then falling to $-140$ dB by 1.107 times the band, still below $f_s/2$ beside the
wave; for another row or an input the band the user states, which the engine cannot check (0: none stated, and the
wave makes no room). The fundamental is always kept. While a setting fades in, $B_m$ is the larger of the two
settings', so the harmonics kept change at the fade's start and end, as they do with the deviation under phase
modulation. Other carriers whose lines reach high, periodic noise, a multitone and white noise, play as before (the
user's choice).

**Changes.** A new setting fades in from the one playing over the command queue's ramp (`--ramp-ms`, raised cosine);
FM by the row's own oscillator over at least one period of $f_m$ and at most 10 s, so that the fade's own term adds
at most a quarter of the deviation set to the instantaneous frequency for a sine, 0.20 for a triangle, 0.26 for a
sawtooth and 0.39 for a square (framework_plan.md, Section 105). A setting that arrives while a fade is under way
waits for its end, only the last one waiting being kept. Every new output stream starts with no row modulated.

### 42.2 Commands

| Code | Name | Target | Arguments | Results | Effect |
|---|---|---|---|---|---|
| 88 | `GEN_MOD_SET` | the row, 0 to 11 | `args[0]` to `args[3]`: the amplitude part's depth ($m$, or per FS), modulating frequency (Hz), phase at output frame 0 (rad) and band (Hz; for an own oscillator 0 gives $0.45\,f_s$; for the amplitude part by another row or an input, the band the user states, 0 for none), the frequency and the phase for an own oscillator only, the angle part's band too; `args[4]` to `args[7]`: the same for the angle part (its depth $\beta$ in rad for PM, $\Delta f$ in Hz for FM); `iargs[0]` and `iargs[1]`: the two parts packed as kind + 16 from + 256 shape + 65536 src + $2^{24}$ ring, with kind 0 off, 1 AM or PM, 2 AM with the carrier suppressed or FM; from 0 the own oscillator, 1 another row, 2 an input; shape 0 sine, 1 triangle, 2 square, 3 sawtooth; src the modulating row or the input channel from 0; ring 0 filtered, 1 raw; `iargs[3]`: a tag | `results[0]`: the output stream's write count when the setting was posted; `results[1]`: 1 when a wave playing in the row was built again from its harmonics; `results[2]`: the tag | Sets the row's modulation; both parts off switch it off. A wave in the row plays from its harmonics while the angle part is on, or the amplitude part with a known band (an own oscillator, or a stated band). Refused with result code 1 without an output stream, 2 for a row out of range, 3 for a part out of its limits (an AM depth above 1000, a PM deviation above $10^6$ rad, an FM deviation above $f_s/2$, a modulating frequency not between 0 and $f_s/2$, a row taking itself, an input channel from 64, a ring other than 0 and 1), for rows that would take one another in a loop and for a wave that cannot be built again, 4 when the output's queue is full |

Code 77, `GEN_REFERENCE` (Section 8.10), with `iargs[0]` 3 gives the phase reference of a row's own modulating
oscillator: `iargs[1]` the row, `iargs[2]` the part (0 the amplitude part, 1 the angle part). `results[0]` is 0, the
output index at which its phase holds; `results[1]` and `results[2]` that phase's high and low 32 bits in 1/2^64 of a
cycle; `results[3]` its step per frame. It refuses with result code 2 a row or part out of range and with 3 a part that
is off or not an own oscillator. The render thread publishes the references after every batch of commands.

### 42.3 The gateway

**The message `genmod`.** A page or a program (through `POST /api/v1/message`, Section 39) sends
`{"type": "genmod", "slot": S, "am": A, "angle": P}` to set row S, or `{"type": "genmod", "slot": S, "action": "off"}`
to switch its modulation off. Each part is an object with `type` (`off`, `am` or `dsb` for the amplitude part; `off`,
`pm` or `fm` for the angle part), `source` (`own`, `row` or `input`), `shape` (`sine`, `triangle`, `square` or
`sawtooth`), `depth` ($m$ as a fraction, $\beta$ in rad or $\Delta f$ in Hz; per FS for a row or an input), `freq` (Hz),
`phase_deg` (the own oscillator's phase at output frame 0), `row` (the modulating row's slot), `input` (from 1), `ring`
(`filtered` or `raw`) and, for the amplitude part by `row` or `input`, `band_hz` (the modulating signal's band in Hz as
the user states it; 0 or absent: not stated); a part left out is off. Both parts off switch the row's modulation off.

**What the gateway checks** before it sends: the row exists and is not the FRA's (`fra`); the row does not play DC; the
angle part is on a row that plays a tone, a wave or a table (any kind while the row plays nothing); each part's depth,
frequency and phase are numbers in the engine's limits (Section 42.2); a modulating row exists and is not the row
itself; an input channel lies within the input stream's channels; the amplitude part's `band_hz` is a number 0 or more;
the rows' settings take one another in no loop. A refusal keeps the previous setting.

**The command it sends** is code 88 with the band $0.45\,f_s - f_c$ (at least 1 Hz) for a row whose carrier is $f_c$ (a
tone's frequency, a wave's, or a table's played as one cycle), $0.45\,f_s$ otherwise. On a row that plays a wave or a
table as one cycle, a triangle, square or sawtooth in the amplitude part takes half of $0.45\,f_s$, at most
$0.45\,f_s - f_c$, and the engine keeps the wave's harmonics below $0.45\,f_s$ less that part's top line (the user's
choice, framework_plan.md, Section 129). For the amplitude part by another row or an input it sends `band_hz`, at most
$0.45\,f_s$, or half of $0.45\,f_s$ when none is stated. It sends a row's setting again when the output changes (its
mapping, generation or rate), when the row's carrier frequency or kind changes, and when the Sweeps page's sweep takes
or gives back the row (taken, it sends the row as off). An output for which the engine refused a setting is not tried
again until the output changes. After a setting reaches the engine, the preview asks for its phase trigger's reference
again (Section 8.10).

**The band rule** warns and plays (the user's choice, framework_plan.md, Table 235): for a row with a carrier whose
parts that are on take the own oscillator, or, for the amplitude part, another row or an input with a stated band, the
gateway finds the highest line at or above $-140$ dBc of the carrier about its fundamental (the harmonics of a wave, or
of a table played as one cycle, stay below $0.45\,f_s$ less the amplitude part's top line in the engine, Eq. 497): for
the amplitude part, the sidebands of the series' harmonics in the band the command gives, $\lvert b_k\rvert m/2$, or the
stated band of another row or an input; for the angle part, the lines $c_k$ of the complex envelope $e^{i\Phi}$ over one
period of the modulating signal, from a transform of $M$ points, $M$ doubled from 4096 until the lines near $M/2$ lie
below the floor (for a sine, $c_k = J_k(\beta)$, which gives the orders of the plan's Table 229). A highest line above
$0.45\,f_s$ gives the warning "lines above -140 dBc reach F Hz, beyond 0.45 fs (L Hz): they fold back". A row of DC, or
an angle part on a row without a carrier, is warned of as doing nothing.

**The state.** `generator.modulation` is an object keyed by slot, for each modulated row: `am` and `angle` (the parts as
the message gives them, every field present), `in_engine` (the setting is in the engine for the present output and not
held off for a sweep), `held_by_sweep`, `warning` (the band rule's or "a part does nothing" sentence, or empty) and
`top_hz` (the highest line checked, or null where the gateway cannot check: a row or an input as the angle part's
signal, or as the amplitude part's without a stated band). `generator.modulation_messages` holds the last reply per
slot, tagged for the page whose request it answers (Section 8.3): "set", "off", "kept; sent when the engine has an
output stream", "kept; off while the Sweeps page's sweep plays in this row", "refused: ..., the previous setting stays",
"sent: ..." and "not sent: ..." after a new output, and "not switched off: ...".

**Rows that move or go.** A row converted between a tone slot and a source slot (Section 25.4) takes its modulation to
its new slot; a removed row's modulation is switched off.

**Presets** save and load it (preset_file_format.md, Section 7.4): the generator section's `modulation`, keyed by row
name, each `{am, angle}` with the message's fields, `band_hz` included, and the modulating row named as the page names
it.

### 42.4 The page

**The modulation box.** Each row but the FRA stimulus has a modulation box after its filter box on the row's wire,
200 px wide and 70 px high, 20 px after the filter box; the output buses move right by 220 px (framework_plan.md, Eq.
399). Its two lines are those of the filter box: "No modulation", dimmed; or each part in a few words, "AM 30 % · sine
10 Hz" over "FM ±50 Hz · sine 5 Hz" ("AM-SC" for the suppressed carrier, "/FS" after the depth of a part taken from a
row or an input, which is named, "Input 2, raw"); with one part on, the second line gives the FM index of the own
oscillator ("index 10"), "Not in the engine" while the setting waits for an output stream or was refused for this one,
or "Off while the sweep plays". The box's title gives every part in full with the index. Both lines take the caution
colour with a warning, while the setting is not in the engine, and while the sweep holds the row; the warning also
stands on the warnings line under the diagram ("Source 3: modulation: lines above -140 dBc reach ...").

**The peak warning.** The page warns when the row's peak, as its level gives it (before its filter), times the largest
amplitude factor $1 + m S$ (or $m S$ with the carrier suppressed) passes full scale, where the output's level limit
clips: "the modulated peak, 1.159 FS (1.279 dBFS), passes full scale: the level limit clips it". $S$ is the modulating
signal's peak: 1 for a sine and for a shape band-limited by the edge kernel, the series' own peak for a triangle,
square or sawtooth of fewer than 32 harmonics (a square of one harmonic is $4/\pi$), the modulating row's peak, or 1 FS
for an input. The row's peak is a tone's $a = 10^{L/20}$; a square or pulse of duty $d$, $2a\max(d, 1 - d)$; a triangle,
sawtooth, sequence or sweep, $a$; a table, $a$ times its peak; a multitone, its crest factor times its rms. A row of
noise, an input's row and a played file have no peak the page knows, and are not checked.

**The dialog.** A click on the box opens the modulation's dialog beside it, not modal, titled "Modulation: Source 3";
Close or Escape shuts it, and it shuts when its row goes. It has the two parts, each in a frame: Type; Modulating
signal; for the own oscillator Shape, Frequency (Hz) and Phase (degrees); for another row the Row list (the rows shown
but this one and the FRA stimulus); for an input the Input and its Signal (filtered or raw); for another row or an input
in the amplitude part, Band (Hz), the signal's band as the user knows it, empty for none stated (its placeholder says
that half of $0.45\,f_s$ is then taken), filled exactly as stated; and the depth with its unit beside it: AM in % or dBc
of each sideband, $20\log_{10}(m/2)$; PM in rad or degrees; FM in Hz or in % of the carrier, with the index
$\Delta f/f_m$ on a line under it. A change of unit shows the same depth in the new unit, and a depth not typed again
keeps its exact value, not its rounded text. PM and FM are offered only on a row with a carrier. Apply sends `genmod`
with both parts; Off switches both off. The fields are filled when the dialog opens and are not overwritten while it is
open. Under the parts, a line for the reply (a refusal in the error colour, a reservation in the caution colour, a plain
confirmation not shown; a page's own "Not sent: ..." for a field that is not a number) and a line for the warnings, each
keeping its room when empty. Information icons explain the modulation, the modulating signals, the band and the units.
The dialog opens beside its box, or clear of the page's other open dialogs, as the filter editor (Section 25.5).

**The preview** triggers on a row's own modulator, listed as "Source 3, AM modulator's phase" or "Source 3, FM
modulator's phase" (Section 8.10), and shows spans of up to 10 s (Section 8.1).

### 42.5 Checks

`engine/diagnostics/mod_checks` (run by `build.ps1 -RunChecks` and `build.sh`, at $f_s$ = 65536 Hz with 1 Hz bins): AM
and the suppressed carrier by a sine; PM and FM by a sine against $J_n(\beta)$ to $2 \times 10^{-9}$; AM by the shapes
by the series and by the kernel; FM by the shapes frame by frame against the closed form, and the kernel's integral
against Simpson's rule; AM on white noise as the product; continuity through changes; the corrected integrator and FM
and PM by another row; the command's parsing, the loops and the rows' order; a wave in PM from its harmonics; AM by an
input through the pass block; the modulators' references through the command queue; FM of a sawtooth from its harmonics
without an alias; AM by a square whose edges fall on frames; AM of a square played from its harmonics
(framework_plan.md, Section 129): each modulator's top line, the stated band kept for the amplitude part alone, AM by
the own sine line by line with nothing else above $-140$ dBc, AM by the own square (by the series and by the kernel) and
by another row with a stated band without a line off the products' grid, and no room made without a stated band.
`gateway/checks/genmod_check`: the parts read and refused, the checks of a setting, loops, code 88's arguments and
packing, the bands on a wave's row and the stated band, the band rule's highest line against the plan's Table 229, on a
wave's row and with a stated band, and the message through `gw_handle` with the state's `band_hz`. `preview_check`: code
77 asked with `{3, row, part}`, a trace on a modulator's reference, the fallback's notes, the settings' ranges, the
spans above a second and the history (Section 8.10). `gen_check`: the state's two new fields.
`frontend/checks/generator_page_check.js`: the boxes, the dialog's fields (the Band field among them), units and
messages, the replies and warnings, the trigger on a modulator and the spans; `generator_render_check.py`: the layout,
the boxes and the dialog in a headless Edge; `notes/framework/scripts_archive/splitter/splitter_check.py`: the Generator
page's separator.

`frontend/checks/genmod_live_check.py` plays the modulation through an interface's loops and reads it back
(framework_plan.md, Section 105). It starts its own engine on the interface in exclusive mode (`--device`, E2x2 by
default, at `--rate`, 48 kHz) and a gateway on its own port (`--port`, 8794), sets the tones and the modulation over
`POST /api/v1/message`, and reads the engine's output and input rings through `scm_client`. Its twelve cases are AM, AM
with the carrier suppressed, PM and FM by the row's own sine, AM by its own square, AM and FM by another row, AM by an
input, the band rule's warning, a loop refused and the modulation switched off. Each compares the output ring with the
closed form at the output index within $10^{-7}$ FS, a digital loop's input (`--carrier-loop`, 3) with the output within
two steps of 24 bits, the input's lines with the theory within $10^{-6}$ FS, and, through an analog loop
(`--analog-loop`, 1; 0 for none), each line over the carrier's within $10^{-3}$; the gateway's state must hold each
setting in the engine with its warning and highest line. `--modulator-loop` (4) names a second digital loop for the
modulating row and the input case, and `--save FILE` writes the lines measured.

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
  `_magma_data`, `_inferno_data`, `_cividis_data`, `_plasma_data`, `_turbo_data`). https://github.com/matplotlib/matplotlib
- [U9] Microsoft, "Segoe Fluent Icons font" (the icon table with ChromeMinimize, ChromeMaximize, ChromeRestore
  and ChromeClose; the font comes with Windows 11, and Segoe MDL2 Assets is still available).
  https://learn.microsoft.com/en-us/windows/apps/design/style/segoe-fluent-icons-font
- [L1] Zurich Instruments, MFLI User Manual, "Saving and Loading Data": the plots' Save CSV icon, the History
  sub-tab (the last 100 measurements, Save All, Save Sel, loading HDF5 back), autosave, the file formats.
  https://docs.zhinst.com/mfli_user_manual/functional_description/saving_data.html
- [L2] Zurich Instruments, MFIA User Manual, "File Manager Tab": a directory tree, the files of a folder and the
  content of one, with New Folder, Rename, Delete, Copy, Cut, Paste, Upload and Download.
  https://docs.zhinst.com/mfia_user_manual/functional_description/file_manager.html
- [U10] Microsoft, WinUI (microsoft-ui-xaml), `controls/dev/CommonStyles/HyperlinkButton_themeresources.xaml`, at
  commit `43873f24f230a3825ce324b708fd7f32acdfd5ea` (MIT licence): in the `Light` dictionary, `HyperlinkButtonForeground`
  is `AccentTextFillColorPrimaryBrush` (line 20).
  https://github.com/microsoft/microsoft-ui-xaml/blob/43873f24f230a3825ce324b708fd7f32acdfd5ea/controls/dev/CommonStyles/HyperlinkButton_themeresources.xaml
- [U11] Microsoft, Selawik 1.01: the release's `selawk.woff2`, `selawksb.woff2` and `selawkb.woff2`
  (`Selawik_Release.zip`, tag 1.01, published 2015-12-08), shipped unchanged, and `LICENSE.txt` at commit
  `89362e84731d1f5777fa078fd4d5ebbd339e4378`: SIL Open Font License 1.1, copyright 2015 Microsoft Corporation, with
  Reserved Font Name Selawik.
  https://github.com/microsoft/Selawik/releases/tag/1.01
  https://github.com/microsoft/Selawik/blob/89362e84731d1f5777fa078fd4d5ebbd339e4378/LICENSE.txt
- [U12] Microsoft, Fluent UI System Icons: `assets/Info/SVG/ic_fluent_info_16_regular.svg` and the files of the same
  style of `Speaker Mute`, `Speaker 2`, `Mic`, `Line Horizontal 1`, `Square`, `Square Multiple`, `Dismiss` and
  `Settings`, and `LICENSE` (MIT, copyright 2020 Microsoft Corporation), at commit
  `e4d15eae757a9b04c9b22186c0b1806f7a7134cc` (the repository has no releases).
  https://github.com/microsoft/fluentui-system-icons/tree/e4d15eae757a9b04c9b22186c0b1806f7a7134cc/assets
- [U13] A. Mikhailov, "Turbo Colormap Look-up Table", `turbo_colormap.c` (gist created 15 August 2019; "Copyright 2019
  Google LLC.", "SPDX-License-Identifier: Apache-2.0"; `turbo_srgb_floats`, 256 sRGB entries), and "Turbo, An Improved
  Rainbow Colormap for Visualization", Google Research blog, 20 August 2019.
  https://gist.github.com/mikhailov-work/6a308c20e494d9e0ccc29036b28faa7a
- [X1] E. Rubiola, F. Vernotte, "The cross-spectrum experimental method", arXiv:1003.0113v1 (2010): Section 3
  (Eqs. (10) and (11)), Section 3.1 (5 dB per tenfold averaging), Section 3.2 (the hardware limit set by correlated
  noise), Section 6.2.1 (the magnitude estimator for uncorrelated noise), Section 6.6 (the real part with negative
  values replaced by 0+, p. 21). https://arxiv.org/abs/1003.0113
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
- [H1] WHATWG, Fetch Standard, Living Standard, last updated 17 December 2026: §2.2.2 "Headers" (a `Content-Type`
  is a CORS-safelisted request-header only as `application/x-www-form-urlencoded`, `multipart/form-data` or
  `text/plain`); §3.3.3 "HTTP responses" (`Access-Control-Allow-Origin`, `-Methods`, `-Headers`, `-Expose-Headers`; a
  preflight's answer has an ok status such as 200 or 204); §3.3.5 "CORS protocol and credentials" (`*` serves requests
  without credentials); §4.8 "CORS-preflight fetch". https://fetch.spec.whatwg.org/ (read 18 December 2026)
- [H2] W3C, Secure Contexts, Editor's Draft of 10 November 2023, §3.1 "Is origin potentially trustworthy?"
  (127.0.0.0/8 and ::1/128 are potentially trustworthy; no rule makes a private network address so).
  https://w3c.github.io/webappsec-secure-contexts/ (read 18 December 2026)
- [H3] W3C, Mixed Content Level 2, First Public Working Draft of 14 October 2020, §4.4 "Should fetching request be
  blocked as mixed content?". https://w3c.github.io/webappsec-mixed-content/level2.html (read 18 December 2026)
- [H4] Chrome for Developers, blog post on Local Network Access, 9 June 2025, updated 29 September 2025 (the
  permission prompt for a public site's requests to the local network or the loopback, launching in Chrome 142; such
  requests to a private address given as a number exempt from mixed-content checks).
  https://developer.chrome.com/blog/local-network-access (read 18 December 2026)
- [H5] WHATWG, HTML Living Standard, Section 9.5, "Broadcasting to other browsing contexts" (`BroadcastChannel`;
  the steps of `postMessage(message)`: a message reaches every `BroadcastChannel` object of the same storage key, that
  is of the same origin, and the same channel name). Last updated 18 December 2026.
  https://html.spec.whatwg.org/multipage/web-messaging.html#broadcasting-to-other-browsing-contexts (read 19 December
  2026)
