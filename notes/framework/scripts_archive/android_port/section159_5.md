### 159.5 Oboe in place of AAudio itself: its workarounds help, its own resampler must stay off, and the platform stays as it is

The user asked whether Oboe had been considered. Oboe is Google's C++ library over AAudio (Apache-2.0, version
1.11.2), with OpenSL ES below API 27 [AD20]. It opens the same AAudio streams, so what Section 159.2 found about
Android's own stack holds through it unchanged: the audio policy still picks the USB interface's rate, the legacy path
still counts no input overruns (Oboe passes AAudio's count on; its default implementation reports the call as
unimplemented, and `isXRunCountSupported` tells whether a stream has a count), and AOSP's reference policy still gives
USB no MMAP port. What Oboe adds is a resampler of its own, workarounds for particular phones, and helpers.

Its resampler is on by default, and for the measurements it has to be switched off. `setSampleRateConversionQuality`
defaults to Medium (`AudioStreamBuilder.h`, and the member's initial value in `AudioStreamBase.h`). When a stream is
built with a rate given, a quality other than None and the low-latency mode, Oboe opens the native stream with no rate,
so that the native API chooses the rate it prefers, and converts to the rate asked for itself; the condition holds for
input and output alike (`QuirksManager.cpp`, `isConversionNeeded`) [AD20]. A capture opened at 192 kHz in the
low-latency mode with Oboe's defaults would thus be resampled by Oboe even on a phone whose interface could run at
192 kHz. With the quality None, Oboe converts no rate, while the platform still may [AD20]. A backend on Oboe would
therefore set the quality None, keep the format and channel conversions off, as they are by default, ask for AAudio
alone, and compare the stream's rate with the hardware's (API 34) at every opening.

The fallback to OpenSL ES is of no use here: on OpenSL ES Oboe ignores the device id, and the stream opens on the
default device (`AudioStreamBuilder.h`, `setDeviceId`) [AD20], so a USB interface could not be chosen; the backend
needs AAudio, and with it API 26 or later, in any case. What remains useful is the workarounds of `QuirksManager` for
particular phones, among them the MMAP input switched off on some Samsung Exynos builds and MMAP switched off on a
Qualcomm chip up to Android 9 [AD20], which a backend on AAudio alone would have to learn phone by phone, and the
duplex helper `FullDuplexStream`, which reads the input in the output's callback [AD20], the pattern the engine's
duplex loop would follow on Android. Oboe saves little code beyond that: the device list still comes from Java, and the
positions, time stamps and duplex mapping handed to the ingest are the engine's own.

The deciding test of Section 159.4, step 1, is therefore better made with AAudio alone, which shows what the platform
does with no layer of its own in between, or with Oboe set as above. The backend of step 3 would use Oboe, set as
above, for its workarounds; its licence text would join the others in the package's `licenses` folder. A USB driver of
the program's own (Section 159.2) bypasses AAudio, and Oboe with it.
