"""The gateway's side of plan Section 93.9: the trend log computes the Note reading (the MIDI number or the cents, with
the trace's source, reference and gate) and the samples, s and RPM units of the two frequency readings as the Meters
page does (gateway/src/meters_log.h and .cpp: MlogTrace's new fields, note_value, frequency_in, the CSV's unit column
as the page names it, quoted when it holds a comma); the page's trace list carries those settings (gateway/src/
meters.cpp, log_message); and the readout gives the input's sample rate of its measurements, `rate`, which the
periodicity needs (gateway/src/main_page.cpp, main_readout). Each edit replaces text that must occur exactly once;
nothing is written unless every edit applies. Run from the repository's root.
"""
from pathlib import Path

EDITS = {
"gateway/src/meters_log.h": [
("""// A trace as a page names it (meters.js: reading, channel, unit, weighting and time of a sound level), with the page's
// key and title.
struct MlogTrace {
    std::string key;      // the page's identity of the trace: reading, channel, unit, weighting and time
    std::string reading;  // rms, ac_rms, mean, peak, pkpk, max, min, crest, level, peak_hold, peak_freq, freq, thd,
                          // thdn, snr; the harmonic fit's thd_fit, h2_fit to h5_fit, fund_fit, phase_fit
    // (a fit reading's unit: thd_fit % or dB, h2_fit to h5_fit dBc, fund_fit dBFS, phase_fit °)
    int ch = 0;
    std::string unit;     // the unit the value is kept in: dBFS, FS, ratio, dB, Hz, %
    std::string weighting = "a", time = "f";  // a sound level's
    std::string title;    // as the page's CSV names it
};
""",
"""// A trace as a page names it (meters.js: reading, channel, unit, weighting and time of a sound level, a Note's source,
// reference and gate, a frequency's machine in RPM), with the page's key and title and the unit its CSV writes.
struct MlogTrace {
    std::string key;      // the page's identity of the trace: reading, channel, unit, weighting and time, and a Note's
                          // or RPM's settings
    std::string reading;  // rms, ac_rms, mean, peak, pkpk, max, min, crest, level, peak_hold, peak_freq, freq, note,
                          // thd, thdn, snr; the harmonic fit's thd_fit, h2_fit to h5_fit, fund_fit, phase_fit
    // (a fit reading's unit: thd_fit % or dB, h2_fit to h5_fit dBc, fund_fit dBFS, phase_fit °)
    int ch = 0;
    std::string unit;     // the unit the value is kept in: dBFS, FS, ratio, dB, Hz, %; a frequency's samples, s or RPM;
                          // a Note's note (the MIDI number) or cents (framework_plan.md, Section 93.9)
    std::string weighting = "a", time = "f";  // a sound level's
    // A Note's: its source, "peak" (the spectrum's fundamental, f1_hz) or "crossings" (the waveform's freq_hz), its
    // reference A4 in Hz, and its gate, the spectrum's fundamental level (level_dbfs) in dBFS below which it gives none.
    std::string source = "peak";
    double ref = 440.0, gate = -60.0;
    // A frequency's in RPM: the machine, "events", "two" or "four" (stroke), and its count of events or cylinders.
    std::string kind = "events";
    double count = 1.0;
    std::string title;     // as the page's CSV names it
    std::string csv_unit;  // the unit as the page's CSV names it where it differs from unit: a Note's, RPM's
};
"""),
],
"gateway/src/meters_log.cpp": [
("""                             {"fund_fit", "harmonics", "level_dbfs"}, {"phase_fit", "harmonics", "phase_deg"}};
""",
"""                             {"fund_fit", "harmonics", "level_dbfs"}, {"phase_fit", "harmonics", "phase_deg"},
                             // the Note (framework_plan.md, Section 93.9): fed by the readout, its frequency from
                             // its source (note_value)
                             {"note", "spectrum", "f1_hz"}};
"""),
("""    return std::strcmp(source, "meters") == 0 ? meters : (std::strcmp(source, "readout") == 0 && !meters);
}
""",
"""    return std::strcmp(source, "meters") == 0 ? meters : (std::strcmp(source, "readout") == 0 && !meters);
}

// A Note's value (framework_plan.md, Section 93.9; meters.js, chromatic): the frequency f on the chromatic scale
// against the trace's A4, n = 12 log2(f / ref) semitones (Eq. 346) and the nearest N = floor(n + 1/2): the MIDI number
// 69 + N (Eq. 347) for unit "note", the cents 100 (n - N) for "cents". NaN without a positive f and reference, and
// while the spectrum's fundamental level is below the gate or not given.
double note_value(const MlogTrace& tr, double f, double level) {
    if (!(level >= tr.gate) || !(f > 0.0) || !(tr.ref > 0.0)) return NAN;
    const double n = 12.0 * std::log2(f / tr.ref), N = std::floor(n + 0.5);
    return tr.unit == "cents" ? 100.0 * (n - N) : 69.0 + N;
}

// A frequency f (Hz) in the trace's unit (meters.js, inUnit): Hz; samples, the periodicity rate / f (Eq. 350); s, the
// period 1 / f; RPM, 60 f / k (Eq. 351), k being the count of events or of a two-stroke engine's cylinders, or half
// the cylinders of a four-stroke engine (Eq. 353). NaN where none follows.
double frequency_in(const MlogTrace& tr, double f, double rate) {
    if (tr.unit == "Hz") return f;
    if (!(f > 0.0)) return NAN;
    if (tr.unit == "samples") return rate > 0.0 ? rate / f : NAN;
    if (tr.unit == "s") return 1.0 / f;
    if (tr.unit == "RPM") {
        const double k = tr.kind == "four" ? tr.count / 2.0 : tr.count;
        return k > 0.0 ? 60.0 * f / k : NAN;
    }
    return f;
}
"""),
("""std::string csv_quoted(const std::string& s) {
    std::string out = "\\"";
    for (char c : s) out += c == '"' ? std::string("\\"\\"") : std::string(1, c);
    return out + "\\"";
}
""",
"""std::string csv_quoted(const std::string& s) {
    std::string out = "\\"";
    for (char c : s) out += c == '"' ? std::string("\\"\\"") : std::string(1, c);
    return out + "\\"";
}

// A CSV field as the page writes it (meters.js, csvField): quoted, its quotes doubled, when it holds a comma, a quote
// or a line break, as RPM's machine does; as it is otherwise.
std::string csv_field(const std::string& s) {
    return s.find_first_of(",\\"\\r\\n") == std::string::npos ? s : csv_quoted(s);
}
"""),
("""    yyjson_val* root = yyjson_doc_get_root(doc);
    yyjson_val* v = nullptr;
    if (std::strcmp(r->src, "meters") == 0 || std::strcmp(r->src, "level") == 0) {
""",
"""    yyjson_val* root = yyjson_doc_get_root(doc);
    yyjson_val* v = nullptr;
    double level = NAN, rate = NAN;  // a Note's gate level; the readout's sample rate, for a periodicity
    if (std::strcmp(r->src, "meters") == 0 || std::strcmp(r->src, "level") == 0) {
"""),
("""    } else {
        yyjson_val* m = yyjson_obj_get(root, "measurements");
        yyjson_val* c = at_index(m != nullptr ? yyjson_obj_get(m, r->src) : nullptr, tr.ch);
        if (c != nullptr) v = yyjson_obj_get(c, r->key);
    }
    double x = v != nullptr && yyjson_is_num(v) ? yyjson_get_num(v) : NAN;
    yyjson_doc_free(doc);
    if (!std::isfinite(x)) return NAN;
""",
"""    } else {
        yyjson_val* m = yyjson_obj_get(root, "measurements");
        if (tr.reading == "note") {
            // a Note (meters.js, noteReading): its source's frequency, and the spectrum's fundamental level on its
            // channel for its gate
            yyjson_val* s = at_index(m != nullptr ? yyjson_obj_get(m, "spectrum") : nullptr, tr.ch);
            yyjson_val* lv = s != nullptr ? yyjson_obj_get(s, "level_dbfs") : nullptr;
            level = lv != nullptr && yyjson_is_num(lv) ? yyjson_get_num(lv) : NAN;
            const bool crossings = tr.source == "crossings";
            yyjson_val* c = crossings ? at_index(m != nullptr ? yyjson_obj_get(m, "waveform") : nullptr, tr.ch) : s;
            if (c != nullptr) v = yyjson_obj_get(c, crossings ? "freq_hz" : "f1_hz");
        } else {
            yyjson_val* c = at_index(m != nullptr ? yyjson_obj_get(m, r->src) : nullptr, tr.ch);
            if (c != nullptr) v = yyjson_obj_get(c, r->key);
        }
        yyjson_val* rv = yyjson_obj_get(root, "rate");
        rate = rv != nullptr && yyjson_is_num(rv) ? yyjson_get_num(rv) : NAN;
    }
    double x = v != nullptr && yyjson_is_num(v) ? yyjson_get_num(v) : NAN;
    yyjson_doc_free(doc);
    if (!std::isfinite(x)) return NAN;
    if (tr.reading == "note") return note_value(tr, x, level);
    if (tr.reading == "peak_freq" || tr.reading == "freq") return frequency_in(tr, x, rate);
"""),
("""                const MlogTrace& tr = v.traces[r.id];
                const bool has = std::isfinite(r.v);
                std::string value = has ? mlog_js_number(r.v) : "", unit = tr.unit;
                if (physical) {
                    const auto c = conv->find(tr.key);
                    if (c != conv->end()) {
                        unit = c->second.unit;
""",
"""                const MlogTrace& tr = v.traces[r.id];
                const bool has = std::isfinite(r.v);
                // the unit as the page's CSV names it: a Note's and RPM's self-describing (Section 93.9), any
                // other's the unit kept
                const std::string named = csv_field(tr.csv_unit.empty() ? tr.unit : tr.csv_unit);
                std::string value = has ? mlog_js_number(r.v) : "", unit = named;
                if (physical) {
                    const auto c = conv->find(tr.key);
                    if (c != conv->end()) {
                        unit = csv_field(c->second.unit);
"""),
("""                if (physical) out += "," + (has ? mlog_js_number(r.v) : std::string()) + "," + tr.unit + cal;
""",
"""                if (physical) out += "," + (has ? mlog_js_number(r.v) : std::string()) + "," + named + cal;
"""),
],
"gateway/src/meters.cpp": [
("""            tr.title = text("title", "");
            if (tr.ch >= 0 && tr.ch < 64) traces.push_back(tr);
""",
"""            tr.title = text("title", "");
            // a Note's source, reference and gate, a frequency's machine for RPM, and the unit the page's CSV names
            // (framework_plan.md, Section 93.9)
            auto num = [o](const char* k, double def) {
                yyjson_val* v = yyjson_obj_get(o, k);
                return v != nullptr && yyjson_is_num(v) ? yyjson_get_num(v) : def;
            };
            tr.source = text("source", "peak");
            tr.ref = num("ref", 440.0);
            tr.gate = num("gate", -60.0);
            tr.kind = text("kind", "events");
            tr.count = num("count", 1.0);
            tr.csv_unit = text("csv_unit", "");
            if (tr.ch >= 0 && tr.ch < 64) traces.push_back(tr);
"""),
],
"gateway/src/main_page.cpp": [
("""    std::vector<double> hints;
    SpecPower sp;
    if (spectrum_power_rows(&sp)) {
        const ResultBuffer& h = g_spec_res.h;
""",
"""    std::vector<double> hints;
    SpecPower sp;
    double rate = kNaN;  // the input's sample rate of the measurements, for the Meters page's periodicity (Section 93.9)
    if (spectrum_power_rows(&sp)) {
        const ResultBuffer& h = g_spec_res.h;
        rate = sp.fs;
"""),
("""            if (frames >= 2) {
                std::vector<MeasWaveform> w = meas_waveform(x.data(), frames, ch, static_cast<double>(G->stream->rate),
""",
"""            if (frames >= 2) {
                rate = static_cast<double>(G->stream->rate);
                std::vector<MeasWaveform> w = meas_waveform(x.data(), frames, ch, static_cast<double>(G->stream->rate),
"""),
("""    if (G->reader_on) jset_int(d, o, "missed_frames", static_cast<int64_t>(G->reader.missed_total));
    std::string text = json_text(d, o);
""",
"""    if (G->reader_on) jset_int(d, o, "missed_frames", static_cast<int64_t>(G->reader.missed_total));
    jset_num_or_null(d, o, "rate", rate);
    std::string text = json_text(d, o);
"""),
],
}


def main():
    out = {}
    for name, edits in EDITS.items():
        raw = Path(name).read_bytes().decode("utf-8")
        text = raw.replace("\r\n", "\n")
        if "note_value" in text or "csv_unit" in text or '"rate", rate' in text:
            raise SystemExit(f"{name}: already applied, nothing written")
        for old, new in edits:
            n = text.count(old)
            if n != 1:
                raise SystemExit(f"{name}: an anchor occurs {n} times, nothing written: {old[:70]!r}")
            text = text.replace(old, new)
        out[name] = text.replace("\n", "\r\n") if "\r\n" in raw else text
    for name, text in out.items():
        Path(name).write_bytes(text.encode("utf-8"))
        print("edited", name)


if __name__ == "__main__":
    main()
