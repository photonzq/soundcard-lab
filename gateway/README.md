# Gateway

The gateway (`gateway/`) is the program between the engine and the pages (`frontend/web`). It serves the pages over
HTTP, sets the engine's processing with commands, reads the engine's mappings and sends the pages their state and
results over a WebSocket. Its recorder, `recorder`, writes recordings as a process of its own. Both are compiled, so the
program runs without Python (`notes/framework/framework_plan.md`, Section 36; the messages and mappings are in
`notes/framework/interfaces.md`). How to build everything from a clean computer, and which checks need no sound card,
is in `BUILDING.md` at the repository's root.

The gateway was ported from an earlier Python gateway and replaced it (framework_plan.md, Sections 36.8 and 36.9). The
note of that port, with the table of where each Python module went, is archived in
`notes/framework/scripts_archive/gateway_port/PORTING.md`.

## Building

On Windows, from a "Developer PowerShell for VS" window in this folder; the presets build with Ninja into
`%LOCALAPPDATA%\soundcard-gateway-build\<preset>` (`msvc-release`, `msvc-debug`):

```powershell
cmake --preset msvc-release
cmake --build --preset msvc-release
```

On Linux, the presets `linux-release` and `linux-debug` build into `~/soundcard-gateway-build/<preset>`
(`engine/README.md`, "Setting up a Linux machine", lists the packages):

```bash
cmake --preset linux-release && cmake --build --preset linux-release
```

The build gives `gateway`, `recorder` beside it, and the check programs. HDF5 exports are built when CMake finds the
HDF5 C library (see "HDF5 exports" below); without it the gateway builds and runs, with raw, WAV and RF64 exports only.

## Starting

```text
gateway [--local-only | --host 0.0.0.0] [--ipv6] [--port 8765] [--port-tries 16] [--instance 1] [--fps 30]
        [--persist-rate 10] [--series-age 2] [--tcp-unsent 131072] [--web DIR] [--data-dir DIR]
        [--fftw-wisdom FILE|off]
```

- `--host`: the address the gateway listens on, `0.0.0.0` by default: every network interface, so other computers and
  phones open the page at this computer's network address, which the gateway prints at start
  (`notes/framework/interfaces.md`, Section 8.9). The gateway asks for no password, so every device on those networks
  can open the pages and control the instrument. `--host` also takes an IPv6 address, with or without brackets: `::`
  is every interface on IPv6 and IPv4, and any other IPv6 address is listened on over IPv6 alone.
- `--local-only`: the same as `--host 127.0.0.1`, the page on this computer only. Reach such a gateway from another
  computer through an SSH tunnel (`ssh -L 8765:127.0.0.1:8765 <user>@<machine>`, then open `http://127.0.0.1:8765/`).
  On Windows, the first start of a gateway at a new path makes the firewall ask whether to let it through.
- `--ipv6`: IPv6 as well as IPv4. Without it, or an IPv6 address in `--host`, the gateway listens on IPv4 alone. On
  every interface one socket takes both families; with `--local-only` the gateway listens on `::1` beside
  `127.0.0.1`. With one IPv4 address other than 127.0.0.1 it is refused: give that interface's IPv6 address with
  `--host` instead. On every interface the gateway then also prints this computer's global and unique-local IPv6
  addresses.
- `--port`: the HTTP and WebSocket port, 8765 by default, or the first free one after it (`--port-tries`).
- `--port-tries`: the ports tried from `--port`, 16 by default, 1 to 100 (`notes/framework/framework_plan.md`,
  Section 148). A port that another program holds moves the gateway on to the next, and it prints which ports it
  passed over and the one it took; any other refusal, such as an address this computer does not have, ends it at once.
  With every port of the range taken it ends with exit code 1 and names the range. 1 keeps one port: that one or none.
- `--instance`: the instance of the program this gateway serves, 1 by default, 1 to 100: the engine whose directory
  is `Local\scm-engine-K` (`/scm-<uid>-engine-K` on Linux) from instance 2 on, and the subfolders `K` of the data
  folder's `lockin_history` and `meters_log` (interfaces.md, Section 3). The launcher sets it for every copy of the
  program started while another runs.
- `--fps`: the rate at which traces are sent to the pages: the gateway's passes per second, each sending the newest
  scope trace, spectrum and persistence picture that came since the pass before. An infinite rate is refused (its pass
  period of 0 would make the loop spin); 0, a negative rate or text that is not a number takes 30.
- `--persist-rate`: the scope's persistence pictures per second at most, 0.5 to 100, 10 by default (the engine makes
  them; interfaces.md, Section 24.3). A page gets at most one picture per pass, so a rate above `--fps` sends no more
  pictures than `--fps` does.
- `--series-age`: the seconds a time series (the spectrogram's rows, the lock-in stream, the meters) may wait for a
  page, 2 by default, 0 for no limit, at most 3600. One that has waited longer is dropped and the page is told, so that
  a page on a slow link (a WAN, a VPN) sees gaps instead of a growing delay; on a LAN a pause of the link shorter than
  this loses nothing (`notes/framework/interfaces.md`, Section 8.11).
- `--tcp-unsent`: the bytes a page's connection may hold unsent in the operating system's send buffer, 131072 (128
  KiB) by default, 0 for the system's own, at most 16777216. Without a cap Linux lets a slow page's socket take
  megabytes, which the gateway counts as sent, so that neither the age limit nor the budget can act: measured, 2.5 MB
  waiting there for a page that read at 0.5 Mbit/s, 40 s of delay. With the cap a slow page's backlog stays in the
  gateway's queue. It is TCP_NOTSENT_LOWAT on Linux and macOS, which leaves the bytes in flight free, so a fast link
  is not slowed; on Windows it sets the send buffer's size instead (CivetWeb's option `tcp_notsent_lowat`, below).
- `--web`: the folder of the pages. Without it the gateway takes `web/` beside the program, then `web/` one folder up
  (the package's layout), then the source tree's `frontend/web` when the build was configured with
  `GATEWAY_SOURCE_WEB=ON` (the default for development builds).
- `--data-dir`: the data folder, a full path, made if missing, in place of `soundcard-recordings` in the user's home
  folder (`%USERPROFILE%` on Windows, `HOME` elsewhere): the recordings, presets, calibrations, snapshots, the lock-in
  history and the Meters log, and the settings the gateway keeps there (`settings/last_interface.json`, the interface
  picked last, and `settings/active_channels.json`, the active channels). The checks start every gateway with a
  temporary folder of their own (`frontend/checks/gateway_cmd.py`), so that no check reads or overwrites the user's
  files (`notes/framework/framework_plan.md`, Section 185.18); a relative path is refused.
- `--fftw-wisdom`: in a gateway built with FFTW (`GATEWAY_FFTW`, below), the file of measured FFT plans for the
  spectrogram and the spectrum, which the launcher fills before the engine starts and the gateway only reads (the
  engine's: `fftw-wisdom.txt` in `soundcard-engine` under `%LOCALAPPDATA%` on Windows, under `~/.cache` (or the folder
  that `XDG_CACHE_HOME` names) on Linux, by default). The gateway never measures a plan while it runs: a length the file
  lacks is planned by FFTW's estimate, at once and 1.17 to 1.36 times slower to run, and the gateway says so on its console
  (`notes/framework/framework_plan.md`, Section 98); `off` estimates every plan.

At start the gateway prints its FFT (`FFT: FFTW 3.3.10 (sse2-avx2-avx2_128), reused plans from the wisdom, wisdom in
...`,
or `FFT: pocketfft`) and how it sends the persistence pictures (with zlib-ng: zero-run coding, then deflate at level
1; interfaces.md, Section 24.5).

The gateway attaches to the engine that runs on the computer; start the engine first, or use `start.ps1` at the
repository's root (Windows) or the package's launcher, which start and stop both.

## The structure

- `src/gw.h`, `src/gw_core.cpp`: the core (the engine connection, the main loop, the state message, the dispatch of
  page messages, the routes). The core calls the parts through the functions declared in `src/modules.h`.
- One file per part (`src/main_page.cpp`, `src/generator.cpp`, `src/input_controls.cpp`, ...), named in `modules.h`. A
  part keeps its state in file-static variables or in the store, and adds its own fields to the state message in its
  `*_state` function. A part may add files of its own with its prefix (for example `processing.cpp` and `measure.cpp`
  for the main page's numerical code) and may declare functions other parts use in its own header.
- `src/engine_link.h`: the engine's mappings, through the engine's own headers (`engine/src`): commands, the state
  record, events, stream mappings, the results mapping, the device list.
- `src/json.h`: settings and messages. `src/defaults.h`: the default state.
- `src/server.h`: pages, views and messages to pages; routes of services (`server_route`, registered in the part's
  `*_init`).

## The lock

One lock, `G->mu`, serialises the gateway: every function a part implements runs with it held. It is released only
where the code waits:

- `gw_cmd(code, target, {args}, {iargs}, text, timeout)` sends a command to the engine and waits for it with the lock
  released. After it returns anything may have changed: read the state again rather than keep pointers into it.
- `gw_sleep(s)` waits with the lock released.
- `gw_spawn(fn)` runs fn on a thread of its own with the lock held.

Never block while holding the lock on anything else (no file reads of unbounded size, no network waits); the server's
sends to pages (`send_all`, `send_view`, `send_page`) never block.

## Settings and the state message

- Settings are objects of the store: `store_default("scope", "scope")` at start copies the default state's field, and
  `store_obj(&G->store, "scope")` finds it again. Never keep a `yyjson_mut_val*` of the store across `gw_cmd`,
  `gw_sleep` or the end of a function: the store is compacted once a minute.
- Read with `jnum`, `jint`, `jbool`, `jstr`; write with `jset_*` (the store's document is `G->store.doc`).
- The state message is built in a fresh document; copy store objects into it with `jcopy`.
- Page messages arrive as `Msg` (read-only): `mhas`, `mnum`, `mbool`, `mstr`, `mstr_in`, `mget`. `m->page` is the
  page's number; keep page numbers, never pointers.
- JSON null is written with `jset_null` or `jset_num_or_null`.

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

Numerical code is plain loops over `std::vector<double>` or `std::vector<float>`; the engine's `fft.h` (FFTW in a build
with `GATEWAY_FFTW`, pocketfft otherwise) is the FFT, and the pages get float32. The replacements of library routines that framework_plan.md Section 36.2 lists
(filter design, root finding, bounded least squares, polynomial roots) are plain functions with headers of their own,
so that other parts can use them.

## Files page

The gateway serves `/files` and every trace at `/api/trace/{key}.csv` (scope, spectrum, measurements, the output
preview's scope and spectrum, the FRA result, impulse and gated response, the lock-in snapshot and stream, the meters,
the impedance), with physical units added when a calibration is loaded (`calexport.cpp`). Time traces export the
original samples, including when the plot uses min/max pairs. Each download copies values and settings under the lock,
then formats and sends the CSV after releasing it. Snapshots (`files.cpp`, `files_data.cpp`) write their folders,
`settings.json` and CSV files under the data folder; `POST /api/snapshot` serves the pages' Snapshot buttons. The data
folder's recordings and snapshots are listed at `/api/files` and downloaded singly or as zips; other files in the data
folder are not served.

## Checks

- `checks/<part>_check.cpp` builds into a program that links all of the gateway but `main.cpp` (CMake globs the
  folder). It prints one line per check: `ok` or `FAIL`, the name, the value, the reference, the error and the
  tolerance, and at the end the number that failed; it exits 1 if any failed. No assertion framework. The programs find
  their data through the source folder compiled into them, so they run from any folder, and none needs the engine or a
  sound card (`recorder_check` uses a synthetic shared-memory engine of its own).
- Numerical code and message handling are checked against reference values in `checks/data/`. They were first written
  from the earlier Python implementation (the scripts that wrote them are archived in
  `notes/framework/scripts_archive/gateway_port/reference_tools/`) and are maintained with the gateway: a deliberate
  change of its behaviour updates the reference data in the same change, by hand or with a script archived with it,
  and the commit says why. The data is never kept unchanged at the cost of a wanted change.
- Message handling is checked by calling `gw_handle(kind, &msg)` with a stand-in engine where needed
  (`gw_set_command_hook`), comparing the resulting state fields or the commands sent with the reference.
- The live checks against a running engine are separate (`frontend/README.md`, "Checks"; `tools/live_suite.py`).

## Recorder

The build produces `recorder` beside `gateway`; keep them together. The Files page starts the recorder as its own
process, and the same program starts, stops and exports recordings from a terminal:

```text
recorder --streams input,output --seconds 10 --pre 2
recorder --stop PID
recorder --export NAME_input.json --format auto
```

The recorder writes the float32 files, block records, status files and sidecars of `interfaces.md`, Section 15.5; the
gateway finds a running recorder through the status folder and stops it through its named stop event. The Files page
serves raw downloads, ZIP64 archives, WAV or RF64, and HDF5 when it is built. `recorder/recording_guide.md` explains how
to make, read and line up recordings.

## HDF5 exports

The default build enables HDF5 exports when CMake finds the native HDF5 C library. With a shared HDF5 library, make its
runtime libraries available to the gateway. `GATEWAY_HDF5=OFF` disables HDF5 exports; raw, WAV and RF64 remain.

Set `GATEWAY_HDF5_STATIC=ON` to link the static C library. Point `HDF5_ROOT` at the install prefix of a static HDF5
build, or set `HDF5_DIR` to the folder holding its `hdf5-config.cmake`. Static mode stops at configure time if the
selected package lacks the static C target. SZIP is not used (`HDF5_ENABLE_SZIP_SUPPORT=OFF`).

Snapshot exports use HDF5's deflate filter at level 4; recording exports use uncompressed samples. When the HDF5
package depends on an external `ZLIB::ZLIB` target, the gateway finds that dependency itself; `GATEWAY_ZLIB_STATIC=ON`
makes that search prefer static library names such as `zlibstatic.lib` and `libz.a`. Use separate build folders when
switching linkage, so that CMake searches for both libraries again. To build both libraries statically:

1. Build zlib from its source as a static library and install it, or use an installed static zlib.
2. Configure HDF5 with `BUILD_STATIC_LIBS=ON`, `BUILD_SHARED_LIBS=OFF`, `HDF5_ENABLE_Z_LIB_SUPPORT=ON`,
   `HDF5_USE_ZLIB_STATIC=ON`, `ZLIB_USE_STATIC_LIBS=ON` and `ZLIB_ROOT` at that zlib, then build and install it. HDF5
   can instead build its own zlib (`HDF5_ALLOW_EXTERNAL_SUPPORT=TGZ` or `GIT`), which its package then supplies.
3. Configure the gateway with `GATEWAY_HDF5_STATIC=ON`, `GATEWAY_ZLIB_STATIC=ON`, `HDF5_ROOT` at the HDF5 install and
   `ZLIB_ROOT` at the same zlib.

`GATEWAY_ZLIB_STATIC` applies when the gateway links static HDF5; a shared HDF5 library brings its own zlib. The package
scripts (`packaging/build_deps_windows.cmd`, `packaging/build_deps_linux.sh`) do these steps.

## CivetWeb

`third_party/civetweb` is CivetWeb 1.16 (MIT licence, its `LICENSE.md` beside it) with two local changes. The first is
the option `tcp_notsent_lowat`, which `accept_new_connection` in `civetweb.c` sets on every accepted connection, after
`tcp_nodelay` (a block marked "Local change of the sound-card gateway", the option's line in `config_options` and its
entry in the enum before it). A number of bytes above 0 sets TCP_NOTSENT_LOWAT where the system has it (Linux, macOS)
and the send buffer's size (SO_SNDBUF) elsewhere (Windows); no value or 0 leaves the system's own. The gateway passes
`--tcp-unsent` to it. The second leaves CivetWeb's `run_as_user` out of the Android build: `set_uid_option` and its
call in `mg_start` (each guard marked "Local change of the sound-card gateway") would call `setgid`, `setgroups` and
`setuid`, whose system calls Android's seccomp filter forbids to apps (notes/framework/framework_plan.md, Section
159.27); the gateway never sets `run_as_user`, and an app cannot change its user. A newer CivetWeb needs both changes
made again. CivetWeb is built with `USE_IPV6`, which builds in its IPv6 listening; the gateway uses it only when asked
(`--ipv6`, or an IPv6 address in `--host`; `src/listen_address.h` writes CivetWeb's `listening_ports` from the two
options).

CivetWeb is also built without access to files, `NO_FILES` and `NO_FILESYSTEMS`
(`notes/framework/framework_plan.md`, Section 168). That leaves out its mapping of addresses to a document root with
WebDAV, its authentication by password files (with MD5), its directory listings, its log files and `mg_send_file`,
none of which the gateway used. The gateway sends its files itself: the pages with `http_send_file` and the data
folder's downloads with `http_send_download` (`src/server.cpp`), which streams a file and answers one byte range
(206, 416), `If-Range` and `HEAD`. Without a file system civetweb.c asks for its error and access-log functions from
outside (`MG_EXTERNAL_FUNCTION_mg_cry_internal_impl`, `MG_EXTERNAL_FUNCTION_log_access`): `civetweb_local/` holds
CivetWeb's own two functions without their log files, so that its error messages still reach the gateway's
`log_message` callback. These are files beside CivetWeb, which civetweb.c includes by name, not changes to it.
The functions that remain but that nothing calls, such as `mg_md5`, are left out of the programs by the linker:
MSVC's `/Gy` with the release link's `/OPT:REF`, and on Linux and Android `-ffunction-sections -fdata-sections`
with `--gc-sections`, which `CMakeLists.txt` adds for CivetWeb.

## Style

- The engine's style (`notes/framework/framework_plan.md`, Section 11): plain structures and free functions, no
  inheritance, no virtual functions, no templates of our own, no exceptions; from the standard library what removes
  real work (`std::vector`, `std::string`, `std::thread`, `std::mutex`, `std::function` for tasks).
- Comments say what the code does and why, citing the interface note's sections.
- Text in comments and messages contains no tool names, no personal names and no local paths.
