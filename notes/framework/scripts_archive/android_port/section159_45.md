### 159.45 The six limits of the Android build pipeline removed, as the user asked: one command, a source stamp, a build root, the tools checked, the newest build tools, the version named and the debug key made

The user asked for every limit that the audit of Section 159.44 found to be fixed, all of its choices (a) to (f). This
subsection records what was built (b530cb92) and how it was checked. The engine's replies cut at 31 characters
(Section 159.11) the user set aside, since main has fixed them.

**What was built.**

- One command, and no APK of two trees (a). `android/build_apk.sh --build` runs `build_android.sh` first, with the
  same build root, and then makes the APK. `build_android.sh` writes the source stamp of the tree it built beside the
  libraries of both build folders, `source-stamp.txt`, after a build that succeeded, and removes the old one before it
  starts, so that a build that fails half-way leaves none. The stamp (`packaging/android_source_stamp.sh`, new) is 16
  hexadecimal digits of the SHA-256 over the SHA-256 of every file under `engine/` and `gateway/`, in byte order of
  their paths; it needs no git, since the trees built on the Linux test computer are exports without a repository.
  `build_apk.sh` computes its own tree's stamp and stops when the libraries' differs, with both stamps and the two ways
  to rebuild. The pages, the Java classes and the bridge it takes from its own tree, so the stamp of `engine/` and
  `gateway/` is what tells two trees apart.
- A build root (b). Both scripts take `--build-root DIR`, by default `$HOME`, under which the build folders lie, and
  the APK's working folder with it. `build_android.sh` configures with `cmake --preset ... -B <folder>` and builds the
  folder itself, so the presets' fixed `binaryDir` no longer decides. The debug key stays in `~/.android`, Android's
  place for it, and HDF5 in `~/soundcard-deps/install-android`, so another build root needs no other `HOME`.
- The tools checked (c). `build_apk.sh` checks `javac`, `keytool`, `zip`, `unzip`, `cmake` and `sha256sum` before it
  starts, each with the package that holds it on Ubuntu and Debian (`openjdk-17-jdk-headless`, `zip`, `unzip`,
  `cmake`, `coreutils`); `build_android.sh` checks `sha256sum` beside CMake and Ninja.
- The newest build tools of 36.x (d), in place of the fixed 36.0.0; without any, the script names the `sdkmanager`
  package.
- The version named (e). The APK's version name is the tree's git commit, with "-modified" when the tree differs from
  it in `engine/`, `gateway/`, `android/`, `frontend/` or `packaging/`, or `src-` and the source stamp where the tree
  is no repository; `--version-name` gives another. The version code stays 1.
- The debug key made (f). Without `--keystore` and without `~/.android/debug.keystore`, `build_apk.sh` makes that key
  with `keytool`, as Android's own tools do (the alias `androiddebugkey`, the password `android`, "CN=Android
  Debug,O=Android,C=US"), and says that an APK signed with a new key does not install over the app signed with
  another. The unsigned APK, which no phone installed, is gone.
- A preset's dropped option (the sixth limit). `build_android.sh` configures a folder afresh by itself when its
  project's `CMakePresets.json` is newer than the folder's `CMakeCache.txt`, and says so, so that an option taken out
  of a preset does not keep its old value.
- BUILDING.md's section "A build for Android phones" describes the one command and the two, the stamp, the build
  root, the version name and the key; its "What is not automatic yet" keeps the two limits that are left: the version
  code stays 1, which `adb install -r` does not mind, and HDF5 lies under `~` whatever the build root.

**The checks.** On the Linux test computer, HEAD with these files taken from the worktree, in a HOME that held HDF5
for Android and no debug key:

- `build_apk.sh --build --build-root <new folder> --debuggable` built both projects in the new build root with no
  compiler warning, wrote the stamp, made the debug key in `~/.android`, and signed and verified the APK (28.2 MB),
  whose version name `aapt2 dump badging` reads as `src-61b168c56e1a04e1`, the export having no repository; the build
  tools found were 36.0.0, the only 36.x installed.
- One line added to a gateway source: `build_apk.sh` without `--build` stopped with "the libraries in ... come from
  another tree (their stamp 61b168c56e1a04e1, this tree's 36325c7e7267e5e9)"; with the line taken out again, it made
  the APK.
- `gateway/CMakePresets.json` touched: `build_android.sh` said that the preset is newer than the folder's cache and
  configured it afresh, with no compiler warning.
- Both scripts' `--help` print their headers, and `sh -n` finds no syntax error. The test's debug key was deleted
  afterwards.

The checks for a missing tool were read, not run, since every tool is installed on the Linux test computer.
