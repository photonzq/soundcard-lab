## 86. Presets: the settings saved to a file and loaded back, for one tool or for all

The lock-in measures harmonics over time with eight demodulators set by hand (Section 82.6): demodulator 1 at
Harmonic 1 of a Generator tone, demodulators 2 to 8 at Harmonics 2 to 8 with Ratio to 1, all with the same filter.
Each demodulator's form has twelve fields and is applied with its own Set, so the setup takes eight Sets and up to 96
fields, besides the tone on the Generator page and the bank's rate and statistics. The user asked for presets: the
present configuration saved to a file, exported and imported, and loaded back either for one tool or for all of them,
starting from what a snapshot saves already. This section sets out what a snapshot keeps and why nothing reads it back
(Section 86.1), how settings reach the gateway and how the lock-in's would go back (Section 86.2), where every tool
keeps its settings and what a load of each needs (Section 86.3), how the tools' settings refer to each other, which
decides what loading one tool alone means (Section 86.4), the ways to load, to restore the pages' part and to keep the
files (Section 86.5), what presets need besides a loader (Section 86.6), and the choices left to the user (Section
86.7); Sections 86.8 to 86.16 then set out the design the user chose from them. Nothing is built. The inventory behind Tables 194 and 195 was read from the code as it stands at this section's
commit.

### 86.1 A snapshot keeps the settings but nothing loads them back

A snapshot (interfaces.md, Section 8.2) keeps every result the gateway holds as traces and, as its settings, the whole
`state` message except `events` and `replies` (`take_snapshot` in `gateway/src/files.cpp`). Saved, the settings are
the field `settings` of `snapshots/NAME/settings.json`, beside the name, the time, the traces' names and the formats
(`write_snapshot` in `gateway/src/files_data.cpp`), and the root attribute `settings_json` of `snapshot.h5`. The state
is the sum of every part's fields (`state_message` in `gateway/src/gw_core.cpp`, from `main_state` to `record_state`),
so a snapshot holds each tool's settings as the gateway reports them to the pages. Four things keep it from being a
preset as it is:

- **Nothing reads it back.** The only code that opens a `settings.json` takes its time and its traces' names for the
  Files page's list (`snapshot_listing` in `gateway/src/files_data.cpp`); interfaces.md says that loading the HDF5
  file back is not offered.
- **The state mixes settings with what is not a setting.** Besides each tool's settings it holds the gateway's
  status, the streams' counters and levels, the devices listed, the panels' last replies (`lockin.messages`), figures
  computed from the settings (each demodulator's `enbw` and `settle_s`, the spectrum's `bin_hz`) and the fill of the
  histories (`history_kept`). A loader must know, tool by tool, which fields to send back and which to skip.
- **Some settings are not in the state.** The pages remember many of their controls in the browser, the FRA's
  measurement settings are kept nowhere, and a few settings live only in the gateway's memory, in the engine or in
  files (Section 86.3).
- **A snapshot needs a result.** With no trace yet it is discarded with "Nothing to take: no trace has arrived yet."
  (`take_snapshot`), so settings cannot be saved this way before anything has been measured.

### 86.2 Settings reach the gateway only as page messages, and the lock-in's go back unchanged

Every setting enters the gateway as a page's message, handled by its type in one place (`handle` in
`gateway/src/gw_core.cpp`), and each part keeps a setting only once the engine has accepted it: the lock-in's `set`
replaces the stored record only after `CMD_LOCKIN_SET` returns without a refusal (`lockin_message` in
`gateway/src/lockin.cpp`). The state's settings are therefore those in force. A load that is to leave the gateway and
the engine as the user's clicks would has to go the same way: the saved settings turned back into the messages that set
them and handled as a page's request, each checked by the engine. The gateway does this already for one part: the
impedance page's service sends the tone's and the lock-in's messages through the core as from no page (`gw_message` in
`gateway/src/impedance.cpp`).

For the lock-in the way back needs no conversion. Each record of `state.lockin` (`demods`, `plls`, `fast` and `ctl`)
has the fields of the `settings` its message carries, under the same names and in the same units, because the page
builds the message from the same fields (`settings()` in `frontend/web/lockin.js`) and the gateway merges a message into
the stored record key by key, ignoring keys the record does not have (`merged` in `gateway/src/lockin.cpp`). A record
that is on goes back as its `set` (`pll_set`, `fast_set`, `ctl_set`) with the record as `settings`, and one that is off
as `off`; `rate` and `means` ride on the first message, the statistics' span as `stats` with `window`, and the
history's length as `history_s` (Table 193). The engine imposes no order among demodulators: a demodulator may divide
by one that is off. It refuses only what the device cannot do, such as an input channel the stream does not have or an
oscillator harmonic at or above the Nyquist frequency (`lockin_demod_problem` in `engine/src/lockin.cpp`). A
demodulator on a Generator tone that does not play is accepted and reports a missing reference (`ref_missing`) until
the tone plays. The Generator's part of the same setup is one `tone` message for tone 1: its frequency as asked
(`requested_freq_hz` sent as `freq_hz`), level, outputs and phase.

*Table 193. The page messages a load of the lock-in's part of Section 82.6's setup would send, in order, for tone 1 of
the Generator as the reference and input 1 as the response. The fields not named are the saved record's.*

| Order | Message | What it sets |
|---|---|---|
| 1 | `{type: "lockin", rate, means, action: "stats", window}` | The bank's output rate, the means before each output and the statistics' span |
| 2 | `pll_off` for PLLs 1 and 2 | No PLL |
| 3 | `set` for demodulator 1 with `ref` "generator", `ref_index` 0, `harmonic` 1, `input` "single", `a` 0, `poles` 4, `tau`, `ratio_to` −1 | The fundamental |
| 4 to 10 | `set` for demodulators 2 to 8, as demodulator 1 with `harmonic` 2 to 8 and `ratio_to` 0 | Harmonics 2 to 8 against the fundamental |
| 11 | `fast_off` for fast demodulators 1 and 2, and `ctl_off` | No feedback |
| 12 | `{type: "lockin", history_s}` | The length of the history kept for Save CSV |

### 86.3 Where each tool keeps its settings, and what a load of each needs

The settings sit in five places (Figure 216). The gateway's store and its parts' own variables hold what the gateway
reports in the state. None of it is written to disk, so a gateway started again begins from its defaults
(`gateway/src/state_defaults.inc`) and from what the pages send it. The engine holds the devices, their modes and the
rate (chosen on its command line at start, as are the output's level limit and ramp), and the system mixer holds the
input's gains. The pages keep their own controls in the browser: each control marked `data-persist` and each folding
box under the key `scm-ui:PATH:ID` (`frontend/web/header.js`), and a few stores of their own: the Meters page's
`scm.meters.v1`, the units chosen on each page, the side bars' widths, the plots' heights and `scm-display`. A control
restored at load fires its change event while the page's socket is still connecting, so nothing it would send reaches
the gateway then. Some tools keep files in the data folder: the calibrations, the impedance's calibration sets, the
waveform tables and the files played from disk.

![Figure 216](figures/framework_preset_homes.png)

*Figure 216. Where each tool keeps its settings, from the inventory of Table 194: in the gateway's state, which a
snapshot keeps; in the gateway but not in the state; in the page, in the browser's storage; in the engine or the
system; in files of the data folder; or nowhere. A filled mark stands for all or most of the tool's settings, an open
one for some of them.*

Table 194 goes through the tools. Four findings shape the design more than the rest:

- **Two tools keep their settings only in the page, and one keeps them nowhere.** The Sweeps page remembers its form
  in the browser and sends it only with Run, which starts the sweep and plays the stimulus; the gateway holds it before
  no run, and its Response and Reference inputs are not remembered at all. The X-Y window and the 3D waterfall ask the
  gateway for nothing. The FRA's measurement settings (method, excitation, frequencies, level, channels, timing) are
  neither in the gateway's state nor remembered by the page, which shows the HTML's defaults after a reload; they
  exist only in the open form and in the start message (`fra_state` in `gateway/src/fra.cpp` reports only whether the
  slot is free and the phase).
- **Some pages send their own copy when they connect.** The Meters page sends its stored interval, harmonic fit and
  trend traces each time its socket opens (`ws.onopen` in `frontend/web/meters.js`), and its histogram sends its own
  settings (`histogram.js`); the main page sends its persistence choice from the browser's storage with each scope
  picture whose settings changed and never follows the gateway's (`sendPersist` in `frontend/web/app.js`). A preset
  loaded into the gateway alone is undone the next time such a page connects.
- **Some pages follow only part of the state.** The main page fills the spectrum's averaging and cross form and the
  spectrogram's settings from the first state only, and each change it sends carries every field of its group, so an
  open main page sends back its older values the next time the user touches that group. The Generator page fills its
  preview form once per connection (`synced` in `frontend/web/generator.js`) and the Filters page its form at setup and
  on a change of channel. A load must make open pages take the new values, or have them reloaded.
- **Some settings belong to the computer or the device chain, not to a measurement.** The devices' identifiers are
  those of one computer and system; the output-to-input offset (`state.delta`) is a measurement of one device chain;
  the input controls are the system mixer's; and the data folder (`state.record.settings.dir`) is a path on one
  computer and the folder of the snapshots, the recordings, the meters' log, the calibrations and the impedance's sets
  alike. A preset taken on one computer may name none of them on another.

The inventory also found a fault of its own, since fixed. A main page opened afresh sent the scope's settings before
it had filled its trigger channel list, so the empty list sent channel 1 and the gateway's trigger channel fell back
to it whenever a main page was loaded: the first state's branch of `frontend/web/app.js` calls `sendScope` before it
fills the list. The spectrum's cross pair and the spectrogram's channel had the same default while no input was open
and their lists stayed empty. A preset that set other channels would have been undone by it. The page now sends the
gateway's channel while a list is empty (`listChannel` in `app.js`), as it already sent the gateway's value for a
number field it could not read, and `frontend/checks/page_logic_check.js` checks the three on a page loaded afresh
and with no input open.

*Table 194. Each tool's settings: where they are kept, the messages that would set them back from a saved state, what a
load must skip or convert, and what it needs first. "State" is the gateway's state message, as a snapshot keeps it.*

| Tool | Where kept | Set back by | Skip or convert | Needs first |
|---|---|---|---|---|
| Audio interface (the Settings dialog) | The engine: devices, modes and rate, chosen on its command line at start; the state shows them in `input` and `output` (`device_id`, `share_mode`, `rate`, `processing.mode`) | `input` with `action` "raw", "default" or "exclusive", `device` and, in exclusive mode, `rate`; `output` with `mode`, `device` and `rate` | The rest of `input` and `output` is status; the identifiers are one computer's and system's | The device in `state.devices`. Reopening the output stops every tone and source; reopening the input starts the averages again and makes a new results mapping, after which the gateway sends its stored settings again |
| Input controls | The system mixer; `state.input_controls` reads it back | `input_controls` with `action` "set" (`index`, `db`), "route" (`name`) or "channels" (`map`) | `index` is the engine's listing order: match the controls by name and place; skip the digital controls, which the engine sets itself | The same device and mode; routes exist only in PipeWire mode. A load changes the system's mixer |
| Input filter (the Filters page) | `state.filter.channels[n].cfg`: high-pass, low-pass, imported coefficients; the page keeps its plot options | `filter` with `action` "apply" and `channels` for each group of channels with equal settings, "off" for the others | Skip the constants (`types`, `presets`, `limits`), `compensation` (the Calibration's) and the status | An engine and a running input; corners up to $0.45 f_s$ at the rate in force; imported coefficients only at their own rate; the calibration's equaliser shares the 16 sections |
| Calibration | Its own file, `calibration/NAME.json` in the data folder (format `scm-calibration-1`), loaded at start from `current.txt`; the state has a summary | `calibration` with `action` "file", `op` "load" and the name; `compensation` with `on` and `tolerance_db` | The state lacks the curves' points, the equalisers and the readings behind each factor, so the file itself, named or carried in the preset, is the calibration | The file in the data folder; at another input rate the equaliser is designed again |
| Generator | `state.tone`, `tones`, `sources` (eight slots), `generator.filters` and `generator.added`, `passthrough`, `fra_out`, `preview`; samples of a table pasted or uploaded and files uploaded for playback only in the gateway's memory or temporary folder; the level limit and the ramp on the engine's command line | `tone` (with `index` for tones 2 to 4), `source` with `slot`, `genfilter` "apply" or "off" for each slot, `passthrough`, `fra_outputs` with `mask`, `preview`; tables through `POST /api/generator/table` | Tone 1's `requested_freq_hz` goes as `freq_hz`; bursts need `burst: true`; `pixels` and the status skipped. No message makes a given slot a row, so the rows cannot be rebuilt with their slot numbers (Section 86.6) | The output's channels and rate; the spectrum's FFT length before a tone locked to a bin; the files a table or a playback row names. Whether `on` is sent decides whether sound starts |
| Main page | `state.scope`, `scope_average`, `spectrum`, `spectrogram`, `measure` (the gateway's store); the persistence in the page's storage, its ranges only in the gateway; band power and every display choice in the page | `scope` (`type` sent as `trigger`; Run and Stop as actions), `scope_average`, `spectrum`, `spectrogram`, `measure`; a hold as `action` "stop" after the settings, since a change of settings ends it | Skip `pixels`, `bin_hz`, `hop`, `enbw_bins`, `rows_averaged` and the like; `persist` cannot be sent back from the state, because its ranges are the plot's | The input's channels; the scope's trigger before a triggered spectrum |
| X-Y window, 3D waterfall | The windows' own storage only (`scm-ui:/static/xy.html:ID`, `scm-ui:/static/waterfall.html:ID`) | The pages' part | `state.xy_persist` is made from the window's size and axes, and is skipped | The main page |
| Lock-in | `state.lockin` (Section 86.2); the page remembers what it shows | Table 193 | Skip `enbw`, `settle_s`, `messages` and the history's fill; `state.delta` belongs to the device chain | The input's channels and rate; the Generator tone a demodulator names |
| Meters, with the histogram | The interval, the harmonic fit and the log's length in the gateway (`meters_interval`, `meters_harmonics`, `meters_log.seconds`), the histogram's settings in `state.histogram`; the panels, the trend, and the page's own copies of the interval and the fit in its store `scm.meters.v1` | `meters` with one group per message (`interval_s`, `harmonics`, `log_s`); `histogram` with `seq` one above the state's | The page sends its own interval, fit, trend traces and histogram each time it connects, so the pages' part must carry the same values | An engine: an interval sent without one is refused and not kept; the Generator tone of the fit |
| FRA | The form (method, excitation, frequencies, level, channels, timing) only in the open page and the start message; the outputs in `state.fra_out` and the stimulus filter in the generator's filters (row "fra"); display choices, limit lines and the measurement history in the page | Nothing in the gateway takes the form without starting a measurement | — | The channels; the input filter for a filtered response |
| Sweeps | The page's storage: stimulus, levels, frequencies, order, timing, analysis, stop rules, outputs; Response and Reference not remembered; the last run's settings in the gateway's memory with its result | Nothing: `sweep` "start" is the only message, and it plays the stimulus | — | Both streams at one rate; the Measurements band of the main page; the Calibration's factors for the voltage and power stops |
| Impedance | `state.impedance.cfg`: fixture, sweep, standards, spot mode; the Thiele-Small settings in the gateway but not in the state; the calibration steps in memory and in the sets of the data folder (`impedance_sets/NAME.json`) | `impedance` with `action` "settings" and the cfg as it is; `impedance_ts` "settings"; `set_load` before the cfg when a set is named | Skip the steps' summaries, `sets`, `limits` and the messages | The sets in the data folder; equal input and output rates |
| Files and Record | `state.files` (`autosave`, `formats`) and `state.record.settings` (streams, length, size limit, export, pre-trigger, `dir`) | `files` with `action` "options"; `record` with the settings as they are | `dir` is a path on one computer and the data folder of every tool | `dir` before the tools that find files in it; a new folder deletes a meters log being saved |

### 86.4 The tools refer to each other, so one tool alone may load against another's settings

Loading one tool alone sets that tool's settings and leaves the others as they are. Several tools name parts of
another (Table 195, Figure 217): the lock-in's reference names a Generator tone by its number, the impedance's spot mode
takes lock-in demodulators 7 and 8 and tone 1, the Sweeps take tone 1 or a free source and the main page's
Measurements band, the meters' harmonic fit takes a Generator tone, and a Generator tone locked to an FFT bin follows the
main page's FFT length. A tool loaded alone therefore works against the other tool's settings as they are, which may
differ from those it was saved with: the THD setup of Table 193 loaded without the Generator's part measures harmonics
of whatever tone 1 plays, or reports a missing reference while it plays nothing. Every tool also depends on the
audio interface's channels and rate, and several on files in the data folder.

*Table 195. What each tool's settings refer to in another tool, and what a load of that tool alone meets.*

| Tool | Refers to | Loaded alone |
|---|---|---|
| Lock-in | A Generator tone by number, or its own PLL; the input channels | Accepted; a tone that does not play gives a missing reference, a tone at another frequency other harmonics |
| Generator | The main page's FFT length (a tone locked to a bin); the lock-in's fast demodulators (control rows); the output-to-input offset (pass-through) | A bin-locked tone moves to the nearest bin of the FFT length in force |
| Main page | A Generator tone's phase (the trigger on a tone) | The trigger follows whatever that tone plays |
| Meters | A Generator tone (the harmonic fit); the main page's readout (spectrum readings) | The fit reads whatever that tone plays |
| Sweeps | Tone 1 or a free source, held during the run and given back after it; the main page's Measurements band and harmonics; the Calibration's factors; the input filter | The form loads; a run refuses tones outside the band, or the voltage and power stops without factors |
| Impedance | Tone 1 and its outputs; lock-in demodulators 7 and 8 (spot mode); the FRA's outputs | The spot mode overwrites demodulators 7 and 8 when it starts, whatever the lock-in's part set |
| FRA | The Generator's outputs and its stimulus filter (row "fra"); the Calibration's correction; the input filter | The form loads; the outputs and the stimulus filter are the Generator's |
| Calibration | The FRA's latest result (a curve from the FRA); Generator tone 1 (its tone action); the input filter's sections | Changes the units on every page and the correction of every FRA result |
| X-Y window, 3D waterfall | The main page's traces and spectrogram | Their display only |

![Figure 217](figures/framework_preset_links.png)

*Figure 217. What each tool's settings refer to in other tools (dotted arrows; a double arrow where each refers to the
other), the reason a tool loaded alone may meet another tool set otherwise than when the preset was saved. The audio
interface's channels and rate and the data folder serve every tool.*

### 86.5 Three ways to load, two ways to restore the pages' part, two places for the files

The gateway's part can be loaded in three ways (Table 196), the pages' part restored in two (Table 197), and the files
kept in two places (Table 198); each verdict names the figure that draws the way.

*Table 196. Ways to load the gateway's part of a preset.*

| Way | How | What it costs | Verdict |
|---|---|---|---|
| The gateway replays the saved settings as page messages | A loader in the gateway turns each tool's saved fields into the messages of Table 194, in a fixed order across tools, and hands each to the core as the asking page's request; each part keeps what the engine takes, as for a click; the replies are gathered per tool into a report for the page that asked | A converter per tool, most of them a copy of the stored record with the status left out (the lock-in's, Section 86.2), the Generator's the most work | Good (Figure 218) |
| Each page loads its own tool | The page fills its forms from the file and presses its own buttons in code | A tool whose page is not open is not loaded, so "everything" needs every page open; each page needs loading code of its own, and two open pages of one tool would both send | Limited (Figure 219) |
| The gateway writes its store and lets its engine setup send it | The file's fields copied into the gateway's store, then sent with the setup the gateway does for a new engine | The state would claim settings the engine never took, and a refusal would go unseen; only four parts have an engine setup (`engine_setup` in `gateway/src/gw_core.cpp`), and the Generator's rows are made only by page messages | Bad (Figure 220) |

![Figure 218](figures/framework_preset_replay.png)

*Figure 218. The gateway replays a preset: the page sends the file with the tools ticked, the loader turns each tool's
records into the messages that set them, the tools' handlers treat them as the page's request and keep what the engine
takes, and the loader reports to the page, tool by tool, what was set and what was refused with the engine's reason.
The page writes the pages' part into the browser's storage itself (Figure 221).*

![Figure 219](figures/framework_preset_pages.png)

*Figure 219. Each page loads its own tool by filling its forms and pressing its own buttons: the Lock-in page does so,
but the Generator page, not open, loads nothing, and each page needs loading code of its own.*

![Figure 220](figures/framework_preset_store.png)

*Figure 220. The gateway writes the file into its store and sends it with the setup it does for a new engine: the
store then holds settings the engine may never have taken, only four tools are sent, and the Generator's rows, made
only by page messages, are not built.*

*Table 197. Ways to restore the pages' part: the controls each page remembers in the browser.*

| Way | How | What it costs | Verdict |
|---|---|---|---|
| The page that loads writes every page's keys | The browser's storage is shared by all pages of one address, so the page that loads the file writes each page's keys at once; an open page learns of it from the browser's `storage` event and takes the values as a restore at load does, firing each control's change; a page opened later reads them as it does now | Another browser, or another computer's, keeps its own storage until the preset is loaded there too | Good (Figure 221) |
| The gateway keeps the pages' part and gives it to each page | The page sends the pages' part with the file; the gateway keeps it and sends each page its part when it connects | The gateway then holds the pages' layout and must decide when a page's own later choice wins over the preset's; every browser gets the same layout | Limited (Figure 222) |

![Figure 221](figures/framework_preset_browser.png)

*Figure 221. The page that loads writes every page's remembered controls into the browser's storage, which the pages
of one address share: open pages take the values when the browser tells them of the change, and pages opened later read
them at load. Another browser keeps its own.*

![Figure 222](figures/framework_preset_gwpages.png)

*Figure 222. The gateway keeps the pages' part and gives each page its part when it connects, so that every browser
gets the same layout, at the price of the gateway holding the pages' layout and deciding when a page's own choice
wins.*

*Table 198. Where the presets live.*

| Way | How | What it costs | Verdict |
|---|---|---|---|
| Exported and imported through the browser | Save preset downloads a JSON file; Load preset reads one the user picks, and the page sends it to the gateway | No list in the program; a file kept on the computer that runs the gateway must be reachable from the browser's computer | Good (Figure 223) |
| Kept in the data folder, beside the snapshots | `presets/NAME.json` in the data folder, listed by the gateway on a page with Load, Save and Delete, with download and upload as well | The files are on the computer that runs the gateway; the list is a panel to build | Good (Figure 224) |

![Figure 223](figures/framework_preset_export.png)

*Figure 223. Presets exported to the user's own files and imported from them through the browser: the gateway makes
the file and loads the settings, and the program keeps no list.*

![Figure 224](figures/framework_preset_folder.png)

*Figure 224. Presets kept in the data folder beside the snapshots: the gateway lists, reads and writes them, a page
shows the list, and a preset can still be downloaded or uploaded.*

### 86.6 What presets need besides a loader

Whichever way is chosen, the inventory names the pieces that a preset worth loading needs.

- **A converter for each tool**, from Table 194's third and fourth columns: the fields to send back, the fields to
  skip, the conversions (tone 1's asked frequency, the scope's `type`, the holds as actions after the settings, the
  input controls matched by name) and an order across tools. The order the inventory supports is: the audio interface,
  the input controls, the data folder, the calibration, the input filter, the main page's scope and spectrum (with their
  holds after them), the spectrogram and measurements, the histogram, the Generator's tables, rows, tones, sources,
  filters, pass-through, FRA outputs and preview, the lock-in, the meters, the impedance, and the snapshot options last.
  The Generator's tones go after the spectrum, so that a tone locked to a bin follows the FFT length loaded.
- **Pages that follow the gateway.** The Meters page and its histogram, the main page's persistence and its spectrum
  and spectrogram groups, the Generator page's preview and the Filters page's form send their own values back (Section
  86.3). Either they follow the state for every setting they send, or a load ends by reloading the open pages, or the
  pages' part carries the same values, as for the Meters page's store.
- **A message that sets the Generator's rows.** Add takes the first slot no row shows (`gen_add` in
  `gateway/src/genfilter.cpp`), so a set of rows saved as `added: ["source3"]` would come back as other slots, while
  the filters, a playback row's partner, the preview's trigger and the lock-in's references name slots and tones by
  number. A load needs a message that makes exactly the saved slots the rows.
- **The FRA's and the Sweeps' forms remembered somewhere.** The FRA's measurement settings are kept nowhere and the
  Sweeps' Response and Reference neither; a preset can carry them only once the page remembers them, in the browser or
  in the gateway.
- **The files the settings name.** A table pasted or uploaded to the Generator, a file uploaded for playback (its name
  `upload:N` is numbered afresh at each start of the gateway and may name another file later), the calibration and an
  impedance set are files or memory, not settings. A preset can carry their contents, name a file of the data folder,
  or leave them out and say so.
- **Care with sound.** The state's `on` of a tone or source starts it at its saved level on its saved outputs, a
  source that plays takes new settings at once, and the gateway does not limit the levels; only the engine's level
  limit (0 dBFS unless the engine was started with `--limit-dbfs`) and the pass-through's gain limit stand between a
  preset and the outputs.
- **A file format with a name and a version.** Two files of this kind exist and serve as models: the impedance's
  calibration sets (`format` "soundcard-impedance-calibration", `version` 1, a newer version refused by `apply_set` in
  `gateway/src/impedance.cpp`) and the calibrations (`scm-calibration-1`). A preset would add the program's commit, the
  time, a name and a note, the tools it holds, the gateway's part and the pages' part, with fields a load does not know
  skipped and named in its report.

### 86.7 Choices left to the user

Table 199 lists the choices the inventory leaves open, each with its cases and what follows from them; none is
made here.

*Table 199. Choices for presets.*

| Choice | Cases | What follows from them |
|---|---|---|
| How the gateway's part is loaded | The gateway replays the saved settings as page messages; each page loads its own tool | The first loads every tool from one place, with or without its page open, and reports each refusal; the second needs every page open for "everything" and loading code in each page (Table 196) |
| How the pages' part is restored | The page that loads writes every page's keys in the browser; the gateway keeps the pages' part and hands it out; presets hold no pages' part | The first serves every page of one browser; the second gives every browser the same layout and puts the pages' layout in the gateway; the third leaves out the Sweeps, the X-Y window, the 3D waterfall, the meters' panels and the display choices (Table 197) |
| Where presets live | Exported and imported through the browser; kept in the data folder with a list, download and upload; both | The first needs no list in the program; the second keeps the presets beside the snapshots on the computer that runs the gateway (Table 198) |
| What a saved preset holds | Every tool, the load choosing which to apply; only the tools ticked when saving | The first lets one file serve any tool later; the second gives files that say what they are for |
| Snapshots as presets | A snapshot's `settings.json` loadable as a preset of the gateway's part; snapshots also keep the pages' part, the Snapshot button sending it; snapshots stay as they are and presets are files of their own | The first makes every saved snapshot loadable at once, without the pages' part; the second makes a snapshot a whole preset; the third keeps the two apart |
| One tool loaded alone, when it refers to another | Load that tool only and report what it refers to (Table 195); load with it the parts of other tools it names, such as the Generator tone a lock-in demodulator uses; ask in the load | The first changes nothing the user did not tick; the second gives a setup that works as saved but changes another tool; the third asks each time |
| Sound at a load | Tones and sources as saved, on included; all loaded off and started by the user; asked in the load | The first restores a measurement ready to run and plays at the saved levels at once; the second loads silently; the third asks each time |
| The audio interface | Never loaded; loaded only when ticked, off by default; loaded whenever the saved device is present | The first keeps presets independent of the computer; the second and third reopen the streams, which stops the Generator and starts the averages again |
| The device chain's settings: the output-to-input offset, the input controls, the data folder, the calibration | Each in the preset or not; the calibration by its file's name or carried whole | Those left out keep the computer's own values; the system mixer and the data folder change things outside the tool loaded |
| Pages that send their own values (Section 86.6) | Make them follow the gateway; reload the open pages after a load; let the pages' part carry the same values | The first removes the cause for every way of changing settings, not only presets; the second is simplest and loses what the open pages show; the third covers only pages whose own store the preset writes |
| The Generator's rows | A new message that sets the rows with their slots; rows rebuilt with Add, slot numbers allowed to change; rows left as they are, only the slots' settings loaded | The first keeps every reference to a slot or tone; the second can move a tone the lock-in names; the third may leave a loaded source without a row |
| The FRA's and the Sweeps' forms | Remembered in the browser, and so in the pages' part; kept in the gateway, and so in snapshots too; left out of presets | The first is the smallest change; the second puts them in the state and in every snapshot; the third leaves the two measurement tools without presets |
| Files the settings name | Carried in the preset; named, the file looked up in the data folder; left out with a note | The first makes a preset whole and larger; the second is small but needs the same files on the computer; the third loads the rest |
| What runs after a load | Nothing that runs is started (no FRA, sweep, recording, saving of a history, spot mode); the scope's Run or Stop and the saving of the histories restored as saved | The first leaves every run to the user; the second restores the instrument as it was running |
| Presets that come with the program | None; a few, such as Table 193's harmonics on the lock-in | The second gives a starting point for the common setups and has to be kept with the program |
| Where Save and Load sit | On each page for its own tool, and in the Settings dialog for everything; in a Presets panel of the Files page for everything, and on each page for its tool | Both keep a one-tool load where the tool is set; they differ in where "everything" sits |
