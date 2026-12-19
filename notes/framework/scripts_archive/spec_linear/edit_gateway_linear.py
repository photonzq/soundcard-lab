"""Gateway: the linear level axis (plan Section 96, as built in 96.12).
- processing.cpp/.h: the cross form "real_signed" (code 5, the engine's CROSS_REAL_SIGNED); kCrossKinds has six names.
- main_page.cpp: every lookup of a cross form takes the six; the spectrum frame carries flag bit 2 (FLAG_CROSS_LINEAR)
  when the engine's cross row is form 5, so that the page knows the row is linear; spectrum_view keeps "level_axis" and
  "sg_level_axis" beside its three fields.
- files.cpp/.h: Save CSV of the spectrum with ?axis=linear writes rms amplitudes, A = 10^(L/20) / sqrt(2) FS (or
  FS/sqrt(Hz)), and the signed cross row as sgn(x) sqrt(|x| / 2); in dB the signed row is 10 log10 of its positive
  part, -300 elsewhere, as form 2. spectrum_csv_value does one value, for the check.
Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def edit(rel, pairs, count_ok=None):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for old, new, *n in pairs:
        want = n[0] if n else 1
        if s.count(old) != want:
            sys.exit(f"{rel}: expected {want}x: {old[:80]!r} (found {s.count(old)})")
        s = s.replace(old, new)
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


edit("gateway/src/processing.h", [
    ("extern const char* const kCrossKinds[5];    // off, magnitude, real, correlation, correlation_phat",
     "extern const char* const kCrossKinds[6];    // off, magnitude, real, correlation, correlation_phat, real_signed"),
])

edit("gateway/src/processing.cpp", [
    ("""// the cross row's forms; the two correlations are the engine's only (Section 51): the gateway's own spectrum, for an
// engine without a results mapping, treats them as off
const char* const kCrossKinds[5] = {"off", "magnitude", "real", "correlation", "correlation_phat"};""",
     """// the cross row's forms; the two correlations are the engine's only (Section 51): the gateway's own spectrum, for an
// engine without a results mapping, treats them as off; the signed real part (Section 96) is the engine's only too,
// and the gateway's own spectrum takes it as the real part in dB
const char* const kCrossKinds[6] = {"off", "magnitude", "real", "correlation", "correlation_phat", "real_signed"};"""),
])

edit("gateway/src/main_page.cpp", [
    ("enum { FLAG_MINMAX = 1, FLAG_CROSS = 2 };  // FLAG_CROSS, spectrum: the last row is the cross-spectrum of the pair",
     "enum { FLAG_MINMAX = 1, FLAG_CROSS = 2, FLAG_CROSS_LINEAR = 4 };  // FLAG_CROSS, spectrum: the last row is the\n"
     "// cross-spectrum of the pair; FLAG_CROSS_LINEAR: that row is the signed real part in linear values (cross form 5,\n"
     "// framework_plan.md Section 96), not dB"),
    ("""                  CROSS_REAL == 2,
              "spectrum codes");""",
     """                  CROSS_REAL == 2 && CROSS_REAL_SIGNED == 5,
              "spectrum codes");"""),
    ("index_of(kCrossKinds, 5, ", "index_of(kCrossKinds, 6, ", 3),
    ("""    // the engine's correlation forms stay as set; the gateway's own spectrum computes no correlation (Section 51)
    if (index_of(kCrossKinds, 6, jstr(c, "cross", "off")) < 3) jset_str(d, c, "cross", kCrossKinds[sp->cross]);""",
     """    // the engine's correlation forms and its signed real part stay as set; the gateway's own spectrum computes no
    // correlation (Section 51) and takes the signed real part as the real part in dB (Section 96)
    if (index_of(kCrossKinds, 6, jstr(c, "cross", "off")) < 3) jset_str(d, c, "cross", kCrossKinds[sp->cross]);"""),
    ("""        std::string data = bin_header(KIND_SPECTRUM, h.channels, h.points, (h.flags & RESF_CROSS) ? FLAG_CROSS : 0, h.x0, h.dx);""",
     """        const int cross_flags = (h.flags & RESF_CROSS) ? FLAG_CROSS | (h.cross_form == CROSS_REAL_SIGNED ? FLAG_CROSS_LINEAR : 0)
                                                       : 0;
        std::string data = bin_header(KIND_SPECTRUM, h.channels, h.points, cross_flags, h.x0, h.dx);"""),
    ("if (mstr_in(m, \"cross\", kCrossKinds, 5))", "if (mstr_in(m, \"cross\", kCrossKinds, 6))"),
    ("""// {units: "power" | "density", octave_bands: {on, bands}, band_power: {on, lo_hz, hi_hz}}. The page computes all
// three from the spectrum as before; the gateway only keeps the choice, and nothing goes to the engine.
// {type: "spectrum_view", units, octave_bands, band_power}: the fields given replace the kept ones whole.
static void spectrum_view_message(const Msg* m) {
    static const char* const kKeys[] = {"units", "octave_bands", "band_power"};""",
     """// {units: "power" | "density", octave_bands: {on, bands}, band_power: {on, lo_hz, hi_hz}, level_axis and
// sg_level_axis: "db" | "linear"} (the spectrum's and the spectrogram's level axes, framework_plan.md Section 96). The
// page computes all of them from the spectrum as before; the gateway only keeps the choice, and nothing goes to the
// engine. {type: "spectrum_view", units, octave_bands, band_power, level_axis, sg_level_axis}: the fields given replace
// the kept ones whole.
static void spectrum_view_message(const Msg* m) {
    static const char* const kKeys[] = {"units", "octave_bands", "band_power", "level_axis", "sg_level_axis"};"""),
    ("    jmerge_keys(d, c, m->root, kKeys, 3, &refused);\n}", "    jmerge_keys(d, c, m->root, kKeys, 5, &refused);\n}"),
])

edit("gateway/src/files.h", [
    ("""// What a page's Save CSV asks beyond the key: the spectrum in its density view (?units=density, framework_plan.md
// Section 60), dBFS/sqrt(Hz) instead of dBFS per bin.
struct TraceOptions {
    bool spectrum_density = false;
};""",
     """// What a page's Save CSV asks beyond the key: the spectrum in its density view (?units=density, framework_plan.md
// Section 60), dBFS/sqrt(Hz) instead of dBFS per bin; on its linear level axis (?axis=linear, Section 96), rms
// amplitudes in FS (FS/sqrt(Hz)) instead of levels.
struct TraceOptions {
    bool spectrum_density = false;
    bool spectrum_linear = false;
};
// One value of the spectrum's CSV from the result's value v (dBFS, or for the signed cross row the linear 2 Re G):
// shift is the density view's dB shift (0 in the power view). In dB: v + shift, -300 kept; the signed row 10 log10 of
// its positive part plus shift, -300 where it is not positive. Linear: the rms amplitude 10^(L/20) / sqrt(2) of the
// level L, 0 for -300; the signed row sgn(x) sqrt(|x| / 2) of x = v 10^(shift/10) (framework_plan.md, Eq. 364).
double spectrum_csv_value(double v, double shift, bool linear, bool signed_row);"""),
])

edit("gateway/src/files.cpp", [
    ("""bool trace_spectrum(Trace* t, bool density) {""",
     """double spectrum_csv_value(double v, double shift, bool linear, bool signed_row) {
    if (signed_row) {
        const double x = v * std::pow(10.0, shift / 10.0);
        if (linear) return (x < 0.0 ? -1.0 : 1.0) * std::sqrt(std::fabs(x) / 2.0);
        return x > 1e-30 ? 10.0 * std::log10(x) : -300.0;
    }
    if (v <= -299.0) return linear ? 0.0 : v;
    const double level = v + shift;
    return linear ? std::pow(10.0, level / 20.0) / std::sqrt(2.0) : level;
}

bool trace_spectrum(Trace* t, bool density, bool linear) {"""),
    ("""    const bool cross = (h.flags & RESF_CROSS) != 0 && !correlation;""",
     """    const bool cross = (h.flags & RESF_CROSS) != 0 && !correlation;
    const bool signed_cross = cross && h.cross_form == 5;  // the signed real part, linear (Section 96)"""),
    ("""    *t = trace_new(TRACE_FREQUENCY);
    t->title = density
                   ? "Spectrum: one-sided power spectral density""",
     """    *t = trace_new(TRACE_FREQUENCY);
    t->title = linear
                   ? (density ? "Spectrum: one-sided amplitude spectral density of the input in FS rms/sqrt(Hz) (the "
                                "rms amplitude in 1 Hz, a full-scale sine's rms being 1/sqrt(2) FS); a cross row holds "
                                "the cross-spectral density of the pair as the same kind of amplitude, signed for the "
                                "signed real part"
                              : "Spectrum: one-sided rms amplitude of the input per bin in FS rms (a full-scale sine "
                                "reads 1/sqrt(2) FS); a cross row holds the cross-spectrum of the pair as the same kind "
                                "of amplitude, signed for the signed real part")
               : density
                   ? "Spectrum: one-sided power spectral density"""),
    ("""    t->unit = density ? "dBFS/sqrt(Hz)" : "dBFS";""",
     """    t->unit = linear ? (density ? "FS rms/sqrt(Hz)" : "FS rms") : density ? "dBFS/sqrt(Hz)" : "dBFS";"""),
    ("""    for (uint32_t c = 0; c < rows; ++c)
        for (size_t i = 0; i < n && c * n + i < have; ++i) {
            const double v = r->f32()[c * n + i];
            t->values[c][i] = density && v > -299.0 ? v + shift : v;
        }""",
     """    for (uint32_t c = 0; c < rows; ++c) {
        const bool signed_row = signed_cross && c + 1 == rows;
        for (size_t i = 0; i < n && c * n + i < have; ++i)
            t->values[c][i] = spectrum_csv_value(r->f32()[c * n + i], shift, linear, signed_row);
    }"""),
    ("""    if (cross && (h.flags & RESF_CROSS_INVERTED)) put_str(t, "second_input", "inverted");""",
     """    if (cross && (h.flags & RESF_CROSS_INVERTED)) put_str(t, "second_input", "inverted");
    if (signed_cross) put_str(t, "cross_form", "real_signed");
    if (linear) put_str(t, "level_axis", "linear");  // only on the linear axis, so that the dB files stay as they were"""),
    ("""    if (key == "spectrum") return trace_spectrum(t, options.spectrum_density);""",
     """    if (key == "spectrum") return trace_spectrum(t, options.spectrum_density, options.spectrum_linear);"""),
    ("""        // page's Save CSV of the spectrum adds ?units=density in its density view (framework_plan.md, Section 60).
        TraceOptions options;
        options.spectrum_density = key == "spectrum" && query_var(request, "units") == "density";""",
     """        // page's Save CSV of the spectrum adds ?units=density in its density view (framework_plan.md, Section 60) and
        // ?axis=linear on its linear level axis (Section 96).
        TraceOptions options;
        options.spectrum_density = key == "spectrum" && query_var(request, "units") == "density";
        options.spectrum_linear = key == "spectrum" && query_var(request, "axis") == "linear";"""),
])
