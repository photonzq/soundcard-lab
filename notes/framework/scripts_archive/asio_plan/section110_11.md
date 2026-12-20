### 110.11 A short loop does not need ASIO as such: one thread can serve both directions under WASAPI or ALSA, but only ASIO hands both halves over at one instant with the driver's latencies

The user asked why the short loop of Section 110.10 depends on ASIO, and whether other tools give it. It does not
depend on ASIO as such. A short, steady loop needs three properties, and ASIO is the one interface that gives all three
by contract; the others give the first, leave the second to the program, and the third to a measurement.

**Three properties make a loop short and steady.** The first is little buffering between the frame the controller
sets and the converter, both in the program and below it in the driver. The second is one place that services the
input period just completed and the output period to be filled, with a fixed relation between the two. The third is a
known, constant offset $\Delta$ between the input's and the output's frame counters, which a demodulator referenced to a
tone needs for its phase (Section 24.4).

**ASIO gives all three by contract.** The driver makes one buffer switch for both directions, handing over the input
half just filled and the output half to fill at one sample position, and it reports the latencies that Eq. (447) adds
up [L3]. Microsoft names exclusive mode and ASIO together as the two ways around the Windows audio engine for low
latency [W22]. An ASIO driver that wraps another interface, as FlexASIO wraps PortAudio and ASIO4ALL kernel streaming
[L10], gives the same callback, but its alignment is only that of the two streams it serves below.

**WASAPI's exclusive event-driven mode, which the engine already uses, gives the first property and leaves the other
two to the program.** In this mode the endpoint buffer equals the device period, the system allocates two of them, and
the client and the hardware use them in turn [W3; W9]; the client takes a whole buffer at each event [W15]. The
engine's render loop keeps only that one buffer ahead in this mode (`engine/src/wasapi_stream.cpp`, line 419), so of
the 103.5 ms of $T_q$ measured on the laptop with a 10 ms buffer (Section 24.1), about $103.5 - 10 = 93.5$ ms lie in
the driver below WASAPI, which no design of the program reaches. Capture and render are two endpoints with two events,
started one after the other. One thread can serve both: PortAudio waits for both events in full-duplex exclusive mode
and calls one callback with input and output [L6, lines 5934 to 5938 and 6030], and JUCE paces its thread by the output
and takes the input through a small FIFO that it calls a reservoir [L7, lines 986 to 989 and 1558 to 1632]. Neither the
interface nor these libraries fix or report the phase between the two events. It lies between zero and one period,
stays the same through a session on one clock, and changes at every start, as $\Delta$ does (Section 24.3); FlexASIO's
notes add that scheduling is tighter with input and output than with either alone, even on one device [L10].

**Under WASAPI a duplex thread would change less than it seems.** Today's two threads in exclusive event-driven mode
already wake on the device's own events: the controller runs at the render event on the fast value published at the
last capture event, so the wait between them, $T_c$ and $T_r$ of Section 110.10, is the phase between the two events.
One thread serving both endpoints would wait for the same phase. It would pair each output period with a definite input
period and remove the hand-off between threads (Section 110.10, advantage 3), but not the phase and not the driver's
buffering. In timer-driven and shared modes the engine's own queue of `--queue-ms` dominates, and the engine can
shorten it itself, at the risk of underruns. Shared mode with small periods (`IAudioClient3`, Windows 10 and later)
keeps the audio engine between the two streams [W22].

**ALSA gives the same as WASAPI's exclusive mode, and JACK shows the duplex thread at work.** `snd_pcm_link` joins the
state operations of two streams, so that they start and stop together; the streams are synchronized to the sample only
where the driver reports the same synchronization ID for both [LX5]. JACK's ALSA back end calls its clients' process
callback every period [LX7], and in each call a client takes the buffer of each input port, holding the data from its
connections, and of each output port, to be written [LX6]; its capture latency is one period and its playback latency
the number of periods, 2 by default, with 3 recommended for USB devices [LX7]. PipeWire processes its graph in quanta
of, by default, 1024 frames and at least 32 [LX8]. A JACK or PipeWire client thus gets a
duplex callback from the server, with the server between the engine and the card, which Section 37 chose not to have
(Table 77, Figure 93). The engine's ALSA stream keeps four periods of 10 ms for the input and three for the output when
event-driven (Section 110.1), and starts the two streams one after the other.

**The libraries build their duplex callback from two streams too.** PortAudio, JUCE, miniaudio and RtAudio each offer
one callback with input and output over WASAPI and ALSA. Besides PortAudio and JUCE above, miniaudio ties duplex
processing to the playback side and, on its callback-driven back ends, passes the input through a ring of five capture
periods written two periods ahead [L8, lines 59091 to 59110], and RtAudio 6.0.1 opens WASAPI in shared mode only, with
rings between the device and the callback [L9, lines 5880, 5991, 5949 and 6055]. They give the convenience of one
callback, not the driver's alignment, and Section 37 rejected them for the engine because they hide the device
positions and the discontinuity flags that the ingest relies on (Table 77, Figure 94).

**Whether the fast path needs ASIO depends on the driver's buffering, which can be measured with what is built.** Every
offset measurement already reports $T_q + T_x$ with the two polls and the crossover of Eq. (42) (Section 24.2, step 1).
Run with the E2x2 in exclusive event-driven mode at its smallest device period on the Windows computer, and in ALSA at
a short period on the Linux computer, it gives the loop that today's threads achieve on that interface. If
$T_q + T_x$ comes to about 10 ms, Eq. (42) gives 8.3 to 9.6 Hz without ASIO (Section 24.1). If the E2x2's WDM path keeps
a reserve like the laptop's driver, ASIO is the way to a short loop, provided its own latencies, which the probe of
phase 2 reads, are short.

**Two earlier statements hold in a narrower sense than written.** Section 24.2 says that WASAPI has no such callback and
that the open design waits for ASIO. WASAPI indeed has no duplex callback from the driver, but one thread of the engine
can serve both endpoints; what only ASIO gives is the driver's alignment of the two directions and its reported
latencies. Section 110.10 says that the ASIO stream removes the queue. It removes the engine's queue, and the buffering
below either interface is the driver's.

Table 273 compares the ways, and Figure 348 draws the duplex thread of option B below.

![Figure 348](figures/framework_duplex_thread.png)

*Figure 348. A duplex thread in the engine's own streams, option B of D9: one thread serves the capture and the render
endpoint of one device under WASAPI's exclusive event-driven mode or ALSA's linked streams, ingesting each input period
with the fast demodulators and then rendering the next output period with the controller; the phase between the two
endpoints' periods and the driver's buffering below them stay as the driver sets them. A portable library is the design
of Figure 94, and a server between the engine and the card, as PipeWire is, that of Figure 93. Script:
`scripts_archive/asio_plan/fig_duplex_thread.py`.*

*Table 273. Ways to service input and output in one place: who pairs an input period with an output period, the phase
between them, the buffering below the program, and where each stands for the engine.*

| Way | Who pairs input and output | Phase between the input period and the output period | Buffering below the program | For the engine |
|---|---|---|---|---|
| ASIO, the vendor's driver | The driver, at one buffer switch [L3] | None by contract | The driver's, reported as its latencies | Planned (Section 110) |
| ASIO from a wrapping driver (FlexASIO, ASIO4ALL) | The wrapper, from two streams [L10] | As in the streams below | The streams' below, and the wrapper's | Not planned |
| WASAPI exclusive, event-driven, today's two threads | Nobody: the controller takes the newest fast value at its render event | From zero to one period, set at each start | Two buffers of one period [W3], and the driver's reserve (93.5 ms of the laptop's 103.5 ms) | Built |
| WASAPI exclusive, event-driven, one duplex thread | The engine's thread, waiting for both events, as PortAudio and JUCE do [L6; L7] | The same | The same | Option B of D9 |
| WASAPI shared with small periods | Two streams through the audio engine | From zero to one period | The audio engine's period and the driver's [W22] | Not planned |
| ALSA, linked streams, one duplex thread | The engine's thread, as JACK's ALSA back end does [LX7] | Started together; to the sample only with one synchronization ID [LX5] | The periods kept, and the USB driver's | Option B of D9 |
| A JACK or PipeWire client | The server's cycle [LX6] | As the server's streams below | The server's periods or quantum [LX7; LX8] | Not planned (Section 37, Figure 93) |
| A portable library (PortAudio, JUCE, miniaudio, RtAudio) | The library's thread, from two streams, with a FIFO in some [L6 to L9] | From zero to one period, or more behind a FIFO | The back end's, and the FIFO | Rejected (Section 37, Figure 94) |

**The choices this leaves, as decision D9 beside Table 270.** D8 stands as Section 110.10 gives it: within the ASIO
stream the callback remains the better place for the fast path. D9 asks what the fast path does without ASIO.

- **A. Measure first.** Run the offset measurement on the E2x2 in WASAPI's exclusive event-driven mode at its smallest
  device period, and in ALSA at a short period, and read $T_q + T_x$ and the crossover it reports. No code changes; the
  result says whether today's threads give a loop short enough for the bandwidth wanted, and whether the E2x2's
  Windows driver keeps a reserve below WASAPI. Suggested, since it settles the question that the other two options
  only assume an answer to.
- **B. A duplex thread in the engine's WASAPI exclusive event-driven and ALSA streams** (Figure 348). One thread serves
  both endpoints of one device: it waits for the capture period, ingests it with the fast demodulators, and renders the
  next output period with the controller. It works on both systems without the SDK, removes the hand-off between
  threads and fixes which input period each output period follows; on ALSA it can also start the two streams together
  through `snd_pcm_link`. It keeps the phase between the two endpoints' periods under WASAPI and the driver's buffering
  under both, serves only input and output on one device, and changes the engine's stream threads, their restarts after
  errors, and their checks.
- **C. The short loop through ASIO only**, as D8 stands. Today's threads stay for WASAPI and ALSA, and a short loop
  needs Windows and a vendor's ASIO driver; Linux has none.
