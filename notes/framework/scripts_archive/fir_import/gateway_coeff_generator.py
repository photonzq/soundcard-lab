"""The generator filter's "coefficients" block and its FIR of any shape (plan Section 62): genfilter_design.h/.cpp
take the block (coeff_import.h does the reading and checking), mark a design whose FIR is neither symmetric nor
antisymmetric as not linear phase (no constant delay: delay_ms null), and plot such an FIR from its complex sum;
genfilter.cpp writes a delay that is not finite as null. Run once from the repository's root."""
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


edit("gateway/src/genfilter_design.h", [
    ("""//                       back, cut to L taps and weighted by the symmetric Hann window (plan, Eqs. 94 and 95).
//
// The sections are the blocks' sections in their order, then the parallel group; the FIR is the convolution of the
// FIR blocks' taps (the Gaussian low-pass and the responses), symmetric, so its delay is (L - 1) / (2 fs). The limits
// are those of interfaces.md, Section 25.1: at most 48 sections, at most 8 of them parallel, at most 4095 taps (odd); a
// design that exceeds one is refused with the block named.""",
     """//                       back, cut to L taps and weighted by the symmetric Hann window (plan, Eqs. 94 and 95).
//   coefficients        Coefficients designed by another tool at the output's rate (coeff_import.h; interfaces.md,
//                       Section 32): second-order sections, zeros, poles and gain paired into sections as
//                       scipy.signal.zpk2sos pairs them, or FIR taps of any length and shape.
//
// The sections are the blocks' sections in their order, then the parallel group; the FIR is the convolution of the
// FIR blocks' taps (the Gaussian low-pass, the responses and the imported taps). A symmetric or antisymmetric FIR has
// the constant delay (L - 1) / (2 fs); any other (linear_phase false) has none, and delay_ms is NaN (null in JSON). The
// limits are those of interfaces.md, Section 25.1: at most 48 sections, at most 8 of them parallel, at most 4095 taps
// (a response block's own taps odd, the rest any number); a design that exceeds one is refused with the block named."""),
    ("""#include "yyjson.h"

typedef std::array<double, 6> GfRow;""",
     """#include "coeff_import.h"
#include "yyjson.h"

typedef std::array<double, 6> GfRow;"""),
    ("""    std::vector<std::array<double, 2>> points;  // response: [f, dB]
    int64_t taps;
};""",
     """    std::vector<std::array<double, 2>> points;  // response: [f, dB]
    int64_t taps;
    CoeffSet coeffs;  // coefficients (plan Section 62)
};"""),
    ("""    int sections, parallel, length;
    double delay_ms;""",
     """    int sections, parallel, length;
    bool linear_phase;  // no FIR, or a symmetric or antisymmetric one
    double delay_ms;    // the FIR's constant delay; NaN when it is not linear phase"""),
])

edit("gateway/src/genfilter_design.cpp", [
    ("""static const char* const kKinds[] = {"highpass", "lowpass", "peaking", "notch", "lowshelf", "highshelf", "graphic",
                                     "response"};
static const char* const kKindNames[] = {"high-pass", "low-pass", "peaking", "notch", "low shelf", "high shelf",
                                         "graphic equaliser", "FIR from a response"};

static int kind_index(const std::string& k) {
    for (int i = 0; i < 8; ++i)""",
     """static const char* const kKinds[] = {"highpass", "lowpass", "peaking",  "notch",       "lowshelf",
                                     "highshelf", "graphic", "response", "coefficients"};
static const char* const kKindNames[] = {"high-pass",  "low-pass",          "peaking",
                                         "notch",      "low shelf",         "high shelf",
                                         "graphic equaliser", "FIR from a response", "coefficients"};
static const int kKindCount = static_cast<int>(sizeof(kKinds) / sizeof(kKinds[0]));

static int kind_index(const std::string& k) {
    for (int i = 0; i < kKindCount; ++i)"""),
    ("""                d.taps = 255;
            }
        } else {  // peaking, notch, lowshelf, highshelf""",
     """                d.taps = 255;
            }
        } else if (kind == "coefficients") {  // coeff_import.h
            if (!coeff_from_json(b, name, &d.coeffs, why)) return false;
        } else {  // peaking, notch, lowshelf, highshelf"""),
    ("""            yyjson_mut_obj_add_val(doc, o, "points", pts);
            yyjson_mut_obj_add_sint(doc, o, "taps", b.taps);
        } else {""",
     """            yyjson_mut_obj_add_val(doc, o, "points", pts);
            yyjson_mut_obj_add_sint(doc, o, "taps", b.taps);
        } else if (b.kind == "coefficients") {
            coeff_into_json(doc, o, b.coeffs);
        } else {"""),
    ("""            if (x.points != y.points || x.taps != y.taps) return false;
        } else {""",
     """            if (x.points != y.points || x.taps != y.taps) return false;
        } else if (x.kind == "coefficients") {
            if (!coeff_equal(x.coeffs, y.coeffs)) return false;
        } else {"""),
    ("""    // response
    int64_t n = b.taps;""",
     """    if (kind == "coefficients") {  // coeff_import.h: sections or taps at the rate they were designed for
        std::vector<GfRow> rows;
        std::string w;
        if (!coeff_realize(b.coeffs, fs, kGfdMaxSections, kGfdMaxTaps, &rows, &out->taps, &w)) {
            *why = name + ": " + w;
            return false;
        }
        out->sos = rows;
        out->has_taps = !out->taps.empty();
        out->text = "coefficients, " + coeff_summary(b.coeffs);
        return true;
    }
    // response
    int64_t n = b.taps;"""),
    ("""    out->sections = out->parallel = out->length = 0;
    out->delay_ms = 0.0;""",
     """    out->sections = out->parallel = out->length = 0;
    out->linear_phase = true;
    out->delay_ms = 0.0;"""),
    ("""    out->length = n;
    out->delay_ms = n ? 1000.0 * (n - 1) / (2.0 * fs) : 0.0;""",
     """    out->length = n;
    out->linear_phase = coeff_fir_symmetry(out->taps) != 0;
    out->delay_ms = n ? (out->linear_phase ? 1000.0 * (n - 1) / (2.0 * fs) : NAN) : 0.0;"""),
    ("""// {f, mag_db, phase_deg, gd_ms} on the log grid from 10 Hz to 0.45 fs with the roots' frequencies (plot_grid). The
// FIR's constant delay, (L - 1)/(2 fs), is taken out of the phase, which would otherwise turn by 360 degrees every
// 1/delay hertz and hide the rest; it stays in the group delay, which is the sections' (from their derivatives) plus
// that delay.""",
     """// {f, mag_db, phase_deg, gd_ms} on the log grid from 10 Hz to 0.45 fs with the roots' frequencies (plot_grid). A
// symmetric or antisymmetric FIR's constant delay, (L - 1)/(2 fs), is taken out of the phase, which would otherwise
// turn by 360 degrees every 1/delay hertz and hide the rest; it stays in the group delay, which is the sections' (from
// their derivatives) plus that delay. Any other FIR keeps its own delay in the phase (where that turns by more than
// half a turn between neighbouring points, the unwrapped phase cannot follow it), and its group delay is
// Re(sum n h[n] e^{-i w n} / sum h[n] e^{-i w n}) (plan, Section 62); a point where its sum is within 1e-9 of the
// taps' sum of magnitudes counts as a null as a section's zero does."""),
    ("""    double c = d.length ? (d.length - 1) / 2.0 : 0.0;
    for (size_t i = 0; i < np; ++i) {""",
     """    double c = d.length ? (d.length - 1) / 2.0 : 0.0;
    const int sym = d.length ? coeff_fir_symmetry(d.taps) : 1;
    double tap_sum = 0.0;
    for (double v : d.taps) tap_sum += std::fabs(v);
    for (size_t i = 0; i < np; ++i) {"""),
    ("""        if (d.length) {
            // the symmetric FIR is its real amplitude times the pure delay c = (L - 1)/2 samples
            double amp = 0.0;
            double ff = f[i] / fs;
            for (int n = 0; n < d.length; ++n) amp += std::cos(2.0 * kPi * (ff * (n - c))) * d.taps[n];
            h[i] = h[i] * amp;
            gd[i] = gd[i] + c;
        }""",
     """        if (d.length && sym == 1) {
            // the symmetric FIR is its real amplitude times the pure delay c = (L - 1)/2 samples
            double amp = 0.0;
            double ff = f[i] / fs;
            for (int n = 0; n < d.length; ++n) amp += std::cos(2.0 * kPi * (ff * (n - c))) * d.taps[n];
            h[i] = h[i] * amp;
            gd[i] = gd[i] + c;
        } else if (d.length) {
            // S = sum h[n] e^{-i w (n - c)} and H = S e^{-i w c}: an antisymmetric FIR's S is -i times a real
            // amplitude, so its delay is c as well; any other's delay is c + Re(sum (n - c) h[n] e^{-i w (n - c)} / S)
            double ff = f[i] / fs;
            GfComplex s(0.0, 0.0), ds(0.0, 0.0);
            for (int n = 0; n < d.length; ++n) {
                double th = -2.0 * kPi * (ff * (n - c));
                GfComplex e(std::cos(th) * d.taps[n], std::sin(th) * d.taps[n]);
                s += e;
                ds += e * (n - c);
            }
            if (sym == -1) {
                h[i] = h[i] * s;
                gd[i] = gd[i] + c;
            } else {
                h[i] = h[i] * s * std::exp(GfComplex(0.0, -2.0 * kPi * ff * c));
                if (std::abs(s) <= 1e-9 * tap_sum)
                    null[i] = 1;
                else
                    gd[i] = gd[i] + c + (ds / s).real();
            }
        }"""),
])

edit("gateway/src/genfilter.cpp", [
    ("""    jset_int(doc, o, "taps", d.length);
    jset_num(doc, o, "delay_ms", d.delay_ms);""",
     """    jset_int(doc, o, "taps", d.length);
    jset_num_or_null(doc, o, "delay_ms", d.delay_ms);  // null: not linear phase (plan Section 62)"""),
    ("""        jset_num(d, o, "delay_ms", ds.delay_ms);""",
     """        jset_num_or_null(d, o, "delay_ms", ds.delay_ms);"""),
])
