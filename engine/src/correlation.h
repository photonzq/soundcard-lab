// The correlation page's averager (framework_plan.md, Section 145, as decided in 145.7 to 145.17; notes/framework/
// interfaces.md, Section 41): the autocorrelations of single signals and the cross-correlations of pairs of them,
// averaged over records of their own, whatever the main page's spectrum does.
//
// The signals. Each entry names two signals, a and b (a == b: the autocorrelation of a). A signal is an input channel
// of the analysed stream (id 0 .. kCorrOutput - 1) or an output channel of the output stream (id kCorrOutput + j),
// whose frames come from the output ring: the input's frame n is paired with the output's frame n - Delta
// (framework_plan.md, Eq. 14, n_in = n_out + Delta), Delta being the offset the caller hands over (corr_set_offset; the
// page chooses the gateway's offset record, the FRA's delay kept, or none). The whole part of Delta picks the output's
// frames and the fraction delays the output's transform by exp(-i 2 pi k f / M), so that the lags read from the aligned
// frame.
//
// The records. Every signal an entry uses is cut into records of nfft frames, advanced by hop, as the spectrum's
// segments are (spectrum.h), each record as it is or, with remove_mean, less its own mean (the user's choice, off by
// default: an input's DC offset then stays in, as a constant at every lag, and so does a noise's content slower than
// the record; framework_plan.md, Sections 149.4 to 149.6), then
//   - the circular estimator: the record under the Hann window, a transform of M = nfft points; a row holds the lags
//     -nfft/4 .. nfft/4 (nfft/2 + 1 values), the plain form divided by the window's own circular correlation at each
//     lag, as the main page's correlation was (framework_plan.md, Sections 101.3 and 145.4);
//   - the linear estimator: the record as it is, padded with nfft zeros, a transform of M = 2 nfft points; a row holds
//     the lags -(nfft - 1) .. nfft - 1 (2 nfft - 1 values), the plain form's sum at lag tau divided by its nfft - |tau|
//     products (Eq. 527).
// Each signal is transformed once a record, whatever the number of entries using it.
//
// The sources of the two estimators:
//   - Dividing the correlation of a windowed record by the window's own correlation is P. Boersma, "Accurate
//     short-term analysis of the fundamental frequency and the harmonics-to-noise ratio of a sampled sound",
//     Proceedings of the Institute of Phonetic Sciences, University of Amsterdam, 17, 97-110 (1993), no DOI,
//     https://www.fon.hum.uva.nl/paul/papers/Proceedings_1993.pdf: Section 2, "Windowing and the lag domain", Step 3,
//     Eq. (8), p. 99 (the normalised autocorrelation of a Hanning window) and Eq. (9), p. 100,
//     r_x(tau) ~ r_a(tau) / r_w(tau), "we divide the autocorrelation r_a(tau) of the windowed signal by the
//     autocorrelation r_w(tau) of the window". Boersma pads with zeros and so divides linear correlations, and shows
//     the result only up to half the window length (his Fig. 1, p. 100); the circular estimator here divides circular
//     ones, whose lags beyond nfft/4 would hold too many wrapped products, hence its row of -nfft/4 .. nfft/4
//     (framework_plan.md, Sections 91.2 and 145.4).
//   - The linear estimator's division by nfft - |tau| makes each lag the mean of its products, the "adjusted"
//     estimator that statsmodels computes (statsmodels 0.14.6, statsmodels/tsa/stattools.py, acovf, lines 396-531,
//     BSD-3-Clause: "adjusted : bool ... If True, then denominators is n-k, otherwise n", lines 404-405; the divisors
//     at lines 510-512, and the same zero-padded FFT, at least 2 n + 1 points, at lines 519-524). Padding the record
//     of nfft frames to M = 2 nfft >= 2 nfft - 1 points keeps the circular correlation from wrapping (xcorr.cpp).
//
// The average (framework_plan.md, Section 145.7): each autocorrelation keeps the average of |X_a|^2, each pair that of
// G_ab = conj(X_a) X_b (with b inverted, its negative), and each signal the average of its record energy sum(x^2)
// (under the window for the circular estimator), all with the same weights: the mean of the records since the start
// (AVG_LINEAR, stopping at average_count records when it is set), the exponential mean of time constant average_count
// records after the first average_count (AVG_EXPONENTIAL), or the latest record (AVG_NONE). Peak hold and the vector
// average are refused: neither is an average a correlation can use (Section 101.1). A record holding an input sample at
// or above 0.999 FS on any input channel is left out when reject_overload is set, as the spectrum's are.
//
// The rows (corr_rows): the inverse transform of each average, as the coefficient of Eq. 527, plain: over the square
// root of the two signals' mean record energies, so that one signal on both reads 1 at its lag and every
// autocorrelation reads exactly 1 at lag 0; or the phase transform (a pair's phat): G_ab / |G_ab| transformed back, not
// divided, a pure delay reading 1 at its lag once the records are many. Positive lags: b later than a.
// (The phase transform is the GCC-PHAT weighting of C. H. Knapp and G. C. Carter, cited in correlation.cpp at
// corr_rows. A pure delay b[n] = a[n - d] makes each record's product conj(X_a) X_b = |X_a|^2 exp(-i 2 pi k d / M),
// so the average divided by its magnitude tends to exp(-i 2 pi k d / M), whose inverse transform is 1 at lag d and 0
// elsewhere; plan Section 101.3, Eq. 405.)
//
// Threading: the engine's processing thread makes every call; nothing here blocks. The memory is allocated by
// corr_create.
#pragma once

#include <cstdint>

#include "fft.h"
#include "sample.h"
#include "shm_layout.h"
#include "spectrum.h"

constexpr uint32_t kCorrMinPoints = 1024, kCorrMaxPoints = 524288;  // the spectrum's lengths (Section 145.15)
// The results slot's room in 32-bit values (Section 145.17): rows of lags and a descriptor per row
// (2^22 values = 16 MiB, the user's choice in Section 145.17; one row of the longest linear record, 2 * 524288 - 1
// lags, fits in it four times with its descriptors.)
constexpr uint32_t kCorrValues = 1u << 22;
// The entries and the ids (design choices): an id takes 11 bits in corr_entry_bits, 0 .. 2047, so the inputs take
// 0 .. kCorrOutput - 1 and the outputs kCorrOutput .. 2 kCorrOutput - 1 with kCorrOutput = 1024 = 2^11 / 2. The
// chunk of 8192 input frames bounds the output buffer that one feed reads (out_chunk, kCorrChunk times the output's
// channels) and is a design choice.
constexpr uint32_t kCorrMaxEntries = 1024;  // entries a setting names at most
constexpr uint32_t kCorrOutput = 1024;      // a signal id from here names the output channel id - kCorrOutput
constexpr uint32_t kCorrChunk = 8192;       // input frames handled at a time (the output's frames are read per chunk)
// The automatic peak is sought within this fraction of the lags a row reaches: 0.7 N/4 (circular, Section 91) and
// 0.7 (N - 1) (linear, Section 145.17). The gateway's peaks and the page's shading use it.
// (0.7 is the user's choice, plan Section 91.1, for the circular estimator, whose edges suffer from the wrapped
// products and the window's falling correlation, Section 91.2; Section 145.17 keeps it for the linear one.)
constexpr double kCorrSearchFraction = 0.7;

enum CorrEstimator : uint32_t { CORR_CIRCULAR = 0, CORR_LINEAR = 1 };
// How an output signal's frames are paired with the inputs' (Section 145.12)
enum CorrOffsetSource : uint32_t { CORR_OFFSET_NONE = 0, CORR_OFFSET_DELTA = 1, CORR_OFFSET_FRA = 2 };
enum CorrState : uint32_t {
    CORR_OFF = 0,
    CORR_RUNNING = 1,
    CORR_NO_OFFSET = 2,       // an output signal is used and the offset chosen is not known (no FRA delay kept)
    CORR_NO_OUTPUT = 3,       // an output signal is used and the output stream is not open at the input's rate
    CORR_OUTPUT_BEHIND = 4,   // the output's frames for the input's are not written yet (no offset, output behind)
};
// The averaging's actions (command 26): the average starts again, stops adding records, or adds them again.
enum CorrAverageAction : uint32_t { CORR_AVG_CLEAR = 0, CORR_AVG_STOP = 1, CORR_AVG_CONTINUE = 2 };

struct CorrEntry {
    uint32_t a, b;  // signal ids; a == b: the autocorrelation of a
    bool invert;    // a pair: b with the opposite sign (plan Section 85.6)
    bool phat;      // a pair: the phase transform
};

// An entry in one double of a command record and one 32-bit descriptor of a result: a (11 bits), b (11 bits), invert
// (bit 22), phat (bit 23).
// (24 bits in all: a double holds every integer below 2^53 exactly, so the value survives the command's double, and
// 0x7FF = 2^11 - 1 masks one id.)
inline uint32_t corr_entry_bits(const CorrEntry& e) {
    return (e.a & 0x7FFu) | (e.b & 0x7FFu) << 11 | (e.invert ? 1u << 22 : 0u) | (e.phat ? 1u << 23 : 0u);
}
inline CorrEntry corr_entry_of(uint32_t bits) {
    return CorrEntry{bits & 0x7FFu, (bits >> 11) & 0x7FFu, ((bits >> 22) & 1u) != 0, ((bits >> 23) & 1u) != 0};
}
inline bool corr_is_output(uint32_t id) { return id >= kCorrOutput; }

struct CorrSettings {
    uint32_t nfft;             // a power of two, kCorrMinPoints .. kCorrMaxPoints
    uint32_t hop;              // frames between records: welch_hop_from_overlap(nfft, overlap), overlap <= 31/32
    CorrEstimator estimator;
    AverageMode average;       // AVG_LINEAR, AVG_EXPONENTIAL or AVG_NONE
    uint32_t average_count;    // records: the linear average stops at it (0: never); the exponential's time constant
    bool reject_overload;      // leave out a record holding an input sample at or above 0.999 FS
    bool remove_mean;          // subtract each record's own mean from it first (off by default; Section 149.6)
    CorrOffsetSource offset;   // the gateway's record, the FRA's delay kept, or none
    double tag;                // the client's number, carried back in every result
    uint32_t entries;          // 1 .. kCorrMaxEntries
    const CorrEntry* entry;    // `entries` of them (corr_create copies them)
};

// The values a row holds and the index of lag 0 in it.
inline uint32_t corr_lags(uint32_t nfft, CorrEstimator e) { return e == CORR_LINEAR ? 2 * nfft - 1 : nfft / 2 + 1; }
inline uint32_t corr_center(uint32_t nfft, CorrEstimator e) { return e == CORR_LINEAR ? nfft - 1 : nfft / 4; }
// The most entries the slot's room holds at a record length: each row takes its lags and its descriptor.
inline uint32_t corr_max_entries(uint32_t nfft, CorrEstimator e) {
    const uint32_t r = kCorrValues / (corr_lags(nfft, e) + 1);
    return r < kCorrMaxEntries ? r : kCorrMaxEntries;
}
// The lags (frames) within which the automatic peak is sought: kCorrSearchFraction of nfft/4 or of nfft - 1.
inline double corr_search_lag(uint32_t nfft, CorrEstimator e) {
    return kCorrSearchFraction * (e == CORR_LINEAR ? static_cast<double>(nfft - 1) : static_cast<double>(nfft / 4));
}
// Why a setting is refused (a short reason naming the setting at fault, written into buf), or null. in_channels is the
// input stream's channels; an output signal is taken whatever the output stream, and the averager waits for it
// (CorrState) while the output is not open, lacks the channel, or the offset is not known.
const char* corr_settings_problem(const CorrSettings* s, uint32_t in_channels, char* buf, unsigned len);

struct CorrSignal {
    uint32_t id;          // the signal's id
    float* rec;           // nfft: the record being filled
    double* spec;         // M + 2: its transform in the current record (re, im)
    double energy;        // its record energy in the current record
    double epow;          // the average of its record energies, with the products' weights
};

struct CorrRow {
    CorrEntry e;
    uint32_t sa, sb;      // the signals' indices in Corr::sig
    double* acc;          // the average: |X_a|^2 (M/2 + 1 values) for an autocorrelation, G_ab (re, im) for a pair
};

struct Corr {
    CorrSettings set;     // set.entry points at `rows`' own copy below (corr_create)
    CorrEntry* entry;     // the entries' copy
    double fs;
    uint32_t in_channels;
    uint32_t M;           // the transform's length: nfft (circular) or 2 nfft (linear)
    FftRealD* fft;
    double* window;       // nfft: Hann (circular); null for the linear estimator
    double* wcorr;        // nfft: the window's circular autocorrelation over its value at lag 0 (circular)
    double* buf;          // M
    double* work;         // M
    double* spec;         // M + 2
    double* rot;          // 2 (M/2 + 1): exp(-i 2 pi k f / M) for the offset's fraction f (an output signal used)
    uint32_t n_sig;
    CorrSignal* sig;
    uint32_t n_rows;
    CorrRow* rows;
    bool uses_output;     // an entry names an output signal
    float* out_chunk;     // kCorrChunk * out channels: the output's frames for an input chunk (grown on demand)
    uint64_t out_chunk_cap;  // floats
    // the offset (corr_set_offset)
    bool offset_known;
    double offset;        // Delta, frames
    int64_t offset_whole; // floor(Delta)
    double offset_frac;   // Delta - floor(Delta), 0 .. 1
    // the records
    uint32_t fill;
    uint64_t seg_first_index;
    uint64_t next_index;
    bool have_index;
    uint64_t clip_end;    // 1 + the index of the newest input sample at or above 0.999 FS since the last break, 0: none
    bool held;
    uint64_t segments;
    uint64_t rejected;
    uint64_t skipped;     // latest-record mode: records not transformed, a later one being published first
    uint64_t skip_before; // latest-record mode: a record ending before this index is not transformed (live.cpp sets it)
    bool skip_ahead;      // latest-record mode: of the records a feed completes only the last is transformed
    uint64_t acc_first_index, acc_end_index;
    uint64_t output_lost; // input frames whose output frames were not found (overwritten, not yet written, no stream)
    CorrState state;
    // the equivalent count of records, as the spectrum's (spectrum.h): the overlap's share kept as records enter
    double ovl_extra;
    double* ovl_rho;      // ovl_lags values: the squared overlap correlation of records j hops apart
    double* ovl_w;
    uint64_t* ovl_t;
    uint32_t ovl_lags, ovl_n;
};

// Make an averager for the setting s (corr_settings_problem must accept it) on an input stream of in_channels channels
// at the rate fs; null for no memory.
Corr* corr_create(const CorrSettings* s, double fs, uint32_t in_channels);
void corr_destroy(Corr* c);
// Drop the average and the partial record.
void corr_clear(Corr* c);
// Hold (true) or continue (false) the average: held, records are still cut on the hop grid but not added.
void corr_hold(Corr* c, bool held);
// The offset Delta (frames, n_in = n_out + Delta) that pairs an output's frames with the inputs', or not known; a new
// value starts the average again when an output signal is used. Returns true when the average started again.
bool corr_set_offset(Corr* c, bool known, double delta_frames);
// Feed n interleaved input frames (in_channels each) whose first has the capture index first; out is the output stream
// (null when it is not open at the input's rate). Returns the records added.
uint32_t corr_feed(Corr* c, const sample_t* in, uint64_t n, uint64_t first, const StreamViews* out);
// The data do not follow on (a break in the input).
void corr_break(Corr* c);
// The linear average has reached its count.
bool corr_complete(const Corr* c);
// What the average is worth in independent records, overlap counted (spectrum.h); 0 before the first record.
double corr_equivalent_records(const Corr* c);
// Write every row (n_rows * lags float values, row after row) and then the rows' descriptors (corr_entry_bits, one
// 32-bit value each) into values, which holds at least n_rows * (lags + 1) values. Uses the averager's transform
// buffers: call it between feeds. Rows are zero before the first record.
void corr_rows(Corr* c, float* values);
