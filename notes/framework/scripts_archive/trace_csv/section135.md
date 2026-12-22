## 135. The trace CSVs give old results while no page is open: the cases

The open items of the Meters CSV and DSP review, read again after Sections 131 to 134, put this one first: four of the
trace CSVs, which interfaces.md (Section 8, the table of routes) describes as "the current result", give the results
the last page left when no page is open (meters_csv_and_dsp_review.md, row 7 and the section after the findings). The
user asked to fix it. This section shows where the old results come from, who meets them, and sets out the cases for
the user's choice; nothing in it is built yet. Figure 403 shows the paths as the code stands.

![Figure 403](figures/framework_trace_csv_flow.png)

*Figure 403. The trace CSVs as the code stands: the gateway takes the engine's newest results into the pages' copies
only in a pass with plots running and a page open, and the four trace CSVs read those copies, so a program with no page
open gets what the last page left; the Meters log reads the newest into copies of its own (Section 131).*

### 135.1 The four routes read the pages' copies, which only an open page keeps current

`GET /api/trace/KEY.csv` builds its file in `files.cpp` (`build_trace`). Four of its keys come from the engine's live
results: `scope` reads the scope's newest trace and, while the scope shows its triggered average, the average
(`main_scope_result`, `main_scope_average_result`), and copies the trace's own samples from the input's ring by their
indices; `spectrum` and `correlation` read the newest spectrum (`main_spectrum_result`); `measurements` is the
readout's table, made from the same copies (`main_readout`). These are the pages' copies: the gateway takes the
engine's newest results into them in `send_engine_traces` (`main_page.cpp`), which its pass calls only while plots run
and a browser page or the REST page exists (`gw_core.cpp`). A request to `/api/trace/` does not make the REST page; the
`/api/v1/` routes do (`the_remote_page`, `remote.cpp`), and it is never removed. Table 335 gives what each route
returns in each situation.

*Table 335. What the four trace CSVs return, as the code stands.*

| Situation | `scope.csv` | `spectrum.csv`, `correlation.csv` | `measurements.csv` |
|---|---|---|---|
| A page open, plots running | The newest trace, taken in the gateway's last pass | The newest spectrum, the same | Measured on those copies |
| Hold plots, with or without a page | The held trace, as the pages show it | The held spectrum | Measured on the held copies |
| No page and no REST page, plots running | The trace taken when the last page closed, while its samples are still in the input's ring (about 10.9 s, Eq. 518), then a 404 saying no result is there yet | The spectrum taken when the last page closed, for as long as the gateway runs, with nothing to show its age | Measured on those old copies |
| As above, after an engine reconnect or a reopened input | A 404 | A 404 | A 404 |

The program that meets the old results is one that fetches these files from a gateway with no browser page open and
has made no request to `/api/v1/`, for example a script that saves a spectrum every few minutes. None of the shipped
examples uses these routes (`frontend/examples`). The pages use the same routes for their own Save CSV links: the main
page's scope, spectrum and measurements links (`index.html`, `app.js`) and the Files page's list (`files.js`). There
the routes mean the trace shown, which under Hold plots is the held one. The other keys are not affected:
`out_scope` and `out_spectrum` come from the Generator page's preview, which is open only for a page and otherwise
answers with a 404, and the lock-in, meters, FRA and impedance traces are kept with no page open.

### 135.2 The cases

- **A. The newest while no page keeps the copies current, and the held traces under Hold plots.** When plots run and
  no browser page or REST page is open, the four routes read the engine's newest results into the copies the Meters
  log keeps for the same reason (Section 131) and build their files from those. While a page is open the pages' copies
  are current anyway, and under Hold plots they are what the pages show, so the pages' Save CSV links keep their
  meaning. A program that fetches while Hold plots is on still gets the held traces, as a page shows them. The change
  stays in the gateway (`files.cpp` and `main_page.cpp`); interfaces.md's description of the routes gains the rule.
- **B. Always the newest, and the pages ask for what they show.** The four routes read the engine's newest results
  whatever the pages and Hold plots, as the Meters log does by the user's choice of Section 131, and the pages' Save
  CSV links add a query, `?shown=1`, which reads the pages' copies instead. A program then gets the newest also under
  Hold plots. The change is A's, plus the main page's three links and the Files page's, and the routes' description
  gains the query.
- **C. A request to `/api/trace/` makes the REST page, as a request to `/api/v1/` does.** The gateway then takes every
  new result in each pass for the rest of its run, so the files stay current. The request that makes the page still
  gets the old copies unless it waits for the gateway's next pass, and the takes go on with nobody asking.

In A and B a request with no page open reads each slot once when it holds a new result, one atomic load when it does
not. The largest copy is the spectrum of eight channels and a cross row at $N = 524\,288$:
$9 \times 262\,145 \times 4\ \mathrm{B} = 9.4$ MB. For `measurements.csv` the readout's measurements follow, 23 ms at
two rows of 262 145 bins (Section 104.4), and only when the spectrum is new.

A suggestion, for the user's decision: A, which fixes the old results for programs, keeps every page as it is and
treats Hold plots the same for a program as for a page.
