r"""gateway/checks/sweep_harmonics_check.cpp: checks of the noise floor (Eq. 151) and of the window's cap (Eq. 146),
inserted before the poll's checks: the noise window found at the end of the tail; the floor of the noiseless
simulation far below the smallest harmonic; with white noise added to the response, a harmonic well above the floor
reading the power sum of its level and the floor, and one far below reading the floor; an 8 s sweep's window at the
cap of 100 ms. Each replacement must occur exactly once. Argument: the repository root.

    python sweepharm_noise_check.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "gateway" / "checks" / "sweep_harmonics_check.cpp"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
REP = [
    ("""#include <memory>
""",
     """#include <memory>
#include <random>
"""),
    ("""    std::printf("the poll: fra_impulse, then fra_harmonics, and their replay to a new subscriber\\n");""",
     """    std::printf("the noise floor (Eq. 151) and the window's cap (Eq. 146)\\n");
    {
        check("the noise window found at the end of the tail (1 = yes)", std::isfinite(h.noise_from_ms) ? 1 : 0, 1, 0);
        check("  it starts n = w + p before the impulse's end (ms)", h.noise_from_ms,
              1000.0 * static_cast<double>(imp.end_frame - std::llround(w * kFs) - std::llround(p * kFs)) / kFs, 1e-9);
        double highest = -1e9;
        for (const SweepHarmonic& hk : h.harmonics)
            for (double v : hk.noise_dbc)
                if (std::isfinite(v)) highest = std::max(highest, v);
        // the smallest harmonic, the 5th, lies at -82.2 dBc: its floor without noise at least 20 dB under it
        check("noiseless: the highest floor of any harmonic, at most -102 dBc (dBc)", std::min(highest, -102.0), highest,
              0);
        // white noise added to the response, about 60 dB under the fundamental's level per band near 1 kHz
        std::vector<double> noisy = sim.y;
        std::mt19937 rng(12345);
        std::normal_distribution<double> gauss(0.0, 1e-3);
        for (double& v : noisy) v += gauss(rng);
        const SweepHarmonics hn = sweep_harmonics(deconvolve(sim, noisy, 1234), nullptr);
        std::vector<double> err2, err5;
        for (size_t i = 0; i < hn.freq_hz.size(); ++i) {
            const SweepHarmonic &h2 = hn.harmonics[0], &h5 = hn.harmonics[3];
            if (std::isfinite(h2.dbc[i]) && std::isfinite(h2.noise_dbc[i]) && 2 * hn.freq_hz[i] <= 0.40 * kFs &&
                h2.noise_dbc[i] <= 20 * std::log10(exact_hd(2)) - 10) {
                const double expect = 10 * std::log10(exact_hd(2) * exact_hd(2) + std::pow(10.0, h2.noise_dbc[i] / 10));
                err2.push_back(std::fabs(h2.dbc[i] - expect));
            }
            if (std::isfinite(h5.dbc[i]) && std::isfinite(h5.noise_dbc[i]) &&
                h5.noise_dbc[i] >= 20 * std::log10(exact_hd(5)) + 10)
                err5.push_back(std::fabs(h5.dbc[i] - h5.noise_dbc[i]));
        }
        const auto median = [](std::vector<double> v) {
            if (v.empty()) return kNaN;
            std::sort(v.begin(), v.end());
            return v[v.size() / 2];
        };
        std::printf("    (2nd harmonic 10 dB or more above its floor at %zu frequencies; 5th 10 dB or more below at %zu)\\n",
                    err2.size(), err5.size());
        check("noise: frequencies where the 2nd stands 10 dB or more above its floor, at least 20", std::min<double>(
              static_cast<double>(err2.size()), 20), 20, 0);
        // the window's noise and the noise window are independent draws of the same noise: the band powers of 1/24 of
        // an octave scatter by about 1 dB, the reading is the power sum of the level and its window's noise
        check("noise: the 2nd against the power sum of its level and its floor, median |difference| (dB)", median(err2),
              0, 1.0);
        check("noise: frequencies where the 5th lies 10 dB or more under its floor, at least 20",
              std::min<double>(static_cast<double>(err5.size()), 20), 20, 0);
        check("noise: the 5th, far under its floor, reads the floor: median |difference| (dB)", median(err5), 0, 2.0);
        // the window's cap: an 8 s sweep would give w = 0.8 L ln(5/4) = 0.21 s
        const Sim long_sim = simulate(8.0);
        const SweepHarmonics hl = sweep_harmonics(deconvolve(long_sim, long_sim.y, 1234), nullptr);
        check("an 8 s sweep: L (s)", long_sim.L, 1.15, 1e-12);
        check("  its window at the cap, 100 ms (ms)", hl.window_ms, 100.0, 1e-9);
        check("  p = w/5 (ms)", hl.pre_ms, 20.0, 1e-9);
        int read = 0;
        double worst = 0.0;
        for (const SweepHarmonic& hk : hl.harmonics) worst = std::max(worst, worst_error(hl, hk, &read));
        check("  its levels against the polynomial's, largest |difference| over the harmonics (dB)", worst, 0, 0.2);
    }

    std::printf("the poll: fra_impulse, then fra_harmonics, and their replay to a new subscriber\\n");"""),
]
for a, b in REP:
    if s.count(a) != 1:
        raise SystemExit(f"not found once: {a[:70]!r}")
    s = s.replace(a, b)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited", p)
