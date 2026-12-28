// The engine's dB conversion (publish_spectrum in engine/src/live.cpp: v = 10 log10(p) as a float, p = 2 x the bin's
// power, -300 where p <= 1e-30 or is NaN) timed against vectorised forms, and their results compared with it
// (performance_review.md, "A table for the dB conversion..."; the user's "it worths it, and we should time it").
//
//   ref       the engine's loop as written: a branch and the library's scalar log10
//   select    the same with the floor as a select, (p > 1e-30) ? p : 1e-30, which compilers can turn into a blend
//   portable  the select, then a branch-free natural logarithm in plain C++ that compilers vectorise without
//             fast-math, after fdlibm's e_log.c (Sun Microsystems, 1993; "Permission to use, copy, modify, and
//             distribute this software is freely granted, provided that this notice is preserved"): its reduction to
//             x = 2^k (1 + f), sqrt(2)/2 < 1 + f < sqrt(2), its constants ln2_hi, ln2_lo, Lg1..Lg7 and its final form
//             that it marks "(better accuracy)", taken throughout where e_log.c picks between two forms by the
//             mantissa's range, and its special cases left out since the input is a positive normal number; times
//             e_log10.c's ivln10, where e_log10.c itself splits the exponent off. The constants were written from
//             memory for this benchmark and checked afterwards against netlib.org/fdlibm's e_log.c (1.3 95/01/18)
//             and e_log10.c: each decimal and hex value agrees.
//   mvec      the select, then a plain loop of std::log10 in a file of its own built with -ffast-math, which glibc's
//             libmvec vectorises (_ZGVbN2v_log10 with SSE2, _ZGVdN4v_log10 with AVX2; logbench_fast.cpp)
//
// Each is timed over a spectrum of 2 x 4097 and of 2 x 32769 bins (8192 and 65536 points, two channels), the best of
// 15 trials of about 20 ms each, as ns a bin. The powers are log-uniform from 1e-18 to 1, with 0, 1e-35, 1e-30, NaN,
// a negative value and 1 among them. Each variant's floats are compared with ref's: how many differ, and by how many
// steps of a float at most.
//
//     g++ -O3 [-mavx2 -mfma] logbench.cpp logbench_fast.cpp -o logbench   (logbench_fast.cpp with -ffast-math)
//     ./logbench          (logbench.sh on Linux, logbench.ps1 with MSVC)
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

void log10_fast(const double* q, float* v, size_t n);  // logbench_fast.cpp

// keeps each run's output in memory, so that no compiler drops the repeated runs
#ifdef _MSC_VER
#include <intrin.h>
static void keep(float*) { _ReadWriteBarrier(); }
#else
static void keep(float* p) { asm volatile("" : : "r"(p) : "memory"); }
#endif

static void ref(const double* bins, float* v, size_t n) {
    for (size_t i = 0; i < n; ++i) {
        double p = 2.0 * bins[i];
        v[i] = static_cast<float>(p > 1e-30 ? 10.0 * std::log10(p) : -300.0);
    }
}

static void select_floor(const double* bins, double* q, size_t n) {
    for (size_t i = 0; i < n; ++i) {
        const double p = 2.0 * bins[i];
        q[i] = p > 1e-30 ? p : 1e-30;  // NaN compares false: the floor, as ref's branch
    }
}

static void select(const double* bins, float* v, size_t n) {
    for (size_t i = 0; i < n; ++i) {
        const double p = 2.0 * bins[i], q = p > 1e-30 ? p : 1e-30;
        v[i] = static_cast<float>(10.0 * std::log10(q));
    }
}

// fdlibm e_log.c's constants (ln2_hi, ln2_lo, Lg1..Lg7), as printed there with their hex values
static const double ln2_hi = 6.93147180369123816490e-01;  // 3fe62e42 fee00000
static const double ln2_lo = 1.90821492927058770002e-10;  // 3dea39ef 35793c76
static const double Lg1 = 6.666666666666735130e-01;       // 3FE55555 55555593
static const double Lg2 = 3.999999999940941908e-01;       // 3FD99999 9997FA04
static const double Lg3 = 2.857142874366239149e-01;       // 3FD24924 94229359
static const double Lg4 = 2.222219843214978396e-01;       // 3FCC71C5 1D8E78AF
static const double Lg5 = 1.818357216161805012e-01;       // 3FC74664 96CB03DE
static const double Lg6 = 1.531383769920937332e-01;       // 3FC39A09 D078C69F
static const double Lg7 = 1.479819860511658591e-01;       // 3FC2F112 DF3E5244
static const double ivln10 = 4.34294481903251816668e-01;  // 1/ln 10, fdlibm e_log10.c's ivln10 (3FDBCB7B 1526E50E)

// log(x) for a positive normal x, without a branch: x = 2^k m with m in [sqrt(2)/2, sqrt(2)), f = m - 1,
// log x = k ln 2 + log(1 + f) as fdlibm writes it; k comes from the exponent bits through 2^52 (a double whose
// mantissa holds the integer), so that no conversion from a 64-bit integer is needed.
static inline double log_portable(double x) {
    uint64_t u;
    std::memcpy(&u, &x, 8);
    const uint64_t hx = u >> 32, hm = hx & 0x000fffffu;
    const uint64_t i = (hm + 0x95f64u) & 0x100000u;  // m >= sqrt(2): halve it and add one to k
    const uint64_t un = ((hm | (i ^ 0x3ff00000u)) << 32) | (u & 0xffffffffu);
    double m;
    std::memcpy(&m, &un, 8);
    const uint64_t kb = ((hx >> 20) + (i >> 20)) | 0x4330000000000000ull;
    double dk;
    std::memcpy(&dk, &kb, 8);
    dk = (dk - 4503599627370496.0) - 1023.0;  // the biased exponent less 2^52, then less the bias
    const double f = m - 1.0, s = f / (2.0 + f), z = s * s, w = z * z;
    const double t1 = w * (Lg2 + w * (Lg4 + w * Lg6)), t2 = z * (Lg1 + w * (Lg3 + w * (Lg5 + w * Lg7)));
    const double R = t2 + t1, hfsq = 0.5 * f * f;
    return dk * ln2_hi - ((hfsq - (s * (hfsq + R) + dk * ln2_lo)) - f);
}

static void portable(const double* bins, float* v, size_t n) {
    for (size_t i = 0; i < n; ++i) {
        const double p = 2.0 * bins[i], q = p > 1e-30 ? p : 1e-30;
        v[i] = static_cast<float>(10.0 * ivln10 * log_portable(q));
    }
}

static void mvec(const double* bins, float* v, size_t n, std::vector<double>& q) {
    select_floor(bins, q.data(), n);
    log10_fast(q.data(), v, n);
}

static uint64_t lcg = 88172645463325252ull;
static double uniform() {
    lcg = lcg * 6364136223846793005ull + 1442695040888963407ull;  // Knuth's MMIX constants
    return ((lcg >> 11) + 0.5) / 9007199254740992.0;
}

static int32_t float_steps(float a, float b) {  // how many floats apart (both finite)
    int32_t ia, ib;
    std::memcpy(&ia, &a, 4);
    std::memcpy(&ib, &b, 4);
    if (ia < 0) ia = INT32_MIN - ia;
    if (ib < 0) ib = INT32_MIN - ib;
    return ia > ib ? ia - ib : ib - ia;
}

int main() {
    for (const size_t n : {size_t(2 * 4097), size_t(2 * 32769)}) {
        std::vector<double> bins(n), q(n);
        for (size_t i = 0; i < n; ++i) bins[i] = 0.5 * std::pow(10.0, -18.0 * uniform());
        const double special[] = {0.0, 1e-35, 0.5e-30, NAN, -1.0, 0.5};
        for (size_t k = 0; k < sizeof special / sizeof special[0]; ++k) bins[7 * k + 3] = special[k];
        std::vector<float> want(n), got(n);
        ref(bins.data(), want.data(), n);
        struct Variant { const char* name; int id; };
        for (const Variant var : {Variant{"ref", 0}, Variant{"select", 1}, Variant{"portable", 2}, Variant{"mvec", 3}}) {
            auto run = [&] {
                switch (var.id) {
                    case 0: ref(bins.data(), got.data(), n); break;
                    case 1: select(bins.data(), got.data(), n); break;
                    case 2: portable(bins.data(), got.data(), n); break;
                    default: mvec(bins.data(), got.data(), n, q); break;
                }
            };
            run();
            size_t differ = 0;
            int32_t worst = 0;
            for (size_t i = 0; i < n; ++i) {
                if (std::memcmp(&got[i], &want[i], 4) != 0) {
                    ++differ;
                    const int32_t s = float_steps(got[i], want[i]);
                    if (s > worst) worst = s;
                }
            }
            // reps so that a trial takes about 20 ms at 10 ns a bin
            const int reps = static_cast<int>(2e6 / n) + 1;
            double best = 1e30;
            for (int t = 0; t < 15; ++t) {
                const auto t0 = std::chrono::steady_clock::now();
                for (int r = 0; r < reps; ++r) {
                    run();
                    keep(got.data());
                }
                const double ns = std::chrono::duration<double, std::nano>(std::chrono::steady_clock::now() - t0).count();
                if (ns < best) best = ns;
            }
            std::printf("%6zu bins  %-8s %7.2f ns a bin   differ from ref: %zu (at most %d float steps)\n", n, var.name,
                        best / (reps * double(n)), differ, worst);
        }
    }
    return 0;
}
