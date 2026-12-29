// The results mapping: what the engine computes from a capture stream for its clients (oscilloscope traces,
// spectra, frequency responses), in shared memory, with one writer (the engine's processing thread) and any number of
// readers that the writer never waits for (notes/framework/interfaces.md, Section 10).
//
// Layout: a 4096-byte header with a directory of result slots, then the slots. Each slot is a 64-byte control block
// and two buffers of buffer_bytes each. A buffer is a 256-byte ResultBuffer header followed by the values, 32-bit
// floats, channel after channel.
//
// Writing a result: the writer takes the buffer that is not the latest, b = published % 2, stores seq = 2 m + 1 (odd)
// in it, writes the header fields and the values, stores seq = 2 m + 2 with release ordering, and then stores
// published = m + 1 (release), m being the slot's published count before. Reading: load published (acquire); if 0,
// there is no result yet; b = (published - 1) % 2; load the buffer's seq, copy the header and values, load seq again;
// the copy is good if both loads agree and are even, and otherwise the reader starts again (the writer lapped it,
// which at display rates almost never happens).
#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <cstring>

constexpr char kMagicResults[8] = {'S', 'C', 'M', 'R', 'E', 'S', '0', '1'};
// Version 3 added slot 8 (harmonics) after the others, so that no other slot moved, and widened the meters' rows.
// Version 4 gave the FRA slot an eleventh row (the SNR) and the impulse slot a second channel (the noise impulse), plan
// Section 45. Version 5 added slot 9 (the scope's triggered average at full rate) after the others, plan Section 52.
// Version 6 carries the stepped-sine table in windows (FraResultInfo's first_column, columns and norm), so that a run
// may have any number of points, plan Section 57. Version 7 added slot 10 (the X-Y picture, kind 11) after the others,
// plan Section 76.7. Version 8 added PersistResultInfo's frames_held, the frames an X-Y picture holds, plan Section
// 76.9. Version 9 fills frames_held in the scope's pictures too, the traces the picture holds, plan Section 81: a
// gateway that reads it there must not run with an engine that leaves it 0. Version 10 gives each step of a stepped
// sine its own dwell: FraResultInfo's dwell_s is the shortest and dwell_max_s the longest, plan Section 90. Version 11
// added slot 11 (the recording trigger, kind 12) after the others, recording.md Section 7. Version 12 added slot 12
// (the zoom spectrum, kind 13) after the others, framework_plan.md Section 99. Version 13 gives the stepped table
// (slot 3) two rows more, the drive each point was measured at and the automatic level's mark (kFraRows 13),
// framework_plan.md Section 143.7. Version 14 added slot 13 (the correlation page's averager, kind 14) after the
// others, framework_plan.md Section 145. Version 15 lets a scope result hold frames beyond each end of its span
// (RESF_MARGIN) and gives a meters row the peak method in column 36 and an inter-sample over in its flags' bit 3,
// framework_plan.md Section 155.11. Version 16 gives the impulse result's info the band the excitation played
// (ImpulseResultInfo's excite_low_hz and excite_high_hz) and the impulse slot a third channel, the unity path's
// impulse (RESF_UNITY), fra_impulse_review.md, finding 1. Version 17 gives the stepped table (slot 3) two rows more,
// H_r's gain and phase, the ratio of the two inputs' whole-window fits (kFraRows 15), framework_plan.md Section 175.7.
// Version 18 added slot 14 (the FRA's external mode, kind 15) after the others, framework_plan.md Sections 176.9 and
// 176.10.
constexpr uint32_t kResultsLayoutVersion = 18;
constexpr uint32_t kMaxResultSlots = 15;
constexpr uint64_t kResultsHeaderBytes = 4096;
constexpr uint64_t kResultBufferHeaderBytes = 256;

enum ResultKind : uint32_t { RES_NONE = 0, RES_SCOPE = 1, RES_SPECTRUM = 2, RES_RESPONSE = 3, RES_LOCKIN = 4,
                             RES_IMPULSE = 5, RES_METERS = 6, RES_FILTER = 7, RES_PERSIST = 8, RES_HARMONICS = 9,
                             RES_SCOPE_AVG = 10, RES_XY_PERSIST = 11, RES_REC_TRIGGER = 12, RES_ZOOM = 13,
                             RES_CORRELATION = 14, RES_XRESPONSE = 15 };
// RES_RESPONSE (slot 3): a window of the stepped-sine table, at most kFraWindowColumns of its columns (points) from
// FraResultInfo::first_column; the table itself has no limit (plan Section 57).
constexpr uint32_t kFraWindowColumns = 128;
// f, H1 dB, H1 deg, H2 dB, H2 deg, coh, THD dBc, H2 dBc, H3 dBc, H4 dBc, SNR dB, and since layout version 13 the
// drive the point was measured at (dBFS peak) and, with the automatic level, how the point ended (auto_level.h's
// AutoLevelMark, 0 to 4; NaN without it; framework_plan.md, Section 143.7), and since layout version 17 H_r dB and
// H_r deg, the ratio of the reference's and the response's whole-window fits (fra_stepped_ratio, fra.h; NaN without a
// reference input or where it could not be fitted; framework_plan.md, Section 175.7)
constexpr uint32_t kFraRows = 15;
// RES_IMPULSE (slot 4): channel 0 the impulse response; then the noise impulse on the same frames when the run has a
// noise estimate (plan Section 45); then, flagged RESF_UNITY, the unity path's impulse on the same frames, the inverse
// transform of the regularised division's |X|^2 / (|X|^2 + eps) (fra.h; fra_impulse_review.md, finding 1). So
// `channels` is 1, 2 or 3.
constexpr uint32_t kImpulseChannels = 3;
constexpr uint32_t kFraResultSlot = 3;
constexpr uint32_t kImpulseSlot = 4;
// RES_METERS (slot 5): one row of kMeterColumns float32 values per input channel (meters.h, MeterColumn), the
// last completed update interval; first_index and end_index give its span (interfaces.md, Section 19).
constexpr uint32_t kMetersSlot = 5;
// RES_FILTER (slot 6): the input filter (input_filter.h, interfaces.md, Section 20.3). Like RES_LOCKIN, its values are
// 64-bit floats, one row of kFilterColumns per input channel, the slot's max_points counting 32-bit units; bytes 160
// to 223 of its buffer header hold the filtered stream's mapping name.
constexpr uint32_t kFilterSlot = 6;
// RES_PERSIST (slot 7): the scope's persistence picture (persistence.h, interfaces.md, Section 24). Its values are
// bytes, width * height per channel, row by row from the top; points counts 32-bit units, width * height / 4 per
// channel. PersistResultInfo sits at byte 152 of its buffer header; x0 and dx give the time of the first column's left
// edge from the trigger and the time of one column, and trace_frames the span of the traces.
constexpr uint32_t kPersistSlot = 7;
// RES_HARMONICS (slot 8): the harmonics of a range of input frames that command 97 asked for (harmonics.h,
// harmonics_command.h; interfaces.md, Section 26.2). Like RES_LOCKIN, its values are 64-bit floats, one row of
// kHarmonicsColumns per input channel of the stream, the slot's max_points counting 32-bit units.
// HarmonicsResultInfo sits at byte 152 of its buffer header; first_index and end_index give the range used.
constexpr uint32_t kHarmonicsSlot = 8;
// RES_SCOPE_AVG (slot 9): the scope's triggered average at full rate (scope_average.h; plan Section 52), one row of
// `points` = the span's frames per input channel, sample 0 at x0 = -pre / fs from the trigger, written while the
// average runs, at most ten times a second. ScopeResultInfo sits at byte 152 of its buffer header, as of the
// scope's results (slot 0).
constexpr uint32_t kScopeAvgSlot = 9;
// RES_XY_PERSIST (slot 10): the X-Y picture (persistence.h, PERSIST_XY; interfaces.md, Section 33.5), the colour
// grading of the X-Y window: one picture of W H bytes as the persistence slot holds a channel's, points W H / 4, x0
// the left of X's range and dx the width of one column (FS), the metadata PersistResultInfo with records the frames
// counted, skipped and dropped 0.
constexpr uint32_t kXyPersistSlot = 10;
// RES_REC_TRIGGER (slot 11): the recording trigger's newest records (rec_trigger.h; recording.md, Section 7), for an
// armed recorder. Like RES_LOCKIN, its values are 64-bit floats: one row of `points` = 2 n values, the newest n records
// (n at most kRecTrigRecords) oldest first, each its first and its last trigger time (fractional input indices);
// max_points counts 32-bit units. first_index is the first frame scanned since the setting and end_index the frame
// after the last one scanned: every trigger before end_index - 1 is in the records. RecTriggerResultInfo sits at byte
// 152 of its buffer header. The engine publishes it when triggers come and at least every 50 ms of capture.
constexpr uint32_t kRecTriggerSlot = 11;
// RES_ZOOM (slot 12): the zoom spectrum (zoom.h; framework_plan.md, Section 99; interfaces.md, Section 40), written by
// the zoom's worker thread, its only writer while it runs. Its values are 32-bit units laid out flat (channels 1,
// points all of them; the slot's max_channels 1 and max_points kZoomValues): the average's L lines in dBFS
// (10 log10 2P, the power scaling of RES_SPECTRUM), then the record in progress's L lines, then `rows` rows of L lines,
// the oldest first, each the average of `records_per_row` consecutive completed records, then for each row the number
// of its last record since the reset (0 for the first), as two uint32 (low, high). A trace without a value (no record
// averaged yet; no record in progress) holds NaN. L, rows and the rest are in ZoomResultInfo at byte 152; x0 is the
// first line's offset from the centre (Hz), dx the lines' spacing f_out / N, nfft N, window the window over a record,
// enbw_bins its noise bandwidth in lines, segments the records averaged, average_count the count of a complete average
// (0: until Clear), first_index and end_index the capture indices that the averaged records stand for (the outputs'
// indices less tau), and flags RESF_COMPLETE when the average has reached its count and RESF_HELD while it is stopped.
constexpr uint32_t kZoomSlot = 12;
constexpr uint32_t kZoomValues = 1u << 19;  // 32-bit values a zoom result holds at most: its traces and its rows
// RES_CORRELATION (slot 13): the correlation page's averager (correlation.h; framework_plan.md, Section 145;
// interfaces.md, Section 41). Its values are 32-bit units laid out flat (channels 1, points all of them; the slot's
// max_channels 1 and max_points kCorrValues of correlation.h): `rows` rows of `lags` float values, row after row, the
// value i of a row at lag i - center frames (positive: the entry's second signal later), then one uint32 per row, the
// row's entry (correlation.h, corr_entry_bits). rows, lags, center and the rest are in CorrResultInfo at byte 152; x0
// is the first lag in seconds and dx 1 / sample_rate; nfft the record length, hop its advance, window WIN_HANN
// (circular) or WIN_RECT (linear), segments the records averaged, average and average_count the mode and its count,
// equivalent_segments what the average is worth in independent records; first_index and end_index the capture indices
// of the averaged records; flags RESF_COMPLETE when a linear average has reached its count, RESF_HELD while it is
// stopped, RESF_FILTERED when the input filter is on. A result with rows 0 says the averager is off.
constexpr uint32_t kCorrSlot = 13;
// RES_XRESPONSE (slot 14): the FRA's external mode, nothing played and the two inputs averaged per FFT bin
// (framework_plan.md, Sections 176, 176.9 and 176.10; interfaces.md, Section 13.14), its whole band in one buffer per
// update. kXRows float32 rows of `points` values, one value per bin of the band from XResponseResultInfo's first_bin:
// the bin's frequency (Hz), H1's gain (dB) and phase (degrees), H2's gain and phase, the coherence, and the SNR of the
// averaged estimate (dB, framework_plan.md, Eq. 575, with the equivalent count); NaN where a value has no meaning. The
// slot's kind says that nothing was played, the marker the page needs (Section 176.9). Room for kXMaxBins bins: every
// bin up to the Nyquist frequency of the longest segment, 2^18 frames (the user's choice, Section 176.10), so
// 2^17 + 1 bins. Seven rows rather than the stepped table's fifteen: the gateway sets the rest NaN in the table it
// sends, and the slot holds 7 x 131 073 floats, 3.7 MB, where fifteen rows would take 7.9 MB.
constexpr uint32_t kXResponseSlot = 14;
constexpr uint32_t kXRows = 7;
constexpr uint32_t kXMaxSegment = 1u << 18;
constexpr uint32_t kXMaxBins = kXMaxSegment / 2 + 1;
constexpr uint32_t kHarmonicsColumns = 25;
enum HarmonicsColumn : uint32_t {
    HC_VALID = 0,      // 1 if the row holds a result of this request, else 0 (and the whole row 0)
    HC_FREQ = 1,       // f (Hz), the frequency demodulated
    HC_FRAMES = 2,     // frames used
    HC_PERIODS = 3,    // periods used (0 for Hann)
    HC_THD = 4,        // THD (ratio)
    HC_HARMONIC = 5,   // a_k (FS peak) at 5 + 2 (k - 1) and theta_k (rad) at 6 + 2 (k - 1), k = 1 to 10
};
constexpr uint32_t kImpulseMaxFrames = 524288;

// RES_RESPONSE metadata at byte 152 of ResultBuffer, followed by the usual float32 rows.
struct FraResultInfo {
    uint64_t run_id;
    double level_dbfs, settle_s, dwell_s, offset_frames;  // dwell_s: the shortest step's dwell (plan Section 90)
    uint32_t output_channel, response_channel;
    int32_t reference_channel;  // -1 uses the generated sine
    uint32_t normalized;        // 1: H1 is to be normalized by the measured value at 1 kHz, norm_db and norm_deg below
    uint32_t first_column;      // the window's first column of the run's table
    uint32_t columns;           // the table's columns so far (all of them in a complete result)
    double norm_db, norm_deg;   // the 1 kHz value: H1's rows travel un-normalized; the gateway subtracts norm_db only
                                // (its gain; the phase stays as measured, framework_plan.md, Section 115)
    double dwell_max_s;         // the longest step's dwell (version 10; plan Section 90)
};
static_assert(sizeof(FraResultInfo) == 88);  // within the 104 bytes from byte 152 of the buffer header

struct ImpulseResultInfo {
    uint64_t run_id;
    double level_dbfs, low_hz, high_hz, sweep_s, tail_s;  // level_dbfs: the excitation's peak as played (dBFS)
    int64_t first_frame, peak_frame;  // signed offsets from the reference time origin
    uint32_t output_channel, response_channel;
    int32_t reference_channel;
    uint32_t excitation;
    double rms_dbfs;     // the excitation's rms as played, dB re a full-scale sine's rms (AES17); NaN for external
    uint32_t periods;    // periodic excitations: the periods averaged (after one lead-in period); 0 otherwise
    uint32_t level_rms;  // 1: the level was asked for as the rms, 0: as the peak
    // The band the excitation played and the division regularised over (version 16): low_hz to high_hz widened by
    // the margins asked for (fra_excitation_band, fra_run.h; fra_impulse_review.md, finding 1). low_hz and high_hz
    // stay the analysis band.
    float excite_low_hz, excite_high_hz;
};
static_assert(sizeof(ImpulseResultInfo) == 104);  // all of the 104 bytes from byte 152 of the buffer header

// RES_PERSIST metadata at byte 152 of ResultBuffer.
struct PersistResultInfo {
    uint32_t width, height;  // pixels of each channel's picture
    uint32_t flags;          // PersistFlags (persistence.h)
    uint32_t generation;     // incremented by every setting and every clear
    uint64_t records;        // traces counted since the last clear
    uint64_t skipped;        // traces not counted: they overlapped the trace before, or their frames were lost
    double length;           // records or seconds (PERSIST_SECONDS) after which a hit has faded to 1/255; 0: infinite
    // Seconds: how far the whole picture had faded since the latest trace when it was published (1 in records). The
    // bytes do not include it: the page multiplies them by sqrt(fade) and goes on fading (interfaces.md, Section 24.5).
    double fade;
    double tag;              // the number the client gave with its latest setting, to match pictures to settings
    uint64_t dropped;        // triggers the scope accepted but lost because its queue was full
    uint32_t first_row;      // the rows any channel touched since the last clear, first_row .. end_row - 1: every
    uint32_t end_row;        // byte outside them is 0 (persistence.h, persist_rows); 0 and 0 when none
    // What the picture holds (persist_held): the X-Y picture's frames, those of the last `length` seconds by frame
    // number, the frames lost at a break left out (persist_xy_held); the scope's traces, the last `length` of them, or
    // those triggered within the last `length` seconds (plan Section 81); every frame or trace since the last clear with
    // an infinite length.
    uint64_t frames_held;
};
static_assert(sizeof(PersistResultInfo) == 80);  // within the 104 bytes from byte 152 of the buffer header

// RES_HARMONICS metadata at byte 152 of ResultBuffer: what the request asked for.
struct HarmonicsResultInfo {
    uint64_t request;      // the request's number (results[0] of command 97), counted from 1 since the engine started
    uint64_t first_index;  // the first input index of the request (iargs[0])
    uint64_t frames;       // the frame count of the request (iargs[1])
    uint32_t window;       // HarmonicsWindow: 0 whole periods, 1 Hann
    uint32_t input;        // 0 the raw input, 1 the filtered input
    int32_t reference;     // the reference tone, 0 to 3, or -1 for none
    uint32_t mask;         // the channels of the request (bit c: input c)
    uint32_t harmonics;    // K of the request, 1 to 10 (harmonics above 0.49 fs are not read, whatever K is)
    uint32_t reserved;
    double frequency;      // f of the request (Hz)
    double delta;          // the offset Delta (frames) the tone's phase was taken with; 0 without a reference
};
static_assert(sizeof(HarmonicsResultInfo) == 64);

// RES_REC_TRIGGER metadata at byte 152 of ResultBuffer (layout version 11): the setting the records come from.
struct RecTriggerResultInfo {
    uint64_t count;       // records written since the setting; the values hold the newest min(count, 64)
    uint64_t triggers;    // triggers found since the setting, those joined to a record included
    uint64_t generation;  // the setting's number, counted from 1 since the engine started; 0: never set
    uint64_t min_gap;     // frames: a trigger sooner than this after a record's first is joined to that record
    uint32_t on;          // 1 while the trigger is set, 0 after code 84 (the records stay)
    uint32_t type;        // TriggerType (trigger.h)
    uint32_t channel;     // the trigger channel of the input
    uint32_t slope;       // TriggerSlope (edge)
    double level;         // FS (edge, pulse width)
    double hysteresis;    // FS
    double low, high;     // FS (window)
    double width_min_s, width_max_s;  // s (pulse width)
    uint32_t sub;         // window: 0 exit, 1 enter; pulse width: PulseCondition
    uint32_t negative;    // pulse width: 1 for a pulse below the level
};
static_assert(sizeof(RecTriggerResultInfo) == 104);  // the 104 bytes from byte 152 of the buffer header

// RES_ZOOM metadata at byte 152 of ResultBuffer (layout version 12; zoom.h).
struct ZoomResultInfo {
    uint64_t generation;      // the setting's number, counted from 1 since the engine started; 0: never set
    uint64_t epoch;           // resets since the setting (a break, a new reference, the band left)
    uint64_t first_out;       // the capture index of the first output counted since the reset, record 0's first
    uint64_t lost;            // records overwritten before the worker read them, since the setting
    double centre_hz;         // the centre h f_r when published, as far as it is known
    double tag;               // the number the client gave with its setting
    double progress_enbw_hz;  // the record in progress's noise bandwidth, B_enbw(n) f_out / n (Hz); 0 without one
    uint32_t state;           // ZoomState (zoom.h): 0 off, 1 settling, 2 running, 3 demodulator off, 4 no reference,
                              // 5 out of the input's band
    uint32_t demod;           // the demodulator tapped, 0 .. 7
    uint32_t stages;          // m: the output rate is sample_rate / 2^m
    uint32_t lines;           // L = 25 N / 32 + 1
    uint32_t progress;        // n: outputs in the record in progress, 0 .. N - 1
    uint32_t rows;            // rows in the values
    uint32_t records_per_row; // records averaged into one row: 1, or more above 100 records a second
    uint32_t flags;           // bit 0 an averaged record holds a clipped input sample, bit 1 the record in progress
                              // does, bit 2 the record in progress has a value
    uint64_t tau;             // frames: the chain's delay (plan Eq. 375); an output stands for its index less tau
};
static_assert(sizeof(ZoomResultInfo) == 96);  // within the 104 bytes from byte 152 of the buffer header

// RES_CORRELATION metadata at byte 152 of ResultBuffer (layout version 14; correlation.h).
struct CorrResultInfo {
    uint64_t generation;      // the setting's number, counted from 1 since the engine started; 0: never set
    uint64_t rejected;        // records left out for a clipped input sample since the average started
    uint64_t output_lost;     // input frames whose output frames were not found, since the setting
    double offset_frames;     // the offset Delta pairing the outputs' frames (n_in = n_out + Delta); NaN: none known
    double tag;               // the number the client gave with its setting
    uint32_t rows;            // the rows in the values: the entries, 0 when off
    uint32_t lags;            // values a row holds: nfft/2 + 1 (circular) or 2 nfft - 1 (linear)
    uint32_t center;          // the index of lag 0 in a row: nfft/4 or nfft - 1
    uint32_t estimator;       // CorrEstimator: 0 circular, 1 linear
    uint32_t state;           // CorrState: 0 off, 1 running, 2 no offset known, 3 no output, 4 output behind
    uint32_t offset_source;   // CorrOffsetSource: 0 none, 1 the gateway's record (command 35), 2 the FRA's delay kept
    uint32_t max_entries;     // the most entries the slot's room holds at this record length and estimator
    uint32_t reserved;
};
static_assert(sizeof(CorrResultInfo) == 72);  // within the 104 bytes from byte 152 of the buffer header

// RES_XRESPONSE metadata at byte 152 of ResultBuffer (framework_plan.md, Sections 176.9 and 176.10).
struct XResponseResultInfo {
    uint64_t run_id;  // the FRA run's id, as the start's reply and the FRA status give it
    // segments: how many went into the average so far, segments of the two inputs when running free (mode 1), hits'
    // records per hit (mode 2)
    uint64_t segments;
    // rejected: how many were left out of the average: running free, segments in which either input reached the
    // overload level, 0.999 FS; per hit, records that could not be read, that overloaded or that held a second hit
    uint64_t rejected;
    // breaks: running free, the breaks in the input's data that the reader reported (a gap, a discontinuity or a new
    // session of the device, frames lost); each drops the segment being filled. 0 per hit.
    uint64_t breaks;
    // missed: running free, the input frames overwritten in the ring before the reader could read them (the run fell
    // more than the ring behind), which also make a break. 0 per hit.
    uint64_t missed;
    // equivalent: what the average is worth in independent segments, M of plan Eq. 578 (xspec_equivalent): fewer than
    // `segments` running free, since half-overlapping segments share frames (18/19 of a segment each in a long run);
    // equal to `segments` per hit. The SNR row is M gamma^2 / (1 - gamma^2) with it (Eq. 575).
    double equivalent;
    // delay_frames: the lag of the response behind the reference that the run took out, in frames (FraSettings::
    // delay_s times the rate): running free, by delaying the reference this much before pairing the two. 0 per hit.
    double delay_frames;
    // tau_w_s: per hit, the time constant in seconds of the exponential window e^(-t / tau_w) put on the response
    // from the trigger on, so that a ringing response dies away within the record (FraSettings::tau_w_s); 0 for none.
    // It adds 1 / tau_w to every mode's decay rate, which a curve fit of this result must take out (plan Eq. 577).
    // 0 running free.
    double tau_w_s;
    // nfft: the transform's length in frames: running free, one segment; per hit, the power of two at or above a
    // record's frames, the record padded with zeros. The bins lie fs / nfft apart.
    uint32_t nfft;
    // hop: running free, the frames from one segment's start to the next, nfft / 2 (half overlap); per hit, nfft
    uint32_t hop;
    uint32_t mode;  // 1: running free (fra_start_free); 2: a record per hit (fra_start_external with hits >= 2)
    uint32_t response_channel;   // the response input, zero-based
    int32_t reference_channel;   // the reference input, zero-based: running free the excitation, per hit the force
    // first_bin: the bin of the result's first value, at frequency first_bin fs / nfft; the values run over the bins
    // from Start to Stop, one per bin
    uint32_t first_bin;
    uint32_t hits;           // per hit, the hits the run averages before it completes; 0 running free
    float low_hz, high_hz;   // the Start and Stop asked for, Hz; the bins inside them are published
    uint32_t reserved;
};
static_assert(sizeof(XResponseResultInfo) == 104);  // all of the 104 bytes from byte 152 of the buffer header

// RES_SPECTRUM metadata at byte 152 of ResultBuffer (framework_plan.md, Section 51).
struct SpectrumResultInfo {
    uint64_t rejected_segments;  // segments left out for a clipped sample since the average started
};
static_assert(sizeof(SpectrumResultInfo) == 8);

// RES_SCOPE (slot 0) and RES_SCOPE_AVG (slot 9) metadata at byte 152 of ResultBuffer: the scope's triggered average
// (plan Section 52). mode 0 when the average is off.
struct ScopeResultInfo {
    uint64_t records;     // records in the average
    uint64_t skipped;     // triggered records not added: a break in their frames, or their frames overwritten
    uint64_t generation;  // incremented at every setting and restart of the average
    uint32_t mode;        // 0 off, 1 linear, 2 exponential (ScopeAverageMode)
    uint32_t count;       // linear: records in a complete average (0: until stopped); exponential: time constant
    uint32_t held;        // 1 while stopped by the user
    uint32_t complete;    // 1 when a linear average of `count` records is complete
};
static_assert(sizeof(ScopeResultInfo) == 40);
// A RES_LOCKIN result's values are 64-bit floats: `points` counts them per row, and the slot's max_points counts
// 32-bit units (two per value). Bytes 160 to 223 of its buffer header hold the lock-in stream's mapping name.

enum ResultFlags : uint32_t {
    RESF_MINMAX = 1u << 0,      // scope: values are (minimum, maximum) pairs, points = 2 * pairs
    RESF_TRIGGERED = 1u << 1,   // scope: the trace was triggered (otherwise auto or free-running)
    RESF_BREAK = 1u << 2,       // the frames used contain a break (gap, new session or missed frames)
    RESF_COMPLETE = 1u << 3,    // spectrum: the linear average has reached its count
    RESF_STOPPED = 1u << 4,     // scope: single mode has taken its trace and waits to be armed
    RESF_CROSS = 1u << 5,       // spectrum: the last row is the cross-spectrum of a channel pair; channels counts it
    RESF_HELD = 1u << 6,        // spectrum: the average is held; this result stays until it continues
    RESF_FILTERED = 1u << 7,    // scope, spectrum, meters, FRA: computed from the filtered input (input_filter.h)
    RESF_PARTIAL = 1u << 8,     // FRA, impulse: a run's result while it measures (and after it was cancelled or failed):
                                // the stepped points measured so far, or the impulse of the periods averaged so far
    RESF_AVERAGED = 1u << 9,    // scope: the values are the triggered average (ScopeResultInfo at byte 152)
    RESF_CROSS_INVERTED = 1u << 10,  // spectrum, with RESF_CROSS: channel b taken with the opposite sign,
                                     // G_ab = -conj(X_a) X_b, in the cross row (plan Section 85.6)
    RESF_MARGIN = 1u << 11,     // scope, never with RESF_MINMAX: the values hold (points - trace_frames) / 2 frames
                                // before and after the span, for a band-limited reconstruction near its ends (plan
                                // Section 155.11); first_index, end_index and x0 stay those of the span itself, so
                                // that value m + i is the span's frame i, m the margin
    RESF_UNITY = 1u << 12,      // impulse: the last channel is the unity path's impulse (layout version 16;
                                // fra_impulse_review.md, finding 1)
};

enum SpectrumScaling : uint32_t {
    SCALE_POWER_DBFS = 0,    // 10 log10(2 P): a bin-centred sine of peak amplitude A reads 20 log10(A); full scale 0 dB
    SCALE_DENSITY_DB = 1,    // 10 log10(PSD) in dB re FS^2/Hz (one-sided)
};

struct ResultSlotInfo {  // 64 bytes
    uint32_t kind;           // ResultKind
    uint32_t stream_slot;    // the capture stream slot it is computed from
    uint64_t offset;         // of the slot's control block, from the start of the mapping
    uint64_t buffer_bytes;   // bytes of one buffer: 256 + 4 * max_channels * max_points
    uint32_t max_channels;
    uint32_t max_points;     // values per channel
    char name[24];           // "scope", "spectrum", ...
    uint8_t pad[8];
};
static_assert(sizeof(ResultSlotInfo) == 64, "slot info size");

struct ResultsHeader {
    char magic[8];
    uint32_t layout_version;
    uint32_t slot_count;
    uint64_t total_bytes;
    uint32_t engine_pid;
    uint32_t reserved;
    // The input frames the engine's live analysis lost, overwritten before its readers read them, since the input's
    // counters were last reset; written by the engine at each poll, 0 from an engine that does not write it
    // (framework_plan.md, Section 134.4; interfaces.md, Section 10)
    std::atomic<uint64_t> analysis_missed_frames;
    uint8_t pad[64 - 40];
    ResultSlotInfo slots[kMaxResultSlots];
};
static_assert(offsetof(ResultsHeader, analysis_missed_frames) == 32, "results header layout");
static_assert(sizeof(ResultsHeader) <= kResultsHeaderBytes, "results header size");

struct alignas(64) ResultSlotControl {
    std::atomic<uint64_t> published;  // buffers published so far; the latest is buffer (published - 1) % 2
    uint8_t pad[56];
};
static_assert(sizeof(ResultSlotControl) == 64, "slot control size");

struct ResultBuffer {  // 256 bytes, then the values
    std::atomic<uint64_t> seq;  // odd while written, 2 * (published count) when complete
    uint64_t number;            // results of this slot published so far, this one included
    uint32_t kind;              // ResultKind
    uint32_t channels;          // channels in the values
    uint32_t points;            // values per channel
    uint32_t flags;             // ResultFlags
    uint64_t first_index;       // input index of the first frame used
    uint64_t end_index;         // input index after the last frame used
    double trigger_time;        // scope: fractional input index of the trigger (for an untriggered trace, where it would be)
    double x0;                  // scope: time of the first value relative to the trigger, s; spectrum: frequency of the first value, Hz
    double dx;                  // spacing of the values (s or Hz); for min-max pairs, the time spanned by one pair
    double sample_rate;         // Hz
    uint64_t segments;          // spectrum: segments in the average
    uint32_t window;            // spectrum: WindowKind (spectrum.h)
    uint32_t average;           // spectrum: AverageMode
    uint32_t average_count;     // spectrum: N
    uint32_t scaling;           // spectrum: SpectrumScaling
    double enbw_bins;           // spectrum: the window's equivalent noise bandwidth in bins
    uint32_t nfft;              // spectrum: segment length
    uint32_t trigger_channel;   // scope
    uint64_t trace_frames;      // scope: frames in the trace before any reduction to min-max pairs
    uint32_t cross_form;        // spectrum: 0 no cross row, 1 |G_ab|, 2 max(Re G_ab, 0+), 5 Re G_ab with its
                                // sign, linear (CrossForm, spectrum.h); 3 and 4 no longer occur
    uint32_t cross_a;           // spectrum: the pair's channels, G_ab = conj(X_a) X_b
    uint32_t cross_b;
    uint32_t hop;               // spectrum: frames between segment starts
    double equivalent_segments; // spectrum: what the average is worth in independent segments, overlap counted
                                // (2N - 1 for a settled exponential without overlap; framework_plan.md, Section 101.2)
    uint8_t pad[256 - 152];     // from byte 152: the kind's own info (FraResultInfo, SpectrumResultInfo, ...)
};
static_assert(sizeof(ResultBuffer) == kResultBufferHeaderBytes, "result buffer size");
static_assert(offsetof(ResultBuffer, trace_frames) == 120, "result buffer layout");
static_assert(offsetof(ResultBuffer, equivalent_segments) == 144, "result buffer layout");
static_assert(offsetof(ResultBuffer, pad) == 152);

struct ResultSlotRequest {
    ResultKind kind;
    uint32_t stream_slot;
    uint32_t max_channels;
    uint32_t max_points;
    const char* name;
};

inline uint64_t results_align(uint64_t x) { return (x + 63) & ~uint64_t{63}; }

inline uint64_t results_buffer_bytes(uint32_t max_channels, uint32_t max_points) {
    return results_align(kResultBufferHeaderBytes + 4ull * max_channels * max_points);
}

// Bytes for a results mapping with these slots.
inline uint64_t results_layout_bytes(const ResultSlotRequest* req, uint32_t n) {
    uint64_t off = kResultsHeaderBytes;
    for (uint32_t i = 0; i < n; ++i) off += 64 + 2 * results_buffer_bytes(req[i].max_channels, req[i].max_points);
    return off;
}

// Engine: lay out the mapping in fresh memory of at least results_layout_bytes(req, n).
inline bool results_init(void* base, uint64_t bytes, const ResultSlotRequest* req, uint32_t n, uint32_t pid) {
    if (n > kMaxResultSlots || bytes < results_layout_bytes(req, n)) return false;
    std::memset(base, 0, static_cast<size_t>(kResultsHeaderBytes));
    ResultsHeader* h = static_cast<ResultsHeader*>(base);
    uint64_t off = kResultsHeaderBytes;
    for (uint32_t i = 0; i < n; ++i) {
        ResultSlotInfo* s = &h->slots[i];
        s->kind = req[i].kind;
        s->stream_slot = req[i].stream_slot;
        s->offset = off;
        s->buffer_bytes = results_buffer_bytes(req[i].max_channels, req[i].max_points);
        s->max_channels = req[i].max_channels;
        s->max_points = req[i].max_points;
        std::strncpy(s->name, req[i].name ? req[i].name : "", sizeof(s->name) - 1);
        std::memset(static_cast<uint8_t*>(base) + off, 0, static_cast<size_t>(64 + 2 * s->buffer_bytes));
        off += 64 + 2 * s->buffer_bytes;
    }
    h->layout_version = kResultsLayoutVersion;
    h->slot_count = n;
    h->total_bytes = off;
    h->engine_pid = pid;
    std::memcpy(h->magic, kMagicResults, 8);  // last: a reader that sees the magic sees a complete header
    return true;
}

inline ResultSlotControl* results_control(void* base, uint32_t slot) {
    const ResultsHeader* h = static_cast<const ResultsHeader*>(base);
    return reinterpret_cast<ResultSlotControl*>(static_cast<uint8_t*>(base) + h->slots[slot].offset);
}

inline ResultBuffer* results_buffer(void* base, uint32_t slot, uint32_t b) {
    const ResultsHeader* h = static_cast<const ResultsHeader*>(base);
    return reinterpret_cast<ResultBuffer*>(static_cast<uint8_t*>(base) + h->slots[slot].offset + 64 +
                                           b * h->slots[slot].buffer_bytes);
}

inline float* results_values(ResultBuffer* b) {
    return reinterpret_cast<float*>(reinterpret_cast<uint8_t*>(b) + kResultBufferHeaderBytes);
}

// Writer: the buffer to fill next, already marked as being written (seq odd). Fill the header fields (not seq) and the
// values, then call results_publish.
inline ResultBuffer* results_begin(void* base, uint32_t slot) {
    ResultSlotControl* c = results_control(base, slot);
    const uint64_t m = c->published.load(std::memory_order_relaxed);
    ResultBuffer* b = results_buffer(base, slot, static_cast<uint32_t>(m % 2));
    b->seq.store(2 * m + 1, std::memory_order_relaxed);
    std::atomic_thread_fence(std::memory_order_release);
    b->number = m + 1;
    return b;
}

inline void results_publish(void* base, uint32_t slot, ResultBuffer* b) {
    ResultSlotControl* c = results_control(base, slot);
    const uint64_t m = c->published.load(std::memory_order_relaxed);
    b->seq.store(2 * m + 2, std::memory_order_release);
    c->published.store(m + 1, std::memory_order_release);
}

// Reader: copy the latest result of a slot (header into *hdr, up to max_values floats into values). Returns the
// result's number, or 0 if there is none yet or the copy did not succeed within `tries` attempts.
inline uint64_t results_read(void* base, uint32_t slot, ResultBuffer* hdr, float* values, uint64_t max_values,
                             int tries = 8) {
    ResultSlotControl* c = results_control(base, slot);
    for (int t = 0; t < tries; ++t) {
        const uint64_t p = c->published.load(std::memory_order_acquire);
        if (p == 0) return 0;
        ResultBuffer* b = results_buffer(base, slot, static_cast<uint32_t>((p - 1) % 2));
        const uint64_t s1 = b->seq.load(std::memory_order_acquire);
        std::memcpy(reinterpret_cast<uint8_t*>(hdr) + 8, reinterpret_cast<uint8_t*>(b) + 8, kResultBufferHeaderBytes - 8);
        // 32-bit units: the lock-in's, the input filter's and the harmonics' values are 64-bit floats, two units each
        const bool wide = hdr->kind == RES_LOCKIN || hdr->kind == RES_FILTER || hdr->kind == RES_HARMONICS ||
                          hdr->kind == RES_REC_TRIGGER;
        uint64_t nv = static_cast<uint64_t>(hdr->channels) * hdr->points * (wide ? 2u : 1u);
        if (nv > max_values) nv = max_values;
        std::memcpy(values, results_values(b), static_cast<size_t>(nv) * sizeof(float));
        std::atomic_thread_fence(std::memory_order_acquire);
        const uint64_t s2 = b->seq.load(std::memory_order_relaxed);
        if (s1 == s2 && (s1 & 1) == 0 && s1 != 0) {
            hdr->seq.store(s1, std::memory_order_relaxed);
            return hdr->number;
        }
    }
    return 0;
}
