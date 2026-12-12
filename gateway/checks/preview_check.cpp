// Checks of the Generator page's preview (preview.cpp) against the Python code it ports (reference values from
// notes/framework/scripts_archive/gateway_port/reference_tools/preview_reference.py in gateway/checks/data/preview_*.json):
//
// - the output monitor (scm_client/monitor.py) and the gateway's sending of it (gateway.py, _send_preview, _out_readout
//   and the preview field of _state_message): a synthetic output ring in shared memory, filled block by block with the
//   frames the reference computes from the same formula, read by the monitor through the part's own functions
//   (preview_open, preview_tick, gw_handle for the preview messages, preview_check); after each step the binary
//   messages of kinds 5 and 6 (header and values), the out_readout message and the state message's preview field;
// - the handling of the preview message (gateway.py, _preview_message): the settings after each of a list of messages
//   with values out of range or of the wrong type.
//
// Each check prints ok or FAIL, its name, the value, the reference, the error and the tolerance; a comparison of a JSON
// object prints one line with the count of values that agree and the largest error, and a line for each value that does
// not. At the end the count of failures; the exit code is 1 if any check failed.
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <string>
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

// The state message's preview field.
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

int main() {
    gw_init(30.0);
    gw_lock();  // every part's function runs with the lock held
    check_messages();
    check_monitor();
    gw_unlock();
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    return g_failed ? 1 : 0;
}
