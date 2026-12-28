# Android port review — AAudio and measurement integrity

Reviewed on 2026-12-27 against `b83705ab`. This review covers the app services, the Java reports, the AAudio
backend and the path from the sample rings to FRA, stream status, presets and calibration. The checks used
source inspection and synthetic C++ tests on Windows. No APK was built and no phone or audio interface was
exercised for this review. The earlier phone results are identified separately below.

**Fix the handling of output interruptions first.** The engine can log an AAudio underrun without tripping the
FRA check. Conversely, a single late timestamp can insert silence into the engine's reference and fail the
measurement. The two decisions need different evidence. A reported interruption is enough to question a run.
Placing zeros on the sample timeline requires knowing where the gap was and how long it lasted.

| Priority | Finding | What the review established |
| --- | --- | --- |
| High | 1. Output xrun and FRA disagree | Replayed an underrun event with no change to the counter FRA reads. |
| High | 2. A timestamp excursion changes the stimulus history | Replayed a reversible 5 ms excursion that left 240 extra frames in the ring. |
| High | 3. Capture can lose continuity without a flag | A delivered-frame counter and a stable timestamp offset can hide a loss on some backends. |
| High | 4. Device selection and preset success can be misleading | The selected ID goes to status even when AAudio grants a different device. |
| Medium | 5. A stream can remain running without progress | The write timeout applies to one attempt. A stalled loop can keep retrying. |
| Medium | 6. The processing description promises too much | The page treats a preset request or exclusive access as proof of an unprocessed signal. |
| Medium | 7. Volume can belong to the previous output | Reproduced with the native report store, including a close between opens. |
| Medium | 8. An uncertain timestamp can still cause a repeat drop | Reproduced with two identical packets during a simulated backlog. |
| Test on hardware | 9. Changing a USB interface's rate in both directions | Android opens each direction separately. A shared hardware clock may constrain the second open. |

## How the port works

The [foreground service](../../android/src/scm/app/EngineService.java#L107) starts the native engine, binds
the gateway and recorder in separate processes, and starts the Java device and volume reports. The engine
owns its capture and render threads. The Android backend uses synchronous reads and writes. Its event mode
waits for a burst on an engine thread, without installing an AAudio data callback. Timer mode polls available
input and replenishes a target output queue. The app starts with the
[engine defaults](../../engine/apps/engine_main.cpp#L306) of exclusive requests in both directions, a 2 ms
timer poll and a 100 ms output queue target, subject to available space. The steady-state output write in
**both** modes can block.

The [open routine](../../engine/src/aaudio_stream.cpp#L173) checks the granted format, rate, channel count,
burst and capacity. Capture sends each read to the common ingest with a frame position and estimated
monotonic time. Render publishes the generated stimulus to the output ring, converts it to the stream format
and submits it to AAudio. Once a worker reports device loss or failure, the
[engine](../../engine/apps/engine_main.cpp#L5308) cancels FRA and keeps previous results available for export.
On a normal stop the [service](../../android/src/scm/app/EngineService.java#L213) gives the gateway time to
exit and keeps the recorder bound while it closes a recording.

Keep the explicit [state query in the timer loop](../../engine/src/aaudio_stream.cpp#L697). It lets the
client process server updates even when the queue looks full. It addresses a
[previously observed startup stall](scripts_archive/android_port/section159_20.md). Changing to callbacks
would still leave the following questions about continuity, routing and calibration.

## 1. A reported output xrun can escape the FRA check

The [render loop](../../engine/src/aaudio_stream.cpp#L721) writes an `EV_UNDERRUN` event tagged `xrun` when
`AAudioStream_getXRunCount` increases. It updates `s->xruns`. Only
[`output_skip`](../../engine/src/output.cpp#L178) increments `OutputCounters::underruns` on this path.
That function runs on a separate estimate from two timestamps. [Stream statistics](../../engine/src/engine_host.cpp#L300)
use the counter. The [engine passes it to FRA](../../engine/apps/engine_main.cpp#L4780), which
[saves its initial value](../../engine/src/fra_run.cpp#L1701). The
[step](../../engine/src/fra_run.cpp#L319), [sweep](../../engine/src/fra_run.cpp#L848),
[periodic](../../engine/src/fra_run.cpp#L1123) and [alignment](../../engine/src/fra_run.cpp#L784)
checks can therefore miss the event. Other checks may still reject the run.

For the replay I used the 48 kHz rate and 96-frame burst recorded in the
[earlier E2x2 trial](scripts_archive/android_port/section159_51.md). The
[engine tolerance](../../engine/apps/engine_main.cpp#L1397) is 48 frames. The
[render threshold](../../engine/src/aaudio_stream.cpp#L684) is the larger of that and two bursts, hence
192 frames or 4 ms. The following inputs are synthetic.

| Stamp position | Time (ms) | AAudio xruns | New underrun events | Change in FRA's counter | Frames inserted |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 480 | 1010 | 7 | 0 | 0 | 0 |
| 864 | 1020 | 8 | 1 | 0 | 0 |

The shortfall was `48000 × 0.010 − (864 − 480) = 96` frames, below 192. The same separation occurs
when an xrun arrives without a usable timestamp. A rise by several xruns between polls also produces only
one event. The [NDK API](https://developer.android.com/ndk/reference/group/audio) supplies a count of
interruptions, with no sample length for each interruption.

**Recommended change.** Keep a monotonic output interruption sequence that survives a reset of display
counters. Advance it on a positive xrun delta even if the length is unknown. Compare it through the last
measurement window before publishing success. Retain the platform count delta separately from inferred gap
frames. When the timestamp evidence and the platform report describe one interruption, avoid counting two
physical faults. Test a missing stamp, a jump of several xruns, both signals together and a counter reset
during FRA.

## 2. One late timestamp can insert a permanent gap

For stamp position $p$, time $t$ in seconds and nominal rate $f_s$, the
[play-position calculation](../../engine/src/aaudio_stream.cpp#L617) uses

$$
D = f_s(t_2-t_1)-(p_2-p_1)
  = f_s\left[\left(t_2-\frac{p_2}{f_s}\right)-\left(t_1-\frac{p_1}{f_s}\right)\right].
$$

Thus $D$ measures the change in the timestamp's implied time of frame zero, in frames. A pause in frame
delivery and an error in one timestamp can give the same positive $D$. The code reacts to a positive
excursion exceeding the threshold by immediately appending zeros at the output ring's current write index.
It also adds the gap to subsequent play positions. A negative excursion leaves both changes in place.

In a fresh timestamp history with the xrun count held at 8, I supplied positions 480, 960 and 1440 at
1010, 1025 and 1030 ms. Each position step is 480 frames. The reported intervals give
`48000 × 0.015 − 480 = +240` and `48000 × 0.005 − 480 = −240`. The full 20 ms agrees exactly with 960
frames. The replay nevertheless ended with one additional underrun and 240 zeros in the ring. This changes
the reference used for recordings and can abort FRA. The zeros are in the engine's history. This test says
nothing about the analog output. The [earlier phone observation](scripts_archive/android_port/section159_21.md)
of 5–7 ms excursions concerned **input** timestamps.

**Recommended change.** Check both time and position for regression and reject implausible jumps before
advancing the baseline. Hold a candidate gap until another independent stamp confirms a persistent offset.
Use transfer counts, queue history and any xrun report to assess the interval. If the location or duration is
ambiguous, flag the interval as uncertain and invalidate affected measurements. The end of the generated
queue can lie ahead of the frame being presented. A gap at that end needs its own justification.

## 3. Input frames read can undercount time lost to an overrun

The [capture loop](../../engine/src/aaudio_stream.cpp#L506) assigns the packet position
`p = getFramesRead() − framesReturned`. It marks a discontinuity when this exceeds the expected position
or the input xrun count rises. That works when the backend advances its read position over lost frames.
The [AAudio reference](https://developer.android.com/ndk/reference/group/audio) describes the input read
count in terms of app transfers and permits input devices with no xrun reporting to return zero. In particular,
[Android's legacy AudioStreamRecord](https://android.googlesource.com/platform/frameworks/av/+/refs/heads/main/media/libaaudio/src/legacy/AudioStreamRecord.cpp#468)
increments this count by the frames transferred and [returns zero for xruns](https://android.googlesource.com/platform/frameworks/av/+/refs/heads/main/media/libaaudio/src/legacy/AudioStreamRecord.cpp#494).
This is one implementation. Sharing mode alone does not identify the backend.

The [ingest time check](../../engine/src/ingest.cpp#L225) cannot independently recover the missing count.
Given a device stamp $(P,T)$, the backend assigns the packet time $q=T+(p-P)/f_s$. Subtracting consecutive
packet times and multiplying by the nominal rate gives

$$
f_s\Delta q=f_s\Delta T+\Delta p-\Delta P,\qquad
\Delta p-f_s\Delta q=\Delta P-f_s\Delta T.
$$

The packet position cancels. With a stable device timestamp offset, the mismatch is zero even if $p$ has
fallen behind the true source position.

In the replay, two 480-frame reads ended at client counts 9600 and 10080. Device stamps advanced from
(9600, 1200 ms) to (10560, 1220 ms). The assigned packet starts were 9120 and 9600 at 1190 and 1200 ms.
The second block had no gap, discontinuity or time mismatch. These observations are consistent with either
480 frames still queued or 480 frames lost upstream. They cannot distinguish the two. A hidden loss can
shift the alignment of all subsequent samples against the stimulus. The
[FRA reader](../../engine/src/fra_run.cpp#L112) depends on explicit gap, discontinuity and session markers.

**Recommended change.** Document this limitation in the [backend contract](../../engine/src/aaudio_stream.h#L10).
Track producer and consumer advances, effective buffering and elapsed time over a bounded interval, allowing
for the age of stamps and non-simultaneous counter reads. Flag a continuity break when ordinary buffering can
no longer explain the discrepancy. Preserve an unknown length where the backend provides no reliable count.
Keep the existing [input tolerance](../../engine/apps/engine_main.cpp#L931). Tightening it cannot restore
information lost in the cancellation above.

## 4. A requested route can be presented as the active one

[Android documents](https://developer.android.com/ndk/reference/group/audio) that the device granted can
differ from the one requested. The [backend](../../engine/src/aaudio_stream.cpp#L248) reads the granted
numeric ID into `s->device_id` and uses it for the volume lookup and, when available, the name. It stores
the original selection in `s->id`. [Status](../../engine/apps/engine_main.cpp#L515) copies that selection to
`device_id`, which the [gateway](../../gateway/src/gw_core.cpp#L680) publishes and
[calibration](../../gateway/src/calibration.cpp#L507) saves alongside the name and rate.

For example, a request for USB output 17 that opens output 24 can show ID 17 paired with the name of 24.
The generator could feed the wrong endpoint. The [device-list refresh](../../engine/apps/engine_main.cpp#L5210)
updates the choices, without confirming where a live stream is routed.

There is a second problem on the same device. [Preset application](../../gateway/src/preset.cpp#L932)
checks mode, rate and buffer before sending a change. [After sending](../../gateway/src/preset.cpp#L947)
it accepts just the selected ID and `running`. An old 48 kHz stream, a rollback to 48 kHz after a failed
96 kHz request or a shared fallback can all satisfy that test. The
[input](../../engine/apps/engine_main.cpp#L4418) and [output](../../engine/apps/engine_main.cpp#L4693)
replies also describe the requested mode, even though stream status has the granted sharing mode.

**Recommended change.** Keep `default` as a selection for future reopens. Publish the current resolved
ID and name separately, allowing for an unknown route. Verify the route after open and start and on route
changes. For an explicit device mismatch, warn before applying calibration or playing a stimulus. Require
a fresh acknowledgement of the requested change, then compare the actual route, mode and rate and the
buffer request with the preset. Keep the [chosen shared fallback policy](scripts_archive/android_port/section159_54.md)
and describe the fallback explicitly in the command result and preset summary.

## 5. A live worker can stop transferring audio

The [Java running record](../../android/src/scm/app/ProgramService.java#L94) denotes a process. The
[input](../../engine/apps/engine_main.cpp#L956) and [output](../../engine/apps/engine_main.cpp#L1406)
statuses switch to `ST_RUNNING` when their threads launch. AAudio starts asynchronously. None of those
transitions proves the first frame has moved. Several paths can leave the worker alive without progress.

- [Capture](../../engine/src/aaudio_stream.cpp#L494) retries zero reads and timeouts indefinitely.
- [Timer output](../../engine/src/aaudio_stream.cpp#L711) checks for disconnection, but a stationary full
  queue can suppress writes indefinitely. The dry-output diagnostic depends on timestamps.
- [Runtime writes](../../engine/src/aaudio_stream.cpp#L587) have a 100 ms timeout **per call**. A zero
  return leaves the remaining frame count unchanged. Stop is checked between attempts. A stub returning
  zero 25 times followed by success caused 26 calls and a successful return. No elapsed time was simulated.
- [Priming](../../engine/src/aaudio_stream.cpp#L669) accepts a smaller buffer size but ignores a larger
  size or an error from the setter. A single nonblocking short write fails startup. In the stub, 96 of
  480 frames accepted gave `AAUDIO_ERROR_TIMEOUT`. The [NDK reference](https://developer.android.com/ndk/reference/group/audio)
  allows a different effective buffer size and zero or partial writes.

A separate consequence is that [`output_render`](../../engine/src/output.cpp#L169) already published
the full generated block before the first attempt. If a write fails or Stop interrupts a partial transfer,
the ring can include an unsubmitted tail. The ring is useful for the intended excitation. Consumers need to
know how much of it AAudio actually accepted. Even a successful write can still be queued for presentation.

**Recommended change.** Report starting, progressing and stalled states separately. Watch time since the
last actual transfer or endpoint advance, with startup grace and a bound appropriate to the negotiated queue
and burst. Check the effective buffer size and the accepted prefix during priming. On partial progress retry
only the remainder. On a sustained stall, finish through the existing failure path and mark the unsubmitted
range invalid. Keep the existing [FRA wait deadline](../../engine/src/fra_run.cpp#L96) as a second safeguard.
Update the [timer-mode comment](../../engine/src/aaudio_stream.cpp#L657) to match the blocking runtime writes.

## 6. The page overstates what is known about processing

The [builder](../../engine/src/aaudio_stream.cpp#L186) requests `VOICE_RECOGNITION` for default processing
and `UNPROCESSED` otherwise. It [sets](../../engine/src/aaudio_stream.cpp#L252) `raw_supported` for every
input and derives `raw_active` from the request. The [page](../../frontend/web/app.js#L2732) reports
processing bypassed in shared raw mode and no processing in exclusive mode. Exclusive access describes
sharing. It does not measure the signal chain.

[Android's recording guidance](https://developer.android.com/media/platform/mediarecorder) recommends
checking `PROPERTY_SUPPORT_AUDIO_SOURCE_UNPROCESSED`. Without support, the
[unprocessed source can fall back to default behavior](https://developer.android.com/reference/android/media/MediaRecorder.AudioSource#UNPROCESSED).
The [app deliberately leaves effects unknown](scripts_archive/android_port/section159_31.md). Also, on
Android 10 and later [competing capture can yield silence](https://developer.android.com/media/platform/sharing-audio-input)
while reads continue. Zero samples alone cannot establish the cause.

**Recommended change.** Show the preset requested, system support if known, and whether processing has
been verified. Keep the existing choice to avoid inspecting other apps' recordings. Label the displayed
rate as the stream rate. On API 34 and later the [hardware rate and format queries](https://developer.android.com/ndk/reference/group/audio)
can add evidence about conversion if guarded for the app's API 28 minimum. For calibrated work, verify
gain linearity and frequency response on the chosen physical path.

## 7. A volume reading can survive a device change

[SystemReports](../../android/src/scm/app/SystemReports.java#L99) obtains an output ID, reads media volume
and returns an [untagged value](../../android/src/scm/app/Bridge.java#L40). The
[native store](../../engine/src/android_reports.cpp#L104) protects each access with a mutex, but changing
the output ID leaves the previous report intact. Setting ID 17, reporting −18 dB, then setting ID 0 and
ID 24 returned a **known −18 dB** before any report for 24. A late reply for 17 can also arrive after 24
opens. The [engine poll](../../engine/apps/engine_main.cpp#L5192) can put this value into a calibration
snapshot or generate a misleading volume-change event.

**Recommended change.** Invalidate volume on every close or reopen. Pass a stream generation together
with the ID through the Java round trip and accept a reply only if both still match. Cover reopening the
same ID as well as switching devices. Test that calibration shows volume unknown until the first fresh report.

## 8. The repeat detector uses timestamps already marked unreliable

When [capture lacks a stamp](../../engine/src/aaudio_stream.cpp#L553), it estimates time from read completion
and sets `BLK_TIMESTAMP_ERROR`. The first packet timed by a recovered stamp is also marked. This flag
suppresses the ingest time rule. The earlier [repeat test](../../engine/src/ingest.cpp#L187) still runs,
and the [previous-packet cache](../../engine/src/ingest.cpp#L366) retains the doubtful time.

Two 480-frame all-zero packets with sequential positions, both marked `BLK_TIMESTAMP_ERROR`, were supplied
1 ms apart at 48 kHz. The second was dropped as a repeat. Two 10 ms packets can be drained this quickly
from a backlog. Repeated sample values alone are plausible for silence and periodic test signals. A drop
can cause the next packet to reveal a synthetic gap.

**Recommended change.** Require trustworthy times on both sides of this comparison. Invalidate the repeat
reference across a timestamp-source transition or discontinuity. Retain the existing repeat test for drivers
that provide reliable times. Check both the identical-backlog case and a genuine duplicated packet.

## 9. Exercise USB rate changes with both streams open

The [Java report](../../android/src/scm/app/SystemReports.java#L175) collects rates across PCM profiles.
The [AAudio open](../../engine/src/aaudio_stream.cpp#L185) normally asks for two channels. A listed rate
by itself says little about stereo, format, exclusive availability or simultaneous capture and playback.
The [settings page](../../frontend/web/settings.js#L749) changes the directions separately. The engine's
[paired reopen test](../../engine/apps/engine_main.cpp#L1044) recognizes ALSA `hw:CARD=` identifiers, so it
cannot match Android's numeric IDs. If one direction holds a shared hardware clock at 48 kHz, changing the
other to 96 kHz could fail or obtain a different mode.

The earlier [E2x2 test](scripts_archive/android_port/section159_51.md) confirmed 48 kHz in both directions.
The [rate-list work](scripts_archive/android_port/section159_54.md) documents parser and build checks.
Neither establishes that changing rates fails on this interface. Test input alone, output alone and both
together in each order. If the pair is constrained, offer a coordinated change for a confirmed pair and
restore both previous settings on failure. Avoid inferring a shared clock from matching display names.

## Verification and next tests

The temporary Windows C++ harness used the reviewed revision's `play_position`, xrun branch,
`output_skip`, packet-position and time calculation, `render_write`, ring and event helpers, and compiled
`ingest.cpp`, `sample.cpp` and `android_reports.cpp`. It supplied synthetic AAudio returns and timestamps.
The partial-write test used a stub generator. The publication order in `output_render` was checked in source.
The harness exercised the counter FRA reads, without running the full FRA worker. It did not emulate the
Android scheduler, a USB driver or the physical signal path.

For the next device trial, save the granted route and mode, actual queue size, read and write counts, raw
stamp pairs, xrun deltas, block flags and FRA outcome together. Repeat on the phone's built-in devices and
a USB loopback, in shared and exclusive modes where granted.

1. Delay render long enough to exhaust the queue during a sweep. Check that a reported interruption invalidates
   the run even with no fresh stamp. Compare the recorded reference with a physical loopback.
2. Feed a known indexed sequence from an independent source and stall capture beyond the available buffering.
   Compare the missing samples in the sequence against the blocks marked by the engine. Include a shorter stall
   that only builds a backlog.
3. Reopen, unplug and reconnect during playback and recording. Check the actual route, preset acknowledgement,
   calibration identity, volume freshness, cancellation of the run and readability of the closed recording.
4. Repeat the rate changes above and distinguish a failed change, an explicit shared fallback and confirmed
   exclusive operation at the requested rate in both the log and the page.

## Verdicts and outcomes

The user asked for this review to be read critically, each finding given a verdict here, and the ones that hold fixed.
Each finding was checked against the code of `b83705ab`; the fixes are on the branch android-port (plan Section
159.56) and were built and checked as its last paragraph says. Status: fixed, partly fixed, open (with what is left)
or no defect.

1. **Confirmed; fixed.** The render loop's xrun branch wrote the `EV_UNDERRUN` event and left
   `OutputCounters::underruns`, which FRA compares over a measurement, unchanged; only `output_skip` raised it. Now
   `output_note_interruptions` raises it by the rise of AAudio's xrun count whenever no gap from the stamps was
   committed in the same poll, and a gap that was committed counts the interruption once. Several xruns between two
   polls now count as several.
2. **Confirmed; fixed, one part open.** One pair of stamps whose implied time of frame zero moved by more than the
   threshold put zeros into the output ring at once, and a later stamp that moved back was not looked at. Now the
   shortfall is held, with the earlier stamp kept as the baseline, until another stamp of another time still shows it
   against that baseline, or AAudio counts an xrun; a stamp that undoes it drops it. Open: the zeros still go in at the
   ring's write index, which runs ahead of the frame being presented, as the review notes at its end.
3. **Confirmed as a limitation; partly fixed.** The cancellation holds: where the read count counts only the frames
   the app took, neither the positions nor the packet times can show frames lost upstream. Now, when the input's own
   device count (`getFramesWritten`) runs ahead of the frames read by more than AAudio's buffer and a burst, the packet
   is marked as a discontinuity, of unknown length and without zeros, and the console says so. Open: a backend whose
   device count also stops at its buffer shows nothing, and the interval accounting the review proposes was not built.
4. **Confirmed; partly fixed.** The status copied the selected id beside the name of the device AAudio granted. Now,
   when an explicit request opens another device, the console says so and the stream's id is the granted one, so that
   the status's id and name agree and a preset's check sees the change; after a preset reopens a stream, a rate or a
   mode other than the preset's is named in its line. Open, for the user: publishing the selection and the resolved
   route as two fields, a warning before calibration or a stimulus on a changed route, and replies that describe the
   granted mode rather than the requested one.
5. **Partly confirmed; partly fixed.** The first fill trusted the setter's return; it now keeps within the buffer size
   read back with `getBufferSizeInFrames`. A write that AAudio takes nothing of, 100 ms a try, and reads that bring
   nothing were retried without bound and said nowhere; both are now said in the console after a second and again when
   frames move, as the program says stalls elsewhere. The timer-mode comment now says that its writes may block. Open,
   for the user: whether a stall that lasts should end the stream through the failure path. Not changed: the output
   ring holds the generated block before the write, so a failed or stopped write leaves an unsubmitted tail, after
   which the stream ends anyway.
6. **Confirmed in substance; fixed on the page.** Every input reports `raw_supported`, `raw_active` follows the preset
   asked for, and the page called the processing bypassed in shared raw mode and absent in exclusive mode. On Android
   the line now says what was asked: "Shared, raw. Unprocessed input asked of Android.", with a title saying that a
   device without support for the preset may still process the input, and "Exclusive. The input bypasses Android's
   mixer.", with a title saying that what the device itself does is not known. Windows' words stay, since its raw mode
   is a setting the stream reports. Open: evidence from the API 34 hardware queries, which the app's API 28 floor
   would have to guard.
7. **Confirmed; fixed.** A change of the output device, closing included, now drops the volume report, and the app's
   report names the output device it read the volume for (`Bridge.reportOutputVolume` and
   `scm_engine_report_output_volume` gained its id), which the engine takes only while that device is still its open
   output, so a late reading of the previous output cannot stand for the next one. A reopen of the same device keeps
   accepting that device's readings, which describe the same output.
8. **Confirmed; fixed.** The repeat test now needs the device's time on both packets (neither marked
   `BLK_TIMESTAMP_ERROR`) and no discontinuity on the new one.
9. **No defect shown; agreed as a test.** The paired-reopen test knows only ALSA's `hw:CARD=` ids, so it cannot pair
   Android's numbers. Open: the rate changes with both directions open, on the test phone with the E2x2, at the user's
   word.

**Checks.** Built and checked on the Linux test computer from an export of the tree with the changes
(`merge_build_run.sh`, in scratch HOMEs): the Linux release build compiled with no warning, and all 11 engine
diagnostics, 45 gateway check programs and 33 page checks passed; the Android build of the programs, their libraries and
the check programs compiled with no warning, its APK was built, and `seccomp_scan.py` found no forbidden call in its
four libraries; `device_rates_parse_check.cpp` passed against the changed `android_reports.cpp`. The first Linux run had
one failure, in `dsp_checks`: the lock-in filter's settling to 99 % with 4 poles, which a39b2600 computes at startup as
the Erlang quantile, 10.045117514831617 time constants (scipy.stats.gamma.ppf(0.99, 4)), while the check kept the old
constant 10.04512069, which was off by 3.2e-6. The check now holds the exact value (`edit_settle_reference.py`). Nothing
here was tried on the phone: the confirmation of a gap, the xruns counted, the input backlog and the stalls wait for a
trial.
