### 110.14 Step 2 as built: the duplex thread under WASAPI, kept apart from each direction's reopening

Step 2 of Section 110.12 is built and merged into the main branch (bbb3d419). The engine's option `--duplex` makes an
exclusive, event-driven output run the duplex loop (`wasapi_duplex_loop`, `engine/src/wasapi_stream.cpp`) instead of
the render loop. The loop renders as the render loop does in that mode and serves an input that the main thread
attaches to it. It waits for either stream's event with the input's listed first, so that when both are signalled it
ingests the input period, with the fast demodulators, before it renders the output period, with the controller acting
on the newest value in the same thread.

**Which input joins.** An input attaches when it is exclusive, event-driven, at the output's rate, and an endpoint of
the same device, which the engine takes from the endpoints' container identifier (`PKEY_Device_ContainerId`). Otherwise
it keeps a thread of its own and the engine says why ("the input keeps a thread of its own: ..."). The container
identifier groups a computer's built-in endpoints under the computer's own container, so for built-in audio it does not
prove one clock. Because the loop waits for either event and never for both, two clocks would only let the phase drift;
neither stream would wait on the other.

**Each direction still reopens on its own.** A request and acknowledgement record (`DuplexLink`,
`engine/src/stream_types.h`) carries the main thread's attach and detach requests, which the loop serves within
`kDuplexPollMs`, 20 ms. An input that closes detaches first, and the loop stops it. An output that closes, or whose
device fails, hands its input back to a thread of its own, and an output that starts takes it again. Reopening the
input therefore leaves the output and its generator running, and reopening the output leaves the input recording, as
without `--duplex`; only the handover leaves the input unserved for a moment. The loop publishes the time from each
input event to the next output event once a second, and the engine prints it after the input joins and then once a
minute. Under ALSA the engine keeps two threads until step 3 (`kAudioDuplex` is false there).

**The live check.** `frontend/checks/duplex_live_check.py` starts the engine with `--event --duplex` on the default
endpoints, plays nothing, and checks the input's joining, both rings' rate, the gaps, the phase, the input's and the
output's reopening and the shutdown; with `--no-duplex` it makes the same run with a thread each, as the baseline. On
the Windows computer's built-in microphones and speakers ("Surface High Definition Audio", exclusive, event-driven,
48 kHz, 2 channels, periods of 480 frames, 10 ms), the last run passed every check
(`research_records/asio_plan/duplex_live_check_output.txt`). Six starts gave the phase means 6.54, 4.53, 6.55, 4.49,
6.54 and 5.66 ms, each second's values within 0.6 ms of its mean: the phase is fixed during a session and set anew at
every start, as Section 110.11 expected. In the runs that passed, both rings advanced at 48 000 frames a second within
1 %.

**What the device does in either mode.** This computer's exclusive capture repeats about 40 packets a second, which
the ingest drops as repeats, and leaves a gap or two around each start, with a thread each as in the duplex mode; the
check therefore allows two gaps in each window of three seconds. An output's reopening costs the duplex mode three or
four gaps against one with a thread each, since the input is stopped and started twice while it is handed over.

**One observation left open.** In the first run, after the input's reopening, the input ran for 4 s with gaps rising
by 17 a second, twice the usual repeats and its ring advancing 1.32 times as fast as the rate, until the output's
reopening restarted it. It happened once in 13 reopenings of the input in duplex mode and in none of 7 with a thread
each; whether the device or the loop caused it is not settled, and the E2x2 is the next device to try. The builds
without and with ASIO give 0 warnings; the Linux build, which only declares the mode unavailable, is checked in step 3.
