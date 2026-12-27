## 163. A Bluetooth audio device under Windows: the engine opens it in shared mode like any endpoint, and the radio link adds a delay outside the reported latency, a second clock and a lossy codec

The user asked whether the program's Windows side would work with a paired Bluetooth audio device, to be judged from
documents and code, since no such device is at hand to test. This section reads how Windows presents a Bluetooth
device (Section 163.1), what the engine does when one is chosen (Section 163.2), what the radio link adds to a
measurement (Section 163.3), and what each of the program's measurements would then give (Section 163.4); Section
163.5 sets out the cases. Nothing was built or run. The sources are Microsoft's pages, the engine's code and two
third-party projects, recorded in `research_records/bluetooth/sources.md`.

### 163.1 Windows presents a Bluetooth device as ordinary audio endpoints and chooses its profile itself

Bluetooth Classic audio has two profiles [W26]. The Advanced Audio Distribution Profile (A2DP) carries stereo playback
only. Windows takes the first codec that both sides support, in the order aptX Adaptive (lossless, from Windows 11
version 24H2 and only with select Qualcomm radios), AAC (Windows 11), aptX Classic and SBC, the codec that every A2DP
device must have. The Hands-Free Profile (HFP) carries mono in both directions, for the device's microphone: wideband
speech at 16 kHz with the mSBC codec, or narrowband speech at 8 kHz. Microsoft's page gives no sampling rate for A2DP;
the engine reads the rate that the endpoint reports.

How the profiles appear as endpoints depends on the version of Windows [W26]:

- Windows 10 makes up to three endpoints: "{device} Stereo" for the A2DP output, and "{device} Hands-Free" for the HFP
  output and input. While anything uses the hands-free endpoints, the device runs HFP, and audio sent to the stereo
  output is discarded.
- Windows 11 makes one output endpoint and, for a device with HFP, one input endpoint, and chooses the profile itself:
  HFP while a program has the input open or plays a stream of the category Communications, A2DP otherwise. It
  resamples every stream to the profile in use, so that a stream at 48 kHz reaches a device in HFP at 8 or 16 kHz, and
  it returns the device to A2DP once the microphone is closed.

Bluetooth LE Audio, which Windows 11 carries from version 22H2 on hardware and drivers that support it, uses the LC3
codec in frames of 7.5 or 10 ms [W27]. Its drivers offer stereo playback for media at 48 kHz (80 or 96 kbps), 32 kHz
(64 kbps) or 24 kHz (48 kbps), and mono playback and capture for voice at 32, 24 or 16 kHz (64, 48 or 32 kbps). They
offer no format in the raw signal-processing mode, the mode in which Windows applies no processing to a stream [W27,
W30]. Table 385 sets out the formats that Microsoft's pages give, and Figure 481 shows the highest frequency each can
carry, half its sampling rate.

Windows' volume control reaches the device itself. A Bluetooth Classic accessory must implement the absolute volume of
the remote-control profile AVRCP, change its audible volume when Windows sends a new value, and mute fully at 0 [W28].

*Table 385. The Bluetooth audio formats that Microsoft's pages give for Windows [W26, W27]. LE Audio's media formats are
those for a stereo device; a single earbud takes them in mono, and 16 kHz as well. The highest frequency is half the
sampling rate; a lossy codec may cut lower.*

| Profile and use | Direction | Channels | Sampling rate | Codec and bit rate | Highest frequency | Windows |
|---|---|---|---|---|---|---|
| A2DP, media | Output | 2 | Not given | aptX Adaptive (lossless), AAC, aptX Classic or SBC, the first that both support | Not given | 10 (SBC, aptX Classic); 11 (all four, aptX Adaptive from 24H2 on select radios) |
| HFP, wideband speech | Both | 1 | 16 kHz | mSBC | 8 kHz | 10 from 1703; 11 |
| HFP, narrowband speech | Both | 1 | 8 kHz | The page's glossary names SBC | 4 kHz | 10; 11 |
| LE Audio, media | Output | 2 | 48, 32 or 24 kHz | LC3, 80 or 96, 64, or 48 kbps | 24, 16 or 12 kHz | 11 from 22H2 |
| LE Audio, voice | Output | 1 | 32, 24 or 16 kHz | LC3, 64, 48 or 32 kbps | 16, 12 or 8 kHz | 11 from 22H2 |
| LE Audio, voice | Input | 1 | 32, 24 or 16 kHz | LC3, 64, 48 or 32 kbps | 16, 12 or 8 kHz | 11 from 22H2 |

![Figure 481](figures/framework_bt_bands.png)

*Figure 481. The highest frequency that each Bluetooth format in Microsoft's pages can carry, half its sampling rate,
with LE Audio's LC3 bit rates (Table 385; [W26, W27]); the dashed line marks 20 kHz for reference. A lossy codec may cut
lower, and A2DP's rates are not in those pages. Script: `scripts_archive/bluetooth/fig_bluetooth.py`, which draws
Figures 481 to 486.*

### 163.2 The engine lists and opens a Bluetooth endpoint as any other, in shared mode, and treats a lost link as a lost device

The engine lists every active endpoint that Windows' audio device interface gives (`engine/src/wasapi_devices.cpp`,
line 90) and does not ask how a device is connected, so a paired Bluetooth device appears in its device lists under
the names of Section 163.1. What follows from the code:

- **Shared mode works with any endpoint.** The engine takes the endpoint's mix format, or asks for 32-bit floats and
  lets Windows' resampler convert when another rate or channel count is asked for (`engine/src/wasapi_stream.cpp`,
  lines 272 to 280). It asks for the raw mode only where the endpoint reports that it supports it (lines 215 to 226).
  An LE Audio endpoint never does [W27], so its streams run in the default mode with whatever processing the driver
  adds, which the engine's survey of effects lists.
- **Exclusive mode on a Bluetooth endpoint is not documented.** The engine tries five sample formats at the rate and
  channel count asked for (line 254) and, when the endpoint takes none, refuses with "no format accepted in exclusive
  mode at R Hz, C channels" (line 268). In exclusive mode WASAPI's format check answers only whether the format is
  supported [W29], so the message cannot tell a driver that takes no exclusive stream from one that lacks the format.
  A device whose exclusive use the user has switched off fails later, when the stream is initialized [W29].
- **The duplex loop is not available.** It serves both directions from one thread and needs both streams exclusive,
  event-driven, at one rate and on one device (`engine/apps/engine_main.cpp`, lines 709 to 718), so on a Bluetooth
  endpoint each direction runs in a thread of its own, as with two devices.
- **The device's microphone switches the whole device.** Under Windows 11, opening the Bluetooth input puts the device
  into HFP, so a measurement of the Bluetooth output that also records the device's microphone runs at 8 or 16 kHz in
  mono; under Windows 10 the stereo output then falls silent [W26]. The engine's streams do not set the category
  Communications, so its output alone keeps the device in A2DP.
- **A lost link is a lost device.** A link that drops, a device carried out of range or one that connects to another
  host invalidates the stream. The engine keeps running with its results, marks the stream lost and waits for the
  device to be reconnected and the stream reopened from the pages (Section 61; `engine_main.cpp`, from line 5201).

Figures 482 to 484 follow the three paths: the output by A2DP with the return through a wired interface (Figure 482),
the switch to HFP when the device's microphone is opened (Figure 483), and LE Audio (Figure 484).

![Figure 482](figures/framework_bt_a2dp.png)

*Figure 482. The engine's output to a Bluetooth device by A2DP and back through a wired interface, limited: it plays in
shared mode, but the radio link adds a delay that no latency figure includes, the device and the interface run on two
clocks, and the codec is lossy (Sections 163.2 and 163.3; [W26]).*

![Figure 483](figures/framework_bt_hfp.png)

*Figure 483. Opening the Bluetooth device's microphone, bad for measuring its output: Windows 11 then runs the whole
device in HFP and resamples every stream to 8 or 16 kHz in mono (Section 163.2; [W26]).*

![Figure 484](figures/framework_bt_le_audio.png)

*Figure 484. The same over LE Audio, limited: stereo media at up to 48 kHz through LC3, a microphone at up to 32 kHz in
mono, and no raw mode (Section 163.1; [W27]).*

### 163.3 The radio link adds a delay that no latency figure includes, a second clock, a lossy codec and the device's own volume

**The delay.** The latency that WASAPI reports ends at the Bluetooth driver; the radio link and the device's buffer come
after it. FlexASIO's documentation notes that the latency an audio interface reports leaves out the hardware below it,
so that over Bluetooth it leaves out the Bluetooth stack and is far too low [L10]. Microsoft's pages give no figure for
the delay, and nothing in them says that it stays the same through a reconnection or while the device adjusts its own
buffer. For a tone of frequency $f$, a change $\Delta\tau$ of the path's delay steps the lock-in's phase by

$$
\Delta\varphi = 2\pi f\,\Delta\tau . \tag{561}
$$

A change of one sample period at 48 kHz, $\Delta\tau = 1/(48\,000\ \mathrm{s^{-1}}) = 20.8\ \mu\mathrm{s}$, steps the
phase of a 1 kHz tone by
$\Delta\varphi = 2\pi \times 1000\ \mathrm{s^{-1}} \times 20.8 \times 10^{-6}\ \mathrm{s} = 0.131\ \mathrm{rad}$, or
7.5°.

**The second clock.** A Bluetooth device plays on its own oscillator, and the wired interface that records the result
samples on another, so the loop has the two clocks of Section 44.3, whatever the device does to match its playback to
the stream it receives, which Microsoft's pages do not describe. With a fractional offset $\delta$ between the two, the
tone reaches the input at $f(1 + \delta)$ in the input's time base, and the lock-in's phase turns at

$$
\frac{d\varphi}{dt} = 2\pi f\,\delta . \tag{562}
$$

For an offset of the size measured on the Linux test computer's card against UTC, $\delta = 19.1 \times 10^{-6}$
(Sections 41.5 and 44.3), a 1 kHz tone turns by
$2\pi \times 1000\ \mathrm{s^{-1}} \times 19.1 \times 10^{-6} = 0.120\ \mathrm{rad/s}$, 6.9° a second, and makes a
full turn in $1/(f\delta) = 1/(1000\ \mathrm{s^{-1}} \times 19.1 \times 10^{-6}) = 52.4$ s.

**The codec.** Every A2DP codec that Windows uses is lossy except aptX Adaptive's lossless mode on select hardware
[W26], and LE Audio's LC3 carries stereo at 48 kHz in 96 kbps at most [W27]. Against 16-bit PCM at the same rate the
compression ratio is

$$
r = \frac{f_s\, b\, N_\mathrm{ch}}{R}
  = \frac{48\,000\ \mathrm{s^{-1}} \times 16\ \mathrm{bit} \times 2}{96\,000\ \mathrm{bit\,s^{-1}}} = 16 ,
\tag{563}
$$

with $f_s$ the sampling rate, $b$ the bits per sample, $N_\mathrm{ch}$ the channels and $R$ the codec's bit rate. A
noise floor or a distortion measured through the link is therefore largely the codec's, and how a codec treats one
steady tone is its own; the program cannot separate it from the device's analog stages.

**The volume.** Windows sets the device's own volume through AVRCP [W28], so an output level in dBFS gives a level at
the device's output that holds only at the volume set when it was calibrated.

### 163.4 What each of the program's measurements would give

Table 386 takes the program's measurements one by one through a Bluetooth output recorded by a wired interface, and
through the device's microphone; Figure 485 shows the same at a glance. Three of them need a word more:

- **The stepped-sine response.** A run's pilot is searched for over the streams' buffering plus 0.5 s by default; a
  longer path needs the engine's start option `--pilot-search-s` (Section 89.9; `engine/src/fra_run.h`, lines 89 to
  93). The radio's delay is not known beforehand, so the option needs a margin.
- **The impulse method and the synchronised sweep.** Both read the delay from the response itself. The period must hold
  the path's delay and the response's decay, Eq. (126), which allows 2.73 s at 48 kHz with the order 17 (Section 40.1);
  the sweep places its windows around the linear response's peak, wherever it falls (Section 46, Eq. 167). QuantAsylum's
  library for its analyzers does the same with a Bluetooth output: it plays a chirp in dBFS through the device, records
  the acoustic result with the analyzer's input and places its window around the impulse response's peak, not at a
  known delay [M23].
- **The lock-in.** Its amplitude scales with the device's volume; its phase holds the radio's delay, turns with the
  clock offset (Eq. 562) and steps whenever the delay changes (Eq. 561).

*Table 386. What the program's measurements would give with a Bluetooth device under Windows, from Sections 163.1 to
163.3; none of it has been tried on a device.*

| Measurement | Through a Bluetooth output, recorded by a wired interface | Through the device's microphone | See |
|---|---|---|---|
| Levels, meters and spectrum | Work; the level holds at the device's volume, and the floor is largely the codec's | Work within half the profile's rate: 4, 8 or at most 16 kHz | 163.1, 163.3 |
| Stepped-sine response | Works if the pilot's search covers the radio's delay | As on the left, within that band | 89.9 |
| Lock-in amplitude | Works, scaled by the device's volume | Within that band | 163.3 |
| Lock-in phase | Holds the radio's delay, turns with the clock offset and steps when the delay changes | As on the left | Eqs. 561, 562 |
| Distortion and noise | Measure the codec and the device together | As on the left | 163.3 |
| Impulse method and synchronised sweep | Work if the period holds the delay and the decay; the delay is read from the response | Within that band | 40.1, 46 |
| Slip test and alignment checks | Not meaningful: the path has no fixed delay | As on the left | 163.3 |
| Exclusive mode and the duplex loop | Not documented: the driver's choice | As on the left | 163.2 |

![Figure 485](figures/framework_bt_measurements.png)

*Figure 485. What each of the program's measurements gives through a Bluetooth output recorded by a wired interface,
and through the device's microphone (Table 386): none works without a caveat, the tests of a fixed alignment are not
meaningful, and exclusive mode is left to the driver.*

### 163.5 The cases for the user

1. **Nothing to change.** A Bluetooth device already works as a shared-mode endpoint: the user chooses it in the
   Settings dialog, starts the engine with `--pilot-search-s` widened for stepped-sine runs, keeps the device's
   microphone closed while measuring its output, and reads the results with the caveats of Table 386.
2. **A mark for Bluetooth endpoints** (Figure 486). The engine would mark a stream whose endpoint is a Bluetooth
   one; the pages would show a note on its delay, clock and codec; the FRA would widen its pilot search by itself;
   and the refusal of exclusive mode would name Bluetooth. It needs a property that marks an endpoint as Bluetooth,
   which the pages read here do not name and which would have to be found and checked on a device.
3. **A test once a device is at hand.** List the endpoints (Windows 11: one output and one input), open the output in
   shared and in exclusive mode, record the output through a wired interface with a stepped-sine run and an impulse
   measurement, open the device's microphone during a run to see the switch to HFP, and switch the device off in a run
   to check the lost-device path.

Which to take is the user's decision. Case 1 needs nothing now; case 3 settles what the documents leave open, exclusive
mode, the size and steadiness of the delay and how the device matches its rate, before the work of case 2 is worth
doing.

![Figure 486](figures/framework_bt_mark.png)

*Figure 486. Case 2, open: a mark for Bluetooth endpoints, which the stream status carries to the pages and which widens
the FRA's pilot search and names Bluetooth in the refusal of exclusive mode; it needs a property that identifies a
Bluetooth endpoint, confirmed on a device.*
