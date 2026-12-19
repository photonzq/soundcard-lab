"""One-off edit after edit_files_check.py, gateway/checks/files_check.cpp: the refusal of a calibration file that does
not read compared by its beginning, of the reference's length; and the list of calibrations checked by name, since the
check's data folder already holds an earlier part's bench.json: both names, the file of another format left out, and
bench A's fields read from its own entry. Argument: the repository root.
"""
import os
import sys

p = os.path.join(sys.argv[1], "gateway", "checks", "files_check.cpp")
t = open(p, encoding="utf-8", newline="").read()
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")
pairs = [
    ('''    check_text("a calibration file that does not read: refused (HTTP status, message)",
               std::to_string(r.status) + " " + answer_field(r.body, "message").substr(0, 85),
               "400 Not uploaded: bad.json is a calibration file, but it does not read as a calibration file: ");''',
     '''    const std::string bad_ref = "400 Not uploaded: bad.json is a calibration file, but it does not read as a "
                                "calibration file: ";
    check_text("a calibration file that does not read: refused (HTTP status, the message's beginning)",
               (std::to_string(r.status) + " " + answer_field(r.body, "message")).substr(0, bad_ref.size()), bad_ref);'''),
    ('''    check_int("  calibrations: one, the file of another format left out", cals ? yyjson_arr_size(cals) : -1, 1);
    yyjson_val* c0 = cals ? yyjson_arr_get(cals, 0) : nullptr;''',
     '''    // the check's data folder holds an earlier part's bench.json besides
    std::string cal_names;
    yyjson_val* c0 = nullptr;
    if (cals) {
        size_t i, n;
        yyjson_val* it;
        yyjson_arr_foreach(cals, i, n, it) {
            cal_names += (cal_names.empty() ? "" : ", ") + str(get(it, "name"));
            if (str(get(it, "name")) == "bench A") c0 = it;
        }
    }
    check_text("  calibrations: by name without regard to case, the file of another format left out", cal_names,
               "bench, bench A");'''),
]
for a, b in pairs:
    if t.count(a) != 1:
        sys.exit(f"expected one of {a[:60]!r}")
    t = t.replace(a, b)
if crlf:
    t = t.replace("\n", "\r\n")
open(p, "w", encoding="utf-8", newline="").write(t)
print("fixed")
