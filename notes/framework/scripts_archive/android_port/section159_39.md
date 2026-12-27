### 159.39 The APK carries the licences in its pages, the main page's Output panel shows the output's volume on every platform where the system gives it, and the scan for forbidden calls reads bionic's functions and the raw calls' numbers

Three smaller changes followed the device selector: the licences that the user decided every package carries, now in
the app's pages too; the output's volume on the main page, which the user asked for once the app read it on Android;
and a sharper scan of the app's libraries for the calls that Android forbids to apps, after the user asked why the
libraries still carried forbidden names.

**The licences in the APK.** The user decided that every package carries the licence texts unchanged in a licenses
folder of the pages, which the Settings dialog links (Section 166.8; `packaging/web_licenses.cmake`, brought to this
branch with the link at f8acea5b). The app is built without CMake's install, so `build_apk.sh` now runs that file as a
CMake script into the pages it packs, after copying them and before aapt2 links the APK, with PFFFT's text among the
others, since the Android presets build with PFFFT (Section 159.36). `send_own_paths_linux.py` exports, beside the
build's paths, `packaging`, `licenses` and `LICENSE`, which the script reads. Built from HEAD on the Linux test
computer, the APK's pages hold the 11 texts, each byte for byte its source, and the folder's `index.html`; the
gateway serves the folder at `/static/licenses/` as it serves every file of the pages.

**The output's volume on the main page.** The user asked that the main page's Output panel show the output's volume,
which the app reads on Android (Section 159.31), and chose, of two choices, to show it on every platform where the
system gives it, with the level in dB and the slider's position. The panel holds it on a line of its own under the
stream's line (`#out-volume` in a `.msg-line`, whose height stays as the text changes, the whole text in its title),
with an info icon that says where the volume comes from: on Windows the output device's volume
(`IAudioEndpointVolume`, `wasapi_stream.cpp`), on Linux the ALSA mixer's playback control, Master else PCM
(`alsa_stream.cpp`), and on Android the media volume that the app reports. The words follow the calibration page's
(`volumeText` in `app.js`): "Volume: -12.30 dB, slider at 60 %.", "Volume: slider at 0, muted." for a level below
-120 dB, "Volume: slider at 25 %." where the system gives no level in dB, and "Volume: not readable." where it gives
no volume. `page_logic_check.js` passes, with six new checks of those lines and of the empty line without an output
stream. The rendered check of the page (`page_render_check.py`) was not run, since it starts the engine and the
gateway on the Windows computer and plays through its output.

**No forbidden call in the app's libraries.** The scan of Section 159.27 matched the libraries' imports against the
blocklists' names, so that libc's `syslog`, a logging function that bionic writes through `async_safe_format_log`,
read as the forbidden `syslog` call, which bionic makes in `klogctl` (`SYSCALLS.TXT`, "klogctl:syslog"), and the raw
`syscall` was only listed. `seccomp_scan.py` now matches each blocklisted call through the functions that
`SYSCALLS.TXT` gives it on arm64, and, for a library that imports `syscall`, disassembles it with the NDK's
`llvm-objdump`, takes the number put into w0 or x0 before each call, names it from the NDK sysroot's
`asm-generic/unistd.h`, and checks it against the blocklists and against what the policy allows, `SYSCALLS.TXT` and
the allowlists ("The final seccomp allowlist is SYSCALLS.TXT - SECCOMP_BLOCKLIST.TXT + SECCOMP_ALLOWLIST.TXT", the
blocklist's header [AD50]). CivetWeb's `run_as_user`, which held `setgid`, `setgroups` and `setuid` and which the
gateway never uses, is left out of the Android build (78116e04, the session that keeps the engine's Android side). On
an APK built from HEAD the scan finds no forbidden call in any of the four libraries; `libgateway.so` imports four
names fewer (those three and `getpwnam`), and the raw calls are `gettid` (178) in `__cxa_guard_acquire` and
`rt_sigprocmask` (135) in libunwind, both allowed (Section 159.27).
