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
    send(R"({"type":"fra","action":"settings","settings":{"gate":{"taper_ms":null}}})");
    check_text("  the gate's taper back to automatic (null)", field("/fra_settings/gate/taper_ms"), "null");
    send(R"({"type":"fra","action":"settings","settings":{"fit":{"mode":"fixed","poles":6,"k":2.5,"floor":"x"}}})");
    check_text("  the curve fit's settings set inside fit, one of the wrong kind left out (floor)",
               field("/fra_settings/fit"),
               R"({"mode":"fixed","poles":6,"zeros":20,"test":"chi2","k":2.5,"s0":2.0,"weights":"snr","floor":0.0,)"
               R"("delay_mode":"none","delay":0.0})");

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

int main() {
    gw_init(30.0);
    gw_lock();  // every part's function runs with the lock held
    check_kept_settings();
    check_rows();
    check_version();
    check_build_and_round_trip();
    check_partial_and_skips();
    check_example();
    check_tables();
    check_names();
    check_format_document();
    check_sti_levels();
    gw_unlock();
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    return g_failed ? 1 : 0;
}
