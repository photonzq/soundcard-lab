## 55. The Meters trend's log, kept by the gateway on disk

The Meters page's trend plot draws chosen readings against time, and its Save CSV used to write the values the
browser tab held: the last hour, lost when the tab was reloaded or closed, and built as one file in the tab. Once the
lock-in history moved to disk (Section 54), the user asked for the same lesson here. Of the designs offered, the user
chose: the gateway logs only the trend's traces as the pages name them; the meter bank keeps following the pages, so
that the log has values only while a Meters page is open; the log keeps 10 hours by default and up to 1000 hours; and
the buttons work as on the Lock-in page, Save CSV taking the gateway's log, a Clear CSV button next to it clearing only
the log after a question, the trend's own Clear clearing only the plot, and the hover texts saying that the two are
separate buffers. This section explains why the values left the tab, then gives what is logged, the files, the
download, the page, the checks and the choices. The contract is in interfaces.md, Section 19.5.

### 55.1 Why the trend's values left the browser tab

The page keeps each trace in two arrays of 64-bit numbers, the times and the values, 16 bytes a value, which double
their room as they grow. A trace of a meters reading takes a value each meters interval $\Delta t$, 100 ms by default,
so $n_{\mathrm{tr}}$ traces kept for a length $T$ hold $n_{\mathrm{tr}}\, T/\Delta t$ values. For two traces over 1000 h
($T = 3.6 \times 10^{6}$ s) that is $2 \times 3.6 \times 10^{6} / 0.1 = 7.2 \times 10^{7}$ values, 1.15 GB in the tab,
and the CSV built from them would be a string of several gigabytes: a browser tab cannot hold that, and a reload loses
it. The gateway writes each value as a record of 24 bytes (Section 55.3), so the files take

$$
B_{\mathrm{files}} = 24\ \mathrm{B} \times n_{\mathrm{tr}}\, \frac{T}{\Delta t} , \tag{231}
$$

where $n_{\mathrm{tr}}$ is the number of traces logged and $\Delta t$ the interval between values. For two traces at
$\Delta t = 0.1$ s, 10 h ($T = 36\,000$ s) take $24 \times 2 \times 36\,000 / 0.1 = 1.73 \times 10^{7}$ B, 17 MB, and
1000 h take $1.73 \times 10^{9}$ B, 1.7 GB. The CSV that Save CSV streams from them writes a row per value:

$$
B_{\mathrm{csv}} = \bar L \times n_{\mathrm{tr}}\, \frac{T}{\Delta t} , \qquad \bar L = 98.6\ \mathrm{B} , \tag{232}
$$

where $\bar L$ was measured by formatting 100 000 rows as the gateway writes them, for the RMS level and the A-weighted
Fast level of channel 1 (the time in UTC with milliseconds, the seconds from the first value, the trace's title in
quotes, 58 characters for the sound level, the value as JavaScript writes a 64-bit number, and the unit). Two traces
make a CSV of $98.6 \times 7.2 \times 10^{5} = 7.1 \times 10^{7}$ B, 71 MB, for 10 h, and 7.1 GB for 1000 h. Figure 156
shows both against $T$, with the hour the page kept before shaded.

![Figure 154](figures/framework_mlog_disk.png)

*Figure 154. The chosen design: the Meters pages name their trend traces; the gateway takes each trace's value from the
meters and readout messages it sends to the pages, by the page's own rules, gathers the records and writes them to
segment files in the data folder, deleting whole segments older than the length kept; Save CSV streams them, converted
as the page shows the values. The trend plot keeps its own hour in the tab.*

![Figure 155](figures/framework_mlog_page.png)

*Figure 155. The rejected design, as the page worked before: every value of the length held in arrays in the browser
tab, lost on a reload or a close, and the CSV built whole in the tab.*

![Figure 156](figures/framework_mlog_storage.png)

*Figure 156. The size of a log of length $T$ for two traces at the default interval of 100 ms: the files, Eq. (231),
and the CSV, Eq. (232), with its measured row length. The shaded hour is what the page kept before.*

### 55.2 What the gateway logs

Each Meters page sends its trend's traces when it connects and whenever they change, each with a key, the reading, the
channel, the unit, a sound level's weighting and time, and the title its CSV gives the trace. The gateway logs the union
of the traces of the pages open, a trace that two pages show once, and a page that closes takes its traces out of the
union; the values already logged stay until the length passes them or Clear CSV deletes them. Each meters interval and
each readout that the gateway builds for the pages gives every trace it feeds one value, taken from the same message
the page reads, by the page's rules: a reading of the meters slot or a sound level from a meters message, a
measurement of the spectrum or the waveform from a readout; an rms in dBFS as $20\log_{10}(\sqrt 2\, x)$, a peak as
$20\log_{10} x$, the crest factor in dB as $20\log_{10} x$, and no value (an empty cell) where the message has none. A
value is stamped with the gateway's clock when it builds the message, where the page stamped it with the browser's
clock when it arrived; the two differ by the time the message takes to reach the page. As before, the meter bank runs
only while a page shows the meters (interfaces.md, Section 19.3), and the readout is built only while a page asks for
it, so the log has values only while a Meters page is open.

### 55.3 The files

The gateway writes the log to segment files `seg-N.mlg` in a folder `meters_log` of the data folder
(`gateway/src/meters_log.h` and `.cpp`), as records of Table 111. Records are gathered in memory and written when they
span 10 s, or a tenth of the length kept when that is shorter, or reach 4 MB. A segment spans at most an hour, or a
tenth of the length kept, so that the log is trimmed by deleting whole files. The log holds the records within $T$ of
the newest, both ends included. The state's count of the values kept counts the oldest segment, part of which may be
older than $T$, in proportion to its span, so it can be off by a few values; the CSV itself takes exactly the records
within $T$. A new data folder and Clear CSV start the log again; the files left by an earlier run of the gateway are
deleted when the log is first used, so the log does not survive a restart of the gateway. If a file cannot be created
or written, the gateway stops writing, the state's `error` says why, and Save CSV writes the hour the page holds.

*Table 111. A record of the meters log, 24 bytes, little-endian.*

| Bytes | Field | Meaning |
|---|---|---|
| 0–7 | time | seconds since 1970, UTC, as a 64-bit float |
| 8–15 | value | the value in full-scale terms (dBFS, FS, ratio, dB, Hz, %), a 64-bit float; NaN for none |
| 16–19 | trace | the trace's number in the gateway's table of traces |
| 20–23 | padding | zero |

### 55.4 Save CSV from the log

The trend's Save CSV asks for `/api/trace/meters_log.csv`, which the gateway streams from the files in the columns the
page wrote before: `time_utc` (ISO 8601 with milliseconds), `seconds` from the first value with three decimals, the
trace's title in quotes, `value` and `unit`, the value written as JavaScript writes a number. Under physical units the
page adds, for each trace, the conversion it shows (a level plus the channel's offset, a value times its factor, or a
peak kept in dBFS shown as $10^{v/20}$ times the factor, with the unit shown) and the calibration in force, and the
gateway then writes the converted value and unit and three more columns, `value_fs`, `unit_fs` and `calibration`,
as the page's own file had them. The Files page's link to the log has no conversions, so its values stay in full-scale
terms. A trace that left the union keeps its rows, in full-scale terms if the page no longer names its conversion. A
gateway without the log, or one that cannot write it, leaves Save CSV to the hour the page holds, and the box says so.

### 55.5 The Meters page

Under the trend's tools a folding box, "Log for Save CSV", sets the length as "Kept by the gateway (h)", from 0.01 h to
1000 h, 10 h at the start, and gives the values kept, the traces logged now and the megabytes on disk, with a line of
its own for the gateway's reason when it cannot write. Next to Save CSV, Clear CSV asks "Delete the gateway's log behind
the trend's Save CSV (N values)? This cannot be undone." and adds that the trend plot is a separate buffer and keeps
its values; only Yes sends `log_clear`. The trend's Clear asks whether to clear the values of the trend plot and adds
that the gateway's log behind the trend's Save CSV is a separate buffer. The hover texts of Save CSV, Clear and Clear
CSV all say that the trend plot and the gateway's log are separate buffers, each keeping its own values.

### 55.6 What was checked

*Table 112. The checks of the meters log. All passed.*

| Check | Program | What it shows | Result |
|---|---|---|---|
| Numbers as JavaScript writes them | `meters_log_check` | String(x) for 12 values, from 0 and $-0$ to $10^{21}$ and $10^{-7}$ | All equal |
| A trace's value from its message | `meters_log_check` | RMS and peak in dBFS, crest in dB, the levels, a channel the message lacks, no level, a readout's measurements, which source feeds which reading | All as the page's rules give |
| The pages' traces | `meters_log_check` | Their union, a shared trace once, a closed page's traces leaving | As expected |
| The CSV | `meters_log_check` | Header and rows in full-scale terms; converted for dBV and dB SPL with the full-scale columns; a peak shown as a value | All equal to the page's format |
| Clear, the length, folders, errors | `meters_log_check` | Clear deferred while a download reads; 10 s kept of 30 s; another folder and an earlier run's files; a folder that cannot be written | As expected |
| The whole path in the gateway | `files_check` | The page's messages, the state's record (10 h at the start), the CSV over HTTP in full scale and converted, a closed page, Clear CSV, `log_s` | As expected |
| The Meters page | `meters_page_check` | The traces sent on connecting and on a change, the box with and without the log, Save CSV from the log, nothing kept, the error and the page's own hour, Clear CSV's question, No and Yes, the hours' clamp, the hover texts, the conversions under dBV | All 22 as expected |
| Every other gateway and page check | all | Nothing else changed | All passed, except two that need the engine's shared directory free while another engine held it |

Not checked: the log written by the running gateway from a live engine.

### 55.7 Choices made, which the user may change

*Table 113. The choices made in building the meters log.*

| Choice | Made | Other cases |
|---|---|---|
| What is logged | The trend's traces as the pages name them (the user's choice) | Every reading of the meter bank, independent of the pages |
| While no Meters page is open | No values: the bank follows the pages (the user's choice) | The bank kept running while logging |
| The time of a value | The gateway's clock when it builds the message | The engine's capture index of the interval |
| How often records are written | Every 10 s, or a tenth of the length | Shorter loses less at a crash |
| A restart of the gateway | The earlier run's files deleted | Kept, with the table of traces saved beside them |
| The count of values kept | The oldest segment counted by its span | Counted exactly, with a table of each segment's records |
