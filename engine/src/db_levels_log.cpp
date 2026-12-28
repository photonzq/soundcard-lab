// The logarithm of db_levels (db_levels.h): out[i] = 10 log10(q[i]) as 32-bit floats, for powers already floored to
// at least 1e-30 and finite (notes/framework/performance_review.md, "The dB conversion timed", the user's choice L1).
//
// GCC and MSVC build this file alone with fast-math (-ffast-math, /fp:fast: engine/CMakeLists.txt and
// gateway/CMakeLists.txt), under which they turn the loop into their own vector log10: glibc's libmvec
// (_ZGVbN2v_log10, two doubles at a time with SSE2, which math.h declares to the compiler only
// "#if defined __x86_64__ && defined __FAST_MATH__", bits/math-vector.h) and MSVC's __vdecl_log102. The option is
// given to this file's compilation only, never to the link, where GCC's -ffast-math would add crtfastmath.o and flush
// subnormal numbers to zero in the whole program; and the file holds nothing else, since fast-math also assumes that
// no value is NaN or infinite, reorders sums and fuses multiplications with additions, which the rest of the program
// relies on not happening (the NaN tests, the generator filter's TwoSum, the files built with -ffp-contract=off).
// Timed on the Linux computer over 2 x 32 769 bins: 4.25 ns a bin with g++ 13.3 against 10.57 ns for the scalar
// log10; on the Windows computer 5.20 ns with MSVC 19.52 against 7.42 ns.
//
// clang calls neither vector library here (clang 18, even with -fno-math-errno -fveclib=libmvec), and Android's C
// library has none, so under clang this file holds a branch-free natural logarithm that the compiler vectorises without
// fast-math, after fdlibm's __ieee754_log (e_log.c 1.3 95/01/18, https://netlib.org/fdlibm/e_log.c): its argument
// reduction to x = 2^k (1 + f) with sqrt(2)/2 < 1 + f < sqrt(2) (the steps "k += (hx>>20)-1023", "i = (hx+0x95f64)&
// 0x100000", "__HI(x) = hx|(i^0x3ff00000)", "k += (i>>20)"), its constants ln2_hi, ln2_lo and Lg1..Lg7 with their hex
// values, and its final form log x = k ln2_hi - ((hfsq - (s (hfsq + R) + k ln2_lo)) - f). Two departures, this file's
// own: e_log.c chooses between that form, which it marks "(better accuracy)", and f - s (f - R) by the mantissa's
// range ("if(i>0)"), where this file always takes the first; and e_log.c's special cases (zero, negative, subnormal,
// infinite and NaN inputs, and its shortcut for |f| < 2^-20) are left out, since every input is a positive normal
// number. Then log10 x = ivln10 log x, with e_log10.c's ivln10 (1/ln 10, 0x3FDBCB7B 1526E50E,
// https://netlib.org/fdlibm/e_log10.c); e_log10.c itself splits the exponent off, n log10_2hi + (n log10_2lo +
// ivln10 log x), so that log10(10^n) = n exactly, where the plain product here can be a unit or two of a double's last
// place away, far below a float's step (dsp_checks.cpp, check_db_levels). 4.63 ns a bin with clang++ 18 against
// 10.59 ns. fdlibm's notice, which its licence asks to be kept:
//
// ====================================================
// Copyright (C) 1993 by Sun Microsystems, Inc. All rights reserved.
//
// Developed at SunSoft, a Sun Microsystems, Inc. business.
// Permission to use, copy, modify, and distribute this
// software is freely granted, provided that this notice
// is preserved.
// ====================================================
//
// Each form gave floats identical to the scalar log10's for 2 x 4097 and 2 x 32 769 bins of powers log-uniform from
// 1e-18 to 1, with the floor's inputs among them (scripts_archive/vector_log/logbench.cpp, logbench.sh, logbench.ps1).
#include "db_levels.h"

#include <cmath>
#include <cstdint>
#include <cstring>

#if defined(__clang__)

namespace {
// fdlibm e_log.c's constants, as printed there with their hex values (ln2_hi, ln2_lo; Lg1..Lg7, the Remez polynomial
// for R in log(1 + f) = 2s + s R, s = f / (2 + f), which e_log.c bounds by 2^-58.45 on [0, 0.1716]); and e_log10.c's
// ivln10, 1/ln 10 rounded, an error of 0.198 ulps by e_log10.c's Note 2. Checked against netlib.org's copies.
const double kLn2Hi = 6.93147180369123816490e-01;  // 3fe62e42 fee00000
const double kLn2Lo = 1.90821492927058770002e-10;  // 3dea39ef 35793c76
const double kLg1 = 6.666666666666735130e-01;      // 3FE55555 55555593
const double kLg2 = 3.999999999940941908e-01;      // 3FD99999 9997FA04
const double kLg3 = 2.857142874366239149e-01;      // 3FD24924 94229359
const double kLg4 = 2.222219843214978396e-01;      // 3FCC71C5 1D8E78AF
const double kLg5 = 1.818357216161805012e-01;      // 3FC74664 96CB03DE
const double kLg6 = 1.531383769920937332e-01;      // 3FC39A09 D078C69F
const double kLg7 = 1.479819860511658591e-01;      // 3FC2F112 DF3E5244
const double kIvln10 = 4.34294481903251816668e-01; // 3FDBCB7B 1526E50E

// log x for a positive normal x: x = 2^k (1 + f), sqrt(2)/2 < 1 + f < sqrt(2), as e_log.c reduces it, and e_log.c's
// form "(better accuracy)" throughout (see the head of this file). k comes from the exponent's bits through 2^52
// (0x4330000000000000, the double whose mantissa then holds the integer), where e_log.c converts an int, so that no
// 64-bit integer is converted to a double, which SSE2 and AVX2 cannot do on vectors.
inline double log_positive(double x) {
    uint64_t u;
    std::memcpy(&u, &x, 8);
    const uint64_t hx = u >> 32, hm = hx & 0x000fffffu;
    const uint64_t i = (hm + 0x95f64u) & 0x100000u;  // e_log.c: set where the mantissa's 1 + f would reach sqrt(2),
                                                      // so that 1 + f is halved and k gains one
    const uint64_t um = ((hm | (i ^ 0x3ff00000u)) << 32) | (u & 0xffffffffu);
    double m;
    std::memcpy(&m, &um, 8);
    const uint64_t kb = ((hx >> 20) + (i >> 20)) | 0x4330000000000000ull;
    double k;
    std::memcpy(&k, &kb, 8);
    k = (k - 4503599627370496.0) - 1023.0;  // 2^52 plus the biased exponent, less 2^52, less the bias of 1023
    const double f = m - 1.0, s = f / (2.0 + f), z = s * s, w = z * z;
    const double t1 = w * (kLg2 + w * (kLg4 + w * kLg6)), t2 = z * (kLg1 + w * (kLg3 + w * (kLg5 + w * kLg7)));
    const double r = t2 + t1, hfsq = 0.5 * f * f;
    return k * kLn2Hi - ((hfsq - (s * (hfsq + r) + k * kLn2Lo)) - f);
}
}  // namespace

void db_levels_log(const double* q, size_t n, float* out) {
    for (size_t i = 0; i < n; ++i) out[i] = static_cast<float>(10.0 * kIvln10 * log_positive(q[i]));
}

#else

void db_levels_log(const double* q, size_t n, float* out) {
    for (size_t i = 0; i < n; ++i) out[i] = static_cast<float>(10.0 * std::log10(q[i]));
}

#endif
