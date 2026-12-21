// Checks of the gateway's modulation part (genmod.cpp; notes/framework/interfaces.md, Section 42; framework_plan.md,
// Section 105):
//   - a part read from a page's JSON, and the values it refuses;
//   - a setting checked for a row: a row taking itself, a DC row, PM on a row without a carrier, a modulating frequency
//     out of range, an input channel out of range, the FRA's row;
//   - loops of rows taking one another;
//   - code 88's arguments: each part's depth, frequency, phase in radians and band (0.45 fs - f_c), and its packing
//     kind + 16 from + 256 shape + 65536 src + 2^24 ring; on a wave's row (framework_plan.md, Section 129) a non-sine
//     own modulator in the amplitude part takes half of 0.45 fs, at most 0.45 fs - f_c, and another row or an input
//     there its stated band (at most 0.45 fs) or, not stated, half of 0.45 fs;
//   - the band rule's highest line at -140 dBc for PM and FM by a sine, which must reach the orders of the plan's
//     Table 229 (beta 1: 7, beta 10: 23, beta 100: 126), for AM by a sine and a square, on a wave's row with the square
//     in half the band, and for AM by another row with a stated band;
//   - the page message "genmod" through gw_handle without an engine: the setting kept and said so, a refusal, off.
// Each check prints ok or FAIL, its name, the value, the reference, the error and the tolerance; at the end the number
// that failed. Exit code 1 if any failed.
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

#include "defaults.h"
#include "generator.h"
#include "genmod.h"
#include "gw.h"
#include "modules.h"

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

static void check_starts(const std::string& name, const std::string& v, const std::string& prefix) {
    const bool ok = v.compare(0, prefix.size(), prefix) == 0;
    report(ok, name, "\"" + v + "\"", "starting \"" + prefix + "\"", ok ? 0 : 1, 0);
}

static GmPart part(const char* json, bool angle, std::string* why) {
    yyjson_doc* d = yyjson_read(json, std::strlen(json), 0);
    GmPart p;
    why->clear();
    if (!gm_read_part(d ? yyjson_doc_get_root(d) : nullptr, angle, &p, why)) p.type = "refused";
    if (d) yyjson_doc_free(d);
    return p;
}

static GmSetting setting(const char* am, const char* angle) {
    std::string why;
    GmSetting s;
    s.am = part(am, false, &why);
    s.angle = part(angle, true, &why);
    return s;
}

static void parts() {
    std::printf("A part read from a page's JSON\n");
    std::string why;
    GmPart p = part(R"({"type":"am","source":"own","shape":"square","depth":0.3,"freq":100,"phase_deg":45})", false, &why);
    check_str("AM: type", p.type, "am");
    check_str("AM: shape", p.shape, "square");
    check_num("AM: depth", p.depth, 0.3, 0);
    check_num("AM: phase", p.phase_deg, 45, 0);
    p = part("null", true, &why);
    check_str("null: off", p.type, "off");
    p = part(R"({"type":"fm","source":"row","row":"source2","depth":900})", true, &why);
    check_str("FM by a row: source", p.source, "row");
    check_str("FM by a row: row", p.row, "source2");
    p = part(R"({"type":"pm","shape":"saw"})", true, &why);
    check_str("a shape it does not know: refused", p.type, "refused");
    check_str("... and why", why, "the shape is not sine, triangle, square or sawtooth");
    p = part(R"({"type":"fm"})", false, &why);
    check_str("FM in the AM part: refused", p.type, "refused");
    p = part(R"({"type":"am","source":"input","input":2,"depth":0.5,"band_hz":3000})", false, &why);
    check_num("AM by an input: its stated band, Hz", p.band_hz, 3000, 0);
    p = part(R"({"type":"am","source":"row","row":"tone1","depth":0.5})", false, &why);
    check_num("AM by a row: no band stated (0)", p.band_hz, 0, 0);
}

static void checks() {
    std::printf("A setting checked for a row\n");
    const double fs = 48000.0;
    check_str("good: a tone with AM and FM", gm_check("tone1", setting(R"({"type":"am","depth":0.5,"freq":10})",
                                                                           R"({"type":"fm","depth":50,"freq":5})"),
                                                    fs, 1000.0, "tone"),
              "");
    check_str("a row taking itself", gm_check("source2", setting(R"({"type":"am","source":"row","row":"source2","depth":1})",
                                                                     "null"), fs, 0.0, "white"),
              "AM: a row cannot modulate itself");
    check_str("a DC row", gm_check("source1", setting(R"({"type":"am","depth":0.5,"freq":10})", "null"), fs, 0.0, "dc"),
              "a DC row is not modulated");
    check_str("PM on noise", gm_check("source1", setting("null", R"({"type":"pm","depth":1,"freq":10})"), fs, 0.0, "pink"),
              "PM and FM need a carrier: a tone, a wave or a table played as one cycle");
    check_starts("a modulating frequency at fs/2", gm_check("tone0", setting(R"({"type":"am","depth":0.5,"freq":24000})",
                                                                               "null"), fs, 1000.0, "tone"),
                 "AM: the modulating frequency must lie above 0 and below 24000 Hz");
    check_starts("FM deviation above fs/2", gm_check("tone0", setting("null", R"({"type":"fm","depth":30000,"freq":10})"),
                                                     fs, 1000.0, "tone"),
                 "FM: the deviation is above half the rate");
    check_starts("the FRA's row", gm_check("fra", setting(R"({"type":"am","depth":0.5,"freq":10})", "null"), fs, 1000.0,
                                           "tone"),
                 "no row fra to modulate");
    check_str("input channel 65", gm_check("tone0", setting(R"({"type":"am","source":"input","input":65,"depth":0.5})",
                                                             "null"), fs, 1000.0, "tone"),
              "AM: the input channel must lie from 1 to 64");
    check_str("AM by a row with a band of -5 Hz",
              gm_check("source0", setting(R"({"type":"am","source":"row","row":"tone1","depth":0.5,"band_hz":-5})",
                                          "null"), fs, 1000.0, "wave"),
              "AM: the modulating signal's band is not a number 0 or more");
}

static void loops() {
    std::printf("Loops of rows\n");
    std::vector<std::pair<std::string, GmSetting>> rows = {
        {"source0", setting(R"({"type":"am","source":"row","row":"source1","depth":1})", "null")},
        {"source1", setting("null", R"({"type":"pm","source":"row","row":"tone2","depth":1})")}};
    check_num("a chain: no loop (0)", gm_loop(rows) ? 1 : 0, 0, 0);
    rows.push_back({"tone2", setting(R"({"type":"am","source":"row","row":"source0","depth":1})", "null")});
    check_num("source0 <- source1 <- tone2 <- source0: a loop (1)", gm_loop(rows) ? 1 : 0, 1, 0);
}

static void command() {
    std::printf("Code 88's arguments\n");
    std::vector<double> args;
    std::vector<int64_t> iargs;
    const GmSetting s = setting(R"({"type":"dsb","source":"own","shape":"sawtooth","depth":0.25,"freq":7,"phase_deg":90})",
                                R"({"type":"pm","source":"input","input":3,"ring":"raw","depth":2})");
    gm_command(s, 48000.0, 1000.0, false, &args, &iargs);
    check_num("AM depth", args[0], 0.25, 0);
    check_num("AM frequency", args[1], 7, 0);
    check_num("AM phase, rad", args[2], 3.14159265358979323846 / 2, 1e-15);
    check_num("AM band, 0.45 fs - f_c", args[3], 0.45 * 48000 - 1000, 1e-9);
    check_num("PM depth", args[4], 2, 0);
    check_num("PM band (an input: none)", args[7], 0, 0);
    check_num("AM packed: dsb 2 + 16 own 0 + 256 sawtooth 3", static_cast<double>(iargs[0]), 2 + 256 * 3, 0);
    check_num("PM packed: pm 1 + 16 input 2 + 65536 channel 2 + 2^24 raw",
              static_cast<double>(iargs[1]), 1 + 16 * 2 + 65536 * 2 + 16777216.0, 0);
    const GmSetting r = setting(R"({"type":"am","source":"row","row":"source3","depth":1})", "null");
    gm_command(r, 48000.0, 0.0, false, &args, &iargs);
    check_num("AM by row source3 (the engine's row 7)", static_cast<double>(iargs[0]), 1 + 16 * 1 + 65536 * 7, 0);
    check_num("AM by a row, no band stated: half of 0.45 fs", args[3], 0.225 * 48000, 1e-9);
    // a wave's row (plan Section 129): the amplitude part's band shared with the wave's harmonics
    gm_command(s, 48000.0, 1000.0, true, &args, &iargs);
    check_num("a wave of 1000 Hz, AM by a sawtooth: half of 0.45 fs", args[3], 0.225 * 48000, 1e-9);
    gm_command(s, 48000.0, 15000.0, true, &args, &iargs);
    check_num("a wave of 15 kHz, AM by a sawtooth: 0.45 fs - f_c, below the half", args[3], 0.45 * 48000 - 15000, 1e-9);
    const GmSetting sine = setting(R"({"type":"am","depth":1,"freq":5003})", "null");
    gm_command(sine, 48000.0, 997.0, true, &args, &iargs);
    check_num("a wave of 997 Hz, AM by a sine: 0.45 fs - f_c, as before", args[3], 0.45 * 48000 - 997, 1e-9);
    const GmSetting stated = setting(R"({"type":"am","source":"input","input":1,"depth":1,"band_hz":3000})", "null");
    gm_command(stated, 48000.0, 1000.0, true, &args, &iargs);
    check_num("AM by an input with the band 3000 Hz stated", args[3], 3000, 0);
    const GmSetting wide = setting(R"({"type":"am","source":"input","input":1,"depth":1,"band_hz":40000})", "null");
    gm_command(wide, 48000.0, 1000.0, true, &args, &iargs);
    check_num("AM by an input with the band 40 kHz stated: at most 0.45 fs", args[3], 0.45 * 48000, 1e-9);
}

static void band_rule() {
    std::printf("The band rule at -140 dBc\n");
    const double fs = 48000.0, fc = 1000.0, fm = 100.0;
    struct Case {
        double beta;
        int n;
    } cases[] = {{1.0, 7}, {10.0, 23}, {100.0, 126}};
    for (const Case& c : cases) {
        char am[8] = "null", pm[128], fmj[128];
        std::snprintf(pm, sizeof(pm), R"({"type":"pm","depth":%g,"freq":%g})", c.beta, fm);
        std::snprintf(fmj, sizeof(fmj), R"({"type":"fm","depth":%g,"freq":%g})", c.beta * fm, fm);
        char name[96];
        std::snprintf(name, sizeof(name), "PM, beta %g: f_c + N f_m (Table 229: N = %d)", c.beta, c.n);
        check_num(name, gm_top_line(setting(am, pm), fs, fc, false), fc + c.n * fm, 0);
        std::snprintf(name, sizeof(name), "FM, deviation %g f_m: the same", c.beta);
        check_num(name, gm_top_line(setting(am, fmj), fs, fc, false), fc + c.n * fm, 0);
    }
    check_num("AM by a sine at 100 Hz: f_c + f_m",
              gm_top_line(setting(R"({"type":"am","depth":0.3,"freq":100})", "null"), fs, fc, false), fc + fm, 0);
    // a square at 1300 Hz on 5000 Hz: 12 harmonics below the band 21600 - 5000 = 16600 Hz, the 11th the last odd one
    check_num("AM by a square at 1300 Hz on 5000 Hz: its 11th harmonic",
              gm_top_line(setting(R"({"type":"am","shape":"square","depth":0.5,"freq":1300})", "null"), fs, 5000.0,
                          false),
              5000.0 + 11 * 1300.0, 0);
    // on a wave's row the square takes half of 0.45 fs, 10 800 Hz: 8 harmonics, the 7th the last odd one
    check_num("AM by a square at 1300 Hz on a wave of 1000 Hz: its 7th harmonic",
              gm_top_line(setting(R"({"type":"am","shape":"square","depth":0.5,"freq":1300})", "null"), fs, fc, true),
              fc + 7 * 1300.0, 0);
    check_num("AM by another row: not checked (NaN)",
              gm_top_line(setting(R"({"type":"am","source":"row","row":"tone1","depth":0.5})", "null"), fs, fc, false),
              NAN, 0);
    check_num("AM by another row with the band 3000 Hz stated: f_c + 3000",
              gm_top_line(setting(R"({"type":"am","source":"row","row":"tone1","depth":0.5,"band_hz":3000})", "null"),
                          fs, fc, true),
              fc + 3000.0, 0);
}

static yyjson_doc* g_state = nullptr;
static yyjson_val* gen_state_now() {
    if (g_state) yyjson_doc_free(g_state);
    gw_lock();
    const std::string text = gw_state_message();
    gw_unlock();
    g_state = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    return g_state ? yyjson_obj_get(yyjson_doc_get_root(g_state), "generator") : nullptr;
}

static std::string sget(yyjson_val* o, const char* path) {
    yyjson_val* v = o;
    std::string p = path;
    size_t start = 0;
    while (v && start <= p.size()) {
        const size_t dot = p.find('.', start);
        const std::string key = p.substr(start, dot == std::string::npos ? std::string::npos : dot - start);
        v = yyjson_obj_get(v, key.c_str());
        if (dot == std::string::npos) break;
        start = dot + 1;
    }
    return v && yyjson_is_str(v) ? yyjson_get_str(v) : "";
}

static void handle(const std::string& json) {
    Msg m;
    if (!msg_parse(json.data(), json.size(), &m)) {
        report(false, "message parsed: " + json, "no", "yes", 1, 0);
        return;
    }
    m.page = 1;
    gw_lock();
    gw_handle("genmod", &m);
    gw_unlock();
    msg_free(&m);
}

static void messages() {
    std::printf("The page message \"genmod\" without an engine\n");
    handle(R"({"type":"genmod","slot":"tone1","am":{"type":"am","depth":0.4,"freq":20},"angle":{"type":"off"}})");
    yyjson_val* g = gen_state_now();
    check_str("kept: its AM type", sget(g, "modulation.tone1.am.type"), "am");
    check_str("kept: said so", sget(g, "modulation_messages.tone1"), "kept; sent when the engine has an output stream");
    handle(R"({"type":"genmod","slot":"tone2","am":{"type":"am","source":"input","input":1,"depth":0.4,"band_hz":2500}})");
    g = gen_state_now();
    yyjson_val* b = g ? yyjson_obj_get(yyjson_obj_get(yyjson_obj_get(yyjson_obj_get(g, "modulation"), "tone2"), "am"),
                                       "band_hz") : nullptr;
    check_num("the state carries the stated band, Hz", b && yyjson_is_num(b) ? yyjson_get_num(b) : -1.0, 2500, 0);
    handle(R"({"type":"genmod","slot":"tone2","action":"off"})");
    handle(R"({"type":"genmod","slot":"tone1","am":{"type":"am","source":"row","row":"tone1","depth":1}})");
    g = gen_state_now();
    check_str("refused: a row taking itself", sget(g, "modulation_messages.tone1"),
              "refused: AM: a row cannot modulate itself; the previous setting stays");
    check_str("refused: the previous setting stays", sget(g, "modulation.tone1.am.source"), "own");
    handle(R"({"type":"genmod","slot":"tone1","action":"off"})");
    g = gen_state_now();
    check_str("off: the row has no setting any more", sget(g, "modulation.tone1.am.type"), "");
    check_str("off: said so", sget(g, "modulation_messages.tone1"), "off");
}

int main() {
    json_store_init(&G->store);
    G->have_state = false;
    G->stream = nullptr;
    G->results = nullptr;
    G->devices = nullptr;
    G->running = true;
    gen_init();
    genfilter_init();
    parts();
    checks();
    loops();
    command();
    band_rule();
    messages();
    std::printf("%d of %d checks failed\n", g_failed, g_checks);
    return g_failed == 0 ? 0 : 1;
}
