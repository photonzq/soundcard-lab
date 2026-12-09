// Meters of a capture stream, computed on every frame (notes/framework/interfaces.md, Section 19): per channel the
// true rms, mean, ac rms, peak, maximum, minimum, peak to peak and crest factor of each update interval; the sound
// level with the frequency weightings Z, A and C and the time weightings Fast (125 ms) and Slow (1 s); the
// equivalent continuous level Leq since a reset; and the largest Fast level, peak, maximum and minimum since that reset.
//
// Levels are in dB relative to full scale with a full-scale sine at 0 dB: 10 log10(2 ms) for a mean square ms (AES17).
// A calibration of the channel later adds its offset to them (Pa, V); the meters themselves stay in full scale.
//
// Frequency weightings: the analytic A and C curves of IEC 61672-1, Annex E (poles at 20.598997, 107.65265,
// 737.86223 and 12194.217 Hz), as IIR filters: the poles below 1 kHz by the bilinear transform, the double pole at
// 12194.217 Hz by the bilinear transform prewarped to its own frequency (below sample rates of 27.1 kHz, where that
// frequency is not well below fs/2, by the plain transform, which keeps the filter stable), normalised to 0 dB at 1 kHz. At 48 kHz the
// A filter lies within 0.7 dB of the analytic curve up to 12.5 kHz, 3.0 dB low at 16 kHz and 11.8 dB low at 20 kHz;
// at 96 kHz within 0.2 dB up to 12.5 kHz and 1.4 dB low at 20 kHz (meters_checks in the engine diagnostics).
//
// One thread feeds and reads a bank (the engine's processing thread in live.cpp); nothing is allocated after init.
#pragma once

#include <cstdint>

#include "sample.h"

constexpr uint32_t kMeterMaxChannels = 16;
constexpr uint32_t kMeterColumns = 32;

enum MeterWeighting : uint32_t { MW_Z = 0, MW_A = 1, MW_C = 2 };

// The columns of one channel's row in a published result (float32 values).
enum MeterColumn : uint32_t {
    MC_FLAGS = 0,       // 1: valid; 2: the interval held a break in the data; 4: a sample reached full scale
    MC_RMS = 1,         // true rms over the interval (FS)
    MC_MEAN = 2,        // mean (FS)
    MC_AC_RMS = 3,      // rms after removing the mean (FS)
    MC_PEAK = 4,        // largest magnitude (FS)
    MC_MAX = 5,
    MC_MIN = 6,
    MC_PKPK = 7,
    MC_CREST = 8,       // peak / rms
    MC_LZF = 9,         // time-weighted levels at the end of the interval (dB re FS sine)
    MC_LZS = 10,
    MC_LAF = 11,
    MC_LAS = 12,
    MC_LCF = 13,
    MC_LCS = 14,
    MC_LZEQ = 15,       // equivalent continuous levels since the reset
    MC_LAEQ = 16,
    MC_LCEQ = 17,
    MC_LZFMAX = 18,     // largest Fast level since the reset
    MC_LAFMAX = 19,
    MC_LCFMAX = 20,
    MC_PEAK_HOLD = 21,  // since the reset (FS)
    MC_MAX_HOLD = 22,
    MC_MIN_HOLD = 23,
    MC_LEQ_SECONDS = 24,  // time integrated since the reset
    MC_INTERVAL_S = 25,   // length of the interval just published
};
constexpr float kMeterNoLevel = -999.0f;  // a level of no signal at all

struct MeterBiquad {
    double b0, b1, b2, a1, a2;  // y = b0 x + b1 x1 + b2 x2 - a1 y1 - a2 y2, transposed direct form II
    double s1, s2;
};

struct MeterChannel {
    MeterBiquad a[3];        // A weighting
    MeterBiquad c[2];        // C weighting
    double ms_fast[3], ms_slow[3];  // exponential mean squares for Z, A, C
    double leq_sum[3];       // sums of squares since the reset
    double max_fast[3];      // largest Fast mean square since the reset
    double peak_hold, max_hold, min_hold;
    // the current interval
    double sum, sumsq, peak, mx, mn;
    bool clipped;
};

struct MeterBank {
    double fs;
    uint32_t channels;
    double k_fast, k_slow;     // 1 - exp(-1 / (fs tau))
    double interval_s;
    uint64_t interval_frames;
    uint64_t interval_n;       // frames in the current interval
    bool interval_break;       // a break fell into the current interval
    uint64_t leq_frames;       // frames since the reset
    uint64_t next_index;       // index after the last frame fed
    uint64_t published_end;    // end index of the interval last completed
    uint64_t completed;        // intervals completed since init
    MeterChannel ch[kMeterMaxChannels];
    float row[kMeterMaxChannels * kMeterColumns];  // the last completed interval
};

// fs in Hz; channels at most kMeterMaxChannels; interval_s the update interval (at least 1 ms).
bool meters_init(MeterBank* m, double fs, uint32_t channels, double interval_s);
// A new interval length; the current interval starts again.
void meters_set_interval(MeterBank* m, double interval_s);
// Start Leq, the largest Fast levels and the holds again.
void meters_reset(MeterBank* m);
// Feed frames (interleaved, m->channels per frame) of one continuous piece starting at index first_index;
// after_break marks a piece that follows a break in the data. Returns the number of intervals completed; the last
// completed interval's values are in m->row.
uint32_t meters_feed(MeterBank* m, const sample_t* x, uint64_t first_index, uint64_t frames, bool after_break);

// The magnitude of the digital weighting filter w at frequency f (Hz) for the sample rate fs, 1 at 1 kHz; for checks.
double meters_weighting_gain(double fs, MeterWeighting w, double f);
// The level in dB re a full-scale sine of a mean square, or kMeterNoLevel for none.
float meters_level(double ms);
