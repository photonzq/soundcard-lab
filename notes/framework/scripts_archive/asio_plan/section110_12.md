### 110.12 The user's decisions D8 and D9, and the order of the build

The user found the reasons of Sections 110.10 and 110.11 convincing and decided:

- **D8: the fast path runs in the callback** (option a). In the ASIO stream the fast demodulators and the controller run
  in the driver's callback, the demodulators first, as `ingest_packet` and `output_render` already call them; the two
  places of `fast_feed` whose work the half does not bound (Section 110.10) are bounded first.
- **D9: a duplex thread in the engine's own streams** (option B). WASAPI's exclusive event-driven mode and ALSA get a
  mode in which one thread serves the capture and the render endpoint of one device (Figure 348), so that the fast
  path runs in one thread on every system, with or without ASIO.

**The duplex thread serves whichever endpoint is ready, the capture first when both are.** Under WASAPI it waits for
either event, with the capture's first, so that when both are signalled it ingests the input period before it renders;
under ALSA it polls both streams' descriptors and starts them linked through `snd_pcm_link`. Each endpoint is thus
served at its own event, as today, and neither is held back to wait for the other: an input period is ingested as soon
as it is ready, with the fast demodulators, and an output period is rendered at its own event, with the controller
acting on the newest value in the same thread. A long step of one still delays the other, as it would delay a thread
that waits on the processor today. The thread does not wait for one event when the other
is due, so when the two events fall close together their order can change from period to period, and with it the loop's
delay by one period; the thread therefore measures the time from each capture event to the next render event and
reports it with the stream's status, and a short wait for a capture event that is about to come is left as a later
setting for the user. The duplex mode needs both endpoints on one device, so on one clock: under WASAPI the two
endpoints' container identifiers must agree, under ALSA the two streams must be one card's.

**The order of the build.** Each step is a commit on a branch in a working clone, merged into the main branch when a
part is done, with the plan's "as built" text written beside it:

1. **The SDK and the build** (phase 1 of Table 269). Steinberg's link for the SDK leads to
   `ASIO-SDK_2.3.5_2026-12-10.zip` of 10 December 2026, 8 658 065 bytes, version 2.3.5 and newer than the 2.3.4 that
   references [L3] to [L5] describe; its licence and guidelines are read again before its files come into the
   repository (Section 110.9, D2). CMake compiles the host files under `ENGINE_WITH_ASIO`; the build without ASIO and
   FFTW, the build with FFTW, and the build with ASIO are each made without warnings.
2. **The duplex thread under WASAPI**, an option for exclusive event-driven streams on one device, with the measured
   phase in the status and the engine's checks, on the Windows computer.
3. **The duplex thread under ALSA**, with linked streams, built and checked on the Linux computer.
4. **The ASIO control thread and the probe** (phase 2), run on the Windows computer, where the E2x2's ASIO driver is
   registered as "TOPPING Pro USB Audio Device".
5. **The ASIO stream** (phase 3) with a simulated driver, the two bounds of `fast_feed` included.
6. **The engine, the gateway and the pages** (phases 4 to 6), with the duplex mode and ASIO in the Settings dialog.
7. **The notes and the live checks** (phases 7 and 8).
