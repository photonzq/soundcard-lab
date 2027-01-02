// The gateway's core (a port of frontend/gateway.py): the engine connection, the main loop, the state message and the
// dispatch of page messages to the parts that handle them.
//
// One lock, G->mu, plays the part of the Python gateway's event loop: the main loop's pass, the handling of one page
// message and every task hold it, so that the gateway's state is only ever changed by one of them at a time, and
// exactly the places where the Python code awaits let others in: gw_cmd releases the lock while it waits for the
// engine, and gw_sleep while it sleeps. A task (gw_spawn) is a thread that takes the lock as a coroutine of the Python
// gateway would run on the loop. Code that holds the lock must not block on anything else; the server's queues to the
// pages never block.
#pragma once

#include <cstdint>
#include <deque>
#include <functional>
#include <initializer_list>
#include <memory>
#include <mutex>
#include <string>
#include <vector>

#include "engine_link.h"
#include "json.h"
#include "reply.h"
#include "server.h"
#include "stream_reader.h"

// The input's runs of exact zeros (engine event 25, EV_ZERO_RUN; framework_plan.md, Section 77), for the input stream
// now open: how many passed 10 frames, and the channel (1-based) and length of the last one that ended. Cleared with
// the input's counters (the counters message) and when another input stream opens.
struct ZeroRunTally {
    uint64_t count = 0;
    int64_t last_channel = 0;  // 0: none ended yet
    int64_t last_frames = 0;
    int slot = -1;             // the input slot and generation the counts belong to
    uint32_t generation = 0;
};
// One engine event into the tally: only code 25 of the input stream now open (slot, generation) counts; an event of
// another slot is left out, and a new slot or generation starts the tally again.
void zero_runs_take(ZeroRunTally* t, const EventData& e, int slot, uint32_t generation);
// The counts back to zero, the stream they belong to kept.
void zero_runs_clear(ZeroRunTally* t);

struct Gateway {
    std::mutex mu;
    double period;  // seconds per pass of the main loop
    bool quit;

    std::shared_ptr<EngineLink> engine;  // null while no engine is found
    double engine_quiet_since = 0.0;     // when the engine's heartbeat lapsed while its process ran on; 0 while it beats
    StateFields state;                   // the engine's state record as read last
    bool have_state;
    std::string status, level;
    std::string status_detail;  // what the status sums up (the counts of the breaks in the input), for a tooltip
    bool state_dirty;
    bool running;  // the page's Run/Stop of the traces
    std::deque<std::string> events;  // the newest engine events as JSON objects (text)
    uint64_t event_next;
    ZeroRunTally zero_runs;  // the input's runs of exact zeros (engine event 25; framework_plan.md, Section 77)

    // The input stream (the filtered one when the engine has it) and its reader.
    StreamMap* stream;
    StreamMap* level_stream = nullptr;  // own mapping of the unfiltered input
    // Since when every channel of the input has given only exact zeros (input_levels), in seconds of the steady clock;
    // negative while it gives anything else (ui_audit.md, REN-3).
    double input_silent_since = -1.0;
    std::string stream_key;  // mapping name and generation of the input slot
    uint32_t stream_key_gen;
    StreamReader reader;
    bool reader_on;

    ResultsMap* results;
    std::string results_name;
    DeviceMap* devices;
    std::string devices_name;

    JsonStore store;  // the settings (json.h)
    std::string accent, accent_dark1, accent_dark2, accent_light2, accent_light3, accent_source;
    // Replies (reply.h): the last page request that was not understood, the last reset of the streams' counters, the
    // engine's replies to the last input and output requests.
    GwReply request_message;
    GwReply counters_message;
    GwReply input_message, output_message;
    double t_compact;  // when the store was last compacted
};

extern Gateway* G;

void gw_log(const char* fmt, ...);
// The status of the state message (fields status, level and status_detail). A change of the text or the level sends a
// state message at once and has a line in the log; a change of the detail alone goes with the next state message.
void gw_set_status(const std::string& text, const std::string& level, const std::string& detail = "");
// The detail of "running, with breaks in the input": the non-zero counts of the breaks, such as "3 gap events,
// 1 repeated packet"; discontinuities and time mismatches are those beyond one per stream session. Empty when all are 0.
std::string gw_input_breaks_text(uint64_t gap_events, uint64_t discontinuities, uint64_t repeated_packets,
                                 uint64_t time_mismatches, uint64_t refused_packets);
// The detail of "running, runs of exact zeros in the input" (framework_plan.md, Section 77): the count, the last run
// that ended (channel 1-based, its length in frames and, with a rate above 0, in ms) and that it is a suspicion only.
// Empty when the count is 0.
std::string gw_zero_runs_text(uint64_t count, int64_t last_channel, int64_t last_frames, double rate_hz);

// The lock (see above). gw_lock and gw_unlock are for threads the gateway did not start (the server's).
void gw_lock();
void gw_unlock();
// Whether this thread holds the lock through gw_lock, so that an exception boundary knows whether to release it.
bool gw_lock_held();
// An exception caught at one of the gateway's boundaries (a task, a page message, an HTTP request, the main loop;
// framework_plan.md, Section 147.5, fix E): said in the console with where it was caught, the same words at most once
// in 10 s; the gateway goes on.
void gw_caught(const char* where, const char* what);
// Publish the engine connection to the gateway and its out-of-band Stop handler. The caller holds the gateway lock.
void gw_set_engine(std::shared_ptr<EngineLink> engine);
// A task: fn runs on a thread of its own, holding the lock, with the origin of the code that spawned it (reply.h), so
// that a task a page's request starts answers that page.
void gw_spawn(std::function<void()> fn);
void gw_sleep(double seconds);  // releases the lock while sleeping

// A command to the engine, the lock released while it waits: Python's await self._cmd(...).
CmdResult gw_cmd(uint32_t code, uint32_t target = 0, std::initializer_list<double> args = {},
                 std::initializer_list<int64_t> iargs = {}, const char* text = "", double timeout_s = 2.0);
CmdResult gw_cmd_v(uint32_t code, uint32_t target, const std::vector<double>& args, const std::vector<int64_t>& iargs,
                   const char* text, double timeout_s);
// For checks: a stand-in for the engine's commands. While it is set, gw_cmd calls it instead of the engine (the lock
// released as for the engine), also when no engine is connected, and returns what it put in *out.
typedef void (*CommandHook)(uint32_t code, uint32_t target, const std::vector<double>& args,
                            const std::vector<int64_t>& iargs, const char* text, CmdResult* out);
void gw_set_command_hook(CommandHook hook);
// An engine reply as the pages show it: a refusal marked "refused: " (gateway.py, _said).
std::string gw_said(const CmdResult& r);

// The input and output stream slots of the state record, -1 when absent.
int gw_input_slot();
int gw_output_slot();
// Whether the output's stream is lost or failed (plan Sections 61 and 61.5), its slot open in that state.
bool gw_output_gone();
const StreamStatus* gw_slot(int i);
// The input stream's rate and device and the output's device, for a record of the settings a measurement belongs to
// (gateway.py, input_info): fields rate, device, output_device added to out; nothing without a state.
void gw_input_info(yyjson_mut_doc* d, yyjson_mut_val* out);

// The server's hooks (server.cpp calls them from its own threads; they take the lock).
void gw_page_opened(int page);
void gw_page_message(int page, const char* text, size_t len);
void gw_page_closed(int page);

// The latest binary message of a view, sent to a page when it starts showing the view (gateway.py, self.cached). The
// cache and the pages' queues share one copy of the frame.
// first_index and end_index: the engine's input span of a scope trace or a spectrum, kept with the cached frame (-1:
// none; framework_plan.md, Section 50.9).
void gw_send_frame(int view, const std::string& data, int64_t first_index = -1, int64_t end_index = -1);
const std::string* gw_cached(int view);
void gw_forget_cached(int view);
// A persistence picture (kind 7) with bit 17 of its flags, aged by held_s seconds in the cache: a copy in *out with its
// fade F (f64 at byte 64) made F exp(-lambda held_s), lambda the rate (f64 at byte 72; interfaces.md, Section 24.5).
// False, *out untouched, for any other message, a rate of 0 or no time held: it goes as it is.
bool persist_aged(const std::string& msg, double held_s, std::string* out);

// ---- each page's queue (server.cpp; interfaces.md, Section 8.11) ------------------------------------------------------
// A page's messages are of three classes. A newest-only message (a view's frame, the state, the readout, the lock-in
// snapshot) takes the place of a waiting one of its key, so that at most one per key waits. A time series (the
// spectrogram's rows, the lock-in stream, the meters) loses its oldest messages once the page's backlog passes its
// byte budget. Every other message must be delivered and is never dropped: replies, results, the page's number, the
// queue's own report. The frames of the newest-only views and the spectrogram's rows follow the page's frame rate.
enum SendClass { SEND_MUST = 0, SEND_NEWEST, SEND_SERIES };
// The keys of the newest-only messages: a view's frames by the view's number (below V_COUNT), then the text messages.
enum SendKey { KEY_STATE = V_COUNT, KEY_READOUT, KEY_LOCKIN, KEY_COUNT };
// The time series, by the names the queue's report gives them (kSeriesNames).
enum SendSeries { SERIES_SPECTROGRAM = 0, SERIES_LOCKIN, SERIES_METERS, SERIES_ZOOM, SERIES_COUNT };
extern const char* const kSeriesNames[SERIES_COUNT];

typedef std::shared_ptr<const std::string> SendData;  // a message's bytes, one copy shared by every page it goes to

// Sending by class. The server's send_all, send_view and send_page send must-deliver messages (send_view to the meters
// view a time series, since the meters' readings are its only messages), send_view_latest and send_page_latest frames.
void send_all_newest(int key, std::string data);                  // a text message, newest-only, to every page
void send_view_newest(int view, int key, std::string data);       // a text message, newest-only, to a view's pages
void send_view_series(int view, int series, std::string data, bool binary);
// A view's frame (binary), newest-only; a scope trace or a spectrum with the engine's input span it was computed from,
// which the remote page keeps beside it (framework_plan.md, Section 50.9; -1: none).
void send_view_frame(int view, const SendData& data, int64_t first_index = -1, int64_t end_index = -1);
void send_page_frame(int page, int view, const SendData& data, int64_t first_index = -1, int64_t end_index = -1);
// The page's frame rate (its message {"type": "display", "max_rate": R}): frames a second, 0 for no limit.
void set_page_rate(int page, double frames_per_s);

constexpr size_t kPageBudget = size_t{2} << 20;  // bytes of a page's backlog beyond which time series are dropped
constexpr double kSeriesMaxAge = 2.0;             // s a time series may wait for a page, by default (--series-age)
constexpr int kTcpUnsent = 131072;                // bytes a page's socket may hold unsent in the kernel (--tcp-unsent)
constexpr size_t kHardLimitBudgets = 8;           // a backlog of more than this many budgets closes the page at once
constexpr double kStallSeconds = 5.0;             // a page that falls behind this long is closed
constexpr size_t kWriteChunk = 16384;             // bytes written at a time, so that the writer's progress is seen

struct SendMsg {
    SendData data;
    bool binary;
    int cls;  // SendClass
    int key;  // SEND_NEWEST: its SendKey (a view's number for a frame); SEND_SERIES: its SendSeries; SEND_MUST: -1
    double at = 0.0;  // a time series: when it entered the page's queue (mono_seconds), for the age limit
};

// Why a page is given up (SendQueue::stalled).
enum { STALL_NONE = 0, STALL_WRITE, STALL_BACKLOG, STALL_LIMIT };

struct SendQueue {
    std::deque<SendMsg> line;    // must-deliver and newest-only messages, in their order
    std::deque<SendMsg> series;  // time series, in their order
    SendMsg held[V_COUNT];       // per view, its newest frame that came before the page's rate let it go (or no data)
    double next_at[V_COUNT];     // per view, when its next frame may go
    std::vector<SendMsg> rows;   // spectrogram rows gathered for the page's rate
    double rows_next_at;         // when the gathered rows may go
    double rate;                 // the page's frames a second, 0 for no limit
    size_t budget;
    double max_age;        // s a time series may wait before it is dropped; 0 for no limit
    size_t newest_bytes;   // bytes of the newest-only messages waiting or held
    size_t backlog_bytes;  // bytes of every other message waiting or gathered: what the budget limits
    bool series_turn;      // the time series' turn next when both lanes have a message
    bool rows_gap;         // the next rows sent begin with a break: rows were dropped, or the page has taken none yet
                           // or asks for them again (framework_plan.md, Section 186.6, the way G2)
    double over_since;     // since when the backlog has been over the budget; -1 while it is not
    double writing_since;  // the last progress of the message being written; -1 while none is
    int stalled;           // STALL_NONE, or why the page is given up
    uint64_t dropped[SERIES_COUNT], dropped_bytes[SERIES_COUNT];  // since the last report
    uint64_t dropped_total, replaced;  // since the page opened: messages dropped, newest-only messages replaced
    double period_start;               // since when the report's counts run (the last report, or the opening)
    double report_at;                  // when the last report was made; -infinity before the first
};

void sq_init(SendQueue* q, double now, size_t budget);  // no age limit until sq_set_max_age
// The time series' age limit: a time-series message that has waited longer than `seconds` is dropped (0: no limit).
void sq_set_max_age(SendQueue* q, double seconds);
// The page asks for the spectrogram's rows again after it did not: the next rows sent begin with a break.
void sq_rows_again(SendQueue* q);
// A message for the page at time now (seconds of mono_seconds); false when the page has been given up.
bool sq_put(SendQueue* q, double now, SendMsg m);
void sq_set_rate(SendQueue* q, double frames_per_s);
// What is due at time now: frames and rows that the rate held, the report of dropped messages, the stall's checks.
void sq_service(SendQueue* q, double now);
// The next message to write, if any: the two lanes (line and series) take turns while both have one. The write begins.
bool sq_take(SendQueue* q, double now, SendMsg* out);
void sq_progress(SendQueue* q, double now);  // a part of the message being written went out
void sq_wrote(SendQueue* q);                 // the message being written is out (or failed)
double sq_next_due(const SendQueue* q);      // when sq_service has something to do; infinity when nothing waits for time
void sq_clear(SendQueue* q);                 // everything waiting dropped (a page that closes or is given up)
size_t sq_waiting(const SendQueue* q);       // messages waiting, held or gathered

// Spectrogram messages (kind 3, interfaces.md, Section 8): whether two may be joined into one (the same bins, bin
// width, channel and row interval), and the rows of n joinable messages as one, in order, the first one's time0.
bool spectrogram_joinable(const std::string& a, const std::string& b);
std::string spectrogram_join(const SendMsg* parts, size_t n);
// A WebSocket frame's header (RFC 6455, Section 5.2) from the server, unmasked: its bytes in out (at most 10), its size.
size_t ws_frame_header(unsigned char* out, int opcode, size_t payload);
// The validator of a page's file: its size and modification time as an entity tag; false if it is no file.
bool http_etag_of(const std::string& path, std::string* etag);
// Whether a request's If-None-Match (a list of entity tags, or "*") names the tag (weak comparison, RFC 9110 8.8.3.2).
bool http_etag_matches(const char* if_none_match, const std::string& etag);
// The answer to a request for a file of the pages, which http_send_file writes (server.cpp) and the checks call:
// 200 with the file, or with its gzip form and "Content-Encoding: gzip" for a browser whose Accept-Encoding takes
// it (page_gzip.h); 304 when If-None-Match names the version that would be sent; 404 without a file. headers: the
// extra headers given ("Cache-Control: no-store" served as no-cache), then Vary, ETag and Content-Encoding as they
// apply, each line ending in \r\n.
struct HttpFileReply {
    int status = 404;
    const char* content_type = "text/plain";
    std::string headers;
    std::string body;
};
HttpFileReply http_file_reply(const std::string& path, const char* extra_headers, const char* accept_encoding,
                              const char* if_none_match);

// Binary messages to the pages (interfaces.md, Section 8): the header kind, channels, points, flags, x0, dx.
std::string bin_header(uint32_t kind, uint32_t channels, uint32_t points, uint32_t flags, double x0, double dx);
void bin_append_u32(std::string* s, uint32_t v);
void bin_append_f64(std::string* s, double v);
void bin_append_f32s(std::string* s, const float* v, size_t n);
// The spectrogram's levels (kind 3) as 16-bit signed integers in hundredths of a dB, marked by this bit of the
// header's flags (interfaces.md, Section 8; framework_plan.md, Section 162): each level rounded to the nearest, half
// away from zero; NaN and anything below -327.68 dB as -32768, anything above 327.67 dB as 32767.
constexpr uint32_t kBinSgramCentiDb = 1u << 21;
void bin_append_centi_db(std::string* s, const float* v, size_t n);

// Running the gateway (main.cpp): the settings and routes, the main loop until G->quit, and the end.
void gw_init(double fps);
void gw_run();
void gw_shutdown();
// For checks: the state message, and one page message handled as if it came from a page.
std::string gw_state_message();
void gw_handle(const char* kind, const Msg* m);

// The time as Python's time.strftime("%H:%M:%S").
std::string clock_text();
