### 185.17 The user's choice K3, as built: the active channels kept on the host, and what the program keeps there

The user chose case K3 of 185.16: the gateway keeps its whole table of active channels on the host. The user then
asked that the documents say clearly which settings the program keeps on the computer, and how to remove them when
uninstalling or reinstalling.

**The table on the host** (`gateway/src/correlation.cpp`). At each change of the table, whether a page's or a preset's,
the gateway writes the whole table to `settings/active_channels.json` in its data folder, and it takes that file when it
starts. A file that is not a table is refused with a console line, and the next change replaces it. The pages are
unchanged: a browser sends the table it kept only while the gateway holds none (`keepActive` in
`frontend/web/settings.js`), which is now only at the first start without the file, and it then keeps the gateway's
table. The selection therefore survives a restart without a page, is the same in every browser, and the kept device of
185.13 finds its own channels by name. The rule of the kept forms (Section 86.14) no longer applies to this one form.
The Settings dialog's note on the active channels says so in one more line.

**Only the program keeps these files.** The check programs run the gateway's own code, and `correlation_check` and
`preset_check` change the table as pages do, so a file written at each change would have written the data folder's
file, with the checks' devices, whenever they ran, and read it at their start. Keeping the table is therefore off
until the gateway's program turns it on (`correlation_keep_table(true)` in `gateway/src/main.cpp`, beside
`files_lockin_disk_enable` and `meters_log_enable`, which do the same for the lock-in history and the Meters log). The
interface picked last of 185.13 is guarded the same way now (`preset_pick_enable(true)`): before, a check whose
stand-in engine answered a reopening would have written its pick into the data folder. The data folder on this
computer holds only the file that the user's own copy wrote at 21:47, so no check had. `correlation_check` points the
table at a file of its own (`correlation_set_table_file_for_check`) and checks, in 8 new checks: no file while keeping
is off; with keeping on and no file, the table held stays; a change written; the file taken at a start that holds no
table, with the device's list from it; a file that is no table refused; the table put back for the checks after them.

**What the program keeps on the computer**, as `packaging/README-windows.txt` and `README-linux.txt` now give it under
"What the program keeps on this computer" and "Uninstalling or reinstalling". These two files go into the packages, and
the manual's Chapter 1 is to carry the same (`notes/manual/manual_outline.md`).

- The data folder, `soundcard-recordings` in the home folder: the recordings, the presets, the calibrations with
  `calibration/current.txt`, the snapshots, the impedance sets, the lock-in history, the Meters log, and
  `settings/last_interface.json` and `settings/active_channels.json`.
- On Windows `%LOCALAPPDATA%\soundcard-engine`, with the FFT's `fftw-wisdom.txt` and the engine's `sysfx_journal.txt`
  (`sysfx_journal-K.txt` for instance K), and `%LOCALAPPDATA%\soundcard-recorder`, the recorder's status files while it
  records. On Linux `~/.cache/soundcard-engine/fftw-wisdom.txt`, the recorder's status files in
  `$XDG_RUNTIME_DIR/soundcard-recorder` or `~/.local/state/soundcard-recorder`, and while the programs run their shared
  memory in `/dev/shm`, of which each engine's empty lock file stays until a restart.
- The firewall rule Windows adds for `gateway.exe` when it is let through; on Linux the menu entry of
  `install-desktop-entry.sh` and any port the user opened in a firewall.
- In each browser, the pages' own settings.
- Crash dumps, on Windows, only in a folder named by `SCM_CRASH_DUMP`.
- Not a file, but kept by the system: the engine sets an input's digital gain to 0 dB when it opens the input, and
  gains set in the pages stay in the system's mixer (Windows' input level, the card's mixer or PipeWire's volume on
  Linux). Stopping or removing the program does not change these back.

To update or reinstall, the new package is unpacked and started, and these files are used again; deleting the data
folder's `settings` first starts from the defaults and keeps the recordings, presets and calibrations. To uninstall,
the program's folder is deleted, and to remove what it kept, the folders above and the firewall rule or menu entry,
after a Shut down, so that the engine puts back a Windows audio setting it changed.

**Checks.** On Windows `build.ps1 -RunChecks` compiled with 0 warnings. `correlation_check` passed its 110 checks (8
new), and `preset_check`, `remote_check`, `settings_check`, `info_icons_check` and the other page checks passed. Three
check programs failed because two copies of the program were running on the computer, started by the user at 21:40 and
21:47, while the checks ran: `engine_link_check` and `rec_trigger_check`, which say that no engine may run, and
`recorder_check` ("CreateFileMapping (name already exists)"). The recorder's status folder stayed empty, no recorder
ran, and the only file that changed in the data folder was the Meters log, which only the user's gateway writes. These
three passed in the runs of 185.14 before the copies were started. On the Linux test computer (GCC 13.3), beside the
user's copy there, `build.sh --checks` compiled everything fresh in a scratch home with 0 warnings, and
`correlation_check` (110 checks), `device_rank_check` and `layout_check.py` (324 comparisons) passed.
