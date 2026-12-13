"""The gateway's side of the Lock-in history kept across implicit restarts (interfaces.md, Section 16.2).

The lock-in part reads the capture index of each output from the lock-in stream's block records and gives the history
and the page capture time (capture index over capture rate), so that a change of the output rate keeps both; the
history's ring takes frames by capture index with a step of D capture frames, grows when the rate rises, and starts
again only when the capture does. Save CSV gives every demodulator with a value in the frames it holds. Run once from
the repository's root:

    python notes/framework/scripts_archive/perf/lockin_history_gateway.py

Each replacement must match exactly once; the files keep their CRLF line ends."""
from pathlib import Path

ROOT = Path.cwd()


def edit(rel, pairs):
    p = ROOT / rel
    s = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for a, b in pairs:
        a = a.replace("\n", nl)
        b = b.replace("\n", nl)
        k = s.count(a)
        if k != 1:
            raise SystemExit(f"{rel}: {k} matches for:\n{a[:300]}")
        s = s.replace(a, b)
    p.write_bytes(s.encode("utf-8"))
    print("edited", rel)


# ---- files_data.h: the history's index rate and the spaced add --------------------------------------------------------
edit("gateway/src/files_data.h", [
    ("""    double rate;                   // 0: not known yet (Python's None)
    bool has_end;
    int64_t end;                   // the index after the newest frame, kept or not
};
""", """    double rate;                   // 0: not known yet (Python's None); the newest frames' rate
    bool has_end;
    int64_t end;                   // the index after the newest frame, kept or not
    double index_rate;             // stream_history_add_spaced: indices per second (0: the index counts frames at rate)
};
"""),
    ("""// The frames kept, the oldest first: indices and values (frames x channels).
void stream_history_frames(const StreamHistory* h, std::vector<int64_t>* index, std::vector<float>* values);
""", """// The frames kept, the oldest first: indices and values (frames x channels).
void stream_history_frames(const StreamHistory* h, std::vector<int64_t>* index, std::vector<float>* values);
// Frames at indices first, first + step, ... of a time base of index_rate indices per second (the lock-in stream's
// outputs by capture index: step D, index_rate the capture rate), at rate frames per second. Unlike stream_history_add,
// another rate keeps the frames held, the ring growing to the new rate's length when that is longer; only an index
// below the end of the frames added before, or another index_rate, starts the history again.
void stream_history_add_spaced(StreamHistory* h, int64_t first, int64_t step, double rate, double index_rate,
                               const float* data, uint64_t frames, uint32_t data_channels);
// The time in seconds of a frame's index: index / index_rate, or index / rate for frames that stream_history_add took.
double stream_history_time(const StreamHistory* h, int64_t index);
"""),
])

# ---- files_data.cpp --------------------------------------------------------------------------------------------------
edit("gateway/src/files_data.cpp", [
    ("""    h->has_end = false;
    h->end = 0;
}
""", """    h->has_end = false;
    h->end = 0;
    h->index_rate = 0.0;
}
"""),
    ("""void stream_history_add(StreamHistory* h, int64_t first, double rate, const float* data, uint64_t frames,
                        uint32_t data_channels) {
    if (h->rate != rate || (h->has_end && first < h->end)) {
        history_clear(h);
        h->rate = rate;
        history_resize(h, stream_history_frames_for(h, rate));
    }
""", """void stream_history_add(StreamHistory* h, int64_t first, double rate, const float* data, uint64_t frames,
                        uint32_t data_channels) {
    if (h->rate != rate || (h->has_end && first < h->end) || h->index_rate != 0.0) {
        history_clear(h);
        h->index_rate = 0.0;
        h->rate = rate;
        history_resize(h, stream_history_frames_for(h, rate));
    }
"""),
    ("""    h->head = (h->head + m) % h->capacity;
    h->n = std::min(h->capacity, h->n + m);
}
""", """    h->head = (h->head + m) % h->capacity;
    h->n = std::min(h->capacity, h->n + m);
}

void stream_history_add_spaced(StreamHistory* h, int64_t first, int64_t step, double rate, double index_rate,
                               const float* data, uint64_t frames, uint32_t data_channels) {
    if (frames == 0 || step < 1 || !(rate > 0.0) || !(index_rate > 0.0)) return;
    const bool fresh = h->index_rate != index_rate || (h->has_end && first < h->end);
    if (fresh) {
        history_clear(h);
        h->index_rate = index_rate;
    }
    if (fresh || h->rate != rate) {
        // the ring holds the length at the highest rate since the history started: frames at a lower rate before
        // stay, and a download leaves out those older than the length (trace_lockin_stream)
        const uint64_t need = stream_history_frames_for(h, rate);
        if (fresh || need > h->capacity) history_resize(h, need);
        h->rate = rate;
    }
    h->has_end = true;
    h->end = first + static_cast<int64_t>(frames - 1) * step + 1;  // the index after the newest frame
    uint64_t skip = 0, m = frames;
    if (m > h->capacity) {  // only the newest frames of a batch longer than the ring
        skip = m - h->capacity;
        m = h->capacity;
    }
    const uint32_t copy = std::min(data_channels, h->channels);
    for (uint64_t i = 0; i < m; ++i) {
        const uint64_t pos = (h->head + i) % h->capacity;
        float* dst = h->values.data() + pos * h->channels;
        const float* src = data + (skip + i) * data_channels;
        for (uint32_t c = 0; c < h->channels; ++c) dst[c] = c < copy ? src[c] : 0.0f;
        h->index[pos] = first + static_cast<int64_t>(skip + i) * step;
    }
    h->head = (h->head + m) % h->capacity;
    h->n = std::min(h->capacity, h->n + m);
}

double stream_history_time(const StreamHistory* h, int64_t index) {
    const double per_s = h->index_rate > 0.0 ? h->index_rate : h->rate;
    return per_s > 0.0 ? static_cast<double>(index) / per_s : 0.0;
}
"""),
])

# ---- files.h / files.cpp: the lock-in part's hook and the download ----------------------------------------------------
edit("gateway/src/files.h", [
    ("""// The lock-in history kept for /api/trace/lockin_stream.csv (filesweb.py, lockin_history.add): new frames of the
// lock-in stream, whether or not a page shows the lock-in.
void files_lockin_history_add(uint64_t first, double rate, const float* data, uint64_t frames, uint32_t channels);
""", """// The lock-in history kept for /api/trace/lockin_stream.csv (filesweb.py, lockin_history.add): new frames of the
// lock-in stream, whether or not a page shows the lock-in, at indices first, first + step, ... of index_rate indices
// per second (by capture index: step D and the capture rate; without block records: step 1 and the output rate).
void files_lockin_history_add(uint64_t first, uint64_t step, double rate, double index_rate, const float* data,
                              uint64_t frames, uint32_t channels);
"""),
])

edit("gateway/src/files.cpp", [
    ("""void files_lockin_history_add(uint64_t first, double rate, const float* data, uint64_t frames, uint32_t channels) {
    stream_history_add(&g_lockin_history, static_cast<int64_t>(first), rate, data, frames, channels);
}
""", """void files_lockin_history_add(uint64_t first, uint64_t step, double rate, double index_rate, const float* data,
                              uint64_t frames, uint32_t channels) {
    stream_history_add_spaced(&g_lockin_history, static_cast<int64_t>(first), static_cast<int64_t>(step), rate,
                              index_rate, data, frames, channels);
}
"""),
    ("""bool trace_lockin_stream(Trace* t) {
    const StreamHistory& h = g_lockin_history;
    if (h.n == 0) return false;
    std::vector<int64_t> idx;
    std::vector<float> v;
    stream_history_frames(&h, &idx, &v);
    LockinSnapshot snap;
    const bool have = lockin_snap(&snap);
    std::vector<int> on;
    for (int j = 0; j < kLockinDemods; ++j)
        if (!have || snap.demods[j].enabled) on.push_back(j);
    *t = trace_new(TRACE_TIME);
    yyjson_mut_doc* d = t->doc.get();
    t->title = "Lock-in history: X and Y of the demodulators that are on, in FS rms; the time is the lock-in frame's "
               "index divided by the output rate";
    t->unit = "FS rms";
    const size_t n = idx.size();
    t->has_x = true;
    t->x.resize(n);
    for (size_t i = 0; i < n; ++i) t->x[i] = static_cast<double>(idx[i]) / h.rate;
    t->x0 = static_cast<double>(idx[0]) / h.rate;
    t->dx = 1.0 / h.rate;
    t->float32 = true;  // the ring's float32 values
    for (int j : on) {
        for (int k = 0; k < 2; ++k) {
            t->columns.push_back((k ? "Y" : "X") + std::to_string(j + 1));
            std::vector<double> col(n);
            const size_t c = static_cast<size_t>(2 * j + k);
            for (size_t i = 0; i < n; ++i) col[i] = v[i * h.channels + c];
            t->values.push_back(std::move(col));
        }
    }
    put(t, "sample_rate", rate_val(d, h.rate));
    put_uint(t, "frames", h.n);
    put_uint(t, "kept_at_most", h.capacity);
    put_int(t, "first_index", idx[0]);
    put_int(t, "last_index", idx[n - 1]);
    if (have) {
        yyjson_mut_val* dm = yyjson_mut_obj(d);
        for (int j : on) {
            const LockinDemodRow& r = snap.demods[j];
            yyjson_mut_val* o = yyjson_mut_obj(d);
            yyjson_mut_obj_add_real(d, o, "ref_hz", r.ref_hz);
            yyjson_mut_obj_add_real(d, o, "tau", r.tau);
            yyjson_mut_obj_add_sint(d, o, "poles", r.poles);
            yyjson_mut_obj_add_real(d, o, "enbw", r.enbw);
            yyjson_mut_obj_put(dm, yyjson_mut_strcpy(d, std::to_string(j + 1).c_str()), o);
        }
        put(t, "demodulators", dm);
    } else {
        put_str(t, "demodulators", "the snapshot was not available: all eight shown");
    }
    return true;
}
""", """bool trace_lockin_stream(Trace* t) {
    const StreamHistory& h = g_lockin_history;
    if (h.n == 0) return false;
    std::vector<int64_t> all_idx;
    std::vector<float> all_v;
    stream_history_frames(&h, &all_idx, &all_v);
    // The frames within the history's length of the newest: after the output rate fell, the ring (sized for the
    // highest rate) can hold older frames than that.
    const double t_last = stream_history_time(&h, all_idx.back());
    size_t skip = 0;
    while (skip + 1 < all_idx.size() && stream_history_time(&h, all_idx[skip]) < t_last - h.seconds) ++skip;
    const size_t n = all_idx.size() - skip;
    const int64_t* idx = all_idx.data() + skip;
    const float* v = all_v.data() + skip * h.channels;
    LockinSnapshot snap;
    const bool have = lockin_snap(&snap);
    // A column pair for every demodulator with a value in these frames, on or off now: a demodulator that is off has
    // NaN in its frames (interfaces.md, Section 16.2), an empty cell in the CSV. first and last: its first and last
    // frame with a value.
    std::vector<int> shown;
    std::vector<size_t> first_at, last_at;
    for (int j = 0; j < kLockinDemods; ++j) {
        size_t a = n, b = 0;
        for (size_t i = 0; i < n; ++i)
            if (std::isfinite(v[i * h.channels + static_cast<size_t>(2 * j)])) {
                if (a == n) a = i;
                b = i;
            }
        if (a == n) continue;
        shown.push_back(j);
        first_at.push_back(a);
        last_at.push_back(b);
    }
    const bool capture = h.index_rate > 0.0;
    *t = trace_new(TRACE_TIME);
    yyjson_mut_doc* d = t->doc.get();
    t->title = "Lock-in history: X and Y of each demodulator with a value in it, in FS rms, an empty cell where it "
               "was off; the time in seconds as the info's time_basis says";
    t->unit = "FS rms";
    t->has_x = true;
    t->x.resize(n);
    for (size_t i = 0; i < n; ++i) t->x[i] = stream_history_time(&h, idx[i]);
    t->x0 = t->x[0];
    t->dx = 1.0 / h.rate;
    t->float32 = true;  // the ring's float32 values
    for (int j : shown) {
        for (int k = 0; k < 2; ++k) {
            t->columns.push_back((k ? "Y" : "X") + std::to_string(j + 1));
            std::vector<double> col(n);
            const size_t c = static_cast<size_t>(2 * j + k);
            for (size_t i = 0; i < n; ++i) col[i] = v[i * h.channels + c];
            t->values.push_back(std::move(col));
        }
    }
    put(t, "sample_rate", rate_val(d, h.rate));
    put_uint(t, "frames", n);
    put_uint(t, "kept_at_most", h.capacity);
    put_int(t, "first_index", idx[0]);
    put_int(t, "last_index", idx[n - 1]);
    put_str(t, "time_basis", capture ? "the output's capture index divided by the capture rate"
                                     : "the lock-in frame's index divided by the output rate");
    put(t, "index_rate", rate_val(d, capture ? h.index_rate : h.rate));
    yyjson_mut_val* dm = yyjson_mut_obj(d);
    for (size_t q = 0; q < shown.size(); ++q) {
        const int j = shown[q];
        yyjson_mut_val* o = yyjson_mut_obj(d);
        const bool on = have && snap.demods[j].enabled;
        yyjson_mut_obj_add_bool(d, o, "on", on);
        if (on) {  // the settings at the download; a demodulator off now has none to give
            const LockinDemodRow& r = snap.demods[j];
            yyjson_mut_obj_add_real(d, o, "ref_hz", r.ref_hz);
            yyjson_mut_obj_add_real(d, o, "tau", r.tau);
            yyjson_mut_obj_add_sint(d, o, "poles", r.poles);
            yyjson_mut_obj_add_real(d, o, "enbw", r.enbw);
        }
        yyjson_mut_obj_add_real(d, o, "first_s", t->x[first_at[q]]);
        yyjson_mut_obj_add_real(d, o, "last_s", t->x[last_at[q]]);
        yyjson_mut_obj_put(dm, yyjson_mut_strcpy(d, std::to_string(j + 1).c_str()), o);
    }
    put(t, "demodulators", dm);
    return true;
}
"""),
])

# ---- lockin.h / lockin.cpp: capture time from the block records --------------------------------------------------------
edit("gateway/src/lockin.h", [
    ("typedef void (*LockinHistoryAdd)(uint64_t first, double rate, const float* data, uint64_t frames, uint32_t channels);",
     "typedef void (*LockinHistoryAdd)(uint64_t first, uint64_t step, double rate, double index_rate, const float* data,\n"
     "                                 uint64_t frames, uint32_t channels);"),
])

edit("gateway/src/lockin.cpp", [
    ("""static std::vector<float> g_reader_buf;
""", """static std::vector<float> g_reader_buf;
static std::vector<BlockRecord> g_recs;  // the lock-in stream's block records of a poll
"""),
    ("""// ---- the snapshot and the stream, every pass (gateway.py, _send_lockin) ------------------------------------------------
""", """// A run of lock-in frames whose capture indices go on D apart: frames first .. first + frames - 1 of the lock-in
// stream, the first at capture index `capture`.
struct LockinPiece {
    uint64_t first, frames;
    int64_t capture;
};

// The frames first .. first + frames - 1 in runs by capture index, from the lock-in stream's block records: a record's
// device_position is the capture index of its first output, its outputs D capture frames apart (interfaces.md, Section
// 16.2). Empty when the records do not reach back to `first` (overwritten) or D is not known; frames that no record
// covers are left out.
static void capture_pieces(uint64_t first, uint64_t frames, uint64_t D, std::vector<LockinPiece>* out) {
    out->clear();
    if (D == 0 || g_stream == nullptr) return;
    if (g_recs.size() < 1024) g_recs.resize(1024);
    bool complete = false;
    const uint64_t n = blocks_copy_since(&g_stream->v.blocks, first, g_recs.data(), g_recs.size(), &complete);
    if (!complete) return;
    const uint64_t end = first + frames;
    for (uint64_t r = 0; r < n; ++r) {
        const BlockRecord& b = g_recs[r];
        const uint64_t a = std::max<uint64_t>(b.first_index, first);
        const uint64_t e = std::min<uint64_t>(b.first_index + b.frames, end);
        if (a >= e) continue;
        const int64_t cap = static_cast<int64_t>(b.device_position + (a - b.first_index) * D);
        if (!out->empty()) {
            LockinPiece& p = out->back();
            if (p.first + p.frames == a && p.capture + static_cast<int64_t>(p.frames * D) == cap) {
                p.frames += e - a;
                continue;
            }
        }
        out->push_back({a, e - a, cap});
    }
}

// ---- the snapshot and the stream, every pass (gateway.py, _send_lockin) ------------------------------------------------
"""),
    ("""    uint64_t first = 0, frames = 0;
    if (!poll_stream(&first, &frames)) return;
    const uint32_t ch = g_stream->channels;
    const double rate = static_cast<double>(g_stream->rate);
    // kept for /api/trace/lockin_stream.csv (the Files part)
    if (g_history_add != nullptr) g_history_add(first, rate, g_reader_buf.data(), frames, ch);
    if (view_wanted(V_LOCKIN)) {
        std::string msg = bin_header(4, ch, static_cast<uint32_t>(frames), 0, static_cast<double>(first) / rate, 1.0 / rate);
        std::vector<float> cm(static_cast<size_t>(frames * ch));
        for (uint64_t i = 0; i < frames; ++i)
            for (uint32_t k = 0; k < ch; ++k)
                cm[static_cast<size_t>(k * frames + i)] = g_reader_buf[static_cast<size_t>(i * ch + k)];
        bin_append_f32s(&msg, cm.data(), cm.size());
        // a time series: beyond the page's budget its oldest messages are dropped, and the page draws on across the
        // forward jump of x0 (interfaces.md, Sections 8 and 8.11)
        send_view_series(V_LOCKIN, SERIES_LOCKIN, std::move(msg), true);
    }
}
""", """    uint64_t first = 0, frames = 0;
    if (!poll_stream(&first, &frames)) return;
    const uint32_t ch = g_stream->channels;
    const double rate = static_cast<double>(g_stream->rate);
    // The time of a frame is its capture index over the capture rate, the same time base whatever the output rate
    // (D = f_s / rate capture frames apart, a whole number: Section 16.1), so that a new rate keeps the page's plots
    // and the history; without the capture rate or the block records, the lock-in frame's index over the output rate,
    // which starts again with each stream (interfaces.md, Section 16.2).
    const double fs = G->stream != nullptr ? static_cast<double>(G->stream->rate) : 0.0;
    const double ratio = rate > 0.0 ? fs / rate : 0.0;
    const uint64_t D = ratio >= 1.0 && std::fabs(ratio - std::nearbyint(ratio)) < 1e-9 * ratio
                           ? static_cast<uint64_t>(std::nearbyint(ratio)) : 0;
    static std::vector<LockinPiece> pieces;
    capture_pieces(first, frames, D, &pieces);
    const bool by_capture = !pieces.empty();
    if (!by_capture) pieces.assign(1, {first, frames, static_cast<int64_t>(first)});
    for (const LockinPiece& p : pieces) {
        const float* data = g_reader_buf.data() + static_cast<size_t>((p.first - first) * ch);
        const uint64_t step = by_capture ? D : 1;
        const double per_s = by_capture ? fs : rate;
        // kept for /api/trace/lockin_stream.csv (the Files part)
        if (g_history_add != nullptr)
            g_history_add(static_cast<uint64_t>(p.capture), step, rate, per_s, data, p.frames, ch);
        if (!view_wanted(V_LOCKIN)) continue;
        std::string msg = bin_header(4, ch, static_cast<uint32_t>(p.frames), 0, static_cast<double>(p.capture) / per_s,
                                     1.0 / rate);
        std::vector<float> cm(static_cast<size_t>(p.frames * ch));
        for (uint64_t i = 0; i < p.frames; ++i)
            for (uint32_t k = 0; k < ch; ++k)
                cm[static_cast<size_t>(k * p.frames + i)] = data[static_cast<size_t>(i * ch + k)];
        bin_append_f32s(&msg, cm.data(), cm.size());
        // a time series: beyond the page's budget its oldest messages are dropped, and the page draws on across the
        // forward jump of x0 (interfaces.md, Sections 8 and 8.11)
        send_view_series(V_LOCKIN, SERIES_LOCKIN, std::move(msg), true);
    }
}
"""),
])

# ---- files_check.cpp: the new hook's arguments, and the stand-in stream's off demodulators as NaN ---------------------
edit("gateway/checks/files_check.cpp", [
    ("""    files_lockin_history_add(1000, 100.0, data.data(), 50, 16);
""", """    files_lockin_history_add(1000, 1, 100.0, 100.0, data.data(), 50, 16);
"""),
    ("""    // the lock-in stream: each value says where it came from, (index x 16 + channel) / 1000
    for (uint64_t f = 0; f < 1024; ++f)
        for (uint32_t k = 0; k < 16; ++k) mp->lk.ring.data[f * 16 + k] = static_cast<float>((f * 16 + k) * 0.001);
""", """    // the lock-in stream: each value says where it came from, (index x 16 + channel) / 1000; a demodulator that the
    // snapshot has off carries NaN, as the engine writes it (interfaces.md, Section 16.2)
    const double* rows = reinterpret_cast<const double*>(results_values(b_lockin));
    for (uint64_t f = 0; f < 1024; ++f)
        for (uint32_t k = 0; k < 16; ++k) {
            const bool on = (static_cast<int64_t>(rows[(k / 2) * 16]) & 1) != 0;
            mp->lk.ring.data[f * 16 + k] =
                on ? static_cast<float>((f * 16 + k) * 0.001) : std::numeric_limits<float>::quiet_NaN();
        }
"""),
    ("""    double* dv = reinterpret_cast<double*>(results_values(b));
    yyjson_arr_foreach(get(inputs, "lockin_rows"), i, n, x) dv[i] = num(x);
    results_publish(mp->results.base, 2, b);
""", """    double* dv = reinterpret_cast<double*>(results_values(b));
    yyjson_arr_foreach(get(inputs, "lockin_rows"), i, n, x) dv[i] = num(x);
    results_publish(mp->results.base, 2, b);
    ResultBuffer* b_lockin = b;
"""),
    ("""#include <filesystem>
""", """#include <filesystem>
#include <limits>
"""),
])
