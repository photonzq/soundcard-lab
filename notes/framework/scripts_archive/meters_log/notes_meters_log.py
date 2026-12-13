"""The notes of the Meters trend's log (plan Section 55) and of the lock-in CSV in shorter digits (Section 54).

framework_plan.md: Section 55 from section55.md beside this script, before the References; in Section 54, the CSV's row
length and sizes with the shortest 32-bit digits (Eq. 224: 35.9 B, measured by fig_lockin_history.py), the disk CSV's
calibrated columns, the checks added and the choice made. interfaces.md: the `meters` message's log fields, the trend's
Save CSV and Clear in Section 19.4, a new Section 19.5 on the log, and the lock-in CSV's digits and calibration in
Section 8.2. Code comments that named interfaces Section 19.7 now name 19.5.

Run from the repository's root:  python notes/framework/scripts_archive/meters_log/notes_meters_log.py
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
NOTES = ROOT / "notes" / "framework"


def edit(path, pairs):
    s = path.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        assert s.count(old) == 1, (path.name, old[:90])
        s = s.replace(old, new)
    path.write_bytes(s.encode("utf-8"))
    print("edited", path.relative_to(ROOT))


# ---- the plan --------------------------------------------------------------------------------------------------------
plan = NOTES / "framework_plan.md"
text = plan.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in text else "\n"
if "## 55. " not in text:
    section = (HERE / "section55.md").read_text(encoding="utf-8").strip("\n").replace("\n", nl)
    anchor = nl + "## References" + nl
    assert text.count(anchor) == 1
    text = text.replace(anchor, nl + section + nl + anchor, 1)
    plan.write_bytes(text.encode("utf-8"))
    print("Section 55 inserted")

edit(plan, [
    (r"""B_{\mathrm{csv}} = \bar L \times T f_{\mathrm{out}} , \qquad \bar L = 53.5\ \mathrm{B} \ \text{for one demodulator} , \tag{224}""",
     r"""B_{\mathrm{csv}} = \bar L \times T f_{\mathrm{out}} , \qquad \bar L = 35.9\ \mathrm{B} \ \text{for one demodulator} , \tag{224}"""),
    ("""gateway formats them (the time, then X and Y as the shortest decimal of each 32-bit value widened to a 64-bit number,
which takes up to 20 characters). A history of 10 h of one demodulator is a CSV of $53.5 \\times 3.6 \\times 10^{6} =
1.9 \\times 10^{8}$ B, 193 MB, and one of 1000 h is 19 GB. Figure 152 shows the four sizes against $T$. The files""",
     """gateway formats them (the time, then X and Y in the shortest digits that read back to each 32-bit value, Section
54.4; written in full, as the 64-bit number each value widens to, a row would take 53.5 B). A history of 10 h of one
demodulator is a CSV of $35.9 \\times 3.6 \\times 10^{6} = 1.29 \\times 10^{8}$ B, 129 MB, and one of 1000 h is 12.9 GB.
Figure 152 shows the four sizes against $T$. The files"""),
    ("""`kept_in` in place of `kept_at_most`. The second pass writes the rows in pieces of about 1 MB, so that the gateway""",
     """`kept_in` in place of `kept_at_most`, and the calibration as files_traces adds it to the memory trace: its info, and
for each demodulator with a factor the columns `X1_V`, `Y1_V`, … of $(X + jY)\\,h$ in V rms. The values are written in
the shortest digits that read back to each 32-bit value (0.1 rather than 0.10000000149011612), from the files as from
the memory trace, the user's choice; a history with calibrated columns is written in full digits, as calexport.cpp
marks such a trace 64-bit. The second pass writes the rows in pieces of about 1 MB, so that the gateway"""),
    ("""| A folder that cannot be written | `lockin_disk_check` | An error said, no view | As expected |""",
     """| A folder that cannot be written | `lockin_disk_check` | An error said, no view | As expected |
| Rows from disk against the memory trace's, through calexport_annotate and trace_csv | `lockin_disk_check` | Equal without a calibration (shortest 32-bit digits) and with demodulator 1's factor (full digits and X1_V, Y1_V) | 100 rows equal in both |
| The length at the start | `files_check` | The state's `history_s` before any page set it | 36 000 s, 10 h |"""),
    ("""| The values in the CSV | The 64-bit decimal of each 32-bit value, as the memory trace writes | The shortest decimal of the 32-bit value, about half the size |""",
     """| The values in the CSV | The shortest digits that read back to each 32-bit value (the user's choice): rows of 35.9 B for one demodulator, a third shorter; full digits with calibrated columns | The 64-bit decimal of each value, 53.5 B a row |"""),
])

# ---- the interfaces --------------------------------------------------------------------------------------------------
ifc = NOTES / "interfaces.md"
edit(ifc, [
    ("""| `meters` | `interval_s` (the update interval in s, 0.001 or more; 0 switches the meters off): code 80; or `action` `reset`: code 81.""",
     """| `meters` | `interval_s` (the update interval in s, 0.001 or more; 0 switches the meters off): code 80; or `action` `reset`: code 81; or `log_traces` (the page's trend traces, each `key`, `reading`, `ch`, `unit`, `weighting`, `time`, `title`), `log_s` (the length of the gateway's log, s, 10 to 3 600 000) or `log_clear` (true: delete the log), Section 19.5."""),
    ("""traces; Save CSV writes every value as a file from the browser, one row per value in time order (`time_utc`, `seconds`
from the first value, the trace in words, `value`, `unit`).""",
     """plot's values, after asking; Save CSV downloads the gateway's log of the trend's traces (Section 19.5), one row per
value in time order (`time_utc`, `seconds` from the first value, the trace in words, `value`, `unit`), or, from a
gateway without the log, writes the hour the page holds as a file from the browser."""),
    ("""says nothing on success; the plot's margins hold its tick labels.

## 20. The input filter""",
     """says nothing on success; the plot's margins hold its tick labels.

### 19.5 The trend's log kept by the gateway

The gateway program logs the Meters trend's traces to disk for Save CSV (framework_plan.md, Section 55;
`gateway/src/meters_log.h`); the check programs leave it off. Each Meters page sends `{type: "meters", log_traces}`
when it connects and whenever its traces change; the gateway logs the union of the traces of the pages open, and a
closed page's traces leave it. Each meters message and each readout the gateway builds gives every trace it feeds a
value, by the page's rules (an rms in dBFS as $20\\log_{10}(\\sqrt 2\\, x)$, a peak as $20\\log_{10} x$, the crest
factor in dB as $20\\log_{10} x$, none where the message has none), stamped with the gateway's clock in UTC. The bank
follows the pages (Section 19.3), so the log has values only while a Meters page is open. The values go to segment
files `seg-N.mlg` in a folder `meters_log` of the data folder, 24-byte records (time, value in full-scale terms,
trace), for a length of 10 s to 1000 h, 10 h at the start (`log_s`), whole segments older than it deleted; a new data
folder, `log_clear` and an earlier run's files start it again. The state carries `meters_log`: `seconds`, `kept`
(the values within the length; the oldest segment counted by its span), `bytes` on disk, `traces` logged now and
`error` (why it is not being written, or empty).

`GET /api/trace/meters_log.csv` streams the log in the page's columns: `time_utc` (ISO 8601 with milliseconds),
`seconds` (from the first value, three decimals), the trace's title in quotes, `value` (as JavaScript writes a
number) and `unit`, in full-scale terms. With `conv`, a JSON list of `{key, unit, a, b, exp}` (the value shown is
$10^{v/20}\\,a$ with `exp`, else $v\\,a + b$, in `unit`), and `cal`, the calibration's description, the page under
physical units gets the converted value and unit and three more columns, `value_fs`, `unit_fs` and `calibration`. It
answers 404 while the log holds nothing or cannot be written. The Files page lists the log as "Trend log" (no
conversions). The page's trend plot keeps its own hour: Save CSV and Clear CSV act on the gateway's log, the trend's
Clear on the plot, and the hover texts of all three say that the two are separate buffers. Clear CSV asks first and
sends `log_clear`; the box "Log for Save CSV" sends `log_s` in seconds from hours, 0.01 to 1000.

## 20. The input filter"""),
    ("""  The Lock-in page's strip chart keeps its own points in the browser. Save CSV and Clear CSV act on the gateway's
  history only, and the hover texts of both say that the two are separate buffers.""",
     """  The Lock-in page's strip chart keeps its own points in the browser. Save CSV and Clear CSV act on the gateway's
  history only, and the hover texts of both say that the two are separate buffers. The CSV, from memory as from disk,
  writes each 32-bit value in the shortest digits that read back to it (`repr_float32`); with a calibration, the
  columns `X1_V`, `Y1_V`, … of $(X + jY)\\,h$ in V rms follow, and the whole trace is then written in full digits."""),
])

# ---- code comments that named interfaces Section 19.7 ------------------------------------------------------------------
for rel in ["gateway/src/meters_log.h", "gateway/src/meters.cpp", "frontend/web/meters.js",
            "notes/framework/scripts_archive/meters_log/page_meters_log.py"]:
    p = ROOT / rel
    s = p.read_bytes().decode("utf-8")
    if "Section 19.7" in s:
        p.write_bytes(s.replace("interfaces.md, Section 19.7", "interfaces.md, Section 19.5")
                       .replace("interfaces.md, Section\n// 19.7", "interfaces.md, Section\n// 19.5")
                       .replace("interfaces.md, Section\r\n// 19.7", "interfaces.md, Section\r\n// 19.5").encode("utf-8"))
        print("19.7 -> 19.5 in", rel)
