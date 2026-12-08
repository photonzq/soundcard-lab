#include <string>
#include "fra.h"
#include "nco.h"
#include "xspectrum.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <vector>

int main(int argc, char** argv) {
    constexpr double pi = 3.14159265358979323846;
    constexpr uint32_t fs = 48000;
    if (argc == 5) {
        const auto count = static_cast<uint32_t>(std::stoul(argv[1]));
        uint32_t nfft = 1;
        while (nfft < 2 * count) nfft *= 2;
        std::vector<float> x(count), y(count);
        std::ifstream xf(argv[2], std::ios::binary), yf(argv[3], std::ios::binary);
        if (!xf.read(reinterpret_cast<char*>(x.data()), count * sizeof(float)) ||
            !yf.read(reinterpret_cast<char*>(y.data()), count * sizeof(float))) return 1;
        std::vector<double> ir(nfft), h(nfft + 2);
        if (!fra_sweep_deconvolve(x.data(), y.data(), count, fs, 150, 9000, nfft, ir.data())) return 2;
        const auto strongest = [](const auto& a, const auto& b) { return std::fabs(a) < std::fabs(b); };
        const int64_t peak = std::max_element(ir.begin(), ir.end(), strongest) - ir.begin();
        const int64_t centre = peak > nfft / 2 ? peak - nfft : peak;
        if (!fra_ir_to_response(ir.data(), nfft, centre, 480, 4800, 240, nfft, h.data())) return 3;
        std::printf("IR peak at %+lld frames (relative to the two buffer origins), amplitude %.6g\n",
                    static_cast<long long>(centre), ir[peak]);
        FILE* file = std::fopen(argv[4], "w");
        if (!file) return 4;
        std::fprintf(file, "frequency_hz,gain_db,phase_deg\n");
        for (uint32_t i = 0; i <= nfft / 2; ++i) {
            const double freq = static_cast<double>(i) * fs / nfft;
            if (freq >= 150 && freq <= 9000)
                std::fprintf(file, "%.8f,%.8f,%.8f\n", freq,
                             20 * std::log10(std::hypot(h[2 * i], h[2 * i + 1])),
                             std::atan2(h[2 * i + 1], h[2 * i]) * 180 / pi);
        }
        return std::fclose(file);
    }
    const std::vector<float> silent(2048);
    std::vector<double> ir(4096);
    const bool deconv = fra_sweep_deconvolve(silent.data(), silent.data(), 2048, fs, 150, 9000, 4096, ir.data());
    std::printf("Silent reference: deconvolution returned %d, non-finite IR samples %lld/%zu\n", deconv,
                static_cast<long long>(std::count_if(ir.begin(), ir.end(), [](double v) { return !std::isfinite(v); })),
                ir.size());
    constexpr double freq = 16000;
    std::vector<float> tone(9600);
    for (size_t i = 0; i < tone.size(); ++i) tone[i] = static_cast<float>(0.2 * std::sin(2 * pi * freq * i / fs));
    SteppedPoint p;
    bool valid = fra_stepped_point(tone.data(), 1, tone.data(), 1, 0, tone.size(), 0, 0, nco_step(freq, fs),
                                   0.0, 0, tone.size(), 2, &p);
    std::printf("Pure 16 kHz tone at 48 kHz: result %d, H2/fundamental %.9g, THD %.9g\n", valid, p.harmonic[0], p.thd);
    valid = fra_stepped_point(tone.data(), 1, tone.data(), 1, 0, tone.size() / 2, 0, 0, nco_step(freq, fs),
                              0.0, 0, tone.size(), 1, &p);
    std::printf("Half the requested stepped-sine window available: result %d, |H| %.9g\n",
                valid, std::hypot(p.h_re, p.h_im));
}
