r"""The engine's X-Y picture (framework_plan.md, Section 76.7; interfaces.md, Section 33.5): the colour grading of the
X-Y window, computed in the engine with the scope persistence's per-sample rule.

engine/src/persistence.h and .cpp: the flag PERSIST_XY, the X-Y fields of PersistConfig (the two channels, the X
range; the Y range in y_min[0] and y_max[0]), persist_add_xy, which adds a run of frames with each frame's column from
channel X's value and its row from channel Y's and joins it to the run before when it follows without a break.
engine/src/command_ring.h: code 49, CMD_XY_PERSIST_SET. engine/src/results_layout.h: version 7, an eleventh slot,
kind 11 (RES_XY_PERSIST), slot 10. engine/src/live.h and .cpp: a second persistence state fed with every piece of
input, its slot and its pictures on the same schedule as the scope's. engine/apps/engine_main.cpp: the command, its
settings kept for a reopen of the input. Each anchor must occur exactly once. Argument: the repository root.

    python edit_engine_xy_persist.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def patch(rel, edits):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: anchor found {n} times: {old[:90]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"patched {rel}")


patch("engine/src/persistence.h", [
    ("""// Traces that overlap the trace counted before them are skipped, so that a sample is never counted twice (the
// scope's triggered traces do not overlap; free-running and automatic ones can).
#pragma once""",
     """// Traces that overlap the trace counted before them are skipped, so that a sample is never counted twice (the
// scope's triggered traces do not overlap; free-running and automatic ones can).
//
// The X-Y picture (PERSIST_XY; framework_plan.md, Section 76.7; interfaces.md, Section 33.5) is one picture of two
// channels against each other, the colour grading of the X-Y window: every frame of the stream is added, with its
// column from channel X's value over x_min .. x_max and its row from channel Y's over y_min[0] .. y_max[0], by the
// per-sample rule, each run of frames joined to the run before when it follows on without a break. It needs no
// trigger and no trace; its length is in seconds of capture (or infinite).
#pragma once"""),
    ("""    PERSIST_SECONDS = 1u << 2,     // `length` in seconds of capture time, not in records
};""",
     """    PERSIST_SECONDS = 1u << 2,     // `length` in seconds of capture time, not in records
    PERSIST_XY = 1u << 3,          // one picture of channel y_channel against x_channel, every frame (persist_add_xy)
};"""),
    ("""    float y_min[kPersistMaxChannels];  // the level range of each channel's rows, full scale = 1
    float y_max[kPersistMaxChannels];
};""",
     """    float y_min[kPersistMaxChannels];  // the level range of each channel's rows, full scale = 1
    float y_max[kPersistMaxChannels];
    // PERSIST_XY: the channels along the columns and the rows, and the columns' range (FS); the rows' range is
    // y_min[0] .. y_max[0]
    uint32_t x_channel, y_channel;
    float x_min, x_max;
};"""),
    ("""    uint64_t last_end;    // index after the latest trace counted
    uint32_t generation;  // incremented by every set and every clear
};""",
     """    uint64_t last_end;    // index after the latest trace counted
    uint32_t generation;  // incremented by every set and every clear
    bool xy_have_last;    // PERSIST_XY: the latest frame's column and row, to join the next run to it
    double xy_last_x, xy_last_y;
};"""),
    ("""// Take new settings (the buffers are cleared); false, with nothing changed, when they are out of range: width and
// height within kPersistMinSize .. kPersistMax*, width a multiple of 4, y_min < y_max for every channel.""",
     """// Take new settings (the buffers are cleared); false, with nothing changed, when they are out of range: width and
// height within kPersistMinSize .. kPersistMax*, width a multiple of 4, y_min < y_max for every channel. With
// PERSIST_XY one picture: x_channel and y_channel among the stream's channels, x_min < x_max, y_min[0] < y_max[0]."""),
    ("""// The fade of the whole picture at capture time now_s (seconds): 1 in records, exp(-lambda * (now - u_last)) in
// seconds.""",
     """// PERSIST_XY: add a run of n frames (frames[i * stride + c] for channel c), its first at input index first_index,
// at capture time u seconds (the weight's position; the run's end). The run is joined to the latest frame added when
// it follows it (first_index is the index after it) and `joined` holds, so that the line between two runs is drawn
// as within one. Returns false when the picture is not an X-Y one or has no buffer.
bool persist_add_xy(Persist* p, const float* frames, uint32_t stride, uint64_t first_index, uint64_t n, double u,
                    bool joined);

// The fade of the whole picture at capture time now_s (seconds): 1 in records, exp(-lambda * (now - u_last)) in
// seconds."""),
])

patch("engine/src/persistence.cpp", [
    ("""bool persist_set(Persist* p, const PersistConfig* cfg, uint32_t stream_channels) {
    if (cfg->width < kPersistMinSize || cfg->width > kPersistMaxWidth || cfg->width % 4 != 0 ||
        cfg->height < kPersistMinSize || cfg->height > kPersistMaxHeight || !std::isfinite(cfg->length))
        return false;
    const uint32_t ch = stream_channels < kPersistMaxChannels ? stream_channels : kPersistMaxChannels;
    if (ch == 0) return false;
    for (uint32_t c = 0; c < ch; ++c)
        if (!(cfg->y_min[c] < cfg->y_max[c]) || !std::isfinite(cfg->y_min[c]) || !std::isfinite(cfg->y_max[c]))
            return false;""",
     """bool persist_set(Persist* p, const PersistConfig* cfg, uint32_t stream_channels) {
    if (cfg->width < kPersistMinSize || cfg->width > kPersistMaxWidth || cfg->width % 4 != 0 ||
        cfg->height < kPersistMinSize || cfg->height > kPersistMaxHeight || !std::isfinite(cfg->length))
        return false;
    const bool xy = (cfg->flags & PERSIST_XY) != 0;
    // an X-Y picture is one picture of two of the stream's channels, its range along x and its range along y
    const uint32_t ch = xy ? (stream_channels > 0 ? 1u : 0u)
                           : (stream_channels < kPersistMaxChannels ? stream_channels : kPersistMaxChannels);
    if (ch == 0) return false;
    if (xy && (cfg->x_channel >= stream_channels || cfg->y_channel >= stream_channels || !(cfg->x_min < cfg->x_max) ||
               !std::isfinite(cfg->x_min) || !std::isfinite(cfg->x_max)))
        return false;
    for (uint32_t c = 0; c < ch; ++c)
        if (!(cfg->y_min[c] < cfg->y_max[c]) || !std::isfinite(cfg->y_min[c]) || !std::isfinite(cfg->y_max[c]))
            return false;"""),
    ("""    p->records = p->skipped = 0;
    p->last_end = 0;
    ++p->generation;
}""",
     """    p->records = p->skipped = 0;
    p->last_end = 0;
    p->xy_have_last = false;
    ++p->generation;
}"""),
    ("""double persist_fade(const Persist* p, double now_s) {""",
     """bool persist_add_xy(Persist* p, const float* frames, uint32_t stride, uint64_t first_index, uint64_t n, double u,
                    bool joined) {
    if (!p->hits || n == 0 || !(p->cfg.flags & PERSIST_XY)) return false;
    const bool join = joined && p->xy_have_last && first_index == p->last_end;
    const uint64_t m = n + (join ? 1 : 0);  // with the latest frame before the run, so that the line goes on
    if (m > p->coord_frames) {
        if (m > SIZE_MAX / (2 * sizeof(double))) return false;
        auto* coords = static_cast<double*>(std::realloc(p->coords, 2 * sizeof(double) * m));
        if (!coords) return false;
        p->coords = coords;
        p->coord_frames = m;
    }
    if (!p->have_u0) {
        p->u0 = u;
        p->have_u0 = true;
    }
    double e = p->lambda * (u - p->u0);
    if (e > kRescaleExponent) {  // as in persist_add: every hit rescaled to the new origin, the shares kept
        const double f = std::exp(-e);
        auto& area = p->extent[0];
        for (uint64_t i = area.first * p->cfg.width; i < area.end * p->cfg.width; ++i) p->hits[i] *= f;
        area.peak *= f;
        p->u0 = u;
        e = 0.0;
    }
    const double w = std::exp(e);
    // Columns: channel X's level from the left of its range; rows: channel Y's from the top of its range (Eq. 274).
    const double xscale = p->cfg.width / (static_cast<double>(p->cfg.x_max) - p->cfg.x_min);
    const double yscale = p->cfg.height / (static_cast<double>(p->cfg.y_max[0]) - p->cfg.y_min[0]);
    const double left = p->cfg.x_min, top = p->cfg.y_max[0];
    double* xs = p->coords;
    double* ys = xs + m;
    uint64_t k = 0;
    if (join) {
        xs[0] = p->xy_last_x;
        ys[0] = p->xy_last_y;
        k = 1;
    }
    const uint32_t cx = p->cfg.x_channel, cy = p->cfg.y_channel;
    for (uint64_t j = 0; j < n; ++j, ++k) {
        xs[k] = (frames[j * stride + cx] - left) * xscale;
        ys[k] = (top - frames[j * stride + cy]) * yscale;
    }
    add_per_sample(p, p->hits, &p->extent[0], xs, ys, m, w);
    p->xy_last_x = xs[m - 1];
    p->xy_last_y = ys[m - 1];
    p->xy_have_last = true;
    p->last_end = first_index + n;
    p->last_u = u;
    p->records += n;  // an X-Y picture counts frames
    return true;
}

double persist_fade(const Persist* p, double now_s) {"""),
])

patch("engine/src/command_ring.h", [
    ("""    CMD_SCOPE_AVERAGE = 48,""",
     """    CMD_SCOPE_AVERAGE = 48,
    // The X-Y picture, the colour grading of the X-Y window (interfaces.md, Section 33.5): iargs[0] width, [1] height
    // (pixels), [2] flags (bit 0 on), [3] the channels, x + 256 y; args[0] the length in seconds (0 or less:
    // infinite), [1] pictures per second of capture, [2] and [3] X's range, [4] a tag the pictures carry back,
    // [5] and [6] Y's range (FS).
    CMD_XY_PERSIST_SET = 49,"""),
])

patch("engine/src/results_layout.h", [
    ("""// Version 6 carries the stepped-sine table in windows (FraResultInfo's first_column, columns and norm), so that a run
// may have any number of points, plan Section 57.""",
     """// Version 6 carries the stepped-sine table in windows (FraResultInfo's first_column, columns and norm), so that a run
// may have any number of points, plan Section 57. Version 7 added slot 10 (the X-Y picture, kind 11) after the others,
// plan Section 76.7."""),
    ("""constexpr uint32_t kResultsLayoutVersion = 6;
constexpr uint32_t kMaxResultSlots = 10;""",
     """constexpr uint32_t kResultsLayoutVersion = 7;
constexpr uint32_t kMaxResultSlots = 11;"""),
    ("""                             RES_SCOPE_AVG = 10 };""",
     """                             RES_SCOPE_AVG = 10, RES_XY_PERSIST = 11 };"""),
    ("""constexpr uint32_t kScopeAvgSlot = 9;""",
     """constexpr uint32_t kScopeAvgSlot = 9;
// RES_XY_PERSIST (slot 10): the X-Y picture (persistence.h, PERSIST_XY; interfaces.md, Section 33.5), the colour
// grading of the X-Y window: one picture of W H bytes as the persistence slot holds a channel's, points W H / 4, x0
// the left of X's range and dx the width of one column (FS), the metadata PersistResultInfo with records the frames
// counted, skipped and dropped 0.
constexpr uint32_t kXyPersistSlot = 10;"""),
])

patch("engine/src/live.h", [
    ("""    uint64_t persist_lost;       // traces not counted because their frames were overwritten or contain a break""",
     """    uint64_t persist_lost;       // traces not counted because their frames were overwritten or contain a break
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
    double xy_tag;               // the client's number for its latest setting"""),
    ("""bool live_set_persist(Live* L, const PersistConfig* cfg, double rate_hz, double tag);""",
     """bool live_set_persist(Live* L, const PersistConfig* cfg, double rate_hz, double tag);

// The X-Y picture (interfaces.md, Section 33.5): live_xy_persist_init checks the slot (kind RES_XY_PERSIST, room for
// the largest picture); live_set_xy_persist takes the settings (PERSIST_ON and PERSIST_XY in cfg->flags; without
// PERSIST_ON it is off and its buffers freed), clears the picture and publishes it at the next poll and then at most
// rate_hz times a second of capture while frames are added; false for settings out of range or a slot not found.
bool live_xy_persist_init(Live* L, uint32_t slot);
bool live_set_xy_persist(Live* L, const PersistConfig* cfg, double rate_hz, double tag);"""),
    ("""constexpr uint32_t kLiveSlots = 10;""", """constexpr uint32_t kLiveSlots = 11;"""),
    ("""    out[kScopeAvgSlot] = {RES_SCOPE_AVG, stream_slot, channels, max_trace_frames > 0 ? max_trace_frames : max_scope_points,
                          "scope_average"};""",
     """    out[kScopeAvgSlot] = {RES_SCOPE_AVG, stream_slot, channels, max_trace_frames > 0 ? max_trace_frames : max_scope_points,
                          "scope_average"};
    out[kXyPersistSlot] = {RES_XY_PERSIST, stream_slot, 1, kPersistMaxWidth * kPersistMaxHeight / 4, "xy_persist"};"""),
])

patch("engine/src/live.cpp", [
    ("""    persist_free(&L->persist);
    if (L->savg_ready) scope_average_free(&L->savg);""",
     """    persist_free(&L->persist);
    persist_free(&L->xy);
    if (L->savg_ready) scope_average_free(&L->savg);"""),
    ("""bool live_savg_init(Live* L, uint32_t slot) {""",
     """bool live_xy_persist_init(Live* L, uint32_t slot) {
    const ResultsHeader* h = static_cast<const ResultsHeader*>(L->res);
    if (slot >= h->slot_count || h->slots[slot].kind != RES_XY_PERSIST || h->slots[slot].max_channels < 1 ||
        h->slots[slot].max_points < kPersistMaxWidth * kPersistMaxHeight / 4)
        return false;
    L->xy_slot = slot;
    L->xy_ready = true;
    return true;
}

bool live_set_xy_persist(Live* L, const PersistConfig* cfg, double rate_hz, double tag) {
    if (!L->xy_ready) return false;
    if (!(cfg->flags & PERSIST_ON)) {
        const uint32_t generation = L->xy.generation;
        persist_free(&L->xy);  // the buffer (up to 10 MB) goes when the picture is off
        L->xy.generation = generation + 1;
        L->xy_on = false;
        L->xy_tag = tag;
        return true;
    }
    if (!(rate_hz >= 0.5 && rate_hz <= 100.0) || !(cfg->flags & PERSIST_XY)) return false;
    PersistConfig c = *cfg;
    c.flags |= PERSIST_PER_SAMPLE | PERSIST_SECONDS;  // the X-Y picture counts each interval, its length in seconds
    if (!persist_set(&L->xy, &c, L->channels)) return false;
    L->xy_on = true;
    L->xy_every = static_cast<uint64_t>(L->fs / rate_hz);
    if (L->xy_every == 0) L->xy_every = 1;
    L->xy_due = true;
    L->xy_dirty = false;
    L->xy_tag = tag;
    return true;
}

bool live_savg_init(Live* L, uint32_t slot) {"""),
    ("""static void queue_triggered_spectrum(Live* L, const ScopeTrace& trace) {""",
     """// The X-Y picture: one picture of W H bytes, then the metadata at byte 152 (PersistResultInfo), as publish_persist
// writes them; x0 and dx give X's range, the left of the first column and the width of one (FS).
static void publish_xy_persist(Live* L, uint64_t newest) {
    const Persist* p = &L->xy;
    const uint32_t W = p->cfg.width, H = p->cfg.height;
    const double fade = persist_fade(p, static_cast<double>(newest) / L->fs);
    ResultBuffer* b = results_begin(L->res, L->xy_slot);
    persist_encode(p, 0, 1.0, reinterpret_cast<uint8_t*>(results_values(b)));
    b->kind = RES_XY_PERSIST;
    b->channels = 1;
    b->points = W * H / 4;
    b->flags = L->filtered_active ? RESF_FILTERED : 0u;
    b->first_index = 0;
    b->end_index = p->last_end;
    b->trigger_time = 0.0;
    b->x0 = p->cfg.x_min;
    b->dx = (static_cast<double>(p->cfg.x_max) - p->cfg.x_min) / W;
    b->sample_rate = L->fs;
    b->trigger_channel = 0;
    b->trace_frames = 0;
    PersistResultInfo info = {};
    info.width = W;
    info.height = H;
    info.flags = p->cfg.flags;
    info.generation = p->generation;
    info.records = p->records;
    info.length = p->cfg.length > 0.0 ? p->cfg.length : 0.0;
    info.fade = fade;
    info.tag = L->xy_tag;
    persist_rows(p, &info.first_row, &info.end_row);
    std::memcpy(reinterpret_cast<uint8_t*>(b) + 152, &info, sizeof(info));
    results_publish(L->res, L->xy_slot, b);
    L->xy_last = newest;
    L->xy_due = false;
    L->xy_dirty = false;
}

static void queue_triggered_spectrum(Live* L, const ScopeTrace& trace) {"""),
    ("""        if (L->lockin_on && !L->raw_separate) lockin_piece(L, data, pc);""",
     """        if (L->lockin_on && !L->raw_separate) lockin_piece(L, data, pc);
        // the X-Y picture: every frame, the piece joined to the one before unless a break lies between them
        if (L->xy_on && persist_add_xy(&L->xy, data, ch, pc->first_index, pc->frames,
                                       static_cast<double>(pc->first_index + pc->frames) / L->fs, !pc->after_break))
            L->xy_dirty = true;"""),
    ("""    if (L->spectrum_on && L->welch_ready && L->spectrum_triggered && L->trig_spec_pending) {""",
     """    if (L->xy_on && (L->xy_due || (L->xy_dirty && newest >= L->xy_last + L->xy_every))) {
        // the scope persistence's schedule (above): the next picture due one interval after this one was due
        const bool on_schedule = !L->xy_due && newest < L->xy_last + 2 * L->xy_every;
        const uint64_t due_at = L->xy_last + L->xy_every;
        publish_xy_persist(L, newest);
        if (on_schedule) L->xy_last = due_at;
        ++published;
    }
    if (L->spectrum_on && L->welch_ready && L->spectrum_triggered && L->trig_spec_pending) {"""),
])

patch("engine/apps/engine_main.cpp", [
    ("""    case CMD_PERSIST_SET: return "PERSIST_SET";""",
     """    case CMD_PERSIST_SET: return "PERSIST_SET";
    case CMD_XY_PERSIST_SET: return "XY_PERSIST_SET";"""),
    ("""    double persist_rate = 10.0, persist_tag = 0.0;""",
     """    double persist_rate = 10.0, persist_tag = 0.0;
    // The X-Y picture as the last XY_PERSIST_SET left it, set again after a reopen of the input (Section 33.5).
    PersistConfig xy_keep = {};
    double xy_rate = 10.0, xy_tag = 0.0;"""),
    ("""        if (!live_savg_init(&live, kScopeAvgSlot))  // the scope's triggered average (Section 52)""",
     """        if (!live_xy_persist_init(&live, kXyPersistSlot))  // the X-Y picture (Section 33.5)
            std::printf("X-Y picture could not be set up\\n");
        else if ((xy_keep.flags & PERSIST_ON) && !live_set_xy_persist(&live, &xy_keep, xy_rate, xy_tag))
            std::printf("X-Y picture could not be set again (its channels may be gone)\\n");
        if (!live_savg_init(&live, kScopeAvgSlot))  // the scope's triggered average (Section 52)"""),
    ("""                persist_keep = c;
                persist_rate = rate;
                persist_tag = r->args[4];
                r->results[0] = static_cast<double>(live.persist.generation);
                reply(r, 0, (c.flags & PERSIST_ON) ? "persistence set" : "persistence off");
                break;
            }""",
     """                persist_keep = c;
                persist_rate = rate;
                persist_tag = r->args[4];
                r->results[0] = static_cast<double>(live.persist.generation);
                reply(r, 0, (c.flags & PERSIST_ON) ? "persistence set" : "persistence off");
                break;
            }
            case CMD_XY_PERSIST_SET: {
                if (!live_ready) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                PersistConfig c = {};
                c.width = static_cast<uint32_t>(r->iargs[0]);
                c.height = static_cast<uint32_t>(r->iargs[1]);
                c.flags = (static_cast<uint32_t>(r->iargs[2]) & PERSIST_ON) ? (PERSIST_ON | PERSIST_XY) : 0u;
                c.length = r->args[0];
                const double rate = r->args[1] > 0.0 ? r->args[1] : 10.0;
                const int64_t pair = r->iargs[3];
                c.x_channel = static_cast<uint32_t>(pair & 255);
                c.y_channel = static_cast<uint32_t>((pair >> 8) & 255);
                c.x_min = static_cast<float>(r->args[2]);
                c.x_max = static_cast<float>(r->args[3]);
                c.y_min[0] = static_cast<float>(r->args[5]);
                c.y_max[0] = static_cast<float>(r->args[6]);
                if (c.flags & PERSIST_ON) {
                    if (c.width < kPersistMinSize || c.width > kPersistMaxWidth || c.width % 4 != 0 ||
                        c.height < kPersistMinSize || c.height > kPersistMaxHeight) {
                        DETAIL("requested: %u x %u pixels; allowed: width %u to %u in steps of 4, height %u to %u",
                               c.width, c.height, kPersistMinSize, kPersistMaxWidth, kPersistMinSize,
                               kPersistMaxHeight);
                        fail(r, &status, 3, "X-Y picture size out of range");
                        break;
                    }
                    if (!std::isfinite(c.length)) {
                        fail(r, &status, 3, "X-Y picture length not a number");
                        break;
                    }
                    if (!(rate >= 0.5 && rate <= 100.0)) {
                        DETAIL("requested: %g pictures per second; allowed: 0.5 to 100", rate);
                        fail(r, &status, 3, "X-Y picture rate out of range");
                        break;
                    }
                    if (pair < 0 || c.x_channel >= live.channels || c.y_channel >= live.channels) {
                        DETAIL("requested: channels %u and %u; the stream has %u", c.x_channel + 1, c.y_channel + 1,
                               live.channels);
                        fail(r, &status, 3, "X-Y picture channel not in the stream");
                        break;
                    }
                    if (!(r->args[2] < r->args[3] && std::isfinite(r->args[2]) && std::isfinite(r->args[3]) &&
                          r->args[5] < r->args[6] && std::isfinite(r->args[5]) && std::isfinite(r->args[6]))) {
                        DETAIL("requested: X %g to %g, Y %g to %g FS; each lower value must be below its upper",
                               r->args[2], r->args[3], r->args[5], r->args[6]);
                        fail(r, &status, 3, "X-Y picture range empty");
                        break;
                    }
                }
                if (!live_set_xy_persist(&live, &c, rate, r->args[4])) {
                    fail(r, &status, 3, "X-Y picture could not be set (memory or slot)");
                    break;
                }
                xy_keep = c;
                xy_rate = rate;
                xy_tag = r->args[4];
                r->results[0] = static_cast<double>(live.xy.generation);
                reply(r, 0, (c.flags & PERSIST_ON) ? "X-Y picture set" : "X-Y picture off");
                break;
            }"""),
])
