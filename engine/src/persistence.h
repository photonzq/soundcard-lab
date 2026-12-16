// The scope's persistence (notes/framework/interfaces.md, Section 24): an intensity-graded picture of the scope's
// traces, as a digital-phosphor oscilloscope draws it. Every trace the scope takes is added to a buffer of hits per
// pixel, one buffer per channel; the picture shows each pixel's hits as a share of the channel's brightest pixel, so
// that the stable part of a waveform burns in and a rare glitch or a jittering edge shows as a faint haze.
//
// What a pixel counts is a setting. Per record (the default), each trace adds one to every pixel between its lowest and
// its highest level in each column, once per trace: the picture shows how often the trace visits each pixel, which is
// what shows jitter and rare events. Per sample (PERSIST_PER_SAMPLE), each interval between two samples adds one,
// shared among the pixels its straight line crosses in proportion to the time the line spends in each: the picture
// shows where the waveform dwells, slow parts brighter than fast edges, as on an analog scope.
//
// Old traces fade: a hit counts exp(-lambda * age), with lambda = ln 255 / length, so that a pixel hit once has faded to
// 1/255 of a fresh hit after `length` records, or after `length` seconds of capture with PERSIST_SECONDS; a length of
// 0 or less is infinite persistence. Rather than decaying the whole buffer for every trace, a trace at position u (its
// number, or its trigger time in seconds) adds exp(lambda * (u - u0)): the shares of the pixels are the same, and the
// buffer is rescaled only when that weight passes exp(600). In seconds, the whole picture also fades while no trace
// comes, by exp(-lambda * (now - u_last)). That fade is the same factor for every pixel, so the live processor
// publishes the picture without it and the fade beside it, and the page dims the picture itself between pictures
// (interfaces.md, Sections 24.4 and 24.5): a picture then goes out only when traces were counted, not while it only
// fades.
//
// Traces that overlap the trace counted before them are skipped, so that a sample is never counted twice (the
// scope's triggered traces do not overlap; free-running and automatic ones can).
//
// The X-Y picture (PERSIST_XY; framework_plan.md, Section 76.7; interfaces.md, Section 33.5) is one picture of two
// channels against each other, the colour grading of the X-Y window: every frame of the stream is added, with its
// column from channel X's value over x_min .. x_max and its row from channel Y's over y_min[0] .. y_max[0], by the
// per-sample rule, each run of frames joined to the run before when it follows on without a break. It needs no
// trigger and no trace; its length is in seconds of capture (or infinite). The frames it holds (persist_xy_held)
// are those of the last `length` seconds, counted by frame number so that frames lost at a break are left out
// (framework_plan.md, Section 76.9).
//
// The traces the scope's picture holds (persist_held; framework_plan.md, Section 81), the count the main page shows:
// with a length in records the last `length` traces, so the smaller of the traces counted and the length; with a
// length in seconds those triggered within the last `length` seconds of capture, counted from a ring of the recent
// trigger times; with an infinite length every trace since the last clear. A trace older than the length has faded
// below 1/255 of a fresh one, so the count rises as traces come and stays level once new traces replace old ones.
#pragma once

#include <cstdint>

constexpr uint32_t kPersistMaxWidth = 1600;  // columns at most
constexpr uint32_t kPersistMaxHeight = 800;  // rows at most
constexpr uint32_t kPersistMinSize = 16;     // columns and rows at least
constexpr uint32_t kPersistMaxChannels = 8;  // the first channels of the stream at most
constexpr uint32_t kPersistXySpans = 128;    // PERSIST_XY: spans of frame numbers without a break, for persist_xy_held
// PERSIST_SECONDS on the scope: trigger times kept for persist_held. The page's shortest span (1 ms) and longest length
// (10 s) give at most 10 000 traces within one length (traces do not overlap); more are estimated from the rate.
constexpr uint32_t kPersistHeldTimes = 16384;

enum PersistFlags : uint32_t {
    PERSIST_ON = 1u << 0,
    PERSIST_PER_SAMPLE = 1u << 1,  // count each sample interval along its line, not each trace once per pixel
    PERSIST_SECONDS = 1u << 2,     // `length` in seconds of capture time, not in records
    PERSIST_XY = 1u << 3,          // one picture of channel y_channel against x_channel, every frame (persist_add_xy)
};

struct PersistConfig {
    uint32_t width, height;  // pixels: the columns span the trace, the rows each channel's level range (row 0 at the top)
    uint32_t flags;          // PersistFlags
    double length;           // records or seconds after which one hit has faded to 1/255; 0 or less: infinite
    float y_min[kPersistMaxChannels];  // the level range of each channel's rows, full scale = 1
    float y_max[kPersistMaxChannels];
    // PERSIST_XY: the channels along the columns and the rows, and the columns' range (FS); the rows' range is
    // y_min[0] .. y_max[0]
    uint32_t x_channel, y_channel;
    float x_min, x_max;
    double rate;  // PERSIST_XY: the stream's frames per second, for the frames of the last length seconds (0: unknown)
};

// Half-open row range touched since the last clear. Decay cannot create hits in empty rows.
struct PersistExtent {
    double peak;
    uint32_t first, end;
};

struct Persist {
    PersistConfig cfg;
    uint32_t channels;    // channels accumulated: the stream's, at most kPersistMaxChannels
    uint64_t capacity;    // values the hit buffer holds, all channels
    double* hits;         // channels * height * width weighted hits, channel by channel, row by row
    PersistExtent extent[kPersistMaxChannels];
    double* coords;       // reusable x and y arrays for one trace
    uint64_t coord_frames;
    int32_t* lo;          // per column of one trace: the lowest and highest row its line crossed
    int32_t* hi;
    double lambda;        // ln 255 / length, per record or per second (0: infinite)
    bool have_u0;
    double u0;            // a trace at position u adds exp(lambda * (u - u0))
    double last_u;        // position of the latest trace counted
    uint64_t records;     // traces counted since the last clear
    uint64_t skipped;     // traces not counted because they overlapped the one before
    uint64_t last_end;    // index after the latest trace counted
    uint32_t generation;  // incremented by every set and every clear
    bool xy_have_last;    // PERSIST_XY: the latest frame's column and row, to join the next run to it
    double xy_last_x, xy_last_y;
    // PERSIST_XY: the spans of frame numbers counted without a break, xy_span_first[k] .. xy_span_end[k] - 1, a ring
    // of xy_spans from the oldest at xy_span_at; the spans that end before the last `length` seconds are dropped
    uint64_t xy_span_first[kPersistXySpans];
    uint64_t xy_span_end[kPersistXySpans];
    uint32_t xy_span_at, xy_spans;
    // PERSIST_SECONDS on the scope: the trigger times (s of capture) of the traces counted within the last `length`
    // seconds, a ring of times_n from the oldest at times_at (kPersistHeldTimes, allocated by persist_set), in
    // increasing order; with the ring full the oldest is overwritten, times_lost set and its time kept in
    // times_lost_u, until that time falls out of the length
    double* times;
    uint32_t times_at, times_n;
    bool times_lost;
    double times_lost_u;
};

// Take new settings (the buffers are cleared); false, with nothing changed, when they are out of range: width and
// height within kPersistMinSize .. kPersistMax*, width a multiple of 4, y_min < y_max for every channel. With
// PERSIST_XY one picture: x_channel and y_channel among the stream's channels, x_min < x_max, y_min[0] < y_max[0].
bool persist_set(Persist* p, const PersistConfig* cfg, uint32_t stream_channels);
void persist_clear(Persist* p);
void persist_free(Persist* p);

// Count one trace of n frames (frames[i * stride + c] for channel c), its first frame at input index first_index,
// triggered at the fractional index trigger_time with pre_frames frames of a span of `span` before the trigger: the
// columns span the time from (pre-trigger start) to (pre-trigger start + span). Returns false when the trace overlaps
// the one counted before it and is skipped.
bool persist_add(Persist* p, const float* frames, uint32_t stride, uint64_t first_index, uint64_t n, double trigger_time,
                 uint64_t pre_frames, uint64_t span, double fs);

// PERSIST_XY: add a run of n frames (frames[i * stride + c] for channel c), its first at input index first_index,
// at capture time u seconds (the weight's position; the run's end). The run is joined to the latest frame added when
// it follows it (first_index is the index after it) and `joined` holds, so that the line between two runs is drawn
// as within one. Returns false when the picture is not an X-Y one or has no buffer.
bool persist_add_xy(Persist* p, const float* frames, uint32_t stride, uint64_t first_index, uint64_t n, double u,
                    bool joined);

// PERSIST_XY: the frames the picture holds. With a length in seconds and the stream's rate, the frames counted whose
// numbers lie within the last round(length * rate) before the latest frame counted, so that the frames lost at a
// break are left out (framework_plan.md, Eq. 291); with an infinite length or no rate, every frame counted since the
// last clear (records). Up to kPersistXySpans breaks within one length are told apart; beyond that the two oldest
// spans are taken as one, counting the frames lost between them.
uint64_t persist_xy_held(const Persist* p);

// What the picture holds at capture time now_s (seconds), the count the pages show (framework_plan.md, Section 81):
// the X-Y picture's frames (persist_xy_held); the scope's traces, with a length in records the smaller of the traces
// counted and round(length), with a length in seconds those triggered after max(now_s, the latest trace) - length,
// counted from the ring of trigger times (estimated from the rate of those it holds when more than kPersistHeldTimes
// fall within the length), with an infinite length every trace since the last clear (records); 0 after a clear.
uint64_t persist_held(const Persist* p, double now_s);

// The fade of the whole picture at capture time now_s (seconds): 1 in records, exp(-lambda * (now - u_last)) in
// seconds.
double persist_fade(const Persist* p, double now_s);

// One channel's picture as width * height bytes, row by row from the top: 255 * sqrt(share * fade), share = the
// pixel's hits over the channel's largest; all zero before the first trace. The live processor publishes the picture
// with fade 1 and the fade beside it, which the page applies (interfaces.md, Section 24.5).
void persist_encode(const Persist* p, uint32_t channel, double fade, uint8_t* out);

// The rows any channel touched since the last clear, half-open (*first .. *end - 1): every byte outside them is 0 in
// every channel's picture, so that a page needs to clear and upload only these rows. 0 and 0 when none was touched.
void persist_rows(const Persist* p, uint32_t* first, uint32_t* end);
