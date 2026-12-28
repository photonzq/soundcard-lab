"""Tidies after the Bessel zeros moved: removes genfilter_design.cpp's unused polyval_inc and updates two mentions."""
import sys
from pathlib import Path
root = Path(sys.argv[1]) / "gateway" / "src"


def edit(name, reps):
    p = root / name
    t = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in t
    t = t.replace("\r\n", "\n")
    for a, b in reps:
        assert t.count(a) == 1, (name, a[:70])
        t = t.replace(a, b)
    p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(name, "edited")


edit("genfilter_design.cpp", [
    ("""static double polyval_inc(double x, const double* c, int n) {  // numpy.polynomial.polynomial.polyval: c0 + c1 x + ...
    // (numpy/polynomial/polynomial.py, lines 755-758, v2.4.6: c0 = c[-1], then c0 = c[-i] + c0 * x, the same products
    // and sums as r * x + c[i] here, since addition is commutative in IEEE arithmetic.)
    double r = c[n - 1];
    for (int i = n - 2; i >= 0; --i) r = r * x + c[i];
    return r;
}

""", ""),
    ("""    // Bessel poles come from bessel_zeros with exact conjugates and an imaginary part of exactly 0 for the real pole""",
     """    // Bessel poles come from bessel_polynomial_zeros (filter_design.cpp) with exact conjugates and an imaginary part
    // of exactly 0 for the real pole"""),
])
edit("genfilter_design.h", [
    ("""// algorithms as filter_design.cpp's buttap and besselap_mag, which give the derivations, written a second time here
// with some differences that genfilter_design.cpp, bessel_zeros, lists.)""",
     """// algorithms as filter_design.cpp's buttap and besselap_mag, which give the derivations, written a second time here
// in NumPy's order of operations; the Bessel polynomial's zeros themselves are filter_design.cpp's,
// bessel_polynomial_zeros, as genfilter_design.cpp says above gfd_besselap_mag.)"""),
])
