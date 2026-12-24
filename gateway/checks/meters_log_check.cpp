// Checks of the Meters trend's log on disk (src/meters_log.h; framework_plan.md, Section 55), in a temporary folder:
// numbers written as JavaScript writes them, each trace's value taken from a meters or readout message by the page's
// rules, the union of the pages' traces, a closed page's traces leaving, the length kept by whole segments, the CSV
// as the page's Save CSV wrote it (in full-scale terms, and converted for physical units), Clear and its deferral while
// a download reads, another data folder and an earlier run's files, a folder that cannot be written, nothing written
// while it is off, and two instances in one data folder, each with its own files (Section 148). Each check prints
// value, reference, error and tolerance.
#include <cmath>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

#include "csv_time.h"
#include "instance.h"  // gw_set_instance: two instances in one data folder
#include "meters_log.h"

namespace fs = std::filesystem;

static int g_checks = 0, g_failed = 0;
static void check(const std::string& what, double value, double ref, double tol) {
    const double err = std::fabs(value - ref);
    const bool ok = err <= tol || (std::isnan(value) && std::isnan(ref));
    ++g_checks;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value %.12g, reference %.12g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", what.c_str(),
                value, ref, err, tol);
}
static void check_text(const std::string& what, const std::string& value, const std::string& ref) {
    ++g_checks;
    const bool ok = value == ref;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value \"%s\", reference \"%s\"\n", ok ? "ok  " : "FAIL", what.c_str(), value.c_str(), ref.c_str());
}

static MlogTrace trace(const std::string& reading, int ch, const std::string& unit, const std::string& w = "a",
                       const std::string& tm = "f") {
    MlogTrace t;
    t.reading = reading;
    t.ch = ch;
    t.unit = unit;
    t.weighting = w;
    t.time = tm;
    t.key = reading + "|" + std::to_string(ch) + "|" + unit + (reading == "level" ? "|" + w + "|" + tm : "");
    t.title = "Channel " + std::to_string(ch + 1) + ": " + reading;
    return t;
}
// A meters message of two channels: rms r, peak p, crest c, LAF level l (null when l is NaN).
static std::string meters_msg(double r, double p, double c, double l) {
    char buf[600];
    const std::string lv = std::isnan(l) ? "null" : std::to_string(l);
    std::snprintf(buf, sizeof(buf),
                  "{\"type\":\"meters\",\"channels\":[{\"rms\":%.17g,\"peak\":%.17g,\"crest\":%.17g,\"levels\":{\"af\":%s,"
                  "\"zf\":-50.0}},{\"rms\":0.25,\"peak\":0.5,\"crest\":2.0,\"levels\":{\"af\":-60.0}}]}",
                  r, p, c, lv.c_str());
    return buf;
}
// The CSV's rows from its column header on; its time lines (interfaces.md, Section 37), "# " taken off, go to
// g_time_lines. The file is written at kWritten, with the UTC offset fixed at -05:00 in main.
static constexpr double kWritten = 1765900000.25;  // 2025-12-16T15:46:40.250Z
static std::vector<std::string> g_time_lines;
static std::vector<std::string> csv_lines(MetersLog* h, const std::string& system = "") {
    MlogView v;
    std::vector<std::string> out;
    g_time_lines.clear();
    if (!mlog_view(h, &v)) return out;
    std::string all;
    mlog_write_csv(v, system, kWritten, [&](const std::string& s) { all += s; return true; });
    mlog_release(h);
    std::istringstream in(all);
    for (std::string line; std::getline(in, line);) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.rfind("# ", 0) == 0) g_time_lines.push_back(line.substr(2));
        else out.push_back(line);
    }
    return out;
}
static int seg_files(const fs::path& dir) {
    int n = 0;
    std::error_code ec;
    for (const auto& e : fs::directory_iterator(dir, ec)) n += e.path().extension() == ".mlg";
    return n;
}

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    csv_time_set_for_check(nullptr, -300);  // the CSV's local times at -05:00 on any computer
    const fs::path base = fs::temp_directory_path() / ("scm-meters-log-check-" + std::to_string(std::rand()));
    fs::create_directories(base);
    const std::string folder = base.string();
    const fs::path dir = base / "meters_log";

    std::printf("numbers as JavaScript writes them (String(x))\n");
    const std::pair<double, const char*> nums[] = {{0.0, "0"},         {-0.0, "0"},       {1.0, "1"},
                                                   {-1.5, "-1.5"},     {0.1, "0.1"},      {1e21, "1e+21"},
                                                   {1e20, "100000000000000000000"},       {1e-7, "1e-7"},
                                                   {0.000001, "0.000001"}, {123.456, "123.456"},
                                                   {-3.0102999566398116, "-3.0102999566398116"}, {2.5e-10, "2.5e-10"}};
    for (const auto& [x, ref] : nums) check_text(std::string("String(") + ref + ")", mlog_js_number(x), ref);

    std::printf("a trace's value from its message, by the page's rules\n");
    const std::string mm = meters_msg(0.5, 0.8, 1.6, -42.5);
    bool fed = false;
    check("RMS in dBFS: 20 log10(0.5 sqrt 2)", mlog_value(trace("rms", 0, "dBFS"), "meters", mm, &fed),
          20 * std::log10(0.5 * std::sqrt(2.0)), 1e-12);
    check("  fed by a meters message (1 = yes)", fed ? 1 : 0, 1, 0);
    check("RMS in FS", mlog_value(trace("rms", 0, "FS"), "meters", mm, &fed), 0.5, 0);
    check("peak in dBFS: 20 log10(0.8)", mlog_value(trace("peak", 0, "dBFS"), "meters", mm, &fed), 20 * std::log10(0.8),
          1e-12);
    check("crest factor in dB: 20 log10(1.6)", mlog_value(trace("crest", 0, "dB"), "meters", mm, &fed),
          20 * std::log10(1.6), 1e-12);
    check("LAF level of channel 1", mlog_value(trace("level", 0, "dBFS", "a", "f"), "meters", mm, &fed), -42.5, 0);
    check("LZF level of channel 1", mlog_value(trace("level", 0, "dBFS", "z", "f"), "meters", mm, &fed), -50.0, 0);
    check("channel 2's RMS in FS", mlog_value(trace("rms", 1, "FS"), "meters", mm, &fed), 0.25, 0);
    check("a level without signal (null): no value", mlog_value(trace("level", 0, "dBFS"), "meters",
          meters_msg(0.5, 0.8, 1.6, NAN), &fed), NAN, 0);
    check("an rms of 0 in dBFS: no value", mlog_value(trace("rms", 0, "dBFS"), "meters", meters_msg(0, 0, 1, -1), &fed),
          NAN, 0);
    check("a channel the message lacks: no value", mlog_value(trace("rms", 5, "FS"), "meters", mm, &fed), NAN, 0);
    const std::string ro = "{\"type\":\"readout\",\"measurements\":{\"spectrum\":[{\"f1_hz\":997.5,\"thd_pct\":0.0123,"
                           "\"snr_db\":null}],\"waveform\":[{\"freq_hz\":1000.25}]}}";
    check("peak frequency from a readout", mlog_value(trace("peak_freq", 0, "Hz"), "readout", ro, &fed), 997.5, 0);
    check("THD from a readout", mlog_value(trace("thd", 0, "%"), "readout", ro, &fed), 0.0123, 0);
    check("frequency by crossings from a readout", mlog_value(trace("freq", 0, "Hz"), "readout", ro, &fed), 1000.25, 0);
    check("SNR null: no value", mlog_value(trace("snr", 0, "dB"), "readout", ro, &fed), NAN, 0);
    mlog_value(trace("peak_freq", 0, "Hz"), "meters", mm, &fed);
    check("a meters message does not feed a spectrum reading (1 = fed)", fed ? 1 : 0, 0, 0);
    mlog_value(trace("rms", 0, "FS"), "readout", ro, &fed);
    check("a readout does not feed a meters reading (1 = fed)", fed ? 1 : 0, 0, 0);

    std::printf("the harmonic fit's readings from a meters message (interfaces.md, Section 26.6)\n");
    const std::string hm =
        "{\"type\":\"meters\",\"channels\":[{\"rms\":0.5,\"harmonics\":{\"reading\":true,\"on\":true,"
        "\"freq_hz\":997.0,\"level_dbfs\":-6.02,\"phase_deg\":12.5,\"thd_db\":-80.0,\"thd_pct\":0.01,"
        "\"hd_dbc\":[-81.0,-90.0,-100.5,null],\"periods\":99}},{\"rms\":0.25,\"harmonics\":{\"reading\":false,"
        "\"on\":true,\"freq_hz\":null,\"level_dbfs\":null,\"phase_deg\":null,\"thd_db\":null,\"thd_pct\":null,"
        "\"hd_dbc\":[null,null,null,null],\"periods\":null}}]}";
    check("THD (fit) in %", mlog_value(trace("thd_fit", 0, "%"), "meters", hm, &fed), 0.01, 0);
    check("  fed by a meters message (1 = yes)", fed ? 1 : 0, 1, 0);
    check("THD (fit) in dB", mlog_value(trace("thd_fit", 0, "dB"), "meters", hm, &fed), -80.0, 0);
    check("2nd harmonic (fit) in dBc", mlog_value(trace("h2_fit", 0, "dBc"), "meters", hm, &fed), -81.0, 0);
    check("4th harmonic (fit) in dBc", mlog_value(trace("h4_fit", 0, "dBc"), "meters", hm, &fed), -100.5, 0);
    check("5th harmonic not read (null): no value", mlog_value(trace("h5_fit", 0, "dBc"), "meters", hm, &fed), NAN, 0);
    check("fundamental (fit) in dBFS, as the message gives it",
          mlog_value(trace("fund_fit", 0, "dBFS"), "meters", hm, &fed), -6.02, 0);
    check("fundamental phase (fit) in degrees", mlog_value(trace("phase_fit", 0, "\xc2\xb0"), "meters", hm, &fed),
          12.5, 0);
    check("channel 2 without a reading in the interval: no value",
          mlog_value(trace("thd_fit", 1, "%"), "meters", hm, &fed), NAN, 0);
    check("a meters message without the fit (layout version 2): no value",
          mlog_value(trace("thd_fit", 0, "%"), "meters", mm, &fed), NAN, 0);
    mlog_value(trace("thd_fit", 0, "%"), "readout", ro, &fed);
    check("a readout does not feed a fit reading (1 = fed)", fed ? 1 : 0, 0, 0);
    MetersLog fit;
    fit.enabled = true;
    mlog_set_page_traces(&fit, 1, {trace("rms", 0, "dBFS"), trace("h2_fit", 0, "dBc")});
    check("not saving: the fit not needed by the log (1 = needed)", mlog_wants_harmonics(&fit) ? 1 : 0, 0, 0);
    mlog_set_recording(&fit, true);
    check("saving a trace that takes the fit: the fit needed (1 = needed)", mlog_wants_harmonics(&fit) ? 1 : 0, 1, 0);
    check("  and the meters messages (1 = yes)", mlog_wants(&fit, "meters") ? 1 : 0, 1, 0);
    mlog_page_closed(&fit, 1);
    check("  still needed for the traces held after the page closed (1 = needed)", mlog_wants_harmonics(&fit) ? 1 : 0,
          1, 0);
    mlog_set_page_traces(&fit, 2, {trace("rms", 0, "dBFS")});
    check("saving traces without a fit reading: not needed (1 = needed)", mlog_wants_harmonics(&fit) ? 1 : 0, 0, 0);
    mlog_set_recording(&fit, false);

    std::printf("the Note and the samples, s and RPM units (framework_plan.md, Section 93.9)\n");
    const std::string nr = "{\"type\":\"readout\",\"rate\":48000,\"measurements\":{\"spectrum\":[{\"f1_hz\":463.0,"
                           "\"level_dbfs\":-20.0},{\"f1_hz\":440.0,\"level_dbfs\":-70.0}],\"waveform\":[{\"freq_hz\":"
                           "82.40689},{\"freq_hz\":440.0}]}}";
    MlogTrace nt = trace("note", 0, "note");
    check("Note of 463 Hz against A4 = 440 Hz: the MIDI number 69 + 1", mlog_value(nt, "readout", nr, &fed), 70, 0);
    check("  fed by a readout (1 = yes)", fed ? 1 : 0, 1, 0);
    mlog_value(nt, "meters", mm, &fed);
    check("  not by a meters message (1 = fed)", fed ? 1 : 0, 0, 0);
    nt.unit = "cents";
    check("  in cents: 100 (12 log2(463/440) - 1)", mlog_value(nt, "readout", nr, &fed),
          100.0 * (12.0 * std::log2(463.0 / 440.0) - 1.0), 1e-9);
    nt.unit = "note";
    nt.source = "crossings";
    check("Source crossings: 82.40689 Hz is E2", mlog_value(nt, "readout", nr, &fed), 40, 0);
    nt.source = "peak";
    nt.ref = 442.0;
    check("A4 = 442 Hz: 463 Hz, n = 12 log2(463/442) = 0.80, is still 70", mlog_value(nt, "readout", nr, &fed), 70, 0);
    nt.ref = 440.0;
    MlogTrace n2 = trace("note", 1, "note");
    check("channel 2's fundamental at -70 dBFS, below the gate of -60: no value", mlog_value(n2, "readout", nr, &fed),
          NAN, 0);
    n2.gate = -80.0;
    check("  with a gate of -80 dBFS: A4", mlog_value(n2, "readout", nr, &fed), 69, 0);
    const auto at = [](double f) {
        char buf[300];
        std::snprintf(buf, sizeof(buf), "{\"type\":\"readout\",\"rate\":48000,\"measurements\":{\"spectrum\":"
                      "[{\"f1_hz\":%.17g,\"level_dbfs\":-20.0}],\"waveform\":[]}}", f);
        return std::string(buf);
    };
    check("49.99 cents above A4: A4", mlog_value(nt, "readout", at(440.0 * std::pow(2.0, 0.4999 / 12.0)), &fed), 69, 0);
    check("50.01 cents above A4: A sharp 4", mlog_value(nt, "readout", at(440.0 * std::pow(2.0, 0.5001 / 12.0)), &fed),
          70, 0);
    check("19 912.13 Hz: D sharp 10, past 127", mlog_value(nt, "readout", at(19912.13), &fed), 135, 0);
    nt.ref = 10000.0;
    check("20 Hz against A4 = 10 kHz: below 0", mlog_value(nt, "readout", at(20.0), &fed), -39, 0);
    nt.ref = 440.0;
    check("a spectrum without the fundamental's level: no value", mlog_value(nt, "readout",
          "{\"type\":\"readout\",\"measurements\":{\"spectrum\":[{\"f1_hz\":440.0}]}}", &fed), NAN, 0);
    check("Peak frequency in samples: 48000 / 463", mlog_value(trace("peak_freq", 0, "samples"), "readout", nr, &fed),
          48000.0 / 463.0, 1e-12);
    check("  a readout without the rate: no value", mlog_value(trace("peak_freq", 0, "samples"), "readout", ro, &fed),
          NAN, 0);
    check("in s: 1 / 463", mlog_value(trace("peak_freq", 0, "s"), "readout", nr, &fed), 1.0 / 463.0, 1e-15);
    MlogTrace rp = trace("peak_freq", 0, "RPM");
    check("in RPM, one event per revolution: 60 x 463", mlog_value(rp, "readout", nr, &fed), 27780.0, 1e-9);
    rp.kind = "two";
    rp.count = 3;
    check("  a two-stroke engine of 3 cylinders: 60 x 463 / 3", mlog_value(rp, "readout", nr, &fed), 9260.0, 1e-9);
    rp.kind = "four";
    rp.count = 4;
    check("  a four-stroke engine of 4 cylinders: 60 x 463 / 2", mlog_value(rp, "readout", nr, &fed), 13890.0, 1e-9);
    check("Frequency (crossings) in s: 1 / 82.40689", mlog_value(trace("freq", 0, "s"), "readout", nr, &fed),
          1.0 / 82.40689, 1e-15);
    {
        MetersLog nl;
        nl.enabled = true;
        mlog_set_recording(&nl, true);
        MlogTrace cn = trace("note", 0, "note");
        cn.key += "|peak|440|-60";
        cn.csv_unit = "MIDI (A4=440 Hz)";
        MlogTrace cr = trace("peak_freq", 0, "RPM");
        cr.kind = "four";
        cr.count = 4;
        cr.key += "|four|4";
        cr.csv_unit = "RPM (four-stroke, 4 cylinders)";
        mlog_set_page_traces(&nl, 1, {cn, cr});
        mlog_sample(&nl, (base / "note").string(), "readout", nr, 3000.0);
        const auto ends = [](const std::string& s, const std::string& e) {
            return s.size() >= e.size() && s.compare(s.size() - e.size(), e.size(), e) == 0;
        };
        const std::vector<std::string> nrows = csv_lines(&nl);
        check("the CSV's Note row ends with 70 and MIDI (A4=440 Hz) (1 = yes)",
              nrows.size() == 3 && ends(nrows[1], ",70,MIDI (A4=440 Hz)") ? 1 : 0, 1, 0);
        check("  its RPM row with the machine, quoted for its comma (1 = yes)",
              nrows.size() == 3 && ends(nrows[2], ",13890,\"RPM (four-stroke, 4 cylinders)\"") ? 1 : 0, 1, 0);
        // in volts, with no calibration recorded: the calibration column says so (plan Section 138)
        const std::vector<std::string> prows = csv_lines(&nl, "dbv");
        check("under physical units the RPM row keeps its unit in both unit columns, quoted (1 = yes)",
              prows.size() == 3 && ends(prows[2], ",13890,\"RPM (four-stroke, 4 cylinders)\",13890,"
                                                  "\"RPM (four-stroke, 4 cylinders)\","
                                                  "\"Volts (dBV, V), calibration (unsaved)\"") ? 1 : 0, 1, 0);
        check("  and the Note row its own (1 = yes)",
              prows.size() == 3 && ends(prows[1], ",70,MIDI (A4=440 Hz),70,MIDI (A4=440 Hz),"
                                                  "\"Volts (dBV, V), calibration (unsaved)\"") ? 1 : 0, 1, 0);
        mlog_clear(&nl);
    }

    std::printf("off: nothing written\n");
    MetersLog h;
    mlog_set_page_traces(&h, 1, {trace("rms", 0, "dBFS")});
    mlog_sample(&h, folder, "meters", mm, 1000.0);
    check("records while off", static_cast<double>(mlog_records(&h)), 0, 0);
    check("files while off", seg_files(dir), 0, 0);

    std::printf("saving off at the start: nothing written until Start saving (plan Section 56)\n");
    h.enabled = true;
    mlog_sample(&h, folder, "meters", mm, 1000.0);
    check("records while not saving", static_cast<double>(mlog_records(&h)), 0, 0);
    mlog_set_recording(&h, true);

    std::printf("the pages' traces: their union, each once\n");
    mlog_set_page_traces(&h, 1, {trace("rms", 0, "dBFS"), trace("level", 0, "dBFS")});
    mlog_set_page_traces(&h, 2, {trace("rms", 0, "dBFS"), trace("peak_freq", 0, "Hz")});
    check("traces logged now: three, one shown by both pages", static_cast<double>(mlog_traces_now(&h)), 3, 0);
    const double t0 = 1765584000.0;  // 2025-12-13T00:00:00Z
    mlog_sample(&h, folder, "meters", mm, t0);
    check("a meters message: a value for each of the two meters traces", static_cast<double>(mlog_records(&h)), 2, 0);
    mlog_sample(&h, folder, "readout", ro, t0 + 0.1);
    check("a readout: the peak frequency's value", static_cast<double>(mlog_records(&h)), 3, 0);
    auto rows = csv_lines(&h);
    check("CSV lines: header and 3 rows", static_cast<double>(rows.size()), 4, 0);
    check_text("CSV header", rows.empty() ? "" : rows[0], "time_utc,seconds,trace,value,unit");
    check_text("first row", rows.size() > 1 ? rows[1] : "",
               "2025-12-13T00:00:00.000Z,0.000,\"Channel 1: rms\",-3.0102999566398116,dBFS");
    check_text("third row, the readout's", rows.size() > 3 ? rows[3] : "",
               "2025-12-13T00:00:00.100Z,0.100,\"Channel 1: peak_freq\",997.5,Hz");
    std::printf("the time lines before the header (interfaces.md, Section 37), local time at -05:00\n");
    check("time lines: written and time zero, two forms each", static_cast<double>(g_time_lines.size()), 4, 0);
    const auto line = [](size_t i) { return i < g_time_lines.size() ? g_time_lines[i] : std::string(); };
    check_text("written", line(0), "written: 2025-12-16T10:46:40.250-05:00");
    check_text("written_unix", line(1), "written_unix: 1765900000.250");
    check_text("time zero: the first value's time, seconds = 0", line(2), "time_zero: 2025-12-12T19:00:00.000-05:00");
    check_text("time_zero_unix", line(3), "time_zero_unix: 1765584000.000");
    std::printf("a page closed: its traces leave\n");
    mlog_page_closed(&h, 2);
    check("traces logged now", static_cast<double>(mlog_traces_now(&h)), 2, 0);
    mlog_sample(&h, folder, "readout", ro, t0 + 0.2);
    check("a readout now feeds none: records unchanged", static_cast<double>(mlog_records(&h)), 3, 0);

    std::printf("the CSV under physical units: each value with the calibration of its time (plan Section 138)\n");
    {
        MetersLog ph;
        ph.enabled = true;
        ph.recording = true;
        const std::string pf = (base / "phys").string();
        mlog_set_page_traces(&ph, 1, {trace("rms", 0, "dBFS"), trace("rms", 0, "FS"), trace("peak", 0, "dBFS"),
                                      trace("level", 0, "dBFS")});
        // calibration A: K = 1 V/FS and a full-scale level of 120 dB SPL; then B: K = 2 V/FS, no dB SPL, and the
        // input's volume differing from the calibration's
        MlogCalibration a, b;
        a.name = "Cal A";
        a.inputs = {{0, 1.0, 120.0}};
        b.name = "Cal B";
        b.inputs = {{0, 2.0, std::nan("")}};
        b.volume_warning = "The system volume differs from the calibration's: input 50 % against 40 %";
        mlog_set_calibration(&ph, a);
        mlog_sample(&ph, pf, "meters", mm, t0);
        mlog_set_calibration(&ph, b);
        mlog_sample(&ph, pf, "meters", mm, t0 + 1.0);
        // the rows: the header, then rms dBFS, rms FS, peak dBFS and level dBFS at t0 under A, the same at t0 + 1
        // under B; the fields: time, seconds, title, value, unit, value_fs, unit_fs, calibration
        const std::vector<std::string> fs = csv_lines(&ph), dbv = csv_lines(&ph, "dbv"), dbu = csv_lines(&ph, "dbu"),
                                       spl = csv_lines(&ph, "spl");
        const auto field = [](const std::vector<std::string>& rows, size_t row, size_t col) -> std::string {
            if (row >= rows.size()) return "";
            std::vector<std::string> out(1);
            bool quoted = false;
            const std::string& s = rows[row];
            for (size_t i = 0; i < s.size(); ++i) {
                if (s[i] == '"' && quoted && i + 1 < s.size() && s[i + 1] == '"') {
                    out.back() += '"';
                    ++i;
                } else if (s[i] == '"') {
                    quoted = !quoted;
                } else if (s[i] == ',' && !quoted) {
                    out.emplace_back();
                } else {
                    out.back() += s[i];
                }
            }
            return col < out.size() ? out[col] : "";
        };
        const auto num = [&field](const std::vector<std::string>& rows, size_t row) {
            const std::string s = field(rows, row, 3);
            return s.empty() ? std::nan("") : std::stod(s);
        };
        check("rows: the header and 8 values", static_cast<double>(dbv.size()), 9, 0);
        const double rms_db = num(fs, 1), rms = num(fs, 2), peak = num(fs, 3), level = num(fs, 4);
        const double sq2 = std::sqrt(2.0), dbu_dbv = -20.0 * std::log10(std::sqrt(0.6));
        const std::string cal_a = "Volts (dBV, V), calibration Cal A";
        const std::string cal_b = "Volts (dBV, V), calibration Cal B; the system volume differs from the "
                                  "calibration's: input 50 % against 40 %";
        check("dBV, rms dBFS under A: plus 20 log10(1/sqrt 2)", num(dbv, 1), rms_db + 20.0 * std::log10(1.0 / sq2),
              1e-12);
        check_text("  its unit", field(dbv, 1, 4), "dBV");
        check_text("  its calibration, A's", field(dbv, 1, 7), cal_a);
        check("  its full-scale value kept", num(fs, 1), std::stod(field(dbv, 1, 5)), 0);
        check("dBV, the same under B: plus 20 log10(2/sqrt 2)", num(dbv, 5), rms_db + 20.0 * std::log10(2.0 / sq2),
              1e-12);
        check_text("  its calibration, B's with the volume's warning", field(dbv, 5, 7), cal_b);
        check("dBV, rms FS under A: times 1, in V", num(dbv, 2), rms * 1.0, 1e-15);
        check("  under B: times 2", num(dbv, 6), rms * 2.0, 1e-15);
        check_text("  its unit", field(dbv, 6, 4), "V");
        check("dBV, a peak kept in dBFS under B: 10^(v/20) x 2, in V", num(dbv, 7), std::pow(10.0, peak / 20.0) * 2.0,
              1e-15);
        check_text("  its unit", field(dbv, 7, 4), "V");
        check("dBu, rms dBFS under A: dBV's plus 2.2185 dB", num(dbu, 1),
              rms_db + 20.0 * std::log10(1.0 / sq2) + dbu_dbv, 1e-12);
        check_text("  its unit and calibration", field(dbu, 1, 4) + " | " + field(dbu, 1, 7),
                   "dBu | Volts (dBu, V), calibration Cal A");
        check("dB SPL, the level under A: plus 120", num(spl, 4), level + 120.0, 1e-12);
        check_text("  its unit", field(spl, 4, 4), "dB SPL");
        check("  under B, which has no dB SPL: as it is", num(spl, 8), level, 0);
        check_text("  in dBFS", field(spl, 8, 4), "dBFS");
        check("Pa, rms FS under A: times sqrt(2) p0 10^(120/20)", num(spl, 2), rms * sq2 * 20e-6 * 1e6, 1e-12);
        check_text("  its unit", field(spl, 2, 4), "Pa");
        check("  under B: as it is, in FS", num(spl, 6), rms, 0);
        check_text("  its unit", field(spl, 6, 4), "FS");
        check("a peak under B in dB SPL, no factor: a level as it is", num(spl, 7), peak, 0);
        check_text("  in dBFS", field(spl, 7, 4), "dBFS");
        // the length kept: 10 s, a value at t0 + 100; the cutoff t0 + 90 passes B's start, so A leaves and B stays
        mlog_set_seconds(&ph, 10.0);
        mlog_sample(&ph, pf, "meters", mm, t0 + 100.0);
        MlogView pv;
        const bool viewed = mlog_view(&ph, &pv);
        check("the length passed: the calibrations kept, B alone (1 = yes)",
              viewed && pv.cals.size() == 1 && pv.cals[0].name == "Cal B" ? 1 : 0, 1, 0);
        if (viewed) mlog_release(&ph);
        mlog_clear(&ph);
        check("Clear: no calibration kept", static_cast<double>(ph.cals.size()), 0, 0);
    }

    std::printf("Clear while a download reads: the files wait for its end\n");
    MlogView v;
    mlog_view(&h, &v);
    mlog_clear(&h);
    check("after Clear: records", static_cast<double>(mlog_records(&h)), 0, 0);
    check("after Clear, the view out: its file still there", seg_files(dir), 1, 0);
    mlog_release(&h);
    check("after the release: no file", seg_files(dir), 0, 0);

    std::printf("the length kept: 10 s, values every 0.1 s for 30 s, segments of 1 s\n");
    mlog_set_seconds(&h, 10.0);
    mlog_set_page_traces(&h, 1, {trace("rms", 0, "FS")});
    for (int i = 0; i <= 300; ++i) mlog_sample(&h, folder, "meters", mm, t0 + 0.1 * i);
    rows = csv_lines(&h);
    // the newest at 30.0 s, the length reaching back to 20.0 s: the values at 20.0 to 30.0 s, both ends included,
    // up to the rounding of 0.1 i
    check("rows within the length (10 s at 10 values a second, both ends)", static_cast<double>(rows.size()) - 1, 101, 1);
    check("segment files: about 11 seconds' worth", seg_files(dir), 11, 1);
    check("the state's count of records, counted from the files' spans", static_cast<double>(mlog_records(&h)), 101, 2);

    std::printf("Stop saving keeps the log; Start saving continues it, with a gap\n");
    mlog_clear(&h);
    mlog_set_seconds(&h, 36000.0);
    mlog_sample(&h, folder, "meters", mm, t0);
    mlog_set_recording(&h, false);
    check("after Stop saving: the records gathered are written (files)", seg_files(dir), 1, 0);
    mlog_sample(&h, folder, "meters", mm, t0 + 1.0);
    check("  a value while not saving is not written (records)", static_cast<double>(mlog_records(&h)), 1, 0);
    mlog_set_recording(&h, true);
    mlog_sample(&h, folder, "meters", mm, t0 + 2.0);
    rows = csv_lines(&h);
    check("after Start saving: appended (rows)", static_cast<double>(rows.size()) - 1, 2, 0);
    check_text("  the second row at 2 s, the gap kept", rows.size() > 2 ? rows[2].substr(0, 30) : "",
               "2025-12-13T00:00:02.000Z,2.000");

    std::printf("another data folder; the files of an earlier run\n");
    const fs::path other = base / "other";
    fs::create_directories(other / "meters_log");
    std::ofstream(other / "meters_log" / "seg-77.mlg") << "an earlier run";
    std::ofstream(other / "meters_log" / "notes.txt") << "not ours";
    mlog_sample(&h, other.string(), "meters", mm, t0 + 40.0);
    check("the old folder's files deleted", seg_files(dir), 0, 0);
    csv_lines(&h);
    check("the new folder: the earlier run's file gone, one new", seg_files(other / "meters_log"), 1, 0);
    check("  a file that is not a segment stays (1 = yes)", fs::exists(other / "meters_log" / "notes.txt") ? 1 : 0, 1, 0);

    std::printf("a folder that cannot be written\n");
    MetersLog bad;
    bad.enabled = true;
    bad.recording = true;
    mlog_set_page_traces(&bad, 1, {trace("rms", 0, "FS")});
    std::ofstream(base / "a_file") << "x";
    mlog_sample(&bad, (base / "a_file").string(), "meters", mm, t0);
    check("a view when the values cannot be written (1 = taken)", mlog_view(&bad, &v) ? 1 : 0, 0, 0);
    check("an error is said (1 = yes)", bad.error.empty() ? 0 : 1, 1, 0);
    check("  the time of the first value not written (framework_plan.md, Section 138)", bad.error_t, t0, 0);
    std::printf("  (the error: %s)\n", bad.error.c_str());

    std::printf("saving, the last page closes: its traces stay and are logged on (plan Section 56.4)\n");
    MetersLog k;
    k.enabled = true;
    mlog_set_recording(&k, true);
    const fs::path held = base / "held";
    fs::create_directories(held);
    mlog_set_page_traces(&k, 3, {trace("rms", 0, "dBFS"), trace("peak_freq", 0, "Hz")});
    check("saving needs the meters messages (1 = yes)", mlog_wants(&k, "meters") ? 1 : 0, 1, 0);
    check("  and the readouts (1 = yes)", mlog_wants(&k, "readout") ? 1 : 0, 1, 0);
    mlog_page_closed(&k, 3);
    check("the last page closed while saving: traces logged now", static_cast<double>(mlog_traces_now(&k)), 2, 0);
    check("  still needs the meters messages (1 = yes)", mlog_wants(&k, "meters") ? 1 : 0, 1, 0);
    mlog_sample(&k, held.string(), "meters", mm, t0);
    mlog_sample(&k, held.string(), "readout", ro, t0 + 0.1);
    check("  a meters message and a readout still write a value each (records)", static_cast<double>(mlog_records(&k)),
          2, 0);
    mlog_set_page_traces(&k, 4, {trace("level", 0, "dBFS")});
    check("a page sends its traces: they take over from the held ones (traces)", static_cast<double>(mlog_traces_now(&k)),
          1, 0);
    check("  the readouts no longer needed (1 = yes)", mlog_wants(&k, "readout") ? 0 : 1, 1, 0);
    mlog_page_closed(&k, 4);
    check("that page closes while saving: its traces held (traces)", static_cast<double>(mlog_traces_now(&k)), 1, 0);
    mlog_set_recording(&k, false);
    check("Stop saving drops the held traces (traces)", static_cast<double>(mlog_traces_now(&k)), 0, 0);
    check("  and needs nothing (1 = yes)", mlog_wants(&k, "meters") || mlog_wants(&k, "readout") ? 0 : 1, 1, 0);
    mlog_set_page_traces(&k, 5, {trace("rms", 0, "dBFS")});
    mlog_page_closed(&k, 5);
    check("not saving, the last page closes: its traces leave as before (traces)",
          static_cast<double>(mlog_traces_now(&k)), 0, 0);
    mlog_set_recording(&k, true);
    mlog_set_page_traces(&k, 6, {trace("rms", 0, "dBFS")});
    mlog_set_page_traces(&k, 7, {trace("crest", 1, "dB")});
    mlog_page_closed(&k, 7);
    check("saving, a page closes while another shows traces: its traces leave as before (traces)",
          static_cast<double>(mlog_traces_now(&k)), 1, 0);
    mlog_clear(&k);

    std::printf("two instances in one data folder (framework_plan.md, Section 148): the second keeps meters_log/2\n");
    {
        const fs::path shared = base / "shared";
        MetersLog one, two;
        for (MetersLog* m : {&one, &two}) {
            m->enabled = true;
            mlog_set_recording(m, true);
            mlog_set_page_traces(m, 1, {trace("rms", 0, "dBFS")});
        }
        auto written = [](MetersLog* m) {  // a view writes the gathered records first (mlog_view)
            MlogView v;
            if (mlog_view(m, &v)) mlog_release(m);
        };
        gw_set_instance(1);
        mlog_sample(&one, shared.string(), "meters", mm, t0 + 500.0);
        written(&one);
        const int first = seg_files(shared / "meters_log");
        gw_set_instance(2);
        mlog_sample(&two, shared.string(), "meters", mm, t0 + 500.0);
        written(&two);
        check("instance 1 wrote one segment file", first, 1, 0);
        check("  still there after instance 2's first write", seg_files(shared / "meters_log"), first, 0);
        check("  instance 2's in meters_log/2", seg_files(shared / "meters_log" / "2"), 1, 0);
        check("  instance 1's records", static_cast<double>(mlog_records(&one)), 1, 0);
        check("  instance 2's records", static_cast<double>(mlog_records(&two)), 1, 0);
        mlog_clear(&one);
        mlog_clear(&two);
        gw_set_instance(1);
    }

    mlog_clear(&h);
    std::error_code ec;
    fs::remove_all(base, ec);
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    return g_failed == 0 ? 0 : 1;
}
