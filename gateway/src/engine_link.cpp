#include "engine_link.h"
#include "instance.h"
#include "json.h"

#include <chrono>
#include <cstdio>
#include <cstring>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
static uint32_t own_pid() { return static_cast<uint32_t>(GetCurrentProcessId()); }
#else
#include <cerrno>
#include <csignal>
#include <unistd.h>
static uint32_t own_pid() { return static_cast<uint32_t>(getpid()); }
#endif

// The directory mapping's name: the engine's name prefix (platform.h, plat_name_prefix) and "-engine", as
// engine_dir_name() writes it: Local\scm-engine on Windows, /scm-<uid>-engine on Linux (interfaces.md, Section 27.1),
// with "-<k>" added for this gateway's instance k from 2 on (instance.h; framework_plan.md, Section 148).
static std::string directory_name() { return gw_directory_name(gw_instance()); }

double mono_seconds() {
    using namespace std::chrono;
    return duration_cast<duration<double>>(steady_clock::now().time_since_epoch()).count();
}

std::string field_text(const char* p, size_t n) {
    size_t k = 0;
    while (k < n && p[k] != 0) ++k;
    // a name the engine cut in the middle of a character reads as U+FFFD, as Python's errors="replace"
    return utf8_valid(std::string(p, k));
}

static void sleep_ms(int ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); }

// Whether a process of this number runs (on Linux one that belongs to another user counts too).
static bool process_runs(uint32_t pid) {
    if (pid == 0) return false;  // an engine that stopped writes 0 (engine_dir_withdraw); kill(0, 0) would ask the group
#ifdef _WIN32
    HANDLE h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, static_cast<DWORD>(pid));
    if (h == nullptr) return false;
    DWORD code = 0;
    const BOOL ok = GetExitCodeProcess(h, &code);
    CloseHandle(h);
    return ok && code == STILL_ACTIVE;
#else
    return kill(static_cast<pid_t>(pid), 0) == 0 || errno == EPERM;
#endif
}

// The directory entry under its sequence count (interfaces.md, Section 3); false while a writer keeps it busy.
static bool read_directory(const SharedMapping* dir, EngineDirectory* copy) {
    EngineDirectory* d = static_cast<EngineDirectory*>(dir->base);
    for (int attempt = 0; attempt < 1000; ++attempt) {
        uint64_t b = seq_read_begin(&d->sequence);
        if (b & 1) continue;
        std::memcpy(static_cast<void*>(copy), d, sizeof(*copy));
        if (seq_read_valid(&d->sequence, b)) return true;
    }
    return false;
}

static void beat_loop(EngineLink* e) {
    while (!e->beat_stop.load(std::memory_order_acquire)) {
        command_client_beat(&e->cmdv, e->client);
        for (int i = 0; i < 4 && !e->beat_stop.load(std::memory_order_acquire); ++i) sleep_ms(50);
    }
}

EngineLink* engine_connect(const char* client_name, char* err, size_t errlen) {
    EngineLink* e = new EngineLink();
    std::memset(&e->dir, 0, sizeof(e->dir));
    std::memset(&e->ctl, 0, sizeof(e->ctl));
    std::memset(&e->cmd, 0, sizeof(e->cmd));
    e->client = -1;
    e->process = nullptr;
    e->beat_stop.store(false);
    char why[160];
    const std::string dir_name = directory_name();
    if (!shm_open_existing(&e->dir, dir_name.c_str(), why, sizeof(why))) {
        std::snprintf(err, errlen, "no engine directory");
        delete e;
        return nullptr;
    }
    EngineDirectory copy;
    if (!read_directory(&e->dir, &copy)) {
        std::snprintf(err, errlen, "directory busy");
        engine_close(e);
        return nullptr;
    }
    if (std::memcmp(copy.magic, kMagicDirectory, 8) != 0 || copy.layout_version != kDirectoryLayoutVersion) {
        std::snprintf(err, errlen, "directory of another layout");
        engine_close(e);
        return nullptr;
    }
    e->pid = copy.engine_pid;
    // On Linux a killed engine leaves its mappings and the directory behind (interfaces.md, Section 27.1): they are
    // not an engine to attach to.
    if (!process_runs(e->pid)) {
        std::snprintf(err, errlen, "the engine named in the directory has stopped");
        engine_close(e);
        return nullptr;
    }
    std::string ctl_name = field_text(copy.control_mapping, sizeof(copy.control_mapping));
    e->control_name = ctl_name;
    std::string cmd_name = field_text(copy.command_mapping, sizeof(copy.command_mapping));
    if (!shm_open_existing(&e->ctl, ctl_name.c_str(), why, sizeof(why)) ||
        !shm_open_existing(&e->cmd, cmd_name.c_str(), why, sizeof(why))) {
        std::snprintf(err, errlen, "the engine named in the directory has stopped");
        engine_close(e);
        return nullptr;
    }
    if (!control_attach(e->ctl.base, e->ctl.bytes, &e->cv)) {
        std::snprintf(err, errlen, "control mapping of another layout");
        engine_close(e);
        return nullptr;
    }
    if (e->cv.hdr->engine_pid != e->pid) {
        std::snprintf(err, errlen, "control mapping of another engine");
        engine_close(e);
        return nullptr;
    }
    if (!command_attach(e->cmd.base, e->cmd.bytes, &e->cmdv)) {
        // another version (3 widened the reply to 64 bytes): an engine of another build than this gateway's
        const CommandHeader* h = static_cast<const CommandHeader*>(e->cmd.base);
        if (e->cmd.bytes >= sizeof(CommandHeader) && std::memcmp(h->magic, kMagicCommand, 8) == 0 &&
            h->layout_version != kCommandLayoutVersion)
            std::snprintf(err, errlen, "command mapping of layout %u, this gateway reads %u: an engine of another build",
                          static_cast<unsigned>(h->layout_version), static_cast<unsigned>(kCommandLayoutVersion));
        else
            std::snprintf(err, errlen, "command mapping of another layout");
        engine_close(e);
        return nullptr;
    }
    e->heartbeat_ms = e->cv.hdr->heartbeat_interval_ms;
#ifdef _WIN32
    // A handle keeps telling this process's end even after its number is given to another process.
    e->process = OpenProcess(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, FALSE, static_cast<DWORD>(e->pid));
#endif
    e->client = command_claim_client(&e->cmdv, own_pid(), client_name);
    if (e->client < 0) {
        std::snprintf(err, errlen, "no free client slot");
        engine_close(e);
        return nullptr;
    }
    e->last_beat = e->cv.hdr->heartbeat.load(std::memory_order_acquire);
    e->last_beat_time = mono_seconds();
    e->beat_thread = std::thread(beat_loop, e);
    return e;
}

void engine_close(EngineLink* e) {
    if (e == nullptr) return;
    e->beat_stop.store(true, std::memory_order_release);
    if (e->beat_thread.joinable()) e->beat_thread.join();
    if (e->cmd.base != nullptr && e->client >= 0) command_release_client(&e->cmdv, e->client);
    shm_close(&e->cmd);
    shm_close(&e->ctl);
    shm_close(&e->dir);
#ifdef _WIN32
    if (e->process != nullptr) CloseHandle(static_cast<HANDLE>(e->process));
#endif
    delete e;
}

bool engine_alive(EngineLink* e) {
    uint64_t beat = e->cv.hdr->heartbeat.load(std::memory_order_acquire);
    double now = mono_seconds();
    if (beat != e->last_beat) {
        e->last_beat = beat;
        e->last_beat_time = now;
        return true;
    }
    return now - e->last_beat_time < 3.0 * static_cast<double>(e->heartbeat_ms) / 1000.0;
}

bool engine_same_runs(EngineLink* e) {
#ifdef _WIN32
    if (e->process == nullptr || WaitForSingleObject(static_cast<HANDLE>(e->process), 0) != WAIT_TIMEOUT) return false;
#else
    if (!process_runs(e->pid)) return false;
#endif
    EngineDirectory copy;
    if (!read_directory(&e->dir, &copy)) return true;  // a writer busy with it this moment: looked at again next pass
    return copy.engine_pid == e->pid &&
           field_text(copy.control_mapping, sizeof(copy.control_mapping)) == e->control_name;
}

bool engine_state(EngineLink* e, StateFields* out) { return state_read(e->cv.state, out); }

uint64_t engine_event_count(EngineLink* e) { return event_count(&e->cv.events); }

uint64_t engine_events(EngineLink* e, uint64_t first, std::vector<EventData>* out, std::vector<uint64_t>* numbers) {
    const uint64_t count = event_count(&e->cv.events);
    const uint64_t cap = e->cv.events.hdr->capacity;
    if (count >= cap && first < count - cap + 1) first = count - cap + 1;
    for (uint64_t i = first; i < count; ++i) {
        EventData d;
        if (!event_read(&e->cv.events, i, &d)) continue;
        out->push_back(d);
        if (numbers != nullptr) numbers->push_back(i);
    }
    return count;
}

uint64_t engine_stop_now(EngineLink* e) {
    return e->cmdv.hdr->stop_requested.fetch_add(1, std::memory_order_acq_rel) + 1;
}

void engine_command(EngineLink* e, uint32_t code, uint32_t target, const double* args, int nargs, const int64_t* iargs,
                    int niargs, const char* text, double timeout_s, CmdResult* out) {
    std::memset(out, 0, sizeof(*out));
    out->status = -1;
    out->result_code = -1;
    std::lock_guard<std::mutex> lock(e->cmd_mu);
    CommandRecord proto;
    std::memset(static_cast<void*>(&proto), 0, sizeof(proto));
    proto.code = code;
    proto.target = target;
    for (int i = 0; i < nargs && i < 8; ++i) proto.args[i] = args[i];
    for (int i = 0; i < niargs && i < 4; ++i) proto.iargs[i] = iargs[i];
    if (text != nullptr) std::snprintf(proto.text, sizeof(proto.text), "%s", text);
    const double t0 = mono_seconds();
    uint64_t number = 0;
    while (!command_submit(&e->cmdv, static_cast<uint32_t>(e->client), &proto, &number)) {
        if (mono_seconds() - t0 > timeout_s) {
            std::snprintf(out->reply, sizeof(out->reply), "command ring full");
            return;
        }
        sleep_ms(1);
    }
    CommandRecord got;
    for (;;) {
        uint32_t st = command_poll(&e->cmdv, number, &got);
        if (st == CS_LOST) {  // ran; its record taken by a later command before this answer was read (RACE-12)
            out->result_code = kCmdLost;
            std::snprintf(out->reply, sizeof(out->reply), "result lost: later commands took its record");
            return;
        }
        if (st != CS_PENDING) {
            out->status = static_cast<int>(st);
            out->result_code = got.result_code;
            for (int i = 0; i < 4; ++i) out->results[i] = got.results[i];
            std::string reply = field_text(got.reply, sizeof(got.reply));
            std::snprintf(out->reply, sizeof(out->reply), "%s", reply.c_str());
            return;
        }
        if (mono_seconds() - t0 > timeout_s) {
            out->result_code = kCmdNoAnswer;  // sent: it may still run (RACE-5)
            std::snprintf(out->reply, sizeof(out->reply), "no answer from the engine");
            return;
        }
        sleep_ms(1);
    }
}

// ---- stream mappings ------------------------------------------------------------------------------------------------

StreamMap* stream_open(const char* name) {
    StreamMap* s = new StreamMap();
    char why[160];
    if (!shm_open_existing(&s->m, name, why, sizeof(why))) {
        delete s;
        return nullptr;
    }
    if (!stream_attach(s->m.base, s->m.bytes, &s->v)) {
        shm_close(&s->m);
        delete s;
        return nullptr;
    }
    s->name = name;
    s->generation = s->v.hdr->generation;
    s->rate = s->v.hdr->sample_rate;
    s->channels = s->v.hdr->channels;
    return s;
}

void stream_close(StreamMap* s) {
    if (s == nullptr) return;
    shm_close(&s->m);
    delete s;
}

bool stream_copy_range(StreamMap* s, uint64_t first, uint64_t end, std::vector<float>* out) {
    const uint64_t c = s->v.ring.capacity, k = s->v.hdr->largest_write_frames;
    if (end <= first) return false;
    const uint64_t n = end - first;
    if (n > c - k) return false;
    uint64_t w1 = s->v.ring.counts->write_count.load(std::memory_order_acquire);
    if (end > w1 || first < ring_oldest_intact(&s->v.ring, w1, k)) return false;
    const uint32_t ch = s->channels;
    out->resize(static_cast<size_t>(n * ch));
    const uint64_t i0 = first & s->v.ring.mask;
    const uint64_t a = n < c - i0 ? n : c - i0;
    std::memcpy(out->data(), s->v.ring.data + i0 * ch, static_cast<size_t>(a * ch) * sizeof(float));
    if (n > a) std::memcpy(out->data() + a * ch, s->v.ring.data, static_cast<size_t>((n - a) * ch) * sizeof(float));
    std::atomic_thread_fence(std::memory_order_acquire);
    uint64_t w2 = s->v.ring.counts->write_count.load(std::memory_order_relaxed);
    return first >= ring_oldest_intact(&s->v.ring, w2, k);
}

// ---- the results mapping --------------------------------------------------------------------------------------------

ResultsMap* results_open(const char* name) {
    ResultsMap* r = new ResultsMap();
    char why[160];
    if (!shm_open_existing(&r->m, name, why, sizeof(why))) {
        delete r;
        return nullptr;
    }
    const ResultsHeader* h = static_cast<const ResultsHeader*>(r->m.base);
    if (std::memcmp(h->magic, kMagicResults, 8) != 0 || h->layout_version != kResultsLayoutVersion ||
        h->slot_count > kMaxResultSlots) {
        shm_close(&r->m);
        delete r;
        return nullptr;
    }
    r->name = name;
    for (uint32_t i = 0; i < h->slot_count; ++i) {
        const ResultSlotInfo* info = &h->slots[i];
        ResultsSlot s;
        s.name = field_text(info->name, sizeof(info->name));
        s.index = i;
        s.kind = info->kind;
        s.offset = info->offset;
        s.buffer_bytes = info->buffer_bytes;
        s.max_channels = info->max_channels;
        s.max_points = info->max_points;
        r->slots.push_back(s);
    }
    return r;
}

void results_close(ResultsMap* r) {
    if (r == nullptr) return;
    shm_close(&r->m);
    delete r;
}

const ResultsSlot* results_slot(const ResultsMap* r, const char* name) {
    if (r == nullptr) return nullptr;
    for (const ResultsSlot& s : r->slots)
        if (s.name == name) return &s;
    return nullptr;
}

uint64_t results_published(const ResultsMap* r, const char* slot) {
    const ResultsSlot* s = results_slot(r, slot);
    if (s == nullptr || r->m.base == nullptr) return 0;  // a mapping without its memory (closed, or a check's stand-in)
    const ResultSlotControl* c =
        reinterpret_cast<const ResultSlotControl*>(static_cast<const unsigned char*>(r->m.base) + s->offset);
    return c->published.load(std::memory_order_acquire);
}

uint64_t results_analysis_missed(const ResultsMap* r) {
    if (r == nullptr || r->m.base == nullptr) return 0;  // as results_published
    return static_cast<const ResultsHeader*>(r->m.base)->analysis_missed_frames.load(std::memory_order_relaxed);
}

bool results_read_slot(const ResultsMap* r, const char* slot, uint64_t newer_than, Result* out, int tries) {
    const ResultsSlot* s = results_slot(r, slot);
    if (s == nullptr || r->m.base == nullptr) return false;
    const unsigned char* base = static_cast<const unsigned char*>(r->m.base);
    const ResultSlotControl* c = reinterpret_cast<const ResultSlotControl*>(base + s->offset);
    const uint64_t cap = static_cast<uint64_t>(s->max_channels) * s->max_points;  // 32-bit units
    for (int t = 0; t < tries; ++t) {
        const uint64_t p = c->published.load(std::memory_order_acquire);
        if (p == 0 || p <= newer_than) return false;
        const unsigned char* b = base + s->offset + 64 + ((p - 1) % 2) * s->buffer_bytes;
        const ResultBuffer* rb = reinterpret_cast<const ResultBuffer*>(b);
        const uint64_t s1 = rb->seq.load(std::memory_order_acquire);
        // The slot alternates between two buffers. A stable even sequence can belong to a later result
        // if the writer reused this buffer after we read published. Match the sequence to that publication.
        if (s1 != 2 * p) continue;
        std::memcpy(out->raw_header, &s1, sizeof(s1));
        std::memcpy(out->raw_header + sizeof(s1), b + sizeof(s1), kResultBufferHeaderBytes - sizeof(s1));
        std::memcpy(reinterpret_cast<unsigned char*>(&out->h) + sizeof(s1), out->raw_header + sizeof(s1),
                    kResultBufferHeaderBytes - sizeof(s1));
        const uint64_t ch = out->h.channels, pts = out->h.points;
        const uint32_t kind = out->h.kind;
        const bool wide = kind == RES_LOCKIN || kind == RES_FILTER || kind == RES_HARMONICS || kind == RES_REC_TRIGGER;
        uint64_t n = ch * pts;
        const uint64_t limit = wide ? cap / 2 : cap;
        if (n > limit) n = limit;
        const uint64_t bytes = (kind == RES_PERSIST || kind == RES_XY_PERSIST) ? 4 * n : (wide ? 8 : 4) * n;
        out->values.resize(static_cast<size_t>(bytes));
        if (bytes) std::memcpy(out->values.data(), b + kResultBufferHeaderBytes, static_cast<size_t>(bytes));
        std::atomic_thread_fence(std::memory_order_acquire);
        const uint64_t s2 = rb->seq.load(std::memory_order_relaxed);
        if (s1 == s2 && out->h.number == p && n == ch * pts) {
            out->h.seq.store(s1, std::memory_order_relaxed);
            out->number = out->h.number;
            return true;
        }
    }
    return false;
}

// ---- the device list mapping ----------------------------------------------------------------------------------------

DeviceMap* devices_open(const char* name) {
    DeviceMap* d = new DeviceMap();
    char why[160];
    if (!shm_open_existing(&d->m, name, why, sizeof(why))) {
        delete d;
        return nullptr;
    }
    const DeviceListHeader* h = static_cast<const DeviceListHeader*>(d->m.base);
    if (std::memcmp(h->magic, kDeviceListMagic, 8) != 0 || h->layout_version != kDeviceListVersion) {
        shm_close(&d->m);
        delete d;
        return nullptr;
    }
    d->name = name;
    return d;
}

void devices_close(DeviceMap* d) {
    if (d == nullptr) return;
    shm_close(&d->m);
    delete d;
}

bool devices_read(DeviceMap* d, uint64_t* refreshes, std::vector<DeviceRecord>* out, DeviceStart* start) {
    DeviceListHeader* h = static_cast<DeviceListHeader*>(d->m.base);
    const DeviceRecord* recs = device_list_records(d->m.base);
    for (int attempt = 0; attempt < 1000; ++attempt) {
        uint64_t b = seq_read_begin(&h->seq);
        if (b & 1) continue;
        uint32_t count = h->count;
        if (count > h->capacity) count = h->capacity;
        uint64_t refr = h->refreshes;
        const DeviceStart st{h->start_choice, h->start_interface, h->start_rate};
        out->assign(recs, recs + count);
        if (seq_read_valid(&h->seq, b)) {
            *refreshes = refr;
            if (start != nullptr) *start = st;
            return true;
        }
    }
    return false;
}
