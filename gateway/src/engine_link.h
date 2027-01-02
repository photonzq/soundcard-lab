// The engine as a client sees it (notes/framework/interfaces.md, Sections 2 to 5): discovery through the directory
// mapping, the state record and the events of the control mapping, a client slot with its heartbeat and the commands
// of the command mapping, and the stream and results mappings named in the state record. The structures are the
// engine's own (shm_layout.h, command_ring.h, results_layout.h); this file only opens the mappings and waits for
// commands, as scm_client/engine.py and scm_client/results.py do for the Python gateway.
#pragma once

#include <atomic>
#include <cstdint>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#include "command_ring.h"
#include "device_list.h"
#include "engine_dir.h"
#include "results_layout.h"
#include "shm_layout.h"
#include "shm.h"

// The result of one command: the record's status, result code, results and reply.
struct CmdResult {
    int status;  // CommandStatus, or -1 when the command could not be sent or waited for
    int result_code;
    double results[4];
    char reply[64];
};

inline bool cmd_ok(const CmdResult* r) { return r->status == CS_DONE && r->result_code == 0; }
// The record was sent but its answer did not come in time (status -1 with this result code): the engine still
// carries the command out when it reaches it (race_audit.md, RACE-5).
constexpr int kCmdNoAnswer = -2;
inline bool cmd_no_answer(const CmdResult* r) { return r->status == -1 && r->result_code == kCmdNoAnswer; }
// The command ran, but a later command took its record before the answer was read (status -1 with this result code;
// race_audit.md, RACE-12).
constexpr int kCmdLost = -3;
inline bool cmd_lost(const CmdResult* r) { return r->status == -1 && r->result_code == kCmdLost; }

struct EngineLink {
    SharedMapping dir, ctl, cmd;
    ControlViews cv;
    CommandViews cmdv;
    int client;
    uint32_t pid;
    std::string control_name;  // the control mapping the directory named when this link attached
    void* process;             // Windows: a handle on the engine's process, to see whether that process ended
    uint64_t heartbeat_ms;
    uint64_t last_beat;     // the engine's heartbeat count last seen
    double last_beat_time;  // monotonic seconds when it last changed
    std::atomic<bool> beat_stop;
    std::thread beat_thread;
    std::mutex cmd_mu;  // one command at a time from this client
};

double mono_seconds();

// Find the engine and claim a client slot; null with the reason in err when no engine runs.
EngineLink* engine_connect(const char* client_name, char* err, size_t errlen);
void engine_close(EngineLink* e);

// False once the engine's heartbeat has not changed for three heartbeat intervals.
bool engine_alive(EngineLink* e);
// True while the engine process this link attached to still runs and the directory still names its control mapping:
// a heartbeat that lapses then belongs to an engine that is busy or paused, not to one that stopped or was replaced,
// and the gateway keeps the link and its settings (interfaces.md, Section 8).
bool engine_same_runs(EngineLink* e);
bool engine_state(EngineLink* e, StateFields* out);
uint64_t engine_event_count(EngineLink* e);
// Events numbered from `first` up to now that are complete and still in the ring; returns the count to ask from next.
uint64_t engine_events(EngineLink* e, uint64_t first, std::vector<EventData>* out, std::vector<uint64_t>* numbers);
// Latch Stop without reserving a record; returns the new stop generation.
uint64_t engine_stop_now(EngineLink* e);

// Send a command and wait for its result (at most timeout_s).
void engine_command(EngineLink* e, uint32_t code, uint32_t target, const double* args, int nargs, const int64_t* iargs,
                    int niargs, const char* text, double timeout_s, CmdResult* out);

// ---- stream mappings ------------------------------------------------------------------------------------------------

struct StreamMap {
    SharedMapping m;
    StreamViews v;
    std::string name;
    uint32_t generation, rate, channels;
};

StreamMap* stream_open(const char* name);  // null if it does not exist or is not a stream mapping of this layout
void stream_close(StreamMap* s);
// Frames first .. end - 1 (frames x channels into out), false if they are not all written or may be overwritten.
bool stream_copy_range(StreamMap* s, uint64_t first, uint64_t end, std::vector<float>* out);

// ---- the results mapping --------------------------------------------------------------------------------------------

struct ResultsSlot {
    std::string name;
    uint32_t index, kind;
    uint64_t offset, buffer_bytes;
    uint32_t max_channels, max_points;
};

struct ResultsMap {
    SharedMapping m;
    std::string name;
    std::vector<ResultsSlot> slots;
};

// One published result: its 256-byte header and its values (raw bytes: float32, float64 for the wide kinds, or bytes
// for a persistence picture).
struct Result {
    ResultBuffer h;
    unsigned char raw_header[256];
    std::vector<unsigned char> values;
    uint64_t number;
    const float* f32() const { return reinterpret_cast<const float*>(values.data()); }
    const double* f64() const { return reinterpret_cast<const double*>(values.data()); }
};

ResultsMap* results_open(const char* name);  // null if absent, incomplete or of another layout version
void results_close(ResultsMap* r);
const ResultsSlot* results_slot(const ResultsMap* r, const char* name);
uint64_t results_published(const ResultsMap* r, const char* slot);
// The latest result of a slot newer than `newer_than`, false if none or if the copy was overtaken `tries` times.
bool results_read_slot(const ResultsMap* r, const char* slot, uint64_t newer_than, Result* out, int tries = 8);
// The input frames the engine's live analysis lost, from the mapping's header (0 from an engine that does not write
// it; framework_plan.md, Section 134.4).
uint64_t results_analysis_missed(const ResultsMap* r);

// ---- the device list mapping ----------------------------------------------------------------------------------------

struct DeviceMap {
    SharedMapping m;
    std::string name;
};

DeviceMap* devices_open(const char* name);
void devices_close(DeviceMap* d);
// How the engine chose its devices at start (device_list.h's header; framework_plan.md, Section 185): choice 1 when
// the rating of interfaces chose them, with the interface it opened and the rate it asked.
struct DeviceStart {
    uint32_t choice = 0, interface_id = 0, rate = 0;
};
// The list (refresh count and records, and how the start chose when start is given), false if the copy was
// overtaken too often.
bool devices_read(DeviceMap* d, uint64_t* refreshes, std::vector<DeviceRecord>* out, DeviceStart* start = nullptr);

// A fixed-size text field of a shared structure as a string (up to its first zero).
std::string field_text(const char* p, size_t n);
