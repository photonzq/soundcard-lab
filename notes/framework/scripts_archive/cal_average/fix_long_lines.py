"""One-off edit after the first edits of plan Section 95: lines of calibration_check.cpp and calibration_page_check.js
longer than 120 characters wrapped (the code and the checks unchanged).

Argument: the repository root.
"""
import os
import sys


def fix(p, pairs):
    t = open(p, encoding="utf-8", newline="").read()
    crlf = "\r\n" in t
    t = t.replace("\r\n", "\n")
    for a, b in pairs:
        if t.count(a) != 1:
            sys.exit(f"{p}: expected one of {a[:60]!r}")
        t = t.replace(a, b)
    if crlf:
        t = t.replace("\n", "\r\n")
    open(p, "w", encoding="utf-8", newline="").write(t)


root = sys.argv[1]
fix(os.path.join(root, "gateway", "checks", "calibration_check.cpp"), [
    ("    // The averaged reading (plan Section 95): the newest N seconds, each read as one reading, and the mean of their rms\n"
     "    // values in FS (Eq. 356). The stand-in's newest second (frames 952 000 to 1 000 000) has the amplitude 0.125 and the\n"
     "    // seconds before it 0.25, so that the three means of Section 95.3 differ: the amplitude mean of two seconds is\n"
     "    // (0.25 + 0.125)/2 = 0.1875 FS peak, -14.540 dBFS; the power mean would read -14.082 dBFS and the dB mean -15.051.\n",
     "    // The averaged reading (plan Section 95): the newest N seconds, each read as one reading, and the mean of their\n"
     "    // rms values in FS (Eq. 356). The stand-in's newest second (frames 952 000 to 1 000 000) has the amplitude 0.125\n"
     "    // and the seconds before it 0.25, so that the three means of Section 95.3 differ: the amplitude mean of two\n"
     "    // seconds is (0.25 + 0.125)/2 = 0.1875 FS peak, -14.540 dBFS; the power mean would read -14.082 dBFS and the dB\n"
     "    // mean -15.051.\n"),
    ('            yyjson_val* r = d ? yyjson_obj_get(yyjson_obj_get(yyjson_doc_get_root(d), "calibration"), "reading") : nullptr;\n',
     '            yyjson_val* c = d ? yyjson_obj_get(yyjson_doc_get_root(d), "calibration") : nullptr;\n'
     '            yyjson_val* r = c ? yyjson_obj_get(c, "reading") : nullptr;\n'),
    ('        check_panel("averages 1 over the newest second, which did not clip: ok", "inputs", "input 2: -12.04*", "ok", "1");\n',
     '        check_panel("averages 1 over the newest second, which did not clip: ok", "inputs", "input 2: -12.04*", "ok",\n'
     '                    "1");\n'),
])
fix(os.path.join(root, "frontend", "checks", "calibration_page_check.js"), [
    ('''          page.sent.length === n && line("inputs").text ===
          "refused here: enter the Averages (s) under Input reading, a whole number from 1 to 10" && line("inputs").error
          ? 1 : 0, 1, 0);''',
     '''          page.sent.length === n && line("inputs").error && line("inputs").text ===
          "refused here: enter the Averages (s) under Input reading, a whole number from 1 to 10" ? 1 : 0, 1, 0);'''),
    ('''          headers("cal-inputs").join("|") === "Input||Reading|DMM (V rms)|Amplitude (V pp)||Factor|Full-scale sine" ? 1 : 0,
          1, 0);''',
     '''          headers("cal-inputs").join("|") ===
          "Input||Reading|DMM (V rms)|Amplitude (V pp)||Factor|Full-scale sine" ? 1 : 0, 1, 0);'''),
])
print("wrapped")
