"""The generator filter's length checks in engine/diagnostics/command_checks.cpp after any number of taps became
allowed (plan Section 62): an even length passes the length rule (10 taps, of which taps 8 and 9 are not staged, are
refused only as not staged, so slot 4 keeps its filter), and 4097 taps are refused with the new text. Run once from
the repository's root."""
from pathlib import Path

p = Path("engine/diagnostics/command_checks.cpp")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
a = '''    check("4 taps (even)",
          said(gf_bank_apply(&b, q, &staging, 4, fs, 1, 8, 0, 4, false, true, &code), "taps: 0 or odd, at most 4095"), 1,
          0);
    check("4097 taps",
          said(gf_bank_apply(&b, q, &staging, 4, fs, 1, 8, 0, 4097, false, true, &code), "taps: 0 or odd, at most 4095"),
          1, 0);'''
b = '''    // any number of taps (plan Section 62): 10, of which 8 and 9 are not staged, passes the length rule and is
    // refused only as not staged, so slot 4 keeps its filter
    check("10 taps (even): refused only as not staged",
          said(gf_bank_apply(&b, q, &staging, 4, fs, 1, 8, 0, 10, false, true, &code), "not all staged under this load"),
          1, 0);
    check("4097 taps",
          said(gf_bank_apply(&b, q, &staging, 4, fs, 1, 8, 0, 4097, false, true, &code), "taps: 0 to 4095"), 1, 0);'''
assert s.count(a) == 1
s = s.replace(a, b)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("patched", p)
