#include <cmath>
#include <cstdio>
#include <vector>

#include "fra.h"
#include "nco.h"

int main() {
    constexpr double fs = 48000, f = 1000, pi = 3.14159265358979323846;
    constexpr uint32_t frames = 9600;
    constexpr double a = 0.25, gain = 0.5, phase = -0.37, noise = 0.05;
    std::vector<float> x(frames), y(frames);
    for (uint32_t i = 0; i < frames; ++i) {
        const double phi = 2.0 * pi * f * i / fs;
        // The added tone cancels in Gxy and adds power to Gyy in the four windows.
        const double sign = (i / (frames / 4)) % 2 ? -1.0 : 1.0;
        x[i] = static_cast<float>(a * std::sin(phi));
        y[i] = static_cast<float>(a * gain * std::sin(phi + phase) + sign * noise * std::cos(phi));
    }
    SteppedPair pair = {};
    if (!fra_stepped_pair(x.data(), y.data(), 1, frames, nco_step(f, fs), &pair)) return 1;
    constexpr double power = a * a * gain * gain;
    constexpr double coherence = power / (power + noise * noise);
    int failed = 0;
    const auto check = [&](const char* name, double actual, double expected) {
        const bool ok = std::abs(actual - expected) <= 1e-7;
        std::printf("%s %s: %.9g (expected %.9g)\n", ok ? "OK" : "FAIL", name, actual, expected);
        if (!ok) ++failed;
    };
    check("H1 magnitude", std::abs(pair.h1), gain);
    check("H2 magnitude", std::abs(pair.h2), gain / coherence);
    check("H1 phase (rad)", std::arg(pair.h1), phase);
    check("H2 phase (rad)", std::arg(pair.h2), phase);
    check("Coherence", pair.coherence, coherence);
    return failed != 0;
}
