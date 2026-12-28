"""README.md names the Android app, as the user asked: the introduction, the supported platforms, a quick start for the
APK and the repository layout. The user's disclaimer is not touched.

Exact replacements, each found once; a file that holds the new text already is left as it is. Line ends kept.

    python edit_readme_android.py <path of README.md>
"""
import os
import sys

PATH = sys.argv[1]
EDITS = [
    ("On **Linux**, it supports direct ALSA access and shared audio through PipeWire or PulseAudio.",
     "On **Linux**, it supports direct ALSA access and shared audio through PipeWire or PulseAudio. On **Android**, an app "
     "runs the same engine and gateway on the phone through AAudio, and its pages open in a browser on the phone or on "
     "any device of the network."),
    ("""  - **Linux (64-bit):** **ALSA** (`hw:` exclusive mode) and **PipeWire / PulseAudio** (shared mode via ALSA's `default` PCM) with real-time `SCHED_FIFO` thread priority.
""",
     """  - **Linux (64-bit):** **ALSA** (`hw:` exclusive mode) and **PipeWire / PulseAudio** (shared mode via ALSA's `default` PCM) with real-time `SCHED_FIFO` thread priority.
  - **Android (9 or newer, 64-bit ARM):** **AAudio** (shared mode, with Android's processing or without it, and exclusive mode where the device grants it), run by the app in `android/`, which starts the engine and the gateway and shows the pages' address.
"""),
    ("""Omit `-Shared` / `--shared` to open the audio interface in exclusive mode instead of sharing it with other applications.
""",
     """Omit `-Shared` / `--shared` to open the audio interface in exclusive mode instead of sharing it with other applications.

### Android
The APK is built on a Linux x86-64 computer with the Android SDK and NDK; [`BUILDING.md`](BUILDING.md) ("A build for Android phones") sets them up once.
```bash
# HDF5 for the phone, once
packaging/build_deps_android.sh

# The programs and the APK: --release for others, --debuggable for trials
sh android/build_apk.sh --build --release
adb install -r ~/soundcard-app-build/soundcardlab.apk
```
Start the app on the phone and open the address it shows.
"""),
    ("""| `launcher/` | Standalone `soundcardlab` launcher for packaged builds |
""",
     """| `launcher/` | Standalone `soundcardlab` launcher for packaged builds |
| `android/` | The Android app (Java, the JNI bridge and the manifest) and `build_apk.sh`, which builds its APK without Gradle |
"""),
    ("| `BUILDING.md` | Complete build, setup, and offline/live test instructions for Windows and Linux |",
     "| `BUILDING.md` | Complete build, setup, and offline/live test instructions for Windows, Linux and Android |"),
]

raw = open(PATH, "rb").read()
crlf = b"\r\n" in raw
text = raw.decode("utf-8").replace("\r\n", "\n")
made = 0
for old, new in EDITS:
    if text.count(new) == 1 and text.count(old) == (1 if old in new else 0):
        continue
    if text.count(old) != 1:
        sys.exit(f"the text to replace occurs {text.count(old)} times, not once: {old[:70]!r}")
    text = text.replace(old, new)
    made += 1
if made:
    out = text.replace("\n", "\r\n") if crlf else text
    open(PATH + ".tmp", "wb").write(out.encode("utf-8"))
    os.replace(PATH + ".tmp", PATH)
print(f"README.md: {made} of {len(EDITS)} edits made ({'CRLF' if crlf else 'LF'})")
