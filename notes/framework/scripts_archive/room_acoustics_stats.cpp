// The scatter and the bias of room_acoustics()'s decay times and clarity over many independent rooms of the kind
// room_acoustics_check.cpp builds: T = 0.8 s exponential decay of Gaussian noise from 12 ms, a direct sound at 10 ms
// 20 dB above the reverberation's start, a floor 70 dB under it, 20 Hz to 20 kHz at 48 kHz, periodic-noise excitation.
// Per band (broadband and the octaves from 63 Hz to 8 kHz) it prints, for EDT, T20, T30 and a T30 fitted over the fixed
// window where the true decay lies between -5 and -35 dB: the mean, the relative bias, the standard deviation of one
// room (relative to T), the mean's standard error, (sd/T)^2, sd sqrt(B T)/T and bias B T, with B the band's width. For
// the broadband it prints the same for C50, C80, D50 and Ts against the exponential's exact values. Not a check: it
// always returns 0. Framework plan, Section 47, Table 109 and Figure 153.
//   room_acoustics_stats [rooms] [generator] [first seed]
//     rooms       default 1000 (about 0.045 s a room)
//     generator   0 Box-Muller on mt19937's raw outputs (the check's own, the same on every compiler; default),
//                 1 libstdc++'s std::normal_distribution (the polar method on generate_canonical), reproduced,
//                 2 the std::normal_distribution of the library this program is built with
//     first seed  default 20000; room k uses seeds first + 2k (the room) and first + 2k + 1 (the floor)
// To run it, copy it into gateway/checks under a name ending in _check.cpp (the build makes a target of each) and build
// that target.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <vector>

#include "fra.h"
#include "room_acoustics.h"

namespace {
constexpr double kFs = 48000.0, kPi = 3.14159265358979323846;

// A standard normal value from mt19937's raw 32-bit outputs (Box-Muller), the same on every compiler.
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

// libstdc++'s std::normal_distribution<double> on mt19937: the polar method on generate_canonical (two draws a value).
struct GccNormal {
    bool saved_ok = false;
    double saved = 0.0;
    static double canonical(std::mt19937& g) {
        const double a = static_cast<double>(g()), b = static_cast<double>(g());
        const double r = (a + b * 4294967296.0) / 18446744073709551616.0;
        return r >= 1.0 ? std::nextafter(1.0, 0.0) : r;
    }
    double operator()(std::mt19937& g) {
        if (saved_ok) {
            saved_ok = false;
            return saved;
        }
        double x, y, r2;
        do {
            x = 2.0 * canonical(g) - 1.0;
            y = 2.0 * canonical(g) - 1.0;
            r2 = x * x + y * y;
        } while (r2 > 1.0 || r2 == 0.0);
        const double m = std::sqrt(-2.0 * std::log(r2) / r2);
        saved = x * m;
        saved_ok = true;
        return y * m;
    }
};

int g_kind = 0;

// Noise of unit variance whose amplitude falls by 60 dB in T, as room_acoustics_check.cpp makes it (two normal values a
// sample: the decaying one and the floor's, here of standard deviation 0).
std::vector<double> decaying_noise(double T, double seconds, unsigned seed) {
    std::mt19937 rng(seed);
    PortableNormal p;
    GccNormal q;
    std::normal_distribution<double> nd(0.0, 1.0);
    const auto draw = [&]() { return g_kind == 0 ? p(rng) : g_kind == 1 ? q(rng) : nd(rng); };
    const auto n = static_cast<size_t>(seconds * kFs);
    std::vector<double> h(n);
    for (size_t i = 0; i < n; ++i) {
        const double v = draw();
        (void)draw();
        h[i] = v * std::pow(10.0, -3.0 * (static_cast<double>(i) / kFs) / T);
    }
    return h;
}

struct Acc {
    double s1 = 0, s2 = 0;
    int n = 0;
    void add(double v) {
        s1 += v;
        s2 += v * v;
        ++n;
    }
    double mean() const { return s1 / n; }
    double sd() const { return std::sqrt(std::max(0.0, s2 / n - mean() * mean())); }
};
}  // namespace

int main(int argc, char** argv) {
    const int rooms = argc > 1 ? std::atoi(argv[1]) : 1000;
    g_kind = argc > 2 ? std::atoi(argv[2]) : 0;
    const unsigned first = argc > 3 ? static_cast<unsigned>(std::atoi(argv[3])) : 20000u;
    const double T = 0.8, a = 6.0 * std::log(10.0) / T;
    const double exact[4] = {10.0 * std::log10(std::exp(0.05 * a) - 1.0), 10.0 * std::log10(std::exp(0.08 * a) - 1.0),
                             1.0 - std::exp(-0.05 * a), 1000.0 / a};
    const size_t rev = 4800 + static_cast<size_t>(0.012 * kFs);
    FraImpulse imp = {};
    imp.run = 1;
    imp.low_hz = 20;
    imp.high_hz = 20000;
    imp.sample_rate = static_cast<int32_t>(kFs);
    imp.excitation = 2;
    imp.first_frame = -4800;
    const size_t n = rev + static_cast<size_t>(2.5 * kFs);
    imp.end_frame = static_cast<int64_t>(n) - 4800;
    imp.peak_frame = 480;
    imp.samples.assign(n, 0.0f);
    // the true curve: the reverberation from 2 ms after the start (the direct sound) at -5 dB 66.7 ms later and at
    // -35 dB 466.7 ms later (the direct sound's 0.15 dB at the top neglected); decay_db holds the curve every 5 ms
    const size_t w0 = 14, w1 = 94;  // 70 ms to 470 ms after the start
    std::vector<std::vector<Acc>> acc(4, std::vector<Acc>(9));
    std::vector<Acc> clar(4);
    std::vector<double> width(9, 0.0);
    for (int k = 0; k < rooms; ++k) {
        const std::vector<double> room = decaying_noise(T, 2.5, first + 2 * k),
                                  fl = decaying_noise(1e9, 2.62, first + 2 * k + 1);
        for (size_t i = 0; i < n; ++i)
            imp.samples[i] = static_cast<float>(std::pow(10.0, -3.5) * fl[i % fl.size()] + (i >= rev ? room[i - rev] : 0.0));
        imp.samples[4800 + 480] = 10.0f;
        const RoomResult r = room_acoustics(imp);
        for (size_t b = 0; b < 9 && b < r.bands.size(); ++b) {
            const RoomBand& rb = r.bands[b];
            width[b] = rb.high_hz - rb.low_hz;
            double fixed = std::nan("");
            if (rb.decay_db.size() > w1) {
                double st = 0, sy = 0, stt = 0, sty = 0, m = 0;
                for (size_t i = w0; i <= w1; ++i) {
                    const double t = 0.005 * static_cast<double>(i);
                    st += t;
                    sy += rb.decay_db[i];
                    stt += t * t;
                    sty += t * rb.decay_db[i];
                    m += 1;
                }
                fixed = -60.0 / ((m * sty - st * sy) / (m * stt - st * st));
            }
            const double v[4] = {rb.edt_s, rb.t20_s, rb.t30_s, fixed};
            for (int q = 0; q < 4; ++q)
                if (std::isfinite(v[q])) acc[q][b].add(v[q]);
            if (b == 0) {
                const double c[4] = {rb.c50_db, rb.c80_db, rb.d50, rb.ts_ms};
                for (int q = 0; q < 4; ++q)
                    if (std::isfinite(c[q])) clar[q].add(c[q]);
            }
        }
    }
    const char* what[4] = {"EDT", "T20", "T30", "T30 fitted over the fixed window where the true decay is -5 to -35 dB"};
    const char* band[9] = {"broadband", "63", "125", "250", "500", "1k", "2k", "4k", "8k"};
    std::printf("generator %d (0 portable, 1 libstdc++'s, 2 this library's), %d rooms from seed %u, T = %.2f s\n", g_kind,
                rooms, first, T);
    std::printf("per band: n, mean (s), relative bias, sd of one room / T, standard error / T, (sd/T)^2, sd sqrt(BT)/T, "
                "bias BT, B (Hz)\n");
    for (int q = 0; q < 4; ++q) {
        std::printf("%s\n", what[q]);
        for (size_t b = 0; b < 9; ++b) {
            const Acc& x = acc[q][b];
            const double m = x.mean(), sd = x.sd(), bias = (m - T) / T, rs = sd / T, bt = width[b] * T;
            std::printf("  %-9s %4d %.4f %+.4f %.4f %.4f %.5f %.3f %.3f %.0f\n", band[b], x.n, m, bias, rs,
                        rs / std::sqrt(x.n), rs * rs, rs * std::sqrt(bt), bias * bt, width[b]);
        }
    }
    const char* cname[4] = {"C50 (dB)", "C80 (dB)", "D50", "Ts (ms)"};
    std::printf("broadband clarity: n, mean, exact, bias, sd of one room, standard error\n");
    for (int q = 0; q < 4; ++q)
        std::printf("  %-9s %4d %.4f %.4f %+.4f %.4f %.4f\n", cname[q], clar[q].n, clar[q].mean(), exact[q],
                    clar[q].mean() - exact[q], clar[q].sd(), clar[q].sd() / std::sqrt(clar[q].n));
    return 0;
}
