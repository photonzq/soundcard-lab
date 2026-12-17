## 37. The absolute time in every CSV's header

A CSV's rows carry the program's own time: a stream's seconds from its start, a sweep's frequencies, or a trend's
seconds from its first value. To set a record beside another instrument's log, a thermometer or a second computer, a
reader needs the clock time as well; before this section a lock-in history carried none, and its clock had to be
guessed from the file's name (`gain_stability.md`, Section 8.1). Every CSV the program writes, by the gateway or by a
page, therefore states when it was written, and a time series also the absolute time of its time axis' zero
(`gateway/src/csv_time.h`, `csv_time.cpp`; `frontend/web/csvtime.js`).

### 37.1 The fields

Each time is given twice, to the millisecond and rounded the same way in both forms (Table 37.1).

*Table 37.1. The time fields of a CSV's header.*

| Field | Form | Meaning |
|---|---|---|
| `written` | ISO 8601 local time with its UTC offset, e.g. `2026-12-16T21:14:28.123-05:00` | When the file was written: the gateway's clock for a file from the gateway, the browser's for one a page builds |
| `written_unix` | Unix seconds (since 1970-01-01 00:00 UTC) with three decimals, e.g. `1797466468.123` | The same time |
| `time_zero` | ISO 8601 local time with its offset | The absolute time of the time axis' zero (`time_s = 0`, or `seconds = 0`); present only where Section 37.3 can give it |
| `time_zero_unix` | Unix seconds with three decimals | The same time; a row's absolute time is `time_zero_unix` plus its `time_s` |

The local time is the computer's time zone at that time, with the offset in force then, so a file written in summer
says `-04:00` where one written in winter says `-05:00`.

### 37.2 Where the fields go

**Trace CSVs.** Every CSV of `/api/trace/KEY.csv`, the lock-in history from disk and the CSVs of a snapshot come from
one writer (`files_data.cpp`, `trace_csv`), whose header has three comment lines: the title, the unit, and
`# info: {...}`. The times are keys of that JSON: `written` and `written_unix` are its last two keys, and a time
series' `time_zero` and `time_zero_unix` stand among the trace's own keys. The header keeps its three lines, so that a
reader that skips a fixed number of lines keeps working.

**Other CSVs** carry the fields as comment lines, `# written: ...`, `# written_unix: ...` and, for a time series,
`# time_zero: ...` and `# time_zero_unix: ...`:

- the Meters log from disk (`/api/trace/meters_log.csv`, `meters_log.cpp`) and the Meters page's own trend CSV
  (`meters.js`, `trendCsv`), alike, before the column header; their time zero is the first value's time, the zero of
  the `seconds` column, while each row's `time_utc` is already absolute;
- the impedance page's files: `/impedance/result.csv` among its other comment lines, `/impedance/ts.csv` after its title
  line, `/impedance/spot.csv` from the lock-in history on disk before its column header, with the history's time zero,
  and the page's own spot CSV with time zero `0`, since its `time_s` holds Unix seconds;
- the Calibration page's parts (`/calibration/PART.csv`): `outputs`, `inputs` and `spl` before their column header,
  which the program's readers skip (`cal_read_factors`, `cal_read_spl`, and the Python reference's `read_factors` and
  `read_spl`); a curve, `curve-N`, after its title line as `* ` lines, the comment mark of REW's calibration files,
  which REW and the program's curve reader ignore, since only lines that begin with a number are read;
- the pages' own CSVs: the FRA page's result, its relative curve, the synchronised sweep's harmonics and the room
  acoustics (`fra.js`), the Sweeps page's run (`sweeps.js`) and the Meters page's histogram (`histogram.js`), before
  their first line; none of these is a time series, so they carry the written time only.

Files that are not CSV keep their own form: the ZMA file, the WAV and RF64 recordings (whose own headers keep their
start), and the JSON files, whose times are their own (`saved_at` and `measured_at` of an impedance set, `created` and
`date` of a calibration file, `time_utc` of a snapshot).

### 37.3 How time zero is found

**The lock-in history.** Its time axis is the capture index over the capture rate (Section 16.2), so its time zero is
the absolute time of capture index 0. The capture stream's block records give it: each record's first frame carries
the performance counter's time of the packet, `qpc_100ns` (the time stamp of Section 27.2, 100-ns units of the
performance counter on Windows and of `CLOCK_MONOTONIC` on Linux). The gateway reads the counter and the precise
wall clock together and takes, from the newest record with a time stamp and without a gap or a time-stamp error,

$t_0 = t_\mathrm{UTC} - (c_\mathrm{now} - c_\mathrm{rec}) \times 10^{-7}\ \mathrm{s} - i_\mathrm{rec}/f_s$,

with $t_\mathrm{UTC}$ the wall clock, $c_\mathrm{now}$ and $c_\mathrm{rec}$ the counter now and at the record's first
frame, $i_\mathrm{rec}$ that frame's engine index and $f_s$ the capture rate (`csv_capture_time_zero`). It does so at
every addition of lock-in frames to the history (`files_lockin_history_add`). The history clears itself when a new
stream starts again from a lower index, so the time zero kept belongs to the history's stream; it stays after the
stream stops and is cleared with the history. A history on lock-in frame indices over the output rate, without the
capture rate, has none.

The impedance page's spot CSV from disk uses the same time zero, since its `time_s` is the history's.

**The scope.** The scope trace's time is measured from the trigger, and the sample at `first_index` lies at `x0`, so
its time zero is the capture's time zero plus `first_index` over the rate, less `x0`; for the triggered average, that
of its newest record.

**Not given.** The output's scope, whose time axis is on the output stream, which the gateway does not map; and every
trace on a frequency axis.

**How exact it is.** The counter's time stamps and the two clocks read together place time zero to well under a
millisecond for the frames near the newest. A frame earlier in a long record is placed by its index over the nominal
rate, so the difference between the interface's sample clock and the computer's clock adds up over the record: a
difference of 10 ppm over 10 h is $10 \times 10^{-6} \times 36\,000\ \mathrm{s} = 0.36$ s. The index counts the zeros
the engine writes for a gap, so a gap does not shift the later frames.

### 37.4 Checks

CHECKS_PARAGRAPH
