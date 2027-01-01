// Checks of the presets (notes/framework/framework_plan.md, Sections 86.8 to 86.16; interfaces.md, Section 36): the
// settings the gateway now keeps for the pages (the FRA's and the Sweeps' forms, the Meters page's layout, the main
// page's spectrum views), the Generator's rows set by name, and the program's version. Each check prints its value, its
// reference, the error and the tolerance.
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

#include "engine_link.h"
#include "record_files.h"
#include "gw.h"
#include "json.h"
#include "modules.h"
#include "calibration.h"
#include "preset.h"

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
    // the excitation's margins beyond the band (fra_impulse_review.md, finding 1, option B)
    send(R"({"type":"fra","action":"settings","settings":{"excite_below_oct":1,"excite_above_oct":0.5}})");
    check_text("  the margins below and above the band set",
               field("/fra_settings/excite_below_oct") + " " + field("/fra_settings/excite_above_oct"), "1.0 0.5");
    send(R"({"type":"fra","action":"settings","settings":{"excite_below_oct":0,"excite_above_oct":0}})");
    send(R"({"type":"fra","action":"settings","settings":{"gate":{"taper_ms":null}}})");
    check_text("  the gate's taper back to automatic (null)", field("/fra_settings/gate/taper_ms"), "null");
    send(R"({"type":"fra","action":"settings","settings":{"fit":{"mode":"fixed","poles":6,"k":2.5,"floor":"x"}}})");
    check_text("  the curve fit's settings set inside fit, one of the wrong kind left out (floor)",
               field("/fra_settings/fit"),
               R"({"mode":"fixed","poles":6,"zeros":20,"test":"chi2","k":2.5,"s0":2.0,"weights":"snr","floor":0.003,)"
               R"("delay_mode":"fitted","delay":0.0,"stable":true})");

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
    send(R"({"type":"spectrum_view","level_axis":"linear","sg_level_axis":"db"})");
    check_text("  the two level axes kept beside them (plan Section 96)", field("/spectrum_view"),
               R"({"units":"density","band_power":{"on":true,"lo_hz":10,"hi_hz":100},"octave_bands":{"on":true,"bands":6},"level_axis":"linear","sg_level_axis":"db"})");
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

// ---- the preset part (preset.h; plan Sections 86.9 to 86.12) -------------------------------------------------------

std::vector<uint32_t> g_codes;  // the engine commands sent, by code
// The stand-in engine: every command done ("ok"), each code recorded.
void stand_in(uint32_t code, uint32_t, const std::vector<double>&, const std::vector<int64_t>&, const char*, CmdResult* out) {
    g_codes.push_back(code);
    out->status = CS_DONE;
    out->result_code = 0;
    std::snprintf(out->reply, sizeof(out->reply), "ok");
}
int sent(uint32_t code) {
    int n = 0;
    for (uint32_t c : g_codes) n += c == code;
    return n;
}

// The streams the loader checks against: an input and an output of 2 channels at the rate given, running.
void set_streams(uint32_t rate) {
    std::memset(&G->state, 0, sizeof(G->state));
    G->state.stream_count = 2;
    StreamStatus& in = G->state.streams[0];
    in.in_use = 1;
    in.direction = DIR_CAPTURE;
    in.sample_rate = rate;
    in.channels = 2;
    in.stream_state = ST_RUNNING;
    std::snprintf(in.device_name, sizeof(in.device_name), "Analog 1/2 (3- E2x2)");
    StreamStatus& out = G->state.streams[1];
    out.in_use = 1;
    out.direction = DIR_RENDER;
    out.sample_rate = rate;
    out.channels = 2;
    out.stream_state = ST_RUNNING;
    std::snprintf(out.device_name, sizeof(out.device_name), "Playback 1/2 (3- E2x2)");
    G->have_state = true;
}

std::string jfield(yyjson_val* root, const char* path) {
    yyjson_val* v = root ? yyjson_ptr_get(root, path) : nullptr;
    if (v == nullptr) return "null";
    size_t len = 0;
    char* s = yyjson_val_write(v, 0, &len);
    std::string out = s ? std::string(s, len) : "null";
    std::free(s);
    return out;
}

int count_kind(const std::vector<PresetLine>& lines, const char* kind) {
    int n = 0;
    for (const PresetLine& l : lines) n += l.kind == kind;
    return n;
}
bool has_line(const std::vector<PresetLine>& lines, const char* kind, const std::string& part) {
    for (const PresetLine& l : lines)
        if (l.kind == kind && l.text.find(part) != std::string::npos) return true;
    return false;
}

std::vector<PresetLine> load_text(const std::string& text, std::vector<std::string> sections = {},
                                  bool start_outputs = true) {
    yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);
    PresetLoad how;
    how.sections = std::move(sections);
    how.start_outputs = start_outputs;
    how.name = "check";
    std::vector<PresetLine> lines = preset_load(d ? yyjson_doc_get_root(d) : nullptr, how);
    if (d) yyjson_doc_free(d);
    return lines;
}

void check_build_and_round_trip() {
    std::printf("a preset built from the state and loaded back (plan Sections 86.9 to 86.12)\n");
    gw_set_command_hook(stand_in);
    set_streams(48000);
    // the harmonics setup of Section 86.9 through the lock-in's own messages
    send(R"({"type":"lockin","index":0,"action":"set","rate":100,"means":2,"settings":{"input":"single","a":0,
             "ref":"generator","ref_index":0,"harmonic":1,"poles":4,"tau":0.1,"ratio_to":-1}})");
    send(R"({"type":"lockin","index":1,"action":"set","settings":{"input":"single","a":1,"ref":"generator",
             "ref_index":0,"harmonic":2,"poles":4,"tau":0.1,"ratio_to":0}})");
    const std::string text = preset_text("round trip", "a note");
    yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);
    yyjson_val* r = d ? yyjson_doc_get_root(d) : nullptr;
    check_text("the file's format and version", jfield(r, "/format") + " " + jfield(r, "/version"),
               "\"soundcard-preset\" 1");
    check_text("  its name and note", jfield(r, "/name") + " " + jfield(r, "/note"), "\"round trip\" \"a note\"");
    check_text("  no paths section in a saved preset", jfield(r, "/sections/paths"), "null");
    check_text("  the input's device by name", jfield(r, "/sections/audio_interface/input/name"),
               "\"Analog 1/2 (3- E2x2)\"");
    check_text("  demodulator 1 on tone 1 (numbers from 1)", jfield(r, "/sections/lockin/demods/0/ref_index"), "1");
    check_text("  demodulator 2 on input 2, its ratio to demodulator 1",
               jfield(r, "/sections/lockin/demods/1/a") + " " + jfield(r, "/sections/lockin/demods/1/ratio_to"), "2 1");
    check_text("  demodulator 3 with no ratio (null)", jfield(r, "/sections/lockin/demods/2/ratio_to"), "null");
    check_text("  the Generator's tone 1 by its row name, its outputs as a list",
               jfield(r, "/sections/generator/signals/Tone 1/outputs"), "[1,2]");
    check_text("  a source's variant by name (Source 1, a square wave)",
               jfield(r, "/sections/generator/signals/Source 1/shape"), "\"square\"");
    check_text("  the FRA's excitation by name", jfield(r, "/sections/fra/excitation"), "\"log sweep\"");
    check_text("  the scope's trigger input from 1", jfield(r, "/sections/scope/channel"), "1");
    // change the lock-in, then load the preset back
    send(R"({"type":"lockin","index":1,"action":"set","settings":{"harmonic":5,"ratio_to":-1}})");
    g_codes.clear();
    const std::vector<PresetLine> lines = load_text(text, {"lockin"});
    check_text("loading the lock-in's section brings demodulator 2 back: harmonic 2, ratio to demodulator 1",
               field("/lockin/demods/1/harmonic") + " " + field("/lockin/demods/1/ratio_to"), "2 0");
    report(sent(CMD_LOCKIN_SET) == 2 && sent(CMD_PLL_OFF) == 2 && sent(CMD_LOCKIN_STATS) == 1,
           "  the commands: statistics once, the two PLLs off, two demodulators set (sets)",
           std::to_string(sent(CMD_LOCKIN_SET)), "2");
    report(count_kind(lines, "skipped") == 0, "  nothing skipped (skipped lines)",
           std::to_string(count_kind(lines, "skipped")), "0");
    {  // every section but the interface loaded back: the builder writes no field the loader does not know
        const std::vector<PresetLine> all =
            load_text(text, {"input_controls", "input_filter", "generator", "scope", "spectrum", "spectrogram",
                             "measurements", "lockin", "meters", "fra", "sweeps", "impedance"});
        int unknown_fields = 0;
        for (const PresetLine& l : all)
            if (l.kind == "skipped" && l.text.find("is not one this program knows") != std::string::npos) {
                ++unknown_fields;
                std::printf("    %s\n", l.text.c_str());
            }
        report(unknown_fields == 0, "  every section loaded back: no field the loader does not know (lines)",
               std::to_string(unknown_fields), "0");
    }
    report(has_line(lines, "note", "Tone 1, which does not play"), "  a note that tone 1 does not play (1 = yes)",
           has_line(lines, "note", "Tone 1, which does not play") ? "1" : "0", "1");
    if (d) yyjson_doc_free(d);
}

void check_partial_and_skips() {
    std::printf("partial files and what a load skips (plan Sections 86.9 and 86.12, Table 202)\n");
    const std::string before = field("/lockin/demods");
    std::vector<PresetLine> lines = load_text(R"({"format":"soundcard-preset","version":1,
        "sections":{"fra":{"low_hz":70,"reference":2}}})");
    check_text("a file with an FRA section sets the FRA (low_hz, mode, reference from 0)",
               field("/fra_settings/low_hz") + " " + field("/fra_settings/mode") + " " + field("/fra_settings/reference"),
               "70.0 \"pair\" 1");
    check_text("  and leaves the lock-in as it was", field("/lockin/demods") == before ? "same" : "changed", "same");
    set_streams(44100);
    lines = load_text(R"({"format":"soundcard-preset","version":1,"sections":{
        "lockin":{"demods":[null,{"on":true,"ref":"oscillator","freq_hz":3000,"harmonic":8,"a":1},
                            {"on":true,"ref":"oscillator","freq_hz":1000,"harmonic":1,"a":3}]},
        "generator":{"signals":{"Tone 1":{"freq_hz":30000,"dbfs":-20,"outputs":[1],"on":true},
                                "Source 9":{"kind":"wave"},"Source 2":{"kind":"wave","freq":1000,"outputs":[3]}}},
        "bogus":{}}})");
    report(has_line(lines, "skipped", "harmonic 8 of 3 kHz, 24 kHz is not below half the rate (22.05 kHz)"),
           "a harmonic at or above half the input's rate: the demodulator skipped (1 = said so)",
           has_line(lines, "skipped", "harmonic 8 of 3 kHz") ? "1" : "0", "1");
    report(has_line(lines, "skipped", "input A 3 is not among the 2 there are"),
           "an input the device lacks: the demodulator skipped (1 = said so)",
           has_line(lines, "skipped", "input A 3") ? "1" : "0", "1");
    report(has_line(lines, "skipped", "Tone 1 skipped: its frequency 30 kHz is not below half the rate"),
           "a tone at or above half the output's rate: skipped (1 = said so)",
           has_line(lines, "skipped", "Tone 1 skipped") ? "1" : "0", "1");
    report(has_line(lines, "skipped", "output 3 is not among the 2 the output has"),
           "an output the device lacks: the source skipped (1 = said so)",
           has_line(lines, "skipped", "output 3") ? "1" : "0", "1");
    report(has_line(lines, "skipped", "no tone or source \"Source 9\""), "a row that does not exist: skipped (1 = said so)",
           has_line(lines, "skipped", "Source 9") ? "1" : "0", "1");
    report(has_line(lines, "skipped", "Section bogus skipped"), "an unknown section: skipped and named (1 = said so)",
           has_line(lines, "skipped", "bogus") ? "1" : "0", "1");
    check_text("  demodulator 1, null in the file, left as it was", field("/lockin/demods/0/harmonic"), "1");
    // Section 86.12's example: a demodulator on a Generator tone, its harmonic checked against the tone's frequency
    send(R"({"type":"tone","on":false,"freq_hz":3000,"dbfs":-20})");
    lines = load_text(R"({"format":"soundcard-preset","version":1,"sections":{
        "lockin":{"demods":[null,null,null,null,null,null,null,
                            {"on":true,"ref":"generator","ref_index":1,"harmonic":8,"a":1}]}}})");
    report(has_line(lines, "skipped", "harmonic 8 of Tone 1's 3 kHz, 24 kHz is not below half the rate (22.05 kHz)"),
           "a harmonic of a Generator tone at or above half the input's rate: the demodulator skipped (1 = said so)",
           has_line(lines, "skipped", "harmonic 8 of Tone 1's 3 kHz") ? "1" : "0", "1");
    // a member without `on` keeps the demodulator's on state, as every field the file leaves out (Section 86.9)
    send(R"({"type":"lockin","index":0,"action":"set","settings":{"tau":0.1}})");  // demodulator 1 on
    lines = load_text(R"({"format":"soundcard-preset","version":1,"sections":{
        "lockin":{"demods":[{"tau":0.2}]}}})");
    check_text("a demodulator member without on keeps it on, its tau set",
               field("/lockin/demods/0/on") + " " + field("/lockin/demods/0/tau"), "true 0.2");
    // an item off in the file: off, its settings kept by the gateway for its next Set (plan Section 86.17)
    send(R"({"type":"lockin","index":5,"action":"off"})");
    send(R"({"type":"lockin","index":1,"action":"pll_off"})");
    lines = load_text(R"({"format":"soundcard-preset","version":1,"sections":{
        "lockin":{"plls":[null,{"on":false,"bandwidth":5}],
                  "demods":[null,null,null,null,null,{"on":false,"tau":0.3,"harmonic":3}]}}})");
    check_text("a demodulator off in the file: off, its tau and harmonic kept",
               field("/lockin/demods/5/on") + " " + field("/lockin/demods/5/tau") + " " +
                   field("/lockin/demods/5/harmonic"),
               "false 0.3 3");
    check_text("a PLL off in the file: off, its bandwidth kept",
               field("/lockin/plls/1/on") + " " + field("/lockin/plls/1/bandwidth"), "false 5.0");
    set_streams(48000);
    lines = load_text(R"({"format":"soundcard-preset","version":1,"sections":{
        "audio_interface":{"input":{"name":"Missing interface","mode":"exclusive","rate":48000}}}})");
    report(has_line(lines, "skipped", "the input device \"Missing interface\" is not present"),
           "a device not present: the audio interface skipped, the rest checked against the one in use (1 = said so)",
           has_line(lines, "skipped", "Missing interface") ? "1" : "0", "1");
}

// The highest overlap the spectrum takes, 31/32 (framework_plan.md, Section 132): a message above it is refused whole,
// with the reason in spectrum.message; 31/32 itself is taken; a preset's overlap above it is left out with a note while
// the section's other settings load.
void check_overlap_limit() {
    std::printf("the spectrum's highest overlap, 96.875 %% (plan Section 132)\n");
    send(R"({"type":"spectrum","nfft":8192,"overlap":0.5})");
    send(R"({"type":"spectrum","nfft":4096,"overlap":0.9999})");
    check_text("overlap 0.9999: the whole message refused (nfft and overlap as they were)",
               field("/spectrum/nfft") + " " + field("/spectrum/overlap"), "8192 0.5");
    report(field("/spectrum/message").find("refused: overlap 99.99 %") != std::string::npos,
           "  the reason in spectrum.message (1 = said so)", field("/spectrum/message"),
           "\"refused: overlap 99.99 %; the spectrum takes 0 to 96.875 %, a hop of at least 1/32 of the FFT length\"");
    send(R"({"type":"spectrum","overlap":-0.1})");
    check_text("overlap -0.1: refused, the overlap as it was", field("/spectrum/overlap"), "0.5");
    send(R"({"type":"spectrum","overlap":0.96875})");
    check_text("overlap 0.96875, the pages' highest: taken", field("/spectrum/overlap"), "0.96875");
    std::vector<PresetLine> lines = load_text(R"({"format":"soundcard-preset","version":1,
        "sections":{"spectrum":{"nfft":16384,"overlap":0.99}}})");
    report(has_line(lines, "note", "the overlap left as it is: 0.99 is outside 0 to 0.96875"),
           "a preset's overlap 0.99: left out with a note (1 = said so)",
           has_line(lines, "note", "the overlap left as it is") ? "1" : "0", "1");
    check_text("  the section's other settings loaded, the overlap as it was",
               field("/spectrum/nfft") + " " + field("/spectrum/overlap"), "16384 0.96875");
    send(R"({"type":"spectrum","nfft":8192,"overlap":0.5})");
}

// The spectrogram's row limit and combining (framework_plan.md, Section 156.7): a message sets them, values outside the
// lists are left out, and a preset saves them and loads them back.
void check_sgram_row_limit() {
    std::printf("the spectrogram's row limit and combining (plan Section 156.7)\n");
    gw_set_command_hook(stand_in);
    set_streams(48000);
    const auto both = [] { return field("/spectrogram/max_rows") + " " + field("/spectrogram/combine"); };
    check_text("the defaults: at most 100 rows a second, the power mean", both(), "100 \"mean\"");
    send(R"({"type":"spectrogram","max_rows":25,"combine":"peak"})");
    check_text("max_rows 25 and combine peak: taken", both(), "25 \"peak\"");
    send(R"({"type":"spectrogram","max_rows":37,"combine":"median"})");
    check_text("max_rows 37 and combine median: left out, the settings as they were", both(), "25 \"peak\"");
    const std::string text = preset_text("rows", "");
    yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);
    yyjson_val* r = d ? yyjson_doc_get_root(d) : nullptr;
    check_text("  a preset saves them in its spectrogram section",
               jfield(r, "/sections/spectrogram/max_rows") + " " + jfield(r, "/sections/spectrogram/combine"),
               "25 \"peak\"");
    if (d) yyjson_doc_free(d);
    send(R"({"type":"spectrogram","max_rows":100,"combine":"mean"})");
    load_text(text, {"spectrogram"});
    check_text("  and loads them back", both(), "25 \"peak\"");
    send(R"({"type":"spectrogram","max_rows":100,"combine":"mean"})");
}

// How the meters read their peaks (framework_plan.md, Section 155.11): the Meters page's message sets it, a value outside
// the three is left out, and a preset saves it in its meters section and loads it back; a preset's unknown value is
// skipped and said.
void check_meters_peaks() {
    std::printf("how the meters read their peaks (plan Section 155.11)\n");
    gw_set_command_hook(stand_in);
    set_streams(48000);
    check_text("the default: four points a frame and a parabola", field("/meters_peaks"), "\"oversample\"");
    send(R"({"type":"meters","peaks":"parabola"})");
    check_text("peaks parabola: taken", field("/meters_peaks"), "\"parabola\"");
    send(R"({"type":"meters","peaks":"fast"})");
    check_text("peaks fast: left out, the setting as it was", field("/meters_peaks"), "\"parabola\"");
    const std::string text = preset_text("peaks", "");
    yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);
    yyjson_val* r = d ? yyjson_doc_get_root(d) : nullptr;
    check_text("  a preset saves it in its meters section", jfield(r, "/sections/meters/peaks"), "\"parabola\"");
    if (d) yyjson_doc_free(d);
    send(R"({"type":"meters","peaks":"samples"})");
    load_text(text, {"meters"});
    check_text("  and loads it back", field("/meters_peaks"), "\"parabola\"");
    const std::vector<PresetLine> lines =
        load_text(R"({"format":"soundcard-preset","version":1,"sections":{"meters":{"peaks":"fast"}}})", {"meters"});
    report(has_line(lines, "skipped", "peaks skipped"), "  a preset's unknown method: skipped and said (1 = yes)",
           has_line(lines, "skipped", "peaks skipped") ? "1" : "0", "1");
    check_text("  the setting as it was", field("/meters_peaks"), "\"parabola\"");
    send(R"({"type":"meters","peaks":"oversample"})");
}

// A generator row's outputs (framework_plan.md, Section 119): an empty list is no output, mask 0, and "all" the full
// mask; saved, mask 0 is an empty list and the full mask "all". The FRA's outputs take an empty list as well since it
// became the FRA's external mode, no output ticked (Section 176.11), and save it back as one.
void check_no_output_rows() {
    std::printf("a generator row on no output, and on every output\n");
    gw_set_command_hook(stand_in);
    set_streams(48000);
    std::vector<PresetLine> lines = load_text(R"({"format":"soundcard-preset","version":1,"sections":{
        "generator":{"signals":{"Tone 1":{"freq_hz":1000,"dbfs":-20,"outputs":[],"on":false},
                                "Source 2":{"kind":"wave","freq":500,"outputs":"all","on":false}}}}})");
    check_text("tone 1 with an empty list: mask 0, no output", field("/tone/channels"), "0");
    check_text("source 2 with \"all\": the full mask", field("/sources/1/channels"), "4294967295");
    report(count_kind(lines, "skipped") == 0, "  nothing skipped (skipped lines)",
           std::to_string(count_kind(lines, "skipped")), "0");
    const std::string text = preset_text("no output", "");
    yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);
    yyjson_val* r = d ? yyjson_doc_get_root(d) : nullptr;
    check_text("saved: tone 1 on no output as an empty list", jfield(r, "/sections/generator/signals/Tone 1/outputs"),
               "[]");
    check_text("saved: source 2 on every output as \"all\"",
               jfield(r, "/sections/generator/signals/Source 2/outputs"), "\"all\"");
    if (d) yyjson_doc_free(d);
    lines = load_text(R"({"format":"soundcard-preset","version":1,"sections":{"fra":{"outputs":[]}}})");
    report(count_kind(lines, "skipped") == 0,
           "an empty list for the FRA's outputs: taken, nothing skipped (skipped lines)",
           std::to_string(count_kind(lines, "skipped")), "0");
    check_text("  the FRA's outputs: none ticked, mask 0", field("/fra_out/outputs"), "0");
    const std::string fra_text = preset_text("no fra output", "");
    yyjson_doc* fd = yyjson_read(fra_text.data(), fra_text.size(), 0);
    yyjson_val* fr = fd ? yyjson_doc_get_root(fd) : nullptr;
    check_text("  saved as an empty list in the FRA's section", jfield(fr, "/sections/fra/outputs"), "[]");
    check_text("  and in the generator's fra_outputs", jfield(fr, "/sections/generator/fra_outputs"), "[]");
    if (fd) yyjson_doc_free(fd);
    send(R"({"type":"fra_outputs","mask":1})");
}

// A multitone's standard signal (framework_plan.md, Section 123): kept with the source, saved in a preset with its
// tones and loaded back; tones sent without it make the source a custom one, which a preset saves without a name.
void check_multitone_signal() {
    std::printf("a multitone's standard signal (plan Section 123)\n");
    gw_set_command_hook(stand_in);
    set_streams(48000);
    send(R"({"type":"source","slot":2,"kind":"multitone","sub":0,"period":65536,"level_db":-20,
             "tones":[[19000,-26.0206],[20000,-26.0206]],"signal":"ccif","channels":1,"on":false})");
    check_text("the source keeps the signal's name", field("/sources/2/signal"), "\"ccif\"");
    const std::string text = preset_text("ccif", "");
    yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);
    yyjson_val* r = d ? yyjson_doc_get_root(d) : nullptr;
    check_text("saved: the signal's name with its tones",
               jfield(r, "/sections/generator/signals/Source 3/signal") + " " +
                   jfield(r, "/sections/generator/signals/Source 3/tones"),
               "\"ccif\" [[19000.0,-26.0206],[20000.0,-26.0206]]");
    if (d) yyjson_doc_free(d);
    send(R"({"type":"source","slot":2,"kind":"multitone","tones":[[1000,-26],[3000,-26]],"on":false})");
    check_text("tones sent without a signal: a custom multitone, no name", field("/sources/2/signal"), "null");
    const std::string custom = preset_text("custom", "");
    d = yyjson_read(custom.data(), custom.size(), 0);
    r = d ? yyjson_doc_get_root(d) : nullptr;
    check_text("  saved without a name", jfield(r, "/sections/generator/signals/Source 3/signal"), "null");
    if (d) yyjson_doc_free(d);
    std::vector<PresetLine> lines = load_text(text, {"generator"});
    check_text("loaded back: the signal's name and its upper tone",
               field("/sources/2/signal") + " " + field("/sources/2/tones/1/0"), "\"ccif\" 20000.0");
    report(count_kind(lines, "skipped") == 0, "  nothing skipped (skipped lines)",
           std::to_string(count_kind(lines, "skipped")), "0");
}

// A square set by its pulse width (framework_plan.md, Section 126.7): the width and its unit saved with the wave and
// loaded back; a wave without a width saves none.
void check_pulse_width() {
    std::printf("a square set by its pulse width (plan Section 126.7)\n");
    gw_set_command_hook(stand_in);
    set_streams(48000);
    send(R"({"type":"source","slot":3,"kind":"wave","sub":0,"freq":500,"level_db":-20,"duty":0.5,
             "pulse_width":2,"pulse_unit":"us","channels":1,"on":false})");
    const std::string text = preset_text("pulse", "");
    yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);
    yyjson_val* r = d ? yyjson_doc_get_root(d) : nullptr;
    check_text("saved: the width and its unit",
               jfield(r, "/sections/generator/signals/Source 4/pulse_width") + " " +
                   jfield(r, "/sections/generator/signals/Source 4/pulse_unit"),
               "2.0 \"us\"");
    if (d) yyjson_doc_free(d);
    send(R"({"type":"source","slot":3,"pulse_width":0,"on":false})");
    check_text("the width cleared: none in the state", field("/sources/3/pulse_width"), "null");
    std::vector<PresetLine> lines = load_text(text, {"generator"});
    check_text("loaded back: the width and its unit",
               field("/sources/3/pulse_width") + " " + field("/sources/3/pulse_unit"), "2.0 \"us\"");
    report(count_kind(lines, "skipped") == 0, "  nothing skipped (skipped lines)",
           std::to_string(count_kind(lines, "skipped")), "0");
}

void check_example() {
    std::printf("the example of Section 86.9 sends Table 193's messages\n");
    g_codes.clear();
    const std::vector<PresetLine> lines = load_text(R"({"format":"soundcard-preset","version":1,
      "name":"THD on the lock-in, harmonics 2 to 8 of tone 1","sections":{
      "generator":{"signals":{"Tone 1":{"freq_hz":997,"dbfs":-10,"outputs":[1,2],"on":true}}},
      "lockin":{"rate":100,"means":2,"stats_window":30,"plls":[{"on":false},{"on":false}],"demods":[
        {"on":true,"input":"single","a":1,"ref":"generator","ref_index":1,"harmonic":1,"poles":4,"tau":0.1,"ratio_to":null},
        {"on":true,"input":"single","a":1,"ref":"generator","ref_index":1,"harmonic":2,"poles":4,"tau":0.1,"ratio_to":1},
        {"on":true,"input":"single","a":1,"ref":"generator","ref_index":1,"harmonic":3,"poles":4,"tau":0.1,"ratio_to":1},
        {"on":true,"input":"single","a":1,"ref":"generator","ref_index":1,"harmonic":4,"poles":4,"tau":0.1,"ratio_to":1},
        {"on":true,"input":"single","a":1,"ref":"generator","ref_index":1,"harmonic":5,"poles":4,"tau":0.1,"ratio_to":1},
        {"on":true,"input":"single","a":1,"ref":"generator","ref_index":1,"harmonic":6,"poles":4,"tau":0.1,"ratio_to":1},
        {"on":true,"input":"single","a":1,"ref":"generator","ref_index":1,"harmonic":7,"poles":4,"tau":0.1,"ratio_to":1},
        {"on":true,"input":"single","a":1,"ref":"generator","ref_index":1,"harmonic":8,"poles":4,"tau":0.1,"ratio_to":1}
      ]}}})");
    report(sent(CMD_LOCKIN_SET) == 8 && sent(CMD_PLL_OFF) == 2 && sent(CMD_LOCKIN_STATS) == 1,
           "statistics once, two PLLs off, eight demodulators set (sets)", std::to_string(sent(CMD_LOCKIN_SET)), "8");
    check_text("demodulator 8 at harmonic 8, its ratio to demodulator 1 (from 0)",
               field("/lockin/demods/7/harmonic") + " " + field("/lockin/demods/7/ratio_to"), "8 0");
    check_text("tone 1 set at 997 Hz, -10 dBFS", field("/tone/requested_freq_hz") + " " + field("/tone/dbfs"),
               "997.0 -10.0");
    report(count_kind(lines, "skipped") == 0, "nothing skipped (skipped lines)",
           std::to_string(count_kind(lines, "skipped")), "0");
}

void check_tables() {
    std::printf("a built-in table loaded by name (plan Section 86.12)\n");
    const std::vector<PresetLine> lines = load_text(R"({"format":"soundcard-preset","version":1,"sections":{
        "generator":{"signals":{"Source 3":{"kind":"table","play":"loop","level_db":0,"outputs":[1],
                                            "table":{"preset":"jtest24","normalize":false}},
                                "Source 4":{"kind":"table","table":{"left_out":"text: pasted samples"},"outputs":[1]}}}}})");
    check_text("Source 3 plays the J-test, 24 bit (its table's name)", field("/sources/2/table_name"), "\"jtest24\"");
    report(has_line(lines, "note", "Source 4's table (text: pasted samples) is not in the preset"),
           "a table left out: the report suggests a file in the data folder (1 = said so)",
           has_line(lines, "note", "save it as a file in the data folder") ? "1" : "0", "1");
}

void check_names() {
    std::printf("device names and file names (plan Section 86.8)\n");
    const std::vector<std::string> names = {"Analog 1/2 (4- E2x2)", "Analog 3/4 (4- E2x2)", "Microphone (Realtek)"};
    std::string how;
    std::vector<std::string> others;
    report(preset_match_device("Analog 1/2 (4- E2x2)", names, &how, &others) == 0 && how.empty(),
           "the exact name", std::to_string(preset_match_device("Analog 1/2 (4- E2x2)", names, &how, &others)), "0");
    report(preset_match_device("Analog 1/2 (3- E2x2)", names, &how, &others) == 0 && !how.empty(),
           "a name Windows numbered again, found without the number",
           std::to_string(preset_match_device("Analog 1/2 (3- E2x2)", names, &how, &others)), "0");
    const int k = preset_match_device("analog * (* e2x2)", names, &how, &others);
    report(k == 0 && others.size() == 1 && others[0] == "Analog 3/4 (4- E2x2)",
           "a pattern that finds two devices takes the first and names the other (index, others)",
           std::to_string(k) + ", " + std::to_string(others.size()), "0, 1");
    report(preset_match_device("Micro??one*", names, &how, &others) == 2, "? for one character, * for a run",
           std::to_string(preset_match_device("Micro??one*", names, &how, &others)), "2");
    report(preset_match_device("Line in", names, &how, &others) == -1, "a name not present (-1)",
           std::to_string(preset_match_device("Line in", names, &how, &others)), "-1");
    check_text("a file name keeps letters, digits, spaces, dots, hyphens and underscores",
               preset_file_name("  THD: lock-in / 997 Hz.json "), "THD lock-in  997 Hz");
}

// The ASIO driver and the buffers in the audio interface's section (framework_plan.md, Section 110.19): saved from
// streams on a driver and on Windows' endpoints, and loaded through a device list that holds a driver. The stand-in
// engine here moves both streams onto the driver that code 60 names with the mode ASIO, as the engine does.
struct Sent60 {
    int64_t mode = -1;
    std::vector<double> args;
    std::string text;
};
std::vector<Sent60> g_sent60;
void asio_stand_in(uint32_t code, uint32_t, const std::vector<double>& args, const std::vector<int64_t>& iargs,
                   const char* text, CmdResult* out) {
    g_codes.push_back(code);
    out->status = CS_DONE;
    out->result_code = 0;
    std::snprintf(out->reply, sizeof(out->reply), "ok");
    if (code != CMD_INPUT_REOPEN) return;
    Sent60 s;
    s.mode = iargs.empty() ? -1 : iargs[0];
    s.args = args;
    s.text = text ? text : "";
    g_sent60.push_back(s);
    if (s.mode == 3) {
        for (int k = 0; k < 2; ++k) {
            StreamStatus& st = G->state.streams[k];
            std::snprintf(st.device_id, sizeof(st.device_id), "%s", s.text.c_str());
            std::snprintf(st.device_name, sizeof(st.device_name), "ASIO: %s", s.text.c_str() + 5);
            st.share_mode = 0;
            if (args.size() > 0 && args[0] > 0) st.sample_rate = static_cast<uint32_t>(args[0]);
            if (args.size() > 1 && args[1] > 0) st.buffer_frames = static_cast<uint32_t>(args[1]);
            st.buffer_asked_us = 0;
        }
        std::snprintf(out->reply, sizeof(out->reply), "input and output reopened");
    } else if (!s.text.empty()) {  // a system endpoint: the input alone, on it
        StreamStatus& st = G->state.streams[0];
        std::snprintf(st.device_id, sizeof(st.device_id), "%s", s.text.c_str());
        st.share_mode = s.mode == 2 ? 0 : 1;
    }
}

void check_asio_and_buffers() {
    std::printf("the ASIO driver and the buffers in the audio interface's section (plan Section 110.19)\n");
    gw_set_command_hook(asio_stand_in);
    // saved from streams on a driver: its name in the registry, the mode asio, the buffer in frames
    set_streams(192000);
    const char* driver = "asio:TOPPING Pro USB Audio Device";
    for (int k = 0; k < 2; ++k) {
        StreamStatus& st = G->state.streams[k];
        std::snprintf(st.device_id, sizeof(st.device_id), "%s", driver);
        std::snprintf(st.device_name, sizeof(st.device_name), "ASIO: TOPPING Pro USB Audio Device");
        st.share_mode = 0;
        st.buffer_frames = 256;
    }
    std::string text = preset_text("asio", "");
    yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);
    yyjson_val* r = d ? yyjson_doc_get_root(d) : nullptr;
    check_text("streams on a driver: the input saved by the driver's name, mode asio, rate, buffer in frames",
               jfield(r, "/sections/audio_interface/input"),
               R"({"name":"TOPPING Pro USB Audio Device","mode":"asio","rate":192000,"buffer":256,"active":[1,2]})");
    check_text("  the output the same, with its active channels (Section 145.13)",
               jfield(r, "/sections/audio_interface/output"),
               R"({"name":"TOPPING Pro USB Audio Device","mode":"asio","rate":192000,"buffer":256,"active":[1,2]})");
    if (d) yyjson_doc_free(d);
    // saved from Windows' endpoints: the buffer asked, in ms (0: the mode's default)
    set_streams(48000);
    G->state.streams[0].buffer_asked_us = 10000;
    G->state.streams[0].share_mode = 0;
    text = preset_text("wasapi", "");
    d = yyjson_read(text.data(), text.size(), 0);
    r = d ? yyjson_doc_get_root(d) : nullptr;
    check_text("Windows' endpoints: the input's buffer asked, 10 ms", jfield(r, "/sections/audio_interface/input/buffer"),
               "10.0");
    check_text("  the output's, the mode's default (0)", jfield(r, "/sections/audio_interface/output/buffer"), "0.0");
    if (d) yyjson_doc_free(d);

    // a device list with an endpoint and a driver in each direction (device_list.h, version 2)
    SharedMapping dm;
    std::memset(&dm, 0, sizeof(dm));
    char err[256];
    const std::string name = "scm-preset-check-devices-" + std::to_string(static_cast<long long>(std::rand()));
    if (!shm_create(&dm, name.c_str(), device_list_bytes(), err, sizeof(err))) {
        report(false, std::string("device list mapping: ") + err, "no", "yes");
        return;
    }
    device_list_init(dm.base);
    DeviceRecord* recs = device_list_records(dm.base);
    const char* endpoints[2] = {"Analog 1/2 (3- E2x2)", "Playback 1/2 (3- E2x2)"};
    for (uint32_t dir = 0; dir < 2; ++dir) {
        DeviceRecord& e = recs[2 * dir];
        e.direction = dir;
        e.mix_rate = 48000;
        e.mix_channels = 2;
        e.exclusive_formats = 1;
        e.exclusive_rates = 0x3F;  // 44.1 to 192 kHz
        std::snprintf(e.id, sizeof(e.id), "{0.0.%u.00000000}.{check-%u}", dir, dir);
        std::snprintf(e.name, sizeof(e.name), "%s", endpoints[dir]);
        DeviceRecord& a = recs[2 * dir + 1];
        a.direction = dir;
        a.backend = DEVICE_BACKEND_ASIO;
        a.mix_rate = 192000;
        a.mix_channels = 6;
        a.exclusive_formats = 1;
        a.exclusive_rates = 0x3F;
        std::snprintf(a.id, sizeof(a.id), "%s", driver);
        std::snprintf(a.name, sizeof(a.name), "%s", driver + 5);
        a.asio_min_size = 32;
        a.asio_max_size = 8192;
        a.asio_preferred_size = 2048;
        a.asio_granularity = -1;
    }
    static_cast<DeviceListHeader*>(dm.base)->count = 4;
    G->devices = devices_open(name.c_str());
    report(G->devices != nullptr, "the device list opens (1 = yes)", G->devices ? "1" : "0", "1");
    if (G->devices == nullptr) {
        shm_close(&dm);
        return;
    }
    check_text("the device list: the driver's sizes, every power of two from 32 to 8192 frames",
               field("/devices/inputs/1/sizes"), "[32,64,128,256,512,1024,2048,4096,8192]");
    check_text("  its backend and its preferred size", field("/devices/inputs/1/backend") + " " +
               field("/devices/inputs/1/preferred_size"), "\"asio\" 2048");
    check_text("  an endpoint's backend, no sizes", field("/devices/inputs/0/backend") + " " +
               field("/devices/inputs/0/sizes"), "\"system\" []");
    // loaded: the input onto the driver at 96 kHz and 512 frames; the output is then found open on it. An engine the
    // input and output messages can ask for (they ask only whether there is one); the commands go to the stand-in.
    std::shared_ptr<EngineLink> keep = G->engine;
    G->engine = std::shared_ptr<EngineLink>(new EngineLink(), [](EngineLink*) {});
    set_streams(48000);
    g_sent60.clear();
    g_codes.clear();
    std::vector<PresetLine> lines = load_text(R"({"format":"soundcard-preset","version":1,"sections":{
        "audio_interface":{"input":{"name":"TOPPING Pro USB Audio Device","mode":"asio","rate":96000,"buffer":512},
                           "output":{"name":"TOPPING Pro USB Audio Device","mode":"asio","rate":96000,"buffer":512}}}})",
                                          {"audio_interface"});
    const Sent60 s = g_sent60.empty() ? Sent60{} : g_sent60[0];
    report(g_sent60.size() == 1 && s.mode == 3 && s.text == driver && s.args.size() >= 2 && s.args[0] == 96000 &&
               s.args[1] == 512,
           "a preset on a driver: one code 60, mode 3, the driver's identifier, 96 kHz and 512 frames (codes 60)",
           std::to_string(g_sent60.size()), "1");
    report(sent(CMD_OUTPUT_REOPEN) == 0, "  the output found open on the driver: no code 64 (codes 64)",
           std::to_string(sent(CMD_OUTPUT_REOPEN)), "0");
    report(count_kind(lines, "skipped") == 0, "  nothing skipped (skipped lines)",
           std::to_string(count_kind(lines, "skipped")), "0");
    // a size the driver does not offer, and a driver that is not there
    lines = load_text(R"({"format":"soundcard-preset","version":1,"sections":{
        "audio_interface":{"input":{"name":"TOPPING Pro USB Audio Device","mode":"asio","rate":96000,"buffer":500}}}})",
                      {"audio_interface"});
    report(has_line(lines, "skipped", "does not offer a buffer of 500 frames"),
           "a buffer the driver does not offer: skipped (1 = said so)",
           has_line(lines, "skipped", "500 frames") ? "1" : "0", "1");
    lines = load_text(R"j({"format":"soundcard-preset","version":1,"sections":{
        "audio_interface":{"input":{"name":"Analog 1/2 (3- E2x2)","mode":"asio"}}}})j", {"audio_interface"});
    report(has_line(lines, "skipped", "ASIO driver \"Analog 1/2 (3- E2x2)\" is not present"),
           "an endpoint's name with the mode asio: no such driver (1 = said so)",
           has_line(lines, "skipped", "is not present") ? "1" : "0", "1");
    // back to an endpoint with its buffer: the default asked as -1
    g_sent60.clear();
    lines = load_text(R"j({"format":"soundcard-preset","version":1,"sections":{
        "audio_interface":{"input":{"name":"Analog 1/2 (3- E2x2)","mode":"exclusive","rate":48000,"buffer":0}}}})j",
                      {"audio_interface"});
    const Sent60 w = g_sent60.empty() ? Sent60{} : g_sent60[0];
    report(w.mode == 2 && w.text == "{0.0.0.00000000}.{check-0}" && w.args.size() >= 2 && w.args[1] == -1.0,
           "an endpoint with the buffer 0: mode 2, its identifier, the default asked (-1) (args[1])",
           w.args.size() >= 2 ? std::to_string(w.args[1]) : "none", "-1");
    devices_close(G->devices);
    G->devices = nullptr;
    shm_close(&dm);
    G->engine = keep;
    gw_set_command_hook(stand_in);
}

// The examples of notes/framework/preset_file_format.md, Section 5 (the names) and Section 3 (the text): each as the
// document says it behaves.
void check_format_document() {
    std::printf("the examples of preset_file_format.md\n");
    std::string how;
    std::vector<std::string> others;
    auto match = [&](const std::string& want, const std::vector<std::string>& names) {
        return preset_match_device(want, names, &how, &others);
    };
    const std::vector<std::string> win = {"Analog 1/2 (3- E2x2)", "Loopback 1/2 (3- E2x2)",
                                          "Microphone (Realtek(R) Audio)", "Mikrofon (Realtek\xC2\xAE Audio)"};
    auto said = [](int k) { return std::to_string(k); };
    report(match("Analog 1/2 (3- E2x2)", win) == 0 && how.empty(), "Table 6, exact: Analog 1/2 (3- E2x2) (index)",
           said(match("Analog 1/2 (3- E2x2)", win)), "0");
    report(match("analog 1/2 (3- e2x2)", win) == -1, "  exact is case-sensitive: analog 1/2 (3- e2x2) (index)",
           said(match("analog 1/2 (3- e2x2)", win)), "-1");
    report(match("Analog 1/2 (E2x2)", win) == 0 && how == "found without Windows' instance number",
           "  without the instance number: Analog 1/2 (E2x2) (index)", said(match("Analog 1/2 (E2x2)", win)), "0");
    report(match("Analog 1/2 (5- E2x2)", win) == 0, "  another instance number: Analog 1/2 (5- E2x2) (index)",
           said(match("Analog 1/2 (5- E2x2)", win)), "0");
    report(match("Analog 1/2 (*E2x2)", win) == 0 && others.empty(), "  pattern Analog 1/2 (*E2x2) (index)",
           said(match("Analog 1/2 (*E2x2)", win)), "0");
    report(match("Analog 1/2 (*E2x2)", {"Analog 1/2 (E2x2)"}) == 0, "  Analog 1/2 (*E2x2) finds the unnumbered name",
           said(match("Analog 1/2 (*E2x2)", {"Analog 1/2 (E2x2)"})), "0");
    report(match("Analog 1/2 (* E2x2)", {"Analog 1/2 (E2x2)"}) == -1,
           "  Analog 1/2 (* E2x2) does not: its space must be there",
           said(match("Analog 1/2 (* E2x2)", {"Analog 1/2 (E2x2)"})), "-1");
    report(match("analog 1/2 (?- E2X2)", win) == 0, "  ? for the digit, without regard to case (index)",
           said(match("analog 1/2 (?- E2X2)", win)), "0");
    const int k = match("*E2x2*", win);
    report(k == 0 && others.size() == 1 && others[0] == "Loopback 1/2 (3- E2x2)",
           "  *E2x2* finds two: the first taken, the other named (index, others)",
           said(k) + ", " + std::to_string(others.size()), "0, 1");
    report(match("Microphone (Realtek(R) Audio)", win) == 2, "  brackets are plain characters (index)",
           said(match("Microphone (Realtek(R) Audio)", win)), "2");
    report(match("Mikrofon (Realtek? Audio)", win) == -1, "  ? is one byte: the two bytes of the registered sign (index)",
           said(match("Mikrofon (Realtek? Audio)", win)), "-1");
    report(match("Mikrofon (Realtek* Audio)", win) == 3, "  * covers them (index)",
           said(match("Mikrofon (Realtek* Audio)", win)), "3");
    report(match("Mikrofon (Realtek?? Audio)", win) == 3, "  and so do two ? (index)",
           said(match("Mikrofon (Realtek?? Audio)", win)), "3");
    const std::vector<std::string> lin = {"Default input (PipeWire)", "HDA Intel PCH, ALC283 Analog", "E2x2, USB Audio"};
    report(match("*E2x2*", lin) == 2, "Linux names: *E2x2* (index)", said(match("*E2x2*", lin)), "2");
    report(match("Default input*", lin) == 0, "  Default input* (index)", said(match("Default input*", lin)), "0");
    const int all = match("*", lin);
    report(all == 0 && others.size() == 2, "  * finds every one and takes the first (index, others)",
           said(all) + ", " + std::to_string(others.size()), "0, 2");
    // the text: a byte-order mark passed over; comments and trailing commas refused (Section 3.1)
    yyjson_doc* d = preset_parse("\xEF\xBB\xBF{\"format\":\"soundcard-preset\",\"version\":1,\"sections\":{}}");
    report(d != nullptr, "a file beginning with a UTF-8 byte-order mark reads (1 = yes)", d ? "1" : "0", "1");
    if (d) yyjson_doc_free(d);
    d = preset_parse("{\"format\":\"soundcard-preset\", // a comment\n\"version\":1}");
    report(d == nullptr, "  a comment does not (1 = refused)", d ? "0" : "1", "1");
    if (d) yyjson_doc_free(d);
    d = preset_parse("{\"format\":\"soundcard-preset\",\"version\":1,}");
    report(d == nullptr, "  nor a trailing comma (1 = refused)", d ? "0" : "1", "1");
    if (d) yyjson_doc_free(d);
    // a field the program does not know is named in the report, not passed over in silence (Section 4.3)
    std::vector<PresetLine> lines = load_text(R"({"format":"soundcard-preset","version":1,"sections":{
        "measurements":{"f_lo":20,"harmonic":5},
        "lockin":{"demods":[{"taus":0.2}]},
        "paths":{"datafolder":"~/x"}}})");
    report(has_line(lines, "skipped", "Measurements: the field \"harmonic\" is not one this program knows"),
           "a misspelt field of a section named (1 = said so)",
           has_line(lines, "skipped", "\"harmonic\"") ? "1" : "0", "1");
    report(has_line(lines, "skipped", "Lock-in: the field \"taus\" of demodulator 1 is not one this program knows"),
           "  one of a demodulator, with its number (1 = said so)",
           has_line(lines, "skipped", "\"taus\" of demodulator 1") ? "1" : "0", "1");
    report(has_line(lines, "skipped", "Paths: the field \"datafolder\" is not one this program knows"),
           "  one of the paths (1 = said so)", has_line(lines, "skipped", "\"datafolder\"") ? "1" : "0", "1");
    check_text("  the fields it knows still loaded (f_lo)", field("/measure/f_lo"), "20.0");
    // a played file's channel given as a number is the source's text "2" (Section 4.2)
    lines = load_text(R"({"format":"soundcard-preset","version":1,"sections":{
        "paths":{"playback":{"Source 2":{"file":"speech.wav","channel":2,"loop":true}}}}})");
    check_text("a played file's channel as a number: the source's channel", field("/sources/1/stream_channel"), "\"2\"");
    check_text("  its file and loop", field("/sources/1/stream_file") + " " + field("/sources/1/stream_loop"),
               "\"speech.wav\" true");
}

// The STI's levels settings within the FRA's section (plan Section 106.10): saved without the measured levels and the
// recording's name, loaded back as one "sti" message, a refused value reported and the others set.
void check_sti_levels() {
    std::printf("the STI's levels in the FRA's section (plan Section 106.10)\n");
    send(R"({"type":"sti","action":"settings","measure_s":20,"speech":{"source":"typed","dba":65,
             "typed_db":[60,61,62,55,49,43,null]},"noise":{"source":"file","file":"room.wav","file_channel":"2",
             "typed_db":[40,35,30,25,20,15,10]}})");
    const std::string text = preset_text("sti", "");
    yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);
    yyjson_val* r = d ? yyjson_doc_get_root(d) : nullptr;
    check_text("a saved preset holds the STI's measuring time and sources",
               jfield(r, "/sections/fra/sti/measure_s") + " " + jfield(r, "/sections/fra/sti/speech/source") + " " +
                   jfield(r, "/sections/fra/sti/noise/source"),
               "20.0 \"typed\" \"file\"");
    check_text("  the typed speech levels, a band left empty as null", jfield(r, "/sections/fra/sti/speech/typed_db"),
               "[60.0,61.0,62.0,55.0,49.0,43.0,null]");
    check_text("  the curve's level and the file's channel",
               jfield(r, "/sections/fra/sti/speech/dba") + " " + jfield(r, "/sections/fra/sti/noise/file_channel"),
               "65.0 \"2\"");
    check_text("  the recording's name left out (a file)", jfield(r, "/sections/fra/sti/noise/file"), "null");
    check_text("  the measured levels and the status left out",
               jfield(r, "/sections/fra/sti/noise/measured_dbfs") + " " + jfield(r, "/sections/fra/sti/status"),
               "null null");
    if (d) yyjson_doc_free(d);
    send(R"({"type":"sti","action":"settings","measure_s":5,"speech":{"source":"curve","dba":60}})");
    std::vector<PresetLine> lines = load_text(text, {"fra"});
    check_text("loading the FRA's section brings the STI's back: time, speech source and level",
               field("/sti/measure_s") + " " + field("/sti/speech/source") + " " + field("/sti/speech/dba"),
               "20.0 \"typed\" 65.0");
    check_text("  the recording's name kept as it was", field("/sti/noise/file"), "\"room.wav\"");
    report(count_kind(lines, "skipped") == 0, "  nothing skipped (skipped lines)",
           std::to_string(count_kind(lines, "skipped")), "0");
    lines = load_text(R"({"format":"soundcard-preset","version":1,"sections":{"fra":{"sti":{
        "speech":{"source":"curve","dba":200},"noise":{"file":"other.wav","bogus":1}}}}})");
    report(has_line(lines, "skipped", "the STI's levels: speech level refused: 20 to 120 dB(A)"),
           "a level the gateway refuses: reported (1 = said so)",
           has_line(lines, "skipped", "speech level refused") ? "1" : "0", "1");
    check_text("  the others set (the speech source), the refused one left (dB(A))",
               field("/sti/speech/source") + " " + field("/sti/speech/dba"), "\"curve\" 65.0");
    report(has_line(lines, "note", "the STI's noise recording is a file"),
           "  a recording's name: a note to pick it in the dialog (1 = said so)",
           has_line(lines, "note", "noise recording is a file") ? "1" : "0", "1");
    check_text("  and the name not set", field("/sti/noise/file"), "\"room.wav\"");
    report(has_line(lines, "skipped", "FRA: the field \"bogus\" of sti.noise is not one this program knows"),
           "  an unknown field of sti.noise named (1 = said so)",
           has_line(lines, "skipped", "\"bogus\" of sti.noise") ? "1" : "0", "1");
    // the test noise on the Generator: a periodic noise with the speech spectrum and its band, saved and loaded back
    send(R"({"type":"source","slot":0,"kind":"periodic","sub":2,"period":65536,"seed":1,"freq":20,"freq2":20000,
             "level_db":-20,"on":false})");
    const std::string gen = preset_text("speech noise", "");
    yyjson_doc* g = yyjson_read(gen.data(), gen.size(), 0);
    yyjson_val* gr = g ? yyjson_doc_get_root(g) : nullptr;
    check_text("a periodic noise with the speech spectrum: its colour by name",
               jfield(gr, "/sections/generator/signals/Source 1/colour"), "\"speech\"");
    const auto num = [](const std::string& t) { return t == "null" ? -1.0 : std::atof(t.c_str()); };
    report(num(jfield(gr, "/sections/generator/signals/Source 1/freq")) == 20.0 &&
               num(jfield(gr, "/sections/generator/signals/Source 1/freq2")) == 20000.0,
           "  its band saved (freq, freq2)",
           jfield(gr, "/sections/generator/signals/Source 1/freq") + " " +
               jfield(gr, "/sections/generator/signals/Source 1/freq2"),
           "20 20000");
    if (g) yyjson_doc_free(g);
    send(R"({"type":"source","slot":0,"kind":"periodic","sub":1,"period":65536,"seed":1,"freq":1000,"freq2":10000,
             "level_db":-20,"on":false})");
    lines = load_text(gen, {"generator"}, false);
    check_text("  loaded back: the speech spectrum (sub 2)", field("/sources/0/sub"), "2");
    report(num(field("/sources/0/freq")) == 20.0 && num(field("/sources/0/freq2")) == 20000.0,
           "  and its band", field("/sources/0/freq") + " " + field("/sources/0/freq2"), "20 20000");
}

}  // namespace

// ---- a malformed preset (framework_plan.md, Section 147) -------------------------------------------------------------

// Fix A: JSON nested deeper than 64 levels is refused when it is read (gateway/CMakeLists.txt), a preset as "not JSON"
// and a page message as no message, so that no value deep enough to overflow a recursive copy reaches the handlers.
// The outermost object is level 1; a Sweeps' setting holding `arrays` nested arrays sits at level 3 + arrays.
std::string deep_preset(int levels) {
    const int arrays = levels - 3;
    return "{\"format\":\"soundcard-preset\",\"sections\":{\"sweeps\":{\"levels\":" + std::string(arrays, '[') +
           std::string(arrays, ']') + "}}}";
}
void check_nesting_limit() {
    std::printf("a preset or a message nested too deep (fix A)\n");
    for (int levels : {64, 65, 10000}) {
        yyjson_doc* d = preset_parse(deep_preset(levels));
        const bool read = d != nullptr;
        if (d) yyjson_doc_free(d);
        report(read == (levels <= 64), "a preset nested " + std::to_string(levels) + " levels read (1 = yes)",
               read ? "1" : "0", levels <= 64 ? "1" : "0");
    }
    for (int levels : {64, 65, 100000}) {
        const int arrays = levels - 2;  // the message object 1, its settings object 2
        const std::string text = "{\"type\":\"sweep\",\"action\":\"settings\",\"settings\":{\"levels\":" +
                                 std::string(arrays, '[') + std::string(arrays, ']') + "}}";
        Msg m;
        const bool read = msg_parse(text.data(), text.size(), &m);
        if (read) msg_free(&m);
        report(read == (levels <= 64), "a page message nested " + std::to_string(levels) + " levels read (1 = yes)",
               read ? "1" : "0", levels <= 64 ? "1" : "0");
    }
}

// Fix C: a device-name pattern matched in one pass, so that a pattern of many * cannot take hours; the lock-in's lists
// cut to the items there are, with one line for the rest; a row named twice, in any case, loaded once.
void check_bounded_work() {
    std::printf("patterns, long lists and rows named twice (fix C)\n");
    const std::vector<std::string> names = {"Analog 1/2 (4- E2x2)", "Speakers (Realtek(R) Audio)", std::string(40, 'a')};
    std::string how;
    std::vector<std::string> others;
    int k = preset_match_device("*realtek*", names, &how, &others);
    report(k == 1, "the pattern *realtek* finds the speakers", std::to_string(k), "1");
    k = preset_match_device("*a", names, &how, &others);
    report(k == 2, "the pattern *a finds the name of a's only", std::to_string(k), "2");
    k = preset_match_device("a*a*b", names, &how, &others);
    report(k == -1, "the pattern a*a*b matches nothing", std::to_string(k), "-1");
    std::string bad;
    for (int i = 0; i < 20; ++i) bad += "*?";
    bad += "#";
    const auto t0 = std::chrono::steady_clock::now();
    k = preset_match_device(bad, names, &how, &others);
    const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    report(k == -1 && s < 0.1, "20 pairs *? and a # against 40 a's: no match, at once (s; before: hours)",
           std::to_string(k) + ", " + std::to_string(s), "-1, below 0.1");

    gw_set_command_hook(stand_in);
    set_streams(48000);
    std::string demods;
    for (int i = 0; i < 2000; ++i) demods += i ? ",{}" : "{}";
    std::vector<PresetLine> lines =
        load_text(R"({"format":"soundcard-preset","sections":{"lockin":{"demods":[)" + demods + "]}}}");
    report(has_line(lines, "skipped", "demodulators 9 to 2000 skipped: there are 8"),
           "2000 demodulators: one line for the 1992 past the 8 there are (1 = yes)",
           has_line(lines, "skipped", "demodulators 9 to 2000") ? "1" : "0", "1");
    report(count_kind(lines, "skipped") == 1, "  and no other line skipped", std::to_string(count_kind(lines, "skipped")),
           "1");
    lines = load_text(R"({"format":"soundcard-preset","sections":{"generator":{"signals":{
        "Source 1":{"kind":"dc","value":0.1},"source 1":{"kind":"dc","value":0.2},"SOURCE 1":{"kind":"dc","value":0.3}}}}})");
    report(has_line(lines, "skipped", "2 more entries name a tone or source named before"),
           "Source 1 named three times: one line for the two after the first (1 = yes)",
           has_line(lines, "skipped", "2 more entries name") ? "1" : "0", "1");
    check_text("  the first one loaded (its value)", field("/sources/0/value"), "0.1");
}

// Fix D: a preset file larger than 16 MiB is refused unread, with the reason on the reply line; one of 16 MiB loads.
// The data folder is a temporary folder for this check, set as a page sets it.
void check_preset_size() {
    std::printf("a preset file larger than 16 MiB (fix D)\n");
    const std::filesystem::path dir = std::filesystem::temp_directory_path() / "scm_preset_size_check";
    std::error_code ec;
    std::filesystem::remove_all(dir, ec);
    std::filesystem::create_directories(dir / "presets", ec);
    std::string root = fs_text(dir);
    for (char& c : root)
        if (c == '\\') c = '/';
    send("{\"type\":\"record\",\"dir\":\"" + root + "\"}");
    const std::string head = "{\"format\":\"soundcard-preset\",\"sections\":{}}";
    for (size_t bytes : {size_t{16} << 20, (size_t{16} << 20) + 1}) {
        {
            std::ofstream os(dir / "presets" / "big.json", std::ios::binary);
            os << head << std::string(bytes - head.size(), ' ');
        }
        send(R"({"type":"preset","action":"load","file":"presets/big.json"})");
        const std::string msg = field("/presets/message");
        const bool refused = msg.find("larger than 16 MiB") != std::string::npos;
        report(refused == (bytes > (size_t{16} << 20)),
               "a preset of " + std::to_string(bytes) + " bytes " + (bytes > (size_t{16} << 20) ? "refused" : "taken"),
               msg, bytes > (size_t{16} << 20) ? "Not loaded: ... larger than 16 MiB ..." : "no such refusal");
        for (int i = 0; i < 200 && field("/presets/loading") == "true"; ++i) gw_sleep(0.01);  // a load runs on
    }
    std::filesystem::remove_all(dir, ec);
}

// Fix E: a task that throws, holding the lock or after it released it, is caught at gw_spawn's boundary; the check
// program, a gateway, goes on, and the lock is free afterwards, released once and only by whoever held it.
void check_exception_boundary() {
    std::printf("a task that throws (fix E)\n");
    for (bool release_first : {false, true}) {
        std::atomic<bool> ran{false};
        gw_spawn([&ran, release_first]() {
            ran = true;
            if (release_first) gw_unlock();
            throw std::runtime_error("a check's error");
        });
        for (int i = 0; i < 300 && !ran; ++i) gw_sleep(0.01);
        gw_sleep(0.05);  // the task's boundary has run
        gw_unlock();
        const bool free = G->mu.try_lock();
        if (free) G->mu.unlock();
        gw_lock();
        report(ran && free,
               std::string("a task that throws ") + (release_first ? "after releasing the lock" : "holding the lock") +
                   ": caught, the lock free afterwards (1 = yes)",
               ran && free ? "1" : "0", "1");
    }
}

// Fix F: a source of a saved preset starts. Its bursts, 0 or null as a source without bursts is saved, used to take
// the source message into the bursts' branch, which ended it before the source was switched on; they now go in a
// message of their own, and real bursts are sent after the source starts.
void check_sources_start() {
    std::printf("a saved preset's sources start (fix F)\n");
    gw_set_command_hook(stand_in);
    set_streams(48000);
    // the generator starts a source only with an engine connected, as gen_check gives it one; the commands go to
    // the stand-in all the same
    std::shared_ptr<EngineLink> fake(new EngineLink(), [](EngineLink* e) { delete e; });
    G->engine = fake;
    const std::string head = R"({"format":"soundcard-preset","sections":{"generator":{"signals":{"Source 3":)"
                             R"({"kind":"dc","value":0.1,"outputs":[1],"on":true,)";
    for (const char* bursts : {"0", "null"}) {
        g_codes.clear();
        load_text(head + "\"burst_period\":" + bursts + ",\"burst_on\":" + bursts + "}}}}}");
        report(sent(CMD_SOURCE_SET) == 1 && field("/sources/2/on") == "true",
               std::string("a source saved with bursts of ") + bursts + ": started (source sets, on)",
               std::to_string(sent(CMD_SOURCE_SET)) + ", " + field("/sources/2/on"), "1, true");
    }
    g_codes.clear();
    load_text(head + R"("burst_period":0.5,"burst_on":0.1}}}}})");
    size_t set_at = g_codes.size(), burst_at = g_codes.size();
    for (size_t i = 0; i < g_codes.size(); ++i) {
        if (g_codes[i] == CMD_SOURCE_SET && set_at == g_codes.size()) set_at = i;
        if (g_codes[i] == CMD_SOURCE_BURST && burst_at == g_codes.size()) burst_at = i;
    }
    report(sent(CMD_SOURCE_SET) == 1 && sent(CMD_SOURCE_BURST) == 1 && set_at < burst_at &&
               field("/sources/2/burst_period") == "0.5",
           "bursts of 0.5 s and 0.1 s: the source started, its bursts sent after it (sets, bursts, period)",
           std::to_string(sent(CMD_SOURCE_SET)) + ", " + std::to_string(sent(CMD_SOURCE_BURST)) + ", " +
               field("/sources/2/burst_period"),
           "1, 1, 0.5");
    load_text(head + "\"burst_period\":null,\"burst_on\":null}}}}}");
    check_text("  then a preset with null bursts turns them off (period)", field("/sources/2/burst_period"), "0.0");
    G->engine.reset();
}

// An empty calibration in a preset's paths: no calibration, as the Calibration page's No calibration (plan Section
// 29.10). The calibration folder is a temporary one for this check, so that no real current.txt is touched.
void check_no_calibration() {
    std::printf("an empty calibration in the paths: no calibration (plan Section 29.10)\n");
    const std::filesystem::path dir = std::filesystem::temp_directory_path() / "scm_preset_cal_check";
    std::error_code ec;
    std::filesystem::remove_all(dir, ec);
    std::filesystem::create_directories(dir, ec);
    calibration_set_folder_for_check(fs_text(dir));
    {
        std::ofstream os(dir / "current.txt", std::ios::binary);
        os << "bench";
    }
    std::vector<PresetLine> lines = load_text(R"({"format":"soundcard-preset","version":1,"sections":{
        "paths":{"calibration":""}}})");
    report(has_line(lines, "set", "Paths: no calibration"), "an empty calibration: no calibration (1 = said so)",
           has_line(lines, "set", "Paths: no calibration") ? "1" : "0", "1");
    report(!std::filesystem::exists(dir / "current.txt"), "  current.txt removed (1 = yes)",
           std::filesystem::exists(dir / "current.txt") ? "0" : "1", "1");
    check_text("  the calibration's message", field("/calibration/message"), "\"no calibration in force\"");
    calibration_set_folder_for_check("");
    std::filesystem::remove_all(dir, ec);
}
int main() {
    gw_init(30.0);
    gw_lock();  // every part's function runs with the lock held
    check_kept_settings();
    check_rows();
    check_version();
    check_build_and_round_trip();
    check_partial_and_skips();
    check_example();
    check_no_output_rows();
    check_multitone_signal();
    check_pulse_width();
    check_overlap_limit();
    check_sgram_row_limit();
    check_meters_peaks();
    check_tables();
    check_names();
    check_format_document();
    check_sti_levels();
    check_asio_and_buffers();
    check_nesting_limit();
    check_bounded_work();
    check_preset_size();
    check_no_calibration();
    check_exception_boundary();
    check_sources_start();
    gw_unlock();
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    return g_failed ? 1 : 0;
}
