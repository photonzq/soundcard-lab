### 135.3 As built, the trace CSVs read the engine's newest results while no page is open

The user chose case A. Figure 404 shows the four routes as built.

- **The rule.** `main_page.cpp` decides with one test whether the pages' copies are in force: Hold plots is on, or a
  browser page or the REST page is open, which is when the gateway's pass takes the engine's results into them
  (`pages_copies_in_force`). Otherwise the copies are those the last page left, and the routes do not use them.
- **The newest at the request.** `main_files_scope_result`, `main_files_scope_average_result` and
  `main_files_spectrum_result` give the pages' copies while they are in force and otherwise read the engine's newest
  results into the Meters log's copies of Section 131 (`log_copies_take`, taken out of `main_log_readout`) and give
  those; `main_files_readout` is the readout of the same copies. In `files.cpp` the scope, spectrum and correlation
  traces and the measurements table read through them. A request with no page open thus reads each slot once when it
  holds a new result, and with one atomic load when it does not; nothing runs between requests.
- **What stays.** Under Hold plots every request, from a page or a program, gets the held traces the pages show, and
  the pages' Save CSV links keep their meaning. The list of traces offered (`traces_available`) still reads the pages'
  copies, since it is made only for an open page, when they are current. The Meters log and the routes share its
  copies, which only ever take a newer result.

interfaces.md's table of routes states the rule (Section 8). The regression in `files_check.cpp` publishes, after the
pages' copies were taken, a spectrum of two channels at $-40$ dBFS with 7 segments in place of the correlation result
with 4 that the pages' copy holds. Run against the code before the fix it failed three checks: `spectrum.csv` gave 4
segments and the old first value, and `correlation.csv` still answered from the old copy. Table 336 lists the checks
of the fix.

![Figure 404](figures/framework_trace_csv_fix_flow.png)

*Figure 404. The trace CSVs as built: while plots run and a page is open the gateway's pass keeps the pages' copies
current, and under Hold plots they stay as the pages show them; with plots running and no page open a request reads the
engine's newest results itself, into the Meters log's copies, and the CSV is made from those.*

*Table 336. The checks of the trace CSVs' fix, on Windows (MSVC) and on the Linux test computer.*

| Check | What it does | Result |
|---|---|---|
| `files_check`, the new regression | With no page open: `spectrum.csv`, `correlation.csv` and `measurements.csv` after a newer spectrum was published; with Hold plots: the same two | `spectrum.csv` gives 7 segments and $-40$ dBFS, `correlation.csv` a 404 as the newest spectrum has no correlation row, `measurements.csv` a 200; under Hold plots the held copy's 4 segments and its correlation. 517 checks pass |
| `files_check`, the rest | Every trace CSV against its reference, the snapshots, the overwritten scope trace refused | Unchanged: the newest results equal the copies those checks take |
| `main_check`, `meters_log_check` | The readout and the Meters log, which now share `log_copies_take` | 1055 and 117 checks pass |
| `build.sh --run-checks` on Linux | The whole build and every check on the tree of the fix | 0 compiler warnings; 11 engine diagnostics, 41 gateway check programs and 30 page checks pass, `files_check` with 517 checks, `main_check` 1055 and `meters_log_check` 117 |
