### Where the open items stand after plan Sections 131 to 134

The user asked which open item comes next. The items still open were read again in the code at main b0897c99, without
running anything, and are listed below in the order of what they can cost the user. Row 26 no longer matters: with the
least hop of $N/32$ (plan Section 132.4) a segment overlaps at most 31 earlier ones, within the 256 the equivalent count
follows.

| Priority | Item | From | State at b0897c99 |
|---|---|---|---|
| 1 | The trace CSVs give old results while no page is open | Row 7, its second half | Still so. `/api/trace/scope.csv`, `spectrum.csv`, `measurements.csv` and `correlation.csv` read the pages' copies (`main_scope_result` and `main_spectrum_result` in `files.cpp`), which the gateway takes only while plots run and a page or the REST page exists (`gw_core.cpp:920`); a request to `/api/trace/` does not make the REST page, only the `/api/v1/` routes do (`the_remote_page`, `remote.cpp`). interfaces.md promises "the current result" (Section 8, the table of routes). A program that fetches these files with no page open gets the results taken when the last page closed, and after an engine reconnect a 404 saying that no result is there yet. Plan Section 131 gave the Meters log copies of its own; these routes have none. |
| 2 | Save CSV on the Meters page after a write error of the log | Row 4 | Still so. `saveCsv` (`meters.js:1783`) exports the gateway's log only while the log reports no error; after one it saves the page's own last hour instead, without saying that the longer history on disk is left out. |
| 3 | The whole log's physical units converted with the calibration in force at Save CSV | Row 5 | Still so; it matters only when the calibration changed while the log ran. |
| 4 | Two gateways on one data folder deleting each other's log | Row 28 | Still so; only in that set-up. |
| 5 | Costs, none of them a defect: the waveform measurements not cached; the FIR previews' time response (performance_review.md, C24, to take up if the previews feel slow at the largest filters); the harmonic fit's Gram matrix (C11, C12) | Rows 15 and 22 | Open. |
| 6 | Records out of date | Rows 13, 16, 22 and 23; performance_review.md | performance_review.md still lists as open the send queues' byte limit, their reported drops and the 5 s give-up ("The persistence after its fixes", What is left), which are built (`kPageBudget` and `kStallSeconds` in `gw.h`, the drops reported at most once a second in `server.cpp`; interfaces.md Section 8.11), and the zoom's repeated transform of the record in progress as waiting for the user ("What is left for a decision"), which 26534c78 built. Rows 13, 16, 22 and 23 above name their own corrections. |
