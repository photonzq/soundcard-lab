// The calibration service (calibration.h, modules.h): a port of CalibrationService in
// frontend/scm_client/calibrationweb.py (notes/framework/interfaces.md, Section 22).
#include "calibration.h"

#include <algorithm>
#include <cctype>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <ctime>
#include <filesystem>
#include <limits>
#include <map>
#include <string>
#include <vector>

#include "civetweb.h"
#include "csv_time.h"
#include "defaults.h"
#include "file_io.h"  // read_whole_file, write_whole_file
#include "file_time.h"
#include "fra.h"
#include "generator.h"
#include "gw.h"
#include "modules.h"
#include "record_files.h"  // fs_path, fs_text
#include "server.h"
#include "sweep_calc.h"
#include "sweeper.h"

namespace fs = std::filesystem;

namespace {

constexpr double kPi = 3.1415926535897932384626433832795;
const double kNaN = std::numeric_limits<double>::quiet_NaN();

struct CalOutputEntry {
    int channel = 0;
    double k_v_per_fs = kNaN;
    double v_dmm = kNaN;
    double a_fs = kNaN;
    bool has_date = false;
    std::string date;
    std::string extra;  // keys of the file this gateway does not know, as a JSON object ("" for none)
};

struct CalCurveData {
    std::string source = "csv";
    std::string file;
    std::vector<CalCurvePoint> points;
    std::string range_rule = "taper";
    double boost_limit_db = kNaN;
    double sensitivity_dbfs = kNaN;
    double sens_factor_db = kNaN;
    bool has_sens = true;  // the curve has the two sensitivity keys (Python's loopback curve has neither)
    bool has_sos = false;
    std::vector<Biquad> sos;
    double max_error_db = kNaN;
    double fs = kNaN;
    int mag_sections = -1;
    int ap_sections = 0;
    double max_phase_deg = kNaN;
    double rms_phase_deg = kNaN;
    double added_delay_samples = 0.0;
    std::string extra;
};

struct CalInputEntry {
    int channel = 0;
    double k_v_per_fs = kNaN;
    double v_dmm = kNaN;
    double x_rms_fs = kNaN;
    double fs_spl_db = kNaN;
    double l_cal_db = kNaN;
    double s_v_per_pa = kNaN;
    bool has_date = false;
    std::string date;
    bool has_curve = false;
    CalCurveData curve;
    std::string extra;
};

struct CalEqEntry {
    std::vector<Biquad> sos;
    double max_error_db = kNaN;
    double fs = 0.0;  // NaN when the file's curve had no rate (Python's None)
    int mag_sections = -1;
    int ap_sections = 0;
    double max_phase_deg = kNaN;
    double rms_phase_deg = kNaN;
    double added_delay_samples = 0.0;
};

// Python's `d.get("fs") or 0.0`
double fs_or0(double v) { return std::isfinite(v) ? v : 0.0; }

struct CalVolRec {
    bool present = false;
    double db = 0.0;
    bool mute = false;
};

struct CalDevRec {
    bool present = false;
    std::string id;
    std::string name;
    int64_t rate = 0;
};

struct CalReading {
    bool valid = false;
    int input = 0;
    double freq_hz = 0.0;
    double level_dbfs = 0.0;
    double x_rms_fs = 0.0;
    double f1_hz = 0.0;
    double thdn_db = kNaN;
    bool clipped = false;
    int averages = 1;  // the blocks of `seconds` each that the reading averages (plan Section 95)
    // The standard error of the amplitude mean relative to it, s / (sqrt(N) mean), s the blocks' sample deviation
    // (plan Section 95.10, Eq. 387, as decided in 95.11); NaN for one block, which has no spread.
    double std_error = kNaN;
    std::string at;
};

// The most blocks an averaged reading takes (plan Section 95). The reading takes the newest N blocks of 1 s at once
// from the engine's ring, which holds at least 10.9 s at the standard rates with the engine's default --ring-seconds
// 10 (the ring is a power of two of frames: 524 288 at 48 kHz, 2 097 152 at 192 kHz). A longer average would hardly
// help: the gain-stability record found the level's Allan deviation nearly flat from 1 to 10 s, a flicker floor of
// the gain of about 1.1 to 1.3 ppm that a longer average does not lower, and rising beyond 10 s as the gain wanders,
// by tens to hundreds of ppm over minutes to hours (gain_stability.md, Sections 4 and 7).
constexpr int kReadAveragesMax = 10;

struct CalFile {
    std::string name;
    std::string note;
    std::string created;
    double f_cal_hz = 1000.0;
    std::string instruments;
    bool comp_on = false;
    double comp_tol_db = 0.1;
    std::string comp_mode = "gain";
    double comp_phase_tol_deg = 1.0;
    std::string comp_phase_ref = "linear";
    int comp_phase_ref_ch = 0;
    CalVolRec vol_in, vol_out;
    CalDevRec dev_in, dev_out;
    std::vector<CalOutputEntry> outputs;
    std::vector<CalInputEntry> inputs;
    std::string extra;       // unknown top-level keys
    std::string comp_extra;  // unknown keys of the compensation record
};

// The members of a file's object whose keys are not in `known`, written as a JSON object; "" when there are none.
std::string unknown_keys(yyjson_val* obj, const char* const* known) {
    if (!obj || !yyjson_is_obj(obj)) return "";
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    size_t n = 0;
    yyjson_obj_iter it = yyjson_obj_iter_with(obj);
    yyjson_val* k;
    while ((k = yyjson_obj_iter_next(&it))) {
        const char* key = yyjson_get_str(k);
        bool is_known = false;
        for (const char* const* q = known; *q; ++q) {
            if (std::strcmp(*q, key) == 0) {
                is_known = true;
                break;
            }
        }
        if (is_known) continue;
        yyjson_mut_obj_add(o, yyjson_mut_strcpy(d, key), yyjson_val_mut_copy(d, yyjson_obj_iter_get_val(k)));
        ++n;
    }
    std::string out;
    if (n > 0) {
        yyjson_mut_doc_set_root(d, o);
        size_t len = 0;
        char* text = yyjson_mut_write(d, YYJSON_WRITE_ALLOW_INF_AND_NAN, &len);
        if (text) out.assign(text, len);
        std::free(text);
    }
    yyjson_mut_doc_free(d);
    return out;
}

// Appends the members kept by unknown_keys to an object being written, after its known keys.
void append_extra(yyjson_mut_doc* d, yyjson_mut_val* o, const std::string& extra) {
    if (extra.empty()) return;
    yyjson_doc* x = yyjson_read(extra.data(), extra.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    if (!x) return;
    yyjson_obj_iter it = yyjson_obj_iter_with(yyjson_doc_get_root(x));
    yyjson_val* k;
    while ((k = yyjson_obj_iter_next(&it))) {
        const char* key = yyjson_get_str(k);
        if (yyjson_mut_obj_get(o, key)) continue;
        yyjson_mut_obj_add(o, yyjson_mut_strcpy(d, key), yyjson_val_mut_copy(d, yyjson_obj_iter_get_val(k)));
    }
    yyjson_doc_free(x);
}

const char* const kTopKeys[] = {"format", "name", "note", "created", "f_cal_hz", "devices", "volume",
                                "instruments", "compensation", "outputs", "inputs", nullptr};
const char* const kCompKeys[] = {"on", "tolerance_db", "mode", "phase_tolerance_deg", "phase_ref", "phase_ref_channel",
                                 nullptr};
const char* const kOutKeys[] = {"channel", "k_v_per_fs", "v_dmm", "a_fs", "date", nullptr};
const char* const kInKeys[] = {"channel", "k_v_per_fs", "v_dmm", "x_rms_fs", "fs_spl_db", "l_cal_db",
                               "s_v_per_pa", "date", "curve", nullptr};
const char* const kCurveKeys[] = {"source", "file", "points", "range_rule", "boost_limit_db", "sensitivity_dbfs",
                                  "sens_factor_db", "sos", "max_error_db", "fs", "mag_sections", "ap_sections",
                                  "max_phase_deg", "rms_phase_deg", "added_delay_samples", nullptr};

CalFile g_cal;
// Whether the calibration in force holds changes that no file has (ui_audit.md, CAL-24): a factor, an offset, a curve,
// the compensation, an import or the calibration frequency set since the last New, Save or Load (or since the start,
// which loads the file in force); the Calibration page asks before New, Load or Remove throws such work away.
bool g_unsaved = false;
GwReply g_message;  // the last reply of any panel, tagged with its page (reply.h): the state's calibration.message
CalReading g_reading;

// The panels of the Calibration page that send requests, each with a reply of its own under it (interfaces.md,
// Sections 8.3 and 22.4; ui_audit CAL-7): the file (with the CSV imports), the outputs, the inputs, the sound pressure,
// the curves and the compensation. The state's calibration.messages.<panel> carries the text (tagged by the path
// calibration.messages.<panel>.text), its level (ok, warning or error), so that the page need not read the words, and
// the input or output it concerns.
enum CalPanel { CP_NONE = -1, CP_FILE, CP_OUTPUTS, CP_INPUTS, CP_SPL, CP_CURVES, CP_COMPENSATION, CP_COUNT };
const char* const kPanelKeys[CP_COUNT] = {"file", "outputs", "inputs", "spl", "curves", "compensation"};

struct CalPanelReply {
    GwReply text;
    const char* level = "ok";
    int channel = -1;  // the input or output the reply concerns, from 0; -1 for none
};
CalPanelReply g_panels[CP_COUNT];

// The panel whose request an action is; CP_NONE for an action the page does not send.
CalPanel panel_of(const std::string& action) {
    if (action == "tone" || action == "set_output") return CP_OUTPUTS;
    if (action == "read" || action == "set_input") return CP_INPUTS;
    if (action == "set_spl" || action == "set_sensitivity") return CP_SPL;
    if (action == "curve_from_fra" || action == "curve_csv" || action == "curve_settings" || action == "curve_preview")
        return CP_CURVES;
    if (action == "compensation") return CP_COMPENSATION;
    if (action == "file" || action == "import_csv") return CP_FILE;
    return CP_NONE;
}

// A panel's reply: tagged with the page whose request it answers, or with none when the gateway makes it on its own
// (own: an equaliser that could not be designed again at a new rate; interfaces.md, Section 8.3).
void panel_say(CalPanel p, const std::string& text, const char* level, int channel, bool own = false) {
    if (p == CP_NONE) return;
    CalPanelReply& r = g_panels[p];
    if (own) r.text.set(text, 0);
    else r.text = text;
    r.level = text.empty() ? "ok" : level;
    r.channel = text.empty() ? -1 : channel;
}

// What a request's reply says besides its text: the input or output it concerns (-1: none) and whether it was taken
// with a reservation (the level "warning").
struct CalAnswer {
    int channel = -1;
    bool warning = false;
};

// The input filters loaded again during the request being handled, and what went wrong in that reload: the reply of a
// curve's or a file's action adds it, as the compensation's does (the Filters page's reply stays as it was, CAL-15).
// Per thread, since an equaliser's fit releases the lock and another request may be handled meanwhile.
thread_local bool g_reloaded = false;
thread_local std::string g_reload_problems;
std::map<int, CalEqEntry> g_eq;
bool g_routes_registered = false;

std::string g_check_folder;
void (*g_send_hook)(int target, int page, const std::string& text) = nullptr;
const CalTestEnv* g_test_env = nullptr;
bool (*g_sweep_uses_tone0)() = nullptr;  // a check's stand-in for sweep_uses_tone0 (null: the sweeper's)

// ---- helpers --------------------------------------------------------------------------------------------------------

std::string now_datetime() {
    std::time_t t = std::time(nullptr);
    std::tm tm_val = {};
#ifdef _WIN32
    localtime_s(&tm_val, &t);
#else
    localtime_r(&t, &tm_val);
#endif
    char buf[32];
    std::strftime(buf, sizeof(buf), "%Y-%m-%d %H:%M:%S", &tm_val);
    return buf;
}

double wrap_deg(double d) {
    double r = std::fmod(d + 180.0, 360.0);
    if (r < 0.0) r += 360.0;
    return r - 180.0;
}

double round_places(double v, int decimals) {
    if (!std::isfinite(v)) return v;
    const double s = std::pow(10.0, decimals);
    return std::round(v * s) / s;
}

std::string fmt_g(double v, int prec = 6) {
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%.*g", prec, v);
    return buf;
}

std::string fmt_f(double v, int prec) {
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%.*f", prec, v);
    return buf;
}

// A relative standard error in ppm as the Read's reply gives it (plan Section 95.11): two significant digits, whole
// ppm from 99.5 up (where "%.2g" would turn to an exponent), and "less than 0.001" below 0.001 ppm. calibration.js,
// ppmText, writes the reading's title the same way.
std::string ppm_text(double u) {
    const double p = u * 1e6;
    if (p < 0.001) return "less than 0.001";
    if (p >= 99.5) return fmt_f(p, 0);
    return fmt_g(p, 2);
}

void emit_view(const std::string& text) {
    if (g_send_hook) g_send_hook(1, 0, text);
    if (view_wanted(V_CALIBRATION)) send_view(V_CALIBRATION, text, false);
}

void emit_page(int page, const std::string& text) {
    if (g_send_hook) g_send_hook(2, page, text);
    if (page > 0) send_page(page, text, false);
}

double current_fs() {
    if (g_test_env) return g_test_env->stream_present ? g_test_env->stream_rate : 0.0;
    return G->stream ? static_cast<double>(G->stream->rate) : 0.0;
}

uint32_t current_channels() {
    if (g_test_env) return g_test_env->stream_present ? g_test_env->stream_channels : 0u;
    return G->stream ? G->stream->channels : 0u;
}

fs::path cal_folder() {
    // the folder's text is UTF-8: fs_path takes it whatever the system's code page (framework_plan.md, Section
    // 147.5, fix E), where fs::path of the narrow text read it in the code page
    if (!g_check_folder.empty()) return fs_path(g_check_folder);
    return fs_path(record_folder()) / "calibration";
}

bool valid_cal_name(const std::string& name) {
    if (name.empty() || name.size() > 60) return false;
    if (name.front() == ' ' || name.front() == '.' || name.back() == ' ' || name.back() == '.') return false;
    for (char c : name) {
        const unsigned char uc = static_cast<unsigned char>(c);
        if (!(std::isalnum(uc) || c == ' ' || c == '.' || c == '_' || c == '-')) return false;
    }
    return true;
}

bool cal_file_path(const std::string& name, fs::path* out, std::string* err) {
    if (!valid_cal_name(name)) {
        if (err) *err = "a name of letters, digits, spaces, dots, dashes and underscores, up to 60 characters";
        return false;
    }
    *out = cal_folder() / (name + ".json");
    return true;
}

CalFile make_new_file(const std::string& name = "", double f_cal_hz = 1000.0) {
    CalFile f;
    f.name = name;
    f.created = now_datetime();
    f.f_cal_hz = f_cal_hz;
    f.comp_on = false;
    f.comp_tol_db = 0.1;
    return f;
}

CalOutputEntry* find_output(int ch) {
    for (auto& e : g_cal.outputs)
        if (e.channel == ch) return &e;
    return nullptr;
}

CalInputEntry* find_input(int ch, CalFile& file = g_cal) {
    for (auto& e : file.inputs)
        if (e.channel == ch) return &e;
    return nullptr;
}

CalOutputEntry& ensure_output(int ch) {
    if (CalOutputEntry* p = find_output(ch)) return *p;
    CalOutputEntry e;
    e.channel = ch;
    g_cal.outputs.push_back(e);
    std::sort(g_cal.outputs.begin(), g_cal.outputs.end(),
              [](const CalOutputEntry& a, const CalOutputEntry& b) { return a.channel < b.channel; });
    return *find_output(ch);
}

CalInputEntry& ensure_input(int ch, CalFile& file = g_cal) {
    if (CalInputEntry* p = find_input(ch, file)) return *p;
    CalInputEntry e;
    e.channel = ch;
    file.inputs.push_back(e);
    std::sort(file.inputs.begin(), file.inputs.end(),
              [](const CalInputEntry& a, const CalInputEntry& b) { return a.channel < b.channel; });
    return *find_input(ch, file);
}

// Parse JSON float (strict, matching Python float()).
bool parse_json_num(yyjson_val* v, double* out) {
    if (!v || yyjson_is_null(v)) return false;
    if (yyjson_is_num(v)) {
        const double x = yyjson_get_num(v);
        if (!std::isfinite(x)) return false;
        *out = x;
        return true;
    }
    if (yyjson_is_str(v)) {
        const char* s = yyjson_get_str(v);
        char* end = nullptr;
        const double x = std::strtod(s, &end);
        if (end == s || !std::isfinite(x)) return false;
        while (*end == ' ' || *end == '\t') ++end;
        if (*end != '\0') return false;
        *out = x;
        return true;
    }
    return false;
}

bool parse_json_int(yyjson_val* v, int* out) {
    if (!v || yyjson_is_null(v)) return false;
    if (yyjson_is_sint(v)) {
        *out = static_cast<int>(yyjson_get_sint(v));
        return true;
    }
    if (yyjson_is_uint(v)) {
        *out = static_cast<int>(yyjson_get_uint(v));
        return true;
    }
    if (yyjson_is_real(v)) {
        const double x = yyjson_get_real(v);
        if (!std::isfinite(x)) return false;
        *out = static_cast<int>(x);
        return true;
    }
    if (yyjson_is_str(v)) {
        const char* s = yyjson_get_str(v);
        char* end = nullptr;
        const long long x = std::strtoll(s, &end, 10);
        if (end == s || *end != '\0') return false;
        *out = static_cast<int>(x);
        return true;
    }
    return false;
}

// ---- volume & device snapshots --------------------------------------------------------------------------------------

void read_live_slots(CalVolRec* vin, CalVolRec* vout, CalDevRec* din, CalDevRec* dout) {
    *vin = {};
    *vout = {};
    *din = {};
    *dout = {};
    if (g_test_env && g_test_env->use_slots) {
        if (g_test_env->input_slot.present) {
            if (g_test_env->input_slot.volume_known) {
                vin->present = true;
                vin->db = round_places(g_test_env->input_slot.volume_db, 3);
                vin->mute = g_test_env->input_slot.volume_mute;
            }
            din->present = true;
            din->id = g_test_env->input_slot.device_id;
            din->name = g_test_env->input_slot.device_name;
            din->rate = g_test_env->input_slot.sample_rate;
        }
        if (g_test_env->output_slot.present) {
            if (g_test_env->output_slot.volume_known) {
                vout->present = true;
                vout->db = round_places(g_test_env->output_slot.volume_db, 3);
                vout->mute = g_test_env->output_slot.volume_mute;
            }
            dout->present = true;
            dout->id = g_test_env->output_slot.device_id;
            dout->name = g_test_env->output_slot.device_name;
            dout->rate = g_test_env->output_slot.sample_rate;
        }
        return;
    }
    if (!G->have_state) return;
    auto fill = [](int slot_idx, CalVolRec* v, CalDevRec* d) {
        if (slot_idx < 0) return;
        const StreamStatus* ss = gw_slot(slot_idx);
        if (!ss) return;
        if (ss->volume_known) {
            v->present = true;
            v->db = round_places(static_cast<double>(ss->volume_db), 3);
            v->mute = ss->volume_mute != 0;
        }
        d->present = true;
        d->id = field_text(ss->device_id, sizeof(ss->device_id));
        d->name = field_text(ss->device_name, sizeof(ss->device_name));
        d->rate = static_cast<int64_t>(ss->sample_rate);
    };
    fill(gw_input_slot(), vin, din);
    fill(gw_output_slot(), vout, dout);
}

std::string stamp_measurement() {
    read_live_slots(&g_cal.vol_in, &g_cal.vol_out, &g_cal.dev_in, &g_cal.dev_out);
    return now_datetime();
}

// ---- JSON serialization of CalFile ----------------------------------------------------------------------------------

yyjson_mut_val* vol_rec_json(yyjson_mut_doc* d, const CalVolRec& vin, const CalVolRec& vout) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    auto add = [&](const char* k, const CalVolRec& v) {
        if (!v.present) return;
        yyjson_mut_val* vo = yyjson_mut_obj(d);
        jset_num(d, vo, "db", v.db);
        jset_bool(d, vo, "mute", v.mute);
        jset_val(d, o, k, vo);
    };
    add("input", vin);
    add("output", vout);
    return o;
}

yyjson_mut_val* dev_rec_json(yyjson_mut_doc* d, const CalDevRec& din, const CalDevRec& dout) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    auto add = [&](const char* k, const CalDevRec& dv) {
        if (!dv.present) return;
        yyjson_mut_val* dev = yyjson_mut_obj(d);
        jset_str(d, dev, "id", dv.id);
        jset_str(d, dev, "name", dv.name);
        jset_int(d, dev, "rate", dv.rate);
        jset_val(d, o, k, dev);
    };
    add("input", din);
    add("output", dout);
    return o;
}

std::string serialize_cal_file(const CalFile& f) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "format", kCalFormat);
    jset_str(d, o, "name", f.name);
    jset_str(d, o, "note", f.note);
    jset_str(d, o, "created", f.created);
    jset_num(d, o, "f_cal_hz", f.f_cal_hz);
    jset_val(d, o, "devices", dev_rec_json(d, f.dev_in, f.dev_out));
    jset_val(d, o, "volume", vol_rec_json(d, f.vol_in, f.vol_out));
    jset_str(d, o, "instruments", f.instruments);

    yyjson_mut_val* comp = yyjson_mut_obj(d);
    jset_bool(d, comp, "on", f.comp_on);
    jset_num(d, comp, "tolerance_db", f.comp_tol_db);
    jset_str(d, comp, "mode", f.comp_mode);
    jset_num(d, comp, "phase_tolerance_deg", f.comp_phase_tol_deg);
    jset_str(d, comp, "phase_ref", f.comp_phase_ref);
    jset_int(d, comp, "phase_ref_channel", f.comp_phase_ref_ch);
    append_extra(d, comp, f.comp_extra);
    jset_val(d, o, "compensation", comp);

    yyjson_mut_val* outs = yyjson_mut_arr(d);
    for (const auto& e : f.outputs) {
        yyjson_mut_val* eo = yyjson_mut_obj(d);
        jset_int(d, eo, "channel", e.channel);
        jset_num_or_null(d, eo, "k_v_per_fs", e.k_v_per_fs);
        jset_num_or_null(d, eo, "v_dmm", e.v_dmm);
        jset_num_or_null(d, eo, "a_fs", e.a_fs);
        if (e.has_date) jset_str(d, eo, "date", e.date);
        else jset_null(d, eo, "date");
        append_extra(d, eo, e.extra);
        yyjson_mut_arr_append(outs, eo);
    }
    jset_val(d, o, "outputs", outs);

    yyjson_mut_val* ins = yyjson_mut_arr(d);
    for (const auto& e : f.inputs) {
        yyjson_mut_val* ei = yyjson_mut_obj(d);
        jset_int(d, ei, "channel", e.channel);
        jset_num_or_null(d, ei, "k_v_per_fs", e.k_v_per_fs);
        jset_num_or_null(d, ei, "v_dmm", e.v_dmm);
        jset_num_or_null(d, ei, "x_rms_fs", e.x_rms_fs);
        jset_num_or_null(d, ei, "fs_spl_db", e.fs_spl_db);
        jset_num_or_null(d, ei, "l_cal_db", e.l_cal_db);
        jset_num_or_null(d, ei, "s_v_per_pa", e.s_v_per_pa);
        if (e.has_date) jset_str(d, ei, "date", e.date);
        else jset_null(d, ei, "date");
        if (!e.has_curve) {
            jset_null(d, ei, "curve");
        } else {
            yyjson_mut_val* co = yyjson_mut_obj(d);
            jset_str(d, co, "source", e.curve.source);
            jset_str(d, co, "file", e.curve.file);
            yyjson_mut_val* jpts = yyjson_mut_arr(d);
            for (const auto& pt : e.curve.points) {
                yyjson_mut_val* jp = yyjson_mut_arr(d);
                yyjson_mut_arr_append(jp, yyjson_mut_real(d, pt.freq_hz));
                yyjson_mut_arr_append(jp, yyjson_mut_real(d, pt.gain_db));
                if (pt.has_phase) yyjson_mut_arr_append(jp, yyjson_mut_real(d, pt.phase_deg));
                yyjson_mut_arr_append(jpts, jp);
            }
            jset_val(d, co, "points", jpts);
            jset_str(d, co, "range_rule", e.curve.range_rule);
            jset_num_or_null(d, co, "boost_limit_db", e.curve.boost_limit_db);
            if (e.curve.has_sens) {
                jset_num_or_null(d, co, "sensitivity_dbfs", e.curve.sensitivity_dbfs);
                jset_num_or_null(d, co, "sens_factor_db", e.curve.sens_factor_db);
            }
            if (e.curve.has_sos) {
                yyjson_mut_val* jsos = yyjson_mut_arr(d);
                for (const Biquad& bq : e.curve.sos) {
                    yyjson_mut_val* jr = yyjson_mut_arr(d);
                    for (int i = 0; i < 6; ++i) yyjson_mut_arr_append(jr, yyjson_mut_real(d, bq.c[i]));
                    yyjson_mut_arr_append(jsos, jr);
                }
                jset_val(d, co, "sos", jsos);
                jset_num_or_null(d, co, "max_error_db", e.curve.max_error_db);
                jset_num_or_null(d, co, "fs", e.curve.fs);
                if (e.curve.mag_sections >= 0) {
                    jset_int(d, co, "mag_sections", e.curve.mag_sections);
                    jset_int(d, co, "ap_sections", e.curve.ap_sections);
                }
                if (std::isfinite(e.curve.max_phase_deg)) jset_num(d, co, "max_phase_deg", e.curve.max_phase_deg);
                if (std::isfinite(e.curve.rms_phase_deg)) jset_num(d, co, "rms_phase_deg", e.curve.rms_phase_deg);
                if (e.curve.added_delay_samples != 0.0)
                    jset_num(d, co, "added_delay_samples", e.curve.added_delay_samples);
            }
            append_extra(d, co, e.curve.extra);
            jset_val(d, ei, "curve", co);
        }
        append_extra(d, ei, e.extra);
        yyjson_mut_arr_append(ins, ei);
    }
    jset_val(d, o, "inputs", ins);
    append_extra(d, o, f.extra);

    yyjson_mut_doc_set_root(d, o);
    size_t len = 0;
    char* text = yyjson_mut_write(d, YYJSON_WRITE_PRETTY_TWO_SPACES | YYJSON_WRITE_ALLOW_INF_AND_NAN |
                                         YYJSON_WRITE_ESCAPE_UNICODE, &len);
    std::string two = text ? std::string(text, len) : "{}";
    std::free(text);
    // Python's json.dumps(indent=1) indents by one space a level where yyjson indents by two: halve each line's
    // leading spaces (strings hold no raw newlines, so lines are the document's own)
    std::string out;
    size_t at = 0;
    while (at < two.size()) {
        size_t eol = two.find('\n', at);
        if (eol == std::string::npos) eol = two.size();
        size_t lead = 0;
        while (at + lead < eol && two[at + lead] == ' ') ++lead;
        out.append(lead / 2, ' ');
        out.append(two, at + lead, eol - at - lead);
        if (eol < two.size()) out += '\n';
        at = eol + 1;
    }
    yyjson_mut_doc_free(d);
    return out;
}

bool parse_cal_file_json(const std::string& text, CalFile* out, std::string* err) {
    // NaN and Infinity as Python's json.dumps writes them (an equaliser's max_error_db can be infinite)
    yyjson_doc* doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    if (!doc) {
        if (err) *err = "invalid JSON";
        return false;
    }
    yyjson_val* root = yyjson_doc_get_root(doc);
    yyjson_val* fmt = yyjson_is_obj(root) ? yyjson_obj_get(root, "format") : nullptr;
    if (!fmt || !yyjson_is_str(fmt) || std::strcmp(yyjson_get_str(fmt), kCalFormat) != 0) {
        yyjson_doc_free(doc);
        if (err) *err = "not a calibration file of this program";
        return false;
    }
    yyjson_val* jouts = yyjson_obj_get(root, "outputs");
    yyjson_val* jins = yyjson_obj_get(root, "inputs");
    if (!jouts || !yyjson_is_arr(jouts)) {
        yyjson_doc_free(doc);
        if (err) *err = "the file has no list of outputs";
        return false;
    }
    if (!jins || !yyjson_is_arr(jins)) {
        yyjson_doc_free(doc);
        if (err) *err = "the file has no list of inputs";
        return false;
    }

    auto opt_str = [](yyjson_val* o, const char* k, const char* def = "") -> std::string {
        yyjson_val* v = o ? yyjson_obj_get(o, k) : nullptr;
        return (v && yyjson_is_str(v)) ? yyjson_get_str(v) : def;
    };
    auto opt_num = [](yyjson_val* o, const char* k) -> double {
        yyjson_val* v = o ? yyjson_obj_get(o, k) : nullptr;
        return (v && yyjson_is_num(v)) ? yyjson_get_num(v) : kNaN;
    };

    CalFile f = make_new_file();
    f.name = opt_str(root, "name");
    f.note = opt_str(root, "note");
    f.created = opt_str(root, "created", f.created.c_str());
    const double fcal = opt_num(root, "f_cal_hz");
    f.f_cal_hz = std::isfinite(fcal) ? fcal : 1000.0;
    f.instruments = opt_str(root, "instruments");
    f.extra = unknown_keys(root, kTopKeys);

    if (yyjson_val* comp = yyjson_obj_get(root, "compensation"); comp && yyjson_is_obj(comp)) {
        yyjson_val* onv = yyjson_obj_get(comp, "on");
        f.comp_on = onv && yyjson_is_true(onv);
        const double tol = opt_num(comp, "tolerance_db");
        f.comp_tol_db = std::isfinite(tol) ? tol : 0.1;
        const std::string mode = opt_str(comp, "mode", "gain");
        f.comp_mode = (mode == "gain" || mode == "gain_phase" || mode == "phase") ? mode : "gain";
        const double ptol = opt_num(comp, "phase_tolerance_deg");
        f.comp_phase_tol_deg = (std::isfinite(ptol) && ptol >= 0.05 && ptol <= 45.0) ? ptol : 1.0;
        const std::string pref = opt_str(comp, "phase_ref", "linear");
        f.comp_phase_ref = (pref == "linear" || pref == "match" || pref == "linear_match") ? pref : "linear";
        yyjson_val* prch = yyjson_obj_get(comp, "phase_ref_channel");
        int rch = 0;
        f.comp_phase_ref_ch = (prch && parse_json_int(prch, &rch) && rch >= 0) ? rch : 0;
        f.comp_extra = unknown_keys(comp, kCompKeys);
    }
    if (yyjson_val* vol = yyjson_obj_get(root, "volume"); vol && yyjson_is_obj(vol)) {
        auto rvol = [&](const char* k, CalVolRec* vr) {
            yyjson_val* vo = yyjson_obj_get(vol, k);
            if (!vo || !yyjson_is_obj(vo)) return;
            vr->present = true;
            vr->db = opt_num(vo, "db");
            vr->mute = yyjson_is_true(yyjson_obj_get(vo, "mute"));
        };
        rvol("input", &f.vol_in);
        rvol("output", &f.vol_out);
    }
    if (yyjson_val* devs = yyjson_obj_get(root, "devices"); devs && yyjson_is_obj(devs)) {
        auto rdev = [&](const char* k, CalDevRec* dr) {
            yyjson_val* dv = yyjson_obj_get(devs, k);
            if (!dv || !yyjson_is_obj(dv)) return;
            dr->present = true;
            dr->id = opt_str(dv, "id");
            dr->name = opt_str(dv, "name");
            yyjson_val* rv = yyjson_obj_get(dv, "rate");
            dr->rate = (rv && yyjson_is_num(rv)) ? yyjson_get_int(rv) : 0;
        };
        rdev("input", &f.dev_in);
        rdev("output", &f.dev_out);
    }

    for (size_t i = 0; i < yyjson_arr_size(jouts); ++i) {
        yyjson_val* eo = yyjson_arr_get(jouts, i);
        if (!eo || !yyjson_is_obj(eo)) continue;
        CalOutputEntry e;
        e.channel = static_cast<int>(yyjson_get_int(yyjson_obj_get(eo, "channel")));
        e.k_v_per_fs = opt_num(eo, "k_v_per_fs");
        e.v_dmm = opt_num(eo, "v_dmm");
        e.a_fs = opt_num(eo, "a_fs");
        yyjson_val* dv = yyjson_obj_get(eo, "date");
        if (dv && yyjson_is_str(dv)) {
            e.has_date = true;
            e.date = yyjson_get_str(dv);
        }
        e.extra = unknown_keys(eo, kOutKeys);
        f.outputs.push_back(std::move(e));
    }

    for (size_t i = 0; i < yyjson_arr_size(jins); ++i) {
        yyjson_val* ei = yyjson_arr_get(jins, i);
        if (!ei || !yyjson_is_obj(ei)) continue;
        CalInputEntry e;
        e.channel = static_cast<int>(yyjson_get_int(yyjson_obj_get(ei, "channel")));
        e.k_v_per_fs = opt_num(ei, "k_v_per_fs");
        e.v_dmm = opt_num(ei, "v_dmm");
        e.x_rms_fs = opt_num(ei, "x_rms_fs");
        e.fs_spl_db = opt_num(ei, "fs_spl_db");
        e.l_cal_db = opt_num(ei, "l_cal_db");
        e.s_v_per_pa = opt_num(ei, "s_v_per_pa");
        yyjson_val* dv = yyjson_obj_get(ei, "date");
        if (dv && yyjson_is_str(dv)) {
            e.has_date = true;
            e.date = yyjson_get_str(dv);
        }
        if (yyjson_val* co = yyjson_obj_get(ei, "curve"); co && yyjson_is_obj(co)) {
            e.has_curve = true;
            e.curve.source = opt_str(co, "source", "csv");
            e.curve.file = opt_str(co, "file");
            e.curve.range_rule = opt_str(co, "range_rule", "taper");
            e.curve.boost_limit_db = opt_num(co, "boost_limit_db");
            e.curve.sensitivity_dbfs = opt_num(co, "sensitivity_dbfs");
            e.curve.sens_factor_db = opt_num(co, "sens_factor_db");
            e.curve.has_sens = yyjson_obj_get(co, "sensitivity_dbfs") || yyjson_obj_get(co, "sens_factor_db");
            e.curve.extra = unknown_keys(co, kCurveKeys);
            if (yyjson_val* jpts = yyjson_obj_get(co, "points"); jpts && yyjson_is_arr(jpts)) {
                for (size_t j = 0; j < yyjson_arr_size(jpts); ++j) {
                    yyjson_val* jp = yyjson_arr_get(jpts, j);
                    if (!jp || !yyjson_is_arr(jp) || yyjson_arr_size(jp) < 2) continue;
                    CalCurvePoint pt = {
                        yyjson_get_num(yyjson_arr_get(jp, 0)),
                        yyjson_get_num(yyjson_arr_get(jp, 1)),
                        yyjson_arr_size(jp) >= 3 ? yyjson_get_num(yyjson_arr_get(jp, 2)) : 0.0,
                        yyjson_arr_size(jp) >= 3,
                    };
                    e.curve.points.push_back(pt);
                }
            }
            if (yyjson_val* jsos = yyjson_obj_get(co, "sos"); jsos && yyjson_is_arr(jsos) &&
                (yyjson_arr_size(jsos) > 0 || (f.comp_mode == "phase" && yyjson_is_num(yyjson_obj_get(co, "max_phase_deg"))))) {
                e.curve.has_sos = true;
                for (size_t j = 0; j < yyjson_arr_size(jsos); ++j) {
                    yyjson_val* jr = yyjson_arr_get(jsos, j);
                    if (!jr || !yyjson_is_arr(jr) || yyjson_arr_size(jr) < 6) continue;
                    Biquad bq = {};
                    for (int k = 0; k < 6; ++k) bq.c[k] = yyjson_get_num(yyjson_arr_get(jr, k));
                    e.curve.sos.push_back(bq);
                }
                e.curve.max_error_db = opt_num(co, "max_error_db");
                e.curve.fs = opt_num(co, "fs");
                yyjson_val* jms = yyjson_obj_get(co, "mag_sections");
                int v_int = -1;
                if (jms && parse_json_int(jms, &v_int) && v_int >= 0) e.curve.mag_sections = v_int;
                yyjson_val* jas = yyjson_obj_get(co, "ap_sections");
                if (jas && parse_json_int(jas, &v_int) && v_int >= 0) e.curve.ap_sections = v_int;
                e.curve.max_phase_deg = opt_num(co, "max_phase_deg");
                e.curve.rms_phase_deg = opt_num(co, "rms_phase_deg");
                const double adel = opt_num(co, "added_delay_samples");
                if (std::isfinite(adel) && adel >= 0.0) e.curve.added_delay_samples = adel;
            }
        }
        e.extra = unknown_keys(ei, kInKeys);
        f.inputs.push_back(std::move(e));
    }

    yyjson_doc_free(doc);
    *out = std::move(f);
    return true;
}

bool read_file_text(const fs::path& p, std::string* out) { return read_whole_file(p, out); }

bool write_file_text(const fs::path& p, const std::string& text) {
    std::error_code ec;
    fs::create_directories(p.parent_path(), ec);
    return write_whole_file(p, text);
}

void restore_eq_from_cal() {
    g_eq.clear();
    for (const auto& e : g_cal.inputs) {
        if (e.has_curve && e.curve.has_sos) {
            CalEqEntry eq;
            eq.sos = e.curve.sos;
            eq.max_error_db = e.curve.max_error_db;
            eq.fs = e.curve.fs;  // NaN stays unset, as Python's None
            eq.mag_sections = e.curve.mag_sections;
            eq.ap_sections = e.curve.ap_sections;
            eq.max_phase_deg = e.curve.max_phase_deg;
            eq.rms_phase_deg = e.curve.rms_phase_deg;
            eq.added_delay_samples = e.curve.added_delay_samples;
            g_eq[e.channel] = std::move(eq);
        }
    }
}

// The calibration files' names, read from a cache while the folder's .json files keep their names, sizes and
// times: the state lists them on every send, and reading and parsing each file then cost a millisecond or so per
// file under the gateway's lock (performance_review.md). A file written, added, removed or renamed is read again.
std::vector<std::string> list_cal_files() {
    static std::mutex cache_mu;
    static std::string cache_key;
    static std::vector<std::string> cache_names;
    std::vector<std::string> out;
    std::error_code ec;
    const fs::path dir = cal_folder();
    if (!fs::exists(dir, ec)) return out;
    std::vector<fs::path> paths;
    std::string key = fs_text(dir);
    // names as UTF-8 (fs_text), and the walk with an error code: path::string() threw for a name outside the
    // system's code page, and the walk without one for a folder that fails while it is read (fix E)
    for (fs::directory_iterator it(dir, ec), end; !ec && it != end; it.increment(ec)) {
        const fs::directory_entry& ent = *it;
        std::string ext = fs_text(ent.path().extension());
        for (char& ch : ext) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
        if (ent.is_regular_file(ec) && ext == ".json") {
            paths.push_back(ent.path());
            std::error_code e2;
            key += "\n" + fs_text(ent.path().filename()) + "|" + std::to_string(ent.file_size(e2)) + "|" +
                   std::to_string(static_cast<long long>(ent.last_write_time(e2).time_since_epoch().count()));
        }
    }
    {
        std::lock_guard<std::mutex> lk(cache_mu);
        if (key == cache_key) return cache_names;
    }
    std::sort(paths.begin(), paths.end(), [](const fs::path& x, const fs::path& y) {
        std::string a = fs_text(x), b = fs_text(y);
        for (char& ch : a) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
        for (char& ch : b) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
        return a < b;
    });
    for (const auto& p : paths) {
        std::string txt;
        if (!read_file_text(p, &txt)) continue;
        yyjson_doc* doc = yyjson_read(txt.data(), txt.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
        if (!doc) continue;
        yyjson_val* root = yyjson_doc_get_root(doc);
        yyjson_val* fmt = yyjson_is_obj(root) ? yyjson_obj_get(root, "format") : nullptr;
        if (fmt && yyjson_is_str(fmt) && std::strcmp(yyjson_get_str(fmt), kCalFormat) == 0) {
            out.push_back(fs_text(p.stem()));
        }
        yyjson_doc_free(doc);
    }
    std::lock_guard<std::mutex> lk(cache_mu);
    cache_key = key;
    cache_names = out;
    return out;
}

void load_current_file() {
    std::string name;
    if (!read_file_text(cal_folder() / "current.txt", &name)) {
        g_cal = make_new_file();
        g_eq.clear();
        return;
    }
    auto blank = [](char ch) { return ch == '\r' || ch == '\n' || ch == ' ' || ch == '\t' || ch == '\f' || ch == '\v'; };
    while (!name.empty() && blank(name.back())) name.pop_back();
    size_t a = 0;
    while (a < name.size() && blank(name[a])) ++a;
    name = name.substr(a);
    fs::path p;
    std::string txt, err;
    CalFile loaded;
    if (cal_file_path(name, &p, &err) && read_file_text(p, &txt) && parse_cal_file_json(txt, &loaded, &err)) {
        g_cal = std::move(loaded);
        restore_eq_from_cal();
    } else {
        g_cal = make_new_file();
        g_eq.clear();
    }
}

bool save_cal_file(const std::string& name, std::string* err) {
    fs::path p;
    if (!cal_file_path(name, &p, err)) return false;
    g_cal.name = name;
    if (!write_file_text(p, serialize_cal_file(g_cal)) || !write_file_text(cal_folder() / "current.txt", name)) {
        if (err) *err = "could not write calibration file";
        return false;
    }
    return true;
}

// ---- equaliser design & reload --------------------------------------------------------------------------------------

std::vector<int> stale_eq_channels() {
    const double fs_now = current_fs();
    std::vector<int> out;
    for (const auto& e : g_cal.inputs) {
        if (!e.has_curve) continue;
        auto it = g_eq.find(e.channel);
        const double eq_fs = (it != g_eq.end()) ? fs_or0(it->second.fs) : 0.0;
        if (std::fabs(eq_fs - fs_now) > 0.5) out.push_back(e.channel);
    }
    return out;
}

// Every input channel's filter and equaliser loaded again, for a change of the calibration: the Filters page's reply
// (filter.message) stays as it was, since the request was not the Filters page's (ui_audit CAL-15); what went wrong is
// kept for this request's reply (g_reload_problems).
std::string reload_all_filters() {
    filter_clear_problems();
    filter_reload_all(true);
    const auto& probs = filter_problems();
    std::string pstr;
    for (size_t i = 0; i < probs.size(); ++i) {
        if (i) pstr += "; ";
        pstr += probs[i];
    }
    g_reloaded = true;
    g_reload_problems = pstr;
    if (!g_cal.comp_on) {
        return std::string("compensation off") + (pstr.empty() ? "" : ("; " + pstr));
    }
    std::string parts;
    for (const auto& kv : g_eq) {
        std::vector<FilterRow> rows;
        cal_eq_rows(kv.first, &rows);
        if (rows.empty() && !(kv.second.sos.empty() && std::isfinite(kv.second.max_phase_deg))) continue;
        if (!parts.empty()) parts += "; ";
        parts += "input " + std::to_string(kv.first + 1) + ", " + std::to_string(kv.second.sos.size()) +
                 " biquads, \xC2\xB1" + fmt_f(kv.second.max_error_db, 3) + " dB";
        if (std::isfinite(kv.second.max_phase_deg)) {
            parts += ", \xC2\xB1" + fmt_f(kv.second.max_phase_deg, 2) + " deg";
        }
    }
    if (parts.empty()) {
        bool any_curve = false;
        for (const auto& e : g_cal.inputs) any_curve = any_curve || e.has_curve;
        // With no input stream there is no rate to design at, so an input's equaliser follows when a stream opens.
        parts = !any_curve             ? "no curves"
                : current_fs() <= 0.0 ? "the equalisers are designed when an input stream opens"
                                      : "no equaliser in force";
    }
    return "compensation on: " + parts + (pstr.empty() ? "" : ("; " + pstr));
}

// The sections that the input's filter (Section 20) leaves for its equaliser at the sample rate fs.
int sections_left(int ch, double fs) {
    int used = 0;
    FilterCfg fcfg = {};
    if (filter_applied_cfg(ch, &fcfg)) {
        const FilterDesign fd = filter_design(fcfg, fs);
        used = static_cast<int>(fd.sos.size() + fd.par.size());
    }
    return kCalMaxSections - used;
}

// Preview and Apply fit the same private copy. The optimiser releases the gateway lock, so no part
// of a proposed calibration (including changes to the reference input) is live until the fit succeeds.
bool fit_channels(CalFile& file, const std::vector<int>& chs, int* failed_ch, std::string* err) {
    const double fs_now = current_fs();
    if (chs.empty()) return true;
    if (fs_now <= 0.0) {
        // No input stream, so no rate to design at. The inputs this change touches lose their stored designs, made
        // for the settings before it: kept, one made at the rate the next stream opens at would pass as current
        // (stale_eq_channels compares only the rate) and run, and be saved, under the new mode, tolerance or
        // reference. Without a design each is stale when a stream opens and cal_refresh_for_rate designs it then.
        for (int ch : chs) {
            CalInputEntry* e = find_input(ch, file);
            if (!e || !e->has_curve) continue;
            const CalCurveData blank;
            CalCurveData& c = e->curve;
            c.has_sos = false;
            c.sos.clear();
            c.max_error_db = blank.max_error_db;
            c.fs = blank.fs;
            c.mag_sections = blank.mag_sections;
            c.ap_sections = blank.ap_sections;
            c.max_phase_deg = blank.max_phase_deg;
            c.rms_phase_deg = blank.rms_phase_deg;
            c.added_delay_samples = blank.added_delay_samples;
        }
        return true;
    }
    const std::string& mode = file.comp_mode;
    const double ptol = file.comp_phase_tol_deg;
    const int ref_ch = file.comp_phase_ref_ch;
    const double f_cal = file.f_cal_hz;
    const double tol_db = file.comp_tol_db;
    const bool is_linear_match = file.comp_phase_ref == "linear_match";
    const bool match = mode != "gain" && file.comp_phase_ref == "match";
    const CalInputEntry* ref = find_input(ref_ch, file);
    const bool have_reference = match && ref && ref->has_curve &&
        !cal_curve_unwrapped_rad_at(ref->curve.points, {f_cal}).empty();
    if (match && chs.size() > 1 && !have_reference) {
        if (err) *err = "choose a reference input with a measured phase curve";
        return false;
    }
    if (chs.size() == 1 || mode == "gain" || (!is_linear_match && !match)) {
        for (int ch : chs) {
            CalInputEntry* e = find_input(ch, file);
            if (!e || !e->has_curve) continue;
            CalCurveData& curve = e->curve;
            const int left = sections_left(ch, fs_now);
            CalPhaseDesignOptions opts;
            opts.mode = mode;
            opts.phase_tol_deg = ptol;
            if (have_reference && ch == ref_ch) {
                // A lone reference already matches itself, including the phase of its gain EQ: no all-pass
                // section, no added delay (cal_design_equaliser_ex, ref_is_self).
                opts.phase_ref = "match";
                opts.ref_is_self = true;
            }
            CalEqualiserDesign des;
            std::string why;
            if (left < (mode == "phase" ? 0 : 2)) {
                why = "the input filter leaves no room for the equaliser";
            } else {
                gw_unlock();
                const bool ok = cal_design_equaliser_ex(curve.points, fs_now, f_cal, curve.range_rule,
                    curve.boost_limit_db, tol_db, left, 160, opts, &des, &why);
                gw_lock();
                if (ok) {
                    curve.has_sos = true;
                    curve.sos = std::move(des.sos);
                    curve.fs = fs_now;
                    curve.max_error_db = des.max_error_db;
                    curve.mag_sections = des.mag_sections;
                    curve.ap_sections = des.ap_sections;
                    curve.max_phase_deg = des.max_phase_deg;
                    curve.rms_phase_deg = des.rms_phase_deg;
                    curve.added_delay_samples = des.added_delay_samples;
                    continue;
                }
            }
            if (failed_ch) *failed_ch = ch;
            if (err) *err = "input " + std::to_string(ch + 1) + ": " + why;
            return false;
        }
        return true;
    }

    // Match only where the channels were both measured. A common linear delay can instead be
    // fitted over the union, using each channel's own in-band weights.
    double fp_lo = is_linear_match ? fs_now : 10.0;
    double fp_hi = is_linear_match ? 0.0 : 0.45 * fs_now;
    for (int ch : chs) {
        const auto* e = find_input(ch, file);
        if (!e || !e->has_curve || e->curve.points.size() < 2) continue;
        const auto& pts = e->curve.points;
        if (mode == "gain_phase" && cal_curve_unwrapped_rad_at(pts, {f_cal}).empty()) continue;
        fp_lo = is_linear_match ? std::min(fp_lo, pts.front().freq_hz) : std::max(fp_lo, pts.front().freq_hz);
        fp_hi = is_linear_match ? std::max(fp_hi, pts.back().freq_hz) : std::min(fp_hi, pts.back().freq_hz);
    }
    fp_lo = std::max(10.0, fp_lo);
    fp_hi = std::min(0.45 * fs_now, fp_hi);
    if (is_linear_match && fp_lo == fs_now && fp_hi == 0.0) {
        fp_lo = 10.0;
        fp_hi = 0.45 * fs_now;
    }
    if (!(fp_hi > fp_lo)) {
        if (err) *err = "the phase curves have no common frequency band within the fitting range";
        return false;
    }
    const std::vector<double> f = np_geomspace(fp_lo, fp_hi, 160);

    struct Snap {
        int ch;
        int left;
        std::vector<CalCurvePoint> pts;
        std::string rule;
        double blim;
    };
    std::vector<Snap> snaps;
    for (int ch : chs) {
        const CalInputEntry* e = find_input(ch, file);
        if (!e || !e->has_curve) continue;
        if (e->curve.points.size() < 2) {
            if (failed_ch) *failed_ch = ch;
            if (err) *err = "input " + std::to_string(ch + 1) + ": invalid curve or sample rate";
            return false;
        }
        const int left = sections_left(ch, fs_now);
        if (left < (mode == "phase" ? 0 : 2)) {
            if (failed_ch) *failed_ch = ch;
            if (err) *err = "input " + std::to_string(ch + 1) + ": the input filter leaves no room for the equaliser";
            return false;
        }
        snaps.push_back({ch, left, e->curve.points, e->curve.range_rule, e->curve.boost_limit_db});
    }
    if (snaps.empty()) {
        return true;
    }

    const bool do_mag = (mode == "gain_phase");

    struct ChWork {
        int ch = 0;
        int ap_budget = 0;
        CalEqualiserDesign mag;
        std::vector<double> phi_res;
        std::vector<double> weight;
        bool has_phase = false;
        std::vector<Biquad> ap_sos;
        std::vector<int> ap_kinds;
        double max_phase_deg = kNaN;
        double rms_phase_deg = kNaN;
        double delay_samples = 0.0;
    };
    std::vector<ChWork> works(snaps.size());
    int ref_idx = -1;
    std::string fail_msg;
    int fail_ch_local = -1;

    gw_unlock();
    for (size_t i = 0; i < snaps.size(); ++i) {
        works[i].ch = snaps[i].ch;
        if (snaps[i].ch == ref_ch) ref_idx = static_cast<int>(i);
        if (do_mag) {
            const int cap = (snaps[i].left >= 8) ? std::max(4, snaps[i].left - 4) : snaps[i].left;
            std::string derr;
            if (!cal_design_equaliser(snaps[i].pts, fs_now, f_cal, snaps[i].rule, snaps[i].blim, tol_db, cap, 160,
                                      &works[i].mag, &derr)) {
                fail_ch_local = snaps[i].ch;
                fail_msg = "input " + std::to_string(snaps[i].ch + 1) + ": " + derr;
                break;
            }
        } else {
            works[i].mag.f = f;
            works[i].mag.target_db = cal_target_db(snaps[i].pts, f, f_cal, snaps[i].rule, snaps[i].blim);
            works[i].mag.realised_db.assign(f.size(), 0.0);
            double me = 0.0;
            const double p_lo = snaps[i].pts.front().freq_hz, p_hi = snaps[i].pts.back().freq_hz;
            bool any_in = false;
            for (double fv : f)
                if (fv >= p_lo && fv <= p_hi) any_in = true;
            for (size_t k = 0; k < f.size(); ++k)
                if (!any_in || (f[k] >= p_lo && f[k] <= p_hi)) me = std::max(me, std::fabs(works[i].mag.target_db[k]));
            works[i].mag.max_error_db = me;
            works[i].mag.mag_sections = 0;
        }
        works[i].ap_budget = std::max(0, snaps[i].left - static_cast<int>(works[i].mag.sos.size()));
        const std::vector<double> phi_c = cal_curve_unwrapped_rad_at(snaps[i].pts, f);
        if (phi_c.empty()) {
            if (mode == "phase") {
                fail_ch_local = snaps[i].ch;
                fail_msg = "input " + std::to_string(snaps[i].ch + 1) + ": the calibration curve has no phase";
                break;
            }
            works[i].has_phase = false;
            continue;
        }
        works[i].has_phase = true;
        std::vector<std::complex<double>> hm(f.size(), {1.0, 0.0});
        if (!works[i].mag.sos.empty()) cal_response(works[i].mag.sos, f.data(), f.size(), fs_now, hm.data());
        std::vector<double> hm_arg(f.size());
        for (size_t k = 0; k < f.size(); ++k) hm_arg[k] = std::arg(hm[k]);
        hm_arg = np_unwrap(hm_arg);
        works[i].phi_res.resize(f.size());
        works[i].weight.resize(f.size());
        const double p_lo = snaps[i].pts.front().freq_hz, p_hi = snaps[i].pts.back().freq_hz;
        bool any_in = false;
        for (double fv : f)
            if (fv >= p_lo && fv <= p_hi) any_in = true;
        for (size_t k = 0; k < f.size(); ++k) {
            works[i].phi_res[k] = phi_c[k] + hm_arg[k];
            works[i].weight[k] = (!any_in || (f[k] >= p_lo && f[k] <= p_hi)) ? 1.0 : 0.0;
        }
    }

    if (fail_ch_local < 0 && is_linear_match) {
        // Match + linear phase: every channel fits the exact same causal linear-phase target (-d_common * w).
        const std::vector<double> phi_zero(f.size(), 0.0);
        double d_base = 0.0;
        int n_ph = 0;
        std::vector<double> ind_d(works.size(), 0.0);
        std::vector<double> ind_md(works.size(), 1e9), ind_rd(works.size(), 1e9);
        std::vector<std::vector<Biquad>> ind_ap(works.size());
        std::vector<std::vector<int>> ind_k(works.size());
        for (size_t i = 0; i < works.size(); ++i) {
            if (!works[i].has_phase) continue;
            ++n_ph;
            std::string derr;
            cal_design_allpass_phase(f, works[i].phi_res, phi_zero, works[i].weight, fs_now, ptol,
                                     works[i].ap_budget, std::numeric_limits<double>::quiet_NaN(),
                                     &ind_ap[i], &ind_k[i], &ind_d[i], &ind_md[i], &ind_rd[i], &derr);
            d_base = std::max(d_base, ind_d[i]);
        }
        if (n_ph > 0) {
            std::vector<double> cands;
            auto push_d = [&](double d) {
                for (double x : cands)
                    if (std::fabs(x - d) < 1e-4) return;
                cands.push_back(d);
            };
            push_d(d_base);
            const double ceil_b = std::ceil(d_base);
            push_d(ceil_b);
            push_d(d_base + 1.0);
            push_d(ceil_b + 1.0);
            push_d(d_base + 2.0);
            push_d(ceil_b + 2.0);
            push_d(ceil_b + 3.0);

            double best_worst = 1e9;
            std::vector<ChWork> best_works = works;
            for (double d_common : cands) {
                std::vector<ChWork> trial = works;
                double worst_deg = 0.0;
                for (size_t i = 0; i < trial.size(); ++i) {
                    if (!trial[i].has_phase) continue;
                    if (std::fabs(d_common - ind_d[i]) < 1e-4 && ind_md[i] <= ptol) {
                        trial[i].ap_sos = ind_ap[i];
                        trial[i].ap_kinds = ind_k[i];
                        trial[i].max_phase_deg = ind_md[i];
                        trial[i].rms_phase_deg = ind_rd[i];
                    } else {
                        std::string derr;
                        double d_out = 0.0;
                        cal_design_allpass_phase(f, trial[i].phi_res, phi_zero, trial[i].weight, fs_now, ptol,
                                                 trial[i].ap_budget, d_common, &trial[i].ap_sos, &trial[i].ap_kinds,
                                                 &d_out, &trial[i].max_phase_deg, &trial[i].rms_phase_deg, &derr);
                        if (std::fabs(d_common - ind_d[i]) < 1e-4 && ind_md[i] < trial[i].max_phase_deg) {
                            trial[i].ap_sos = ind_ap[i];
                            trial[i].ap_kinds = ind_k[i];
                            trial[i].max_phase_deg = ind_md[i];
                            trial[i].rms_phase_deg = ind_rd[i];
                        }
                    }
                    trial[i].delay_samples = d_common;
                    worst_deg = std::max(worst_deg, trial[i].max_phase_deg);
                }
                if (worst_deg < best_worst) {
                    best_worst = worst_deg;
                    best_works = std::move(trial);
                }
                if (worst_deg <= ptol) break;
            }
            works = std::move(best_works);
        }
    } else if (fail_ch_local < 0 && ref_idx >= 0 && works[ref_idx].has_phase) {
        // Estimate maximum slope across non-reference channels so common delay candidates cover causal alignment.
        double max_slope = 0.0;
        for (size_t i = 0; i < works.size(); ++i) {
            if (static_cast<int>(i) == ref_idx || !works[i].has_phase) continue;
            double sw = 0.0, sw2 = 0.0, sd = 0.0, swd = 0.0, wt = 0.0;
            for (size_t k = 0; k < f.size(); ++k) {
                if (works[i].weight[k] <= 0.0 || works[ref_idx].weight[k] <= 0.0) continue;
                const double wn = 2.0 * 3.14159265358979323846 * f[k] / fs_now;
                const double dk = works[ref_idx].phi_res[k] - works[i].phi_res[k];
                sw += wn;
                sw2 += wn * wn;
                sd += dk;
                swd += wn * dk;
                wt += 1.0;
            }
            const double det = wt * sw2 - sw * sw;
            if (det > 1e-18) max_slope = std::max(max_slope, (wt * swd - sw * sd) / det);
        }

        std::vector<double> cands;
        if (max_slope <= 0.1) cands.push_back(0.0);
        if (max_slope > 1e-4) cands.push_back(max_slope);
        const double ceil_s = std::floor(std::max(0.0, max_slope)) + 1.0;
        for (double extra : {0.0, 1.0, 2.0}) cands.push_back(ceil_s + extra);

        double best_worst = 1e9;
        std::vector<ChWork> best_works = works;
        for (double d_common : cands) {
            std::vector<ChWork> trial = works;
            ChWork& rw = trial[ref_idx];
            double worst_deg = 0.0;
            if (d_common == 0.0) {
                rw.max_phase_deg = 0.0;
                rw.rms_phase_deg = 0.0;
                rw.delay_samples = 0.0;
            } else if (std::fabs(d_common - 1.0) < 1e-9 && rw.ap_budget >= 1) {
                rw.ap_sos = {cal_biquad_allpass1(0.0)};
                rw.ap_kinds = {CAL_BQ_ALLPASS1};
                rw.max_phase_deg = 0.0;
                rw.rms_phase_deg = 0.0;
                rw.delay_samples = 1.0;
            } else if (std::fabs(d_common - 2.0) < 1e-9 && rw.ap_budget >= 1) {
                rw.ap_sos = {cal_biquad_allpass_pole(1000.0, 0.0, fs_now)};
                rw.ap_kinds = {CAL_BQ_ALLPASS};
                rw.max_phase_deg = 0.0;
                rw.rms_phase_deg = 0.0;
                rw.delay_samples = 2.0;
            } else {
                std::string derr;
                cal_design_allpass_phase(f, rw.phi_res, rw.phi_res, rw.weight, fs_now, ptol, rw.ap_budget, d_common,
                                         &rw.ap_sos, &rw.ap_kinds, &rw.delay_samples, &rw.max_phase_deg,
                                         &rw.rms_phase_deg, &derr);
            }
            worst_deg = std::max(worst_deg, rw.max_phase_deg);

            std::vector<std::complex<double>> hap_ref(f.size(), {1.0, 0.0});
            if (!rw.ap_sos.empty()) cal_response(rw.ap_sos, f.data(), f.size(), fs_now, hap_ref.data());
            std::vector<double> hap_arg(f.size());
            for (size_t k = 0; k < f.size(); ++k) hap_arg[k] = std::arg(hap_ref[k]);
            hap_arg = np_unwrap(hap_arg);
            std::vector<double> target_match(f.size());
            for (size_t k = 0; k < f.size(); ++k) target_match[k] = rw.phi_res[k] + hap_arg[k];

            for (size_t i = 0; i < trial.size(); ++i) {
                if (static_cast<int>(i) == ref_idx || !trial[i].has_phase) continue;
                std::string derr;
                double d_out = 0.0;
                cal_design_allpass_phase(f, trial[i].phi_res, target_match, trial[i].weight, fs_now, ptol,
                                         trial[i].ap_budget, 0.0, &trial[i].ap_sos, &trial[i].ap_kinds, &d_out,
                                         &trial[i].max_phase_deg, &trial[i].rms_phase_deg, &derr);
                trial[i].delay_samples = d_common;
                worst_deg = std::max(worst_deg, trial[i].max_phase_deg);
            }
            if (worst_deg < best_worst) {
                best_worst = worst_deg;
                best_works = std::move(trial);
            }
            if (worst_deg <= ptol) break;
        }
        // For 2-channel matching, check joint Schur all-pass pair optimization when common-delay ladder isn't under tol.
        if (best_worst > ptol) {
            int other_idx = -1;
            int n_phase = 0;
            for (size_t i = 0; i < works.size(); ++i) {
                if (!works[i].has_phase) continue;
                ++n_phase;
                if (static_cast<int>(i) != ref_idx) other_idx = static_cast<int>(i);
            }
            if (n_phase == 2 && other_idx >= 0) {
                std::vector<Biquad> ap_r, ap_o;
                std::vector<int> kr, ko;
                double md = 1e9, rd = 1e9;
                std::vector<double> pw(f.size(), 0.0);
                for (size_t k = 0; k < f.size(); ++k)
                    pw[k] = works[ref_idx].weight[k] * works[other_idx].weight[k];
                if (cal_design_matched_allpass_pair(f, works[ref_idx].phi_res, works[other_idx].phi_res, pw, fs_now,
                                                    ptol, works[ref_idx].ap_budget, works[other_idx].ap_budget,
                                                    &ap_r, &kr, &ap_o, &ko, &md, &rd, nullptr) &&
                    md < best_worst) {
                    // Estimate the actual causal group delay (samples) added to the reference channel by ap_r.
                    double d_pair = 0.0;
                    if (!ap_r.empty()) {
                        std::vector<std::complex<double>> hr(f.size(), {1.0, 0.0});
                        cal_response(ap_r, f.data(), f.size(), fs_now, hr.data());
                        std::vector<double> harg(f.size());
                        for (size_t k = 0; k < f.size(); ++k) harg[k] = std::arg(hr[k]);
                        harg = np_unwrap(harg);
                        double sw = 0.0, sw2 = 0.0, sd = 0.0, swd = 0.0, wt = 0.0;
                        for (size_t k = 0; k < f.size(); ++k) {
                            if (!(pw[k] > 0.0)) continue;
                            const double wn = 2.0 * 3.14159265358979323846 * f[k] / fs_now;
                            sw += wn;
                            sw2 += wn * wn;
                            sd += -harg[k];
                            swd += wn * (-harg[k]);
                            wt += 1.0;
                        }
                        const double det = wt * sw2 - sw * sw;
                        if (det > 1e-18) d_pair = std::max(0.0, (wt * swd - sw * sd) / det);
                    }
                    std::vector<ChWork> trial = works;
                    trial[ref_idx].ap_sos = std::move(ap_r);
                    trial[ref_idx].ap_kinds = std::move(kr);
                    trial[ref_idx].max_phase_deg = 0.0;
                    trial[ref_idx].rms_phase_deg = 0.0;
                    trial[ref_idx].delay_samples = d_pair;
                    trial[other_idx].ap_sos = std::move(ap_o);
                    trial[other_idx].ap_kinds = std::move(ko);
                    trial[other_idx].max_phase_deg = md;
                    trial[other_idx].rms_phase_deg = rd;
                    trial[other_idx].delay_samples = d_pair;
                    best_works = std::move(trial);
                }
            }
        }
        works = std::move(best_works);
    }
    gw_lock();

    if (fail_ch_local >= 0) {
        if (failed_ch) *failed_ch = fail_ch_local;
        if (err) *err = fail_msg;
        return false;
    }

    for (size_t i = 0; i < works.size(); ++i) {
        const ChWork& w = works[i];
        auto& curve = find_input(w.ch, file)->curve;
        curve.has_sos = true;
        curve.mag_sections = static_cast<int>(w.mag.sos.size());
        curve.ap_sections = static_cast<int>(w.ap_sos.size());
        curve.sos = w.mag.sos;
        curve.sos.insert(curve.sos.end(), w.ap_sos.begin(), w.ap_sos.end());
        curve.max_error_db = w.mag.max_error_db;
        curve.fs = fs_now;
        curve.max_phase_deg = w.max_phase_deg;
        curve.rms_phase_deg = w.rms_phase_deg;
        curve.added_delay_samples = w.delay_samples;
    }
    return true;
}

std::vector<int> design_inputs(const CalFile& file, int ch) {
    if (ch >= 0 && (file.comp_mode == "gain" || file.comp_phase_ref == "linear")) return {ch};
    std::vector<int> chs;
    for (const auto& e : file.inputs)
        if (e.has_curve) chs.push_back(e.channel);
    return chs;
}

bool apply_design(CalFile file, int ch, bool reload, int* failed_ch, std::string* err) {
    const double rate = current_fs();
    const std::string before = serialize_cal_file(g_cal);
    if (!fit_channels(file, design_inputs(file, ch), failed_ch, err)) return false;
    if (rate != current_fs() || before != serialize_cal_file(g_cal)) {
        *err = "the calibration or sample rate changed during the fit, please try again";
        return false;
    }
    g_cal = std::move(file);
    restore_eq_from_cal();
    if (reload) reload_all_filters();
    return true;
}

bool design_channel(int ch, bool reload, std::string* err) {
    return apply_design(g_cal, ch, reload, nullptr, err);
}

// ---- view message ---------------------------------------------------------------------------------------------------

// The view's frequency grid at the rate fs: 200 frequencies from 10 Hz to 0.45 fs, log-spaced.
std::vector<double> view_grid(double fs) { return np_geomspace(10.0, 0.45 * fs, 200); }

// One curve's traces on the grid f (interfaces.md, Section 22.4): the target; the equaliser's response and phase (sos
// null: none); the curve normalised to 0 dB at f_cal and its phase, within the curve's range; and the input as the
// compensation leaves it. A value that does not exist is null.
void put_traces(yyjson_mut_doc* d, yyjson_mut_val* item, const std::vector<CalCurvePoint>& pts,
                const std::vector<double>& f, double f_cal, const std::string& rule, double blim,
                const std::vector<Biquad>* sos, double fs) {
    const size_t n = f.size();
    const std::vector<double> t = cal_target_db(pts, f, f_cal, rule, blim);
    const std::vector<double> c = cal_curve_db_at(pts, f);
    const double c_cal = cal_curve_db_at(pts, {f_cal})[0];
    const std::vector<double> ph = cal_curve_deg_at(pts, f);  // empty: a point has no phase
    const double f_lo = pts.front().freq_hz * (1.0 - 1e-9), f_hi = pts.back().freq_hz * (1.0 + 1e-9);
    std::vector<std::complex<double>> h;
    if (sos) {
        h.resize(n);
        cal_response(*sos, f.data(), n, fs, h.data());
    }
    yyjson_mut_val* jf = yyjson_mut_arr(d);
    yyjson_mut_val* jt = yyjson_mut_arr(d);
    yyjson_mut_val* jr = yyjson_mut_arr(d);
    yyjson_mut_val* jrd = yyjson_mut_arr(d);
    yyjson_mut_val* jc = yyjson_mut_arr(d);
    yyjson_mut_val* jcd = yyjson_mut_arr(d);
    yyjson_mut_val* jk = yyjson_mut_arr(d);
    yyjson_mut_val* jkd = yyjson_mut_arr(d);
    auto put = [d](yyjson_mut_val* arr, bool have, double v, int places) {
        yyjson_mut_arr_append(arr, have && std::isfinite(v) ? yyjson_mut_real(d, round_places(v, places))
                                                           : yyjson_mut_null(d));
    };
    for (size_t i = 0; i < n; ++i) {
        const bool inside = f[i] >= f_lo && f[i] <= f_hi;
        const double r_db = sos ? 20.0 * std::log10(std::max(std::abs(h[i]), 1e-300)) : 0.0;
        const double r_deg = sos ? std::arg(h[i]) * 180.0 / 3.14159265358979323846 : 0.0;
        const double c_db = c[i] - c_cal;
        const bool has_ph = inside && !ph.empty();
        put(jf, true, f[i], 3);
        put(jt, true, t[i], 4);
        put(jr, sos != nullptr, r_db, 4);
        put(jrd, sos != nullptr, r_deg, 2);
        put(jc, inside, c_db, 4);
        put(jcd, has_ph, has_ph ? ph[i] : 0.0, 2);
        put(jk, inside && sos, c_db + r_db, 4);
        put(jkd, has_ph && sos, has_ph ? cal_wrap_deg(ph[i] + r_deg) : 0.0, 2);
    }
    jset_val(d, item, "f", jf);
    jset_val(d, item, "target_db", jt);
    if (sos) jset_val(d, item, "realised_db", jr);
    else jset_null(d, item, "realised_db");
    jset_val(d, item, "response_db", jc);
    jset_val(d, item, "response_deg", jcd);
    jset_val(d, item, "realised_deg", jrd);
    jset_val(d, item, "compensated_db", jk);
    jset_val(d, item, "compensated_deg", jkd);
}

std::string build_view_json() {
    const double fs_now = current_fs();
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", "calibration_view");
    jset_num(d, o, "fs", fs_now);
    yyjson_mut_val* ins = yyjson_mut_arr(d);
    if (fs_now > 0.0) {
        const std::vector<double> f = view_grid(fs_now);
        for (const auto& e : g_cal.inputs) {
            if (!e.has_curve || e.curve.points.empty()) continue;
            yyjson_mut_val* item = yyjson_mut_obj(d);
            jset_int(d, item, "channel", e.channel);
            auto it = g_eq.find(e.channel);
            const bool eq_ok =
                it != g_eq.end() && std::fabs(fs_or0(it->second.fs) - fs_now) <= 0.5;
            put_traces(d, item, e.curve.points, f, g_cal.f_cal_hz, e.curve.range_rule, e.curve.boost_limit_db,
                       eq_ok ? &it->second.sos : nullptr, fs_now);
            yyjson_mut_val* jcf = yyjson_mut_arr(d);
            yyjson_mut_val* jcd = yyjson_mut_arr(d);
            for (const auto& pt : e.curve.points) {
                yyjson_mut_arr_append(jcf, yyjson_mut_real(d, pt.freq_hz));
                yyjson_mut_arr_append(jcd, yyjson_mut_real(d, pt.gain_db));
            }
            jset_val(d, item, "curve_f", jcf);
            jset_val(d, item, "curve_db", jcd);
            yyjson_mut_arr_append(ins, item);
        }
    }
    jset_val(d, o, "inputs", ins);
    std::string out = json_text(d, o);
    yyjson_mut_doc_free(d);
    return out;
}

// ---- actions --------------------------------------------------------------------------------------------------------

// A reading of input ch: the newest `averages` blocks of `seconds` each, one after the other, every block read as one
// reading (the largest line within a sixth of an octave of freq), and the blocks' rms values averaged in FS, the
// amplitude mean of plan Section 95.3 (Eq. 356), as a DMM's statistics average its readings in volts. One block is the
// reading of Section 29.2.
bool do_read(int ch, double freq, double seconds, int averages, std::string* say_out, std::string* err) {
    const double fs_now = current_fs();
    const uint32_t nch = current_channels();
    if (!(fs_now > 0.0) || nch == 0) {
        *err = "no input stream";
        return false;
    }
    if (ch < 0 || static_cast<uint32_t>(ch) >= nch) {
        *err = "there is no input " + std::to_string(ch + 1);
        return false;
    }
    const double dur = std::min(std::max(seconds, 0.2), 5.0);
    const uint64_t n = static_cast<uint64_t>(std::llrint(dur * fs_now));
    const int nb = std::min(std::max(averages, 1), kReadAveragesMax);
    const uint64_t total = n * static_cast<uint64_t>(nb);
    // All the blocks must be in the ring at once: a ring set shorter than the reading (--ring-seconds) refuses it.
    if (!g_test_env && G->stream) {
        const uint64_t c = G->stream->v.ring.capacity, k = G->stream->v.hdr->largest_write_frames;
        const uint64_t room = c > k ? c - k : 0;
        if (total > room) {
            *err = "the engine's ring holds " + fmt_f(static_cast<double>(room) / fs_now, 1) +
                   " s of the input, less than " + fmt_g(static_cast<double>(nb) * dur) + " s; take fewer averages";
            return false;
        }
    }
    uint64_t end = 0;
    if (g_test_env) end = g_test_env->write_count ? g_test_env->write_count() : 0;
    else if (G->stream) end = G->stream->v.ring.counts->write_count.load(std::memory_order_acquire);

    // The blocks copied oldest first, the oldest being the nearest to being overwritten; each copy checks that its
    // frames were still intact.
    std::vector<std::vector<double>> y(static_cast<size_t>(nb));
    std::vector<float> x;
    bool clipped = false;
    for (int b = 0; b < nb; ++b) {
        bool ok_copy = false;
        if (end >= total) {
            const uint64_t first = end - total + static_cast<uint64_t>(b) * n;
            if (g_test_env) ok_copy = g_test_env->copy_range && g_test_env->copy_range(first, first + n, &x);
            else if (G->stream) ok_copy = stream_copy_range(G->stream, first, first + n, &x);
        }
        if (!ok_copy || x.size() < static_cast<size_t>(n * nch)) {
            *err = "the frames of input " + std::to_string(ch + 1) + " were not available";
            return false;
        }
        std::vector<double>& yb = y[static_cast<size_t>(b)];
        yb.resize(static_cast<size_t>(n));
        for (size_t i = 0; i < static_cast<size_t>(n); ++i) {
            const float v = x[i * nch + static_cast<size_t>(ch)];
            if (std::fabs(v) >= 0.999f) clipped = true;
            yb[i] = static_cast<double>(v);
        }
    }

    const double band = std::pow(2.0, 1.0 / 6.0);
    const double f_lo = std::max(freq / band, 1.0);
    const double f_hi = std::min(freq * band, 0.49 * fs_now);
    std::vector<MeasSpectrum> ms(static_cast<size_t>(nb));
    int bad = -1;
    gw_unlock();
    for (int b = 0; b < nb && bad < 0; ++b) {
        MeasSpectrum& mb = ms[static_cast<size_t>(b)];
        mb = {};
        const std::vector<double>& yb = y[static_cast<size_t>(b)];
        if (!sweep_measure_point(yb.data(), yb.size(), fs_now, freq, f_lo, f_hi, 1, &mb) ||
            !std::isfinite(mb.level_dbfs))
            bad = b;
    }
    gw_lock();
    if (bad >= 0) {
        *err = "no tone near " + fmt_g(freq) + " Hz on input " + std::to_string(ch + 1) +
               (nb > 1 ? " in reading " + std::to_string(bad + 1) + " of " + std::to_string(nb) : std::string());
        return false;
    }

    // Eq. (356) of the plan: the amplitude mean of the blocks' rms values; the line's frequency as their mean, and the
    // THD+N as the power mean of the blocks' ratios (null when no block has one).
    double sum_x = 0.0, sum_f = 0.0, sum_t = 0.0;
    int n_t = 0;
    std::vector<double> xk;
    for (const MeasSpectrum& mb : ms) {
        xk.push_back(std::pow(10.0, mb.level_dbfs / 20.0) / std::sqrt(2.0));
        sum_x += xk.back();
        sum_f += mb.f1_hz;
        if (std::isfinite(mb.thdn_db)) {
            sum_t += std::pow(10.0, mb.thdn_db / 10.0);
            ++n_t;
        }
    }
    const double x_mean = sum_x / nb;
    // Eq. (387): the standard error of the mean relative to it, from the blocks' sample deviation, taken in a second
    // pass over the values kept (at most ten), which keeps a spread of parts per million exact where a sum of squares
    // would lose it to the squares' rounding.
    double ss = 0.0;
    for (double v : xk) ss += (v - x_mean) * (v - x_mean);
    const double std_error =
        nb > 1 && x_mean > 0.0 ? std::sqrt(ss / (nb - 1)) / std::sqrt(static_cast<double>(nb)) / x_mean : kNaN;
    g_reading.valid = true;
    g_reading.input = ch;
    g_reading.freq_hz = freq;
    g_reading.x_rms_fs = x_mean;
    g_reading.level_dbfs = 20.0 * std::log10(std::sqrt(2.0) * x_mean);
    g_reading.f1_hz = sum_f / nb;
    g_reading.thdn_db = n_t > 0 ? 10.0 * std::log10(sum_t / n_t) : kNaN;
    g_reading.clipped = clipped;
    g_reading.averages = nb;
    g_reading.std_error = std_error;
    g_reading.at = clock_text();

    *say_out = "input " + std::to_string(ch + 1) + ": " + fmt_f(g_reading.level_dbfs, 3) + " dBFS at " +
               fmt_f(g_reading.f1_hz, 2) + " Hz, rms " + fmt_g(g_reading.x_rms_fs, 6) + " FS" +
               (nb > 1 ? ", the mean of " + std::to_string(nb) + " readings of " + fmt_g(dur) + " s" : std::string()) +
               (std::isfinite(std_error) ? ", standard error " + ppm_text(std_error) + " ppm" : std::string()) +
               (clipped ? "; the input clipped" : "");
    return true;
}

// The latest complete FRA result (stepped or gated, single-channel or two-channel), as curve_from_fra takes it: its
// points, the input it was measured on, its reference channel (-1 for single-channel) and its run. want_run >= 0:
// refused unless the latest such result is that run (a preview's).
bool latest_fra_curve(int ch, int64_t want_run, std::vector<CalCurvePoint>* pts_out, int* response_out,
                      int* reference_out, int64_t* run_out, std::string* err) {
    struct Cand {
        int64_t run = -1;
        int response = 0;
        int reference = -1;
        bool partial = false;
        std::vector<CalCurvePoint> pts;
    };
    std::vector<Cand> cands;
    const std::string* raws[2] = {&fra_result_json(), &fra_gated_json()};
    for (const std::string* raw : raws) {
        if (raw->empty()) continue;
        yyjson_doc* doc = yyjson_read(raw->data(), raw->size(), 0);
        if (!doc) continue;
        yyjson_val* root = yyjson_doc_get_root(doc);
        yyjson_val* rows = yyjson_is_obj(root) ? yyjson_obj_get(root, "rows") : nullptr;
        if (rows && yyjson_is_arr(rows) && yyjson_arr_size(rows) >= 3) {
            Cand c;
            yyjson_val* rv = yyjson_obj_get(root, "run");
            c.run = (rv && yyjson_is_num(rv)) ? yyjson_get_int(rv) : 0;
            yyjson_val* rpv = yyjson_obj_get(root, "response");
            c.response = (rpv && yyjson_is_num(rpv)) ? static_cast<int>(yyjson_get_int(rpv)) : 0;
            yyjson_val* rfv = yyjson_obj_get(root, "reference");
            c.reference = (rfv && yyjson_is_num(rfv)) ? static_cast<int>(yyjson_get_int(rfv)) : -1;
            yyjson_val* pv = yyjson_obj_get(root, "partial");
            c.partial = pv != nullptr && yyjson_is_true(pv);
            // Older normalized measurements divided by the complex 1 kHz point. Current
            // measurements normalize gain only and carry a zero phase offset.
            yyjson_val* norm_deg = yyjson_obj_get(root, "norm_deg");
            const double offset = yyjson_is_true(yyjson_obj_get(root, "normalized")) && yyjson_is_num(norm_deg)
                                      ? yyjson_get_num(norm_deg) : 0.0;
            yyjson_val* r0 = yyjson_arr_get(rows, 0);
            yyjson_val* r1 = yyjson_arr_get(rows, 1);
            yyjson_val* r2 = yyjson_arr_get(rows, 2);
            const size_t n = std::min({yyjson_arr_size(r0), yyjson_arr_size(r1), yyjson_arr_size(r2)});
            for (size_t i = 0; i < n; ++i) {
                yyjson_val* vf = yyjson_arr_get(r0, i);
                yyjson_val* vg = yyjson_arr_get(r1, i);
                yyjson_val* vp = yyjson_arr_get(r2, i);
                if (!vf || !vg || !yyjson_is_num(vf) || !yyjson_is_num(vg)) continue;
                const double f = yyjson_get_num(vf);
                const double g = yyjson_get_num(vg);
                if (!(f > 0.0) || !std::isfinite(g)) continue;
                const bool has_p = vp && yyjson_is_num(vp);
                c.pts.push_back({f, g, has_p ? yyjson_get_num(vp) + offset : 0.0, has_p});
            }
            cands.push_back(std::move(c));
        }
        yyjson_doc_free(doc);
    }
    if (cands.empty()) {
        *err = "no FRA result yet";
        return false;
    }
    size_t best = 0;
    for (size_t i = 1; i < cands.size(); ++i)
        if (cands[i].run > cands[best].run) best = i;
    const Cand& d = cands[best];
    if (d.partial) {  // the points of a run still measuring, or cut short (Section 13.2)
        *err = "the latest FRA result is incomplete; measure the loopback to the end";
        return false;
    }
    if (d.pts.size() < 2) {
        *err = "the FRA result has too few points";
        return false;
    }
    if (want_run >= 0 && d.run != want_run) {
        *err = "input " + std::to_string(ch + 1) + ": the FRA result changed since the preview (run " +
               std::to_string(want_run) + ", now " + std::to_string(d.run) + "); preview it again";
        return false;
    }
    *pts_out = d.pts;
    *response_out = d.response;
    if (reference_out) *reference_out = d.reference;
    *run_out = d.run;
    return true;
}

// A curve action's optional range rule and boost limit (as curve_settings takes them), so that Apply loads exactly what
// its preview showed (interfaces.md, Section 22.4); absent, the curve keeps the input's earlier ones.
void take_rule_limit(const Msg* m, CalCurveData* c) {
    const std::string rr = mstr(m, "range_rule", "");
    if (rr == "taper" || rr == "hold") c->range_rule = rr;
    if (mhas(m, "boost_limit_db")) {
        double b = kNaN;
        c->boost_limit_db = (parse_json_num(mget(m, "boost_limit_db"), &b) && b > 0.0) ? b : kNaN;
    }
}

void clear_ratio_partner(CalFile& file, int ch) {
    const std::string label = "FRA unity reference for input " + std::to_string(ch + 1);
    for (auto& e : file.inputs) {
        if (e.channel != ch && e.has_curve && e.curve.source == "loopback" && e.curve.file == label) {
            e.has_curve = false;
            e.curve = CalCurveData{};
        }
    }
}

// The input whose FRA ratio the curve on ch is the unity reference of, or -1. The ratio R on that input was
// measured against ch's own response, so the pair stands or falls together: a curve of ch's own beside it corrects
// ch to flat while R still makes the other input equal to ch's uncorrected response.
int unity_holder(const CalFile& file, int ch) {
    static const std::string head = "FRA unity reference for input ";
    for (const auto& e : file.inputs) {
        if (e.channel != ch || !e.has_curve || e.curve.source != "loopback") continue;
        if (e.curve.file.compare(0, head.size(), head) != 0) return -1;
        const std::string tail = e.curve.file.substr(head.size());
        if (tail.empty() || tail.size() > 3 || !std::all_of(tail.begin(), tail.end(), [](char c) {
                return c >= '0' && c <= '9';
            }))
            return -1;
        const int n = std::stoi(tail);
        for (const auto& h : file.inputs)
            if (h.channel == n - 1 && h.channel != ch && h.has_curve) return h.channel;
        return -1;
    }
    return -1;
}

// Refused while ch holds the unity reference of another input's ratio (unity_holder); "" when ch is free.
std::string unity_refusal(const CalFile& file, int ch) {
    const int holder = unity_holder(file, ch);
    if (holder < 0) return "";
    const std::string in = "input " + std::to_string(ch + 1), hold = "input " + std::to_string(holder + 1);
    return in + " holds the unity reference of " + hold + "'s FRA ratio. Clear " + hold +
           "'s curve, which removes both, or use a new calibration, before changing " + in + "'s curve";
}

// A two-input FRA measures a ratio. Its denominator is the unit response by convention, not
// another measured transfer function. Keep both curves so matching can delay either input.
// Selecting the denominator row instead requires the reciprocal (negate dB and degrees).
bool prepare_ratio(CalFile& file, int ch, int response, int reference, std::vector<CalCurvePoint>& pts,
                   std::string* err) {
    // Every path that gives ch a new curve (curve_preview, curve_from_fra, curve_csv) comes through here.
    if (const std::string why = unity_refusal(file, ch); !why.empty()) {
        *err = why;
        return false;
    }
    if (reference < 0) {
        clear_ratio_partner(file, ch);
        return true;
    }
    if (response < 0 || response == reference || (ch != response && ch != reference) ||
        std::max(response, reference) >= 256 || pts.size() < 2) {
        *err = "choose one of the two measured FRA inputs";
        return false;
    }
    const int other = ch == response ? reference : response;
    auto& base = ensure_input(other, file);
    const std::string label = "FRA unity reference for input " + std::to_string(ch + 1);
    if (base.has_curve && !(base.curve.source == "loopback" && base.curve.file == label &&
        std::all_of(base.curve.points.begin(), base.curve.points.end(), [](const CalCurvePoint& p) {
            return p.has_phase && p.phase_deg == 0.0 && p.gain_db == 0.0;
        }))) {
        *err = "input " + std::to_string(other + 1) +
               " already has a curve. Use a new calibration or clear that curve before importing a ratio";
        return false;
    }
    if (ch == reference) {
        for (auto& p : pts) {
            p.gain_db = -p.gain_db;
            if (p.has_phase) p.phase_deg = -p.phase_deg;
        }
    }
    base.has_curve = true;
    base.curve = CalCurveData{};
    base.curve.source = "loopback";
    base.curve.has_sens = false;
    base.curve.file = label;
    base.curve.points = {{pts.front().freq_hz, 0, 0, true}, {pts.back().freq_hz, 0, 0, true}};
    return true;
}

bool history_ratio(const Msg* m, int* response, int* reference, std::string* err) {
    if (mstr(m, "source", "") != "loopback" || !mhas(m, "reference")) return true;
    if (parse_json_int(mget(m, "reference"), reference) && *reference >= -1 &&
        parse_json_int(mget(m, "response"), response)) return true;
    *err = "invalid FRA input pair";
    return false;
}

bool do_curve_from_fra(int ch, int64_t want_run, const Msg* m, std::string* say_out, std::string* err) {
    struct {
        std::vector<CalCurvePoint> pts;
        int response = 0;
        int reference = -1;
        int64_t run = 0;
    } d;
    if (!latest_fra_curve(ch, want_run, &d.pts, &d.response, &d.reference, &d.run, err)) return false;
    CalFile next = g_cal;
    if (!prepare_ratio(next, ch, d.response, d.reference, d.pts, err)) return false;
    CalInputEntry& e = ensure_input(ch, next);
    const std::string old_rule = e.has_curve ? e.curve.range_rule : "taper";
    const double old_blim = e.has_curve ? e.curve.boost_limit_db : kNaN;
    e.has_curve = true;
    e.curve = CalCurveData{};
    e.curve.source = "loopback";
    e.curve.has_sens = false;
    e.curve.file = "FRA run " + std::to_string(d.run);
    e.curve.points = d.pts;
    e.curve.range_rule = old_rule;
    e.curve.boost_limit_db = old_blim;
    take_rule_limit(m, &e.curve);  // the preview's rule and limit, when Apply sends them
    if (!apply_design(std::move(next), d.reference >= 0 ? -1 : ch, true, nullptr, err)) return false;
    std::string note;
    if (d.reference >= 0) {
        note = " (input " + std::to_string(d.response + 1) + " / input " + std::to_string(d.reference + 1) + ")";
    } else if (d.response != ch) {
        note = " (measured on input " + std::to_string(d.response + 1) + ")";
    }
    *say_out = "input " + std::to_string(ch + 1) + ": loopback curve from FRA run " + std::to_string(d.run) + note +
               ", " + std::to_string(d.pts.size()) + " points";
    return true;
}

// curve_preview (interfaces.md, Section 22.4): the candidate curve, from the latest FRA result or a file's text, and the
// equaliser it would give with the rule and limit sent, drawn by the page that asked. Nothing is stored or reloaded.
bool do_curve_preview(int ch, const Msg* m, std::string* say_out, std::string* err) {
    const std::string in = "input " + std::to_string(ch + 1);
    const double fs_now = current_fs();
    if (fs_now <= 0.0) {
        *err = in + ": no input stream, so the curve cannot be previewed at its sample rate";
        return false;
    }
    std::vector<CalCurvePoint> pts;
    std::string source, file, note;
    int64_t run = -1;
    const std::string from = mstr(m, "from", "");
    int response = ch, reference = -1;
    if (from == "fra") {
        int64_t want = -1;
        double rv = kNaN;
        if (mhas(m, "run") && parse_json_num(mget(m, "run"), &rv) && rv >= 0.0) want = static_cast<int64_t>(rv);
        if (!latest_fra_curve(ch, want, &pts, &response, &reference, &run, err)) return false;
        source = "loopback";
        file = "FRA run " + std::to_string(run);
        if (reference >= 0)
            note = "two-channel FRA (input " + std::to_string(response + 1) + " / input " +
                   std::to_string(reference + 1) + ")";
        else if (response != ch)
            note = "measured on input " + std::to_string(response + 1);
    } else if (from == "file") {
        yyjson_val* tv = mget(m, "text");
        if (!tv || !yyjson_is_str(tv)) {
            *err = in + ": no curve file was sent";
            return false;
        }
        CalCurveRead got;
        if (!cal_read_curve(yyjson_get_str(tv), &got, err)) {
            *err = in + ": " + *err;
            return false;
        }
        pts = got.points;
        if (!history_ratio(m, &response, &reference, err)) return false;
        // loopback: an FRA measurement the Calibration page took from its browser's FRA history and sent as a file's
        // text (interfaces.md, Section 22.5)
        const std::string src = mstr(m, "source", "csv");
        source = (src == "csv" || src == "mic" || src == "loopback") ? src : "csv";
        file = utf8_prefix(mstr(m, "file", ""), 120);
        if (got.has_sensitivity_dbfs)
            note = "applying also sets a full-scale sine of " + fmt_f(93.98 - got.sensitivity_dbfs, 2) +
                   " dB SPL from its sensitivity line";
        else if (got.has_sens_factor_db)
            note = "its Sens Factor would be kept but not used";
    } else {
        *err = in + ": a preview is of the latest FRA result or of a file";
        return false;
    }
    if (pts.size() < 2) {
        *err = in + ": the curve has too few points";
        return false;
    }
    const CalInputEntry* e = find_input(ch);
    std::string rule = mstr(m, "range_rule", "");
    if (rule != "taper" && rule != "hold") rule = (e && e->has_curve) ? e->curve.range_rule : "taper";
    double blim = (e && e->has_curve) ? e->curve.boost_limit_db : kNaN;
    if (mhas(m, "boost_limit_db")) {
        double b = kNaN;
        blim = (parse_json_num(mget(m, "boost_limit_db"), &b) && b > 0.0) ? b : kNaN;
    }
    const double f_cal = g_cal.f_cal_hz;
    std::string pmode = mstr(m, "mode", g_cal.comp_mode.c_str());
    if (pmode != "gain" && pmode != "gain_phase" && pmode != "phase") pmode = g_cal.comp_mode;
    double ptol = g_cal.comp_phase_tol_deg;
    if (mhas(m, "phase_tolerance_deg")) {
        double v = kNaN;
        if (parse_json_num(mget(m, "phase_tolerance_deg"), &v) && v >= 0.05 && v <= 45.0) ptol = v;
    }
    std::string pref = mstr(m, "phase_ref", g_cal.comp_phase_ref.c_str());
    if (pref != "linear" && pref != "match" && pref != "linear_match") pref = g_cal.comp_phase_ref;
    int pref_ch = g_cal.comp_phase_ref_ch;
    if (mhas(m, "phase_ref_channel")) {
        int rc = -1;
        if (parse_json_int(mget(m, "phase_ref_channel"), &rc) && rc >= 0) pref_ch = rc;
    }

    CalFile candidate = g_cal;
    candidate.comp_mode = pmode;
    candidate.comp_phase_tol_deg = ptol;
    candidate.comp_phase_ref = pref;
    candidate.comp_phase_ref_ch = pref_ch;
    if (!prepare_ratio(candidate, ch, response, reference, pts, err)) return false;
    if (reference >= 0) {
        const int other = ch == response ? reference : response;
        if (!note.empty()) note += ". ";
        note += "Apply sets input " + std::to_string(other + 1) + " as the unity reference";
        if (ch == reference) note += " and inverts the measured ratio";
    }
    auto& row = ensure_input(ch, candidate);
    row.has_curve = true;
    auto& des = row.curve;
    des = CalCurveData{};
    des.points = pts;
    des.range_rule = rule;
    des.boost_limit_db = blim;
    std::string derr;
    const auto chs = design_inputs(candidate, reference >= 0 ? -1 : ch);
    const bool has_eq = fit_channels(candidate, chs, nullptr, &derr);
    const std::string prefix = in + ": ";
    if (derr.find(prefix) == 0) derr.erase(0, prefix.size());
    if (reference >= 0) {
        const int other = ch == response ? reference : response;
        if (has_eq) {
            if (const auto* oc = find_input(other, candidate); oc && oc->has_curve && !oc->curve.sos.empty()) {
                note += "; input " + std::to_string(other + 1) + " gets " + std::to_string(oc->curve.sos.size()) +
                        " biquad" + (oc->curve.sos.size() == 1 ? "" : "s");
            }
        }
        if ((pmode == "gain_phase" || pmode == "phase") && pref == "linear") {
            note += "; use Match channels or Match + linear phase to align both inputs";
        }
    }

    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", "calibration_preview");
    jset_int(d, o, "input", ch);
    jset_str(d, o, "source", source);
    jset_str(d, o, "file", file);
    if (run >= 0) jset_int(d, o, "run", run);
    else jset_null(d, o, "run");
    jset_int(d, o, "points", static_cast<int64_t>(pts.size()));
    jset_num(d, o, "f_lo", pts.front().freq_hz);
    jset_num(d, o, "f_hi", pts.back().freq_hz);
    jset_str(d, o, "range_rule", rule);
    jset_num_or_null(d, o, "boost_limit_db", blim);
    if (has_eq) {
        jset_int(d, o, "biquads", static_cast<int64_t>(des.sos.size()));
        jset_num(d, o, "max_error_db", des.max_error_db);
        jset_int(d, o, "mag_sections", des.mag_sections);
        jset_int(d, o, "ap_sections", des.ap_sections);
        jset_num_or_null(d, o, "max_phase_deg", des.max_phase_deg);
        jset_num_or_null(d, o, "rms_phase_deg", des.rms_phase_deg);
        jset_num(d, o, "added_delay_samples", des.added_delay_samples);
        jset_null(d, o, "design_error");
    } else {
        jset_null(d, o, "biquads");
        jset_null(d, o, "max_error_db");
        jset_null(d, o, "mag_sections");
        jset_null(d, o, "ap_sections");
        jset_null(d, o, "max_phase_deg");
        jset_null(d, o, "rms_phase_deg");
        jset_null(d, o, "added_delay_samples");
        jset_str(d, o, "design_error", derr.empty() ? "no equaliser could be designed" : derr);
    }
    jset_str(d, o, "note", note);
    put_traces(d, o, pts, view_grid(fs_now), f_cal, rule, blim, has_eq ? &des.sos : nullptr, fs_now);
    std::string text = json_text(d, o);
    yyjson_mut_doc_free(d);
    emit_page(m->page, text);

    *say_out = in + ": preview of " + (run >= 0 ? file : (file.empty() ? std::string("a curve file") : file)) + ", " +
               std::to_string(pts.size()) + " points";
    return true;
}

bool do_file(const Msg* m, std::string* say_out, std::string* err) {
    const std::string op = mstr(m, "op", "");
    if (op == "new") {
        double fcal = 1000.0;
        if (!parse_json_num(mget(m, "f_cal_hz"), &fcal) || fcal == 0.0) fcal = 1000.0;
        g_cal = make_new_file("", fcal);
        g_eq.clear();
        reload_all_filters();
        *say_out = "a new calibration";
        return true;
    }
    if (op == "clear") {
        // No calibration (plan Section 29.10): current.txt, which load_current_file reads at the next start, removed
        // first, so that a file that cannot be removed changes nothing; then New's empty calibration, the calibration
        // frequency kept; the files stay on the disk
        std::error_code ec;
        fs::remove(cal_folder() / "current.txt", ec);
        if (ec) {
            *err = "could not remove calibration/current.txt: " + ec.message();
            return false;
        }
        g_cal = make_new_file("", g_cal.f_cal_hz);
        g_eq.clear();
        reload_all_filters();
        *say_out = "no calibration in force";
        return true;
    }
    if (op == "save") {
        if (mhas(m, "note")) g_cal.note = utf8_prefix(mstr(m, "note", ""), 2000);
        if (mhas(m, "instruments")) g_cal.instruments = utf8_prefix(mstr(m, "instruments", ""), 2000);
        double fcal = 0.0;
        if (parse_json_num(mget(m, "f_cal_hz"), &fcal) && fcal != 0.0) g_cal.f_cal_hz = fcal;
        std::string name = mstr(m, "name", "");
        if (name.empty()) name = g_cal.name;
        if (!save_cal_file(name, err)) return false;
        *say_out = "saved " + name;
        return true;
    }
    if (op == "load") {
        yyjson_val* nv = mget(m, "name");
        if (!nv || !yyjson_is_str(nv)) {
            *err = "choose a saved calibration";
            return false;
        }
        const std::string name = yyjson_get_str(nv);
        fs::path p;
        if (!cal_file_path(name, &p, err)) return false;
        std::string txt;
        if (!read_file_text(p, &txt)) {
            *err = "file not found: " + name;
            return false;
        }
        CalFile loaded;
        if (!parse_cal_file_json(txt, &loaded, err)) return false;
        const double fs_now = current_fs();
        std::vector<int> stale;
        for (const auto& e : loaded.inputs)
            if (e.has_curve && (!e.curve.has_sos || std::fabs(fs_or0(e.curve.fs) - fs_now) > 0.5))
                stale.push_back(e.channel);
        if (fs_now > 0.0 && !stale.empty()) {
            // A matched set is one design. Independent channels retain any current saved coefficients.
            const auto chs = design_inputs(loaded, stale.front());
            const auto before = serialize_cal_file(g_cal);
            if (!fit_channels(loaded, chs.size() > 1 ? chs : stale, nullptr, err)) return false;
            if (current_fs() != fs_now || serialize_cal_file(g_cal) != before) {
                *err = "the calibration or sample rate changed during the fit, please try again";
                return false;
            }
        }
        g_cal = std::move(loaded);
        write_file_text(cal_folder() / "current.txt", name);
        restore_eq_from_cal();
        reload_all_filters();
        *say_out = "loaded " + name;
        return true;
    }
    if (op == "delete") {
        yyjson_val* nv = mget(m, "name");
        if (!nv || !yyjson_is_str(nv)) {
            *err = "choose a saved calibration";
            return false;
        }
        const std::string name = yyjson_get_str(nv);
        fs::path p;
        if (!cal_file_path(name, &p, err)) return false;
        std::error_code ec;
        if (!fs::remove(p, ec)) {
            *err = "could not delete " + name;
            return false;
        }
        *say_out = "deleted " + name;
        return true;
    }
    if (op == "settings") {
        double fcal = 0.0;
        if (parse_json_num(mget(m, "f_cal_hz"), &fcal) && fcal != 0.0) g_cal.f_cal_hz = fcal;
        if (mhas(m, "note")) g_cal.note = utf8_prefix(mstr(m, "note", ""), 2000);
        if (mhas(m, "instruments")) g_cal.instruments = utf8_prefix(mstr(m, "instruments", ""), 2000);
        *say_out = "settings kept (save to write the file)";
        return true;
    }
    *err = "the file operation must be new, save, load, delete, clear or settings";
    return false;
}

// The peak in FS at which tone 1 (the engine's tone 0) plays on output ch, as the engine applied it: a tone held at the
// level limit plays below the level the page asked for, so the level typed on the page is not the one the DMM read
// (ui_audit CAL-16). False, with the reason, while the tone does not play on that output.
bool tone_peak_on_output(int ch, double* a, std::string* err) {
    const GenTone* t = gen_tone_data(0);
    const std::string out = "output " + std::to_string(ch + 1);
    const bool plays = t && t->on && ch >= 0 && ch < 63 && (t->channels == 0 || ((t->channels >> ch) & 1) != 0);
    if (!plays) {
        *err = "the tone does not play on " + out + "; play it there and read the DMM first";
        return false;
    }
    if (!std::isfinite(t->applied_dbfs)) {
        *err = "the level the tone plays at on " + out + " is not known; play it again";
        return false;
    }
    *a = std::pow(10.0, t->applied_dbfs / 20.0);
    return true;
}

// The last reading, when it is of input ch: a reading of another input does not set this input's factor or offset
// (ui_audit CAL-17). False, with "read input n first", otherwise.
bool reading_of(int ch, std::string* err) {
    if (g_reading.valid && g_reading.input == ch) return true;
    *err = "read input " + std::to_string(ch + 1) + " first";
    if (g_reading.valid) *err += "; the last reading is of input " + std::to_string(g_reading.input + 1);
    return false;
}

// The refusals name what is wrong in the words of the page, not the keys of the request (ui_audit CAL-19), and the
// replies of a panel with a row per input or output name that input or output; ans gets the one the request concerns
// and whether the reply is a warning.
const char* const kNoOutput = "the output is missing or not a whole number";
const char* const kNoInput = "the input is missing or not a whole number";

bool do_action(const std::string& action, const Msg* m, std::string* say_out, std::string* err, CalAnswer* ans) {
    if (action == "tone") {
        int out_ch = 0;
        if (!parse_json_int(mget(m, "output"), &out_ch)) {
            *err = kNoOutput;
            return false;
        }
        if (out_ch < 0 || out_ch > 31) {  // 1 << out_ch below
            *err = "the output must be one of 1 to 32";
            return false;
        }
        ans->channel = out_ch;
        const std::string out = "output " + std::to_string(out_ch + 1);
        yyjson_val* onv = mget(m, "on");
        const bool on = !(onv && yyjson_is_false(onv));
        // While a sweep plays tone 0 the Calibration page's tone is refused (interfaces.md, Section 26.3).
        if (g_sweep_uses_tone0 ? g_sweep_uses_tone0() : sweep_uses_tone0()) {
            *err = "the sweep on the Sweeps page is using the tone";
            return false;
        }
        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* o = yyjson_mut_obj(d);
        jset_bool(d, o, "on", on);
        double dbfs = 0.0;
        if (on) {
            // Tone 1 moves to this output only when it is started here; a stop leaves its outputs as they were
            // (ui_audit.md, CAL-11), so that it starts again where it played.
            jset_int(d, o, "channels", static_cast<int64_t>(1ull << out_ch));
            double fhz = g_cal.f_cal_hz;
            double tmp = 0.0;
            if (parse_json_num(mget(m, "freq_hz"), &tmp) && tmp != 0.0) fhz = tmp;
            if (!parse_json_num(mget(m, "dbfs"), &dbfs)) {
                yyjson_mut_doc_free(d);
                *err = out + ": the tone's level is not a number";
                return false;
            }
            jset_num(d, o, "freq_hz", fhz);
            jset_num(d, o, "dbfs", dbfs);
        }
        const std::string tjson = json_text(d, o);
        yyjson_mut_doc_free(d);
        const GenTone* before = gen_tone_data(0);
        const bool was_on = before && before->on;
        Msg tm = {};
        if (msg_parse(tjson.data(), tjson.size(), &tm)) {
            tm.page = m->page;
            gen_tone_message(&tm);
            msg_free(&tm);
        }
        const GenTone* t0 = gen_tone_data(0);
        // Off for a tone that does not play changes nothing, and the tone's reply is then an older one.
        if (!on && !was_on) {
            *say_out = "tone off";
            return true;
        }
        const std::string said = t0 ? t0->message.text : "";
        // The tone's refusals (generator.cpp, gen_tone_message and tone_send): the engine's, which gw_said marks
        // "refused: ", and the gateway's own, which come without it.
        if (said.compare(0, 9, "refused: ") == 0) {
            *err = said.substr(9);
            return false;
        }
        if (said == "no engine" || said == "frequency or level is not a number" ||
            said.find("the change was not made") != std::string::npos) {
            *err = said;
            return false;
        }
        // A tone the engine held at its level limit plays below the level asked for (ui_audit CAL-8, CAL-16): a
        // warning that names the level it plays at, told from the level the engine applied, not from its words.
        if (on && t0 && std::isfinite(t0->applied_dbfs) && t0->applied_dbfs < dbfs - 0.005) {
            ans->warning = true;
            *say_out = out + ": held at the level limit, " + fmt_f(t0->applied_dbfs, 2) + " dBFS peak";
            return true;
        }
        *say_out = !said.empty() ? said : (on ? "tone on" : "tone off");
        return true;
    }

    if (action == "read") {
        int ch = 0;
        if (!parse_json_int(mget(m, "input"), &ch)) {
            *err = kNoInput;
            return false;
        }
        ans->channel = ch;
        double freq = g_cal.f_cal_hz, secs = 1.0, tmp = 0.0;
        if (parse_json_num(mget(m, "freq_hz"), &tmp) && tmp != 0.0) freq = tmp;
        if (parse_json_num(mget(m, "seconds"), &tmp) && tmp != 0.0) secs = tmp;
        // averages: the blocks of `seconds` each that the reading averages, a whole number from 1 to 10 (plan
        // Section 95); without it, one block
        int averages = 1;
        yyjson_val* av = mget(m, "averages");
        if (av && !yyjson_is_null(av)) {
            const double a = parse_json_num(av, &tmp) ? tmp : kNaN;
            if (!(a >= 1.0 && a <= kReadAveragesMax && a == std::floor(a))) {
                *err = "the averages must be a whole number from 1 to " + std::to_string(kReadAveragesMax);
                return false;
            }
            averages = static_cast<int>(a);
        }
        if (!do_read(ch, freq, secs, averages, say_out, err)) return false;
        ans->warning = g_reading.clipped;  // "; the input clipped"
        return true;
    }

    if (action == "set_output") {
        int out_ch = 0;
        double v = 0.0, a = 0.0;
        if (!parse_json_int(mget(m, "output"), &out_ch)) {
            *err = kNoOutput;
            return false;
        }
        ans->channel = out_ch;
        const std::string out = "output " + std::to_string(out_ch + 1);
        if (!parse_json_num(mget(m, "v_dmm"), &v)) {
            *err = out + ": enter the DMM's reading in V rms";
            return false;
        }
        // The tone's peak a: the one given, or else the level tone 1 plays at on that output as the engine applied it.
        const bool from_tone = !parse_json_num(mget(m, "a_fs"), &a);
        if (from_tone && !tone_peak_on_output(out_ch, &a, err)) return false;
        if (!(v > 0.0 && a > 0.0 && a <= 1.0)) {
            *err = out + ": the DMM's reading must be above 0 and the tone's peak in 0 to 1 FS";
            return false;
        }
        CalOutputEntry& e = ensure_output(out_ch);
        e.k_v_per_fs = cal_k_output(v, a);
        e.v_dmm = v;
        e.a_fs = a;
        e.has_date = true;
        e.date = stamp_measurement();
        *say_out = "output " + std::to_string(e.channel + 1) + ": K = " + fmt_g(e.k_v_per_fs, 6) + " V/FS";
        if (from_tone) *say_out += ", from the tone's peak of " + fmt_f(20.0 * std::log10(a), 2) + " dBFS";
        return true;
    }

    if (action == "set_input") {
        int ch = 0;
        double v = 0.0;
        if (!parse_json_int(mget(m, "input"), &ch)) {
            *err = kNoInput;
            return false;
        }
        ans->channel = ch;
        const std::string in = "input " + std::to_string(ch + 1);
        if (!parse_json_num(mget(m, "v_dmm"), &v)) {
            *err = in + ": enter the DMM's reading in V rms";
            return false;
        }
        double x = 0.0;
        if (!parse_json_num(mget(m, "x_rms_fs"), &x) || x == 0.0) {
            if (!reading_of(ch, err)) return false;
            x = g_reading.x_rms_fs;
        }
        if (!(v > 0.0 && x > 0.0)) {
            *err = in + ": the DMM's reading and the tone's reading must be above 0";
            return false;
        }
        CalInputEntry& e = ensure_input(ch);
        e.k_v_per_fs = cal_k_input(v, x);
        e.v_dmm = v;
        e.x_rms_fs = x;
        e.has_date = true;
        e.date = stamp_measurement();
        *say_out = "input " + std::to_string(e.channel + 1) + ": K = " + fmt_g(e.k_v_per_fs, 6) + " V/FS";
        return true;
    }

    if (action == "set_spl") {
        int ch = 0;
        double l_cal = 0.0;
        if (!parse_json_int(mget(m, "input"), &ch)) {
            *err = kNoInput;
            return false;
        }
        ans->channel = ch;
        const std::string in = "input " + std::to_string(ch + 1);
        if (!parse_json_num(mget(m, "l_cal_db"), &l_cal)) {
            *err = in + ": enter the calibrator's level in dB SPL";
            return false;
        }
        double lv = kNaN;
        if (!parse_json_num(mget(m, "level_dbfs"), &lv)) {
            if (!reading_of(ch, err)) return false;
            lv = g_reading.level_dbfs;
        }
        if (!std::isfinite(lv)) {
            *err = in + ": needs a reading of the calibrator";
            return false;
        }
        CalInputEntry& e = ensure_input(ch);
        e.fs_spl_db = cal_fs_spl_from_calibrator(l_cal, lv);
        e.l_cal_db = l_cal;
        e.has_date = true;
        e.date = stamp_measurement();
        *say_out = "input " + std::to_string(e.channel + 1) + ": a full-scale sine is " + fmt_f(e.fs_spl_db, 2) +
                   " dB SPL";
        return true;
    }

    if (action == "set_sensitivity") {
        int ch = 0;
        double s = 0.0;
        if (!parse_json_int(mget(m, "input"), &ch)) {
            *err = kNoInput;
            return false;
        }
        ans->channel = ch;
        const std::string in = "input " + std::to_string(ch + 1);
        if (!parse_json_num(mget(m, "s_v_per_pa"), &s)) {
            *err = in + ": enter the microphone's sensitivity in mV/Pa";
            return false;
        }
        if (!(s > 0.0)) {
            *err = in + ": the sensitivity must be above 0";
            return false;
        }
        double k = 0.0;
        if (!(cal_k("input", ch, &k) && k > 0.0)) {
            *err = in + ": needs the input's factor K first";
            return false;
        }
        CalInputEntry& e = ensure_input(ch);
        e.fs_spl_db = cal_fs_spl_from_sensitivity(k, s);
        e.s_v_per_pa = s;
        e.has_date = true;
        e.date = stamp_measurement();
        *say_out = "input " + std::to_string(ch + 1) + ": a full-scale sine is " + fmt_f(e.fs_spl_db, 2) + " dB SPL";
        return true;
    }

    if (action == "curve_from_fra") {
        int ch = 0;
        if (!parse_json_int(mget(m, "input"), &ch)) {
            *err = kNoInput;
            return false;
        }
        ans->channel = ch;
        int64_t want_run = -1;  // the run a preview showed: Apply takes that one or none (Section 22.4)
        double rv = kNaN;
        if (mhas(m, "run") && parse_json_num(mget(m, "run"), &rv) && rv >= 0.0) want_run = static_cast<int64_t>(rv);
        return do_curve_from_fra(ch, want_run, m, say_out, err);
    }

    if (action == "curve_preview") {
        int ch = 0;
        if (!parse_json_int(mget(m, "input"), &ch)) {
            *err = kNoInput;
            return false;
        }
        ans->channel = ch;
        return do_curve_preview(ch, m, say_out, err);
    }

    if (action == "curve_csv") {
        int ch = 0;
        if (!parse_json_int(mget(m, "input"), &ch)) {
            *err = kNoInput;
            return false;
        }
        ans->channel = ch;
        const std::string in = "input " + std::to_string(ch + 1);
        yyjson_val* tv = mget(m, "text");
        if (!tv || !yyjson_is_str(tv)) {
            *err = in + ": no curve file was sent";
            return false;
        }
        CalCurveRead got;
        if (!cal_read_curve(yyjson_get_str(tv), &got, err)) {
            *err = in + ": " + *err;
            return false;
        }
        CalFile next = g_cal;
        int response = ch, reference = -1;
        if (!history_ratio(m, &response, &reference, err) ||
            !prepare_ratio(next, ch, response, reference, got.points, err)) return false;
        if (mstr(m, "source", "csv") != "loopback" || !mhas(m, "reference")) clear_ratio_partner(next, ch);
        CalInputEntry& e = ensure_input(ch, next);
        const std::string old_rule = e.has_curve ? e.curve.range_rule : "taper";
        const double old_blim = e.has_curve ? e.curve.boost_limit_db : kNaN;
        const std::string src = mstr(m, "source", "csv");
        e.has_curve = true;
        e.curve = CalCurveData{};
        e.curve.source = (src == "csv" || src == "mic" || src == "loopback") ? src : "csv";
        e.curve.file = utf8_prefix(mstr(m, "file", ""), 120);
        e.curve.points = got.points;
        e.curve.range_rule = old_rule;
        e.curve.boost_limit_db = old_blim;
        take_rule_limit(m, &e.curve);  // the preview's rule and limit, when Apply sends them
        e.curve.sensitivity_dbfs = got.has_sensitivity_dbfs ? got.sensitivity_dbfs : kNaN;
        e.curve.sens_factor_db = got.has_sens_factor_db ? got.sens_factor_db : kNaN;

        std::string extra;
        if (got.has_sensitivity_dbfs) {
            e.fs_spl_db = 93.98 - got.sensitivity_dbfs;
            extra = "; its sensitivity line gives a full-scale sine of " + fmt_f(e.fs_spl_db, 2) +
                    " dB SPL, valid at the gain it was found at";
        } else if (got.has_sens_factor_db) {
            extra = "; its Sens Factor is kept but not used (it holds for its own USB microphone's input volume)";
        }
        if (!apply_design(std::move(next), reference >= 0 ? -1 : ch, true, nullptr, err)) return false;
        *say_out = "input " + std::to_string(ch + 1) + ": curve of " + std::to_string(got.points.size()) +
                   " points read" + extra;
        ans->warning = !extra.empty();  // the sensitivity line used, or the Sens Factor kept but not used
        return true;
    }

    if (action == "curve_settings") {
        int ch = 0;
        if (!parse_json_int(mget(m, "input"), &ch)) {
            *err = kNoInput;
            return false;
        }
        ans->channel = ch;
        CalFile next = g_cal;
        CalInputEntry& e = ensure_input(ch, next);
        if (mbool(m, "clear", false)) {
            // Clearing the unity reference alone would free ch for a curve of its own while the ratio stays.
            if (const std::string why = unity_refusal(next, ch); !why.empty()) {
                *err = why;
                return false;
            }
            e.has_curve = false;
            e.curve = CalCurveData{};
            clear_ratio_partner(next, ch);
            if (!apply_design(std::move(next), -1, true, nullptr, err)) return false;
            *say_out = "input " + std::to_string(ch + 1) + ": curve removed";
            return true;
        }
        if (!e.has_curve) {
            *err = "input " + std::to_string(ch + 1) + " has no curve";
            return false;
        }
        const std::string rr = mstr(m, "range_rule", "");
        if (rr == "taper" || rr == "hold") e.curve.range_rule = rr;
        if (mhas(m, "boost_limit_db")) {
            double b = kNaN;
            if (parse_json_num(mget(m, "boost_limit_db"), &b) && b > 0.0) e.curve.boost_limit_db = b;
            else e.curve.boost_limit_db = kNaN;
        }
        if (!apply_design(std::move(next), ch, true, nullptr, err)) return false;
        *say_out = "input " + std::to_string(ch + 1) + ": curve settings applied";
        return true;
    }

    if (action == "compensation") {
        CalFile next = g_cal;
        if (mhas(m, "tolerance_db")) {
            double tol = kNaN;
            if (!parse_json_num(mget(m, "tolerance_db"), &tol) || !(tol >= 0.005 && tol <= 3.0)) {
                *err = "the tolerance must be 0.005 to 3 dB";
                return false;
            }
            next.comp_tol_db = tol;
        }
        if (mhas(m, "mode")) {
            const std::string mode = mstr(m, "mode", "");
            if (mode != "gain" && mode != "gain_phase" && mode != "phase") {
                *err = "the compensation mode must be gain, gain_phase or phase";
                return false;
            }
            next.comp_mode = mode;
        }
        if (mhas(m, "phase_tolerance_deg")) {
            double ptol = kNaN;
            if (!parse_json_num(mget(m, "phase_tolerance_deg"), &ptol) || !(ptol >= 0.05 && ptol <= 45.0)) {
                *err = "the phase tolerance must be 0.05 to 45 deg";
                return false;
            }
            next.comp_phase_tol_deg = ptol;
        }
        if (mhas(m, "phase_ref")) {
            const std::string pref = mstr(m, "phase_ref", "");
            if (pref != "linear" && pref != "match" && pref != "linear_match") {
                *err = "the phase reference must be linear, match or linear_match";
                return false;
            }
            next.comp_phase_ref = pref;
        }
        if (mhas(m, "phase_ref_channel")) {
            int rch = -1;
            if (!parse_json_int(mget(m, "phase_ref_channel"), &rch) || rch < 0) {
                *err = "the reference input must be 0 or more";
                return false;
            }
            next.comp_phase_ref_ch = rch;
        }
        if (mhas(m, "on")) {
            yyjson_val* onv = mget(m, "on");
            next.comp_on = onv && yyjson_is_true(onv);
        }
        if (next.comp_on) {
            int fail_ch = -1;
            if (!apply_design(std::move(next), -1, false, &fail_ch, err)) {
                ans->channel = fail_ch;
                return false;
            }
            ans->channel = -1;
        } else {
            g_cal = std::move(next);
        }
        *say_out = reload_all_filters();  // with what went wrong in the reload, after "; "
        return true;
    }

    if (action == "import_csv") {
        const std::string part = mstr(m, "part", "");
        yyjson_val* tv = mget(m, "text");
        if (!tv || !yyjson_is_str(tv)) {
            *err = "no CSV file was sent";
            return false;
        }
        const std::string text = yyjson_get_str(tv);
        if (part == "factors") {
            std::vector<CalFactorRow> rows;
            if (!cal_read_factors(text, &rows, err)) return false;
            for (const auto& r : rows) {
                if (r.kind == "output") {
                    CalOutputEntry& e = ensure_output(r.channel);
                    e.k_v_per_fs = r.k_v_per_fs;
                    e.has_date = true;
                    e.date = r.date.empty() ? stamp_measurement() : r.date;
                } else {
                    CalInputEntry& e = ensure_input(r.channel);
                    e.k_v_per_fs = r.k_v_per_fs;
                    e.has_date = true;
                    e.date = r.date.empty() ? stamp_measurement() : r.date;
                }
            }
            *say_out = "factors imported";
            return true;
        }
        if (part == "spl") {
            std::vector<CalSplRow> rows;
            if (!cal_read_spl(text, &rows, err)) return false;
            for (const auto& r : rows) {
                CalInputEntry& e = ensure_input(r.channel);
                e.fs_spl_db = r.fs_spl_db;
                e.l_cal_db = r.l_cal_db;
                e.has_date = true;
                e.date = r.date.empty() ? stamp_measurement() : r.date;
            }
            *say_out = "sound-pressure offsets imported";
            return true;
        }
        *err = "the import must be of factors or sound-pressure offsets";
        return false;
    }

    if (action == "file") {
        return do_file(m, say_out, err);
    }

    *err = "unknown action '" + action + "'";
    return false;
}

// ---- HTTP routes ----------------------------------------------------------------------------------------------------

int r_cal_page(mg_connection* c, void*) {
    http_send_file(c, web_dir() + "/calibration.html", "Cache-Control: no-store\r\n");
    return 200;
}

int r_cal_sub(mg_connection* c, void*) {
    const mg_request_info* ri = mg_get_request_info(c);
    const std::string uri = ri && ri->local_uri ? ri->local_uri : "";

    // /calibration/file/{name}.json
    const std::string file_pref = "/calibration/file/";
    if (uri.size() > file_pref.size() + 5 && uri.compare(0, file_pref.size(), file_pref) == 0 &&
        uri.compare(uri.size() - 5, 5, ".json") == 0) {
        const std::string name = uri.substr(file_pref.size(), uri.size() - file_pref.size() - 5);  // decoded already
        fs::path p;
        std::string err, body;
        gw_lock();
        const bool ok_path = cal_file_path(name, &p, &err);
        gw_unlock();
        if (!ok_path || !read_file_text(p, &body)) {
            http_not_found(c);
            return 404;
        }
        const std::string disp = "Content-Disposition: attachment; filename=\"" + fs_text(p.filename()) + "\"\r\n";
        http_send(c, 200, "application/json", body, disp.c_str());
        return 200;
    }

    // /calibration/{part}.csv
    const std::string csv_pref = "/calibration/";
    if (uri.size() > csv_pref.size() + 4 && uri.compare(0, csv_pref.size(), csv_pref) == 0 &&
        uri.compare(uri.size() - 4, 4, ".csv") == 0) {
        const std::string part = uri.substr(csv_pref.size(), uri.size() - csv_pref.size() - 4);  // decoded already
        if (part.find('/') != std::string::npos) {
            http_not_found(c);
            return 404;
        }
        std::string body;
        gw_lock();
        const bool ok = cal_csv_part(part, &body);
        gw_unlock();
        if (!ok) {
            http_send(c, 404, "text/plain; charset=utf-8", "no such part");
            return 404;
        }
        const std::string disp = "Content-Disposition: attachment; filename=\"calibration-" + part + ".csv\"\r\n";
        http_send(c, 200, "text/csv; charset=utf-8", body, disp.c_str());
        return 200;
    }

    http_not_found(c);
    return 404;
}

}  // namespace

// ---- cross-part API (calibration.h) ---------------------------------------------------------------------------------

bool cal_k(const char* kind, int ch, double* out) {
    if (kind && std::strcmp(kind, "output") == 0) {
        const CalOutputEntry* e = find_output(ch);
        if (!e || !std::isfinite(e->k_v_per_fs)) return false;
        *out = e->k_v_per_fs;
        return true;
    }
    const CalInputEntry* e = find_input(ch);
    if (!e || !std::isfinite(e->k_v_per_fs)) return false;
    *out = e->k_v_per_fs;
    return true;
}

bool cal_k_output(int ch, double* out) { return cal_k("output", ch, out); }

bool cal_fs_spl(int ch, double* out) {
    const CalInputEntry* e = find_input(ch);
    if (!e || !std::isfinite(e->fs_spl_db)) return false;
    *out = e->fs_spl_db;
    return true;
}

bool cal_compensation_on() { return g_cal.comp_on; }

void cal_eq_rows(int ch, std::vector<FilterRow>* out) {
    out->clear();
    if (!g_cal.comp_on) return;
    auto it = g_eq.find(ch);
    const double fs_now = current_fs();
    if (it == g_eq.end() || std::fabs(fs_or0(it->second.fs) - fs_now) > 0.5) return;
    out->reserve(it->second.sos.size());
    for (const Biquad& s : it->second.sos) {
        out->push_back(FilterRow{{s.c[0], s.c[1], s.c[2], s.c[4], s.c[5]}});
    }
}

void cal_refresh_for_rate() {
    // An equaliser that cannot be designed again at a new rate is the gateway's own reply, with no tag (interfaces.md,
    // Section 8.3): the compensation panel's, a warning, since the compensation stays on without that input's.
    if (!g_cal.comp_on || current_fs() <= 0.0) return;
    const bool joint = g_cal.comp_mode != "gain" && g_cal.comp_phase_ref != "linear";
    for (int ch : stale_eq_channels()) {
        std::string err;
        if (!design_channel(ch, false, &err)) {
            g_message.set(err, 0);
            panel_say(CP_COMPENSATION, err, "warning", ch, true);
        }
        if (joint) break;
    }
}

void cal_compensation_state(yyjson_mut_doc* d, yyjson_mut_val* obj) {
    for (const auto& kv : g_eq) {
        std::vector<FilterRow> rows;
        cal_eq_rows(kv.first, &rows);
        yyjson_mut_val* co = yyjson_mut_obj(d);
        jset_bool(d, co, "on", !rows.empty());
        jset_int(d, co, "biquads", static_cast<int64_t>(kv.second.sos.size()));
        jset_num_or_null(d, co, "max_error_db", kv.second.max_error_db);
        const int mag_s = (kv.second.mag_sections >= 0) ? kv.second.mag_sections
                                                        : static_cast<int>(kv.second.sos.size());
        jset_int(d, co, "mag_sections", mag_s);
        jset_int(d, co, "ap_sections", kv.second.ap_sections);
        jset_num_or_null(d, co, "max_phase_deg", kv.second.max_phase_deg);
        jset_num_or_null(d, co, "rms_phase_deg", kv.second.rms_phase_deg);
        jset_num(d, co, "added_delay_samples", kv.second.added_delay_samples);
        const std::string key = std::to_string(kv.first);
        yyjson_mut_val* k = yyjson_mut_strcpy(d, key.c_str());
        yyjson_mut_obj_put(obj, k, co);
    }
}

std::complex<double> cal_eq_response_c(int ch, double f_hz) {
    std::vector<FilterRow> rows;
    cal_eq_rows(ch, &rows);
    if (rows.empty()) return {1.0, 0.0};
    auto it = g_eq.find(ch);
    if (it == g_eq.end()) return {1.0, 0.0};
    std::complex<double> h(1.0, 0.0);
    cal_response(it->second.sos, &f_hz, 1, current_fs(), &h);
    return h;
}

bool cal_eq_response(int ch, double f_hz, double* re, double* im) {
    const std::complex<double> h = cal_eq_response_c(ch, f_hz);
    *re = h.real();
    *im = h.imag();
    return true;
}

bool cal_has_eq(int ch) {
    std::vector<FilterRow> rows;
    cal_eq_rows(ch, &rows);
    return !rows.empty();
}

void cal_compensate(int ch, const std::vector<double>& y, size_t pre, std::vector<double>* out) {
    out->clear();
    if (y.empty() || pre >= y.size()) return;
    if (!cal_has_eq(ch)) {
        out->assign(y.begin() + static_cast<std::ptrdiff_t>(pre), y.end());
        return;
    }
    const auto& sos = g_eq[ch].sos;
    std::vector<double> zi;
    sosfilt_zi(sos, &zi);
    for (double& z : zi) z *= y[0];
    std::vector<double> filtered(y.size());
    sosfilt(sos, y.data(), y.size(), filtered.data(), zi.data());
    out->assign(filtered.begin() + static_cast<std::ptrdiff_t>(pre), filtered.end());
}

bool cal_lockin_factor(int ch, double f_hz, double* re, double* im) {
    double k = 0.0;
    if (!cal_k("input", ch, &k) || !(f_hz > 0.0)) return false;
    const std::complex<double> h = cal_eq_response_c(ch, f_hz) * k;
    *re = h.real();
    *im = h.imag();
    return true;
}

std::string cal_name() { return g_cal.name; }

void cal_channels(const char* kind, std::vector<int>* out) {
    out->clear();
    if (kind && std::strcmp(kind, "output") == 0) {
        for (const auto& e : g_cal.outputs) out->push_back(e.channel);
    } else {
        for (const auto& e : g_cal.inputs) out->push_back(e.channel);
    }
}

double cal_f_cal_hz() { return g_cal.f_cal_hz; }

bool cal_fra_correct(std::vector<std::vector<double>>* rows, int response, int ref, bool filtered) {
    if (filtered || !g_cal.comp_on || !rows || rows->size() < 5) return false;
    if (!cal_has_eq(response) && (ref < 0 || !cal_has_eq(ref))) return false;

    auto& out = *rows;
    const size_t n = out[0].size();
    if (n == 0) return false;

    std::vector<bool> ok(n);
    std::vector<double> fv(n);
    for (size_t i = 0; i < n; ++i) {
        ok[i] = std::isfinite(out[0][i]) && out[0][i] > 0.0;
        fv[i] = ok[i] ? out[0][i] : 1.0;
    }

    const double fs_now = current_fs();
    std::vector<std::complex<double>> hr(n, {1.0, 0.0}), hq(n, {1.0, 0.0});
    if (cal_has_eq(response)) cal_response(g_eq[response].sos, fv.data(), n, fs_now, hr.data());
    if (ref >= 0 && cal_has_eq(ref)) cal_response(g_eq[ref].sos, fv.data(), n, fs_now, hq.data());

    std::vector<double> db(n), deg(n);
    for (size_t i = 0; i < n; ++i) {
        const std::complex<double> h = hr[i] / hq[i];
        db[i] = 20.0 * std::log10(std::max(std::abs(h), 1e-300));
        deg[i] = std::arg(h) * (180.0 / kPi);
        if (!ok[i]) continue;
        // H1, H2 and, since results layout version 17, H_r (rows 13 and 14; framework_plan.md, Section 175.7): each a
        // ratio of the response to the reference, so each takes the same correction
        const int pairs[3][2] = {{1, 2}, {3, 4}, {13, 14}};
        for (const auto& pr : pairs) {
            if (static_cast<size_t>(pr[1]) >= out.size()) continue;
            if (std::isfinite(out[pr[0]][i])) out[pr[0]][i] += db[i];
            if (std::isfinite(out[pr[1]][i])) out[pr[1]][i] = wrap_deg(out[pr[1]][i] + deg[i]);
        }
    }

    if (out.size() > 9 && fs_now > 0.0) {
        std::vector<double> fk(n);
        std::vector<std::complex<double>> hk(n, {1.0, 0.0});
        const int hrows[3][2] = {{2, 7}, {3, 8}, {4, 9}};
        for (const auto& pair : hrows) {
            const int k = pair[0];
            const int r = pair[1];
            for (size_t i = 0; i < n; ++i) fk[i] = std::min(static_cast<double>(k) * fv[i], 0.4999 * fs_now);
            if (cal_has_eq(response)) cal_response(g_eq[response].sos, fk.data(), n, fs_now, hk.data());
            else std::fill(hk.begin(), hk.end(), std::complex<double>(1.0, 0.0));
            for (size_t i = 0; i < n; ++i) {
                if (!ok[i] || !(static_cast<double>(k) * fv[i] < 0.5 * fs_now) || !std::isfinite(out[r][i])) continue;
                const double corr = 20.0 * std::log10(std::max(std::abs(hk[i]), 1e-300)) - db[i];
                out[r][i] += corr;
            }
        }
    }
    return true;
}

void cal_gate_correct(FraGateResult* gr, const FraImpulse& imp) {
    if (!gr || !gr->ok || imp.filtered) return;
    const int response = static_cast<int>(imp.response);
    const int ref = imp.reference;
    if (response < 0 || (!cal_has_eq(response) && (ref < 0 || !cal_has_eq(ref)))) return;
    const size_t n = gr->freq_hz.size();
    if (n == 0) return;

    const double fs_now = current_fs();
    std::vector<std::complex<double>> hr(n, {1.0, 0.0}), hq(n, {1.0, 0.0});
    if (cal_has_eq(response)) cal_response(g_eq[response].sos, gr->freq_hz.data(), n, fs_now, hr.data());
    if (ref >= 0 && cal_has_eq(ref)) cal_response(g_eq[ref].sos, gr->freq_hz.data(), n, fs_now, hq.data());

    std::vector<double> h_rad(n);
    for (size_t i = 0; i < n; ++i) h_rad[i] = std::arg(hr[i] / hq[i]);
    const std::vector<double> h_unw = np_unwrap(h_rad);
    for (size_t i = 0; i < n; ++i) {
        const std::complex<double> h = hr[i] / hq[i];
        const double db = 20.0 * std::log10(std::max(std::abs(h), 1e-300));
        const double deg = std::arg(h) * (180.0 / kPi);
        const double udeg = h_unw[i] * (180.0 / kPi);
        if (std::isfinite(gr->mag_db[i])) gr->mag_db[i] += db;
        if (std::isfinite(gr->phase_deg[i])) gr->phase_deg[i] = wrap_deg(gr->phase_deg[i] + deg);
        if (std::isfinite(gr->unwrapped_phase_deg[i])) gr->unwrapped_phase_deg[i] += udeg;
    }
    gr->equaliser_corrected = true;
}

void cal_volume_parts(CalVolumeStatus* out) {
    CalVolRec now_in, now_out;
    CalDevRec din, dout;
    read_live_slots(&now_in, &now_out, &din, &dout);
    // On Windows the volume is the endpoint's; on Linux it is ALSA's mixer or PipeWire's control (Section 27.4).
#ifdef _WIN32
    const char* const lead = "Windows' volume differs from the calibration's: ";
#else
    const char* const lead = "The system volume differs from the calibration's: ";
#endif
    // One direction: empty when it agrees with the file's or either side is unknown.
    auto diff = [](const char* kind, const CalVolRec& then_v, const CalVolRec& now_v) -> std::string {
        if (!then_v.present || !now_v.present) return "";
        if (!(std::fabs(then_v.db - now_v.db) > 0.01 || then_v.mute != now_v.mute)) return "";
        char buf[160];
        std::snprintf(buf, sizeof(buf), "%s %+.2f dB%s (calibrated at %+.2f dB%s)", kind, now_v.db,
                      now_v.mute ? " muted" : "", then_v.db, then_v.mute ? " muted" : "");
        return buf;
    };
    const std::string din_s = diff("input", g_cal.vol_in, now_in);
    const std::string dout_s = diff("output", g_cal.vol_out, now_out);
    out->input_ok = din_s.empty();
    out->output_ok = dout_s.empty();
    out->input_message = din_s.empty() ? "" : lead + din_s;
    out->output_message = dout_s.empty() ? "" : lead + dout_s;
    out->message = (din_s.empty() && dout_s.empty()) ? "" :
                   lead + din_s + (!din_s.empty() && !dout_s.empty() ? "; " : "") + dout_s;
}

bool cal_volume_status(std::string* message) {
    CalVolumeStatus v;
    cal_volume_parts(&v);
    if (message) *message = v.message;
    return v.input_ok && v.output_ok;
}

static bool cal_csv_part_body(const std::string& part, std::string* out);

bool cal_csv_part(const std::string& part, std::string* out) {
    // every part with the time it is written (interfaces.md, Section 37): "# " lines before a table's header, which
    // the readers skip (cal_read_factors, cal_read_spl), "* " lines after a curve's title, as REW marks its comments
    const bool ok = cal_csv_part_body(part, out);
    if (!ok) return false;
    const double written = csv_time_now();
    if (part.compare(0, 6, "curve-") == 0) {
        const size_t eol = out->find('\n');
        out->insert(eol == std::string::npos ? out->size() : eol + 1, csv_time_header(written, std::nan(""), "* ", "\n"));
    } else {
        out->insert(0, csv_time_header(written, std::nan(""), "# ", "\n"));
    }
    return true;
}

// The part's text as the Python gateway wrote it (calibrationweb.py), without the time lines.
static bool cal_csv_part_body(const std::string& part, std::string* out) {
    if (part == "outputs") {
        std::vector<CalFactorRow> rows;
        for (const auto& e : g_cal.outputs) {
            rows.push_back({"output", e.channel, e.k_v_per_fs, g_cal.f_cal_hz, "", e.has_date ? e.date : "", ""});
        }
        *out = cal_write_factors(rows);
        return true;
    }
    if (part == "inputs") {
        std::vector<CalFactorRow> rows;
        for (const auto& e : g_cal.inputs) {
            if (!std::isfinite(e.k_v_per_fs) || e.k_v_per_fs == 0.0) continue;
            rows.push_back({"input", e.channel, e.k_v_per_fs, g_cal.f_cal_hz, "", e.has_date ? e.date : "", ""});
        }
        *out = cal_write_factors(rows);
        return true;
    }
    if (part == "spl") {
        std::vector<CalSplRow> rows;
        for (const auto& e : g_cal.inputs) {
            if (!std::isfinite(e.fs_spl_db)) continue;
            rows.push_back({e.channel, e.fs_spl_db, e.l_cal_db, g_cal.f_cal_hz, "", e.has_date ? e.date : "", ""});
        }
        *out = cal_write_spl(rows);
        return true;
    }
    if (part.size() > 6 && part.compare(0, 6, "curve-") == 0) {
        const std::string num_s = part.substr(6);
        bool all_dig = !num_s.empty();
        for (char c : num_s)
            if (!std::isdigit(static_cast<unsigned char>(c))) all_dig = false;
        if (all_dig) {
            const int ch = std::atoi(num_s.c_str());
            const CalInputEntry* e = find_input(ch);
            if (e && e->has_curve) {
                *out = cal_write_curve(e->curve.points,
                                       "input " + std::to_string(ch + 1) + " curve, " + e->curve.source);
                return true;
            }
        }
    }
    return false;
}

// ---- checks hooks ---------------------------------------------------------------------------------------------------

// ---- the Files page's table (framework_plan.md, Section 97) --------------------------------------------------------

void cal_files_listing(yyjson_mut_doc* d, yyjson_mut_val* arr) {
    struct Entry {
        std::string stem, note, created, instruments;
        uint64_t bytes = 0;
        double mtime = 0.0;
    };
    // read again only when the folder's names, sizes or times change, as list_cal_files caches its names
    static std::mutex cache_mu;
    static std::string cache_key;
    static std::vector<Entry> cache;
    const fs::path dir = cal_folder();
    std::vector<std::pair<fs::path, Entry>> found;
    std::error_code ec;
    for (fs::directory_iterator it(dir, ec), end; !ec && it != end; it.increment(ec)) {
        std::error_code e2;
        std::string ext = fs_text(it->path().extension());
        for (char& ch : ext) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
        if (ext != ".json" || !it->is_regular_file(e2)) continue;
        Entry e;
        e.stem = fs_text(it->path().stem());
        e.bytes = it->file_size(e2);
        const auto modified = it->last_write_time(e2);
        if (e2) continue;
        e.mtime = fs_time_seconds(modified);
        found.push_back({it->path(), e});
    }
    std::sort(found.begin(), found.end(), [](const auto& x, const auto& y) {
        std::string a = x.second.stem, b = y.second.stem;
        for (char& ch : a) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
        for (char& ch : b) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
        return a < b;
    });
    std::string key = fs_text(dir);
    for (const auto& f : found)
        key += "\n" + f.second.stem + "|" + std::to_string(f.second.bytes) + "|" + fmt_g(f.second.mtime, 17);
    std::vector<Entry> list;
    bool hit = false;
    {
        std::lock_guard<std::mutex> lk(cache_mu);
        if (key == cache_key) {
            list = cache;
            hit = true;
        }
    }
    if (!hit) {
        for (auto& f : found) {
            std::string txt;
            if (!read_file_text(f.first, &txt)) continue;
            yyjson_doc* doc = yyjson_read(txt.data(), txt.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
            if (!doc) continue;
            yyjson_val* root = yyjson_doc_get_root(doc);
            yyjson_val* fmt = yyjson_is_obj(root) ? yyjson_obj_get(root, "format") : nullptr;
            if (fmt && yyjson_is_str(fmt) && std::strcmp(yyjson_get_str(fmt), kCalFormat) == 0) {
                auto text_of = [root](const char* k) {
                    yyjson_val* v = yyjson_obj_get(root, k);
                    return v && yyjson_is_str(v) ? std::string(yyjson_get_str(v)) : std::string();
                };
                f.second.note = text_of("note");
                f.second.created = text_of("created");
                f.second.instruments = text_of("instruments");
                list.push_back(f.second);
            }
            yyjson_doc_free(doc);
        }
        std::lock_guard<std::mutex> lk(cache_mu);
        cache_key = key;
        cache = list;
    }
    // the file in force, as load_current_file reads current.txt
    std::string current;
    if (read_file_text(dir / "current.txt", &current)) {
        auto blank = [](char ch) {
            return ch == '\r' || ch == '\n' || ch == ' ' || ch == '\t' || ch == '\f' || ch == '\v';
        };
        while (!current.empty() && blank(current.back())) current.pop_back();
        size_t a = 0;
        while (a < current.size() && blank(current[a])) ++a;
        current = current.substr(a);
    }
    for (const Entry& e : list) {
        yyjson_mut_val* o = yyjson_mut_arr_add_obj(d, arr);
        const std::string file = e.stem + ".json";
        yyjson_mut_obj_add_strncpy(d, o, "file", file.data(), file.size());
        yyjson_mut_obj_add_strncpy(d, o, "name", e.stem.data(), e.stem.size());
        yyjson_mut_obj_add_strncpy(d, o, "note", e.note.data(), e.note.size());
        yyjson_mut_obj_add_strncpy(d, o, "created", e.created.data(), e.created.size());
        yyjson_mut_obj_add_strncpy(d, o, "instruments", e.instruments.data(), e.instruments.size());
        yyjson_mut_obj_add_uint(d, o, "bytes", e.bytes);
        yyjson_mut_obj_add_real(d, o, "mtime", e.mtime);
        yyjson_mut_obj_add_bool(d, o, "in_force", !current.empty() && e.stem == current);
    }
}

bool cal_upload_check(const std::string& stem, const std::string& text, std::string* why) {
    if (!valid_cal_name(stem)) {
        *why = "a calibration's name is letters, digits, spaces, dots, dashes and underscores, up to 60 characters, "
               "not beginning or ending with a space or a dot";
        return false;
    }
    CalFile c;
    std::string err;
    if (!parse_cal_file_json(text, &c, &err)) {
        *why = "it does not read as a calibration file: " + err;
        return false;
    }
    return true;
}

void calibration_set_folder_for_check(const std::string& folder) { g_check_folder = folder; }
void calibration_set_send_hook(void (*hook)(int target, int page, const std::string& text)) { g_send_hook = hook; }
void calibration_set_test_env(const CalTestEnv* env) { g_test_env = env; }
void calibration_set_sweep_hook_for_check(bool (*uses_tone0)()) { g_sweep_uses_tone0 = uses_tone0; }

// ---- modules.h ------------------------------------------------------------------------------------------------------

void calibration_init() {
    g_cal = make_new_file();
    g_message.clear();
    for (CalPanelReply& r : g_panels) r = CalPanelReply{};
    g_reloaded = false;
    g_reload_problems.clear();
    g_reading = CalReading{};
    g_eq.clear();
    load_current_file();
    g_unsaved = false;
    if (!g_routes_registered) {
        g_routes_registered = true;
        server_route("/calibration$", r_cal_page);
        server_route("/calibration/", r_cal_sub);
    }
}

bool calibration_needs_reload() {
    return g_cal.comp_on && current_fs() > 0.0 && !stale_eq_channels().empty();
}

void calibration_views_added(int page, unsigned added) {
    if (!(added & (1u << V_CALIBRATION))) return;
    emit_page(page, build_view_json());
}

void calibration_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    CalVolumeStatus vol;
    cal_volume_parts(&vol);

    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "name", g_cal.name);
    jset_str(d, o, "note", g_cal.note);
    jset_num(d, o, "f_cal_hz", g_cal.f_cal_hz);
    jset_str(d, o, "instruments", g_cal.instruments);
    jset_bool(d, o, "unsaved", g_unsaved);

    yyjson_mut_val* jfiles = yyjson_mut_arr(d);
    for (const std::string& fn : list_cal_files()) yyjson_mut_arr_append(jfiles, yyjson_mut_strcpy(d, fn.c_str()));
    jset_val(d, o, "files", jfiles);

    yyjson_mut_val* jouts = yyjson_mut_arr(d);
    for (const auto& e : g_cal.outputs) {
        yyjson_mut_val* eo = yyjson_mut_obj(d);
        jset_int(d, eo, "channel", e.channel);
        jset_num_or_null(d, eo, "k_v_per_fs", e.k_v_per_fs);
        if (e.has_date) jset_str(d, eo, "date", e.date);
        else jset_null(d, eo, "date");
        yyjson_mut_arr_append(jouts, eo);
    }
    jset_val(d, o, "outputs", jouts);

    yyjson_mut_val* jins = yyjson_mut_arr(d);
    for (const auto& e : g_cal.inputs) {
        yyjson_mut_val* ei = yyjson_mut_obj(d);
        jset_int(d, ei, "channel", e.channel);
        jset_num_or_null(d, ei, "k_v_per_fs", e.k_v_per_fs);
        jset_num_or_null(d, ei, "fs_spl_db", e.fs_spl_db);
        if (e.has_date) jset_str(d, ei, "date", e.date);
        else jset_null(d, ei, "date");
        if (!e.has_curve) {
            jset_null(d, ei, "curve");
        } else {
            yyjson_mut_val* co = yyjson_mut_obj(d);
            jset_str(d, co, "source", e.curve.source);
            jset_str(d, co, "file", e.curve.file);
            jset_int(d, co, "points", static_cast<int64_t>(e.curve.points.size()));
            if (!e.curve.points.empty()) {
                jset_num(d, co, "f_lo", e.curve.points.front().freq_hz);
                jset_num(d, co, "f_hi", e.curve.points.back().freq_hz);
            } else {
                jset_null(d, co, "f_lo");
                jset_null(d, co, "f_hi");
            }
            jset_str(d, co, "range_rule", e.curve.range_rule);
            jset_num_or_null(d, co, "boost_limit_db", e.curve.boost_limit_db);
            auto it = g_eq.find(e.channel);
            if (it != g_eq.end()) {
                jset_int(d, co, "biquads", static_cast<int64_t>(it->second.sos.size()));
                if (it->second.sos.empty() && std::isfinite(it->second.max_phase_deg) &&
                    std::fabs(it->second.fs - current_fs()) <= 0.5)
                    jset_bool(d, co, "identity", true);
                jset_num_or_null(d, co, "max_error_db", it->second.max_error_db);
                jset_num_or_null(d, co, "fs", it->second.fs);
                const int mag_s = (it->second.mag_sections >= 0) ? it->second.mag_sections
                                                                 : static_cast<int>(it->second.sos.size());
                jset_int(d, co, "mag_sections", mag_s);
                jset_int(d, co, "ap_sections", it->second.ap_sections);
                jset_num_or_null(d, co, "max_phase_deg", it->second.max_phase_deg);
                jset_num_or_null(d, co, "rms_phase_deg", it->second.rms_phase_deg);
                jset_num(d, co, "added_delay_samples", it->second.added_delay_samples);
            } else {
                jset_null(d, co, "biquads");
                jset_null(d, co, "max_error_db");
                jset_null(d, co, "fs");
                jset_null(d, co, "mag_sections");
                jset_null(d, co, "ap_sections");
                jset_null(d, co, "max_phase_deg");
                jset_null(d, co, "rms_phase_deg");
                jset_null(d, co, "added_delay_samples");
            }
            jset_val(d, ei, "curve", co);
        }
        yyjson_mut_arr_append(jins, ei);
    }
    jset_val(d, o, "inputs", jins);

    yyjson_mut_val* comp = yyjson_mut_obj(d);
    jset_bool(d, comp, "on", g_cal.comp_on);
    jset_num(d, comp, "tolerance_db", g_cal.comp_tol_db);
    jset_str(d, comp, "mode", g_cal.comp_mode);
    jset_num(d, comp, "phase_tolerance_deg", g_cal.comp_phase_tol_deg);
    jset_str(d, comp, "phase_ref", g_cal.comp_phase_ref);
    jset_int(d, comp, "phase_ref_channel", g_cal.comp_phase_ref_ch);
    yyjson_mut_val* jloaded = yyjson_mut_arr(d);
    for (const auto& kv : g_eq) {
        if (cal_has_eq(kv.first)) yyjson_mut_arr_append(jloaded, yyjson_mut_int(d, kv.first));
    }
    jset_val(d, comp, "loaded", jloaded);
    jset_val(d, o, "compensation", comp);

    // Both directions (kept for the pages and exports that read them), then each apart (units.js warns only of the
    // directions a page converts).
    jset_bool(d, o, "volume_ok", vol.input_ok && vol.output_ok);
    jset_str(d, o, "volume_message", vol.message);
    jset_bool(d, o, "volume_input_ok", vol.input_ok);
    jset_str(d, o, "volume_input_message", vol.input_message);
    jset_bool(d, o, "volume_output_ok", vol.output_ok);
    jset_str(d, o, "volume_output_message", vol.output_message);
    jset_val(d, o, "volume", vol_rec_json(d, g_cal.vol_in, g_cal.vol_out));
    jset_val(d, o, "devices", dev_rec_json(d, g_cal.dev_in, g_cal.dev_out));
    jset_reply(d, o, "message", g_message, "calibration.message");
    // Each panel's reply (interfaces.md, Section 22.4): {text, level, channel}, the text tagged under its own path.
    yyjson_mut_val* msgs = yyjson_mut_obj(d);
    for (int p = 0; p < CP_COUNT; ++p) {
        const CalPanelReply& r = g_panels[p];
        yyjson_mut_val* ro = yyjson_mut_obj(d);
        jset_reply(d, ro, "text", r.text, std::string("calibration.messages.") + kPanelKeys[p] + ".text");
        jset_str(d, ro, "level", r.text.empty() ? "ok" : r.level);
        if (r.channel >= 0 && !r.text.empty()) jset_int(d, ro, "channel", r.channel);
        else jset_null(d, ro, "channel");
        jset_val(d, msgs, kPanelKeys[p], ro);
    }
    jset_val(d, o, "messages", msgs);

    if (!g_reading.valid) {
        jset_null(d, o, "reading");
    } else {
        yyjson_mut_val* ro = yyjson_mut_obj(d);
        jset_int(d, ro, "input", g_reading.input);
        jset_num(d, ro, "freq_hz", g_reading.freq_hz);
        jset_num(d, ro, "level_dbfs", g_reading.level_dbfs);
        jset_num(d, ro, "x_rms_fs", g_reading.x_rms_fs);
        jset_num(d, ro, "f1_hz", g_reading.f1_hz);
        jset_num_or_null(d, ro, "thdn_db", g_reading.thdn_db);
        jset_bool(d, ro, "clipped", g_reading.clipped);
        jset_int(d, ro, "averages", g_reading.averages);
        jset_num_or_null(d, ro, "std_error", g_reading.std_error);
        jset_str(d, ro, "at", g_reading.at);
        jset_val(d, o, "reading", ro);
    }

    jset_val(d, m, "calibration", o);
}

bool calibration_handle(const char* kind, const Msg* m) {
    if (std::strcmp(kind, "calibration") != 0) return false;
    const std::string action = mstr(m, "action", "");
    std::string say_out, err;
    CalAnswer ans;
    g_reloaded = false;
    g_reload_problems.clear();
    const char* level = "ok";
    if (!do_action(action, m, &say_out, &err, &ans)) {
        say_out = "refused: " + err;
        level = "error";
    } else {
        // what went wrong when the input filters were loaded again (the compensation's reply has it already)
        if (g_reloaded && !g_reload_problems.empty()) {
            if (action != "compensation") say_out += "; " + g_reload_problems;
            ans.warning = true;
        }
        if (ans.warning) level = "warning";
    }
    g_message = say_out;  // the last reply of any panel (calibration.message), also of an action no panel sends
    if (level != std::string("error")) {  // what changed the calibration in force, or wrote or replaced it (CAL-24)
        const std::string op = action == "file" ? mstr(m, "op", "") : "";
        if (op == "new" || op == "save" || op == "load" || op == "clear") g_unsaved = false;
        else if (op == "delete") g_unsaved = g_unsaved || mstr(m, "name", "") == g_cal.name;
        else if (action != "tone" && action != "read" && action != "file" && action != "curve_preview")
            g_unsaved = true;  // a preview changes nothing
        else if (op == "settings") g_unsaved = true;
    }
    panel_say(panel_of(action), say_out, level, ans.channel);
    G->state_dirty = true;
    if (action == "curve_from_fra" || action == "curve_csv" || action == "curve_settings" ||
        action == "compensation" || action == "file") {
        emit_view(build_view_json());
    }
    return true;
}
