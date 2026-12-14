// FFTW built with different SIMD sets (performance_review.md / plan: FFTW behind fft.h): for each N, the time to plan
// a real forward transform with FFTW_ESTIMATE and with FFTW_MEASURE, the time of one transform with each plan (median of
// seven runs of at least 50 ms, executed through the new-array interface on arrays of the planned alignment, as the
// engine's wrapper will), and the largest difference between the two plans' outputs relative to the largest value.
//     fftwvar [lo hi]      prints: N  plan_est_us  t_est_ns  plan_meas_ms  t_meas_ns  rel_diff
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include <fftw3.h>

template <class F>
static double ns_per(F fn) {
    size_t reps = 1;
    for (;;) {
        const auto t0 = std::chrono::steady_clock::now();
        for (size_t i = 0; i < reps; ++i) fn();
        if (std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count() > 0.05 || reps > (1u << 24))
            break;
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

int main(int argc, char** argv) {
    int lo = 8, hi = 19;
    if (argc == 3) {
        lo = std::atoi(argv[1]);
        hi = std::atoi(argv[2]);
    }
    // FFTW_TIMELIMIT (seconds): the planner's time limit for FFTW_MEASURE (fftw_set_timelimit); unset: none
    if (const char* tl = std::getenv("FFTW_TIMELIMIT")) fftw_set_timelimit(std::atof(tl));
    std::printf("# %s, time limit %s s\nN  plan_est_us  t_est_ns  plan_meas_ms  t_meas_ns  rel_diff\n", fftw_version,
                std::getenv("FFTW_TIMELIMIT") ? std::getenv("FFTW_TIMELIMIT") : "none");
    for (int e = lo; e <= hi; ++e) {
        const int n = 1 << e;
        double* in = fftw_alloc_real(n);
        double* x = fftw_alloc_real(n);
        fftw_complex* a = fftw_alloc_complex(n / 2 + 1);
        fftw_complex* b = fftw_alloc_complex(n / 2 + 1);
        unsigned long long r = 0x9E3779B97F4A7C15ULL ^ static_cast<unsigned>(n);
        for (int i = 0; i < n; ++i) {
            r = r * 6364136223846793005ULL + 1442695040888963407ULL;
            in[i] = static_cast<double>(r >> 11) / 9007199254740992.0 - 0.5;
        }
        auto t0 = std::chrono::steady_clock::now();
        fftw_plan pe = fftw_plan_dft_r2c_1d(n, x, a, FFTW_ESTIMATE);
        const double plan_e = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - t0).count();
        t0 = std::chrono::steady_clock::now();
        fftw_plan pm = fftw_plan_dft_r2c_1d(n, x, b, FFTW_MEASURE);  // overwrites x and b while it plans
        const double plan_m = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
        fftw_execute_dft_r2c(pe, in, a);
        fftw_execute_dft_r2c(pm, in, b);
        double big = 0.0, diff = 0.0;
        for (int k = 0; k <= n / 2; ++k) {
            big = std::max(big, std::hypot(a[k][0], a[k][1]));
            diff = std::max(diff, std::hypot(a[k][0] - b[k][0], a[k][1] - b[k][1]));
        }
        const double te = ns_per([&] { fftw_execute_dft_r2c(pe, in, a); });
        const double tm = ns_per([&] { fftw_execute_dft_r2c(pm, in, b); });
        std::printf("%d  %.1f  %.1f  %.2f  %.1f  %.2e\n", n, plan_e, te, plan_m, tm, diff / big);
        std::fflush(stdout);
        fftw_destroy_plan(pe);
        fftw_destroy_plan(pm);
        fftw_free(in);
        fftw_free(x);
        fftw_free(a);
        fftw_free(b);
    }
    return 0;
}
