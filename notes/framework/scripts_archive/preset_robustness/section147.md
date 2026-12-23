## 147. A malformed preset can still crash or hang the program: the paths, and the fixes as cases

The user asked that reading a preset, even a malformed one, never crash the program, and asked whether it holds. It
does not yet. A preset that is not JSON, or JSON of the wrong shape or types, is refused or skipped cleanly; but a
preset that is valid JSON with values the program does not expect can still end the gateway or the engine, or hang
them. This section records how a preset is read (Section 147.1), what already holds against a malformed file (Section
147.2), each path that still crashes or hangs the program, traced through the code (Section 147.3, Eqs. 528 to 530,
Table 348, Figure 432), a defect of ordinary saved presets found on the way (Section 147.4), and the fixes, grouped by
their causes, with the values the user is to set (Section 147.5). The code read is that of main at 87eb295b; nothing
was built or run.

### 147.1 A preset reaches the gateway as text and leaves the loader as page messages

The way a preset takes through the program decides where a fault in it can hurt.

- **Two ways in.** Loaded from the list, the gateway reads `presets/NAME.json` or a snapshot's `preset.json` whole
  (`read_file` in `record_files.cpp`, with no size limit) and parses it with `preset_parse`: yyjson, strict, a UTF-8
  byte-order mark allowed (`preset_file_format.md`, Section 2). Opened with From a file, the browser reads the file,
  parses it, shows the load window and sends the preset inside a page message; the gateway takes page messages of up to
  1 MiB (`ws_data` in `server.cpp`) and drops a longer one without a reply, so the load window then waits on
  "Loading…" without a reason.
- **The loader.** `preset_load` (`preset.cpp`, class `Loader`) runs on a thread of its own (`gw_spawn`), holding the
  gateway's lock except while it waits for the engine or sleeps. For each section it checks the inputs, the outputs,
  the demodulators, tones and PLLs named by number, and the frequencies against half the rate; it then sends the
  section's settings as the messages a page sends, through `gw_handle`. Every other value goes on as the file gives it,
  of any type and any size.
- **The handlers and the engine.** The handlers read each field through type-safe helpers (`mnum`, `mstr`, `mbool` in
  `json.cpp`), check most ranges, and either keep the settings in the gateway's store, which goes into every state
  message, or command the engine, which checks again.
- **Why a fault is fatal.** The gateway has no `try` or `catch` anywhere. An uncaught C++ exception on any of its
  threads (a failed allocation, `std::length_error`, a `std::system_error` from a path conversion) ends it, and so do
  a stack overflow and a corrupted heap. The engine is a process of its own: a crash ends it, and a loop on its command
  thread stops the scope, the spectrum, the meters and the lock-in while the gateway's commands time out after 2 s.

### 147.2 What already holds against a malformed file

- Text that is not JSON, a file whose `format` is not `soundcard-preset`, and a `sections` member that is not an object
  are refused with a reply line ("Not loaded: the file is not JSON." and its kin); such a file in the folder is left
  out of the list.
- A field of the wrong type reads as absent or as its default, in the loader (`get`, `str`, `num`, `inum`, `flag`:
  numbers must be finite) and in the handlers (`mnum` also takes a numeric string; a non-finite number gives the
  default).
- Inputs, outputs, demodulators, tones and PLLs named by number are checked against what exists (`index_of`,
  `outputs_mask`). The lock-in's handler also bounds the index the loader takes from an item's place in a list, and the
  engine checks every index again.
- File names in the paths section cannot leave the data folder (`rec_local_file`, `rec_data_file`); the calibration's
  and the impedance set's names take letters, digits, spaces, dots, hyphens and underscores only.
- Most numbers are held to a range by the handlers or the engine: the scope's span and points, the spectrum's FFT
  length (256 to $2^{19}$) and overlap, the spectrogram's settings, the input filter's and the generator filter's
  corners, orders, sections and taps, the FRA's settings (kept only with the kind of their default, `jmerge_typed`),
  the impedance settings, the STI's levels, a multitone's four tones, the MLS order (2 to 20) and the audio buffer
  (refused above $10^{9}$ ms).
- In the browser, both ways of opening a preset build the load window inside a `try` and `catch`, so a file of an odd
  shape shows "Not opened: …"; a section's name is used only when it is made of word characters, and its summary is
  escaped. The FRA page and its refine, automatic level and fit dialogs write kept settings into their fields as text,
  after checking that an object is an object.

### 147.3 The paths that still crash or hang the program

Table 348 lists the paths by their cause, and Figure 432 shows where each sits on the way from the file to the engine.
"Certain" means that the code leaves no other outcome; otherwise the row names what decides. Each path is open to a
page message that carries the same value, and so to anything that sends page messages, not to presets only; the fixes
of Section 147.5 serve both.

**Nested values.** yyjson reads JSON of any depth without recursion (`YYJSON_READER_DEPTH_LIMIT` is 0 in the vendored
`yyjson.c`), and the loader's copies and its writer are iterative as well, so a value nested $10^{4}$ deep reaches the
handlers whole. Two helpers keep such a value as given. `jmerge_keys` (`json.cpp`) copies the value of a key it knows
whatever its type, for the Sweeps' settings (`sweep_settings_message` in `sweeper.cpp`), the spectrum's view (units,
octave bands, band power: `main_page.cpp`) and the Meters page's layout (`layout_message` in `meters.cpp`). The
lock-in's `merged` (`lockin.cpp`) puts any value into a field that held text: a demodulator's `input` and `ref`, a fast
demodulator's `ref`, the controller's `quantity` and `actuator`. The kept value is then copied by
`yyjson_mut_val_mut_copy`, which calls itself once for each level of nesting (`unsafe_yyjson_mut_val_mut_copy` in
`yyjson.c`): into every state message, at least once a second while a page is open; at the store's compaction every
60 s; and for the lock-in at once, on the loader's thread (`store_replace`, `demod_args`). A Generator filter block that
is not an object goes whole into `py_repr` (`genfilter_design.cpp`), which names it in the refusal and also calls itself
once for each level. The build sets no stack size, so the stack is the platform's default: 1 MiB on Windows and 8 MiB
on Linux. At roughly 100 bytes a level, an estimate since the frame size was not measured, some $10^{4}$ levels (a file
of about 20 kB of brackets) overflow it on Windows and some $10^{5}$ on Linux.

**A demodulator's time constant.** To size a demodulator's noise bandwidth, the engine's `band_power` (`lockin.cpp`)
integrates from a starting frequency $f_0$ that it doubles while it stays below the bin step and half the rate, with
$\tau$ the demodulator's time constant in seconds:

$$
f_0=\frac{1}{16}\cdot\frac{1}{2\pi\tau}.
\tag{528}
$$

The product $2\pi\tau$ overflows the largest double, $1.797\times10^{308}$, when
$\tau>1.797\times10^{308}/2\pi=1.797\times10^{308}/6.283=2.86\times10^{307}$ s. Above it $f_0$ is 0, doubling keeps it
0, and the loop never ends; the engine checks only that $\tau>0$ (`lockin_demod_problem` in `lockin.cpp`).

**A synchronous mean at a tiny frequency.** With no filter poles, a demodulator averages over $L$ frames of $P$ periods
of its reference frequency $f$, at the input's rate $f_s$ (`lockin.cpp`, `L = llround(sync_periods * fs / ref_hz)`).
$L$ leaves the range of a 64-bit integer when $Pf_s/f\ge2^{63}$, that is when

$$
f\le\frac{P\,f_s}{2^{63}}.
\tag{529}
$$

For $P=1$ (the default when the file gives no periods) and $f_s=48$ kHz this is
$f\le(1\times48000)/(9.223\times10^{18})=5.20\times10^{-15}$ Hz. The engine checks only that $f>0$ and that it lies
below half the rate. glibc's `llround` then returns $-2^{63}$, which as an unsigned length is $2^{63}$; twice that wraps
to 0, `calloc(0, 8)` returns a valid block of no size, and `lockin_feed` writes 16 bytes past it for every input frame,
so the engine's heap is overwritten within seconds. On Windows the outcome depends on what the C runtime's `llround`
returns out of range, which its documentation leaves unspecified.

**A periodic source's period.** A periodic noise or a multitone of period $N$ samples builds a table of $N+2$ doubles
(`periodic_noise` in the engine's `generator.cpp`); the engine requires only a power of two of 16 or more
(`gen_commands.cpp`), and the gateway passes the period on as an integer without a limit (`generator.cpp`). The table
takes

$$
B=8\,(N+2)\ \mathrm{bytes},
\tag{530}
$$

which for the largest power of two the 32-bit field holds, $N=2^{31}$, is $8\times(2^{31}+2)=1.72\times10^{10}$ bytes
(16 GiB). It is filled by a loop of $N/2=1.07\times10^{9}$ steps, each with a hash, a cosine and a sine, and then
transformed by an FFT of $N$ points, whose library ends the process when its own allocation fails. The source must
be started for this to happen: by the preset with "Start the outputs as saved", which only a file written by hand
does (Section 147.4), or by the user later.

**A device name written as a pattern.** The audio interface's device name may hold `?` and `*`
(`preset_match_device` in `preset.cpp`). The matcher backtracks at each `*`, so a pattern of $k$ pairs `*?` that ends in
a character no device name holds tries about $\binom{n}{k}$ ways on a name of $n$ characters; for $n=40$ and $k=20$
that is $\binom{40}{20}=1.38\times10^{11}$ calls, hours, while the loader holds the gateway's lock, so that no page gets
an answer. Its depth stays at most $n+1$, so it hangs but does not overflow.

**A table file in RF64.** The table reader's walk over a WAV file's chunks (`arb_table.cpp`) adds each chunk's size to
its position. A `ds64` chunk giving a data size of $2^{64}-8$ makes the position plus the size wrap below the file's
length, so the check passes, and the next position is the `data` chunk's own header again: the walk never ends. It runs
on the loader's thread, whose load then never ends either, and every later load is refused ("A preset is loading")
until the gateway restarts. The Generator page's table load reaches the same reader.

*Table 348. The paths by which a malformed preset, or a file it names, still crashes or hangs the program (main at
87eb295b). "The gateway ends" means an uncaught exception, a stack overflow or a corrupted heap.*

| # | What the preset holds | Where it fails | What happens | How sure |
|---|---|---|---|---|
| P1 | A value nested some $10^{4}$ deep in a Sweeps setting, the spectrum's view, a meter panel or trend trace, or the harmonic fit's `on` or `window` | kept as given by `jmerge_keys`, copied by the recursive `yyjson_mut_val_mut_copy` | the gateway ends at the next state message or the store's compaction | Certain; the depth estimated |
| P2 | The same in a demodulator's `input` or `ref`, a fast demodulator's `ref`, the controller's `quantity` or `actuator` | the lock-in's `merged`, then `store_replace` or `demod_args` | the gateway ends on the loader's thread | Certain; the depth estimated |
| P3 | The same as a Generator filter block, or as a block's `kind` or `type` | `py_repr` names the block in the refusal | the gateway ends on the loader's thread | Certain; the depth estimated |
| P4 | A demodulator's `tau` above $2.86\times10^{307}$ s with 1 to 4 poles (Eq. 528) | the engine's `band_power` | the engine's command thread loops for ever | Certain |
| P5 | A demodulator with 0 poles at a frequency at or below $5.2\times10^{-15}$ Hz (Eq. 529) | the engine's synchronous mean: a buffer of no size | the engine's heap is overwritten and it ends | Certain on Linux; on Windows the C runtime decides |
| P6 | A periodic noise's or multitone's `period` of $2^{30}$ or $2^{31}$, started (Eq. 530) | the engine's periodic table | 8 or 16 GiB and minutes of work on the engine's command thread; the end of the engine if the FFT's allocation fails | The stall certain; the end possible |
| P7 | A device name such as `*?*?…*?#` | `preset_match_device` backtracks | the gateway hangs with its lock held | Certain |
| P8 | Lock-in lists of $10^{5}$ items, a row named thousands of times in other cases, many input controls | the loader builds the whole state for each item | the gateway's lock held for minutes; one report message of hundreds of MB | Certain; the time not measured |
| P9 | A table, named in `paths`, in RF64 with a `ds64` data size of $2^{64}-8$ | the table reader's chunk walk | the load never ends; every later load refused | Certain |
| P10 | A played file whose description gives a rate of $10^{300}$, or a WAV header of 4 294 967 295 Hz | the stream resampler sizes its tables from the rates' ratio | the gateway ends on a failed allocation, or computes for minutes under its lock | Likely; the C runtime and the memory decide |
| P11 | A preset or a table file of several GB | `read_file` reads it whole | the gateway ends on a failed allocation | Possible; the memory decides |
| P12 | On Windows, a data folder whose `calibration` folder holds a file named with a character outside the system's code page, such as `Mic Ω.json` | `list_cal_files` converts names with `path::string()`, which throws | the gateway ends at the next state message | Likely on Windows with a code page other than UTF-8 |
| P13 | Settings allowed by design taken to their ends: the histogram's bins up to its memory budget, a spectrogram of $2^{24}$ points, a lock-in rate at or above the input's | the gateway and the engine allocate GBs | the gateway ends on a failed allocation | Possible; the memory decides |

Two rows are not faults of the preset's text. P12 is a defect of the calibration's listing, which ends the gateway on
Windows whatever pointed it at the folder; the program itself writes ASCII names only, so such a file comes from
outside. The rest of the gateway converts paths with its UTF-8 helpers `fs_path` and `fs_text`. P13's values are
allowed to pages too; a preset only reaches them more easily. One more case depends on the system: the calibration's
and the impedance set's names may be `CON` or `COM1`, which Windows 10 opens as the console or a serial port, so that
the read waits under the gateway's lock; Windows 11, which this computer runs, is reported to have dropped that rule
for a name with an extension, but this was not tried.

![Figure 432](figures/framework_preset_malformed_flow.png)

*Figure 432. The way of a preset from its file to the engine, and where a malformed one still crashes or hangs the
program (Table 348).*

### 147.4 A saved preset neither starts nor stops its sources

The generator's state gives every source its `burst_period` and `burst_on`, as null while the source has no bursts
(`source_json` in `generator.cpp`, through `jset_num_or_null`), and a saved preset keeps them as they are
(`source_record` in `preset.cpp`, whose `get` returns a JSON null as a value). The loader adds `burst: true` to a
source's message whenever either field is present (`tone_or_source_message`), and the gateway's source handler then
takes the bursts' branch, which ends the message before the code that switches the source on or off
(`gen_source_message`). A source of a saved preset is therefore loaded into the gateway's settings but is neither
started nor stopped, and a source that already plays keeps its old signal until the user presses Set or On. Tones
carry no bursts and load as they should. `preset_check.cpp` starts tones from a preset but no source, which is why its
checks pass. The defect touches every preset the program saves, malformed or not.

### 147.5 Five causes, and the fixes as cases

Each fix closes a cause rather than a single path. The values in the fixes are the user's to set; each case gives its
consequence.

- **A. No limit on nesting (P1 to P3).** Compile yyjson with `YYJSON_READER_DEPTH_LIMIT` set on its target in
  `gateway/CMakeLists.txt`, so that every reading of a preset, a page message, a calibration or an impedance set refuses
  JSON nested deeper; a preset that deep is then "not JSON". The cases for the limit: 32 levels, 64 levels or 128
  levels. Each is far below the $10^{4}$ that overflows, and each must stay above the deepest message the program
  writes itself, which is to be measured over the pages' messages and the store before the value is set. Rewriting the
  two recursive copies would close the same paths only where they are, and leave any other recursion open.
- **B. Engine values checked from below only (P4 to P6).** An upper bound for each, or a size computed without
  overflow. The time constant: at most $10^{4}$ s (2.8 h), or at most $10^{6}$ s (11.6 days). The synchronous mean's
  length, computed as a double and refused above a length: $2^{26}$ frames (1 GiB of buffer, 23 min at 48 kHz) or
  $2^{28}$ frames (4 GiB, 93 min). The periodic period: at most $2^{24}$ samples (128 MiB, 5.8 min at 48 kHz) or
  $2^{26}$ (512 MiB, 23 min). The gateway's handlers would refuse the same values, so that the page's line says why.
- **C. Work without a bound on the file's account (P7 to P10).** The device-name matcher replaced by the usual linear
  wildcard match, which backtracks only to the last `*` (no value to set). The loader's lists cut to the items that
  exist (8 demodulators, 2 PLLs, 2 fast demodulators), with one report line for the rest, and a row named twice loaded
  once. The RF64 walk compares a chunk's size with the bytes left (`sz > len - pos`) instead of adding. A played file's
  rate held to a range; the cases: 1 Hz to 10 MHz, or the program's own stream rates, 8 kHz to 768 kHz.
- **D. Files read whole without a limit (P11).** A size limit for a preset file and for a table file before they are
  read. The cases for a preset: 1 MiB, the limit of a page message, so that both ways in take the same files; or
  16 MiB. A table file needs no new value: the reader keeps at most `kMaxRawFrames` frames, so the bytes of that many
  frames at the file's sample size can bound the read.
- **E. No exception boundary in the gateway (P10 to P13).** A `catch` of `std::exception` around each task
  (`gw_spawn`), the page messages' dispatch and the HTTP handlers, which reports "Not done: …" on the page's line and
  in the console instead of ending the gateway; and the calibration's listing through `fs_path`, `fs_text` and error
  codes like the rest of the gateway, which removes P12 where it starts. A stack overflow and a corrupted heap cannot be
  caught, so A to C stay needed.
- **F. Section 147.4's defect.** The loader adds `burst` only when `burst_period` or `burst_on` is a number, null
  meaning no bursts; `preset_check.cpp` then loads a saved preset with a source on and checks that it starts.

The checks would be a malformed-preset check in `preset_check.cpp`, one file for each row of Table 348 that the
in-process loader and its stand-in engine reach, and engine checks for Eqs. 528 to 530 beside the lock-in's and the
generator's own, each run when the user asks.
