// Streaming averaged spectrum (Welch's method) for interleaved multichannel frames.
//
// Conventions follow scipy.signal.welch, so a Python reference gives the same numbers: periodic ("DFT-even")
// windows, the mean of each segment removed (detrend_mean), segments of nfft samples advanced by hop, and the mean of
// |X_k|^2 over the segments. welch_density gives the one-sided power spectral density in FS^2/Hz, FS being full scale
// (sample value 1); welch_power gives the one-sided power spectrum in FS^2, in which a sine of amplitude A centred on a
// bin reads A^2 / 2.
//
// Averaging (WelchConfig.average): AVG_LINEAR is the mean of the segments since the last clear, and with
// average_count = N > 0 it stops at N segments (welch_complete); AVG_EXPONENTIAL starts as the mean and then weights
// each new segment by 1/N, a time constant of N segments; AVG_PEAK_HOLD keeps the largest value of each bin;
// AVG_NONE shows the latest segment. A zero-initialised configuration gives the unbounded linear mean.
//
// Data must be continuous: welch_feed compares each call's first index with the index expected after the previous
// call and starts a new segment if they differ. The caller starts one as well at a break that the block records show
// (blocks_continuous_from in block_log.h). Memory is allocated in welch_init only.
#pragma once

#include <cstdint>

#include "fft.h"
#include "sample.h"

enum WindowKind : uint32_t { WIN_RECT = 0, WIN_HANN = 1, WIN_BLACKMAN_HARRIS = 2, WIN_FLATTOP = 3 };
enum AverageMode : uint32_t { AVG_LINEAR = 0, AVG_EXPONENTIAL = 1, AVG_PEAK_HOLD = 2, AVG_NONE = 3 };

struct WelchConfig {
    uint32_t nfft;
    uint32_t hop;  // samples between segment starts; nfft / 2 for 50 % overlap
    uint32_t channels;
    WindowKind window;
    double sample_rate;
    bool detrend_mean;
    AverageMode average;     // AVG_LINEAR when zero-initialised
    uint32_t average_count;  // N: the linear average stops at N segments (0: never); the exponential's time constant
};

struct Welch {
    WelchConfig cfg;
    FftReal* fft;
    float* window;    // nfft
    double sum_w;     // sum of the window
    double sum_w2;    // sum of its squares
    float* segment;   // channels * nfft, channel c at segment + c * nfft
    uint32_t fill;    // samples per channel in the segment
    float* buf;       // nfft: one windowed channel
    float* work;      // nfft
    float* spec;      // nfft + 2: complex spectrum of one channel
    double* acc;      // channels * (nfft / 2 + 1): the running average of |X_k|^2
    uint64_t segments;  // segments in the average (linear: at most average_count)
    uint64_t next_index;  // index expected at the next call
    bool have_index;
    uint64_t seg_first_index;  // index of segment[0]
    uint64_t acc_first_index;  // index range of the data in acc
    uint64_t acc_end_index;
};

const char* window_name(WindowKind w);

// Fill w[0 .. n-1] with the periodic window; returns false for an unknown kind.
bool window_fill(WindowKind kind, uint32_t n, float* w);

bool welch_init(Welch* s, const WelchConfig* cfg);
void welch_free(Welch* s);

// Drop the average and the partial segment.
void welch_clear(Welch* s);

// Drop the partial segment only, because the next data do not follow on.
void welch_break(Welch* s);

// Feed n_frames interleaved frames whose first frame has index first_index; returns the segments completed.
uint32_t welch_feed(Welch* s, const sample_t* frames, uint64_t n_frames, uint64_t first_index);

inline uint32_t welch_bins(const Welch* s) { return s->cfg.nfft / 2 + 1; }
inline double welch_bin_hz(const Welch* s) { return s->cfg.sample_rate / s->cfg.nfft; }

// One-sided power spectral density of a channel, FS^2/Hz, welch_bins values. Zero before the first segment.
void welch_density(const Welch* s, uint32_t channel, double* out);

// One-sided power spectrum of a channel, FS^2 (a bin-centred sine of amplitude A reads A^2 / 2).
void welch_power(const Welch* s, uint32_t channel, double* out);

// The linear average has reached its count; further segments are ignored until welch_clear.
bool welch_complete(const Welch* s);

// The equivalent noise bandwidth of the window in bins: N sum(w^2) / (sum w)^2.
double welch_enbw_bins(const Welch* s);
