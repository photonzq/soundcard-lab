"""The gateway's own model of the spectrum (processing.cpp, spectrum_configure) with the same ranges as the main
page's message (plan Section 57): overlap below 1, count up to 32 bits, time above 0, and the reference data's
configure case that asks for 524288 points, an overlap of 0.9 and 10^9 s now keeps them; the scope commands of the
reference data ask for 2 points a pixel of 5000 pixels, 10000, where the old 8192 points cut them. Run once from the
repository's root."""
import re
from pathlib import Path


def edit(rel, pairs, counts=None):
    p = Path(rel)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for i, (a, b) in enumerate(pairs):
        n = counts[i] if counts else 1
        assert s.count(a) == n, (rel, s.count(a), a[:70])
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


edit("gateway/src/processing.cpp", [
    ("""    if (!std::isnan(overlap) && overlap >= 0.0 && overlap <= 0.875 && overlap != s->overlap) {""",
     """    // the ranges of the main page's message (plan Section 57): overlap below 1, count 32 bits, time above 0
    if (!std::isnan(overlap) && overlap >= 0.0 && overlap < 1.0 && overlap != s->overlap) {"""),
    ("""    if (!std::isnan(count)) s->count = static_cast<int64_t>(clampd(std::trunc(count), 1.0, 1e7));
    if (!std::isnan(seconds)) s->seconds = clampd(seconds, 1e-3, 86400.0);""",
     """    if (!std::isnan(count)) s->count = static_cast<int64_t>(clampd(std::trunc(count), 1.0, 4294967295.0));
    if (!std::isnan(seconds)) s->seconds = clampd(seconds, 1e-9, 1e12);"""),
])
edit("gateway/checks/data/main_processing.json", [
    ('''{"channels": 2, "cfg": {"pair": [0, 2], "count": 0, "seconds": 1000000000.0, "overlap": 0.9, "nfft": 524288}, "nfft": 8192, "window": "flattop", "overlap": 0.5, "mode": "linear", "length_by": "unbounded", "count": 1, "seconds": 86400.0,''',
     '''{"channels": 2, "cfg": {"pair": [0, 2], "count": 0, "seconds": 1000000000.0, "overlap": 0.9, "nfft": 524288}, "nfft": 524288, "window": "flattop", "overlap": 0.9, "mode": "linear", "length_by": "unbounded", "count": 1, "seconds": 1000000000.0,'''),
])
edit("gateway/checks/data/main_processing.json", [
    ('''"mode": "peak", "length_by": "count", "count": 10000000, "seconds": 0.001, "cross": "off", "pair": [3, 1]}''',
     '''"mode": "peak", "length_by": "count", "count": 27000000, "seconds": 1e-09, "cross": "off", "pair": [3, 1]}'''),
])
p = Path("gateway/checks/data/main_gateway.json")
s = p.read_bytes().decode("utf-8")
new, n = re.subn(r'("iargs": \[\d+, 3, )8192(, 16776707\])', r'\g<1>10000\g<2>', s)
assert n == 4, n
p.write_bytes(new.encode("utf-8"))
print("edited", p, n)
edit("frontend/checks/page_logic_check.js", [
    ("a row per length, 1024 to 262144\", (tbl.match(/<tr data-n=/g) || []).length, 9, 0);",
     "a row per length, 1024 to 524288\", (tbl.match(/<tr data-n=/g) || []).length, 10, 0);"),
])
