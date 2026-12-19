// Checks of the Generator page's preview (preview.cpp) against the Python code it ports (reference values from
// notes/framework/scripts_archive/gateway_port/reference_tools/preview_reference.py in gateway/checks/data/preview_*.json):
//
// - the output monitor (scm_client/monitor.py) and the gateway's sending of it (gateway.py, _send_preview, _out_readout
//   and the preview field of _state_message): a synthetic output ring in shared memory, filled block by block with the
//   frames the reference computes from the same formula, read by the monitor through the part's own functions
//   (preview_open, preview_tick, gw_handle for the preview messages, preview_check); after each step the binary
//   messages of kinds 5 and 6 (header and values), the out_readout message and the state message's preview field;
// - the handling of the preview message (gateway.py, _preview_message): the settings after each of a list of messages
//   with values out of range or of the wrong type. The state's preview records in both reference files also carry the
//   phase trigger's fields with the values these steps give them (gen_ref "tone", gen_number 0, gen_phase_deg 0,
//   trigger_used "free" or "level", an empty trigger_note, a null next_trace_s), added after the Python implementation;
// - the phase trigger (interfaces.md, Section 8.10), which the Python code did not have, so that these checks compute
//   their own references from the contract's formula: the trace's first frame and x0 from a stand-in's phase
//   references (phases of 0, 90 and 237.5 degrees, periods of a non-integer number of frames), the requests for the
//   reference (on a new choice, once a second, after a tone command), the fallback to the level trigger with its note
//   when code 77 is refused or not answered, the slow tones' held trace and next_trace_s and its release (a change of
//   the phase, the step or the span), and the validation of the phase trigger's settings;
// - the modulators as the phase trigger's references (framework_plan.md, Section 100.12; interfaces.md, Section 42.2):
//   code 77 asked with iargs {3, row, part}, the trace on a modulator's reference, the fallback's note, the settings'
//   ranges (gen_ref "mod", gen_number 0 to 11, gen_part 0 or 1);
// - the spans above a second (up to 10 s): the history that grows with the span, the forward-written history against
//   the frames written (pieces of every size, its moves to the start, a break, a reserve), a 10 s trace from the newest
//   frames, and the traces of a long span made at most every hundredth of the span.
//
// Each check prints ok or FAIL, its name, the value, the reference, the error and the tolerance; a comparison of a JSON
// object prints one line with the count of values that agree and the largest error, and a line for each value that does
// not. At the end the count of failures; the exit code is 1 if any check failed.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <memory>
#include <string>
#include <thread>
#include <vector>

#include "gw.h"
#include "modules.h"
#include "preview.h"

#ifndef GATEWAY_SOURCE_DIR
#define GATEWAY_SOURCE_DIR "."
#endif

#ifdef _WIN32
#include <process.h>
#define getpid_ _getpid
#else
#include <unistd.h>
#define getpid_ getpid
#endif

static const double kNaN = std::numeric_limits<double>::quiet_NaN();
static const double kPi = 3.141592653589793;
static int g_checks = 0, g_failed = 0;

// ---- reporting ----------------------------------------------------------------------------------------------------------

static void report(bool ok, const std::string& name, const std::string& value, const std::string& ref, double err,
                   double tol) {
    ++g_checks;
    if (!ok) ++g_failed;
    std::printf("%-4s %s  value=%s  ref=%s  err=%.3g  tol=%.3g\n", ok ? "ok" : "FAIL", name.c_str(), value.c_str(),
                ref.c_str(), err, tol);
}

// A line under a failed summary check: printed, not counted.
static void detail(const std::string& name, const std::string& value, const std::string& ref, double err, double tol) {
    std::printf("FAIL   %s  value=%s  ref=%s  err=%.3g  tol=%.3g\n", name.c_str(), value.c_str(), ref.c_str(), err, tol);
}

static std::string num_text(double v) {
    if (std::isnan(v)) return "None";
    char b[40];
    std::snprintf(b, sizeof(b), "%.17g", v);
    return b;
}

static void check_num(const std::string& name, double v, double r, double tol) {
    const double err = std::fabs(v - r);
    report(err <= tol, name, num_text(v), num_text(r), err, tol);
}

static void check_int(const std::string& name, int64_t v, int64_t r) {
    report(v == r, name, std::to_string(v), std::to_string(r), static_cast<double>(v > r ? v - r : r - v), 0.0);
}

// Arrays: the largest absolute error against tol.
static void check_arr(const std::string& name, const std::vector<double>& v, const std::vector<double>& r, double tol) {
    if (v.size() != r.size()) {
        report(false, name + " (length)", std::to_string(v.size()), std::to_string(r.size()), 1.0, 0.0);
        return;
    }
    double err = 0.0;
    size_t at = 0;
    for (size_t i = 0; i < r.size(); ++i) {
        const double e = std::fabs(v[i] - r[i]);
        if (!(e <= err)) {  // also a NaN
            err = std::isnan(e) ? std::numeric_limits<double>::infinity() : e;
            at = i;
        }
    }
    char vv[80], rr[80];
    std::snprintf(vv, sizeof(vv), "%zu values, [%zu]=%.10g", v.size(), at, v.empty() ? 0.0 : v[at]);
    std::snprintf(rr, sizeof(rr), "[%zu]=%.10g", at, r.empty() ? 0.0 : r[at]);
    report(err <= tol, name, vv, rr, err, tol);
}

// ---- reading the reference ----------------------------------------------------------------------------------------------

static yyjson_doc* read_ref(const char* file) {
    std::string path = std::string(GATEWAY_SOURCE_DIR) + "/checks/data/" + file;
    yyjson_read_err err;
    yyjson_doc* d = yyjson_read_file(path.c_str(), 0, nullptr, &err);
    if (d == nullptr) report(false, std::string("reference ") + file + " read", "no", "yes", 1, 0);
    return d;
}

static yyjson_val* J(yyjson_val* o, const char* k) { return o ? yyjson_obj_get(o, k) : nullptr; }
static double D(yyjson_val* o, const char* k) {
    yyjson_val* v = J(o, k);
    return v && yyjson_is_num(v) ? yyjson_get_num(v) : kNaN;
}
static int64_t I(yyjson_val* o, const char* k) {
    yyjson_val* v = J(o, k);
    if (v == nullptr) return 0;
    if (yyjson_is_int(v)) return yyjson_get_sint(v);
    if (yyjson_is_bool(v)) return yyjson_get_bool(v) ? 1 : 0;
    return static_cast<int64_t>(yyjson_get_num(v));
}
static std::string Str(yyjson_val* o, const char* k) {
    yyjson_val* v = J(o, k);
    return v && yyjson_is_str(v) ? yyjson_get_str(v) : "";
}
static double num_of(yyjson_val* v) { return v && yyjson_is_num(v) ? yyjson_get_num(v) : kNaN; }

static std::vector<unsigned char> b64(const char* s) {
    static int t[256];
    static bool init = false;
    if (!init) {
        // the standard alphabet with N, S, U, n, s and u replaced by ! # $ % & * (preview_reference.py)
        const char* a = "ABCDEFGHIJKLM!OPQR#T$VWXYZabcdefghijklm%opqr&t*vwxyz0123456789+/";
        for (int i = 0; i < 256; ++i) t[i] = -1;
        for (int i = 0; i < 64; ++i) t[static_cast<unsigned char>(a[i])] = i;
        init = true;
    }
    std::vector<unsigned char> out;
    int acc = 0, bits = 0;
    for (const char* p = s; *p; ++p) {
        const int v = t[static_cast<unsigned char>(*p)];
        if (v < 0) continue;
        acc = (acc << 6) | v;
        bits += 6;
        if (bits >= 8) {
            bits -= 8;
            out.push_back(static_cast<unsigned char>((acc >> bits) & 0xFF));
        }
    }
    return out;
}

// An array stored as {"f32": base64}, as doubles.
static std::vector<double> arr(yyjson_val* v) {
    std::vector<double> out;
    yyjson_val* a = J(v, "f32");
    if (a == nullptr) return out;
    std::vector<unsigned char> b = b64(yyjson_get_str(a));
    out.resize(b.size() / 4);
    for (size_t i = 0; i < out.size(); ++i) {
        float f;
        std::memcpy(&f, b.data() + 4 * i, 4);
        out[i] = f;
    }
    return out;
}

// ---- comparing JSON values ----------------------------------------------------------------------------------------------

struct Cmp {
    int leaves, bad;
    double maxerr, tol_at_max;
};

static std::string val_text(yyjson_val* v) {
    if (v == nullptr) return "(absent)";
    char* s = yyjson_val_write(v, 0, nullptr);
    std::string t = s ? s : "?";
    std::free(s);
    if (t.size() > 120) t = t.substr(0, 117) + "...";
    return t;
}

// a: the value made here, b: the reference. Numbers agree within atol + rtol |b|; with `types`, an integer and a real
// number do not agree (Python writes 1 and 1.0 apart).
static void cmp_json(const std::string& path, yyjson_val* a, yyjson_val* b, double atol, double rtol, bool types, Cmp* c) {
    auto bad = [&](const std::string& why, double err) {
        ++c->leaves;
        ++c->bad;
        detail(path + why, val_text(a), val_text(b), err, atol + rtol * std::fabs(num_of(b)));
    };
    if (b == nullptr || yyjson_is_null(b)) {
        if (a != nullptr && yyjson_is_null(a)) {
            ++c->leaves;
            return;
        }
        bad("", 1.0);
        return;
    }
    if (yyjson_is_num(b)) {
        if (a == nullptr || !yyjson_is_num(a)) {
            bad("", 1.0);
            return;
        }
        const double e = std::fabs(yyjson_get_num(a) - yyjson_get_num(b));
        if (!(e <= atol + rtol * std::fabs(yyjson_get_num(b)))) {
            bad("", e);
            return;
        }
        if (types && yyjson_is_int(a) != yyjson_is_int(b)) {
            bad(" (integer or real)", 0.0);
            return;
        }
        ++c->leaves;
        if (e >= c->maxerr) {
            c->maxerr = e;
            c->tol_at_max = atol + rtol * std::fabs(yyjson_get_num(b));
        }
        return;
    }
    if (yyjson_is_bool(b) || yyjson_is_str(b)) {
        if (a == nullptr || !yyjson_equals(a, b)) {
            bad("", 1.0);
            return;
        }
        ++c->leaves;
        return;
    }
    if (yyjson_is_arr(b)) {
        if (a == nullptr || !yyjson_is_arr(a) || yyjson_arr_size(a) != yyjson_arr_size(b)) {
            bad(" (array)", 1.0);
            return;
        }
        for (size_t i = 0; i < yyjson_arr_size(b); ++i)
            cmp_json(path + "[" + std::to_string(i) + "]", yyjson_arr_get(a, i), yyjson_arr_get(b, i), atol, rtol, types, c);
        return;
    }
    if (yyjson_is_obj(b)) {
        if (a == nullptr || !yyjson_is_obj(a)) {
            bad(" (object)", 1.0);
            return;
        }
        yyjson_val* k;
        yyjson_obj_iter it = yyjson_obj_iter_with(b);
        while ((k = yyjson_obj_iter_next(&it)) != nullptr)
            cmp_json(path + "." + yyjson_get_str(k), yyjson_obj_get(a, yyjson_get_str(k)), yyjson_obj_iter_get_val(k),
                     atol, rtol, types, c);
        it = yyjson_obj_iter_with(a);
        while ((k = yyjson_obj_iter_next(&it)) != nullptr)
            if (yyjson_obj_get(b, yyjson_get_str(k)) == nullptr) {
                ++c->leaves;
                ++c->bad;
                detail(path + "." + yyjson_get_str(k) + " (not in the reference)",
                       val_text(yyjson_obj_iter_get_val(k)), "(absent)", 1.0, 0.0);
            }
    }
}

static void check_json(const std::string& name, yyjson_val* a, yyjson_val* b, double atol, double rtol, bool types) {
    Cmp c{0, 0, 0.0, atol};
    cmp_json(name, a, b, atol, rtol, types, &c);
    report(c.bad == 0, name, std::to_string(c.leaves - c.bad) + " values agree", std::to_string(c.leaves) + " values",
           c.maxerr, c.tol_at_max);
}

// A JSON text made here, compared with the reference.
static void check_json_text(const std::string& name, const std::string& text, yyjson_val* b, double atol, double rtol,
                            bool types) {
    yyjson_doc* ad = yyjson_read(text.data(), text.size(), 0);
    check_json(name, ad ? yyjson_doc_get_root(ad) : nullptr, b, atol, rtol, types);
    if (ad) yyjson_doc_free(ad);
}

// The output readout against the reference: every value within 1e-9, except each channel's freq_hz, which the gateway
// measures from the crossings with the spectrum's peak as the hint, as the main page's readout does, where the
// reference took it from a zero-padded FFT: two estimators of one frequency, compared within 1e-4 relative
// (performance_review.md). The rest is then compared with the reference's frequencies in place.
static void check_out_readout(const std::string& name, const std::string& text, yyjson_val* ref) {
    yyjson_doc* ad = yyjson_read(text.data(), text.size(), 0);
    yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* a = ad ? yyjson_val_mut_copy(md, yyjson_doc_get_root(ad)) : nullptr;
    yyjson_val* rc = J(ref, "channels");
    yyjson_mut_val* ac = a ? yyjson_mut_obj_get(a, "channels") : nullptr;
    if (ac != nullptr && rc != nullptr && yyjson_mut_arr_size(ac) == yyjson_arr_size(rc)) {
        for (size_t c = 0; c < yyjson_arr_size(rc); ++c) {
            yyjson_mut_val* av = yyjson_mut_obj_get(yyjson_mut_arr_get(ac, c), "freq_hz");
            yyjson_val* rv = J(yyjson_arr_get(rc, c), "freq_hz");
            if (av != nullptr && rv != nullptr && yyjson_mut_is_num(av) && yyjson_is_num(rv)) {
                const double y = yyjson_get_num(rv);
                check_num(name + ".channels[" + std::to_string(c) + "].freq_hz, from the crossings with a hint",
                          yyjson_mut_get_num(av), y, 1e-4 * std::fabs(y));
                yyjson_mut_set_real(av, y);
            }
        }
    }
    yyjson_doc* back = a != nullptr ? yyjson_mut_val_imut_copy(a, nullptr) : nullptr;
    check_json(name, back != nullptr ? yyjson_doc_get_root(back) : nullptr, ref, 1e-9, 1e-9, false);
    if (back != nullptr) yyjson_doc_free(back);
    yyjson_mut_doc_free(md);
    if (ad != nullptr) yyjson_doc_free(ad);
}

// The state message's preview field against the reference (written by the earlier Python implementation, with the
// phase trigger's fields added since: gen_ref, gen_number, gen_phase_deg, trigger_used, trigger_note, next_trace_s).
static void check_preview_field(const std::string& name, yyjson_val* ref) {
    const std::string st = gw_state_message();
    yyjson_doc* sd = yyjson_read(st.data(), st.size(), 0);
    yyjson_val* p = sd ? J(yyjson_doc_get_root(sd), "preview") : nullptr;
    check_json(name, p, ref, 1e-12, 1e-12, true);
    if (sd) yyjson_doc_free(sd);
}

// A page message from a JSON value of the reference, handled as if a page sent it.
static void handle_message(const std::string& name, yyjson_val* msg) {
    char* text = yyjson_val_write(msg, 0, nullptr);
    Msg m;
    const bool ok = text != nullptr && msg_parse(text, std::strlen(text), &m);
    std::free(text);
    if (!ok) {
        report(false, name + ": message parsed", "no", "yes", 1, 0);
        return;
    }
    m.page = 0;
    const std::string kind = mstr(&m, "type", "");
    gw_handle(kind.c_str(), &m);
    msg_free(&m);
}

// ---- the synthetic output ring (preview_reference.py: noise, synth, FakeRing) --------------------------------------------

struct Chan {
    double a, f, phi, b, dc;
};

struct Case {
    uint32_t rate, channels;
    uint64_t capacity, largest, block_capacity, block;
    int64_t noise;
    uint64_t seed;
    std::vector<Chan> signal;
};

static int64_t noise(uint64_t k, uint32_t channel, uint64_t seed, int64_t amp) {
    if (amp <= 0) return 0;
    uint64_t h = k * 6364136223846793005ull + ((channel + 1ull) * 1442695040888963407ull + seed);
    h ^= h >> 29;
    h *= 0xBF58476D1CE4E5B9ull;
    h ^= h >> 32;
    return static_cast<int64_t>(h % static_cast<uint64_t>(2 * amp + 1)) - amp;
}

// Frames first .. first + n - 1 (frames x channels): per channel a sin(2 pi f i / rate + phi) + b sin(2 pi 3 f i / rate)
// + dc quantised to 16 bits (half to even, as numpy.round), plus the noise, clipped, over 32768; the operations in the
// reference's order, so that the doubles agree.
static void synth(const Case& c, uint64_t first, uint64_t n, std::vector<float>* out) {
    out->assign(static_cast<size_t>(n * c.channels), 0.0f);
    const double rate = static_cast<double>(c.rate);
    for (uint64_t j = 0; j < n; ++j) {
        const double i = static_cast<double>(first + j);
        for (uint32_t ch = 0; ch < c.channels; ++ch) {
            const Chan& s = c.signal[ch];
            const double v = s.a * std::sin(2.0 * kPi * s.f * i / rate + s.phi) + s.b * std::sin(2.0 * kPi * 3.0 * s.f * i / rate) + s.dc;
            double q = std::nearbyint(v * 32767.0) + static_cast<double>(noise(first + j, ch, c.seed, c.noise));
            q = std::fmin(std::fmax(q, -32768.0), 32767.0);
            (*out)[static_cast<size_t>(j * c.channels + ch)] = static_cast<float>(q / 32768.0);
        }
    }
}

struct ShmRing {
    SharedMapping m;
    StreamViews v;
    bool ok;
};

static void record(ShmRing* r, uint64_t frames, uint32_t flags) {
    BlockRecord b;
    std::memset(&b, 0, sizeof(b));
    b.first_index = ring_write_count(&r->v.ring);
    b.frames = static_cast<uint32_t>(frames);
    b.flags = flags;
    blocks_append(&r->v.blocks, &b);
}

// n frames of the signal in blocks, a block record each; the first block of all starts the session.
static void ring_put(ShmRing* r, const Case& c, uint64_t n) {
    std::vector<float> f;
    while (n > 0) {
        const uint64_t m = n < c.block ? n : c.block;
        const uint64_t w = ring_write_count(&r->v.ring);
        record(r, m, w == 0 ? static_cast<uint32_t>(BLK_SESSION_START) : 0u);
        synth(c, w, m, &f);
        ring_write(&r->v.ring, f.data(), m);
        n -= m;
    }
}

static void ring_gap(ShmRing* r, uint64_t n) {
    record(r, n, BLK_GAP);
    ring_write_zeros(&r->v.ring, n);
}

static Case case_of(yyjson_val* c) {
    Case k;
    k.rate = static_cast<uint32_t>(I(c, "rate"));
    k.channels = static_cast<uint32_t>(I(c, "channels"));
    k.capacity = static_cast<uint64_t>(I(c, "capacity"));
    k.largest = static_cast<uint64_t>(I(c, "largest"));
    k.block_capacity = static_cast<uint64_t>(I(c, "block_capacity"));
    k.block = static_cast<uint64_t>(I(c, "block"));
    k.noise = I(c, "noise");
    k.seed = static_cast<uint64_t>(I(c, "seed"));
    yyjson_val* s = J(c, "signal");
    for (size_t i = 0; i < yyjson_arr_size(s); ++i) {
        yyjson_val* e = yyjson_arr_get(s, i);
        k.signal.push_back(Chan{D(e, "a"), D(e, "f"), D(e, "phi"), D(e, "b"), D(e, "dc")});
    }
    return k;
}

// ---- the monitor ----------------------------------------------------------------------------------------------------------

// A binary message of the preview against the reference's header and values (null: nothing sent).
static void check_frame(const std::string& name, const std::string* data, yyjson_val* ref, double tol) {
    const bool sent = data != nullptr, ref_sent = ref != nullptr && !yyjson_is_null(ref);
    report(sent == ref_sent, name + ": sent", sent ? "yes" : "no", ref_sent ? "yes" : "no", sent == ref_sent ? 0 : 1, 0);
    if (!sent || !ref_sent) return;
    if (data->size() < 32) {
        report(false, name + ": header", std::to_string(data->size()) + " bytes", "32 bytes or more", 1, 0);
        return;
    }
    uint32_t h[4];
    double x0, dx;
    std::memcpy(h, data->data(), 16);
    std::memcpy(&x0, data->data() + 16, 8);
    std::memcpy(&dx, data->data() + 24, 8);
    const bool head = h[0] == I(ref, "kind") && h[1] == I(ref, "channels") && h[2] == I(ref, "points") &&
                      h[3] == I(ref, "flags");
    char v[96], r[96];
    std::snprintf(v, sizeof(v), "kind %u, %u x %u, flags %u", h[0], h[1], h[2], h[3]);
    std::snprintf(r, sizeof(r), "kind %lld, %lld x %lld, flags %lld", static_cast<long long>(I(ref, "kind")),
                  static_cast<long long>(I(ref, "channels")), static_cast<long long>(I(ref, "points")),
                  static_cast<long long>(I(ref, "flags")));
    report(head, name + ": kind, channels, points, flags", v, r, head ? 0 : 1, 0);
    check_num(name + ": x0", x0, D(ref, "x0"), 1e-12);
    check_num(name + ": dx", dx, D(ref, "dx"), 1e-12);
    std::vector<double> vals((data->size() - 32) / 4);
    for (size_t i = 0; i < vals.size(); ++i) {
        float f;
        std::memcpy(&f, data->data() + 32 + 4 * i, 4);
        vals[i] = f;
    }
    check_arr(name + ": values", vals, arr(J(ref, "values")), tol);
}

static void check_monitor() {
    yyjson_doc* doc = read_ref("preview_monitor.json");
    if (doc == nullptr) return;
    yyjson_val* cases = J(yyjson_doc_get_root(doc), "cases");
    const std::string pid = std::to_string(getpid_());
    double t = 1000.0;
    for (size_t ci = 0; ci < yyjson_arr_size(cases); ++ci) {
        yyjson_val* cv = yyjson_arr_get(cases, ci);
        const Case c = case_of(cv);
        const std::string cname = "case \"" + Str(cv, "name") + "\"";
        preview_init();  // a fresh part, as a fresh Python gateway
        gw_forget_cached(V_OUT_SCOPE);
        gw_forget_cached(V_OUT_SPECTRUM);
        // the settings of the case, before the monitor opens
        yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* settings = jcopy_imm(md, J(cv, "settings"));
        jset_str(md, settings, "type", "preview");
        const std::string st = json_text(md, settings);
        yyjson_mut_doc_free(md);
        yyjson_doc* sdoc = yyjson_read(st.data(), st.size(), 0);
        handle_message(cname + " settings", yyjson_doc_get_root(sdoc));
        yyjson_doc_free(sdoc);

        // the output ring in shared memory, and the monitor on it (what preview_check does for a page that shows it)
        ShmRing ring;
        std::memset(&ring, 0, sizeof(ring));
        const std::string name = "scm-preview-check-" + pid + "-" + std::to_string(ci);
        char err[160] = "";
        const uint64_t bytes = stream_layout(c.capacity, c.channels, c.block_capacity).total_bytes;
        ring.ok = shm_create(&ring.m, name.c_str(), bytes, err, sizeof(err)) &&
                  stream_init(ring.m.base, bytes, 1, c.rate, c.channels, c.capacity, c.largest, c.block_capacity, &ring.v);
        report(ring.ok, cname + ": output ring in shared memory", ring.ok ? "made" : err, "made", ring.ok ? 0 : 1, 0);
        if (!ring.ok) continue;
        const bool opened = preview_open(name.c_str(), 1);
        report(opened, cname + ": monitor opened", opened ? "yes" : "no", "yes", opened ? 0 : 1, 0);
        if (!opened) {
            shm_close(&ring.m);
            continue;
        }
        check_preview_field(cname + " open: state field preview", J(cv, "open"));

        yyjson_val* steps = J(cv, "steps");
        yyjson_val* results = J(cv, "results");
        for (size_t k = 0; k < yyjson_arr_size(steps); ++k) {
            yyjson_val* s = yyjson_arr_get(steps, k);
            yyjson_val* r = yyjson_arr_get(results, k);
            const std::string sname = cname + " step " + std::to_string(k);
            if (J(s, "write") != nullptr) {
                ring_put(&ring, c, static_cast<uint64_t>(I(s, "write")));
            } else if (J(s, "gap") != nullptr) {
                ring_gap(&ring, static_cast<uint64_t>(I(s, "gap")));
            } else if (J(s, "message") != nullptr) {
                handle_message(sname, J(s, "message"));
                check_preview_field(sname + " (" + val_text(J(s, "message")) + "): state field preview", J(r, "preview"));
            } else if (J(s, "check") != nullptr) {
                preview_check();  // no engine state: the monitor closes
                check_int(sname + " (check without an output stream): monitor closed",
                          preview_monitor() == nullptr ? 1 : 0, 1);
                check_preview_field(sname + " (check): state field preview", J(r, "preview"));
                check_out_readout(sname + " (check): out_readout", preview_readout_text(), J(r, "readout"));
            } else if (J(s, "tick") != nullptr) {
                gw_forget_cached(V_OUT_SCOPE);
                gw_forget_cached(V_OUT_SPECTRUM);
                preview_tick(t);
                t += 0.05;
                check_frame(sname + " (tick): kind 5, the output's trace", gw_cached(V_OUT_SCOPE), J(r, "scope"), 0.0);
                check_frame(sname + " (tick): kind 6, the output's spectrum", gw_cached(V_OUT_SPECTRUM), J(r, "spectrum"), 2e-5);
                check_out_readout(sname + " (tick): out_readout", preview_readout_text(), J(r, "readout"));
                check_preview_field(sname + " (tick): state field preview", J(r, "preview"));
            }
        }
        preview_engine_lost();  // gateway.py, _disconnect: the monitor closes with the engine
        check_int(cname + ": monitor closed with the engine", preview_monitor() == nullptr ? 1 : 0, 1);
        shm_close(&ring.m);
    }
    yyjson_doc_free(doc);
}

// ---- the preview message --------------------------------------------------------------------------------------------------

static void check_messages() {
    yyjson_doc* doc = read_ref("preview_messages.json");
    if (doc == nullptr) return;
    yyjson_val* root = yyjson_doc_get_root(doc);
    preview_init();
    yyjson_val* closed = J(root, "closed");
    check_preview_field("fresh gateway: state field preview", J(closed, "preview"));
    check_json_text("fresh gateway: out_readout without a monitor", preview_readout_text(), J(closed, "readout"), 0.0,
                    0.0, true);
    yyjson_val* msgs = J(root, "messages");
    for (size_t i = 0; i < yyjson_arr_size(msgs); ++i) {
        yyjson_val* e = yyjson_arr_get(msgs, i);
        const std::string name = "message " + std::to_string(i) + " " + val_text(J(e, "message"));
        handle_message(name, J(e, "message"));
        check_preview_field(name + ": state field preview", J(e, "preview"));
    }
    yyjson_doc_free(doc);
}

// ---- the phase trigger (interfaces.md, Section 8.10) -----------------------------------------------------------------------
//
// These checks compute their own references from the contract's formula. A stand-in for the
// engine answers code 77 with a chosen reference, or refuses it, or does not answer; it also answers the tone commands
// and counts the code 77 requests.

static const double kTwo64 = 18446744073709551616.0;  // 2^64

struct StandIn {
    int mode;  // 0: answer code 77; 1: refuse it with code 3; 2: refuse it with code 2; 3: no answer
    uint64_t n0, phase0, step;
    int requests;  // code 77 requests
    int64_t kind, number, part;  // the last request's iargs (part -1: two iargs)
    int tone_sets;
};
static StandIn g_si = {0, 0, 0, 0, 0, -1, -1, -1, 0};

// The stand-in for the engine (gw_cmd calls it without the lock; the check reads its counts after taking the lock).
static void stand_in(uint32_t code, uint32_t, const std::vector<double>&, const std::vector<int64_t>& iargs, const char*,
                     CmdResult* out) {
    std::memset(out, 0, sizeof(*out));
    if (code == CMD_GEN_REFERENCE) {
        ++g_si.requests;
        g_si.kind = iargs.size() > 0 ? iargs[0] : -1;
        g_si.number = iargs.size() > 1 ? iargs[1] : -1;
        g_si.part = iargs.size() > 2 ? iargs[2] : -1;
        if (g_si.mode == 0) {  // as engine_main.cpp writes it: four doubles
            out->status = CS_DONE;
            out->results[0] = static_cast<double>(g_si.n0);
            out->results[1] = static_cast<double>(g_si.phase0 >> 32);
            out->results[2] = static_cast<double>(g_si.phase0 & 0xffffffffull);
            out->results[3] = static_cast<double>(g_si.step);
            std::snprintf(out->reply, sizeof(out->reply), "phase reference");
        } else if (g_si.mode == 1) {
            out->status = CS_FAILED;
            out->result_code = 3;
            std::snprintf(out->reply, sizeof(out->reply), "no phase: not playing");
        } else if (g_si.mode == 2) {
            out->status = CS_FAILED;
            out->result_code = 2;
            std::snprintf(out->reply, sizeof(out->reply), "no such tone");
        } else {
            out->status = -1;
            out->result_code = -1;
            std::snprintf(out->reply, sizeof(out->reply), "no answer from the engine");
        }
        return;
    }
    if (code == CMD_TONE_SET) ++g_si.tone_sets;
    out->status = CS_DONE;
    out->results[1] = 0.1;
    std::snprintf(out->reply, sizeof(out->reply), "done");
}

// The phase-reference requests run as tasks, which take the lock: it is released until they are done.
static void wait_preview_tasks() {
    gw_unlock();
    for (int k = 0; k < 5000; ++k) {
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
        if (preview_tasks() == 0) break;
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(2));
    gw_lock();
}

static void preview_text(const std::string& name, const std::string& text) {
    yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);
    if (d == nullptr) {
        report(false, name + ": message parsed", "no", "yes", 1, 0);
        return;
    }
    handle_message(name, yyjson_doc_get_root(d));
    yyjson_doc_free(d);
}

static std::string state_preview_str(const char* key) {
    const std::string st = gw_state_message();
    yyjson_doc* sd = yyjson_read(st.data(), st.size(), 0);
    std::string v = sd ? Str(J(yyjson_doc_get_root(sd), "preview"), key) : "(no state)";
    if (sd) yyjson_doc_free(sd);
    return v;
}

static double state_preview_num(const char* key) {
    const std::string st = gw_state_message();
    yyjson_doc* sd = yyjson_read(st.data(), st.size(), 0);
    double v = sd ? D(J(yyjson_doc_get_root(sd), "preview"), key) : kNaN;
    if (sd) yyjson_doc_free(sd);
    return v;
}

static void check_str(const std::string& name, const std::string& v, const std::string& r) {
    report(v == r, name, "\"" + v + "\"", "\"" + r + "\"", v == r ? 0 : 1, 0);
}

// The reference's trigger time from the contract's formula, found by stepping m rather than as the gateway does:
// t_m = n0 + ((phi - phi0) mod 2^64) / s + m 2^64 / s, the newest whose trace, from floor(t_m) + 1 - P for N frames,
// lies within the history [base, end).
static bool formula_trigger(uint64_t n0, uint64_t phi0, uint64_t s, uint64_t phi, int64_t base, int64_t end, int64_t N,
                            int64_t P, double* t, int64_t* s0) {
    const double per = kTwo64 / static_cast<double>(s);
    const double a = static_cast<double>(static_cast<uint64_t>(phi - phi0)) / static_cast<double>(s);
    const double top = static_cast<double>(end - N + P);
    long long m = static_cast<long long>(std::floor((top - static_cast<double>(n0) - a) / per)) + 2;
    for (int k = 0; k < 16; ++k, --m) {
        const double tm = static_cast<double>(n0) + a + static_cast<double>(m) * per;
        const int64_t st = static_cast<int64_t>(std::floor(tm)) + 1 - P;
        if (st >= base && st + N <= end) {
            *t = tm;
            *s0 = st;
            return true;
        }
    }
    return false;
}

// The trace's header: x0 from the newest kind-5 message.
static bool trace_x0(double* x0) {
    const std::string* data = gw_cached(V_OUT_SCOPE);
    if (data == nullptr || data->size() < 32) return false;
    std::memcpy(x0, data->data() + 16, 8);
    return true;
}

static float trace_value0() {
    const std::string* data = gw_cached(V_OUT_SCOPE);
    float f = 0.0f;
    if (data != nullptr && data->size() >= 36) std::memcpy(&f, data->data() + 32, 4);
    return f;
}

static void check_phase_trigger() {
    gw_set_command_hook(stand_in);
    const std::string pid = std::to_string(getpid_());
    // An output of two channels at 48 kHz: channel 1 a sine (the values of the trace's first frame are compared with
    // it), channel 2 silent, so that the level trigger on output 2 finds nothing while the phase trigger still works.
    Case c;
    c.rate = 48000;
    c.channels = 2;
    c.capacity = 131072;
    c.largest = 480;
    c.block_capacity = 1024;
    c.block = 480;
    c.noise = 0;
    c.seed = 1;
    c.signal = {Chan{0.5, 1000.3, 0.25, 0.0, 0.0}, Chan{0.0, 1000.0, 0.0, 0.0, 0.0}};
    ShmRing ring;
    std::memset(&ring, 0, sizeof(ring));
    const std::string name = "scm-preview-phase-check-" + pid;
    char err[160] = "";
    const uint64_t bytes = stream_layout(c.capacity, c.channels, c.block_capacity).total_bytes;
    ring.ok = shm_create(&ring.m, name.c_str(), bytes, err, sizeof(err)) &&
              stream_init(ring.m.base, bytes, 1, c.rate, c.channels, c.capacity, c.largest, c.block_capacity, &ring.v);
    report(ring.ok, "phase trigger: output ring in shared memory", ring.ok ? "made" : err, "made", ring.ok ? 0 : 1, 0);
    if (!ring.ok) return;

    preview_init();
    gw_forget_cached(V_OUT_SCOPE);
    gw_forget_cached(V_OUT_SPECTRUM);
    preview_text("phase trigger: settings", R"({"type":"preview","span":0.005,"trigger":"auto","channel":0,"level":0,"pixels":1000})");
    const bool opened = preview_open(name.c_str(), 1);
    report(opened, "phase trigger: monitor opened", opened ? "yes" : "no", "yes", opened ? 0 : 1, 0);
    if (!opened) {
        shm_close(&ring.m);
        return;
    }
    double t = 5000.0;
    preview_tick(t);  // the reader starts at the ring's write count
    t += 0.05;
    wait_preview_tasks();

    // The phase in 1/2^64 of a cycle: 0, 90 and 360 degrees.
    check_int("phase units of 0 degrees", static_cast<int64_t>(preview_phase_units(0.0)), 0);
    report(preview_phase_units(90.0) == (1ull << 62), "phase units of 90 degrees",
           std::to_string(preview_phase_units(90.0)), std::to_string(1ull << 62), 0, 0);
    check_int("phase units of 360 degrees (a full cycle is 0)", static_cast<int64_t>(preview_phase_units(360.0)), 0);

    // Three references: the steps of 1000.3 Hz, 438.71 Hz and 3000 Hz at 48 kHz (periods of 47.9856..., 109.4116...
    // and exactly 16 frames), as the engine sends them, a double each (the stand-in's double of the step is what the
    // gateway gets, so the formula below takes that value); the phase phi0 holding at a frame before the history, after
    // it (a reference of the future: m < 0) and at its start.
    struct RefCase {
        const char* label;
        const char* ref;
        int number;
        int part;  // a modulator's part, -1 for a tone or source
        double freq, deg;
        uint64_t phase0;
        int64_t n0_offset;  // n0 from the history's end
    };
    const RefCase cases[] = {
        {"tone 2, 1000.3 Hz, 90 degrees, n0 in the past", "tone", 1, -1, 1000.3, 90.0, 0x123456789ABCDEF0ull, -20000},
        {"source 3, 438.71 Hz, 237.5 degrees, n0 in the future", "source", 2, -1, 438.71, 237.5, 0xF00DCAFE12345678ull,
         7777},
        {"tone 1, 3000 Hz (16 frames), 0 degrees, n0 at the start", "tone", 0, -1, 3000.0, 0.0, 0ull, -24000},
        // a row's own modulator (Section 42.2): the AM part of source 3 (row 6) at 7 Hz, the angle part of tone 2
        {"the AM modulator of source 3, 7 Hz, 45 degrees", "mod", 6, 0, 7.0, 45.0, 0xABCDEF0123456789ull, -30000},
        {"the angle modulator of tone 2, 61.25 Hz, 300 degrees", "mod", 1, 1, 61.25, 300.0, 0x0123456789ABCDEFull, 500},
    };
    uint64_t written = 0;
    for (const RefCase& rc : cases) {
        const std::string cn = std::string("phase trigger ") + rc.label;
        ring_put(&ring, c, 24000);  // half a second of output
        written += 24000;
        const int64_t end_before = static_cast<int64_t>(written);
        g_si.mode = 0;
        g_si.step = static_cast<uint64_t>(static_cast<double>(
            static_cast<uint64_t>(std::llround(rc.freq / static_cast<double>(c.rate) * kTwo64))));
        g_si.phase0 = rc.phase0;
        g_si.n0 = static_cast<uint64_t>(end_before + rc.n0_offset);
        g_si.requests = 0;
        char msg[256];
        std::snprintf(msg, sizeof(msg),
                      R"({"type":"preview","trigger":"generator","gen_ref":"%s","gen_number":%d,"gen_part":%d,"gen_phase_deg":%.17g})",
                      rc.ref, rc.number, rc.part < 0 ? 0 : rc.part, rc.deg);
        preview_text(cn + ": message", msg);
        wait_preview_tasks();
        check_int(cn + ": code 77 asked once for the new choice", g_si.requests, 1);
        const std::string ref = rc.ref;
        check_int(cn + ": iargs[0] (0 a tone, 1 a source, 3 a modulator)", g_si.kind,
                  ref == "source" ? 1 : ref == "mod" ? 3 : 0);
        check_int(cn + ": iargs[1] (its number, a modulator's row)", g_si.number, rc.number);
        check_int(cn + ": iargs[2] (a modulator's part; -1: no third iarg)", g_si.part, rc.part);
        gw_forget_cached(V_OUT_SCOPE);
        monitor_resend(preview_monitor());
        preview_tick(t);
        t += 0.05;
        wait_preview_tasks();
        OutputMonitor* mon = preview_monitor();
        const ScopeHistory& h = mon->scope.history;
        const int64_t end = static_cast<int64_t>(h.end_index), base = end - static_cast<int64_t>(h.n);
        const int64_t N = std::max<int64_t>(2, static_cast<int64_t>(std::nearbyint(0.005 * c.rate)));
        const int64_t P = static_cast<int64_t>(std::nearbyint(0.1 * static_cast<double>(N)));
        double tm = 0.0;
        int64_t s0 = 0;
        // the chosen phase in 1/2^64 of a cycle (the degrees here are below 360, so the rounding stays below 2^64)
        const uint64_t phi = static_cast<uint64_t>(std::nearbyint(rc.deg / 360.0 * kTwo64));
        const bool have = formula_trigger(g_si.n0, g_si.phase0, g_si.step, phi, base, end, N, P, &tm, &s0);
        report(have, cn + ": the formula has a trigger time in the history", have ? "yes" : "no", "yes", have ? 0 : 1, 0);
        check_int(cn + ": history end (frames written)", end, end_before);
        check_int(cn + ": scope mode generator", mon->scope.mode, SCOPE_GENERATOR);
        check_int(cn + ": triggered", mon->scope.triggered ? 1 : 0, 1);
        check_int(cn + ": the trace's first frame floor(t_m) + 1 - P", mon->scope.last_first_index, s0);
        double x0 = kNaN;
        const bool sent = trace_x0(&x0);
        report(sent, cn + ": trace sent", sent ? "yes" : "no", "yes", sent ? 0 : 1, 0);
        check_num(cn + ": x0 = (s0 - t_m) / rate (s)", x0, (static_cast<double>(s0) - tm) / c.rate, 1e-12);
        // the trigger time as the trace gives it, s0 - x0 rate, and the phase the reference has there
        const double t_tr = static_cast<double>(mon->scope.last_first_index) - x0 * c.rate;
        double ph = std::fmod(static_cast<double>(g_si.phase0) / kTwo64 * 360.0 +
                                  (t_tr - static_cast<double>(g_si.n0)) * static_cast<double>(g_si.step) / kTwo64 * 360.0,
                              360.0);
        if (ph < 0) ph += 360.0;
        double dph = std::fabs(ph - rc.deg);
        dph = std::min(dph, 360.0 - dph);
        report(dph <= 1e-6, cn + ": the reference's phase at the trigger (degrees)", num_text(ph), num_text(rc.deg), dph, 1e-6);
        std::vector<float> f0;
        synth(c, static_cast<uint64_t>(s0), 1, &f0);
        check_num(cn + ": the trace's first value is output 1 at frame s0", trace_value0(), f0[0], 0.0);
        check_str(cn + ": state trigger_used", state_preview_str("trigger_used"), "generator");
        check_str(cn + ": state trigger_note", state_preview_str("trigger_note"), "");
    }

    // Once a second while the preview shows a phase trigger: the first tick asked at 5000 s; a tick at 5000.7 s asks
    // nothing, one at 5001.2 s asks again.
    {
        g_si.requests = 0;
        preview_tick(t + 0.5);
        wait_preview_tasks();
        const int early = g_si.requests;
        preview_tick(t + 1.0);
        wait_preview_tasks();
        check_int("phase trigger: requests at a tick less than a second after the last request", early, 0);
        check_int("phase trigger: requests at a tick a second or more after it", g_si.requests, 1);
        t += 1.05;
    }

    // A tone command re-asks while the phase trigger is chosen, and does not with the level trigger.
    {
        std::shared_ptr<EngineLink> keep = G->engine;
        G->engine = std::shared_ptr<EngineLink>(new EngineLink(), [](EngineLink*) {});  // asked only whether there is one
        g_si.requests = 0;
        g_si.tone_sets = 0;
        preview_text("phase trigger: tone 1 on", R"({"type":"tone","on":true,"freq_hz":1000,"dbfs":-20})");
        wait_preview_tasks();
        check_int("phase trigger: the tone command reached the stand-in", g_si.tone_sets, 1);
        check_int("phase trigger: code 77 asked again after the tone command", g_si.requests, 1);
        preview_text("phase trigger: level trigger", R"({"type":"preview","trigger":"auto"})");
        wait_preview_tasks();
        g_si.requests = 0;
        preview_text("phase trigger: tone 1 off", R"({"type":"tone","on":false})");
        wait_preview_tasks();
        check_int("phase trigger: no code 77 after a tone command with the level trigger", g_si.requests, 0);
        check_str("phase trigger: state trigger_used with auto", state_preview_str("trigger_used"), "level");
        G->engine = keep;
    }

    // The fallback: code 77 refused (code 3: the tone does not play, the source keeps no phase or does not play; code
    // 2: another refusal, with the engine's reply) or not answered. The preview then triggers on the level of output
    // `channel` and says so.
    struct FallCase {
        const char* label;
        int mode;
        const char* msg;
        const char* note;
    };
    const FallCase falls[] = {
        {"tone 2 refused (code 3)", 1,
         R"({"type":"preview","trigger":"generator","gen_ref":"tone","gen_number":1,"channel":0})",
         "Tone 2 does not play: level trigger on output 1."},
        {"source 3 refused (code 3)", 1,
         R"({"type":"preview","trigger":"generator","gen_ref":"source","gen_number":2,"channel":0})",
         "Source 3 keeps no phase or does not play: level trigger on output 1."},
        {"tone 4 refused (code 2)", 2,
         R"({"type":"preview","trigger":"generator","gen_ref":"tone","gen_number":3,"channel":1})",
         "The engine refused the phase request for tone 4 (no such tone): level trigger on output 2."},
        {"tone 1 not answered", 3,
         R"({"type":"preview","trigger":"generator","gen_ref":"tone","gen_number":0,"channel":0})",
         "The engine did not answer the phase request: level trigger on output 1."},
        {"the AM modulator of source 3 refused (code 3)", 1,
         R"({"type":"preview","trigger":"generator","gen_ref":"mod","gen_number":6,"gen_part":0,"channel":0})",
         "The AM modulator of source 3 is not the row's own oscillator, or is off: level trigger on output 1."},
        {"the angle modulator of tone 4 refused (code 2)", 2,
         R"({"type":"preview","trigger":"generator","gen_ref":"mod","gen_number":3,"gen_part":1,"channel":1})",
         "The engine refused the phase request for the angle modulator of tone 4 (no such tone): level trigger on "
         "output 2."},
    };
    for (const FallCase& fc : falls) {
        const std::string cn = std::string("fallback, ") + fc.label;
        g_si.mode = fc.mode;
        g_si.requests = 0;
        preview_text(cn + ": message", fc.msg);
        wait_preview_tasks();
        check_int(cn + ": code 77 asked", g_si.requests, 1);
        check_str(cn + ": state trigger_used", state_preview_str("trigger_used"), "level");
        check_str(cn + ": state trigger_note", state_preview_str("trigger_note"), fc.note);
        check_int(cn + ": scope mode auto (the level trigger)", preview_monitor()->scope.mode, SCOPE_AUTO);
    }
    // The level trigger in the fallback finds the sine's rising crossing of 0 on output 1, as with "auto".
    {
        g_si.mode = 1;
        preview_text("fallback trace: message",
                     R"({"type":"preview","trigger":"generator","gen_ref":"tone","gen_number":1,"gen_part":0,"channel":0,"level":0})");
        wait_preview_tasks();
        ring_put(&ring, c, 4800);
        gw_forget_cached(V_OUT_SCOPE);
        preview_tick(t);
        t += 0.05;
        wait_preview_tasks();
        OutputMonitor* mon = preview_monitor();
        check_int("fallback trace: triggered on the level", mon->scope.triggered ? 1 : 0, 1);
        double x0 = kNaN;
        trace_x0(&x0);
        // the level trigger's x0 = (floor(c) + 1 - P - c) / rate lies above -P / rate by at most a frame (the crossing
        // c between two frames)
        const double xp = -std::nearbyint(0.1 * std::nearbyint(0.005 * c.rate)) / c.rate;
        const bool in = x0 > xp && x0 <= xp + 1.0 / c.rate;
        report(in, "fallback trace: x0 within a frame above -P / rate", num_text(x0), num_text(xp),
               in ? 0.0 : std::fabs(x0 - xp), 1.0 / c.rate);
    }
    // The answer comes back: the phase trigger is in use again and the note goes.
    {
        g_si.mode = 0;
        preview_tick(t + 2.0);  // the once-a-second request
        t += 2.05;
        wait_preview_tasks();
        check_str("fallback ended: state trigger_used", state_preview_str("trigger_used"), "generator");
        check_str("fallback ended: state trigger_note", state_preview_str("trigger_note"), "");
    }
    preview_engine_lost();
    check_str("engine lost: the reference is forgotten (trigger_used)", state_preview_str("trigger_used"), "level");
    check_str("engine lost: the note says the phase is not read yet", state_preview_str("trigger_note"),
              "The phase of tone 2 has not been read from the engine yet: level trigger on output 1.");
    shm_close(&ring.m);
    gw_set_command_hook(nullptr);
}

// A slow tone: a period (5 s or 30 s) longer than the scope's history of 2.2 s less the span, so that most polls find no
// t_m with a full trace. Once a phase-triggered trace was taken, those polls keep it (same first frame and x0, no new
// trace, triggered false) and the state gives next_trace_s, the seconds until the next t_m's trace is complete; the
// once-a-second re-read of the same tone (index0 and phase0 moved along the phase line) keeps the hold; a change of the
// chosen phase, of the step or of the span lets it go, and the scope then runs free after 10 polls without a trigger,
// as before the first phase-triggered trace.
enum SlowRelease { RELEASE_PHASE, RELEASE_STEP, RELEASE_SPAN };
static void slow_tone(const char* label, double period_s, double deg, SlowRelease release, int ring_no) {
    const std::string cn = std::string("slow tone ") + label;
    Case c;
    c.rate = 48000;
    c.channels = 2;
    c.capacity = 131072;
    c.largest = 4800;
    c.block_capacity = 4096;
    c.block = 4800;
    c.noise = 0;
    c.seed = 1;
    c.signal = {Chan{0.5, 1000.3, 0.25, 0.0, 0.0}, Chan{0.0, 1000.0, 0.0, 0.0, 0.0}};
    ShmRing ring;
    std::memset(&ring, 0, sizeof(ring));
    const std::string name = "scm-preview-slow-check-" + std::to_string(getpid_()) + "-" + std::to_string(ring_no);
    char err[160] = "";
    const uint64_t bytes = stream_layout(c.capacity, c.channels, c.block_capacity).total_bytes;
    ring.ok = shm_create(&ring.m, name.c_str(), bytes, err, sizeof(err)) &&
              stream_init(ring.m.base, bytes, 1, c.rate, c.channels, c.capacity, c.largest, c.block_capacity, &ring.v);
    report(ring.ok, cn + ": output ring in shared memory", ring.ok ? "made" : err, "made", ring.ok ? 0 : 1, 0);
    if (!ring.ok) return;
    preview_init();
    gw_forget_cached(V_OUT_SCOPE);
    gw_forget_cached(V_OUT_SPECTRUM);
    preview_text(cn + ": settings", R"({"type":"preview","span":0.005,"trigger":"auto","channel":0,"level":0,"pixels":1000})");
    if (!preview_open(name.c_str(), 1)) {
        report(false, cn + ": monitor opened", "no", "yes", 1, 0);
        shm_close(&ring.m);
        return;
    }
    double t = 7000.0 + 100.0 * ring_no;
    preview_tick(t);  // the reader starts at the ring's write count (frame 0)
    t += 0.05;
    wait_preview_tasks();

    // The reference: the step of the period (as the engine sends it, a double), and phase0 such that the chosen phase
    // falls at frame 30000.5, with n0 = 0.
    const double rate = static_cast<double>(c.rate);
    g_si.mode = 0;
    g_si.step = static_cast<uint64_t>(static_cast<double>(
        static_cast<uint64_t>(std::llround(kTwo64 / (period_s * rate)))));
    const uint64_t phi = static_cast<uint64_t>(std::nearbyint(deg / 360.0 * kTwo64));
    g_si.n0 = 0;
    g_si.phase0 = phi - static_cast<uint64_t>(std::llround(30000.5 * static_cast<double>(g_si.step)));
    char msg[200];
    std::snprintf(msg, sizeof(msg),
                  R"({"type":"preview","trigger":"generator","gen_ref":"tone","gen_number":1,"gen_phase_deg":%.17g})", deg);
    preview_text(cn + ": message", msg);
    wait_preview_tasks();

    OutputMonitor* mon = preview_monitor();
    const int64_t N = std::max<int64_t>(2, static_cast<int64_t>(std::nearbyint(0.005 * rate)));
    const int64_t P = static_cast<int64_t>(std::nearbyint(0.1 * static_cast<double>(N)));
    const double per = kTwo64 / static_cast<double>(g_si.step);
    auto end_now = [&]() { return static_cast<int64_t>(mon->scope.history.end_index); };
    auto base_now = [&]() { return end_now() - static_cast<int64_t>(mon->scope.history.n); };
    // The seconds until the next trace is complete, from the formula: the first t_m at or after lim = end - N + P,
    // found by stepping m, and its trace's end floor(t_m) + 1 - P + N.
    auto formula_wait = [&]() {
        const double lim = static_cast<double>(end_now() - N + P);
        const double a = static_cast<double>(static_cast<uint64_t>(phi - g_si.phase0)) / static_cast<double>(g_si.step);
        double tm = static_cast<double>(g_si.n0) + a;
        long long m = static_cast<long long>(std::floor((lim - tm) / per)) - 2;
        while (static_cast<double>(g_si.n0) + a + static_cast<double>(m) * per < lim) ++m;
        tm = static_cast<double>(g_si.n0) + a + static_cast<double>(m) * per;
        return (std::floor(tm) + 1.0 - static_cast<double>(P) + static_cast<double>(N) - static_cast<double>(end_now())) / rate;
    };
    auto put_tick = [&](uint64_t frames, double at) {
        ring_put(&ring, c, frames);
        preview_tick(at);
        wait_preview_tasks();
    };

    // Half a second of output at a time: at 24000 frames no trace fits yet; at 48000 the trace of t_m = 30000.5.
    put_tick(24000, t);
    t += 0.05;
    put_tick(24000, t);
    t += 0.05;
    double tm = 0.0;
    int64_t s0 = 0;
    formula_trigger(g_si.n0, g_si.phase0, g_si.step, phi, base_now(), end_now(), N, P, &tm, &s0);
    check_int(cn + ": the phase-triggered trace's first frame", mon->scope.last_first_index, s0);
    check_num(cn + ": its x0 (s)", mon->scope.last.x0, (static_cast<double>(s0) - tm) / rate, 1e-12);
    check_int(cn + ": triggered", mon->scope.triggered ? 1 : 0, 1);
    // Later polls while t_m = 30000.5 is still in the history give its trace again; then it leaves the history
    // (at 144000 frames the history starts at 38400) and the trace is held.
    for (int k = 0; k < 4; ++k) {
        put_tick(24000, t);
        t += 0.05;
    }
    const uint64_t id = mon->scope.last_id;
    const double x0 = mon->scope.last.x0;
    put_tick(24000, t);
    t += 0.05;
    check_int(cn + ": t_m no longer in the history (history start after the trace's first frame)",
              base_now() > s0 ? 1 : 0, 1);
    check_int(cn + ": held, no new trace", static_cast<int64_t>(mon->scope.last_id), static_cast<int64_t>(id));
    check_int(cn + ": held, the first frame unchanged", mon->scope.last_first_index, s0);
    check_num(cn + ": held, x0 unchanged (s)", mon->scope.last.x0, x0, 0.0);
    check_int(cn + ": held, triggered false", mon->scope.triggered ? 1 : 0, 0);
    check_str(cn + ": held, state trigger_used", state_preview_str("trigger_used"), "generator");
    check_str(cn + ": held, state trigger_note", state_preview_str("trigger_note"), "");
    check_num(cn + ": held, state next_trace_s (s)", state_preview_num("next_trace_s"), formula_wait(), 1.0 / rate);

    // The once-a-second re-read of the same tone: index0 and phase0 moved along the phase line.
    g_si.n0 += 100003;
    g_si.phase0 += 100003ull * g_si.step;
    g_si.requests = 0;
    put_tick(24000, t + 1.5);  // a second after the last request: asked again
    t += 1.55;
    put_tick(24000, t);
    t += 0.05;
    check_int(cn + ": re-read, code 77 asked again", g_si.requests, 1);
    check_int(cn + ": re-read, still held (no new trace)", static_cast<int64_t>(mon->scope.last_id), static_cast<int64_t>(id));
    check_int(cn + ": re-read, the first frame unchanged", mon->scope.last_first_index, s0);
    check_int(cn + ": re-read, triggered false", mon->scope.triggered ? 1 : 0, 0);
    check_num(cn + ": re-read, state next_trace_s (s)", state_preview_num("next_trace_s"), formula_wait(), 1.0 / rate);
    // More than the 10 polls after which the scope would run free without the hold.
    for (int k = 0; k < 12; ++k) {
        put_tick(2400, t);
        t += 0.05;
    }
    check_int(cn + ": 12 more polls, still held (no new trace)", static_cast<int64_t>(mon->scope.last_id),
              static_cast<int64_t>(id));
    check_int(cn + ": 12 more polls, the first frame unchanged", mon->scope.last_first_index, s0);
    check_num(cn + ": 12 more polls, state next_trace_s (s)", state_preview_num("next_trace_s"), formula_wait(),
              1.0 / rate);

    // The release: a new chosen phase (5 degrees later), a new step at the next re-read (a period of 1.1 times the old)
    // or a new span (6 ms: 288 frames, 29 before the trigger). Each is chosen so that no t_m has a full trace within the
    // next 10 polls, which then show the behaviour without a hold.
    int64_t N_after = N;
    if (release == RELEASE_STEP) {
        g_si.step = static_cast<uint64_t>(static_cast<double>(
            static_cast<uint64_t>(std::llround(kTwo64 / (1.1 * period_s * rate)))));
        put_tick(4800, t + 1.5);  // asked again; the answer applies after this poll
        t += 1.55;
    } else if (release == RELEASE_PHASE) {
        std::snprintf(msg, sizeof(msg), R"({"type":"preview","gen_phase_deg":%.17g})", deg + 5.0);
        preview_text(cn + ": new phase", msg);
        wait_preview_tasks();
    } else {
        preview_text(cn + ": new span", R"({"type":"preview","span":0.006})");
        wait_preview_tasks();
        N_after = static_cast<int64_t>(std::nearbyint(0.006 * rate));
    }
    const char* how = release == RELEASE_STEP    ? "after a step change"
                      : release == RELEASE_PHASE ? "after a phase change"
                                                 : "after a span change";
    for (int k = 1; k <= 10; ++k) {
        put_tick(2400, t);
        t += 0.05;
        if (k == 9)
            check_int(cn + " " + how + ": 9 polls without a trigger keep the last trace (no new one)",
                      static_cast<int64_t>(mon->scope.last_id), static_cast<int64_t>(id));
    }
    check_int(cn + " " + how + ": the 10th poll runs free (a new trace)", mon->scope.last_id != id ? 1 : 0, 1);
    check_int(cn + " " + how + ": its first frame is end - N (N of the present span)", mon->scope.last_first_index,
              end_now() - N_after);
    check_int(cn + " " + how + ": its points, the present span's", static_cast<int64_t>(mon->scope.last.points), N_after);
    check_int(cn + " " + how + ": triggered false", mon->scope.triggered ? 1 : 0, 0);
    preview_engine_lost();
    shm_close(&ring.m);
}

static void check_slow_tones() {
    gw_set_command_hook(stand_in);
    slow_tone("of 5 s at 45 degrees, released by a phase change", 5.0, 45.0, RELEASE_PHASE, 1);
    slow_tone("of 30 s at 200 degrees, released by a step change", 30.0, 200.0, RELEASE_STEP, 2);
    slow_tone("of 5 s at 300 degrees, released by a step change", 5.0, 300.0, RELEASE_STEP, 3);
    slow_tone("of 5 s at 120 degrees, released by a span change", 5.0, 120.0, RELEASE_SPAN, 4);
    gw_set_command_hook(nullptr);
}

// The phase trigger's settings: kept within their ranges, unknown values ignored (as the other fields).
static void check_phase_settings() {
    gw_set_command_hook(stand_in);
    g_si.mode = 1;
    preview_init();
    struct Step {
        const char* msg;
        const char* trigger;
        const char* ref;
        double number, deg;
        double part = 0;
    };
    const Step steps[] = {
        {R"({"type":"preview","trigger":"generator"})", "generator", "tone", 0, 0},
        {R"({"type":"preview","trigger":"phase"})", "generator", "tone", 0, 0},
        {R"({"type":"preview","gen_number":9})", "generator", "tone", 3, 0},
        {R"({"type":"preview","gen_ref":"source","gen_number":9})", "generator", "source", 7, 0},
        {R"({"type":"preview","gen_ref":"bogus"})", "generator", "source", 7, 0},
        {R"({"type":"preview","gen_ref":"tone"})", "generator", "tone", 3, 0},
        {R"({"type":"preview","gen_number":-2})", "generator", "tone", 0, 0},
        {R"({"type":"preview","gen_number":2.7})", "generator", "tone", 2, 0},
        {R"({"type":"preview","gen_number":"x"})", "generator", "tone", 2, 0},
        {R"({"type":"preview","gen_ref":5})", "generator", "tone", 2, 0},
        {R"({"type":"preview","gen_phase_deg":400})", "generator", "tone", 2, 360},
        {R"({"type":"preview","gen_phase_deg":-5})", "generator", "tone", 2, 0},
        {R"({"type":"preview","gen_phase_deg":123.25})", "generator", "tone", 2, 123.25},
        {R"({"type":"preview","gen_phase_deg":"abc"})", "generator", "tone", 2, 123.25},
        // the modulators (Section 42.2): rows 0 to 11, parts 0 and 1
        {R"({"type":"preview","gen_ref":"mod","gen_number":15})", "generator", "mod", 11, 123.25},
        {R"({"type":"preview","gen_part":3})", "generator", "mod", 11, 123.25, 1},
        {R"({"type":"preview","gen_part":-1})", "generator", "mod", 11, 123.25, 0},
        {R"({"type":"preview","gen_part":1,"gen_number":4})", "generator", "mod", 4, 123.25, 1},
        {R"({"type":"preview","gen_part":"x"})", "generator", "mod", 4, 123.25, 1},
        {R"({"type":"preview","gen_ref":"tone"})", "generator", "tone", 3, 123.25, 1},
        {R"({"type":"preview","trigger":"free"})", "free", "tone", 3, 123.25, 1},
    };
    for (const Step& s : steps) {
        const std::string name = std::string("settings after ") + s.msg;
        preview_text(name, s.msg);
        wait_preview_tasks();
        const std::string got = state_preview_str("trigger") + ", " + state_preview_str("gen_ref") + " " +
                                num_text(state_preview_num("gen_number")) + " part " +
                                num_text(state_preview_num("gen_part")) + ", " +
                                num_text(state_preview_num("gen_phase_deg"));
        const std::string want = std::string(s.trigger) + ", " + s.ref + " " + num_text(s.number) + " part " +
                                 num_text(s.part) + ", " + num_text(s.deg);
        check_str(name, got, want);
    }
    check_str("settings: free running, trigger_used", state_preview_str("trigger_used"), "free");
    gw_set_command_hook(nullptr);
    preview_init();
}

// The forward-written history (processing.h, ScopeHistory) against the frames written: a history of 100 frames of two
// channels takes pieces of every size around it (1 to 250 frames), continuous, so that it moves its newest frames to
// the start of its buffer many times; after each piece its newest n frames are the stream's last n, n = min(written,
// 100). Then a break clears it, a reserve to 250 frames keeps what it holds, and a piece after the reserve still
// follows on.
static void check_history() {
    ScopeHistory h;
    history_init(&h, 2, 100);
    std::vector<float> all;  // the stream, frame k holding (k, -k)
    uint64_t written = 0;
    int bad = 0, moves_seen = 0;
    uint64_t last_w = 0;
    const uint64_t sizes[] = {1, 7, 30, 50, 63, 99, 100, 101, 150, 250, 3, 64, 97, 2, 99, 98, 45, 55, 70, 1, 1, 33};
    for (int round = 0; round < 6; ++round)
        for (uint64_t m : sizes) {
            std::vector<float> piece(static_cast<size_t>(2 * m));
            for (uint64_t j = 0; j < m; ++j) {
                piece[2 * j] = static_cast<float>(written + j);
                piece[2 * j + 1] = -static_cast<float>(written + j);
            }
            history_add(&h, written, piece.data(), m, false);
            if (h.w < last_w) ++moves_seen;
            last_w = h.w;
            written += m;
            const uint64_t want = std::min<uint64_t>(written, 100);
            uint64_t got = 0;
            const float* y = history_newest(&h, want, &got);
            bool ok = got == want && h.n == want && h.end_index == written && h.w <= 2 * h.cap && h.n <= h.w;
            for (uint64_t j = 0; ok && j < got; ++j) {
                const float k = static_cast<float>(written - got + j);
                ok = y[2 * j] == k && y[2 * j + 1] == -k;
            }
            if (!ok) ++bad;
        }
    check_int("history: pieces of 1 to 250 frames into a history of 100, the newest frames wrong after (pieces)", bad, 0);
    check_int("history: its frames moved to the buffer's start at least once (1 = yes)", moves_seen > 0 ? 1 : 0, 1);
    std::vector<float> one = {1.0f, -1.0f};
    history_add(&h, written + 5, one.data(), 1, false);  // not following on: a break
    check_int("history: a piece that does not follow on clears it (n)", static_cast<int64_t>(h.n), 1);
    written += 6;
    std::vector<float> piece(2 * 80);
    for (uint64_t j = 0; j < 80; ++j) {
        piece[2 * j] = static_cast<float>(written + j);
        piece[2 * j + 1] = -static_cast<float>(written + j);
    }
    history_add(&h, written, piece.data(), 80, false);
    written += 80;
    history_reserve(&h, 250);
    check_int("history: reserve 250 frames (cap)", static_cast<int64_t>(h.cap), 250);
    check_int("history: the reserve keeps the frames held (n)", static_cast<int64_t>(h.n), 81);
    for (uint64_t j = 0; j < 80; ++j) {
        piece[2 * j] = static_cast<float>(written + j);
        piece[2 * j + 1] = -static_cast<float>(written + j);
    }
    history_add(&h, written, piece.data(), 80, false);
    written += 80;
    uint64_t got = 0;
    const float* y = history_newest(&h, 1000, &got);
    bool ok = got == 161 && y[0] == 1.0f;
    for (uint64_t j = 1; ok && j < got; ++j) ok = y[2 * j] == static_cast<float>(written - 160 + (j - 1));
    check_int("history: after the reserve the next piece follows on, 161 frames held (1 = yes)", ok ? 1 : 0, 1);
    history_reserve(&h, 50);
    check_int("history: a reserve below the cap changes nothing (cap)", static_cast<int64_t>(h.cap), 250);
}

// A span above a second (Section 100.12): the message keeps up to 10 s; the history grows to the span and 1.2 s; a
// free-running 10 s trace is the newest 480000 frames as min-max pairs; and a long span's traces come at most every
// hundredth of the span (0.1 s for 10 s) whatever the polls.
static void check_long_span() {
    gw_set_command_hook(stand_in);
    Case c;
    c.rate = 48000;
    c.channels = 2;
    c.capacity = 131072;
    c.largest = 4800;
    c.block_capacity = 4096;
    c.block = 4800;
    c.noise = 0;
    c.seed = 1;
    c.signal = {Chan{0.5, 3.3, 0.25, 0.0, 0.0}, Chan{0.25, 1.7, 0.0, 0.0, 0.0}};
    ShmRing ring;
    std::memset(&ring, 0, sizeof(ring));
    const std::string name = "scm-preview-long-check-" + std::to_string(getpid_());
    char err[160] = "";
    const uint64_t bytes = stream_layout(c.capacity, c.channels, c.block_capacity).total_bytes;
    ring.ok = shm_create(&ring.m, name.c_str(), bytes, err, sizeof(err)) &&
              stream_init(ring.m.base, bytes, 1, c.rate, c.channels, c.capacity, c.largest, c.block_capacity, &ring.v);
    report(ring.ok, "long span: output ring in shared memory", ring.ok ? "made" : err, "made", ring.ok ? 0 : 1, 0);
    if (!ring.ok) return;
    preview_init();
    gw_forget_cached(V_OUT_SCOPE);
    preview_text("long span: settings", R"({"type":"preview","span":20,"trigger":"free","pixels":1000})");
    check_num("long span: a span of 20 s kept at 10 s (s)", state_preview_num("span"), 10.0, 0.0);
    if (!preview_open(name.c_str(), 1)) {
        report(false, "long span: monitor opened", "no", "yes", 1, 0);
        shm_close(&ring.m);
        return;
    }
    OutputMonitor* mon = preview_monitor();
    check_int("long span: the history keeps the span and 1.2 s (frames)", static_cast<int64_t>(mon->scope.history.cap),
              static_cast<int64_t>(48000.0 * 11.2));
    check_num("long span: the scope's span (s)", mon->scope.span, 10.0, 0.0);
    double t = 9000.0;
    preview_tick(t);
    t += 0.05;
    // 12 s of output, a second a poll, two polls 0.05 s apart (the second makes no trace)
    uint64_t written = 0;
    int traces_early = 0;
    for (int k = 0; k < 12; ++k) {
        ring_put(&ring, c, 48000);
        written += 48000;
        const uint64_t id = mon->scope.last_id;
        preview_tick(t);
        const bool first = mon->scope.last_id != id;
        ring_put(&ring, c, 480);
        written += 480;
        const uint64_t id2 = mon->scope.last_id;
        preview_tick(t + 0.05);
        if (first && mon->scope.last_id != id2) ++traces_early;
        t += 0.2;
    }
    check_int("long span: a second trace within 0.1 s of the last (count)", traces_early, 0);
    check_int("long span: the history holds 11.2 s (frames)", static_cast<int64_t>(mon->scope.history.n),
              static_cast<int64_t>(48000.0 * 11.2));
    // a trace now: the newest 10 s, from end - 480000, in 1000 min-max columns
    ring_put(&ring, c, 480);
    written += 480;
    preview_tick(t);
    const int64_t N = 480000;
    check_int("long span: the trace's first frame is end - 480000", mon->scope.last_first_index,
              static_cast<int64_t>(written) - N);
    check_int("long span: min-max columns (1 = yes)", mon->scope.last.minmax ? 1 : 0, 1);
    check_int("long span: its points, a minimum and a maximum for each of the 1000 pixels asked for",
              static_cast<int64_t>(mon->scope.last.points), 2000);
    // the first column's minimum and maximum of output 1 against the frames written
    std::vector<float> f;
    synth(c, static_cast<uint64_t>(mon->scope.last_first_index), 480, &f);
    float lo = f[0], hi = f[0];
    for (int j = 0; j < 480; ++j) {
        lo = std::min(lo, f[2 * j]);
        hi = std::max(hi, f[2 * j]);
    }
    check_num("long span: column 1 of output 1, its minimum", mon->scope.last.values[0], lo, 0.0);
    check_num("long span: column 1 of output 1, its maximum", mon->scope.last.values[1], hi, 0.0);
    // the newest 11.2 s against the frames written (the forward-written history over moves of its buffer)
    uint64_t got = 0;
    const float* y = history_newest(&mon->scope.history, mon->scope.history.n, &got);
    synth(c, written - got, got, &f);
    int64_t diff = 0;
    for (uint64_t j = 0; j < got * c.channels; ++j)
        if (y[j] != f[j]) ++diff;
    check_int("long span: the history's 11.2 s are the frames written (values differing)", diff, 0);
    // back to 5 ms: the history keeps its size (it never shrinks while the monitor is open)
    preview_text("long span: 5 ms", R"({"type":"preview","span":0.005})");
    check_int("long span: back to 5 ms, the history keeps 11.2 s (frames)", static_cast<int64_t>(mon->scope.history.cap),
              static_cast<int64_t>(48000.0 * 11.2));
    preview_engine_lost();
    check_int("long span: the monitor closed with the engine (1 = closed)", preview_monitor() == nullptr ? 1 : 0, 1);
    gw_set_command_hook(nullptr);
    preview_init();
    shm_close(&ring.m);
}

int main() {
    gw_init(30.0);
    gw_lock();  // every part's function runs with the lock held
    check_messages();
    check_monitor();
    check_phase_trigger();
    check_slow_tones();
    check_phase_settings();
    check_history();
    check_long_span();
    gw_unlock();
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    return g_failed ? 1 : 0;
}
