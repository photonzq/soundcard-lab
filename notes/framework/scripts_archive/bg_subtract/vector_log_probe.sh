#!/bin/sh
# performance_review.md, "A table for the dB conversion would save little...": which compiler settings vectorise the
# engine's dB loop (publish_spectrum in engine/src/live.cpp) on the Linux box, compiled to assembly only, nothing run.
# The vector log10 the compiler calls is glibc's libmvec (_ZGVdN4v_log10, four doubles with AVX2); math.h declares it
# only "#if defined __x86_64__ && defined __FAST_MATH__" (bits/math-vector.h). Results of the run on Ubuntu 24.04,
# glibc 2.39, GCC 13.3, clang 18: GCC calls _ZGVdN4v_log10 with -ffast-math only; clang 18 calls the scalar log10 in
# every case tried.
#
#     ssh USER@HOST 'sh -s' < vector_log_probe.sh
set -e
mkdir -p ~/scm-work/logvec && cd ~/scm-work/logvec
ldd --version | head -1
grep -nE "FAST_MATH|__DECL_SIMD_log10 " /usr/include/x86_64-linux-gnu/bits/math-vector.h | head -4
nm -D /lib/x86_64-linux-gnu/libmvec.so.1 | grep -E "_ZGVdN4v_log10|_ZGVbN2v_log10"
cat > db.cpp <<'EOF'
#include <cmath>
#include <cstdint>
// the shape of publish_spectrum in engine/src/live.cpp
void to_db(const double* bins, float* v, uint32_t n) {
    for (uint32_t i = 0; i < n; ++i) {
        double p = 2.0 * bins[i];
        v[i] = static_cast<float>(p > 1e-30 ? 10.0 * std::log10(p) : -300.0);
    }
}
EOF
for flags in "-O3 -mavx2 -mfma" "-O3 -mavx2 -mfma -fno-math-errno" "-O3 -mavx2 -mfma -ffast-math"; do
    printf "g++ %s: " "$flags"
    g++ $flags -S -o - db.cpp | grep -oE "_ZGV[a-zA-Z0-9_]*log10|call\s+log10" | sort | uniq -c | tr "\n" " "; echo
done
for flags in "-O3 -mavx2 -mfma" "-O3 -mavx2 -mfma -fno-math-errno -fveclib=libmvec"; do
    printf "clang++ %s: " "$flags"
    clang++ $flags -S -o - db.cpp | grep -oE "_ZGV[a-zA-Z0-9_]*log10|log10@PLT" | sort | uniq -c | tr "\n" " "; echo
done
