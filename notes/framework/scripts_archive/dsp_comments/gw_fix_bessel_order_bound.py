"""Bounds the Bessel order in filter_design.cpp (kBesselMaxOrder) and adds bessel_polynomial_zeros.
Usage: python -I gw_fix_bessel_order_bound.py <repository root>
"""
import sys
from pathlib import Path
p = Path(sys.argv[1]) / "gateway" / "src" / "filter_design.cpp"
t = p.read_bytes().decode("utf-8")
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")
reps = [
("""// hence by m!), and the final division by 2^j only shifts the exponent. The coefficient array c of the callers has
// 17 entries, so n must not exceed 16; the inputs to this file stay at 8 or below (the input filter's kFilterMaxOrder).
static void bessel_coeffs(int n, double* c) {""",
"""// hence by m!), and the final division by 2^j only shifts the exponent. The callers hold c in an array of
// kBesselMaxOrder + 1 entries, and bessel_zeros, through which every call comes, refuses an order above
// kBesselMaxOrder, so nothing is written past the array's end. 16 is the array's size less one, a design choice well
// above the orders asked for (at most 8, the input filter's kFilterMaxOrder and the generator filters' kIfMaxOrder);
// from order 10 on the coefficients are no longer exact, as said above.
static const int kBesselMaxOrder = 16;

static void bessel_coeffs(int n, double* c) {"""),
("""static void bessel_y(int n, cplx x, cplx* f, cplx* fp) {
    double c[17] = {};""",
"""static void bessel_y(int n, cplx x, cplx* f, cplx* fp) {
    double c[kBesselMaxOrder + 1] = {};"""),
("""static cplx bessel_y_dd(int n, cplx x) {
    double c[17] = {};""",
"""static cplx bessel_y_dd(int n, cplx x) {
    double c[kBesselMaxOrder + 1] = {};"""),
("""static bool bessel_zeros(int n, std::vector<cplx>* out) {
    std::vector<cplx> x = campos_zeros(n);""",
"""static bool bessel_zeros(int n, std::vector<cplx>* out) {
    // an order the coefficient arrays of bessel_y and bessel_y_dd cannot hold, or none at all, is refused (the check
    // that keeps them within their kBesselMaxOrder + 1 entries; see bessel_coeffs)
    if (n < 1 || n > kBesselMaxOrder) return false;
    std::vector<cplx> x = campos_zeros(n);"""),
("""    *out = y;
    return true;
}

bool besselap_mag(int n, Zpk* out) {""",
"""    *out = y;
    return true;
}

// The same zeros for genfilter_design.cpp's besselap (filter_design.h), so that both prototypes use the zeros polished
// in double-double rather than a second, less accurate polish.
bool bessel_polynomial_zeros(int n, std::vector<cplx>* out) { return bessel_zeros(n, out); }

bool besselap_mag(int n, Zpk* out) {"""),
]
for a, b in reps:
    assert t.count(a) == 1, a[:60]
    t = t.replace(a, b)
p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
print("filter_design.cpp edited")
