// Changes to the output while it plays (notes/framework/interfaces.md, Sections 6 and 12). The engine's command thread
// posts changes into a single-producer, single-consumer queue; the render thread drains it at the first index of each
// block, in output_render, before gen_render, so that the generator is only ever touched by the render thread.
//
// Tones (codes 20 and 21) work through the generator's own interface: a new tone starts with a ramp; a change of its
// frequency or phase cross-fades into the tone at its phase counted from output frame 0 (interfaces.md, Section 8.6),
// except a change of frequency marked continuous, a knob's step, which is the phase-continuous retune
// (framework_plan.md, Section 154); an amplitude or channel change cross-fades the old tone's ramp-out into a new
// tone's ramp-in at the same frequency and phase, so that the output never steps; a tone switched off ramps out.
//
// The other sources (codes 40 to 42) are built whole by the command thread on a staging generator (gen_commands_build),
// including the tables of the periodic noise, the multitone and the maximum-length sequence, so that the render thread
// never allocates: it only copies the finished source into the generator at the block's first index, with a ramp, and
// a source that replaces another cross-fades with it. A source that has ended is removed from the generator, and the
// memory it owns goes back to the command thread through a second queue (gen_commands_reclaim), which frees it.
//
// A filter on each generator source (gen_filter.h; interfaces.md, Section 25): GC_FILTER_SET hands the render thread
// its own copy of a slot's filter, and a new stream for a streaming source playing there; the copy it replaces, and the
// streams and responses of removed sources, go back through the same retire queue as tables.
//
// For the oscilloscope's generator trigger, the render thread publishes each tone's phase reference (the 64-bit phase
// at an output index and the step per frame) after every change, and the command thread reads it under a sequence
// count (gen_commands_tone_reference).
//
// Modulation on each row (gen_mod.h; framework_plan.md, Section 100): GC_MOD_SET hands the render thread a row's new
// setting (tone = the row, mod = the setting), which gen_mod_set fades in. Sources started for a row are marked with it
// (Source::slot), so that the row's modulation reaches each of them, the old and the new alike during a cross-fade. The
// render thread publishes each row's own modulators' phase references after every batch of commands
// (gen_commands_mod_reference).
#pragma once

#include <atomic>
#include <cstdint>

#include "generator.h"

constexpr uint32_t kMaxTones = 4;        // tone numbers 0 .. 3 (codes 20, 21)
constexpr uint32_t kMaxSourceSlots = 8;  // source numbers 0 .. 7 (codes 40 to 42), separate from the tones
constexpr uint32_t kFraSourceSlot = kMaxSourceSlots;  // reserved for the FRA job
constexpr uint32_t kGenQueue = 64;       // a power of two
constexpr uint32_t kRetireQueue = 64;    // a power of two

// Arbitrary waveform table shared-memory transfer (CMD_TABLE_LOAD = 46).
constexpr char kMagicArbTable[8] = {'S', 'C', 'M', 'T', 'B', 'L', '0', '1'};
constexpr uint32_t kArbTableVersion = 1;
// A table's length is limited only by its 32-bit field and memory (plan Section 57); in cycle mode any length is
// kept, and each frame sums at most kMaxCycleHarmonics of its harmonics (generator.h).
constexpr uint32_t kMaxArbTable = 0xFFFFFFFFu - 1u;
// The longest period of a periodic noise or a multitone, in samples, the user's choice (notes/framework/
// framework_plan.md, Section 147.5, fix B): its table takes 8 bytes a sample (Eq. 530), 128 MiB at this length (5.8
// min at 48 kHz), where the 32-bit field alone would let a period of 2^31 ask for 16 GiB.
constexpr uint32_t kMaxPeriod = 1u << 24;

struct ArbTableShmHeader {
    char magic[8];
    uint32_t version;
    uint32_t length;
};
static_assert(sizeof(ArbTableShmHeader) == 16, "ArbTableShmHeader is 16 bytes");

enum GenCommandKind : uint32_t {
    GC_NONE = 0,
    GC_TONE_SET = 1,
    GC_TONE_OFF = 2,
    GC_SOURCE_SET = 3,
    GC_SOURCE_OFF = 4,
    GC_SOURCE_BURST = 5,
    GC_FRA_SET = 6,
    GC_FRA_STOP = 7,
    GC_FILTER_SET = 8,  // a filter slot's new filter (null: none), and a stream for a streaming source playing there
    GC_MOD_SET = 9,     // a row's modulation (gen_mod.h): tone = the row, mod = the new setting
};

struct GenCommand {
    uint32_t kind;          // GenCommandKind
    uint32_t tone;          // the tone number (tone commands) or the source number (source commands)
    uint32_t channel_mask;  // tones
    uint32_t continuous;    // tones: 1 = a change of frequency keeps the phase running (framework_plan.md, Section 154)
    double freq_hz;         // tones
    double amplitude;       // tones: peak, full scale = 1
    double phase_rad;       // tones: the phase at output frame 0 (interfaces.md, Section 8.6)
    uint64_t burst_period;  // GC_SOURCE_BURST: frames; 0 ends the bursts
    uint64_t burst_on;      // GC_SOURCE_BURST: frames on in each period
    Source source;          // GC_SOURCE_SET: a finished source from gen_commands_build; owns its memory
    uint64_t ticket;        // GC_FRA_SET: identifies the start acknowledgement
    // GC_FILTER_SET (`tone` is the filter slot, gen_filter.h): the render thread's copy of the filter and a new stream
    // for a streaming source playing in the slot (null: none); owned until applied.
    GenFilter* filter;
    GfStream* stream;
    ModSet mod;  // GC_MOD_SET: the row's new setting
    // Set by gen_commands_post: the stop the render thread had applied when the command thread took the command
    // (gen_commands_accept). A tone start, a source start or rebuild, or an FRA start with an older stamp than the
    // stop applied by the time it is taken is dropped: Stop wins (race_audit.md, RACE-3).
    uint64_t stop_gen;
};

// The kinds of source that code 40 starts (notes/framework/interfaces.md, Section 5).
enum SourceRequestKind : uint32_t {
    SRK_WHITE_NOISE = 3,
    SRK_PINK_NOISE = 4,
    SRK_WAVE = 5,
    SRK_DC = 6,
    SRK_SWEEP = 7,
    SRK_PERIODIC_NOISE = 8,
    SRK_MULTITONE = 9,
    SRK_MLS = 10,
    SRK_PASS = 11,     // the pass-through (passthrough.h): sub = PassRing, input = the input channel, amplitude = gain
    SRK_CONTROL = 12,  // a control output: sub = ControlQuantity, input = the fast demodulator, amplitude = the scale
                       // (FS per unit), offset (FS)
    SRK_TABLE = 13,    // arbitrary waveform table loaded with CMD_TABLE_LOAD: sub = 0 cycle (TABLE_HARMONIC),
                       // 1 native rate looping (TABLE_NATIVE), 2 native rate once (TABLE_NATIVE, one-shot)
    SRK_STREAM = 14,   // the playback ring opened with CMD_STREAM_OPEN (playback.h): amplitude = an overall gain;
                       // each channel plays on the outputs and with the gain the ring's header gives it (the mask
                       // is the outputs the client means to use, for the engine's bookkeeping)
};

struct SourceRequest {
    uint32_t kind;          // SourceRequestKind
    uint32_t sub;           // white noise: 0 uniform, 1 Gaussian; wave: WaveShape; sweep: SweepKind; periodic noise:
                            // 0 white, 1 pink, 2 IEC 60268-16 speech; multitone: MultitonePhases
    uint32_t channel_mask;  // bit c: output channel c
    uint32_t n_tones;       // multitone: 1 .. 4
    uint64_t seed;          // white, pink and periodic noise, random multitone phases
    uint32_t period;        // periodic noise and multitone: 2^k frames
    uint32_t order;         // maximum-length sequence: 2 .. 20
    double freq;            // wave frequency, sweep f1, band low of the periodic noise (Hz)
    double amplitude;       // peak, full scale = 1 (rms for the noises; the value for DC)
    double duty;            // wave: 0 < duty < 1
    double freq2;           // sweep f2, band high of the periodic noise (Hz)
    double length_s;        // sweep length
    double fade_s;          // sweep: fades at its ends; the other kinds: the ramp (0: the queue's ramp; < 0: none)
    double period_s;        // sweep: repeat period (0: once)
    double phase_rad;       // wave: starting phase
    uint32_t input;         // pass-through: input channel; control output: fast demodulator
    double offset;          // control output: FS added after the scale
    double tone_freq[4];    // multitone
    double tone_amp[4];     // multitone: peak amplitudes
    const float* table_data;  // SRK_TABLE: borrowed on command thread
    uint32_t table_len;       // SRK_TABLE: sample count
    struct PlaybackView* play;  // SRK_STREAM: the view the source reads (its users are counted by the caller)
};

struct ToneReference {
    std::atomic<uint64_t> seq;  // odd while the render thread writes the fields
    uint32_t playing;
    uint64_t index0;  // output index at which phase0 holds
    uint64_t phase0;  // 64-bit phase, 2^64 = one cycle
    uint64_t step;    // phase step per frame after index0
};

struct GenCommandQueue {
    GenCommand items[kGenQueue];
    std::atomic<uint64_t> head;  // written by the command thread
    std::atomic<uint64_t> tail;  // written by the render thread
    uint32_t ramp_frames;        // ramps of tone starts, stops and amplitude changes, and of the sources by default
    // Render thread only: the generator source that plays each tone and each source number (-1: none).
    int source[kMaxTones];
    double freq[kMaxTones];
    double amplitude[kMaxTones];
    double phase[kMaxTones];  // the phase at output frame 0 each tone was set to
    uint32_t mask[kMaxTones];
    int slot_source[kMaxSourceSlots + 1];
    // Render thread only: each filter slot's filter (gen_filter.h), owned; a replaced one goes to the retire queue.
    GenFilter* filter[kGfSlots];
    std::atomic<uint64_t> applied_index;  // output index of the last change applied (for diagnostics)
    std::atomic<uint32_t> slot_playing;   // bit k: source number k plays (written by the render thread)
    std::atomic<uint64_t> stop_seen;
    std::atomic<uint32_t> dropped;        // source changes dropped because the generator was full
    std::atomic<uint64_t> dropped_by_stop;  // starts dropped because a Stop overtook them (RACE-3; render thread)
    uint64_t post_stop;                   // command thread only: the stamp gen_commands_post gives (stop_gen)
    // Command thread only: each source number's last start (true) or stop posted, and the head just after it; the
    // render thread has applied it once tail reaches that head (gen_commands_playing; race_audit.md, RACE-4).
    uint64_t posted_at[kMaxSourceSlots];
    bool posted_on[kMaxSourceSlots];
    uint64_t posted_tone_at[kMaxTones];  // the same for each tone (gen_commands_tones_playing; RACE-5)
    bool posted_tone_on[kMaxTones];
    std::atomic<uint64_t> fra_ticket;      // release-publishes fra_start for this job
    std::atomic<uint64_t> fra_start;       // exact render index, or UINT64_MAX if the source was refused
    ToneReference tone_ref[kMaxTones];
    // The phase references of the source slots whose source keeps a phase (SRC_TONE, SRC_WAVE), published after every
    // batch of commands; playing is 0 for an empty slot and for a source without a phase (noise, sweep, pass-through).
    ToneReference source_ref[kMaxSourceSlots];
    // Each row's own modulators' phase references (gen_mod.h): [row][0] the amplitude part's, [row][1] the angle part's,
    // published after every batch of commands as the phase at output frame 0 (index0 = 0) and the step.
    ToneReference mod_ref[kModRows][2];
    // Memory of removed sources, from the render thread (writes retire_head) to the command thread (retire_tail).
    void* retire[kRetireQueue];
    std::atomic<uint64_t> retire_head;
    std::atomic<uint64_t> retire_tail;
};

void gen_commands_init(GenCommandQueue* q, uint32_t ramp_frames);

// Command thread: queue a change. Returns false if the queue is full (the caller still owns a GC_SOURCE_SET's source).
// Command thread, when it takes a command: the stamp of the changes it posts from now on is the stop the render
// thread has applied (GenCommand::stop_gen; race_audit.md, RACE-3).
void gen_commands_accept(GenCommandQueue* q);
// Command thread: the source numbers that play (bit k), as the render thread reports them, with the starts and stops
// posted but not yet applied counted as done; a client polling right after a start then does not see the source
// ended (code 43; race_audit.md, RACE-4).
uint32_t gen_commands_playing(const GenCommandQueue* q);
// Command thread: the tones that play (bit t), from their phase references, with the tone starts and stops posted
// but not yet applied counted as done (code 43's results[3], so that a client can follow the engine after a command
// that got no answer in time; race_audit.md, RACE-5).
uint32_t gen_commands_tones_playing(GenCommandQueue* q);
// Command thread, at an urgent stop: the posted starts and stops no longer count (the stop ends every source).
void gen_commands_forget_posted(GenCommandQueue* q);
bool gen_commands_post(GenCommandQueue* q, const GenCommand* c);

// Render thread, at the first index of a block, before gen_render: apply every queued change at `index`.
void gen_commands_apply(GenCommandQueue* q, Generator* g, uint64_t index);
void gen_commands_stop(GenCommandQueue* q, Generator* g, uint64_t index, uint64_t generation);

// Command thread: build the source a request describes on a staging generator with the output's channels and rate
// (never the generator that plays). On success *out holds the source, which owns its memory until it is posted, and
// *info the multitone's crest factor or the sweep's length in seconds after rounding (0 otherwise). On failure *why
// says why.
bool gen_commands_build(Generator* staging, const SourceRequest* r, uint32_t default_ramp, Source* out, double* info,
                        const char** why);

// Command thread: a multitone's tones held at the level limit by the peak of their sum. The sum never exceeds the sum
// of the tones' amplitudes and reaches it where they peak together (framework_plan.md, Section 123, Eq. 488), so when
// that sum passes `limit` every tone of `amps` (n of them, negatives left to the build's refusal) is scaled alike to
// bring it to `limit`. *before is the sum asked for and *after the sum as it will play, the multitone's level. Returns
// true when the sum passed the limit by more than 1e-3 of it (0.009 dB): a smaller excess is at most the gateway's
// rounding of each amplitude to four or more significant digits (5e-4), and is held without a word.
bool gen_hold_multitone(double* amps, uint32_t n, double limit, double* before, double* after);

// Free the memory a source owns (a built source that could not be posted).
void gen_source_release(Source* s);

// Command thread: free the memory of sources that the render thread has removed. Returns the number of blocks freed.
uint32_t gen_commands_reclaim(GenCommandQueue* q);

// Command thread: tone t's phase reference; false if the tone does not play.
// *busy (if given) is set when the reference was being written at every try: false is then not "silent" (RACE-2).
bool gen_commands_tone_reference(GenCommandQueue* q, uint32_t t, uint64_t* index0, uint64_t* phase0, uint64_t* step,
                                 bool* busy = nullptr);

// Command thread: source slot k's phase reference; false if the slot is empty or its source keeps no phase.
bool gen_commands_source_reference(GenCommandQueue* q, uint32_t k, uint64_t* index0, uint64_t* phase0, uint64_t* step);

// Command thread: row r's own modulator of part 0 (amplitude) or 1 (angle): its phase at output frame 0 and step; false
// if that part is off or takes another row or an input.
bool gen_commands_mod_reference(GenCommandQueue* q, uint32_t r, uint32_t part, uint64_t* phase0, uint64_t* step);

// After the render thread has stopped: free the memory of source changes that were never applied, and of retired
// sources not yet reclaimed.
void gen_commands_free(GenCommandQueue* q);
