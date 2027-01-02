### 185.18 The checks used the user's data folder; every check now keeps a folder of its own

Preparing the end-to-end tests on the E2x2 found that the live checks start the real gateway with the user's data
folder, `soundcard-recordings` in the home folder: `frontend/checks/gateway_cmd.py` gave the gateway no folder of its
own, and the gateway had no option for one. Since 185.14 and 185.17 that folder holds the interface picked last
(`settings/last_interface.json`) and the active channels (`settings/active_channels.json`), which the gateway reads at
start. A check's gateway would therefore have reopened the user's last interface and taken the user's active channels,
and it would have overwritten both files whenever a check changed a device or the active channels. The user called
this dangerous and asked for the fix.

Looking further, the full check run of the same evening had written into that folder itself. `meters_check`, a
gateway check program, starts the Meters log without a data folder of its own, and a log started in a folder deletes
the segments of an earlier run there (`remove_leftovers` in `gateway/src/meters_log.cpp`). After the run the user's
`meters_log` held one segment of 24 bytes, written at 00:01:29, inside the run's time (23:56:19 to 00:02:36). By the
log's design a closed gateway's segments are removed when the next run first uses the log, and Save CSV reads only the
running gateway's log, so nothing that the program could still give was lost. The user had no valuable data there, and
asked for care in future tests.

The fix keeps every check's files apart from the user's:

- *The gateway's option `--data-dir DIR`* (`gateway/src/main.cpp`; `recorder_set_default_dir` in
  `gateway/src/record_files.cpp`) names the data folder, a full path, made if missing, in place of
  `soundcard-recordings` in the home folder, and is applied before anything reads the folder. The recordings follow
  it, since the gateway hands the recorder its folder (`--dir=` in `gateway/src/record.cpp`). A relative path is
  refused (`frontend/checks/options_check.py`).
- *Every live check* gets a temporary data folder for its process from `gateway_command()` (`gateway_data_dir()` in
  `frontend/checks/gateway_cmd.py`), shared by the gateways that one check starts, so that what a check saves survives
  a restart of its gateway, and removed when the process ends. `files_live_check.py` compares that folder before and
  after its run instead of the user's, and `mdns_live_check.py` and `zoom_route_live_check.py`, which start the gateway
  themselves, pass it too.
- *Every gateway check program* links `gateway/checks/check_data_dir.cpp` (`gateway/CMakeLists.txt`), which sets a
  temporary data folder before `main` runs and removes it at the end. A check that names a folder of its own, as
  `files_check` and `main_check` do with the Files page's `record` message, still takes that one. A program that ends
  without its destructors, as the eight copies of itself that `crash_report_check` crashes on purpose do, or with a
  file still open, as `meters_check` did, leaves its folder, named `scm-check-data-<process>-<time>`; each check
  program removes, as it starts, the folders of that name whose process no longer runs.
- *The package checks* give the launcher a home folder of their own (`launcher_env` in
  `packaging/package_check_windows.py` and `packaging/package_check_linux.py`: `USERPROFILE` on Windows; `HOME` on
  Linux, with `XDG_CACHE_HOME` kept so that the engine's cache stays where it was), since the launcher passes no data
  folder to the gateway.

What stays as it was: `start.ps1`, `start.sh` and the launcher use the user's folder, as the user's own starts do. The
archived scripts in `scripts_archive` that start a gateway from `gateway_exe()` are historical and left alone; those
that use `gateway_command()` take the new folder too. A gateway built before the option refuses it and ends at once,
so a check run against an older build (`SCM_GATEWAY_BIN`) stops instead of touching the user's folder.
`gateway/README.md`, `frontend/README.md` and `interfaces.md` (Section 8.2, the data folder) say the same.

The checks. Before any test the user's data folder was recorded: the names, sizes and times of its 25 entries, not
their contents. `options_check.py` passed with its two new cases, a relative folder refused and a full path taken, and
`files_live_check.py` passed with its gateway and recorder in a temporary folder, which was gone afterwards.
`build.ps1 -RunChecks` then passed in full twice with the change, with 0 compiler warnings. The first run left nine
check folders in the temporary folder, eight from `crash_report_check`'s crashing copies and one from `meters_check`;
the second, with the removal of stale folders, removed those nine and left none. After every run the user's data
folder held the same 19 files with the same sizes and times. The package checks did not run, since no package was
built; the live suite on the E2x2's loop follows.
