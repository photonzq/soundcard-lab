# Engine

The native part of the measurement program: capture and output, the ring buffer that keeps every sample's index, the
shared memory that clients read, and the streaming processing. The structure it follows (processes, threads, shared
memory, commands, errors, checks and the order of work) is in `../notes/framework/framework_plan.md`, which also
reports the first build and its tests (Section 16) and the output with its first tests (Section 18). The code is C++ written close to C: plain structures and free functions,
memory allocated when a stream is opened, the standard library only where it removes work (`std::vector`,
`std::atomic`, `std::thread`), no exceptions across module boundaries.

## What is here

| File | Content |
|---|---|
| `src/sample.h`, `.cpp` | The ring's sample type `sample_t` (32-bit float for now) and the conversions from the device formats |
| `src/ring.h` | Sample ring on caller-supplied memory: 64-bit counts, hold and refusal for the lossless reader, gap filling, and the lossy copy for readers the writer does not wait for |
| `src/block_log.h` | One 32-byte record per packet, the record ring, and the split of a range into continuous pieces of data |
| `src/events.h` | Event ring with several writers |
| `src/seqlock.h` | Sequence count for records with one writer and many readers |
| `src/shm_layout.h` | The shared structures: control mapping (header, state record, events) and stream mapping (header, block records, samples) |
| `src/shm_win.cpp`, `.h` | Named shared-memory mappings on Windows |
| `src/ingest.cpp`, `.h` | Everything done with a packet: index, tolerance for jittering positions, dropping of repeated packets and of stale buffers (the time rule), gaps, refusal, sessions, block records |
| `src/fft.cpp`, `.h` | Real FFT behind a plan-and-execute interface: FFTW for double precision in a build with `ENGINE_FFTW` (measured plans kept in a wisdom file, `--fftw-wisdom`), pocketfft otherwise and for single precision; in a package one shared library, `scmfft`, with C names and a version (`SCM_FFT_SHARED`) |
| `src/spectrum.cpp`, `.h` | Streaming averaged spectrum (Welch), with the conventions of `scipy.signal.welch` |
| `src/stream_reader.h` | Reader of a stream mapping: new frames, missed frames, continuous pieces |
| `src/engine_host.cpp`, `.h` | The engine's start-up: the control mapping with up to eight stream slots, a stream mapping per slot, the set-up of a capture ingest or a render output, heartbeat, state record |
| `src/wasapi_devices.cpp`, `.h` | Endpoints, mix format, device periods, formats accepted in exclusive mode |
| `src/wasapi_stream.cpp`, `.h` | Capture or render stream in exclusive or shared mode, event- or timer-driven; the capture loop, and the render loop with the detection of a late render thread |
| `src/nco.h` | 64-bit integer oscillator and an interpolated cosine table |
| `src/generator.cpp`, `.h` | Output signals as functions of the output index: tones by direct digital synthesis, stepped sine, noise; further kinds reserved |
| `src/output.cpp`, `.h` | The output side of a stream: frames from the generator, the level limit, the output ring and its block records, the skip after a late render thread |
| `src/demod.cpp`, `.h` | Demodulation of a stretch of input against an exact reference phase, with a Hann window |
| `src/xcorr.cpp`, `.h` | Delay between two signals by FFT cross-correlation, refined to a fraction of a frame |
| [`diagnostics/`](diagnostics/) | Checks, endpoint and layout tools, synthetic packet source, FFT demo and loopback probe |
| `third_party/pocketfft/` | pocketfft's header and licence (3-clause BSD), at a fixed upstream commit |
| `CMakeLists.txt`, `CMakePresets.json` | Build with CMake and Ninja; the build trees go to `%LOCALAPPDATA%\soundcard-engine-build\` |

The command path (the command mapping, the directory mapping, changes of the generator while it plays, the helper
library for Python, the engine executable and their checks) has its own files, listed with their interfaces in
`../notes/framework/interfaces.md`, Section 1.

## Tools

- **Visual Studio 2026** (Community, or the Build Tools) with the workload **Desktop development with C++**, which
  brings the MSVC compiler, CMake, Ninja and a **Windows SDK**, plus the component **C++ AddressSanitizer** for the
  `msvc-asan` preset. The Windows SDK is required even for the portable checks, since the headers and libraries of the
  C runtime (UCRT) are part of it. The first build used Visual Studio 18.12, MSVC 14.52 and Windows SDK 10.0.28000.
- **Git**, for the repository; the Anaconda Python with NumPy and SciPy for `welch_reference_check.py`.
- Optional: **WSL2** (`wsl --install` in an administrator PowerShell) for the `linux-tsan` preset, since
  ThreadSanitizer does not run on Windows.

## Building and checking on Windows

Run the routine build from this folder in a Visual Studio Developer PowerShell. It builds the engine and the
shared-memory helper with their libraries.

```powershell
cmake --preset msvc-debug
cmake --build --preset msvc-debug
```

Build a check or diagnostic by naming its target. The `diagnostics` target builds the whole set.

```powershell
cmake --build --preset msvc-debug --target core_checks
& "$env:LOCALAPPDATA\soundcard-engine-build\msvc-debug\core_checks.exe"
```

The preset `msvc-asan` builds the same targets with AddressSanitizer; its programs need the folder of the
AddressSanitizer runtime DLL on the path, which the developer window provides. Visual Studio can also open this folder
directly and offers the presets in its toolbar.

## Setting up a Linux machine

The engine and the gateway build on Linux with a C++20 compiler (gcc 10 or Clang 10 and newer), CMake and Ninja (framework_plan.md,
Section 37). A machine needs three things: the build tools and libraries, the right to give the audio threads
real-time priority, and room for the build folders. Some machines need a fourth, a microphone jack that their BIOS
leaves undeclared, and a machine used with the Topping E2x2 needs a driver flag for it (step 7). The commands below are for the mainstream distributions; others name the packages alike.

### 1. The build tools and libraries

The programs need a compiler, CMake 3.25 or newer, Ninja, git and pkg-config, and the development files of ALSA (the
audio layer) and HDF5 (the gateway's HDF5 export, optional). D-Bus is not needed: the engine raises its threads to
real-time priority itself, within the limit of step 2. BUILDING.md, "What an Ubuntu machine needs", lists every package
by purpose, the optional ones for the checks included. Ubuntu 22.04's CMake 3.22 is
too old; `python3 -m pip install --user cmake` or Kitware's package repository gives a newer one. At run time the
engine also calls PipeWire's `pw-dump`, `pw-cli` and `wpctl` (packages `pipewire-bin` and `wireplumber` on Ubuntu and
Debian, `pipewire-utils` on Fedora), which a desktop installation has; without them it still measures and names the
missing tool.

Ubuntu and Debian:

```bash
sudo apt update
sudo apt install -y build-essential cmake ninja-build git pkg-config libasound2-dev libhdf5-dev
```

Fedora (and RHEL, Rocky or Alma with the CodeReady Builder or CRB repository enabled):

```bash
sudo dnf install -y gcc-c++ cmake ninja-build git pkgconf-pkg-config alsa-lib-devel hdf5-devel
```

Arch Linux and Manjaro:

```bash
sudo pacman -S --needed base-devel cmake ninja git pkgconf alsa-lib hdf5
```

openSUSE:

```bash
sudo zypper install -y gcc-c++ cmake ninja git pkg-config alsa-devel hdf5-devel
```

Check that pkg-config finds the libraries; it prints one version for each:

```bash
pkg-config --modversion alsa hdf5
```

### 2. Real-time priority for the audio threads

The capture and render threads ask for real-time priority (`SCHED_FIFO`), which Linux gives only to users who are
allowed it. The same two steps work on every distribution above, since all of them have an `audio` group and apply
`/etc/security/limits.d` at login. Add yourself to the group, then let the group raise threads to priority 95 and lock
memory:

```bash
sudo usermod -aG audio "$USER"
```

```bash
printf '@audio - rtprio 95\n@audio - memlock unlimited\n' | sudo tee /etc/security/limits.d/95-audio-rt.conf
```

Both apply from the next login, and a new SSH session counts as one. Check it there: `ulimit -r` prints 95, and
`id -nG` lists `audio`. Without it the engine runs its threads at normal priority and says so at start.

### 3. Room for the build folders (optional)

The presets build into `~/soundcard-engine-build` and `~/soundcard-gateway-build`, about 1 GB together for the release
builds. On a machine whose system drive is small, these can be links (`ln -s`) to folders on another internal drive.
A USB flash drive is too slow for them: on the Linux test machine one wrote at about 1 MB/s, builds on it stalled for
many minutes, and its build folders went back to the machine's SSD.

### 4. A headset jack whose microphone the BIOS does not declare (some machines)

The engine records the inputs the sound driver offers, and the driver offers only the pins that the BIOS's pin table
declares. On some machines that table declares a headset jack's output but leaves its microphone contact as "not
connected", so with a headset plugged in Linux still records the built-in microphones. This is a fault of the
machine's BIOS, the same on every unit of that model, and it is fixed once per machine. The Intel NUC7i5BNH and
NUC7i7BNH (Realtek ALC283 codec) are such machines (framework_plan.md, Section 37.8).

**Checking a machine.** The driver prints the inputs it set up when it starts. With a headset jack, the list should
name a headset or external microphone next to the internal one:

```bash
sudo dmesg | grep -A12 'autoconfig for'
```

A machine with the fault lists only the internal microphone, for example `inputs:` followed by `Mic=0x12` and nothing
else. The pins themselves are in the codec's description; a pin marked `[N/A]` (default `0x411111f0`) is declared not
connected:

```bash
grep -hE '^Node 0x(18|19|1a) |Pin Default' /proc/asound/card*/codec#* | grep -A1 '^Node'
```

**The fix: a driver option.** The HD-Audio driver has fixes for known machines ("models"), chosen by an option. For
an ALC283 the model is `alc283-headset`, described as "Headset pin fixups on ALC283"; other codecs have their own, listed
in the kernel's HD-Audio documentation (https://docs.kernel.org/sound/hd-audio/models.html). Set it as an option of the
driver and restart:

```bash
echo 'options snd-hda-intel model=alc283-headset' | sudo tee /etc/modprobe.d/headset-mic.conf
```

```bash
sudo reboot
```

After the restart, the check above lists the headset microphone as well; on the NUC7i7BNH it lists
`Internal Mic=0x12` and `Mic=0x19`. The driver then switches between the two microphones as the headset is plugged in
or out, and PipeWire shows them as the input routes "Microphone" and "Internal Microphone". The codec's description in
`/proc` still prints the BIOS's value for the pin, because the driver keeps its own declaration apart; that one is in
`/sys/class/sound/hwC0D0/driver_pin_configs`. Where `dmesg` needs `sudo`, `journalctl -k -b | grep -A12 'autoconfig
for'` shows the same lines. To undo the fix, delete the file and restart:

```bash
sudo rm /etc/modprobe.d/headset-mic.conf && sudo reboot
```

**If the option does not help: a pin override.** The driver can also take the pin's declaration from a file. The file
names the codec (its vendor and subsystem identifiers, from the first lines of `/proc/asound/card0/codec#0`) and gives
the pin a new default; the example is the ALC283 of the NUC7i7BNH, with pin 0x19 declared a microphone jack on the
front panel:

```bash
printf '[codec]\n0x10ec0283 0x80862068 0\n\n[pincfg]\n0x19 0x02a11040\n' | sudo tee /lib/firmware/hda-jack-retask.fw
```

```bash
echo 'options snd-hda-intel patch=hda-jack-retask.fw' | sudo tee /etc/modprobe.d/headset-mic.conf && sudo reboot
```

The value `0x02a11040` reads, from the left: a jack (`0`), external on the front panel (`2`), a microphone input
(`a`), a 3.5 mm connector (`1`), black (`1`), with presence detection (`0`), in association 4, position 0 (`40`). A
pin override declares the contact only. A combination jack also needs the codec switched between the two headset
wirings (CTIA and OMTP), which the override does not do, so its microphone may work with one kind of headset only; try
the driver option first. The file's form is the kernel's "Early Patching" (https://docs.kernel.org/sound/hd-audio/notes.html),
and the graphical tool `hdajackretask` (package `alsa-tools-gui` on Ubuntu and Debian) changes pins on the running
codec, to try a value before writing it into the file. To undo, delete both files and restart.

### 5. A math font for the formulas (suggested)

The pages write their formulas (the equations in the information bubbles and the Impedance page's correction equation)
in MathML, which the browser lays out with a math font: a font with an OpenType MATH table, which also holds the taller
brackets, braces and radicals a formula needs. Windows has one, Cambria Math. A Linux desktop often has only Noto Sans
Math, with which the browser draws the formulas but does not stretch their brackets and braces to their contents, so a
correction equation reads poorly. Installing a full math font is suggested, not required: the pages name Cambria Math,
STIX Two Math, Latin Modern Math and Noto Sans Math in that order and use the first one installed, and the browser's own
choice when none is. The program ships no math font. The font is needed on the computer whose browser shows the pages:
opened from another computer (at the machine's network address or over an SSH tunnel), the pages take that computer's fonts, Cambria Math
on Windows, and the Linux machine running the program needs none.

Ubuntu and Debian (Latin Modern Math):

```bash
sudo apt install -y fonts-lmodern
```

Fedora (STIX Two Math):

```bash
sudo dnf install -y stix-fonts
```

Arch Linux and Manjaro (Latin Modern Math):

```bash
sudo pacman -S --needed otf-latinmodern-math
```

Restart the browser after installing; `fc-list | grep -i math` lists the math fonts the system has.

### 6. Wi-Fi power saving, when the page is opened over Wi-Fi (suggested)

A wireless card that saves power sleeps between packets, so a page opened from another computer over Wi-Fi waits up to
a few hundred milliseconds whenever little is being sent. On the Linux machine of these notes the idle round trip went
from 69 ms on average (303 ms at worst) to 7 ms (71 ms) with NetworkManager's power saving off; a cable gave 2 ms
(8 ms). The live traces keep the card awake, but a click on a quiet page waits for it. On a computer on mains power,
switch it off for every Wi-Fi connection:

```bash
printf '[connection]\nwifi.powersave = 2\n' | sudo tee /etc/NetworkManager/conf.d/wifi-powersave-off.conf
```

```bash
sudo systemctl restart NetworkManager
```

or for one connection only (`nmcli connection show` lists the names; 2 means off, 3 on):

```bash
sudo nmcli connection modify "<connection name>" 802-11-wireless.powersave 2 && sudo nmcli connection up "<connection name>"
```

The file in `conf.d` is read after Ubuntu's own `default-wifi-powersave-on.conf` (the names are read in alphabetical
order), so it wins without that file being edited. `iw dev <device> get power_save` (package `iw`) shows the state.

### 7. The Topping E2x2: its playback started first (with an E2x2)

Under Linux the Topping E2x2 now and then inserts two USB packets of silence into its playback, 250 µs at 192 kHz, and
every later output sample then reaches the converters that much later: the lock-in's phase steps, and the alignment
that the FRA and the generator's trigger share moves (e2x2_frame_drops.md, Sections 1 and 5). It happens when Linux's
USB audio driver starts the playback after the first captured packets and keeps only about one transfer of 1 ms queued
ahead of the bus, as it does by default for an interface of the E2x2's kind; whether the interface's firmware or the
timing of the computer's USB controller then lets the device's playback buffer run dry is open (e2x2_frame_drops.md,
Section 11). The driver's flag `playback_first` starts the playback with the capture instead and keeps about 12 ms of
playback queued ahead of the bus for the whole stream. With the flag
the E2x2 had no playback slip in 22 openings, 5.8 hours in all, while 8 of 8 openings of a control without it, on the
same evening, slipped (e2x2_frame_drops.md, Sections 8.11, 8.12, 8.14 and 8.16). The flag applies to the E2x2 alone,
for every program that uses it; the kernel sets the same flag by itself for some interfaces of BOSS, Pioneer DJ and
Behringer. Other interfaces need nothing, and under Windows the E2x2 runs through Topping's driver, which the flag
does not concern (e2x2_frame_drops.md, Section 10).

How the flag is given depends on the kernel, which `uname -r` names:

| Kernel | The option | Read | The device's own flags |
|---|---|---|---|
| 6.18 and newer | `quirk_flags=152a:8752:playback_first` | When the E2x2 is detected; it can also be written while the system runs | Kept: the option adds to them |
| 5.15 to 6.17 | `vid=0x152a pid=0x8752 quirk_flags=0x8010` | When the driver is loaded, at the start | Replaced, so the number carries the built-in `dsd_raw` (0x8000) besides `playback_first` (0x10) |
| Older than 5.15 | None | | |

From 6.18 the option is text, entries of the form `VID:PID:flags` (`sound/usb/quirks.c`,
`snd_usb_init_quirk_flags_parse_string`); before, it is a number for each of the driver's card slots
(`sound/usb/card.c`, `quirk_flags`), and `vid` and `pid` reserve the first slot for the E2x2, which other interfaces
then pass over. `playback_first` is bit 4 and `dsd_raw`, which the driver's table gives every device of the vendor
152a, bit 15 (`sound/usb/usbaudio.h`, `QUIRK_FLAG_PLAYBACK_FIRST` and `QUIRK_FLAG_DSD_RAW`; `quirks.c`, the entry
`VENDOR_FLG(0x152a, ...)`). The source is Linux's, https://github.com/torvalds/linux/tree/v7.0/sound/usb, and
`v6.17` in the address gives the older form.

**With the script.** `frontend/tools/e2x2-playback-first.sh` does the commands below for the running kernel, run
from the repository's folder. `status` needs no root and tells what is set now and what is set for the next start.
`enable` writes the file of driver options, and `enable --now` also sets the option in the running driver and detects
the E2x2 afresh (6.18 and newer). `verify` detects the E2x2 afresh with the driver's debug messages on and reports
whether the driver applied the flag (6.18 and newer), and `disable`, with `--now` likewise, removes it. The script asks
for the password through `sudo` itself, keeps other devices' entries of the option, refuses values it did not write
unless given `--force`, does not detect the E2x2 afresh while one of its streams is open, and with `--dry-run` only
prints what it would change:

```bash
sh frontend/tools/e2x2-playback-first.sh status
```

```bash
sh frontend/tools/e2x2-playback-first.sh enable --now
```

```bash
sh frontend/tools/e2x2-playback-first.sh verify
```

The commands it runs are these.

**For good.** A file of driver options, read at every start. Kernel 6.18 and newer:

```bash
echo 'options snd-usb-audio quirk_flags=152a:8752:playback_first' | sudo tee /etc/modprobe.d/e2x2-playback-first.conf
```

Kernel 5.15 to 6.17:

```bash
echo 'options snd-usb-audio vid=0x152a pid=0x8752 quirk_flags=0x8010' | sudo tee /etc/modprobe.d/e2x2-playback-first.conf
```

```bash
sudo reboot
```

**To try it without a restart (6.18 and newer).** The option can be written while the system runs and applies when
the E2x2 is next detected, so the E2x2's USB cable is unplugged and plugged in again afterwards. `printf` writes the
text without the newline that `echo` adds, which the driver would take as part of the flag's name:

```bash
printf '152a:8752:playback_first' | sudo tee /sys/module/snd_usb_audio/parameters/quirk_flags; echo
```

On a machine reached over SSH, withdrawing the E2x2's USB authorization for two seconds detects it again without
touching the cable:

```bash
for d in /sys/bus/usb/devices/*; do if [ "$(cat "$d/idVendor" 2>/dev/null):$(cat "$d/idProduct" 2>/dev/null)" = 152a:8752 ]; then echo 0 | sudo tee "$d/authorized"; sleep 2; echo 1 | sudo tee "$d/authorized"; fi; done
```

A setting made this way is gone after the next restart. It is cleared by writing an entry that names no device, then
detecting the E2x2 again; writing a number such as 0 would select the older meaning and replace the device's own
flags instead:

```bash
printf ';' | sudo tee /sys/module/snd_usb_audio/parameters/quirk_flags; echo
```

**Checking it.** The driver reports how it starts the playback in its debug messages, at every kernel from 5.15
(`sound/usb/endpoint.c`, `snd_usb_endpoint_start`). Switch them on, start a measurement on the E2x2, read the log, and
switch them off:

```bash
echo 'module snd_usb_audio +p' | sudo tee /sys/kernel/debug/dynamic_debug/control
```

```bash
sudo dmesg | grep -E "URBs submitted for EP 0x1|implicit fb sync" | tail -4
```

```bash
echo 'module snd_usb_audio -p' | sudo tee /sys/kernel/debug/dynamic_debug/control
```

With the flag the playback's start reads "12 URBs submitted for EP 0x1", endpoint 0x1 being the E2x2's playback;
without it, "No URB submission due to implicit fb sync". From 6.18, a detection of the E2x2 while the messages are on
also prints "From module param apply quirk flag playback_first for device 152a:8752" (`quirks.c`,
`snd_usb_apply_flag_dbg`).

**Undoing it.** Delete the file and restart:

```bash
sudo rm /etc/modprobe.d/e2x2-playback-first.conf && sudo reboot
```

## Building and checking on Linux

From this folder, configure and build with the Linux presets. The default target builds the engine program;
`diagnostics` builds the check programs and `libshm_access.so`, the helper library of the Python checks
(`notes/framework/interfaces.md`, Section 7.2):

```bash
cmake --preset linux-release
cmake --build --preset linux-release
cmake --build --preset linux-release --target diagnostics
```

Run the check programs, which need no sound card:

```bash
cd ~/soundcard-engine-build/linux-release && ./core_checks && ./command_checks && ./dsp_checks && ./fft_checks && ./simd_checks && ./meters_checks && ./pass_checks && ./zoom_checks && ./asio_core_checks && ./platform_checks
```

The preset `linux-debug` builds without optimisation and `linux-tsan` with ThreadSanitizer.

### Running the engine on Linux

With no option the engine opens the first sound card exclusively, both ways, through its own ALSA device
(`hw:CARD=<card>,DEV=0`). PipeWire, or another sound server, must not be using that card then; PipeWire lets an idle card
go after a few seconds, and the engine says so if the card is busy. To share the card with the desktop instead, open
both streams through the sound server's default device:

```bash
~/soundcard-engine-build/linux-release/engine
```

```bash
~/soundcard-engine-build/linux-release/engine --capture-shared --render-shared
```

The cards and their devices are listed by `aplay -l` and `arecord -l` (package `alsa-utils`). At start the engine prints
whether its audio threads got real-time priority (`--rt-priority`, 80 by default, 0 for normal priority). Ctrl+C, or
`kill -INT` or `kill -TERM` of its process, stops it.

An engine built with FFTW (`ENGINE_FFTW`; `build.sh` and `build.ps1` link the dependency folder's, BUILDING.md) prints
`FFT: FFTW 3.3.10 (...), reused plans from the wisdom, wisdom in <file> (measured by the launcher; the engine measures
nothing)` at start. The engine never measures an FFT plan while it runs (`notes/framework/framework_plan.md`, Section
98): the package's launcher, before it starts the engine, measures the fastest way to transform every power of two
from 16 to 1048576 points that the wisdom file lacks, once per computer (about 0.1 s at a few thousand points and 10 to
13 s at 524288 each, about a minute in all the first time), and keeps it in the wisdom file (`fftw-wisdom.txt` in
`soundcard-engine` under `%LOCALAPPDATA%` on Windows, `~/.cache` on Linux; `--fftw-wisdom FILE` names another for both),
which the engine and the gateway read. It measures with the package's FFT library in `bin/`, `scmfft`, the one the
engine and the gateway load, on a thread of its own, so that Ctrl+C meanwhile ends it at once; a later start finds
every length there and goes on at once, and `soundcardlab --measure-fft` measures alone (Section 178.6). A spectrum
length the wisdom lacks, as with an engine started by hand or by `start.ps1` and `start.sh` before the launcher ever
measured, or in a development build, which has no FFT library of its own to measure with, is planned by FFTW's
estimate, at once and 1.17 to 1.36 times slower to run, and the engine says so on its console. `--fftw-wisdom off`
estimates every plan (`src/fft.h`).

### Starting both on Linux

`start.sh` at the repository's root starts the engine and the gateway from the preset builds and opens the page; Ctrl+C,
closing the terminal, or either program ending stops both, each as on its own Ctrl+C (the engine ramps its output
down; the gateway closes its pages), and one that has not stopped 10 s later is ended outright. An engine that already
runs is used and left running. It needs `setsid` (package util-linux) and finds `pgrep` (procps) and `xdg-open`
(xdg-utils) when they are there; a missing one is named with what it costs.

```bash
./start.sh --shared
```

`--port`, `--local-only`, `--host`, `--ipv6`, `--no-browser`, `--preset` (another preset build) and `--engine-arg ARG`
(repeated) work as for the package's launcher; `./start.sh --help` lists them.

### The gateway on Linux

The gateway builds with its own presets in `../gateway`:

```bash
cd ../gateway && cmake --preset linux-release && cmake --build --preset linux-release
```

```bash
~/soundcard-gateway-build/linux-release/gateway
```

It listens on every network interface (port 8765, or the first free one after it: `--port-tries`) and prints at start
the addresses where the page is opened, so another computer opens it at `http://<the machine's address>:8765/`. The
gateway asks for no password, so every device on that network can control the instrument. `--local-only` keeps it to
the machine itself (127.0.0.1); an SSH tunnel then reaches it from another computer (`ssh -L 8765:127.0.0.1:8765
<user>@<machine>`, then open `http://127.0.0.1:8765/` there). A firewall such as ufw or firewalld may need the port
opened.

Several copies of the program can run on one computer, one for each sound card or several on one card in shared mode
(`notes/framework/framework_plan.md`, Section 148): the engine's `--instance K` (1 to 100, 1 by default) names its
directory mapping `/scm-<uid>-engine-K` (`Local\scm-engine-K` on Windows) from instance 2 on, so that the gateway
started with the same `--instance K` finds it and no other; on Windows it also keeps its own journal of the
enhancements it switched off. The launcher numbers the copies it starts by itself.

### The Python checks on Linux

The checks in `frontend/checks` need Python 3 with NumPy, SciPy, aiohttp and psutil, and the render checks a headless
Google Chrome or Chromium (`SCM_BROWSER` names another). They find the engine and the gateway in the preset build
folders above (`SCM_ENGINE_BIN` and `SCM_GATEWAY_BIN` name others). They were run with Python 3.14 from Anaconda; the
distribution's own Python (3.12 on Ubuntu 24.04) with its packages has not been tried yet. On Ubuntu or Debian:

```bash
sudo apt install -y python3-numpy python3-scipy python3-aiohttp python3-psutil
```

```bash
python3 ../frontend/checks/layout_check.py
```

Most live checks, and so the end-to-end suite, need a pass-through from the output to the input: they play a tone on the
output and look for it on the input. Connect output 1 to input 1 with a cable, split with a Y-cable to input 2 as well,
at a loop gain of at least -40 dB at 1 kHz that does not clip the inputs. Without it they fail where they look for the
tone; that is the missing loop, not the port. The page logic checks (`frontend/checks/*.js`) run with Node.js
(`sudo apt install -y nodejs`).

## Running

`engine --help` lists the engine's options. A value that would crash the engine, reach undefined behaviour or leave it
stuck is refused at start, with a line naming the option and exit code 2: a `--buffer-ms` or `--queue-ms` that is not
finite or lies outside 0 to 10^9 ms (their counts of 100 ns and of frames are 64-bit integers), a `--ring-seconds`
outside 0 to 10^9 s (the ring's frames are rounded up to a power of two in 64 bits; a ring shorter than one packet, 0
included, is refused when the stream opens), a `--ramp-ms` outside 0 to 5 x 10^6 ms (its frames are a 32-bit integer at
up to 768 kHz), a `--poll-ms` outside 0 to 2^31 - 1 (the timer's period is a 32-bit integer), and a `--pilot-search-s`
outside 0 to 10^6 s (the bound Align time has too, keeping the frame counts inside 64 bits). Every other value is taken
as before, odd or not; text that is not a number reads as 0. Only the crash cases are refused here: whether a value
makes sense is for the application to judge. `frontend/checks/options_check.py` checks this. `--pilot-search-s S` makes
the FRA's stepped runs and Align delay search for their pilot over the streams' buffering plus S seconds, 0.5 by
default; a path longer than that, such as through a wireless link, needs a larger S
(`notes/framework/framework_plan.md`, Section 89.9).

Build any archived tools you need before running them.

```powershell
cmake --build --preset msvc-debug --target device_lister fft_demo loopback_probe
& "$env:LOCALAPPDATA\soundcard-engine-build\msvc-debug\device_lister.exe"
```

```powershell
& "$env:LOCALAPPDATA\soundcard-engine-build\msvc-debug\fft_demo.exe" --exclusive --event --seconds 10
```

`fft_demo --help` lists the options: the endpoint, exclusive or shared mode, event- or timer-driven waiting, rate,
channels and format, buffer and poll interval, FFT length, overlap and window, run time, ring length, the position
tolerance and whether repeated packets are kept, the test source with tones, noise and injected faults, and the output
folder. With `--out DIR --raw`, the [Welch reference check](diagnostics/welch_reference_check.py)
compares the demo's spectrum with SciPy's.
Exclusive mode takes the input away from every other program while the demo runs.

Two driver behaviours seen on a built-in microphone in exclusive event-driven mode are handled by the ingest:
positions that jitter by a few tens of frames (taken as jitter within the tolerance, 1 ms by default) and packets
repeated bit for bit with an invented position (dropped). Both are counted and printed, and the block log written with
`--blocks` shows every one of them; the plan's Section 16 has the measurements. A third behaviour, seen in
timer-driven exclusive mode during the loopback tests, is a whole buffer of stale frames handed over a fraction of a
millisecond after the previous packet. The time rule drops such a packet when its position advance and its time stamp
disagree by more than a tolerance (5 ms in the demo and the probe), and fills the frames the device really lost with
zeros, so that the index stays on the device's clock (the plan's Sections 4 and 18).

```powershell
& "$env:LOCALAPPDATA\soundcard-engine-build\msvc-debug\loopback_probe.exe" --queue-ms 20 --out C:\temp\probe_run
```

`loopback_probe --help` lists the options: the two endpoints, shared or exclusive mode for each, event- or
timer-driven waiting, the device period, the output queue, the stimulus level and the level limit, the stepped sine's
steps, settling time, measuring window, ramps and gaps, the noise bursts, the input channel, the recorded reference on
a second input, and a deliberate stall of the render thread. The output folder must exist; the probe writes the
response per step, a summary, the correlation curves and both block logs. On a laptop it plays through the built-in
loudspeakers, so it is audible.

## Drivers: WASAPI, and ASIO® in a build with it

The engine uses WASAPI, which reaches a USB interface through the Windows driver stack: the maker's own driver if it is
installed, which takes precedence, and otherwise the USB Audio 2.0 class driver (`usbaudio2.sys`) that Windows ships
since Windows 10 version 1703 ([USB Audio 2.0 drivers](https://learn.microsoft.com/en-us/windows-hardware/drivers/audio/usb-2-0-audio-drivers)).
No ASIO SDK is needed for it.

ASIO comes under the ASIO SDK's GPLv3 option, which needs no agreement with Steinberg. A build that includes it is
distributed under GPLv3, with its source. To make one:

1. The SDK's host files, version 2.3.5, are in `third_party/asiosdk/`; its `SOURCE.md` says where they come from and
   under which licences, so a build needs no download.
2. Build with `build.ps1 -Asio on` at the repository's root, or configure with the preset `msvc-asio-debug` (or set
   `ENGINE_WITH_ASIO=ON` and, for another copy of the SDK, `ASIO_SDK_DIR`). The option compiles the SDK's host files
   into the library `asio_sdk`, which the Windows audio layer links, and defines `SCM_ASIO` for its code. The Windows
   package is built with it.
3. Under GPLv3 the name ASIO and its logo are optional, but where they are used Steinberg's trademark rules apply, as
   under its own licence: no "ASIO" in the product name, the sentence "ASIO is a registered trademark of Steinberg
   Media Technologies GmbH." in the credits and documentation, and the ASIO logo in the dialog that switches ASIO on.
4. Built: the control thread, the driver list and the probe `asio_probe` (`--driver`, `--size`, `--rate`,
   `--run SECONDS`), a development build's tool that a release build does not compile (`ENGINE_ASIO_PROBE`, off in the
   preset `package-windows`), and the ASIO stream (`src/asio_stream.h`), whose work at each buffer switch is the
   portable core `src/asio_core.h`. `asio_core_checks` checks the core with a simulated driver on every platform, and
   `asio_stream_check` (in the diagnostics) runs the stream on a real driver. The device list offers each driver as
   "ASIO: " and its name, and codes 60 and 64 with the mode 3 move both streams onto it and off it, with its buffer size
   (the pages' Settings dialog; `notes/framework/interfaces.md`, Section 17.6). `engine --asio NAME` (with
   `--asio-size N`) starts on that driver. ASIO is a registered trademark of Steinberg Media Technologies GmbH.

## Next steps

1. The recorder and the text log (step 3 of the plan), once the sample format and the recording format are chosen.
2. The ThreadSanitizer build in WSL2.
3. A run of the device lister, the demo and the loopback probe on a USB audio interface, with a cable from an output
   to an input: the offset over hours and across restarts, the reference recorded on a second input, and the time
   rule against real stale buffers if they come.
4. The sweep as the next kind of generator source, then the maximum-length sequence, sampled waveforms and the
   playback ring for signals computed by a client.
