## 185. The best interface at start: whole interfaces ranked by what their drivers report, opened at a rate the user can limit

The user asked for a usability feature: when several audio interfaces are connected, the program should rank them by
their specifications (the highest sample rate, the bit depth, the channel count), open the best by default, and try to
open it at its highest sample rate. Today the engine opens the system's default devices at a modest rate, so an
interface plugged in beside the computer's own devices has to be chosen in the Settings dialog after every start. This
section reads how the engine chooses today (185.1) and what the device list knows about each endpoint (185.2),
explains why a ranking has to take whole interfaces rather than single endpoints (185.3), proposes ranking rules and
applies them to the devices recorded on this project's two computers (185.4), weighs the rate to open at (185.5) and
when the choice should apply (185.6), draws four ways (185.7), lists the engine's work (185.8) and puts the choices to
the user (185.9). Nothing is built.

### 185.1 Today the engine opens the system's defaults, and nothing chosen reaches the next start

The engine's own help (`engine/apps/engine_main.cpp`, the texts of the device and timing options) gives its choice at
start when no option names a device:

- On Windows it opens the default endpoint of each direction, the one Windows gives the console role, in exclusive
  mode, at the endpoint's mix rate, the rate that Windows' sound settings give its default format.
- On Linux it opens the first card's PCM in exclusive mode, at 48 kHz or the nearest rate the PCM takes.
- On Android it opens AAudio's default devices, which follow Android's routing, in exclusive mode (AAudio's MMAP path
  where the phone grants it), at the device's own rate.
- An ASIO driver is opened only with `--asio` or when it is chosen in the Settings dialog (Section 110.19).

The launcher adds `--capture-shared` and `--render-shared` when it is started with `--shared`, and `--instance` for a
further copy, but it names no device and no rate (`launcher/launcher.cpp`). After the start, a device or a rate chosen
in the Settings dialog reopens that stream (`frontend/web/settings.js`, the rate lists); on the E2x2 a new rate reopens
both directions, since its capture endpoint is the playback's implicit feedback (Section 65.1). A preset's step
"Audio interface" restores a device, its mode, rate and buffer when the preset is loaded (Section 86;
`gateway/src/preset.cpp`). None of these reaches the next start. The browser check of Section 65.5, for one, starts
the engine on the computer's own card and then chooses the E2x2 and its rate in the main page's lists.

### 185.2 The device list keeps the rates an endpoint accepts, but only the number of its formats and channel counts

The device list (`interfaces.md`, Section 17.6; `engine/src/device_list.h`) holds one record for each endpoint and
direction. A record says whether the endpoint is the system's default, gives its shared-mode mix format (rate, channels
and sample format), the number of formats it accepts in exclusive mode and which of the eight rates from 44.1 to
384 kHz it accepts there (one bit each, `kDeviceRates`), whether the engine uses it, its identifier and name, its
backend (the system's or an ASIO driver) and an ASIO driver's buffer sizes; three words are reserved. At start the
list is filled before either stream opens ("Probe before opening either exclusive PCM", `engine_main.cpp`), so a
ranking could read it before the engine chooses.

For each endpoint, `device_list_refresh` (`engine/src/device_list.cpp`) asks the system's probe,
`audio_exclusive_formats`, which combinations of rate, channel count and sample format the endpoint accepts in
exclusive mode, and receives up to 64 of them. The record keeps their number and the rates among them; the channel
counts and the formats are dropped. Table 423 gives what each system's probe asks and what the record then knows. An
endpoint that another program holds in exclusive mode answers nothing (the probe returns $-1$), so no rate of it is
known; only the engine's own endpoint keeps its last answer.

*Table 423. What the device list knows about an endpoint, by system, as the code stands.*

| What a ranking needs | Windows (WASAPI) | Linux (ALSA) | Android (AAudio) | An ASIO driver (Windows) |
|---|---|---|---|---|
| The rates accepted | Probed: `IsFormatSupported` in exclusive mode for each of the eight rates, each channel count tried and five formats (`wasapi_exclusive_formats`, `engine/src/wasapi_devices.cpp`) | Probed: each of the eight rates tested with each channel count tried and four formats, rate and channels checked together (`engine/src/alsa_devices.cpp`) | The rates Android lists for the device, as the app reports them (Section 159.54); whether AAudio's MMAP path opens at one shows only when a stream opens | The rates the driver accepts (`ASIOCanSampleRate`) |
| The sample formats | Probed among int16, int24, int24-in-32, int32 and float32; only their number kept | Probed among S32_LE, S24_3LE, S16_LE and FLOAT_LE, with the significant bits the driver states; only their number kept | Unknown until a stream opens | Int32 or float32 only, from the channels' sample types |
| The channel counts | Tried from 1 to the mix format's count, or to 2 where that is more; counts above the mix format's stay unknown; the counts found are dropped | Tried 1 and 2, or up to the card's least count where that is more (the E2x2 opens only with its six); the card's largest count unknown; the counts found are dropped | Unknown | The driver's inputs or outputs |
| Which endpoints form one device | Not in the record; Windows' container ID, which the engine reads only from an open stream, for the duplex mode (`wasapi_same_device`, `engine/src/wasapi_stream.cpp`) | The card, in the PCM's identifier `hw:CARD=<id>,DEV=<n>` | Not in the record: the app reports an identifier, a name and the rates | One record in each direction's list under one identifier |
| The system's default | `is_default`, for the console role | The PCM "default" (PipeWire or PulseAudio), listed first, for shared mode only | The default devices | None |

No record says what a ranking by specifications would most want to know. The converters' own resolution, noise and
distortion are not among the driver's answers: a 32-bit container is accepted by converters of very different
quality. Nothing says which channels are analog: four of the E2x2's six channels in each direction are its digital
loopback channels (Section 65.1). And nothing says whether an endpoint belongs to hardware at all or to a virtual
device.

### 185.3 A ranking has to take whole interfaces, since the output and the input need one clock and one rate

Section 18 gives the first reason: "Outputs and inputs on two different devices run from two clocks, so $\Delta$
drifts". Section 16 gives the second: a measurement that compares the output with the input needs one rate, and "the
FRA refuses ('Input and output rates differ.'), the sweeper refuses, and a reference tone's phase in code 97 is
refused". Ranking each direction on its own can break both. The laptop's own devices show it (Section 16, Table 19
and the paragraph after it): its speakers accept 44.1, 48, 88.2, 96, 176.4 and 192 kHz in exclusive mode and its
microphone 48 kHz alone, so the best output by rate runs at 192 kHz, and no input of the laptop can join it there.

An interface here is the set of endpoints that one clock serves, and each system names it differently:

- Windows gives every endpoint of one physical device one container ID (`PKEY_Device_ContainerId`, the comment at
  `kContainerId` in `engine/src/wasapi_stream.cpp`), and the engine's duplex mode already takes two endpoints of one
  container as one device (`wasapi_same_device`; Section 110.12). Microsoft's driver guidance speaks of integrated
  devices being "correctly grouped with the computer's device container" ("Using Microsoft OS ContainerID
  Descriptors", Microsoft Learn,
  https://learn.microsoft.com/en-us/windows-hardware/drivers/install/using-microsoft-os-containerid-descriptors),
  the system container whose ID is 00000000-0000-0000-ffff-ffffffffffff ("ProductInstance.FindTargetFromContainer
  Method", Microsoft Learn,
  https://learn.microsoft.com/en-us/windows-hardware/test/hlk/api/productinstancefindtargetfromcontainer-method).
  The laptop's own speakers and microphone would then form one interface. Their container IDs have not been read on
  the laptop, and whether one clock serves all of a computer's own audio devices is not established.
- On Linux an interface is a card: the PCMs `hw:CARD=E2x2,DEV=0` of both directions are the E2x2, whose capture is the
  playback's implicit feedback, one rate for both (Section 65.1).
- An ASIO driver is one interface by construction: one record serves both lists, and the E2x2's driver "runs on one
  clock source, its own" (Section 110.16).
- On Android nothing in the list pairs an input with an output. The app reports each device's identifier, name and
  rates (Section 159.54); pairing by the product name would be a guess.

Within one interface a direction can have several endpoints. Under Windows, Topping's driver shows the E2x2 as the
stereo devices 'Analog 1/2', 'Loopback 1/2' and 'Loopback 3/4' for capture and 'Playback 1/2', 'Playback 3/4' and
'Playback 5/6' for render (`e2x2_frame_drops.md`, Section 5.5). The ranking therefore also needs a rule for the
endpoint of each direction that it opens: the system's default where it is among them, else the one that accepts the
highest rate, else the first listed. Names are not used, since they are whatever the driver calls its endpoints.

### 185.4 Ranking rules, and what they would choose on the project's two computers

A proposal for the ways that rank whole interfaces, (b) and (c) in 185.7, applied in this order:

1. An interface with an input and an output ranks above one with a single direction.
2. Then the highest rate at which an input and an output of the interface both accept exclusive mode.
3. Then the most bits per sample among the formats that both directions accept at that rate, as the driver states
   them: 32 for int32, 24 for int24 and int24-in-32, 16 for int16, and 24 for float32, its significand. This needs
   the formats kept in the record (185.8).
4. Then the most input channels, then the most output channels, as far as the probe tried them (Table 423).
5. Then the system's default, and last the order of the list.

The rate comes first because the user named it first. A measurement interface and a computer's own codec often tie
on the rate and on the bits, as Table 424 shows, so the channels or the default decide between them.

*Table 424. What the rules of 185.4 would find on the devices recorded on this project's computers. The rows come from
the records named, taken at different times; each says what the driver answered then.*

| Computer | Interface | What its endpoints accepted (record) | Highest rate both directions accept | Bits | Channels | Rank under the rules |
|---|---|---|---|---|---|---|
| The laptop, Windows | Its own devices | Speakers: 44.1 to 192 kHz, 1 or 2 channels, int16, int24 or int24-in-32; microphone: 48 kHz only, 2 channels, int16 or int24-in-32 (Section 16, Table 19) | 48 kHz | 24 | 2 in, 2 out | First when the E2x2 answers as recorded below, at the 48 kHz the laptop's devices run at today |
| Windows | The E2x2 through Topping's driver (WASAPI) | 'Playback 1/2' accepted no format at 44.1, 48, 96 or 192 kHz, and 'Analog 1/2' one at 44.1 kHz only, the rate the device ran at; exclusive mode only at the rate set in the driver's control panel (`e2x2_frame_drops.md`, Section 5.5) | None in that record | None | 2 in, 2 out for each stereo device | Below the laptop's own devices; at best the control panel's one rate |
| Windows | The E2x2's ASIO driver | Six inputs (Analogue 1 and 2, Loopback 1 to 4) and six outputs (Playback 1 to 6), all Int32LSB, 44.1 to 192 kHz (Section 110.16) | 192 kHz | 32 | 6 in, 6 out | First, if ASIO drivers are ranked (185.9, C4) |
| The Linux test computer | Its built-in codec (Realtek ALC283) | Two outputs and three inputs at 44.1, 48, 96 and 192 kHz, 16, 20 or 24 bits (Section 16, from `/proc/asound`) | 192 kHz | 24 | 2 in, 2 out as the probe tries them | Second |
| The Linux test computer | The E2x2 | Six channels each way in 32-bit containers, 24 bits on the capture; 44.1 to 192 kHz both ways (Sections 16 and 65.1) | 192 kHz | 24, the capture's | 6 in, 6 out, four of each its loopback | First, by its channels |

On the Linux test computer the rules would choose the E2x2 at 192 kHz, by its channel count alone, four of its six
channels being its loopback; with the channels left out, the two would tie and the first card, the codec, would stay,
as today. On the laptop with the E2x2 plugged in and answering as recorded, the rules would keep the laptop's own
devices at 48 kHz unless ASIO drivers are ranked. In neither case do the rules see how the converters measure; they
see what the drivers answer.

### 185.5 The highest rate costs the default band's low end, the lines' width and load, all set in points today

The user asked to open at the highest rate. At 192 kHz the E2x2 measured as well as at 48 kHz, with no gaps (Section
65.2, Table 128). The costs fall on the program's defaults, which are set in points, not in hertz.

The default spectrum has 8192 points and the window HFT144D (Sections 60.1 and 63). Its lines are $\Delta f = f_s/N$
apart, and the main page's measurement band, 20 Hz to 20 kHz by default (`gateway/src/main_page.cpp`), starts at its
first bin above DC's main lobe (`interfaces.md`, Section 18; Section 65.3):

$$
f_\mathrm{first} = \max\!\left(h + 1,\ \left\lceil \frac{f_\mathrm{lo}}{\Delta f} \right\rceil\right) \Delta f,
\qquad \Delta f = \frac{f_s}{N}, \tag{587}
$$

with $h$ the half width of the window's main lobe in bins (7 for HFT144D, `interfaces.md`, Section 18), $f_\mathrm{lo}$
the band's lower edge and $N$ the transform's length in points. For $N = 8192$ and $f_\mathrm{lo} = 20$ Hz:

- at 48 kHz, $\Delta f = 48\,000/8192 = 5.859$ Hz and $\lceil 20/5.859 \rceil = 4 < h + 1 = 8$, so
  $f_\mathrm{first} = 8 \times 5.859 = 46.9$ Hz;
- at 192 kHz, $\Delta f = 192\,000/8192 = 23.44$ Hz and $f_\mathrm{first} = 8 \times 23.44 = 187.5$ Hz;
- at 384 kHz, $\Delta f = 384\,000/8192 = 46.88$ Hz and $f_\mathrm{first} = 8 \times 46.88 = 375$ Hz.

Keeping the band's start at 20 Hz needs $N \ge (h + 1) f_s / f_\mathrm{lo}$: 19 200 points at 48 kHz, 76 800 at
192 kHz and 153 600 at 384 kHz. At the default length, then, a THD+N or noise reading at the highest rate covers a
band that starts four or eight times higher than at 48 kHz, and the spectrum's lines are four or eight times wider; a
transform long enough for the old band takes four or eight times as many points. Figure 548 shows the band's start for
three lengths.

![Figure 548](figures/framework_best_rate_band.png)

*Figure 548. Where the main page's measurement band starts (Eq. 587), against the rate the input runs at, for the
default spectrum's 8192 points and for 32 768 and 131 072 points, with the default window HFT144D ($h = 7$) and the
band's default lower edge of 20 Hz; the markers are the eight rates the device list's probe tries. The rule is
evaluated, not measured. Plot: `scripts_archive/best_interface/fig_best_rate_band.py`.*

The load of the spectrum's transforms grows in proportion to the rate at a fixed length and overlap, since the number
of transforms a second is $f_s/((1 - o)N)$ and each takes the same time:

$$
u = \frac{f_s}{(1 - o)\,N}\; t_N, \qquad u(f_s) = u(f_0)\,\frac{f_s}{f_0}, \tag{588}
$$

with $u$ the share of a core for one channel, $o$ the overlap, $t_N$ one transform's time and $f_0$ the rate at which
$u$ was measured. `performance_review.md` ("The FFT takes at most a few per cent of a core per channel") measured
$u = 0.050$ % at the defaults at 48 kHz, which Eq. 588 makes $0.050 \times 4 = 0.20$ % at 192 kHz and
$0.050 \times 8 = 0.40$ % at 384 kHz. For the longest spectrum with the most overlap (524 288 points at 96.875 %) it
measured 6.4 % at 192 kHz with pocketfft and 2.3 to 2.8 % with FFTW, PFFFT or MKL; at 384 kHz these become 12.8 % and
4.6 to 5.6 %. Eight channels, transformed one after the other on one thread, took 51 % at 192 kHz with pocketfft and
19 to 22 % with the faster libraries; at 384 kHz that is 102 %, more than the thread has, and 38 to 44 %. The packages
link FFTW (`packaging/build_package_windows.cmd`, `packaging/build_package_linux.sh`). The whole engine took 4.3 % of
a core at the main page's defaults at 48 kHz on the Linux test computer (the same section of
`performance_review.md`). Its other work for every frame, such as the generator's streaming sources and the input
filter (Section 71), grows with the rate too; the whole engine has not been measured above 48 kHz.

Four cases for the rate follow; none is chosen here (185.9, C3):

- *R1*: the highest rate that the interface's input and output both accept, as the user asked.
- *R2*: the highest rate both accept up to a limit set in the Settings dialog; the limit's first value is itself a
  case: 48, 96 or 192 kHz.
- *R3*: the rate as today (the endpoint's mix rate on Windows, 48 kHz or the nearest on Linux, the device's own on
  Android); the ranking then chooses the interface only.
- *R4*: R1 or R2, with the spectrum's default length scaled by $f_s/(48\ \mathrm{kHz})$, so that $\Delta f$ and
  $f_\mathrm{first}$ stay those of 48 kHz (Eq. 587) and only the load grows (Eq. 588).

### 185.6 The choice would apply at start only, to what nothing else names, and never move a running stream

- At start, for a direction that nothing names: no `--capture-device` or `--render-device`, and no `--asio`. A rate
  given with `--rate` stays the rate. A preset loaded later overrides the choice, as it overrides today's defaults.
- In exclusive mode. In shared mode the system's mixer sets the rate. On Linux the shared PCM is "default", which
  PipeWire or PulseAudio serves, so there is nothing to rank; on Windows the ranking could still choose the endpoints
  (185.9, C6).
- Only among interfaces that answer: one that another program holds answers nothing at the probe and is passed over.
- If the chosen interface fails to open at the chosen rate, the engine tries the next lower rate that both directions
  accept, then the next interface, then the system's default as today, and names each failure and each step on its
  console.
- Never while running: an interface plugged in later appears in the list after a refresh, and nothing reopens by
  itself.
- The Settings dialog says in one line which interface was chosen at start and at which rate, with an info icon whose
  bubble gives the rules, as the pages' other explanations do.
- Whether the last choice made in the Settings dialog is remembered for the next start is a choice for the user
  (185.9, C5); today nothing is.

### 185.7 Four ways, from ranking each direction apart to offering the best interface in Settings

- *Way (a), each direction ranked apart* (Figure 549). The best input and the best output, each by its rate, formats
  and channels, are opened at start. It needs no grouping, but it can pair endpoints of two devices, whose offset
  drifts (Section 18), at two rates, which the FRA and the sweeper refuse (Section 16). On the laptop it would pair
  the speakers at 192 kHz with the microphone at 48 kHz.
- *Way (b), whole interfaces ranked and opened at the highest rate both directions accept* (Figure 550). Rules 1 to 5
  of 185.4 on interfaces grouped by container, card or driver, with the rate case R1. It opens one clock at one rate,
  but at the default transform length the highest rate raises the band's start and widens the lines (Eq. 587), and it
  raises the load (Eq. 588).
- *Way (c), whole interfaces ranked and opened at the highest rate up to the user's limit* (Figure 551). As (b), with
  the rate case R2 or R4: the user's limit is set in the Settings dialog and kept for the next start. What limits it
  is what the drivers answer: rates and formats rather than the converters' quality, and channels only as far as the
  probe tries them (Table 423).
- *Way (d), the system's default kept and the best interface offered* (Figure 552). The engine starts as today; the
  Settings dialog marks the best interface by the same rules and opens both its directions with one click. Nothing
  changes by itself, so nothing can surprise, but the user clicks after every start unless the choice is remembered
  (C5).

![Figure 549](figures/framework_best_apart.png)

*Figure 549. Way (a): the inputs and the outputs ranked apart, by rate, formats and channels; the best of each may be
on two devices, whose clocks drift, and at two rates. Drawing:
`scripts_archive/best_interface/fig_best_interface_designs.py`.*

![Figure 550](figures/framework_best_max.png)

*Figure 550. Way (b): the endpoints grouped into interfaces by container, card or driver, the interfaces ranked with
both directions first, and the best opened at the highest rate both its directions accept, whose cost in load, line
width and the band's start falls on the defaults. Drawing:
`scripts_archive/best_interface/fig_best_interface_designs.py`.*

![Figure 551](figures/framework_best_capped.png)

*Figure 551. Way (c): as way (b), with the best interface opened at the highest rate up to a limit that the user sets in
the Settings dialog; the ranking sees what the drivers answer, with channels known in part. Drawing:
`scripts_archive/best_interface/fig_best_interface_designs.py`.*

![Figure 552](figures/framework_best_offered.png)

*Figure 552. Way (d): the engine opens the system's default as today, and the Settings dialog marks the best interface
and reopens both directions on it with one click; until the user clicks, the default stays. Drawing:
`scripts_archive/best_interface/fig_best_interface_designs.py`.*

*Table 425. The four ways compared.*

| Way | One clock | The rate opened | What the user does | The engine's work (185.8) | The pages' work |
|---|---|---|---|---|---|
| (a) each direction apart | Not always | Each direction's highest, possibly two rates | Corrects a split pair in the Settings dialog | The ranking at start; formats and channels kept | The line saying what was chosen |
| (b) interfaces, highest rate | Yes, as far as the grouping is right | The highest both directions accept | Nothing | The grouping and the ranking at start; formats and channels kept; the start reordered | The line saying what was chosen |
| (c) interfaces, up to a limit | As (b) | The highest up to the user's limit | Sets the limit once | As (b), and the limit read at start | The limit in the Settings dialog, and the line |
| (d) default kept, best offered | Yes, once the user clicks | As today until the click | One click after each start, unless remembered | The grouping published in the records; formats and channels kept | The mark and the one-click reopening of both directions |

### 185.8 What the engine would need

1. The probe's answers kept rather than counted: in the record's reserved words, the formats accepted (a bit for
   each), the largest channel count accepted and a group number shared by the records of one interface. The record
   keeps its 448 bytes, and the list's layout goes to version 3 (`kDeviceListVersion`, `engine/src/device_list.h`),
   with the gateway's reader and `interfaces.md`, Section 17.6, following.
2. The channel counts probed further where the ranking is to use them: on Linux beyond two, up to the largest count
   the card states (`snd_pcm_hw_params_get_channels_max`), and on Windows beyond the mix format's count. How long the
   extra queries take has not been measured; the Windows probe already goes on asking after its 64 answers are full.
3. The Windows endpoints' container IDs read at the probe, not only from an open stream.
4. The start reordered: today the device identifiers are resolved before the probe (`engine_main.cpp`, where
   `device_id_at` runs before "Probe before opening either exclusive PCM"); the ranking would run after the probe and
   set the identifiers and the rate of the directions that nothing names.
5. For way (c), and for remembering a choice, a place that outlives the engine and that the engine reads at start,
   such as a small file in the instance's directory (Section 148) or an option that the launcher passes.
6. Console lines saying which interface was chosen, at which rate and why, and the same in the state record for the
   pages.
7. A check program that ranks made-up device lists and prints each result beside the expected one, as the other checks
   do.

### 185.9 The choices for the user

None is made here.

- **C1, the way:** (a), (b), (c) or (d) of 185.7, or none.
- **C2, the rules and their order:** rules 1 to 5 of 185.4 as proposed; the channels before the rate; or the rate
  alone with the default as the tie-break. With it, whether the probe tries more channels (185.8, item 2), without
  which the channel rule sees at most two channels on Linux, unless a card opens only with more.
- **C3, the rate:** R1, R2 with a first limit of 48, 96 or 192 kHz, R3 or R4 (185.5).
- **C4, ASIO drivers:** (i) not ranked, ASIO only by the user's choice as today; or (ii) ranked beside the system's
  interfaces, so that on Windows the E2x2 would start on its ASIO driver (Table 424), with what that brings: one
  duplex stream fed by the driver's callback, and the driver's buffer sizes (Section 110).
- **C5, remembering:** (i) nothing remembered, and the ranking at every start; (ii) the interface and rate last chosen
  in the Settings dialog opened at the next start when the interface is there, and the ranking otherwise; or (iii) as
  (ii), only when the user ticks a box that keeps the choice.
- **C6, Android and shared mode:** on Android, (i) as today, the default devices following Android's routing, or
  (ii) the devices ranked by the rates the app reports, inputs and outputs paired by product name; in shared mode on
  Windows, (i) as today, or (ii) the endpoints ranked while the rate stays the mixer's.
