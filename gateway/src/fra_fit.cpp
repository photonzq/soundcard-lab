// The curve fit's messages on the FRA page (fra_fit.h; interfaces.md, Section 13.8).
#include "fra_fit.h"

#include <cmath>
#include <initializer_list>
#include <limits>
#include <map>
#include <memory>
#include <string>
#include <vector>

#include "gw.h"
#include "json.h"
#include "server.h"

namespace {

typedef std::complex<double> cplx;

const double kNaN = std::numeric_limits<double>::quiet_NaN();
// kMaxPoints: a page message may be 1 MiB (framework_plan.md, Section 111.15, "A page message may be 1 MiB";
// interfaces.md, Sections 13.8 and 39.2). Response A's 128 points made a request of 10 kB and a gated response's 1800
// points about 80 kB there, some 45 to 80 bytes a point (f, re, im and snr_db as JSON numbers), so 1 MiB holds
// roughly 13 000 to 23 000 points: 20 000 is a round limit of that order, a design choice.
// kMaxDelay: a design choice, documented as the entered delay's range in interfaces.md, Section 13.8.
constexpr size_t kMaxPoints = 20000;  // a request's points at most (the page's 1 MiB message holds about that many)
constexpr double kMaxDelay = 10.0;    // an entered delay within +-10 s

// A fit asked for and not yet answered, one per page; read and changed with the gateway's lock held.
struct FitJob {
    int page = 0;
    bool cancel = false;
};
std::map<int, std::shared_ptr<FitJob>> g_jobs;

// ---- reading the request ---------------------------------------------------------------------------------------------

bool read_numbers(yyjson_val* a, const char* name, std::vector<double>* out, std::string* error) {
    out->clear();
    if (a == nullptr || !yyjson_is_arr(a)) {
        *error = std::string(name) + ": a list of numbers";
        return false;
    }
    const size_t n = yyjson_arr_size(a);
    if (n > kMaxPoints) {
        *error = std::string(name) + ": at most 20000 points";
        return false;
    }
    out->reserve(n);
    for (size_t i = 0; i < n; ++i) {
        yyjson_val* v = yyjson_arr_get(a, i);
        if (yyjson_is_num(v))
            out->push_back(yyjson_get_num(v));
        else if (yyjson_is_null(v))
            out->push_back(kNaN);  // a point without the value: the fit leaves it out
        else {
            *error = std::string(name) + ": a list of numbers (or null)";
            return false;
        }
    }
    return true;
}

// A list of roots, [real, imaginary] in Hz; name is the field's path for the error ("settings.fixed_poles").
bool read_roots(yyjson_val* a, const std::string& name, std::vector<cplx>* out, std::string* error) {
    out->clear();
    if (a == nullptr || yyjson_is_null(a)) return true;
    if (!yyjson_is_arr(a) || yyjson_arr_size(a) > static_cast<size_t>(kPzMaxOrder)) {
        *error = name + ": a list of at most 20 [real, imaginary] pairs in Hz";
        return false;
    }
    for (size_t i = 0; i < yyjson_arr_size(a); ++i) {
        yyjson_val* e = yyjson_arr_get(a, i);
        yyjson_val* re = yyjson_is_arr(e) && yyjson_arr_size(e) == 2 ? yyjson_arr_get(e, 0) : nullptr;
        yyjson_val* im = re != nullptr ? yyjson_arr_get(e, 1) : nullptr;
        if (!yyjson_is_num(re) || !yyjson_is_num(im) || !std::isfinite(yyjson_get_num(re)) ||
            !std::isfinite(yyjson_get_num(im))) {
            *error = name + ": each root a pair [real, imaginary] of finite numbers in Hz";
            return false;
        }
        out->push_back(cplx(yyjson_get_num(re), yyjson_get_num(im)));
    }
    return true;
}

// One of the words given: its index, or -1 with the error.
int read_word(yyjson_val* s, const char* key, std::initializer_list<const char*> words, int def, std::string* error) {
    yyjson_val* v = yyjson_obj_get(s, key);
    if (v == nullptr) return def;
    const char* t = yyjson_get_str(v);
    int i = 0;
    for (const char* w : words) {
        if (t != nullptr && std::string(t) == w) return i;
        ++i;
    }
    std::string list;
    for (const char* w : words) list += (list.empty() ? "" : ", ") + std::string(w);
    *error = std::string("settings.") + key + ": one of " + list;
    return -1;
}

// A number within [lo, hi] (null allowed where null_ok: then *out keeps its value).
bool read_num(yyjson_val* s, const char* key, double lo, double hi, bool whole, bool null_ok, double* out,
              std::string* error, const char* what) {
    yyjson_val* v = yyjson_obj_get(s, key);
    if (v == nullptr || (null_ok && yyjson_is_null(v))) return true;
    const double x = yyjson_is_num(v) ? yyjson_get_num(v) : kNaN;
    if (!std::isfinite(x) || x < lo || x > hi || (whole && x != std::floor(x))) {
        *error = std::string("settings.") + key + ": " + what;
        return false;
    }
    *out = x;
    return true;
}

bool parse_settings(yyjson_val* s, PzSettings* ps, std::string* error) {
    if (s == nullptr || yyjson_is_null(s)) return true;
    if (!yyjson_is_obj(s)) {
        *error = "settings: an object";
        return false;
    }
    const int mode = read_word(s, "mode", {"max", "fixed"}, 0, error);
    const int test = read_word(s, "test", {"chi2", "hp"}, PZ_TEST_CHI2, error);
    const int weights = read_word(s, "weights", {"snr", "uniform", "relative"}, PZ_WEIGHTS_SNR, error);
    // A settings object without delay_mode gets "fitted", PzSettings' default (pz_fit.h) and the one interfaces.md,
    // Section 13.8, documents, as a request with no settings object at all does (parse_settings returns before this
    // line). The default passed here was PZ_DELAY_NONE, so that such an object got no fitted delay.
    const int delay_mode = read_word(s, "delay_mode", {"none", "entered", "fitted"}, PZ_DELAY_FITTED, error);
    if (mode < 0 || test < 0 || weights < 0 || delay_mode < 0) return false;
    ps->max_order = mode == 0;
    ps->test = test;
    ps->weights = weights;
    ps->delay_mode = delay_mode;
    double poles = ps->poles, zeros = ps->zeros, f_lo = ps->f_lo, f_hi = ps->f_hi;
    // The accepted ranges are those interfaces.md, Section 13.8, documents for the request: the orders from 0 to
    // kPzMaxOrder (pz_fit.h), k from 0 to 1000, S0 from 0.001 to 1000, the floor from 0 to 1 (a relative noise of
    // 100 %), the delay within +-kMaxDelay and the region's ends from 0 to 1e9 Hz. Apart from the orders, these limits
    // are design choices that only refuse nonsensical values; the defaults are PzSettings' (pz_fit.h, with their
    // sources).
    if (!read_num(s, "poles", 0, kPzMaxOrder, true, false, &poles, error, "a whole number from 0 to 20") ||
        !read_num(s, "zeros", 0, kPzMaxOrder, true, false, &zeros, error, "a whole number from 0 to 20") ||
        !read_num(s, "k", 0.0, 1e3, false, false, &ps->k, error, "a number from 0 to 1000") ||
        !read_num(s, "s0", 1e-3, 1e3, false, false, &ps->s0, error, "a number from 0.001 to 1000") ||
        !read_num(s, "floor", 0.0, 1.0, false, false, &ps->floor, error, "a number from 0 to 1") ||
        !read_num(s, "delay", -kMaxDelay, kMaxDelay, false, false, &ps->delay, error, "seconds, from -10 to 10") ||
        !read_num(s, "f_lo", 0.0, 1e9, false, true, &f_lo, error, "Hz from 0, or null") ||
        !read_num(s, "f_hi", 0.0, 1e9, false, true, &f_hi, error, "Hz from 0, or null"))
        return false;
    ps->poles = static_cast<int>(poles);
    ps->zeros = static_cast<int>(zeros);
    ps->f_lo = f_lo;
    ps->f_hi = f_hi;
    if (!(ps->f_lo < ps->f_hi)) {
        *error = "settings: f_lo below f_hi";
        return false;
    }
    yyjson_val* c = yyjson_obj_get(s, "cancel");
    if (c != nullptr && !yyjson_is_bool(c)) {
        *error = "settings.cancel: true or false";
        return false;
    }
    ps->cancel = c != nullptr && yyjson_get_bool(c);
    yyjson_val* st = yyjson_obj_get(s, "stable");
    if (st != nullptr && !yyjson_is_bool(st)) {
        *error = "settings.stable: true or false";
        return false;
    }
    if (st != nullptr) ps->stable = yyjson_get_bool(st);  // absent: the default, true
    return read_roots(yyjson_obj_get(s, "fixed_poles"), "settings.fixed_poles", &ps->fixed_poles, error) &&
           read_roots(yyjson_obj_get(s, "fixed_zeros"), "settings.fixed_zeros", &ps->fixed_zeros, error);
}

// ---- writing the reply -----------------------------------------------------------------------------------------------

void set_id(yyjson_mut_doc* d, yyjson_mut_val* o, const FraFitRequest& rq) {
    if (rq.id_is_str)
        jset_str(d, o, "id", rq.id_str);
    else
        jset_num(d, o, "id", rq.id_num);
}

yyjson_mut_val* number_list(yyjson_mut_doc* d, const std::vector<double>& v) {
    yyjson_mut_val* a = yyjson_mut_arr(d);
    for (double x : v) yyjson_mut_arr_append(a, std::isfinite(x) ? yyjson_mut_real(d, x) : yyjson_mut_null(d));
    return a;
}

// Roots as the tables give them (pz_compact): [real, imaginary] for each real root and the upper member of each pair.
yyjson_mut_val* root_list(yyjson_mut_doc* d, const std::vector<cplx>& compact) {
    yyjson_mut_val* a = yyjson_mut_arr(d);
    for (const cplx& r : compact) {
        yyjson_mut_val* e = yyjson_mut_arr(d);
        yyjson_mut_arr_append(e, yyjson_mut_real(d, r.real()));
        yyjson_mut_arr_append(e, yyjson_mut_real(d, r.imag()));
        yyjson_mut_arr_append(a, e);
    }
    return a;
}

yyjson_mut_val* settings_json(yyjson_mut_doc* d, const PzSettings& s) {
    static const char* const kTests[] = {"chi2", "hp"};
    static const char* const kWeights[] = {"snr", "uniform", "relative"};
    static const char* const kDelays[] = {"none", "entered", "fitted"};
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "mode", s.max_order ? "max" : "fixed");
    jset_int(d, o, "poles", s.poles);
    jset_int(d, o, "zeros", s.zeros);
    jset_str(d, o, "test", kTests[s.test == PZ_TEST_HP ? 1 : 0]);
    jset_num(d, o, "k", s.k);
    jset_num(d, o, "s0", s.s0);
    jset_str(d, o, "weights", kWeights[s.weights >= 0 && s.weights <= 2 ? s.weights : 0]);
    jset_num(d, o, "floor", s.floor);
    jset_str(d, o, "delay_mode", kDelays[s.delay_mode >= 0 && s.delay_mode <= 2 ? s.delay_mode : 0]);
    jset_num(d, o, "delay", s.delay);
    jset_num_or_null(d, o, "f_lo", s.f_lo > 0.0 ? s.f_lo : kNaN);
    jset_num_or_null(d, o, "f_hi", s.f_hi);
    jset_bool(d, o, "cancel", s.cancel);
    jset_bool(d, o, "stable", s.stable);
    jset_val(d, o, "fixed_poles", root_list(d, s.fixed_poles));
    jset_val(d, o, "fixed_zeros", root_list(d, s.fixed_zeros));
    return o;
}

void send(int page, const std::string& text) { send_page(page, text, false); }

}  // namespace

// ---- the interface -------------------------------------------------------------------------------------------------------

bool fra_fit_parse(yyjson_val* root, FraFitRequest* out, std::string* error) {
    yyjson_val* id = yyjson_obj_get(root, "id");
    if (yyjson_is_str(id)) {
        out->id_is_str = true;
        out->id_str = yyjson_get_str(id);
    } else if (yyjson_is_num(id) && std::isfinite(yyjson_get_num(id))) {
        out->id_num = yyjson_get_num(id);
    }
    std::vector<double> re, im;
    if (!read_numbers(yyjson_obj_get(root, "f"), "f", &out->f, error) ||
        !read_numbers(yyjson_obj_get(root, "re"), "re", &re, error) ||
        !read_numbers(yyjson_obj_get(root, "im"), "im", &im, error))
        return false;
    if (re.size() != out->f.size() || im.size() != out->f.size()) {
        *error = "f, re and im: lists of one length";
        return false;
    }
    out->h.resize(out->f.size());
    for (size_t i = 0; i < out->f.size(); ++i) out->h[i] = cplx(re[i], im[i]);
    yyjson_val* snr = yyjson_obj_get(root, "snr_db");
    if (snr != nullptr && !yyjson_is_null(snr)) {
        if (!read_numbers(snr, "snr_db", &out->snr_db, error)) return false;
        if (out->snr_db.size() != out->f.size()) {
            *error = "snr_db: a list as long as f, or null";
            return false;
        }
    }
    if (!parse_settings(yyjson_obj_get(root, "settings"), &out->settings, error)) return false;
    // the page's Refine: the table's free roots to start from (and its delay, for a fitted one)
    yyjson_val* start = yyjson_obj_get(root, "start");
    if (start == nullptr || yyjson_is_null(start)) return true;
    if (!yyjson_is_obj(start)) {
        *error = "start: an object {poles, zeros, delay}";
        return false;
    }
    PzSettings& s = out->settings;
    if (!read_roots(yyjson_obj_get(start, "poles"), "start.poles", &s.start_poles, error) ||
        !read_roots(yyjson_obj_get(start, "zeros"), "start.zeros", &s.start_zeros, error))
        return false;
    yyjson_val* dl = yyjson_obj_get(start, "delay");
    if (dl != nullptr && !yyjson_is_null(dl)) {
        const double v = yyjson_is_num(dl) ? yyjson_get_num(dl) : kNaN;
        if (!std::isfinite(v) || std::fabs(v) > kMaxDelay) {
            *error = "start.delay: seconds, from -10 to 10";
            return false;
        }
        s.start_delay = v;
    }
    s.refine_only = true;
    return true;
}

std::string fra_fit_error_json(const FraFitRequest& rq, const std::string& error) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", "fra_fit");
    set_id(d, o, rq);
    jset_bool(d, o, "ok", false);
    jset_str(d, o, "error", error);
    const std::string text = json_text(d, o);
    yyjson_mut_doc_free(d);
    return text;
}

std::string fra_fit_reply_json(const FraFitRequest& rq, const PzResult& r) {
    if (!r.ok) return fra_fit_error_json(rq, r.error);
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", "fra_fit");
    set_id(d, o, rq);
    jset_bool(d, o, "ok", true);
    jset_str(d, o, "why", r.why);
    jset_num(d, o, "gain", r.gain);
    jset_num(d, o, "delay", r.delay);
    for (int side = 0; side < 2; ++side) {
        const std::vector<cplx>& full = side == 0 ? r.poles : r.zeros;
        const std::vector<bool>& flags = side == 0 ? r.pole_fixed : r.zero_fixed;
        std::vector<cplx> compact;
        yyjson_mut_val* fixed = yyjson_mut_arr(d);
        for (size_t i = 0; i < full.size(); ++i) {
            if (full[i].imag() < 0.0) continue;
            compact.push_back(full[i]);
            yyjson_mut_arr_append(fixed, yyjson_mut_bool(d, flags[i]));
        }
        jset_val(d, o, side == 0 ? "poles" : "zeros", root_list(d, compact));
        jset_val(d, o, side == 0 ? "pole_fixed" : "zero_fixed", fixed);
    }
    yyjson_mut_val* steps = yyjson_mut_arr(d);
    for (const PzStep& st : r.steps) {
        yyjson_mut_val* e = yyjson_mut_arr(d);
        yyjson_mut_arr_append(e, yyjson_mut_int(d, st.poles));
        yyjson_mut_arr_append(e, yyjson_mut_int(d, st.zeros));
        yyjson_mut_arr_append(e, std::isfinite(st.score) ? yyjson_mut_real(d, st.score) : yyjson_mut_null(d));
        yyjson_mut_arr_append(steps, e);
    }
    jset_val(d, o, "steps", steps);
    jset_int(d, o, "cancelled", r.cancelled);
    jset_int(d, o, "free_poles", r.free_poles);
    jset_int(d, o, "free_zeros", r.free_zeros);
    jset_bool(d, o, "has_noise", r.has_noise);
    jset_num_or_null(d, o, "chi2_nu", r.chi2_nu);
    jset_num_or_null(d, o, "score", r.score);
    jset_num_or_null(d, o, "es_db", r.es_db);
    jset_num_or_null(d, o, "ns_db", r.ns_db);
    jset_int(d, o, "points", r.points);
    jset_num(d, o, "f_lo", r.f_lo);
    jset_num(d, o, "f_hi", r.f_hi);
    const std::vector<cplx> h = pz_synth(rq.f, r.gain, r.delay, r.zeros, r.poles);
    std::vector<double> re(h.size()), im(h.size());
    for (size_t i = 0; i < h.size(); ++i) {
        re[i] = h[i].real();
        im[i] = h[i].imag();
    }
    yyjson_mut_val* synth = yyjson_mut_obj(d);
    jset_val(d, synth, "re", number_list(d, re));
    jset_val(d, synth, "im", number_list(d, im));
    jset_val(d, o, "synth", synth);
    jset_val(d, o, "settings", settings_json(d, rq.settings));
    const std::string text = json_text(d, o);
    yyjson_mut_doc_free(d);
    return text;
}

void fra_fit_message(const Msg* m) {
    auto rq = std::make_shared<FraFitRequest>();
    std::string error;
    if (!fra_fit_parse(m->root, rq.get(), &error)) {
        send(m->page, fra_fit_error_json(*rq, error));
        return;
    }
    auto job = std::make_shared<FitJob>();
    job->page = m->page;
    auto it = g_jobs.find(m->page);
    if (it != g_jobs.end()) it->second->cancel = true;  // a newer request takes the older one's place
    g_jobs[m->page] = job;
    gw_spawn([rq, job]() {
        // the task holds the lock (gw_spawn); the fit runs without it, taking it to report each step
        // The fit reads only its own copies (rq, job), so it needs no lock while it computes; the lock is taken for
        // each progress message and to read job->cancel, which fra_fit_message and fra_fit_cancel set with the lock
        // held, so the flag is always read and written under the same lock.
        gw_unlock();
        auto on_step = [&](const PzStep& st) {
            gw_lock();
            const bool go = !job->cancel && !G->quit;
            if (go) {
                yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
                yyjson_mut_val* o = yyjson_mut_obj(d);
                jset_str(d, o, "type", "fra_fit_progress");
                set_id(d, o, *rq);
                jset_int(d, o, "poles", st.poles);
                jset_int(d, o, "zeros", st.zeros);
                jset_num_or_null(d, o, "score", st.score);
                send(job->page, json_text(d, o));
                yyjson_mut_doc_free(d);
            }
            gw_unlock();
            return go;
        };
        const PzResult r = pz_fit(rq->f, rq->h, rq->snr_db, rq->settings, on_step);
        const std::string text = fra_fit_reply_json(*rq, r);
        gw_lock();
        auto found = g_jobs.find(job->page);
        if (found != g_jobs.end() && found->second == job) g_jobs.erase(found);
        send(job->page, text);
    });
}

void fra_fit_cancel(const Msg* m) {
    auto it = g_jobs.find(m->page);
    if (it != g_jobs.end()) it->second->cancel = true;
}

bool fra_fit_going(int page) { return g_jobs.count(page) > 0; }
