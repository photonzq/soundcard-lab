r"""gateway/checks/sweep_harmonics_check.cpp, after sweepharm_noise_check.py: the noise added over the whole record, as a
room's noise is, instead of only while the sweep plays (deconvolution places each frequency's noise at the time the
sweep passed it, so that noise during the sweep alone leaves the end of the tail without its upper frequencies); the
5th harmonic's comparison with its floor over bands of 16 bins or more, where two independent readings of the same
noise agree within about 1 dB; the noiseless floor bound set at 6 dB under the smallest harmonic (-82.2 dBc), which
keeps that harmonic within 1 dB. Each replacement must occur exactly once. Argument: the repository root."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "gateway" / "checks" / "sweep_harmonics_check.cpp"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
REP = [
    ("""static FraImpulse deconvolve(const Sim& s, const std::vector<double>& y, int64_t delay, double before_s = -1.0) {""",
     """// With noise_sigma > 0, white Gaussian noise of that standard deviation (FS) is added over the whole record, as a
// room's noise is.
static FraImpulse deconvolve(const Sim& s, const std::vector<double>& y, int64_t delay, double before_s = -1.0,
                             double noise_sigma = 0.0) {"""),
    ("""    for (size_t i = 0; i < s.x.size(); ++i) {
        xr[static_cast<size_t>(before) + i] = s.x[i];
        yr[static_cast<size_t>(before + delay) + i] = y[i];
    }""",
     """    for (size_t i = 0; i < s.x.size(); ++i) {
        xr[static_cast<size_t>(before) + i] = s.x[i];
        yr[static_cast<size_t>(before + delay) + i] = y[i];
    }
    if (noise_sigma > 0.0) {
        std::mt19937 rng(12345);
        std::normal_distribution<double> gauss(0.0, noise_sigma);
        for (int64_t i = 0; i < record; ++i) yr[static_cast<size_t>(i)] += gauss(rng);
    }"""),
    ("""        // the smallest harmonic, the 5th, lies at -82.2 dBc: its floor without noise at least 20 dB under it
        check("noiseless: the highest floor of any harmonic, at most -102 dBc (dBc)", std::min(highest, -102.0), highest,
              0);
        // white noise added to the response, about 60 dB under the fundamental's level per band near 1 kHz
        std::vector<double> noisy = sim.y;
        std::mt19937 rng(12345);
        std::normal_distribution<double> gauss(0.0, 1e-3);
        for (double& v : noisy) v += gauss(rng);
        const SweepHarmonics hn = sweep_harmonics(deconvolve(sim, noisy, 1234), nullptr);""",
     """        // the smallest harmonic, the 5th, lies at -82.2 dBc: the floor without noise at least 6 dB under it keeps it
        // within 1 dB (10 log10(1 + 10^-0.6) = 0.97 dB); it reads within 0.1 dB above
        check("noiseless: the highest floor of any harmonic, at most -88.2 dBc (dBc)", std::min(highest, -88.2), highest,
              0);
        // white noise over the whole record, the floor near -68 dBc for the 2nd harmonic at 1 kHz (Eq. 151)
        const SweepHarmonics hn = sweep_harmonics(deconvolve(sim, sim.y, 1234, -1.0, 1e-3), nullptr);
        const double df_n = kFs / 32768.0;  // the transform of a window of 64.3 ms at 48 kHz"""),
    ("""            if (std::isfinite(h5.dbc[i]) && std::isfinite(h5.noise_dbc[i]) &&
                h5.noise_dbc[i] >= 20 * std::log10(exact_hd(5)) + 10)""",
     """            const double bins5 = 5 * hn.freq_hz[i] * (std::pow(2.0, 1.0 / 48) - std::pow(2.0, -1.0 / 48)) / df_n;
            if (std::isfinite(h5.dbc[i]) && std::isfinite(h5.noise_dbc[i]) && bins5 >= 16 &&
                h5.noise_dbc[i] >= 20 * std::log10(exact_hd(5)) + 10)"""),
    ("""        check("noise: the 5th, far under its floor, reads the floor: median |difference| (dB)", median(err5), 0, 2.0);""",
     """        // two independent readings of the same noise over 16 bins or more: each scatters by 4.3/sqrt(16) = 1.1 dB,
        // their difference by 1.5 dB, its median magnitude about 1 dB
        check("noise: the 5th, far under its floor, reads the floor over bands of 16 bins or more: median |difference| "
              "(dB)", median(err5), 0, 2.0);"""),
]
for a, b in REP:
    if s.count(a) != 1:
        raise SystemExit(f"not found once: {a[:70]!r}")
    s = s.replace(a, b)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited", p)
