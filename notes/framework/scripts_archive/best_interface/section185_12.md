### 185.12 Remembering a pick needs a file on the host, as the gateway keeps one for the calibration: three ways

The user asked whether remembering the last pick (185.9, C5) is possible at all, since the choice is made at start,
before any page connects, and no setting seems to be saved on the host; or whether presets could serve. The order at
start confirms the first part. The launcher starts the engine, waits until the engine has claimed its instance, then
starts the gateway, and only then opens the page (`launcher/launcher.cpp`). The engine opens the devices as it starts,
so a pick made in the Settings dialog can matter at the next start only if a file on the host keeps it. Nothing that
the engine or the launcher reads at start does so today.

The gateway does keep one such setting. Its data folder is `soundcard-recordings` in the home folder, unless a page
moves it for the session (`record_folder` in `gateway/src/record.cpp`, `recorder_default_dir` in
`gateway/src/record_files.cpp`). The folder holds `calibration/current.txt`, which names the calibration in force and
which the gateway reads at every start (`load_current_file`, `gateway/src/calibration.cpp`; Sections 29.9 and 29.10).
The presets are files in the same folder, `presets/<name>.json` (`presets_dir`, `gateway/src/preset.cpp`), and a
preset's step "Audio interface" reopens a device with its mode, rate and buffer when the preset is loaded, and says
when the device is not there (Section 86). No preset is loaded at start today.

Three ways follow, as cases for C5; none is chosen here.

- *M1, nothing remembered.* The rating chooses at every start, and a pick in the Settings dialog lasts until the
  engine stops. Nothing is built for C5.
- *M2, the last pick kept beside the calibration's file.* When the user picks a device, mode or rate in the Settings
  dialog, the gateway writes them to a small file in its data folder. At the next start the gateway reads that file
  once it has attached to the engine. Where the remembered device is present, the gateway reopens it, as a preset's
  step "Audio interface" does; where it is absent, the rating's choice stays. Only the gateway changes. The cost is a
  second opening a moment after start whenever the remembered device differs from the rating's choice. A variant
  avoids that second opening: the launcher reads the same file and passes the engine a preferred device, which the
  engine opens if it is present and otherwise ranks. That needs a new engine option, since a device named with
  `--capture-device` or `--render-device` that is absent leaves the engine without that stream
  (`engine/apps/engine_main.cpp`; Section 62), and the launcher knows only the data folder's default place.
- *M3, a preset loaded at start.* The user marks one preset to be loaded at every start, and its name is kept in a
  small file beside the presets, as `current.txt` keeps the calibration's. At start the gateway loads that preset, and
  its step "Audio interface" reopens the device, mode, rate and buffer, with whatever else the preset holds, such as a
  longer transform for the spectrum (185.11). The preset machinery and its report are reused, the user chooses what is
  kept rather than the last click deciding it, and the second opening is the same as in M2.
