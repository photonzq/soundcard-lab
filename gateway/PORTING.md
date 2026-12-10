# Porting the Python gateway to the compiled gateway

The compiled gateway (`gateway/`) replaces `frontend/gateway.py` and the services of `frontend/scm_client`, so that a
small machine can run the program without Python (`notes/framework/framework_plan.md`, Section 36). It must behave as
the Python gateway does: the same page messages in, the same state message and the same binary messages out, the same
commands to the engine with the same arguments, in the same order. The pages (`frontend/web`) do not change. This note
states the rules each part follows.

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
- Numerical code is checked against the Python code: a script in `gateway/tools/` writes reference values from the
  Python functions into a JSON file under `gateway/checks/data/`, and the check reads it. Python runs only on the
  desktop computer; the gateway never needs it.
- Message handling is checked by calling `gw_handle(kind, &msg)` with a stand-in engine where needed, and by comparing
  the resulting state fields or the commands sent with what the Python code sends.
- Do not start the engine. The live checks against the engine are run separately.

## Recorder

The build produces `recorder.exe` beside `gateway.exe`. Keep them together when launching the gateway. The Files page
starts the recorder as its own process. The same executable starts, stops and exports recordings from a terminal.

```text
recorder --streams input,output --seconds 10 --pre 2
recorder --stop PID
recorder --export NAME_input.json --format auto
```

The recorder writes the same float32 files, block records, status files and sidecars as the Python recorder. The
gateway discovers both kinds of recorder through the same status folder and named stop events. The Files page serves
raw downloads, ZIP64 archives, WAV or RF64, and HDF5 when enabled.

The default build enables HDF5 exports when CMake finds the native HDF5 C library. With a shared HDF5 library, make
its runtime DLLs available to the gateway. `GATEWAY_HDF5=OFF` disables HDF5 exports. Raw, WAV and RF64 remain available.

Set `GATEWAY_HDF5_STATIC=ON` to link the static C library for recording and snapshot exports. Point `HDF5_ROOT` at the
install prefix of a static HDF5 build, or set `HDF5_DIR` to the directory containing its `hdf5-config.cmake`. Configure
the upstream HDF5 source with `BUILD_STATIC_LIBS=ON` and `BUILD_SHARED_LIBS=OFF`, then build and install it. Static
mode stops at configure time if the selected package lacks the static C target. SZIP is not used
(`HDF5_ENABLE_SZIP_SUPPORT=OFF`).

HDF5 needs zlib. A recording's HDF5 file is uncompressed, but a snapshot's HDF5 file uses the deflate filter at
level 4, as the Python gateway's `compression="gzip", compression_opts=4` does (`files_data.cpp`). An HDF5 built with
`HDF5_ENABLE_Z_LIB_SUPPORT=OFF` therefore cannot write the snapshots as the Python gateway does, and the configure step
warns about it. HDF5 links an external zlib through the target `ZLIB::ZLIB`, and its installed package does not look
zlib up for the program that links the static library, so the gateway's build finds zlib itself. With
`GATEWAY_ZLIB_STATIC=ON` it accepts only a static zlib (CMake's `ZLIB_USE_STATIC_LIBS`: `zlibstatic.lib`, `libz.a`),
so that the program needs no zlib DLL either. To build both statically:

1. Build zlib from its source as a static library and install it, or use an installed static zlib.
2. Configure HDF5 with `BUILD_STATIC_LIBS=ON`, `BUILD_SHARED_LIBS=OFF`, `HDF5_ENABLE_Z_LIB_SUPPORT=ON`,
   `HDF5_USE_ZLIB_STATIC=ON` and `ZLIB_ROOT` at that zlib, then build and install it. HDF5 can instead build its own
   zlib (`HDF5_ALLOW_EXTERNAL_SUPPORT=TGZ` or `GIT`), which its package then supplies; the gateway takes that as it is.
3. Configure the gateway with `GATEWAY_HDF5_STATIC=ON`, `GATEWAY_ZLIB_STATIC=ON`, `HDF5_ROOT` at the HDF5 install
   and `ZLIB_ROOT` at the same zlib.

`GATEWAY_ZLIB_STATIC` applies with `GATEWAY_HDF5_STATIC=ON` only; a shared HDF5 library brings its own zlib. The static
build has not been tried yet.

`recorder_check` uses a synthetic shared-memory engine that produces only zeros and refuses to take over a
directory mapping held by another engine.

## Style

- The engine's style (`notes/framework/framework_plan.md`, Section 11): plain structures and free functions, no
  inheritance, no virtual functions, no templates of our own, no exceptions; from the standard library what removes
  real work (`std::vector`, `std::string`, `std::thread`, `std::mutex`, `std::function` for tasks).
- Comments say what the code does and why, citing the interface note's sections as the Python code does. Keep the
  Python code's explanations where they still hold.
- Text in comments and messages contains no tool names, no personal names and no local paths.
