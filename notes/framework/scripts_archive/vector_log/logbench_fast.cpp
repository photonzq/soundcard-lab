// logbench.cpp's "mvec": a plain loop of std::log10 over powers already floored, in a file of its own built with
// -ffast-math, under which glibc's math.h declares the vector log10 of libmvec (bits/math-vector.h:
// "#if defined __x86_64__ && defined __FAST_MATH__") and GCC calls it (_ZGVbN2v_log10 with SSE2, _ZGVdN4v_log10
// with AVX2). The floor (and a NaN taken to it) is applied before, in a file built without fast-math.
#include <cmath>
#include <cstddef>

void log10_fast(const double* q, float* v, size_t n) {
    for (size_t i = 0; i < n; ++i) v[i] = static_cast<float>(10.0 * std::log10(q[i]));
}
