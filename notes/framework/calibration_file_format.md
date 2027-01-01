# The calibration files: the impedance page's fixture calibration sets and the Calibration page's files

The program keeps two kinds of calibration on disk. The impedance page saves a fixture calibration set: the thru, open,
short and load readings with the settings they were made with. The Calibration page saves a calibration file: the
volts-per-full-scale factors of the outputs and inputs, the microphones' sound-pressure offsets, and each input's
response curve with the equaliser designed from it. Both files leave the program: they are downloaded, kept with a
measurement, carried to another computer and imported there, and either could be written or read by a script. A file
that travels needs a stated format, so that a reader knows what each value means and in which unit, and so that a later
version of the program can change the format without misreading the files already made.

This document states both formats as version 1, exactly as the gateway writes and reads them today; it changes no
behaviour. The sources are the gateway's C++ code, named by file and function: `gateway/src/impedance.cpp` for the sets
and `gateway/src/calibration.cpp` for the Calibration page's files, with `frontend/scm_client/calibration.py` as the
Python reference of the calibration's arithmetic. Section 5 gives the rules that a later version must follow, and
Section 6 a script that checks a file against this document. The document has its own numbering of equations and
tables; a reference to `framework_plan.md`, `impedance_plan.md` or `interfaces.md` names that note's own section or
equation.

## 1. The two files and where they are kept

Both files live in the data folder, the folder that the Record page's folder setting chooses (`record_folder()` in the
gateway), each kind in a subfolder of its own (Table 1). Because the subfolders follow the data folder, changing the
Record page's folder also changes where both pages look: the sets and calibration files of the earlier folder stay on
disk but are no longer listed, until the folder is set back or the files are copied over.

*Table 1. The two calibration files.*

| | Fixture calibration set | Calibration file |
|---|---|---|
| Page | Impedance | Calibration |
| Holds | The thru, open, short and load readings $H = U_2/U_1$ against frequency, with the impedance settings | The factors $K$ of outputs and inputs, the SPL offsets $L_\mathrm{FS}$, each input's response curve and equaliser |
| Folder | `<data folder>/impedance_sets/` | `<data folder>/calibration/` |
| File name | `NAME.json` | `NAME.json`, and `current.txt` naming the file in force |
| Format identifier | `"format": "soundcard-impedance-calibration"` with `"version": 1` | `"format": "scm-calibration-1"`, the version being part of the string |
| Written by | Save on the page; Import of a downloaded set | Save on the page |
| Download | `GET /impedance/sets/NAME.json` (a saved set), `GET /impedance/set/current.json` (the steps now held) | `GET /calibration/file/NAME.json` |
| Upload | Import on the page; the Files page's Upload | The Files page's Upload (`interfaces.md`, Section 8.2) |
| Gateway code | `impedance.cpp`: `set_record`, `set_save`, `apply_set`, `set_load`, `set_import`, `list_sets` | `calibration.cpp`: `serialize_cal_file`, `parse_cal_file_json`, `do_file`, `load_current_file`, `list_cal_files` |

## 2. Rules common to both files

These rules hold for both formats. They come from how the gateway writes the files (Python's `json.dumps` with an
indent of one space, which the C++ gateway reproduces) and from the reader it uses (yyjson 0.13.0 in
`gateway/third_party/yyjson/`).

### 2.1 The text

**Encoding.** A file is JSON text [J1] in UTF-8. The gateway writes ASCII only: every character outside ASCII in a
string is written as a `\uXXXX` escape, and a character above U+FFFF as a surrogate pair of two escapes, as Python's
`json.dumps` does with `ensure_ascii` [J2]. A reader must accept both escaped and plain UTF-8 text, since the format is
JSON and a file edited by hand may hold either. The gateway's reader refuses a file that starts with a byte-order mark,
because the reader flag that would skip one (`YYJSON_READ_ALLOW_BOM`) is not set; a file saved by an editor must
therefore be saved as UTF-8 without a BOM. Comments and trailing commas are refused as well.

**Layout.** Each level of an object or a list is indented by one space, one value to a line. A set is written with
CRLF line ends on Windows and LF elsewhere, as Python's `Path.write_text` writes text (`kFileNewline` in
`impedance.cpp`); the download of the steps now held, `/impedance/set/current.json`, always uses LF. A calibration file
uses LF on every system. Neither file ends with a line end after its closing brace. The layout carries no meaning: a
reader must accept any JSON whitespace.

**Key order.** The gateway writes the keys in the order of the tables below. The order carries no meaning either, and a
reader must not depend on it.

### 2.2 Numbers, null and the values that are not finite

**Integers and reals.** Integers (a channel, a version, a run number, a mask) are written without a decimal point.
Reals are written with a decimal point or an exponent, in the shortest form that reads back to the same double, as
Python's `repr` of a float writes them (for example `1000.0` and `0.973653267380196`). The Calibration page's
reader takes a channel only from an integer written without a decimal point: `1.0` is read as channel 0 (yyjson's
`yyjson_get_int` returns 0 for a real). Every other number may be written either way.

**null.** null means that a value is absent: a factor not measured, a step not measured, a curve not set, no boost
limit. The gateway writes null for a value it does not have, never an empty string or 0.

**NaN and Infinity.** Strict JSON has no token for a value that is not finite [J1, Section 6]. Both readers accept the
tokens `NaN`, `Infinity` and `-Infinity`, which Python's `json` module writes and reads by default [J2]
(`YYJSON_READ_ALLOW_INF_AND_NAN`), and read them as such. The writers avoid them: in a set, a value that is not finite
inside a list is written as null (`jlist`), and the set's other numbers are finite by construction; in a calibration
file, every value written through `jset_num_or_null` (the factors, the offsets, the boost limit, `max_error_db`, `fs`)
becomes null when it is not finite. The token can still appear in a calibration file in two places that are written as
plain reals: a curve point or an equaliser coefficient that is not finite, and a volume level `db` that was read as
absent from an earlier file. A file written by the gateway's earlier Python version may hold `Infinity` as an
equaliser's `max_error_db`. The impedance page's Import reads the file in the browser with `JSON.parse`, which refuses
these tokens, so a set that holds one cannot be imported through the page, though it loads from the sets' folder.

### 2.3 Names

A set's name and a calibration file's name are the file name without `.json`. Both pages allow the same names
(`set_path` in `impedance.cpp`, `valid_cal_name` in `calibration.cpp`): 1 to 60 characters, each an ASCII letter or
digit, a space, a dot, a dash or an underscore, with neither the first nor the last character a space or a dot. The set
rule also lets one final newline through, a remnant of the Python code's regular expression, which the page never sends.
On Windows, names that differ only in case name the same file.

### 2.4 Units and numbering

Frequencies are in Hz. Levels in dBFS are relative to a full-scale sine, so that a sine of peak $a$ in full-scale units
(FS) reads $20\log_{10} a$ dBFS. Input and output channels are numbered from 0 in the files (input 1 is channel 0),
while the pages number them from 1. A mask of outputs has bit $c$ set for output $c + 1$. Times are either seconds since
1970-01-01 00:00 UTC from the system clock (the set's `saved_at` and `measured_at`), or the local time as text
`YYYY-MM-DD HH:MM:SS` (the calibration file's `created` and `date`), which carries no time zone.

## 3. The impedance page's fixture calibration set

A fixture calibration set lets one calibration of a fixture serve many measurements, on this computer or another:
the impedance page corrects each sweep of a device with the thru, open, short and load readings held in the gateway
(`impedance_plan.md`, Sections 5.4 to 5.7 and 8.2), and a set is those readings saved under a name. The gateway holds
the working steps in memory until a set is saved; they are lost when the gateway stops (`impedance_plan.md`,
item 10.6).

### 3.1 How a set is saved, listed, loaded and moved

**Save** writes the steps now held and the page's settings to `impedance_sets/NAME.json`, replacing a file of that name
(`set_save`). It needs at least one measured step. **List** shows every `.json` file of the folder whose `format` is
the set's (`list_sets`), with the file's name, its `comment`, its `saved_at`, its `cfg.mode` and the steps it holds; a
file of another format or one that is not JSON is passed over without a message. **Load** applies the file's settings
and steps (Section 3.5). **Delete** removes the file.

**Export and import.** The page's Export downloads a saved set as it is on disk, from `GET /impedance/sets/NAME.json`,
under the download name `impedance-set-NAME.json`. Its Export current downloads the steps now held in the gateway, from
`GET /impedance/set/current.json`, as Save would write them, with the name of the set loaded last or `unsaved`. The
page's Import reads a file in the browser and sends it to the gateway (the message `set_import` of `interfaces.md`,
Section 4), which writes it into the sets' folder (Section 3.5). The Files page lists the sets too, with the same
download and Delete, and its Upload writes a set into the folder under the file's own name when the format is the
set's and its `version` one Load reads (`interfaces.md`, Section 8.2; `framework_plan.md`, Section 97).

### 3.2 The top-level fields

*Table 2. A set's top-level fields, in the order the gateway writes them.*

| Key | Type | Meaning | Read by |
|---|---|---|---|
| `format` | string | `"soundcard-impedance-calibration"` | Load, Import and List: required |
| `version` | integer | `1` | Load: a file above 1 is refused; a missing or non-numeric version reads as 0 and is accepted |
| `name` | string | The name the set was saved under | Import, as the name when the page gives none; otherwise no one |
| `comment` | string | The user's comment, for example the source of the load standard's value | List and Load (shown on the page) |
| `saved_at` | real | When it was saved, seconds since 1970 (UTC) | List (the page shows its age) |
| `settings` | object | The settings in force when it was saved (Table 4) | No one: a record for the reader |
| `cfg` | object | The page's settings that Load applies (Table 3) | Load |
| `steps` | object | The four steps (Table 5) | Load and List |

### 3.3 The settings: `cfg` and `settings`

`cfg` holds the page's settings, which Load applies as if the user had entered them (`settings_apply`). Two of its
entries describe electrical elements, the reference resistor `r` and the load standard `std`. Each is a resistance with
an optional parallel capacitance or series inductance, so that its impedance at the angular frequency $\omega = 2\pi f$
is (`impedance_plan.md`, Eq. 30)

$$
Z = R \quad (\texttt{extra} = \texttt{none}), \qquad
Z = \frac{R}{1 + j\omega R C_p} \quad (\texttt{c}), \qquad
Z = R + j\omega L_s \quad (\texttt{l}), \tag{1}
$$

with $R$ = `ohm` in Ω, $C_p$ = `c_pf` in pF and $L_s$ = `l_nh` in nH. The entry not selected by `extra` is kept but not
used. In the example of Section 3.6, the load standard is $R = 1000$ Ω with $C_p = 0.5$ pF, so at 20 kHz
$\omega R C_p = 2\pi \times 20\,000 \times 1000 \times 0.5\times10^{-12} = 6.3\times10^{-5}$ rad, a phase of
$-63$ µrad.

*Table 3. The fields of `cfg`. "Clamped" means that Load raises a value below the bound to the bound; a value of the
wrong kind leaves the page's present setting unchanged.*

| Key | Type and unit | Meaning | What Load accepts |
|---|---|---|---|
| `mode` | string | `series` (the reference resistor first, the device to ground) or `shunt` | `series` or `shunt`; else unchanged |
| `u1`, `u2` | integer | The inputs read as $U_1$ and $U_2$, from 0 | A number, cut toward zero |
| `input_type` | string | $U_2$'s input type, whose nominal input impedance the correction uses: `mic` (3 kΩ), `line` (60 kΩ), `instrument` (1 MΩ) (`kImpInputOhm`), or `custom`, the resistance `input_ohm` (`impedance_plan.md`, Section 9.2) | One of the four; else unchanged |
| `input_ohm` | real, Ω | The real resistance `custom` stands in with; written once a value has been entered, absent before | A number above 0; else unchanged. Custom chosen with none entered starts at the resistance of the type before it |
| `outputs` | integer | Mask of the outputs that play the stimulus | A mask with at least one of its low 32 bits set; else unchanged |
| `dbfs` | real, dBFS | The stimulus's peak level | Clamped to at most 0 |
| `low_hz`, `high_hz` | real, Hz | The sweep's limits | Clamped to at least 0 |
| `points` | integer | The sweep's number of frequencies | At least 2 |
| `settle_ms`, `dwell_ms` | real, ms | Each frequency's settling time and measuring time | At least 5 and at least 0 |
| `r` | object | The reference resistor, Eq. (1): `ohm`, `extra`, `c_pf`, `l_nh` | `ohm` at least $10^{-3}$, `c_pf` and `l_nh` at least 0, `extra` one of `none`, `c`, `l` |
| `std` | object | The load standard $Z_\mathrm{std}$, Eq. (1), as `r` | As `r` |
| `skip` | object | `thru`, `open`, `short`, `load`: true for a step left out of the correction | Each key's truth value |
| `interp` | string | How a step is interpolated onto the device's frequencies: `linear` or `pchip`, in $\ln f$, real and imaginary parts apart | `linear` or `pchip`; else unchanged |
| `auto_level` | object | The automatic level of each sweep (framework_plan.md, Section 143.7; interfaces.md, Section 13.11): `on`, `hold` (`difference`, `response` or `reference`), `target_dbfs`, `band_db`, `ceiling_dbfs`, `other_ceiling_dbfs`, `start_dbfs`, `tries`; absent in a set saved before the automatic level | Each field given over the page's present one, all taken together only when valid (the ranges of interfaces.md, Section 13.11, while `on` is true); else unchanged |

Load also applies `spot_hz` and `spot_tau`, the spot measurement's frequency and time constant, when a `cfg` holds
them, although Save does not write them. Numbers in `cfg` may also be given as booleans (1 or 0) or as numeric text,
as the gateway's `vnum` reads them; values that are not finite leave the setting unchanged. Load checks no relation
between values, for example that `low_hz` lies below `high_hz` or that `u1` and `u2` exist on the interface.

`settings` describes the measurement conditions, the object that the gateway also attaches to each step
(`settings_now`). The top-level copy describes the conditions when the set was saved; the copy in each step describes
the conditions of that step's sweep, and only the step's copy is used (Section 3.4).

*Table 4. The fields of a `settings` object.*

| Key | Type | Meaning |
|---|---|---|
| `mode`, `u1`, `u2`, `input_type`, `outputs`, `dbfs`, `r` | as in Table 3 | The page's settings at the time |
| `input_ohm` | as in Table 3 | Only while `input_type` is `custom`: the resistance it stood in with |
| `sample_rate` | integer, Hz, or null | The stream's sample rate; null with no engine running |
| `input_device`, `output_device` | string or null | The capture and playback devices' names; null with no engine running |

### 3.4 The steps

`steps` holds one entry for each of the four calibration steps, under the keys `thru`, `open`, `short` and `load`.
Each entry is null when the step has not been measured, or an object with the step's sweep. Each sweep is the ratio
that the frequency-response measurement (FRA) reads, input $U_2$ against input $U_1$ as the reference
(`impedance_plan.md`, Section 1),

$$
H = \frac{U_2}{U_1} , \tag{2}
$$

as a complex number at each frequency, before any correction by the set (in `impedance_plan.md`, Eq. 6, this is the
measured $H_m$, which the thru then divides). The FRA divides its results by the Calibration page's equalisers when that
page's compensation is on (`framework_plan.md`, Section 29.4; `cal_fra_correct`), so a step holds the ratio with
$U_1$'s and $U_2$'s equalisers divided out when the compensation was on and without when it was off. The correction
divides by the thru, so a common factor cancels as long as the thru is used and the steps and the device are measured
in the same state, but a step's `settings` do not record that state (Section 5.4).

*Table 5. The fields of a measured step.*

| Key | Type | Meaning |
|---|---|---|
| `f` | list of reals, Hz | The sweep's frequencies, from `low_hz` to `high_hz` as the FRA measured them |
| `re`, `im` | lists of reals | The real and imaginary parts of $H$ (Eq. 2) at each frequency, dimensionless; null where the FRA gave no value |
| `coherence` | list of reals | The FRA's coherence at each frequency, 0 to 1; null where it gave none |
| `measured_at` | real | When the step was measured, seconds since 1970 (UTC); the page shows its age |
| `settings` | object | The conditions of this step's sweep (Table 4); Load compares them with the present ones |
| `run` | integer | The FRA's run number that measured it |

`f`, `re` and `im` must have the same length; `coherence` is written with that length too. After Load, the page marks
each setting of a step that differs from the present one (`differs`): for the thru, the sample rate, the input device,
`u1`, `u2` and `input_type` (the type alone: Custom's `input_ohm` is not compared), which belong to the interface; for open, short and load also `mode` and `r`, which belong
to the fixture (`impedance_plan.md`, Section 5.7). A marked step is still used; the marking only warns.

Before the correction, each step is interpolated onto the device's frequencies in $\ln f$, its real and imaginary parts
apart, linearly or by PCHIP as `cfg.interp` says (`imp_interpolate` in `impedance_calc.cpp`). Points whose frequency is
not above 0 or whose value is not finite are dropped, the rest sorted by frequency; at a device frequency outside the
step's range the value is held at the end value and the result is marked as outside the calibrated range. A step's
frequencies therefore need not match the device's sweep.

### 3.5 How the gateway reads a set

**Load** (`apply_set`, `set_load`) reads the file `impedance_sets/NAME.json` and:

1. Refuses a file that is not JSON, whose root is not an object, whose `format` is not
   `soundcard-impedance-calibration`, or whose `version`, read as a number and cut toward zero, is above 1, with the
   message that it is "not a fixture calibration set of this program". A missing version reads as 0 and is accepted.
2. Applies `cfg` as Table 3 says; a missing `cfg` leaves every setting as it was.
3. Reads the steps in the order thru, open, short, load. With Keep the present thru ticked, the thru is skipped and the present thru
   stays. A step that is missing, null, false, 0, an empty string, an empty object or an empty list is cleared. Otherwise `f`, `re` and
   `im` are read as lists of numbers (`float_list`): null reads as NaN, true and false as 1 and 0, and a string as a
   number when the whole string is one, as C's `strtod` reads it (`"20"` and `" 20"` but not `"20 "`). A missing list,
   one that is not a list, or an element that is anything else stops the load with a message. `coherence` is read the
   same way when present and not empty, else taken as NaN at every frequency, and its length is not compared. Lists of
   unequal length stop the load with "the STEP reading is incomplete".
4. Keeps a step's `measured_at` and `run` as they are in the file, whatever their type, and its `settings` when they
   are an object, else `{}`, so that every setting of that step shows as differing.

A load that stops leaves the settings applied and the steps read before the failing one replaced, as the Python code
did; the steps after it keep their earlier values. The page shows the reason.

**Import** (`set_import`) checks only that the data is a JSON object whose `format` is the set's. It does not check
the version, the settings or the steps, so a file that Load would refuse is still written into the folder and listed.
The name is the downloaded file's name with `.json` and a leading `impedance-set-` removed, every character outside
the allowed ones replaced by `_` and the result cut to 60 characters (`impedance.js`); when that is empty, the file's
`name` field; when that is empty too, `imported`. A name already taken gets `-2`, `-3` and so on, and a name the rule
of Section 2.3 refuses stops the import. The gateway writes the whole object as it came, with every key it does not
know, and with `name` set to the name chosen.

**Save** (`set_record`) writes only the fields of Tables 2 to 5. A key that the gateway does not know is therefore lost
when a set is loaded and saved again, except inside a step's `settings`, `measured_at` and `run`, which are written back
as they were read.

### 3.6 An example

The file `research_records/calibration_format/example_impedance_set.json` is a set in the form the gateway saves, with LF line ends, made by
`scripts_archive/calibration_format/make_examples.py` from the gateway check's reference data
(`gateway/checks/data/impedance_service.json`), where a simulated fixture in the series mode was measured with no
engine running; that is why the sample rate and the devices are null. It keeps 3 of the 21 frequencies. Below it is
shown with each list on one line and with the `settings` of open, short and load, which equal the thru's, left out
as `…`.

```json
{
 "format": "soundcard-impedance-calibration",
 "version": 1,
 "name": "example",
 "comment": "shortened from gateway/checks/data/impedance_service.json (a simulated fixture, no engine): 3 of 21 frequencies",
 "saved_at": 1765400000.25,
 "settings": {
  "mode": "series", "u1": 0, "u2": 1, "input_type": "line",
  "r": {"ohm": 10.885158123053959, "extra": "c", "c_pf": 0.14003425645426307, "l_nh": 0.0},
  "outputs": 1, "dbfs": -20.0, "sample_rate": null, "input_device": null, "output_device": null
 },
 "cfg": {
  "mode": "series", "u1": 0, "u2": 1, "input_type": "line", "outputs": 1, "dbfs": -20.0,
  "low_hz": 20.0, "high_hz": 20000.0, "points": 21, "settle_ms": 70.0, "dwell_ms": 240.0,
  "r": {"ohm": 10.885158123053959, "extra": "c", "c_pf": 0.14003425645426307, "l_nh": 0.0},
  "std": {"ohm": 1000.0, "extra": "c", "c_pf": 0.5, "l_nh": 0.0},
  "skip": {"thru": false, "open": false, "short": false, "load": false},
  "interp": "linear",
  "auto_level": {"on": false, "hold": "difference", "target_dbfs": -1.0, "band_db": 2.0, "ceiling_dbfs": -0.5,
                 "other_ceiling_dbfs": -0.5, "start_dbfs": -15.5, "tries": 4}
 },
 "steps": {
  "thru": {
   "f": [20.0, 632.4555320336759, 20000.0],
   "re": [0.973653267380196, 0.973653267380196, 0.973653267380196],
   "im": [0.01790282509349724, 0.01790282509349724, 0.01790282509349724],
   "coherence": [0.999, 0.999, 0.999],
   "measured_at": 1765400000.25,
   "settings": {
    "mode": "series", "u1": 0, "u2": 1, "input_type": "line",
    "r": {"ohm": 10.885158123053959, "extra": "c", "c_pf": 0.14003425645426307, "l_nh": 0.0},
    "outputs": 1, "dbfs": -20.0, "sample_rate": null, "input_device": null, "output_device": null
   },
   "run": 1
  },
  "open": {
   "f": [20.0, 632.4555320336759, 20000.0],
   "re": [0.9732885162270881, 0.9732887310226995, 0.9732953879578614],
   "im": [0.01789573604224072, 0.01788404745501547, 0.017514419431905633],
   "coherence": [0.999, 0.999, 0.999],
   "measured_at": 1765400000.25,
   "settings": …,
   "run": 2
  },
  "short": {
   "f": [20.0, 632.4555320336759, 20000.0],
   "re": [0.011768012576453995, 0.011767170177911446, 0.011742846261179682],
   "im": [0.00021669926870698602, 0.0002626404811146738, 0.0017154688634330344],
   "coherence": [0.999, 0.999, 0.999],
   "measured_at": 1765400000.25,
   "settings": …,
   "run": 3
  },
  "load": {
   "f": [20.0, 632.4555320336759, 20000.0],
   "re": [0.9628007293658238, 0.9628009399721204, 0.9628074683015588],
   "im": [0.017702888827680518, 0.017691428280518343, 0.017329011586656836],
   "coherence": [0.999, 0.999, 0.999],
   "measured_at": 1765400000.25,
   "settings": …,
   "run": 4
  }
 }
}
```

The readings behave as a series fixture should. In the series mode a step's ratio, divided by the thru's, gives an
impedance before the fixture's other elements are corrected (`impedance_plan.md`, Eqs. 1 and 6):

$$
Z_\mathrm{raw} = R\,\frac{h}{1 - h}, \qquad h = \frac{H}{H_\mathrm{thru}} . \tag{3}
$$

With $R = 10.885$ Ω from `cfg.r`, the values at 20 Hz are as follows. The short has $|h| = 0.012086$, so
$Z_\mathrm{raw} = 0.133$ Ω, the resistance left in the leads. The open has $|h| = 0.999625$, so
$Z_\mathrm{raw} = 29\,045 - 30j$ Ω, the impedance the fixture leaves across input 2 with nothing connected. The load
has $|h| = 0.988854$, so $Z_\mathrm{raw} = 965.7 - 0.03j$ Ω, close to the 1000 Ω standard in parallel with that open,
$1000 \times 29\,045/(1000 + 29\,045) = 966.7$ Ω. The full correction (`impedance_plan.md`, Eq. 5) removes these
elements: it maps the short to 0, the open to no load and the load to $Z_\mathrm{std}$ of Eq. (1).

## 4. The Calibration page's file

A calibration file holds one state of the interface: its factors in volts per full scale, its microphones' offsets in
dB SPL and its response curves, together with the devices, the volume settings and the instruments it was made with
(`framework_plan.md`, Section 29; `interfaces.md`, Section 22.3). The gateway applies the file in force to every page:
the factors turn readings into volts and dB SPL, and the equalisers compensate the inputs when the compensation is on.

### 4.1 Where the files are kept and how they move

The files are `calibration/NAME.json` in the data folder. The file `calibration/current.txt` holds the name of the file
in force, written by Save and by Load and removed by No calibration. At start the gateway reads that name, trims white
space from both ends, and loads the file (`load_current_file`); when `current.txt` is missing, names no valid file, or
names a file that is missing or does not read, the gateway starts with a new, empty calibration without a message. The
page lists the folder's `.json` files whose `format` is `scm-calibration-1` (`list_cal_files`), by file name.

The page offers New, Save, Load, Delete and No calibration (the `file` operation of `interfaces.md`, Section 22.4). Save
writes the calibration in force under the name given or, when none is given, under its `name` field (read on Load,
normally the file's own name), and records that name in `current.txt`. New puts an empty calibration in force and leaves
`current.txt`, so that the next start loads the file last saved or loaded; No calibration removes `current.txt` first
and then puts an empty calibration in force, so that the next start begins with none too (`framework_plan.md`, Section
29.10).
`GET /calibration/file/NAME.json` downloads a file as it is on disk. A file made elsewhere comes in through the Files
page's Upload, which writes a `.json` file whose `format` is `scm-calibration-1` into this folder when its name is
one the page takes and it reads as Load reads it (`interfaces.md`, Section 8.2; `framework_plan.md`, Section 97), or
is copied into the folder by hand; Load then puts it in force. The Files page also lists the files, with the same
download and Delete. Each part of the calibration also downloads as CSV from
`GET /calibration/PART.csv`, where PART is `outputs`, `inputs` (the factors), `spl` (the offsets) or `curve-N` (input
channel N's curve, N from 0), in the columns of `framework_plan.md`, Table 54; the CSV files are the parts' own
exchange format and are not described further here.

### 4.2 The top-level fields

*Table 6. A calibration file's top-level fields, in the order the gateway writes them. "Default" is what the reader
takes when the key is missing or holds a value of another type.*

| Key | Type | Meaning | Default |
|---|---|---|---|
| `format` | string | `"scm-calibration-1"` | Required: any other value is refused |
| `name` | string | The name the file was saved under | `""` |
| `note` | string | The user's note, at most 2000 bytes of UTF-8 | `""` |
| `created` | string | When New made the calibration, local time `YYYY-MM-DD HH:MM:SS` | The time of reading |
| `f_cal_hz` | real, Hz | The calibration frequency at which the factors and offsets were measured and the curves are normalised | 1000 |
| `devices` | object | `input` and `output`, each `{"id": string, "name": string, "rate": integer Hz}`, the devices at the latest reading; a side is absent when no device was known | `{}` |
| `volume` | object | `input` and `output`, each `{"db": real dB, "mute": boolean}`, the system's volume setting at the latest reading, `db` to three decimals; a side is absent when the system gave none | `{}` |
| `instruments` | string | The reference instruments, free text, at most 2000 bytes of UTF-8 | `""` |
| `compensation` | object | `{"on": boolean, "tolerance_db": real dB, "mode": string, "phase_tolerance_deg": real deg, "phase_ref": string, "phase_ref_channel": int}`: whether the equalisers compensate the inputs, whether gain, gain+phase or phase-only all-pass correction is used, the error tolerances and phase reference (`"linear"`, `"match"`, or `"linear_match"`) | `on` false, `tolerance_db` 0.1, `mode` `"gain"`, `phase_tolerance_deg` 1.0, `phase_ref` `"linear"`, `phase_ref_channel` 0 |
| `outputs` | list | One entry per output channel with a factor (Table 7) | Required: must be a list |
| `inputs` | list | One entry per input channel with a factor, an offset or a curve (Table 7) | Required: must be a list |

The gateway keeps one entry per channel and inserts a new entry in channel order; a loaded file keeps its own order.

### 4.3 The factors and offsets of the channels

A factor $K$ in V/FS states what voltage a sample stands for: a sample $s$ is $K s$ volts, and an rms reading
$x_\mathrm{rms}$ in FS is $K x_\mathrm{rms}$ volts rms (`framework_plan.md`, Eq. 75),

$$
v = K s, \qquad V_\mathrm{rms} = K x_\mathrm{rms} . \tag{4}
$$

An output's factor comes from a true-rms multimeter's reading $V_\mathrm{DMM}$ of a sine played at peak $a$ FS, and an
input's from the same meter's reading of a signal that the input reads as $x_\mathrm{rms}$ FS (`framework_plan.md`,
Eq. 77):

$$
K_\mathrm{out} = \frac{\sqrt{2}\, V_\mathrm{DMM}}{a} , \tag{5}
$$

$$
K_\mathrm{in} = \frac{V_\mathrm{DMM}}{x_\mathrm{rms}} . \tag{6}
$$

In the example of Section 4.6, output 1 reads $V_\mathrm{DMM} = 0.35$ V at $a = 0.5$ FS, so
$K_\mathrm{out} = \sqrt{2} \times 0.35/0.5 = 0.98995$ V/FS, and input 1 reads $x_\mathrm{rms} = 0.24$ FS with the
meter at 0.35 V, so $K_\mathrm{in} = 0.35/0.24 = 1.45833$ V/FS.

A microphone channel also has an offset $L_\mathrm{FS}$, the sound pressure level of a full-scale sine on that channel,
so that $L_\mathrm{SPL} = L_\mathrm{dBFS} + L_\mathrm{FS}$. It comes from an acoustic calibrator of level
$L_\mathrm{cal}$ that the channel reads as $L_\mathrm{dBFS,cal}$, or from the microphone's sensitivity $S$ in V/Pa and
the input's factor $K$, with $p_0 = 20$ µPa (`framework_plan.md`, Eq. 79):

$$
L_\mathrm{FS} = L_\mathrm{cal} - L_\mathrm{dBFS,cal} , \tag{7}
$$

$$
L_\mathrm{FS} = 20 \log_{10} \frac{K/\sqrt{2}}{S\, p_0} . \tag{8}
$$

In the example, input 2 has $K = 1.25$ V/FS and $S = 12.5$ mV/Pa, so
$L_\mathrm{FS} = 20 \log_{10}\big((1.25/\sqrt{2})/(0.0125 \times 20\times10^{-6})\big)
= 20 \log_{10}(0.88388/2.5\times10^{-7}) = 20 \log_{10}(3.5355\times10^{6}) = 130.97$ dB SPL.
A third way is a microphone file's line "Sensitivity $x$ dBFS", the reading at 94 dB SPL, which sets, when the curve is applied (`do_action` in `calibration.cpp`),

$$
L_\mathrm{FS} = 93.98 - x \tag{9}
$$

93.98 dB being $20\log_{10}(1\ \mathrm{Pa}/20\ \mu\mathrm{Pa})$; a file
"Sensitivity $-12.34$ dBFS" gives $L_\mathrm{FS} = 106.32$ dB SPL. The file holds the offset in force, `fs_spl_db`, which a reader
takes as it is. The inputs it came from are kept less strictly: Eq. (7) sets `l_cal_db`, Eq. (8) sets `s_v_per_pa` and
Eq. (9) the curve's `sensitivity_dbfs`, and none of them clears the others, so after a change of method the file can
hold inputs of an earlier offset; the level read in the calibrator is not kept at all.

*Table 7. The fields of an entry in `outputs` and in `inputs`. Every number is null when it has not been measured or
entered.*

| Key | In | Type and unit | Meaning |
|---|---|---|---|
| `channel` | both | integer from 0 | The output or input channel; must be written without a decimal point |
| `k_v_per_fs` | both | real, V/FS | The factor $K$ of Eqs. (4) to (6) |
| `v_dmm` | both | real, V rms | The multimeter's reading that gave $K$ |
| `a_fs` | outputs | real, FS | The sine's peak as the engine played it, $a$ in Eq. (5) |
| `x_rms_fs` | inputs | real, FS | The input's rms reading, $x_\mathrm{rms}$ in Eq. (6) |
| `fs_spl_db` | inputs | real, dB SPL | The offset $L_\mathrm{FS}$ of Eqs. (7) to (9) |
| `l_cal_db` | inputs | real, dB SPL | The calibrator's level $L_\mathrm{cal}$ of the latest offset by Eq. (7) |
| `s_v_per_pa` | inputs | real, V/Pa | The microphone's sensitivity $S$ of the latest offset by Eq. (8) |
| `date` | both | string or null | When the factor or the offset was last measured or imported, local time `YYYY-MM-DD HH:MM:SS`; a value imported from CSV carries the CSV's own date text when it has one |
| `curve` | inputs | object or null | The input's response curve and equaliser (Table 8) |

`k_v_per_fs` is the factor in force. A factor imported from CSV replaces `k_v_per_fs` and `date` and leaves `v_dmm`,
`a_fs` and `x_rms_fs` as they were, so those may belong to an earlier reading and need not agree with $K$ by Eq. (5) or
(6); a reader must not compute $K$ again from them. The reader takes a number only from a JSON number; a number given
as text reads as absent.

### 4.4 The response curve and its equaliser

Each input has at most one curve $C(f)$, the response to be removed: the interface's own, from a loopback FRA, from a
CSV file, or a microphone's from its correction file (`framework_plan.md`, Section 29.4). The points are the gain
$G(f) = 20\log_{10}|C(f)|$ in dB at each frequency, and the compensation divides the signal by the curve normalised at
the calibration frequency, $C_n(f) = C(f)/|C(f_\mathrm{cal})|$ (`framework_plan.md`, Eq. 80), so that the factors and
offsets measured at $f_\mathrm{cal}$ stay valid. The equaliser's target in dB is therefore

$$
T(f) = -\big[\,G(f) - G(f_\mathrm{cal})\,\big] = -20\log_{10}|C_n(f)| , \tag{10}
$$

with $G$ interpolated linearly in $\log f$ between the points and held at the end values outside them
(`curve_db_at` in `calibration.py`). Outside the curve's range, the range rule `taper` brings $T$ to 0 dB over a third
of an octave with a raised cosine, and `hold` keeps the edge value; a boost limit, when set, caps $T$ at that many dB
(`target_db`).

The equaliser realises $T$ as a cascade of second-order sections, a low shelf, a high shelf, peaking sections, and optional causal all-pass phase sections (1st-order `allpass1` $(a + z^{-1})/(1 + a z^{-1})$ and 2nd-order `allpass` in Schur lattice or Audio EQ Cookbook `APF` $Q$-form [J4]), at most 16 because the engine's input filter holds 16 (`design_equaliser`, `MAX_SECTIONS`). Each row
of `sos` holds one section's coefficients in SciPy's order [J3], $[b_0, b_1, b_2, a_0, a_1, a_2]$ with $a_0 = 1$, so
that at the sample rate $f_s$ = `fs` the equaliser's response is

$$
H_\mathrm{eq}(f) = \prod_{k=1}^{n} \frac{b_{0k} + b_{1k} z^{-1} + b_{2k} z^{-2}}{a_{0k} + a_{1k} z^{-1} + a_{2k} z^{-2}},
\qquad z = e^{\,j 2\pi f/f_s} . \tag{11}
$$

The coefficients hold only at the rate they were designed for: on Load, an equaliser whose `fs` differs from the
stream's present rate by more than 0.5 Hz is designed again from the points (`do_file`), and a change of rate later
does the same.

*Table 8. The fields of a curve.*

| Key | Type and unit | Meaning | Default when missing |
|---|---|---|---|
| `source` | string | `loopback` (the latest FRA result), `csv` (a file of the interface's curve) or `mic` (a microphone's correction file) | `csv` |
| `file` | string | Where the curve came from: the file's name, at most 120 bytes of UTF-8, or `FRA run N` for a loopback | `""` |
| `points` | list | `[f, dB]` or `[f, dB, deg]`: frequency in Hz, gain $G$ in dB, optional phase in degrees; at least two, frequencies rising and above 0 | Empty |
| `range_rule` | string | `taper` or `hold`, as above | `taper` |
| `boost_limit_db` | real, dB, or null | The largest boost the equaliser may give; null for none; the page sets only values above 0 | None |
| `sensitivity_dbfs` | real or null | The microphone file's "Sensitivity $x$ dBFS" line, which set the offset by Eq. (9) | Written only for `csv` and `mic` curves, null when the file had none |
| `sens_factor_db` | real or null | A USB microphone file's "Sens Factor $=x$ dB" line, kept but not used, since it holds only at that microphone's own input volume | As `sensitivity_dbfs` |
| `sos` | list | The equaliser's sections, rows of six reals in the order of Eq. (11); absent when none was designed | None: the equaliser is designed at the next Load |
| `max_error_db` | real, dB, or null | The largest difference between the realised response and $T$ within the curve's range | Written with `sos` |
| `fs` | real, Hz | The sample rate the sections were designed at | Written with `sos`; missing: designed again on Load |
| `mag_sections` | integer or null | Number of minimum-phase magnitude EQ sections at the start of `sos` | Written when designed |
| `ap_sections` | integer or null | Number of causal all-pass phase sections following magnitude EQ in `sos` | 0 when none |
| `max_phase_deg` | real, deg, or null | Maximum in-band residual phase error when phase compensation was designed | Absent in `gain` mode |
| `rms_phase_deg` | real, deg, or null | RMS in-band residual phase error when phase compensation was designed | Absent in `gain` mode |
| `added_delay_samples` | real or null | Delay target in samples, which can include delay already present in the measurement | 0 |

The gain fit uses logarithmic frequency interpolation. For phase, unwrap by the shortest angular step and
interpolate in Hz. In `gain` mode the equaliser fits gain only. The `gain_phase` mode follows the gain fit with
all-pass sections, and `phase` uses all-pass sections alone. An empty `sos` with phase fit metrics and a
matching sample rate in `phase` mode represents a valid identity correction.

A two-channel FRA import stores two ordinary loopback curves. The selected input holds its response relative
to the other input. The other curve is labelled “FRA unity reference for input N” and has two points of zero
gain in dB and zero phase at the measured band edges. Either curve can have all-pass sections after matching.

### 4.5 How the gateway reads a calibration file

The reader (`parse_cal_file_json`) is lenient: it refuses a file only when it is not JSON (or starts with a BOM, Section
2.1), when its root is not an object with `format` equal to `scm-calibration-1`, or when `outputs` or `inputs` is
missing or not a list. Everything else is optional and read as follows.

- A string field that is missing or not a string takes the default of Table 6 or 8. A number field that is missing,
  null, not a JSON number or `NaN` reads as absent and is written back as null; `Infinity` is read as such and also
  written back as null. `f_cal_hz` and `tolerance_db` take 1000 and 0.1 instead of any value that is not finite. `compensation.on` and `volume.*.mute` are true only when they are the literal `true`.
- An entry of `outputs` or `inputs` that is not an object is skipped. A `channel` that is missing, text or a real reads
  as 0. When two entries name the same channel, the page's lookups take the first, while the equaliser restored on Load
  takes the last; the gateway never writes two.
- In `points`, an element that is not a list of at least two values is skipped, and a value in a kept point that is not
  a number reads as 0. In `sos`, a row that is not a list of at least six values is skipped, and a value that is not a
  number reads as 0. An empty `sos` counts as none except for a phase-only identity fit with numeric `max_phase_deg`.
  `max_error_db` and `fs` are read only together with `sos`, and
  `sensitivity_dbfs` and `sens_factor_db` are written again whenever either key was present.
- `devices.*.rate` is read only from an integer; a real reads as 0.
- The reader keeps every key it does not know, at the top level, in `compensation`, in each output and input entry and
  in a curve, and Save writes those keys back after the known ones (`unknown_keys`, `append_extra`). Keys it does not
  know inside `devices` and `volume`, sides other than `input` and `output`, and values after the third of a point or
  the sixth of a section are lost on Save.

Load fits any missing or stale equalisers at the current stream rate before switching the active file. A failed
fit leaves the previous calibration and `current.txt` in place.

The reader checks no relation between the values: that $K$ agrees with `v_dmm` and `a_fs` by Eq. (5), that the
frequencies rise, that a section's $a_0$ is 1, or that the equaliser is stable. A file written by hand must keep these
itself; the checker of Section 6 tests the ones that can be tested.

### 4.6 An example

The file `research_records/calibration_format/example_calibration.json` was made with the Python reference
(`scm_client.calibration`: `new_file`, `k_output`, `k_input`, `fs_spl_from_sensitivity`, `read_curve`,
`design_equaliser`) by `scripts_archive/calibration_format/make_examples.py`. The readings are made up, chosen to show
each kind of entry: output 1 measured with a multimeter (Eq. 5), input 1 likewise (Eq. 6), and input 2 a microphone
channel with a factor entered by hand, an offset from the microphone's sensitivity (Eq. 8) and a correction curve of six
points with its equaliser of seven sections designed at 48 kHz. `devices` and `volume` are empty because no engine
was running. It is shown with each point and section on one line.

```json
{
 "format": "scm-calibration-1",
 "name": "example",
 "note": "an example for calibration_file_format.md; the readings are made up",
 "created": "2026-12-16 10:00:00",
 "f_cal_hz": 1000.0,
 "devices": {},
 "volume": {},
 "instruments": "true-rms DMM (example)",
 "compensation": {
  "on": false,
  "tolerance_db": 0.1
 },
 "outputs": [
  {
   "channel": 0,
   "k_v_per_fs": 0.9899494936611666,
   "v_dmm": 0.35,
   "a_fs": 0.5,
   "date": "2026-12-16 10:01:00"
  }
 ],
 "inputs": [
  {
   "channel": 0,
   "k_v_per_fs": 1.4583333333333333,
   "v_dmm": 0.35,
   "x_rms_fs": 0.24,
   "fs_spl_db": null,
   "l_cal_db": null,
   "s_v_per_pa": null,
   "date": "2026-12-16 10:02:00",
   "curve": null
  },
  {
   "channel": 1,
   "k_v_per_fs": 1.25,
   "v_dmm": null,
   "x_rms_fs": null,
   "fs_spl_db": 130.96910013008056,
   "l_cal_db": null,
   "s_v_per_pa": 0.0125,
   "date": "2026-12-16 10:03:00",
   "curve": {
    "source": "mic",
    "file": "example_mic.txt",
    "points": [
     [20.0, -1.5],
     [100.0, -0.2],
     [1000.0, 0.0],
     [5000.0, 0.8],
     [10000.0, 2.0],
     [20000.0, -1.0]
    ],
    "range_rule": "taper",
    "boost_limit_db": null,
    "sensitivity_dbfs": null,
    "sens_factor_db": null,
    "sos": [
     [1.0145518230765704, -2.0170187444107723, 1.0025375829601646, 1.0, -1.988705182676381, 0.9887678237406212],
     [1.0381689587744605, 0.6606019456644235, 0.23383289486577974, 1.0, 0.6930521638522488, 0.23955163545241495],
     [0.9915171789711957, -1.5364323660088353, 0.6453700778995567, 1.0, -1.5364323660088353, 0.6368872568707524],
     [0.9993128956972605, -1.99723567049815, 0.9979275319287746, 1.0, -1.99723567049815, 0.9972404276260352],
     [0.9250419866422984, -0.4214637571436552, 0.24520561440312214, 1.0, -0.4214637571436552, 0.17024760104542055],
     [1.0006566709737343, -1.9985684361986, 0.9979174828510147, 1.0, -1.9985684361986, 0.998574153824749],
     [0.9946100357329816, -0.45041852331763355, 0.7754398837799856, 1.0, -0.45041852331763355, 0.7700499195129672]
    ],
    "max_error_db": 0.07290974789434346,
    "fs": 48000.0
   }
  }
 ]
}
```

The equaliser's target at the curve's highest point follows from Eq. (10): $G(20\ \mathrm{kHz}) = -1.0$ dB and
$G(1\ \mathrm{kHz}) = 0.0$ dB, so $T(20\ \mathrm{kHz}) = -[-1.0 - 0.0] = +1.0$ dB, a boost of 1 dB; at 10 kHz,
$T = -[2.0 - 0.0] = -2.0$ dB, a cut. The design met these within `max_error_db` = 0.073 dB over 20 Hz to 20 kHz.

## 5. Rules for later versions

A file outlives the program that wrote it, so a change of format must not make an older or newer gateway misread a
file. What is safe follows from how the present readers treat what they do not know: the set's reader ignores unknown
keys but its writer drops them, and the calibration file's reader keeps them and writes them back.

### 5.1 What every reader of version 1 must do

A reader of either format must check the format identifier first (and, for a set, the version), and must ignore keys
it does not know rather than refuse the file. It must treat null as absent, accept the `NaN` and `Infinity` tokens
(Section 2.2), and accept any whitespace, key order and line ends. It should not rely on the lengths, rounding or
order of values beyond what Tables 2 to 8 state.

### 5.2 Changes allowed within version 1

A new optional field may be added without changing the version when a version-1 reader that ignores it still reads the
file correctly; that is, the field adds information and changes the meaning of no existing field. The two formats then
differ in what happens to the field:

- **A set.** A version-1 gateway loads the set and ignores the field, but drops it when the set is saved again, except
  inside a step's `settings`, which is written back as read (Section 3.5). A field that must survive a version-1
  gateway's Save therefore belongs inside a step's `settings`; elsewhere a later reader must accept its absence.
- **A calibration file.** A version-1 gateway keeps the field and writes it back, at the top level, in `compensation`,
  in each output and input entry and in a curve (Section 4.5). It also changes the known fields without touching the
  added one, so the added field may no longer agree with them, for example a field computed from the curve after the
  curve is replaced. A field added within version 1 must therefore be one that stays true whatever a version-1 gateway
  changes, or its reader must check it against the known fields and ignore it when they disagree.

### 5.3 Changes that need a new version

A change that a version-1 reader would misread needs a new version: a renamed or removed key, another unit, another
meaning of a value (for example $H$ of Eq. 2 measured the other way round, or `sos` rows in another order), or a
required field that version 1 lacks. The formats mark it differently, and the present gateways react differently:

- **A set** keeps `"format": "soundcard-impedance-calibration"` and raises `version` to 2. A version-1 gateway refuses
  to load it, with "not a fixture calibration set of this program", but still lists it and imports it, since List and
  Import check only the format (Section 3.5); the user sees the set and learns only on Load that it cannot be read,
from a message that does not say that it is too new.
- **A calibration file** changes its format string to `"scm-calibration-2"`. A version-1 gateway refuses to load it and
  leaves it out of the list, so the file is invisible to it. If `current.txt` names such a file, a version-1 gateway
  starts with a new, empty calibration without a message (Section 4.1); a Save under the same name would then replace
  the newer file.

A gateway of a later version must keep reading version 1 as this document states it, so that every file made so far
stays usable; when it writes the newer version on Save, it replaces the version-1 file, which older gateways then no
longer read.

### 5.4 Open points

These points came up while the formats were written down. Each is stated with its cases; none is decided, and none is
built.

- **The compensation state of a set's steps.** A step's ratio is held with or without the Calibration page's
  equalisers divided out, depending on whether that page's compensation was on (Section 3.4), and the set does not
  record which. The correction cancels the equalisers' ratio when every step and the device share the same state. The
  cases are: leave it as it is; record the state in each step's `settings` within version 1 (it survives a version-1
  Save there, Section 5.2), with the page marking a step whose state differs; or refuse a sweep whose state differs from
  the steps'.
- **Importing a calibration file**, settled: the Files page's Upload writes a calibration file from another computer
  into the folder under its own name, after checking it as Load reads it, and asks before replacing one of that
  name (Section 4.1; `framework_plan.md`, Section 97). The Calibration page itself still has no Import.
- **A version-2 file in force under a version-1 gateway.** The silent start with an empty calibration of Section 5.3
  could be made visible: the cases are a message on the Calibration page naming the file that could not be read, or
  leaving it as it is.
- **The working steps of the impedance page** are lost when the gateway stops; `impedance_plan.md`, item 10.6, gives
  the cases for saving them as the Calibration page's `current.txt` does.

## 6. Checking a file against this document

`scripts_archive/calibration_format/check_calibration_files.py` checks files of either format against Sections 2 to 4.
It reads each file as the gateway does and reports two kinds of finding: an error, when the gateway would refuse the
file, stop reading it, or read a value other than the one meant (a channel written as `1.0`, a set of a newer version,
lists of unequal length); and a warning, when the gateway reads the file but the program itself would not have written
it so (a value outside the page's bounds, a frequency given as text, a section whose $a_0$ is not 1, a channel given
twice). Run from the repository's root:

```
python notes/framework/scripts_archive/calibration_format/check_calibration_files.py FILE.json ...
```

Without file names it checks the two examples of Sections 3.6 and 4.6 and every set and calibration file embedded in
the gateway checks' reference data (`gateway/checks/data/impedance_service.json` and `files_traces.json`), 36 files,
all without errors or warnings. With `--self-test` it checks itself on 21 broken copies of the two examples, each with
the number of errors and warnings it must give, all as expected. The checker tests the file; whether a set's readings
or a calibration's factors are right for the hardware is for the page's own checks
(`impedance_plan.md`, Section 5.7; `framework_plan.md`, Section 29).

## References

[J1] T. Bray (ed.), "The JavaScript Object Notation (JSON) Data Interchange Format," RFC 8259, IETF, December 2017,
Section 6 (numbers; Infinity and NaN are not permitted) and Section 8.1 (UTF-8, no byte-order mark added by a writer).
https://www.rfc-editor.org/rfc/rfc8259

[J2] Python Software Foundation, "json — JSON encoder and decoder," Python 3 documentation: `json.dumps`, the
parameters `ensure_ascii` and `allow_nan`, and the section "Standard Compliance and Interoperability" (the tokens
`NaN`, `Infinity` and `-Infinity` are written and read by default). https://docs.python.org/3/library/json.html

[J3] SciPy developers, "scipy.signal.sosfilt," SciPy reference: the parameter `sos`, an array of shape
`(n_sections, 6)` whose rows hold the numerator's three coefficients and then the denominator's three.
https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfilt.html

[J4] R. Bristow-Johnson, "Cookbook formulae for audio equalizer biquad filter coefficients" (Audio EQ Cookbook),
ed. R. Toy, W3C Working Group Note, 8 June 2021: sections `peakingEQ`, `lowShelf`, `highShelf`, and `APF`
(second-order all-pass from $H(s) = (s^2 - s/Q + 1)/(s^2 + s/Q + 1)$ with $\omega_0 = 2\pi f_0 / f_s$,
$\alpha = \sin\omega_0 / (2Q)$, $b_0 = a_2 = 1 - \alpha$, $b_1 = a_1 = -2\cos\omega_0$, $b_2 = a_0 = 1 + \alpha$).
https://www.w3.org/TR/2021/NOTE-audio-eq-cookbook-20210608/
