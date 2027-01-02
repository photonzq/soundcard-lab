// Checks of the gateway's correlation part (correlation.cpp; framework_plan.md, Section 145; notes/framework/
// interfaces.md, Section 41):
//   - the defaults: no settings and no table until a page sends them, every channel of the streams active;
//   - the active channels: one device's list, a device whose USB instance number changed still matched, a list
//     refused, a whole table;
//   - the settings: merged over the defaults, the fields refused named, kept without an engine;
//   - with a stand-in for the engine's commands and a correlation slot: the entries whose channels are active staged
//     by code 24 and set by code 23 with the bits, count and arguments of the settings, the others counted waiting;
//     nothing sent again for the same setting; sent again when the active list or the streams change; code 25 when no
//     entry can run; codes 26 for Clear, Stop and Continue, refused while off; a refusal's reason;
//   - the engine's result read from the slot and passed on to a page that shows the view "correlation" (the remote
//     page stands in): the kind 12 message field by field, each row's automatic peak (a pair's parabola within the
//     search limit, artifacts beyond it left out; an autocorrelation's largest value past its first zero crossing);
//   - for presets: the settings as stored, a preset's settings merged, a preset's active list for the device open;
//   - the table kept on the host (framework_plan.md, Section 185.17), in a file of this check's own: nothing written
//     while keeping is off; on, each change written, the file taken at a start that holds no table, a file that is
//     not a table refused.
// Each check prints ok or FAIL, its name, the value, the reference, the error and the tolerance; at the end the number
// that failed. Exit code 1 if any failed.
#include <cmath>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <mutex>
#include <string>
#include <vector>

#include "correlation.h"
#include "defaults.h"
#include "gw.h"
#include "measure.h"
#include "modules.h"
#include "processing.h"  // segments_for_seconds
#include "remote.h"

#ifdef _WIN32
#include <process.h>
#define getpid_ _getpid
#else
#include <unistd.h>
#define getpid_ getpid
#endif

static int g_failed = 0, g_checks = 0;

static void report(bool ok, const std::string& name, const std::string& value, const std::string& ref, double err,
                   double tol) {
    ++g_checks;
    if (!ok) ++g_failed;
    std::printf("%s  %s: value %s, reference %s, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name.c_str(),
                value.c_str(), ref.c_str(), err, tol);
}
static void check_num(const std::string& name, double v, double ref, double tol) {
    double err = std::fabs(v - ref);
    if (std::isnan(err)) err = (std::isnan(v) && std::isnan(ref)) ? 0.0 : INFINITY;
    char a[64], b[64];
    std::snprintf(a, sizeof(a), "%.17g", v);
    std::snprintf(b, sizeof(b), "%.17g", ref);
    report(err <= tol, name, a, b, err, tol);
}
static void check_str(const std::string& name, const std::string& v, const std::string& ref) {
    report(v == ref, name, "\"" + v + "\"", "\"" + ref + "\"", v == ref ? 0 : 1, 0);
}

// ---- a stand-in for the engine's commands ---------------------------------------------------------------------------

struct Sent {
    uint32_t code;
    std::vector<double> args;
    std::vector<int64_t> iargs;
};
static std::mutex g_mu;
static std::vector<Sent> g_sent;
static bool g_refuse = false;

static void stand_in(uint32_t code, uint32_t, const std::vector<double>& args, const std::vector<int64_t>& iargs,
                     const char*, CmdResult* out) {
    {
        std::lock_guard<std::mutex> g(g_mu);
        g_sent.push_back(Sent{code, args, iargs});
    }
    std::memset(out, 0, sizeof(*out));
    out->status = CS_DONE;
    if (code == CMD_CORR_SET && g_refuse) {
        out->result_code = 3;
        std::snprintf(out->reply, sizeof(out->reply), "too many entries");
        return;
    }
    if (code == CMD_CORR_SET) {
        out->results[0] = 7;
        std::snprintf(out->reply, sizeof(out->reply), "correlation set");
    } else if (code == CMD_CORR_ENTRIES) {
        std::snprintf(out->reply, sizeof(out->reply), "entries staged");
    } else if (code == CMD_CORR_AVERAGE) {
        std::snprintf(out->reply, sizeof(out->reply), "average cleared");
    } else {
        std::snprintf(out->reply, sizeof(out->reply), "correlation off");
    }
}
static std::vector<Sent> take_sent() {
    std::lock_guard<std::mutex> g(g_mu);
    std::vector<Sent> s;
    s.swap(g_sent);
    return s;
}

static void handle(const char* kind, const std::string& json) {
    Msg m;
    if (!msg_parse(json.data(), json.size(), &m)) {
        report(false, "message parsed: " + json, "no", "yes", 1, 0);
        return;
    }
    m.page = 1;
    gw_lock();
    gw_handle(kind, &m);
    gw_unlock();
    msg_free(&m);
}

// ---- the state ------------------------------------------------------------------------------------------------------

static yyjson_doc* g_state = nullptr;
static yyjson_val* state_now() {
    if (g_state) yyjson_doc_free(g_state);
    gw_lock();
    const std::string text = gw_state_message();
    gw_unlock();
    g_state = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    return g_state ? yyjson_doc_get_root(g_state) : nullptr;
}
static std::string field_text(yyjson_val* root, const char* path) {
    yyjson_val* v = root ? yyjson_ptr_get(root, path) : nullptr;
    if (v == nullptr) return "(none)";
    size_t len = 0;
    char* t = yyjson_val_write(v, 0, &len);
    std::string s = t ? std::string(t, len) : "";
    std::free(t);
    return s;
}
static double field_num(yyjson_val* root, const char* path) {
    yyjson_val* v = root ? yyjson_ptr_get(root, path) : nullptr;
    if (v && yyjson_is_num(v)) return yyjson_get_num(v);
    if (v && yyjson_is_bool(v)) return yyjson_get_bool(v) ? 1.0 : 0.0;
    return NAN;
}
static std::string field_str(yyjson_val* root, const char* path) {
    yyjson_val* v = root ? yyjson_ptr_get(root, path) : nullptr;
    return v && yyjson_is_str(v) ? yyjson_get_str(v) : "";
}

// The streams: an input of `in_ch` channels and an output of 2, both running at `rate`.
static void set_streams(uint32_t in_ch, const char* in_name, uint32_t rate = 48000) {
    std::memset(&G->state, 0, sizeof(G->state));
    G->state.stream_count = 2;
    StreamStatus& in = G->state.streams[0];
    in.in_use = 1;
    in.direction = DIR_CAPTURE;
    in.sample_rate = rate;
    in.channels = in_ch;
    in.stream_state = ST_RUNNING;
    std::snprintf(in.device_name, sizeof(in.device_name), "%s", in_name);
    StreamStatus& out = G->state.streams[1];
    out.in_use = 1;
    out.direction = DIR_RENDER;
    out.sample_rate = rate;
    out.channels = 2;
    out.stream_state = ST_RUNNING;
    std::snprintf(out.device_name, sizeof(out.device_name), "Playback 1/2 (3- E2x2)");
    G->have_state = true;
}

// ---- the engine's result --------------------------------------------------------------------------------------------

static uint32_t u32_at(const std::string& s, size_t off) {
    uint32_t v = 0;
    if (off + 4 <= s.size()) std::memcpy(&v, s.data() + off, 4);
    return v;
}
static double f64_at(const std::string& s, size_t off) {
    double v = 0;
    if (off + 8 <= s.size()) std::memcpy(&v, s.data() + off, 8);
    return v;
}
static float f32_at(const std::string& s, size_t off) {
    float v = 0;
    if (off + 4 <= s.size()) std::memcpy(&v, s.data() + off, 4);
    return v;
}

// A result as the engine publishes it (results_layout.h, RES_CORRELATION): N = 64, circular (33 lags, lag 0 at 16);
// row 0 the autocorrelation of input 1, cos(2 pi lag / 10); row 1 the pair inputs 1 and 2, a parabola of height 0.6 at
// lag 5.3 with artifacts at the edges, beyond the search limit 0.7 x 16 = 11.2.
static void publish_corr(void* base) {
    const uint32_t nfft = 64, lags = 33, center = 16, rows = 2;
    ResultBuffer* b = results_begin(base, 0);
    b->kind = RES_CORRELATION;
    b->channels = 1;
    b->points = rows * (lags + 1);
    b->flags = RESF_HELD;
    b->x0 = -16.0 / 48000.0;
    b->dx = 1.0 / 48000.0;
    b->sample_rate = 48000.0;
    b->nfft = nfft;
    b->hop = 32;
    b->window = 1;
    b->segments = 9;
    b->average = 1;
    b->average_count = 16;
    b->equivalent_segments = 8.5;
    b->first_index = 1000;
    b->end_index = 5000;
    float* v = results_values(b);
    for (uint32_t i = 0; i < lags; ++i) {
        const double lag = static_cast<double>(i) - center;
        v[i] = static_cast<float>(std::cos(2.0 * 3.14159265358979323846 * lag / 10.0));
        const double dk = lag - 5.3;
        v[lags + i] = static_cast<float>(std::max(0.6 - 0.01 * dk * dk, -0.2));
    }
    v[lags + 0] = 0.9f;
    v[lags + lags - 1] = -0.95f;
    uint32_t* desc = reinterpret_cast<uint32_t*>(v + rows * lags);
    desc[0] = corr_entry_bits(CorrEntry{0, 0, false, false});
    desc[1] = corr_entry_bits(CorrEntry{0, 1, false, false});
    CorrResultInfo info = {};
    info.generation = 7;
    info.rejected = 2;
    info.offset_frames = std::nan("");
    info.tag = 3.0;
    info.rows = rows;
    info.lags = lags;
    info.center = center;
    info.estimator = CORR_CIRCULAR;
    info.state = CORR_RUNNING;
    info.offset_source = CORR_OFFSET_NONE;
    info.max_entries = 1024;
    std::memcpy(reinterpret_cast<uint8_t*>(b) + 152, &info, sizeof(info));
    results_publish(base, 0, b);
}

int main() {
    json_store_init(&G->store);
    G->have_state = false;
    G->stream = nullptr;
    G->results = nullptr;
    G->devices = nullptr;
    G->running = true;
    correlation_init();

    std::printf("the defaults\n");
    yyjson_val* s = state_now();
    check_str("settings: null until a page sends them", field_text(s, "/correlation_settings"), "null");
    check_str("table: null until a page sends it", field_text(s, "/active_channels"), "null");
    check_str("no streams: no active inputs", field_text(s, "/active/inputs"), "[]");
    check_str("off", field_str(s, "/correlation/state"), "off");
    set_streams(4, "Analog 1/2 (3- E2x2)");
    s = state_now();
    check_str("streams, no table: every input active", field_text(s, "/active/inputs"), "[1,2,3,4]");
    check_str("... and every output", field_text(s, "/active/outputs"), "[1,2]");
    check_str("the input's device as a preset names it", field_str(s, "/active/input_device"), "Analog 1/2 (3- E2x2)");

    std::printf("the active channels\n");
    handle("active_channels", R"js({"type":"active_channels","direction":"input","device":"Analog 1/2 (3- E2x2)",)js"
                              R"("channels":[2,1,2]})");
    s = state_now();
    check_str("one device's list: the active inputs", field_text(s, "/active/inputs"), "[1,2]");
    check_str("the table, sorted, each once", field_text(s, "/active_channels"),
              R"js({"inputs":{"Analog 1/2 (3- E2x2)":[1,2]},"outputs":{}})js");
    set_streams(4, "Analog 1/2 (4- E2x2)");
    s = state_now();
    check_str("the device under another USB instance number still matched", field_text(s, "/active/inputs"), "[1,2]");
    handle("active_channels", R"({"type":"active_channels","direction":"input","device":"x","channels":[0]})");
    s = state_now();
    check_str("a channel 0 refused: the reply", field_str(s, "/correlation/message"),
              "active channels: direction input or output, a device and its channels from 1");
    check_str("  the table kept", field_text(s, "/active_channels"),
              R"js({"inputs":{"Analog 1/2 (3- E2x2)":[1,2]},"outputs":{}})js");
    handle("active_channels", R"js({"type":"active_channels","table":{"inputs":{"Analog 1/2 (3- E2x2)":[1,3]},)js"
                              R"js("outputs":{"Playback 1/2 (3- E2x2)":[2]}}})js");
    s = state_now();
    check_str("a whole table: the active inputs", field_text(s, "/active/inputs"), "[1,3]");
    check_str("  the active outputs", field_text(s, "/active/outputs"), "[2]");
    handle("active_channels", R"({"type":"active_channels","table":{"inputs":{"a":["x"]}}})");
    s = state_now();
    check_str("a table not valid refused: the reply", field_str(s, "/correlation/message"),
              "active channels: a table of lists of channels from 1 for each device");

    std::printf("the table kept on the host (framework_plan.md, Section 185.17)\n");
    {
        // a file of this check's own, never the data folder's
        const std::filesystem::path dir =
            std::filesystem::temp_directory_path() / ("scm_active_table_check_" + std::to_string(getpid_()));
        std::error_code ec;
        std::filesystem::remove_all(dir, ec);
        const std::filesystem::path file = dir / "settings" / "active_channels.json";
        correlation_set_table_file_for_check(file.string());
        auto file_text = [&]() -> std::string {  // the file's table as compact JSON, "(none)" without a file
            std::ifstream in(file, std::ios::binary);
            if (!in) return "(none)";
            const std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
            yyjson_doc* doc = yyjson_read(text.data(), text.size(), 0);
            if (doc == nullptr) return "(not JSON)";
            size_t len = 0;
            char* t = yyjson_write(doc, 0, &len);
            std::string out = t ? std::string(t, len) : "";
            std::free(t);
            yyjson_doc_free(doc);
            return out;
        };
        auto forget_table = [&]() {  // a gateway just started: no table
            yyjson_mut_obj_put(G->store.root, yyjson_mut_strcpy(G->store.doc, "active_channels"),
                               yyjson_mut_null(G->store.doc));
        };
        s = state_now();
        const std::string before = field_text(s, "/active_channels");  // put back at the end
        const std::string dev = R"js({"type":"active_channels","direction":"input","device":"Analog 1/2 (3- E2x2)",)js";
        handle("active_channels", dev + R"("channels":[1]})");
        check_num("keeping off, as in a check program: a change writes no file",
                  std::filesystem::exists(file) ? 1 : 0, 0, 0);
        s = state_now();
        const std::string held = field_text(s, "/active_channels");
        correlation_keep_table(true);
        s = state_now();
        check_str("keeping on without a file: the table held stays", field_text(s, "/active_channels"), held);
        handle("active_channels", dev + R"("channels":[2,4]})");
        s = state_now();
        const std::string kept = field_text(s, "/active_channels");
        check_str("a change written: the file holds the table", file_text(), kept);
        forget_table();
        s = state_now();
        check_str("  a gateway just started holds no table", field_text(s, "/active_channels"), "null");
        correlation_keep_table(true);
        s = state_now();
        check_str("  the kept file taken at its start", field_text(s, "/active_channels"), kept);
        check_str("  the device's list from it", field_text(s, "/active/inputs"), "[2,4]");
        {
            std::ofstream out(file, std::ios::binary | std::ios::trunc);
            out << R"({"inputs":{"a":["x"]}})";
        }
        forget_table();
        correlation_keep_table(true);
        s = state_now();
        check_str("a file that is no table refused: no table taken", field_text(s, "/active_channels"), "null");
        correlation_keep_table(false);
        correlation_set_table_file_for_check("");
        handle("active_channels", "{\"type\":\"active_channels\",\"table\":" + before + "}");  // the table as it was
        s = state_now();
        check_str("  the table put back for the checks that follow", field_text(s, "/active_channels"), before);
        std::filesystem::remove_all(dir, ec);
    }

    std::printf("the settings without an engine\n");
    gw_set_command_hook(stand_in);
    handle("correlation", R"({"type":"correlation","action":"settings","settings":{"entries":[)"
                          R"({"a":"in1","b":"in1"},{"a":"in1","b":"in3","invert":true},{"a":"in2","b":"in2"}]}})");
    s = state_now();
    check_num("no engine: nothing sent", static_cast<double>(take_sent().size()), 0, 0);
    check_num("the defaults kept: N", field_num(s, "/correlation_settings/nfft"), 8192, 0);
    check_str("  the estimator", field_str(s, "/correlation_settings/estimator"), "circular");
    check_str("  the average", field_str(s, "/correlation_settings/average"), "none");
    check_str("the entries kept as sent", field_text(s, "/correlation_settings/entries"),
              R"([{"a":"in1","b":"in1","invert":false,"phat":false},{"a":"in1","b":"in3","invert":true,"phat":false},)"
              R"({"a":"in2","b":"in2","invert":false,"phat":false}])");
    check_str("it says it waits for the engine", field_str(s, "/correlation/message"),
              "the correlation needs the engine; it starts when the engine is found");
    handle("correlation", R"({"type":"correlation","action":"settings","settings":{"nfft":3000,"estimator":"x",)"
                          R"("entries":[{"a":"ch1","b":"in1"}]}})");
    s = state_now();
    check_str("values refused: the reply names them", field_str(s, "/correlation/message"),
              "correlation: refused nfft, estimator, entries");
    check_num("  N kept", field_num(s, "/correlation_settings/nfft"), 8192, 0);
    check_str("  the entry not valid dropped", field_text(s, "/correlation_settings/entries"), "[]");

    std::printf("with the engine\n");
    const std::string name = "scm-chk-corr-results-" + std::to_string(getpid_());
    ResultSlotRequest req = {RES_CORRELATION, 0, 1, kCorrValues, "correlation"};
    const uint64_t bytes = results_layout_bytes(&req, 1);
    SharedMapping rm;
    char err[160];
    if (!shm_create(&rm, name.c_str(), bytes, err, sizeof(err)) || !results_init(rm.base, bytes, &req, 1, 1)) {
        report(false, "results mapping with a correlation slot", err, "created", 1, 0);
        return 1;
    }
    G->results = results_open(name.c_str());
    G->engine = std::shared_ptr<EngineLink>(new EngineLink(), [](EngineLink*) {});
    // inputs 1 and 3 active (the table above): in1 auto, in1-in3 inverted run; in2 auto waits
    handle("correlation", R"({"type":"correlation","action":"settings","settings":{"entries":[)"
                          R"({"a":"in1","b":"in1"},{"a":"in1","b":"in3","invert":true},{"a":"in2","b":"in2"}]}})");
    std::vector<Sent> sent = take_sent();
    check_num("two commands: code 24, then 23", static_cast<double>(sent.size()), 2, 0);
    if (sent.size() == 2) {
        check_num("code 24", sent[0].code, CMD_CORR_ENTRIES, 0);
        check_num("  the first entry's index", static_cast<double>(sent[0].iargs[0]), 0, 0);
        check_num("  entries in the record", static_cast<double>(sent[0].iargs[2]), 2, 0);
        check_num("  in1 auto's bits", sent[0].args[0], corr_entry_bits(CorrEntry{0, 0, false, false}), 0);
        check_num("  in1-in3 inverted's bits", sent[0].args[1], corr_entry_bits(CorrEntry{0, 2, true, false}), 0);
        check_num("code 23", sent[1].code, CMD_CORR_SET, 0);
        check_num("  N", static_cast<double>(sent[1].iargs[0]), 8192, 0);
        check_num("  entries", static_cast<double>(sent[1].iargs[1]), 2, 0);
        check_num("  the load number, code 24's", static_cast<double>(sent[1].iargs[2]),
                  static_cast<double>(sent[0].iargs[1]), 0);
        check_num("  bits: circular, latest record (3 << 1), no rejection, no offset, the records as they are",
                  static_cast<double>(sent[1].iargs[3]), 6, 0);
        check_num("  overlap", sent[1].args[0], 0.5, 0);
        check_num("  count: none for the latest record", sent[1].args[1], 0, 0);
        check_num("  the shortest time between results (s)", sent[1].args[3], 1.0 / 30.0, 1e-15);
    }
    s = state_now();
    check_num("entries running", field_num(s, "/correlation/entries_running"), 2, 0);
    check_num("entries waiting for their channels", field_num(s, "/correlation/entries_dropped"), 1, 0);
    check_str("the reply says one waits", field_str(s, "/correlation/message"),
              "correlation set; 1 entry waits for its channels");
    handle("correlation", R"({"type":"correlation","action":"settings","settings":{"entries":[)"
                          R"({"a":"in1","b":"in1"},{"a":"in1","b":"in3","invert":true},{"a":"in2","b":"in2"}]}})");
    check_num("the same setting again: nothing sent", static_cast<double>(take_sent().size()), 0, 0);
    handle("correlation", R"({"type":"correlation","action":"settings","settings":{"estimator":"linear",)"
                          R"("average":"exponential","length_by":"count","count":16,"offset":"delta",)"
                          R"("reject_overload":true}})");
    sent = take_sent();
    check_num("linear, exponential 16, clipped records left out, Delta: code 23's bits",
              static_cast<double>(sent.empty() ? -1 : sent.back().iargs[3]), 1 | 1 << 1 | 8 | 1 << 4, 0);
    check_num("  its count", sent.empty() ? -1 : sent.back().args[1], 16, 0);
    handle("correlation", R"({"type":"correlation","action":"settings","settings":{"remove_mean":true}})");
    sent = take_sent();
    check_num("each record's mean removed (Section 149.6): bit 6 added to code 23's bits",
              static_cast<double>(sent.empty() ? -1 : sent.back().iargs[3]), 1 | 1 << 1 | 8 | 1 << 4 | 64, 0);
    handle("correlation", R"({"type":"correlation","action":"settings","settings":{"remove_mean":false}})");
    sent = take_sent();
    check_num("  and the records as they are again",
              static_cast<double>(sent.empty() ? -1 : sent.back().iargs[3]), 1 | 1 << 1 | 8 | 1 << 4, 0);
    handle("correlation", R"({"type":"correlation","action":"settings","settings":{"length_by":"seconds",)"
                          R"("seconds":1.0}})");
    sent = take_sent();
    // 1 s of records of hop round(8192 x 0.5) = 4096 at 48 kHz: segments_for_seconds
    check_num("exponential over 1 s: the count in records", sent.empty() ? -1 : sent.back().args[1],
              static_cast<double>(segments_for_seconds(1.0, 48000.0, 8192, 4096)), 0);
    handle("active_channels", R"js({"type":"active_channels","direction":"input","device":"Analog 1/2 (3- E2x2)",)js"
                              R"("channels":[1,2,3]})");
    sent = take_sent();
    check_num("input 2 made active: sent again with three entries",
              static_cast<double>(sent.empty() ? -1 : sent.back().iargs[1]), 3, 0);
    set_streams(2, "Analog 1/2 (3- E2x2)");
    gw_lock();
    correlation_tick();
    gw_unlock();
    sent = take_sent();
    check_num("the input down to two channels: sent again without in1-in3",
              static_cast<double>(sent.empty() ? -1 : sent.back().iargs[1]), 2, 0);
    handle("correlation", R"({"type":"correlation","action":"clear"})");
    sent = take_sent();
    check_num("clear: code 26, 0",
              static_cast<double>(sent.empty() ? -1 : sent.back().code * 10 + sent.back().iargs[0]),
              CMD_CORR_AVERAGE * 10 + 0, 0);
    handle("correlation", R"({"type":"correlation","action":"stop"})");
    sent = take_sent();
    check_num("stop: 1", static_cast<double>(sent.empty() ? -1 : sent.back().iargs[0]), 1, 0);
    handle("correlation", R"({"type":"correlation","action":"continue"})");
    sent = take_sent();
    check_num("continue: 2", static_cast<double>(sent.empty() ? -1 : sent.back().iargs[0]), 2, 0);

    std::printf("the result to a page\n");
    const int page = remote_page();
    set_page_views(page, 1u << V_CORRELATION);
    publish_corr(rm.base);
    gw_lock();
    correlation_tick();
    gw_unlock();
    RemoteMessage msg;
    const bool got = remote_latest("correlation", 0, 0.0, &msg);
    report(got, "kind 12 sent to a page that shows the view", got ? "yes" : "no", "yes", got ? 0 : 1, 0);
    if (got) {
        const std::string& b = *msg.data;
        const size_t rows_at = 128, values_at = rows_at + 2 * 24;
        check_num("kind 12: bytes, 128 + 24 rows + 4 rows lags", static_cast<double>(b.size()), values_at + 4 * 66, 0);
        check_num("kind 12: kind", u32_at(b, 0), 12, 0);
        check_num("kind 12: rows", u32_at(b, 4), 2, 0);
        check_num("kind 12: lags", u32_at(b, 8), 33, 0);
        check_num("kind 12: flags, held", u32_at(b, 12), RESF_HELD, 0);
        check_num("kind 12: x0 (s)", f64_at(b, 16), -16.0 / 48000.0, 0);
        check_num("kind 12: dx (s)", f64_at(b, 24), 1.0 / 48000.0, 0);
        check_num("kind 12: the rate", f64_at(b, 32), 48000.0, 0);
        check_num("kind 12: the equivalent records", f64_at(b, 40), 8.5, 0);
        check_num("kind 12: no offset (NaN)", f64_at(b, 48), NAN, 0);
        check_num("kind 12: the tag", f64_at(b, 56), 3.0, 0);
        check_num("kind 12: the first index", f64_at(b, 64), 1000, 0);
        check_num("kind 12: the end index", f64_at(b, 72), 5000, 0);
        check_num("kind 12: lag 0's index", u32_at(b, 80), 16, 0);
        check_num("kind 12: N", u32_at(b, 84), 64, 0);
        check_num("kind 12: hop", u32_at(b, 88), 32, 0);
        check_num("kind 12: circular", u32_at(b, 92), 0, 0);
        check_num("kind 12: records", u32_at(b, 96), 9, 0);
        check_num("kind 12: exponential", u32_at(b, 100), 1, 0);
        check_num("kind 12: its count", u32_at(b, 104), 16, 0);
        check_num("kind 12: running", u32_at(b, 108), 1, 0);
        check_num("kind 12: offset none", u32_at(b, 112), 0, 0);
        check_num("kind 12: generation", u32_at(b, 116), 7, 0);
        check_num("kind 12: rejected", u32_at(b, 120), 2, 0);
        check_num("kind 12: the most entries", u32_at(b, 124), 1024, 0);
        check_num("row 1: in1 auto's bits", u32_at(b, rows_at), corr_entry_bits(CorrEntry{0, 0, false, false}), 0);
        check_num("row 1: a peak (1 = yes)", u32_at(b, rows_at + 4), 1, 0);
        check_num("row 1: the autocorrelation's peak past its first zero crossing, the period (frames)",
                  f64_at(b, rows_at + 8), 10.0, 1e-6);
        check_num("row 1: its height", f64_at(b, rows_at + 16), 1.0, 1e-6);
        check_num("row 2: the pair's peak, the parabola's, not an edge's (frames)", f64_at(b, rows_at + 24 + 8), 5.3,
                  1e-4);
        check_num("row 2: its height", f64_at(b, rows_at + 24 + 16), 0.6, 1e-5);
        check_num("values: row 1 at lag 0", f32_at(b, values_at + 4 * 16), 1.0, 1e-7);
        check_num("values: row 2 at lag -16, the artifact", f32_at(b, values_at + 4 * 33), 0.9, 1e-7);
    }
    const Result* latest = nullptr;
    gw_lock();
    const bool have = correlation_latest(&latest);
    gw_unlock();
    check_num("the newest result for the trace (1 = yes)", have ? 1 : 0, 1, 0);
    s = state_now();
    check_str("the state: running", field_str(s, "/correlation/state"), "running");
    check_num("the state: held", field_num(s, "/correlation/held"), 1, 0);

    std::printf("for presets\n");
    gw_lock();
    const std::string stored = json_text(G->store.doc, correlation_settings_value());
    gw_unlock();
    const bool has_estimator = stored.find("\"estimator\":\"linear\"") != std::string::npos;
    check_str("the settings as stored: the estimator in them", has_estimator ? "yes" : "no", "yes");
    {
        yyjson_doc* d = yyjson_read(R"({"nfft":4096,"overlap":2.0})", std::strlen(R"({"nfft":4096,"overlap":2.0})"), 0);
        std::vector<std::string> refused;
        gw_lock();
        correlation_load_settings(yyjson_doc_get_root(d), &refused);
        gw_unlock();
        yyjson_doc_free(d);
        s = state_now();
        check_num("a preset's N merged", field_num(s, "/correlation_settings/nfft"), 4096, 0);
        check_num("  its overlap above 31/32 refused", static_cast<double>(refused.size()), 1, 0);
        check_str("  named", refused.empty() ? "" : refused[0], "overlap");
    }
    {
        const char* text = R"({"remove_mean":true})";
        yyjson_doc* d = yyjson_read(text, std::strlen(text), 0);
        std::vector<std::string> refused;
        gw_lock();
        correlation_load_settings(yyjson_doc_get_root(d), &refused);
        const std::string kept = json_text(G->store.doc, correlation_settings_value());
        gw_unlock();
        yyjson_doc_free(d);
        check_str("a preset's remove_mean merged and stored (Section 149.6)",
                  kept.find("\"remove_mean\":true") != std::string::npos ? "yes" : "no", "yes");
        check_num("  nothing refused", static_cast<double>(refused.size()), 0, 0);
    }
    {
        yyjson_doc* d = yyjson_read("[2]", 3, 0);
        gw_lock();
        const bool ok = correlation_load_active(true, yyjson_doc_get_root(d));
        gw_unlock();
        yyjson_doc_free(d);
        s = state_now();
        check_num("a preset's active list taken (1 = yes)", ok ? 1 : 0, 1, 0);
        check_str("  the active inputs", field_text(s, "/active/inputs"), "[2]");
    }
    take_sent();
    handle("correlation", R"({"type":"correlation","action":"settings","settings":{"entries":[]}})");
    sent = take_sent();
    check_num("no entry: code 25", sent.empty() ? -1 : sent.back().code, CMD_CORR_OFF, 0);
    handle("correlation", R"({"type":"correlation","action":"clear"})");
    s = state_now();
    check_str("clear while off: refused", field_str(s, "/correlation/message"),
              "the correlation is off: no entry runs");
    g_refuse = true;
    handle("correlation",
           R"({"type":"correlation","action":"settings","settings":{"entries":[{"a":"in2","b":"in2"}]}})");
    s = state_now();
    check_str("refused by the engine: the reason", field_str(s, "/correlation/message"), "refused: too many entries");
    check_str("  level", field_str(s, "/correlation/level"), "error");
    g_refuse = false;
    handle("correlation", R"({"type":"correlation","action":"jump"})");
    s = state_now();
    check_str("an action it does not know", field_str(s, "/correlation/message"),
              "correlation: action must be settings, clear, stop or continue");

    if (G->results) results_close(G->results);
    G->results = nullptr;
    shm_close(&rm);
    gw_set_command_hook(nullptr);
    G->engine.reset();
    if (g_state) yyjson_doc_free(g_state);
    std::printf("%d of %d checks failed\n", g_failed, g_checks);
    return g_failed ? 1 : 0;
}
