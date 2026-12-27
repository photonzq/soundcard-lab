### 159.25 With the tolerance of Section 159.22 the shared input dropped no packet; the run also showed runs of exact zeros on the raw shared input, and a page that offers neither raw nor exclusive mode on Android

The user ran the engine of Section 159.22 on the test phone with both streams shared, and pointed out three things on
the page. This subsection records the run's result for the tolerance and, for each of the three, what the code shows
and the choices, which are the user's.

**The tolerance held.** The engine ran with both streams shared (`--capture-shared --render-shared`): the input in
bursts of 960 frames, so that its tolerance was 10 ms, and the output in bursts of 4800. In 972.7 s the time rule
dropped no packet, against three in 409 s at 5 ms (Section 159.21), and the frequency response page completed all five
measurements the user made. E's summary gave no step beyond the tolerance, and as the largest step 7.18 ms over the
765.9 s with the unprocessed input, and 3.71 ms over the 206.5 s after the input was reopened with the processed preset.
The first is beyond the old 5 ms and within the new 10 ms.

**Runs of exact zeros on the raw shared input.** From the start the engine's lines for runs of exact zeros (more than 10
frames exactly zero, on one channel or on all) came in hundreds a minute. The 2493 runs printed to their end were from
0.23 to 7.23 ms long, every one of them on one channel while the other was not zero; only one run, at the very start,
lay on both channels. The console printed part of them and counted the rest. After the user reopened the input with
the processed preset they almost stopped, one run in 206.5 s, and the exclusive input of Sections 159.19 and 159.20,
whose buffer is int32 (Section 159.15), had none. With the position continuous, no gap and no drop in the whole run,
and one channel at a time, they are not lost frames. A likely reading, not yet checked: on the shared path the
samples reach AAudio as 16-bit values converted to float, and in a quiet room the noise of the unprocessed microphone
lies near one step of 16 bits, so that runs of exact zeros occur, while the processed preset raises the level. Two
checks would settle it: the format the hardware uses, which AAudio gives from API 34
(`AAudioStream_getHardwareFormat`, "the audio format used by the hardware" [AD46]) and which the backend does not ask
yet; or a recording on that input, whose samples would then all be multiples of $2^{-15}$.

**The raw mode dropped at the reopen.** The gateway names the platform "windows" or "linux" (`gw_core.cpp`), so the page
takes Android for Linux. On Linux it hides the raw choice of the input's mode and calls the default choice "Shared",
"PipeWire's default input" (`settings.js`, `LINUX_MODES` and `wordModes`). The user's reopen therefore asked for shared
mode with the default processing (mode 1 of the input's reopen), which the AAudio backend maps to the voice-recognition
preset (Section 159.13), and the unprocessed preset was gone. On Android shared mode has both, the unprocessed preset
and a processed one, as Windows has raw and default.

**Exclusive mode not offered once shared.** On Linux the page offers exclusive mode only while the stream is exclusive,
or where a card in the device list accepts an exclusive format (`settings.js`). The AAudio backend's list is still the
stand-in of step 1: one default device in each direction, without a format (`audio_list`), and no exclusive formats
(`audio_exclusive_formats` returns −1). So after a shared start, or a reopen in shared mode, the page cannot go back
to exclusive mode. AAudio itself grants exclusive mode or falls back to shared mode at the open, and the backend's line
says which (Section 159.13), so on Android exclusive mode could always be offered.

**The choices.**

- **The platform.** A: the gateway names Android "android", and the page gets Android's words and rules: the input's
  modes exclusive (AAudio's MMAP path, which AAudio may refuse), shared raw (the unprocessed preset) and shared
  processed (the voice-recognition preset); the output's exclusive and shared; exclusive always offered. B: the gateway
  keeps "linux", and the page tells Android apart in the places that matter. A is the cleaner; either way every place
  where the page asks for Linux (the mode words, the device lists' cards, the device sent with a mode) is to be gone
  through for Android.
- **The device list.** AAudio's default devices reported as accepting exclusive mode, with formats unknown until a
  stream opens; or a probe that opens an exclusive stream for a moment to see what AAudio grants, which may fail while
  a stream runs.
- **The zero runs.** First one of the two checks above; for the hardware's format, the call is found at run time, since
  the app is built for API 28. Then, if the path is 16 bits, the cases are to leave the detector as it is, since it
  reports what the samples are, or to say once in the console, for an input whose hardware format is 16 bits, that
  runs of exact zeros are to be expected in a quiet room.

The suggestion, for the user's decision: A together with the device list's flag, since the page needs both, and the
hardware's format printed first for the zero runs.
