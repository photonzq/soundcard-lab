// The input filter (framework plan, Section 27; interfaces.md, Section 20): a high-pass and a low-pass ahead of the
// measurements, written by the capture thread into a filtered ring beside the raw ring, with the same indices.
//
// The gateway designs the filters (SciPy) and loads them as second-order sections in 64-bit float; the engine checks
// that they are finite and stable and runs them, per channel, in the transposed direct form II (framework plan,
// Section 27.3, Eq. 60, which was Eq. 58 when this was first written): a cascade, then a parallel group whose outputs
// are summed (the step-invariant Bessel low-pass, a sum of
// first- and second-order terms, which avoids computing its zeros), then an FIR: the Gaussian linear-phase FIR,
// whose taps are made here from its width, or any taps the gateway loads (code 98; plan Section 64).
// The section's recursion, y = b0 x + s1, s1 <- b1 x - a1 y + s2, s2 <- b2 x - a2 y, is the one SciPy's sosfilt runs,
// so the gateway's designs behave here as they do there (SciPy v1.18.1, scipy/signal/_sosfilt.pyx, _sosfilt_float,
// lines 37-42, where a SciPy row is b0, b1, b2, a0, a1, a2 and a1, a2 are columns 4 and 5; BSD-3-Clause licence).
// The coefficients and states are 64-bit because 32-bit ones can move the poles of a low corner anywhere (plan,
// Section 27.4, Eq. 64 and Figure 53).
// The capture thread takes a new set at the start of a packet, starts the changed channels from the steady state of
// their first frame (no step from a dc offset) and marks a break in the filtered ring there, and a second break at
// the first packet after the filter has settled (by 80 dB, plan Section 27.5, Eq. 66, which was Eq. 64 when this was
// first written). Every break of the raw ring is copied, and the
// filter starts again after it. Channels without a filter are copied unchanged, so the filtered ring is always
// complete.
//
// Threads: filter_submit and the publishing run in the main thread; filter_feed runs in the capture thread, from
// ingest_packet. The hand-over is one buffer and a flag: the main thread writes the buffer only while the flag is
// clear, the capture thread copies it and clears the flag. Nothing in filter_feed allocates, locks or waits.
#pragma once

#include <atomic>
#include <cstdint>

#include "block_log.h"
#include "events.h"
#include "ring.h"
#include "shm_layout.h"

// The limits are design choices. 16 sections hold an eighth-order high-pass and an eighth-order low-pass, four
// sections each (orders 1 to 8, plan Section 27.10, Table 52), with the calibration's equaliser loaded into the same
// 16 (interfaces.md, Section 22.2). 255 taps is the input filter's FIR limit, which plan Section 64.2 keeps so that
// every case it allows costs less than 2.5 % of a core per channel at 192 kHz (plan Table 126); a Gaussian FIR of
// 255 taps reaches down to a corner of about fs / 240 (plan Section 27.3). 32 channels is the width of the channel
// mask, FilterConfig::mask, one bit per channel.
constexpr uint32_t kFilterMaxSections = 16;  // second-order sections per channel (both sides together)
constexpr uint32_t kFilterMaxTaps = 255;     // FIR taps per channel, at most
constexpr uint32_t kFilterMaxChannels = 32;
// The capture thread filters each channel over pieces of at most this many frames (plan Section 71), and a channel's FIR
// history has this much room after it before the newest taps - 1 inputs move to its start.
// With 4096 frames of room the move of at most 254 inputs (2 KiB) happens once in at least 4096 frames (plan
// Section 71.2); 256 frames is the piece the capture thread hands the FIR kernel at once (plan Section 71.2, the
// same size as the generator's kGfBlock); both are design choices.
constexpr uint32_t kFilterBlock = 256;
constexpr uint32_t kFilterHistoryRoom = 4096;
// 80 dB is the plan's settling level (Section 27.5, Eq. 66, t_s = ln(10^4) / (-fs ln |p_max|)); the user chose the
// second break once settled (plan Table 52), and the level of 80 dB is a design choice.
constexpr double kFilterSettleDb = 80.0;     // the second break: once the slowest pole has decayed by this much

// One channel's filter: n_sections sections (b0, b1, b2, a1, a2; a0 = 1), of which the first n_sections -
// n_parallel are chained and the last n_parallel take the cascade's output and are summed; then an FIR of n_taps taps.
struct FilterChannelConfig {
    uint32_t n_sections;
    uint32_t n_parallel;
    uint32_t n_taps;
    double fir_sigma;  // the Gaussian FIR's width in frames, 0 for none (taps follow from it)
    double sos[kFilterMaxSections][5];
    double taps[kFilterMaxTaps];
};

// What the main thread hands to the capture thread: new filters for the channels in `mask`.
struct FilterConfig {
    uint32_t mask;
    uint32_t generation;
    uint64_t settle_frames;  // frames from the change to the second break (0: none)
    FilterChannelConfig ch[kFilterMaxChannels];
};

struct FilterChannelState {
    bool active;      // a section or a tap is set; otherwise the frames are copied
    bool needs_init;  // start from the steady state of the next data frame
    uint32_t n_sections;
    uint32_t n_parallel;
    uint32_t n_taps;
    uint32_t wpos;    // where the FIR's next input goes in lin; the n_taps - 1 inputs before it are its history
    double sos[kFilterMaxSections][5];
    double s[kFilterMaxSections][2];
    double taps[kFilterMaxTaps];
    double lin[kFilterMaxTaps - 1 + kFilterHistoryRoom];  // the FIR's inputs, oldest first (plan Section 71)
};

struct InputFilter {
    StreamViews* out;  // the filtered stream mapping
    uint32_t channels;
    double fs;
    uint64_t largest_write;  // K of the raw stream: no publication of the filtered ring exceeds it
    EventRing* events;
    uint32_t stream_id;
    FilterChannelState* ch;  // channels entries
    // hand-over (main -> capture)
    FilterConfig* pending;
    std::atomic<uint32_t> pending_ready;
    // capture thread
    bool change_pending;     // the next record with frames starts the new filter
    uint32_t change_generation;
    uint64_t change_settle;  // settle frames of that change
    uint64_t settle_at;      // index of the second break, UINT64_MAX for none
    // reported to the main thread
    std::atomic<uint32_t> applied_generation;  // of the last change the capture thread has started
    std::atomic<uint64_t> start_index;         // where it started
    std::atomic<uint64_t> settled_index;       // where it had settled (UINT64_MAX until then)
    std::atomic<uint64_t> fed_frames;          // frames written to the filtered ring so far
    std::atomic<uint64_t> resyncs;             // times the filtered ring had to catch up (should stay 0)
};

// Make a filter for a stream of `channels` channels at fs, writing into `out` (a stream mapping of the raw stream's
// capacity and channels, written from index 0). Every channel starts without a filter.
bool filter_init(InputFilter* f, StreamViews* out, uint32_t channels, double fs, uint64_t largest_write,
                 EventRing* events, uint32_t stream_id);
void filter_free(InputFilter* f);

// The Gaussian low-pass FIR: taps exp(-k^2 / (2 sigma^2)) for k = -L..L, L = ceil(4 sigma), normalised to a sum of 1.
// Returns the number of taps (2 L + 1), or 0 if sigma is not positive or the taps would exceed kFilterMaxTaps.
// The truncation at 4 sigma is the plan's (Section 27.3): the continuous Gaussian has erfc(4 / sqrt(2)) = 6.3e-5 of
// its area beyond +-4 sigma, and the outermost tap is exp(-8) = 3.4e-4 of the centre tap; the width of 4 sigma is a
// design choice. The sum of 1 gives the filter a gain of exactly 1 at 0 Hz, and the symmetric taps
// a linear phase with a delay of L frames.
uint32_t filter_gaussian_taps(double sigma, double* taps);

// The largest pole modulus of one section (b0, b1, b2, a1, a2), or a value >= 1 for an unstable or invalid section.
double filter_section_pole(const double sos[5]);

// Check a channel's filter: finite coefficients, every pole inside the unit circle. Returns null, or the reason.
const char* filter_check(const FilterChannelConfig* c, double* max_pole);

// Frames for the slowest pole to decay by kFilterSettleDb, plus the FIR's length: the distance of the second break.
// (plan Section 27.5, Eq. 66: a pole of modulus p decays as p^n, which reaches 10^(-80/20) = 10^-4 after
// n = ln(10^4) / -ln(p) frames; the FIR forgets its input after n_taps frames.)
uint64_t filter_settle_frames(const FilterChannelConfig* c);

// The response of a channel's filter at frequency f_hz (sections, then the FIR): real and imaginary parts.
void filter_response(const FilterChannelConfig* c, double f_hz, double fs, double* re, double* im);

// Main thread: hand a new set to the capture thread. Waits up to wait_ms for the previous one to be taken; returns
// false if it was not (the input is not running).
bool filter_submit(InputFilter* f, const FilterConfig* cfg, int wait_ms);

// Capture thread, after ingest has appended the raw records [rec_from, rec_to) and written their frames: copy the
// records into the filtered stream and write the filtered frames.
void filter_feed(InputFilter* f, const Ring* raw, const BlockRing* raw_blocks, uint64_t rec_from, uint64_t rec_to);

// The filter slot (interfaces.md, Section 20.3): one row of kFilterColumns 64-bit values per channel.
// 9 header columns (FC_FLAGS to FC_PARALLEL below) and 5 coefficients for each of the kFilterMaxSections sections.
constexpr uint32_t kFilterColumns = 9 + 5 * kFilterMaxSections;
enum FilterColumn : uint32_t {
    FC_FLAGS = 0,        // bit 0 a filter is set, bit 1 it has settled, bit 2 set for another sample rate (off)
    FC_SECTIONS = 1,
    FC_TAPS = 2,
    FC_SIGMA = 3,        // the Gaussian FIR's width in frames
    FC_START = 4,        // input index at which the filter started (-1 before)
    FC_SETTLED = 5,      // input index of the second break (-1 before)
    FC_GENERATION = 6,   // of the change that set this channel
    FC_SETTLE_S = 7,     // settling time of the change, s
    FC_PARALLEL = 8,     // the last FC_PARALLEL of the FC_SECTIONS sections are summed, not chained
    FC_SOS = 9,          // kFilterMaxSections rows of b0, b1, b2, a1, a2
};
