### 147.6 The fixes as built

The user set the values the fixes needed and asked to build fixes A to F: JSON nested 64 levels at most; the lower
set of engine bounds, a time constant of at most $10^{4}$ s, a synchronous mean of at most $2^{26}$ frames and a period
of at most $2^{24}$ samples; a played file's rate from 1 Hz to 10 MHz; and preset files of at most 16 MiB. Each fix was
built and checked on its own and committed as one commit, and Table 349 gives each path of Table 348 as it now ends.
Main at 161dc10c, built from an export on C: in build folders of its own (`check_commit.ps1`, since other
sessions' uncommitted files kept the shared checkout from building), passes every check `build.ps1 -RunChecks` runs:
the engine's 11 diagnostics, the gateway's 41 check programs and the 31 page checks, with 0 compiler warnings in a
build from scratch.

*Table 349. Each path of Table 348 after the fixes, with the fix and commit that closed it and the check that shows
it.*

| # | What happens now | Fix, commit | Check |
|---|---|---|---|
| P1 | The JSON is refused when it is read: a preset is "not JSON", a page message is dropped as no message | A, 7b889c00 | `preset_check`: 64 levels read, 65 and $10^{4}$ refused |
| P2 | The same | A | The same |
| P3 | The same | A | The same |
| P4 | Refused: "time constant at most 10000 s" | B, 1cb93242 and 161dc10c | `dsp_checks`: $10^{308}$ s refused, $10^{4}$ s taken |
| P5 | Refused at a Set and at a retune, before anything changes: "mean longer than 2^26 frames" | B | `dsp_checks`: $10^{-20}$ Hz refused; $2^{26}$ frames taken, $2^{26}+1$ refused; a refused retune leaves the mean as it was |
| P6 | Refused: "period: power of 2, 16 to 2^24" | B | `command_checks`: $2^{25}$ and $2^{31}$ refused, 4096 built |
| P7 | Matched in one pass, at once | C, e6991517 | `preset_check`: 20 pairs `*?` against 40 characters in under 0.1 s |
| P8 | The lock-in's lists cut to the 8, 2 and 2 items there are, with one report line; a row, an input or a control named twice loaded once, the first entry | C | `preset_check`: 2000 demodulators give one line; Source 1 named three times loads the first |
| P9 | The walk ends and the file is refused | C | `arb_table_check` |
| P10 | Refused outside 1 Hz to 10 MHz, from a recording's description and from a WAV header | C | `arb_stream_check`: 4 294 967 295 and 10 000 001 Hz refused, 10 MHz taken; recordings at $10^{300}$ and 0.5 Hz refused |
| P11 | A preset over 16 MiB is left out of the list and refused unread; a WAV table is read only to its data's end and refused unread when longer than a table; a text table is read whole, and a failed allocation is caught by fix E | D, e928095a, with E | `preset_check`: 16 MiB loads, 16 MiB + 1 byte refused; `arb_table_check`: 4 194 305 frames refused unread, a chunk after the data not read |
| P12 | Listed: names taken as UTF-8, the folder walked with an error code | E, 03966821 | `calibration_check`: "Mic Ω" listed |
| P13 | Still allowed, as plan Section 57 chose; a failed allocation in the gateway now ends its task, its message or its pass of the main loop, not the gateway | E | `preset_check`: a task that throws while it holds the lock and after it released it |

Section 147.4's defect is fixed by F (2b0bad36): a source's bursts go to the gateway as a message of their own after
the source's, so that a saved preset's sources start. `preset_check`'s `check_sources_start` loads a source saved with
bursts of 0 and of null, then one with bursts of 0.5 s and 0.1 s, and the generator starts each, the bursts sent after
the source; the same check, run once with the loader as it was before the fix, fails all four. The defect had gone
unseen because the generator starts a source only with an engine connected, and the preset check gave it none; the new
check gives it a stand-in connection, as `gen_check` does.

**Corrections to Sections 147.3 and 147.4.**

- Section 147.4 says that a source without bursts is saved with null. It is saved with 0, its default; null appears
  only for a value that is not a number. Both fields are present either way, which is what sent the source's message
  into the bursts' branch, and fix F treats 0 and null alike: either turns the bursts off.
- P12 is certain on this computer, not only likely: its ANSI code page is 1252, which has no Ω, and the calibration
  check now lists a file of that name.
- A command's reply holds 31 characters (interfaces.md, Section 8.3), so the engine's new refusals are written to fit;
  the first texts were longer, and the period's would have reached the page cut to a wrong number (161dc10c).

**What the fixes leave.**

- **A table whose header gives a low rate.** A table file's frames are bounded before it is resampled
  (`kMaxRawFrames`, 4 194 304), but the resampled length only by the 32-bit field (`kMaxArbTable`). A WAV of
  4 194 304 frames that states 47 Hz resamples at 48 kHz to $4194304\times48000/47=4.28\times10^{9}$ samples, 17 GB of
  floats and hours of interpolation on the gateway. This was found while the fixes were built and is not in Table 348.
  A bound on the resampled length would close it, and the value is the user's: $2^{26}$ samples (256 MiB, 23 min at
  48 kHz) or $2^{28}$ samples (1 GiB, 93 min). Fix E now turns a failed allocation there into a refused load instead
  of the end of the gateway, but the interpolation before it is not bounded.
- **Two other folder walks.** `lockin_disk.cpp` and `meters_log.cpp` walk their folders with the form of
  `directory_iterator` that throws when a folder fails while it is read. The main loop's boundary now catches it and
  that pass is abandoned; converting them as the calibration's walk was is a small change.
- **The engine.** It has no exception boundary of its own: fix B closes the paths found, and a failed allocation in
  the engine still ends it.
- **Linux.** The fixes were built and checked on Windows only. P5 was certain on Linux; the code is the same there.

The interfaces are in interfaces.md, Sections 8.3, 8.13, 13.8, 36.2 to 36.4 and 36.7, and the file's rules in
`preset_file_format.md`, Sections 1, 2, 5.4, 6.3, 7.4 and 7.5.
