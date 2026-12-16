"""interfaces.md for the FRA history's own numbering (the user's choice): the entry's number `no`, one above the largest
number in the list when it arrives, so that a deleted measurement's number can come again; the measurement named by it
in the list, the readout, the result line ("Measurement N") and every file the page saves of it (fra-N.csv,
fra-N-partial.csv, fra-N-gated.csv, fra-N-re-M.csv, fra-N-harmonics.csv, fra-N-room.csv, fra-N-impulse.wav). Each anchor
must occur exactly once; the file keeps its line ends.
Usage: python fra_history_numbering_notes.py <repository root>
"""
import sys
from pathlib import Path

NOTE = Path(sys.argv[1]) / "notes/framework/interfaces.md"

EDITS = [
    ("**Where it is kept.** Each measurement is an entry `{id, key, saved_at, result}` in the browser's IndexedDB, database\n"
     "`scm-fra-history`, object store `entries`, key path `id`: `id` a number of the page's own, `saved_at` when it first",
     "**Where it is kept.** Each measurement is an entry `{id, no, key, saved_at, result}` in the browser's IndexedDB,\n"
     "database `scm-fra-history`, object store `entries`, key path `id`: `id` a number of the page's own; `no` the\n"
     "measurement's number, which names it on the page, one above the largest number in the list when it arrives, so that\n"
     "the number of a deleted measurement can come again and the numbers have no gaps from deleted ones (the user's\n"
     "choice), the entries stored before numbers existed taking theirs once in the order they arrived; `saved_at` when it first"),
    ("it is shown; `#run method · inputs · time` (the date before the time when not today; \"· measuring\" or \"· incomplete\"",
     "it is shown; `#N method · inputs · time`, N its number (the date before the time when not today; \"· measuring\" or \"· incomplete\""),
    ("the frequency nearest the cursor's on its own frequencies, named by its run (`#21`) when several are shown, then H1 or\n"
     "H2, the unit once at the end.",
     "the frequency nearest the cursor's on its own frequencies, named by its number (`#3`) when several are shown, then H1\n"
     "or H2, the unit once at the end. The result line names the measurement picked last by its number, \"Measurement 3 ·\n"
     "…\", not by the engine's run, which the page no longer shows."),
    ("**The files.** Save writes the measurement picked last as `fra-run-<run>.csv` (`-partial` before `.csv` for a\n"
     "partial result, `-gated.csv` for an impulse measurement; Section 22.6 for the columns); the Save CSV button beside\n"
     "Run, which wrote the same file, is gone. Save norm. writes `fra-run-<run>-re-run-<ref run>.csv` with the columns `frequency_hz`, `gain_db_re_ref`,\n"
     "`gain_ratio_re_ref` and `phase_deg_re_ref`, H1 at the measurement's frequencies, empty where the reference has no value.",
     "**The files.** Every file the page saves of a measurement is named by its number N. Save writes the measurement picked\n"
     "last as `fra-N.csv` (`fra-N-partial.csv` for a partial result, `fra-N-gated.csv` for an impulse measurement; Section\n"
     "22.6 for the columns); the Save CSV button beside Run, which wrote the same file, is gone. Save norm. writes\n"
     "`fra-N-re-M.csv`, M the reference's number, with the columns `frequency_hz`, `gain_db_re_ref`, `gain_ratio_re_ref`\n"
     "and `phase_deg_re_ref`, H1 at the measurement's frequencies, empty where the reference has no value. The distortion\n"
     "plot's, the room results' and the impulse's files are `fra-N-harmonics.csv`, `fra-N-room.csv` and `fra-N-impulse.wav`;\n"
     "a run the history holds no entry for keeps `fra-run-` and the engine's run."),
    ("\"The average of the 5 periods measured is kept.\"). The history's Save (Section 30.6) names a partial result's file\n"
     "`fra-run-N-partial.csv`.",
     "\"The average of the 5 periods measured is kept.\"). The history's Save (Section 30.6) names a partial result's file\n"
     "`fra-N-partial.csv`, N the measurement's number."),
    ("message/window line, and its own **Save CSV** (`fra-run-<run>-room.csv`, one row per band). In stepped mode the panel is",
     "message/window line, and its own **Save CSV** (`fra-N-room.csv`, N the measurement's number in the history, Section\n"
     "30.6; one row per band). In stepped mode the panel is"),
]


def main():
    raw = NOTE.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in EDITS:
        assert t.count(old) == 1, old[:80]
        t = t.replace(old, new)
    NOTE.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("done:", len(EDITS), "edits")


if __name__ == "__main__":
    main()
