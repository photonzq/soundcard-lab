// Delay between two signals by cross-correlation through the FFT (framework plan, Section 18): the loopback probe
// measures the offset Delta between output and input indices with it, from a broadband stimulus such as noise.
#pragma once

#include <cstdint>

struct DelayEstimate {
    bool ok;
    double lag;      // frames: y[m + lag] best matches x[m]; with a parabolic estimate of the fraction of a frame
    double peak;     // correlation at the peak (its sign is the sign of the gain)
    double quality;  // |peak| / sqrt(sum x^2 sum y^2), y over the frames that line up with x: 1 for a scaled,
                     // delayed copy
};

// Search the lags min_lag .. max_lag (within -(nx - 1) .. ny - 1). Allocates its working arrays; for analysis, not for
// the capture or render threads.
DelayEstimate estimate_delay(const float* x, uint64_t nx, const float* y, uint64_t ny, int64_t min_lag,
                             int64_t max_lag);

// The same, and the correlation r[l] / sqrt(sum x^2 sum y^2) for every lag min_lag .. max_lag in curve (which holds
// max_lag - min_lag + 1 values; lags outside the possible range get 0), to inspect peaks that lie close together.
DelayEstimate estimate_delay_curve(const float* x, uint64_t nx, const float* y, uint64_t ny, int64_t min_lag,
                                   int64_t max_lag, double* curve);

// Find a broadband pilot within a longer recording, then refine its delay using
// the phase slope on the aligned pilot alone. Falls back to the peak parabola.
DelayEstimate estimate_pilot_delay(const float* pilot, uint32_t frames, const float* capture, uint64_t length);
