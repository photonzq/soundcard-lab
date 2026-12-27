### 159.49 The merge of android-port into main as made: three builds with their checks, the APK's libraries scanned, and both branches moved

The user chose L2 and asked to run the builds and to perform the merge. `merge_prepare.py` made the merge commit
7c3429e4, with main's tip 852d97f5 as its first parent and android-port's tip 9631a1e9 as its second, holding the three
resolutions of Section 159.48, and on top of it the commit of L2, 8e009a39. Each build took an export of 8e009a39 into
folders of its own, so that no checkout's build folders and none of the user's builds changed.

On Windows (`merge_windows_check.ps1`: `build.ps1 -Asio on -RunChecks` with MSVC and the static libraries of
`%USERPROFILE%\soundcard-deps`) the release build with ASIO compiled with one warning, and all 11 engine diagnostics,
all 44 gateway check programs and all 33 page checks passed. The warning is main's own, from before the merge: C4456 at
`gateway/checks/queue_check.cpp:425`, where an inner `int16_t q` hides the function's `SendQueue q` (line 339) since
038f1605 (Section 162); GCC does not warn of it. Nothing the merge brings in warns.

On Linux (`merge_build_run.sh` on the Linux test computer: `build.sh --run-checks` with GCC 13.3 and the computer's
static libraries) the release build compiled with no warning, and all 11 engine diagnostics, all 44 gateway check
programs and all 33 page checks passed, in 5 min 31 s.

On Android (the same script: `build_android.sh --checks` with the NDK r30 and a copy of an HDF5 for the phone, then
`android/build_apk.sh --debuggable`) the programs, their libraries and the check programs compiled with no warning, in
3 min 11 s, and each of them needs only Android's own libraries (libc, libm, libdl and libandroid, with libaaudio for
the engine and libz for the gateway and the recorder). The APK is 28 474 513 bytes, version src-042d17a96cb3e445 (the
export's source stamp). Its licences folder holds the index, README.txt and twelve texts, HDF5's two and PFFFT's among
them and neither zlib's nor any of ASIO, and the APK has no ASIO file. A key of its own signed it, since the scratch
HOME had none, so it does not install over the app on the test phone.

`seccomp_scan.py` read the APK's four libraries against bionic's two blocklists for apps: in none of them does an
imported function make a forbidden call, and the calls through `syscall()` are `rt_sigprocmask` (in libunwind) and
`gettid` (in `__cxa_guard_acquire`), both allowed.

This section's commit stands on 8e009a39 and adds only notes and scripts. android-port moved to it in its worktree by a
fast-forward, while the two other sessions working there had committed everything and paused. main moved to it in the
Drive checkout by `merge_move_main.py`, whose dry run on 8e009a39 found 228 paths that the merge changes against main,
49 to replace and 179 to add, none of them edited in the checkout since main, so no three-way merge was needed. From
here on main holds the Android port, and android-port goes on from the same commit.
