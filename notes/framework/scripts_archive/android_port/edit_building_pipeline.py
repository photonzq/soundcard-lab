"""One-off edit, kept in the archive (plan Section 159.45): BUILDING.md's section "A build for Android phones" after the
pipeline fixes: one command (build_apk.sh --build), the source stamp, --build-root, the tools' checks, the newest build
tools of 36.x, the version name, the debug key made where it is missing, and a folder configured afresh when its preset
is newer; "What is not automatic yet" keeps only what is left. Writes nothing unless every anchor occurs once. Run from
the repository root."""
import sys
from pathlib import Path

EDITS = [
("""tools. After a build of HDF5 for the phone, once, it has two steps: `build_android.sh` builds the programs and the
libraries, and `android/build_apk.sh` makes the app's APK from them, the pages, the licences and the app's Java
classes.""",
"""tools. After a build of HDF5 for the phone, once, one command builds everything: `android/build_apk.sh --build` runs
`build_android.sh`, which builds the programs and the libraries, and then makes the app's APK from them, the pages, the
licences and the app's Java classes. The two scripts also run one after the other."""),
("""3. The SDK's packages: adb in `platform-tools`, the platform `android-36` against which the app's Java classes compile,
   the build tools 36.0.0 (`aapt2`, `d8`, `zipalign`, `apksigner`) and the NDK 30.0.16248370.""",
"""3. The SDK's packages: adb in `platform-tools`, the platform `android-36` against which the app's Java classes compile,
   the build tools 36.x (`aapt2`, `d8`, `zipalign`, `apksigner`; `build_apk.sh` takes the newest 36.x it finds) and the
   NDK 30.0.16248370."""),
("""4. The debug key, which signs the APKs of trials. It is made as Android's own debug key is, with the alias
   `androiddebugkey`, the password `android` for the store and the key, and the name "CN=Android Debug,O=Android,C=US":
""",
"""4. The debug key, which signs the APKs of trials. `build_apk.sh` makes it at its first run where
   `~/.android/debug.keystore` is missing, as Android's own tools do; made by hand, it is the same command. It is made
   as Android's own debug key is, with the alias `androiddebugkey`, the password `android` for the store and the key,
   and the name "CN=Android Debug,O=Android,C=US":
"""),
("""   `build_apk.sh` signs with `~/.android/debug.keystore` under the `HOME` it runs with, or with the keystore that
   `--keystore` names; without a key the APK comes out unsigned, a phone refuses it, and the script gives the command
   above. The key's password""",
"""   `build_apk.sh` signs with `~/.android/debug.keystore`, or with the keystore that `--keystore` names. The key's
   password"""),
("""2. The programs and the libraries, into `~/soundcard-engine-build/android-arm64-release` and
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
""",
"""2. The programs, the libraries and the APK, in one command:

   ```bash
   sh android/build_apk.sh --build --debuggable
   ```

   or in two, the programs and the libraries first (with the check programs, which `--build` leaves out):

   ```bash
   ./build_android.sh --checks
   sh android/build_apk.sh --debuggable
   ```

   `build_android.sh` configures and builds `engine/` and `gateway/` with their presets `android-arm64-release`, into
   `~/soundcard-engine-build/android-arm64-release` and `~/soundcard-gateway-build/android-arm64-release`. `--checks`
   also builds the engine's diagnostics and the gateway's check programs for runs from adb's shell, and `--fresh`
   configures both folders afresh; a folder whose project's `CMakePresets.json` is newer than its cache is configured
   afresh by itself, so that an option taken out of a preset does not keep its old value. The script ends with the
   libraries that each output needs from the phone, which should all be the phone's own system libraries, the number
   of compiler warnings, which should be 0, and the source stamp of the tree it built, which it writes beside the
   libraries (`packaging/android_source_stamp.sh`). Without HDF5 from step 1 it stops and names that step. PFFFT, the
   transform of the Android build, is in the source tree (`engine/third_party/pffft`).

   `build_apk.sh` makes `~/soundcard-app-build/soundcardlab.apk`. It stops unless the libraries' source stamp is its
   own tree's, so that an APK never mixes the libraries of one tree with the pages and the Java classes of another,
   and it checks each tool it needs first (`javac`, `keytool`, `zip`, `unzip`, `cmake`), naming the package to
   install. `--build-root DIR`, given to either script, puts the build folders and the APK under `DIR` in place of
   `~`, so that two builds on one computer keep apart; the debug key and HDF5 stay where they are.
"""),
("""recordings, during trials; an APK for others is built without it. `--app-id` gives another application id than
   `org.soundcardlab`, `--keystore` another key, and `--out` another path for the APK.""",
"""recordings, during trials; an APK for others is built without it. The app shows the tree's git commit as its version
   name, with "-modified" where the tree differs from it, or the source stamp where the tree is no repository;
   `--version-name` gives another. `--app-id` gives another application id than `org.soundcardlab`, `--keystore`
   another key, and `--out` another path for the APK."""),
("""### What is not automatic yet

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
""",
"""### What is not automatic yet

The audit of Section 159.44 of the plan found six limits of the pipeline, which Section 159.45 removed. What is left:

- The APK's version code stays 1, so Android does not order two builds; `adb install -r` installs one over the other
  all the same.
- HDF5 for the phone lies under `~/soundcard-deps/install-android` whatever the build root; another build root uses the
  same HDF5.
"""),
]

p = Path("BUILDING.md")
t = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in t else "\n"
s = t.replace("\r\n", "\n")
for old, new in EDITS:
    if s.count(old) != 1:
        sys.exit("anchor not found once: " + old[:70])
for old, new in EDITS:
    s = s.replace(old, new)
p.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("BUILDING.md edited")
