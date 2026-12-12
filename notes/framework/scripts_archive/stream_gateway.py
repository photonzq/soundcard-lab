"""Wire file playback (SRC_STREAM, plan Section 48.2) into the gateway's generator part.

Edits gateway/src/generator.h and gateway/src/generator.cpp in place: the row kind "stream" and its fields, the
groups of rows that play together (one player and one engine source per group, led by its first row), starting,
stopping, muting and live routing, the page's "stream" transport message, the status in the source rows, the poll
that notices the end, the data folder's listing with each WAV file's layout, and the upload of a file for playback
to a temporary file. Each replaced text must occur once; the script stops at the first that does not.

Run from the repository's root: python stream_gateway.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")


def edit(rel, pairs):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        if s.count(a) != 1:
            raise SystemExit(f"{rel}: expected one occurrence of:\n{a}")
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8")


edit("gateway/src/generator.h", [
    ("""    std::vector<float> table_samples;
    ArbDecoded table_raw;
};""", """    std::vector<float> table_samples;
    ArbDecoded table_raw;
    // File playback (kind "stream", SRK_STREAM = 14; plan Section 48.2, interfaces.md Section 12.1): the row plays one
    // channel of a file. Rows that play together form a group led by one of them (stream_with: the leading row's slot,
    // -1 for a row that leads); the group plays as one engine source, its rows' channels starting in the same frame
    // and sharing the pause, the seek and the loop, each row on its own outputs with its own gain.
    std::string stream_file;       // the data folder's file name, or "upload:<n>" for a file the page sent
    std::string stream_label;      // the file's name as the page shows it
    std::string stream_channel;    // "1", "2", ... or "mix"
    int64_t stream_with;           // the slot of the row it plays with, -1: it leads
    std::string stream_rate_mode;  // "resample", "native" or "refuse" (the leading row's counts)
    bool stream_loop;              // the leading row's counts
};"""),
])

G = "gateway/src/generator.cpp"
edit(G, [
    ("""#include "server.h"
""", """#include "playback.h"
#include "server.h"
#include "stream_play.h"
"""),
    ("""static const char* const kSourceKindNames[] = {"white", "pink", "wave", "dc", "sweep", "periodic", "multitone", "mls",
                                               "pass", "control", "table"};
static const uint32_t kSourceKindCodes[] = {SRK_WHITE_NOISE,    SRK_PINK_NOISE, SRK_WAVE, SRK_DC,      SRK_SWEEP,
                                            SRK_PERIODIC_NOISE, SRK_MULTITONE,  SRK_MLS,  SRK_PASS,    SRK_CONTROL,
                                            SRK_TABLE};
static const int kSourceKindCount = 11;""",
     """static const char* const kSourceKindNames[] = {"white", "pink", "wave", "dc", "sweep", "periodic", "multitone", "mls",
                                               "pass", "control", "table", "stream"};
static const uint32_t kSourceKindCodes[] = {SRK_WHITE_NOISE,    SRK_PINK_NOISE, SRK_WAVE, SRK_DC,      SRK_SWEEP,
                                            SRK_PERIODIC_NOISE, SRK_MULTITONE,  SRK_MLS,  SRK_PASS,    SRK_CONTROL,
                                            SRK_TABLE,          SRK_STREAM};
static const int kSourceKindCount = 12;"""),
    ("""static GenSource g_sources[kGenSourceSlots];
""", """static GenSource g_sources[kGenSourceSlots];
// File playback (plan Section 48.2): the player of each group of rows that play together, by its leading row's slot,
// with the rows it was started with and their files and channels (a change of these restarts it where it is).
struct StreamRun {
    StreamPlayerPtr player;
    std::vector<int> rows;
    std::vector<std::string> sig;
};
static StreamRun g_runs[kGenSourceSlots];
// Files the page sent for playback, kept in the system's temporary folder until the gateway stops: "upload:<n>".
struct StreamUpload {
    std::string path, label;
};
static std::vector<std::pair<std::string, StreamUpload>> g_uploads;
static int g_upload_seq = 0;
"""),
    ("""    s->table_note = dstr(o, "table_note", "");""", """    s->table_note = dstr(o, "table_note", "");
    s->stream_file = dstr(o, "stream_file", "");
    s->stream_label = dstr(o, "stream_label", "");
    s->stream_channel = dstr(o, "stream_channel", "1");
    s->stream_with = dint(o, "stream_with", -1);
    s->stream_rate_mode = dstr(o, "stream_rate_mode", "resample");
    s->stream_loop = dbool(o, "stream_loop", false);"""),
    ("""    } else if (kind == "table") {
        i2 = s.table_load_id;
    }""", """    } else if (kind == "table") {
        i2 = s.table_load_id;
    }
    if (kind == "stream") {  // args[1] an overall gain of 1 (each row's gain is in the ring's header); iargs[2] the ring
        double ramp = s.ramp_ms / 1000.0;
        if (ramp <= 0.0) ramp = -1.0;
        out.args = {0.0, 1.0, 0.0, 0.0, 0.0, ramp, 0.0, 0.0};
        out.iargs = {code, s.channels, s.table_load_id, 0};
        return out;
    }"""),
])

# the groups, starting, stopping and the transport, before the sources' page message
edit(G, [
    ("""// ---- sources (gateway.py, _source) ---------------------------------------------------------------------------------------
""", """// ---- file playback (plan Section 48.2) --------------------------------------------------------------------------------

// The leading row of the group row k belongs to (k itself for a row that leads or plays alone).
static int stream_lead(int k) {
    const GenSource& s = g_sources[k];
    const int64_t w = s.stream_with;
    if (s.kind != "stream" || w < 0 || w >= kGenInputSlot0 || w == k) return k;
    const GenSource& l = g_sources[w];
    return l.kind == "stream" && l.stream_with < 0 ? static_cast<int>(w) : k;
}

// The rows of the group led by `lead`, in the ring's channel order: the leading row, then the rows that play with it.
static std::vector<int> stream_group(int lead) {
    std::vector<int> g = {lead};
    for (int k = 0; k < kGenInputSlot0; ++k)
        if (k != lead && g_sources[k].kind == "stream" && stream_lead(k) == lead) g.push_back(k);
    return g;
}

static std::vector<std::string> stream_sig(const std::vector<int>& rows) {
    std::vector<std::string> sig;
    for (int r : rows) sig.push_back(std::to_string(r) + "|" + g_sources[r].stream_file + "|" + g_sources[r].stream_channel);
    return sig;
}

// The file a row names, resolved: a data-folder file (no folder in its name) or an upload. Empty with a reason if not.
static std::string stream_resolve(const std::string& file, std::string* label, std::string* why) {
    if (file.rfind("upload:", 0) == 0) {
        for (const auto& u : g_uploads)
            if (u.first == file && path_is_file(u.second.path)) {
                *label = u.second.label;
                return u.second.path;
            }
        *why = "the uploaded file is no longer there; send it again";
        return "";
    }
    if (file.empty()) {
        *why = "no file chosen";
        return "";
    }
    if (file.find('/') != std::string::npos || file.find('\\\\') != std::string::npos || file == "." || file == "..") {
        *why = "a file of the data folder is named without a folder";
        return "";
    }
    const std::string path = path_join(record_folder(), file);
    if (!path_is_file(path)) {
        *why = file + " is not in the data folder";
        return "";
    }
    *label = file;
    return path;
}

static double row_gain(const GenSource& s) { return std::isfinite(s.gain_db) ? std::pow(10.0, s.gain_db / 20.0) : 1.0; }
static uint32_t row_mask(const GenSource& s) { return s.on ? gen_outputs_mask(s.channels) : 0u; }

// Every row's routing and gain to the group's player (the engine fades a change over one block).
static void stream_route(int lead) {
    StreamRun& run = g_runs[lead];
    if (!run.player) return;
    for (size_t c = 0; c < run.rows.size(); ++c) {
        const GenSource& s = g_sources[run.rows[c]];
        sp_set_channel(run.player.get(), static_cast<uint32_t>(c), row_gain(s), run.rows[c] == lead ? gen_outputs_mask(s.channels) : row_mask(s));
    }
}

static void stream_forget(int lead, const char* state) {
    StreamRun& run = g_runs[lead];
    if (run.player) sp_mark_stopped(run.player.get(), state);
    run = StreamRun{};
}

// Start the group led by `lead` at `start_s` seconds of its files: the player makes and fills the ring, the engine
// opens it (code 47) and plays it in the leading row's slot (code 40, SRK_STREAM). A group that already plays is
// replaced (the engine fades the old source out while the new one starts). Every row of the group is switched on.
static bool stream_start(int lead, double start_s, std::string* why) {
    const std::vector<int> rows = stream_group(lead);
    if (rows.size() > kPlaybackMaxChannels) {
        *why = "at most " + std::to_string(kPlaybackMaxChannels) + " rows play together";
        return false;
    }
    const StreamStatus* so = output_status();
    if (so == nullptr || so->sample_rate == 0) {
        *why = "no output stream";
        return false;
    }
    GenSource& l = g_sources[lead];
    StreamRequest req;
    req.out_rate = static_cast<double>(so->sample_rate);
    req.rate_mode = arb_rate_mode_parse(l.stream_rate_mode);
    req.loop = l.stream_loop;
    req.start_s = start_s;
    uint32_t all = 0;
    for (int r : rows) {
        GenSource& s = g_sources[r];
        StreamChannelRequest c;
        std::string err;
        c.path = stream_resolve(s.stream_file, &c.label, &err);
        if (c.path.empty()) {
            *why = (r == lead ? "" : "Source " + std::to_string(r + 1) + ": ") + err;
            return false;
        }
        if (!stream_channel_parse(s.stream_channel, &c.file_channel)) {
            *why = "the channel must be 1, 2, ... or mix";
            return false;
        }
        s.stream_label = c.label;
        c.gain = row_gain(s);
        c.mask = gen_outputs_mask(s.channels);
        all |= c.mask;
        req.channels.push_back(c);
    }
    std::string name;
    int64_t open_id = 0;
    StreamPlayerPtr player = sp_prepare(req, &name, &open_id, why);
    if (!player) return false;
    CmdResult ro = gw_cmd(CMD_STREAM_OPEN, static_cast<uint32_t>(lead), {}, {open_id}, name.c_str(), 5.0);
    if (!cmd_ok(&ro)) {
        *why = gw_said(ro);
        return false;
    }
    GenSource& lead_row = g_sources[lead];  // the lock was let go during the command: read the row again
    lead_row.table_load_id = open_id;
    GenCommandArgs a = gen_source_command(lead_row);
    a.iargs[1] = all;
    CmdResult r = gw_cmd_v(CMD_SOURCE_SET, static_cast<uint32_t>(lead), a.args, a.iargs, "", 2.0);
    output_command_sent();
    if (!cmd_ok(&r)) {
        *why = gw_said(r);
        return false;
    }
    sp_run(player.get());
    StreamRun& run = g_runs[lead];
    if (run.player) sp_mark_stopped(run.player.get(), "replaced");
    run.player = std::move(player);
    run.rows = rows;
    run.sig = stream_sig(rows);
    for (int k : rows) {
        GenSource& s = g_sources[k];
        s.on = true;
        s.applied_db = s.gain_db;
        s.info = NAN;
        s.message = k == lead ? std::string(r.reply) : "plays with Source " + std::to_string(lead + 1);
    }
    g_source_playing |= int64_t(1) << lead;
    G->state_dirty = true;
    return true;
}

static void stream_stop(int lead, const char* said) {
    if (g_runs[lead].player || g_sources[lead].on) {
        CmdResult r = gw_cmd(CMD_SOURCE_OFF, static_cast<uint32_t>(lead));
        output_command_sent();
        g_sources[lead].message = gw_said(r);
    }
    const std::vector<int> rows = g_runs[lead].player ? g_runs[lead].rows : stream_group(lead);
    stream_forget(lead, said);
    for (int k : rows) {
        g_sources[k].on = false;
        g_sources[k].applied_db = NAN;
        if (k != lead) g_sources[k].message = "";
    }
    g_source_playing &= ~(int64_t(1) << lead);
    G->state_dirty = true;
}

// A file playback row's page message, after its settings were read: on, off, or a change while its group plays
// (routing and gain live; another file, channel or group restarts the group where it is).
static void stream_row_message(int k, bool on_true, bool on_false) {
    GenSource& s = g_sources[k];
    const int lead = stream_lead(k);
    StreamRun& run = g_runs[lead];
    const bool playing = run.player != nullptr && g_sources[lead].on;
    if (on_false) {
        if (k == lead) {
            stream_stop(lead, "stopped");
        } else {
            s.on = false;
            s.message = "muted";
            stream_route(lead);
        }
        G->state_dirty = true;
        return;
    }
    if (on_true && !playing) {
        std::string why;
        if (!stream_start(lead, 0.0, &why)) s.message = "refused: " + why;
        return;
    }
    if (!playing) return;  // the settings are kept for its start
    if (on_true) s.on = true;
    if (stream_sig(stream_group(lead)) != run.sig) {  // other files, channels or rows: again from where it is
        const double at = sp_status(run.player.get()).position_s;
        std::string why;
        if (!stream_start(lead, at, &why)) s.message = "refused: " + why;
        return;
    }
    stream_route(lead);
    s.message = k == lead ? "settings applied" : (s.on ? "plays with Source " + std::to_string(lead + 1) : "muted");
    G->state_dirty = true;
}

// Page message {type: "stream", slot, action: "pause" | "play" | "seek" | "loop", position_s, loop}: the transport
// of the group the row belongs to (interfaces.md, Section 12.1); the answer is the leading row's message.
static void stream_message(const Msg* m) {
    int64_t slot = 0;
    if (!msg_int(m, "slot", "stream", &slot)) return;
    if (slot < 0 || slot >= kGenInputSlot0 || g_sources[slot].kind != "stream") return;
    const int lead = stream_lead(static_cast<int>(slot));
    GenSource& l = g_sources[lead];
    StreamRun& run = g_runs[lead];
    const std::string action = mstr(m, "action", "");
    std::string why;
    if (action == "loop") {
        l.stream_loop = mbool(m, "loop", false);
        if (run.player) sp_set_loop(run.player.get(), l.stream_loop);
        l.message = l.stream_loop ? "loops" : "plays once";
    } else if (action == "play" && !run.player) {
        if (!stream_start(lead, mnum(m, "position_s", 0.0), &why)) l.message = "refused: " + why;
    } else if (!run.player) {
        l.message = "not playing";
    } else if (action == "pause" || action == "play") {
        sp_pause(run.player.get(), action == "pause");
        l.message = action == "pause" ? "paused" : "playing";
    } else if (action == "seek") {
        l.message = sp_seek(run.player.get(), mnum(m, "position_s", 0.0), &why) ? "seeking" : "refused: " + why;
    } else {
        gen_not_understood("stream", "ValueError", "no stream action " + action);
        return;
    }
    G->state_dirty = true;
}

// ---- sources (gateway.py, _source) ---------------------------------------------------------------------------------------
"""),
])

# the source message: the stream fields, and the kind's own handling
edit(G, [
    ("""    yyjson_val* tl = mget(m, "tones");
    if (tl != nullptr && yyjson_is_arr(tl)) {
        s.tones.clear();""", """    struct TextKey {
        const char* key;
        std::string* v;
    } texts[] = {{"stream_file", &s.stream_file}, {"stream_channel", &s.stream_channel},
                 {"stream_rate_mode", &s.stream_rate_mode}};
    for (const TextKey& tk : texts)
        if (mhas(m, tk.key)) *tk.v = mstr(m, tk.key, tk.v->c_str());
    if (mhas(m, "stream_with")) s.stream_with = trunc64(mnum(m, "stream_with", -1.0));
    if (mhas(m, "stream_loop")) s.stream_loop = mbool(m, "stream_loop", s.stream_loop);
    yyjson_val* tl = mget(m, "tones");
    if (tl != nullptr && yyjson_is_arr(tl)) {
        s.tones.clear();"""),
    ("""    if (burst) {
        if (period < 0 || (period > 0 && !(0 < on_s && on_s <= period))) {""", """    if (s.kind == "stream" && !burst) {
        yyjson_val* sv = mget(m, "on");
        stream_row_message(k, sv != nullptr && yyjson_is_bool(sv) && yyjson_get_bool(sv),
                           sv != nullptr && yyjson_is_bool(sv) && !yyjson_get_bool(sv));
        return;
    }
    if (s.kind != "stream" && g_runs[k].player) stream_forget(k, "replaced");  // the row became another kind
    if (burst && s.kind == "stream") {
        s.message = "bursts do not apply to file playback";
        return;
    }
    if (burst) {
        if (period < 0 || (period > 0 && !(0 < on_s && on_s <= period))) {"""),
])

# the dispatch, outputs off, the poll, losing the engine and stopping
edit(G, [
    ("""    } else if (std::strcmp(kind, "source") == 0) {
        gen_source_message(m);""", """    } else if (std::strcmp(kind, "source") == 0) {
        gen_source_message(m);
    } else if (std::strcmp(kind, "stream") == 0) {
        stream_message(m);"""),
    ("""    for (GenSource& s : g_sources) {
        s.on = false;
        s.applied_db = NAN;
        if (clear_messages) s.message = "";
    }
    g_source_playing = 0;
}""", """    for (GenSource& s : g_sources) {
        s.on = false;
        s.applied_db = NAN;
        if (clear_messages) s.message = "";
    }
    for (int k = 0; k < kGenSourceSlots; ++k) stream_forget(k, "stopped");  // the engine plays nothing any more
    g_source_playing = 0;
}"""),
    ("""            if (s.on && !(playing >> k & 1)) {
                s.on = false;  // a sweep played once has ended
                s.message = "ended";
            }
        }
        G->state_dirty = true;
    }
}""", """            if (s.on && !(playing >> k & 1)) {
                s.on = false;  // a sweep played once has ended
                s.message = "ended";
            }
        }
        G->state_dirty = true;
    }
    // file playback: a group whose source ended (the end of its files) is over; one that plays moves on in the rows
    for (int k = 0; k < kGenSourceSlots; ++k) {
        if (!g_runs[k].player) continue;
        if (!(playing >> k & 1) && !g_sources[k].on) {
            for (int row : g_runs[k].rows)
                if (row != k) {
                    g_sources[row].on = false;
                    g_sources[row].message = "ended";
                }
            stream_forget(k, "ended");
        }
        G->state_dirty = true;
    }
}"""),
    ("""    for (int k = 0; k < kGenSourceSlots; ++k)
        if (g_sources[k].on) gw_cmd(CMD_SOURCE_OFF, static_cast<uint32_t>(k));
}""", """    for (int k = 0; k < kGenSourceSlots; ++k)
        if (g_sources[k].on) gw_cmd(CMD_SOURCE_OFF, static_cast<uint32_t>(k));
    for (int k = 0; k < kGenSourceSlots; ++k) stream_forget(k, "stopped");
    for (const auto& u : g_uploads) path_unlink(u.second.path);  // the files the pages sent for playback
    g_uploads.clear();
}"""),
])

# the rows: the stream fields and the group's status
edit(G, [
    ("""        jset_bool(d, o, "table_resampled", s.table_resampled);
        jset_str(d, o, "table_note", s.table_note);""", """        jset_bool(d, o, "table_resampled", s.table_resampled);
        jset_str(d, o, "table_note", s.table_note);
    }
    if (s.kind == "stream") {
        const int k = static_cast<int>(&s - g_sources);
        jset_str(d, o, "stream_file", s.stream_file);
        jset_str(d, o, "stream_label", s.stream_label);
        jset_str(d, o, "stream_channel", s.stream_channel);
        jset_int(d, o, "stream_with", s.stream_with);
        jset_str(d, o, "stream_rate_mode", s.stream_rate_mode);
        jset_bool(d, o, "stream_loop", s.stream_loop);
        const int lead = k >= 0 && k < kGenSourceSlots ? stream_lead(k) : k;
        jset_int(d, o, "stream_lead", lead);
        const StreamRun* run = lead >= 0 && lead < kGenSourceSlots && g_runs[lead].player ? &g_runs[lead] : nullptr;
        if (run != nullptr) {
            const StreamStatusView v = sp_status(run->player.get());
            jset_str(d, o, "stream_state", v.state);
            jset_num(d, o, "stream_position_s", v.position_s);
            jset_num(d, o, "stream_duration_s", v.duration_s);
            jset_num(d, o, "stream_fill_s", v.fill_s);
            jset_int(d, o, "stream_underruns", static_cast<int64_t>(v.underruns));
            jset_int(d, o, "stream_starved_frames", static_cast<int64_t>(v.starved_frames));
            jset_bool(d, o, "stream_paused", v.paused);
            jset_str(d, o, "stream_error", v.error);
            const auto at = std::find(run->rows.begin(), run->rows.end(), k);
            const size_t c = static_cast<size_t>(at - run->rows.begin());
            if (at != run->rows.end() && c < v.file_of.size() && v.file_of[c] >= 0 &&
                static_cast<size_t>(v.file_of[c]) < v.files.size()) {
                const StreamFileView& f = v.files[static_cast<size_t>(v.file_of[c])];
                jset_str(d, o, "stream_format", f.format);
                jset_num(d, o, "stream_file_rate", f.rate);
                jset_int(d, o, "stream_file_channels", f.channels);
                jset_num(d, o, "stream_file_s", f.duration_s);
                jset_str(d, o, "stream_note", f.note);
            }
        } else {
            jset_str(d, o, "stream_state", "stopped");
        }"""),
])

# the data folder's listing: each WAV file's layout; the upload route
edit(G, [
    ("""        if (ext == ".wav" || ext == ".rf64") {
            list.push_back(Entry{fname, fname, "wav", fsz, 0.0, 0, mtime});""", """        if (ext == ".wav" || ext == ".rf64") {  // the layout from the headers (file playback shows the channels)
            StreamFileInfo info;
            const bool ok = stream_probe(fs_text(it->path()), &info);
            list.push_back(Entry{fname, fname, "wav", fsz, ok ? info.sample_rate : 0.0, ok ? info.channels : 0, mtime});
            if (ok) list.back().frames = info.frames;"""),
    ("""        uint64_t channels = 0;
        fs::file_time_type mtime{};
    };""", """        uint64_t channels = 0;
        fs::file_time_type mtime{};
        uint64_t frames = 0;
    };"""),
    ("""            list.push_back(Entry{fname, lbuf, "recording", raw_sz, rate, ch, mtime});""",
     """            list.push_back(Entry{fname, lbuf, "recording", raw_sz, rate, ch, mtime});
            list.back().frames = raw_sz / (4 * ch);"""),
    ("""        if (e.channels > 0)
            jset_int(d, o, "channels", static_cast<int64_t>(e.channels));
        else
            jset_null(d, o, "channels");""", """        if (e.channels > 0)
            jset_int(d, o, "channels", static_cast<int64_t>(e.channels));
        else
            jset_null(d, o, "channels");
        if (e.frames > 0 && e.rate > 0.0)
            jset_num(d, o, "duration_s", static_cast<double>(e.frames) / e.rate);
        else
            jset_null(d, o, "duration_s");"""),
    ("""int r_gen_table_preview(mg_connection* conn, void*) {""", """// POST /api/generator/stream_upload?name=<file name>: a WAV/RF64 file the page sends for file playback, written as it
// arrives to the system's temporary folder (never held whole in memory); the answer names it "upload:<n>" with its
// layout. The files are removed when the gateway stops.
int r_gen_stream_upload(mg_connection* conn, void*) {
    if (std::strcmp(mg_get_request_info(conn)->request_method, "POST") != 0) {
        http_not_found(conn);
        return 404;
    }
    std::string label = http_query(conn, "name");
    if (label.empty()) label = "upload.wav";
    const std::string ext = lower_ext(label);
    if (ext != ".wav" && ext != ".rf64") {
        send_json_error(conn, 400, "file playback takes WAV or RF64 files");
        return 400;
    }
    gw_lock();
    const int n = ++g_upload_seq;
    gw_unlock();
    namespace fs = std::filesystem;
    std::error_code ec;
    const fs::path tmp = fs::temp_directory_path(ec) /
                         ("scm-upload-" + std::to_string(own_process_id()) + "-" + std::to_string(n) + ext);
    const std::string path = fs_text(tmp);
#ifdef _WIN32
    std::FILE* f = _wfopen(tmp.c_str(), L"wb");
#else
    std::FILE* f = std::fopen(path.c_str(), "wb");
#endif
    if (ec || f == nullptr) {
        send_json_error(conn, 500, "could not write a temporary file");
        return 500;
    }
    std::vector<char> buf(1 << 16);
    bool ok = true;
    for (int got; (got = mg_read(conn, buf.data(), buf.size())) > 0;)
        if (std::fwrite(buf.data(), 1, static_cast<size_t>(got), f) != static_cast<size_t>(got)) {
            ok = false;
            break;
        }
    ok = std::fclose(f) == 0 && ok;
    StreamFileInfo info;
    if (!ok || !stream_probe(path, &info)) {
        path_unlink(path);
        send_json_error(conn, 400, ok ? info.error : "could not write the temporary file");
        return 400;
    }
    const std::string id = "upload:" + std::to_string(n);
    gw_lock();
    g_uploads.push_back({id, StreamUpload{path, label}});
    gw_unlock();
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_bool(d, o, "ok", true);
    jset_str(d, o, "file", id);
    jset_str(d, o, "label", label);
    jset_str(d, o, "format", info.format);
    jset_int(d, o, "channels", info.channels);
    jset_num(d, o, "rate", info.sample_rate);
    jset_num(d, o, "duration_s", static_cast<double>(info.frames) / info.sample_rate);
    send_json_reply(conn, 200, d, o);
    return 200;
}

int r_gen_table_preview(mg_connection* conn, void*) {"""),
    ("""    server_route("/api/generator/table/preview$", r_gen_table_preview);""",
     """    server_route("/api/generator/table/preview$", r_gen_table_preview);
    server_route("/api/generator/stream_upload$", r_gen_stream_upload);"""),
])
print("generator.h and generator.cpp edited")
