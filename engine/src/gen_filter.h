// A filter on each generator source (framework plan, Section 31; notes/framework/interfaces.md, Section 25).
//
// There are kGfSlots filter slots f: the tones 0 to 3 are f = 0 to 3, the source numbers 0 to 7 are f = 4 to 11, and
// the FRA's reserved source is f = 12. A filter is a cascade of second-order sections, of which the last `parallel`
// form a group whose outputs add (the cascade's output enters each), then an FIR; its response is
//
//     H(f) = prod_cascade B_j(z) * sum_parallel B_j(z) * sum_m h_m z^-m,   z = exp(i 2 pi f / fs)   (plan, Eq. 86)
//
// with an empty sum counting as 1. How each kind of source is filtered (interfaces.md, Section 25.2):
//
//   exact, in the render thread   a tone plays A |H(f)| sin(phi + arg H(f)) (plan, Eq. 87), H evaluated again at every
//                                 change of its phase step; DC plays its value times H(0). At a change of frequency or
//                                 of filter, |H| and arg H move to their new values over the ramp (a raised cosine).
//                                 The tone's own phase, the reference of the lock-in, the FRA, the controller and the
//                                 scope trigger, is not changed.
//   exact, on the command thread  a stepped sine keeps |H(f_k)| and arg H(f_k) per step and its pilot burst filtered as
//                                 a periodic sequence of its own length; a wave becomes the harmonic mode of a table
//                                 with its harmonics C_k (plan, Eq. 89) times H(k f) (Eq. 88); a table played frame by
//                                 frame is filtered circularly by its DFT (Eq. 90); a table played by phase has its
//                                 harmonics multiplied by H(k f) and is played by harmonic synthesis.
//   streaming, in the render      white and pink noise, sweeps, the pass-through and the control outputs: the source's
//   thread                        value, its envelope included, passes through the sections and the FIR (64-bit state,
//                                 zero at the source's start). After the source's own end the filter's free response
//                                 plays on for the FIR's length and then fades out over the ramp, so that the end does
//                                 not step. A change of filter runs the old and the new filter (the new one from zero
//                                 state) side by side for the ramp and cross-fades between their outputs.
//
// The FRA's swept and periodic runs deconvolve their record by the excitation rendered without the filter, so their
// periodic excitations take the streaming path as well, and the free response plays on exactly while the run records
// (GfSource::hold); the stepped sine stays exact (fra_run.cpp).
//
// Ownership. The command thread keeps its own copy of each slot's filter (GfBank) and builds sources with it. The
// render thread keeps a second copy per slot (GenCommandQueue::filter), handed over through the command queue
// (GC_FILTER_SET) and handed back through the retire queue when it is replaced; a tone holds a borrowed pointer to
// it. A source owns its stepped-sine response, its streaming filters and its tables; they travel with the source as
// its tables do. Nothing
// here allocates or frees in the render thread.
#pragma once

#include <cstdint>

struct Source;
struct Generator;
struct GenCommandQueue;
struct SourceRequest;

// 13 slots: 4 tones + 8 source numbers + the FRA's source (the layout in the header comment above).
constexpr uint32_t kGfSlots = 13;
constexpr uint32_t kGfSourceSlot0 = 4;  // the filter slot of source number 0
constexpr uint32_t kGfFraSlot = 12;     // the FRA's reserved source
// The limits are design choices of framework_plan.md, Section 31 (its table of choices) and interfaces.md,
// Section 25.1: up to 48 sections, so that "the graphic equaliser's 31 bands plus high- and low-pass and peaking
// sections fit"; up to 8 of them in the parallel group, the form of the input filter's step-invariant Bessel design
// (interfaces.md, Section 20.1), which the generator's filter shares.
constexpr uint32_t kGfMaxSections = 48;
constexpr uint32_t kGfMaxParallel = 8;
// 4095 taps for the exact kinds: the plan's table gives the resolution this buys, about 2 fs / L = 23 Hz at 48 kHz,
// paid once when a source is built. 1023 taps for the streaming kinds, which run in the render thread: by Eq. (92),
// P = (5 S + L) fs multiply-adds per second, the largest filter (S = 48, L = 1023) at 192 kHz costs
// (5 x 48 + 1023) x 192 000 = 2.42e8 per second and per source, and 4095 taps would cost 3.4 times as much
// (framework_plan.md, Section 31, text after Eq. (92)).
constexpr uint32_t kGfMaxTaps = 4095;        // any length up to it, symmetric or not (plan Section 64)
constexpr uint32_t kGfMaxStreamTaps = 1023;  // the streaming kinds (plan, Eq. 92)
// The streaming filter works on blocks of at most this many frames (gf_stream_block; the render loop's own pieces).
// A design choice (framework_plan.md, Section 71.2), the same 256 as the input filter's kFilterBlock; the stack
// buffers of the render loop (xb, yb, wb in generator.cpp) hold this many doubles each.
constexpr uint32_t kGfBlock = 256;
// Frames of room after a stream's FIR history: the newest taps - 1 inputs move to the buffer's start only when a block
// would pass its end, once in at least this many frames.
// A design choice (framework_plan.md, Section 71.2): for 1023 taps the move copies 1022 x 8 B, about 8 KiB, once in
// 8192 frames, about 1 byte per frame.
constexpr uint32_t kGfHistoryRoom = 8192;

// One filter: `sections` sections (b0, b1, b2, a1, a2; a0 = 1), the last `parallel` of them summed, then `taps` taps.
// Immutable once built; allocated in one block with std::malloc.
struct GenFilter {
    uint32_t sections;
    uint32_t parallel;
    uint32_t taps;
    uint32_t reserved;
    double fs;  // the sample rate it was designed for
    double sos[kGfMaxSections][5];
    double fir[kGfMaxTaps];
};

// The streaming filter's coefficients and state for one source, in one std::malloc block (the arrays follow the
// header). A stream with no section and no tap passes its input unchanged.
struct GfStream {
    uint32_t sections;
    uint32_t parallel;
    uint32_t taps;
    uint32_t wpos;  // where the FIR's next input goes in `lin`; the taps - 1 inputs before it are its history
    double* sos;    // sections x 5
    double* state;  // sections x 2, transposed direct form II
                    // (the structure of SciPy's sosfilt; see run_section in gen_filter.cpp)
    double* fir;    // taps
    double* lin;    // taps - 1 + kGfHistoryRoom inputs of the FIR, oldest first (plan Section 71)
};

// The filter's part of a source (generator.h, Source::gf). All zero: no filter.
struct GfSource {
    // Tones and DC: the response played, moved over `ramp` frames (a raised cosine) from (mag0, arg0) to (mag1, arg1)
    // starting at move_start; arg1 is unwrapped from arg0 for the move, arg_target is the response's own phase.
    uint32_t exact;        // 1: the tone or DC plays mag sin(phi + arg), or mag cos(arg) for DC
    uint32_t ramp;         // frames of a move, of a cross-fade of streaming filters and of the fade after the end
    const GenFilter* filter;  // tones: the render thread's copy of the slot's filter (borrowed; null: none)
    uint64_t step;         // tones: the phase step at which (mag1, arg_target) is the response
    double mag0, arg0, mag1, arg1, arg_target;
    uint64_t move_start;
    uint32_t move_frames;  // 0: no move under way
    uint32_t cut;          // an urgent stop: no free response after the end
    // Stepped sine: |H(f_k)|, arg H(f_k) for each of n_steps steps, then the filtered pilot (owned).
    double* steps;
    uint32_t n_steps;
    uint32_t fade_frames;  // a cross-fade of streaming filters under way (0: none)
    // Streaming kinds (owned): the filter running now, the one it cross-fades from (null while the fade comes from
    // the unfiltered value), and a change that waits for the cross-fade to end.
    GfStream* stream;
    GfStream* fading;
    GfStream* next;
    uint64_t fade_start;
    // Frames the free response of a filter with sections plays on exactly after the FIR's length, before its fade:
    // 0 for the generator's sources; for an FRA run, the frames it records after its excitation, so that what it
    // records is the excitation filtered linearly (fra_run.cpp).
    uint64_t hold;
};

// ---- the response ---------------------------------------------------------------------------------------------------

// H at the frequency of a 64-bit phase step per frame (2^64 = one cycle per frame), from the exact phase of every
// delay; a null filter is H = 1. (Evaluating at the tone's own step rather than at a frequency in hertz makes H the
// response at exactly the frequency the oscillator plays, f = step fs / 2^64; nco.h.)
void gf_response_step(const GenFilter* f, uint64_t step, double* re, double* im);
// H at bin k of a period of n frames, k fs / n.
void gf_response_bin(const GenFilter* f, uint64_t k, uint64_t n, double* re, double* im);
// The largest pole modulus of the filter's sections (0 without sections).
double gf_max_pole(const GenFilter* f);

// ---- the exact paths ------------------------------------------------------------------------------------------------

// The harmonics of a wave (plan, Eq. 89) as the engine plays it: shape (WaveShape), amplitude a, duty d, duty phase
// D = d 2^64; harmonic k = 1 .. n as (re, im) pairs of C_k, so that x = Re sum_k C_k exp(i k theta).
void gf_wave_harmonics(uint32_t shape, double a, double d, uint64_t D, uint32_t n, double* c);
// A wave (SRC_WAVE) made the harmonic mode of a table, its harmonics C_k (Eq. 89) times H(k f) of filter f
// (null: H = 1), as a filtered wave is; a wave whose row is modulated in angle, or in amplitude by a signal of known
// band, plays this way (gen_mod.h). Returns null, or the reason.
const char* gf_wave_harmonic(const GenFilter* f, Source* s);
// Circular filtering of one period of n frames (plan, Eq. 90), in double: out[m] from in[m]. False if out of memory.
bool gf_filter_periodic(const GenFilter* f, const double* in, uint32_t n, double* out);

// ---- render thread --------------------------------------------------------------------------------------------------

// A tone's sine through its filter at output index n, phase and step as the tone plays them (Eq. 87, with the move).
double gf_tone_sin(GfSource* f, uint64_t n, uint64_t phase, uint64_t step);
// DC's gain: mag cos(arg), with the move.
double gf_dc_gain(GfSource* f, uint64_t n);
// Step k of a stepped sine: |H(f_k)| sin(phase + arg H(f_k)); the pilot's filtered value at frame `rel` of it.
double gf_step_sin(const GfSource* f, uint32_t k, uint64_t phase);
double gf_pilot_value(const GfSource* f, uint64_t rel);
// A streaming source's values x[i] at indices n0 + i, i < count, through its filter (and the cross-fade, and the fade
// after its end), into y[i] (not x): the same as gf_stream_value frame by frame, the FIR over the whole block at once.
void gf_stream_block(GfSource* f, const Source* s, uint64_t n0, uint32_t count, const double* x, double* y);
// The same for one frame.
double gf_stream_value(GfSource* f, const Source* s, uint64_t n, double x);
// Run a stream on one value, or on n values x into y (not x); the same values either way (also for checks).
double gf_stream_run(GfStream* s, double x);
void gf_stream_run_block(GfStream* s, const double* x, double* y, uint32_t n);
// Frames a streaming source plays on after its own end (0 without a streaming filter, or after an urgent stop).
uint64_t gf_tail_frames(const GfSource* f);
// Start a move of a tone's or DC's response to (mag, arg) at index n.
void gf_move(GfSource* f, uint64_t n, double mag, double arg);
// The render thread's part of a filter change on a tone (new filter `nf`, possibly null, at the tone's step) or a DC
// source, from index n.
void gf_set_tone_filter(GfSource* f, const GenFilter* nf, uint64_t step, uint64_t n, uint32_t ramp);
void gf_set_dc_filter(GfSource* f, const GenFilter* nf, uint64_t n, uint32_t ramp);
// A new tone in a slot whose filter is nf: it starts at the response at its step, without a move.
void gf_attach_tone(GfSource* f, const GenFilter* nf, uint64_t step, uint32_t ramp);
// A new streaming filter for a playing source: starts the cross-fade at index n, or waits as `next` while one runs.
// Returns a stream that is no longer needed (to be handed back), or null.
GfStream* gf_stream_change(GfSource* f, GfStream* s, uint64_t n);
// At a block's first index: the stream a finished cross-fade leaves (to be handed back; the caller sets fading to null
// once it has), and the start of a waiting change.
void gf_stream_promote(GfSource* f, uint64_t n);
// True for the kinds that take the streaming filter.
bool gf_streaming_kind(uint32_t source_kind);

// ---- command thread -------------------------------------------------------------------------------------------------

// A copy of a filter, or a stream made from one (null filter: a stream that passes its input), with std::malloc.
GenFilter* gf_filter_copy(const GenFilter* f);
GfStream* gf_stream_new(const GenFilter* f);
// Free what a source's filter owns (a source that is never played, or the generator's sources once the render thread
// has stopped).
void gf_source_free(GfSource* f);

// Attach a filter to a source just built for its slot (null: none). Returns null, or the reason it cannot apply (in at
// most 63 characters): a streaming kind with more than kGfMaxStreamTaps taps, or no memory.
const char* gf_prepare(const GenFilter* f, Source* s, uint32_t ramp);
// The streaming filter for a source of any kind: the FRA's swept and periodic excitations, which a run deconvolves
// over its whole record, so that what plays must be the excitation filtered linearly from zero state (fra_run.cpp).
const char* gf_prepare_stream(const GenFilter* f, Source* s, uint32_t ramp);

// The staging area of one slot: what codes 93 and 94 stored under a load number.
struct GfStage {
    int64_t load;       // -1: nothing staged
    uint64_t sections;  // bit j: section j is staged
    uint64_t taps[64];  // bit i % 64 of word i / 64: tap i is staged
    double sos[kGfMaxSections][5];
    double fir[kGfMaxTaps];
};

// The command thread's filters: each slot's filter as it builds sources with it, the staging areas, and what plays in
// each source slot (the last request started there, so that a wave or a table can be built again with a new filter).
struct GfBank {
    double fs;                    // the output's sample rate
    uint32_t ramp;                // the queue's ramp, frames
    GfStage* stage;               // kGfSlots, std::malloc
    GenFilter* filter[kGfSlots];  // null: none; owned
    SourceRequest* request;       // kGfSlots (only the source slots are used), std::malloc
    float* arb_table[kGfSlots];   // owned copy of a started SRK_TABLE's samples for filter rebuilds
    uint32_t active[kGfSlots];    // a source was started in the slot and not switched off since
    uint32_t harmonic[kGfSlots];  // a wave built for the slot plays from its harmonics (its row's angle part is on, or
                                  // its amplitude part with a known band; gen_mod.h)
    uint64_t posted[kGfSlots];    // the queue's head just after that start was posted
    uint64_t burst_period[kGfSlots], burst_on[kGfSlots];
};

bool gf_bank_init(GfBank* b);
void gf_bank_free(GfBank* b);
// A new output stream or sample rate: every filter removed, the staging emptied.
void gf_bank_reset(GfBank* b, double fs, uint32_t ramp);

// Code 93: one section (b0, b1, b2, a1, a2) at `index` under load number `load`. Code 94: eight taps from `first`.
// Each returns null, or the reason for result code 3.
const char* gf_bank_load_section(GfBank* b, uint32_t f, int64_t index, int64_t load, const double* c);
const char* gf_bank_load_taps(GfBank* b, uint32_t f, int64_t first, int64_t load, const double* t);
// Code 95: the slot's filter from the staging area of `load`, with S sections of which P parallel and L taps, designed
// for fs_designed; applied to a source playing in the slot (a wave or table built again on `staging` and posted as a
// replacement, a streaming source given a new stream, a tone or DC moved by the render thread). `rebuild` false: the
// filter is set but nothing is built again (an urgent stop is settling). Returns null, or the reason with *code 3 (or
// 4: the output queue is full).
const char* gf_bank_apply(GfBank* b, GenCommandQueue* q, Generator* staging, uint32_t f, double fs_designed,
                          int64_t S, int64_t load, int64_t P, int64_t L, bool fra_runs, bool rebuild, int* code);
// Code 96: the slot's filter removed, the same way.
const char* gf_bank_off(GfBank* b, GenCommandQueue* q, Generator* staging, uint32_t f, bool fra_runs, bool rebuild,
                        int* code);
// Code 43's results[2]: bit f set while slot f has a filter.
uint32_t gf_bank_bits(const GfBank* b);
// A source just built for slot f (codes 40, 70, 73): attach the slot's filter (see gf_prepare).
const char* gf_bank_prepare(const GfBank* b, uint32_t f, Source* s);
// The same with the streaming filter whatever the source's kind (gf_prepare_stream): the FRA's swept and periodic runs
// (code 73).
const char* gf_bank_prepare_stream(const GfBank* b, uint32_t f, Source* s);
// Bookkeeping of what plays: a source request posted for slot f (code 40), a burst set (code 42), a source switched
// off (code 41, or its client stopped).
void gf_bank_started(GfBank* b, uint32_t f, const SourceRequest* r, const GenCommandQueue* q);
void gf_bank_burst(GfBank* b, uint32_t f, uint64_t period, uint64_t on);
void gf_bank_stopped(GfBank* b, uint32_t f);
