#include "fft.h"

#include <cstring>
#include <new>

// One-dimensional transforms need no thread pool.
#define POCKETFFT_NO_MULTITHREADING
#include "pocketfft_hdronly.h"

struct FftReal {
    pocketfft::detail::pocketfft_r<float>* plan;
    uint32_t n;
};

FftReal* fft_real_create(uint32_t n) {
    if (n == 0) return nullptr;
    FftReal* f = new (std::nothrow) FftReal;
    if (f == nullptr) return nullptr;
    f->n = n;
    try {
        f->plan = new pocketfft::detail::pocketfft_r<float>(n);
    } catch (...) {
        delete f;
        return nullptr;
    }
    return f;
}

void fft_real_destroy(FftReal* f) {
    if (f == nullptr) return;
    delete f->plan;
    delete f;
}

uint32_t fft_real_length(const FftReal* f) { return f->n; }

int fft_real_forward(const FftReal* f, const float* in, float* out, float* work) {
    const uint32_t n = f->n;
    std::memcpy(work, in, n * sizeof(float));
    try {
        // In place, in FFTPACK's half-complex order: r0, r1, i1, r2, i2, ..., and r_{N/2} last when N is even.
        // pocketfft allocates a scratch array inside this call.
        f->plan->exec(work, 1.0f, true);
    } catch (...) {
        std::memset(out, 0, 2 * (n / 2 + 1) * sizeof(float));
        return -1;
    }
    out[0] = work[0];
    out[1] = 0.0f;
    for (uint32_t k = 1; k < (n + 1) / 2; ++k) {
        out[2 * k] = work[2 * k - 1];
        out[2 * k + 1] = work[2 * k];
    }
    if (n % 2 == 0 && n > 1) {
        out[n] = work[n - 1];
        out[n + 1] = 0.0f;
    }
    return 0;
}

int fft_real_inverse(const FftReal* f, const float* in, float* out) {
    const uint32_t n = f->n;
    // Pack into FFTPACK's half-complex order, then transform backwards with the 1/N normalisation.
    out[0] = in[0];
    for (uint32_t k = 1; k < (n + 1) / 2; ++k) {
        out[2 * k - 1] = in[2 * k];
        out[2 * k] = in[2 * k + 1];
    }
    if (n % 2 == 0 && n > 1) out[n - 1] = in[n];
    try {
        f->plan->exec(out, 1.0f / static_cast<float>(n), false);
    } catch (...) {
        std::memset(out, 0, n * sizeof(float));
        return -1;
    }
    return 0;
}

struct FftRealD {
    pocketfft::detail::pocketfft_r<double>* plan;
    uint32_t n;
};

FftRealD* fft_reald_create(uint32_t n) {
    if (n == 0) return nullptr;
    FftRealD* f = new (std::nothrow) FftRealD;
    if (f == nullptr) return nullptr;
    f->n = n;
    try {
        f->plan = new pocketfft::detail::pocketfft_r<double>(n);
    } catch (...) {
        delete f;
        return nullptr;
    }
    return f;
}

void fft_reald_destroy(FftRealD* f) {
    if (f == nullptr) return;
    delete f->plan;
    delete f;
}

int fft_reald_forward(const FftRealD* f, const double* in, double* out, double* work) {
    const uint32_t n = f->n;
    std::memcpy(work, in, n * sizeof(double));
    try {
        f->plan->exec(work, 1.0, true);
    } catch (...) {
        std::memset(out, 0, 2 * (n / 2 + 1) * sizeof(double));
        return -1;
    }
    out[0] = work[0];
    out[1] = 0.0;
    for (uint32_t k = 1; k < (n + 1) / 2; ++k) {
        out[2 * k] = work[2 * k - 1];
        out[2 * k + 1] = work[2 * k];
    }
    if (n % 2 == 0 && n > 1) {
        out[n] = work[n - 1];
        out[n + 1] = 0.0;
    }
    return 0;
}

int fft_reald_inverse(const FftRealD* f, const double* in, double* out) {
    const uint32_t n = f->n;
    out[0] = in[0];
    for (uint32_t k = 1; k < (n + 1) / 2; ++k) {
        out[2 * k - 1] = in[2 * k];
        out[2 * k] = in[2 * k + 1];
    }
    if (n % 2 == 0 && n > 1) out[n - 1] = in[n];
    try {
        f->plan->exec(out, 1.0 / static_cast<double>(n), false);
    } catch (...) {
        std::memset(out, 0, n * sizeof(double));
        return -1;
    }
    return 0;
}
