// The zoom spectrum (framework_plan.md, Section 99, as decided in 99.9 and 99.11; notes/framework/interfaces.md,
// Section 40): a narrow band around the centre of one lock-in demodulator, finely resolved.
//
// The tap. The lock-in bank's demodulator `demod` hands over its IQ product, z[n] = sqrt(2) x[n] exp(-i (h phi[n] -
// phi_0')), plan Eq. (370), before its own sections (lockin.h, LockinTap); its output, history and log are not
// touched. The live processor (live.h) feeds the bank in pieces of at most kZoomChunk frames while the zoom runs, so
// that the tap's buffer stays small, and gives each piece's product to zoom_feed.
//
// The decimation (plan Section 99.4). A chain of m equiripple half-band stages of 160 dB (Table 225; zoom_coeffs.h),
// stage j (from the start) at the input rate fs / 2^j taking the design of its distance d = m - 1 - j from the chain's
// end (d >= 7: d = 7's). Each stage computes only the outputs it keeps, those at its inputs of even index (the
// polyphase form), skips its zero taps and adds each symmetric pair of inputs before it multiplies: K + 1 multiplies per
// real output for a stage of length 4K - 1. Everything is in double precision. The outputs fall at the capture indices
// that are multiples of 2^m, and each stands for the input at its index less tau = sum_j (L_j - 1) / 2 2^j (Eq. 375).
// (Why a half-band, why these lengths and how the taps were made: zoom_coeffs.h. Why tau: a symmetric FIR of length
// L delays by (L - 1)/2 of its own input samples, and stage j's input samples are 2^j frames apart, so the stages'
// delays add to tau frames; plan Section 99.4. Why K + 1 multiplies: of the 4K - 1 taps only the 2K at even
// positions and the centre are nonzero, and the 2K even ones are K mirrored pairs, h[2i] = h[L - 1 - 2i].)
// A reset (a new setting, a break in the data, a new reference, a reference that went missing, the band leaving the
// input's band) clears every stage and drops the outputs of the first 2 tau frames, the whole impulse response, so that
// every output counted was computed from input after the reset alone. The memory is allocated when the zoom is set.
//
// The record (plan Eq. 377). The counted outputs go into a ring, which the worker thread reads; the processing thread
// only writes it and never waits. Records are the consecutive blocks of N outputs from the first output counted after a
// reset. The worker wakes at most 50 ms apart: it transforms every record that has completed since it last looked
// (the window over N; |Z_k|^2 / (sum w)^2 of the lines k = -L/2 .. L/2, L = 25 N / 32 + 1) into the RMS average, which
// stops at its count (avg_count; 0: never) and starts again at Clear, and into a row; and at the update rate it
// transforms the record in progress, the n outputs since the last completed record, under the window over n, the
// samples padded with zeros to N, and publishes the average, the record in progress and the newest rows in the results
// slot "zoom" (results_layout.h, RES_ZOOM). The ring holds at least 2 N outputs and N more than a quarter of a second
// of outputs, so that a completed record is whole when the worker reads it; one overwritten before is counted as lost
// (zoom_lost) and the caller logs it. Where records complete faster than 100 a second, consecutive records are
// averaged (power) into one row, as the main page's spectrogram does above 100 rows a second.
// (The ring's quarter of a second is a margin of five of the worker's 50 ms wakes, so that a record that has just
// completed is still whole while the next one fills and while the worker wakes to read it: a design choice, plan
// Section 99.10. The 100 rows a second follow the spectrogram's rule, interfaces.md, Section 8.)
//
// The span. L - 1 = 25 N / 32 line spacings of f_out / N cover S = 25/32 f_out, the share of the output rate that the
// half-bands keep flat and protected (zoom_coeffs.h). It is the share an FFT analyser of HP's shows: the 35670A
// displays at most 1600 lines over at most 102.4 kHz in one-channel mode (Keysight, 35670A Dynamic Signal Analyzer
// data sheet 5966-3064E, p. 4, "Spans 195.3 mHz to 102.4 kHz", "Minimum resolution 122 uHz (1600 line display)", with
// its footnote "Show all lines mode allows display of up to 131.1 ... kHz", "not alias protected"), sampling at
// 262 144 Hz in that mode (Agilent 35670A Service Guide 35670-90066, p. 1-9, "Sampling period 1 channel mode ...
// (1/262144 Hz)"), so 102.4 kHz / (262.144 kHz / 2) = 0.78125 = 25/32, and 1600 of the 2048 lines up to half the
// sampling rate are shown (plan Section 99.3).
//
// The transform of N complex points is two real ones of fft.h: the real and the imaginary parts apart, joined as
// Z_k = A_k + i B_k and Z_{N-k} = conj(A_k) + i conj(B_k). The plan is fft_reald_create_reused(N), from the wisdom
// (The join: the transform is linear, so Z = DFT(x_r) + i DFT(x_i) = A + i B at every k; fft.h returns A and B for
// k = 0 .. N/2 only, and for real signals A_{N-k} = conj(A_k) and B_{N-k} = conj(B_k), the Hermitian symmetry of a
// real signal's DFT, J. O. Smith III, "Mathematics of the DFT", section "Symmetry", cited in fft.h, which gives the
// second form.)
// (the launcher measures every power of two from 16 to 1048576; framework_plan.md, Sections 98 and 178.6), estimated
// without it; nothing is measured while the engine runs.
//
// A phase offset set on the demodulator while the zoom runs (Auto phase, or one set live) turns the tapped product by a
// constant; the zoom turns it back by the difference from the offset in force at its last reset, so that a record goes
// on without a step (plan Section 99.10).
//
// Threading: the processing thread calls every function here; the worker thread is the zoom's own, started by
// zoom_create and stopped by zoom_destroy, and is the only writer of the results slot while it runs.
#pragma once

#include <atomic>
#include <condition_variable>
#include <cstdint>
#include <mutex>
#include <thread>

#include "fft.h"
#include "lockin.h"
#include "spectrum.h"

// The limits, with their sources. m = 1 .. 20 and N = 128 .. 16384 (25 N / 32 = 100 .. 12 800 line spacings) are the
// user's choices (plan Sections 99.8 and 99.9, item 3). kZoomChunk bounds the tap's buffer (2 x 4096 doubles, 64 KiB)
// and the chain's per-feed arrays; kZoomMaxRows (256) and kZoomRowsPerSecond (100, interfaces.md, Section 8, as the
// spectrogram) bound a result's rows; kZoomMinRate and kZoomMaxRate bound the update rate the window sends
// (interfaces.md, Section 40.2, "the updates a second (0.1 to 30)"). These are design choices.
// kZoomFlatShare: the top of the flat band of the Scarlett 2i2's converter, the CS5381, whose decimation filter is
// flat within -0.1 dB from 0 to 0.47 Fs in its single-speed mode, 2 kHz to 54 kHz (Cirrus Logic, CS5381 data sheet
// DS563F3, October 2021, "Digital Filter Characteristics", p. 7; plan Section 26 and Eq. 376). The same table gives
// 0.45 Fs in double-speed mode (50 kHz to 108 kHz) and 0.24 Fs in quad-speed mode (100 kHz to 216 kHz), so at 96 and
// 192 kHz the band rule below is wider than that converter's flat band.
constexpr uint32_t kZoomMinStages = 1, kZoomMaxStages = 20;     // m (plan Section 99.9, item 3)
constexpr uint32_t kZoomMinPoints = 128, kZoomMaxPoints = 16384;  // N, a power of two: 100 to 12 800 lines
constexpr uint32_t kZoomMaxLines = kZoomMaxPoints / 32 * 25 + 1;  // L = 25 N / 32 + 1 lines in the span
constexpr uint32_t kZoomChunk = 4096;                             // frames the live processor feeds at a time
constexpr uint32_t kZoomMaxRows = 256;                            // rows a result holds at most
constexpr uint32_t kZoomRowsPerSecond = 100;                      // rows a second at most (above: records averaged)
constexpr double kZoomFlatShare = 0.47;  // the top of the converter's flat band over fs (plan Eq. 376; Section 26)
constexpr double kZoomMinRate = 0.1, kZoomMaxRate = 30.0;  // the worker's updates a second

enum ZoomState : uint32_t {
    ZOOM_OFF = 0,
    ZOOM_SETTLING = 1,      // the chain fills after a reset: outputs of the first 2 tau frames are dropped
    ZOOM_RUNNING = 2,
    ZOOM_DEMOD_OFF = 3,     // the tapped demodulator is off
    ZOOM_NO_REFERENCE = 4,  // its reference is missing (a PLL not tracking, the offset Delta not known)
    ZOOM_OUT_OF_BAND = 5,   // the band leaves the input's band (Eq. 376)
};

// The averaging's actions (command 87): the average starts again, stops adding records, or adds them again.
enum ZoomAverageAction : uint32_t { ZOOM_AVG_CLEAR = 0, ZOOM_AVG_STOP = 1, ZOOM_AVG_CONTINUE = 2 };

struct ZoomSettings {
    uint32_t demod;      // the bank's demodulator, 0 .. kMaxDemods - 1
    uint32_t stages;     // m, kZoomMinStages .. kZoomMaxStages
    uint32_t points;     // N, a power of two from kZoomMinPoints to kZoomMaxPoints
    WindowKind window;   // over each record
    uint32_t avg_count;  // records in a complete average; 0: every record until Clear
    double rate_hz;      // the worker's updates a second, kZoomMinRate .. kZoomMaxRate
    double tag;          // the client's number for this setting, carried back in every result
};

// ---- the decimation chain ---------------------------------------------------------------------------------------------

struct ZoomStage {
    uint32_t K;       // symmetric pairs: length L = 4 K - 1
    const double* c;  // K taps c[i] = h[2i] (zoom_coeffs.h); the centre, 1/2, is not stored
    double* buf;      // (L - 1 + cap) complex values (re, im): the last L - 1 inputs, then this feed's
    uint32_t cap;     // inputs a feed may bring
};

struct ZoomChain {
    uint32_t m;
    ZoomStage st[kZoomMaxStages];
    double* out;       // the last stage's outputs of a feed (re, im)
    uint32_t out_cap;
    uint64_t tau;      // frames: sum_j (L_j - 1) / 2 2^j, Eq. (375)
    // For the checks: called after stage j with its outputs (re, im), their count and the first's index in the stage's
    // output rate (capture index / 2^(j + 1)); null in the engine.
    void (*observe)(void* ctx, uint32_t j, const double* out, uint32_t n, uint64_t p0);
    void* observe_ctx;
};

// The design (0 .. 7 of zoom_coeffs.h) of stage j of a chain of m stages: its distance m - 1 - j from the end, at most 7.
uint32_t zoom_stage_design(uint32_t m, uint32_t j);
// Allocate a chain of m stages for feeds of at most max_in frames; false for m out of range or no memory.
bool zoom_chain_init(ZoomChain* c, uint32_t m, uint32_t max_in);
void zoom_chain_free(ZoomChain* c);
void zoom_chain_reset(ZoomChain* c);  // every stage's last inputs to zero
// Feed n <= max_in complex inputs z (re, im) of capture indices first .. first + n - 1, following on from the last feed
// (or from a reset). The outputs, at the capture indices in that span that are multiples of 2^m, go to c->out, the
// first at *index0; returns their count.
uint32_t zoom_chain_feed(ZoomChain* c, const double* z, uint64_t first, uint32_t n, uint64_t* index0);

// The lines of a record of N points: L = 25 N / 32 + 1, k = -(L - 1) / 2 .. (L - 1) / 2.
inline uint32_t zoom_lines(uint32_t N) { return N / 32 * 25 + 1; }
// Why a setting is refused (a reason naming the setting at fault, short enough for a command's reply), or null.
const char* zoom_settings_problem(const ZoomSettings* s, double fs);
// The band rule, Eq. (376): S/2 < f_z < 0.47 fs - S/2 for S = 25/32 f_out; null, or a short reason, with the band and
// its limits written into buf when buf is not null.
// (Below, the band would reach 0 Hz, where the input's negative frequencies, shifted down with the rest, fold in;
// above, it would reach the converter's own transition band; plan Section 99.4.)
const char* zoom_band_problem(double centre_hz, double fs, uint32_t stages, char* buf, unsigned len);

// ---- the zoom -----------------------------------------------------------------------------------------------------------

struct Zoom {
    // the processing thread's
    ZoomSettings set;
    uint64_t generation;      // the setting's number
    double fs;
    void* res;                // the results mapping and the slot the worker publishes in
    uint32_t slot;
    ZoomChain chain;
    double* tapbuf;           // 2 kZoomChunk doubles, the bank's tap's buffer
    double* turned;           // 2 kZoomChunk doubles: the tap turned back by a phase offset set since the reset
    bool have_prev;
    uint64_t next_index;      // the capture index the next piece should start at
    uint64_t valid_from;      // outputs at capture indices from here count (the reset's first frame + 2 tau)
    bool counting;            // an output has been counted since the reset
    uint64_t ref_reset;       // the demodulator's reset_index at the zoom's reset
    uint64_t ref_offset;      // its offset_phase then (64-bit phase)
    double ref_delta;         // the bank's Delta then, for a generator reference
    bool missing;             // the last frame fed had no reference (NaN): the next valid one resets
    uint64_t clip_from;       // outputs at capture indices clip_from .. clip_until mark their records clipped
    uint64_t clip_until;      // (0: none since the reset)
    uint64_t w_local;         // outputs written since the reset (the processing thread's count)
    uint64_t stall_worst_ns;  // the longest feed since the caller last asked (zoom_take_stall)
    uint64_t stall_count;     // feeds longer than kZoomStallNs since then

    // shared with the worker
    uint32_t R;                           // the ring's outputs, a power of two
    double* ring;                         // 2 R doubles
    std::atomic<uint64_t> written;        // outputs counted since the reset
    std::atomic<uint64_t> epoch;          // resets since the setting
    std::atomic<uint64_t> first_out;      // the capture index of the first output counted since the reset
    std::atomic<uint32_t> state;          // ZoomState
    std::atomic<double> centre_hz;        // h f_r, as far as it is known
    std::atomic<uint64_t> clip_index;     // 1 + the capture index of the last clipped input sample, 0: none
    std::atomic<uint32_t> avg_action;     // pending ZoomAverageAction + 1, 0 for none
    std::atomic<uint32_t> avg_count;      // a new count, taken at the next record
    std::atomic<double> rate_hz;          // the updates a second
    std::atomic<double> tag;
    std::atomic<uint64_t> lost;           // records overwritten before the worker read them, since the setting
    std::atomic<uint64_t> lost_logged;    // the caller's count of those it has logged
    std::atomic<uint64_t> progress_transforms;  // the record in progress transformed, since the setting (for checks)

    // the worker
    std::thread worker;
    std::mutex mu;
    std::condition_variable cv;
    bool quit;
    bool wake;
    struct ZoomWork* w;       // the worker's own buffers (zoom.cpp)
};

// 5 ms = 5 000 000 ns, a design choice equal to the period within which the command thread, which also runs the
// analysis, must poll (interfaces.md, Section 11, item 2: "call live_poll(&live) at least every 5 ms"); the console's
// line for it is in interfaces.md, Section 40.1.
constexpr uint64_t kZoomStallNs = 5000000;  // a feed longer than 5 ms is reported (zoom_take_stall)

// Make a zoom with the setting s (zoom_settings_problem must accept it), its chain and ring for the stream's rate fs,
// its worker publishing in slot `slot` of the results mapping res, and the bank's tap set to it; null for no memory.
// generation numbers the setting.
Zoom* zoom_create(const ZoomSettings* s, double fs, void* res, uint32_t slot, LockinBank* bank, uint64_t generation);
// Stop the worker, take the tap back from the bank, free everything; with publish_off, publish a result saying the
// zoom is off.
void zoom_destroy(Zoom* z, LockinBank* bank, bool publish_off);
// The same setting but for its update rate, count and tag: those change in place, nothing starts again.
bool zoom_same_record(const ZoomSettings* a, const ZoomSettings* b);
void zoom_update(Zoom* z, const ZoomSettings* s);
// The averaging's action (ZoomAverageAction), taken by the worker at its next wake.
void zoom_average(Zoom* z, ZoomAverageAction a);
// After lockin_feed: the tap's frames into the chain, the outputs counted into the ring.
void zoom_feed(Zoom* z, const LockinBank* bank);
// The zoom's state as zoom_feed last set it.
inline ZoomState zoom_state(const Zoom* z) { return static_cast<ZoomState>(z->state.load(std::memory_order_relaxed)); }
// Records lost since the last call (the caller logs them), and the processing thread's longest feed (ns) and feeds
// longer than kZoomStallNs since the last call.
uint64_t zoom_take_lost(Zoom* z);
uint64_t zoom_take_stall(Zoom* z, uint64_t* count);
