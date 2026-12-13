r"""Follow-up to series_age_gateway.py: the report's search text in queue_check's twelfth group kept its escaped quotes
(the edit script's string had dropped the backslashes), and the group's long lines wrapped. Run once from the
repository's root:

    python notes/framework/scripts_archive/perf/series_age_check_fix.py"""
from pathlib import Path

p = Path.cwd() / "gateway/checks/queue_check.cpp"
s = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
pairs = [
    ('    check_int("age 2 s, taken at 5 s: time series left (put at 3, 3.5, 4 and 4.5 s)", '
     'static_cast<long long>(series.size()), 4);',
     '    check_int("age 2 s, taken at 5 s: time series left (put at 3, 3.5, 4 and 4.5 s)",' + nl +
     '              static_cast<long long>(series.size()), 4);'),
    ('    check_int("age 2 s: the must-deliver message and the state kept, whatever their age", '
     'static_cast<long long>(others.size()), 2);',
     '    check_int("age 2 s: the must-deliver message and the state kept, whatever their age",' + nl +
     '              static_cast<long long>(others.size()), 2);'),
    ('    check_bool("age 2 s: the report names the lock-in stream", '
     'rep.find(""lockin_stream":{"messages":6") != std::string::npos,' + nl + '               true);',
     '    check_bool("age 2 s: the report names the lock-in stream",' + nl +
     r'               rep.find("\"lockin_stream\":{\"messages\":6") != std::string::npos, true);'),
    ('    check_int("rows at a rate: it carries the break flag (the rows before it were dropped)", '
     'flags.empty() ? -1 : flags.front(), 1);',
     '    check_int("rows at a rate: it carries the break flag (the rows before it were dropped)",' + nl +
     '              flags.empty() ? -1 : flags.front(), 1);'),
]
for a, b in pairs:
    if s.count(a) != 1:
        raise SystemExit(f"{s.count(a)} matches for: {a[:80]}")
    s = s.replace(a, b)
p.write_bytes(s.encode("utf-8"))
print("edited", p)
