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
    std::string accent, accent_dark1, accent_dark2, accent_source;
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

// The lock (see above). gw_lock and gw_unlock are for threads the gateway did not start (the server's).
void gw_lock();
void gw_unlock();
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
const StreamStatus* gw_slot(int i);
// The input stream's rate and device and the output's device, for a record of the settings a measurement belongs to
// (gateway.py, input_info): fields rate, device, output_device added to out; nothing without a state.
void gw_input_info(yyjson_mut_doc* d, yyjson_mut_val* out);

// The server's hooks (server.cpp calls them from its own threads; they take the lock).
void gw_page_opened(int page);
void gw_page_message(int page, const char* text, size_t len);
void gw_page_closed(int page);

// The latest binary message of a view, sent to a page when it starts showing the view (gateway.py, self.cached).
void gw_send_frame(int view, const std::string& data);
const std::string* gw_cached(int view);
void gw_forget_cached(int view);

// Binary messages to the pages (interfaces.md, Section 8): the header kind, channels, points, flags, x0, dx.
std::string bin_header(uint32_t kind, uint32_t channels, uint32_t points, uint32_t flags, double x0, double dx);
void bin_append_u32(std::string* s, uint32_t v);
void bin_append_f64(std::string* s, double v);
void bin_append_f32s(std::string* s, const float* v, size_t n);

// Running the gateway (main.cpp): the settings and routes, the main loop until G->quit, and the end.
void gw_init(double fps);
void gw_run();
void gw_shutdown();
// For checks: the state message, and one page message handled as if it came from a page.
std::string gw_state_message();
void gw_handle(const char* kind, const Msg* m);

// The time as Python's time.strftime("%H:%M:%S").
std::string clock_text();
