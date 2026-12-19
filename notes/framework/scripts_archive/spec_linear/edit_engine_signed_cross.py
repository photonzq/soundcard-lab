"""Engine: the cross row's signed real part, cross form 5 (CROSS_REAL_SIGNED, plan Section 96.11 as built in 96.12).
The row holds 2 Re G_ab in FS^2 (power scaling) or Re G_ab in FS^2/Hz (density scaling) as plain linear values, not
dB, so that its sign reaches the page. Forms 3 and 4 were already the correlations, so the new form is 5. Edits
spectrum.h (the enum and the comments), spectrum.cpp (welch_set_cross takes it), live.cpp (the row), live.h and
results_layout.h (comments), engine_main.cpp (command 37's range) and core_checks.cpp (four checks).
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
    for old, new in pairs:
        if s.count(old) != 1:
            sys.exit(f"{rel}: expected once: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


edit("engine/src/spectrum.h", [
    ("""// CROSS_CORRELATION and CROSS_CORRELATION_PHAT: the cross row holds the correlation of the pair against lag
// (welch_correlation), not a spectrum (framework_plan.md, Section 51).
enum CrossForm : uint32_t {
    CROSS_OFF = 0, CROSS_MAGNITUDE = 1, CROSS_REAL = 2, CROSS_CORRELATION = 3, CROSS_CORRELATION_PHAT = 4
};""",
     """// CROSS_CORRELATION and CROSS_CORRELATION_PHAT: the cross row holds the correlation of the pair against lag
// (welch_correlation), not a spectrum (framework_plan.md, Section 51). CROSS_REAL_SIGNED: the real part with its sign,
// as linear values rather than dB, for the page's linear level axis (framework_plan.md, Section 96).
enum CrossForm : uint32_t {
    CROSS_OFF = 0, CROSS_MAGNITUDE = 1, CROSS_REAL = 2, CROSS_CORRELATION = 3, CROSS_CORRELATION_PHAT = 4,
    CROSS_REAL_SIGNED = 5
};"""),
    ("""// Average the cross-spectrum of channels a and b (form CROSS_MAGNITUDE or CROSS_REAL), or stop (CROSS_OFF); the""",
     """// Average the cross-spectrum of channels a and b (form CROSS_MAGNITUDE, CROSS_REAL or CROSS_REAL_SIGNED), or the
// correlation (CROSS_CORRELATION, CROSS_CORRELATION_PHAT), or stop (CROSS_OFF); the"""),
])

edit("engine/src/spectrum.cpp", [
    ("a == b || form > CROSS_CORRELATION_PHAT))", "a == b || form > CROSS_REAL_SIGNED))"),
])

edit("engine/src/live.cpp", [
    ("""        // The cross row: |G_ab| or max(Re G_ab, 0+), in the same scaling as the channels' rows.
        const bool density = L->scaling == SCALE_DENSITY_DB;
        welch_cross(w, density, L->cross);
        for (uint32_t i = 0; i < bins; ++i) {
            const double re = L->cross[2 * i], im = L->cross[2 * i + 1];
            double g = w->cross_form == CROSS_MAGNITUDE ? std::sqrt(re * re + im * im) : re;
            if (!density) g *= 2.0;
            v[ch * bins + i] = static_cast<float>(g > 1e-30 ? 10.0 * std::log10(g) : -300.0);
        }""",
     """        // The cross row: |G_ab| or max(Re G_ab, 0+) in dB, in the same scaling as the channels' rows; or Re G_ab with
        // its sign (CROSS_REAL_SIGNED) as the linear value whose 10 log10 the dB forms would write (FS^2, or FS^2/Hz).
        const bool density = L->scaling == SCALE_DENSITY_DB;
        const bool linear = w->cross_form == CROSS_REAL_SIGNED;
        welch_cross(w, density, L->cross);
        for (uint32_t i = 0; i < bins; ++i) {
            const double re = L->cross[2 * i], im = L->cross[2 * i + 1];
            double g = w->cross_form == CROSS_MAGNITUDE ? std::sqrt(re * re + im * im) : re;
            if (!density) g *= 2.0;
            v[ch * bins + i] = static_cast<float>(linear ? g : g > 1e-30 ? 10.0 * std::log10(g) : -300.0);
        }"""),
])

edit("engine/src/live.h", [
    ("""// The cross-spectrum of channels a and b as one more row of the spectrum (form CROSS_MAGNITUDE or CROSS_REAL), or""",
     """// The cross-spectrum of channels a and b as one more row of the spectrum (form CROSS_MAGNITUDE or CROSS_REAL in dB,
// CROSS_REAL_SIGNED linear with its sign), or"""),
])

edit("engine/src/results_layout.h", [
    ("""    uint32_t cross_form;        // spectrum: 0 no cross row, 1 |G_ab|, 2 max(Re G_ab, 0+), 3 and 4 the correlation
                                // against lag, plain and phase-transformed (CrossForm, spectrum.h)""",
     """    uint32_t cross_form;        // spectrum: 0 no cross row, 1 |G_ab|, 2 max(Re G_ab, 0+), 3 and 4 the correlation
                                // against lag, plain and phase-transformed, 5 Re G_ab with its sign, linear
                                // (CrossForm, spectrum.h)"""),
])

edit("engine/apps/engine_main.cpp", [
    ("if (r->iargs[0] < CROSS_OFF || r->iargs[0] > CROSS_CORRELATION_PHAT) {",
     "if (r->iargs[0] < CROSS_OFF || r->iargs[0] > CROSS_REAL_SIGNED) {"),
])

edit("engine/diagnostics/core_checks.cpp", [
    ("""    check("channel b inverted: real part at 1 kHz, not positive (dB)", vals[2 * 2401 + 100], -300.0, 0);
""",
     """    check("channel b inverted: real part at 1 kHz, not positive (dB)", vals[2 * 2401 + 100], -300.0, 0);
    // The signed real part (CROSS_REAL_SIGNED, plan Section 96): the linear value 2 Re G_01 = 0.25^2 cos(pi/4), whose
    // 10 log10 the real part above writes, and its negative with channel b inverted.
    const double re_lin = 0.25 * 0.25 * std::cos(3.14159265358979323846 / 4.0);
    check("cross row set (signed real part, channel b inverted)", live_spectrum_cross(&L, CROSS_REAL_SIGNED, 0, 1, true),
          1, 0);
    reader_start_at(&L.reader, 0);
    live_poll(&L);
    results_read(mem.p, 1, &hdr, vals.data(), vals.size());
    check("signed real part: the result's form", hdr.cross_form, 5, 0);
    check("signed real part, channel b inverted: at 1 kHz (FS^2)", vals[2 * 2401 + 100], -re_lin, 1e-6);
    live_spectrum_cross(&L, CROSS_REAL_SIGNED, 0, 1);
    reader_start_at(&L.reader, 0);
    live_poll(&L);
    results_read(mem.p, 1, &hdr, vals.data(), vals.size());
    check("signed real part at 1 kHz (FS^2)", vals[2 * 2401 + 100], re_lin, 1e-6);
"""),
])
