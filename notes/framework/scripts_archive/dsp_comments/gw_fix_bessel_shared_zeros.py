"""Replaces genfilter_design.cpp's own Bessel zeros by filter_design.cpp's double-double ones (bessel_polynomial_zeros)."""
import re
import sys
from pathlib import Path
p = Path(sys.argv[1]) / "gateway" / "src" / "genfilter_design.cpp"
t = p.read_bytes().decode("utf-8")
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")
start = t.index("// The zeros of the ordinary Bessel polynomial y_n(x) = sum_k (n + k)! / ((n - k)! k! 2^k) x^k (scipy's _bessel_zeros):")
end_marker = "struct NormData {"
end = t.index(end_marker)
old_block = t[start:end]
assert old_block.count("static std::vector<GfComplex> bessel_zeros(int n) {") == 1
new_block = """// The zeros of the ordinary Bessel polynomial y_n come from filter_design.cpp's bessel_polynomial_zeros
// (filter_design.h): the starting points of Campos and Calderon, the Aberth-Ehrlich iteration and a Newton polish in
// which y_n is evaluated in double-double, then each zero made the mean of itself and its conjugate partner, as SciPy
// does (SciPy: _campos_zeros, _aberth and _bessel_zeros, _filter_design.py, lines 5130-5230, v1.18.1; filter_design.cpp
// derives each step). This file used to repeat that routine with the Newton polish in plain double, which limits the
// zeros to the rounding of y_n near them: a Python transcription of that routine, run against 40-digit roots of y_n
// (mpmath), left relative errors up to 2.2e-16 for n <= 3, 5.6e-16 for n = 4 and 5, 3.1e-15 for n = 6, 7.2e-15 for
// n = 7 and 2.5e-14 for n = 8, where the double-double polish ends at the zeros' double values. Both prototypes, the
// input filter's (filter_design.cpp, besselap_mag) and this one, now start from the same zeros.

"""
t = t[:start] + new_block + t[end:]
old_call = """    std::vector<GfComplex> z = bessel_zeros(n);
    for (const GfComplex& zi : z) p->push_back(1.0 / zi);"""
new_call = """    std::vector<GfComplex> z;
    if (!bessel_polynomial_zeros(n, &z)) {
        // An order outside 1 to 16 (n < 0 or n > 16; the designs ask for 1 to 8, kIfMaxOrder) or a failed root
        // finding: no poles and a gain that is not a number, so that whatever is built from it is not finite either
        // and cannot pass for a filter (before, a negative n made a vector of negative size).
        *k = NAN;
        return;
    }
    for (const GfComplex& zi : z) p->push_back(1.0 / zi);"""
assert t.count(old_call) == 1
t = t.replace(old_call, new_call)
inc_old = '#include "fft.h"\n'
assert t.count(inc_old) == 1
t = t.replace(inc_old, '#include "fft.h"\n#include "filter_design.h"\n')
p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
print("removed", old_block.count("\n"), "lines; genfilter_design.cpp edited")
