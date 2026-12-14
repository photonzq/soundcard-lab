// FFT engines for the sound-card engine's real transforms (performance_review.md, "The FFT engines and zlib on the
// Linux computer"): the forward real transform of N doubles into N/2 + 1 complex values, one thread, for N from 2^8 to
// 2^22, through
//   pocketfft   the engine's own interface (engine/src/fft.cpp, fft_reald_forward: the copy, pocketfft's in-place
//               transform and the reordering into (re, im) pairs, as the engine pays them);
//   pocketfft, no reordering   the copy and pocketfft's transform alone (pocketfft_r<double>::exec), to show what the
//               reordering costs;
//   FFTW 3.3.10 fftw_plan_dft_r2c_1d, out of place, planned with FFTW_MEASURE (the plan's time not counted);
//   PFFFT       pffftd_transform_ordered (the double-precision fork, AVX);
//   KissFFT     kiss_fftr with double as its scalar;
//   MKL 2025.0  DFTI, real to complex-complex, out of place, sequential.
// Each engine's output is compared with pocketfft's (largest |X - X_ref| over the largest |X_ref|), and the time per
// transform is the median of seven runs, each long enough to last about 50 ms. Build: see build_fftbench.sh.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <string>
#include <vector>

#include "fft.h"
#include "pocketfft_hdronly.h"

#include <fftw3.h>
#include <mkl_dfti.h>
#include <mkl_service.h>
#include "pffft/pffft_double.h"
#include "kiss_fftr.h"

typedef std::complex<double> C;

template <class F>
static double ns_per(F fn) {
    // repetitions for about 50 ms, then the median of seven runs
    size_t reps = 1;
    for (;;) {
        const auto t0 = std::chrono::steady_clock::now();
        for (size_t i = 0; i < reps; ++i) fn();
        const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        if (s > 0.05 || reps > (1u << 24)) break;
        reps *= 2;
    }
    double t[7];
    for (double& v : t) {
        const auto t0 = std::chrono::steady_clock::now();
        for (size_t i = 0; i < reps; ++i) fn();
        v = std::chrono::duration<double, std::nano>(std::chrono::steady_clock::now() - t0).count() / reps;
    }
    std::sort(t, t + 7);
    return t[3];
}

struct Engine {
    std::string name;
    std::function<bool(uint32_t)> plan;       // plan for N; false when it cannot
    std::function<void()> run;                // one forward transform of `in`
    std::function<void(std::vector<C>&)> get; // the result as N/2 + 1 complex values
    std::function<void()> free;
};

int main(int argc, char** argv) {
    uint32_t lo = 8, hi = 22;
    if (argc == 3) {
        lo = static_cast<uint32_t>(std::atoi(argv[1]));
        hi = static_cast<uint32_t>(std::atoi(argv[2]));
    }
    mkl_set_num_threads(1);
    std::vector<double> in, work, out_pf, out_mkl;
    std::vector<C> ref, got;
    double* fftw_in = nullptr;
    fftw_complex* fftw_out = nullptr;
    fftw_plan fp = nullptr;
    PFFFTD_Setup* ps = nullptr;
    double *pff_in = nullptr, *pff_out = nullptr, *pff_wk = nullptr;  // PFFFT wants its arrays aligned for AVX
    kiss_fftr_cfg kc = nullptr;
    std::vector<kiss_fft_cpx> kout;
    DFTI_DESCRIPTOR_HANDLE mh = nullptr;
    FftRealD* pf = nullptr;
    pocketfft::detail::pocketfft_r<double>* praw = nullptr;
    std::vector<double> raw;
    uint32_t N = 0;

    std::vector<Engine> engines = {
        {"pocketfft",
         [&](uint32_t n) { pf = fft_reald_create(n); out_pf.assign(2 * (n / 2 + 1), 0.0); return pf != nullptr; },
         [&] { fft_reald_forward(pf, in.data(), out_pf.data(), work.data()); },
         [&](std::vector<C>& v) { for (uint32_t k = 0; k <= N / 2; ++k) v[k] = C(out_pf[2 * k], out_pf[2 * k + 1]); },
         [&] { fft_reald_destroy(pf); pf = nullptr; }},
        {"pocketfft, no reordering",
         [&](uint32_t n) { praw = new pocketfft::detail::pocketfft_r<double>(n); raw.assign(n, 0.0); return true; },
         [&] { std::memcpy(raw.data(), in.data(), N * sizeof(double)); praw->exec(raw.data(), 1.0, true); },
         [&](std::vector<C>& v) {  // FFTPACK's half-complex order: X_0, then (re, im) of X_1 .., X_{N/2} real last
             v[0] = C(raw[0], 0.0);
             for (uint32_t k = 1; k < N / 2; ++k) v[k] = C(raw[2 * k - 1], raw[2 * k]);
             v[N / 2] = C(raw[N - 1], 0.0);
         },
         [&] { delete praw; praw = nullptr; }},
        {"FFTW 3.3.10",
         [&](uint32_t n) {
             fftw_in = fftw_alloc_real(n);
             fftw_out = fftw_alloc_complex(n / 2 + 1);
             fp = fftw_plan_dft_r2c_1d(static_cast<int>(n), fftw_in, fftw_out, FFTW_MEASURE);
             std::memcpy(fftw_in, in.data(), n * sizeof(double));  // planning with MEASURE overwrites the input
             return fp != nullptr;
         },
         [&] { fftw_execute(fp); },
         [&](std::vector<C>& v) { for (uint32_t k = 0; k <= N / 2; ++k) v[k] = C(fftw_out[k][0], fftw_out[k][1]); },
         [&] { fftw_destroy_plan(fp); fftw_free(fftw_in); fftw_free(fftw_out); fp = nullptr; }},
        {"PFFFT",
         [&](uint32_t n) {
             ps = pffftd_new_setup(static_cast<int>(n), PFFFT_REAL);
             pff_in = static_cast<double*>(pffftd_aligned_malloc(n * sizeof(double)));
             pff_out = static_cast<double*>(pffftd_aligned_malloc(n * sizeof(double)));
             pff_wk = static_cast<double*>(pffftd_aligned_malloc(n * sizeof(double)));
             if (pff_in != nullptr) std::memcpy(pff_in, in.data(), n * sizeof(double));
             return ps != nullptr && pff_in != nullptr && pff_out != nullptr && pff_wk != nullptr;
         },
         [&] { pffftd_transform_ordered(ps, pff_in, pff_out, pff_wk, PFFFT_FORWARD); },
         [&](std::vector<C>& v) {  // ordered real output: X_0, X_{N/2}, then (re, im) of X_1 .. X_{N/2-1}
             v[0] = C(pff_out[0], 0.0);
             v[N / 2] = C(pff_out[1], 0.0);
             for (uint32_t k = 1; k < N / 2; ++k) v[k] = C(pff_out[2 * k], pff_out[2 * k + 1]);
         },
         [&] {
             pffftd_destroy_setup(ps);
             pffftd_aligned_free(pff_in);
             pffftd_aligned_free(pff_out);
             pffftd_aligned_free(pff_wk);
             ps = nullptr;
         }},
        {"KissFFT",
         [&](uint32_t n) { kc = kiss_fftr_alloc(static_cast<int>(n), 0, nullptr, nullptr); kout.assign(n / 2 + 1, {}); return kc != nullptr; },
         [&] { kiss_fftr(kc, in.data(), kout.data()); },
         [&](std::vector<C>& v) { for (uint32_t k = 0; k <= N / 2; ++k) v[k] = C(kout[k].r, kout[k].i); },
         [&] { kiss_fftr_free(kc); kc = nullptr; }},
        {"MKL 2025.0",
         [&](uint32_t n) {
             out_mkl.assign(2 * (n / 2 + 1), 0.0);
             MKL_LONG st = DftiCreateDescriptor(&mh, DFTI_DOUBLE, DFTI_REAL, 1, static_cast<MKL_LONG>(n));
             st |= DftiSetValue(mh, DFTI_PLACEMENT, DFTI_NOT_INPLACE);
             st |= DftiSetValue(mh, DFTI_CONJUGATE_EVEN_STORAGE, DFTI_COMPLEX_COMPLEX);
             st |= DftiCommitDescriptor(mh);
             return st == 0;
         },
         [&] { DftiComputeForward(mh, in.data(), out_mkl.data()); },
         [&](std::vector<C>& v) { for (uint32_t k = 0; k <= N / 2; ++k) v[k] = C(out_mkl[2 * k], out_mkl[2 * k + 1]); },
         [&] { DftiFreeDescriptor(&mh); mh = nullptr; }},
    };

    char mklv[256] = {0};
    mkl_get_version_string(mklv, sizeof mklv);
    std::printf("# FFTW %s\n# PFFFT variant %s\n# MKL %s\n", fftw_version, pffftd_default_variant(), mklv);
    std::printf("N  engine  ns/transform  ns/(N log2 N)  error\n");
    for (uint32_t e2 = lo; e2 <= hi; ++e2) {
        N = 1u << e2;
        in.resize(N);
        work.resize(N);
        uint64_t r = 0x9E3779B97F4A7C15ULL ^ N;
        for (double& x : in) {
            r = r * 6364136223846793005ULL + 1442695040888963407ULL;
            x = static_cast<double>(r >> 11) / 9007199254740992.0 - 0.5;
        }
        ref.assign(N / 2 + 1, C());
        got.assign(N / 2 + 1, C());
        for (size_t ei = 0; ei < engines.size(); ++ei) {
            Engine& eg = engines[ei];
            if (!eg.plan(N)) {
                std::printf("%u  %s  no plan\n", N, eg.name.c_str());
                continue;
            }
            eg.run();
            eg.get(ei == 0 ? ref : got);
            double err = 0.0, big = 0.0;
            if (ei > 0) {
                for (uint32_t k = 0; k <= N / 2; ++k) {
                    err = std::max(err, std::abs(got[k] - ref[k]));
                    big = std::max(big, std::abs(ref[k]));
                }
                err /= big;
            }
            const double ns = ns_per(eg.run);
            std::printf("%u  %s  %.1f  %.4f  %.2e\n", N, eg.name.c_str(), ns, ns / (N * static_cast<double>(e2)), err);
            std::fflush(stdout);
            eg.free();
        }
    }
    return 0;
}
