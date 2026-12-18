"""frontend/checks/histogram_live_check.py, "clear: samples counted before Clear": the count before Clear covers about
1 s before Hold (the range set back, counting from there) and 1 s after it, Hold stopping the count in between; each
part loses up to one message interval (0.27 s at 3.75 messages a second) and the restart's latency. The check asked for
the full 2 s and so failed by timing alone: 1.89 s and 1.96 s on Windows, 1.80 s on Linux (2026-12-17). It now asks for
1.5 s, which still tells a count that restarted at Hold or at Hold off (at most about 1 s) from one that did not.
Usage: python edit_histogram_clear_margin.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/checks/histogram_live_check.py"
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")
old = """            check_at_least("clear: samples counted before Clear (count)", n_before, 2.0 * fs)"""
new = """            # about 1 s before Hold and 1 s after it, each short by up to a message interval and the restart's latency;
            # a count that restarted at Hold or Hold off would hold at most about 1 s
            check_at_least("clear: samples counted before Clear, 1 s before Hold and 1 s after it (count)", n_before,
                           1.5 * fs)"""
if s.count(old) != 1:
    raise SystemExit(f"{s.count(old)} occurrences of the Clear count check")
s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("frontend/checks/histogram_live_check.py edited;", "CRLF" if crlf else "LF")
