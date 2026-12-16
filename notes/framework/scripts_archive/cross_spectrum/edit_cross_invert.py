"""The user's case 3 of plan Section 85.5, in the engine, the gateway and their check programs:

- the engine's Welch average takes channel b with the opposite sign when asked (welch_set_cross's `invert`), so that
  the cross row, its real part and both correlations are those of -b; code 37 takes it as iargs[3]; the spectrum
  result carries RESF_CROSS_INVERTED (bit 10) while it applies;
- the gateway keeps `invert` in the spectrum settings, sends it with code 37, applies it to its own spectrum too,
  names it in the correlation readout and in the exported traces;
- the gateway's correlation peak finder takes the value of largest magnitude and keeps its sign, so that an inverted
  pair gives the right lag with a negative height; it finds no peak only in a row that is zero throughout.

Each replacement must find its text exactly once and refuses to run twice. Files keep their line endings.
Run from the repository root:  python notes/framework/scripts_archive/cross_spectrum/edit_cross_invert.py
"""
from pathlib import Path

EDITS = []


def edit(path, old, new):
    EDITS.append((path, old, new))


# ---- engine ---------------------------------------------------------------------------------------------------------
edit("engine/src/results_layout.h",
     "    RESF_AVERAGED = 1u << 9,    // scope: the values are the triggered average (ScopeResultInfo at byte 152)\n",
     "    RESF_AVERAGED = 1u << 9,    // scope: the values are the triggered average (ScopeResultInfo at byte 152)\n"
     "    RESF_CROSS_INVERTED = 1u << 10,  // spectrum, with RESF_CROSS: channel b taken with the opposite sign,\n"
     "                                     // G_ab = -conj(X_a) X_b, in the cross row and the correlations (plan\n"
     "                                     // Section 85.6)\n")

edit("engine/src/spectrum.h",
     "    CrossForm cross_form;\n    uint32_t cross_a, cross_b;\n",
     "    CrossForm cross_form;\n    uint32_t cross_a, cross_b;\n"
     "    bool cross_invert;  // channel b with the opposite sign: G_ab = conj(X_a) (-X_b) (plan Section 85.6)\n")
edit("engine/src/spectrum.h",
     "// Average the cross-spectrum of channels a and b (form CROSS_MAGNITUDE or CROSS_REAL), or stop (CROSS_OFF); the\n"
     "// average starts again. Returns false for a channel out of range or a = b.\n"
     "bool welch_set_cross(Welch* s, CrossForm form, uint32_t a, uint32_t b);\n",
     "// Average the cross-spectrum of channels a and b (form CROSS_MAGNITUDE or CROSS_REAL), or stop (CROSS_OFF); the\n"
     "// average starts again. With invert, channel b is taken with the opposite sign, G_ab = conj(X_a) (-X_b), for an\n"
     "// input that inverts the common signal: the real part and the correlations then see it in phase (plan Section\n"
     "// 85.6). Returns false for a channel out of range or a = b.\n"
     "bool welch_set_cross(Welch* s, CrossForm form, uint32_t a, uint32_t b, bool invert = false);\n")

edit("engine/src/spectrum.cpp",
     "    if (s->cross_form != CROSS_OFF) {  // conj(X_a) X_b, averaged linearly under peak hold\n"
     "        for (uint32_t k = 0; k < bins; ++k) {\n"
     "            const double ar = s->spec_a[2 * k], ai = s->spec_a[2 * k + 1], br = s->spec_b[2 * k], bi = s->spec_b[2 * k + 1];\n"
     "            const double gr = ar * br + ai * bi, gi = ar * bi - ai * br;\n",
     "    if (s->cross_form != CROSS_OFF) {  // conj(X_a) X_b, averaged linearly under peak hold; with b inverted, its negative\n"
     "        const double sign = s->cross_invert ? -1.0 : 1.0;\n"
     "        for (uint32_t k = 0; k < bins; ++k) {\n"
     "            const double ar = s->spec_a[2 * k], ai = s->spec_a[2 * k + 1], br = s->spec_b[2 * k], bi = s->spec_b[2 * k + 1];\n"
     "            const double gr = sign * (ar * br + ai * bi), gi = sign * (ar * bi - ai * br);\n")
edit("engine/src/spectrum.cpp",
     "bool welch_set_cross(Welch* s, CrossForm form, uint32_t a, uint32_t b) {\n",
     "bool welch_set_cross(Welch* s, CrossForm form, uint32_t a, uint32_t b, bool invert) {\n")
edit("engine/src/spectrum.cpp",
     "    s->cross_form = form;\n    s->cross_a = a;\n    s->cross_b = b;\n",
     "    s->cross_form = form;\n    s->cross_a = a;\n    s->cross_b = b;\n    s->cross_invert = form != CROSS_OFF && invert;\n")

edit("engine/src/live.h",
     "// The cross-spectrum of channels a and b as one more row of the spectrum (form CROSS_MAGNITUDE or CROSS_REAL), or\n",
     "// The cross-spectrum of channels a and b as one more row of the spectrum (form CROSS_MAGNITUDE or CROSS_REAL), or\n"
     "// their correlation (CROSS_CORRELATION, CROSS_CORRELATION_PHAT), channel b with the opposite sign when invert is set\n"
     "// (RESF_CROSS_INVERTED; plan Section 85.6), or\n")
edit("engine/src/live.h",
     "bool live_spectrum_cross(Live* L, CrossForm form, uint32_t a, uint32_t b);\n",
     "bool live_spectrum_cross(Live* L, CrossForm form, uint32_t a, uint32_t b, bool invert = false);\n")
edit("engine/src/live.cpp",
     "bool live_spectrum_cross(Live* L, CrossForm form, uint32_t a, uint32_t b) {\n",
     "bool live_spectrum_cross(Live* L, CrossForm form, uint32_t a, uint32_t b, bool invert) {\n")
edit("engine/src/live.cpp",
     "    if (!welch_set_cross(&L->welch, form, a, b)) return false;\n",
     "    if (!welch_set_cross(&L->welch, form, a, b, invert)) return false;\n")
edit("engine/src/live.cpp",
     "    b->kind = RES_SPECTRUM;\n    b->channels = rows;\n    b->points = bins;\n    b->flags = flags;\n",
     "    if ((flags & RESF_CROSS) && w->cross_invert) flags |= RESF_CROSS_INVERTED;  // plan Section 85.6\n"
     "    b->kind = RES_SPECTRUM;\n    b->channels = rows;\n    b->points = bins;\n    b->flags = flags;\n")

edit("engine/apps/engine_main.cpp",
     "                if (!live_spectrum_cross(&live, static_cast<CrossForm>(r->iargs[0]), static_cast<uint32_t>(r->iargs[1]),\n"
     "                                         static_cast<uint32_t>(r->iargs[2]))) {\n",
     "                // iargs[3] not 0: channel b with the opposite sign (plan Section 85.6)\n"
     "                if (!live_spectrum_cross(&live, static_cast<CrossForm>(r->iargs[0]), static_cast<uint32_t>(r->iargs[1]),\n"
     "                                         static_cast<uint32_t>(r->iargs[2]), r->iargs[3] != 0)) {\n")

# ---- gateway --------------------------------------------------------------------------------------------------------
edit("gateway/src/main_page.cpp",
     "    out->code = CMD_SPECTRUM_CROSS;\n    out->args.clear();\n    out->iargs = {form, a, b};\n",
     "    out->code = CMD_SPECTRUM_CROSS;\n    out->args.clear();\n"
     "    out->iargs = {form, a, b, jbool(c, \"invert\", false) ? 1 : 0};  // iargs[3]: channel b inverted (Section 85.6)\n")
edit("gateway/src/main_page.cpp",
     "            jset_int(d, co, \"a\", h.cross_a);\n            jset_int(d, co, \"b\", h.cross_b);\n",
     "            jset_int(d, co, \"a\", h.cross_a);\n            jset_int(d, co, \"b\", h.cross_b);\n"
     "            jset_bool(d, co, \"inverted\", (h.flags & RESF_CROSS_INVERTED) != 0);  // channel b taken as -b (85.6)\n")
edit("gateway/src/main_page.cpp",
     "                       jnum(c, \"seconds\", 1.0), std::min(index_of(kCrossKinds, 5, jstr(c, \"cross\", \"off\")), 2), has_pair, pa, pb,\n"
     "                       jnum(c, \"overlap\", 0.5));\n",
     "                       jnum(c, \"seconds\", 1.0), std::min(index_of(kCrossKinds, 5, jstr(c, \"cross\", \"off\")), 2), has_pair, pa, pb,\n"
     "                       jnum(c, \"overlap\", 0.5));\n"
     "    spectrum_set_invert(sp, jbool(c, \"invert\", false));  // channel b with the opposite sign (Section 85.6)\n")
edit("gateway/src/main_page.cpp",
     "    bool triggered;\n    bool reject_overload;\n    bool vector;\n};\n",
     "    bool triggered;\n    bool reject_overload;\n    bool vector;\n    bool invert;\n};\n")
edit("gateway/src/main_page.cpp",
     "    k.vector = jbool(c, \"vector\", false);\n    return k;\n",
     "    k.vector = jbool(c, \"vector\", false);\n    k.invert = jbool(c, \"invert\", false);\n    return k;\n")
edit("gateway/src/main_page.cpp",
     "    if (mhas(m, \"vector\")) jset_bool(d, c, \"vector\", mbool(m, \"vector\", false));\n",
     "    if (mhas(m, \"vector\")) jset_bool(d, c, \"vector\", mbool(m, \"vector\", false));\n"
     "    if (mhas(m, \"invert\")) jset_bool(d, c, \"invert\", mbool(m, \"invert\", false));  // Section 85.6\n")
edit("gateway/src/main_page.cpp",
     "                         now.reject_overload != before.reject_overload || now.vector != before.vector;\n",
     "                         now.reject_overload != before.reject_overload || now.vector != before.vector ||\n"
     "                         now.invert != before.invert;\n")

edit("gateway/src/processing.h",
     "    int cross;  // SpecCross\n    int pair[2];\n",
     "    int cross;  // SpecCross\n    int pair[2];\n"
     "    bool invert;  // channel b with the opposite sign: G_ab = conj(X_a) (-X_b) (plan Section 85.6)\n")
edit("gateway/src/processing.h",
     "void spectrum_configure(Spectrum* s, double nfft, int window_kind, int mode, int length_by, double count,\n"
     "                        double seconds, int cross, bool has_pair, double pair_a, double pair_b, double overlap);\n",
     "void spectrum_configure(Spectrum* s, double nfft, int window_kind, int mode, int length_by, double count,\n"
     "                        double seconds, int cross, bool has_pair, double pair_a, double pair_b, double overlap);\n"
     "// Channel b of the pair with the opposite sign (plan Section 85.6); a change starts the average again.\n"
     "void spectrum_set_invert(Spectrum* s, bool invert);\n")
edit("gateway/src/processing.cpp",
     "    s->pair[1] = channels > 1 ? 1 : static_cast<int>(channels) - 1;\n    s->hold = false;\n",
     "    s->pair[1] = channels > 1 ? 1 : static_cast<int>(channels) - 1;\n    s->invert = false;\n    s->hold = false;\n")
edit("gateway/src/processing.cpp",
     "void spectrum_clear(Spectrum* s) {\n",
     "void spectrum_set_invert(Spectrum* s, bool invert) {\n"
     "    if (invert == s->invert) return;\n"
     "    s->invert = invert;\n"
     "    spectrum_clear(s);\n"
     "}\n\n"
     "void spectrum_clear(Spectrum* s) {\n")
edit("gateway/src/processing.cpp",
     "                const double cr = ar * br + ai * bi, ci = ar * bi - ai * br;  // conj(X_a) X_b\n",
     "                const double sign = s->invert ? -1.0 : 1.0;  // channel b inverted: conj(X_a) (-X_b) (Section 85.6)\n"
     "                const double cr = sign * (ar * br + ai * bi), ci = sign * (ar * bi - ai * br);  // conj(X_a) X_b\n")

edit("gateway/src/measure.h",
     "// The peak of a correlation against lag (values r[0 .. n-1], value i at lag i - center frames): its lag to a fraction\n"
     "// of a frame by a parabola through the largest value and its neighbours, the delay lag / fs, and the parabola's height\n"
     "// (Section 51).\n",
     "// The peak of a correlation against lag (values r[0 .. n-1], value i at lag i - center frames): its lag to a fraction\n"
     "// of a frame by a parabola through the value of largest magnitude and its neighbours, the delay lag / fs, and the\n"
     "// parabola's height with the peak's sign, negative when one input inverts the other (Section 51; plan Section 85.6).\n"
     "// Not valid for a row that is zero throughout.\n")
edit("gateway/src/measure.cpp",
     "    uint32_t i = 0;\n"
     "    for (uint32_t k = 1; k < n; ++k)\n"
     "        if (r[k] > r[i]) i = k;\n"
     "    if (!(r[i] > 0.0f)) return m;\n"
     "    double delta = 0.0, peak = r[i];\n"
     "    if (i > 0 && i + 1 < n) {\n"
     "        const double a = r[i - 1], b = r[i], c = r[i + 1], den = a - 2.0 * b + c;\n"
     "        if (den < 0.0) {\n"
     "            delta = 0.5 * (a - c) / den;\n"
     "            peak = b - 0.25 * (a - c) * delta;\n"
     "        }\n"
     "    }\n",
     "    // the value of largest magnitude: an input that inverts the other gives a negative peak at the true lag (plan\n"
     "    // Section 85.3); the parabola is fitted to s r, s the peak's sign, and the height keeps the sign\n"
     "    uint32_t i = 0;\n"
     "    for (uint32_t k = 1; k < n; ++k)\n"
     "        if (std::fabs(r[k]) > std::fabs(r[i])) i = k;\n"
     "    if (!(std::fabs(r[i]) > 0.0f)) return m;\n"
     "    const double s = r[i] < 0.0f ? -1.0 : 1.0;\n"
     "    double delta = 0.0, peak = s * r[i];\n"
     "    if (i > 0 && i + 1 < n) {\n"
     "        const double a = s * r[i - 1], b = s * r[i], c = s * r[i + 1], den = a - 2.0 * b + c;\n"
     "        if (den < 0.0) {\n"
     "            delta = 0.5 * (a - c) / den;\n"
     "            peak = b - 0.25 * (a - c) * delta;\n"
     "        }\n"
     "    }\n"
     "    peak *= s;\n")

edit("gateway/src/files.cpp",
     "                                         \"cross\", \"pair\", \"hold\", \"triggered\", \"reject_overload\", \"vector\"},\n",
     "                                         \"cross\", \"pair\", \"invert\", \"hold\", \"triggered\", \"reject_overload\",\n"
     "                                         \"vector\"},\n")
edit("gateway/src/files.cpp",
     "    if (cross) t->columns.push_back(\"cross\");\n",
     "    if (cross) t->columns.push_back(\"cross\");\n"
     "    // the cross row taken with the second input's sign reversed (plan Section 85.6); absent otherwise\n"
     "    if (cross && (h.flags & RESF_CROSS_INVERTED)) put_str(t, \"second_input\", \"inverted\");\n")
edit("gateway/src/files.cpp",
     "    put_str(t, \"form\", h.cross_form == 4 ? \"correlation_phat\" : \"correlation\");\n",
     "    put_str(t, \"form\", h.cross_form == 4 ? \"correlation_phat\" : \"correlation\");\n"
     "    if (h.flags & RESF_CROSS_INVERTED) put_str(t, \"second_input\", \"inverted\");  // plan Section 85.6\n")

# ---- the Python mirror of the layout --------------------------------------------------------------------------------
edit("frontend/scm_client/layout.py",
     "RESF_AVERAGED = 1 << 9\n",
     "RESF_AVERAGED = 1 << 9\n"
     "RESF_CROSS_INVERTED = 1 << 10  # spectrum: channel b of the cross pair taken with the opposite sign (plan Section 85.6)\n")


def main():
    if "cross_invert" in Path("engine/src/spectrum.h").read_text(encoding="utf-8"):
        raise SystemExit("the change is there already: nothing written")
    texts = {}
    for path, old, new in EDITS:
        p = Path(path)
        if path not in texts:
            raw = p.read_bytes().decode("utf-8")
            texts[path] = [raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"]
        t = texts[path][0]
        if t.count(old) != 1:
            raise SystemExit(f"{path}: the text to replace occurs {t.count(old)} times, expected 1; nothing written:\n{old}")
        texts[path][0] = t.replace(old, new)
    for path, (t, nl) in texts.items():
        Path(path).write_bytes(t.replace("\n", nl).encode("utf-8"))
        print(f"{path}: edited")


if __name__ == "__main__":
    main()
