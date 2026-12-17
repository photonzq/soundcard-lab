### 86.8 The design the user chose

After Sections 86.1 to 86.7 the user set the design's principles and answered the questions put to them. Taken
together with Table 199, they are these:

- **A preset is a file of its own**, not the snapshot's `settings.json`, written and read as JSON with the gateway's
  JSON library (yyjson, `gateway/src/json.h`).
- **A saved preset carries measurement parameters only**: each tool's settings that decide what is measured and how.
  It also carries the audio interface's name and parameters, the input's controls (gains, route and channel map) and
  the Meters page's panels and trend traces. It leaves out paths, the display layout, the calibration and the
  recording and snapshot options (Section 86.10).
- **A paths section is read but never written.** The parser accepts a section that sets paths (the data folder, the
  calibration, an impedance set, files for the Generator's rows), so that a file written by hand can configure them;
  a saved preset never holds one.
- **Partial files are supported.** A file holding only an FRA section sets only the FRA; a section, a field or an
  item that the file does not hold is left as it is.
- **Whatever fails is skipped and reported.** An item that cannot be loaded, such as a missing interface or a frequency
  too high for the rate of the interface in use, is skipped, and the load goes on with the rest. Each skip is printed
  in the console and listed in a window the user can dismiss.
- **Save and Load sit behind the gear**, in the Settings dialog. Save writes a preset into the data folder, beside the
  snapshots, and can download it; Load lists the presets of the data folder and of every snapshot, and also opens a
  file from the browser's computer (Table 199's third row, its third case).
- **Every snapshot saves a preset** in its folder.
- **A load window chooses the sections.** When a preset is opened, a window lists its sections, each with a tick box,
  all ticked at first, the audio interface's too; under the Generator's section a box "Start the outputs as saved",
  ticked at first, decides whether the loaded tones and sources play (Table 199's seventh row: its first case when
  the box is ticked, its second when it is not).
- **The FRA's and the Sweeps' settings move into the gateway** (Table 199's twelfth row, the second case), so that a
  preset saved from any page holds them, and so does every snapshot.
- **Numbers count from 1** in the file, as the pages show them: input 1 is 1, outputs are lists such as `[1, 2]`, and
  the Generator's rows are named as the Generator page names them.
- **Tables pasted or uploaded to the Generator are left out.** The load's report says so and suggests saving such a
  table as a file in the data folder, which a paths section can name (Table 199's thirteenth row, the third case).
- **An interface is found by its name**: the exact name first, then the name without the instance number that
  Windows puts into the name of a USB device plugged in again ("Analog 1/2 (3- E2x2)" and "Analog 1/2 (4- E2x2)" both
  read "Analog 1/2 (E2x2)").
- **A device's name may be a pattern.** In the input's or the output's name, `?` stands for any one character and `*`
  for any run of characters, none included, compared without regard to case, so that `Analog 1/2 (* E2x2)` finds
  the E2x2's first input pair however Windows numbered it. A name is taken as a pattern only when it holds `?` or
  `*`; a pattern that finds no device, or more than one, is skipped, and the report names the devices it found.
- **The band power box and the spectrum's density view and octave bands are carried.** The user counts them as
  analysis, not display, so they move into the gateway with the rest (Section 86.14).

The loading is therefore the gateway's (Table 196's first way) and the pages' part is not needed (Table 197): every
setting a preset carries is the gateway's once the FRA's, the Sweeps', the Meters page's layout and the main page's
spectrum views are (Section 86.14). One tool alone is loaded as Table 199's sixth row's first case: the tools ticked, and a note in the report for
what they refer to in a tool not ticked. Sections 86.9 to 86.16 set out the design in detail.

### 86.9 The preset file

A preset is one JSON object. Its fields are `format` ("soundcard-preset"), `version` (1), `program` (the program's
version, as the package names it), `saved_utc`, `name`, `note`, and `sections`, an object holding one member per
section of Table 200. A saved preset holds every section of Table 200 except `paths`; a file written by hand may hold
any of them. Five rules make partial and handwritten files work:

- **What is absent is left as it is.** A section absent leaves its tool alone; a field absent within a section leaves
  that setting alone; in a list of numbered items (the lock-in's demodulators, the Meters page's panels), item $n$ is
  the list's $n$-th member, a list shorter than the tool's leaves the rest alone, and a member `null` leaves its item
  alone.
- **Numbers count from 1.** Inputs, outputs, tones, demodulators, PLLs and fast demodulators are numbered as the pages
  number them; outputs are lists (`[1, 2]`) or `"all"`; a reference to nothing, such as a demodulator with no ratio,
  is `null`. The loader converts to the gateway's numbering from 0 and its bit masks.
- **Names, not codes.** A list's choice is written as the word the gateway's message uses for it (`"generator"`,
  `"hann"`, `"exclusive"`), and a Generator source's variant (the message's `sub`) by the name the Generator page's
  dialog gives it (`shape`, `distribution`, `colour`, `phases`, `sweep`), not its number.
- **Units are the messages'.** Frequencies in Hz, levels in dBFS whatever units the pages show, times in the unit the
  field's name gives (`settle_ms`, `tau` in s), phases in degrees.
- **What the loader does not know is named, not guessed.** A section or field it does not know is skipped and named
  in the report; a file whose `format` is not "soundcard-preset" is refused whole; a newer `version` loads what the
  loader knows and names the rest.

*Table 200. The sections of a preset file: the key, the label in the load window, the fields, and the messages the
loader sends for them. Channel, output, tone and item numbers count from 1.*

| Key | Label | Fields | Set through |
|---|---|---|---|
| `paths` | Paths (written by hand only) | `data_folder`; `calibration` (a calibration's name); `impedance_set` (a set's name); `tables`, by row name, `{file, channel, rate_mode, normalize}`; `playback`, by row name, `{file, channel, loop, rate_mode}` | `record` with `dir`; `calibration` with `op` "load"; `impedance` `set_load`; the table route in folder mode; `source` with `stream_file` |
| `audio_interface` | Audio interface | `input`: `{name, mode, rate}` (`mode` "exclusive", "raw" or "default"); `output`: `{name, mode, rate}` (`mode` "exclusive" or "shared"); a `name` holding `?` or `*` is a pattern | `input` and `output`, the name resolved to a device of `state.devices` |
| `input_controls` | Input controls | `controls`: `[{name, place, db}]`, the writable analog controls; `route`; `channel_map` ("LR", "LL", "RR", "RL") | `input_controls` with `set`, `route` and `channels`, each control found by name and place |
| `input_filter` | Input filter | `channels`: by input number, `{highpass, lowpass, imported}` as the state's `cfg`, or `null` for no filter | `filter` `apply` for each group of inputs with equal settings, `off` for the others |
| `generator` | Generator | `rows`: the rows shown, by name ("Tone 1" to "Tone 4", "Source 1" to "Source 6", "Input 1", "Input 2"); `signals`: by row name, a tone's `{freq_hz, lock_fft_bin, dbfs, outputs, phase_deg, on}` or a source's `{kind, its variant, its kind's fields, outputs, level_db, ramp_ms, phase_deg, burst_period, burst_on, on}`, a built-in table as `table: {preset, normalize, rate_mode}`; `filters`: by row name ("FRA stimulus" too), the blocks; `passthrough`: `{margin_ms, latency_ms, gain_limit_db}`; `fra_outputs` | a new `generator` `rows` message; `tone`, `source`, the table route in preset mode, `genfilter`, `passthrough`, `fra_outputs` |
| `scope` | Scope | `span`, `mode`, `trigger`, `channel`, `level`, `slope`, `position`, `holdoff`, `hysteresis`, `low`, `high`, `window_when`, `pulse_condition`, `pulse_negative`, `width_min`, `width_max`, `gen_tone`, `gen_phase_deg`; `average`: `{mode, length_by, count}` | `scope`, `scope_average` |
| `spectrum` | Spectrum | `nfft`, `window`, `overlap`, `average`, `length_by`, `count`, `seconds`, `cross`, `pair`, `triggered`, `reject_overload`, `vector`; `units` ("power" or "density"); `octave_bands`: `{on, bands}`; `band_power`: `{on, lo_hz, hi_hz}` | `spectrum`; a new `spectrum_view` message for the units, the octave bands and the band power |
| `spectrogram` | Spectrogram | `nfft`, `window`, `overlap`, `channel` | `spectrogram` |
| `measurements` | Measurements | `f_lo`, `f_hi`, `harmonics` | `measure` |
| `lockin` | Lock-in | `rate`, `means`, `stats_window`; `demods` (8): `{on, input, a, b, ref, ref_index, freq_hz, harmonic, phase_deg, poles, tau, periods, ratio_to}`; `plls` (2): `{on, channel, f_start, bandwidth, lock_limit, min_amplitude}`; `fast` (2): `{on, input, ref, tone, freq_hz, harmonic, phase_deg, poles, tau}`; `ctl`: `{on, demod, quantity, actuator, tone, setpoint, kp, ki, out_min, out_max, slew}` | Table 193's messages |
| `meters` | Meters | `interval_s`; `harmonics`: `{on, tone, window}`; `panels`: `[{reading, channel, unit, digits, history, weighting, time}]`; `trend`: `[{reading, channel, unit, weighting, time}]`; `histogram`: `{bins, lo, hi, window_s}` | `meters` (`interval_s`, `harmonics`), a new `meters` layout message, `histogram` |
| `fra` | FRA | `method`, `excitation`, `outputs`, `response`, `reference`, `normalize`, `low_hz`, `high_hz`, `points`, `level_dbfs`, `level` ("rms" or "peak"), `settle_ms`, `dwell_ms`, `sweep_s`, `order`, `repeats`, `trigger_level`, `timeout_s`, `tail_s`, `filtered`; `gate`: `{start_ms, end_ms, taper_ms, at_peak}` | a new `fra` `settings` message |
| `sweeps` | Sweeps | `stimulus`, `outputs`, `response`, `reference`, `input`; `levels`: `{start_dbfs, stop_dbfs, step_db}`; `freqs`: `{mode, start_hz, stop_hz, per_decade}`; `order`, `settle_ms`, `dwell_ms`, `window`, `harmonics`, `thdn_target_pct`; `stops`: each of `thdn_db`, `compression_db`, `max_vrms`, `max_w` as `{on, value}`, and `load_ohm` | a new `sweep` `settings` message |
| `impedance` | Impedance | `mode`, `u1`, `u2`, `input_type`, `outputs`, `dbfs`, `r`, `low_hz`, `high_hz`, `points`, `settle_ms`, `dwell_ms`, `std`, `skip`, `interp`, `spot_hz`, `spot_tau`; `ts`: `{method, fit_mode, re_ohm, diameter_mm, sd_cm2, added_mass_g, box_volume_l}` | `impedance` `settings`, `impedance_ts` `settings` |

The setup of Section 82.6, harmonics 2 to 8 of tone 1 on the lock-in, fits in a partial preset of two sections. A file
written by hand to set it up needs no more than this:

```json
{
  "format": "soundcard-preset",
  "version": 1,
  "name": "THD on the lock-in, harmonics 2 to 8 of tone 1",
  "note": "Response on input 1. Tone 1 at 997 Hz, so that no mains harmonic falls on a tone harmonic.",
  "sections": {
    "generator": {
      "signals": {"Tone 1": {"freq_hz": 997, "dbfs": -10, "outputs": [1, 2], "on": true}}
    },
    "lockin": {
      "rate": 100, "means": 2, "stats_window": 30,
      "plls": [{"on": false}, {"on": false}],
      "demods": [
        {"on": true, "input": "single", "a": 1, "ref": "generator", "ref_index": 1, "harmonic": 1, "poles": 4, "tau": 0.1, "ratio_to": null},
        {"on": true, "input": "single", "a": 1, "ref": "generator", "ref_index": 1, "harmonic": 2, "poles": 4, "tau": 0.1, "ratio_to": 1},
        {"on": true, "input": "single", "a": 1, "ref": "generator", "ref_index": 1, "harmonic": 3, "poles": 4, "tau": 0.1, "ratio_to": 1},
        {"on": true, "input": "single", "a": 1, "ref": "generator", "ref_index": 1, "harmonic": 4, "poles": 4, "tau": 0.1, "ratio_to": 1},
        {"on": true, "input": "single", "a": 1, "ref": "generator", "ref_index": 1, "harmonic": 5, "poles": 4, "tau": 0.1, "ratio_to": 1},
        {"on": true, "input": "single", "a": 1, "ref": "generator", "ref_index": 1, "harmonic": 6, "poles": 4, "tau": 0.1, "ratio_to": 1},
        {"on": true, "input": "single", "a": 1, "ref": "generator", "ref_index": 1, "harmonic": 7, "poles": 4, "tau": 0.1, "ratio_to": 1},
        {"on": true, "input": "single", "a": 1, "ref": "generator", "ref_index": 1, "harmonic": 8, "poles": 4, "tau": 0.1, "ratio_to": 1}
      ]
    }
  }
}
```

Loaded into a program whose input runs at 48 kHz, every harmonic lies below half the rate (8 × 997 Hz = 7976 Hz), so
nothing is skipped; tone 1 plays on outputs 1 and 2 if the load window's "Start the outputs as saved" is ticked, and
the demodulators report a missing reference until it plays otherwise. The Generator's other rows, the lock-in's fast
demodulators and its controller are left as they are, since the file does not name them.

### 86.10 What a saved preset leaves out

Table 201 lists what a saved preset leaves out, by the user's principles and choices, and how each is set instead.

*Table 201. What a saved preset leaves out, and why. A file written by hand may still set what the paths section
holds.*

| Left out | Why | How it is set instead |
|---|---|---|
| Every page's display: plots, scales, units, the scope's persistence, the X–Y window and the 3D waterfall, the Generator's preview, the FRA's scales, smoothing and polar range, the histogram's channel and scale, the trend's time span, the lock-in's charts | The display layout, by the user's principle | The pages' own storage, as now |
| The data folder, the calibration files, the impedance sets, the files a table or a playback row reads | Paths, by the user's principle | A `paths` section written by hand |
| The calibration in force and the compensation | The user's choice (Section 86.8) | The Calibration page, or `paths.calibration` |
| The Record panel's options and the snapshots' formats | The user's choice | The Files page |
| Tables pasted or uploaded to the Generator | The user's choice | A table saved as a file and named in `paths.tables`; the load's report says so |
| The lengths of the lock-in's history and of the meters' log, the FRA's history and reference, the limit lines, the impedance's measured steps | Data kept or measured, not parameters | Their pages |
| The output-to-input offset | A measurement of the device chain, measured again on each chain | The Lock-in page's Measure |
| The scope's Run and Stop, the averages' holds, the saving of the histories, runs under way | States, not parameters | Their buttons |
| The level limit, the ramp, the buffers | Set on the engine's command line at its start | The engine's options |

### 86.11 Saving

The gear's Save and every snapshot make the preset the same way (Figure 225). The gateway reads its own state, which
by then holds every setting a preset carries (Section 86.14), turns each tool's fields into Table 200's with the
conversions of Table 194 (numbers from 1, outputs as lists, tone 1's asked frequency, the Generator's rows by name,
a source's variant by name), leaves out what Table 201 lists, and writes the file:

- **The gear's Save** asks for a name (by default `preset-YYYYMMDD-HHMMSS` in UTC) and a note, and writes
  `presets/NAME.json` in the data folder; the reply line names the file. A Download link beside it gives the current
  settings as a file at once (`GET /api/preset/current.json`), without writing to the folder.
- **A snapshot** writes `preset.json` beside its `settings.json` whenever it is saved, at once with autosave or
  later with Save, and keeps the preset with the snapshot in the gateway's memory until then. A snapshot still needs a
  trace (Section 86.1); the gear's Save does not.

![Figure 225](figures/framework_preset_save.png)

*Figure 225. A save in the design chosen: the gear's Save or a snapshot takes the gateway's state, which then holds
the FRA's, the Sweeps' and the Meters page's settings too; the preset builder keeps the measurement parameters and the
interface and leaves out paths and layout; the file goes to the presets folder or beside the snapshot, both listed for
Load, and can be downloaded.*

### 86.12 Loading: the order, the checks and the report

A load runs in the gateway as a task of its own, so that the reopening of a stream, which may take seconds, holds no
page (Figure 226). The page sends the preset, the sections ticked and the state of "Start the outputs as saved"; the
gateway answers at once and reports the progress and the end to that page. The loader then:

1. **parses** the file and refuses it whole only for a `format` that is not "soundcard-preset" or for text that is not
   JSON;
2. **sets the data folder** from `paths.data_folder`, if present and ticked, since the files named later are found
   in it;
3. **opens the audio interface** of `audio_interface`, if ticked and different from the streams open: each direction's
   name is matched against `state.devices` (exactly, then without Windows' instance number, or as a pattern when it
   holds `?` or `*`), its mode and rate checked
   against what the device offers, and the stream reopened; the loader waits until the stream runs, or skips the
   section with the reason. Every later check uses the streams then running, the preset's or the ones already open;
4. **sets the input** from `input_controls`, `paths.calibration` and `input_filter`;
5. **sets the main page's analysis** from `scope`, `spectrum`, `spectrogram` and `measurements`, the spectrum before
   the Generator's tones so that a tone locked to a bin follows the FFT length loaded;
6. **sets the Generator** from `generator` and `paths.tables` and `paths.playback`: the rows first, if `rows` is given
   (the rows then become exactly those named), every tone and source loaded off, then the tables and files, the
   filters, the pass-through and the FRA's outputs, and last the tones and sources that the file has on, if "Start the
   outputs as saved" is ticked, so that sound starts only once every setting and filter is in place;
7. **sets the measurement tools** from `lockin`, `meters`, `fra`, `sweeps` and `impedance`, with `paths.impedance_set`
   before the impedance's own settings, since a set's settings would otherwise override the preset's;
8. **reports**: each skipped item with its reason, each note, and a count of the settings applied, per section.

Each setting goes as the message of Table 200 through the gateway's handler (`gw_handle`), tagged with the asking
page, so that every check and every reply is the one a click gets. Before sending, the loader checks what Table 202
lists, because the engine and the handlers do not refuse all of it: a tone's outputs beyond the device's are dropped
without a word (the engine's `channel_mask & all_channels`), and a level above the engine's limit is held at the limit.
An item that fails a check, or that its handler or the engine refuses, is skipped whole, one demodulator or one source
at a time, and the load goes on; only the audio interface is skipped as a whole section. The report names each skip as
the user would read it, for instance:

- "Audio interface skipped: no input device named Analog 1/2 (3- E2x2) or Analog 1/2 (E2x2); the other sections were
  checked against the input in use (48 kHz, 2 inputs)."
- "Lock-in: demodulator 8 skipped: harmonic 8 of 3000 Hz is 24000 Hz, not below half the input's rate (22050 Hz)."
- "Generator: Source 3's table was pasted or uploaded and is not in the preset; to load it with a preset, save it as a
  file in the data folder and name it in the preset's paths section."
- "Lock-in: demodulators 1 to 8 use Tone 1, which does not play" (a note, not a skip).

The gateway prints every line of the report in its console (`gw_log`, with the preset's name), the page prints it in
the browser's console, and the page shows it in a report window that stays until the user closes it.

*Table 202. What the loader checks before it sends an item, against the streams running after step 3.*

| Check | Against | Items |
|---|---|---|
| The device's name | `state.devices`: exactly, then without Windows' instance number; a name holding `?` or `*` as a pattern, which must find exactly one device | `audio_interface` (the whole section) |
| The mode and the rate | What the device offers (`rates` in exclusive mode) | `audio_interface` |
| Input numbers | The input's channel count | The scope's and the spectrogram's channel, the spectrum's pair, the lock-in's `a`, `b`, PLL `channel` and fast `input`, the Meters page's panels, trend and fit, the FRA's and the Sweeps' `response` and `reference`, the impedance's `u1` and `u2`, `input_filter` and `channel_map` |
| Output numbers | The output's channel count | The Generator's tones and sources, `fra_outputs`, the FRA's, the Sweeps' and the impedance's `outputs` |
| A frequency below half the rate | The output's rate | The Generator's tones, its sources' frequencies (both ends of a sweep), the FRA's `high_hz`, the Sweeps' frequencies (a tone also within the Measurements band, two tones below $0.49 f_s$), the impedance's `high_hz` and `spot_hz` |
| A frequency below half the rate | The input's rate | The lock-in's oscillators times their harmonic, the fast demodulators' likewise, the PLLs' `f_start` |
| A corner up to $0.45 f_s$, imported coefficients at the stream's own rate | The input's and the output's rate | `input_filter`, the Generator's filter blocks |
| Equal input and output rates | The streams | `fra`, `sweeps`, `impedance` (the section loads; the report notes that a run needs equal rates) |
| A known section and field, a value in range | Table 200 and each handler's own limits and replies | Every section |
| A file the section names | The data folder | `paths` |

![Figure 226](figures/framework_preset_load.png)

*Figure 226. A load in the design chosen: a preset from the data folder's list or the browser's computer, the load
window's sections and its "Start the outputs as saved", the loader's order (the data folder, the interface by name,
then the rest), the checks of Table 202 against the device in use, the tools' handlers as for the page's request, and
the report of every skipped item in both consoles and a window to dismiss.*

### 86.13 The gear, the load window, the report and the Files page

- **The Settings dialog** (`frontend/web/settings.js`, interfaces.md Section 9.7) gains a section Presets beside
  Audio interface, Display and Engine. It holds a name field, a note field and Save, with the reply on a reserved
  line; the Download link for the current settings; a list of the presets in the data folder, newest first, those of
  `presets/` by name and those of the snapshots as "snapshot NAME"; Load, which opens the load window for the one
  chosen; and "From a file…", which opens a file from the browser's computer. The explanations sit behind information
  icons.
- **The load window** is a dialog of its own, not modal, closed by Close or Escape. It shows the preset's name, note,
  time and program, then one tick box per section the file holds, labelled as in Table 200, all ticked, each with a
  short summary such as "8 demodulators, 2 PLLs off". Under Generator sits "Start the outputs as saved", ticked. Load
  sends the preset; while it runs the window shows the step on a reserved line, and when it ends the report window
  opens.
- **The report window** lists, per section, the settings applied and each item skipped or noted, as the consoles do,
  and stays until closed. The reply line under Load reads, for instance, "Loaded THD lock-in: 2 sections, 1 item
  skipped, see the report".
- **The Files page** lists the presets of `presets/` beside the saved snapshots, with Download and Delete, and each
  snapshot's row gains a link to its `preset.json`.
- **The gateway's side** is a part of its own, `gateway/src/preset.cpp` and `preset.h`: the builder, the parser with
  its conversions, the checks, the loader task and the listing. Its routes are `GET /api/preset/current.json`,
  `GET /api/preset/file/NAME.json` and `POST /api/preset/load` (the preset itself or the name of a listed one, the
  sections, `start_outputs`); `save` and `delete` go as a `preset` message; the state's `presets` field holds the list,
  the reply and whether a load runs; the report goes to the asking page as a `preset_report` message.

### 86.14 What has to change first

The presets rest on seven changes that are worth making in their own right:

1. **The FRA's settings in the gateway.** A `{type: "fra", action: "settings", …}` message with the fields of
   Table 200's `fra` row, the gate included; the gateway keeps them, reports them as `state.fra.settings`, and Start
   uses them. The FRA page fills its form from the state, follows it, and sends each change, so that a reload no
   longer shows the defaults.
2. **The Sweeps' settings in the gateway.** A `{type: "sweep", action: "settings", …}` message with Table 200's
   `sweeps` fields, kept as `state.sweep.settings`, Response and Reference included; the page follows the state, and
   its browser storage keeps only the display choices.
3. **The Meters page's layout in the gateway.** Its panels and trend traces, now in the browser's `scm.meters.v1`,
   become `state.meters_layout`, set by a new `meters` layout message; the page follows the state, and no longer sends
   its own interval, harmonic fit and histogram at each connection. The panels are then the same in every browser that
   opens the page.
4. **Pages that follow the gateway.** The main page follows the spectrum's averaging, cross form, triggering and
   overload rejection and the spectrogram's settings at every state, not only the first, and the Filters page follows
   the filter applied, so that an open page does not send older values back after a load.
5. **A message that sets the Generator's rows**: `{type: "generator", action: "rows", rows: ["tone0", "source2"]}`,
   the rows becoming exactly those named, where Add takes the first free slot.
6. **The program's version in the gateway**: the build's `SCM_VERSION` (the top-level `CMakeLists.txt`) passed to the
   gateway, for the file's `program` field.
7. **The main page's spectrum views in the gateway.** The Band power box's switch and band, the spectrum's power or
   density view and the octave bands' switch and resolution, now in the page's storage (`band-on`, `band-lo`,
   `band-hi`, `spec-units`, `rta-on`, `rta-bands` under `scm-ui:/`), become `state.spectrum_view`, set by a new
   `spectrum_view` message; the page follows the state and computes them as it does now.

### 86.15 Building it in steps, and its checks

1. **The changes of Section 86.14**, each with its page check and gateway check: the FRA's and the Sweeps' settings
   kept across a reload and by a second page, the Meters page's layout the same on two pages, an open main page
   following a spectrum change made elsewhere, the rows message.
2. **The gateway's preset part**: the builder, the parser and the loader. Gateway checks: a preset built from a known
   state and parsed back gives the same messages (a round trip); a partial file sets only its sections and fields; a
   member `null` and a short list leave items alone; an unknown field is named; each check of Table 202 skips its item
   with the reason, at 44.1 kHz against a preset of 192 kHz; the names of Windows' renamed devices match; and Table
   193's messages come out of the lock-in's section of Section 86.9's example.
3. **The gear, the load and report windows, the Files page's list and the snapshot's preset**, with page checks of the
   tick boxes, the defaults, the reply lines that keep their room and the windows that close.
4. **A live check** with the engine: save, change every tool, load, and compare the state with the one saved; load
   Section 86.9's example and read the lock-in's eight demodulators; load a preset that names a device not present and
   one whose tone is above half the rate, and read the report.

### 86.16 Smaller points settled here

The user's answers left smaller points, which this plan settles as Table 203 lists; each can be changed before or
while building. Table 199's fifteenth row, presets that come with the program, is still open.

*Table 203. Smaller points settled in this plan.*

| Point | Settled as | The other case |
|---|---|---|
| What a failure skips | The item (one demodulator, one tone, one source); only the audio interface as a whole section | The whole section |
| An item naming an input or output the device lacks | Skipped whole | Loaded with those channels dropped |
| The Generator's rows when `rows` is given | Exactly those rows, the others removed and switched off | The rows added to those present |
| Sound during a load | Every tone and source off while loading, those saved on started last when "Start the outputs as saved" is ticked | Each started as it is loaded |
| What starts at a load | Only the Generator's outputs, when ticked: no FRA, sweep, recording, saving or spot mode | The scope's Run and the saving of the histories restored too |
| The FRA's gate, the histogram's bins, span and window, the spectrogram's analysis | Carried, as analysis parameters | Left out as display |
| A device-name pattern that finds more than one device | Skipped, the report naming the devices found | The first found used |
| The Meters page's trend span | Left out, as display | Carried with the trend traces |
| A file of another format, or of a newer version | Another format refused whole; a newer version loaded for what is known, the rest named | A newer version refused |
| The report | Printed in the gateway's and the browser's console, and shown in a window that stays until closed | One console only |
| Presets that come with the program | None for now | A few, such as Section 86.9's example, listed beside the data folder's |
