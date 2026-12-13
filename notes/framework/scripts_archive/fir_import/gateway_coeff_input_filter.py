"""The input filter's imported part (plan Section 62): FilterCfg gains `imported` (on, the coefficients of
coeff_import.h and the reason they could not be read); the design adds its sections after the high-pass and low-pass
and keeps its taps, which the response, the time responses, the settling time and the engine (code 98, the count in
args[2] of code 91, the Gaussian convolved in) all use; the settings JSON carries `imported` only while it is on, and
a page's request with `imported` asks for a preview. Run once from the repository's root."""
from pathlib import Path


def edit(rel, pairs):
    p = Path(rel)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, s.count(a), a[:70])
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


edit("gateway/src/input_filter.h", [
    ("""// calibration's equalisers with it (Section 22.2).
#pragma once""",
     """// calibration's equalisers with it (Section 22.2). Besides the two sides it takes an imported part (interfaces.md,
// Section 32; framework_plan.md, Section 62): coefficients designed by another tool at the input's rate, its sections
// chained after the sides' and its taps run with the Gaussian low-pass's (convolved, at most 255 taps together).
#pragma once"""),
    ("""#include "filter_design.h"
#include "json.h\"""",
     """#include "coeff_import.h"
#include "filter_design.h"
#include "json.h\""""),
    ("""struct FilterCfg {
    FilterSide highpass, lowpass;
};

bool operator==(const FilterSide& a, const FilterSide& b);""",
     """// The imported part: on, the coefficients, and the reason they could not be read from the page's message (empty
// when they could; the design then names it among its problems).
struct FilterImport {
    bool on;
    CoeffSet coeffs;
    std::string error;
};

struct FilterCfg {
    FilterSide highpass, lowpass;
    FilterImport imported;
};

bool filter_cfg_on(const FilterCfg& c);  // a side or the imported part is on
bool operator==(const FilterSide& a, const FilterSide& b);"""),
    ("""struct FilterDesign {
    std::vector<Biquad> sos;
    std::vector<Biquad> par;
    double sigma;""",
     """struct FilterDesign {
    std::vector<Biquad> sos;
    std::vector<Biquad> par;
    double sigma;
    std::vector<double> taps;  // the imported part's taps (the Gaussian not yet convolved in)"""),
    ("""// The engine's filter_settle_frames: the slowest pole's decay by 80 dB, plus the FIR's length.
int64_t filter_settle_frames(const std::vector<Biquad>& sos, double sigma, const std::vector<Biquad>& par);""",
     """// The engine's filter_settle_frames: the slowest pole's decay by 80 dB, plus the FIR's length (fir_len, or the
// Gaussian's 2 ceil(4 sigma) + 1 when fir_len is negative).
int64_t filter_settle_frames(const std::vector<Biquad>& sos, double sigma, const std::vector<Biquad>& par,
                             int64_t fir_len = -1);
// The design's FIR as the engine runs it: the Gaussian's taps, the imported taps, or the two convolved; empty for none.
std::vector<double> filter_fir_taps(const FilterDesign& d);"""),
    ("""    bool has_highpass, has_lowpass;
    FilterCfg cfg;""",
     """    bool has_highpass, has_lowpass, has_imported;
    FilterCfg cfg;"""),
])

edit("gateway/src/input_filter.cpp", [
    ("""// The limits are the user's (Section 27.10): corners from 0.1 Hz to 0.45 f_s, orders 1 to 8, the low-pass above the
// high-pass, and at most 255 FIR taps.""",
     """// The limits are the user's (Section 27.10): corners from 0.1 Hz to 0.45 f_s, orders 1 to 8, the low-pass above the
// high-pass, and at most 255 FIR taps.
//
// The imported part (framework_plan.md, Section 62) holds coefficients designed elsewhere at the input's rate
// (coeff_import.h): its sections follow the sides' in the chain, and its taps, with the Gaussian's convolved in when
// both are on, go to the engine tap by tap (code 98) in place of the Gaussian's width."""),
    ("""    c.lowpass = {false, "butterworth", 8, 20000.0};
    return c;
}""",
     """    c.lowpass = {false, "butterworth", 8, 20000.0};
    c.imported = {false, coeff_default(0.0), ""};
    return c;
}

bool filter_cfg_on(const FilterCfg& c) { return c.highpass.on || c.lowpass.on || c.imported.on; }"""),
    ("""bool operator==(const FilterCfg& a, const FilterCfg& b) { return a.highpass == b.highpass && a.lowpass == b.lowpass; }""",
     """bool operator==(const FilterCfg& a, const FilterCfg& b) {
    return a.highpass == b.highpass && a.lowpass == b.lowpass && a.imported.on == b.imported.on &&
           coeff_equal(a.imported.coeffs, b.imported.coeffs) && a.imported.error == b.imported.error;
}"""),
    ("""        side_from(yyjson_obj_get(cfg, "lowpass"), kLowpassTypes, 4, &c.lowpass);
    }
    return c;
}""",
     """        side_from(yyjson_obj_get(cfg, "lowpass"), kLowpassTypes, 4, &c.lowpass);
        yyjson_val* im = yyjson_obj_get(cfg, "imported");  // the imported part (plan Section 62)
        if (im != nullptr && yyjson_is_obj(im)) {
            c.imported.on = vtruth(yyjson_obj_get(im, "on"));
            CoeffSet s;
            std::string why;
            if (coeff_from_json(im, "the imported filter", &s, &why))
                c.imported.coeffs = s;
            else
                c.imported.error = why;
        }
    }
    return c;
}"""),
    ("""    if (d.sos.size() + d.par.size() > static_cast<size_t>(kFilterMaxSectionsDesign))
        d.problems.push_back("more sections than the engine holds");""",
     """    if (cfg.imported.on) {  // coeff_import.h: its sections after the sides', its taps kept apart
        std::vector<std::array<double, 6>> rows;
        std::string why;
        if (!cfg.imported.error.empty()) {
            d.problems.push_back(cfg.imported.error);
        } else if (!coeff_realize(cfg.imported.coeffs, fs, kFilterMaxSectionsDesign, kFilterMaxTapsDesign, &rows,
                                  &d.taps, &why)) {
            d.problems.push_back("the imported filter: " + why);
        } else {
            for (const auto& r : rows) {
                Biquad b;
                for (int k = 0; k < 6; ++k) b.c[k] = r[k];
                d.sos.push_back(b);
            }
            parts.push_back("imported " + coeff_summary(cfg.imported.coeffs));
        }
        if (!d.taps.empty() && d.sigma > 0) {
            const size_t n = filter_gaussian_taps(d.sigma).size() + d.taps.size() - 1;
            if (n > static_cast<size_t>(kFilterMaxTapsDesign))
                d.problems.push_back("the Gaussian low-pass and the imported taps together need " + std::to_string(n) +
                                     " taps, more than " + std::to_string(kFilterMaxTapsDesign));
        }
    }
    if (d.sos.size() + d.par.size() > static_cast<size_t>(kFilterMaxSectionsDesign))
        d.problems.push_back("more sections than the engine holds");"""),
    ("""int64_t filter_settle_frames(const std::vector<Biquad>& sos, double sigma, const std::vector<Biquad>& par) {
    const std::vector<Biquad> all = par.empty() ? sos : both(sos, par);
    const double p = all.empty() ? 0.0 : filter_max_pole(all);
    double frames = (0.0 < p && p < 1.0) ? (kFilterSettleDbDesign / 20.0) * std::log(10.0) / -std::log(p) : 0.0;
    if (sigma > 0) frames += 2 * std::ceil(4 * sigma) + 1;
    return static_cast<int64_t>(std::ceil(frames));
}""",
     """int64_t filter_settle_frames(const std::vector<Biquad>& sos, double sigma, const std::vector<Biquad>& par,
                             int64_t fir_len) {
    const std::vector<Biquad> all = par.empty() ? sos : both(sos, par);
    const double p = all.empty() ? 0.0 : filter_max_pole(all);
    double frames = (0.0 < p && p < 1.0) ? (kFilterSettleDbDesign / 20.0) * std::log(10.0) / -std::log(p) : 0.0;
    if (fir_len >= 0)
        frames += static_cast<double>(fir_len);
    else if (sigma > 0)
        frames += 2 * std::ceil(4 * sigma) + 1;
    return static_cast<int64_t>(std::ceil(frames));
}

std::vector<double> filter_fir_taps(const FilterDesign& d) {
    if (d.sigma <= 0) return d.taps;
    const std::vector<double> g = filter_gaussian_taps(d.sigma);
    if (d.taps.empty()) return g;
    std::vector<double> out(g.size() + d.taps.size() - 1, 0.0);
    for (size_t i = 0; i < g.size(); ++i)
        for (size_t j = 0; j < d.taps.size(); ++j) out[i + j] += g[i] * d.taps[j];
    return out;
}"""),
    ("""    if (d.sigma > 0) {
        const std::vector<double> taps = filter_gaussian_taps(d.sigma);
        for (size_t i = 0; i < n; ++i) {""",
     """    if (d.sigma > 0 || !d.taps.empty()) {
        const std::vector<double> taps = filter_fir_taps(d);
        for (size_t i = 0; i < n; ++i) {"""),
    ("""    if (d.sigma > 0) {
        const std::vector<double> taps = filter_gaussian_taps(d.sigma);
        std::vector<double> c(y.size(), 0.0);""",
     """    if (d.sigma > 0 || !d.taps.empty()) {
        const std::vector<double> taps = filter_fir_taps(d);
        std::vector<double> c(y.size(), 0.0);"""),
    ("""    else if (lp.on)
        a.f_ref = lp.corner_hz / 1000.0;  // near dc, where the low-pass's gain is 1
    else
        a.f_ref = 1000.0;""",
     """    else if (lp.on)
        a.f_ref = lp.corner_hz / 1000.0;  // near dc, where the low-pass's gain is 1
    else if (d.cfg.imported.on && !h.empty()) {  // an imported filter alone: where its gain on the grid is largest
        size_t best = 0;
        for (size_t i = 1; i < h.size(); ++i)
            if (std::abs(h[i]) > std::abs(h[best])) best = i;
        a.f_ref = a.f[best];
    } else
        a.f_ref = 1000.0;"""),
    ("""    const int64_t sf = filter_settle_frames(d.sos, d.sigma, d.par);""",
     """    const int64_t sf = filter_settle_frames(d.sos, d.sigma, d.par, static_cast<int64_t>(filter_fir_taps(d).size()));"""),
    ("""    jset_val(d, o, "lowpass", side_json(d, c.lowpass));
    return o;
}""",
     """    jset_val(d, o, "lowpass", side_json(d, c.lowpass));
    if (c.imported.on) {  // only while it is on, so that the settings of the two sides read as before
        yyjson_mut_val* im = yyjson_mut_obj(d);
        jset_bool(d, im, "on", true);
        coeff_into_json(d, im, c.imported.coeffs);
        jset_val(d, o, "imported", im);
    }
    return o;
}"""),
    ("""static std::vector<double> row_args(const FilterRow& r) { return std::vector<double>(r.v, r.v + 5); }""",
     """static std::vector<double> row_args(const FilterRow& r) { return std::vector<double>(r.v, r.v + 5); }

// A design's FIR into the engine (plan Section 62): with imported taps, every tap of filter_fir_taps (the Gaussian
// convolved in) through code 98 under the load number, and apply's args become fs, 0 (no width), the taps' count;
// without, apply's args stay fs and the Gaussian's width. The refusal's text, or "".
static std::string send_taps(const FilterDesign& d, int64_t load, std::vector<double>* apply_args) {
    if (d.taps.empty()) return "";
    const std::vector<double> fir = filter_fir_taps(d);
    for (size_t i = 0; i < fir.size(); i += 8) {
        std::vector<double> args(8, 0.0);
        for (size_t k = 0; k < 8 && i + k < fir.size(); ++k) args[k] = fir[i + k];
        const CmdResult r = gw_cmd_v(CMD_FILTER_TAPS, 0, args, {static_cast<int64_t>(i), load}, "", 2.0);
        if (!cmd_ok(&r)) return std::string("the taps were refused: ") + r.reply;
    }
    (*apply_args)[1] = 0.0;
    apply_args->push_back(static_cast<double>(fir.size()));
    return "";
}"""),
    ("""    const bool on = cfg != nullptr && (cfg->highpass.on || cfg->lowpass.on);""",
     """    const bool on = cfg != nullptr && filter_cfg_on(*cfg);"""),
    ("""    if (rows.empty() && !(d && d->sigma > 0.0)) {  // a Gaussian FIR alone has no sections but is a filter""",
     """    if (rows.empty() && !(d && (d->sigma > 0.0 || !d->taps.empty()))) {  // an FIR alone has no sections but is one"""),
    ("""        if (!cmd_ok(&r)) return std::string("a section was refused: ") + r.reply;
    }
    const CmdResult r = gw_cmd_v(CMD_FILTER_APPLY, 0, {fs, d ? d->sigma : 0.0},
                                 {static_cast<int64_t>(rows.size()), load, int64_t(1) << c,
                                  static_cast<int64_t>(par.size())}, "", 2.0);""",
     """        if (!cmd_ok(&r)) return std::string("a section was refused: ") + r.reply;
    }
    std::vector<double> apply_args = {fs, d ? d->sigma : 0.0};
    if (d) {
        const std::string e = send_taps(*d, load, &apply_args);
        if (!e.empty()) return e;
    }
    const CmdResult r = gw_cmd_v(CMD_FILTER_APPLY, 0, apply_args,
                                 {static_cast<int64_t>(rows.size()), load, int64_t(1) << c,
                                  static_cast<int64_t>(par.size())}, "", 2.0);"""),
    ("""    if (cfg == nullptr || !(cfg->highpass.on || cfg->lowpass.on)) {""",
     """    if (cfg == nullptr || !filter_cfg_on(*cfg)) {"""),
    ("""        if (!cmd_ok(&r)) return std::string("a section was refused: ") + r.reply;
    }
    const CmdResult r = gw_cmd_v(CMD_FILTER_APPLY, 0, {fs, d->sigma},""",
     """        if (!cmd_ok(&r)) return std::string("a section was refused: ") + r.reply;
    }
    std::vector<double> apply_args = {fs, d->sigma};
    const std::string e = send_taps(*d, load, &apply_args);
    if (!e.empty()) return e;
    const CmdResult r = gw_cmd_v(CMD_FILTER_APPLY, 0, apply_args,"""),
    ("""    out->has_lowpass = lp != nullptr && !yyjson_is_null(lp);""",
     """    out->has_lowpass = lp != nullptr && !yyjson_is_null(lp);
    yyjson_val* im = mget(m, "imported");
    out->has_imported = im != nullptr && !yyjson_is_null(im);"""),
    ("""    const bool preview = req.has_highpass || req.has_lowpass;""",
     """    const bool preview = req.has_highpass || req.has_lowpass || req.has_imported;"""),
    ("""        if (p.problems.empty() && (p.cfg.highpass.on || p.cfg.lowpass.on))""",
     """        if (p.problems.empty() && filter_cfg_on(p.cfg))"""),
])
