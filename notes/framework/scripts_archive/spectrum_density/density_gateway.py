r"""The spectrum's density view, the gateway's side (framework_plan.md, Section 60; the user's choices of 13 December
2026): the readout's noise density in dBFS/sqrt(Hz), a full-scale sine's power in 1 Hz as 0 dB (10 log10 2 = 3.01 dB
above the former dB re FS^2/Hz), the measurements CSV's unit and the calibrated rows that follow from it (dBV, dBu and
dB SPL per sqrt(Hz)), and the spectrum's Save CSV in dBFS/sqrt(Hz) when asked with ?units=density (each value less
10 log10 of the window's noise bandwidth in Hz; the cross row the same; -300 kept). The Python check library
(scm_client/measure.py) and its check follow. Run once from the repository's root; the files keep their line ends:

    python notes/framework/scripts_archive/spectrum_density/density_gateway.py"""
from pathlib import Path

ROOT = Path.cwd()


def edit(rel, pairs):
    p = ROOT / rel
    s = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for a, b in pairs:
        a = a.replace("\n", nl)
        b = b.replace("\n", nl)
        k = s.count(a)
        if k != 1:
            raise SystemExit(f"{rel}: {k} matches for:\n{a[:300]}")
        s = s.replace(a, b)
    p.write_bytes(s.encode("utf-8"))
    print("edited", rel)


# ---- the readout's noise density ----------------------------------------------------------------------------------------
edit("gateway/src/measure.cpp", [
    ("""// - the noise as an rms level in the band (dBFS) and as a mean one-sided density (dB relative to FS^2/Hz);
""", """// - the noise as an rms level in the band (dBFS) and as a mean one-sided density in dBFS/sqrt(Hz): dB relative to a
//   full-scale sine's power (0.5 FS^2) in 1 Hz, the reference of converter datasheets' noise spectral density and of
//   the spectrum's density view (framework_plan.md, Section 60);
"""),
    ("""    out.noise_density_db = p_noise > 0 ? db10(p_noise / bw) : kNaN;
""", """    out.noise_density_db = p_noise > 0 ? db10(p_noise / bw) + db10(2.0) : kNaN;  // re 0.5 FS^2/Hz (Section 60)
"""),
])

edit("frontend/scm_client/measure.py", [
    ("""    - the noise as an rms level in the band (dBFS) and as a mean one-sided density (dB relative to FS^2/Hz);
""", """    - the noise as an rms level in the band (dBFS) and as a mean one-sided density in dBFS/sqrt(Hz), dB relative to
      a full-scale sine's power (0.5 FS^2) in 1 Hz (framework_plan.md, Section 60);
"""),
    ("""        "noise_density_db": _db(p_noise / bw) if p_noise > 0 else None,
""", """        "noise_density_db": _db(p_noise / bw) + _db(2.0) if p_noise > 0 else None,
"""),
])

edit("frontend/checks/processing_checks.py", [
    ("""    check("spectrum, 7-term window: noise density, sigma^2 / (fs / 2) (dB re FS^2/Hz)", m7["noise_density_db"],
          10 * math.log10(sigma ** 2 / (rate / 2)), 0.1)
""", """    check("spectrum, 7-term window: noise density, sigma^2 / (fs / 2) / 0.5 (dBFS/sqrt(Hz))", m7["noise_density_db"],
          10 * math.log10(sigma ** 2 / (rate / 2) / 0.5), 0.1)
"""),
])

# ---- the measurements CSV's unit and the calibrated rows ----------------------------------------------------------------
edit("gateway/src/files.cpp", [
    ("""                                 {"noise_density_db", "noise density", "dB re FS^2/Hz"}};
""", """                                 {"noise_density_db", "noise density", "dBFS/sqrt(Hz)"}};
"""),
])

edit("gateway/src/calexport.h", [
    ("""// - a density in dB re 1 FS^2/Hz plus 20 log10 K gives dB re 1 V^2/Hz;
""", """// - a density in dBFS/sqrt(Hz), a full-scale sine's power in 1 Hz as 0 dB, takes the level's offsets: dBV/sqrt(Hz)
//   (dB re 1 V/sqrt(Hz)), dBu/sqrt(Hz) and dB SPL/sqrt(Hz) (framework_plan.md, Section 60);
"""),
])

edit("gateway/src/calexport.cpp", [
    ("""// A frequency trace in dBFS: per channel dBV and dBu (and dB SPL for an input with L_FS).
Units levels(const CalExportSource& cal, Trace* t, const char* prefix, const char* kind) {
    std::vector<std::pair<std::string, std::vector<double>>> added;
    Units units;
    const bool input = kind[0] == 'i';
""", """// A frequency trace in dBFS: per channel dBV and dBu (and dB SPL for an input with L_FS). A spectrum in its density
// view (dBFS/sqrt(Hz), framework_plan.md Section 60) takes the same offsets, each unit per sqrt(Hz).
Units levels(const CalExportSource& cal, Trace* t, const char* prefix, const char* kind) {
    std::vector<std::pair<std::string, std::vector<double>>> added;
    Units units;
    const bool input = kind[0] == 'i';
    const bool density = t->unit == "dBFS/sqrt(Hz)";
"""),
    ("""            added.emplace_back(t->columns[i] + "_dBV", std::move(a));
            added.emplace_back(t->columns[i] + "_dBu", std::move(b));
            units.insert("_dBV in dBV, _dBu in dBu");
""", """            added.emplace_back(t->columns[i] + "_dBV", std::move(a));
            added.emplace_back(t->columns[i] + "_dBu", std::move(b));
            units.insert(density ? "_dBV in dBV/sqrt(Hz), _dBu in dBu/sqrt(Hz)" : "_dBV in dBV, _dBu in dBu");
"""),
    ("""            added.emplace_back(t->columns[i] + "_dBSPL", std::move(a));
            units.insert("_dBSPL in dB SPL");
""", """            added.emplace_back(t->columns[i] + "_dBSPL", std::move(a));
            units.insert(density ? "_dBSPL in dB SPL/sqrt(Hz)" : "_dBSPL in dB SPL");
"""),
    ("""// full-scale sine gain rows in dBV, dBu and dB SPL, a density in dB re FS^2/Hz gains one in dB re 1 V^2/Hz.
""", """// full-scale sine gain rows in dBV, dBu and dB SPL, a density in dBFS/sqrt(Hz) gains them per sqrt(Hz).
"""),
    ("""        } else if (ends_with(label, " (dB re FS^2/Hz)")) {
            const std::string base = label.substr(0, label.size() - std::char_traits<char>::length(" (dB re FS^2/Hz)"));
            cands.push_back({base + " (dB re 1 V^2/Hz)", 1, 5});
        } else {""", """        } else if (ends_with(label, " (dBFS/sqrt(Hz))")) {  // a density, a full-scale sine's power in 1 Hz as 0 dB
            const std::string base = label.substr(0, label.rfind(" ("));
            cands.push_back({base + " (dBV/sqrt(Hz))", 1, 2});
            cands.push_back({base + " (dBu/sqrt(Hz))", 1, 3});
            if (input) cands.push_back({base + " (dB SPL/sqrt(Hz))", 1, 4});
        } else {"""),
    ("""    int what;  // 0 V, 1 Pa, 2 dBV, 3 dBu, 4 dB SPL, 5 dB re 1 V^2/Hz
""", """    int what;  // 0 V, 1 Pa, 2 dBV, 3 dBu, 4 dB SPL (a density per sqrt(Hz) takes the same offsets)
"""),
    ("""                case 4: have = fs_spl_of(cal, ch, &lfs); v = x + lfs; break;
                case 5: have = k_of(cal, kind, ch, &k); if (have) v = x + 20 * std::log10(k); break;
                }""", """                case 4: have = fs_spl_of(cal, ch, &lfs); v = x + lfs; break;
                }"""),
])

# ---- the spectrum's Save CSV in the density view ------------------------------------------------------------------------
edit("gateway/src/files.h", [
    ("""std::vector<std::pair<std::string, Trace>> files_traces(const std::vector<std::string>& keys);
""", """// What a page's Save CSV asks beyond the key: the spectrum in its density view (?units=density, framework_plan.md
// Section 60), dBFS/sqrt(Hz) instead of dBFS per bin.
struct TraceOptions {
    bool spectrum_density = false;
};
std::vector<std::pair<std::string, Trace>> files_traces(const std::vector<std::string>& keys,
                                                        const TraceOptions& options = TraceOptions{});
"""),
])

edit("gateway/src/files.cpp", [
    ("""bool trace_spectrum(Trace* t) {
    const Result* r = main_spectrum_result();
    if (r == nullptr) return false;
    const ResultBuffer& h = r->h;
    // a correlation row is against lag, not frequency: it is a trace of its own (trace_correlation, Section 51)
    const bool correlation = (h.flags & RESF_CROSS) != 0 && (h.cross_form == 3 || h.cross_form == 4);
    const bool cross = (h.flags & RESF_CROSS) != 0 && !correlation;
    *t = trace_new(TRACE_FREQUENCY);
    t->title = "Spectrum: one-sided power of the input in dBFS (a full-scale sine reads 0 dBFS); a cross row holds the "
               "cross-spectrum of the pair; -300 stands for a value that is not positive";
    t->unit = "dBFS";
    t->x0 = h.x0;
    t->dx = h.dx;
    const size_t n = h.points;
    const size_t have = r->values.size() / sizeof(float);
    const uint32_t rows = correlation ? h.channels - 1 : h.channels;
    t->values.assign(rows, std::vector<double>(n));
    for (uint32_t c = 0; c < rows; ++c)
        for (size_t i = 0; i < n && c * n + i < have; ++i) t->values[c][i] = r->f32()[c * n + i];
""", """bool trace_spectrum(Trace* t, bool density) {
    const Result* r = main_spectrum_result();
    if (r == nullptr) return false;
    const ResultBuffer& h = r->h;
    // a correlation row is against lag, not frequency: it is a trace of its own (trace_correlation, Section 51)
    const bool correlation = (h.flags & RESF_CROSS) != 0 && (h.cross_form == 3 || h.cross_form == 4);
    const bool cross = (h.flags & RESF_CROSS) != 0 && !correlation;
    // The density view (framework_plan.md, Section 60): each value less 10 log10 of the window's noise bandwidth in Hz
    // (ENBW in bins times the bin width), so that broadband noise reads in dBFS/sqrt(Hz), a full-scale sine's power in
    // 1 Hz as 0 dB, whatever the FFT length and window; the cross row the same; -300 stays.
    const double enbw_hz = h.enbw_bins * h.dx;
    density = density && enbw_hz > 0.0;
    const double shift = density ? -10.0 * std::log10(enbw_hz) : 0.0;
    *t = trace_new(TRACE_FREQUENCY);
    t->title = density
                   ? "Spectrum: one-sided power spectral density of the input in dBFS/sqrt(Hz) (dB relative to a "
                     "full-scale sine's power in 1 Hz); a cross row holds the cross-spectral density of the pair; -300 "
                     "stands for a value that is not positive"
                   : "Spectrum: one-sided power of the input in dBFS (a full-scale sine reads 0 dBFS); a cross row holds "
                     "the cross-spectrum of the pair; -300 stands for a value that is not positive";
    t->unit = density ? "dBFS/sqrt(Hz)" : "dBFS";
    t->x0 = h.x0;
    t->dx = h.dx;
    const size_t n = h.points;
    const size_t have = r->values.size() / sizeof(float);
    const uint32_t rows = correlation ? h.channels - 1 : h.channels;
    t->values.assign(rows, std::vector<double>(n));
    for (uint32_t c = 0; c < rows; ++c)
        for (size_t i = 0; i < n && c * n + i < have; ++i) {
            const double v = r->f32()[c * n + i];
            t->values[c][i] = density && v > -299.0 ? v + shift : v;
        }
"""),
    ("""    put_real(t, "sample_rate", h.sample_rate);
    put(t, "settings", spectrum_settings(t->doc.get()));
    return true;
}

// The correlation of the input pair against lag""", """    put_real(t, "sample_rate", h.sample_rate);
    if (density) {  // only in the density view, so that the power view's file stays as it was
        put_str(t, "units", "density");
        put_real(t, "enbw_hz", enbw_hz);
    }
    put(t, "settings", spectrum_settings(t->doc.get()));
    return true;
}

// The correlation of the input pair against lag"""),
    ("""bool build_trace(const std::string& key, Trace* t) {
    if (key == "scope") return trace_scope(t);
    if (key == "spectrum") return trace_spectrum(t);
""", """bool build_trace(const std::string& key, Trace* t, const TraceOptions& options) {
    if (key == "scope") return trace_scope(t);
    if (key == "spectrum") return trace_spectrum(t, options.spectrum_density);
"""),
    ("""std::vector<std::pair<std::string, Trace>> files_traces(const std::vector<std::string>& keys) {
    std::vector<std::pair<std::string, Trace>> out;
    bool have_cal = false;
    CalExportSource cal;
    for (const auto& k : keys) {
        Trace t;
        if (!build_trace(k, &t)) continue;
""", """std::vector<std::pair<std::string, Trace>> files_traces(const std::vector<std::string>& keys,
                                                        const TraceOptions& options) {
    std::vector<std::pair<std::string, Trace>> out;
    bool have_cal = false;
    CalExportSource cal;
    for (const auto& k : keys) {
        Trace t;
        if (!build_trace(k, &t, options)) continue;
"""),
    ("""        // Copy the values and settings together; the CSV text and the HTTP write follow without the lock.
        std::lock_guard<std::mutex> lock(G->mu);
        got = files_traces({key});
""", """        // Copy the values and settings together; the CSV text and the HTTP write follow without the lock. The main
        // page's Save CSV of the spectrum adds ?units=density in its density view (framework_plan.md, Section 60).
        TraceOptions options;
        options.spectrum_density = key == "spectrum" && query_var(request, "units") == "density";
        std::lock_guard<std::mutex> lock(G->mu);
        got = files_traces({key}, options);
"""),
])
