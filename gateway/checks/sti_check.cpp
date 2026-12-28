// Checks of the speech transmission index (sti.h, sti_levels.h; interfaces.md, Section 13.6; framework plan, Section
// 106). Checked: Eq. 433 on exact exponential decays against the closed form 1/sqrt(1 + (2 pi F T/13.8)^2); the octave
// band-pass's attenuation at the next octave's centre; Table A.2's masking slope and its joins; the factors of Eqs. 434
// and 435 against Steps 6 and 13 of the Architectural Institute of Japan's benchmark A-21
// (https://news-sv.aij.or.jp/kankyo/s24/benchmark/a21/a21.html), and Eq. 436 against its Steps 17 and 18 from its own
// Step 3; a decaying noise impulse against the closed form; two equal spikes against one, the direct sound counted
// (Section 109); A-21's impulse response itself through the whole chain when
// its file a21.fb is given (the benchmark page states its copyright, so the file is not in the repository); the octave
// meter on a sine; the levels' sources, units and subtraction from the settings; and fra_sti after fra_room in the
// poll, its replay and its recomputation when the levels change; and a measurement's page (plan Section 50.11): a
// file's measurement going for the page that started it and for the REST front end's wait, not for another page,
// a refusal tagged with the page that asked, its end tagged with the page that started it though the main loop's
// pass ends it. Each check prints ok or FAIL, its name, value, reference, error and tolerance.
// Usage: sti_check [path of a21.fb]
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <limits>
#include <random>
#include <string>
#include <system_error>
#include <vector>

#include "engine_link.h"
#include "fra.h"
#include "fra_calc.h"
#include "gw.h"
#include "modules.h"
#include "remote.h"
#include "results_layout.h"
#include "room_acoustics.h"
#include "server.h"
#include "sti.h"
#include "sti_levels.h"

static int g_failed = 0, g_count = 0;
static const double kNaN = std::numeric_limits<double>::quiet_NaN();
static const double kFs = 48000.0, kPi = 3.14159265358979323846;

static void check(const std::string& name, double value, double reference, double tol) {
    const double err = std::fabs(value - reference);
    const bool ok = err <= tol || (std::isnan(value) && std::isnan(reference));
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value %.10g, reference %.10g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL",
                name.c_str(), value, reference, err, tol);
}

// A-21's levels (its "Results of level measurement"): the speech with the noise included, and the noise alone, dB.
static const double kA21Lk[kStiBands] = {50, 45, 42, 40, 36, 36, 30};
static const double kA21Ln[kStiBands] = {48, 40, 34, 30, 27, 25, 23};
// A-21's Step 3 (the transfer of its impulse per octave, columns 125 Hz to 8 kHz, rows 0.63 to 12.5 Hz; the page's
// row "5.3" is 6.3 Hz), Step 6 (Eq. 434's factor), Step 13 (Eq. 435's factor) and Step 17 (MTI).
static const double kA21Mtf[kStiMods][kStiBands] = {
    {0.74027, 0.76969, 0.73996, 0.75997, 0.75384, 0.75173, 0.75363},
    {0.64991, 0.70147, 0.65747, 0.67772, 0.66855, 0.66646, 0.66851},
    {0.55466, 0.63695, 0.58128, 0.59366, 0.58166, 0.57971, 0.58163},
    {0.45060, 0.56915, 0.50904, 0.50557, 0.49425, 0.49240, 0.49415},
    {0.33151, 0.48124, 0.43048, 0.40763, 0.40394, 0.40115, 0.40166},
    {0.23367, 0.40614, 0.36723, 0.33094, 0.32878, 0.32523, 0.32296},
    {0.18320, 0.37273, 0.29701, 0.29137, 0.26258, 0.25678, 0.25749},
    {0.24033, 0.32477, 0.21153, 0.26765, 0.22148, 0.20755, 0.20994},
    {0.34137, 0.19810, 0.14852, 0.21124, 0.19606, 0.17705, 0.16666},
    {0.23180, 0.14668, 0.16035, 0.14261, 0.12932, 0.16284, 0.12263},
    {0.09127, 0.18923, 0.11621, 0.08668, 0.11487, 0.12270, 0.11422},
    {0.21217, 0.04749, 0.12661, 0.06618, 0.07476, 0.08411, 0.09123},
    {0.12039, 0.06471, 0.09082, 0.06588, 0.09662, 0.03643, 0.08329},
    {0.10909, 0.02897, 0.12429, 0.04061, 0.05796, 0.03333, 0.03464}};
static const double kA21CNoise[kStiBands] = {0.36904, 0.68377, 0.84151, 0.90000, 0.87411, 0.92057, 0.80047};
static const double kA21CAud[kStiBands] = {0.71525, 0.98409, 0.99889, 0.99949, 0.99851, 0.99840, 0.98432};
static const double kA21Mti[kStiBands] = {0.13099, 0.28440, 0.33010, 0.32369, 0.32187, 0.31862, 0.29248};

static StiLevels a21_levels() {
    StiLevels lv;
    lv.has_speech = lv.has_noise = lv.absolute = true;
    for (int k = 0; k < kStiBands; ++k) {
        lv.speech_db[k] = 10.0 * std::log10(std::pow(10.0, kA21Lk[k] / 10.0) - std::pow(10.0, kA21Ln[k] / 10.0));
        lv.noise_db[k] = kA21Ln[k];
    }
    return lv;
}

// The closed form of an exponential decay (Eq. 433 for h^2 ~ exp(-13.8 t/T)), the same in every octave, through
// Eq. 436.
static double closed_form_sti(double T) {
    double mti[kStiBands];
    for (int k = 0; k < kStiBands; ++k) {
        double s = 0.0;
        for (int n = 0; n < kStiMods; ++n) {
            const double m = 1.0 / std::sqrt(1.0 + std::pow(2.0 * kPi * sti_mod_hz(n) * T / 13.8, 2));
            const double snr = std::min(15.0, std::max(-15.0, 10.0 * std::log10(m / (1.0 - m))));
            s += (snr + 15.0) / 30.0;
        }
        mti[k] = s / kStiMods;
    }
    return sti_index(mti);
}

// A standard normal value from mt19937's raw outputs (Box-Muller), the same on every compiler (room_acoustics_check).
static double portable_normal(std::mt19937& g) {
    const double u1 = (static_cast<double>(g()) + 1.0) / 4294967297.0, u2 = static_cast<double>(g()) / 4294967296.0;
    return std::sqrt(-2.0 * std::log(u1)) * std::cos(2.0 * kPi * u2);
}

// An impulse of Gaussian noise decaying 60 dB in T, `seconds` long, with 0.1 s of silence before it.
static FraImpulse decaying_impulse(double T, double seconds, uint32_t seed) {
    FraImpulse imp = {};
    imp.run = 7;
    imp.sample_rate = static_cast<int32_t>(kFs);
    imp.excitation = 6;  // an external trigger: no sweep's tail cuts the record
    imp.low_hz = 20.0;
    imp.high_hz = 20000.0;
    const size_t pre = static_cast<size_t>(0.1 * kFs), n = static_cast<size_t>(seconds * kFs);
    imp.samples.assign(pre + n, 0.0f);
    std::mt19937 g(seed);
    for (size_t i = 0; i < n; ++i)
        imp.samples[pre + i] =
            static_cast<float>(portable_normal(g) * std::exp(-6.9 * static_cast<double>(i) / (kFs * T)));
    imp.samples[pre] = 4.0f;  // a direct sound marks the start
    imp.first_frame = 0;
    imp.peak_frame = static_cast<int64_t>(pre);
    imp.end_frame = static_cast<int64_t>(pre + n);
    return imp;
}

static void handle(const std::string& json) {
    Msg m = {};
    if (!msg_parse(json.data(), json.size(), &m)) return;
    m.page = 1;
    sti_levels_handle("sti", &m);
    msg_free(&m);
}

// A page message handled as the core handles one from page `page` (the caller holds the gateway's lock).
static void request(int page, const std::string& json) {
    Msg m = {};
    if (!msg_parse(json.data(), json.size(), &m)) return;
    m.page = page;
    const std::string kind = mstr(&m, "type", "");
    gw_handle(kind.c_str(), &m);
    msg_free(&m);
}

// The text of the state's field at a dotted path, and the page its reply's tag names (0: none; interfaces.md,
// Section 8.3). The caller holds the gateway's lock.
static void state_reply(const char* path, std::string* text, double* tag) {
    const std::string s = gw_state_message();
    yyjson_doc* d = yyjson_read(s.data(), s.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    yyjson_val* v = d ? yyjson_doc_get_root(d) : nullptr;
    std::string p = path;
    for (size_t start = 0; v != nullptr;) {
        const size_t dot = p.find('.', start);
        v = yyjson_obj_get(v, p.substr(start, dot == std::string::npos ? std::string::npos : dot - start).c_str());
        if (dot == std::string::npos) break;
        start = dot + 1;
    }
    *text = v && yyjson_is_str(v) ? yyjson_get_str(v) : "";
    yyjson_val* r = d ? yyjson_obj_get(yyjson_doc_get_root(d), "replies") : nullptr;
    yyjson_val* t = r ? yyjson_obj_get(r, path) : nullptr;
    *tag = t && yyjson_is_num(t) ? yyjson_get_num(t) : 0.0;
    if (d) yyjson_doc_free(d);
}

// A WAV file of 16-bit samples, one channel: deterministic noise of about -20 dBFS rms.
static bool write_noise_wav(const std::string& path, uint32_t rate, uint32_t frames) {
    FILE* f = std::fopen(path.c_str(), "wb");
    if (!f) return false;
    auto u32 = [f](uint32_t v) { std::fwrite(&v, 4, 1, f); };
    auto u16 = [f](uint16_t v) { std::fwrite(&v, 2, 1, f); };
    std::fwrite("RIFF", 1, 4, f);
    u32(36 + 2 * frames);
    std::fwrite("WAVEfmt ", 1, 8, f);
    u32(16);
    u16(1);  // PCM
    u16(1);
    u32(rate);
    u32(2 * rate);
    u16(2);
    u16(16);
    std::fwrite("data", 1, 4, f);
    u32(2 * frames);
    std::mt19937 gen(7);
    std::normal_distribution<double> nd(0.0, 0.1 * 32767.0);
    for (uint32_t i = 0; i < frames; ++i) {
        const double x = std::max(-32767.0, std::min(32767.0, nd(gen)));
        u16(static_cast<uint16_t>(static_cast<int16_t>(std::lround(x))));
    }
    return std::fclose(f) == 0;
}

static void set_store_seven(const char* part, const char* key, const double v[kStiBands]) {
    yyjson_mut_val* p = jget(jget(G->store.root, "sti"), part);
    yyjson_mut_val* a = yyjson_mut_arr(G->store.doc);
    for (int k = 0; k < kStiBands; ++k) yyjson_mut_arr_append(a, yyjson_mut_real(G->store.doc, v[k]));
    jset_val(G->store.doc, p, key, a);
}

int main(int argc, char** argv) {
    std::setvbuf(stdout, nullptr, _IONBF, 0);  // every line out before a crash

    std::printf("Eq. 433 on exact exponential decays against the closed form (14 modulation frequencies)\n");
    for (double T : {0.5, 1.0, 2.0}) {
        const size_t n = static_cast<size_t>(8.0 * T * kFs);
        std::vector<double> e(n);
        for (size_t i = 0; i < n; ++i) e[i] = std::exp(-13.8 * static_cast<double>(i) / (kFs * T));
        double worst = 0.0;
        for (int j = 0; j < kStiMods; ++j) {
            const double f = sti_mod_hz(j);
            const double ref = 1.0 / std::sqrt(1.0 + std::pow(2.0 * kPi * f * T / 13.8, 2));
            worst = std::max(worst, std::fabs(sti_mtf_of(e.data(), n, kFs, f) - ref));
        }
        char name[96];
        std::snprintf(name, sizeof(name), "T = %.1f s: the largest difference from the closed form", T);
        check(name, worst, 0.0, 1e-4);
    }
    check("modulation frequencies: the first 10^(-0.2) Hz", sti_mod_hz(0), std::pow(10.0, -0.2), 1e-12);
    check("modulation frequencies: the last 10^1.1 Hz", sti_mod_hz(13), std::pow(10.0, 1.1), 1e-12);

    std::printf("the octave band-pass: 8th-order Butterworth, 1 kHz octave\n");
    {
        const double fm = 1000.0, f1 = fm * std::pow(10.0, -0.15), f2 = fm * std::pow(10.0, 0.15);
        const std::vector<Biquad> sos = sti_octave_sos(f1, f2, kFs);
        double f[3] = {fm, 2.0 * fm, 0.5 * fm};
        cplx h[3];
        sosfreqz(sos, f, 3, kFs, h);
        check("gain at the centre (dB)", 20.0 * std::log10(std::abs(h[0])), 0.0, 0.01);
        // Eq. 437: 10 log10(1 + 2.1289^16) = 52.5 dB at an adjacent octave's centre (the bilinear warp adds a little)
        check("attenuation at the next octave's centre, at least 52 dB (1 = yes)",
              -20.0 * std::log10(std::abs(h[1])) >= 52.0, 1, 0);
        check("attenuation at the octave below's centre, at least 52 dB (1 = yes)",
              -20.0 * std::log10(std::abs(h[2])) >= 52.0, 1, 0);
    }

    std::printf("Table A.2's masking slope and its joins\n");
    check("50 dB: 0.5 L - 65", sti_masking_slope_db(50.0), -40.0, 1e-12);
    check("63 dB from below and from above", sti_masking_slope_db(62.999999), sti_masking_slope_db(63.0), 1e-5);
    check("67 dB from below and from above", sti_masking_slope_db(66.999999), sti_masking_slope_db(67.0), 1e-5);
    check("90 dB: 0.5 L - 59.8", sti_masking_slope_db(90.0), -14.8, 1e-12);
    check("100 dB and above: -10", sti_masking_slope_db(110.0), -10.0, 0);

    // Eq. 436 capped at 1 (IEC 60268-16:2020 A.2.1 as pyrato cites it): MTI of 1 in every octave but 0 at 250 Hz sums
    // to 1.036 (sti.cpp), and the index reads 1; seven MTI of 1 give 1, seven of 0 give 0.
    std::printf("Eq. 436's cap at 1\n");
    {
        double mti[kStiBands];
        for (int k = 0; k < kStiBands; ++k) mti[k] = 1.0;
        check("seven MTI of 1: STI 1", sti_index(mti), 1.0, 1e-12);
        mti[1] = 0.0;
        check("MTI 1 but 0 at 250 Hz (a sum of 1.036): STI capped at 1", sti_index(mti), 1.0, 0.0);
        for (int k = 0; k < kStiBands; ++k) mti[k] = 0.0;
        check("seven MTI of 0: STI 0", sti_index(mti), 0.0, 0.0);
    }

    std::printf("AIJ benchmark A-21: Eqs. 434 and 435 against its Steps 6 and 13\n");
    {
        double cn[kStiBands], ca[kStiBands];
        sti_factors(a21_levels(), cn, ca);
        for (int k = 0; k < kStiBands; ++k) {
            char name[80];
            std::snprintf(name, sizeof(name), "octave %d: the noise's factor (Step 6)", k + 1);
            check(name, cn[k], kA21CNoise[k], 6e-6);
            std::snprintf(name, sizeof(name), "octave %d: masking and threshold (Step 13)", k + 1);
            check(name, ca[k], kA21CAud[k], 6e-6);
        }
    }

    std::printf("AIJ benchmark A-21: Eq. 436 from its Step 3 against its Steps 17 and 18\n");
    {
        StiMtf mtf;
        mtf.ok = true;
        for (int k = 0; k < kStiBands; ++k)
            for (int n = 0; n < kStiMods; ++n) mtf.m[k][n] = kA21Mtf[n][k];
        const StiResult r = sti_result(mtf, a21_levels());
        for (int k = 0; k < kStiBands; ++k) {
            char name[80];
            std::snprintf(name, sizeof(name), "octave %d: MTI (Step 17)", k + 1);
            check(name, r.mti[k], kA21Mti[k], 2e-5);
        }
        check("STI (Step 18, 0.311)", r.sti, 0.311, 6e-4);
        check("noise and auditory terms applied (2 = both)", (r.noise_applied ? 1 : 0) + (r.auditory_applied ? 1 : 0),
              2, 0);
    }

    std::printf("a decaying noise impulse (T = 1 s, 3 s at 48 kHz) against the closed form\n");
    const FraImpulse imp = decaying_impulse(1.0, 3.0, 11);
    StiMtf mtf = sti_mtf(imp);
    {
        check("computed (1 = yes)", mtf.ok ? 1 : 0, 1, 0);
        const StiResult alone = sti_result(mtf, StiLevels{});
        std::printf("    (closed form %.4f)\n", closed_form_sti(1.0));
        check("STI of the response alone", alone.sti, closed_form_sti(1.0), 0.015);
        check("the start: the direct sound at 100 ms (ms)", mtf.start_ms, 100.0, 0.05);
        check("no note in the octaves measured (1 = none)", mtf.note[0].empty() && mtf.note[6].empty() ? 1 : 0, 1, 0);
    }

    // Filtered backward, a spike at the start puts its band energy before the start; counted in the zeros placed there
    // (framework_plan.md, Section 109), two equal spikes tau apart give each octave the transfer of one spike times
    // |cos(pi F tau)| (Eq. 433 of e(t) + e(t - tau)), the two band-limited copies not overlapping from 500 Hz up, whose
    // band-passes ring well under tau. Without the zeros the first spike is lost and the pair reads as one spike.
    std::printf("the direct sound counted: two equal spikes 0.2 s apart against one (plan Section 109)\n");
    {
        const double tau = 0.2;
        const auto spikes = [&](bool second) {
            FraImpulse s = {};
            s.run = 8;
            s.sample_rate = static_cast<int32_t>(kFs);
            s.excitation = 6;
            s.low_hz = 20.0;
            s.high_hz = 20000.0;
            const size_t pre = static_cast<size_t>(0.1 * kFs), n = static_cast<size_t>(2.0 * kFs);
            s.samples.assign(pre + n, 0.0f);
            s.samples[pre] = 1.0f;
            if (second) s.samples[pre + static_cast<size_t>(tau * kFs)] = 1.0f;
            s.first_frame = 0;
            s.peak_frame = static_cast<int64_t>(pre);
            s.end_frame = static_cast<int64_t>(pre + n);
            return s;
        };
        const StiMtf one = sti_mtf(spikes(false)), two = sti_mtf(spikes(true));
        check("both computed (1 = yes)", one.ok && two.ok ? 1 : 0, 1, 0);
        if (one.ok && two.ok)
            for (int k = 2; k < kStiBands; ++k)
                for (int j : {3, 5}) {
                    const double f = sti_mod_hz(j);
                    char name[120];
                    std::snprintf(name, sizeof(name),
                                  "octave %d, F = %.2f Hz: the pair's transfer, one spike's x |cos(pi F tau)|",
                                  k + 1, f);
                    check(name, two.m[k][j], one.m[k][j] * std::fabs(std::cos(kPi * f * tau)), 2e-3);
                }
    }

    if (argc > 1) {
        std::printf("AIJ benchmark A-21's impulse response (%s) through the whole chain\n", argv[1]);
        std::FILE* f = std::fopen(argv[1], "rb");
        std::vector<float> x(288000);
        const size_t got = f ? std::fread(x.data(), sizeof(float), x.size(), f) : 0;
        if (f) std::fclose(f);
        check("the file's 288000 samples read", static_cast<double>(got), 288000, 0);
        if (got == x.size()) {
            FraImpulse a = {};
            a.run = 21;
            a.sample_rate = 48000;
            a.excitation = 6;
            a.samples = x;
            a.first_frame = 0;
            a.end_frame = static_cast<int64_t>(x.size());
            a.peak_frame = -1;  // found by the search
            const StiMtf am = sti_mtf(a);
            for (int k = 0; k < kStiBands; ++k) {
                char name[80];
                std::snprintf(name, sizeof(name), "octave %d: MTF at 0.63 Hz against Step 3", k + 1);
                check(name, am.m[k][0], kA21Mtf[0][k], 0.01);
            }
            const StiResult ar = sti_result(am, a21_levels());
            std::printf("    (MTI %.4f %.4f %.4f %.4f %.4f %.4f %.4f)\n", ar.mti[0], ar.mti[1], ar.mti[2], ar.mti[3],
                        ar.mti[4], ar.mti[5], ar.mti[6]);
            check("STI against A-21's 0.311", ar.sti, 0.311, 0.005);
        }
    } else {
        std::printf("AIJ benchmark A-21's impulse response: not given (sti_check <a21.fb>), skipped\n");
    }

    std::printf("the octave meter: a sine of peak 0.5 at 1 kHz, 2 s at 48 kHz\n");
    {
        StiBandMeter b;
        sti_meter_init(&b, kFs, 0.25 * kFs);
        std::vector<float> s(static_cast<size_t>(2 * kFs));
        for (size_t i = 0; i < s.size(); ++i) s[i] = static_cast<float>(0.5 * std::sin(2.0 * kPi * 1000.0 * i / kFs));
        sti_meter_add(&b, s.data(), s.size() / 2, 1);
        sti_meter_add(&b, s.data() + s.size() / 2, s.size() / 2, 1);
        double lv[kStiBands];
        check("levels given (1 = yes)", sti_meter_levels(b, lv) ? 1 : 0, 1, 0);
        check("1 kHz octave: 20 log10 0.5 dB re a full-scale sine", lv[3], 20.0 * std::log10(0.5), 0.02);
        check("2 kHz octave: at least 50 dB under (1 = yes)", lv[4] < lv[3] - 50.0 ? 1 : 0, 1, 0);
        check("500 Hz octave: at least 50 dB under (1 = yes)", lv[2] < lv[3] - 50.0 ? 1 : 0, 1, 0);
    }

    std::printf("the levels from the settings, and fra_sti in the poll\n");
    {
        static std::vector<std::string> sent;
        gw_init(30.0);
        gw_lock();
        StiLevels lv;
        std::string sp, ns, note;
        bool ok = sti_levels_current(0, &lv, &sp, &ns, &note);
        check("defaults: usable (1 = yes)", ok ? 1 : 0, 1, 0);
        check("defaults: the speech is Table A.4 at 60 dB(A), 125 Hz", lv.speech_db[0], 57.5, 1e-12);
        check("defaults: 8 kHz", lv.speech_db[6], 36.0, 1e-12);
        check("defaults: no noise, absolute (2 = absolute and no noise)",
              (lv.absolute ? 1 : 0) + (lv.has_noise ? 0 : 1), 2, 0);
        handle(R"({"type":"sti","action":"settings","speech":{"source":"typed","typed_db":[60,61,62,63,64,65,66]},)"
               R"("noise":{"source":"typed","typed_db":[40,41,42,43,44,45,46]}})");
        ok = sti_levels_current(0, &lv, &sp, &ns, &note);
        check("typed: usable (1 = yes)", ok ? 1 : 0, 1, 0);
        check("typed: speech 2 kHz", lv.speech_db[4], 64.0, 1e-12);
        check("typed: noise 2 kHz", lv.noise_db[4], 44.0, 1e-12);
        handle(R"({"type":"sti","action":"settings","speech":{"source":"measured"},"noise":{"source":"measured"}})");
        ok = sti_levels_current(0, &lv, &sp, &ns, &note);
        check("measured, nothing measured yet: not usable (1 = refused)", ok ? 0 : 1, 1, 0);
        const double lk[kStiBands] = {-20, -21, -22, -23, -24, -25, -26};
        const double ln[kStiBands] = {-30, -31, -32, -33, -34, -35, -36};
        set_store_seven("speech", "measured_dbfs", lk);
        set_store_seven("noise", "measured_dbfs", ln);
        ok = sti_levels_current(0, &lv, &sp, &ns, &note);
        check("measured, uncalibrated: usable (1 = yes)", ok ? 1 : 0, 1, 0);
        check("measured, uncalibrated: not absolute (1 = relative)", lv.absolute ? 0 : 1, 1, 0);
        check("measured: the speech alone, 10 dB above the noise, 125 Hz", lv.speech_db[0],
              10.0 * std::log10(std::pow(10.0, -2.0) - std::pow(10.0, -3.0)), 1e-9);
        const double close[kStiBands] = {-30.05, -21, -22, -23, -24, -25, -26};
        set_store_seven("speech", "measured_dbfs", close);
        ok = sti_levels_current(0, &lv, &sp, &ns, &note);
        check("speech not above the noise at 125 Hz: refused (1 = refused)", ok ? 0 : 1, 1, 0);
        set_store_seven("speech", "measured_dbfs", lk);
        handle(R"({"type":"sti","action":"settings","noise":{"source":"typed"}})");
        ok = sti_levels_current(0, &lv, &sp, &ns, &note);
        check("measured speech without calibration beside typed noise: refused (1 = refused)", ok ? 0 : 1, 1, 0);
        handle(R"({"type":"sti","action":"settings","noise":{"source":"bogus"}})");
        check("an unknown noise source refused, the source kept (1 = typed)",
              jstr(jget(jget(G->store.root, "sti"), "noise"), "source", "") == "typed" ? 1 : 0, 1, 0);
        handle(R"({"type":"sti","action":"settings","speech":{"source":"curve","dba":66},"noise":{"source":"none"}})");

        // fra_sti through the poll, as room_acoustics_check drives fra_room
        gw_set_command_hook([](uint32_t code, uint32_t, const std::vector<double>&, const std::vector<int64_t>&,
                               const char*, CmdResult* out) {
            std::memset(out, 0, sizeof(*out));
            out->status = CS_DONE;
            if (code == CMD_FRA_STATUS) {
                out->results[0] = 11;
                out->results[1] = 3;
                out->results[2] = out->results[3] = 3;
                std::snprintf(out->reply, sizeof(out->reply), "Measurement complete.");
            }
        });
        fra_set_send_hook([](int, int, const std::string& text) { sent.push_back(text); });
        Result syn_fra = {};
        syn_fra.number = 1;
        syn_fra.h.channels = kFraRows;
        syn_fra.h.points = 1;
        syn_fra.h.sample_rate = kFs;
        FraResultInfo finfo = {11, -6.0, 0.07, 0.24, 12.5, 0, 0, -1, 1};
        std::memcpy(syn_fra.raw_header + 152, &finfo, sizeof(finfo));
        std::vector<float> fvals(kFraRows, std::numeric_limits<float>::quiet_NaN());
        fvals[0] = 1000.f;
        syn_fra.values.resize(fvals.size() * sizeof(float));
        std::memcpy(syn_fra.values.data(), fvals.data(), syn_fra.values.size());
        Result syn_imp = {};
        syn_imp.number = 1;
        syn_imp.h.channels = 1;
        syn_imp.h.points = static_cast<uint32_t>(imp.samples.size());
        syn_imp.h.sample_rate = kFs;
        ImpulseResultInfo iinfo = {11, -6.0, 20.0, 20000.0, 0.0, 0.0, imp.first_frame, imp.peak_frame, 0, 0, -1, 6,
                                   -6.0, 4, 0, 20.0f, 20000.0f};
        std::memcpy(syn_imp.raw_header + 152, &iinfo, sizeof(iinfo));
        syn_imp.values.resize(imp.samples.size() * sizeof(float));
        std::memcpy(syn_imp.values.data(), imp.samples.data(), syn_imp.values.size());
        sent.clear();
        fra_set_test_results(&syn_fra, &syn_imp);
        fra_poll_once_for_check();
        const auto index_of = [](const char* type) {
            for (size_t i = 0; i < sent.size(); ++i)
                if (sent[i].find(std::string("\"type\":\"") + type + "\"") != std::string::npos)
                    return static_cast<int>(i);
            return -1;
        };
        const int ir = index_of("fra_room"), is = index_of("fra_sti");
        check("poll: fra_sti sent after fra_room (1 = yes)", ir >= 0 && is > ir ? 1 : 0, 1, 0);
        yyjson_doc* doc = yyjson_read(fra_sti_json().data(), fra_sti_json().size(), 0);
        yyjson_val* o = doc ? yyjson_doc_get_root(doc) : nullptr;
        check("fra_sti: seven bands", o ? static_cast<double>(yyjson_arr_size(yyjson_obj_get(o, "bands"))) : 0, 7, 0);
        StiLevels l66;
        l66.has_speech = l66.absolute = true;
        for (int k = 0; k < kStiBands; ++k) l66.speech_db[k] = 66.0 + kStiSpeechDb[k];
        const StiResult want = sti_result(sti_mtf(imp), l66);
        check("fra_sti: the STI with the speech at 66 dB(A)", o ? yyjson_get_num(yyjson_obj_get(o, "sti")) : kNaN,
              want.sti, 1e-12);
        check("fra_sti: auditory terms applied (1 = yes)",
              o && yyjson_get_bool(yyjson_obj_get(o, "auditory_applied")) ? 1 : 0, 1, 0);
        if (doc) yyjson_doc_free(doc);
        sent.clear();
        fra_views_added(3, 1u << V_FRA);
        check("replay: fra_sti after fra_room (1 = yes)", index_of("fra_room") >= 0 &&
              index_of("fra_sti") > index_of("fra_room") ? 1 : 0, 1, 0);
        sent.clear();
        handle(R"({"type":"sti","action":"settings","speech":{"dba":60}})");
        check("a change of level sends fra_sti again (1 = yes)", index_of("fra_sti") >= 0 ? 1 : 0, 1, 0);
        fra_set_impulse_for_check(nullptr);
        check("an impulse forgotten forgets fra_sti (1 = empty)", fra_sti_json().empty() ? 1 : 0, 1, 0);

        // The levels are refused only while an FRA run goes on (aligning, measuring, analyzing): a run that ended keeps
        // its phase (complete, cancelled, failed), which once refused them too. No input stream here, so a level the
        // FRA lets through is refused for that instead.
        static int phase_now = 0;
        gw_set_command_hook([](uint32_t code, uint32_t, const std::vector<double>&, const std::vector<int64_t>&,
                               const char*, CmdResult* out) {
            std::memset(out, 0, sizeof(*out));
            out->status = CS_DONE;
            if (code == CMD_FRA_STATUS) {
                out->results[0] = 12;
                out->results[1] = phase_now;
            }
        });
        const char* const phases[7] = {"idle", "aligning", "measuring", "complete", "cancelled", "failed", "analyzing"};
        const bool runs[7] = {false, true, true, false, false, false, true};
        for (int ph = 0; ph < 7; ++ph) {
            phase_now = ph;
            fra_poll_once_for_check();
            handle(R"({"type":"sti","action":"measure","what":"speech"})");
            const bool refused = sti_levels_message().rfind("An FRA run is going", 0) == 0;
            char name[128];
            std::snprintf(name, sizeof(name), "FRA %s: the levels %s (1 = refused for the run)", fra_phase(),
                          runs[ph] ? "refused" : "not refused for it");
            check(name, refused ? 1 : 0, runs[ph] ? 1 : 0, 0);
            check(std::string("  the phase polled is ") + phases[ph] + " (1 = yes)",
                  std::strcmp(fra_phase(), phases[ph]) == 0 ? 1 : 0, 1, 0);
        }
        gw_set_command_hook(nullptr);
        gw_unlock();
    }

    std::printf("a measurement's page: the REST front end's wait and the replies' origin (plan Section 50.11)\n");
    {
        const std::filesystem::path dir = std::filesystem::temp_directory_path() /
                                          ("scm-sti-check-" + std::to_string(static_cast<long long>(mono_seconds() * 1e6)));
        std::error_code ec;
        std::filesystem::create_directories(dir, ec);
        const bool wav = write_noise_wav((dir / "noise.wav").string(), 48000, 2 * 48000);
        check("a 2 s WAV of noise in a data folder of its own (1 = written)", wav ? 1 : 0, 1, 0);
        gw_lock();
        request(7, R"({"type":"record","dir":")" + dir.generic_string() + R"("})");
        request(7, R"({"type":"sti","action":"settings","noise":{"source":"file","file":"noise.wav","file_channel":"1"}})");
        request(7, R"({"type":"sti","action":"measure","what":"file"})");
        std::string text;
        double tag = 0.0;
        state_reply("sti.status.measuring", &text, &tag);
        check("page 7's file measurement under way (1 = the state says file)", text == "file" ? 1 : 0, 1, 0);
        check("  going for page 7 (sti_levels_run_going)", sti_levels_run_going(7) ? 1 : 0, 1, 0);
        check("  not for page 8", sti_levels_run_going(8) ? 1 : 0, 0, 0);
        check("  the REST front end's wait holds for page 7 (remote_runs_going)", remote_runs_going(7) ? 1 : 0, 1, 0);
        request(8, R"({"type":"sti","action":"measure","what":"noise"})");
        state_reply("sti.status.message", &text, &tag);
        check("page 8's refusal while it runs (1 = the reply says so)", text == "A measurement is under way: cancel it first." ? 1 : 0,
              1, 0);
        check("  tagged with page 8, which asked (replies[\"sti.status.message\"])", tag, 8, 0);
        int passes = 0;
        for (; passes < 20 && sti_levels_run_going(7); ++passes) sti_levels_tick(0.0);  // the main loop's, no origin
        check("the file measured in passes of about a second (passes, at most 4)", passes, std::min(passes, 4), 0);
        check("  going no more", sti_levels_run_going(7) ? 1 : 0, 0, 0);
        state_reply("sti.status.message", &text, &tag);
        check("its end (1 = \"File's noise measured.\")", text == "File's noise measured." ? 1 : 0, 1, 0);
        check("  tagged with page 7, which started it, though the main loop's pass ended it", tag, 7, 0);
        gw_unlock();
        std::filesystem::remove_all(dir, ec);
    }

    std::printf("%d of %d checks failed\n", g_failed, g_count);
    return g_failed ? 1 : 0;
}
