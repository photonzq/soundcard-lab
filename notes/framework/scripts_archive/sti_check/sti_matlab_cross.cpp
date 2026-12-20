// The program's side of the STI cross-check against MATLAB (framework_plan.md, Section 106.11): reads the cases of
// gen_sti_cross_cases.py and prints, one CSV line per case, the STI, the seven MTI and the fourteen modulation transfer
// values of each octave (octave by octave, 0.63 to 12.5 Hz) as the gateway computes them (sti_mtf, sti_result), then
// the analysed range in ms. Built on the Linux test computer from a copy of the tree, as
// gateway/checks/sti_matlab_cross_check.cpp so that the checks' glob links it to gateway_lib; not kept in the
// repository.
// Usage: sti_matlab_cross_check <folder>   (CSV to standard output)
#include <cmath>
#include <cstdio>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#include "sti.h"

int main(int argc, char** argv) {
    if (argc < 2) {
        std::fprintf(stderr, "usage: %s <folder>\n", argv[0]);
        return 2;
    }
    const std::string dir = argv[1];
    std::ifstream in(dir + "/cases.txt");
    std::string line;
    int cases = 0;
    while (std::getline(in, line)) {
        if (line.empty()) continue;
        std::istringstream ss(line);
        std::string id, file;
        int fs = 0, hs = 0, hn = 0, ab = 0;
        double offset = 0.0, v[2 * kStiBands];
        ss >> id >> file >> fs >> hs >> hn >> ab >> offset;
        for (double& x : v) {
            std::string t;
            ss >> t;
            x = t == "nan" ? std::nan("") : std::stod(t);
        }
        std::FILE* f = std::fopen((dir + "/" + file).c_str(), "rb");
        if (f == nullptr) {
            std::fprintf(stderr, "%s: cannot open %s\n", id.c_str(), file.c_str());
            return 1;
        }
        std::vector<float> x;
        float buf[4096];
        size_t got;
        while ((got = std::fread(buf, sizeof(float), 4096, f)) > 0) x.insert(x.end(), buf, buf + got);
        std::fclose(f);
        FraImpulse imp = {};
        imp.run = static_cast<uint64_t>(cases + 1);
        imp.sample_rate = fs;
        imp.excitation = 6;  // an external trigger: no sweep's tail cuts the record
        imp.samples = x;
        imp.first_frame = 0;
        imp.end_frame = static_cast<int64_t>(x.size());
        imp.peak_frame = -1;  // found by the search
        const StiMtf m = sti_mtf(imp);
        if (!m.ok) {
            std::fprintf(stderr, "%s: %s\n", id.c_str(), m.message.c_str());
            return 1;
        }
        StiLevels lv;
        lv.has_speech = hs != 0;
        lv.has_noise = hn != 0;
        lv.absolute = ab != 0;
        for (int k = 0; k < kStiBands; ++k) {
            lv.speech_db[k] = v[k];
            lv.noise_db[k] = v[kStiBands + k];
        }
        const StiResult r = sti_result(m, lv);
        std::printf("%s,%.8f", id.c_str(), r.sti);
        for (int k = 0; k < kStiBands; ++k) std::printf(",%.8f", r.mti[k]);
        for (int k = 0; k < kStiBands; ++k)
            for (int j = 0; j < kStiMods; ++j) std::printf(",%.8f", m.m[k][j]);
        std::printf(",%.3f,%.3f\n", m.start_ms, m.end_ms);
        ++cases;
    }
    std::fprintf(stderr, "%d cases\n", cases);
    return cases > 0 ? 0 : 1;
}
