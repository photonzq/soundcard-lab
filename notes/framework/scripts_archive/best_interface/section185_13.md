### 185.13 The user's choice for remembering: the last pick kept in the gateway's data folder

The user chose way M2 of 185.12 (185.9, C5): the last pick is kept. How it would work, with the details that the
choice leaves to the build stated as proposals:

- *What is kept, and when.* When the user picks a device, mode, rate or buffer for either direction in the Settings
  dialog, the gateway writes the pick to a small file in its data folder, beside `calibration/current.txt`. It keeps
  what a preset's step "Audio interface" keeps: for each direction the device's name and identifier, with its mode,
  rate and buffer (Section 86). A preset loaded by hand reopens devices too, but it does not write the file: the file
  holds the Settings dialog's last pick, and a preset remains a memory of its own.
- *At the next start.* The engine opens the interface the rating ranks first, at its highest common rate (185.11).
  Once the gateway has attached, it reads the file. Where the kept device is present, the gateway reopens it with the
  kept mode, rate and buffer, as the preset's step does, matching the identifier first and the name after it. Where
  it is absent, the rating's choice stays, and the Settings dialog's line says which interface is open and that the
  kept one was not found. The cost is the second opening of 185.12, a moment after start, whenever the kept device
  differs from the rating's choice.
- *What the command line names wins.* When the engine was started with `--capture-device`, `--render-device`,
  `--asio` or `--rate`, that choice stays (185.6), and the gateway does not reopen the kept pick. The gateway learns
  from the engine whether its devices came from the rating or from the command line (185.8, item 6).
- *Not taken.* The variant of 185.12 in which the launcher passes the engine a preferred device, which would avoid the
  second opening at the cost of a new engine option.

Still open: Android, and a start in shared mode (185.9, C6). Nothing is built yet.
