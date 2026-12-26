## 159. On Android the computation and the gateway carry over, and the way to the USB interface sets the effort

The user asked how difficult it would be to bring the engine and the gateway to Android, leaving the pages aside,
since their layout would need rework for a phone's screen. This section takes stock of what each part of the program
needs from the operating system today and what Android has in its place (Section 159.1, Table 379), sets out the two
ways the samples can reach a USB interface on Android and what each gives the measurements (Section 159.2, Table
380), how the programs would run inside an app and find each other's shared memory (Section 159.3), and the order a
port would take, the deciding test first (Section 159.4). Figure 471 shows the parts on Android. Nothing was built or
run for this section: the code was read on main 9d500432, and Android's behaviour is taken from its documentation and
its open source code, read on 25 December 2026 and cited item by item; the findings are kept in
`research_records/android_port/android_facts.md`.

![Figure 471](figures/framework_android_layout.png)

*Figure 471. The program on Android. The pages, the gateway with the recorder and the engine's computation build for
Android as they are; the app's service around them and the engine's audio backend are new, and so, on the other way, is
a USB driver of the program's own. The samples reach the USB interface either through Android's own stack (AAudio, the
audio server, which can resample, mix or process, the USB audio HAL and the kernel's snd-usb-audio) or, dotted,
through the USB host API after Android's audio driver has let go of the interface. Drawing:
`scripts_archive/android_port/fig_android_layout.py`.*

### 159.1 Most of the program needs nothing from the system and builds for Android as it is

The engine has 36,066 lines and the gateway with the recorder 59,466 (both counted on main 9d500432). Almost all of
them compute: the generator, the analyses, the fits, the files' formats and the server's replies are standard C++17
that makes no call into the operating system. What does call into it sits in the engine behind three small interfaces,
`audio.h` (the audio layer), `platform.h` (clocks, sleeping, the stop signals, the stream threads) and `shm.h` (the
named mappings), and in the gateway in some 25 files, most of them with a few lines for Windows and a few for Linux.
Android runs a Linux kernel under its own C library, bionic, so the Linux side of that code is the starting point.
Bionic lacks some of the calls that side makes [AD21], and the audio layer has no counterpart at all: on Android the
audio server drives the sound devices through its HAL, and an app reaches them through AAudio [AD2], or, for USB,
through the USB host API with a driver of its own (Section 159.2). Table 379 goes through each part.

Two things that would have made an ARM build wrong or slow are settled already. A lossy reader of the rings could keep
torn samples on a processor that reorders stores, as ARM processors do; RACE-11 added a release fence after each
count's store, which compiles to nothing on x86 and costs one barrier per publication on ARM (`race_audit.md`,
RACE-11). The engine's vector kernels have NEON versions beside the x86 ones (`vector_kernels.cpp`), which passed their
byte and phase checks under QEMU (`performance_review.md`), and every arm64-v8a device has NEON [AD30]. The FFT falls
back to the vendored pocketfft when FFTW is not built in; FFTW's own NEON kernels cover single precision only, and
Section 158 looks at faster libraries for doubles on ARM.

*Table 379. What each part of the program needs from the operating system today, what Android has in its place, and
what a port changes. Lines counted on main 9d500432.*

| Part | Today, on Linux | On Android | What a port changes |
|---|---|---|---|
| The engine's computation (most of its 36,066 lines) | Standard C++17; NEON kernels beside the x86 ones | The same; NEON on every arm64-v8a device [AD30] | Nothing beyond the build for arm64-v8a with the NDK |
| The engine's audio layer (`audio.h`): ALSA 1,113 lines plus 1,438 of mixer, PipeWire and codec parsing; WASAPI 1,318 and ASIO 1,221 on Windows | The card's own PCM and PipeWire's ALSA plugin | The audio server drives the devices; an app has AAudio [AD1], or the USB host API for a driver of its own (Section 159.2) | A new backend behind `audio.h` about the size of the ALSA one, and the device list through Java |
| The engine's platform services (`platform_posix.cpp`, 181 lines) | Clocks, sleeping, the stop on SIGINT and SIGTERM, real-time priority for ALSA's thread | Clocks and sleeping the same; no console; no documented way to real-time priority for an app's own threads [AD15] | The stop from the app; the real-time thread, where there is one, is AAudio's own (Section 159.2) |
| The named mappings (`shm_posix.cpp`, 147 lines; the gateway's `engine_link.cpp`, 438) | `shm_open` in `/dev/shm`, opened by name | No `shm_open` [AD21]; `ASharedMemory` gives a descriptor that is handed over, not named [AD22] | The lookup by name replaced (Section 159.3) |
| External tools (`tool_run_posix.cpp`, 210 lines) | `posix_spawn` of ALSA and PipeWire tools | None of the tools exists | Left out |
| The crash report (`crash_report.cpp`, 410 lines) | A signal handler with `backtrace()` from `execinfo.h` | `backtrace()` from API 33; below it the NDK's unwinder [AD21] | Nothing from API 33; below it the backtrace through the unwinder |
| The gateway's computation and server (most of its 59,466 lines; CivetWeb, yyjson) | Portable C and C++ | The same; plain HTTP to 127.0.0.1 in the app's own WebView needs a network security configuration that allows it [AD26], and other devices of the LAN need the local-network permission for apps that target Android 17 [AD27] | Nothing beyond the build, the configuration and the permission |
| HDF5 and zlib-ng, both optional | Static libraries that `packaging/build_deps_linux.sh` builds | Cross-compiled for arm64-v8a | Optional: the recorder writes raw, WAV and RF64 without HDF5 |
| The recorder (1,953 lines) | A process of its own that the gateway starts with `posix_spawn` | `posix_spawn` from API 28 [AD21], but an app may not run files from its writable folders [AD24] | A thread, or an executable shipped with the app (Section 159.3) |
| The launcher (844 lines) | Starts the engine and the gateway, opens the browser with `xdg-open`, stops both | No console and no desktop session; the system starts apps | Replaced by the app's service |
| Folders (`record_files.cpp`, `fft.cpp`) | `HOME` and the `XDG_` variables | The app's own folders, open by path; shared storage through MediaStore or the Storage Access Framework, which hand out descriptors [AD29] | New defaults, and an export to shared storage |
| The mDNS announcement (`announce_linux.cpp`, 279 lines) | Avahi, loaded with `dlopen` | No Avahi; `NsdManager` [AD28] | Through Java, or left out (`SCM_MDNS` off) |
| Network addresses (`net_addresses.cpp`, 187 lines) | `getifaddrs` | `getifaddrs` from API 24 [AD21] | Nothing |

### 159.2 Android's own audio stack keeps the samples whole only where the phone allows it; a USB driver of the program's own is the other way

What the measurements need from the audio path is what the engine has today in WASAPI's exclusive mode, on ALSA's hw
device and through an ASIO driver: the interface running at the stream's own rate, the samples as the converters gave
them, six channels each way on the E2x2, and for each packet a device position and a time stamp from which the ingest
finds every gap (`ingest_packet`, `ingest.h`). An app on Android can reach a USB interface in two ways (Figure 471),
and Table 380 sets what each gives against those needs.

**Android's own stack.** AAudio, the native API since Android 8.0 (API 26), opens a stream on a device; an exclusive
stream reads or writes a memory-mapped buffer past the mixer only on the MMAP path, which came with Android 8.1, needs
the HAL's support and an MMAP port in the audio policy, and otherwise AAudio falls back to the legacy path through
the audio server, AudioFlinger [AD1, AD2]. AOSP's reference policy for USB gives the USB device's input and output ports no MMAP flag [AD3], so
in the reference implementation a USB interface takes the legacy path through the audio server; a maker's
configuration may differ, and from Android 16 an app can ask whether the platform offers MMAP for USB
(`AAudio_getPlatformMMapPolicy` with `AAUDIO_DEVICE_USB_DEVICE`) [AD4]. The Android 14 CDD still strongly recommended
eight channels each way at 96 kHz over USB through AAudio's MMAP path for pro-audio devices; the Android 15 CDD struck
the recommendation [AD5]. Along that path, five things decide whether the samples arrive whole:

- **The rate.** The framework converts rates wherever it needs to [AD6]: the audio policy picks the rate the hardware runs at,
  and that rate can change during a capture when another app starts capturing [AD7]. A stream opened at 192 kHz runs
  at 192 kHz on the app's side, while the hardware's rate, which an app can read from API 34 on, may differ, as
  that call's documentation warns [AD8]. AOSP's USB code probes the interface's rates up to
  192 kHz, with the remark that the audio policy may not keep its order when it picks one [AD9]. Nothing documented
  promises that the interface runs at the stream's rate.
- **The channels.** From Android 12 the mixing pipeline carries up to 12 channels by default (`FCC_LIMIT`) [AD10], and
  the USB code skips channel counts above that limit [AD9]; six fit. The CDD guarantees USB devices of four channels or
  more only on the handhelds of its Media Performance Class [AD5].
- **The processing.** The input preset UNPROCESSED (API 28) asks for an input without effects [AD4, AD8]; where a
  phone does not support that source, Java's source of the same name falls back to the default one [AD11]. The CDD's
  requirements for the unprocessed source, a flat response and no other processing, speak of the phone's microphones
  and say nothing of USB inputs [AD5]. An app can read the effects attached to its capture from API 29 on [AD12].
- **The gaps.** `AAudioStream_getTimestamp` gives a frame position with its time on CLOCK_MONOTONIC (API 26), the very
  pair the ingest takes [AD8]. But the count of overruns fails on this path: its documentation allows input devices
  that do not support it and always return 0 [AD8], and the legacy path's recorder returns 0 under a TODO [AD13]. Under the policy for
  concurrent capture the framework feeds a silenced app zeros rather than leaving frames out [AD12]. A gap would thus
  show only in the positions against the clock, as the ingest's position and time checks look for it today, and
  frames that the framework resampled or silenced are no gap at all to it.
- **The playback.** Android 14's bit-perfect mixer setting sends the samples unchanged to the HAL, for media played
  to a USB device, where the maker supports the optional attribute [AD14]; nothing alike exists for capture.

Two more points hold on this path. Real-time priority comes with AAudio's own callback thread on the MMAP path; on the
legacy path the audio server's fast mixer runs at real-time priority, and whether a USB interface gets that fast path
depends on the phone [AD15]; an app's own threads have no documented way to it [AD16].
And the kernel's driver underneath is Linux's snd-usb-audio, under which the E2x2 inserted packets of silence into its
playback unless the playback started first (`e2x2_frame_drops.md`, Sections 1 and 7); on Android the start order is
the audio server's, not the app's. Measurement-grade capture through Android's own stack is therefore possible on a
phone whose audio policy runs the interface at the stream's rate without processing, but nothing that Android
documents guarantees it: an app can detect a converted rate (from API 34) and attached effects (from API 29), not
prevent them. Oboe, Google's library over AAudio (Apache-2.0), adds a resampler of its own, a helper for duplex
streams and workarounds for particular phones, and changes none of this [AD20].

**A USB driver of the program's own.** The app asks the user for the USB device, takes its descriptor from
`UsbDeviceConnection` and hands it to libusb (`libusb_wrap_sys_device`, from libusb 1.0.23) [AD17, AD18];
`claimInterface` with force takes the interface from the kernel's driver, detaching that driver where needed, and
`setInterface` (API 21) selects the alternate setting that streams [AD18]. Java offers bulk and
control transfers only, so the isochronous streaming runs in native code [AD18]. Commercial apps work this way: two
apps of one maker describe a USB driver of their own that bypasses Android's audio system and records at any rate and
resolution the interface offers [AD19]. What such a driver must do is what Windows' and Linux's class drivers do for the
E2x2 today: read the USB Audio Class 2 descriptors, set the clock source's rate, keep isochronous transfers queued in
both directions at 8000 packets a second, and size each OUT packet after the IN packets, since the E2x2 runs implicit
feedback (`e2x2_frame_drops.md`, Section 8.1; Section 65.1). That is the mechanism under which Linux's driver slips,
which a driver of the program's own would control itself, start order included. In return the program sees every
packet and its status, so its positions are its own count and every gap is known. libusb's notes for Android warn
that wrapping a descriptor may stop working in a future Android version [AD17].

*Table 380. The two ways to a USB interface on Android, against what the measurements need.*

| What the measurements need | Android's own stack (AAudio) | A USB driver of the program's own |
|---|---|---|
| The interface at the stream's rate | Not guaranteed: the audio policy picks the hardware's rate, which can change when another app captures; readable from API 34 [AD7, AD8] | Set by the program through the clock source |
| The samples as converted | UNPROCESSED asks for no effects, behaves like DEFAULT where unsupported; effects readable from API 29 [AD8, AD11, AD12] | The packets' bytes |
| Six channels each way | Up to 12 through the pipeline from Android 12; four guaranteed only in the Media Performance Class [AD5, AD10] | Every channel the interface offers |
| Every gap found | Positions and time stamps on CLOCK_MONOTONIC; no overrun count on the legacy path; zeros instead of frames when silenced [AD8, AD12, AD13] | Every packet's status |
| Use of the interface alone | Exclusive only on the MMAP path, which USB lacks in AOSP's reference policy [AD2, AD3] | The interface claimed from Android's driver [AD18] |
| Playback unchanged | From Android 14, media to a USB device, where the maker supports it [AD14] | The packets' bytes |
| A real-time thread | AAudio's callback on MMAP; on the legacy path the server's fast mixer, where the phone gives USB that path [AD15] | None: the app's own threads, with enough transfers queued ahead |
| The code | A backend behind `audio.h` about the size of the ALSA one, and Java's device list | USB Audio Class 2 streaming with implicit feedback in native code, several times the backend |
| The risk | Behaviour that differs between phones and Android versions | A wrapped descriptor that a later Android version may refuse [AD17] |

### 159.3 The three programs inside one app: shared memory as now, found without global names

Today the launcher starts the engine and the gateway as programs of their own, the gateway starts a recorder for each
recording, and the three meet in shared mappings. On Android the system starts an app, and whatever should keep
running with the screen off or another app in front needs a foreground service with a notification; from Android 14
the service declares a type, and the type for capture, `microphone`, needs the RECORD_AUDIO permission granted and
cannot be started while the app is in the background [AD25].

Shared memory itself works on Android; what it lacks is the global names. A client finds the engine today through
the directory mapping, whose name is fixed (`/scm-<uid>-engine`, `engine_dir.h`), and which holds the names of the run's
control and command mappings, fresh at every start; the gateway, the recorder, the launcher and the Python client open
each mapping by its name (`shm_open_existing`, `scm_client/shm.py`). Bionic has no `shm_open`, which it lists among
the functions left out as obsolete or forbidden by SELinux [AD21]. Android makes shared memory instead as an anonymous
object, from `ASharedMemory_create` (API 26), whose file descriptor the creating process maps and hands to another
through Binder or a Unix-domain socket, and which that one maps as well [AD22]. The structures inside a mapping need no
change for that: the rings' counts, the seqlocks and the command ring are atomics that the code asserts lock-free
(`ring.h`, `shm_access.cpp`), as 32- and 64-bit atomics are on arm64, so they work between two processes on the same
pages as they do today. Only the way to a mapping changes, in one of three ways, and Figure 471 holds either of the
first two:

- **One process.** The engine, the gateway and the recorder become libraries that the app's service loads, each
  program's `main` a function run on a thread of its own. The mappings become memory that the three share in one
  address space: `shm_create`, `shm_create_or_open` and `shm_open_existing` keep their signatures and look the names
  up in a table of the process instead of in `/dev/shm`, so that no caller changes and nothing crosses a process
  boundary. What is lost is the isolation: a crash of one program ends all three, so a gateway that fails takes the
  running capture with it, and the checks that a program still runs (`plat_process_alive`) look at threads instead.
- **Three processes, the descriptors handed over.** The programs stay executables. An app that targets Android 10 or
  later may not run files from its own writable folders [AD24], so they would ship inside the app as libraries named
  `lib*.so` and run from the folder where Android installs those, a common practice that no Google page endorses. The
  engine creates each mapping as an `ASharedMemory` object and keeps its descriptor under the name it has today. In
  place of the directory mapping, the engine listens on a Unix-domain socket; a client connects, asks for a mapping by
  its name, and receives the descriptor as ancillary data (`SCM_RIGHTS`), which it maps as it maps a mapping today. The
  change sits in `shm_posix.cpp` and in the engine's directory (`engine_dir.cpp`), behind the same three calls, and it
  keeps today's separation: a crash ends one program, and a gateway can attach to a running engine. The Python client
  would need the same small exchange to read on the phone itself.
- **No shared memory.** The samples, the block records, the events and the commands could travel as messages over a
  socket, or through Binder. The rate is small for that: six channels of 32-bit samples at 192 kHz make
  $192\,000 \times 6 \times 4 = 4.608 \times 10^{6}$ bytes a second. But every reader now reads the rings at its own
  pace, losslessly or not, with the block records beside the samples (interfaces.md, Sections 2 to 4), and all of that
  would become a protocol with a buffer per reader in the engine and new reading code in every client: a redesign of
  the engine's interface with nothing gained on Android, where the first two ways keep it.

On Android the names can be fixed. Each app runs in a sandbox of its own, and here as one instance, so the fresh
names of every run (interfaces.md, Section 3), the directory that leads a client to them and the instance numbers of
Section 148 guard against nothing there: no other program shares the names, and no second copy runs. A fixed name
still needs a place where it is looked up, and Android has none for shared memory. In one process the fixed names are
the keys of the process's table; in three processes they are the keys that the engine's socket answers. The socket's
address is fixed as well; it differs from the mappings' names only in who looks it up: the kernel finds the socket,
and the engine then finds each mapping by its name. It can take either of two forms. A path such as
`scm-engine.sock` in the app's own folder is closed to other apps by that folder's permissions, but each program must
be told the folder's path, which the service passes on. A name in Linux's abstract namespace, a fixed string such as
the package's name with `.engine` after it, needs no file and no folder; Android offers it as its own
`LocalServerSocket`, whose listening socket lives in Linux's abstract namespace [AD23]. That namespace is shared by
the whole device, so the engine accepts only a client of the app's own user id, and the client talks only to a server
of that id, both read from the socket's peer credentials (`SO_PEERCRED`, Java's `getPeerCredentials`) [AD23]. What the
fresh names prevent today, a new engine meeting a mapping that a client of the old run still holds, cannot happen with
descriptors either: an old client's descriptor keeps the old object alive and leads to nothing of the new run, and a
client that sees the socket close or the heartbeat stop asks for the new run's descriptors under the same names.

A file in the app's folder mapped by two processes would give a mapping with a name again, but its pages belong to a
file on the flash memory, which the kernel writes back as they change: a ring rewritten at the capture's rate, the
4.6 MB a second above, would be written to the flash at about that rate for as long as the program runs. It suits
the small directory at most, not the rings.

The pages are served as now, to the phone's browser, to a WebView inside the app, or over the Wi-Fi to a computer,
which needs no change of the layout, as for the Raspberry Pi of Section 156.4. The recordings and the snapshots go to
the app's own folders, which native code opens by path and which need no permission; a copy into the user's shared
folders goes through MediaStore or the Storage Access Framework [AD29].

### 159.4 What a port would take, in order, the deciding test first

1. **The deciding test, before any port work.** A small app opens the E2x2 through AAudio in exclusive, low-latency
   mode with the input preset UNPROCESSED and six channels each way, at 192 kHz and then at 96 and 48 kHz, and keeps
   what the streams report: the app's rate and the hardware's (API 34), the channel counts, the sharing mode, whether
   MMAP is used (API 36), and the effects attached to the capture (API 29). It then plays a pseudo-random sequence on
   output 3 and captures it on the loopback input, as Section 110.21's live check uses the E2x2's digital loop, and
   compares the captured samples with the sequence played, after the same comparison through the hw path on Linux or
   in exclusive mode on Windows has shown what the loop itself returns. A capture equal to that one, sample for sample,
   rules out a converted rate, effects and a volume on the way; a tone above 24 kHz shows whether the hardware runs
   above 48 kHz; and minutes of frame positions against CLOCK_MONOTONIC show whether the path loses frames without a
   trace. If the samples arrive whole, the port follows Android's own stack on that phone; if not, the choice is between
   a USB driver of the program's own and no measurement-grade capture on Android.
2. **The build.** The engine's and the gateway's libraries and their checks built for arm64-v8a with the NDK's CMake
   toolchain, HDF5, FFTW and zlib-ng left out at first. The checks that need no device, `core_checks` and the gateway's
   check programs, can run on a phone pushed over adb to its temporary folder, the usual way native tests run there,
   before any app exists.
3. **The audio backend** behind `audio.h`: the streams, the capture, render and duplex loops with AAudio's frame
   positions and time stamps handed to the ingest, and the device list from Java's `AudioManager` through JNI; or, if
   the test fails, the USB driver of Section 159.2 behind the same calls.
4. **The app**: the service that runs the three programs (Section 159.3), the requests for the microphone and the USB
   device, the folders, and a WebView or the browser for the pages.
5. **The pages' layout**, left out here.

The effort therefore splits in two. The engine's and the gateway's own code needs a build for arm64-v8a and the
handful of substitutes of Table 379, little beside the program's 95,532 lines; the app around them is new code of a
modest size. The audio path is the one part whose size is open: a backend about the ALSA one's 1,113 lines if Android's
own stack passes the samples whole, several times that for a USB driver of the program's own if it does not. The test
of step 1 settles which, on each phone it is run on.
