// Checks of the double-precision real FFT behind fft.h (framework_plan.md, Sections 73, 94 and 159.34), FFTW, oneMKL,
// PFFFT for its lengths with pocketfft for the others, or pocketfft, as this build has it:
//   - the forward transform against a direct DFT (each angle reduced exactly, the terms added with Neumaier's
//     compensation in long double, which is double with MSVC), for lengths of every kind (1, primes, odd, powers of
//     two), relative to sum |x_n|, the bound of every X_k;
//   - against pocketfft called directly, for powers of two up to 2^20;
//   - arrays not aligned as FFTW plans them (an offset of one double), and a call with the output on the input;
//   - the inverse: x again from its spectrum, the imaginary parts of X_0 and X_{N/2} ignored as fft.h says;
//   - with FFTW, the wisdom file: only fft_measure_lengths measures and writes it, a reused plan of a length it lacks
//     is estimated and writes nothing, one of a measured length is planned from it, the file read again when the
//     wisdom in memory lacks a length, a damaged file reported (framework_plan.md, Section 98); and plans made, used
//     and destroyed from four threads at once;
//   - one plan used by four threads at once, as the spectrum shares its plans;
//   - with oneMKL, its sequential layer: one thread;
//   - the interface of the FFT library: its version, and whether it measures (framework_plan.md, Section 178.6).
// Each check prints ok or FAIL, its name, value, reference, error and tolerance.
#include <atomic>
#include <chrono>
#include <cmath>
#include <complex>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <string>
#include <thread>
#include <vector>

#include "fft.h"

#define POCKETFFT_NO_MULTITHREADING
#include "pocketfft_hdronly.h"

#ifdef SCM_MKL
#include <mkl_service.h>
#endif

static int g_failed = 0, g_count = 0;

static void check(const std::string& name, double value, double reference, double tol) {
    const double err = std::fabs(value - reference);
    const bool ok = err <= tol;
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value %.6g, reference %.6g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name.c_str(),
                value, reference, err, tol);
}

static std::vector<double> noise(uint32_t n, uint64_t seed) {
    std::vector<double> x(n);
    uint64_t r = 0x9E3779B97F4A7C15ULL ^ seed;
    for (double& v : x) {
        r = r * 6364136223846793005ULL + 1442695040888963407ULL;
        v = static_cast<double>(r >> 11) / 9007199254740992.0 - 0.5;
    }
    return x;
}

static std::vector<double> forward(uint32_t n, const std::vector<double>& x) {
    std::vector<double> out(2 * (n / 2 + 1), 0.0), work(n);
    FftRealD* f = fft_reald_create(n);
    if (f == nullptr || fft_reald_forward(f, x.data(), out.data(), work.data()) != 0) out.assign(out.size(), NAN);
    fft_reald_destroy(f);
    return out;
}

// The largest |X_k - Y_k| over the bound sum |x_n|.
static double rel_diff(const std::vector<double>& a, const std::vector<double>& b, const std::vector<double>& x) {
    double bound = 0.0, d = 0.0;
    for (double v : x) bound += std::fabs(v);
    for (size_t k = 0; k + 1 < a.size(); k += 2) d = std::fmax(d, std::hypot(a[k] - b[k], a[k + 1] - b[k + 1]));
    return bound > 0.0 ? d / bound : d;
}

static void check_against_dft() {
    std::printf("the forward transform against a direct DFT, compensated sums (error over sum |x_n|)\n");
    // 480 = 2^5 3 5 and 3072 = 2^10 3 are lengths that PFFFT takes besides its powers of two (Section 159.33)
    const uint32_t lengths[] = {1, 2, 3, 4, 5, 7, 8, 15, 16, 17, 64, 97, 100, 127, 128, 480, 1000, 1024, 3072, 4096};
    for (uint32_t n : lengths) {
        const std::vector<double> x = noise(n, n);
        const std::vector<double> got = forward(n, x);
        std::vector<double> ref(2 * (n / 2 + 1));
        const long double pi = 3.141592653589793238462643383279502884L;
        // Neumaier's sum: s + c, c collecting each addition's rounding error
        auto add = [](long double& s, long double& c, long double v) {
            const long double t = s + v;
            c += std::fabs(s) >= std::fabs(v) ? (s - t) + v : (v - t) + s;
            s = t;
        };
        for (uint32_t k = 0; k <= n / 2; ++k) {
            long double re = 0.0L, rc = 0.0L, im = 0.0L, ic = 0.0L;
            for (uint32_t j = 0; j < n; ++j) {
                // the angle reduced exactly first: (k j) mod n, so that the sine and cosine stay accurate
                const long double a = -2.0L * pi * static_cast<long double>((static_cast<uint64_t>(k) * j) % n) / n;
                add(re, rc, x[j] * std::cos(a));
                add(im, ic, x[j] * std::sin(a));
            }
            ref[2 * k] = static_cast<double>(re + rc);
            ref[2 * k + 1] = static_cast<double>(im + ic);
        }
        check("N = " + std::to_string(n), rel_diff(got, ref, x), 0.0, 1e-15 * (1.0 + std::log2(n)));
    }
}

static void check_against_pocketfft() {
    std::printf("against pocketfft called directly, powers of two (error over sum |x_n|)\n");
    for (uint32_t e = 4; e <= 20; e += 2) {
        const uint32_t n = 1u << e;
        const std::vector<double> x = noise(n, 7 * n);
        const std::vector<double> got = forward(n, x);
        std::vector<double> buf = x;
        pocketfft::detail::pocketfft_r<double> plan(n);
        plan.exec(buf.data(), 1.0, true);  // FFTPACK's half-complex order: r0, r1, i1, ..., r_{N/2}
        std::vector<double> ref(2 * (n / 2 + 1), 0.0);
        ref[0] = buf[0];
        for (uint32_t k = 1; k < n / 2; ++k) {
            ref[2 * k] = buf[2 * k - 1];
            ref[2 * k + 1] = buf[2 * k];
        }
        ref[n] = buf[n - 1];
        check("N = 2^" + std::to_string(e), rel_diff(got, ref, x), 0.0, 1e-15 * e);
    }
}

static void check_alignment_and_in_place() {
    std::printf("arrays of another alignment, and the output on the input (error over sum |x_n|)\n");
    for (uint32_t n : {1024u, 4096u, 1000u}) {
        const std::vector<double> x = noise(n, 3 * n);
        const std::vector<double> ref = forward(n, x);
        FftRealD* f = fft_reald_create(n);
        // one double past an allocation: 8 bytes off FFTW's 16-byte alignment
        std::vector<double> xin(n + 1), xout(2 * (n / 2 + 1) + 1), work(n + 1);
        std::memcpy(xin.data() + 1, x.data(), n * sizeof(double));
        fft_reald_forward(f, xin.data() + 1, xout.data() + 1, work.data());
        const std::vector<double> got(xout.begin() + 1, xout.end());
        check("N = " + std::to_string(n) + ", input and output one double off", rel_diff(got, ref, x), 0.0, 1e-14);
        // the output on the input: an array long enough for the spectrum, holding x first
        std::vector<double> io(2 * (n / 2 + 1), 0.0);
        std::memcpy(io.data(), x.data(), n * sizeof(double));
        fft_reald_forward(f, io.data(), io.data(), work.data());
        check("N = " + std::to_string(n) + ", output on the input", rel_diff(io, ref, x), 0.0, 1e-14);
        bool kept = true;  // the input of an out-of-place call is left as it was
        std::vector<double> in2 = x, out2(2 * (n / 2 + 1));
        fft_reald_forward(f, in2.data(), out2.data(), work.data());
        for (uint32_t i = 0; i < n; ++i) kept = kept && in2[i] == x[i];
        check("N = " + std::to_string(n) + ", the input left unchanged (1 = yes)", kept ? 1 : 0, 1, 0);
        fft_reald_destroy(f);
    }
}

static void check_inverse() {
    std::printf("the inverse: x from its spectrum, the imaginary parts of X_0 and X_{N/2} ignored (largest error)\n");
    for (uint32_t n : {1u, 2u, 7u, 16u, 1000u, 4096u, 65536u}) {
        const std::vector<double> x = noise(n, 5 * n);
        std::vector<double> X = forward(n, x), back(n + 1, 0.0);
        X[1] = 123.0;                    // Im X_0: ignored
        if (n % 2 == 0) X[n + 1] = -77.0;  // Im X_{N/2}: ignored
        FftRealD* f = fft_reald_create(n);
        fft_reald_inverse(f, X.data(), back.data() + 1);  // into an array one double off
        double e = 0.0;
        for (uint32_t i = 0; i < n; ++i) e = std::fmax(e, std::fabs(back[i + 1] - x[i]));
        check("N = " + std::to_string(n), e, 0.0, 1e-14);
        fft_reald_destroy(f);
    }
}

static void check_wisdom() {
    const bool fftw = std::strncmp(fft_backend_text(), "FFTW", 4) == 0;
    std::printf("the wisdom file: measured by fft_measure_lengths only, read by reused plans\n");
    namespace fs = std::filesystem;
    std::error_code ec;
    const fs::path dir = fs::temp_directory_path(ec) / ("scm_fft_checks_" + std::to_string(std::chrono::steady_clock::now()
                                                                                             .time_since_epoch().count()));
    const fs::path file = dir / "sub" / "fftw-wisdom.txt";  // the folder is made when missing
    const std::string path = file.string();
    auto contents = [&file]() {
        std::ifstream in(file, std::ios::binary);
        return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
    };
    char err[1400] = "";
    const bool read = fft_planning_configure(true, path.c_str(), err, sizeof(err));
    check("no wisdom file yet: configured without complaint (1 = yes)", read ? 1 : 0, 1, 0);
    std::printf("    (%s)\n", fft_backend_text());
    const uint32_t n = 2048;
    const std::vector<double> x = noise(n, 11);
    const std::vector<double> ref = forward(n, x);  // estimated (fft_reald_create)
    std::vector<double> out(2 * (n / 2 + 1)), work(n);

    // While a program runs nothing is measured: a length the wisdom lacks is estimated, and no file is written.
    FftRealD* f = fft_reald_create_reused(n);
    fft_reald_forward(f, x.data(), out.data(), work.data());
    check("a reused plan of a length the wisdom lacks: its spectrum against the estimated one's (error over sum |x_n|)",
          rel_diff(out, ref, x), 0.0, 1e-14);
    check("  not planned from the wisdom (1 = estimated)", fft_reald_planned_from_wisdom(f) ? 0 : 1, 1, 0);
    check("  no wisdom file written while the program runs (1 = none)", fs::exists(file, ec) ? 0 : 1, 1, 0);
    fft_reald_destroy(f);

    // The launcher's step: the length measured into the file.
    auto t0 = std::chrono::steady_clock::now();
    const unsigned measured = fft_measure_lengths(&n, 1);
    const double first = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    if (!fftw) {
        check("without FFTW: fft_measure_lengths measures nothing (count)", measured, 0, 0);
        check("without FFTW: no wisdom file written (1 = none)", fs::exists(file, ec) ? 0 : 1, 1, 0);
    } else {
        check("fft_measure_lengths: the length measured (count)", measured, 1, 0);
        const std::string text = contents();
        check("the wisdom file written after it (1 = it holds FFTW's wisdom)",
              text.find("fftw_wisdom") != std::string::npos ? 1 : 0, 1, 0);
        check("no file left half written beside it (1 = none)", fs::exists(path + ".tmp", ec) ? 0 : 1, 1, 0);
        t0 = std::chrono::steady_clock::now();
        const unsigned again = fft_measure_lengths(&n, 1);
        const double second = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        check("fft_measure_lengths again: nothing to measure (count)", again, 0, 0);
        std::printf("    (measuring %u points took %.3f s; finding it measured %.4f s)\n", n, first, second);
        check("  under a tenth of the measurement's time (1 = yes)", second < 0.1 * first ? 1 : 0, 1, 0);

        // A reused plan of the measured length: from the wisdom, at once.
        t0 = std::chrono::steady_clock::now();
        f = fft_reald_create_reused(n);
        const double plan = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        fft_reald_forward(f, x.data(), out.data(), work.data());
        check("a reused plan of the measured length: planned from the wisdom (1 = yes)",
              fft_reald_planned_from_wisdom(f) ? 1 : 0, 1, 0);
        check("  in under a tenth of the measurement's time (1 = yes)", plan < 0.1 * first ? 1 : 0, 1, 0);
        check("  its spectrum against the estimated one's (error over sum |x_n|)", rel_diff(out, ref, x), 0.0, 1e-14);
        fft_reald_destroy(f);

        // A program that read the file before the launcher measured: the wisdom in memory dropped, the file read again.
        fft_forget_wisdom();
        f = fft_reald_create_reused(n);
        check("with the wisdom in memory dropped, a reused plan reads the file again and is planned from it (1 = yes)",
              fft_reald_planned_from_wisdom(f) ? 1 : 0, 1, 0);
        fft_reald_destroy(f);

        // A length still missing: estimated, and the file left as it was.
        const std::string before = contents();
        f = fft_reald_create_reused(2 * n);
        check("a length still missing: estimated (1 = yes)", fft_reald_planned_from_wisdom(f) ? 0 : 1, 1, 0);
        check("  the wisdom file left as it was (1 = unchanged)", contents() == before ? 1 : 0, 1, 0);
        fft_reald_destroy(f);

        {
            std::ofstream bad(file, std::ios::binary | std::ios::trunc);
            bad << "(this is not FFTW's wisdom";
        }
        const bool read_bad = fft_planning_configure(true, path.c_str(), err, sizeof(err));
        check("a damaged wisdom file is reported (0 = reported)", read_bad ? 1 : 0, 0, 0);
        std::printf("    (%s)\n", err);
    }
    fft_planning_configure(false, nullptr, err, sizeof(err));  // estimated again for what follows
    fs::remove_all(dir, ec);
}

static void check_threads() {
    std::printf("plans made, used and destroyed from four threads at once\n");
    std::atomic<int> bad{0};
    std::vector<std::thread> threads;
    for (int t = 0; t < 4; ++t) {
        threads.emplace_back([t, &bad] {
            for (int r = 0; r < 20; ++r) {
                const uint32_t n = 256u << ((t + r) % 5);
                const std::vector<double> x = noise(n, 100 * t + r);
                FftRealD* f = (r % 2) ? fft_reald_create_reused(n) : fft_reald_create(n);
                std::vector<double> out(2 * (n / 2 + 1)), work(n), back(n);
                fft_reald_forward(f, x.data(), out.data(), work.data());
                fft_reald_inverse(f, out.data(), back.data());
                double e = 0.0;
                for (uint32_t i = 0; i < n; ++i) e = std::fmax(e, std::fabs(back[i] - x[i]));
                if (!(e < 1e-14)) ++bad;
                fft_reald_destroy(f);
            }
        });
    }
    for (std::thread& th : threads) th.join();
    check("round trips off by more than 1e-14 in 80 (4 threads x 20)", bad.load(), 0, 0);
}

// One plan, made once, used by four threads at once on their own arrays (fft.h: "A plan may be used by several threads
// at once"), each comparing its round trips and spectra with those of the plan used alone.
static void check_shared_plan() {
    std::printf("one plan used by four threads at once\n");
    const uint32_t n = 4096;
    FftRealD* f = fft_reald_create_reused(n);
    std::vector<std::vector<double>> xs, refs;
    for (int t = 0; t < 4; ++t) {
        xs.push_back(noise(n, 500 + t));
        std::vector<double> out(2 * (n / 2 + 1)), work(n);
        fft_reald_forward(f, xs.back().data(), out.data(), work.data());
        refs.push_back(out);
    }
    std::atomic<int> bad{0};
    std::vector<std::thread> threads;
    for (int t = 0; t < 4; ++t) {
        threads.emplace_back([t, f, &xs, &refs, &bad] {
            std::vector<double> out(2 * (n / 2 + 1)), work(n), back(n);
            for (int r = 0; r < 200; ++r) {
                fft_reald_forward(f, xs[t].data(), out.data(), work.data());
                fft_reald_inverse(f, out.data(), back.data());
                double e = 0.0;
                for (uint32_t i = 0; i < n; ++i) e = std::fmax(e, std::fabs(back[i] - xs[t][i]));
                if (!(e < 1e-14) || out != refs[t]) ++bad;
            }
        });
    }
    for (std::thread& th : threads) th.join();
    fft_reald_destroy(f);
    check("transforms differing from the plan's alone, or round trips off by more than 1e-14, in 800 (4 x 200)",
          bad.load(), 0, 0);
}

// The interface of the FFT library (fft.h; framework_plan.md, Sections 178.5 and 178.6): the version of its functions,
// which the launcher, the engine and the gateway compare with fft.h's, and whether it measures, true of FFTW alone.
static void check_interface() {
    check("the FFT functions' version (fft_interface_version) against fft.h's kFftInterfaceVersion",
          fft_interface_version(), kFftInterfaceVersion, 0);
    const bool fftw = std::strncmp(fft_backend_text(), "FFTW", 4) == 0;
    check("measures its plans (fft_backend_measures; 1: yes), as FFTW alone does", fft_backend_measures() ? 1 : 0,
          fftw ? 1 : 0, 0);
}

int main() {
    std::printf("FFT: %s\n", fft_backend_text());
#ifdef SCM_MKL
    check("oneMKL's sequential layer: threads it may use (mkl_get_max_threads)", mkl_get_max_threads(), 1, 0);
#endif
    check_interface();
    check_against_dft();
    check_against_pocketfft();
    check_alignment_and_in_place();
    check_inverse();
    check_wisdom();
    check_threads();
    check_shared_plan();
    std::printf("%d of %d checks failed\n", g_failed, g_count);
    return g_failed ? 1 : 0;
}
