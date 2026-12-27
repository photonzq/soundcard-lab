// Commands through shared memory (notes/framework/interfaces.md, Sections 4 and 5): a header, a table of clients and a
// ring of fixed 320-byte command records in the command mapping. Any client may write a record; the engine executes
// them in order. A client reserves a record with one atomic fetch-and-add, writes it, and then stores its sequence
// number; the engine writes the result into the record and stores its status. Nothing here allocates or blocks.
#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <new>

constexpr char kMagicCommand[8] = {'S', 'C', 'M', 'C', 'M', 'D', '0', '1'};
// 3: the reply 64 bytes (63 characters) instead of 32, the record 320 bytes (interfaces.md, Section 4)
constexpr uint32_t kCommandLayoutVersion = 3;
constexpr uint32_t kCommandRecords = 256;  // a power of two
constexpr uint32_t kClientSlots = 16;

enum CommandCode : uint32_t {
    CMD_PING = 1,
    CMD_TONE_SET = 20,
    CMD_TONE_OFF = 21,
    // The live oscilloscope and spectrum (notes/framework/interfaces.md, Section 11.3).
    CMD_SCOPE_SET = 30,
    CMD_SCOPE_ARM = 31,
    CMD_SCOPE_OFF = 32,
    CMD_SPECTRUM_SET = 33,
    CMD_SPECTRUM_CLEAR = 34,
    CMD_DELTA_SET = 35,  // measured: iargs = input generation/session, output generation/session; manual: zeros
    CMD_SPECTRUM_OFF = 36,
    CMD_SPECTRUM_CROSS = 37,
    CMD_SPECTRUM_HOLD = 38,
    // The scope's persistence (Section 24): iargs[0] width, [1] height (pixels), [2] PersistFlags (bit 0 on, bit 1 per
    // sample, bit 2 length in seconds), [3] the channels (bit c: channel c) whose level range args[2] .. args[3] (FS)
    // becomes; args[0] the length (records or seconds; 0 or less: infinite), [1] snapshots per second, [4] a tag the
    // pictures carry back. Every setting clears the picture.
    CMD_PERSIST_SET = 39,
    // The scope's triggered average (plan Section 52): iargs[0] action (0 set and start again, 1 stop, 2 continue,
    // 3 start again), iargs[1] mode (0 off, 1 linear, 2 exponential), iargs[2] count (linear: records in a complete
    // average, 0 until stopped; exponential: the time constant in records, at least 1).
    CMD_SCOPE_AVERAGE = 48,
    // The X-Y picture, the colour grading of the X-Y window (interfaces.md, Section 33.5): iargs[0] width, [1] height
    // (pixels), [2] flags (bit 0 on), [3] the channels, x + 256 y; args[0] the length in seconds (0 or less:
    // infinite), [1] pictures per second of capture, [2] and [3] X's range, [4] a tag the pictures carry back,
    // [5] and [6] Y's range (FS).
    CMD_XY_PERSIST_SET = 49,
    // The generator's other sources (Section 12).
    CMD_SOURCE_SET = 40,
    CMD_SOURCE_OFF = 41,
    CMD_SOURCE_BURST = 42,
    CMD_SOURCE_STATUS = 43,  // the command path's own query: which source numbers play (Section 5)
    // The pass-through (interfaces.md, Section 23): its sources are kinds 11 and 12 of code 40.
    CMD_PASS_SET = 44,     // args[0] margin (s), args[1] latency (s; 0: the least plus the margin), args[2] gain
                           // limit (dB); the offset is measured again
    CMD_PASS_STATUS = 45,  // target 0: state, L, D = L + Delta, missing frames; target 1: least offset, headroom,
                           // its minimum, drift (frames)
    // Arbitrary waveform table for a source slot (gen_commands.h, ArbTableShmHeader): target is the source slot 0 .. 7,
    // iargs[0] length in samples (2 .. kMaxArbTable), iargs[1] load number (> 0), text the shared-memory mapping name.
    CMD_TABLE_LOAD = 46,
    // A playback ring for a streaming source (playback.h; Section 48.2): target is the source slot 0 .. 7, iargs[0] the
    // client's number for it (> 0), text the name of the mapping the client made. The slot's next SRK_STREAM source
    // reads it. Results: the number, the capacity in frames, the channels.
    CMD_STREAM_OPEN = 47,
    // The lock-in (Section 16.4).
    CMD_LOCKIN_SET = 50,
    CMD_LOCKIN_OFF = 51,
    CMD_LOCKIN_AUTOPHASE = 52,
    CMD_LOCKIN_RESET = 53,
    CMD_PLL_SET = 54,
    CMD_PLL_OFF = 55,
    // A fixed oscillator retuned live (Section 16.8): target the demodulator, iargs[0] 0 the bank's, 1 a fast one;
    // args[0] the frequency (Hz). The phase goes on and the filter keeps its state (a synchronous mean starts again).
    CMD_LOCKIN_RETUNE = 76,
    // A tone's or source's phase reference (interfaces.md, Section 8.10): iargs[0] 0 a tone, 1 a source slot;
    // iargs[1] its number. results: [0] the output index at which the phase holds, [1] and [2] the phase's high and
    // low 32 bits (2^64 = one cycle), [3] the phase step per frame (as a double). iargs[0] 2: results[0] the output
    // index at which the generator last applied a change (any tone or source; framework_plan.md, Section 89.7).
    // iargs[0] 3: row iargs[1]'s own modulator of part iargs[2] (0 the amplitude part, 1 the angle part; gen_mod.h), its
    // phase at output frame 0 (results[0] = 0) and its step (interfaces.md, Section 42.2).
    CMD_GEN_REFERENCE = 77,
    // A phase offset set live (Section 16.9): target the demodulator, iargs[0] 0 the bank's, 1 a fast one; args[0] the
    // phase offset (rad). The filter's states turn with it, so that the output does not settle again.
    CMD_LOCKIN_PHASE = 78,
    // The statistics of every demodulator: args[0] the window (s; 0 keeps it), iargs[0] bit 0 starts them again.
    // The filters keep running; a window that changes keeps the newest outputs that fit.
    CMD_LOCKIN_STATS = 65,
    // The streams' health counters (packets, gaps, discontinuities, time-stamp errors, repeats, corrections, clipped
    // samples, ...) back to zero: iargs[0] bit 0 the input stream, bit 1 the output stream (0: both). Each stream's own
    // thread zeroes them at its next packet or block; frames written, sessions and the ring's write count stay.
    CMD_COUNTERS_RESET = 66,
    // Feedback (Section 16.6): fast demodulators in the capture thread, the controller in the render thread.
    CMD_FAST_SET = 56,
    CMD_FAST_OFF = 57,
    CMD_CTL_SET = 58,
    CMD_CTL_OFF = 59,
    // Windows' processing of the input (interfaces.md, Section 17).
    CMD_INPUT_REOPEN = 60,   // iargs[0]: 0 shared, raw mode; 1 shared, Windows' default processing; 2 exclusive;
                             // 3 ASIO (text "asio:NAME": both directions on that driver);
                             // args[0]: the exclusive-mode rate to ask (Hz, 8000 to 768000; 0: as before);
                             // args[1]: the buffer to ask (ms; frames per half on ASIO; 0: as before; < 0: the default)
    CMD_SYSFX_DISABLE = 61,  // iargs[0] = 1: the user agreed in this session; switch the endpoint's enhancements off
    CMD_SYSFX_RESTORE = 62,  // put the endpoint's enhancements setting back
    // Devices (interfaces.md, Section 17.6).
    CMD_DEVICES_REFRESH = 63,  // list the endpoints again into the device list mapping
    CMD_OUTPUT_REOPEN = 64,    // iargs[0]: 0 shared, 2 exclusive, 3 ASIO (as code 60); text: endpoint identifier
                               // (empty: the same one); args[0]: the exclusive-mode rate to ask (Hz, 8000 to 768000;
                               // 0: as before); args[1]: the buffer to ask, as for code 60
    CMD_STREAM_LATENCY = 101,  // iargs[0]: 1 shared streams in AAudio's low-latency performance mode, 0 in its
                               // ordinary mode (Android, on by default; the other systems keep it and ignore it); a
                               // shared stream takes it when it next opens, so the pages reopen those that are open
    // The input's controls (interfaces.md, Section 28; input_controls.h).
    CMD_INPUT_CONTROLS_REFRESH = 67,  // list the input's controls again, with PipeWire's tools and the codec's description
    CMD_INPUT_CONTROL_SET = 68,       // iargs[0]: the control's index; args[0]: the gain in dB (nearest position)
    CMD_INPUT_ROUTE_SET = 69,         // text: PipeWire's route name (shared input only)
    CMD_INPUT_CHANNELS_SET = 75,      // iargs[0]: ChannelMap (0 LR, 1 LL, 2 RR, 3 RL)
    CMD_FRA_START = 70,
    CMD_FRA_CANCEL = 71,
    CMD_FRA_STATUS = 72,
    CMD_FRA_SWEEP_START = 73,
    // The FRA's delay alignment for stepped runs without a reference input (interfaces.md, Section 13.5): iargs[0] 0
    // reads the alignment kept, 1 measures one, 2 forgets it. Measuring: args[0] the level (dBFS), args[1] the pilot's
    // length (s); iargs[1] and iargs[2] as code 70's (outputs, response input). Read: results[0] the offset (frames;
    // NaN when none), [1] the quality, [2] its age (s), [3] output + 256 response + 65536 filtered + 131072 taken by a
    // run's own pilot + 262144 the pilot's length in ms.
    CMD_FRA_ALIGN = 79,
    CMD_RESUME = 74,
    CMD_METERS_SET = 80,    // args[0]: update interval in seconds (> 0, on), or <= 0 (off); Section 19
    CMD_METERS_RESET = 81,  // start Leq, the largest levels and the holds again
    CMD_METERS_HARMONICS = 82,  // iargs[0] 1 on, 0 off; [1] the reference tone 0 to 3; [2] 0 whole periods, 1 Hann
    // How the meters read their peaks (meters.h, MeterPeakMethod; interfaces.md, Section 19.3): iargs[0] 0 the samples,
    // 1 a parabola through them, 2 four points a frame and a parabola. Kept across a restart of the bank and a reopen
    // of the input, as code 82's setting is.
    CMD_METERS_PEAKS = 100,
    // The recording trigger (rec_trigger.h; recording.md, Section 7; interfaces.md, Section 15.6), on the input the scope
    // reads, published in the results slot "rec_trigger". Code 83 sets it, with the trigger packed as code 30 packs
    // the scope's: iargs[0] type + 256 slope + 2^24 condition + 2^32 negative (no mode), [1] channel, [3] generator
    // tone + 256 phase (1/65536 of a turn); args[2] level, [3] hysteresis, [6] and [7] the window's low and high (FS) or
    // the pulse's shortest and longest width (s); args[0] min_gap in seconds (0 or less: 10 ms). Results: [0] the
    // setting's generation, [1] min_gap in frames. Code 84 switches it off, iargs[0] the generation of the setting to
    // switch off (0: whichever is set), so that an off overtaken by a newer setting keeps that one; the records stay
    // readable.
    CMD_REC_TRIGGER_SET = 83,
    CMD_REC_TRIGGER_OFF = 84,
    // The zoom spectrum (zoom.h; framework_plan.md, Section 99; interfaces.md, Section 40), published in the results
    // slot "zoom". Code 85 sets it on demodulator `target` (0 to 7): iargs[0] the stages m (1 to 20), [1] the points N (a
    // power of two from 128 to 16384), [2] the window (WindowKind), [3] the records of a complete average (0: until
    // Clear); args[0] the updates a second (0.1 to 30), args[1] a tag the results carry back. A setting that differs
    // from the zoom running only in the update rate, the count or the tag changes those in place; any other starts a
    // new zoom. Results: [0] the setting's generation, [1] the output rate (Hz), [2] tau (frames, plan Eq. 375), [3] the
    // lines L. Refused for a setting out of range, no lock-in, or a band outside the input's (Eq. 376) where the
    // demodulator is on and its centre known. Code 86 switches it off. Code 87 acts on its average: iargs[0] 0 Clear
    // (it starts again), 1 Stop (no more records added), 2 Continue.
    CMD_ZOOM_SET = 85,
    CMD_ZOOM_OFF = 86,
    CMD_ZOOM_AVERAGE = 87,
    // A row's modulation (gen_mod.h; framework_plan.md, Section 100; interfaces.md, Section 42.2): target the row (0 to
    // 11: tones 0 to 3, sources 0 to 7); args[0..3] the amplitude part's depth, modulating frequency (Hz), phase (rad,
    // at output frame 0) and band (Hz, 0: 0.45 fs), args[4..7] the angle part's; iargs[0] and [1] the two parts, each
    // kind + 16 from + 256 shape + 65536 src + 2^24 ring (gen_mod.h's enums), iargs[3] a tag echoed in results[2].
    // results: [0] the output index when it was posted, [1] 1 if a playing wave was built again from its harmonics.
    // Refused for a setting out of range, a row taking itself, rows taking one another in a loop, or a full queue.
    CMD_GEN_MOD_SET = 88,
    // The automatic refinement of the next stepped run (fra_run.h, FraRun::refine_next; framework_plan.md, Section
    // 108.10; interfaces.md, Section 13.7): args[0] the threshold T (dB, above 0), [1] R, the finest spacing being 1/R
    // of the grid's (1 to 10^6), [2] the noise margin k (standard deviations, 0 or more), [3] the phase test's P
    // (degrees, above 0, at most 180); iargs[0] bit 0 on, bit 1 the phase test, bit 2 the trend test; iargs[1] the cap
    // on points added (0: none). The next FRA start (code 70 or 73) takes it, whether or not the run starts, so that a
    // run started without it does not refine; a swept run ignores it.
    CMD_FRA_REFINE = 89,
    // The automatic level of the next stepped run (auto_level.h; fra_run.h, FraRun::auto_next; framework_plan.md,
    // Section 143.7; interfaces.md, Section 13.11): args[0] the target (dBFS), [1] the band (± dB, above 0, at most
    // 40), [2] the drive's ceiling (dBFS, at most the output's level limit), [3] the other input's ceiling (dBFS),
    // [4] the first point's drive (dBFS, at most the ceiling); levels from -200 to 0 dBFS; iargs[0] bit 0 on;
    // iargs[1] what is held: 0 the response input, 1 the reference input, 2 the reference less the response (both
    // need a reference input); iargs[2] the measurements of a point at most (0: no count; at most 100). The next FRA
    // start (code 70 or 73) takes it, whether or not the run starts; a swept run ignores it.
    CMD_FRA_AUTO_LEVEL = 22,
    // The correlation page's averager (correlation.h; framework_plan.md, Section 145; interfaces.md, Section 41),
    // published in the results slot "correlation". Code 24 stages up to eight entries of a setting: iargs[0] the first
    // entry's index, [1] the load number, [2] the entries in this record (1 to 8); args[0..7] the entries, each
    // corr_entry_bits as a whole number (signal a in bits 0 to 10, b in 11 to 21, invert bit 22, phase transform bit
    // 23; a signal from 1024 names output signal - 1024). Code 23 takes the staged entries as a new averager:
    // iargs[0] the record length (a power of two, 1024 to 524288), [1] the entries (1 to 1024, staged under [2]'s load
    // number), [2] the load number, [3] bits 0 the estimator (0 circular, 1 linear), 1 to 2 the average (0 linear,
    // 1 exponential, 3 latest record), 3 leave out a clipped record, 4 to 5 the offset for output signals (0 none,
    // 1 command 35's Delta, 2 the FRA's delay kept); args[0] the overlap (0 to 31/32), [1] the average's count in
    // records (linear: it stops there, 0 never; exponential: the time constant), [2] a tag the results carry back,
    // [3] the shortest time between publications (s). Results: [0] the setting's generation, [1] the lags a row holds,
    // [2] the most entries the slot holds at this length, [3] the hop (frames). Refused, with the reason, for a setting
    // out of range, entries not all staged, an input not in the stream, or more entries than the slot holds. Code 25
    // switches it off. Code 26 acts on its average: iargs[0] 0 Clear (it starts again), 1 Stop, 2 Continue.
    CMD_CORR_SET = 23,
    CMD_CORR_ENTRIES = 24,
    CMD_CORR_OFF = 25,
    CMD_CORR_AVERAGE = 26,
    CMD_FILTER_LOAD = 90,  // one second-order section of the input filter into the staging area (input_filter.h)
    CMD_FILTER_APPLY = 91,  // the staged sections (and a Gaussian FIR) become the filter of the channels named
    CMD_FILTER_OFF = 92,    // no filter on the channels named
    // args[0..7] eight FIR taps of the input filter into the staging area, iargs[0] the first's index, iargs[1] the
    // load number; code 91 with args[2] = the taps' count uses them in place of the Gaussian (plan Section 64)
    CMD_FILTER_TAPS = 98,
    // A filter on each generator source (interfaces.md, Section 25.3; gen_filter.h); the target is the filter slot.
    CMD_GEN_FILTER_LOAD = 93,   // args[0..4] one section, iargs[0] its index, iargs[1] the load number
    CMD_GEN_FILTER_TAPS = 94,   // args[0..7] eight taps, iargs[0] the first's index, iargs[1] the load number
    CMD_GEN_FILTER_APPLY = 95,  // args[0] design rate; iargs[0] sections, [1] load number, [2] parallel, [3] taps
    CMD_GEN_FILTER_OFF = 96,
    // The harmonics of a range of input frames (interfaces.md, Section 26.2; harmonics_command.h): args[0] f, args[1] K
    // (0: 10); iargs[0] first index, [1] frames, [2] mask + 65536 window + 1048576 input, [3] reference tone or -1.
    CMD_HARMONICS_MEASURE = 97,
    CMD_SHUTDOWN = 99,
};

enum CommandStatus : uint32_t {
    CS_PENDING = 0,
    CS_DONE = 1,
    CS_FAILED = 2,
    CS_ABANDONED = 3,
    CS_UNKNOWN = 4,
    // command_poll's answer when a later command has taken the record before its result was read; never stored in a
    // record (race_audit.md, RACE-12)
    CS_LOST = 255,
};

struct CommandHeader {
    char magic[8];  // kMagicCommand
    uint32_t layout_version;
    uint32_t record_capacity;
    uint32_t client_capacity;
    uint32_t reserved;
    uint64_t total_bytes;
    uint64_t clients_offset;
    uint64_t records_offset;
    std::atomic<uint64_t> stop_requested; // incremented out of band by any client
    std::atomic<uint64_t> stop_resumed;   // last generation explicitly resumed by the engine
    alignas(64) std::atomic<uint64_t> reserved_count;  // records reserved by clients
    alignas(64) std::atomic<uint64_t> done_count;      // records the engine has finished
};

struct ClientSlot {
    std::atomic<uint32_t> in_use;  // 0 free, 1 claimed
    uint32_t pid;
    std::atomic<uint64_t> heartbeat;  // incremented by the client at least every 500 ms
    char name[48];
};
static_assert(sizeof(ClientSlot) == 64, "the client slot is 64 bytes");

struct CommandRecord {
    std::atomic<uint64_t> seq;     // record number + 1 once written; 0 while the client writes it
    std::atomic<uint32_t> status;  // CommandStatus
    uint32_t client;
    uint32_t code;    // CommandCode
    uint32_t target;  // stream slot or tone number
    int32_t result_code;
    uint32_t reserved;
    double args[8];
    int64_t iargs[4];
    double results[4];
    char text[64];
    char reply[64];   // the engine's reply, at most 63 characters and zero-terminated
    char spare[32];   // zero: keeps each record on five whole 64-byte cache lines, as 256 bytes kept it on four
};
static_assert(sizeof(CommandRecord) == 320, "the command record is 320 bytes");

constexpr uint64_t kCommandPage = 4096;

inline uint64_t command_clients_offset() { return kCommandPage; }
inline uint64_t command_records_offset() { return 2 * kCommandPage; }
inline uint64_t command_total_bytes() {
    uint64_t end = command_records_offset() + uint64_t{kCommandRecords} * sizeof(CommandRecord);
    return (end + kCommandPage - 1) / kCommandPage * kCommandPage;
}

struct CommandViews {
    CommandHeader* hdr;
    ClientSlot* clients;
    CommandRecord* recs;
};

// Engine: place the structures in fresh, zeroed memory of at least command_total_bytes().
inline bool command_init(void* base, uint64_t bytes, CommandViews* v) {
    if (bytes < command_total_bytes()) return false;
    char* b = static_cast<char*>(base);
    CommandHeader* h = new (b) CommandHeader();
    std::memcpy(h->magic, kMagicCommand, 8);
    h->layout_version = kCommandLayoutVersion;
    h->record_capacity = kCommandRecords;
    h->client_capacity = kClientSlots;
    h->total_bytes = command_total_bytes();
    h->clients_offset = command_clients_offset();
    h->records_offset = command_records_offset();
    ClientSlot* cl = reinterpret_cast<ClientSlot*>(b + h->clients_offset);
    for (uint32_t i = 0; i < kClientSlots; ++i) new (&cl[i]) ClientSlot();
    CommandRecord* r = reinterpret_cast<CommandRecord*>(b + h->records_offset);
    for (uint32_t i = 0; i < kCommandRecords; ++i) new (&r[i]) CommandRecord();
    v->hdr = h;
    v->clients = cl;
    v->recs = r;
    return true;
}

// Client: check and view an existing command mapping.
inline bool command_attach(void* base, uint64_t bytes, CommandViews* v) {
    char* b = static_cast<char*>(base);
    CommandHeader* h = reinterpret_cast<CommandHeader*>(b);
    if (bytes < sizeof(CommandHeader) || std::memcmp(h->magic, kMagicCommand, 8) != 0 ||
        h->layout_version != kCommandLayoutVersion || h->total_bytes > bytes)
        return false;
    v->hdr = h;
    v->clients = reinterpret_cast<ClientSlot*>(b + h->clients_offset);
    v->recs = reinterpret_cast<CommandRecord*>(b + h->records_offset);
    return true;
}

// ---- client side ----------------------------------------------------------------------------------------------------

// Claim a free client slot; returns its number or -1.
inline int command_claim_client(CommandViews* v, uint32_t pid, const char* name) {
    for (uint32_t i = 0; i < v->hdr->client_capacity; ++i) {
        uint32_t expected = 0;
        if (v->clients[i].in_use.compare_exchange_strong(expected, 1, std::memory_order_acq_rel)) {
            v->clients[i].pid = pid;
            std::memset(v->clients[i].name, 0, sizeof(v->clients[i].name));
            std::strncpy(v->clients[i].name, name, sizeof(v->clients[i].name) - 1);
            v->clients[i].heartbeat.fetch_add(1, std::memory_order_release);
            return static_cast<int>(i);
        }
    }
    return -1;
}

inline void command_client_beat(CommandViews* v, int client) {
    v->clients[client].heartbeat.fetch_add(1, std::memory_order_release);
}

inline void command_release_client(CommandViews* v, int client) {
    v->clients[client].in_use.store(0, std::memory_order_release);
}

// Send a command: copy the fields of *proto (code, target, args, iargs, text) into a reserved record and commit it.
// Returns false if the ring is full. *number receives the record number for command_wait.
inline bool command_submit(CommandViews* v, uint32_t client, const CommandRecord* proto, uint64_t* number) {
    const uint64_t cap = v->hdr->record_capacity;
    // Reserve only while the ring has room, check and reservation in one step: two clients that both checked before
    // either reserved could otherwise take the record the engine is executing (race_audit.md, RACE-10). A stale
    // done_count only makes the ring look fuller.
    uint64_t i = v->hdr->reserved_count.load(std::memory_order_acquire);
    for (;;) {
        if (i - v->hdr->done_count.load(std::memory_order_acquire) >= cap) return false;
        if (v->hdr->reserved_count.compare_exchange_weak(i, i + 1, std::memory_order_acq_rel,
                                                         std::memory_order_acquire))
            break;
    }
    CommandRecord* r = &v->recs[i & (cap - 1)];
    r->seq.store(0, std::memory_order_relaxed);
    std::atomic_thread_fence(std::memory_order_release);
    r->status.store(CS_PENDING, std::memory_order_relaxed);
    r->client = client;
    r->code = proto->code;
    r->target = proto->target;
    r->result_code = 0;
    std::memcpy(r->args, proto->args, sizeof(r->args));
    std::memcpy(r->iargs, proto->iargs, sizeof(r->iargs));
    std::memset(r->results, 0, sizeof(r->results));
    std::memcpy(r->text, proto->text, sizeof(r->text));
    std::memset(r->reply, 0, sizeof(r->reply));
    r->seq.store(i + 1, std::memory_order_release);
    *number = i;
    return true;
}

// Poll a submitted command once: returns its status (CS_PENDING while the engine has not finished it) and copies the
// record into *out when it is finished. The client wrote the record's seq (number + 1) itself before polling, and only
// the reservation of a later command (the record_capacity-th after it, once this one is done) changes it: a seq that
// is not number + 1, before or after the copy, means the result has been overwritten, and the poll answers CS_LOST
// at once instead of pending until the client's timeout, and never with a copy torn between two commands. The
// command itself ran (or was abandoned) before its record was taken (race_audit.md, RACE-12).
inline uint32_t command_poll(CommandViews* v, uint64_t number, CommandRecord* out) {
    CommandRecord* r = &v->recs[number & (v->hdr->record_capacity - 1)];
    const uint32_t st = r->status.load(std::memory_order_acquire);
    if (r->seq.load(std::memory_order_relaxed) != number + 1) return CS_LOST;
    if (st == CS_PENDING) return CS_PENDING;
    out->result_code = r->result_code;
    std::memcpy(out->results, r->results, sizeof(out->results));
    std::memcpy(out->reply, r->reply, sizeof(out->reply));
    std::atomic_thread_fence(std::memory_order_acquire);  // the copy before the second look at seq
    if (r->seq.load(std::memory_order_relaxed) != number + 1) return CS_LOST;
    out->status.store(st, std::memory_order_relaxed);
    return st;
}

// ---- engine side ----------------------------------------------------------------------------------------------------

// The next command to execute, or null. A reserved record that is still unwritten after abandon_ms is marked abandoned
// and skipped. *since_ms holds the time at which the engine started waiting for the current record (0: not waiting).
inline CommandRecord* command_next(CommandViews* v, uint64_t now_ms, uint64_t abandon_ms, uint64_t* since_ms,
                                   uint64_t* number) {
    CommandHeader* h = v->hdr;
    for (;;) {
        uint64_t n = h->done_count.load(std::memory_order_relaxed);
        if (n == h->reserved_count.load(std::memory_order_acquire)) {
            *since_ms = 0;
            return nullptr;
        }
        CommandRecord* r = &v->recs[n & (h->record_capacity - 1)];
        if (r->seq.load(std::memory_order_acquire) == n + 1) {
            *since_ms = 0;
            *number = n;
            return r;
        }
        if (*since_ms == 0) *since_ms = now_ms;
        if (now_ms - *since_ms < abandon_ms) return nullptr;
        r->status.store(CS_ABANDONED, std::memory_order_release);
        h->done_count.store(n + 1, std::memory_order_release);
        *since_ms = 0;
    }
}

// The engine has executed the command: publish its status and move on.
inline void command_finish(CommandViews* v, CommandRecord* r, uint64_t number, uint32_t status) {
    r->status.store(status, std::memory_order_release);
    v->hdr->done_count.store(number + 1, std::memory_order_release);
}
