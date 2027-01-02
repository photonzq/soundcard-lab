### 185.14 The best interface at start as built, and what the rating found on the two computers

The feature was built as the user chose in 185.10 to 185.13, on main in the Drive checkout at the user's word, with
Android and a start in shared mode left as they were (185.9, C6, case (i)).

**The engine.**

- *The probe's answers kept* (`engine/src/device_list.cpp`). Each record keeps the formats its endpoint accepts in
  exclusive mode (`format_bits`) and the most channels accepted (`max_channels`), in the three words that were reserved
  (`device_list.h`). The probe now keeps up to 2048 answers an endpoint instead of 64, so that the largest channel count
  tried is among them; Windows' probe asked every combination before too, and only the storing stopped at 64.
- *The interfaces numbered* (`interface_id`). Each platform's lister gives each endpoint a key (`DeviceInfo::group`):
  Windows' container ID, read with the friendly name (`wasapi_devices.cpp`); `card:` and the card's identifier for a
  Linux card's PCMs and `default` for the sound server's (`alsa_devices.cpp`); `default` for AAudio's defaults
  (`aaudio_stream.cpp`). An ASIO driver's two records share its identifier, with its sample type as the format and its
  inputs or outputs as its channels.
- *The rating* is `engine/src/device_rank.h`, header-only, so that the engine and the gateway take the same rules: the
  seven rules of 185.11, and within an interface each direction's default endpoint, else the one with the highest
  exclusive rate, else the first listed.
- *At start* (`engine/apps/engine_main.cpp`), when no device, ASIO driver or shared mode is named and neither direction
  is left out, the engine rates the list after its probe and opens the first interface. It prints a line for the
  interface ("best interface, 1 of 3: input ..., output ...; both directions, exclusive mode, 192000 Hz, 32 bits, 2 in
  and 2 out channels") and one for the rate it opened at. An ASIO driver is opened before the streams, as `--asio`
  opens one. If the interface does not open, its next rates follow, then the next interfaces at their highest rates,
  then the default endpoints as before the rating, each step on a line of its own. The device list's header then says
  that the rating chose (`start_choice`), with the interface and the rate (`start_interface`, `start_rate`).

**The gateway and the pages.**

- The device objects gain `formats`, `max_channels`, `interface` and `order`, the record's place in its direction's
  list by the rating (on Android the list's own order); the `devices` object gains `start` with `rated`, `interface`,
  `rate` and `kept` (`gateway/src/gw_core.cpp`, `engine_link.cpp`).
- *The interface picked last* (`gateway/src/preset.cpp`, `generator.cpp`). After an `input` or `output` message that
  the engine carried out, and once the streams run, the gateway writes `settings/last_interface.json` in its data
  folder: a preset whose only section is the audio interface, without its active channels. A preset's own reopenings
  and the reopening at start do not write it. When the gateway opens the device list of an engine whose
  `start_choice` is 1, once for each engine, it loads that section as a preset's load does. A device that is present
  reopens with its mode, rate and buffer; one that is absent leaves the rating's choice, and the report's lines become
  `start.kept`. Not on Android.
- *The Settings dialog* (`frontend/web/settings.js`, `style.css`) lists the devices in the rating's order, the best
  first, and gives a line under the lists: "At start: ..., the best interface found, at 192 kHz", followed by what
  happened to the kept pick. An information icon at the line's end gives the rules; the line keeps its room when empty.
- `interfaces.md`, Section 17.6, item 4, describes the fields, the rating, the start and the kept pick.

**Departures from the design.**

1. The device list's layout keeps version 2: the new fields sit in words that were reserved, which readers that do not
   know them pass over, whereas 185.8, item 1, foresaw version 3.
2. Rule 4 compares the bits of the formats each direction accepts at any probed rate, not at the rate chosen, because
   a record keeps one set of formats for its endpoint.
3. The fallbacks pass over ASIO drivers. A driver ranked first opens before the streams, as `--asio` does; moving onto
   one after the streams opened needs the path of codes 60 and 64, which runs later in the engine's start.
4. A direction that the chosen interface lacks takes the default endpoint, as without the rating.
5. An endpoint that answers nothing, because another program holds it or it refuses every format, counts as shared
   mode only, with its mixer's rate (none for a card), so it ranks below every interface that answered.

**Checks.** On Windows (MSVC 19.52), `build.ps1 -RunChecks` passed with 0 compiler warnings: 12 engine check programs,
among them `device_rank_check` with 48 checks (the formats' bits and the rates, Table 424's devices on both systems,
each rule alone), 46 gateway check programs and 36 page checks, `settings_check` among them. `layout_check.py` made 324
comparisons with 0 problems, the six new fields among them. A debug build with ASIO (`-Asio on`) compiled the engine,
the gateway and their check programs with 0 warnings. On the Linux test computer (GCC 13.3), while the user's own copy
of the program ran there, `build.sh --checks` built everything fresh in a scratch home at the lowest priority with 0
warnings, and `device_rank_check` and `layout_check.py` passed; the other checks were not run there, since some publish
under the running copy's name. Not tried: a start of the engine with the rating, which opens the devices, and the kept
pick's reopening by a real gateway.

**What the rating finds on the two computers.** `engine/diagnostics/device_rank_tool.cpp` runs the engine's probe at
start into a list of its own, without opening a stream, and prints the records, the interfaces in the rating's order
and the Settings dialog's lists.

- *The laptop* had only its own devices: the microphone, at 48 kHz alone with int16 or int24-in-32 and 2 channels,
  and the speakers, at 44.1 to 192 kHz with int16, int24 or int24-in-32 and 2 channels. Both came out as one
  interface, as the computer's own container was expected to make them (185.3). The rating gives both directions,
  exclusive mode, 48 kHz, 24 bits, 2 inputs and 2 outputs, the default: the start opens them at 48 kHz, as today.
- *The Linux test computer* listed nine endpoints. The user's copy held the E2x2 at 192 kHz, six channels, S32_LE (its
  engine is the owner of both PCMs in `/proc/asound/card1/pcm0c/sub0/status` and `pcm0p`), so the E2x2 answered
  nothing and ranked last, below the sound server's default (shared mode only, 48 kHz). The card PCH groups its ALC283
  analog PCMs with its three HDMI outputs, one card and one interface. The rating takes its analog input and output at
  192 kHz: the HDMI outputs reach 192 kHz too, so the analog output comes first by the list's order, the last step of
  rule 7. The codec's PCMs answered S32_LE as int32, because ALSA gave no 24 significant bits at the probe
  (`alsa_sample_format` in `alsa_common.h` reads 24 significant bits as int24-in-32 and anything else as int32). Rule
  4 therefore counts the codec at 32 bits, although its converters take 16, 20 or 24 bits
  (`/proc/asound/card0/codec#0`).

**An open question: rule 4 can rank the codec above the E2x2.** The E2x2's USB descriptors state its playback as S32_LE
with 32 bits and its capture as S32_LE with 24 bits (`/proc/asound/card1/stream0`), and its capture opens as
int24-in-32 (Section 65.1). If its probe gives the same once it is free, its interface counts 24 bits, the lower of its
two directions, against the codec's 32, and rule 4 puts the codec first, before rule 5 compares the channels. That is
the opposite of what Table 424 expected, which took the codec's 24 bits from its converters. The E2x2's own answer is
still to be seen with the E2x2 free. The cases, none chosen here:

- *B1, the bits as the drivers state them*, as built: on the Linux test computer the codec ranks first when both are
  free.
- *B2, the bits of the container*: int24-in-32 counts 32, as int32 does, so the two tie at 32 and the E2x2 ranks first
  by its channels.
- *B3, the bits after the channels*: rules 4 and 5 swapped, so the E2x2 ranks first by its six channels, four of which
  are its loopback channels.
- *B4, no bits in the rating*: the same order as B3 on these devices.
