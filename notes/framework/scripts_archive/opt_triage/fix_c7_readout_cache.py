"""C7, C8 (performance_review.md, "Suggested optimizations"; framework_plan.md, Section 104): main_readout, five times a
second under the gateway's lock, converted the published spectrum from dB back to power and ran meas_spectrum per row
(the A-weighting's gain per bin within it, C8), meas_jtest with the J-test on and meas_crosstalk, whether or not the
spectrum had changed since: 23 ms a readout at 524 288 points and two rows on the Linux test machine. The rows'
measurements, the J-test's and the crosstalk filled in, are now kept with the count of spectrum results taken from the
engine (g_spec_takes, counted across engines, since a result's own number starts again with each engine) and the
measurement settings (the band, the harmonics, the J-test's word length and margin); a readout with the same take and
settings uses them and converts nothing. The readout's text is the same either way. main_page.h gains
main_spectral_measurement_runs for the checks; main_check gains the readout again, with the band changed and back.
Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            sys.exit(f"{rel}: not found once: {a[:80]!r}")
        s = s.replace(a, b)
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


edit("gateway/src/main_page.h", [
    ("""const Result* main_spectrum_result();
""",
     """const Result* main_spectrum_result();
// How often the readout has measured its spectrum rows since the gateway started; a readout of an unchanged spectrum
// with unchanged measurement settings uses the rows' measurements kept (framework_plan.md, Section 104). For the
// checks.
uint64_t main_spectral_measurement_runs();
"""),
])

edit("gateway/src/main_page.cpp", [
    ("""const Result* main_spectrum_result() { return G->results != nullptr && g_have_spec_res ? &g_spec_res : nullptr; }""",
     """const Result* main_spectrum_result() { return G->results != nullptr && g_have_spec_res ? &g_spec_res : nullptr; }

// The spectrum results taken from the engine, counted across engines (a result's own number starts again with each
// engine), and the readout's spectral measurements kept for the take and the settings they were made for
// (framework_plan.md, Section 104; performance_review.md, C7 and C8).
static uint64_t g_spec_takes = 0;
struct SpecMeasKept {
    uint64_t take = 0;  // 0: none
    double f_lo = 0.0, f_hi = 0.0, jt_margin = 0.0;
    int harm = 0, jt_bits = 0;
    std::vector<MeasSpectrum> ms;  // per row, with the J-test's and the crosstalk filled in
};
static SpecMeasKept g_spec_kept;
static uint64_t g_spec_meas_runs = 0;

uint64_t main_spectral_measurement_runs() { return g_spec_meas_runs; }"""),
    ("""        result_take(&g_spec_res, &g_scratch);
""",
     """        result_take(&g_spec_res, &g_scratch);
        ++g_spec_takes;  // the readout's measurements kept are of an older result now
"""),
    ("""static bool spectrum_power_rows(SpecPower* sp) {
    if (G->results == nullptr || !g_have_spec_res) return false;
    const ResultBuffer& h = g_spec_res.h;
    if (h.scaling != 0) return false;
    sp->rows = (h.flags & RESF_CROSS) ? h.channels - 1 : h.channels;
    sp->bins = h.points;
    const float* v = g_spec_res.f32();
    sp->p.resize(static_cast<size_t>(sp->rows) * sp->bins);
    for (size_t i = 0; i < sp->p.size(); ++i) {
        const double db = static_cast<double>(v[i]);
        sp->p[i] = db <= -299.0 ? 0.0 : std::pow(10.0, db / 10.0) / 2.0;
    }
    sp->fs = h.sample_rate;
    sp->nfft = static_cast<double>(h.nfft);
    sp->enbw = h.enbw_bins;
    sp->lobe = meas_lobe_by_code(static_cast<int>(h.window), 5);
    return true;
}""",
     """static bool spectrum_power_rows(SpecPower* sp) {
    if (G->results == nullptr || !g_have_spec_res) return false;
    const ResultBuffer& h = g_spec_res.h;
    if (h.scaling != 0) return false;
    sp->rows = (h.flags & RESF_CROSS) ? h.channels - 1 : h.channels;
    sp->bins = h.points;
    sp->p.clear();  // the powers themselves only when the measurements need them (spectrum_power_values)
    sp->fs = h.sample_rate;
    sp->nfft = static_cast<double>(h.nfft);
    sp->enbw = h.enbw_bins;
    sp->lobe = meas_lobe_by_code(static_cast<int>(h.window), 5);
    return true;
}

static void spectrum_power_values(SpecPower* sp) {
    const float* v = g_spec_res.f32();
    sp->p.resize(static_cast<size_t>(sp->rows) * sp->bins);
    for (size_t i = 0; i < sp->p.size(); ++i) {
        const double db = static_cast<double>(v[i]);
        sp->p[i] = db <= -299.0 ? 0.0 : std::pow(10.0, db / 10.0) / 2.0;
    }
}"""),
    ("""        const int harm = static_cast<int>(jint(mc, "harmonics", 9));
        std::vector<MeasSpectrum> ms(sp.rows);
        for (uint32_t c = 0; c < sp.rows; ++c) {
            ms[c] = meas_spectrum(sp.p.data() + static_cast<size_t>(c) * sp.bins, sp.bins, sp.fs, sp.nfft, sp.enbw,
                                  sp.lobe, f_lo, f_hi, harm);
            if (ms[c].valid) {
                yyjson_mut_val* pk = yyjson_mut_obj(d);
                jset_int(d, pk, "channel", c);
                jset_num_or_null(d, pk, "freq_hz", ms[c].f1_hz);
                jset_num_or_null(d, pk, "level_dbfs", ms[c].level_dbfs);
                yyjson_mut_arr_append(peaks, pk);
            }
        }
        // the J-test reading, only while the user has it on (Section 18.1): the J-test's word length and the margin
        const int jt_bits = static_cast<int>(jint(mc, "jtest", 0));
        if (jt_bits == 16 || jt_bits == 24) {
            const double margin = jnum(mc, "jtest_margin_db", 10.0);
            for (uint32_t c = 0; c < sp.rows; ++c)
                if (ms[c].valid) {
                    ms[c].has_jtest = true;
                    ms[c].jtest = meas_jtest(sp.p.data() + static_cast<size_t>(c) * sp.bins, sp.bins, sp.fs, sp.nfft,
                                             sp.enbw, sp.lobe, jt_bits, margin);
                }
        }
        if (sp.rows >= 2) {
            std::vector<MeasCrosstalk> xt =
                meas_crosstalk(sp.p.data(), sp.rows, sp.bins, sp.fs, sp.nfft, sp.enbw, sp.lobe, f_lo, f_hi);
            for (uint32_t c = 0; c < sp.rows; ++c)
                if (ms[c].valid) {
                    ms[c].has_crosstalk = true;
                    ms[c].crosstalk = xt[c];
                }
        }
        for (uint32_t c = 0; c < sp.rows; ++c) {""",
     """        const int harm = static_cast<int>(jint(mc, "harmonics", 9));
        // the J-test reading, only while the user has it on (Section 18.1): the J-test's word length and the margin
        const int jt_bits = static_cast<int>(jint(mc, "jtest", 0));
        const bool jt_on = jt_bits == 16 || jt_bits == 24;
        const double margin = jt_on ? jnum(mc, "jtest_margin_db", 10.0) : 0.0;
        // The rows' measurements are kept while neither the spectrum (the take) nor their settings change: at 524 288
        // points they cost tens of milliseconds a readout, under the gateway's lock (framework_plan.md, Section 104).
        const SpecMeasKept& was = g_spec_kept;
        const bool kept = was.take != 0 && was.take == g_spec_takes && was.ms.size() == sp.rows && was.f_lo == f_lo &&
                          was.f_hi == f_hi && was.harm == harm && was.jt_bits == (jt_on ? jt_bits : 0) &&
                          was.jt_margin == margin;
        std::vector<MeasSpectrum> ms;
        if (kept) {
            ms = was.ms;
        } else {
            spectrum_power_values(&sp);
            ms.resize(sp.rows);
            for (uint32_t c = 0; c < sp.rows; ++c)
                ms[c] = meas_spectrum(sp.p.data() + static_cast<size_t>(c) * sp.bins, sp.bins, sp.fs, sp.nfft, sp.enbw,
                                      sp.lobe, f_lo, f_hi, harm);
            if (jt_on)
                for (uint32_t c = 0; c < sp.rows; ++c)
                    if (ms[c].valid) {
                        ms[c].has_jtest = true;
                        ms[c].jtest = meas_jtest(sp.p.data() + static_cast<size_t>(c) * sp.bins, sp.bins, sp.fs,
                                                 sp.nfft, sp.enbw, sp.lobe, jt_bits, margin);
                    }
            if (sp.rows >= 2) {
                std::vector<MeasCrosstalk> xt =
                    meas_crosstalk(sp.p.data(), sp.rows, sp.bins, sp.fs, sp.nfft, sp.enbw, sp.lobe, f_lo, f_hi);
                for (uint32_t c = 0; c < sp.rows; ++c)
                    if (ms[c].valid) {
                        ms[c].has_crosstalk = true;
                        ms[c].crosstalk = xt[c];
                    }
            }
            ++g_spec_meas_runs;
            g_spec_kept.take = g_spec_takes;
            g_spec_kept.f_lo = f_lo;
            g_spec_kept.f_hi = f_hi;
            g_spec_kept.harm = harm;
            g_spec_kept.jt_bits = jt_on ? jt_bits : 0;
            g_spec_kept.jt_margin = margin;
            g_spec_kept.ms = ms;
        }
        for (uint32_t c = 0; c < sp.rows; ++c)
            if (ms[c].valid) {
                yyjson_mut_val* pk = yyjson_mut_obj(d);
                jset_int(d, pk, "channel", c);
                jset_num_or_null(d, pk, "freq_hz", ms[c].f1_hz);
                jset_num_or_null(d, pk, "level_dbfs", ms[c].level_dbfs);
                yyjson_mut_arr_append(peaks, pk);
            }
        for (uint32_t c = 0; c < sp.rows; ++c) {"""),
])

CHECK = r"""        // The readout keeps its spectral measurements while neither the spectrum nor their settings change
        // (framework_plan.md, Section 104): a second readout gives the same text without measuring again, a new band
        // measures again, and the band set back measures again and gives the first text.
        {
            const uint64_t runs = main_spectral_measurement_runs();
            auto measured = [&]() { return static_cast<int64_t>(main_spectral_measurement_runs() - runs); };
            const std::string again = main_readout();
            check_int("readout again: the same text", again == text ? 1 : 0, 1);
            check_int("readout again: not measured again", measured(), 0);
            jset_num(G->store.doc, meas, "f_hi", D(mc, "f_hi") - 1000.0);
            const std::string narrower = main_readout();
            check_int("a narrower band: measured again", measured(), 1);
            check_int("a narrower band: another text", narrower != text ? 1 : 0, 1);
            jset_num(G->store.doc, meas, "f_hi", D(mc, "f_hi"));
            const std::string back = main_readout();
            check_int("the band set back: measured again", measured(), 2);
            check_int("the band set back: the first text", back == text ? 1 : 0, 1);
        }
"""

edit("gateway/checks/main_check.cpp", [
    ("""        check_json("readout", rd ? yyjson_doc_get_root(rd) : nullptr, J(ro, "readout"), 1e-9, 1e-9, false);
        if (rd) yyjson_doc_free(rd);
""",
     """        check_json("readout", rd ? yyjson_doc_get_root(rd) : nullptr, J(ro, "readout"), 1e-9, 1e-9, false);
        if (rd) yyjson_doc_free(rd);
""" + CHECK),
])
