## 179. The console programs' help, made for each system and proofread

The user asked that the help of the console programs be made for each platform, Windows showing only what is relevant
on Windows, and that the texts be proofread so that they are up to date. Each program's help had been one text for
every system: a Windows user read Linux's real-time priority and folders, a Linux user read Windows' shared mode and
ASIO's options, and a program run from adb's shell on Android listed options that do nothing there. Commit 08f5fc59
makes each help choose its lines by the system it is built for and corrects what was out of date. The proofreading
also found a fault beyond the help, in the recorder, which 179.4 describes and leaves for the user.

### 179.1 What the help texts said that their system does not have, and what was out of date

Every option of the engine, the gateway, the recorder and the launcher was checked against the code that parses it
and the code that acts on it on each system (`engine/src/wasapi_stream.cpp`, `alsa_stream.cpp`, `aaudio_stream.cpp`,
`engine_dir.cpp`, `fft.cpp`, `gateway/src/announce_android.cpp`, `record_files.cpp` and the programs' own sources).

- **The engine.** One text served all three systems. Its lines on the rate, the FFT wisdom's file and the instance's
  directory named Windows' and Linux's values side by side; `--asio` and `--asio-size` showed in every build, Linux's
  and Android's included, although only a Windows build with ASIO takes them (every other build stops on `--asio`
  with exit code 2 and a line saying that it was built without ASIO); `--duplex` showed on Android, which has no duplex
  mode
  (`kAudioDuplex = false` in `aaudio_stream.h`); `--rt-priority` showed on Windows, where nothing reads it;
  `--processing` was described as Windows' processing everywhere, although Linux has no such choice and on Android it
  chooses AAudio's input preset, unprocessed or the one for voice recognition; and `--fftw-wisdom` showed on Android,
  whose build has no FFTW. Out of date: the device options said to take an endpoint's index "from device_lister", a
  diagnostic that lists WASAPI's endpoints alone, is built only on request and is not in any package; `--no-capture`
  and `--no-render` were listed without a word on what they do; and `--help` ended the engine with exit code 2, as an
  error, while `-h` was not taken as help at all.
- **The gateway.** Its help named both systems' directory names in one sentence and described FFTW's wisdom on
  Android too. On Android it said that the gateway announces itself by mDNS, while there the app announces the gateway
  it runs (Android's NsdManager, since the NDK has no interface to mDNS), and a gateway run from adb's shell is not
  announced at all and says so (`announce_android.cpp`). Out of date: `--fps`, `--persist-rate`, `--series-age` and
  `--tcp-unsent` stood in the usage line without a word on what they set.
- **The launcher.** Built for Windows and Linux alone, its help opened with both systems' ways of stopping in one
  sentence, described `--shared` in Windows' terms on Linux, where the engine's shared mode is the PCM "default", and
  named `bin/engine` on Windows too.
- **The recorder.** Its `--help` printed only the usage lines, with "recorder: error: help asked for" after them, on
  the error output: no option was described.
- **asio_probe**, a Windows program, whose one usage line is right, was left as it is. Since 61951133 a release build
  no longer compiles it (Section 110.12, step 4), so the engine's help no longer points to it either: the pages'
  device list names the ASIO drivers.

### 179.2 How each help chooses its lines

Each help is a few constant texts whose lines the preprocessor chooses by the system the program is built for:
Windows (`_WIN32`), Android (`__ANDROID__`), and Linux for the rest. The engine's ASIO options come in only with
`SCM_ASIO`, the definition that a build with `ENGINE_WITH_ASIO` gives. The option of the FFT wisdom is chosen when
the program runs: the engine and the gateway print it only when the FFT library measures its plans
(`fft_backend_measures`, true with FFTW), so that a package whose library was swapped for one without FFTW does not
offer it either. Table 411 and Figure 523 give the options whose help differs by system; every other option reads the
same on all three. Every help now lists `--help, -h`, both end the program with exit code 0, and an option that a
program does not take prints its help, or for the recorder its usage, with exit code 2, as before. The recorder's
`--help` describes each option, with the defaults that `recording_guide.md` gives in its Table 1, and prints to the
standard output; its errors keep the usage lines and the form of Python's argparse, as `record.py` printed them.

*Table 411. The console programs' options whose help differs by system after commit 08f5fc59, and what each system's
help says of them; "left out" means that the option does nothing on that system and its help does not list it.*

| Program and options | Windows | Linux | Android |
|---|---|---|---|
| engine `--capture-device`, `--render-device` | A WASAPI endpoint by a word of its name or by its index; default: Windows' default endpoint | A card's PCM for exclusive mode, such as `hw:CARD=E2x2,DEV=0`; default: the first card's | An AAudio device by name, id or index; from adb's shell only the default is listed |
| engine `--capture-shared`, `--render-shared` | Shared mode, through Windows' audio engine | The PCM "default", which the sound server usually serves | AAudio's shared mode; exclusive mode may fall back to it |
| engine `--rate` | Exclusive mode; default: the endpoint's mix rate | Exactly in exclusive mode, the nearest in shared mode; default 48 kHz | Asked of AAudio; default: the device's own |
| engine `--duplex` | One device's exclusive streams | One card's PCMs | Left out (no duplex mode) |
| engine `--asio`, `--asio-size` | Only in a build with ASIO | Left out | Left out |
| engine `--buffer-ms` | Event-driven: the device's period | Event-driven: the period, 10 ms by default | As on Linux |
| engine `--processing` | Shared input: Windows' processing kept or bypassed | Left out | The input preset: unprocessed or voice recognition |
| engine `--rt-priority` | Left out | SCHED_FIFO for the stream threads | SCHED_FIFO asked; niceness −19 when refused |
| engine and gateway `--fftw-wisdom` | `%LOCALAPPDATA%\soundcard-engine` | `~/.cache/soundcard-engine`, or under `$XDG_CACHE_HOME` | Left out (no FFTW) |
| engine and gateway `--instance` | `Local\scm-engine-K`, the journal `sysfx_journal-K.txt`; the launcher sets it | `/scm-<uid>-engine-K`; the launcher sets it | `/scm-<uid>-engine-K`; no launcher |
| gateway `--no-mdns`, `--mdns-name` | The gateway announces itself | The gateway announces itself | The app announces the gateway; not from adb's shell |
| launcher: stopping, `--shared`, `--no-browser`, `--engine-arg` | Closing the window stops it; Windows' shared mode; `bin\engine` | Closing the terminal leaves it running; the PCM "default"; a desktop session only; `bin/engine` | No launcher |
| recorder `--dir`, the status folder | `%USERPROFILE%\soundcard-recordings`; `%LOCALAPPDATA%\soundcard-recorder` | `~/soundcard-recordings`; `soundcard-recorder` under `$XDG_RUNTIME_DIR`, else `~/.local/state` | As on Linux |

![Figure 523](figures/framework_help_by_system.png)

*Figure 523. Which options each system's help lists (Table 411): the engine's ASIO options only in a Windows build with
ASIO, `--duplex` and the FFT wisdom left out on Android, `--processing` on Linux and `--rt-priority` on Windows; every
other option listed on each system in that system's terms. Drawing:
`scripts_archive/help_texts/fig_help_by_system.py`.*

### 179.3 The help texts checked on each system

- **Linux.** The package of 2021+94a27679, the same code as 08f5fc59, was built on the Linux test computer from an
  export of the commit (`help_run.sh`) with no compiler warnings, and unpacked without being installed. The launcher,
  the engine, the gateway and the recorder each printed the Linux text with `--help` and with `-h`, the same text for
  both and exit code 0 for both, and exit code 2 for an option they do not take. Each text was read in full; the
  engine's and the gateway's included the FFT wisdom's option, since the package's FFT library holds FFTW.
- **Android.** The programs and libraries compiled for the phone (`build_android.sh`) with no compiler warnings. They
  were not run, since that needs the phone; instead their help texts were read from the compiled programs
  (`strings`): the device, mode, rate, `--processing`, `--rt-priority`, `--instance` and mDNS lines are Android's, and
  there is no `--duplex` or `--asio` line. The FFT wisdom's line is compiled in, as everywhere, and printed only where
  the library measures plans, which the Android build's PFFFT and pocketfft do not.
- **Windows.** The four sources compiled in MSVC's syntax check (`cl /Zs /W4`), the engine with and without
  `SCM_ASIO`, with no error and no warning. The Windows package refreshed from the commit, 2023+08f5fc59, built
  with no compiler warnings, and each of its four programs printed the Windows text with `--help` and with `-h`,
  the same text and exit code 0 for both, and exit code 2 for an option it does not take. The engine's text
  holds the ASIO options, since the package is built with ASIO, and no `--rt-priority`.

### 179.4 A fault found beside the help: the recorder always serves the first instance's engine

The recorder has no `--instance`, unlike the engine and the gateway. It attaches to the engine through the gateway's
`engine_link.cpp`, which names the engine's directory by `gw_instance()`, and nothing in the recorder sets that, so it
stays 1. The gateway starts the recorder for the Record button (`gateway/src/record.cpp`) without passing its own
instance either. A recording asked for in the page of instance 2 or higher, which the launcher makes when a second
copy of the program starts (Section 148), therefore records instance 1's engine, a different instrument, or finds no
engine when instance 1 is not running. Section 148 does not mention the recorder. On Android the app starts no
instance but the first (it passes no `--instance`), so the fault does not arise there.

The fix would give the recorder `--instance K` (1 to 100, as the gateway takes it, setting `gw_instance()` before it
attaches) and have the gateway pass `--instance K` from instance 2 on, in both of `record.cpp`'s command lines. It is
not made here: it changes the recorder's behaviour rather than its help, and it is the user's to decide.
