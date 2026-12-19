"""One-off edit of the checks for plan Section 95.11, the averaged reading's standard error:
gateway/checks/calibration_check.cpp (the state's std_error and the reply's ppm for 2, 10 and 3 seconds, a small
spread of 5 ppm, none for one second) and frontend/checks/calibration_page_check.js (the reading's title with the
standard error, its formats, and none without it). Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    t = p.read_text(encoding="utf-8")
    crlf = "\r\n" in t
    t = t.replace("\r\n", "\n")
    for old, new in pairs:
        n = t.count(old)
        if n != 1:
            sys.exit(f"{rel}: expected 1 of {old[:70]!r}, found {n}")
        t = t.replace(old, new)
    if crlf:
        t = t.replace("\n", "\r\n")
    p.write_bytes(t.encode("utf-8"))
    print(rel, "edited")


edit("gateway/checks/calibration_check.cpp", [
    ('        check_panel("averages 2: the reply gives the mean and its readings", "inputs",\n'
     '                    "input 2: -14.540 dBFS at 1000.00 Hz, rms 0.132583 FS, the mean of 2 readings of 1 s", "ok", "1");\n',
     '        // The standard error of the mean (plan Section 95.10, Eq. 387, as decided in 95.11): the two values\n'
     '        // 0.25/sqrt(2) and 0.125/sqrt(2) lie 0.0625/sqrt(2) either side of their mean 0.1875/sqrt(2), so\n'
     '        // s = sqrt(2 (0.0625/sqrt(2))^2 / 1) = 0.0625 and s / (sqrt(2) x mean) = 0.0625 / 0.1875 = 1/3,\n'
     '        // 333 333 ppm, which the reply gives in whole ppm.\n'
     '        check_num("averages 2: the standard error of the mean, 1/3", reading_num("std_error"), 1.0 / 3.0, 1e-6);\n'
     '        check_panel("averages 2: the reply gives the mean, its readings and its standard error", "inputs",\n'
     '                    "input 2: -14.540 dBFS at 1000.00 Hz, rms 0.132583 FS, the mean of 2 readings of 1 s, "\n'
     '                    "standard error 333333 ppm", "ok", "1");\n'),
    ('        check_num("without averages: the state\'s reading names 1 average", reading_num("averages"), 1.0, 0.0);\n',
     '        check_num("without averages: the state\'s reading names 1 average", reading_num("averages"), 1.0, 0.0);\n'
     '        check_bool("without averages: no standard error (null in the state)", std::isnan(reading_num("std_error")),\n'
     '                   true);\n'
     '        check_bool("without averages: the reply gives none",\n'
     '                   cal_panel("inputs", "text").find("standard error") == std::string::npos, true);\n'),
    ('                  reading_num("x_rms_fs"), (9 * 0.25 + 0.125) / 10.0 / std::sqrt(2.0), 1e-5);\n',
     '                  reading_num("x_rms_fs"), (9 * 0.25 + 0.125) / 10.0 / std::sqrt(2.0), 1e-5);\n'
     '        // nine values 0.0125 above the mean of 0.2375 (peak) and one 0.1125 below: s = sqrt(0.0140625 / 9) =\n'
     '        // 0.0395285 and s / (sqrt(10) x 0.2375) = 1/19, 52 632 ppm\n'
     '        check_num("averages 10: the standard error of the mean, 1/19", reading_num("std_error"), 1.0 / 19.0, 1e-6);\n'
     '        check_bool("averages 10: the reply gives 52632 ppm",\n'
     '                   cal_panel("inputs", "text").find(", the mean of 10 readings of 1 s, standard error 52632 ppm") !=\n'
     '                       std::string::npos,\n'
     '                   true);\n'
     '        // A newest second 10 ppm stronger than the one before: the two values lie 5 ppm either side of their mean,\n'
     '        // so the standard error is 1e-5 / 2 / (1 + 0.5e-5), which the reply gives as 5 ppm, two digits\n'
     '        g_amp_after = 0.25 * (1.0 + 1e-5);\n'
     '        handle_cal(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"seconds":1.0,"averages":2})");\n'
     '        check_num("averages 2, 10 ppm apart: the standard error, 5 ppm", reading_num("std_error"),\n'
     '                  1e-5 / 2.0 / (1.0 + 0.5e-5), 1e-9);\n'
     '        check_bool("averages 2, 10 ppm apart: the reply gives 5 ppm",\n'
     '                   cal_panel("inputs", "text").find(", the mean of 2 readings of 1 s, standard error 5 ppm") !=\n'
     '                       std::string::npos,\n'
     '                   true);\n'
     '        // Three equal seconds: no spread beyond the arithmetic\'s rounding, given as less than 0.001 ppm\n'
     '        g_amp_after = 0.25;\n'
     '        handle_cal(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"seconds":1.0,"averages":3})");\n'
     '        check_num("averages 3 of equal seconds: the standard error below 1e-9", reading_num("std_error"), 0.0, 1e-9);\n'
     '        check_bool("averages 3 of equal seconds: the reply gives less than 0.001 ppm",\n'
     '                   cal_panel("inputs", "text").find("standard error less than 0.001 ppm") != std::string::npos,\n'
     '                   true);\n'),
])

edit("frontend/checks/calibration_page_check.js", [
    ('deliver(state(CAL));\n// The DMM\'s value in V pp (Eq. 359 of the plan)',
     '// The standard error of an averaged reading in its title, in ppm as the gateway\'s reply gives it (plan Section\n'
     '// 95.11): two digits, whole ppm from 99.5 up, "less than 0.001" below 0.001 ppm; none when the state has none.\n'
     'for (const [u, said] of [[3.14e-6, "3.1"], [1 / 3, "333333"], [9.96e-5, "100"], [1e-10, "less than 0.001"],\n'
     '                         [5e-8, "0.05"]]) {\n'
     '    deliver(state(Object.assign({}, CAL, {reading: Object.assign({}, CAL.reading, {averages: 5, std_error: u})})));\n'
     '    const want = `-12.500 dBFS, 0.167800 FS rms, the mean of 5 readings of 1 s, standard error ${said} ppm`;\n'
     '    check(`standard error ${u}: the title ends "${getById("cal-in-read-1").title.slice(-34)}" (1 = "${said} ppm")`,\n'
     '          getById("cal-in-read-1").title === want && getById("cal-in-read-1").textContent === "-12.500 dBFS" ? 1 : 0,\n'
     '          1, 0);\n'
     '}\n'
     'deliver(state(Object.assign({}, CAL, {reading: Object.assign({}, CAL.reading, {averages: 1, std_error: null})})));\n'
     'check(`one second, std_error null: no standard error in the title (1 = none)`,\n'
     '      getById("cal-in-read-1").title.includes("standard error") ? 0 : 1, 1, 0);\n'
     'deliver(state(CAL));\n// The DMM\'s value in V pp (Eq. 359 of the plan)'),
])
