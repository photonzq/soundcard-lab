### 110.15 Step 3 as built: the duplex thread under ALSA, whose capture and playback the E2x2 makes ready together

Step 3 of Section 110.12 is built and merged into the main branch (3d893de4). The bodies of the ALSA capture and
render loops moved unchanged into step functions (`capture_step`, `render_step`, with `render_begin` for the first fill
and the start; `engine/src/alsa_stream.cpp`), which the two loops call at each wake. The duplex loop
(`audio_duplex_loop`) calls the same steps from one thread: it polls both PCMs' descriptors with the input's first, and
when both are ready it serves the input before the output. It attaches and detaches the input through `DuplexLink`
and publishes the phase as the WASAPI loop does (Section 110.14). Two streams count as one device when they are PCMs
of one card (`hw:CARD=<card>`), and `kAudioDuplex` is now true on Linux.

**One difference from Section 110.12.** The two PCMs are not started linked through `snd_pcm_link`. The input attaches
to an output that already runs, since each direction opens and reopens on its own (Section 110.14), and a linked start
would start the output again. On the E2x2 the phase came out at zero without it.

**What the first live run found.** Handing an input from its own thread to the duplex loop stops its PCM with
`snd_pcm_drop`, which leaves it in the state SETUP, and ALSA starts such a PCM only after `snd_pcm_prepare`; WASAPI has
no such step. In the first run the input therefore failed at the handover, and the engine reported it as failed.
`audio_start` now prepares a stopped PCM again, keeps its frame count and marks the restart, so that the next read
counts the frames lost meanwhile by time, as after an xrun, instead of starting the positions from zero again, which
the ingest would have taken for a new session. What the capture step carries from one read to the next now lives in
the stream (`cap_*` in `engine/src/alsa_stream.h`), so whichever loop takes the stream over continues it.

**The checks on the Linux computer.** `build.sh --run-checks` built the engine and the gateway with 0 warnings, and
their check programs and the page checks all passed. The duplex live check ran on the E2x2 in exclusive event-driven
mode (48 kHz, 6 channels of 32-bit integers, periods of 10 ms) and passed every check
(`research_records/asio_plan/duplex_live_e2x2.txt`). Its phase was 0.000 ms in every second, minimum and maximum
included: the two PCMs became ready in the same poll each period, so the input's period was ingested immediately before
the output's period was rendered, which is the alignment that ASIO's buffer switch gives by contract. The input
showed one gap at the start, none after its reopening, two at the output's handover, and no repeated packets. The same
run with a thread each passed with no warning (`duplex_live_e2x2_baseline.txt`), and the file-playback check
(`frontend/checks/stream_live_check.py`), which runs the engine shared and timer-driven through PipeWire and so
exercises the moved steps in the other modes, passed.
