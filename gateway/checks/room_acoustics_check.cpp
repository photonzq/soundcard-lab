// Checks of the room-acoustic parameters (room_acoustics.h; interfaces.md, Section 13.4; framework plan, Section 47).
// A synthetic room: Gaussian noise whose energy decays by 60 dB in T, for which the reverberation times are T and the
// clarity, definition and centre time follow exactly from the exponential, a = 6 ln 10 / T: C80 = 10 log10(e^(0.08 a)
// - 1), C50 alike, D50 = 1 - e^(-0.05 a), Ts = 1/a. Checked: the decay without noise; the same decay over a noise
// floor, which Lundeby's truncation and compensation must undo; too little dynamic range for T30 and T20; a record that
// ends before the noise; a full impulse with a direct sound: its start, its octave bands, each with the room's T, and
// a sweep's end at the tail; a direct sound as strong as the reverberation, counted in every octave's D50 as in the
// broadband's (plan Section 109); the message's fields; the poll's order and replay. Each check prints ok or FAIL, its
// name, value, reference, error and tolerance. The noise is the same on every compiler (PortableNormal), and each statistical
// tolerance is |bias| + 4 standard deviations from 1000 independent rooms (kT30Bias and the rest below), so that a
// correct analysis passes with any rooms, not only with these.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <random>
#include <string>
#include <vector>

#include "engine_link.h"
#include "fra.h"
#include "fra_calc.h"
#include "gw.h"
#include "modules.h"
#include "results_layout.h"
#include "room_acoustics.h"
#include "server.h"

static int g_failed = 0, g_count = 0;
static const double kNaN = std::numeric_limits<double>::quiet_NaN();

static void check(const std::string& name, double value, double reference, double tol) {
    const double err = std::fabs(value - reference);
    const bool ok = err <= tol || (std::isnan(value) && std::isnan(reference));
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value %.10g, reference %.10g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name.c_str(),
                value, reference, err, tol);
}

static void check_text(const std::string& name, const std::string& value, const std::string& reference) {
    const bool ok = value == reference;
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value \"%s\", reference \"%s\"\n", ok ? "ok  " : "FAIL", name.c_str(), value.c_str(),
                reference.c_str());
}

static const double kFs = 48000.0, kPi = 3.14159265358979323846;

// A standard normal value from mt19937's raw 32-bit outputs (Box-Muller). Not std::normal_distribution: its algorithm
// is each library's own (libstdc++'s polar method and MSVC's give different values from the same seed), so the rooms,
// and whether a statistical check passed, differed between compilers (framework plan, Section 47).
struct PortableNormal {
    bool have = false;
    double next = 0.0;
    double operator()(std::mt19937& g) {
        if (have) {
            have = false;
            return next;
        }
        const double u1 = (static_cast<double>(g()) + 0.5) / 4294967296.0;  // in (0, 1)
        const double u2 = (static_cast<double>(g()) + 0.5) / 4294967296.0;
        const double r = std::sqrt(-2.0 * std::log(u1));
        next = r * std::sin(2.0 * kPi * u2);
        have = true;
        return r * std::cos(2.0 * kPi * u2);
    }
};

// One room's bias and standard deviation over 1000 independent rooms of the kind the full impulse below builds
// (notes/framework/scripts_archive/room_acoustics_stats.cpp, seeds from 20000; framework plan, Section 47, Table 110):
// T30 relative to T for the broadband and the octaves from 63 Hz to 8 kHz; the broadband's C50 (dB), C80 (dB), D50 and
// Ts (ms) against the exponential's exact values (their bias is the direct sound's: 3.6 % of the energy, 2 ms early).
static const double kT30Bias[9] = {0.0002, 0.0254, 0.0143, 0.0043, 0.0033, 0.0026, 0.0005, 0.0005, 0.0004};
static const double kT30Sd[9] = {0.0041, 0.0836, 0.0594, 0.0429, 0.0301, 0.0210, 0.0145, 0.0106, 0.0076};
static const double kClarBias[4] = {0.0139, 0.0091, 0.0008, -0.1073};
static const double kClarSd[4] = {0.1515, 0.1281, 0.0085, 0.7306};
static const char* const kBandName[9] = {"broadband", "63 Hz octave", "125 Hz octave", "250 Hz octave", "500 Hz octave",
                                         "1 kHz octave", "2 kHz octave", "4 kHz octave", "8 kHz octave"};

// A statistical check's tolerance: |bias| + 4 standard deviations of the mean of `rooms` rooms (sd / sqrt(rooms)).
static double stat_tol(double bias, double sd, int rooms) { return std::fabs(bias) + 4.0 * sd / std::sqrt(rooms); }

// Noise of unit variance whose amplitude falls by 60 dB in T (energy as 10^(-6 t / T)), over `seconds`, plus white
// noise of the standard deviation `floor`.
static std::vector<double> decaying_noise(double T, double seconds, double floor, unsigned seed) {
    std::mt19937 rng(seed);
    PortableNormal g;
    const auto n = static_cast<size_t>(seconds * kFs);
    std::vector<double> h(n);
    for (size_t i = 0; i < n; ++i) {
        const double t = static_cast<double>(i) / kFs;
        h[i] = g(rng) * std::pow(10.0, -3.0 * t / T) + floor * g(rng);
    }
    return h;
}

static std::vector<double> squared(const std::vector<double>& h) {
    std::vector<double> e(h.size());
    for (size_t i = 0; i < h.size(); ++i) e[i] = h[i] * h[i];
    return e;
}

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);  // every line out before a crash
    const double T = 0.8, a = 6.0 * std::log(10.0) / T;
    const double c80 = 10.0 * std::log10(std::exp(0.08 * a) - 1.0), c50 = 10.0 * std::log10(std::exp(0.05 * a) - 1.0);
    const double d50 = 1.0 - std::exp(-0.05 * a), ts = 1000.0 / a;

    std::printf("an exponential decay of T = 0.8 s without noise (2.5 s at 48 kHz)\n");
    {
        const RoomBand b = room_band(squared(decaying_noise(T, 2.5, 0.0, 1)), kFs, kFs / 2.0, 5.0);
        check("EDT (s)", b.edt_s, T, 0.04);
        check("T20 (s)", b.t20_s, T, 0.02);
        check("T30 (s)", b.t30_s, T, 0.016);
        check("T30's fit: correlation coefficient, at most -0.999", std::max(b.r_t30, -0.999), -0.999, 0);
        check("C50 (dB)", b.c50_db, c50, stat_tol(kClarBias[0], kClarSd[0], 1));
        check("C80 (dB)", b.c80_db, c80, stat_tol(kClarBias[1], kClarSd[1], 1));
        check("D50", b.d50, d50, stat_tol(kClarBias[2], kClarSd[2], 1));
        check("Ts (ms)", b.ts_ms, ts, stat_tol(kClarBias[3], kClarSd[3], 1));
        check("curvature (%), a straight decay", b.curvature_pct, 0.0, 3.0);
    }

    std::printf("the same decay over a noise floor 60 dB under its start: Lundeby's truncation and compensation\n");
    {
        const RoomBand b = room_band(squared(decaying_noise(T, 2.5, 1e-3, 2)), kFs, kFs / 2.0, 5.0);
        std::printf("    (INR %.1f dB, crossing at %.0f ms)\n", b.inr_db, b.crossing_ms);
        check("INR (dB), the floor 60 dB under the start", b.inr_db, 60.0, 3.0);
        check("crossing (ms), where the decay meets the floor: 60 dB in T", b.crossing_ms, 1000.0 * T, 120.0);
        check("T20 (s)", b.t20_s, T, 0.024);
        check("T30 (s)", b.t30_s, T, 0.04);
        check("C80 (dB)", b.c80_db, c80, stat_tol(kClarBias[1], kClarSd[1], 1));
        check("Ts (ms)", b.ts_ms, ts, std::max(3.0, stat_tol(kClarBias[3], kClarSd[3], 1)));
        // without the truncation the floor's energy would lengthen the decay's tail: the naive integral's T30
        std::vector<double> e = squared(decaying_noise(T, 2.5, 1e-3, 2));
        std::vector<double> E(e.size());
        double acc = 0.0;
        for (size_t i = e.size(); i-- > 0;) {
            acc += e[i];
            E[i] = acc;
        }
        size_t i5 = 0, i35 = 0;
        while (i5 < E.size() && 10 * std::log10(E[i5] / E[0]) > -5) ++i5;
        i35 = i5;
        while (i35 < E.size() && 10 * std::log10(E[i35] / E[0]) > -35) ++i35;
        const double naive = 3.0 * (static_cast<double>(i35 - i5) / kFs) / 1.5;  // 30 dB in (i35 - i5) / fs
        std::printf("    (the naive integral's T30 would be about %.3f s)\n", naive);
        check("the naive integral overestimates T30 by more than Lundeby's error (1 = yes)",
              (naive - T) > std::fabs(b.t30_s - T) ? 1 : 0, 1, 0);
    }

    std::printf("too little dynamic range: a floor 30 dB under the start\n");
    {
        const RoomBand b = room_band(squared(decaying_noise(T, 2.5, std::pow(10.0, -1.5), 3)), kFs, kFs / 2.0, 5.0);
        check("INR (dB)", b.inr_db, 30.0, 3.0);
        check("EDT still given (1 = yes)", std::isfinite(b.edt_s) ? 1 : 0, 1, 0);
        check("EDT (s)", b.edt_s, T, 0.08);
        check("no T20 (1 = none)", std::isnan(b.t20_s) ? 1 : 0, 1, 0);
        check("no T30 (1 = none)", std::isnan(b.t30_s) ? 1 : 0, 1, 0);
        check_text("the note", b.note, "INR under 35 dB: no T20; INR under 45 dB: no T30");
    }

    std::printf("a record that ends before the decay reaches the noise (0.6 s of T = 0.8 s, no noise)\n");
    {
        const RoomBand b = room_band(squared(decaying_noise(T, 0.6, 0.0, 4)), kFs, kFs / 2.0, 5.0);
        check("the note says so (1 = yes)",
              b.note.find("the decay does not reach the noise inside the record") == 0 ? 1 : 0, 1, 0);
    }

    std::printf("a full impulse: a direct sound at 10 ms, then the room (T = 0.8 s), a floor 70 dB down, 20 Hz to 20 kHz\n");
    FraImpulse imp = {};
    {
        // 100 ms before the origin, the direct sound at 10 ms (frame 480) 20 dB above the reverberation's start, the
        // reverberation from 12 ms, and a floor 70 dB under it over the whole record
        const size_t pre = 4800, rev = 4800 + static_cast<size_t>(0.012 * kFs);
        const std::vector<double> room = decaying_noise(T, 2.5, 0.0, 5), floor = decaying_noise(1e9, 2.62, 0.0, 6);
        std::vector<double> h(rev + room.size());
        for (size_t i = 0; i < h.size(); ++i)
            h[i] = std::pow(10.0, -3.5) * floor[i % floor.size()] + (i >= rev ? room[i - rev] : 0.0);
        (void)pre;
        imp.run = 11;
        imp.low_hz = 20;
        imp.high_hz = 20000;
        imp.sample_rate = static_cast<int32_t>(kFs);
        imp.excitation = 2;  // periodic noise: the whole record is analysed
        imp.first_frame = -4800;
        imp.end_frame = static_cast<int64_t>(h.size()) - 4800;
        imp.samples.assign(h.size(), 0.0f);
        for (size_t i = 0; i < h.size(); ++i) imp.samples[i] = static_cast<float>(h[i]);
        const size_t direct = 4800 + 480;
        imp.samples[direct] = 10.0f;
        imp.peak_frame = 480;
        const RoomResult r = room_acoustics(imp);
        check("computed (1 = yes)", r.ok ? 1 : 0, 1, 0);
        check("the start (ms): the direct sound at 10 ms", r.start_ms, 10.0, 1e-9);
        check("bands: broadband and the eight octaves from 63 Hz to 8 kHz", static_cast<double>(r.bands.size()), 9, 0);
        if (r.bands.size() == 9) {
            check_text("the first is the broadband", r.bands[0].label, "broadband");
            check_text("the octaves' labels", r.bands[1].label + " " + r.bands[8].label, "63 8k");
            check("the 1 kHz octave's centre (Hz)", r.bands[5].centre_hz, 1000.0, 1e-9);
            check("its edges' ratio, 10^0.3 (an octave in base ten)", r.bands[5].high_hz / r.bands[5].low_hz,
                  std::pow(10.0, 0.3), 1e-12);
            // one room: each band within its bias and 4 standard deviations (one room's T30 scatters by about
            // 0.50 / sqrt(B T): 8 % at 63 Hz, 0.8 % at 8 kHz)
            for (size_t k = 0; k < 9; ++k)
                check(std::string("T30 of the ") + kBandName[k] + ", one room (s)", r.bands[k].t30_s, T,
                      T * stat_tol(kT30Bias[k], kT30Sd[k], 1));
            check("each band's decay curve every 5 ms from 0 dB (the first value)", r.bands[5].decay_db.empty() ? kNaN :
                  r.bands[5].decay_db[0], 0.0, 1e-9);
        }
        check_text("no message", r.message, "");
        FraImpulse sweep = imp;
        sweep.excitation = 0;
        sweep.tail_s = 2.0;
        check("a sweep's end at the tail, 2 s after the origin (ms)", room_acoustics(sweep).end_ms, 2000.0, 1e-9);
        FraImpulse narrow = imp;
        narrow.low_hz = 900;
        narrow.high_hz = 1300;
        const RoomResult rn = room_acoustics(narrow);
        check("a band narrower than any octave: the broadband only", static_cast<double>(rn.bands.size()), 1, 0);
        check_text("  and the message", rn.message, "No octave band lies inside the band measured; widen the sweep's band.");
        FraImpulse partial = imp;
        partial.partial = true;
        check("a partial impulse: not computed (1 = none)", room_acoustics(partial).ok ? 0 : 1, 1, 0);
        FraImpulse zero = imp;
        std::fill(zero.samples.begin(), zero.samples.end(), 0.0f);
        const RoomResult rz = room_acoustics(zero);
        check("an all-zero impulse: ok with no bands and a message (1 = yes)",
              rz.ok && rz.bands.empty() && !rz.message.empty() ? 1 : 0, 1, 0);
        // a short decay whose crossing lies under 80 ms still gives D50, Ts and C50
        const RoomBand short_b = room_band(squared(decaying_noise(0.08, 0.5, 1e-3, 7)), kFs, kFs / 2.0, 5.0);
        check("short decay (< 80 ms crossing): D50, Ts and C50 still finite (1 = yes)",
              std::isfinite(short_b.d50) && std::isfinite(short_b.ts_ms) && std::isfinite(short_b.c50_db) ? 1 : 0, 1, 0);
    }

    // The octaves are filtered backward, which moves the direct sound's band energy before the start; it is counted
    // there (framework_plan.md, Section 109). A direct sound as strong as the whole reverberation makes D50 about
    // (1 + s)/2, s the reverberation's early share, in the broadband and in every octave alike (both spectra are flat);
    // without the direct sound an octave's D50 would fall to about s, some 0.25 lower.
    std::printf("the direct sound counted in the octaves: its energy equal to the reverberation's "
                "(plan Section 109)\n");
    {
        const size_t pre = 4800, rev = pre + static_cast<size_t>(0.012 * kFs);
        const std::vector<double> room = decaying_noise(T, 2.5, 0.0, 8), floor = decaying_noise(1e9, 2.62, 0.0, 9);
        double er = 0.0;
        for (double v : room) er += v * v;
        std::vector<double> h(rev + room.size());
        for (size_t i = 0; i < h.size(); ++i)
            h[i] = std::pow(10.0, -3.5) * floor[i % floor.size()] + (i >= rev ? room[i - rev] : 0.0);
        h[pre] = std::sqrt(er);  // the direct sound at the origin, its energy that of the reverberation
        FraImpulse d = {};
        d.run = 12;
        d.low_hz = 20;
        d.high_hz = 20000;
        d.sample_rate = static_cast<int32_t>(kFs);
        d.excitation = 2;  // periodic noise: the whole record is analysed
        d.first_frame = -static_cast<int64_t>(pre);
        d.end_frame = static_cast<int64_t>(h.size() - pre);
        d.samples.assign(h.size(), 0.0f);
        for (size_t i = 0; i < h.size(); ++i) d.samples[i] = static_cast<float>(h[i]);
        d.peak_frame = 0;
        const RoomResult r = room_acoustics(d);
        check("bands: broadband and the eight octaves", static_cast<double>(r.bands.size()), 9, 0);
        if (r.bands.size() == 9) {
            std::printf("    (broadband D50 %.3f; 2 to 8 kHz: %.3f %.3f %.3f)\n", r.bands[0].d50, r.bands[6].d50,
                        r.bands[7].d50, r.bands[8].d50);
            for (size_t k = 6; k < 9; ++k)
                check(std::string("D50 of the ") + kBandName[k] + " against the broadband's", r.bands[k].d50,
                      r.bands[0].d50, 0.06);
        }
    }

    std::printf("32 independent rooms: each band's mean T30 and the broadband's mean clarity (a bias survives the mean)\n");
    {
        const int rooms = 32;
        std::vector<double> sum(9, 0.0), clar(4, 0.0);
        for (int s = 0; s < rooms; ++s) {
            const size_t rev = 4800 + static_cast<size_t>(0.012 * kFs);
            const std::vector<double> room = decaying_noise(T, 2.5, 0.0, 100 + s), fl = decaying_noise(1e9, 2.62, 0.0, 200 + s);
            FraImpulse x = imp;
            for (size_t i = 0; i < x.samples.size(); ++i)
                x.samples[i] = static_cast<float>(std::pow(10.0, -3.5) * fl[i % fl.size()] + (i >= rev ? room[i - rev] : 0.0));
            x.samples[4800 + 480] = 10.0f;
            const RoomResult r = room_acoustics(x);
            for (size_t k = 0; k < 9 && k < r.bands.size(); ++k) sum[k] += r.bands[k].t30_s / rooms;
            if (!r.bands.empty()) {
                const RoomBand& b0 = r.bands[0];
                clar[0] += b0.c50_db / rooms;
                clar[1] += b0.c80_db / rooms;
                clar[2] += b0.d50 / rooms;
                clar[3] += b0.ts_ms / rooms;
            }
        }
        for (size_t k = 0; k < 9; ++k)
            check(std::string("mean T30 of the ") + kBandName[k] + " (s)", sum[k], T,
                  T * stat_tol(kT30Bias[k], kT30Sd[k], rooms));
        check("mean C50 of the broadband (dB)", clar[0], c50, stat_tol(kClarBias[0], kClarSd[0], rooms));
        check("mean C80 of the broadband (dB)", clar[1], c80, stat_tol(kClarBias[1], kClarSd[1], rooms));
        check("mean D50 of the broadband", clar[2], d50, stat_tol(kClarBias[2], kClarSd[2], rooms));
        check("mean Ts of the broadband (ms)", clar[3], ts, stat_tol(kClarBias[3], kClarSd[3], rooms));
    }

    std::printf("the message fra_room\n");
    {
        const RoomResult r = room_acoustics(imp);
        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        const std::string text = json_text(d, room_acoustics_json(d, r));
        yyjson_mut_doc_free(d);
        yyjson_doc* doc = yyjson_read(text.data(), text.size(), 0);
        yyjson_val* o = doc ? yyjson_doc_get_root(doc) : nullptr;
        check("parses (1 = yes)", o != nullptr ? 1 : 0, 1, 0);
        if (o != nullptr) {
            check_text("type", yyjson_get_str(yyjson_obj_get(o, "type")), "fra_room");
            check("run", static_cast<double>(yyjson_get_int(yyjson_obj_get(o, "run"))), 11, 0);
            yyjson_val* bands = yyjson_obj_get(o, "bands");
            check("bands: 9", static_cast<double>(yyjson_arr_size(bands)), 9, 0);
            yyjson_val* b1k = yyjson_arr_get(bands, 5);
            check("the 1 kHz band's T30 as computed (s)", yyjson_get_num(yyjson_obj_get(b1k, "t30_s")), r.bands[5].t30_s,
                  1e-9);
            check("its decay curve's length", static_cast<double>(yyjson_arr_size(yyjson_obj_get(b1k, "decay_db"))),
                  static_cast<double>(r.bands[5].decay_db.size()), 0);
            check("decay_step_ms", yyjson_get_num(yyjson_obj_get(o, "decay_step_ms")), 5.0, 0);
        }
        yyjson_doc_free(doc);
    }

    std::printf("the poll: fra_room after fra_impulse, and its replay\n");
    {
        static std::vector<std::string> sent;
        gw_init(30.0);
        gw_lock();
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
        ImpulseResultInfo iinfo = {11, -6.0, 20.0, 20000.0, 0.0, 0.0, imp.first_frame, imp.peak_frame, 0, 0, -1, 2,
                                   -6.0, 4, 0, 20.0f, 20000.0f};
        std::memcpy(syn_imp.raw_header + 152, &iinfo, sizeof(iinfo));
        syn_imp.values.resize(imp.samples.size() * sizeof(float));
        std::memcpy(syn_imp.values.data(), imp.samples.data(), syn_imp.values.size());
        sent.clear();
        fra_set_test_results(&syn_fra, &syn_imp);
        fra_poll_once_for_check();
        const auto index_of = [](const char* type) {
            for (size_t i = 0; i < sent.size(); ++i)
                if (sent[i].find(std::string("\"type\":\"") + type + "\"") != std::string::npos) return static_cast<int>(i);
            return -1;
        };
        const int ii = index_of("fra_impulse"), ir = index_of("fra_room");
        check("poll: fra_room sent after fra_impulse (1 = yes)", ii >= 0 && ir > ii ? 1 : 0, 1, 0);
        check("poll: the room's result kept (1 = yes)", fra_room_json().empty() ? 0 : 1, 1, 0);
        sent.clear();
        fra_views_added(3, 1u << V_FRA);
        check("replay: fra_room after fra_impulse (1 = yes)", index_of("fra_impulse") >= 0 &&
              index_of("fra_room") > index_of("fra_impulse") ? 1 : 0, 1, 0);
        fra_set_impulse_for_check(nullptr);
        check("an impulse forgotten forgets the room's result (1 = empty)", fra_room_json().empty() ? 1 : 0, 1, 0);
        gw_unlock();
    }

    std::printf("%d of %d checks failed\n", g_failed, g_count);
    return g_failed ? 1 : 0;
}
