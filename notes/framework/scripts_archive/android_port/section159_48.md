### 159.48 Merging android-port into main: three conflicts, one Android break the merge does not show, and what must run before main moves

The user asked to prepare the merge of this branch into main and to find what must be brought in line first. A trial
merge that touches no checkout (`git merge-tree --write-tree`, which writes only objects;
`scripts_archive/android_port/merge_probe.py` repeats every step of this section) gives the state at main 852d97f5 and
android-port 3ac21ad2. Since the fork point ff17eec9 (plan Section 155.12) main has 84 commits and the branch 83; main
changed 293 files, the branch 230, and 29 of them on both sides. Git merges 26 of those 29 by itself, and three
conflict.

The first conflict is in `engine/apps/engine_main.cpp`. Main moved `plat_init` ahead of the FFT wisdom and took the
instance's lock right after it (Section 161, cases A and D1), and so deleted it from its old place; the branch had put
the hub that hands the regions' descriptors to the gateway and the recorder right after `plat_init` at that old place
(Section 159.17). The proposed resolution keeps main's order and puts the hub's block where the conflict stands, after
the check for a stop during the FFT wisdom and before the engine makes its first region (`host_create_control`), which
is all that Section 159.17 asks of the hub:

```cpp
#if defined(__ANDROID__)
    // The hub that hands the shared regions' descriptors to the gateway and the recorder (shm.h; framework_plan.md,
    // Section 159.17): started before the engine creates its first region, stopped on every way out of this function.
    if (!shm_serve_start(err, sizeof(err))) {
        std::printf("%s\n", err);
        plat_done();
        return 1;
    }
    struct HubStop {
        ~HubStop() { shm_serve_stop(); }
    } hub_stop;
#endif
```

It leaves out the branch's own `char err[256]` and its call of `plat_init`, which main now makes earlier, and on a
failure it calls `plat_done()`, as main's other ways out after `plat_init` do.

The second conflict is in `engine/diagnostics/platform_checks.cpp`, where main added `check_instance_lock();` and the
branch `check_hub();` (Android only) at the same line of `main`. The resolution keeps both, the lock's check as the
choice below makes it.

The third is `packaging/web_licenses.cmake`, which both sides added: an add/add conflict, since the fork point had no
such file. Main's copy (blob 43955af3) is byte for byte the branch's at 8a94e2aa; the branch then had it write the
pages' README.txt for each build (336bf330, 9634675a), keeping the seven arguments and adding an optional eighth and
ninth, and the merged top `CMakeLists.txt` calls it with seven. The resolution takes the branch's copy.

Main's instance lock does not build for Android, and the trial merge cannot show it. On Linux, `plat_lock_take`,
`plat_lock_held` and `plat_lock_taken_by` (`engine/src/platform_posix.cpp`) open their lock file with `shm_open` in
/dev/shm, and the lock's diagnostic removes its file with `shm_unlink`. The NDK's bionic has neither: its
`bits/posix_limits.h` (NDK r30, line 71) sets `_POSIX_SHARED_MEMORY_OBJECTS` to `__BIONIC_POSIX_FEATURE_MISSING`, with
the comment that mmap and munmap are implemented but shm_open and shm_unlink are not, and no other header of its
sysroot declares them. That is why the branch's regions are ASharedMemory regions (Sections 159.9 and 159.10). The
Android engine compiles `platform_posix.cpp` and `engine_dir.cpp` (`engine/CMakeLists.txt`), so the merged tree stops
at the compiler. Main's other new code passes: its only other new system call is `flock`, which the app seccomp filter
allows, and it uses no part of the C++ library that the NDK's libc++ lacks. The engine's process ends after every run
(`ProgramService` calls `Process.killProcess` once the program's entry function has returned), so a lock held until the
process ends is let go on Android as on Linux. There are two ways to bring it in line:

- L1, a lock file on Android. Under `__ANDROID__` the three functions open `$TMPDIR` followed by the lock's name with
  `open(..., O_RDWR | O_CREAT | O_CLOEXEC, 0600)` instead of `shm_open`. TMPDIR is the app's temporary folder, which
  `AppFiles.environment()` gives every program, and /data/local/tmp under adb's shell, which is also the fallback. A new
  `plat_lock_remove` removes the diagnostic's file on every system (`shm_unlink` on Linux, `unlink` on Android, nothing
  on Windows). `flock`, `ftruncate`, `pwrite` and `pread` are allowed to apps. A second engine of the app stops at the
  lock with exit code 3, as on Linux. One started from adb's shell while the app's engine runs uses another folder and
  another user, so it stops at the hub instead, whose name in the abstract namespace is taken (EADDRINUSE, "another
  engine holds it", exit code 1). The diagnostics run on the phone as they do on Linux.
- L2, no lock on Android. The three functions report the lock taken, not held, and taken by no process, and
  `check_instance_lock` stays out of the Android diagnostics. Every second engine stops at the hub with exit code 1,
  since the hub has one name for every instance (Section 159.17), so the lock would add nothing there.

L1 keeps the one POSIX path and the lock's diagnostics on the phone; L2 needs no file and no new platform function. The
user chooses.

The other 26 files changed on both sides merge by themselves, and nothing among them clashes. The branch's only new
command code is 101, and main added none while it widened the command record (layout version 3, 320 bytes, replies of
63 characters). The gateway's files changed on both sides touch different functions: on main the theme's route and the
normalized copy of a recording, on the branch the platform in the state, the low-latency flag, the recorder's children
on Android and the files' times without `clock_cast`. All 33 Node page checks pass on the merged pages. The merged plan
keeps its numbers (highest Eq. 566, Table 390, Figure 491, none missing, twice or out of reading order), has no heading
or reference label defined twice, and its [AD] list runs from [AD1] to [AD62] without a gap; `interfaces.md` has no
heading twice; the archive's index has one row twice, `frontend_edits/sum_strip_symbols.py`, which stood twice at the
fork point already. Section 110.22 stands identically on both sides and merges as one.

No compiler has seen the merged tree yet. Before main moves, the Windows build with ASIO and its checks
(`build.ps1 -Asio on -RunChecks`) compile the branch's changes with MSVC for the first time, among them the MSVC branch
of `gateway/src/file_time.h`, the low-latency status word and command 101. The Linux build and its checks run on the
Linux test computer (`build.sh --run-checks`). The Android build with its checks and the APK (`build_android.sh
--checks`, `build_apk.sh`) follow, then the scan of its libraries for blocked calls and a trial on the test phone. The
packages come last (`build_package_windows.cmd`, `build_package_linux.sh`), since their licences folder and the ASIO
logo differ by build.

The merge commit takes main's tip as its first parent and the branch's as its second, so that main's history reads as
main's, and holds the three resolutions; the Android lock follows as a commit on top of it. It is made without a
checkout, from the trial merge's tree with the three resolved files through a private index, as this section's own
commit was. android-port then moves to it in its worktree, which changes some 290 files under the two other sessions
that work there, so they commit their work and pause until it has moved. main moves to the same commit by fast-forward
in the Drive checkout, by the procedure of `scripts_archive/auto_refinement/merge_into_main.py`: update-ref guarded by
the old value, the changed files written into the working tree, and another session's uncommitted edit of such a file
kept by a three-way merge. After main moves, the Windows build in the user's folder is refreshed, and both branches go
to GitHub at the user's word.
