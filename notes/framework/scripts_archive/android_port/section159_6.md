### 159.6 For the long term the backend is better built on AAudio itself, Oboe being a library of a game kit over it

The user asked which of the two Google stands behind for the long term. Google's documentation names both. Its guide
to native audio tells app developers to target either Oboe or AAudio, without ranking the two, suggests considering
the open-source Oboe library, and calls OpenSL ES unsuitable for new designs [AD31]; the guide to OpenSL ES marks it
as deprecated and sends its users to Oboe [AD33]. The two are of different kinds, though. AAudio is a part of the
platform: the NDK's list of native APIs describes it as the native audio API that is currently supported, available
since API 26 [AD34], and it is where Android adds what is new for native audio, such as the hardware's rate (API 34)
and the queries of the MMAP policy (API 36) of Section 159.2. Oboe is a library that an app compiles in: Google
publishes it as open source, as part of its Android Game Development Kit, and from Android 8.1 (API 27) on it uses
AAudio underneath [AD32, AD20].

That difference decides the long term in AAudio's favour for this program. An app keeps the Oboe it was built with, so
a shipped engine does not stop working should Oboe's development slow; but new workarounds, and Oboe's access to
AAudio's new calls, come only with Oboe's later releases, and Oboe's defaults serve the apps of its kit: low latency,
and a stream at the rate asked for, converted where needed, the very default that Section 159.5 has to switch off for
the measurements. AAudio changes only by what new Android releases add, and every call the measurements need is its
own: the stream's rate and the hardware's, the sharing mode, the input preset, the frame positions and their time
stamps. A backend on AAudio itself depends on the platform alone, and nothing in it has a default that converts the
rate.

What a backend on AAudio itself gives up is Oboe's workarounds for particular phones. The two of Section 159.5 concern
the MMAP path, which a USB interface does not take in AOSP's reference policy (Section 159.2), and those that do turn
out to apply can be taken from Oboe's source, which its Apache-2.0 licence allows with its notice, as the deciding
test or later use finds them [AD20]. This revises the last paragraph of Section 159.5: the backend of Section 159.4,
step 3, is better built on AAudio itself, with Oboe's source read for workarounds rather than linked, and Oboe kept as
the alternative should phones show more trouble than a backend of its own can absorb.
