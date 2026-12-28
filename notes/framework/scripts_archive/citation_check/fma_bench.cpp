// Section 167.7: the cost of pz_fit.cpp's matrix product for n = 13 (the largest A_aug of a 12-pole fit) with a plain
// multiply-add and with std::fma, against the march of pz_time_response (1000 samples, two state vectors), compiled
// as the gateway is (MSVC /O2, no /arch). Prints the time of each per call, averaged over many calls.
// Build: cl /O2 /EHsc /std:c++17 fma_bench.cpp
#include <chrono>
#include <cmath>
#include <cstdio>
#include <vector>

static std::vector<double> mul_plain(const std::vector<double>& a, const std::vector<double>& b, size_t n) {
    std::vector<double> c(n * n, 0.0);
    for (size_t i = 0; i < n; ++i)
        for (size_t k = 0; k < n; ++k) {
            const double aik = a[i * n + k];
            if (aik == 0.0) continue;
            for (size_t j = 0; j < n; ++j) c[i * n + j] += aik * b[k * n + j];
        }
    return c;
}

static std::vector<double> mul_fma(const std::vector<double>& a, const std::vector<double>& b, size_t n) {
    std::vector<double> c(n * n, 0.0);
    for (size_t i = 0; i < n; ++i)
        for (size_t k = 0; k < n; ++k) {
            const double aik = a[i * n + k];
            if (aik == 0.0) continue;
            for (size_t j = 0; j < n; ++j) c[i * n + j] = std::fma(aik, b[k * n + j], c[i * n + j]);
        }
    return c;
}

static double march(const std::vector<double>& phi, size_t dim, int steps) {
    std::vector<double> x(dim, 0.0), z(dim, 0.0), nx(dim), nz(dim);
    x[dim - 2] = 1.0;
    z[dim - 1] = 1.0;
    double acc = 0.0;
    for (int i = 0; i < steps; ++i) {
        for (size_t r = 0; r < dim; ++r) {
            double sx = 0.0, sz = 0.0;
            for (size_t col = 0; col < dim; ++col) {
                sx += phi[r * dim + col] * x[col];
                sz += phi[r * dim + col] * z[col];
            }
            nx[r] = sx;
            nz[r] = sz;
        }
        x.swap(nx);
        z.swap(nz);
        acc += x[0] + z[0];
    }
    return acc;
}

int main() {
    const size_t n = 13;
    std::vector<double> a(n * n), b(n * n);
    for (size_t i = 0; i < n * n; ++i) {
        a[i] = std::sin(0.37 * i) * 0.1;
        b[i] = std::cos(0.23 * i) * 0.1;
    }
    const int reps = 200000;
    double sink = 0.0;
    auto t0 = std::chrono::steady_clock::now();
    for (int r = 0; r < reps; ++r) sink += mul_plain(a, b, n)[r % (n * n)];
    auto t1 = std::chrono::steady_clock::now();
    for (int r = 0; r < reps; ++r) sink += mul_fma(a, b, n)[r % (n * n)];
    auto t2 = std::chrono::steady_clock::now();
    const int mreps = 2000;
    for (int r = 0; r < mreps; ++r) sink += march(a, n, 1000);
    auto t3 = std::chrono::steady_clock::now();
    const double us_plain = std::chrono::duration<double, std::micro>(t1 - t0).count() / reps;
    const double us_fma = std::chrono::duration<double, std::micro>(t2 - t1).count() / reps;
    const double us_march = std::chrono::duration<double, std::micro>(t3 - t2).count() / mreps;
    std::printf("13 x 13 product: plain %.3f us, std::fma %.3f us (ratio %.2f); march of 1000 samples %.1f us; "
                "pz_expm takes at most about 25 products, so %.1f us plain and %.1f us with fma per exponential "
                "(sink %g)\n", us_plain, us_fma, us_fma / us_plain, us_march, 25 * us_plain, 25 * us_fma, sink);
    return 0;
}
