"""Adds the CSV time lines (interfaces.md, Section 37) to the three page checks that read the pages' CSVs: the helpers
csvSplit and timeLinesOk (csv_time_helpers.js, beside this script) after each check's check() function, every split of
a CSV into lines taken after its time lines, and a check of the time lines at the first CSV of each. Each replacement
must match once, so the script stops on changed files.

    python page_checks_time_lines.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
CHECKS = ROOT / "frontend" / "checks"
HELPERS = (Path(__file__).resolve().parent / "csv_time_helpers.js").read_text(encoding="utf-8")


def edit(name, pairs):
    p = CHECKS / name
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{name}: found {s.count(old)} times, expected once: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print(f"{name}: {len(pairs)} replacements")


CHECK_FN = """    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value ${value}, reference ${reference}, error ${err}, tolerance ${tolerance}`);
}
"""

edit("fra_page_check.js", [
    ("""function checkText(name, value, reference) {
    const ok = value === reference;
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value "${value}", reference "${reference}"`);
}
""", """function checkText(name, value, reference) {
    const ok = value === reference;
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value "${value}", reference "${reference}"`);
}
""" + HELPERS),
    ("""        const lines = blob ? blob.text.split("\\r\\n") : [];
        checkText("the CSV's header", lines[0] || "",""",
     """        const parts = blob ? csvSplit(blob.text) : {time: [], rest: []}, lines = parts.rest;
        check("the CSV's time lines: written, ISO and Unix (interfaces.md, Section 37) (1 = yes)",
              timeLinesOk(parts.time, false), 1, 0);
        checkText("the CSV's header", lines[0] || "","""),
    ("""        const rlines = roomBlob ? roomBlob.text.split("\\r\\n") : [];""",
     """        const rlines = roomBlob ? csvSplit(roomBlob.text).rest : [];"""),
    ("""        checkText("Save: its header", blob ? blob.text.split("\\r\\n")[0] : "", "frequency_hz,gain_db,phase_deg");""",
     """        checkText("Save: its header", blob ? csvSplit(blob.text).rest[0] : "", "frequency_hz,gain_db,phase_deg");"""),
    ("""        $("hist-save-rel").dispatch("click");
        const lines = blob ? blob.text.split("\\r\\n") : [];""",
     """        $("hist-save-rel").dispatch("click");
        const lines = blob ? csvSplit(blob.text).rest : [];"""),
])

edit("meters_page_check.js", [
    (CHECK_FN + "\n// ---- a small document", CHECK_FN + HELPERS + "\n// ---- a small document"),
    ("""const csv = A.ev("trendCsv()").split("\\r\\n");""",
     """const csvParts = csvSplit(A.ev("trendCsv()")), csv = csvParts.rest;
check("CSV: the time lines, written and the first value's time as time zero (interfaces.md, Section 37) (1 = yes)",
      timeLinesOk(csvParts.time, true), 1, 0);"""),
    ("""const cCsv = C.ev("trendCsv()").split("\\r\\n");""", """const cCsv = csvSplit(C.ev("trendCsv()")).rest;"""),
    ("""const eCsv = E.ev("trendCsv()").split("\\r\\n").slice(1, -1).map(csvRow);""",
     """const eCsv = csvSplit(E.ev("trendCsv()")).rest.slice(1, -1).map(csvRow);"""),
    ("""const fsCsv = E.ev("trendCsv()").split("\\r\\n");""", """const fsCsv = csvSplit(E.ev("trendCsv()")).rest;"""),
])

edit("sweeps_page_check.js", [
    (CHECK_FN + "const yes = ", CHECK_FN + HELPERS + "const yes = "),
    ("""const csv = P.blobs.at(-1).text.split("\\r\\n");""",
     """const csvParts = csvSplit(P.blobs.at(-1).text), csv = csvParts.rest;
check("Save CSV: the time lines, written (interfaces.md, Section 37) (1 = yes)", timeLinesOk(csvParts.time, false), 1, 0);"""),
])
