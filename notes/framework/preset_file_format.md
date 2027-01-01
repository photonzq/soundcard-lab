# The preset file: its format, the paths it may name, and device names as patterns

A preset is a JSON file of the settings that decide what the program measures. The gear's Settings dialog saves one
from the settings in force, every snapshot saves one beside its results, and the same dialog loads one back, whole or
by section (framework_plan.md, Sections 86.8 to 86.17; interfaces.md, Section 36). A file need not come from the
program: it can be written by hand or by a script, to set up a measurement in one step, to set only the few settings it
names, or to name files that a saved preset never holds, such as the data folder, a calibration or a sound file to
play. This document states the format as version 1, exactly as the gateway reads it, so that such files can be
written without reading the code.

The source is the gateway's preset part, `gateway/src/preset.cpp` (the builder `preset_text`, the loader `Loader`,
the device-name matching `preset_match_device`, the reading `preset_parse`), with the routines it hands a setting to:
`record_folder_from` in `gateway/src/record.cpp` for the data folder, `rec_local_file` in
`gateway/src/record_files.cpp` with `rec_data_file` for a name relative to the data folder, `table_load` in
`gateway/src/generator.cpp` for a table read from a file, and `stream_resolve` in the same file for a file played
from disk. The device names of Section 6's Table 7,
the byte-order mark, comments and trailing commas of Section 2, the naming of unknown fields (Section 4.6) and a
played file's channel given as a number (Section 5.4) are checked by `gateway/checks/preset_check.cpp`
(`check_format_document`), and every JSON example of this document parses and holds only fields the loader knows
(Section 9). The document numbers
its own tables; a reference to `framework_plan.md` or `interfaces.md` names that note's section or table.

## 1. Where preset files are kept and how one is loaded

The program looks for presets in one place: the folder `presets` inside the data folder, the folder the Record panel
chooses (by default `soundcard-recordings` in the user's home folder). Each `.json` file there whose `format` is
`soundcard-preset` is listed in the Settings dialog's list Saved and in the Files page's table Presets, with the
`name`, `note` and `saved_utc` it holds; the list also holds each saved snapshot's `snapshots/NAME/preset.json`.
A file that is not JSON, or whose `format` is another, is left out of the lists without a message, so a file that
does not appear has most likely a fault in its text (Section 2). A file larger than 16 MiB is left out as well, and
a load from the list refuses it (framework_plan.md, Section 147.5).

A file copied into the folder by hand appears the next time the list is read: when the Settings dialog opens, or on
the Files page within three seconds. Its file name is the one it is loaded by, and the gateway loads only names made
of ASCII letters, digits, spaces, dots, hyphens and underscores, at most 120 characters before `.json` (`local_path`
in `preset.cpp`). A file named otherwise, for instance with a bracket, an accented letter or a comma, is listed but
cannot be loaded from the list; rename it, or load it with From a file. Save itself writes names of at most 80 such
characters.

**From a file…** in the Settings dialog loads a file from anywhere on the computer that runs the browser, whatever its
name: the browser reads it and sends its content to the gateway, which needs no copy of it. This is the quickest way
to try a file while writing it.

**The load window.** Opening a preset shows its name, note, time and program, and one tick box per section it holds,
all ticked, including Paths when the file has a `paths` section; under Generator sits "Start the outputs as saved",
ticked. Only the sections left ticked are loaded. The report window then lists what was set, what was skipped and
why, and the notes; the same lines go to the browser's console and to the gateway's console, where they begin
`preset "NAME":`. The reply line under the buttons ends with "Loaded NAME." or "Loaded NAME: N items skipped, see the
report".

## 2. The text of the file

The file is JSON as RFC 8259 defines it [R1], encoded as UTF-8, read strictly by the gateway's JSON library, yyjson
[R2], with one allowance: a UTF-8 byte-order mark at the start, which some Windows editors write, is passed over
(`preset_parse`). Everything else that strict JSON forbids is refused, and the whole file with it:

- **No comments.** Neither `// ...` nor `/* ... */` is allowed; the top-level `note` is the place for a comment.
- **No trailing commas** after the last member of an object or the last item of a list.
- **Strings in double quotes**, and a backslash inside a string written twice: the Windows folder `C:\Measurements`
  is `"C:\\Measurements"` in the file. A forward slash needs no doubling, and Windows takes it as a separator too
  (Section 5.2).
- **Numbers** as JSON writes them: `48000`, `-24`, `0.1`, `1e-4`. A number may be written with or without a decimal
  point wherever the program wants one; where it wants a whole number (an input, an output, a harmonic, `nfft`), a
  fraction is refused or rounded as the field says.
- **`true`, `false` and `null`** in lower case; `null` has the meanings Section 4 gives.

- **At most 64 levels of nesting.** Each object or list inside another counts as a level, the file's own object the
  first; a file nested deeper is refused whole, as one that is not JSON. A saved preset needs far fewer.

A file whose text is refused is answered on the reply line with "Not loaded: the file is not JSON." when loaded from
the list, and with "Not opened: ..." and the browser's reason when opened with From a file.

## 3. The top-level object

The file is one JSON object. Table 1 lists its members; a member not listed is ignored.

*Table 1. The top-level members of a preset file.*

| Member | Required | Value |
|---|---|---|
| `format` | Yes | The text `"soundcard-preset"`. A file with any other value, or none, is refused whole. |
| `version` | No | The number `1`. A file of a higher version is loaded for what this program knows, with a note in the report; one without `version` is read as version 1. |
| `name` | No | The name shown in the list, the load window and the report. A file without one is listed under its file name. |
| `note` | No | Free text, shown in the load window and the list's tooltip. |
| `program` | No | The version of the program that saved the file; a file written by hand may leave it out. |
| `saved_utc` | No | The time of saving, `YYYY-MM-DDTHH:MM:SSZ`; the lists sort by it, newest first, so a file without it sorts last. |
| `sections` | Yes | An object with one member per section, each an object; Table 2 lists them. A file without `sections`, or with an empty one, loads nothing and says so. |

*Table 2. The sections, in the order they are loaded.*

| Key | Label in the load window | Holds | Section of this document |
|---|---|---|---|
| `paths` | Paths | The data folder, a calibration, an impedance set, files for the Generator's sources | 5 |
| `audio_interface` | Audio interface | The input's and the output's device, mode and rate | 6 |
| `input_controls` | Input controls | The input's gains, route and channel map | 7.1 |
| `input_filter` | Input filter | The Filters page's input filter, per input | 7.2 |
| `scope` | Scope | The main page's scope and its triggered average | 7.3 |
| `spectrum` | Spectrum | The spectrum, its cross-spectrum, and the views: density, octave bands, band power | 7.3 |
| `spectrogram` | Spectrogram | The spectrogram's analysis | 7.3 |
| `measurements` | Measurements | The measurement band and the harmonics counted | 7.3 |
| `generator` | Generator | The rows shown, the tones and sources, their filters, the pass-through, the FRA's outputs | 7.4 |
| `lockin` | Lock-in | The demodulators, the PLLs, the fast demodulators and the controller | 7.5 |
| `meters` | Meters | The interval, how the peaks are read, the harmonic fit, the panels, the trend's traces, the histogram | 7.6 |
| `fra` | FRA | The FRA page's settings | 7.7 |
| `sweeps` | Sweeps | The Sweeps page's settings | 7.8 |
| `impedance` | Impedance | The Impedance page's settings and the loudspeaker parameters' settings | 7.9 |
| `correlation` | Correlation | The correlation page's settings | 7.10 |

A section key that is not in Table 2 is named in the report ("Section NAME skipped: this program has no such
section.") and nothing else happens. The members may come in any order in the file; the loader takes them in the
order of Table 2, which the dependencies between them need (Section 4.4).

## 4. Rules that hold in every section

### 4.1 What a file leaves out stays as it is

A file sets only what it holds. A section it does not hold leaves that tool alone; a field it does not hold within a
section leaves that setting alone. In a list of numbered items (the lock-in's `demods`, `plls` and `fast`), the
member at position $n$ is item $n$, a list shorter than the tool's leaves the items after it alone, and a member
`null` leaves its item alone, so that `"demods": [null, null, {"tau": 0.2}]` changes demodulator 3's time constant
and nothing else. A file of one field is a valid preset:

```json
{"format": "soundcard-preset", "sections": {"measurements": {"harmonics": 5}}}
```

Three kinds of member are replaced whole rather than field by field, because the tool keeps them as one value: the
Meters page's `panels` and `trend` (the whole list of panels or traces becomes the file's), the spectrum's
`octave_bands` and `band_power`, and a Generator row's filter `blocks`.

### 4.2 Two exceptions: a tone's or source's `on`, and the lock-in's

The Generator's tones and sources are the one place where a missing field is not left as it is. Every tone or source
the file names is set while off, and the ones whose `on` is `true` are started last, once every setting and filter
of the load is in place, and only if "Start the outputs as saved" is ticked; a tone or source without `on` is
therefore left off. This keeps sound from starting by surprise: a file starts an output only by saying `"on": true`.
Tones and sources that the file does not name are not touched, and keep playing if they play.

The lock-in's items follow the general rule: a demodulator, PLL, fast demodulator or controller whose member leaves
out `on` keeps its state. An item set off by the file (`"on": false`) keeps the other settings the file gives it, for
the next time it is switched on.

### 4.3 Numbers count from 1, names replace codes, units are fixed

- **Inputs, outputs, tones, demodulators, PLLs and fast demodulators count from 1**, as the pages number them. Input
  1 is `1`. A reference to nothing, such as a demodulator with no ratio, is `null`.
- **Outputs** are a list such as `[1, 2]`, or the text `"all"` for every output of the device. An empty list is
  refused, except for a tone or a source of the generator, where it is no output: the row plays on none and can
  modulate another (interfaces.md, Section 42.1). Files saved before keep their meaning, since a row that played
  on every output was saved as `"all"`.
- **Choices are words**, the words of the pages' messages: `"hann"`, `"exclusive"`, `"generator"`, `"log sweep"`. A
  Generator source's variant is named (`"shape": "square"`), not numbered. Words are compared exactly unless a table
  says "without regard to case".
- **Units are those of the field's name or of interfaces.md**: frequencies in Hz, levels in dBFS (full scale, a
  full-scale sine being 0 dBFS), times in seconds unless the name ends in `_ms`, phases in degrees.

### 4.4 The order of a load, and what depends on what

The loader works in the order of Table 2, so that each step sees what the steps before it set. The data folder comes
first, because every other path of `paths` is looked up in it (Section 5.3). The audio interface comes next, because
every later check uses the streams then running: the number of inputs and outputs and the two sample rates. The
spectrum comes before the Generator, so that a tone locked to an FFT bin follows the FFT length loaded. The Generator
comes before the lock-in, so that a demodulator on a tone is checked against the tone's new frequency. An impedance
set (`paths.impedance_set`) is loaded before the `impedance` section, whose settings would otherwise be overridden by
the set's own.

### 4.5 What is checked before an item is set, and what a failure skips

Before an item is set, the loader checks it against the streams in force (framework_plan.md, Table 202): an input or
output number among those the device has, a frequency below half the sample rate (a tone's, a source's, a
demodulator's frequency times its harmonic, a PLL's start), a filter corner of at most 0.45 times the rate, imported
filter coefficients designed for the input's rate. An item that fails is skipped alone, with its reason in the
report, and the load goes on: one demodulator, one tone, one source, one panel. Only the audio interface is skipped
as a whole section when its device is not found. A setting that the tool itself refuses (the page's reply begins
"refused") is skipped the same way.

### 4.6 A field the program does not know is named

A field that the program does not know, at any level, is not loaded and is named in the report as skipped: for
instance "Measurements: the field "harmonic" is not one this program knows; it was not loaded", or "Lock-in: the
field "taus" of demodulator 1 is not one this program knows; it was not loaded". A misspelt field therefore shows in
the report rather than being passed over. The fields each section knows are those of Section 7.

## 5. The paths section

### 5.1 What it holds

A saved preset never holds a `paths` section, because paths belong to one computer; the loader reads one written by
hand. Table 3 lists its members. Each is optional; the section loads only when Paths is ticked in the load window.

*Table 3. The members of `paths`.*

| Member | Value | What it sets | Looked up |
|---|---|---|---|
| `data_folder` | Text: a folder (Section 5.2) | The data folder, as the Record panel's folder field sets it | As given |
| `calibration` | Text: a calibration's name, without `.json`, or empty | The Calibration page's calibration in force, as its Load does; an empty text puts none in force, as its No calibration does, and the report says "Paths: no calibration" (framework_plan.md, Section 29.10) | `calibration/NAME.json` in the data folder |
| `impedance_set` | Text: a fixture calibration set's name, without `.json` | The Impedance page's set, as its Load does | `impedance_sets/NAME.json` in the data folder |
| `tables` | Object: per source row (`"Source 1"` to `"Source 6"`), `{file, channel, rate_mode, normalize}` | The arbitrary waveform table of that source, read from a file | The file in the data folder |
| `playback` | Object: per source row (`"Source 1"` to `"Source 6"`), `{file, channel, loop, rate_mode}` | That source plays the file from disk | The file in the data folder |

### 5.2 The data folder, on Windows and on Linux

`data_folder` is handed to the Record panel's folder setting, whose rules it follows (`record_folder_from`):

- **An empty text** sets the default folder, `soundcard-recordings` in the home folder.
- **`~` alone** is the home folder, and **a text that begins with `~/` or `~\`** is the rest of it inside the home
  folder. The home folder is the environment variable `USERPROFILE` on Windows (or `HOMEDRIVE` and `HOMEPATH` when
  it is unset) and `HOME` on Linux.
- **Anything else must be a full (absolute) path** after that: on Windows a drive letter and a separator
  (`C:\Data\Lab`, or `C:/Data/Lab`) or a network share (`\\server\share\Lab`); on Linux a path from the root
  (`/home/me/lab`). A relative path such as `Lab` or `..\Lab` is refused, since it would depend on the folder the
  gateway was started in.
- **The folder is not checked for existence** when it is set. The pages then list it as empty, and the program
  creates the folders it writes into, `presets` among them, when it first saves something there.

Table 4 shows how each form is read on each system. The difference that matters is the last two rows: a Windows path
is not a full path on Linux, and a Linux path is not a full path on Windows (it lacks the drive), so each is refused
on the other system. A file meant for both systems should therefore name its folder from the home folder, with `~/`
and forward slashes, which both read the same way.

*Table 4. A `data_folder` on each system, for a user whose home folder is `C:\Users\me` on Windows and `/home/me` on
Linux.*

| In the file | On Windows | On Linux |
|---|---|---|
| `""` | `C:\Users\me\soundcard-recordings` | `/home/me/soundcard-recordings` |
| `"~/lab/thd"` | `C:\Users\me\lab\thd` | `/home/me/lab/thd` |
| `"~\\lab\\thd"` | `C:\Users\me\lab\thd` | `/home/me/lab\thd`: one folder whose name holds a backslash, not the folder meant |
| `"C:/Data/Lab"` or `"C:\\Data\\Lab"` | `C:\Data\Lab` | Refused: not a full path |
| `"/home/me/lab"` | Refused: not a full path (no drive) | `/home/me/lab` |
| `"lab"` | Refused | Refused |

The third row needs a closer reading: Linux takes `~\` as the home folder's prefix, as Windows does, but a backslash
is a plain character in a Linux file name, so the rest, `lab\thd`, becomes the name of one folder in the home folder.
It is not refused, and nothing says it is not the folder meant. Forward slashes avoid the question.

When the folder is refused, the report says "Paths: the data folder was not set: The folder must be a full path, such
as ..., or begin with ~/.", the data folder stays as it was, and the other members of `paths` are looked up in that
folder.

### 5.3 Every other path is a name inside the data folder

`calibration`, `impedance_set`, and the `file` of `tables` and `playback` are not paths of the computer: each is a
name looked up in the data folder, after `data_folder` has set it, so that a preset cannot reach outside the data
folder:

- **`calibration`** names `calibration/NAME.json`, and **`impedance_set`** names `impedance_sets/NAME.json`. Their
  names follow the pages' rule (calibration_file_format.md, Section 2.3): 1 to 60 ASCII letters, digits, spaces,
  dots, hyphens and underscores, neither the first nor the last a space or a dot. An empty `calibration` is not
  a name but no calibration (Table 3).
- **A table's `file` and a played file's `file`** are names relative to the data folder (`rec_data_file` in
  `gateway/src/record_files.cpp`; framework_plan.md, Section 86.18). A bare name, `speech.wav`, is a file of the data
  folder itself. A name with folders, `files/speech.wav` or `sounds/takes/a.wav`, is a file of a subfolder, up to
  8 folders deep. The rules are those of Table 5a; a name that breaks one is refused with the reason "is not a name
  inside the data folder".
- **A table's file** is read by its content and name: a recording's sidecar (`.json`, the recorder's description of a
  recorded stream, Section 15.5 of interfaces.md) reads that recording's samples; a WAV or RF64 file is read as one;
  any other file is read as CSV text, as the Generator page reads samples pasted into its table dialog. **A played
  file** is a WAV or RF64 file.

*Table 5a. The rules of a name relative to the data folder.*

| Part | Rule |
|---|---|
| Separator | `/` or `\`, either on either system; `/` is the one to write, since it needs no doubling in JSON and reads the same everywhere |
| Each folder | 1 to 120 ASCII letters, digits, spaces, dots, hyphens and underscores; not `.` or `..`; not beginning with a space, not ending with a space or a dot |
| The file's own name | Any characters but `/`, `\` and `:` |
| Where it may lead | Only inside the data folder, also when a folder is a link: a link that leads out is refused |
| A bare name | The data folder's own file, with the rule of the file's own name alone, as before subfolders were allowed |

Files get into a subfolder in two ways: copied there on the computer that runs the gateway, or sent from the browser
with the Files page's Upload, into the folder its Folder field names (`files` by default). The Files page lists them
under Your files by the very name a preset writes, and the Generator page's table and file playback lists offer them
by the same name.

On Windows these names are compared without regard to case, as Windows compares file names; on Linux with regard to
case, so `Speech.wav` and `speech.wav` are two files there. A file meant for both systems should spell each name as
the file on disk is spelt.

### 5.4 The fields of a table and of a played file

*Table 5. The members of a `tables` and a `playback` entry.*

| Entry | Member | Value | When absent |
|---|---|---|---|
| `tables` | `file` | The file's name in the data folder (Section 5.3) | The entry fails: "file not found in data folder" |
| | `channel` | The file's channel to read, from 1 | 1 |
| | `rate_mode` | `"resample"` (to the output's rate), `"native"` (sample for sample, at the output's rate) or `"refuse"` (refused when the file's rate differs) | `"resample"` |
| | `normalize` | `true`: the peak scaled to full scale, so that the source's `level_db` sets the peak; `false`: the samples as they are | `true` |
| `playback` | `file` | The file's name in the data folder (Section 5.3): a WAV or RF64 file | The source is set without a file, and says so when it plays |
| | `channel` | The file's channel, from 1, as a number or as text (`2` or `"2"`), or `"mix"` for the mean of all its channels | As it was: channel 1 for a source that was not a file player |
| | `loop` | `true`: start again at the end | As it was |
| | `rate_mode` | As for a table | As it was |

A `tables` entry loads the table into the source and makes it a table source (`"kind": "table"`), without switching
it on; the report says that it loaded or why it did not. A `playback` entry makes the source a file player
(`"kind": "stream"`), without switching it on; the load does not open the file, so a missing file is named by the
Generator page when the source is switched on. Only Sources 1 to 6 take either. A WAV or RF64 table file is read only
up to the end of its data, and one whose data holds more frames than a table takes (4 194 304, about 87 s at 48 kHz)
is refused before it is read; a table resampled to the output's rate may be at most $2^{26}$ samples long (23 min at 48 kHz), and a longer result is refused before it is made. A played file may state a sample rate from 1 Hz to 10 MHz; one outside is refused when
the source is switched on (framework_plan.md, Section 147.5).

The `paths` entries are applied after the `generator` section's `signals` and before their outputs start. A source
named in both should therefore have the same kind in `signals` (`"table"` or `"stream"`, with `on`, its level and its
outputs), or be left out of `signals` and switched on from the Generator page: a source given another kind in
`signals` would, when started at the end of the load, be set to that kind again and leave the file unused.

### 5.5 Examples

A file for Windows that switches to a project folder, takes that folder's calibration and impedance set, loads a
recorded tone from its subfolder `files` as Source 1's table and a speech file from its subfolder `speech` as
Source 2's player, and starts both on output 1 at the end of the load (when "Start the outputs as saved" is ticked):

```json
{
  "format": "soundcard-preset",
  "version": 1,
  "name": "Lab bench, Windows",
  "note": "The folder, its calibration and impedance set, two sound files played on output 1.",
  "sections": {
    "paths": {
      "data_folder": "D:\\Measurements\\Bench 3",
      "calibration": "bench3-2026",
      "impedance_set": "fixture-A",
      "tables": {"Source 1": {"file": "files/tone_1k.wav", "channel": 1, "rate_mode": "resample", "normalize": true}},
      "playback": {"Source 2": {"file": "speech/english.wav", "channel": "mix", "loop": true}}
    },
    "generator": {
      "signals": {
        "Source 1": {"kind": "table", "play": "loop", "level_db": -20, "outputs": [1], "on": true},
        "Source 2": {"kind": "stream", "gain_db": -6, "outputs": [1], "on": true}
      }
    }
  }
}
```

The same on Linux differs only in the folder; and a file meant for both systems names its folder from the home
folder, and its files with forward slashes, which work on each:

```json
{
  "format": "soundcard-preset",
  "version": 1,
  "name": "Lab bench, either system",
  "sections": {
    "paths": {
      "data_folder": "~/Measurements/bench3",
      "calibration": "bench3-2026",
      "playback": {"Source 2": {"file": "speech/english.wav", "channel": 1, "loop": true}}
    }
  }
}
```

## 6. The audio interface, and device names as patterns

### 6.1 The section's fields

`audio_interface` holds `input` and `output`, each `{name, mode, rate, buffer, active}`, `buffer` and `active` optional;
`active` lists the device's active channels from 1 (interfaces.md, Section 41.3), saved for the devices open and set,
after the streams, for the device the preset names when it is the one open (framework_plan.md, Section 145.13). An item
of a section loaded that names an input the list leaves out (the trigger's, the spectrogram's, the cross pair's, the
lock-in's demodulators', PLLs' and fast demodulators', the meters' panels' and traces', the FRA's, the Sweeps' and the
Impedance page's) is set as the file has it and named in the report as not active; its page marks it (not active). The
loader finds the device by `name` (Section 6.2), checks the mode, the rate and the buffer, and reopens the direction if
the device, mode, rate or buffer differs from the one open, waiting up to 15 s for it to run; a direction already open
as the file has it is left running. Each direction is handled alone: when its device is not found, its rate or buffer is
not offered, or it does not open, that direction is skipped with the reason, the other direction is still loaded, and
the other sections are checked against the interface in use.

The mode `"asio"` names an ASIO driver, by its name in the registry as the Settings dialog shows it after "ASIO: "
(framework_plan.md, Section 110.20). It is looked for among the drivers only, and the other modes among the system's
endpoints only. A driver serves both directions, so once the input is on it the output is found open on it as the
file has it. A preset saved while the engine runs on a driver holds the driver for both directions.

*Table 6. The modes, rates and buffers of `audio_interface` on each system (interfaces.md, Sections 17.4, 17.6 and
27.3).*

| Field | Windows | Linux |
|---|---|---|
| `input.mode` | `"raw"` (shared, Windows' processing bypassed), `"default"` (shared, with it), `"exclusive"`, `"asio"` (an ASIO driver, in a build with ASIO) | `"default"` for the device "Default input (PipeWire)" (PipeWire's, shared); `"exclusive"` for a card |
| `output.mode` | `"shared"`, `"exclusive"` or `"asio"` | `"shared"` for "Default output (PipeWire)"; `"exclusive"` for a card |
| `rate` | In exclusive mode and with `"asio"`, a rate the device offers (the Settings dialog's Rate list), else the section is skipped with the reason; in shared mode, ignored, since the system's mixer sets it | The same, without `"asio"` |
| `buffer` | With `"asio"` the driver's buffer in frames, one of the sizes it offers (the Buffer list), else skipped with the reason; otherwise the buffer asked in milliseconds, 0 for the mode's default. Absent: the buffer in use is kept | Milliseconds, as on Windows |

### 6.2 How a name is found

The device list is the one the Settings dialog shows, in the same order. A name is looked for in three steps, and
the first that finds a device decides (`preset_match_device`):

1. **The exact name**, character for character, with regard to case.
2. **The name without Windows' instance number.** When Windows sees a USB device plugged in again, or into another
   port, it may number it in its name: "Analog 1/2 (E2x2)" becomes "Analog 1/2 (3- E2x2)", and later "(4- E2x2)".
   The step removes a number followed by a hyphen and a space right after an opening bracket, from the file's name
   and from each device's, and compares what is left, so "Analog 1/2 (E2x2)", "Analog 1/2 (3- E2x2)" and
   "Analog 1/2 (5- E2x2)" all find one another. The step is harmless on Linux, whose names hold no such number.
3. **The name as a pattern**, only when it holds `?` or `*` (Section 6.3). The pattern is compared with each device's
   whole name, without regard to case, and the first device in the list that it matches is taken. When it matches
   more than one, the report adds a note naming the others: "the input name "*E2x2*" also matches "Loopback 1/2 (3-
   E2x2)"; the first, "Analog 1/2 (3- E2x2)", was taken".

A name that none of the steps finds skips the section: "the input device "NAME" is not present; the other sections
were checked against the input in use".

### 6.3 The rules of a pattern

- **`*` stands for any run of characters, none included**, and **`?` for exactly one character**.
- **The pattern covers the whole name.** `E2x2` alone does not find "Analog 1/2 (3- E2x2)"; `*E2x2*` does.
- **Letters are compared without regard to case**, for the ASCII letters A to Z; other characters are compared as
  they are.
- **Every other character stands for itself**, brackets, hyphens, slashes and spaces included: `(` is an opening
  bracket, not a group, and there are no character classes such as `[0-9]`.
- **There is no escape.** A `?` or `*` in the file is always a wildcard; it also matches the same character in a
  device's name, so a name that holds one can still be found, if less strictly.
- **`?` stands for one byte of the name's UTF-8 text, not one letter.** An ASCII character is one byte, but a letter
  such as `é` or a sign such as `®` is two bytes, and others three or four. `?` then matches only half of it; write
  `??` for a two-byte character, or, more simply, `*`.
- **Spaces count.** A space in the pattern must be in the name. This is why `Analog 1/2 (*E2x2)` is the pattern to
  find the E2x2's first input pair whatever Windows numbered it: `*` takes "3- " or nothing. With a space before the
  name, `Analog 1/2 (* E2x2)` finds "(3- E2x2)" but not the unnumbered "(E2x2)", which has no space after the bracket.
- **A pattern is matched in one pass** that goes back only to the last `*`, so that a pattern of many `*` takes no
  longer than its length times the name's.
- **The first match in the list is taken**, so a pattern that is too wide may take another device: `*` alone takes
  the first device listed, which on Linux is "Default input (PipeWire)" or "Default output (PipeWire)".

### 6.4 Examples

Table 7 gives names as Windows and Linux list them and what each name in a file finds among them; each row is checked
by `preset_check.cpp`.

*Table 7. Names in a file and the device each finds. Windows list: "Analog 1/2 (3- E2x2)", "Loopback 1/2 (3- E2x2)",
"Microphone (Realtek(R) Audio)", "Mikrofon (Realtek® Audio)". Linux list: "Default input (PipeWire)", "HDA Intel PCH,
ALC283 Analog", "E2x2, USB Audio".*

| Name in the file | Step | Finds | Note in the report |
|---|---|---|---|
| `Analog 1/2 (3- E2x2)` | 1 | Analog 1/2 (3- E2x2) | None |
| `analog 1/2 (3- e2x2)` | None | Nothing: step 1 regards case, and the name holds no wildcard | Skipped |
| `Analog 1/2 (E2x2)` | 2 | Analog 1/2 (3- E2x2) | None |
| `Analog 1/2 (5- E2x2)` | 2 | Analog 1/2 (3- E2x2) | None |
| `Analog 1/2 (*E2x2)` | 3 | Analog 1/2 (3- E2x2), and also an unnumbered "Analog 1/2 (E2x2)" | None |
| `Analog 1/2 (* E2x2)` | 3 | Analog 1/2 (3- E2x2), but not an unnumbered "Analog 1/2 (E2x2)" | None |
| `analog 1/2 (?- E2X2)` | 3 | Analog 1/2 (3- E2x2): `?` for the digit, case not regarded | None |
| `*E2x2*` | 3 | Analog 1/2 (3- E2x2), the first of two | Names "Loopback 1/2 (3- E2x2)" |
| `Microphone (Realtek(R) Audio)` | 1 | Microphone (Realtek(R) Audio): the brackets are plain characters | None |
| `Mikrofon (Realtek? Audio)` | None | Nothing: `®` is two bytes | Skipped |
| `Mikrofon (Realtek* Audio)` or `Mikrofon (Realtek?? Audio)` | 3 | Mikrofon (Realtek® Audio) | None |
| `*E2x2*` (Linux) | 3 | E2x2, USB Audio | None |
| `Default input*` (Linux) | 3 | Default input (PipeWire) | None |
| `*` (Linux) | 3 | Default input (PipeWire), the first of three | Names the other two |

A file that finds the E2x2 by pattern and opens it shared on Windows, with Windows' processing bypassed on the input:

```json
{
  "format": "soundcard-preset",
  "version": 1,
  "name": "E2x2, shared, raw input",
  "sections": {
    "audio_interface": {
      "input": {"name": "Analog 1/2 (*E2x2)", "mode": "raw"},
      "output": {"name": "Playback 1/2 (*E2x2)", "mode": "shared"}
    }
  }
}
```

### 6.5 One interface on both systems

A pattern such as `*E2x2*` finds the same interface on Windows and on Linux, but the modes do not carry over: on
Windows the E2x2 opens shared or exclusive under its own names, while on Linux a card opens only in exclusive mode and
shared mode is PipeWire's "Default input (PipeWire)" (Table 6). An `audio_interface` section written for one system is therefore
skipped or opens another device on the other. There are two ways to handle it, and the choice is the user's:

- **One file per system**, each with its own `audio_interface`, the rest of the sections the same.
- **One file without `audio_interface`**, the device chosen in the Settings dialog on each computer; or the section
  kept and unticked in the load window on the system it was not written for.

## 7. The sections' fields

The tables below list every field each section knows; a field outside them is named in the report (Section 4.6).
Values are those of the pages' messages, described in full in interfaces.md, Section 4 (the message table) and the
sections named.

### 7.1 Input controls

| Field | Value |
|---|---|
| `controls` | A list of `{name, place, db}`: a writable analog control of the input, found by its `name` and, when given, its `place` (`"card"`, `"endpoint"` or `"pipewire"`), set to `db` (dB). A control the input in use does not have is skipped. |
| `route` | The input's route by name, as the Settings dialog lists routes |
| `channel_map` | `"LR"`, `"LL"`, `"RR"` or `"RL"` |

The section is skipped when the input in use reports no controls (interfaces.md, Section 28).

### 7.2 Input filter

| Field | Value |
|---|---|
| `channels` | An object keyed by input number as text (`"1"`, `"2"`), each `null` (no filter on that input) or `{highpass, lowpass, imported}` as the Filters page's message: `highpass` and `lowpass` each `{on, type, order, corner_hz}` with `type` `"butterworth"`, `"bessel"`, `"bessel_step"` or `"gaussian"` (the last two low-pass only), `imported` the coefficients of interfaces.md, Section 32.3. Inputs with equal settings are applied together. |

A corner must lie from 0.1 Hz to 0.45 times the input's rate, and imported coefficients must be designed for the
input's rate, or that input is skipped.

### 7.3 Scope, spectrum, spectrogram, measurements

| Section | Field | Value |
|---|---|---|
| `scope` | `span` | Seconds, 0.0001 to 10 |
| | `mode` | `"auto"`, `"normal"` or `"free"` |
| | `trigger` | `"edge"`, `"window"`, `"pulse"` or `"generator"` |
| | `channel` | The trigger's input, from 1 |
| | `level`, `hysteresis`, `low`, `high` | Full scale (1 = full scale) |
| | `slope` | `"rising"`, `"falling"` or `"either"` |
| | `position` | The share of the span before the trigger, 0 to 1 |
| | `holdoff`, `width_min`, `width_max` | Seconds |
| | `window_when` | `"exit"` or `"enter"` |
| | `pulse_condition`, `pulse_negative` | `"shorter"`, `"longer"`, `"inside"` or `"outside"`; `true` or `false` |
| | `gen_tone`, `gen_phase_deg` | The Generator tone of the trigger, 1 to 4; its phase in degrees |
| | `average` | `{mode, length_by, count}`: `mode` `"off"`, `"linear"` or `"exponential"`; `length_by` `"count"` or `"unbounded"` |
| `spectrum` | `nfft` | A power of two, 256 to 524288 |
| | `window` | `"hft144d"`, `"hft116d"`, `"hft90d"`, `"flattop"`, `"blackmanharris7"`, `"albrecht7"`, `"blackmanharris"`, `"hann"` or `"rect"` |
| | `overlap` | 0 to 0.96875; a higher one is left out with a note, the section's other settings loaded (framework_plan.md, Section 132) |
| | `average`, `length_by`, `count`, `seconds` | `"linear"`, `"exponential"`, `"peak"` or `"none"`; `"unbounded"`, `"count"` or `"seconds"`; a whole number; seconds |
| | `cross`, `pair` | `"off"`, `"real"` or `"magnitude"`; two different inputs from 1, `[1, 2]` |
| | `invert` | `true`: the pair's second input taken with the opposite sign, Invert second (`framework_plan.md`, Section 85.6) |
| | `triggered`, `reject_overload`, `vector` | `true` or `false` |
| | `units` | `"power"` or `"density"` |
| | `octave_bands` | `{on, bands}`, `bands` 1, 3, 6, 12 or 24 per octave |
| | `band_power` | `{on, lo_hz, hi_hz}` |
| `spectrogram` | `nfft`, `window`, `overlap`, `channel`, `max_rows`, `combine` | A power of two, 16 to 1048576; a window as above; 0, 0.5, 0.75 or 0.875; the input, from 1; the most rows a second, 100, 50, 25, 10 or 5; `mean` or `peak` (framework_plan.md, Section 156.7) |
| `measurements` | `f_lo`, `f_hi`, `harmonics` | The band in Hz; the harmonics counted, 1 or more |

### 7.4 Generator

| Field | Value |
|---|---|
| `rows` | The rows the Generator page shows besides those always there, by name: `"Tone 2"` to `"Tone 4"` and `"Source 1"` to `"Source 6"` (names compared without regard to case). These rows become exactly the ones listed, in that order; the others among them are stopped and their filters switched off. Tone 1, Input 1 and 2 and the FRA stimulus are always shown, and naming them changes nothing. Without `rows`, the rows stay. |
| `signals` | An object keyed by row name, each a tone's or a source's settings (Tables 8 and 9). |
| `filters` | An object keyed by row name, `"FRA stimulus"` included, each the row's list of filter blocks as a saved preset writes them, or `[]` for no filter. The blocks are best copied from a saved preset rather than written by hand. |
| `modulation` | An object keyed by row name (not `"FRA stimulus"`), each `{am, angle}`: the row's amplitude and angle parts with the fields of the page message `genmod` (interfaces.md, Section 42.3), `type`, `source`, `shape`, `depth`, `freq`, `phase_deg`, `row` (the modulating row, by name), `input` (from 1), `ring` and `band_hz` (the stated band of another row or an input in the amplitude part, Hz; 0 or absent: none stated, framework_plan.md, Section 129); a part left out is off, and both parts `{"type": "off"}` switch the row's modulation off. Set after the rows and signals; a row not named keeps its modulation. |
| `passthrough` | `{margin_ms, latency_ms, gain_limit_db}` |
| `fra_outputs` | The outputs the FRA's stimulus plays on, a list or `"all"`; an empty list for none, the FRA's external mode (interfaces.md, Section 13.14) |

*Table 8. A tone's fields (`"Tone 1"` to `"Tone 4"`).*

| Field | Value |
|---|---|
| `freq_hz` | The frequency asked for, Hz, below half the output's rate |
| `dbfs` | The peak level, dBFS |
| `outputs` | A list of outputs, `"all"`, or `[]` for no output |
| `phase_deg` | The phase at output frame 0, degrees |
| `lock_fft_bin` | Tone 1 only: `true` plays the FFT bin centre nearest `freq_hz` |
| `on` | `true` starts it at the end of the load (Section 4.2) |

*Table 9. A source's fields (`"Source 1"` to `"Source 6"`; `"Input 1"` and `"Input 2"` take `kind` `"pass"` only).*

| Field | Value |
|---|---|
| `kind` | Required: `"wave"`, `"dc"`, `"white"`, `"pink"`, `"periodic"`, `"multitone"`, `"mls"`, `"sweep"`, `"pass"`, `"control"`, `"table"` or `"stream"` |
| The variant | By kind, named: `wave`: `shape` `"square"`, `"triangle"` or `"sawtooth"`; `sweep`: `sweep` `"exponential"`, `"synchronized"` or `"linear"`; `white`: `distribution` `"uniform"` or `"gaussian"`; `periodic`: `colour` `"white"`, `"pink"` or `"speech"` (IEC 60268-16's speech spectrum, framework_plan.md, Section 106.9); `multitone`: `phases` `"schroeder"`, `"random"` or `"zero"`; `pass`: `ring` `"filtered"` or `"raw"`; `control`: `quantity` `"x"`, `"y"`, `"r"`, `"phase"` or `"controller"`; `table`: `play` `"cycle"`, `"loop"` or `"once"` (names without regard to case) |
| The kind's fields | `wave`: `freq`, `duty`, and `pulse_width` with `pulse_unit` (`"samples"` or `"us"`) for a square set by its width (framework_plan.md, Section 126.7), saved only while set; `dc`: `value`; `white`, `pink`: `seed`; `periodic`: `period`, `seed`, `freq`, `freq2` (the band, Hz); `multitone`: `tones` (up to four `[Hz, dBFS]` pairs, each tone at its own level), `period`, `signal` (the standard signal its tones came from, `"smpte"`, `"din"`, `"din70"`, `"ccif"`, `"ccif13"`, `"aes17md"`, `"aes17dfd"`, `"borberly"`, `"cordell"` or `"klingelnberg"`, framework_plan.md, Section 123; absent for a custom multitone); `mls`: `order`; `sweep`: `freq`, `freq2`, `length`, `fade_ms`, `repeat`; `pass`: `gain_db`, `input` (from 1); `control`: `scale`, `offset`, `demod` (from 1); `table`: `freq`; `stream`: `stream_channel`, `stream_rate_mode`, `stream_loop`, `gain_db` |
| `level_db`, `ramp_ms`, `phase_deg` | The level in dBFS (peak, the peak of the tones' sum for a multitone, or rms referred to a full-scale sine for the noises), the ramp in ms, the phase in degrees |
| `burst_period`, `burst_on` | Seconds: the bursts' period and on time. They are sent after the source's other fields, so that a source that is off keeps them and they start with it. A period of 0 or `null` turns the bursts off; a source that leaves both out keeps its bursts |
| `table` | For `kind` `"table"`: `{preset, normalize, rate_mode}` loads a built-in table, `preset` one of `"half_sine"`, `"harm13"`, `"sinc"`, `"damped_sine"`, `"chirp_burst"`, `"dim30"`, `"dim100"`, `"jtest16"` and `"jtest24"`; a table from a file is named in `paths.tables` instead (Section 5.4). A saved preset writes `{left_out}` for a table it could not keep. |
| `file_left_out` | Written by a saved preset for a played file, which only `paths.playback` can name |
| `outputs` | A list of outputs, `"all"`, or `[]` for no output |
| `on` | `true` starts it at the end of the load (Section 4.2) |

A row named twice in `signals`, `filters` or `modulation`, or in the `paths` section's `tables` or `playback`
(names compared without regard to case), is loaded once, from its first entry; the report has one line for the
others.

### 7.5 Lock-in

| Field | Value |
|---|---|
| `rate`, `means`, `stats_window` | The bank's output rate (Sa/s); the means before each output, 1 or 2; the statistics window (s) |
| `demods` | Up to 8 members, each `{on, input, a, b, ref, ref_index, freq_hz, harmonic, phase_deg, poles, tau, periods, ratio_to}`: `input` `"single"` or `"difference"`; `a` and `b` inputs from 1; `ref` `"oscillator"`, `"generator"` or `"pll"`; `ref_index` the tone (1 to 4) or PLL (1 or 2); `freq_hz` the oscillator's frequency; `poles` 1 to 4, or 0 for the synchronous mean over `periods`; `tau` seconds; `ratio_to` a demodulator from 1, or `null` |
| `plls` | Up to 2 members, each `{on, channel, f_start, bandwidth, lock_limit, min_amplitude}`: `channel` the input from 1; `f_start` Hz, 0 to find it; `bandwidth` Hz; `lock_limit` rad rms; `min_amplitude` full scale |
| `fast` | Up to 2 members, each `{on, input, ref, tone, freq_hz, harmonic, phase_deg, poles, tau}`: `ref` `"generator"` or `"oscillator"`; `tone` 1 to 4; `poles` 1 or 2 |
| `ctl` | `{on, demod, quantity, actuator, tone, setpoint, kp, ki, out_min, out_max, slew}`: `demod` the fast demodulator, 1 or 2; `quantity` `"x"`, `"y"`, `"r"` or `"phase"`; `actuator` `"amplitude"`, `"phase"` or `"frequency"`; `tone` 1 to 4 |

Items past these counts, a ninth demodulator or a third PLL or fast demodulator, are skipped with one line of the
report.

### 7.6 Meters

| Field | Value |
|---|---|
| `interval_s` | The update interval: 0.05, 0.1, 0.2, 0.5 or 1 |
| `peaks` | How the peaks are read (the gear in the Meters page's toolbar): `"samples"`, `"parabola"` (through the samples) or `"oversample"` (four points a frame and a parabola); framework_plan.md, Section 155.11 |
| `harmonics` | `{on, tone, window}`: the harmonic fit on the tone 1 to 4 (1 when absent), `window` `"periods"` or `"hann"` |
| `panels` | The whole list of panels, each `{reading, channel, unit, digits, history, weighting, time}` |
| `trend` | The whole list of the trend's traces, each `{reading, channel, unit, weighting, time}`; the trend's span shown is kept |
| `histogram` | `{bins, lo, hi, window_s}`: bins 16 to 32768, a power of two; the range in full scale; the window in seconds, 0 for none |

In a panel or trace, `reading` is one of `"rms"`, `"ac_rms"`, `"mean"`, `"peak"`, `"pkpk"`, `"max"`, `"min"`,
`"crest"`, `"level"`, `"peak_hold"`, `"peak_freq"`, `"freq"`, `"thd"`, `"thdn"`, `"snr"`, `"thd_fit"`, `"h2_fit"` to
`"h5_fit"`, `"fund_fit"` and `"phase_fit"`; `channel` is the input from 1 (input 1 when absent); `unit` one the
reading offers on the Meters page (`"dBFS"`, `"FS"`, `"dB"`, `"ratio"`, `"Hz"`, `"%"`, `"dBc"`, `"°"`, and with a
calibration `"V"`, `"dBV"`, `"dBu"`, `"Pa"`, `"dB SPL"`); for `"level"`, `weighting` is `"z"`, `"a"` or `"c"` and
`time` `"f"`, `"s"`, `"eq"` or `"fmax"`.

### 7.7 FRA

| Field | Value |
|---|---|
| `method` | `"stepped"` or `"impulse"` |
| `excitation` | Without regard to case: `"log sweep"`, `"linear sweep"`, `"periodic white"`, `"periodic pink"`, `"mls"`, `"periodic speech"` or `"external"` |
| `outputs` | The stimulus's outputs, a list or `"all"`; an empty list for none, the external mode (interfaces.md, Section 13.14) |
| `response`, `reference` | The response input from 1; the reference input from 1, or `null` for a single-channel measurement |
| `normalize`, `filtered` | `true` or `false` |
| `low_hz`, `high_hz`, `points` | The range and the number of frequencies |
| `level_dbfs`, `level` | The stimulus level; `"peak"` or `"rms"` |
| `settle_ms`, `dwell_ms`, `sweep_s`, `order`, `repeats`, `trigger_level`, `timeout_s`, `tail_s`, `align_s` | As the FRA page's fields (`align_s`: Align time (s), framework_plan.md, Section 89) |
| `delay_ms`, `hits`, `tau_w_s` | The external mode's fields (interfaces.md, Section 13.14): the free run's Delay (ms), and the External trigger's Hits averaged and Window time constant (s) |
| `gate` | `{start_ms, end_ms, taper_ms, at_peak}`, `taper_ms` `null` for the automatic taper |
| `refine` | The automatic refinement (framework_plan.md, Section 108.10; interfaces.md, Section 13.7): `{on, threshold_db, finest, k, cap, phase, phase_deg, trend}` |
| `auto_level` | The automatic level (framework_plan.md, Section 143.7; interfaces.md, Section 13.11): `{on, hold, target_dbfs, band_db, ceiling_dbfs, other_ceiling_dbfs, start_dbfs, tries}`, `hold` `"response"` or `"reference"` |
| `fit` | The curve fit's settings (framework_plan.md, Section 111.15; interfaces.md, Section 13.8): `{mode, poles, zeros, test, k, s0, weights, floor, delay_mode, delay, stable}`, `mode` `"max"` or `"fixed"`, `test` `"chi2"` or `"hp"`, `weights` `"snr"`, `"uniform"` or `"relative"`, `delay_mode` `"none"`, `"entered"` or `"fitted"`, `stable` `true` or `false` (framework_plan.md, Section 120) |
| `sti` | The speech transmission index's levels (framework_plan.md, Section 106.10): `measure_s` (1 to 600 s); `speech`: `{source, dba, typed_db}`, `source` `"curve"`, `"measured"` or `"typed"`, `dba` the curve's A-weighted level (20 to 120), `typed_db` seven levels from 125 Hz to 8 kHz in dB SPL, `null` for a band left empty; `noise`: `{source, typed_db, file_channel}`, `source` `"none"`, `"measured"`, `"typed"` or `"file"`, `file_channel` `"1"`, `"2"`, … or `"mix"`. The measured levels and the recording's name are left out: a `file` field is noted and not set, the recording being picked in the Levels dialog |

### 7.8 Sweeps

| Field | Value |
|---|---|
| `stimulus` | `"tone"`, `"smpte"`, `"din"`, `"aes17"` or `"ccif"` |
| `outputs` | A list or `"all"` |
| `response`, `reference` | Inputs from 1; `reference` `null` for none |
| `input` | `"raw"` or `"filtered"` |
| `levels` | `{start_dbfs, stop_dbfs, step_db}` |
| `freqs` | `{mode, start_hz, stop_hz, per_decade}`, `mode` `"one"` or `"range"` |
| `order`, `window` | `"levels_inner"` or `"freqs_inner"`; `"periods"` or `"hann"` |
| `settle_ms`, `dwell_ms`, `harmonics`, `thdn_target_pct` | As the Sweeps page's fields |
| `stops` | `{load_ohm, thdn_db, compression_db, max_vrms, max_w}`, each rule `{on, value}` |
| `refine` | The automatic refinement (framework_plan.md, Section 108.10; interfaces.md, Section 26.3): `{on, threshold_db, finest, k, cap, phase, phase_deg, trend, quantity}`, `quantity` `"auto"`, `"gain"`, `"phase"` or `"thdn"` |
| `auto_level` | The automatic level (framework_plan.md, Section 143.7; interfaces.md, Section 26.3): `{on, hold, target_dbfs, band_db, ceiling_dbfs, other_ceiling_dbfs, start_dbfs, tries}`, `hold` `"response"` or `"reference"` |

### 7.9 Impedance

| Field | Value |
|---|---|
| `mode` | `"series"` or `"shunt"` |
| `u1`, `u2` | The two inputs, from 1 |
| `input_type` | `"mic"`, `"line"`, `"instrument"` or `"custom"` |
| `input_ohm` | The resistance in Ω that `"custom"` stands in with, a number above 0; saved once entered (`impedance_plan.md`, Section 9.2) |
| `outputs` | A list or `"all"` |
| `dbfs`, `r`, `low_hz`, `high_hz`, `points`, `settle_ms`, `dwell_ms`, `std`, `skip`, `interp`, `spot_hz`, `spot_tau` | As the Impedance page's settings (interfaces.md, Section 13.1); `interp` `"linear"` or `"pchip"` |
| `auto_level` | The automatic level (framework_plan.md, Section 143.7; interfaces.md, Section 13.11): `{on, hold, target_dbfs, band_db, ceiling_dbfs, other_ceiling_dbfs, start_dbfs, tries}`, `hold` `"difference"` (the default: the current, $U_1 - U_2$), `"response"` ($U_2$) or `"reference"` ($U_1$) |
| `ts` | `{method, fit_mode, re_ohm, diameter_mm, sd_cm2, added_mass_g, box_volume_l}`: `method` `"free"`, `"mass"` or `"box"`; `fit_mode` `"model"` or `"three_point"` |

### 7.10 Correlation

| Field | Value |
|---|---|
| `nfft` | The record length, a power of two from 1024 to 524 288 |
| `estimator` | `"circular"` or `"linear"` |
| `overlap` | 0 to 0.96875 |
| `average`, `length_by`, `count`, `seconds` | As the spectrum's (Section 7.3), `average` `"none"`, `"linear"` or `"exponential"` |
| `reject_overload` | true or false |
| `remove_mean` | true or false: each record's own mean taken out first; false, the default, takes the records as they are (framework_plan.md, Section 149.6) |
| `offset` | `"none"`, `"delta"` (the offset record) or `"fra"` (the FRA's delay kept) |
| `entries` | A list of `{a, b, invert, phat}`, `a` and `b` `"in<k>"` or `"out<k>"` from 1 (`a` equal to `b`: an autocorrelation) |

A field refused keeps the value in force and is named in the report (interfaces.md, Section 41.3).

## 8. A complete example

The setup of framework_plan.md, Section 82.6, harmonics 1 to 8 of tone 1 on the lock-in, with the E2x2 found by
pattern and the main page's measurements limited to the harmonics read. The device names are the ones Windows gives
the E2x2's first input and output pairs; another interface's names are those of the Settings dialog's lists. Tone 1 plays at 997 Hz, so that no harmonic
of the 50 Hz or 60 Hz mains falls on a harmonic of the tone, and only when "Start the outputs as saved" is ticked.

```json
{
  "format": "soundcard-preset",
  "version": 1,
  "name": "THD on the lock-in, harmonics 2 to 8 of tone 1",
  "note": "Response on input 1. Tone 1 at 997 Hz.",
  "sections": {
    "audio_interface": {
      "input": {"name": "Analog 1/2 (*E2x2)", "mode": "raw"},
      "output": {"name": "Playback 1/2 (*E2x2)", "mode": "shared"}
    },
    "measurements": {"f_lo": 20, "f_hi": 20000, "harmonics": 8},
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

At an input rate of 48 kHz every harmonic lies below half the rate, the highest at $8 \times 997 = 7976$ Hz against
24 kHz, so nothing is skipped. At 16 kHz, demodulators 2 to 8 would ask for 1994 Hz to 7976 Hz against a limit of
8 kHz: all below it, so nothing is skipped either; at 8 kHz, demodulators 5 to 8 (4985 Hz to 7976 Hz) would be
skipped with their reasons, the first four loaded.

## 9. Checking a file

The surest check is to load the file with From a file… and read the report: every item skipped and every field the
program does not know is named there, and nothing is changed by a file that does not parse. The examples of this
document are checked twice: the device names of Table 7 and the rules of Section 2 by `gateway/checks/preset_check.cpp`
(`check_format_document`), and every JSON block of this document, by
`notes/framework/scripts_archive/presets/check_preset_format_examples.py`, for parsing as strict JSON and for holding
only the fields Section 7 lists.

## References

- [R1] T. Bray (ed.), "The JavaScript Object Notation (JSON) Data Interchange Format", RFC 8259, IETF, December 2017.
  https://doi.org/10.17487/RFC8259
- [R2] Y. Guo, yyjson, version 0.13.0, as vendored in `gateway/third_party/yyjson` (MIT licence); the read flag
  `YYJSON_READ_ALLOW_BOM`. https://github.com/ibireme/yyjson
