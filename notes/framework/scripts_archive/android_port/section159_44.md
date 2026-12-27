### 159.44 The Android build pipeline audited, and its protocol written into BUILDING.md: what runs by itself, what does not yet, and licences that follow each build

The user asked whether the Android build pipeline is fully automatic or still needs fixing. The user also asked for the
Android build protocol in the build note, with the build computer's setup and the debug key. Steinberg's ASIO
Compatible logo, the user decided, stays out of the builds without ASIO ("of course, leave the ASIO logo out when not
relevant (linux and android)"), and so do the licences that do not apply. The two presets of the engine and the gateway
stay as they are, at the user's word. The pipeline was read in the scripts as committed (`build_android.sh`,
`packaging/build_deps_android.sh` and `android/build_apk.sh` at 71269f7a) and on the Linux test computer; nothing was
built for the audit.

**What runs by itself.**

- `packaging/build_deps_android.sh` builds HDF5 for the phone once, from an archive that it checks by its checksum
  (Section 159.43).
- `build_android.sh` finds the NDK (`$ANDROID_NDK_HOME`, else the newest under `$ANDROID_HOME/ndk`) and checks CMake,
  Ninja and the NDK's toolchain file, each with a message that names the fix, and it stops with the name of
  `build_deps_android.sh` when HDF5 is missing. It configures both projects with their presets at every run, so that a
  preset's new value applies without `--fresh`; it builds, lists the libraries that each output needs and counts the
  compiler warnings.
- `build_apk.sh` checks the SDK's platform, the build tools, the NDK's clang, the three libraries and the pages, each by
  name. It compiles the Java classes, links the manifest and the pages with the licences, leaves Steinberg's logo out
  (602ff694, by the app's session at the user's word), builds the JNI bridge, adds the libraries, aligns and signs the
  APK with the debug key, verifies the signature and lists what the APK holds.
- The libraries are aligned for 16 KiB memory pages. The LOAD segments of `libengine.so`, `libgateway.so` and
  `librecorder.so` are aligned to 0x4000, which NDK r30 does by default, and the bridge is linked with
  `-Wl,-z,max-page-size=16384`, so that phones with 16 KiB pages load them.
- The Linux test computer holds every tool: Ubuntu 24.04.5 LTS, CMake 3.28.3, Ninja 1.11.1, OpenJDK 17.0.21 (the
  package `openjdk-17-jdk-headless`), zip, unzip and keytool, and in `~/Android/Sdk` the command-line tools 24.0,
  `platform-tools` with adb 1.0.41, `platforms;android-36`, `build-tools;36.0.0` and `ndk;30.0.16248370`.

**What does not yet.**

- The two build steps are separate. `build_apk.sh` neither runs `build_android.sh` nor checks that the libraries in the
  build folders come from the same tree as the pages and the Java classes, so an APK can mix two trees.
- The build folders are fixed under `$HOME`, so two builds at once on one computer overwrite each other's outputs. A
  build of its own needs another `HOME`, under which `build_apk.sh` finds no debug key unless `--keystore` names it.
- `build_apk.sh` uses `javac`, `zip`, `unzip` and `cmake` without a check, so a missing one fails with the shell's bare
  "not found", short of the rule that an external tool's failure names the tool and the fix.
- The build tools' version is fixed at 36.0.0, and the APK's version at 1 and "dev", so that the app on a phone does
  not say which build it is.
- The debug key: the Linux test computer's own `~/.android` holds none. The app's session made its key in the home
  folder of its app build (Section 159.24), so a build under the computer's own `HOME` comes out unsigned until a key is
  made there, and an APK signed with a new key does not install over the app signed with the other.
- An option taken out of a preset keeps its old value in an existing build folder until `--fresh`, as `SCM_MDNS` did
  until the gateway's Android preset set it outright (3b192ba4).

**Licences that follow each build.** The ASIO SDK's licences are out of the Linux package, which installs them only
with `ENGINE_WITH_ASIO`, set by `package-windows` alone, and out of the APK, whose call of
`packaging/web_licenses.cmake` has no `WITH_ASIO`; the logo is out of both. When HDF5 came into the Android build
(71269f7a), the APK lacked HDF5's two licence texts, because `build_apk.sh` asked the script for PFFFT's only; the
app's session has since made it ask for HDF5's too (bd1646b6). The script, though, takes zlib's text with HDF5's,
while the app links Android's own `libz.so` and ships no zlib.
`packaging/web_licenses.cmake` therefore takes an optional zlib flag, `WITH_ZLIB` in script mode and an eighth argument
of its two functions, which defaults to the HDF5 flag, so that the computers' packages carry what they carried. Run as
a script on the Linux test computer, with `-DWITH_PFFFT=ON -DWITH_HDF5=ON -DWITH_ZLIB=OFF` it wrote HDF5's two texts
and PFFFT's without zlib's, and with HDF5, FFTW and zlib-ng it wrote zlib's text as before. The app's session has
added `-DWITH_ZLIB=OFF` to the call in `build_apk.sh` (b421a0e6): the APK's licences hold 13 texts with HDF5's two and
without zlib's, as its run on the Linux test computer showed, and BUILDING.md's limit on it is gone.

**The protocol written.** BUILDING.md gains the section "A build for Android phones": the build computer's setup once
(the distribution's tools, the SDK's command-line tools, the SDK's packages with their licences, which the person who
installs them accepts, and the debug key with Android's convention for it and the caveat of one key per installed app);
the three build steps (HDF5 once, `build_android.sh`, `build_apk.sh`) with their options and outputs; installing the APK
with adb, over USB or Wireless debugging; the runs from adb's shell in `/data/local/tmp/scm`; the app's log read for its
own processes by their exact names; and the limits above.

**The choices for the user.** Each fix is small:

- (a) one command for the steps, with a stamp of the commit that `build_android.sh` writes and `build_apk.sh` checks;
- (b) the build root as an option of both scripts, in place of the fixed folders under `$HOME`;
- (c) checks of `javac`, `zip`, `unzip` and `cmake` in `build_apk.sh` that name the package to install;
- (d) the newest build tools of 36.x in place of the fixed 36.0.0;
- (e) the commit in the APK's version name;
- (f) `build_apk.sh` making the debug key where it is missing, as Android's own tools do.

All but the half of (a) and (b) that is in `build_android.sh` concern `build_apk.sh`, the app's session's file.
