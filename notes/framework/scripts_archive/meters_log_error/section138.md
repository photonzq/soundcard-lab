## 138. The Meters log's fixes as built: a write error is said, and each value is converted with its calibration

Section 136 set out the cases for two of the Meters log's open items, its export after a write error (row 4 of
meters_csv_and_dsp_review.md) and its physical units after a change of the calibration (row 5). This section records
the user's choices and what was built.

For row 4 the user kept the export after a write error as it was: such an error means something serious, a disk or a
link failing, and the page's own hour is then a fair fallback. But it must not be silent, and the user chose where it
is said: on the gateway's console and by Save CSV itself. Logging stays stopped after an error until Clear or another
folder (case C). For row 5 the user chose case E. Figure 409 shows the log as built.

- **The write error said.** The log keeps the time of the first value not written (`error_t`, set with the error in
  `open_segment` and `flush_pending`), and the state carries it as `meters_log.error_time`. The gateway's console says
  the error once, when it happens, with the folder and the reason (`log_error_say`, `meters.cpp`): "meters log: the
  log could not be written to … ; logging stopped until Clear or another data folder, and the Meters page's Save CSV
  writes its own last hour". When Save CSV then falls back to the page's own hour, the trend's line says "Saved this
  page's last hour only: the log on disk stopped at HH:MM:SS with a write error.", and the file gains a header line
  after the time lines, `# log_error: …, at` the local time `; this file holds the Meters page's last hour`. The
  Meters page's error line beside the log's status stays as it was.
- **The calibration recorded.** Before each message the log takes, the gateway gives it the calibration in force
  (`log_calibration_now`, `meters.cpp`): its name, each input's $K$ and $L_\mathrm{FS}$ as the pages convert with
  them, and the input volume's warning. The log records it at the first value logged under it when it differs from
  the newest recorded (`mlog_sample`), drops the records the length kept has passed except the newest at or before
  the cutoff (`trim`), and forgets them with Clear or another folder. The records are kept in memory, as the trace
  table is: the log can be read only while the gateway runs, so a file beside the segments, as case E first said,
  would add nothing.
- **Each value in its own calibration.** Save CSV under physical units sends only the system chosen,
  `?system=dbv` (or `dbu`, `spl`), and the gateway converts each value with the calibration recorded for its time by
  the page's rules (`convert_value`, `meters_log.cpp`): a level plus $20 \log_{10}(K/\sqrt{2})$ in dBV, 2.2185 dB
  more in dBu, or plus $L_\mathrm{FS}$ in dB SPL; a value times $K$ in V or $\sqrt{2}\, p_0\, 10^{L_\mathrm{FS}/20}$
  in Pa; a peak kept in dBFS and shown as a value, $10^{L/20}$ times the factor. A channel that its calibration of the
  time cannot convert stays in full scale on those rows, as the page shows such a channel. The calibration column
  names each row's calibration as the page describes one (`calibration_text`). The page no longer builds conversions
  (`logConversions` is gone). Its own hour, saved where the gateway keeps no log or after a write error, is still
  converted with the calibration in force at Save CSV, since the page keeps no record of calibrations; every row of
  that file names the calibration used.

interfaces.md states the `system` parameter, the calibration of each row, `error_time` and the `log_error` header line
(Section 19.5). Table 339 lists the checks. The console line itself is not run by any check; it prints the error that
the checks below see.

![Figure 409](figures/framework_log_export_fix_flow.png)

*Figure 409. The Meters log as built: the calibration in force is recorded with the values it applies to, and the CSV
in physical units converts each value with its own; a write error is said once on the gateway's console, and Save
CSV's fallback to the page's hour says so on the page and in the file.*

*Table 339. The checks of the Meters log's fixes, on Windows (MSVC) and on the Linux test computer.*

| Check | What it does | Result |
|---|---|---|
| `meters_log_check`, the calibrations | A log under calibration A ($K$ = 1 V/FS, $L_\mathrm{FS}$ = 120 dB SPL) and then B ($K$ = 2 V/FS, no $L_\mathrm{FS}$, the input volume differing), exported in dBV, dBu and dB SPL | Each row converted with its own calibration and named on it, B's volume warning included; B's rows in dB SPL stay in full scale; a peak shown as a value is $10^{v/20} \times 2$ under B; after the length kept passes A's values only B is kept; Clear forgets both |
| `meters_log_check`, the error | A folder that cannot be written | The error, and the time of the first value not written. 140 checks pass |
| `files_check` | The log over HTTP with `?system=dbv`, recorded under "bench" at 1 V/FS | The first row in dBV with its full-scale value and "Volts (dBV, V), calibration bench"; 517 checks pass |
| `meters_page_check` | Save CSV after a write error, without and with its time; the link under dBV | The line says that the page's hour was saved and when the log stopped, and the file's header line says it; the link is `?system=dbv` alone |
| `main_check`, `meters_check` | The readout and the meters messages, which feed the log | 1055 and 117 checks pass |
| `build.sh --run-checks` on Linux | The whole build and every check on the tree of both fixes | 0 compiler warnings; 11 engine diagnostics, 41 gateway check programs and 30 page checks pass, among them `meters_log_check` with 140 checks, `files_check` 517, `main_check` 1061 and `meters_check` 117 |
