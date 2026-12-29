// Live processing of one capture stream for the clients: the oscilloscope (trigger.h) and the averaged spectrum
// (spectrum.h), published in a results mapping (results_layout.h; notes/framework/interfaces.md, Section 10).
//
// One thread, the engine's processing thread, calls live_poll every few milliseconds and also makes every settings
// call (live_set_scope and the others), so no lock is needed; the capture thread is never touched. live_poll reads the
// frames written since its previous call through a reader the capture thread does not wait for (stream_reader.h),
// feeds each continuous piece to the trigger and the spectrum, starting both again at each break, and publishes:
//   - the newest scope trace the trigger state machine has given since the previous call: the frames of the trace,
//     reduced to minimum-maximum pairs if they are more than max_points, with x0 = (first_index - trigger_time) / fs;
//     every trace it gives, not only the newest, goes into the persistence picture (persistence.h) when that is on,
//     which is published at most at its snapshot rate;
//     the minimum-maximum pairs are an oscilloscope's peak detect acquisition, which stores the largest and the
//     smallest sample of each decimation interval so that narrow pulses are not lost to decimation (Keysight,
//     InfiniiVision 3000 X-Series Oscilloscopes User's Guide, part number 75019-97126, 14th edition, June 2022,
//     Chapter 12, "Peak Detect Acquisition Mode", p. 190); here every frame of the trace falls in exactly one pair;
//   - the spectrum of every channel, and the cross-spectrum of a pair if asked, in the chosen scaling, when new
//     segments have entered the average, at most once every min_publish_frames frames.
#pragma once

#include <cstdint>

#include "correlation.h"
#include "feedback.h"
#include "input_filter.h"
#include "lockin.h"
#include "meters.h"
#include "persistence.h"
#include "results_layout.h"
#include "scope_average.h"
#include "spectrum.h"
#include "rec_trigger.h"
#include "stream_reader.h"
#include "trigger.h"
#include "zoom.h"

struct LiveScopeSettings {
    ScopeConfig scope;    // trigger, mode, span, pre_frames, holdoff, auto_timeout (frames)
    uint32_t max_points;  // values per channel at most; a longer trace becomes max_points / 2 min-max pairs
};

// The lock-in outputs that lockin_run copies and writes at once (live.cpp): the frame buffer it copies them through
// holds this many, 4096 x kLockinChannels floats = 4096 x 96 bytes = 384 KiB, and a longer batch goes out in parts,
// each with its own block record. 4096 is a design choice: a power of two well above a normal poll's batch (the
// processing thread polls every few milliseconds, and even at the highest output rate, the input's own with one
// output per frame, 5 ms at 192 kHz bring 960 outputs), so that a longer batch, after a stall, is the only one split,
// while the buffer stays small whatever the rate. A buffer for the worst case, one output per frame over the whole
// input ring as lockin_out is sized, would take the ring's capacity times 96 bytes: 50 MB at 48 kHz, 201 MB at
// 192 kHz.
constexpr uint32_t kLockinWriteChunk = 4096;

struct Live {
    StreamViews* in;
    uint32_t channels;
    double fs;
    void* res;
    uint32_t scope_slot, spectrum_slot;
    StreamReader reader;
    uint64_t last_break;  // index of the latest break seen (UINT64_MAX: none)
    uint64_t lag_max;           // the most frames waiting at a poll's start since live_take_lag (Section 134.4)
    uint64_t missed_published;  // the lost frames last written into the results mapping's header
    // scope
    bool scope_on;
    LiveScopeSettings scope_set;
    ScopeState scope;
    float* trace;  // (max_trace_frames + 2 kScopeMargin) * channels
    uint64_t max_trace_frames;
    // spectrum
    bool spectrum_on;
    bool spectrum_triggered;
    bool trig_spec_pending;
    uint64_t trig_spec_start;
    double trig_spec_shift;    // frames from the trigger to trig_spec_start, 0 to 1
    float* trig_spec_buf;      // max_nfft * channels
    Welch welch;
    bool welch_ready;
    SpectrumScaling scaling;
    uint32_t max_nfft;
    double* bins;              // max_nfft / 2 + 1
    uint64_t published_segments;
    uint64_t last_spectrum_end;
    uint64_t min_publish_frames;
    double* cross;  // 2 * (max_nfft / 2 + 1): the cross-spectrum before scaling to dB
    // lock-in
    bool lockin_on;
    const FastLockin* fast;  // the fast demodulators and the controller, for the snapshot's last rows (or null)
    const Controller* ctl;
    LockinBank lockin;
    StreamViews* lockin_stream;  // kLockinChannels channels at the bank's output rate
    uint32_t lockin_slot;
    uint32_t lockin_generation;
    char lockin_name[64];
    LockinOutput* lockin_out;
    uint32_t lockin_out_cap;
    // kLockinWriteChunk frames of kLockinChannels floats: a part of a batch's outputs laid out as the lock-in
    // stream's frames, allocated once with lockin_out so that lockin_run allocates nothing in the processing thread
    float* lockin_frames;
    bool lockin_break_pending;  // the next block of the lock-in stream starts a session
    uint64_t lockin_last_snapshot;
    uint64_t lockin_refused;     // outputs that did not fit because a reader held the lock-in stream
    // meters (meters.h)
    bool meters_on;
    MeterBank meters;
    uint32_t meters_slot;
    // The input filter (input_filter.h): `in` is then the filtered stream, and the lock-in reads the raw one through
    // its own reader, since it bypasses the filter (framework plan, Section 27.6).
    StreamViews* raw;
    StreamReader raw_reader;
    bool raw_separate;
    bool filtered_active;  // a filter is set on some channel: results of the filtered stream say so (RESF_FILTERED)
    // The scope's persistence (persistence.h; interfaces.md, Section 24).
    bool persist_ready;          // the slot exists (live_persist_init)
    bool persist_on;
    Persist persist;
    uint32_t persist_slot;
    uint64_t persist_every;      // frames of capture between snapshots
    uint64_t persist_last;       // capture index of the latest snapshot
    bool persist_due;            // a snapshot goes out at the next poll, whatever the rate (after a setting)
    bool persist_dirty;          // traces counted since the latest snapshot
    double persist_last_fade;    // the fade of the latest snapshot
    double persist_tag;          // the client's number for its latest setting
    uint64_t persist_lost;       // traces not counted because their frames were overwritten or contain a break
    // The X-Y picture (persistence.h, PERSIST_XY; interfaces.md, Section 33.5): every piece of input added, its own
    // slot, its pictures on the persistence's schedule.
    bool xy_ready;               // the slot exists (live_xy_persist_init)
    bool xy_on;
    Persist xy;
    uint32_t xy_slot;
    uint64_t xy_every;           // frames of capture between pictures
    uint64_t xy_last;            // capture index of the latest picture
    bool xy_due;                 // a picture goes out at the next poll, whatever the rate (after a setting)
    bool xy_dirty;               // frames added since the latest picture
    double xy_tag;               // the client's number for its latest setting
    // The scope's triggered average (scope_average.h; plan Section 52): the triggers wait in a queue until the frames
    // their record needs (kAvgHalf beyond the trace's end) have arrived.
    bool savg_ready;             // the slot and the buffers exist (live_savg_init)
    uint32_t savg_slot;
    ScopeAverage savg;
    float* savg_rec;             // a record: (max_trace_frames + 2 kAvgHalf) * channels
    float* savg_out;             // the average as interleaved frames: max_trace_frames * channels
    double savg_queue[64];       // trigger times waiting for their frames, oldest first
    uint32_t savg_q_head, savg_q_count;
    bool savg_dirty;             // records added since the average was last published
    bool savg_force;             // publish at the next poll (a setting, a stop or a restart)
    double savg_last_trigger;    // the newest record's trigger time
    uint64_t savg_next_view;     // capture index from which the averaged trace may be published again
    uint64_t savg_next_full;     // and the full-rate average
    // The recording trigger (rec_trigger.h; recording.md, Section 7): a detector of its own on `in`, the input the
    // scope reads, published in its slot when triggers come and at least every 50 ms of capture.
    bool rectrig_ready;          // the slot exists (live_rec_trigger_init)
    uint32_t rectrig_slot;
    RecTrigger rectrig;
    uint64_t rectrig_pub_count;     // records and triggers at the latest publication
    uint64_t rectrig_pub_triggers;
    uint64_t rectrig_next;       // capture index from which the slot is published again without a new trigger
    bool rectrig_due;            // publish at the next poll (a setting, or switched off)
    // The zoom spectrum (zoom.h; framework_plan.md, Section 99): null while off. While it runs, the lock-in is fed in
    // pieces of at most kZoomChunk frames, and each piece's tapped product goes into it.
    bool zoom_ready;             // the slot exists (live_zoom_init)
    uint32_t zoom_slot;
    Zoom* zoom;
    // The correlation page's averager (correlation.h; framework_plan.md, Section 145): null while off. It takes the
    // pieces the spectrum takes; an entry naming an output reads the output's frames from `out`.
    bool corr_ready;               // the slot exists (live_corr_init)
    uint32_t corr_slot;
    Corr* corr;
    uint64_t corr_generation;      // the setting's number (0: never set)
    uint64_t corr_min_publish;     // frames of capture between publications at least (0: every new record)
    uint64_t corr_published_segments;
    uint64_t corr_last_end;        // the end index of the last published average
    uint32_t corr_pub_state;       // the CorrState last published
    bool corr_due;                 // publish at the next poll: after a setting, a hold, a clear or a new offset
    // The output stream, for the averager's output signals: the main loop sets it before each poll, null while the
    // output is not open at the input's rate.
    const StreamViews* out;
};

// The frames beyond each end of a scope trace sent as samples (RESF_MARGIN): the page reads the band-limited waveform
// near the trace's ends by three half-band steps and a cubic (framework_plan.md, Section 155.11). The scope is told
// that the stream ends kScopeMargin frames before its newest frame, so that every trace it gives has those frames
// after its end in the ring already.
// How far the steps reach: the page's half-band steps are Kaiser-windowed sincs with H = 16, 4 and 3 taps on either
// side (32, 8 and 6 taps), the first on the samples, the second on the 2x stream and the third on the 4x stream
// (frontend/web/bandlimit.js, STEPS and step()). A step on points a unit apart loses H - 1 of them at each end, so the
// grid of eight points a frame starts (16 - 1) + (4 - 1) / 2 + (3 - 1) / 4 = 15 + 1.5 + 0.5 = 17 frames after the first
// sample given (bandlimit.js, grid(), `off += (w.length - 1) * unit`), and the Catmull-Rom cubic needs one more grid
// point, 1/8 frame: a span drawn whole needs about 17.1 frames beyond each end, which 20 cover (Section 155.11: "The
// steps of Section 155.3 need 15 + 1.5 + 0.5 = 17 frames beyond each end and the cubic one more, which 20 cover").
// The 3 frames beyond the 17.1 are a design choice (a round number). A trace published 20 frames
// later costs 20 / 48 000 = 0.42 ms at 48 kHz.
constexpr uint32_t kScopeMargin = 20;

// The longest scope trace (plan Section 57): 10 s of the input, at most its ring less 0.1 s, so that a trace's
// first frames are still in the ring when its last arrive (the ring, rounded up to a power of two from its 10 s, leaves
// 0.9 s or more at every common rate).
// The 10 s is the user's choice (framework_plan.md, Section 57: "to enlarge the scope's span ten times (to 10 s)");
// the 0.1 s kept free is a choice of the same section's table ("the input ring less 0.1 s"), for the reason given
// above. The ring's default length is 10 s (engine_main.cpp, --ring-seconds) rounded up to
// a power of two of frames (ring.h): at 48 kHz 480 000 becomes 2^19 = 524 288 frames, 10.92 s; at 44.1 kHz 441 000
// becomes 524 288, 11.89 s; at 96 and 192 kHz 10.92 s again. So 10 s of trace fit with at least 0.92 s to spare.
inline uint32_t live_max_trace_frames(uint32_t rate, uint64_t ring_capacity) {
    const uint64_t want = 10ull * rate, margin = rate / 10;
    const uint64_t room = ring_capacity > margin ? ring_capacity - margin : 0;
    return static_cast<uint32_t>(want < room ? want : room);
}

// The results slots must exist in the mapping: scope_slot of kind RES_SCOPE with max_points >= the largest
// max_points used, spectrum_slot of kind RES_SPECTRUM with max_points >= max_nfft / 2 + 1, both with max_channels >=
// the stream's channels.
bool live_init(Live* L, StreamViews* in, void* results, uint32_t scope_slot, uint32_t spectrum_slot,
               uint64_t max_trace_frames, uint32_t max_nfft);
void live_free(Live* L);

// Scope: span at most max_trace_frames, max_points at most the slot's. Taking new settings re-arms the trigger.
bool live_set_scope(Live* L, const LiveScopeSettings* s);
void live_scope_arm(Live* L);
void live_scope_off(Live* L);
// The generator trigger's new reference (its tone on a new grid, or a new offset Delta) written into the scope: its
// settings, whether it is on, Single's held trace and the triggers waiting stay; the average starts again, since its
// records would now lie on another grid (race_audit.md, RACE-2).
void live_scope_follow_generator(Live* L, const TriggerConfig* trig);

// Spectrum: nfft at most max_nfft; channels in the configuration is replaced by the stream's. New settings or a
// clear start the average again. min_publish_frames limits the publishing rate (0: every new segment).
// When triggered is true, segments are taken only on scope trigger events (nfft frames starting at the trace start).
bool live_set_spectrum(Live* L, const WelchConfig* cfg, SpectrumScaling scaling, uint64_t min_publish_frames,
                       bool triggered = false);
void live_spectrum_clear(Live* L);
void live_spectrum_off(Live* L);
// The cross-spectrum of channels a and b as one more row of the spectrum (form CROSS_MAGNITUDE or CROSS_REAL in dB,
// CROSS_REAL_SIGNED linear with its sign), channel b with the opposite sign when invert is set (RESF_CROSS_INVERTED;
// plan Section 85.6), or none (CROSS_OFF); the average starts again. The spectrum slot needs max_channels of the
// stream's channels plus 1.
bool live_spectrum_cross(Live* L, CrossForm form, uint32_t a, uint32_t b, bool invert = false);
// Hold (true) or continue (false) the average; holding publishes the current average once with RESF_HELD.
void live_spectrum_hold(Live* L, bool held);

// The lock-in. live_lockin_init sets up the bank for the stream (once, after live_init); the bank's settings are then
// made through live_lockin (lockin.h), and after any change of the output rate the caller gives a new lock-in stream
// (kLockinChannels channels at lockin_rate) with live_lockin_stream. live_poll then feeds the bank, writes its outputs
// into the lock-in stream with one block record per batch (device_position = the capture index of the first output),
// and publishes the snapshot in slot lockin_slot (kind RES_LOCKIN) at most ten times a second of capture.
bool live_lockin_init(Live* L, uint32_t lockin_slot);
// The raw stream for the lock-in when `in` is the filtered stream (call after live_init, before live_lockin_init).
bool live_set_raw(Live* L, StreamViews* raw);
inline LockinBank* live_lockin(Live* L) { return &L->lockin; }
void live_lockin_stream(Live* L, StreamViews* stream, const char* name, uint32_t generation);
void live_lockin_snapshot(Live* L);  // publish the snapshot now (after a settings change)

// The meters (interfaces.md, Section 19): live_meters_init sets up the bank for the stream (once, after live_init),
// with the update interval interval_s; live_poll then feeds every continuous piece to it and publishes the last
// completed interval in slot meters_slot (kind RES_METERS). live_meters_set changes the interval or switches the
// meters off (interval_s <= 0) and on again; live_meters_reset starts Leq, the largest levels and the holds again.
bool live_meters_init(Live* L, uint32_t meters_slot, double interval_s);
void live_meters_set(Live* L, double interval_s);
void live_meters_reset(Live* L);
// How the meters read their peaks, for every channel (meters.h, meters_set_peaks; interfaces.md, Section 19.3).
void live_meters_peaks(Live* L, uint32_t method);
// The meters' harmonic readings (interfaces.md, Section 26.6; meters.h): on or off with a window, and the reference
// tone's phase on the input's index each time it changes (meters_harmonics_reference).
void live_meters_harmonics(Live* L, bool on, HarmonicsWindow window);
void live_meters_harmonics_reference(Live* L, bool playing, const DemodRef* ref, uint64_t change_index,
                                     uint64_t quiet_frames);

// The scope's persistence (interfaces.md, Section 24): live_persist_init checks the slot (kind RES_PERSIST, room for
// the largest picture of min(channels, kPersistMaxChannels) channels); live_set_persist then takes the settings
// (PERSIST_ON in cfg->flags; without it the persistence is off and its buffers freed), clears the picture and
// publishes it at the next poll; afterwards every trace the scope takes is counted, and the picture is published at
// most rate_hz times a second of capture while it changes. tag is any number the client chooses; the picture carries
// it back. Taking scope settings with another span or trigger position clears the picture. While the persistence is
// on, the scope takes every trigger whose trace does not overlap the one before; while it is off, one trigger at a time
// (trigger.h, scope_every_trace).
bool live_persist_init(Live* L, uint32_t persist_slot);
// The scope's triggered average (scope_average.h; plan Section 52): live_savg_init checks the slot (kind RES_SCOPE_AVG,
// max_points of at least max_trace_frames) and allocates the buffers; live_scope_average sets the mode and count and
// starts the average again (it starts again too at every change of the scope's trigger, span or position). While
// it is on, every triggered trace that does not overlap the one before is taken (as for the persistence), resampled
// to its trigger time and added; the scope's slot then holds the average, reduced as a trace is, once it has a record.
bool live_savg_init(Live* L, uint32_t slot);
bool live_scope_average(Live* L, ScopeAverageMode mode, uint32_t count);
void live_scope_average_hold(Live* L, bool held);
void live_scope_average_restart(Live* L);
bool live_set_persist(Live* L, const PersistConfig* cfg, double rate_hz, double tag);

// The X-Y picture (interfaces.md, Section 33.5): live_xy_persist_init checks the slot (kind RES_XY_PERSIST, room for
// the largest picture); live_set_xy_persist takes the settings (PERSIST_ON and PERSIST_XY in cfg->flags; without
// PERSIST_ON it is off and its buffers freed), clears the picture and publishes it at the next poll and then at most
// rate_hz times a second of capture while frames are added; false for settings out of range or a slot not found.
bool live_xy_persist_init(Live* L, uint32_t slot);
bool live_set_xy_persist(Live* L, const PersistConfig* cfg, double rate_hz, double tag);

// The recording trigger (rec_trigger.h; recording.md, Section 7): live_rec_trigger_init checks the slot (kind
// RES_REC_TRIGGER, room for kRecTrigRecords records); live_set_rec_trigger starts it with a trigger on a channel of
// `in` (false for a channel out of range or no slot), live_rec_trigger_reconfigure gives it a new configuration and
// keeps its records (the generator trigger following its tone), live_rec_trigger_off stops it. Each publishes the slot
// at the next poll.
bool live_rec_trigger_init(Live* L, uint32_t slot);
bool live_set_rec_trigger(Live* L, const TriggerConfig* cfg, uint64_t min_gap, uint64_t generation);
void live_rec_trigger_reconfigure(Live* L, const TriggerConfig* cfg);
void live_rec_trigger_off(Live* L);

// The zoom spectrum (zoom.h; interfaces.md, Section 40): live_zoom_init checks the slot (kind RES_ZOOM, room for
// kZoomValues values); live_zoom_set takes a setting (after live_lockin_init), in place when only its update rate,
// count or tag differ from the zoom running (*restarted false), otherwise with a new zoom numbered `generation`
// (*restarted true); null, or why it refused: the setting itself, no lock-in, or, with check_band, the band rule (plan
// Eq. 376) for a demodulator that is on and whose centre is known (its band and limits into buf). live_zoom_off stops
// it and publishes that it is off; live_zoom_average passes an averaging action on.
bool live_zoom_init(Live* L, uint32_t slot);
const char* live_zoom_set(Live* L, const ZoomSettings* s, uint64_t generation, bool check_band, bool* restarted,
                          char* buf, unsigned len);
void live_zoom_off(Live* L);
void live_zoom_average(Live* L, ZoomAverageAction a);

// The correlation page's averager (correlation.h; interfaces.md, Section 41): live_corr_init checks the slot (kind
// RES_CORRELATION, room for kCorrValues values); live_corr_set takes a setting as a new averager numbered `generation`,
// publishing at most once every min_publish_s of capture, with the offset in force for its output signals; null, or
// why it refused (into buf). live_corr_off stops it and publishes that it is off; live_corr_average passes an
// averaging action on; live_corr_offset hands over a new offset (the average starts again when an output is used).
bool live_corr_init(Live* L, uint32_t slot);
const char* live_corr_set(Live* L, const CorrSettings* s, double min_publish_s, uint64_t generation, bool offset_known,
                          double offset_frames, char* buf, unsigned len);
void live_corr_off(Live* L);
void live_corr_average(Live* L, CorrAverageAction a);
void live_corr_offset(Live* L, bool known, double frames);

// Read, process and publish; returns the number of results published.
uint32_t live_poll(Live* L);

// The input frames the analysis lost, overwritten before its readers read them (the filtered and the raw reader),
// since live_init or live_reset_missed; each poll writes the count into the results mapping's header
// (analysis_missed_frames; framework_plan.md, Section 134.4). live_reset_missed starts it again at 0, with the input's
// counters.
uint64_t live_missed_frames(const Live* L);
void live_reset_missed(Live* L);
// The most frames that waited for the reader at the start of a poll since the previous call, then 0 again: how far
// the analysis lagged the input, a few milliseconds' worth while the thread keeps up (framework_plan.md, Section
// 134.4).
uint64_t live_take_lag(Live* L);

// Results of a capture stream, including the completed FRA run, the input filter, the scope's persistence, the
// harmonics of command 97 (slot 8, written by the command's handler, harmonics_command.h), the recording trigger, the
// zoom spectrum (slot 12, written by the zoom's worker thread), the correlation page's averager (slot 13) and the FRA's
// external mode (slot 14, written by the FRA's worker and command thread). kLiveSlots counts the slots requested below
// (0 to 14). kLockinColumns is the number of values in one row of the
// lock-in snapshot, r[0] to r[15] in live.cpp's live_lockin_snapshot (interfaces.md, Section 16.3). In the requests,
// slots whose values are 64-bit (the lock-in's doubles, the recording trigger's two doubles per record) count two
// 32-bit units per value, and the persistence pictures, one byte per pixel, W H / 4 units per channel
// (interfaces.md, Section 24.4); the spectrum slot has one row more than the channels for the cross-spectrum.
constexpr uint32_t kLiveSlots = 15;
constexpr uint32_t kLockinRows = kMaxDemods + kMaxPlls + kFastDemods + 1;  // and the fast ones, the controller
constexpr uint32_t kLockinColumns = 16;
inline void live_slot_requests(uint32_t stream_slot, uint32_t channels, uint32_t max_scope_points, uint32_t max_nfft,
                               ResultSlotRequest out[kLiveSlots], uint32_t max_trace_frames = 0) {
    out[0] = {RES_SCOPE, stream_slot, channels, max_scope_points, "scope"};
    out[1] = {RES_SPECTRUM, stream_slot, channels + 1, max_nfft / 2 + 1, "spectrum"};  // + 1: the cross row
    out[2] = {RES_LOCKIN, stream_slot, kLockinRows, 2 * kLockinColumns, "lockin"};
    out[kFraResultSlot] = {RES_RESPONSE, stream_slot, kFraRows, kFraWindowColumns, "fra"};
    out[kImpulseSlot] = {RES_IMPULSE, stream_slot, kImpulseChannels, kImpulseMaxFrames, "impulse"};
    out[kMetersSlot] = {RES_METERS, stream_slot, channels, kMeterColumns, "meters"};
    out[kFilterSlot] = {RES_FILTER, stream_slot, channels, 2 * kFilterColumns, "filter"};
    out[kPersistSlot] = {RES_PERSIST, stream_slot, channels < kPersistMaxChannels ? channels : kPersistMaxChannels,
                         kPersistMaxWidth * kPersistMaxHeight / 4, "persist"};
    out[kHarmonicsSlot] = {RES_HARMONICS, stream_slot, channels, 2 * kHarmonicsColumns, "harmonics"};
    out[kScopeAvgSlot] = {RES_SCOPE_AVG, stream_slot, channels, max_trace_frames > 0 ? max_trace_frames : max_scope_points,
                          "scope_average"};
    out[kXyPersistSlot] = {RES_XY_PERSIST, stream_slot, 1, kPersistMaxWidth * kPersistMaxHeight / 4, "xy_persist"};
    // two 64-bit values (first, last) per record, counted in 32-bit units
    out[kRecTriggerSlot] = {RES_REC_TRIGGER, stream_slot, 1, 4 * kRecTrigRecords, "rec_trigger"};
    // the values laid out flat (results_layout.h, RES_ZOOM)
    out[kZoomSlot] = {RES_ZOOM, stream_slot, 1, kZoomValues, "zoom"};
    // the rows and their descriptors laid out flat (results_layout.h, RES_CORRELATION)
    out[kCorrSlot] = {RES_CORRELATION, stream_slot, 1, kCorrValues, "correlation"};
    // the band's bins of the external mode's H1, H2, coherence and SNR (results_layout.h, RES_XRESPONSE)
    out[kXResponseSlot] = {RES_XRESPONSE, stream_slot, kXRows, kXMaxBins, "xresponse"};
}
