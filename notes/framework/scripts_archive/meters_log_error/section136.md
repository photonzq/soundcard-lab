## 136. The Meters log after a write error and in physical units: the cases

Two of the open items of the Meters CSV and DSP review concern the Meters log's export: what Save CSV gives after the
log failed to write (meters_csv_and_dsp_review.md, row 4, second in the order of the section after the findings), and
the physical units of values logged under an earlier calibration (row 5, third). The user asked to fix both. This
section shows what the code does in each and sets out the cases for the user's choice; nothing in it is built yet.

### 136.1 After a write error the history on disk can be neither saved nor kept going

The log gathers values in memory and writes them to segment files in the data folder in batches (Section 55,
`gateway/src/meters_log.cpp`). When a batch cannot be written, or a new segment cannot be opened (a full disk, a folder
removed or made read-only, a drive taken away), `flush_pending` and `open_segment` set the log's `error`, close the
segment and drop the batch, and `mlog_sample` drops every value after it: the log stays stopped until Clear or another
data folder. Clear deletes every segment (`mlog_clear`, `drop_all`), and another folder's first value deletes the old
folder's segments too. Figure 405 shows the path.

The segments written before the error stay on disk, and their counts are exact: a batch that failed is not counted, so
the bytes counted are whole records. Yet the export is refused: `mlog_view` gives nothing while `error` is set, so
`/api/trace/meters_log.csv` answers with a 404 and the page's Save CSV (`saveCsv`, `frontend/web/meters.js`) writes
the page's own last hour instead. The page's error line says so ("Save CSV writes the last hour this page holds"),
while the status line beside it still counts the values kept and the megabytes on disk. What the page does not say,
and what the user cannot do, is save those values: every way to resume logging deletes them, and no route gives them.

![Figure 405](figures/framework_log_error_flow.png)

*Figure 405. The Meters log at a write error as the code stands: the segments written before the error stay on disk,
but the gateway's CSV gives nothing, Save CSV writes the page's own last hour, and logging comes back only with Clear
or another data folder, both of which delete the segments.*

### 136.2 Values logged under an earlier calibration are converted with the present one

The log keeps every value in full-scale units (FS, dBFS) with its time. With physical units chosen on the page, Save CSV
sends one conversion per trace with the request (`logConversions`, `meters.js`): a factor for a value in FS, an offset
for a level in dBFS, and for a peak kept in dBFS but shown as a value $10^{L/20}$ times the factor, each made from the
calibration in force at that moment (`units.js`: the input's factor $K$ in V/FS, or its full-scale level $L_\mathrm{FS}$
in dB SPL), and the gateway applies it to every value of the history (`mlog_write_csv`). A value logged before the
calibration changed is therefore converted with the new calibration, and the CSV's calibration column names the present
one on every row. Figure 406 shows the path. Every row also keeps its full-scale value and unit (`value_fs`, `unit_fs`),
so nothing is lost, but the physical column of the older rows is wrong by the change: a factor that went from $K_1$ to
$K_2$ scales them by $K_2/K_1$, and a level by $20 \log_{10}(K_2/K_1)$ dB. It matters only when the calibration changed
while the log ran, for example after a new calibration was measured or loaded during a long run.

![Figure 406](figures/framework_log_calibration_flow.png)

*Figure 406. The Meters log's export in physical units as the code stands: the log keeps full-scale values, and Save
CSV converts the whole history with one conversion per trace made from the calibration in force when it is pressed.*

### 136.3 The cases

For the export after a write error:

- **A. The history on disk is saved after an error.** `mlog_view` no longer refuses a log with an error, so Save CSV
  and `/api/trace/meters_log.csv` give the values written before it, as they would without one. The page's error line
  says that the log holds the values up to the error and that the values since are only in this page's own hour.
- **B. As A, and the page's own hour as a second link.** While the error lasts the line beside Save CSV also offers
  "Save this page's hour", the values since the error included.

For logging after a write error, which either can be combined with:

- **C. Stopped until Clear or another folder, as now.** With A or B the user can first save what is kept.
- **D. Tried again.** At most once a minute the next values try a new segment; when that works, logging goes on, the
  values between are missing from the history, and the line says from when to when until Clear. An error that lasts
  costs one failed attempt a minute.

For the calibration at export:

- **E. The gateway records the calibration with the log.** When the log starts and whenever the calibration's inputs
  change, it notes the time and each input's $K$ and $L_\mathrm{FS}$ with the calibration's name, in a small file
  beside the segments, kept and deleted with them. Save CSV sends the unit system chosen (V, dBV, dBu, dB SPL or full
  scale) and each trace's kind of conversion instead of numbers, and the gateway converts each value with the
  calibration in force when it was logged, naming that calibration on its row. A channel that its calibration of the
  time cannot convert stays in full scale on those rows, its unit saying so. The page's three conversion rules
  (`units.js`) move into the gateway.
- **F. Only the rows logged under the present calibration are converted.** The gateway records only the times the
  calibration changed; rows logged before the last change keep their full-scale values, with the physical value
  empty and the calibration column saying "logged under an earlier calibration".
- **G. Said, not changed.** The CSV's header lines and the Save CSV hover say that the whole file is converted with
  the calibration in force at export, and the full-scale columns stay on every row as now.

A suggestion, for the user's decision: A with D, so that a write error loses no more than the values while it lasts and
what was kept can always be saved; and E, the only case that gives every row its right physical value.
