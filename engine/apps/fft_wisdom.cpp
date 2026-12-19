// fft_wisdom: measures FFTW's fastest plan of every FFT length the pages offer that the wisdom file lacks, once per
// computer, and keeps it in the wisdom file that the engine and the gateway read; neither of them measures while it
// runs (framework_plan.md, Section 98). The launcher, start.ps1 and start.sh run it before they start the engine; with
// every length measured it ends at once. Built only with FFTW (ENGINE_FFTW): oneMKL and pocketfft measure nothing.
//
//   fft_wisdom [--fftw-wisdom FILE|off] [--longest N]
//
// --fftw-wisdom names another wisdom file than the engine's default (fft_default_wisdom_path("engine")), as the
// engine's option of that name does; off measures nothing. --longest sets the longest length measured, rounded up to a
// power of two from 16 to kFftLongestMeasured (the default; the checks take a short one). Exit code 0; 1 when no
// folder for the wisdom file is known; 2 for an unknown option.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

#include "fft.h"

static void usage() {
    std::printf(
        "usage: fft_wisdom [--fftw-wisdom FILE|off] [--longest N]\n"
        "Measures FFTW's fastest plan of each FFT length not yet measured on this computer, every power of\n"
        "two from 16 to 1048576, into the wisdom file that the engine and the gateway read (default\n"
        "fftw-wisdom.txt in soundcard-engine under %%LOCALAPPDATA%% on Windows, ~/.cache on Linux). The first\n"
        "run on a computer takes about a minute; later runs end at once. --longest N stops at the power of two\n"
        "at or above N; off measures nothing.\n");
}

int main(int argc, char** argv) {
    char wisdom[1024] = "";
    uint32_t longest = kFftLongestMeasured;
    bool off = false;
    for (int i = 1; i < argc; ++i) {
        const char* a = argv[i];
        if (!std::strcmp(a, "--fftw-wisdom") && i + 1 < argc) {
            const char* v = argv[++i];
            if (!std::strcmp(v, "off")) off = true;
            else std::snprintf(wisdom, sizeof(wisdom), "%s", v);
        } else if (!std::strcmp(a, "--longest") && i + 1 < argc) {
            const double v = std::strtod(argv[++i], nullptr);
            uint32_t n = 16;
            while (std::isfinite(v) && n < v && n < kFftLongestMeasured) n *= 2;
            longest = n;
        } else {
            usage();
            return !std::strcmp(a, "--help") || !std::strcmp(a, "-h") ? 0 : 2;
        }
    }
    if (off) {
        std::printf("fft_wisdom: --fftw-wisdom off: nothing measured; the engine and the gateway estimate every "
                    "plan\n");
        return 0;
    }
    if (wisdom[0] == 0) fft_default_wisdom_path("engine", wisdom, sizeof(wisdom));
    if (wisdom[0] == 0) {
        std::printf("fft_wisdom: no folder for the wisdom file is known (neither %%LOCALAPPDATA%% nor HOME is set); "
                    "name a file with --fftw-wisdom\n");
        return 1;
    }
    char why[1200] = "";
    if (!fft_planning_configure(true, wisdom, why, sizeof(why))) std::printf("fft_wisdom: %s\n", why);
    std::vector<uint32_t> lengths;
    for (uint32_t n = 16; n <= longest; n *= 2) lengths.push_back(n);
    const unsigned measured = fft_measure_lengths(lengths.data(), static_cast<unsigned>(lengths.size()));
    if (measured == 0)
        std::printf("fft_wisdom: every FFT length from 16 to %u points is measured on this computer already (%s)\n",
                    longest, wisdom);
    return 0;
}
