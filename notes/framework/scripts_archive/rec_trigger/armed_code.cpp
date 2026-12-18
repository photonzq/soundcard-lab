// ---- recording on a trigger (recording.md, Section 7; interfaces.md, Section 15.6) -----------------------------------

// The packet clock's time of frame `index` of a stream (100-ns units), from the newest block record with a time that
// starts at or before it, at the nominal rate; false when the block ring holds none.
static bool block_time_of(const StreamViews* v, int64_t index, double* t) {
    const BlockRing* b = &v->blocks;
    const uint64_t c = b->count->load(std::memory_order_acquire);
    const uint64_t oldest = c + 2 > b->capacity ? c + 2 - b->capacity : 0;  // the oldest record may be overwritten
    for (uint64_t seq = c; seq > oldest; --seq) {
        const BlockRecord r = b->recs[(seq - 1) & b->mask];
        if (r.qpc_100ns == 0 || r.frames == 0 || (r.flags & BLK_GAP) || static_cast<int64_t>(r.first_index) > index)
            continue;
        *t = static_cast<double>(r.qpc_100ns) +
             static_cast<double>(index - static_cast<int64_t>(r.first_index)) * 1e7 / v->hdr->sample_rate;
        return true;
    }
    return false;
}

// The frame of a stream at packet-clock time t (100-ns units), from the newest block record with a time at or before
// it, at the nominal rate; false when the block ring holds none.
static bool block_index_at(const StreamViews* v, double t, int64_t* index) {
    const BlockRing* b = &v->blocks;
    const uint64_t c = b->count->load(std::memory_order_acquire);
    const uint64_t oldest = c + 2 > b->capacity ? c + 2 - b->capacity : 0;
    for (uint64_t seq = c; seq > oldest; --seq) {
        const BlockRecord r = b->recs[(seq - 1) & b->mask];
        if (r.qpc_100ns == 0 || r.frames == 0 || (r.flags & BLK_GAP) || static_cast<double>(r.qpc_100ns) > t) continue;
        *index = static_cast<int64_t>(r.first_index) +
                 static_cast<int64_t>(std::llround((t - static_cast<double>(r.qpc_100ns)) * v->hdr->sample_rate / 1e7));
        return true;
    }
    return false;
}

static const char* const kTrigTypeNames[] = {"edge", "window", "pulse", "generator"};
static const char* const kTrigSlopeNames[] = {"rising", "falling", "either"};
static const char* const kPulseNames[] = {"shorter", "longer", "inside", "outside"};

// The recording trigger as the engine's slot gives it (results_layout.h, RecTriggerResultInfo), for the sidecar.
static yyjson_mut_val* trigger_setting(yyjson_mut_doc* d, const RecTriggerResultInfo& t, bool filtered) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    yyjson_mut_obj_add_str(d, o, "type", t.type < 4 ? kTrigTypeNames[t.type] : "?");
    yyjson_mut_obj_add_uint(d, o, "channel", t.channel);
    yyjson_mut_obj_add_str(d, o, "input", filtered ? "filtered" : "input");
    if (t.type == 0) {
        yyjson_mut_obj_add_str(d, o, "slope", t.slope < 3 ? kTrigSlopeNames[t.slope] : "?");
        yyjson_mut_obj_add_real(d, o, "level", t.level);
    } else if (t.type == 1) {
        yyjson_mut_obj_add_real(d, o, "low", t.low);
        yyjson_mut_obj_add_real(d, o, "high", t.high);
        yyjson_mut_obj_add_str(d, o, "when", t.sub ? "enter" : "exit");
    } else if (t.type == 2) {
        yyjson_mut_obj_add_real(d, o, "level", t.level);
        yyjson_mut_obj_add_bool(d, o, "negative", t.negative != 0);
        yyjson_mut_obj_add_str(d, o, "condition", t.sub < 4 ? kPulseNames[t.sub] : "?");
        yyjson_mut_obj_add_real(d, o, "width_min_s", t.width_min_s);
        yyjson_mut_obj_add_real(d, o, "width_max_s", t.width_max_s);
    }
    if (t.type != 3) yyjson_mut_obj_add_real(d, o, "hysteresis", t.hysteresis);
    yyjson_mut_obj_add_uint(d, o, "min_gap_frames", t.min_gap);
    yyjson_mut_obj_add_uint(d, o, "generation", t.generation);
    return o;
}

struct ArmedStream {        // a stream chosen, open for every event
    std::string want;       // input, output or filtered
    int slot;
    uint32_t generation;    // the slot's generation when armed
    StreamMap* map;
    yyjson_mut_doc* doc;
    yyjson_mut_val* info;   // the sidecar's "stream", in doc
    bool trigger_indices;   // input or filtered: the trigger's own indices
};

constexpr size_t kSidecarBursts = 10000;  // the bursts an event's sidecar lists at most (the count is always given)

struct ArmedEvent {
    uint32_t number;
    std::string base;              // PREFIX-YYYYMMDD-HHMMSS-N
    int64_t i0;                    // the first input frame
    double pre_got;                // seconds it holds before the first trigger
    double t_first, t_last;
    int64_t end;                   // the input index after its last frame
    bool closed;                   // the end is final
    std::string aligned;           // how the output's frames were placed: "time stamps" or "write counts"
    std::vector<std::pair<double, double>> bursts;
    uint64_t burst_count;
    std::vector<StreamRecorder*> recs;  // one per ArmedStream
    std::vector<int64_t> first;         // each stream's first frame
};

struct Armed {
    std::string folder, name, mode;   // mode "once" or "repeat"
    double pre, post, queue_seconds;
    std::vector<ArmedStream> streams;
    StreamMap* trig;                  // the input, whose indices the triggers are in
    bool own_trig;                    // opened for the trigger only
    uint32_t rate;
    int64_t n_pre, n_post;
    TrigJoin j;
    std::vector<ArmedEvent*> events;  // in flight: open, or closed and still writing
    std::vector<std::string> finished;  // the events' names, oldest first
    uint64_t events_done = 0;
    RecTriggerResultInfo info{};
    bool have_info = false, filtered = false, disarmed = false;
    std::string state = "armed", ended;
};

static int64_t write_count(const StreamMap* s) {
    return static_cast<int64_t>(s->v.ring.counts->write_count.load(std::memory_order_acquire));
}

// The oldest frame a copy can still take: the ring's slack less the recorder's tenth of a second (Eq. 6).
static int64_t oldest_copyable(const StreamMap* s) {
    const int64_t slack = static_cast<int64_t>(s->v.hdr->capacity_frames) -
                          static_cast<int64_t>(s->v.hdr->largest_write_frames) - static_cast<int64_t>(s->rate / 10);
    return std::max<int64_t>(0, write_count(s) - std::max<int64_t>(slack, 0));
}

// The frames of stream k that the event's input span [i0, input_end) covers: its own indices for the input and the
// filtered input, scaled by the rates for the output.
static int64_t stream_end(const Armed& a, const ArmedEvent& e, size_t k, int64_t input_end) {
    if (a.streams[k].trigger_indices) return input_end;
    const double ratio = static_cast<double>(a.streams[k].map->rate) / a.rate;
    return e.first[k] + static_cast<int64_t>(std::llround(static_cast<double>(input_end - e.i0) * ratio));
}

static std::string event_json(const Armed& a, const ArmedEvent& e, const char* state) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    yyjson_mut_obj_add_uint(d, o, "event", e.number);
    yyjson_mut_obj_add_str(d, o, "mode", a.mode.c_str());
    yyjson_mut_obj_add_str(d, o, "state", state);
    yyjson_mut_obj_add_real(d, o, "pre_seconds", a.pre);
    yyjson_mut_obj_add_real(d, o, "pre_seconds_got", e.pre_got);
    yyjson_mut_obj_add_real(d, o, "post_seconds", a.post);
    yyjson_mut_obj_add_sint(d, o, "input_first_index", e.i0);
    yyjson_mut_obj_add_real(d, o, "first_trigger", e.t_first);
    yyjson_mut_obj_add_real(d, o, "last_trigger", e.t_last);
    if (e.closed) yyjson_mut_obj_add_sint(d, o, "input_end_index", e.end);
    else yyjson_mut_obj_add_null(d, o, "input_end_index");
    yyjson_mut_obj_add_uint(d, o, "bursts_total", e.burst_count);
    yyjson_mut_val* arr = yyjson_mut_obj_add_arr(d, o, "bursts");
    for (const auto& [f, l] : e.bursts) {
        yyjson_mut_val* row = yyjson_mut_arr_add_arr(d, arr);
        yyjson_mut_arr_add_real(d, row, f);
        yyjson_mut_arr_add_real(d, row, l);
    }
    if (!e.aligned.empty()) yyjson_mut_obj_add_strcpy(d, o, "output_aligned_by", e.aligned.c_str());
    if (a.have_info) yyjson_mut_obj_add_val(d, o, "setting", trigger_setting(d, a.info, a.filtered));
    yyjson_mut_doc_set_root(d, o);
    std::string text = py_json(o, 0);
    yyjson_mut_doc_free(d);
    return text;
}

// The status of an armed recorder (interfaces.md, Section 15.6): the newest event's streams, and the trigger's line.
static yyjson_mut_val* armed_status(yyjson_mut_doc* d, Armed* a, bool final_status) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    yyjson_mut_obj_add_uint(d, o, "pid", own_process_id());
    yyjson_mut_obj_add_strcpy(d, o, "name", a->name.c_str());
    yyjson_mut_obj_add_strcpy(d, o, "dir", a->folder.c_str());
    yyjson_mut_val* arr = yyjson_mut_obj_add_arr(d, o, "streams");
    ArmedEvent* e = a->events.empty() ? nullptr : a->events.back();
    if (e != nullptr)
        for (StreamRecorder* r : e->recs) yyjson_mut_arr_append(arr, rec_status(r, d));
    yyjson_mut_val* t = yyjson_mut_obj_add_obj(d, o, "trigger");
    yyjson_mut_obj_add_str(d, t, "mode", a->mode.c_str());
    yyjson_mut_obj_add_strcpy(d, t, "state", a->state.c_str());
    yyjson_mut_obj_add_bool(d, t, "armed", a->j.armed);
    yyjson_mut_obj_add_bool(d, t, "trigger_on", a->have_info && a->info.on != 0);
    yyjson_mut_obj_add_real(d, t, "pre_seconds", a->pre);
    yyjson_mut_obj_add_real(d, t, "post_seconds", a->post);
    yyjson_mut_obj_add_uint(d, t, "events", a->events_done);
    yyjson_mut_obj_add_uint(d, t, "records_lost", a->j.lost);
    const int64_t now = write_count(a->trig);
    if (e != nullptr) {
        yyjson_mut_obj_add_uint(d, t, "event", e->number);
        yyjson_mut_obj_add_strcpy(d, t, "file", e->base.c_str());
        yyjson_mut_obj_add_uint(d, t, "bursts", e->burst_count);
        const int64_t upto = e->closed ? std::min(now, e->end) : now;
        yyjson_mut_obj_add_real(d, t, "event_seconds", static_cast<double>(std::max<int64_t>(upto - e->i0, 0)) / a->rate);
    } else {
        yyjson_mut_obj_add_null(d, t, "event");
        yyjson_mut_obj_add_null(d, t, "file");
        yyjson_mut_obj_add_null(d, t, "bursts");
        yyjson_mut_obj_add_null(d, t, "event_seconds");
    }
    // the bar (Eq. 10): the open event's time since its newest trigger against T_post; 1 while a closed one finishes
    const double p = a->j.open ? trig_progress(&a->j, now) : (e != nullptr ? 1.0 : -1.0);
    if (p >= 0) yyjson_mut_obj_add_real(d, t, "progress", p);
    else yyjson_mut_obj_add_null(d, t, "progress");
    yyjson_mut_val* fin = yyjson_mut_obj_add_arr(d, t, "finished");
    const size_t keep = final_status ? a->finished.size() : std::min<size_t>(a->finished.size(), 32);
    for (size_t i = a->finished.size() - keep; i < a->finished.size(); ++i)
        yyjson_mut_arr_add_strcpy(d, fin, a->finished[i].c_str());
    if (a->ended.empty()) yyjson_mut_obj_add_null(d, t, "ended");
    else yyjson_mut_obj_add_strcpy(d, t, "ended", a->ended.c_str());
    return o;
}

// The event's local date and time (its first trigger's, from the input's write count now) and number, a name that no
// file of the folder has yet.
static std::string event_base(const Armed& a, double t_first, uint32_t number) {
    const int64_t behind = write_count(a.trig) - static_cast<int64_t>(std::floor(t_first));
    std::time_t when = std::time(nullptr) - static_cast<std::time_t>(std::max<int64_t>(behind, 0) / a.rate);
    std::tm tm{};
#ifdef _WIN32
    localtime_s(&tm, &when);
#else
    localtime_r(&when, &tm);
#endif
    char stamp[32];
    std::strftime(stamp, sizeof(stamp), "%Y%m%d-%H%M%S", &tm);
    const std::string base = a.name + "-" + stamp + "-" + std::to_string(number);
    for (int k = 1; k < 100; ++k) {
        const std::string b = k == 1 ? base : base + "-" + std::to_string(k);
        bool taken = false;
        for (const ArmedStream& s : a.streams)
            for (const char* ext : {".f32", ".json", ".wav", ".h5"})
                taken = taken || path_exists(path_join(a.folder, b + "_" + s.want + ext));
        if (!taken) return b;
    }
    return base + "-" + std::to_string(number);
}

// Start an event at a trigger: its recorders from i0 = floor(t_first) - n_pre (Eq. 7), or the oldest frame the ring
// still holds, the output at the same time by the block records' time stamps; false after saying why.
static bool event_start(Armed* a, const TrigAction& act) {
    auto* e = new ArmedEvent();
    e->number = static_cast<uint32_t>(a->j.events);
    e->base = event_base(*a, act.t_first, e->number);
    const int64_t t1 = static_cast<int64_t>(std::floor(act.t_first));
    e->i0 = std::min(t1, std::max(t1 - a->n_pre, oldest_copyable(a->trig)));
    e->pre_got = static_cast<double>(t1 - e->i0) / a->rate;
    e->t_first = act.t_first;
    e->t_last = act.t_last;
    e->end = act.end;
    e->closed = false;
    e->bursts.push_back({act.rec_first, act.rec_last});
    e->burst_count = 1;
    for (size_t k = 0; k < a->streams.size(); ++k) {
        ArmedStream& s = a->streams[k];
        int64_t first = e->i0;
        if (!s.trigger_indices) {  // the output: the frame played at the time of input frame i0 (Section 7.9)
            double t = 0;
            int64_t o = 0;
            const double ratio = static_cast<double>(s.map->rate) / a->rate;
            if (block_time_of(&a->trig->v, e->i0, &t) && block_index_at(&s.map->v, t, &o)) {
                e->aligned = "time stamps";
            } else {
                o = write_count(s.map) - static_cast<int64_t>(std::llround((write_count(a->trig) - e->i0) * ratio));
                e->aligned = "write counts";
            }
            first = std::max(o, oldest_copyable(s.map));
        }
        e->first.push_back(first);
    }
    std::string err;
    for (size_t k = 0; k < a->streams.size(); ++k) {
        ArmedStream& s = a->streams[k];
        yyjson_mut_obj_put(s.info, yyjson_mut_str(s.doc, "pre_seconds"), yyjson_mut_real(s.doc, e->pre_got));
        auto* r = new StreamRecorder();
        if (!rec_init(r, &s.map->v, path_join(a->folder, e->base + "_" + s.want), e->first[k], false, 0,
                      a->queue_seconds, s.info, 0)) {
            rec_free(r);
            delete r;
            err = "the recorder could not initialize the stream reader";
            break;
        }
        r->limit_index = stream_end(*a, *e, k, e->end);
        rec_set_trigger_info(r, event_json(*a, *e, "recording"));
        e->recs.push_back(r);
        if (!rec_start(r, &err)) break;
        err.clear();
    }
    a->events.push_back(e);
    if (!err.empty()) {
        say(err);
        return false;
    }
    say("event " + std::to_string(e->number) + ": " + e->base + "_*, from " + py_format_g(e->pre_got, 6) +
        " s before the trigger");
    return true;
}

static void event_limits(Armed* a, ArmedEvent* e) {
    for (size_t k = 0; k < e->recs.size(); ++k) e->recs[k]->limit_index = stream_end(*a, *e, k, e->end);
}

static void event_close(Armed* a, ArmedEvent* e) {
    e->closed = true;
    for (size_t k = 0; k < e->recs.size(); ++k) {
        StreamRecorder* r = e->recs[k];
        r->limit_index = stream_end(*a, *e, k, e->end);
        r->stop_index = r->limit_index;
        r->has_stop = true;
        rec_set_trigger_info(r, event_json(*a, *e, "complete"));
    }
}

// End every event in flight now (Stop, the engine stopping, a stream reopened).
static void events_finish(Armed* a, const char* how) {
    for (ArmedEvent* e : a->events) {
        if (!e->closed) e->end = write_count(a->trig);
        for (StreamRecorder* r : e->recs) {
            rec_set_trigger_info(r, event_json(*a, *e, how));
            rec_poll(r);
            rec_finish(r, how);
        }
    }
}

// Take the slot's newest reading and turn it into the events' starts, ends and closes.
static bool armed_read(Armed* a, ResultsMap* rm, uint64_t* last_number) {
    Result res;
    if (!results_read_slot(rm, "rec_trigger", *last_number, &res)) return true;
    *last_number = res.number;
    std::memcpy(&a->info, res.raw_header + 152, sizeof(a->info));
    a->have_info = true;
    a->filtered = (res.h.flags & RESF_FILTERED) != 0;
    const uint32_t n = res.h.points / 2;
    std::vector<TrigAction> acts;
    trig_join(&a->j, a->info.generation, a->info.count, res.f64(), n, res.h.end_index, &acts);
    for (const TrigAction& act : acts) {
        ArmedEvent* e = nullptr;
        for (ArmedEvent* x : a->events)
            if (!x->closed) e = x;
        switch (act.kind) {
        case TRIG_START:
            if (!event_start(a, act)) return false;
            break;
        case TRIG_JOIN:
        case TRIG_MOVE:
            if (e == nullptr) break;
            if (act.kind == TRIG_JOIN) {
                ++e->burst_count;
                if (e->bursts.size() < kSidecarBursts) e->bursts.push_back({act.rec_first, act.rec_last});
            } else if (!e->bursts.empty() && e->bursts.size() < kSidecarBursts) {
                e->bursts.back().second = act.rec_last;
            }
            e->t_last = act.t_last;
            e->end = act.end;
            event_limits(a, e);
            break;
        case TRIG_CLOSE:
            if (e == nullptr) break;
            e->t_last = act.t_last;
            e->end = act.end;
            event_close(a, e);
            break;
        }
    }
    return true;
}

static int armed_main(EngineLink* eng, const std::vector<std::string>& wanted, Armed* a, double poll_ms, void* stop_h,
                      const std::string& reg, const std::string& stop_file, const std::string& disarm_file) {
    StateFields st{};
    bool have = false;
    for (int k = 0; k < 100 && !have; ++k) {
        have = engine_state(eng, &st);
        if (!have) sleep_s(0.01);
    }
    if (!have) {
        say("the engine's state record stayed busy");
        return 1;
    }
    int code = 0;
    ResultsMap* rm = nullptr;
    do {
        if (wanted.empty()) {
            say("choose at least one recording stream");
            code = 1;
            break;
        }
        for (const std::string& want : wanted) {
            ArmedStream s{want, -1, 0, nullptr, nullptr, nullptr, want != "output"};
            s.map = open_wanted(eng, st, want, &s.slot);
            if (s.map == nullptr) {
                code = 1;
                break;
            }
            s.generation = st.streams[s.slot].generation;
            s.doc = yyjson_mut_doc_new(nullptr);
            s.info = stream_info(s.doc, s.slot, st.streams[s.slot]);
            if (want == "filtered") {
                yyjson_mut_obj_put(s.info, yyjson_mut_str(s.doc, "stream_mapping"), yyjson_mut_strcpy(s.doc, s.map->name.c_str()));
                yyjson_mut_obj_add_bool(s.doc, s.info, "filtered", true);
            }
            a->streams.push_back(s);
        }
        if (code != 0) break;
        // the triggers' indices are the input's (and the filtered input's, the same): its write count and its times
        for (const ArmedStream& s : a->streams)
            if (s.trigger_indices && a->trig == nullptr) a->trig = s.map;
        if (a->trig == nullptr) {
            int slot = -1;
            a->trig = open_wanted(eng, st, "input", &slot);
            a->own_trig = a->trig != nullptr;
            if (a->trig == nullptr) {
                code = 1;
                break;
            }
        }
        a->rate = a->trig->rate;
        int64_t n = 0;
        if (!py_round(a->pre * a->rate, &a->n_pre) || !py_round(a->post * a->rate, &n)) {
            say("the times before and after the trigger must be finite");
            code = 1;
            break;
        }
        a->n_post = std::max<int64_t>(n, 1);
        const std::string rname = field_text(st.results_mapping, sizeof(st.results_mapping));
        rm = rname.empty() ? nullptr : results_open(rname.c_str());
        if (rm == nullptr || results_slot(rm, "rec_trigger") == nullptr) {
            say("the engine has no recording trigger (a results mapping of another layout, or none)");
            code = 1;
            break;
        }
        uint64_t last_number = 0;
        a->j.n_post = a->n_post;
        a->j.once = a->mode == "once";
        a->j.arm_index = write_count(a->trig);
        Result first;
        if (!results_read_slot(rm, "rec_trigger", 0, &first) ||
            (std::memcpy(&a->info, first.raw_header + 152, sizeof(a->info)), a->info.on == 0)) {
            say("no recording trigger is set in the engine (the gateway sets it when it arms)");
            code = 1;
            break;
        }
        // the records already written are taken as seen: only triggers from the arming on count
        a->have_info = true;
        a->j.have = true;
        a->j.generation = a->info.generation;
        a->j.seen = a->info.count;
        last_number = first.number;
        std::string list;
        for (size_t k = 0; k < wanted.size(); ++k) list += (k ? ", " : "") + wanted[k];
        say("armed " + std::string(a->j.once ? "for one event" : "repeatedly") + ": " + list + " to " +
            path_join(a->folder, a->name) + "-*; disarm with " + path_name(disarm_file) + " or recorder --disarm " +
            std::to_string(own_process_id()) + "; stop with Ctrl+C, " + path_name(stop_file) + ", or recorder --stop " +
            std::to_string(own_process_id()));
        uint64_t ev_next = engine_event_count(eng);
        double t_status = 0.0, t_check = 0.0;
        double t_anchor = mono_seconds() + 60.0;
        bool status_error = false;
        std::string err;
        for (;;) {
            std::vector<EventData> events;
            ev_next = engine_events(eng, ev_next, &events, nullptr);
            for (ArmedEvent* e : a->events)
                for (size_t k = 0; k < e->recs.size(); ++k) {
                    if (rec_ended(e->recs[k])) continue;
                    std::vector<EventData> mine;
                    for (const EventData& ev : events)
                        if (ev.stream == static_cast<uint32_t>(a->streams[k].slot) || ev.stream == kEngineWide)
                            mine.push_back(ev);
                    if (!mine.empty()) rec_add_events(e->recs[k], mine);
                }
            if (g_interrupted.load() || rec_stop_event_signalled(stop_h) || path_exists(stop_file)) {
                events_finish(a, "stopped");
                a->ended = "stopped";
            }
            if (a->ended.empty() && path_exists(disarm_file)) {  // Disarm: no new event; one in flight goes on
                path_unlink(disarm_file);
                if (a->j.armed || !a->disarmed) say("disarmed");
                a->j.armed = false;
                a->disarmed = true;
            }
            if (a->ended.empty() && !armed_read(a, rm, &last_number)) {
                events_finish(a, "write error");
                a->ended = "write error";
                code = 1;
            }
            for (ArmedEvent* e : a->events)
                for (StreamRecorder* r : e->recs) rec_poll(r);
            // the events whose recorders have all ended
            for (size_t i = 0; i < a->events.size();) {
                ArmedEvent* e = a->events[i];
                bool done = true;
                for (StreamRecorder* r : e->recs) done = done && rec_ended(r);
                if (!done) {
                    ++i;
                    continue;
                }
                for (StreamRecorder* r : e->recs) {
                    rec_wait(r);
                    if (r->has_error) code = 1;
                }
                if (a->ended.empty())
                    for (StreamRecorder* r : e->recs)
                        if (r->has_error) a->ended = "write error";
                a->finished.push_back(e->base);
                ++a->events_done;
                if (a->j.events == UINT32_MAX) a->j.armed = false;  // the event number is 32 bits (Section 7.9)
                for (StreamRecorder* r : e->recs) {
                    rec_free(r);
                    delete r;
                }
                delete e;
                a->events.erase(a->events.begin() + static_cast<std::ptrdiff_t>(i));
            }
            if (a->ended.empty() && a->events.empty() && !a->j.armed)
                a->ended = a->disarmed ? "disarmed" : "complete";  // once: its event done; or the last number
            a->state = !a->ended.empty() ? "ended"
                       : !a->events.empty() ? (a->j.armed ? "recording" : "recording, disarmed")
                       : a->info.on == 0 ? "armed, no trigger set" : "armed";
            const double now = mono_seconds();
            if (now >= t_anchor) {
                t_anchor = now + 60.0;
                const RecTimeAnchor an = rec_time_anchor();
                for (ArmedEvent* e : a->events)
                    for (StreamRecorder* r : e->recs)
                        if (!rec_ended(r)) rec_add_anchor(r, an);
            }
            if (a->ended.empty() && now >= t_check) {  // once a second: the engine and the streams
                t_check = now + 1.0;
                StateFields now_st;
                const bool have_now = engine_state(eng, &now_st);
                for (const ArmedStream& s : a->streams)
                    if (have_now && (!now_st.streams[s.slot].in_use || now_st.streams[s.slot].generation != s.generation))
                        a->ended = "stream reopened";
                if (!engine_alive(eng)) a->ended = "engine stopped";
                if (!a->ended.empty()) events_finish(a, a->ended.c_str());
            }
            // the status four times a second, so that the panel's bar moves (Section 7.7)
            if (now >= t_status || !a->ended.empty()) {
                t_status = now + 0.25;
                yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
                std::string text = py_json(armed_status(d, a, false), 1);
                yyjson_mut_doc_free(d);
                const std::string status = path_join(a->folder, a->name + ".status.json");
                bool written = write_text(status + ".tmp", text, &err) && replace_file(status + ".tmp", status, &err) &&
                               write_text(reg + ".tmp", text, &err) && replace_file(reg + ".tmp", reg, &err);
                if (!written) {
                    if (!status_error) say("could not update recorder status: " + err);
                    status_error = true;
                } else {
                    status_error = false;
                }
            }
            if (!a->ended.empty() && a->events.empty()) break;
            if (!a->ended.empty()) {  // ended with events still writing: let them drain
                for (ArmedEvent* e : a->events)
                    for (StreamRecorder* r : e->recs) rec_finish(r, a->ended.c_str());
            }
            sleep_s(poll_ms / 1000.0);
        }
    } while (false);
    // the end: every recorder finished, the last status beside the files (with every event's name)
    events_finish(a, a->ended.empty() ? "stopped" : a->ended.c_str());
    for (ArmedEvent* e : a->events) {
        for (StreamRecorder* r : e->recs) {
            rec_wait(r);
            if (r->has_error) code = 1;
            rec_free(r);
            delete r;
        }
        a->finished.push_back(e->base);
        delete e;
    }
    a->events.clear();
    if (a->ended.empty()) a->ended = code ? "error" : "stopped";
    a->state = "ended";
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    write_text(path_join(a->folder, a->name + ".status.json"), py_json(armed_status(d, a, true), 1), nullptr);
    yyjson_mut_doc_free(d);
    say(std::to_string(a->events_done) + " event" + (a->events_done == 1 ? "" : "s") + " recorded; ended: " + a->ended);
    for (ArmedStream& s : a->streams) {
        stream_close(s.map);
        yyjson_mut_doc_free(s.doc);
    }
    if (a->own_trig) stream_close(a->trig);
    if (rm != nullptr) results_close(rm);
    return code;
}

