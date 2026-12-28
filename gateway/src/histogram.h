// The histogram of the samples (interfaces.md, Section 29; framework plan, Section 42): every sample of each input
// channel sorted into bins over a range in full scale, with the channel's mean, deviation, skewness and excess
// kurtosis from its central moments, kept in blocks of a tenth of a second that combine exactly (plan, Eqs. 135 to
// 139), until cleared or over the last seconds. The accumulator below is plain code without the gateway's state, so
// that gateway/checks/histogram_check.cpp can feed it known signals; the module's part (the reader, the settings, the
// messages to the pages) is declared in modules.h.
#pragma once

#include <cmath>
#include <cstdint>
#include <string>
#include <vector>

#include "sample.h"

// One channel's count, mean and central moment sums M2 to M4, and its smallest and largest sample.
struct HistMoments {
    double n = 0, mean = 0, m2 = 0, m3 = 0, m4 = 0;
    double min = INFINITY, max = -INFINITY;
};
void hist_moments_add(HistMoments* m, double x);              // one sample, in one pass (Pébay's update)
void hist_moments_merge(HistMoments* a, const HistMoments& b);  // a and b combined into a (plan, Eqs. 138 and 139)
// (The single-sample update is P. Pebay, "Formulas for robust, one-pass parallel computation of covariances and
// arbitrary-order statistical moments", Sandia report SAND2008-6212 (2008), https://doi.org/10.2172/1028931,
// Corollary 2.2 with Examples 2.1 and 2.2, Eqs. (2.13) and (2.16), p. 11; the merge is the same report's Eqs. (1.3)
// to (1.6), p. 8. histogram.cpp gives the details.)

// The counts and moments of some frames: channels x bins counts, and per channel the samples below and above the
// range, those at or beyond full scale and the moments.
struct HistBlock {
    uint32_t channels = 0, bins = 0;
    std::vector<double> counts;
    std::vector<double> below, above, full_scale;
    std::vector<HistMoments> mom;
    uint64_t frames = 0;
};
void hist_block_init(HistBlock* b, uint32_t channels, uint32_t bins);
void hist_block_clear(HistBlock* b);
void hist_block_merge(HistBlock* a, const HistBlock& b);  // b added to a (same channels and bins)

// The bin of x for a range lo .. hi of `bins` bins (plan, Eq. 135): its index, with *where -1 below the range, 1 above
// it and 0 inside; the last bin also takes x = hi. (numpy.histogram's rule: every bin half-open, [a, b), except the
// last, which is closed; histogram.cpp cites the lines.)
uint32_t hist_bin(double x, double lo, double hi, uint32_t bins, int* where);

struct HistAccum {
    uint32_t channels = 0, bins = 0;
    double lo = -1, hi = 1, window_s = 0, rate = 0;
    uint64_t block_frames = 0;  // round(0.1 rate), at least 1
                                // (the block of max(0.1 s, window_s / 100): plan Section 42 and histogram.cpp)
    HistBlock total;            // until cleared: every finished block
    std::vector<HistBlock> ring;  // over the last seconds: the newest finished blocks
    size_t ring_next = 0, ring_count = 0;
    HistBlock current;  // the block being filled
    double missed = 0;  // frames the reader missed since the last clear
};
// Settings out of range (no bins, not -1 <= lo < hi <= 1, window_s below 0, blocks over 512 MB, no channels or rate)
// are refused with false and nothing changed. Any number of bins and any time (plan Section 57): over window_s the
// blocks are max(0.1 s, window_s / 100) long. (The bound of 512 MB is plan Section 57, Table 118, "Histogram bins /
// time", "blocks within 512 MB", a design choice; the 0.1 s blocks and the 100 blocks are plan Section 42's.)
bool hist_init(HistAccum* h, uint32_t channels, uint32_t bins, double lo, double hi, double window_s, double rate);
void hist_clear(HistAccum* h);
// n frames of `stride` interleaved channels, of which the first h->channels are counted.
void hist_add(HistAccum* h, const sample_t* frames, uint64_t n, uint32_t stride);
// What has been counted, in *out: the total or the newest blocks, with the block being filled.
void hist_snapshot(const HistAccum* h, HistBlock* out);

struct HistStats {
    double n, mean, sd, rms, min, max, skew, exkurt, below, above, full_scale;
};
HistStats hist_stats(const HistBlock& b, uint32_t ch);  // a statistic the samples do not define is NaN
// (sd is the population deviation sqrt(M2 / n); skew and exkurt are the biased sample skewness g1 and excess
// kurtosis g2 of scipy.stats.skew and scipy.stats.kurtosis with their defaults: plan Eq. 137, histogram.cpp)

// The binary message of kind 8 (interfaces.md, Section 29).
std::string hist_message(const HistAccum* h, const HistBlock& snap, double seq, bool held);

// The module's part (the reader, the settings, the state and the messages) is declared in modules.h.
