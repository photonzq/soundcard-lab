"""Plain checks of ../lockin_temperature.py's clock (interfaces.md, Section 37): header_time_zero reads time_zero_unix
from a lock-in CSV's info line, gives None for an older file without it, and end_from_name reads the save time from the
file's name. The files are small synthetic ones in a temporary folder.

    python check_lockin_temperature_clock.py
"""
import datetime as dt
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lockin_temperature import end_from_name, header_time_zero  # noqa: E402

failed = 0


def check(name, value, reference):
    global failed
    ok = value == reference
    failed += not ok
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value!r}, reference {reference!r}")


with tempfile.TemporaryDirectory() as tmp:
    new = Path(tmp) / "lockin_stream-20261217-090000.csv"
    new.write_text('# Lock-in history\n# unit: FS rms\n# info: {"sample_rate": 10, "time_zero": '
                   '"2026-12-17T08:00:00.500-05:00", "time_zero_unix": 1797512400.5, "written": '
                   '"2026-12-17T09:00:00.000-05:00", "written_unix": 1797516000.0}\ntime_s,X1,Y1\n1.0,0.5,0.0\n',
                   encoding="utf-8")
    old = Path(tmp) / "lockin_stream-20261216-211428.csv"
    old.write_text('# Lock-in history\n# unit: FS rms\n# info: {"sample_rate": 10}\ntime_s,X1,Y1\n1.0,0.5,0.0\n',
                   encoding="utf-8")
    check("a new file: time_zero_unix from the info line", header_time_zero(new), 1797512400.5)
    check("an older file: no time zero", header_time_zero(old), None)
    check("the file name's time", end_from_name(old), dt.datetime(2026, 12, 16, 21, 14, 28))
print("all checks passed" if not failed else f"{failed} checks failed")
sys.exit(1 if failed else 0)
