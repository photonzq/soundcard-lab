// Checks of the presets (notes/framework/framework_plan.md, Sections 86.8 to 86.16; interfaces.md, Section 36): the
// settings the gateway now keeps for the pages (the FRA's and the Sweeps' forms, the Meters page's layout, the main
// page's spectrum views), the Generator's rows set by name, and the program's version. Each check prints its value, its
// reference, the error and the tolerance.
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "gw.h"
#include "json.h"
#include "modules.h"

namespace {

int g_checks = 0, g_failed = 0;

void report(bool ok, const std::string& name, const std::string& val, const std::string& ref) {
    ++g_checks;
    if (!ok) ++g_failed;
    std::printf("%-4s %s: value %s, reference %s, error %d, tolerance 0\n", ok ? "ok" : "FAIL", name.c_str(), val.c_str(),
                ref.c_str(), ok ? 0 : 1);
}

void check_text(const std::string& name, const std::string& v, const std::string& r) {
    report(v == r, name, v, r);
}

// A page message from no page, handled as the core handles a page's.
void send(const std::string& text) {
    Msg m;
    if (!msg_parse(text.data(), text.size(), &m)) {
        report(false, "message parsed: " + text, "no", "yes");
        return;
    }
    m.page = 0;
    const std::string kind = mstr(&m, "type", "");
    gw_handle(kind.c_str(), &m);
    msg_free(&m);
}

// The state's field as compact JSON ("null" when absent).
std::string field(const char* path) {
    const std::string text = gw_state_message();
    yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);
    yyjson_val* v = d ? yyjson_ptr_get(yyjson_doc_get_root(d), path) : nullptr;
    std::string out = "null";
    if (v != nullptr) {
        size_t len = 0;
        char* s = yyjson_val_write(v, 0, &len);
        if (s != nullptr) {
            out.assign(s, len);
            std::free(s);
        }
    }
    if (d) yyjson_doc_free(d);
    return out;
}

void check_kept_settings() {
    std::printf("settings the gateway keeps for the pages (plan Section 86.14)\n");
    check_text("the FRA's settings at the start: the page's defaults (method)", field("/fra_settings/method"),
               "\"stepped\"");
    send(R"({"type":"fra","action":"settings","settings":{"low_hz":50,"method":"impulse","points":7.5,
             "excitation":"x","bogus":1,"gate":{"taper_ms":0.5,"start_ms":-2}}})");
    check_text("  a number set (low_hz)", field("/fra_settings/low_hz"), "50.0");
    check_text("  a word set (method)", field("/fra_settings/method"), "\"impulse\"");
    check_text("  a whole number left as it was when not whole (points)", field("/fra_settings/points"), "20");
    check_text("  a value of the wrong kind left out (excitation)", field("/fra_settings/excitation"), "0");
    check_text("  an unknown field left out (bogus)", field("/fra_settings/bogus"), "null");
    check_text("  the gate's taper and start set inside the gate", field("/fra_settings/gate"),
               R"({"start_ms":-2.0,"end_ms":50.0,"taper_ms":0.5,"at_peak":true})");
    send(R"({"type":"fra","action":"settings","settings":{"gate":{"taper_ms":null}}})");
    check_text("  the gate's taper back to automatic (null)", field("/fra_settings/gate/taper_ms"), "null");

    check_text("the Sweeps' settings at the start: none held (null)", field("/sweep_settings"), "null");
    send(R"({"type":"sweep","action":"settings","settings":{"stimulus":"din","response":1,"reference":null,
             "levels":{"start_dbfs":-40,"stop_dbfs":0,"step_db":2},"bogus":1}})");
    check_text("  the fields given, the unknown one left out", field("/sweep_settings"),
               R"({"stimulus":"din","response":1,"reference":null,"levels":{"start_dbfs":-40,"stop_dbfs":0,"step_db":2}})");
    send(R"({"type":"sweep","action":"settings","settings":{"levels":{"start_dbfs":-20,"stop_dbfs":0,"step_db":1}}})");
    check_text("  a field given again replaces it whole, the others kept", field("/sweep_settings"),
               R"({"stimulus":"din","response":1,"reference":null,"levels":{"start_dbfs":-20,"stop_dbfs":0,"step_db":1}})");

    check_text("the Meters page's layout at the start: none held (null)", field("/meters_layout"), "null");
    send(R"({"type":"meters","layout":{"panels":[{"reading":"rms","ch":1}],"trend":{"span":60,"traces":[]},
             "harmonics":{"on":true,"tone":1,"window":"hann"},"extra":1}})");
    check_text("  the layout's fields, the unknown one left out", field("/meters_layout"),
               R"({"panels":[{"reading":"rms","ch":1}],"trend":{"span":60,"traces":[]},"harmonics":{"on":true,"tone":1,"window":"hann"}})");
    check_text("  the interval untouched by a layout", field("/meters_interval"), "0.1");

    check_text("the spectrum's views at the start: none held (null)", field("/spectrum_view"), "null");
    send(R"({"type":"spectrum_view","units":"density","band_power":{"on":true,"lo_hz":10,"hi_hz":100}})");
    check_text("  the views given", field("/spectrum_view"),
               R"({"units":"density","band_power":{"on":true,"lo_hz":10,"hi_hz":100}})");
    send(R"({"type":"spectrum_view","octave_bands":{"on":true,"bands":6}})");
    check_text("  another view added, the first kept", field("/spectrum_view"),
               R"({"units":"density","band_power":{"on":true,"lo_hz":10,"hi_hz":100},"octave_bands":{"on":true,"bands":6}})");
}

void check_rows() {
    std::printf("the Generator's rows set by name (plan Section 86.14)\n");
    check_text("no row added at the start", field("/generator/added"), "[]");
    send(R"({"type":"generator_rows","action":"set","rows":["source2","tone1","bogus","tone0","source2"]})");
    check_text("the rows named become the rows added, in their order, once each", field("/generator/added"),
               R"(["source2","tone1"])");
    check_text("  the rows shown: the inputs, the tone generator, those added, the FRA stimulus",
               field("/generator/rows"), R"(["source6","source7","tone0","source2","tone1","fra"])");
    send(R"({"type":"generator_rows","action":"set","rows":["tone3"]})");
    check_text("a second list replaces the first", field("/generator/added"), R"(["tone3"])");
    send(R"({"type":"generator_rows","action":"set","rows":[]})");
    check_text("an empty list leaves no row added", field("/generator/added"), "[]");
}

void check_version() {
    std::printf("the program's version (plan Section 86.14)\n");
    const std::string v = SCM_PROGRAM_VERSION;
    report(!v.empty(), "the gateway knows its version (" + v + ")", v.empty() ? "empty" : "set", "set");
}

}  // namespace

int main() {
    gw_init(30.0);
    gw_lock();  // every part's function runs with the lock held
    check_kept_settings();
    check_rows();
    check_version();
    gw_unlock();
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    return g_failed ? 1 : 0;
}
