## A build for Android phones

The engine, the gateway and the recorder build for phones with an arm64-v8a processor and Android 9 (API 28) or later,
each twice: as a program for runs from adb's shell, and as a library (`libengine.so`, `libgateway.so`,
`librecorder.so`) that the app's services load (`notes/framework/framework_plan.md`, Section 159). The build runs on a
Linux computer with an x86-64 processor, since the scripts are POSIX shell scripts and take the NDK's `linux-x86_64`
tools. After a build of HDF5 for the phone, once, it has two steps: `build_android.sh` builds the programs and the
libraries, and `android/build_apk.sh` makes the app's APK from them, the pages, the licences and the app's Java
classes.

### Setting up the build computer, once

These steps were followed on Ubuntu 24.04 LTS with the versions named; a newer release of each usually works.

1. The tools from the distribution: CMake (3.28.3 was used), Ninja (1.11.1), a JDK for `javac` and Android's `d8`
   (OpenJDK 17.0.21), `zip` and `unzip`, which put the APK together, and `curl`, with which
   `packaging/build_deps_android.sh` downloads HDF5's source:

   ```bash
   sudo apt update
   sudo apt install -y cmake ninja-build openjdk-17-jdk-headless zip unzip curl
   ```

2. The Android SDK's command-line tools (24.0 was used). Download the archive of the command-line tools for Linux from
   <https://developer.android.com/studio#command-line-tools-only> and unpack it, so that `sdkmanager` lies in
   `~/Android/Sdk/cmdline-tools/latest/bin`:

   ```bash
   mkdir -p ~/Android/Sdk/cmdline-tools
   unzip commandlinetools-linux-*_latest.zip -d ~/Android/Sdk/cmdline-tools
   mv ~/Android/Sdk/cmdline-tools/cmdline-tools ~/Android/Sdk/cmdline-tools/latest
   ```

3. The SDK's packages: adb in `platform-tools`, the platform `android-36` against which the app's Java classes compile,
   the build tools 36.0.0 (`aapt2`, `d8`, `zipalign`, `apksigner`) and the NDK 30.0.16248370. `sdkmanager` asks first
   that its licences be accepted, which `--licenses` shows one by one:

   ```bash
   ~/Android/Sdk/cmdline-tools/latest/bin/sdkmanager --sdk_root="$HOME/Android/Sdk" --licenses
   ~/Android/Sdk/cmdline-tools/latest/bin/sdkmanager --sdk_root="$HOME/Android/Sdk" \
       "platform-tools" "platforms;android-36" "build-tools;36.0.0" "ndk;30.0.16248370"
   ```

   The scripts find the SDK in `$ANDROID_HOME`, by default `~/Android/Sdk`, and the NDK in `$ANDROID_NDK_HOME`, else
   the newest under the SDK's `ndk` folder. A shell that ssh starts for one command reads no `~/.bashrc`, so an SDK
   elsewhere has to be named in the command itself.

4. The debug key, which signs the APKs of trials. It is made as Android's own debug key is, with the alias
   `androiddebugkey`, the password `android` for the store and the key, and the name "CN=Android Debug,O=Android,C=US":

   ```bash
   mkdir -p ~/.android
   keytool -genkeypair -keystore ~/.android/debug.keystore -storepass android -alias androiddebugkey \
       -keypass android -keyalg RSA -keysize 2048 -validity 10000 -dname 'CN=Android Debug,O=Android,C=US'
   ```

   `build_apk.sh` signs with `~/.android/debug.keystore` under the `HOME` it runs with, or with the keystore that
   `--keystore` names; without a key the APK comes out unsigned, a phone refuses it, and the script gives the command
   above. The key's password is Android's well-known one, so the key serves trials only, never an APK passed on to
   others. It stays outside the repository. Keep it: Android installs an APK over the app only when both are signed
   with the same key, and an APK signed with another key needs `adb uninstall org.soundcardlab` first, which deletes
   the app's files, its settings and recordings among them.

### Building the programs and the APK

1. HDF5 for the phone, once, into `~/soundcard-deps/install-android`: the static HDF5 1.14.6 of the computers' builds,
   cross-built for arm64-v8a with its deflate filter on Android's own zlib, which every phone has, so that no zlib is
   built or shipped (Section 159.43 of the plan). The script downloads HDF5's archive and checks its checksum; it runs
   again only to rebuild HDF5:

   ```bash
   packaging/build_deps_android.sh
   ```

2. The programs and the libraries, into `~/soundcard-engine-build/android-arm64-release` and
   `~/soundcard-gateway-build/android-arm64-release`:

   ```bash
   ./build_android.sh --checks
   ```

   It configures and builds `engine/` and `gateway/` with their presets `android-arm64-release`. `--checks` also
   builds the engine's diagnostics and the gateway's check programs for runs from adb's shell, and `--fresh`
   configures both folders afresh, which an option taken out of a preset needs, since a build folder keeps the value
   it had. The script ends with the libraries that each output needs from the phone, which should all be the phone's
   own system libraries, and with the number of compiler warnings, which should be 0. Without HDF5 from step 1 it stops
   and names that step. PFFFT, the transform of the Android build, is in the source tree (`engine/third_party/pffft`).

3. The APK, `~/soundcard-app-build/soundcardlab.apk`, with the same `HOME` as step 2, whose build folders it reads:

   ```bash
   sh android/build_apk.sh --debuggable
   ```

   It compiles the Java classes (`javac`, `d8`), puts the manifest and the pages of `frontend/web` together with the
   licences (`packaging/web_licenses.cmake`, the copies that the Settings dialog links), without Steinberg's ASIO
   Compatible logo, which belongs to builds with ASIO, as the computers' packages leave it out without ASIO; it builds
   the JNI bridge with the NDK's clang, adds the three libraries of step 2, and aligns and signs the APK. `--debuggable`
   marks the APK debuggable, so that `adb shell run-as org.soundcardlab` may read the app's own files, its logs and
   recordings, during trials; an APK for others is built without it. `--app-id` gives another application id than
   `org.soundcardlab`, `--keystore` another key, and `--out` another path for the APK.

### Installing the APK and running from adb's shell

adb comes with the SDK's `platform-tools`, on the build computer or on any other computer that reaches the phone. A
phone is reached by USB, or over Wi-Fi once its developer options have Wireless debugging on: `adb pair` once, with
the pairing code and port that the phone shows, then `adb connect` with the address and port that it shows. The APK
goes onto the phone, over an earlier one signed with the same key, with:

```bash
adb install -r ~/soundcard-app-build/soundcardlab.apk
```

The programs and the check programs of step 2 run without the app from a folder of their own, `/data/local/tmp/scm`,
which `adb push` fills and `adb shell -n "cd /data/local/tmp/scm && ./<program> ..."` runs from; `-n` keeps adb from
reading a script's standard input. Every command names only the app's own package, its processes and that folder.
The app's log is read for its own processes only, by their exact names, for example the engine's (`run-as` needs an
APK built with `--debuggable`):

```bash
pid=$(adb shell -n "run-as org.soundcardlab pidof org.soundcardlab:engine")
adb logcat -d --pid="$pid"
```

### What is not automatic yet

The audit of Section 159.44 of the plan found these limits of the pipeline as it stands:

- The two steps are separate: `build_apk.sh` neither runs `build_android.sh` nor checks that the libraries in the
  build folders come from the same tree as the pages and the Java classes that it packs.
- The build folders are fixed under `$HOME`, so two builds at once on one computer overwrite each other's outputs.
  A build of its own needs another `HOME`, under which `build_apk.sh` then finds no debug key unless `--keystore`
  names it.
- `build_apk.sh` checks the SDK's platform, the build tools, the NDK's clang, the libraries and the pages, but not
  `javac`, `zip`, `unzip` and `cmake`, which fail with the shell's bare "not found" where missing.
- The build tools' version is fixed at 36.0.0, and the APK's version at 1 and "dev", so that the app on a phone does
  not say which build it is.
- The APK's licences carry zlib's text besides HDF5's, though the app links Android's own zlib and ships none,
  until `build_apk.sh` adds `-DWITH_ZLIB=OFF` to its call of `packaging/web_licenses.cmake`.
