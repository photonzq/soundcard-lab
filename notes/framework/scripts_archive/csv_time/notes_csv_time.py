"""Inserts interfaces.md, Section 37 (the absolute time in every CSV's header) from section37.md before the
References, with its checks paragraph; adds a sentence to gain_stability.md, Section 8.1, that later lock-in files
carry their time zero; and adds the archive's rows for this folder's scripts and the changed lockin_temperature.py.
Refuses to run when Section 37 exists or the rows are there. Each passage must be found once, in the line ends the
file uses there.

    python notes_csv_time.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
FW = ROOT / "notes" / "framework"
HERE = Path(__file__).resolve().parent

CHECKS = (
    "`gateway/checks/csv_time_check.cpp` (25 checks: the ISO text at fixed offsets either side of UTC and in summer, "
    "the rounding to the millisecond, times before 1970, the Unix seconds' text, the header's lines in both comment "
    "marks, and the time zero of a block record, against Python's datetime and the arithmetic written out), "
    "`meters_log_check.cpp` (the Meters log's four time lines, its time zero the first value's time), `files_check.cpp` "
    "and `impedance_check.cpp` (every trace CSV's info and the sweep's CSV with the time of the check's clock at a fixed "
    "-05:00, in the reference data that `notes/framework/scripts_archive/csv_time/update_reference_data.py` updated), "
    "`frontend/checks/fra_page_check.js`, `meters_page_check.js` and `sweeps_page_check.js` (each page's CSV: its time "
    "lines, each ISO text reading back as its Unix seconds, and the rows after them as before), and "
    "`notes/framework/scripts_archive/csv_time/check_lockin_temperature_clock.py` (`lockin_temperature.py` takes the "
    "clock from a file's `time_zero_unix`, else from its name)."
)


def wrap(text, width=120):
    out, line = [], ""
    for word in text.split(" "):
        if line and len(line) + 1 + len(word) > width:
            out.append(line)
            line = word
        else:
            line = word if not line else line + " " + word
    out.append(line)
    return "\n".join(out)


def nl_of(text):
    return "\r\n" if "\r\n" in text else "\n"


# ---- interfaces.md, Section 37
iface = FW / "interfaces.md"
t = iface.read_bytes().decode("utf-8")
if "\n## 37. " in t:
    raise SystemExit("interfaces.md already has a Section 37")
nl = nl_of(t)
section = (HERE / "section37.md").read_text(encoding="utf-8").replace("\r\n", "\n")
section = section.replace("CHECKS_PARAGRAPH", wrap(CHECKS))
for ln in section.split("\n"):
    if len(ln) > 120 and not ln.startswith("|"):
        raise SystemExit(f"line over 120 characters: {ln[:60]!r}")
anchor = nl + "## References" + nl
if t.count(anchor) != 1:
    raise SystemExit("interfaces.md: the References heading was not found once")
t = t.replace(anchor, nl + section.rstrip("\n").replace("\n", nl) + nl + anchor)
iface.write_bytes(t.encode("utf-8"))
print("interfaces.md: Section 37 inserted")

# ---- gain_stability.md, Section 8.1: later files carry their time zero
gs = FW / "gain_stability.md"
g = gs.read_bytes().decode("utf-8")
gnl = nl_of(g)
old = ("**The clock.** The lock-in's file carries only the stream's time. Its name carries 21:14:28, the time the page saved"
       + gnl + "it, which is taken as the time of the last frame. The record then runs from 11:34:15 to 21:14:28.")
new = ("**The clock.** The lock-in's file carries only the stream's time. Its name carries 21:14:28, the time the page saved"
       + gnl + "it, which is taken as the time of the last frame. The record then runs from 11:34:15 to 21:14:28. A lock-in"
       + gnl + "file written since then carries the absolute time of its `time_s = 0` in its info line (`interfaces.md`,"
       + gnl + "Section 37), and `lockin_temperature.py` takes the clock from it.")
if g.count(old) != 1:
    raise SystemExit(f"gain_stability.md: the clock paragraph was found {g.count(old)} times, expected once")
gs.write_bytes(g.replace(old, new).encode("utf-8"))
print("gain_stability.md: Section 8.1's clock paragraph extended")

# ---- the archive's rows
ROWS = [
    "| `csv_time/section37.md` | The text of `../interfaces.md`, Section 37 (the absolute time in every CSV's header), "
    "as inserted with its checks paragraph. | Interfaces |",
    "| `csv_time/notes_csv_time.py` | Inserts Section 37, extends `../gain_stability.md`, Section 8.1, and adds these "
    "rows. Argument: the repository root. | Historical |",
    "| `csv_time/update_reference_data.py` | Updated the gateway checks' reference data for the time lines: each trace "
    "CSV's info line and the impedance sweep's CSV with the time of the check's clock at -05:00, each JSON file "
    "rewritten in its own form. Argument: the repository root. | Historical |",
    "| `csv_time/csv_time_helpers.js` | The page checks' helpers for the time lines, `csvSplit` and `timeLinesOk`, as "
    "`page_checks_time_lines.py` inserts them. | Historical |",
    "| `csv_time/page_checks_time_lines.py` | Put those helpers into `fra_page_check.js`, `meters_page_check.js` and "
    "`sweeps_page_check.js`, every split of a CSV after its time lines, and a check of the time lines. Argument: the "
    "repository root. | Historical |",
    "| `csv_time/check_lockin_temperature_clock.py` | Plain checks of `lockin_temperature.py`'s clock: "
    "`time_zero_unix` from a file's info line, none in an older file, the save time from a file's name. | Printed |",
]
readme = FW / "scripts_archive" / "README.md"
r = readme.read_bytes().decode("utf-8")
if "`csv_time/section37.md`" in r:
    raise SystemExit("README.md: the rows are there already")
rnl = "\r\n" if r.endswith("\r\n") else "\n"
r = r.replace("| `lockin_temperature.py` | The lock-in's levels and phases against a temperature log (`../gain_stability.md`, "
              "Section 8): the lock-in's means",
              "| `lockin_temperature.py` | The lock-in's levels and phases against a temperature log (`../gain_stability.md`, "
              "Section 8), the clock from the file's `time_zero_unix` where it has one (`../interfaces.md`, Section 37), "
              "else from its name: the lock-in's means", 1)
readme.write_bytes((r + rnl.join(ROWS) + rnl).encode("utf-8"))
print(f"README.md: {len(ROWS)} rows added")
