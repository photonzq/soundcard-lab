"""Two findings of the end-to-end test (framework_plan.md, Section 36.8), fixed in both gateways where they apply.

1. A trace's CSV quoted no text: the meters table's quantity "harmonics: the fundamental, coherent" holds a comma, so
   its row had one field more than the header (/api/trace/meters.csv and a snapshot's meters.csv), in both gateways.
   Text fields (the header's column names and a table's text cells) are now quoted as Python's csv module does
   (QUOTE_MINIMAL: only a field holding a comma, a double quote, CR or LF, its quotes doubled):
   frontend/scm_client/datafiles.py (trace_csv) and gateway/src/files_data.cpp (trace_csv, with csv_escape of
   calibration_calc.cpp declared in calibration_calc.h).
2. The compiled gateway reported a stream's "wav_done" as 1 or null; the Python gateway reports the fraction of the WAV
   written (its length over the samples', at most 1) while the export runs (interfaces.md, Section 8.2):
   gateway/src/record_web.cpp (export_info).

Argument: the repository root.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def patch(rel, edits):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{rel}: expected one match, found {n}: {old[:60]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print(f"{rel}: {len(edits)} edits")


patch("frontend/scm_client/datafiles.py", [
    ('''def trace_csv(t):
    """A trace as CSV text: comment lines starting with '#' (title, unit, info as JSON), one header line, then one
    line per point (time or frequency, then one column per row of values) or per table row."""''',
     '''def _field(v):
    """A text field of a CSV line, quoted as the csv module does (QUOTE_MINIMAL): only when it holds a comma, a
    double quote, CR or LF, its double quotes doubled."""
    s = str(v)
    return '"' + s.replace('"', '""') + '"' if any(c in s for c in ',"\\r\\n') else s


def trace_csv(t):
    """A trace as CSV text: comment lines starting with '#' (title, unit, info as JSON), one header line, then one
    line per point (time or frequency, then one column per row of values) or per table row. Text fields are quoted
    when they hold a comma (a meters quantity does), so that every line has the header's width."""'''),
    ('''        out.write(",".join(t["columns"]) + "\\n")
        for row in t["rows"]:
            out.write(",".join(_num(v) if isinstance(v, (int, float)) or v is None else str(v) for v in row) + "\\n")''',
     '''        out.write(",".join(_field(c) for c in t["columns"]) + "\\n")
        for row in t["rows"]:
            out.write(",".join(_num(v) if isinstance(v, (int, float)) or v is None else _field(v) for v in row) + "\\n")'''),
    ('''    out.write(",".join([xname] + list(t["columns"])) + "\\n")''',
     '''    out.write(",".join([xname] + [_field(c) for c in t["columns"]]) + "\\n")'''),
])

patch("gateway/src/calibration_calc.h", [
    ('''std::string cal_write_curve(const std::vector<CalCurvePoint>& points, const std::string& title);''',
     '''std::string cal_write_curve(const std::vector<CalCurvePoint>& points, const std::string& title);

// A text field of a CSV line, quoted as Python's csv module does (QUOTE_MINIMAL): only when it holds a comma, a double
// quote, CR or LF, its double quotes doubled.
std::string csv_escape(const std::string& s);'''),
])

patch("gateway/src/files_data.cpp", [
    ('#include "record_files.h"\n', '#include "calibration_calc.h"\n#include "record_files.h"\n'),
    ('''        for (size_t c = 0; c < t.columns.size(); ++c) {
            if (c) s += ',';
            s += t.columns[c];
        }''',
     '''        // text fields quoted when they hold a comma (a meters quantity does), as datafiles.trace_csv does
        for (size_t c = 0; c < t.columns.size(); ++c) {
            if (c) s += ',';
            s += csv_escape(t.columns[c]);
        }'''),
    ('''                if (v.kind == CELL_TEXT) s += v.text;''',
     '''                if (v.kind == CELL_TEXT) s += csv_escape(v.text);'''),
    ('''    for (const auto& c : t.columns) s += "," + c;''',
     '''    for (const auto& c : t.columns) s += "," + csv_escape(c);'''),
])

patch("gateway/src/record_web.cpp", [
    ('''    if (ready && samples->size) jset_num(d, stream, "wav_done", 1);
    else jset_null(d, stream, "wav_done");''',
     '''    // the fraction written while the export runs: the WAV's length over the samples', at most 1 (datafiles.listing)
    if (wav && samples && samples->size)
        jset_num(d, stream, "wav_done", std::min(static_cast<double>(wav->size) / static_cast<double>(samples->size), 1.0));
    else jset_null(d, stream, "wav_done");'''),
])

# csv_escape lies in calibration_calc.cpp's anonymous namespace: it leaves it, so that the header's declaration is the
# one function (otherwise the calls there are ambiguous)
p = root / "gateway/src/calibration_calc.cpp"
s = p.read_text(encoding="utf-8")
start = s.index("std::string csv_escape(const std::string& s) {")
end = s.index("\n}\n", start) + 3
s = s[:start] + "}  // namespace\n\n" + s[start:end] + "\nnamespace {\n" + s[end:]
p.write_text(s, encoding="utf-8", newline="")
print("gateway/src/calibration_calc.cpp: csv_escape out of the anonymous namespace")
