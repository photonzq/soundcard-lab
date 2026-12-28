"""dsp_checks' reference for the lock-in filter's settling time, brought to the exact value: a39b2600 computes the
settling of n cascaded first-order sections to 99 % as the Erlang quantile at startup, which for 4 poles is
10.045117514831617 time constants (SciPy 1.x, scipy.stats.gamma.ppf(0.99, 4), equal to scipy.special.gammaincinv(4,
0.99)), while the check kept the old constant 10.04512069, which was off by 3.2e-6 (framework_plan.md, Section 159.56).

Exact replacement, found once; a file that holds the new text already is left as it is. Line ends kept.

    python edit_settle_reference.py <repository root>
"""
import os
import sys

PATH = os.path.join(sys.argv[1], "engine/diagnostics/dsp_checks.cpp")
OLD = """        check("filter figures: settling to 99 % (s)", settle, 10.04512069 * 0.05, 1e-9);
"""
NEW = """        // the Erlang(4, 1) quantile at 0.99: scipy.stats.gamma.ppf(0.99, 4) = 10.045117514831617 time constants
        check("filter figures: settling to 99 % (s)", settle, 10.045117514831617 * 0.05, 1e-9);
"""
raw = open(PATH, "rb").read()
crlf = b"\r\n" in raw
text = raw.decode("utf-8").replace("\r\n", "\n")
if text.count(NEW) == 1 and OLD not in text:
    print("dsp_checks.cpp: the reference stands already")
    sys.exit(0)
if text.count(OLD) != 1:
    sys.exit(f"dsp_checks.cpp: the line occurs {text.count(OLD)} times, not once")
text = text.replace(OLD, NEW)
out = text.replace("\n", "\r\n") if crlf else text
open(PATH + ".tmp", "wb").write(out.encode("utf-8"))
os.replace(PATH + ".tmp", PATH)
print(f"dsp_checks.cpp: the settling reference is the exact quantile ({'CRLF' if crlf else 'LF'})")
