r"""The Linux port planned in the documents: framework_plan.md Section 37 (designs, times on ALSA, the platform layer,
the gateway, the checks, the decisions), interfaces.md Section 27 (names, clocks, identifiers, the stream status and
the commands on Linux, the gateway), and engine/README.md (setting up a Linux machine and building on it). Every
anchor is checked before any file is written. Run from the repository root: python edit_docs_linux_plan.py ."""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])

PLAN = r"""## 37. The engine and the gateway on Linux

Section 36 set the target of the compiled gateway as a small Linux machine with ALSA, its pages opened from another
device, and left the Linux side of the engine for later (Table 73). A Linux computer is now available for the work: an
x86-64 machine with Ubuntu 24.04, an Intel HDA codec (ALC283) whose jack holds a headset, and PipeWire running as the
desktop's sound server. It has no cable from an output to an input, so the checks that need a tone heard fail there
for want of a loopback, not of the code. This section plans the port as the user decided it (Table 77).

The first check that Section 36 asked for has run. The portable core of the engine (`engine_core`, everything but the
WASAPI streams, the named mappings and the host) and its five check programs were built with gcc 13.3 on that machine
without a change, and all five pass: `core_checks`, `command_checks`, `dsp_checks`, `meters_checks` and `pass_checks`.
The port is therefore the platform layer alone: the audio streams and devices, the shared memory, the clock, the
threads' priority, the console's stop, and the gateway's own Windows code.

### 37.1 One ALSA layer for both modes

The engine opens a stream in one of two modes (Section 17): exclusive, where it owns the device and its format, and
shared, where the operating system mixes it with other programs. ALSA's PCM interface gives both with the same calls.
Opened by the card's own name, `hw:CARD=<card>,DEV=<device>`, a PCM is the card itself, as WASAPI's exclusive mode is.
Opened as `default`, the PCM is PipeWire's ALSA plugin, which hands the samples to PipeWire, as WASAPI's shared mode
hands them to the Windows audio engine. One library, `libasound`, therefore serves both modes, and the layer it needs
is the counterpart of the WASAPI files it replaces (Figure 92).

![Figure 92](figures/framework_linux_alsa.png)

*Figure 92. The chosen design: one ALSA layer, which opens the card itself for exclusive use and PipeWire's ALSA plugin
for shared use. Drawing: `scripts_archive/fig_linux_port.py`.*

A native PipeWire stream (`pw_stream`) fits the desktop best: it can target any of PipeWire's nodes by name, shows in
the desktop's sound settings, and takes PipeWire's own latency settings. It is also a second interface, larger than
ALSA's, whose data arrive in callbacks on PipeWire's own thread, so the engine's capture loop, which waits and reads
in a thread of its own, would be turned inside out (Figure 93). A portable library such as PortAudio or miniaudio
would cover both and other systems as well, but it hands over buffers without the device positions and the
discontinuity flags that the ingest's rules for gaps, repeats and times (Section 4) rely on (Figure 94).

![Figure 93](figures/framework_linux_pipewire.png)

*Figure 93. The limited design: a native PipeWire stream for both modes. Drawing: `scripts_archive/fig_linux_port.py`.*

![Figure 94](figures/framework_linux_portable.png)

*Figure 94. The rejected design: a portable audio library, which hides the positions and discontinuities the ingest
uses. Drawing: `scripts_archive/fig_linux_port.py`.*

While PipeWire uses a card, the card's own PCM is busy and opening it fails. PipeWire suspends a node it has not used
for a few seconds (5 s by default), so a card the desktop is not playing to can be opened exclusively; a card the
desktop holds must be released first, which PipeWire allows through the device reservation protocol on D-Bus
(`org.freedesktop.ReserveDevice1`), as JACK uses it. The first version reports the busy device and leaves the
reservation for later.

### 37.2 Positions and times on ALSA

For every packet the ingest needs the device position of its first frame, the time that frame was captured, in units of
100 ns, and flags for a discontinuity, a silent packet and a doubtful time stamp (Section 4, `ingest_packet`). WASAPI
gives all three with the packet. ALSA gives them as follows.

The position is the count of frames the stream has read since it started, kept by the layer. ALSA reports a lost
stretch as an xrun: the read fails with `-EPIPE`, the stream is prepared and started again, and the frames lost in
between are not counted. The layer then marks the next packet as a discontinuity, and the ingest starts a new session
(Section 4), as it does after a WASAPI discontinuity.

The time comes from the stream's time stamp. Set to the monotonic clock (`snd_pcm_sw_params_set_tstamp_type` with
`SND_PCM_TSTAMP_TYPE_MONOTONIC`), `snd_pcm_htimestamp` returns the number $a$ of frames available to read and the time
$t$ at which the hardware pointer last moved, when the newest of those frames had just been captured. The first of the
$a$ frames was captured $a$ frame periods earlier:

$$
t_0 = t - \frac{a}{f_s}, \tag{118}
$$

where $t_0$ is the capture time of the packet's first frame, $t$ the time stamp, $a$ the frames available at that time
and $f_s$ the sample rate. With $a = 480$ frames at $f_s = 48$ kHz, $t_0 = t - 480/48\,000 = t - 10$ ms.

For an output, the engine needs the play position, the frame the speaker is playing now (Section 18). ALSA's
`snd_pcm_delay` gives the frames $d$ written but not yet played, so

$$
p_\mathrm{play} = w - d, \tag{119}
$$

where $w$ is the count of frames written since the stream started and $d$ the delay. A render loop that keeps $q$
frames queued writes whenever $d < q$; an xrun on output (`-EPIPE` on writing) means the device ran dry, and the frames
it played as silence are skipped in the generator's time line (`output_skip`), as on WASAPI.

Both times are taken on `CLOCK_MONOTONIC`, converted to 100 ns, so the time rule's tolerances keep their meaning. The
tolerances were tuned on WASAPI's positions (Table 73) and are checked again on ALSA's.

### 37.3 The platform layer

The other Windows parts of the engine have small counterparts (Table 73):

1. **Shared memory.** A named file mapping becomes a POSIX shared-memory object, created with `shm_open` and mapped with
   `mmap`. Windows' names are private to a login session (`Local\scm-…`); `/dev/shm`, where Linux keeps the objects, is
   shared by the machine's users, so the Linux names carry the user's id, `/scm-<uid>-…`, and each user has an engine
   of their own (interfaces.md, Section 27.1). The objects are created for the owner alone (mode 0600) and removed with
   `shm_unlink` when the engine stops.
2. **The clock.** The performance counter becomes `CLOCK_MONOTONIC`; the start time in UTC comes from `CLOCK_REALTIME`,
   counted from 1601 as on Windows.
3. **Priority.** MMCSS's "Pro Audio" task becomes `SCHED_FIFO` for the capture and render threads. The user chose to
   allow it through the `audio` group's limit (engine/README.md): members may raise threads to priority 95 and lock
   their memory. The threads take a priority below that limit, so that the kernel's own threads for the sound card's
   interrupts keep theirs; the value is a setting (`--rt-priority`), and its cases are in Table 77. Without the right
   to raise priority, the threads run at normal priority and the engine says so at start.
4. **The console.** `SetConsoleCtrlHandler` becomes handlers for `SIGINT` and `SIGTERM`, which set the same stop flag;
   COM's three start calls fall away.
5. **Devices.** The device list (Section 17.6) lists each card's PCM devices from ALSA's control interface for
   exclusive use, and PipeWire's default once per direction for shared use, with the formats each card's hardware
   accepts.
6. **Windows' processing.** Linux applies no system effects to a PCM, so the raw mode and the effects switch (Section
   17) have nothing to do: their fields stay zero and their commands are refused with a note.
7. **The volume.** The user chose to watch the volume on Linux as on Windows (Section 29.1): ALSA's mixer gives the
   card's own volume for an exclusive stream, and PipeWire's control plugin gives the desktop's volume for a shared
   one, read once a second into the same fields.

### 37.4 The gateway and the recorder

The compiled gateway keeps its Windows code in `#ifdef _WIN32` blocks of eight files (Section 36.7): opening the
engine's mappings, the data folders, starting and stopping the recorder, and the console. Their Linux counterparts are
`shm_open` and `mmap`, the folders under the user's home, `fork` and `exec` for the recorder with `SIGTERM` as its stop,
and signal handlers. CivetWeb and yyjson build on Linux as they are.

The pages are opened from another device. The user chose a listening address as an option, `--host`: the default stays
the machine itself (127.0.0.1), and `--host 0.0.0.0` listens on every network interface. The gateway asks for no
password, so with that option every device on the network can open the pages and control the instrument; it belongs on
a trusted network only.

### 37.5 Checks on Linux

The engine's five check programs run on Linux already (above). The Python harness that drives the live checks attaches
to the engine's mappings through the check library (`frontend/scm_client`), which opens POSIX objects in `/dev/shm` on
Linux. The render checks start a headless browser: Microsoft Edge on Windows, Google Chrome on the Linux machine.

### 37.6 Setting up a Linux machine

`engine/README.md` lists the steps: the packages to install, the `audio` group and its limit for real-time priority, a
build folder on a larger drive, and the build and check commands.

### 37.7 Decisions

*Table 77. The decisions of the Linux port, with their cases.*

| Decision | Cases | Consequence |
|---|---|---|
| The audio layer | ALSA for both modes: the card itself for exclusive use, PipeWire's ALSA plugin for shared use. Decided | One library, the counterpart of the WASAPI layer; positions and discontinuities as the ingest needs them |
| | A native PipeWire stream for both modes | The best desktop fit; a second, larger interface whose callbacks turn the capture loop inside out |
| | ALSA first, PipeWire later | ALSA now, a native PipeWire layer planned beside it |
| | A portable library (PortAudio, miniaudio) | Hides positions and discontinuities; rejected |
| Real-time priority | The `audio` group's limit (rtprio 95, memory locked), the engine setting `SCHED_FIFO` itself. Decided | An administrator's step once (engine/README.md); no service involved |
| | RealtimeKit over D-Bus | No administrator's step; a moderate priority under a time budget |
| | Normal priority | Nothing to set up; larger buffers cover the scheduling jitter |
| The threads' priority | 80, below the limit of 95 and above the sound card's interrupt threads (50). As built first | Audio before the rest of the system, interrupts still first |
| | 50, equal to the interrupt threads | Round-robin with them; less jitter for them, more for audio |
| | 95, the limit | The most for audio; any other real-time thread of the user's comes second |
| Opening the pages | `--host`, listening on the machine itself by default and on the network when asked. Decided | No password: with `--host 0.0.0.0` every device on the network can control the instrument |
| | An SSH tunnel only | Nothing exposed; each page opened through the tunnel |
| The volume | ALSA's mixer: the card's volume for exclusive streams, PipeWire's for shared ones. Decided | The calibration's warning works on Linux as on Windows |
| | Off on Linux | The volume fields stay unknown |
| Shared mode's device | PipeWire's default sink and source only. As built first | The desktop's sound settings choose the device |
| | Any PipeWire node, by name | Needs PipeWire's node names, from its own interface or the device reservation of Section 37.1 |

"""

IFACE = r"""## 27. The engine and the gateway on Linux

What the earlier sections say about Windows' names, clocks and devices, on Linux (framework_plan.md, Section 37).

### 27.1 The names of the mappings

On Linux a mapping is a POSIX shared-memory object, which `shm_open` creates in `/dev/shm` and `mmap` maps with
`MAP_SHARED`. Its name is the Windows name with `/scm-<uid>` in place of `Local\scm`, where `<uid>` is the user's
numeric id (`getuid`): the directory mapping is `/scm-<uid>-engine` (Section 3), the control mapping
`/scm-<uid>-ctl-<pid>-<start>`, a stream `/scm-<uid>-str-<pid>-<start>-<slot>`, and so on (`kNamePrefix` in
`engine_host.h`). Windows' `Local\` names are private to a login session; `/dev/shm` is shared by all users, so the
user's id keeps each user's engine apart. The engine creates the objects with mode 0600, for the owner alone, and
removes them with `shm_unlink` when it stops.

A client opens a mapping with `shm_open(name, O_RDWR, 0)` and takes its length from `fstat`; from Python it opens the
file `/dev/shm/<name without the leading slash>` and maps it with `mmap.mmap(fd, length)`. The rules of Section 2 hold
unchanged, and so does the directory's record (Section 3).

### 27.2 Clocks

The times that the earlier sections give in units of 100 ns from the performance counter (`qpc_100ns` in block records
and events, the packets' time stamps) are times of `CLOCK_MONOTONIC` in units of 100 ns on Linux. The engine's start,
`engine_start_utc_100ns`, stays UTC in units of 100 ns since 1601, from `CLOCK_REALTIME`.

### 27.3 Endpoint identifiers

An endpoint's identifier (Section 17.6, the device list's `id`; the `text` of codes 60 and 64) is an ALSA PCM name:
`hw:CARD=<card>,DEV=<device>` for a PCM device of a card, `<card>` the card's id as `/proc/asound/cards` gives it (for
example `PCH`), opened directly in exclusive mode; and `default`, PipeWire's default sink or source, in shared mode.
The device list holds each card's PCM devices per direction, with `exclusive_formats` the formats its hardware accepts
and `mix_rate` and `mix_channels` zero, and PipeWire's default once per direction, with PipeWire's rate and channels.
Shared mode takes `default` only; a card's identifier with shared mode is refused.

### 27.4 The stream status and the commands that do not apply

- `share_mode` is 0 for a card opened directly and 1 for PipeWire's PCM; `wait_mode` 0 waits on the PCM's
  descriptors (`poll`), 1 sleeps the poll interval.
- `raw_supported`, `raw_active`, the effects fields and `processing_mode` are zero, and `sysfx_value` is −1: Linux
  applies no system effects to a PCM.
- The volume fields (Section 22.1) come from ALSA's mixer: for a card, its mixer's `Master` (or `PCM`) element for
  playback and `Capture` for capture, with `volume_hardware` 1; for PipeWire's PCM, PipeWire's control plugin, with
  `volume_hardware` 0. `volume_db` is the mixer's level in dB and `volume_scalar` the control's value over its range.
- Codes 61 and 62 (`SYSFX_DISABLE`, `SYSFX_RESTORE`) are refused; code 60's processing choice 1 is the same as 0.
- The capture and render threads run with `SCHED_FIFO` at the priority `--rt-priority` (80 by default) when the user's
  limit allows it, and at normal priority otherwise; the engine prints which at start.

### 27.5 The gateway

- `--host <address>` sets the address the gateway listens on, 127.0.0.1 by default. With `0.0.0.0` it listens on every
  network interface, and every device on that network can open the pages and control the instrument: the gateway asks
  for no password.
- The recorder runs as a child process started with `fork` and `exec`; `SIGTERM` is its stop, in place of the named
  event `Local\scm-rec-stop-<pid>`, and it closes its files as it does on that event.
- The data folder defaults to `soundcard-recordings` in the user's home, as on Windows.
- The page's accent colour is the fallback of Section 9, since Linux has no system accent to read.

"""

README_LINUX = r"""## Setting up a Linux machine

The engine and the gateway build on Linux with gcc, CMake and Ninja (framework_plan.md, Section 37). These steps set up
an Ubuntu 24.04 machine; other distributions name the packages alike.

1. **Packages.** CMake, Ninja, git and pkg-config build the programs; the ALSA headers are those of the audio layer, the
   D-Bus headers those of the optional real-time service, and the HDF5 headers those of the gateway's HDF5 export.

   ```bash
   sudo apt update
   sudo apt install -y cmake ninja-build git pkg-config libasound2-dev libdbus-1-dev libhdf5-dev
   ```

2. **Real-time priority.** The capture and render threads ask for real-time priority (`SCHED_FIFO`), which Linux gives
   only to users allowed it. Add the user to the `audio` group and let the group raise threads to priority 95 and lock
   memory:

   ```bash
   sudo usermod -aG audio "$USER"
   printf '@audio - rtprio 95\n@audio - memlock unlimited\n' | sudo tee /etc/security/limits.d/95-audio-rt.conf
   ```

   The limit applies from the next login (a new SSH session counts). Check it there: `ulimit -r` prints 95 and
   `id -nG` lists `audio`. Without it the engine runs at normal priority and says so.

3. **A build folder on another drive (optional).** The presets build into `~/soundcard-engine-build` and
   `~/soundcard-gateway-build`. On a machine whose system drive is small, make them links to a folder on a larger drive,
   for example a USB drive formatted as btrfs with compression, which holds build trees in about half the space:

   ```bash
   sudo apt install -y btrfs-progs
   lsblk -o NAME,SIZE,MODEL                     # find the drive, here /dev/sdb with one partition /dev/sdb1
   udisksctl unmount -b /dev/sdb1               # if the desktop mounted it
   sudo mkfs.btrfs -f -L artifacts /dev/sdb1    # erases the drive
   sudo mkdir -p /mnt/artifacts
   echo "UUID=$(sudo blkid -s UUID -o value /dev/sdb1) /mnt/artifacts btrfs noatime,compress=zstd:1,nofail,x-systemd.device-timeout=10s 0 0" | sudo tee -a /etc/fstab
   sudo systemctl daemon-reload && sudo mount /mnt/artifacts && sudo chown "$USER": /mnt/artifacts
   mkdir -p /mnt/artifacts/scm/engine-build /mnt/artifacts/scm/gateway-build
   ln -s /mnt/artifacts/scm/engine-build ~/soundcard-engine-build
   ln -s /mnt/artifacts/scm/gateway-build ~/soundcard-gateway-build
   ```

   `nofail` lets the machine start without the drive. To give the drive up, unmount it, delete its line from
   `/etc/fstab` and run `sudo systemctl daemon-reload`.

## Building and checking on Linux

From this folder, configure and build with the Linux presets, then run the check programs:

```bash
cmake --preset linux-release
cmake --build --preset linux-release --target diagnostics
cd ~/soundcard-engine-build/linux-release && ./core_checks && ./command_checks && ./dsp_checks && ./meters_checks && ./pass_checks
```

The preset `linux-debug` builds without optimisation and `linux-tsan` with ThreadSanitizer. The engine program itself
builds on Linux once its ALSA layer is in place (framework_plan.md, Section 37).

"""

EDITS = {
    "notes/framework/framework_plan.md": [("## References\n", PLAN + "## References\n")],
    "notes/framework/interfaces.md": [("## References\n", IFACE + "## References\n")],
    "engine/README.md": [("## Running\n", README_LINUX + "## Running\n")],
}
out = {}
for rel, edits in EDITS.items():
    t = (ROOT / rel).read_text(encoding="utf-8")
    for old, new in edits:
        if t.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {t.count(old)} times: {old[:60]!r}; nothing written")
        t = t.replace(old, new)
    out[rel] = t
for rel, t in out.items():
    (ROOT / rel).write_text(t, encoding="utf-8", newline="\n")
    print(f"{rel}: written")
