# Realistic tests of the front end: the page in a browser, sound through the room, and a frequency response

The offline checks of the front end cannot show how the page draws, nor what the room and Windows do to a signal on its
way from the loudspeakers to the microphones. This note records the runs that can: the page rendered in a headless
Microsoft Edge against the engine and the gateway, tones played through the computer's own loudspeakers and recorded by
its own microphones, and a frequency response measured by the engine's stepped-sine loopback probe. The engine and probe
builds used here predate raw mode on shared-mode inputs (`interfaces.md`, Section 17), so every shared-mode input below
went through Windows' default processing.

## 1. The page in a headless browser

The page has to draw correctly and react to its controls in a real browser engine, which a script run in Node cannot
show. `frontend/checks/page_render_check.py` starts the engine (both streams shared) and the gateway, opens the page in a
headless Edge with a fresh temporary profile, and drives it over the DevTools protocol: a 1 kHz tone at −30 dBFS, the
cross-spectrum of the two microphones, both spectrogram orientations and two colour maps, a linear average of 20 FFT
frames, and the window controls of the plot panels. It fails on any JavaScript error and saves a screenshot after each
step.

In its final run every check passed except the tone's rise at the microphone (Section 2): the spectrogram held its 10 s
of rows, the scope and the spectrum arrived with the cross-spectrum as their third row, the average of 20 FFT frames
completed, a minimized spectrogram kept storing rows while its canvas was hidden, a maximized spectrum hid the other two
panels, a closed scope received no frames until it was reopened, and no JavaScript error occurred. Figure 1 shows the
page with the tone and the cross-spectrum in an earlier run of the same check, in which the tone rose by 36 dB at the
microphone, and Figure 2 the spectrum maximized with the window controls.

![Figure 1](figures/frontend_page_tone_cross.png)

*Figure 1. The page in a headless Edge with a 1 kHz tone at −30 dBFS from the loudspeakers: the scope, the spectrum of
both microphones with their cross-spectrum (real part) and the spectrogram as a waterfall, where the tone is the
vertical line at 1 kHz over the last 4 s. From `page_render_check.py`, before the window controls were added.*

![Figure 2](figures/frontend_page_window_controls.png)

*Figure 2. The spectrum maximized: the scope and the spectrogram keep running unseen, and the caption buttons show
Minimize, Restore and Close. From `page_render_check.py`.*

The runs found four faults, all corrected in the page and the gateway: check boxes stretched across their column, a
warning of breaks in the input caused only by the discontinuity flag of a session's first packet, the real part of the
cross-spectrum drawn down to the bottom of the scale wherever it is not positive (now a gap), and a request for the
page's icon answered with an error.

## 2. Sound through the room

A tone played by the engine has to reach the microphones, appear in the spectrum at its frequency, follow a change of
frequency and disappear when it is switched off. `frontend/checks/end_to_end_check.py` checks this through the gateway.

- **Both streams shared, −36 dBFS.** The level at 1 kHz rose by 20.9 dB, to −68.1 dBFS, and at 1.5 kHz by 37.6 dB; the
  room's level at 1 kHz without the tone was −89.0 dBFS. Earlier the same day the same check had measured the tone at
  −47.5 to −51.8 dBFS and the room at −104 to −111 dBFS.
- **Input exclusive, output shared, −20 dBFS.** The tone reached −70.0 dBFS at 1 kHz, a gain of about −50 dB from the
  output, and rose by 18.7 dB at 1 kHz and 34.3 dB at 1.5 kHz above a room at −88.7 dBFS.

Two comparisons failed in these runs because of the check, not of the engine: the level at 1 kHz did not fall after
the tone moved to 1.5 kHz. The linear average, which the check restarted 0.3 s after each change, kept its first
segment, and that segment still held the old tone, because the output's queue (100 ms), the device buffers (200 ms in
shared, timer-driven mode) and the room's decay add up to more than 0.3 s. One stale segment in three leaves the old
tone at a third of its power, $10 \log_{10}(1/3) = -4.8$ dB, and two leave it at two thirds, $-1.8$ dB; the runs measured
a fall of 3.0 dB with the input exclusive and of $-0.6$ dB with both streams shared, whose buffers are longer. The check
now waits 0.8 s, which a clean run has still to confirm. A rerun from the committed
code then collided with another session's test, which held the gateway's port and ran its own engine, whose directory
name is fixed: end-to-end tests from different sessions have to take turns, and the final audible run is still to be
made on a quiet machine.

## 3. A frequency response through the loudspeakers and microphones

The engine's frequency-response methods (`engine/src/fra.h`) are not yet reachable from the engine executable; the
engine's loopback probe measures a stepped-sine response the same way and is the tool for a test on the hardware now.
It played 24 logarithmic steps from 100 Hz to 16 kHz at −20 dBFS in shared mode on both endpoints, with no underrun and
no gap in the input, and found the offset from output to input as 8042.65 frames with a correlation quality of 0.379.
Figure 3 compares its gains with two earlier runs of the probe: exclusive timer-driven mode, and shared mode a few hours
before.

![Figure 3](figures/frontend_probe_gain.png)

*Figure 3. Gain from the output to the input, measured by the stepped-sine loopback probe on the built-in loudspeakers
and microphones: exclusive mode (`research_records/output_tests/excl_timer_q20`), shared mode earlier the same day
(`output_tests/shared_timer`) and shared mode during these tests
(`research_records/frontend_tests/probe_shared_default_processing`). Numbers:
`research_records/frontend_tests/probe_gain_comparison.txt`. Drawing: `scripts_archive/fig_frontend_tests.py`.*

Between 150 Hz and 9 kHz the exclusive run measured −79.0 to −49.9 dB, the earlier shared run −56.2 to −25.6 dB, and
the shared run during these tests −28.5 to −10.5 dB, 34.6 to 50.5 dB above the exclusive one; at 1132.8 Hz the three
read −57.3, −28.1 and −13.1 dB. Both shared runs also jump by 20 to 30 dB within the stepped sine, after the second step
in one and after the sixth in the other, so the jump follows the time into the programme, not the frequency. The
loudspeakers, the microphones and the room were the same in all three runs; what differs is the shared input's
processing, which adapts while a signal is present. `interfaces.md`, Section 17.1, identifies it on this microphone as
noise suppression that the stream cannot switch off, and a stream in raw mode bypasses all processing except the
endpoint's always-on processing [M2], with no echo control, gain control or noise suppression on a raw capture
stream [M1]. The tone levels of Section 2, which varied from run to run, fit the same cause. The shared-mode gains above
are therefore not the response of the loudspeakers, the room and the microphones; the exclusive run is.

**What remains to be measured.** The probe and the audible checks again with an engine build that opens the shared
input in raw mode (commit `96e8aa2`), so that the shared and exclusive responses can be compared; and the swept-sine
response of `fra.h` from the page, once the engine executable plays the generator's other sources (command 40): the
gateway or a recorder then takes the output ring and the input ring over the sweep and deconvolves them.

## References

- [M1] Microsoft, "Audio signal processing modes" (raw mode: no signal processing applied to the stream; raw capture
  streams must not include echo control, automatic gain control or noise suppression).
  https://learn.microsoft.com/en-us/windows-hardware/drivers/audio/audio-signal-processing-modes
- [M2] Microsoft, "AUDCLNT_STREAMOPTIONS enumeration" (`AUDCLNT_STREAMOPTIONS_RAW`: a raw stream bypasses all signal
  processing except for endpoint-specific, always-on processing in the APO, driver and hardware).
  https://learn.microsoft.com/en-us/windows/win32/api/audioclient/ne-audioclient-audclnt_streamoptions
