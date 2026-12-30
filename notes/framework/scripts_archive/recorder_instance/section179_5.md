### 179.5 The recorder takes --instance, and each gateway lists its own instance's recorders

The user asked that the fault of 179.4 be fixed at once, before the next build, with the option taken on Android too,
where it goes unused because the app always runs instance 1. Commit b6c84813 makes it so.

- **The recorder.** `--instance K`, from 1 to 100 as the engine and the gateway take it, sets the instance before the
  recorder attaches, so that `engine_link.cpp` opens the directory of instance K. A value that is not a whole number,
  or one outside 1 to 100, ends the recorder with exit code 2 and an error in argparse's form, as its other options
  do. Its help names the option in each system's terms. On Android the option is taken and never given.
- **The gateway starts its recorders on its own instance.** Both of `record.cpp`'s command lines, Windows' and the
  POSIX one (which on Android goes to the app's recorder service), add `--instance K` from instance 2 on. Instance 1
  passes nothing, so its command line is as before.
- **Each gateway lists its own instance's recorders.** The recorders' status files (`PID.json`) share one folder,
  `soundcard-recorder`, which every gateway reads to list the recordings that run, so with two instances each page
  would have listed both instances' recorders. The recorder now writes `instance` into its status (`NAME.status.json`
  and `PID.json`), and the gateway lists only the statuses of its own instance, taking one without the field, from a
  recorder older than this change, as instance 1. The folder stays one for all instances, rather than a subfolder
  for each as Section 148 gave the lock-in history and the Meters log: on Linux `recorder --stop PID` sends its
  signal only to a process whose `PID.json` is in that folder (`rec_stop_event_set` in `record_files.cpp`), so a
  recorder of instance 2 kept in a subfolder would no longer take a stop from the command line.
- **The documents.** `interfaces.md`, Sections 15.5 and 15.6 (the command lines and the status's fields), and
  `recording_guide.md`'s Table 1 name the option.
- **Checked on Linux.** The package of 2025+b6c84813, the commit as built, was built on the Linux test computer with
  no compiler warnings and unpacked without being installed (`instance_run.sh`). The recorder refused
  `--instance 0` and `--instance x` with exit code 2. With no engine running, instance 1 and instance 2 each said
  "no engine: no engine directory". An engine of instance 2 was then started with device names that match none, so
  that it ran without streams and opened no card (its directory `/scm-<uid>-engine-2`). The recorder with
  `--instance 2` found that engine and said "the engine has no input stream", while the recorder without the option
  still found no engine; the engine then stopped on SIGINT with exit code 0. The gateway's two changes, the
  `--instance` it passes and the list it filters, were read in the code and not run.
- **Checked on Android and Windows.** The Android programs and libraries compiled with no compiler warnings
  (`build_android.sh`). On Windows, `recorder_main.cpp` and `record.cpp` passed MSVC's syntax check (`cl /Zs /W4`)
  with no error and no warning.
