"""Fixes two expectations of gateway/checks/calibration_check.cpp after the first run of plan Section 95.11's checks:
the 10 ppm case's tolerance, which the stand-in's float32 samples set (each 1 s block repeats the same 48 sample values
1000 times, so their rounding does not average away and moves the two seconds' ratio by a few 1e-9), and the clipped
reading's reply, in which the standard error now stands before "; the input clipped". Argument: the repository root."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "gateway/checks/calibration_check.cpp"
t = p.read_text(encoding="utf-8")
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")
pairs = [
    ('        // A newest second 10 ppm stronger than the one before: the two values lie 5 ppm either side of their mean,\n'
     '        // so the standard error is 1e-5 / 2 / (1 + 0.5e-5), which the reply gives as 5 ppm, two digits\n',
     '        // A newest second 10 ppm stronger than the one before: the two values lie 5 ppm either side of their mean,\n'
     '        // so the standard error is 1e-5 / 2 / (1 + 0.5e-5), which the reply gives as 5 ppm, two digits. The\n'
     '        // stand-in\'s samples are float32: each block repeats the same 48 sample values 1000 times, so their\n'
     '        // rounding does not average away and moves the two seconds\' ratio by a few 1e-9 (3.2e-9 measured).\n'),
    ('                  1e-5 / 2.0 / (1.0 + 0.5e-5), 1e-9);\n',
     '                  1e-5 / 2.0 / (1.0 + 0.5e-5), 1e-8);\n'),
    ('                   cal_panel("inputs", "text").find("readings of 1 s; the input clipped") != std::string::npos, true);\n',
     '                   cal_panel("inputs", "text").find("readings of 1 s, standard error 333333 ppm; the input clipped") !=\n'
     '                       std::string::npos,\n'
     '                   true);\n'),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:60]
    t = t.replace(old, new)
if crlf:
    t = t.replace("\n", "\r\n")
p.write_bytes(t.encode("utf-8"))
print("calibration_check.cpp fixed")
