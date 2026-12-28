// Filter coefficients designed by other tools: reading them from a page's object, checking them and turning them into
// sections and taps (see coeff_import.h; interfaces.md, Section 32).
#include "coeff_import.h"

#include <algorithm>
#include <cmath>

#include "genfilter_design.h"

typedef std::complex<double> Cplx;

CoeffSet coeff_default(double fs_hz) {
    CoeffSet c;
    c.form = "fir";
    c.fs_hz = fs_hz;
    c.gain = 1.0;
    c.fir.assign(1, 1.0);
    return c;
}

// ---- reading and writing --------------------------------------------------------------------------------------------

static bool finite_num(yyjson_val* v, double* out) {
    if (v == nullptr || !yyjson_is_num(v)) return false;
    double x = yyjson_get_num(v);
    if (!std::isfinite(x)) return false;
    *out = x;
    return true;
}

// The first `max` bytes of a UTF-8 text, cut where a character starts.
// (A continuation byte of UTF-8 has the bit pattern 10xxxxxx, so (byte & 0xC0) == 0x80 marks one, RFC 3629,
// Section 3; stepping back over them from position max lands on the first byte of a character, which is excluded.)
static std::string utf8_cut(const char* s, size_t n, size_t max) {
    if (n <= max) return std::string(s, n);
    size_t k = max;
    while (k > 0 && (static_cast<unsigned char>(s[k]) & 0xC0) == 0x80) --k;
    return std::string(s, k);
}

static bool root_from(yyjson_val* v, Cplx* out) {
    double re = 0, im = 0;
    if (finite_num(v, &re)) {
        *out = Cplx(re, 0.0);
        return true;
    }
    if (!yyjson_is_arr(v)) return false;
    size_t n = yyjson_arr_size(v);
    if (n < 1 || n > 2) return false;
    if (!finite_num(yyjson_arr_get(v, 0), &re)) return false;
    if (n == 2 && !finite_num(yyjson_arr_get(v, 1), &im)) return false;
    *out = Cplx(re, im);
    return true;
}

static bool roots_from(yyjson_val* arr, const std::string& name, const char* what, std::vector<Cplx>* out,
                       std::string* why) {
    out->clear();
    if (arr == nullptr) return true;
    if (!yyjson_is_arr(arr)) {
        *why = name + ": the " + what + "s are not a list";
        return false;
    }
    if (yyjson_arr_size(arr) > static_cast<size_t>(kCoeffMaxRoots)) {
        *why = name + ": more than " + std::to_string(kCoeffMaxRoots) + " " + what + "s";
        return false;
    }
    size_t i, n;
    yyjson_val* v;
    yyjson_arr_foreach(arr, i, n, v) {
        Cplx r;
        if (!root_from(v, &r)) {
            *why = name + ": " + what + " " + std::to_string(i + 1) + " is not a number or a pair [re, im]";
            return false;
        }
        out->push_back(r);
    }
    return true;
}

bool coeff_from_json(yyjson_val* o, const std::string& name, CoeffSet* out, std::string* why) {
    *out = CoeffSet{};
    out->form = "fir";
    out->gain = 1.0;
    if (o == nullptr || !yyjson_is_obj(o)) {
        *why = name + ": the coefficients are not an object";
        return false;
    }
    yyjson_val* f = yyjson_obj_get(o, "form");
    if (f != nullptr) {
        std::string form = yyjson_is_str(f) ? std::string(yyjson_get_str(f), yyjson_get_len(f)) : "";
        if (form != "sos" && form != "zpk" && form != "fir") {
            *why = name + ": the form must be sos, zpk or fir";
            return false;
        }
        out->form = form;
    }
    yyjson_val* r = yyjson_obj_get(o, "fs_hz");
    if (r != nullptr && !yyjson_is_null(r) && !finite_num(r, &out->fs_hz)) {
        *why = name + ": the design rate is not a number";
        return false;
    }
    yyjson_val* g = yyjson_obj_get(o, "gain");
    if (g != nullptr && !finite_num(g, &out->gain)) {
        *why = name + ": the gain is not a number";
        return false;
    }
    yyjson_val* l = yyjson_obj_get(o, "label");
    if (l != nullptr && yyjson_is_str(l))
        out->label = utf8_cut(yyjson_get_str(l), yyjson_get_len(l), static_cast<size_t>(kCoeffMaxLabel));
    if (out->form == "sos") {
        yyjson_val* rows = yyjson_obj_get(o, "sos");
        if (rows != nullptr && !yyjson_is_arr(rows)) {
            *why = name + ": the sections are not a list";
            return false;
        }
        if (rows != nullptr && yyjson_arr_size(rows) > static_cast<size_t>(kCoeffMaxRows)) {
            *why = name + ": more than " + std::to_string(kCoeffMaxRows) + " sections";
            return false;
        }
        size_t i, n;
        yyjson_val* row;
        yyjson_arr_foreach(rows, i, n, row) {
            std::array<double, 6> v{};
            bool ok = yyjson_is_arr(row) && yyjson_arr_size(row) == 6;
            for (size_t k = 0; ok && k < 6; ++k) ok = finite_num(yyjson_arr_get(row, k), &v[k]);
            if (!ok) {
                *why = name + ": section " + std::to_string(i + 1) + " is not six numbers b0 b1 b2 a0 a1 a2";
                return false;
            }
            out->sos.push_back(v);
        }
    } else if (out->form == "zpk") {
        if (!roots_from(yyjson_obj_get(o, "zeros"), name, "zero", &out->zeros, why)) return false;
        if (!roots_from(yyjson_obj_get(o, "poles"), name, "pole", &out->poles, why)) return false;
    } else {
        yyjson_val* taps = yyjson_obj_get(o, "fir");
        if (taps != nullptr && !yyjson_is_arr(taps)) {
            *why = name + ": the taps are not a list";
            return false;
        }
        if (taps != nullptr && yyjson_arr_size(taps) > static_cast<size_t>(kCoeffMaxTaps)) {
            *why = name + ": more than " + std::to_string(kCoeffMaxTaps) + " taps";
            return false;
        }
        size_t i, n;
        yyjson_val* v;
        yyjson_arr_foreach(taps, i, n, v) {
            double x;
            if (!finite_num(v, &x)) {
                *why = name + ": tap " + std::to_string(i + 1) + " is not a number";
                return false;
            }
            out->fir.push_back(x);
        }
    }
    return true;
}

static yyjson_mut_val* roots_json(yyjson_mut_doc* d, const std::vector<Cplx>& v) {
    yyjson_mut_val* a = yyjson_mut_arr(d);
    for (const Cplx& r : v) {
        yyjson_mut_val* e = yyjson_mut_arr(d);
        yyjson_mut_arr_add_real(d, e, r.real());
        yyjson_mut_arr_add_real(d, e, r.imag());
        yyjson_mut_arr_append(a, e);
    }
    return a;
}

void coeff_into_json(yyjson_mut_doc* d, yyjson_mut_val* obj, const CoeffSet& c) {
    yyjson_mut_obj_add_strncpy(d, obj, "form", c.form.data(), c.form.size());
    yyjson_mut_obj_add_real(d, obj, "fs_hz", c.fs_hz);
    yyjson_mut_obj_add_real(d, obj, "gain", c.gain);
    yyjson_mut_obj_add_strncpy(d, obj, "label", c.label.data(), c.label.size());
    if (c.form == "sos") {
        yyjson_mut_val* rows = yyjson_mut_arr(d);
        for (const auto& row : c.sos) {
            yyjson_mut_val* e = yyjson_mut_arr(d);
            for (double v : row) yyjson_mut_arr_add_real(d, e, v);
            yyjson_mut_arr_append(rows, e);
        }
        yyjson_mut_obj_add_val(d, obj, "sos", rows);
    } else if (c.form == "zpk") {
        yyjson_mut_obj_add_val(d, obj, "zeros", roots_json(d, c.zeros));
        yyjson_mut_obj_add_val(d, obj, "poles", roots_json(d, c.poles));
    } else {
        yyjson_mut_val* taps = yyjson_mut_arr(d);
        for (double v : c.fir) yyjson_mut_arr_add_real(d, taps, v);
        yyjson_mut_obj_add_val(d, obj, "fir", taps);
    }
}

bool coeff_equal(const CoeffSet& a, const CoeffSet& b) {
    return a.form == b.form && a.fs_hz == b.fs_hz && a.gain == b.gain && a.label == b.label && a.sos == b.sos &&
           a.zeros == b.zeros && a.poles == b.poles && a.fir == b.fir;
}

// ---- what a set makes -----------------------------------------------------------------------------------------------

static std::string root_text(Cplx r) {
    std::string im = gfd_fmt_g(std::fabs(r.imag()), 6);
    return gfd_fmt_g(r.real(), 6) + (r.imag() < 0 ? "-" : "+") + im + "j";
}

// The roots with their conjugates matched: a root within 100 eps of its size of the real axis counts as real (as
// scipy.signal's _cplxreal takes it), and each root above the axis needs one below it within 1e-9 of its size of its
// conjugate; a pair is replaced by its mean and that mean's conjugate. False with the root left without a partner.
// (Plan Section 64.3. The realness test is _cplxreal's, scipy/signal/_filter_design.py, lines 1041-1043 and 1049,
// tag v1.18.1, with eps = 2^-52; the matching tolerance 1e-9 is a design choice, far looser than _cplxreal's
// 100 eps, so that roots written with nine or more significant digits still pair; each root above the axis takes the
// nearest unused one below it rather than the one at the same sorted position. Making each pair exactly conjugate
// is what makes the sections' coefficients exactly real.)
static bool pair_conjugates(const std::vector<Cplx>& in, std::vector<Cplx>* out, Cplx* lone) {
    const double tol = 100 * 2.220446049250313e-16;
    std::vector<Cplx> up, down;
    out->clear();
    for (const Cplx& r : in) {
        if (std::fabs(r.imag()) <= tol * std::abs(r))
            out->push_back(Cplx(r.real(), 0.0));
        else
            (r.imag() > 0 ? up : down).push_back(r);
    }
    std::vector<char> used(down.size(), 0);
    for (const Cplx& u : up) {
        size_t best = down.size();
        double dist = 0;
        for (size_t k = 0; k < down.size(); ++k) {
            if (used[k]) continue;
            double e = std::abs(down[k] - std::conj(u));
            if (best == down.size() || e < dist) best = k, dist = e;
        }
        if (best == down.size() || dist > 1e-9 * std::abs(u)) {
            *lone = u;
            return false;
        }
        used[best] = 1;
        Cplx m = 0.5 * (u + std::conj(down[best]));
        out->push_back(m);
        out->push_back(std::conj(m));
    }
    for (size_t k = 0; k < down.size(); ++k)
        if (!used[k]) {
            *lone = down[k];
            return false;
        }
    return true;
}

bool coeff_realize(const CoeffSet& c, double fs, int max_sections, int max_taps,
                   std::vector<std::array<double, 6>>* sos, std::vector<double>* taps, std::string* why) {
    sos->clear();
    taps->clear();
    if (!(c.fs_hz > 0) || !std::isfinite(c.fs_hz)) {
        *why = "no design rate is given";
        return false;
    }
    // The same rate within 1e-9 of it (plan Section 64.3), a design choice: the same coefficients at another rate
    // move every frequency by the ratio of the rates.
    if (std::fabs(c.fs_hz - fs) > 1e-9 * fs) {
        *why = "designed for " + gfd_fmt_g(c.fs_hz, 9) + " Hz, but the stream runs at " + gfd_fmt_g(fs, 9) +
               " Hz; design it again at that rate";
        return false;
    }
    if (!std::isfinite(c.gain)) {
        *why = "the gain is not a number";
        return false;
    }
    if (c.form == "sos") {
        if (c.sos.empty()) {
            *why = "no sections are given";
            return false;
        }
        if (c.sos.size() > static_cast<size_t>(max_sections)) {
            *why = std::to_string(c.sos.size()) + " sections, more than " + std::to_string(max_sections);
            return false;
        }
        for (size_t k = 0; k < c.sos.size(); ++k) {
            const auto& r = c.sos[k];
            if (r[3] == 0.0) {
                *why = "section " + std::to_string(k + 1) + " has a0 = 0";
                return false;
            }
            // Dividing the row by a0 leaves the section's transfer function unchanged and gives the a0 = 1 form the
            // engine runs (SciPy's sosfilt requires it of its rows as well).
            double a0 = r[3];
            sos->push_back({r[0] / a0, r[1] / a0, r[2] / a0, 1.0, r[4] / a0, r[5] / a0});
        }
        // The overall gain multiplies the first numerator, as SciPy's zpk2sos places k (_filter_design.py, line 1797).
        for (int i = 0; i < 3; ++i) (*sos)[0][i] *= c.gain;
    } else if (c.form == "zpk") {
        std::vector<Cplx> z, p;
        Cplx lone;
        if (!pair_conjugates(c.zeros, &z, &lone)) {
            *why = "the zero " + root_text(lone) + " has no conjugate; complex zeros come in pairs";
            return false;
        }
        if (!pair_conjugates(c.poles, &p, &lone)) {
            *why = "the pole " + root_text(lone) + " has no conjugate; complex poles come in pairs";
            return false;
        }
        for (const Cplx& r : p)
            if (std::abs(r) >= 1.0) {
                *why = "the pole " + root_text(r) + " lies on or outside the unit circle (|p| = " +
                       gfd_fmt_g(std::abs(r), 9) + "), so the filter would not be stable";
                return false;
            }
        // The section count zpk2sos will make, (max(zeros, poles) + 1) / 2 (_filter_design.py, line 1693).
        size_t n = (std::max(z.size(), p.size()) + 1) / 2;
        if (n > static_cast<size_t>(max_sections)) {
            *why = std::to_string(n) + " sections, more than " + std::to_string(max_sections);
            return false;
        }
        *sos = gfd_zpk2sos(z, p, c.gain);
    } else {
        if (c.fir.empty()) {
            *why = "no taps are given";
            return false;
        }
        if (c.fir.size() > static_cast<size_t>(max_taps)) {
            *why = std::to_string(c.fir.size()) + " taps, more than " + std::to_string(max_taps);
            return false;
        }
        for (double v : c.fir) taps->push_back(v * c.gain);
    }
    bool finite = true;
    for (const auto& r : *sos)
        for (double v : r) finite = finite && std::isfinite(v);
    for (double v : *taps) finite = finite && std::isfinite(v);
    if (!finite) {
        *why = "the coefficients are not finite";
        return false;
    }
    // The sections' poles from their coefficients: an sos set is checked only here; a zpk set's poles were checked
    // before the pairing as well, and are checked again as the sections hold them.
    if (!sos->empty()) {
        double m = gfd_max_pole(*sos);
        if (!(m < 1.0)) {
            *why = "a pole lies on or outside the unit circle (|p| = " + gfd_fmt_g(m, 9) +
                   "), so the filter would not be stable";
            return false;
        }
    }
    return true;
}

// (Plan Section 64.1: the tolerance 1e-9 of the largest tap, so that coefficients printed with fewer digits still count
// as symmetric. A single tap, or all zeros, counts as symmetric: a constant delay of 0.)
int coeff_fir_symmetry(const std::vector<double>& h) {
    size_t n = h.size();
    double m = 0;
    for (double v : h) m = std::max(m, std::fabs(v));
    if (n <= 1 || m == 0) return 1;
    double tol = 1e-9 * m;
    bool sym = true, anti = true;
    for (size_t i = 0; i < n; ++i) {
        sym = sym && std::fabs(h[i] - h[n - 1 - i]) <= tol;
        anti = anti && std::fabs(h[i] + h[n - 1 - i]) <= tol;
    }
    return sym ? 1 : (anti ? -1 : 0);
}

std::string coeff_summary(const CoeffSet& c) {
    auto plural = [](size_t n, const char* one, const char* many) {
        return std::to_string(n) + " " + (n == 1 ? one : many);
    };
    std::string s;
    if (c.form == "sos") {
        s = plural(c.sos.size(), "second-order section", "second-order sections");
    } else if (c.form == "zpk") {
        s = plural(c.zeros.size(), "zero", "zeros") + " and " + plural(c.poles.size(), "pole", "poles");
    } else {
        s = "FIR, " + plural(c.fir.size(), "tap", "taps");
        if (coeff_fir_symmetry(c.fir) == 0) s += ", not linear phase";
    }
    if (!c.label.empty()) s += " (" + c.label + ")";
    return s;
}
