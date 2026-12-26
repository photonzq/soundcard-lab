### 159.8 What a probe of AAudio must settle before the port, on the phone's own audio first

The user chose to probe AAudio before any porting starts on a branch. The probe is a small native program apart from
the engine: it opens AAudio streams as the engine's audio layer would (`audio.h`: the device list, the formats a mode
grants, the capture, render and duplex loops), and it records what it gets, one line per measurement, with the phone's
model, its Android version and the framework's own account of the streams (`dumpsys media.audio_flinger`, which names
each hardware thread's rate and format and each stream's path). It runs first on the phone's built-in microphone and
speaker, and later unchanged on the E2x2. Each item below names what the engine needs, how the probe measures it, and
what the answer decides.

**Whether a program can capture at all.**
- **A program started from the shell.** The probe opens the default input from `adb shell`, with no app around it,
  and tells real samples (the room's noise) from exact zeros, which is how a silenced capture arrives [AD12]. The same
  probe then runs inside an app with the foreground service of Section 159.7. This decides whether the probe, and the
  engine's checks that need a device, can run over adb from the Linux test computer, or need the app from the start.

**What a stream actually is.**
- **The formats, rates and channels granted.** For the default input and output, the probe asks for each rate (48, 96
  and 192 kHz), each of AAudio's sample formats (16-bit, packed 24-bit and 32-bit integers, floating point), one and
  two channels, the exclusive and the shared mode, and the low-latency and the normal performance mode. After each
  opening it records what the stream reports (rate, format, channels, sharing mode, performance mode, burst, buffer
  capacity), the hardware's rate, format and channels from API 34, and whether MMAP is used from API 36 [AD4, AD8].
  The dump of the audio server, taken while the stream runs, confirms or contradicts the stream's report. This decides
  the entries of the engine's device list, whether its exclusive mode maps onto AAudio's, which format the ingest asks
  for, and which combinations a phone converts.
- **The input presets.** The probe reads whether the phone supports the unprocessed source (the property the CDD asks
  such phones to report) and the effects attached to each capture (API 29) [AD5, AD12], and opens the input with
  UNPROCESSED, VOICE_RECOGNITION and the default preset in turn. With the speaker playing a tone in steps of 10 dB, an
  unprocessed input follows each step one for one and keeps a steady tone steady; automatic gain control compresses the
  steps, and noise suppression wears a steady tone down. This decides the preset the engine asks for, and whether the
  phone's microphone path is fit for measurements at all.

**Positions, time and gaps, which the ingest relies on.**
- **Positions against time.** For ten minutes the probe keeps, at every read, the frames it has read, the frames the
  device has written and the stream's time stamp, a frame position with its time on CLOCK_MONOTONIC [AD8]. The fitted
  slope is the stream's real rate against the nominal one, the residual its jitter, and any step a fault. This decides
  how the ingest's device position and packet time are formed on Android, and the tolerances of its position and time
  checks.
- **A forced overrun and underrun.** The probe stops reading for 0.1, 0.5 and 2 s, and in another run stops writing,
  and records what the positions, the frame counts, the overrun count and the samples show: a jump in the frames
  written, a stretch of zeros, or nothing. On the legacy path the input's overrun count reads 0 [AD13], so this decides
  the core of gap detection on Android: whether a lost stretch shows in the positions at all.
- **A loop of its own or AAudio's callback.** The capture runs both as a blocking read in the probe's own thread, as
  the engine's capture loops do today, and in AAudio's data callback, each with a second thread keeping the processor
  busy; the probe records the gaps of each and the callback thread's scheduling policy and priority, read inside the
  callback. This decides whether the engine's capture can stay a loop of its own or has to move into the callback.

**Input and output together, which the FRA and the duplex mode rely on.**
- **The round trip and its stability.** The speaker plays a chirp that the microphone picks up; the probe finds the
  delay by cross-correlation at every opening, with the input or the output started first, and along a long run, and
  sets it against the delay that the two streams' time stamps predict. This decides whether the engine's tied mapping
  of output to input (Section 110.20, design C) carries over to Android.
- **The two clocks.** From the same runs, the rates of the input's and the output's time stamps against each other and
  against CLOCK_MONOTONIC. This decides whether the duplex mode needs to match rates between the two streams.

**The app's life around the streams** (with the service of Section 159.7).
- **Interruptions.** With the screen switched off, the app in the background, another app capturing or playing, a
  notification sound, and headphones plugged in, the probe records for each whether its streams go on, are silenced,
  change the hardware's rate, or are disconnected through the stream's error callback, and how long a reopening takes
  [AD7, AD12]. This decides what the engine's handling of a lost device must cover on Android.
- **An unattended hour.** On battery, with the screen off, for an hour: whether the capture goes on and whether the
  gateway's pages stay reachable from the computer, against the same hour on the charger (Section 159.7). This decides
  the advice for long runs.

**The load, beside the probe.** The engine's checks that need no device, `core_checks` and the gateway's check
programs, built for the phone and run over adb, give the computation's speed with pocketfft and the phone's thermal
behaviour over half an hour; this decides what a phone carries, and how much Section 158's faster FFT for doubles on
ARM matters there.

The order follows from what each answer unlocks: whether the shell can capture first, since it decides the probe's
form; then the streams, the positions and the round trip on the built-in devices; the app's life once the service
exists; and the same probe on the E2x2, where the digital loop of its channels 3 to 6 adds the sample-for-sample
comparison of Section 159.4, step 1. Only then does the port start on a branch, with the backend's form settled by
these answers rather than guessed.
