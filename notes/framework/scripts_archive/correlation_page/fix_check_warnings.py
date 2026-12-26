r"""MSVC's /W4 warnings C4244 ("conversion from '_Ty' to 'double', possible loss of data") in
gateway/checks/correlation_check.cpp, the only warnings of a full Windows build with the checks, as another session
reported them: the int64 values of a sent command's iargs, passed straight to check_num(name, double v, double ref,
double tol). Each such argument is cast with static_cast<double>, exact for these small values. An int64 overload of
check_num would be shorter but could make calls with two integer arguments ambiguous, so the casts are written out.
Idempotent: an expression already cast is left as it is. The file keeps its line endings.

Usage: python fix_check_warnings.py <repository root>"""
import re
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "gateway" / "checks" / "correlation_check.cpp"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
text = raw.replace("\r\n", "\n")
before = text

# sent[k].iargs[i] passed as a check_num argument: cast unless already cast
text = re.sub(r"(?<!static_cast<double>\()(sent\[\d\]\.iargs\[\d\])", r"static_cast<double>(\1)", text)
# the guarded forms: sent.empty() ? -1 : <the last command's value>, cast whole
for expr in (r"sent\.back\(\)\.iargs\[\d\]", r"sent\.back\(\)\.code \* 10 \+ sent\.back\(\)\.iargs\[\d\]"):
    text = re.sub(r"(?<!static_cast<double>\()(sent\.empty\(\) \? -1 : " + expr + r")(?=[,\n])",
                  r"static_cast<double>(\1)", text)

# the five call lines the casts took past 120 columns, wrapped after the name
REFLOW = [
    ('        check_num("  the load number, code 24\'s", static_cast<double>(sent[1].iargs[2]), '
     'static_cast<double>(sent[0].iargs[1]), 0);\n',
     '        check_num("  the load number, code 24\'s", static_cast<double>(sent[1].iargs[2]),\n'
     '                  static_cast<double>(sent[0].iargs[1]), 0);\n'),
    ('    check_num("  and the records as they are again", static_cast<double>(sent.empty() ? -1 : sent.back().iargs[3]), '
     '1 | 1 << 1 | 8 | 1 << 4,\n              0);\n',
     '    check_num("  and the records as they are again",\n'
     '              static_cast<double>(sent.empty() ? -1 : sent.back().iargs[3]), 1 | 1 << 1 | 8 | 1 << 4, 0);\n'),
    ('    check_num("input 2 made active: sent again with three entries", '
     'static_cast<double>(sent.empty() ? -1 : sent.back().iargs[1]), 3, 0);\n',
     '    check_num("input 2 made active: sent again with three entries",\n'
     '              static_cast<double>(sent.empty() ? -1 : sent.back().iargs[1]), 3, 0);\n'),
    ('    check_num("the input down to two channels: sent again without in1-in3", '
     'static_cast<double>(sent.empty() ? -1 : sent.back().iargs[1]),\n              2, 0);\n',
     '    check_num("the input down to two channels: sent again without in1-in3",\n'
     '              static_cast<double>(sent.empty() ? -1 : sent.back().iargs[1]), 2, 0);\n'),
    ('    check_num("clear: code 26, 0", static_cast<double>(sent.empty() ? -1 : sent.back().code * 10 + '
     'sent.back().iargs[0]),\n              CMD_CORR_AVERAGE * 10 + 0, 0);\n',
     '    check_num("clear: code 26, 0",\n'
     '              static_cast<double>(sent.empty() ? -1 : sent.back().code * 10 + sent.back().iargs[0]),\n'
     '              CMD_CORR_AVERAGE * 10 + 0, 0);\n'),
]
for long_form, wrapped in REFLOW:
    if long_form in text:
        text = text.replace(long_form, wrapped)
    elif wrapped not in text:
        raise SystemExit("correlation_check.cpp: a call to wrap is in neither form:\n" + wrapped)

if text == before:
    print("correlation_check.cpp: the casts are there already")
else:
    p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("correlation_check.cpp: casts added")
