# The gateway, ported from the Python gateway

*Archived. This is the note of the gateway's port from the Python gateway, kept as it was when the port ended. The gateway as it is now is described in `gateway/README.md`, and building and checking in `BUILDING.md` at the repository's root.*

The gateway (`gateway/`) is the program between the engine and the pages (`frontend/web`), compiled so that a small
machine can run the program without Python (`notes/framework/framework_plan.md`, Section 36). It was ported from the
Python gateway, `frontend/gateway.py` and the services of `frontend/scm_client`, with one rule: it behaves as the
Python gateway did, with the same page messages in, the same state message and binary messages out, and the same
commands to the engine with the same arguments, in the same order. Once both had passed the end-to-end test
(framework_plan.md, Section 36.8) the Python gateway was retired (Section 36.9); its code is in the repository's history
up to commit `eed46f5`, and the table below names where each of its modules went. This note states the rules each part
follows.

## Building

The presets of `CMakePresets.json` build into `%LOCALAPPDATA%\soundcard-gateway-build\<preset>` (`msvc-release`,
`msvc-debug`), as the engine's build into `soundcard-engine-build`, from a "Developer PowerShell for VS" window in this
folder:

```powershell
cmake --preset msvc-release
cmake --build --preset msvc-release
```

The build gives `gateway.exe`, `recorder.exe` beside it, and the check programs. `start.ps1` in the repository's root
starts the engine and the gateway from these folders (`frontend/README.md`, "Building and starting").

On Linux the presets `linux-release` and `linux-debug` build `gateway`, `recorder` and the check programs into
`~/soundcard-gateway-build/<preset>` (`engine/README.md`, "The gateway on Linux"; framework_plan.md, Section 37.4).

## Where the Python modules went

*The retired Python gateway's modules and the files of `gateway/src` that port them.*

| Python | C++ |
|---|---|
| `frontend/gateway.py` (server, state, dispatch, polling, Stop) | `gw.h`, `gw_core.cpp`, `server.*`, `main.cpp`, `engine_link.*`, `defaults.*`, `state_defaults.inc`, `modules.h`, `wiring.cpp`, `json.*` |
| `layout`, `engine`, `reader`, `results`, `shm`, `atomics` | the engine's headers, through `engine_link.*` |
| `processing`, `measure` (the main page) | `main_page.*`, `processing.*`, `measure.*` |
| `monitor` (the output preview) | `preview.*` |
| tone and sources (in `gateway.py`) | `generator.*` |
| `genfilter` | `genfilter.*`, `genfilter_design.*` |
| `input_filter` | `input_filter.*`, `filter_design.*` |
| `meters` | `meters.*` |
| `lockin`, `delta` | `lockin.*`, `delta.*`, `delta_est.*` |
| `fra` | `fra.*`, `fra_calc.*` |
| `sweeper` | `sweeper.*`, `sweep_calc.*` |
| `impedance`, `impedanceweb` | `impedance.*`, `impedance_calc.*` |
| `calibration`, `calibrationweb` | `calibration_calc.*`, `lsq_trf.*`, `calibration.*` |
| `calexport` | `calexport.*` |
| `filesweb`, `datafiles` | `files.*`, `files_data.*` |
| `recordings` | `record.*`, `record_web.*`, `record_files.*`, `record_zip.*`, `record_hdf5.*` |
| `frontend/recorder` (`core`, `record`, `export`) | `recorder/recorder_main.cpp`, `recorder/recorder_core.*` |

`frontend/scm_client` keeps the modules the checks use (`frontend/README.md`): the engine access and the reference
computations.

## The structure

- `src/gw.h`, `src/gw_core.cpp`: the core (the engine connection, the main loop, the state message, the dispatch of
  page messages, the routes). The core calls the parts through the functions declared in `src/modules.h`.
- One file per part (`src/main_page.cpp`, `src/generator.cpp`, ...), named in `modules.h`. A part keeps its state in
  file-static variables or in the store, and adds its own fields to the state message in its `*_state` function. A
  part may add files of its own with its prefix (for example `processing.cpp` and `measure.cpp` for the main page's
  numerical code, with headers) and may declare functions other parts use in its own header.
- `src/engine_link.h`: the engine's mappings, through the engine's own headers (`engine/src`): commands, the state
  record, events, stream mappings, the results mapping, the device list.
- `src/json.h`: settings and messages. `src/defaults.h`: the Python gateway's default state.
- `src/server.h`: pages, views and messages to pages; routes of services (`server_route`, registered in the part's
  `*_init`).

## The lock

`G->mu` plays the part of the Python gateway's event loop. Every function a part implements runs with it held. Where
the Python code awaits, the C++ code releases the lock, and only there:

- `gw_cmd(code, target, {args}, {iargs}, text, timeout)` sends a command and waits for it with the lock released
  (Python's `await self._cmd(...)`). After it returns, anything may have changed (as after an await): read the state
  again rather than keep pointers into it.
- `gw_sleep(s)` for `await asyncio.sleep(s)`.
- `gw_spawn(fn)` for `self._spawn(coro)`: fn runs on a thread of its own with the lock held.
- A blocking engine command in Python that ran through `run_in_executor` with its own timeout becomes `gw_cmd` with
  that timeout.

Never block while holding the lock on anything but these (no file reads of unbounded size, no network waits); the
server's sends to pages (`send_all`, `send_view`, `send_page`) never block.

## Settings and the state message

- A Python dictionary of settings becomes an object of the store: `store_default("scope", "scope")` at start copies
  the default state's field, and `store_obj(&G->store, "scope")` finds it again. Never keep a `yyjson_mut_val*` of the
  store across `gw_cmd`, `gw_sleep` or the end of a function: the store is compacted once a minute.
- Read with `jnum`, `jint`, `jbool`, `jstr`; write with `jset_*` (the store's document is `G->store.doc`).
- The state message is built in a fresh document; copy store objects into it with `jcopy`. Fields that only the
  engine fills, and computed fields, are added as the Python code adds them.
- Page messages arrive as `Msg` (read-only): `mhas`, `mnum` (Python's `_num`), `mbool`, `mstr`, `mstr_in`, `mget`.
  `m->page` is the page's number (Python's `m["_socket"]`); keep page numbers, never pointers.
- A Python `None` in JSON is null (`jset_null`, `jset_num_or_null`).

## Messages to pages

- Binary messages: `bin_header(kind, channels, points, flags, x0, dx)` then `bin_append_*`, sent with
  `gw_send_frame(view, data)` (cached for a page that starts showing the view) or `send_view` / `send_page`.
- Text messages: `json_text(doc, obj)` sent with `send_all`, `send_view` or `send_page`.

## Replies by origin

A reply to a page's request is shown only on that page; a reply the gateway makes on its own is shown on every page that
shows its panel (`interfaces.md`, Section 8.3). The gateway's side is `src/reply.h`:

- The server tells each page connection its number first, `{"type": "page", "id": N}`: `ws_ready` (`server.cpp`) queues
  it before the page joins the pages, so that no state message or trace sent meanwhile can come before it.
- The origin, the page whose request the running code answers, belongs to the thread (`gw_origin()`): `handle`
  (`gw_core.cpp`) sets it for a page's message, and a message the gateway makes itself while it handles one (page 0)
  keeps the request's; `gw_spawn` gives a task the origin of the code that spawned it; `GwOrigin` sets it for the code
  that continues a run a page started (the impedance service's sweep, `g_pending_page`; a recording's exports,
  `Job::page`). The main loop and the engine's own events have none, so their replies have no tag; an HTTP route runs
  with `kGwRouteOrigin` (`route_dispatch`, `server.cpp`), a tag that names no page, since the route's own answer carries
  its reply. Since the origin belongs to the thread, a request that waits in `gw_cmd` keeps its own, and the threads
  that run meanwhile keep theirs.
- A reply a part keeps in a variable is a `GwReply`: assigning text tags it with the origin, the same text again
  included, and empty text has no tag. The part's `*_state` writes it with `jset_reply(d, obj, key, reply, path)`,
  where path is the field's place in the state message (`sources.2.message`).
- A reply kept in the store (the scope's, the spectrum's and the persistence's, the lock-in's, the offset's) is tagged
  where it is stored, with `gw_reply_tag(path, text)`.
- The core adds the state's field `replies` last (`gw_replies_state`): every tagged path whose text in the message is
  the text tagged and not empty, so that a reply replaced since by one stored without a tag loses the old tag.
- A reply in a message of its own (`fra_reply`, `sweep_reply`, `generator_rows_reply`, `genfilter_view`, the input
  filter's preview, the impedance service's `impedance_result` to `hello`) goes to `m->page` alone with `send_page`;
  page 0, a request no page sent, goes to no page.
- `checks/replies_check.cpp` checks the page message through the server on a loopback port, the tags through
  `gw_handle`, and the direct replies through two connections.

## Numerical code

- numpy and scipy become plain loops over `std::vector<double>` or `std::vector<float>`; the engine's `fft.h`
  (pocketfft) is the FFT. Keep the Python code's float types where they matter (the pages get float32).
- Write the replacements of scipy that Section 36.2 lists (filter design, `brentq`, bounded least squares, polynomial
  roots) as plain functions with a header of their own, so that other parts can use them.

## Files page

The compiled gateway serves `/files` and every trace of the Python gateway's Files page at `/api/trace/{key}.csv`
(scope, spectrum, measurements, the output preview's scope and spectrum, the FRA result, impulse and gated response,
the lock-in snapshot and stream, the meters, the impedance), with physical units added when a calibration is loaded
(`calexport.cpp`). Time traces export the original samples, including when the plot uses min/max pairs. Each download
copies values and settings under the gateway lock, then formats and sends the CSV after releasing it. Snapshots
(`files.cpp`, `files_data.cpp`) keep the same history and write the same folders, `settings.json` and CSV files under
the data folder; `POST /api/snapshot` serves the pages' Snapshot buttons. The data folder's recordings and snapshots are
listed at `/api/files` and downloaded singly or as zips; other files in the data folder are not served (no page links
them).

## Checks

- `checks/<part>_check.cpp` builds into a program that links all of the gateway but `main.cpp` (CMake globs the
  folder). It prints one line per check: `ok` or `FAIL`, the name, the value, the reference, the error and the
  tolerance, and at the end the number that failed; it exits 1 if any failed. No assertion framework.
- Numerical code is checked against values the Python code wrote: scripts ran the Python functions and wrote reference
  values into JSON files under `gateway/checks/data/`, which the checks read. With the Python gateway retired, the
  scripts that needed it are archived in `notes/framework/scripts_archive/gateway_port/reference_tools/` and their data
  is frozen. A deliberate change of the gateway's behaviour changes the reference data with it, by hand or through a
  check of its own, and says why in the commit. `tools/calibration_reference.py` and `tools/eqfit_reference.py`, which
  use only the check library's `calibration`, still run. The gateway never needs Python.
- Message handling is checked by calling `gw_handle(kind, &msg)` with a stand-in engine where needed, and by comparing
  the resulting state fields or the commands sent with what the Python code sent (the frozen data).
- Do not start the engine. The live checks against the engine are run separately.

## Recorder

The build produces `recorder.exe` beside `gateway.exe`. Keep them together when launching the gateway. The Files page
starts the recorder as its own process. The same executable starts, stops and exports recordings from a terminal.

```text
recorder --streams input,output --seconds 10 --pre 2
recorder --stop PID
recorder --export NAME_input.json --format auto
```

The recorder writes the float32 files, block records, status files and sidecars of `interfaces.md`, Section 15.5,
as the retired Python recorder did; the gateway finds a running recorder through the status folder and stops it
through its named stop event. The Files page serves raw downloads, ZIP64 archives, WAV or RF64, and HDF5 when enabled.
`recorder/recording_guide.md` explains how to make, read and line up recordings.

The default build enables HDF5 exports when CMake finds the native HDF5 C library. With a shared HDF5 library, make
its runtime DLLs available to the gateway. `GATEWAY_HDF5=OFF` disables HDF5 exports. Raw, WAV and RF64 remain available.

Set `GATEWAY_HDF5_STATIC=ON` to link the static C library for recording and snapshot exports. Point `HDF5_ROOT` at the
install prefix of a static HDF5 build, or set `HDF5_DIR` to the directory containing its `hdf5-config.cmake`. Configure
the upstream HDF5 source with `BUILD_STATIC_LIBS=ON` and `BUILD_SHARED_LIBS=OFF`, then build and install it. Static
mode stops at configure time if the selected package lacks the static C target. SZIP is not used
(`HDF5_ENABLE_SZIP_SUPPORT=OFF`).

Snapshot exports require HDF5's deflate filter at level 4, matching the Python gateway. Recording exports use
uncompressed samples. When the HDF5 package depends on an external `ZLIB::ZLIB` target, the gateway can find that
dependency itself. `GATEWAY_ZLIB_STATIC=ON` makes that search prefer static library names such as `zlibstatic.lib` and
`libz.a`. Use separate build directories when switching linkage so that CMake searches for both libraries again.

Build both libraries statically with these options.

1. Build zlib from its source as a static library and install it, or use an installed static zlib.
2. Configure HDF5 with `BUILD_STATIC_LIBS=ON`, `BUILD_SHARED_LIBS=OFF`, `HDF5_ENABLE_Z_LIB_SUPPORT=ON`,
   `HDF5_USE_ZLIB_STATIC=ON`, `ZLIB_USE_STATIC_LIBS=ON` and `ZLIB_ROOT` at that zlib, then build and install it.
   HDF5 can instead build its own
   zlib (`HDF5_ALLOW_EXTERNAL_SUPPORT=TGZ` or `GIT`), which its package then supplies; the gateway takes that as it is.
3. Configure the gateway with `GATEWAY_HDF5_STATIC=ON`, `GATEWAY_ZLIB_STATIC=ON`, `HDF5_ROOT` at the HDF5 install
   and `ZLIB_ROOT` at the same zlib.

`GATEWAY_ZLIB_STATIC` applies when the gateway links static HDF5. A shared HDF5 library brings its own zlib.

`recorder_check` uses a synthetic shared-memory engine that produces only zeros and refuses to take over a
directory mapping held by another engine.

## Style

- The engine's style (`notes/framework/framework_plan.md`, Section 11): plain structures and free functions, no
  inheritance, no virtual functions, no templates of our own, no exceptions; from the standard library what removes
  real work (`std::vector`, `std::string`, `std::thread`, `std::mutex`, `std::function` for tasks).
- Comments say what the code does and why, citing the interface note's sections as the Python code does. Keep the
  Python code's explanations where they still hold.
- Text in comments and messages contains no tool names, no personal names and no local paths.
