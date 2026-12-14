"""Notes of the meters going on without a page while the trend's log is saved: plan Section 55.2's last sentence, Table
113's row "While no Meters page is open" (the user's later choice), a new Section 56.4 and Table 114's rows;
interfaces.md Sections 19.3 and 19.5; the archive's rows. Each anchor must occur exactly once; the files' line endings
are kept. Argument: the repository root.

    python notes_meters_keep_bank.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()


def edit(rel, pairs):
    path = ROOT / rel
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: anchor found {n} times: {old[:80]!r}")
        t = t.replace(old, new)
    path.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


PLAN = [
    ("""clock when it arrived; the two differ by the time the message takes to reach the page. As before, the meter bank runs
only while a page shows the meters (interfaces.md, Section 19.3), and the readout is built only while a page asks for
it, so the log has values only while a Meters page is open.""",
     """clock when it arrived; the two differ by the time the message takes to reach the page. The meter bank runs while a
page shows the meters (interfaces.md, Section 19.3), and the readout is built while a page asks for it; while the log
is being saved, both also go on with every page closed, for the traces of the last page that closed (Section 56.4)."""),
    ("""| While no Meters page is open | No values: the bank follows the pages (the user's choice) | The bank kept running while logging |""",
     """| While no Meters page is open | The bank and the readout kept running while saving, for the last page's traces (the user's later choice, Section 56.4) | No values: the bank follows the pages (the first choice) |"""),
    ("""| Every other gateway and page check | all | Nothing else changed | All passed |

Not checked: the buttons with the running gateway and a live engine.

## 57.""", """| Held traces (Section 56.4) | `meters_log_check` | The last page's traces held while saving and logged on (a meters message and a readout each write a value); a page's list taking over; Stop saving dropping them; a page closing while not saving, or while another shows traces, taking its traces out | As expected |
| The bank kept on (Section 56.4) | `meters_check` | Saving with the last page closed: no code 80 (the bank stays on) and its new interval read; Stop saving with no page: the bank and the harmonics off | As expected |
| The message's path (Section 56.4) | `files_check` | The last page closed while saving: its traces held; a page's own list taking over | As expected |
| Every other gateway and page check | all | Nothing else changed | All passed |

Not checked: the buttons with the running gateway and a live engine.

### 56.4 Saving keeps the meters running with every page closed

The lock-in's history fills whether or not a page is open, since the gateway reads the lock-in's results in its main
loop. The Meters trend's log did not: the gateway switched the meter bank off while no page showed the meters, built
the readout only while a page asked for it, and took a closed page's traces out of the log, so closing the Meters page
ended the recording. The user asked that saving go on regardless. While saving is on:

- the last page with trend traces that closes leaves its traces in the log, held for it, and the gateway logs them on;
  a page that opens again and sends its traces takes over from the held ones, and Stop saving drops them;
- the meter bank stays on while a trace logged now takes its values from the meters (a reading of the meters slot or a
  sound level), and the readout is built while one takes them from it (a measurement of the spectrum or the waveform),
  with or without a page;
- a page that closes while another still shows trend traces takes its own out of the log, as before.

With saving off, nothing changes: the bank follows the pages, and a closed page's traces leave the log. The bank
running without a page costs the engine what it costs with a page, 5.5 % of its time on a mini PC at default
settings (interfaces.md, Section 19.3), for as long as saving is on. Table 114's rows marked Section 56.4 give the
checks; the gateway with a live engine and every page closed is not checked yet (the user tests it later).

## 57."""),
]

INTERFACES = [
    ("""measured on a mini PC at default settings with only the main page open. The gateway therefore switches the bank off with
code 80 and 0 while no page shows the meters view (Section 8, `views`), and on again with the page's interval when one
does;""", """measured on a mini PC at default settings with only the main page open. The gateway therefore switches the bank off with
code 80 and 0 while no page shows the meters view (Section 8, `views`) and the trend's log is not being saved with a
trace the meters feed (Section 19.5), and on again with the page's interval when one does or saving needs it;"""),
    ("""value, by the page's rules (an rms in dBFS as $20\\log_{10}(\\sqrt 2\\, x)$, a peak as $20\\log_{10} x$, the crest
factor in dB as $20\\log_{10} x$, none where the message has none), stamped with the gateway's clock in UTC. The bank
follows the pages (Section 19.3), so the log has values only while a Meters page is open.""",
     """value, by the page's rules (an rms in dBFS as $20\\log_{10}(\\sqrt 2\\, x)$, a peak as $20\\log_{10} x$, the crest
factor in dB as $20\\log_{10} x$, none where the message has none), stamped with the gateway's clock in UTC. While
saving (`recording`), the last page with trend traces that closes leaves its traces in the log, held until a page sends
`log_traces` again or saving stops, and the gateway keeps the bank on (Section 19.3) and builds the readout for them
with or without a page; with saving off the bank follows the pages and a closed page's traces leave the log
(framework_plan.md, Section 56.4)."""),
]

ROWS = """

## Saving keeps the meters running with every page closed (`recording_optin/`, plan Section 56.4)

| Script | What it did | Status |
|---|---|---|
| `recording_optin/edit_meters_keep_bank.py` | While the trend's log is saved: the last page's traces held when it closes (`kMlogHeldPage`), `mlog_wants`, the meter bank wanted for them (`meters_wanted`), the readout built for them (`gw_core.cpp`); the Start saving button's hover text; comments. | Historical |
| `recording_optin/edit_meters_keep_bank_checks.py` | The checks: the held traces in `meters_log_check`, the bank staying on and going off in `meters_check`. | Historical |
| `recording_optin/notes_meters_keep_bank.py` | Plan Sections 55.2 and 56.4, Tables 113 and 114, interfaces Sections 19.3 and 19.5, these rows. | Historical |
"""


def main():
    edit("notes/framework/framework_plan.md", PLAN)
    edit("notes/framework/interfaces.md", INTERFACES)
    readme = ROOT / "notes" / "framework" / "scripts_archive" / "README.md"
    raw = readme.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n").rstrip("\n") + ROWS
    readme.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("scripts_archive/README.md: rows appended")


if __name__ == "__main__":
    main()
