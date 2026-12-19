"""files.cpp: spectrum_csv_value moved out of the file's anonymous namespace, so that files_check links it (files.h
declares it). Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "gateway" / "src" / "files.cpp"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
a = "double spectrum_csv_value(double v, double shift, bool linear, bool signed_row) {"
b = "bool trace_spectrum(Trace* t, bool density, bool linear) {"
if s.count(a) != 1 or s.count(b) != 1:
    sys.exit("not found once")
i, j = s.index(a), s.index(b)
block = s[i:j].rstrip("\n")
s = s[:i] + "}  // namespace\n\n" + block + "\n\nnamespace {\n\n" + s[j:]
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("moved")
