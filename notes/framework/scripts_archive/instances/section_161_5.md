### 161.4 The user's choices: the engine's lock, and Ctrl+C caught first

The user chose case A, with the exit code 3 that Section 161.3 names, and case D1, so that every start of an engine
claims its instance and every stop of an engine ends it in order; the package check's cases 7 and 8 stay as they are.

### 161.5 The engine's lock and the early Ctrl+C as built, and what the checks showed

- **The lock** (`engine/src/platform.h`, `platform_posix.cpp`, `platform_win.cpp`). `plat_lock_take` takes a lock by
  name and keeps it until the process ends; it tries five times within 100 ms, since a launcher's test holds the lock
  for a moment, and answers 1 (taken), 0 (held by another process) or −1 (failed). On Linux the lock is the file
  `/dev/shm/<name>`, opened by `shm_open`, which sets close-on-exec, and locked with `flock` and `LOCK_EX | LOCK_NB`;
  the holder writes its process number into it. On Windows it is a named mutex taken by `WaitForSingleObject` with a
  timeout of 0, a mutex that an engine abandoned when it ended counting as free [W23, W25], and the holder makes the
  event `<name>-<pid>`. `plat_lock_held` takes the lock and lets go of it at once, answering whether another process
  held it, and `plat_lock_taken_by` reads the holder's mark. `engine_dir_claim`, `engine_dir_claimed` and
  `engine_dir_claimed_by` (`engine/src/engine_dir.cpp`) apply them under the instance's lock name, the directory's
  with `-lock` added.
- **The engine** (`engine/apps/engine_main.cpp`) calls `plat_init` right after its options and its instance, before the
  FFT wisdom (case D1), and then takes its instance's lock (case A). With the lock held by another engine it prints
  `instance K is in use by another engine (its lock is held); this engine stops (exit code 3)` and ends with code 3; a
  lock that cannot be made is reported, and the engine goes on without it. A stop that comes during the FFT wisdom ends
  the engine right after it, with `stopped`, before it has made anything; a later stop ends the run loop at once, and
  the engine then stops as it always does.
- **The launcher** (`launcher/launcher.cpp`) passes over an instance whose lock is held while its directory names no
  live engine, an engine still starting, as it passes over one that another launcher started (Section 148.7). After it
  has started its engine it waits for that engine's mark, at most 10 s, and only then starts the gateway; an engine that
  ends with code 3 makes it pick again, up to `--port-tries` times, and an engine that ends otherwise in its start ends
  the launcher with its code, no gateway started. Section 161.2 had the launcher stop its gateway and start both again.
  On Windows, though, the launcher stops its programs through the console's Ctrl+C, which reaches every program of the
  console and the launcher itself, so it cannot stop the gateway alone; the gateway therefore starts only once the
  engine holds the lock, and nothing has to be stopped.
- **interfaces.md**, Section 3: the lock beside the directory, its form on each system, and exit code 3.

The lock files stay in `/dev/shm` after their engines end, unlocked and holding the last holder's number, as Section
161.2 foresaw. The checks ran on an export of main 14a648a6 with the change applied
(`scripts_archive/instances/edit_instance_lock.py`), on both systems:

- **Windows.** The package, built in a folder of its own (`scripts_archive/instances/build_package_private.cmd`), has
  no compiler warning. `platform_checks`, built in the same folder (`build_target_private.cmd`), passes, its six new
  checks included: the lock free before anyone takes it, taken, marked with its holder and no other, then held against
  a second taker and the launcher's test from another thread. `package_check_windows.py` passes all 129 checks on a
  port of its own. In case 8, both ports held, the engine printed `stopped` and the launcher ended 0.6 s after its
  start; in case 9 the second copy served instance 2; in the new case 11 a second engine on instance 1 ended with code
  3 and said that its instance was in use, while the first ran on.
- **Linux**, on the test computer with nothing else running there (`scripts_archive/instances/linux_lock_run.sh`).
  `build.sh --run-checks` in a scratch home has no compiler warning and passes every check, `platform_checks` with its
  new ones among them. The package has no compiler warning, and `package_check_linux.py` passes all 150 checks on a
  port of its own: case 7's engine printed `stopped`, case 8's second copy served instance 2, and in the new case 13 a
  second engine on instance 1 ended with code 3 while the directory went on naming the first.

No check starts two launchers in the same instant, which the lock answers with exit code 3 and a new pick; case 8 now
holds however the first copy's Page line and its engine's entry fall, since the second launcher finds instance 1's lock
taken at the first engine's first step.
